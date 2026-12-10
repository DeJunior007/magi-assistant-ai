"""Camadas animadas do fundo (2026-12-03): hologramas, telão de anúncios e veículos que passam atrás do vidro.

Um tema de fundo pode trazer, no ``tema.toml``, uma lista ``[[fundo.animado]]``. Cada item é uma camada
própria, desenhada **entre o céu (com os planos) e o quarto**: o quarto, que tem alfa nas aberturas, tampa
o que fica fora delas. A arte mora na pasta do tema (``animados/<arquivo>.png``, fora do repo) e só entra
com a conferência aprovada (``conferencia.json``, chave ``animados/<arquivo>``, o mesmo hash), como as
peças. O código só conhece nomes genéricos.

Tipos (``tipo``):

- ``nadar``: um holograma sempre ligado que nada no lugar (a onda corre da cabeça para o rabo, em
  células inteiras), com a faixa de varredura descendo e uma falha (fatias deslocadas e cor separada) de
  vez em quando;
- ``voo``: um veículo que passa de tempos em tempos por uma rota (pontos ``rota``), com começo e fim
  suaves, pode parar num ponto (``pausa_em``, ``pausa``) e balança (pairando, quando parado). Os voos com
  a mesma ``agenda`` dividem o céu: passa um de cada vez, com ``folga`` s entre eles (``Agenda``);
- ``telao``: uma tela fixa com anúncios que se alternam (``[[fundo.animado.anuncio]]``: uma faixa de
  quadros cada), com chiado e um clarão ("tcham") na troca, linhas de varredura e moldura;
- ``coluna``: o holograma vertical de propaganda que fura o céu, com a arte dos anúncios ou com as capturas
  de tela de um jogo. As colunas de capturas do mesmo jogo dividem uma ``Roda``: nunca a mesma captura em
  duas ao mesmo tempo, cada uma na sua ordem, e as trocas em horas diferentes.

Tudo em px QHD, com a célula da arte (``celula``, 3 px): todo movimento anda em células inteiras (pixel
art de verdade). Ao ligar, cada holograma se materializa de cima para baixo e termina num clarão: nada
aparece seco. ``Animados`` é quem a tela usa: ``tick`` (o que repintar e quando), ``pintar`` (uma região).

Planos (``plano``): ``longe`` (atrás do plano perto: o plano perto é repintado por cima), ``perto``,
``vidro`` (rente ao vidro, na frente de tudo da cidade) e ``frente`` (2026-12-04: por cima do quarto, dentro
do apartamento; nem o montante nem o pilar tampam). Os três primeiros andam com o céu (parallax); o
``frente`` anda com o quarto.

Custo: só repinta a caixa de quem mudou de quadro, no ritmo de cada um (``fps``), no máximo ``FPS_TETO``
quadros por segundo; parado (``graficos_animados = false``) o relógio das camadas para e nada repinta.

Com jogo aberto, eles seguem animando (Pedro, 2026-12-10: o Night City só aparece com o Cyberpunk aberto,
então parar com o jogo era nunca animar). Com a luz na GPU, quem os pinta é ``NaGpu``: um elemento do palco
que a luz põe na camada ``vivo`` (têm luz própria), recortado pela estrutura (e, no ``longe``, pelo plano
perto), como os voos do Lumiose.
"""

from __future__ import annotations

import bisect
import hashlib
import json
import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QImage, QPainter

log = logging.getLogger(__name__)

TIPOS = ("nadar", "voo", "telao", "coluna")
FONTES = ("arte", "capturas")
PLANOS = ("longe", "perto", "vidro", "frente")
ATRAS = PLANOS[:3]  # os que o quarto tampa
APROVADO = ("ok", "aviso")
#: tetos: o lado de uma imagem de animado (px) e a memória de todos os quadros prontos (bytes)
MAX_LADO = 2048
MAX_BYTES = 64 * 1024 * 1024
ENTRADA_S = 1.2  # a materialização: varre de cima para baixo e acaba no clarão
CLARAO_S = 0.18
ARGB = QImage.Format.Format_ARGB32_Premultiplied
#: o teto do ritmo (Pedro, 2026-12-10: "pode animar até 10 fps"): um quadro novo a cada 1/10 s, no máximo
FPS_TETO = 10.0


# ---------------------------------------------------------------- a configuração


@dataclass(frozen=True)
class Anuncio:
    """Um anúncio do telão: ``arquivo`` (faixa horizontal de ``quadros`` quadros iguais), ``fps`` e quanto
    tempo fica (``duracao``; 0 = o ``troca`` do telão)."""

    arquivo: str
    quadros: int = 1
    fps: float = 6.0
    duracao: float = 0.0


@dataclass(frozen=True)
class Animado:
    nome: str
    tipo: str
    plano: str = "perto"
    x: int = 0
    y: int = 0
    arquivo: str = ""  # vazio = o nome
    ligado: bool = True
    celula: int = 3
    fps: float = 10.0
    # nadar
    periodo: float = 2.4  # um ciclo da onda do corpo (s)
    quadros: int = 24  # quadros prontos do ciclo
    amplitude: int = 1  # células de onda no rabo
    frente: str = "direita"  # para onde a cabeça aponta
    deriva: int = 2  # células de vai e vem
    deriva_periodo: float = 11.0
    glitch: float = 9.0  # s, em média, entre duas falhas (0 = nunca)
    opacidade: float = 0.92
    # voo
    rota: tuple[tuple[int, int], ...] = ()
    velocidade: float = 120.0  # px/s
    pausa_em: int = -1  # o índice do ponto da rota onde para (-1 = não para)
    pausa: float = 0.0
    intervalo: tuple[float, float] = (30.0, 60.0)  # s entre o fim de uma passagem e a próxima
    primeira: float = 4.0  # s até a primeira passagem
    balanco: int = 1  # células de sobe e desce (parado ou não)
    agenda: str = ""  # os voos com a mesma agenda nunca passam juntos
    folga: float = 8.0  # s, no mínimo, entre o fim de uma passagem da agenda e o começo da próxima
    # telao
    w: int = 0
    h: int = 0
    troca: float = 14.0
    anuncios: tuple[Anuncio, ...] = ()
    semente: int = 0
    # coluna (o holograma vertical que fura o céu): anúncios da arte ou capturas de tela de um jogo
    fonte: str = "arte"
    jogo: int = 0  # o número do jogo na loja (só com ``fonte = "capturas"``; mora no tema, fora do repo)
    capturas: int = 12  # quantas capturas entram na roda (as mais novas)
    pilha: int = 1  # capturas empilhadas na coluna (uma coluna alta fica com várias, cada uma menos fina)

    @property
    def png(self) -> str:
        return self.arquivo or self.nome

    def arquivos(self) -> list[str]:
        """A arte do tema que a camada usa. As capturas da coluna vêm do disco do usuário, descobertas na hora
        (``pasta_capturas``): aqui só entram os anúncios dela, a volta para quando não há capturas."""
        return [a.arquivo for a in self.anuncios] if self.tipo in ("telao", "coluna") else [self.png]


def _num(v, inteiro: bool = False) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and (not inteiro or float(v).is_integer())


_INTEIROS = ("x", "y", "celula", "quadros", "amplitude", "deriva", "pausa_em", "balanco", "w", "h", "semente",
             "jogo", "capturas", "pilha")


def _campo(k: str, v):
    """O valor ``v`` da chave ``k``, conferido; ``ValueError`` com o motivo."""
    if k not in Animado.__dataclass_fields__ or k in ("nome", "tipo", "anuncios"):
        raise ValueError("chave desconhecida")
    escolhas = {"plano": PLANOS, "frente": ("direita", "esquerda"), "fonte": FONTES}
    if k in escolhas:
        if v not in escolhas[k]:
            raise ValueError(f"é {', '.join(escolhas[k])}")
        return v
    if k in ("arquivo", "agenda"):
        if not isinstance(v, str):
            raise ValueError("texto")
        return v
    if k == "ligado":
        if not isinstance(v, bool):
            raise ValueError("true ou false")
        return v
    if k in _INTEIROS:
        if not _num(v, True):
            raise ValueError("número inteiro")
        if k in ("celula", "quadros", "pilha") and v < 1:
            raise ValueError("1 ou mais")
        return int(v)
    if k == "rota":
        ok = isinstance(v, list) and all(
            isinstance(p, list) and len(p) == 2 and all(_num(c, True) for c in p) for p in v)
        if not ok:
            raise ValueError("lista de [x, y]")
        return tuple((int(p[0]), int(p[1])) for p in v)
    if k == "intervalo":
        if not (isinstance(v, list) and len(v) == 2 and all(_num(c) and c >= 0 for c in v) and v[0] <= v[1]):
            raise ValueError("[mínimo, máximo] em s")
        return (float(v[0]), float(v[1]))
    if not _num(v) or v < 0:
        raise ValueError("número ≥ 0")
    return float(v)


def _anuncios(brutos: object, tema: str) -> tuple[Anuncio, ...]:
    out = []
    for a in brutos if isinstance(brutos, list) else ():
        if not isinstance(a, dict) or not isinstance(a.get("arquivo"), str):
            continue
        q, f, d = a.get("quadros", 1), a.get("fps", 6.0), a.get("duracao", 0.0)
        if not (_num(q, True) and q >= 1 and _num(f) and f > 0 and _num(d) and d >= 0):
            log.warning("tema %s: anúncio %r inválido: fica de fora", tema, a.get("arquivo"))
            continue
        out.append(Anuncio(a["arquivo"], int(q), float(f), float(d)))
    return tuple(out)


def ler(fundo: object, tema: str = "") -> tuple[Animado, ...]:
    """A lista ``animado`` do ``[fundo]`` bruto do ``tema.toml`` (e, no telão, os ``anuncio``). Item
    inválido fica de fora; chave com valor inválido é ignorada (com aviso)."""
    from .santuario_pecas import nome_valido

    lista = fundo.get("animado") if isinstance(fundo, dict) else None
    out: list[Animado] = []
    for i, item in enumerate(lista if isinstance(lista, list) else ()):
        if not isinstance(item, dict):
            continue
        nome, tipo = item.get("nome"), item.get("tipo")
        if not nome_valido(nome) or tipo not in TIPOS:
            log.warning("tema %s: [[fundo.animado]] %d sem nome válido ou tipo (%s): fica de fora", tema, i,
                        ", ".join(TIPOS))
            continue
        kw: dict = {"nome": nome, "tipo": tipo, "anuncios": _anuncios(item.get("anuncio"), tema)}
        for k, v in item.items():
            if k in ("nome", "tipo", "anuncio"):
                continue
            try:
                kw[k] = _campo(k, v)
            except ValueError as e:
                log.warning("tema %s: animado %s: %s = %r ignorado (%s)", tema, nome, k, v, e)
        a = Animado(**kw)
        if any(not nome_valido(n) for n in a.arquivos()):
            log.warning("tema %s: animado %s com nome de arquivo inválido: fica de fora", tema, nome)
        elif a.tipo in ("telao", "coluna") and (a.w < 3 * a.celula or a.h < 3 * a.celula or a.w % a.celula
                                                  or a.h % a.celula):
            log.warning("tema %s: %s %s sem tamanho (w, h: múltiplos da célula): fica de fora", tema, tipo,
                        nome)
        elif a.tipo == "telao" and not a.anuncios:
            log.warning("tema %s: telão %s sem anúncio: fica de fora", tema, nome)
        elif a.tipo == "coluna" and not a.anuncios and not (a.fonte == "capturas" and a.jogo > 0):
            log.warning("tema %s: coluna %s sem anúncio nem jogo das capturas: fica de fora", tema, nome)
        elif a.tipo == "voo" and len(a.rota) < 2:
            log.warning("tema %s: voo %s sem rota (2 pontos ou mais): fica de fora", tema, nome)
        else:
            out.append(a)
    return tuple(out)


# ---------------------------------------------------------------- conferência


def sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def conferir_imagem(caminho: Path, celula: int) -> list[str]:
    """O que impede a imagem de entrar (vazio = serve): abre, cabe no teto, é múltiplo da célula e está
    desenhada na grade dela (cada bloco de ``celula``×``celula`` px de uma cor só: pixel art 1:1)."""
    img = QImage(str(caminho))
    if img.isNull():
        return ["não abre como imagem"]
    w, h = img.width(), img.height()
    erros = []
    if max(w, h) > MAX_LADO:
        erros.append(f"{w}x{h} passa de {MAX_LADO} px")
    if w % celula or h % celula:
        return erros + [f"{w}x{h} não é múltiplo da célula ({celula})"]
    a = _np(img)
    blocos = a.reshape(h // celula, celula, w // celula, celula, 4)
    diferentes = (blocos != blocos[:, :1, :, :1]).any(axis=(1, 3, 4))
    if diferentes.any():
        erros.append(f"{int(diferentes.sum())} células com mais de uma cor (não é pixel art {celula}:1)")
    return erros


def aprovados(animados: tuple[Animado, ...], pasta: Path, conferencia: dict | None) -> tuple[Animado, ...]:
    """Só os ligados cujos arquivos existem e têm a conferência aprovada com o mesmo hash."""
    out = []
    for a in animados:
        if not a.ligado:
            continue
        ok = True
        for arq in a.arquivos():
            caminho = pasta / "animados" / f"{arq}.png"
            conf = (conferencia or {}).get(f"animados/{arq}")
            if not caminho.is_file():
                motivo = "não existe"
            elif not conf or conf.get("resultado") not in APROVADO:
                motivo = "não tem conferência aprovada"
            elif conf.get("sha256") != sha256(caminho):
                motivo = "mudou depois da conferência"
            else:
                continue
            log.warning("animado %s: animados/%s.png %s: fica de fora", a.nome, arq, motivo)
            ok = False
        if ok:
            out.append(a)
    return tuple(out)


def gravar_conferencia(pasta: Path, animados: tuple[Animado, ...]) -> dict[str, dict]:
    """Confere a arte dos ``animados`` e grava no ``conferencia.json`` do tema (as outras chaves ficam).
    Devolve o que gravou."""
    caminho = pasta / "conferencia.json"
    try:
        bruto = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        bruto = {}
    if not isinstance(bruto, dict):
        bruto = {}
    pecas = bruto.setdefault("pecas", {})
    feitas = {}
    for a in animados:
        for arq in a.arquivos():
            img = pasta / "animados" / f"{arq}.png"
            erros = conferir_imagem(img, a.celula) if img.is_file() else ["arquivo não existe"]
            feitas[f"animados/{arq}"] = {"resultado": "falha" if erros else "ok", "motivos": erros,
                                         "sha256": sha256(img) if img.is_file() else ""}
    pecas.update(feitas)
    caminho.write_text(json.dumps(bruto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return feitas


# ---------------------------------------------------------------- numpy e QImage (BGRA premultiplicado)


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(ARGB)
    b = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return b[:, : 4 * img.width()].reshape(img.height(), img.width(), 4).copy()


def _qimg(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a, np.uint8)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, ARGB).copy()


def _hash01(*partes) -> float:
    """De 0 a 1, sempre o mesmo para as mesmas partes: o sorteio não depende de estado."""
    d = hashlib.blake2b(repr(partes).encode(), digest_size=8).digest()
    return int.from_bytes(d, "big") / 2**64


def _suave(u: float) -> float:
    """Começo e fim lentos (slow in, slow out)."""
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _celulas(a: np.ndarray, c: int) -> np.ndarray:
    """De px para a grade (uma célula por pixel)."""
    return np.ascontiguousarray(a[c // 2 :: c, c // 2 :: c])


def _px(g: np.ndarray, c: int) -> np.ndarray:
    return np.repeat(np.repeat(g, c, 0), c, 1)


def _mais(a: np.ndarray, quanto: float) -> np.ndarray:
    """Clareia, sem passar do alfa (premultiplicado)."""
    out = a.astype(np.int16)
    al = out[..., 3:4]
    out[..., :3] = np.minimum(al, out[..., :3] + (al * quanto).astype(np.int16))
    return out.astype(np.uint8)


# ---------------------------------------------------------------- a pose de um instante


@dataclass
class Pose:
    """O que uma camada desenha agora (px QHD): imagens com opacidade. ``chave`` muda quando o desenho muda
    (só então a tela repinta)."""

    chave: tuple
    desenhos: list[tuple[QImage, int, int, float]] = field(default_factory=list)

    def caixa(self) -> QRect:
        r = QRect()
        for img, x, y, _ in self.desenhos:
            r = r.united(QRect(x, y, img.width(), img.height()))
        return r


VAZIA = Pose(("nada",))


class Camada:
    """Uma camada pronta (arte carregada). ``pose(t)``: o que desenhar ``t`` s depois de ligar."""

    def __init__(self, cfg: Animado, pasta: Path) -> None:
        self.cfg = cfg
        self.pasta = pasta
        self.bytes = 0

    def _abrir(self, arq: str) -> np.ndarray:
        img = QImage(str(self.pasta / "animados" / f"{arq}.png"))
        if img.isNull():
            raise ValueError(f"animados/{arq}.png não abre")
        return _np(img)

    def _guardar(self, a: np.ndarray) -> QImage:
        self.bytes += a.nbytes
        return _qimg(a)

    def fechar(self) -> None:
        """Solta o que a camada segura fora dela (a thread das capturas)."""

    def prazo(self, t: float) -> float:
        """Quando pode mudar de novo (s do relógio das camadas)."""
        return t + 1.0 / max(1.0, self.cfg.fps)

    def pose(self, t: float) -> Pose:  # pragma: no cover - cada tipo tem a sua
        raise NotImplementedError

    def entrada(self, a: np.ndarray, t: float) -> tuple[np.ndarray, tuple] | None:
        """A materialização (o quadro ``a`` em px): até ``ENTRADA_S`` só as linhas acima da varredura, com o
        fio claro nela; depois o clarão ("tcham"). ``None`` depois da entrada."""
        c = self.cfg.celula
        if t >= ENTRADA_S + CLARAO_S:
            return None
        if t >= ENTRADA_S:
            return _mais(a, 0.65), ("clarao",)
        h = a.shape[0] // c
        linha = int(_suave(t / ENTRADA_S) * (h + 1))
        out = a.copy()
        out[linha * c :] = 0
        if 0 < linha:
            cima = slice((linha - 1) * c, linha * c)
            out[cima] = _mais(out[cima], 0.8)
        if linha < h:
            fio = slice(linha * c, (linha + 1) * c)
            out[fio] = np.where(a[fio, :, 3:4] > 0, np.uint8(150), np.uint8(0))
        return out, ("entra", linha)


class Nadar(Camada):
    """O holograma que nada no lugar (a carpa)."""

    def __init__(self, cfg: Animado, pasta: Path) -> None:
        super().__init__(cfg, pasta)
        c = cfg.celula
        g = _celulas(self._abrir(cfg.png), c)
        h, w = g.shape[:2]
        pad = cfg.amplitude + 1
        col = np.arange(w) / max(1, w - 1)
        corpo = 1 - col if cfg.frente == "direita" else col  # 0 na cabeça, 1 no rabo: o rabo mexe mais
        self.px: list[np.ndarray] = []
        self.quadros: list[QImage] = []
        for i in range(cfg.quadros):
            fase = 2 * math.pi * i / cfg.quadros
            q = np.zeros((h + 2 * pad, w, 4), np.uint8)
            dy = np.rint(cfg.amplitude * corpo**1.5 * np.sin(fase - 2.6 * corpo)).astype(int)
            for x in range(w):
                q[pad + dy[x] : pad + dy[x] + h, x] = g[:, x]
            yv = int(i / cfg.quadros * (h + 2 * pad + 6)) - 3  # a varredura desce pelo corpo
            for yy, k in ((yv, 0.35), (yv + 1, 0.18)):
                if 0 <= yy < q.shape[0]:
                    q[yy] = _mais(q[yy : yy + 1], k)[0]
            a = _px(q, c)
            self.px.append(a)
            self.quadros.append(self._guardar(a))
        self.y0 = cfg.y - pad * c

    def falha(self, t: float) -> int | None:
        """O número da falha em curso (ou ``None``): uma a cada ``glitch`` s em média, 0,3 s cada."""
        g = self.cfg.glitch
        if g <= 0.5:
            return None
        k = int(t // g)
        inicio = k * g + _hash01(self.cfg.nome, self.cfg.semente, "g", k) * (g - 0.4)
        return k if inicio <= t < inicio + 0.3 else None

    def pose(self, t: float) -> Pose:
        cfg, c = self.cfg, self.cfg.celula
        i = int(t / cfg.periodo * cfg.quadros) % cfg.quadros
        dx = round(cfg.deriva * math.sin(2 * math.pi * t / cfg.deriva_periodo)) * c
        img, extra = self.quadros[i], ()
        ent = self.entrada(self.px[i], t)
        if ent is not None:
            img, extra = _qimg(ent[0]), ent[1]
        elif (k := self.falha(t)) is not None:
            passo = int(t * 20) % 3
            img = _qimg(falhar(self.px[i], c, _hash01(cfg.nome, "f", k, passo)))
            extra = ("falha", k, passo)
        return Pose(("nadar", i, dx, extra), [(img, cfg.x + dx, self.y0, cfg.opacidade)])


def falhar(a: np.ndarray, c: int, sorte: float) -> np.ndarray:
    """A falha do holograma: fatias horizontais deslocadas e o vermelho separado do azul (em células)."""
    h = a.shape[0] // c
    out = a.copy()
    rng = np.random.default_rng(int(sorte * 2**32))
    for _ in range(3 + int(sorte * 3)):
        y0, alt = int(rng.integers(0, max(1, h - 2))), int(rng.integers(1, 4))
        fatia = slice(y0 * c, min(h, y0 + alt) * c)
        out[fatia] = np.roll(a[fatia], int(rng.integers(-4, 5)) * c, axis=1)
    sep = out.copy()
    sep[..., 2] = np.roll(out[..., 2], -c, axis=1)  # o vermelho (BGRA) para a esquerda
    sep[..., 0] = np.roll(out[..., 0], c, axis=1)  # o azul para a direita
    sep[..., 3] = np.maximum(out[..., 3], np.maximum(sep[..., 2], sep[..., 0]))
    sep[..., :3] = np.minimum(sep[..., :3], sep[..., 3:4])
    return sep


class Voo(Camada):
    """Um veículo que passa pela rota de tempos em tempos (vira para o lado em que anda). Com ``agenda``, quem
    diz quando ele passa é a ``Agenda`` dela (posta pelo ``Animados``): nunca junto com os outros dela."""

    def __init__(self, cfg: Animado, pasta: Path) -> None:
        super().__init__(cfg, pasta)
        a = self._abrir(cfg.png)
        self.img = {"esquerda": self._guardar(a), "direita": self._guardar(np.ascontiguousarray(a[:, ::-1]))}
        self.w, self.h = a.shape[1], a.shape[0]
        pts = cfg.rota
        self.tempos = [math.dist(pts[i], pts[i + 1]) / max(1.0, cfg.velocidade) for i in range(len(pts) - 1)]
        self.para = cfg.pausa if 0 < cfg.pausa_em < len(pts) - 1 else 0.0
        self.duracao = sum(self.tempos) + self.para
        self._k, self._inicio = 0, cfg.primeira
        self.agenda: Agenda | None = None
        self._j = 0

    # ------------------------------------------------------------ quando passa

    def intervalo(self, k: int) -> float:
        """Os s entre o fim da passagem ``k`` e o começo da próxima (sorteio sem estado)."""
        lo, hi = self.cfg.intervalo
        return lo + (hi - lo) * _hash01(self.cfg.nome, self.cfg.semente, k)

    def passagem(self, t: float) -> tuple[int, float] | None:
        """(número da passagem, s desde o começo dela), ou ``None`` entre passagens."""
        if self.agenda is not None:
            return self.agenda.passagem(self._j, t)
        if t < self._inicio and self._k:
            self._k, self._inicio = 0, self.cfg.primeira  # o relógio voltou: recomeça
        while t >= self._inicio + self.duracao:
            self._inicio += self.duracao + self.intervalo(self._k)
            self._k += 1
        return (self._k, t - self._inicio) if t >= self._inicio else None

    def prazo(self, t: float) -> float:
        if self.passagem(t) is not None:
            return super().prazo(t)
        return self.agenda.proxima(t) if self.agenda is not None else self._inicio

    # ------------------------------------------------------------ onde está

    def onde(self, s: float) -> tuple[float, float, int, float]:
        """(x, y, trecho, u) aos ``s`` s da passagem. Chega freando e sai acelerando da pausa (u < 0 =
        parado, ``-u`` s de pausa)."""
        cfg, pts = self.cfg, self.cfg.rota
        resto = s
        for i, dur in enumerate(self.tempos):
            if i == cfg.pausa_em and self.para:
                if resto < self.para:
                    return (*pts[i], i, -max(resto, 1e-6))
                resto -= self.para
            if resto < dur or i == len(self.tempos) - 1:
                u = min(1.0, resto / dur) if dur else 1.0
                if self.para and i + 1 == cfg.pausa_em:
                    u = 1 - (1 - u) ** 2
                elif self.para and i == cfg.pausa_em:
                    u = u * u
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, i, u
            resto -= dur
        return (*pts[-1], len(pts) - 2, 1.0)  # pragma: no cover

    def pose(self, t: float) -> Pose:
        cfg, c = self.cfg, self.cfg.celula
        p = self.passagem(t)
        if p is None:
            return VAZIA
        k, s = p
        x, y, i, u = self.onde(s)
        (x0, _), (x1, _) = cfg.rota[min(i, len(cfg.rota) - 2)], cfg.rota[min(i + 1, len(cfg.rota) - 1)]
        if u < 0:  # parado: olha para o lado de onde veio
            (x0, _), (x1, _) = cfg.rota[i - 1], cfg.rota[i]
        lado = "direita" if x1 > x0 else "esquerda"
        bal = round(cfg.balanco * math.sin(2 * math.pi * s / 1.7))
        xc, yc = int(round(x / c)) * c, int(round(y / c) + bal) * c
        return Pose(("voo", k, xc, yc, lado), [(self.img[lado], xc, yc, 1.0)])

class Agenda:
    """As passagens dos voos que dividem o céu (a mesma ``agenda`` no tema): passa um de cada vez, com
    ``folga`` s (a maior dos voos dela) entre o fim de um e o começo do próximo. Cada voo sorteia o próprio
    intervalo, como sozinho (sem estado: o hash do nome, da semente e do número da passagem); quando a vez
    dele cai em cima de outro, ele espera o outro passar. Determinística: a mesma agenda para o mesmo tema."""

    def __init__(self, voos: list[Voo]) -> None:
        self.voos = voos
        self.folga = max(v.cfg.folga for v in voos)
        for j, v in enumerate(voos):
            v.agenda, v._j = self, j
        self.passagens: list[list[tuple[float, float]]] = [[] for _ in voos]  # (começo, fim) de cada voo
        self._quer = [v.cfg.primeira for v in voos]  # quando cada um quer passar de novo
        self._livre = -math.inf  # o céu livre a partir daqui

    def _vez(self) -> tuple[float, int]:
        """(o começo, o voo) da próxima passagem. Com mais de um esperando o céu livrar, vai quem quis
        primeiro (ninguém fica sem passar)."""
        ini, _, j = min((max(q, self._livre), q, j) for j, q in enumerate(self._quer))
        return ini, j

    def _gerar_ate(self, t: float) -> None:
        while (vez := self._vez())[0] <= t:
            ini, j = vez
            v = self.voos[j]
            self.passagens[j].append((ini, ini + v.duracao))
            self._livre = ini + v.duracao + self.folga
            self._quer[j] = ini + v.duracao + v.intervalo(len(self.passagens[j]) - 1)

    def passagem(self, j: int, t: float) -> tuple[int, float] | None:
        self._gerar_ate(t)
        lista = self.passagens[j]
        k = bisect.bisect_right(lista, (t, math.inf)) - 1
        if k >= 0 and t < lista[k][1]:
            return k, t - lista[k][0]
        return None

    def proxima(self, t: float) -> float:
        """Quando alguém da agenda pode passar de novo (depois de ``t``)."""
        self._gerar_ate(t)
        return self._vez()[0]


class Telao(Camada):
    """A tela de anúncios: cada um fica ``duracao`` (ou ``troca``) s; na troca, chiado e clarão."""

    TROCA_S = 0.6

    def __init__(self, cfg: Animado, pasta: Path) -> None:
        super().__init__(cfg, pasta)
        c = cfg.celula
        self.fixos: list[tuple[Anuncio, list[np.ndarray]]] = []
        for an in cfg.anuncios:
            a = self._abrir(an.arquivo)
            qw = a.shape[1] // an.quadros
            self.fixos.append((an, [self._na_tela(a[:, i * qw : (i + 1) * qw]) for i in range(an.quadros)]))
        self._montar()
        rng = np.random.default_rng(cfg.semente + 7)
        self.chiado = []
        for _ in range(3):
            g = (rng.integers(0, 4, (cfg.h // c, cfg.w // c)) * 40 + 30).astype(np.uint8)
            q = np.stack([g, g, g, np.full_like(g, 255)], -1)
            self.chiado.append(self._moldura(_px(q, c)))
        self.prontos: dict[tuple, QImage] = {}

    def _na_tela(self, q: np.ndarray) -> np.ndarray:
        """O quadro do anúncio no meio da tela (fundo escuro), com varredura e moldura."""
        cfg, c = self.cfg, self.cfg.celula
        tela = np.zeros((cfg.h, cfg.w, 4), np.uint8)
        tela[...] = (14, 8, 10, 255)
        h, w = min(q.shape[0], cfg.h), min(q.shape[1], cfg.w)
        y0, x0 = (cfg.h - h) // 2 // c * c, (cfg.w - w) // 2 // c * c
        src = q[:h, :w].astype(np.float32)
        dst = tela[y0 : y0 + h, x0 : x0 + w].astype(np.float32)
        dst[..., :3] = src[..., :3] + dst[..., :3] * (1 - src[..., 3:4] / 255)
        tela[y0 : y0 + h, x0 : x0 + w] = dst.astype(np.uint8)
        return self._moldura(tela)

    def _moldura(self, tela: np.ndarray) -> np.ndarray:
        c = self.cfg.celula
        out = tela.copy()
        for y in range(0, out.shape[0] // c, 3):  # uma linha de célula a cada três, mais escura
            out[y * c : (y + 1) * c, :, :3] = (out[y * c : (y + 1) * c, :, :3] * 0.78).astype(np.uint8)
        for fat in (out[:c], out[-c:], out[:, :c], out[:, -c:]):
            fat[...] = (40, 30, 34, 255)
        for ys in (slice(0, c), slice(out.shape[0] - c, None)):
            for xs in (slice(0, c), slice(out.shape[1] - c, None)):
                out[ys, xs] = (235, 230, 60, 255)  # LED ciano nos cantos (BGRA)
        return out

    def _montar(self) -> None:
        self.lista = self.fixos
        self.ads = [q for _, q in self.lista]
        self.duracoes = [an.duracao or self.cfg.troca for an, _ in self.lista]
        self.ciclo = sum(self.duracoes)
        self.bytes = sum(f.nbytes for q in self.ads for f in q)
        self.prontos = {}

    def qual(self, t: float) -> tuple[int, float, int]:
        """(anúncio, s dentro dele, volta do ciclo)."""
        volta, r = divmod(t, self.ciclo)
        for i, d in enumerate(self.duracoes):
            if r < d:
                return i, r, int(volta)
            r -= d
        return len(self.duracoes) - 1, 0.0, int(volta)  # pragma: no cover

    def _img(self, chave: tuple, a: np.ndarray) -> QImage:
        img = self.prontos.get(chave)
        if img is None:
            if len(self.prontos) > 96:
                self.prontos.clear()
            img = self.prontos[chave] = _qimg(a)
        return img

    def pose(self, t: float) -> Pose:
        cfg = self.cfg
        i, s, volta = self.qual(t)
        an = self.lista[i][0]
        q = int(s * an.fps) % len(self.ads[i])
        ent = self.entrada(self.ads[i][q], t)
        if ent is not None:  # a tela liga
            return Pose(("telao", "liga", ent[1]), [(_qimg(ent[0]), cfg.x, cfg.y, 1.0)])
        if s < self.TROCA_S and (volta or i):  # a troca: chiado, depois o clarão do novo ("tcham")
            passo = int(s / self.TROCA_S * 6)
            if passo < 4:
                img = self._img(("chiado", passo % 3), self.chiado[passo % 3])
            else:
                img = self._img(("clarao", i, passo), _mais(self.ads[i][0], 0.7 if passo == 4 else 0.3))
            return Pose(("telao", i, "troca", passo), [(img, cfg.x, cfg.y, 1.0)])
        return Pose(("telao", i, q), [(self._img(("ad", i, q), self.ads[i][q]), cfg.x, cfg.y, 1.0)])


# ---------------------------------------------------------------- a coluna (holograma vertical)


def holografar(a: np.ndarray, c: int, levels: int = 6) -> np.ndarray:
    """Uma imagem (px, BGRA premultiplicado, na grade) com cara de holograma de propaganda: cores em poucos
    degraus e mais vivas, linhas de varredura (uma linha de célula a cada três mais fraca), as bordas de
    cima e de baixo se desfazendo e um fio claro nas laterais."""
    g = _celulas(a, c).astype(np.float32)
    al = g[..., 3:4] / 255
    cor = np.where(al > 0, g[..., :3] / np.maximum(al, 1e-3), 0)
    lum = cor.mean(-1, keepdims=True)
    cor = np.clip(lum + (cor - lum) * 1.35, 0, 255)  # mais viva
    cor = np.round(cor / 255 * (levels - 1)) / (levels - 1) * 255
    h, w = g.shape[:2]
    brilho = cor.max(-1, keepdims=True) / 255  # o escuro some mais: o céu aparece por trás do holograma
    alfa = (0.4 + 0.52 * brilho) * (al > 0)
    alfa[::3] *= 0.62
    for i in range(min(3, h // 4)):  # as pontas se desfazem em degraus
        alfa[i] *= (i + 1) / 4
        alfa[h - 1 - i] *= (i + 1) / 4
    borda = np.zeros((h, w, 1), np.float32)
    borda[:, :1] = borda[:, -1:] = 1
    cor = cor + borda * (255 - cor) * 0.45
    out = np.concatenate([cor * alfa, alfa * 255], -1).clip(0, 255).astype(np.uint8)
    return _px(out, c)


def pasta_capturas(jogo: int, raizes: list[Path] | None = None) -> Path | None:
    """Onde a Steam guarda as capturas de tela do ``jogo``, descoberto agora (nunca gravado nem
    registrado): ``<raiz>/userdata/<conta>/760/remote/<jogo>/screenshots`` em cada raiz da Steam (a nativa
    e a do Flatpak; ``MAGI_STEAM_DIR`` por cima). Com mais de uma conta, a que tem mais capturas."""
    import os

    if raizes is None:
        env = os.environ.get("MAGI_STEAM_DIR")
        casa = Path.home()
        raizes = [Path(env).expanduser()] if env else [
            casa / ".local/share/Steam", casa / ".steam/steam",
            casa / ".var/app/com.valvesoftware.Steam/.local/share/Steam"]
    melhor, n = None, 0
    for raiz in raizes:
        for pasta in raiz.glob(f"userdata/*/760/remote/{int(jogo)}/screenshots"):
            k = sum(1 for _ in pasta.glob("*.jpg"))
            if k > n:
                melhor, n = pasta, k
    return melhor


def listar_capturas(pasta: Path, quantas: int) -> list[Path]:
    """As ``quantas`` capturas mais novas que abrem (os nomes da Steam começam pela data; só o cabeçalho é
    lido aqui)."""
    from PySide6.QtGui import QImageReader

    out = []
    for arq in sorted(pasta.glob("*.jpg"), reverse=True):
        if len(out) >= quantas:
            break
        tam = QImageReader(str(arq)).size()
        if tam.isValid() and tam.width() > 0 and tam.height() > 0:
            out.append(arq)
    return out


def recorte_retrato(caminho: Path, w_cel: int, h_cel: int, c: int) -> np.ndarray | None:
    """Uma captura decodificada já pequena (o JPEG reduz na hora) e recortada em pé no lugar mais vivo
    (saturação e contraste, puxando para o meio): ``(h_cel·c, w_cel·c)`` px na grade. ``None`` se não abre."""
    from PySide6.QtGui import QImageReader

    r = QImageReader(str(caminho))
    tam = r.size()
    if not tam.isValid() or tam.height() <= 0:
        return None
    alt = h_cel
    larg = max(w_cel, round(tam.width() * alt / tam.height()))
    r.setScaledSize(QSize(larg, alt))
    img = r.read()
    if img.isNull():
        return None
    a = _np(img).astype(np.float32)
    mx, mn = a[..., :3].max(-1), a[..., :3].min(-1)
    vivo = (mx - mn) + 0.5 * np.abs(mx - np.median(mx))
    soma = np.convolve(vivo.sum(0), np.ones(w_cel), mode="valid")
    meio = (len(soma) - 1) / 2
    peso = 1 - 0.5 * np.abs(np.arange(len(soma)) - meio) / max(1.0, meio)
    x0 = int(np.argmax(soma * peso))
    corte = np.ascontiguousarray(a[:, x0:x0 + w_cel].astype(np.uint8))
    corte[..., 3] = 255
    return _px(corte, c)


class Coluna(Camada):
    """O holograma vertical de propaganda: uma faixa alta e estreita que fura o céu, translúcida, com a
    varredura subindo, um piscar de vez em quando e, na troca, a imagem nova subindo em degraus com um
    clarão no fim ("tcham"). Com ``fonte = "capturas"``, as imagens são capturas de tela do jogo
    (``pasta_capturas``), decodificadas uma de cada vez, pequenas, noutra thread; com ``pilha`` > 1, a
    coluna mostra ``pilha`` capturas, uma em cima da outra (cada troca sobe a pilha: sai a de cima, entra uma
    por baixo). Quem escolhe as capturas e a hora de cada troca é a ``Roda`` do jogo, que as colunas dele
    dividem. Sem capturas, a coluna volta para os anúncios dela (se tiver)."""

    TROCA_S = 0.9
    PRONTOS_BYTES = 4 * 1024 * 1024
    VAO = 2  # células vazias entre duas capturas empilhadas

    def __init__(self, cfg: Animado, pasta: Path, capturas: Path | None = None) -> None:
        super().__init__(cfg, pasta)
        self.imgs: list[np.ndarray] = []
        self.arquivos_capturas: list[Path] = []
        self.roda: Roda | None = None
        self._j = 0
        if cfg.fonte == "capturas":
            raiz = capturas if capturas is not None else pasta_capturas(cfg.jogo)
            self.arquivos_capturas = listar_capturas(raiz, cfg.capturas) if raiz is not None else []
            if not self.arquivos_capturas:
                if not cfg.anuncios:
                    raise ValueError("sem capturas do jogo")
                log.info("coluna %s: sem capturas do jogo, volta para os anúncios", cfg.nome)
        if self.arquivos_capturas:
            log.info("coluna %s: %d capturas na roda", cfg.nome, len(self.arquivos_capturas))
            from concurrent.futures import ThreadPoolExecutor

            self._exe = ThreadPoolExecutor(max_workers=1, thread_name_prefix="magi-capturas")
            self._prontas: dict[int, np.ndarray] = {}
            self._pedidos: set[int] = set()
            self._ruins: set[int] = set()
            self.n = len(self.arquivos_capturas)
            self._atual = 0  # a troca que está na tela (a da vez pode não ter chegado)
            self._antes: np.ndarray | None = None
            self._tela: np.ndarray | None = None
        else:
            for an in cfg.anuncios:
                a = self._abrir(an.arquivo)
                self.imgs.append(self._ajustar(a))
            self.bytes += sum(i.nbytes for i in self.imgs)
            self.n = len(self.imgs)
            self.base = cfg.semente % self.n
        # a coluna dos anúncios troca na sua hora (não todas juntas), sem uma troca antes da primeira
        self.atraso = _hash01(cfg.nome, "atraso") * cfg.troca * 0.8
        self.prontos: dict[tuple, QImage] = {}
        # os quadros prontos (varredura, troca) até ~``PRONTOS_BYTES``: uma coluna alta tem quadros grandes
        self.max_prontos = max(8, self.PRONTOS_BYTES // max(1, cfg.w * cfg.h * 4))

    def _ajustar(self, a: np.ndarray) -> np.ndarray:
        """A arte no tamanho da coluna (corta o que sobra, centralizado) e com cara de holograma."""
        cfg, c = self.cfg, self.cfg.celula
        h, w = min(a.shape[0], cfg.h), min(a.shape[1], cfg.w)
        y0, x0 = (a.shape[0] - h) // 2 // c * c, (a.shape[1] - w) // 2 // c * c
        out = np.zeros((cfg.h, cfg.w, 4), np.uint8)
        oy, ox = (cfg.h - h) // 2 // c * c, (cfg.w - w) // 2 // c * c
        out[oy:oy + h, ox:ox + w] = a[y0:y0 + h, x0:x0 + w]
        return holografar(out, c)

    def _alturas(self) -> tuple[int, int]:
        """(a altura de uma captura, o passo entre duas), em células."""
        cfg = self.cfg
        k = max(1, min(cfg.pilha, self.n))
        h = cfg.h // cfg.celula
        seg = (h - (k - 1) * self.VAO) // k
        return max(3, seg), max(3, seg) + self.VAO

    # ------------------------------------------------------------ as capturas (com a roda)

    def _na_roda(self) -> Roda:
        if self.roda is None:  # sozinha (sem o ``Animados``): uma roda só dela
            Roda([self])
        return self.roda

    def entrou_na_roda(self) -> None:
        """A roda já disse o que fica à vista: a primeira pilha na hora (a que não abre fica vazia) e a
        próxima noutra thread."""
        for i in self.roda.vis(self._j, 0):
            self._pedir(i, esperar=True)
        for i in self.roda.vis(self._j, 1):
            self._pedir(i)

    def _da_vez(self, k: int) -> tuple[int, ...]:
        """As capturas à vista depois da troca ``k`` (de cima para baixo)."""
        return self._na_roda().vis(self._j, k)

    def _montar_tela(self, k: int) -> np.ndarray:
        """A coluna com as capturas da vez empilhadas (as que faltam ficam vazias) e com cara de holograma."""
        cfg, c = self.cfg, self.cfg.celula
        seg, passo = self._alturas()
        out = np.zeros((cfg.h, cfg.w, 4), np.uint8)
        for n, i in enumerate(self._da_vez(k)):
            a = self._prontas.get(i)
            if a is not None:
                y0 = n * passo * c
                alt = min(a.shape[0], cfg.h - y0)
                out[y0:y0 + alt, :a.shape[1]] = a[:alt, :cfg.w]
        return holografar(out, c)

    def _pedir(self, i: int, esperar: bool = False) -> None:
        """Decodifica a captura ``i`` na thread das capturas (uma vez só, não a cada quadro)."""
        if i in self._prontas or i in self._pedidos or i in self._ruins:
            return
        cfg, c = self.cfg, self.cfg.celula
        seg = self._alturas()[0]
        arq = self.arquivos_capturas[i]

        def fazer():
            return recorte_retrato(arq, cfg.w // c, seg, c)

        self._pedidos.add(i)
        fut = self._exe.submit(fazer)
        if esperar:
            self._chegou(i, fut)
        else:
            fut.add_done_callback(lambda f, i=i: self._chegou(i, f))

    def _chegou(self, i: int, f) -> None:
        try:
            r = f.result()
        except Exception:  # noqa: BLE001 - uma captura ruim só fica de fora
            r = None
        if r is not None:
            self._prontas[i] = r
        else:
            self._ruins.add(i)
            if self.roda is not None:
                self.roda.ruins.add(i)
        self._pedidos.discard(i)

    def imagem(self, k: int) -> np.ndarray:
        """A imagem da troca ``k``. Nos anúncios, a arte da vez. Nas capturas: se as da vez ainda não
        chegaram, fica a que está na tela; na memória só ficam as da tela e as da próxima troca."""
        if not self.arquivos_capturas:
            return self.imgs[(k + self.base) % self.n]
        pronta = lambda i: i in self._prontas or i in self._ruins  # noqa: E731
        if k != self._atual and all(pronta(i) for i in self._da_vez(k)):
            self._antes, self._atual, self._tela = self._tela, k, None
        if self._tela is None:
            self._tela = self._montar_tela(self._atual)
        quer = set(self._da_vez(self._atual)) | set(self._da_vez(k)) | set(self._da_vez(k + 1))
        for i in list(self._prontas):
            if i not in quer:
                self._prontas.pop(i, None)
        for i in quer:
            self._pedir(i)
        self._contar()
        return self._tela

    def _contar(self) -> None:
        """A memória: as imagens decodificadas mais os quadros prontos (a varredura, a troca)."""
        fonte = list(self._prontas.values()) if self.arquivos_capturas else self.imgs
        if self.arquivos_capturas:
            fonte += [a for a in (self._tela, self._antes) if a is not None]
        self.bytes = sum(v.nbytes for v in fonte) + sum(q.sizeInBytes() for q in self.prontos.values())

    def qual(self, t: float) -> tuple[int, float]:
        """(o número da troca, s desde ela). Nas capturas, quem diz é a roda."""
        if self.arquivos_capturas:
            return self._na_roda().qual(self._j, t)
        u = t - self.atraso  # a primeira fica um pouco mais (com a entrada); depois, uma a cada ``troca``
        if u < self.cfg.troca:
            return 0, t
        k, s = divmod(u, self.cfg.troca)
        return int(k), s

    def _img(self, chave: tuple, fazer) -> QImage:
        img = self.prontos.get(chave)
        if img is None:
            if len(self.prontos) >= self.max_prontos:
                self.prontos.clear()
            img = self.prontos[chave] = _qimg(fazer())
            self._contar()
        return img

    def pose(self, t: float) -> Pose:
        cfg, c = self.cfg, self.cfg.celula
        k, s = self.qual(t)
        a = self.imagem(k)
        i = self._atual if self.arquivos_capturas else (k + self.base) % self.n  # o que está na tela
        op = cfg.opacidade
        if _hash01(cfg.nome, "pisca", int(t * 2)) < 0.03:  # o piscar: meio segundo mais fraco, às vezes
            op *= 0.55
        ent = self.entrada(a, t)
        if ent is not None:
            return Pose(("coluna", "liga", ent[1]), [(_qimg(ent[0]), cfg.x, cfg.y, op)])
        h = cfg.h // c
        if k and s < self.TROCA_S:  # a troca: a nova sobe em degraus sobre a velha, com o fio claro
            if self.arquivos_capturas:
                velha = self._antes if self._antes is not None else a
            else:
                velha = self.imgs[(i - 1) % self.n]
            linha = h - int(_suave(s / (self.TROCA_S - 0.15)) * (h + 1))
            if linha <= 0:
                return Pose(("coluna", k, "clarao"), [(self._img(("clarao", k), lambda: _mais(a, 0.6)), cfg.x,
                                                       cfg.y, op)])
            linha -= linha % 2  # anda de duas em duas linhas: menos quadros diferentes

            def mistura():
                out = velha.copy()
                out[linha * c:] = a[linha * c:]
                fio = slice(linha * c, min(h, linha + 1) * c)
                out[fio] = _mais(out[fio], 0.9)
                return out

            img = self._img(("troca", k, linha), mistura)
            return Pose(("coluna", k, "troca", linha), [(img, cfg.x, cfg.y, op)])
        passo = int(t * cfg.fps) % (h + 8)  # a varredura sobe pela coluna
        yv = h - 1 - passo

        def com_varredura():
            if not 0 <= yv < h:
                return a
            out = a.copy()
            out[yv * c:(yv + 1) * c] = _mais(out[yv * c:(yv + 1) * c], 0.5)
            return out

        return Pose(("coluna", i, yv, op), [(self._img(("v", i, yv), com_varredura), cfg.x, cfg.y, op)])

    def fechar(self) -> None:
        if hasattr(self, "_exe"):
            self._exe.shutdown(wait=False, cancel_futures=True)


class Roda:
    """As capturas de um jogo divididas entre as colunas dele (as do tema, na ordem dele):

    - **nunca a mesma em duas colunas ao mesmo tempo**: na troca, a coluna tira a próxima da ordem dela que
      não está à vista em nenhuma coluna (nem nela);
    - **cada coluna na sua ordem**: uma permutação das capturas, sorteada pelo nome e pela semente dela;
    - **trocas defasadas**: a primeira troca da coluna ``j`` de ``N`` é em ``troca·(1 + j/N)`` (com a mesma
      ``troca``, uma coluna troca a cada ``troca/N`` s) e nunca duas a menos de ``SEPARA_S`` s.

    Determinística: o mesmo tema dá sempre a mesma sequência. Guarda o histórico de cada coluna, uma entrada
    por troca (o relógio pode voltar, numa prévia)."""

    SEPARA_S = 3.0

    def __init__(self, colunas: list[Coluna]) -> None:
        self.colunas = colunas
        arquivos = max((c.arquivos_capturas for c in colunas), key=len)
        n = len(arquivos)
        self.ruins: set[int] = set()
        self.ordens: list[list[int]] = []
        for j, c in enumerate(colunas):
            c.roda, c._j = self, j
            c.arquivos_capturas, c.n = arquivos, n
            rng = np.random.default_rng(int(_hash01(c.cfg.nome, c.cfg.semente, "ordem") * 2**32))
            self.ordens.append([int(i) for i in rng.permutation(n)])
        self._cursor = [0] * len(colunas)
        self.hist: list[list[tuple[float, tuple[int, ...]]]] = [[] for _ in colunas]
        vistas: set[int] = set()
        for j, c in enumerate(colunas):
            vis = self._tirar(j, max(1, c.cfg.pilha), vistas)
            vistas |= set(vis)
            self.hist[j].append((0.0, tuple(vis)))
        self._prox = [c.cfg.troca * (1 + j / len(colunas)) for j, c in enumerate(colunas)]
        self._ultima = -math.inf
        for c in list(colunas):
            c.entrou_na_roda()

    def _tirar(self, j: int, quantas: int, fora: set[int]) -> list[int]:
        """As ``quantas`` próximas da ordem da coluna ``j`` que não estão em ``fora`` (nem são ruins)."""
        ordem, out = self.ordens[j], []
        for _ in range(len(ordem)):
            if len(out) >= quantas:
                break
            i = ordem[self._cursor[j] % len(ordem)]
            self._cursor[j] += 1
            if i not in fora and i not in self.ruins and i not in out:
                out.append(i)
        return out

    def _vez(self) -> tuple[float, int]:
        ini, _, j = min((max(p, self._ultima + self.SEPARA_S), p, j) for j, p in enumerate(self._prox))
        return ini, j

    def _trocar(self) -> None:
        """A próxima troca (de quem for a vez)."""
        t, j = self._vez()
        vis = self.hist[j][-1][1]
        fora = set(vis).union(*(h[-1][1] for i, h in enumerate(self.hist) if i != j))
        novo = self._tirar(j, 1, fora)
        self.hist[j].append((t, vis[1:] + tuple(novo) if novo else vis))
        self._ultima, self._prox[j] = t, t + self.colunas[j].cfg.troca

    def qual(self, j: int, t: float) -> tuple[int, float]:
        """(o número da troca da coluna ``j`` na hora ``t``, s desde ela; na primeira, ``t``)."""
        while self._vez()[0] <= t:
            self._trocar()
        k = bisect.bisect_right(self.hist[j], (t, (math.inf,))) - 1
        return k, (t - self.hist[j][k][0]) if k else t

    def vis(self, j: int, k: int) -> tuple[int, ...]:
        """As capturas à vista na coluna ``j`` depois da troca ``k``."""
        while len(self.hist[j]) <= k:
            self._trocar()
        return self.hist[j][k][1]

    def trocas(self, ate: float) -> list[tuple[float, int]]:
        """(hora, coluna) de todas as trocas até ``ate`` s (para conferir e para a prévia)."""
        self.qual(0, ate)
        return sorted((t, j) for j, h in enumerate(self.hist) for t, _ in h[1:] if t <= ate)


CLASSES = {"nadar": Nadar, "voo": Voo, "telao": Telao, "coluna": Coluna}


def ligar_grupos(camadas: list[Camada]) -> None:
    """Liga quem divide alguma coisa: os voos da mesma ``agenda`` (uma ``Agenda``) e as colunas de capturas
    do mesmo jogo (uma ``Roda``), na ordem do tema."""
    agendas: dict[str, list[Voo]] = {}
    rodas: dict[int, list[Coluna]] = {}
    for c in camadas:
        if isinstance(c, Voo) and c.cfg.agenda:
            agendas.setdefault(c.cfg.agenda, []).append(c)
        elif isinstance(c, Coluna) and c.arquivos_capturas:
            rodas.setdefault(c.cfg.jogo, []).append(c)
    for voos in agendas.values():
        Agenda(voos)
    for colunas in rodas.values():
        Roda(colunas)


def carregar(cfg: Animado, pasta: Path) -> Camada | None:
    try:
        return CLASSES[cfg.tipo](cfg, pasta)
    except (OSError, ValueError, IndexError, ZeroDivisionError) as e:
        log.warning("animado %s não carregou (%s): fica de fora", cfg.nome, e)
        return None


# ---------------------------------------------------------------- o conjunto, na tela


def _juntar(rs: list[QRect]) -> list[QRect]:
    """Junta os que se tocam (menos repinturas)."""
    out: list[QRect] = []
    for r in rs:
        for i, o in enumerate(out):
            if o.intersects(r):
                out[i] = o.united(r)
                break
        else:
            out.append(r)
    return out


class Animados:
    """As camadas de um tema, com o relógio delas, os sujos e a pintura por região.

    A tela liga ``fundo_px(tam)`` (o céu com os planos), ``quarto_px(tam)`` (``(pixmap, borda)``: o quarto
    com a borda estendida), ``perto_px(tam)`` (só o plano perto, ou ``None``) e ``desl()`` (o deslocamento
    do ambiente, px do dispositivo); ``fracao`` é quanto o céu anda a mais. ``k`` = dispositivo / QHD."""

    def __init__(self, camadas: list[Camada], fracao: float = 3.6) -> None:
        self.camadas = camadas
        self.fracao = fracao
        self.relogio = 0.0  # s de animação: só anda quando não está quieto
        self._ultimo: float | None = None
        self.poses: list[Pose] = [VAZIA] * len(camadas)
        self.pintadas: list[QRect] = [QRect()] * len(camadas)
        self._escalas: dict[tuple, QImage] = {}
        self.desl = lambda: (0, 0)
        self.fundo_px = lambda tam: None
        self.quarto_px = lambda tam: (None, 0)
        self.perto_px = lambda tam: None
        self.k = 1.0

    @classmethod
    def do_tema(cls, animados: tuple[Animado, ...], pasta: Path | None, conferencia: dict | None,
                fracao: float = 3.6) -> Animados:
        if not animados or pasta is None:
            return cls([], fracao)
        camadas = [c for c in (carregar(a, pasta) for a in aprovados(animados, pasta, conferencia)) if c]
        ligar_grupos(camadas)
        total = sum(c.bytes for c in camadas)
        if total > MAX_BYTES:
            log.warning("animados passam do teto (%d MB > %d MB): ficam de fora", total >> 20,
                        MAX_BYTES >> 20)
            for c in camadas:
                c.fechar()
            camadas = []
        return cls(camadas, fracao)

    @property
    def bytes(self) -> int:
        return sum(c.bytes for c in self.camadas)

    def fechar(self) -> None:
        for c in self.camadas:
            c.fechar()

    def __bool__(self) -> bool:
        return bool(self.camadas)

    def _ceu(self) -> tuple[int, int]:
        dx, dy = self.desl()
        return round(dx * self.fracao), round(dy * self.fracao)

    def _origem(self, plano: str) -> tuple[int, int]:
        """Onde fica o (0, 0) da QHD no dispositivo: o do céu (com o parallax) ou, no ``frente``, o do
        quarto."""
        return self.desl() if plano == "frente" else self._ceu()

    def _no_disp(self, r: QRect, plano: str = "perto") -> QRect:
        if r.isEmpty():
            return QRect()
        ox, oy = self._origem(plano)
        k = self.k
        x0, y0 = math.floor(r.x() * k), math.floor(r.y() * k)
        x1, y1 = math.ceil((r.x() + r.width()) * k), math.ceil((r.y() + r.height()) * k)
        return QRect(x0 + ox, y0 + oy, x1 - x0, y1 - y0)

    def tick(self, mono: float, quieto: bool = False) -> tuple[list[QRect], float]:
        """Avança o relógio (parado quando ``quieto``): os retângulos do dispositivo a repintar e o próximo
        prazo (em ``mono``)."""
        if self._ultimo is not None and not quieto:
            self.relogio += max(0.0, min(0.5, mono - self._ultimo))  # um soluço não pula a animação
        self._ultimo = mono
        if quieto or not self.camadas:
            return [], math.inf
        t, sujos, prazo = self.relogio, [], math.inf
        for n, c in enumerate(self.camadas):
            p = c.pose(t)
            if p.chave != self.poses[n].chave:
                novo = self._no_disp(p.caixa(), c.cfg.plano)
                sujos += [r for r in (self.pintadas[n], novo) if not r.isEmpty()]
                self.poses[n], self.pintadas[n] = p, novo
            prazo = min(prazo, mono + max(0.0, c.prazo(t) - t))
        return _juntar(sujos), prazo

    def caixas(self) -> list[QRect]:
        """Onde estão pintadas agora (px do dispositivo)."""
        return [r for r in self.pintadas if not r.isEmpty()]

    def refazer(self) -> list[QRect]:
        """Depois de mudar o deslocamento ou o tamanho: as caixas de novo (a tela repinta tudo)."""
        self.pintadas = [self._no_disp(p.caixa(), c.cfg.plano)
                         for p, c in zip(self.poses, self.camadas, strict=True)]
        return [r for r in self.pintadas if not r.isEmpty()]

    def _escalada(self, img: QImage) -> QImage:
        if self.k == 1.0:
            return img
        chave = (img.cacheKey(), self.k)
        out = self._escalas.get(chave)
        if out is None:
            if len(self._escalas) > 256:
                self._escalas.clear()
            out = self._escalas[chave] = img.scaled(
                max(1, round(img.width() * self.k)), max(1, round(img.height() * self.k)),
                Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
        return out

    def _por(self, p: QPainter, img: QImage, x: int, y: int, ox: int, oy: int) -> None:
        p.drawImage(QPoint(math.floor(x * self.k) + ox, math.floor(y * self.k) + oy), self._escalada(img))

    def pintar(self, p: QPainter, dev: QRect, tam: QSize) -> bool:
        """Repinta, dentro de ``dev`` (px do dispositivo, painter sem transformação), o céu, as camadas e o
        quarto onde há camada; as do ``frente`` vão por cima do quarto. False = não havia nada
        aqui."""
        alvo = [r.intersected(dev) for r in self.pintadas if r.intersects(dev)]
        if not alvo:
            return False
        area = alvo[0]
        for r in alvo[1:]:
            area = area.united(r)
        dx, dy = self.desl()
        ox, oy = self._ceu()
        p.save()
        p.setClipRect(area)
        ceu = self.fundo_px(tam)
        if ceu is not None:
            p.drawPixmap(QPoint(ox, oy), ceu)
        longe = any(c.cfg.plano == "longe" and self.pintadas[n].intersects(area)
                    for n, c in enumerate(self.camadas))
        def camadas_do(plano: str, ox: int, oy: int) -> None:
            for n, c in enumerate(self.camadas):
                if c.cfg.plano == plano and self.pintadas[n].intersects(area):
                    for img, x, y, op in self.poses[n].desenhos:
                        p.setOpacity(op)
                        self._por(p, img, x, y, ox, oy)
                    p.setOpacity(1.0)

        for plano in ATRAS:
            if plano == "perto" and longe and (perto := self.perto_px(tam)) is not None:
                p.drawPixmap(QPoint(ox, oy), perto)  # o plano perto tampa o que está no longe
            camadas_do(plano, ox, oy)
        quarto, b = self.quarto_px(tam)
        if quarto is not None:
            p.drawPixmap(QPoint(dx - b, dy), quarto)
        camadas_do("frente", dx, dy)  # dentro do apartamento: por cima do quarto, andando com ele
        p.restore()
        return True


# ---------------------------------------------------------------- na GPU (2026-12-10)


class NaGpu:
    """Os animados dentro da luz na GPU: o shader pinta o céu parado, então eles entram como um elemento do
    palco (``palco.Elemento``), que a luz põe na camada ``vivo`` (``paint_gpu``: luz própria, a noite não os
    apaga) e quem vem depois dele no palco (ela, os pets, a lareira) tampa.

    Cada camada vai recortada pela estrutura (o que é opaco nela fica na frente); as do ``longe``, também
    pelo plano perto; as do ``frente``, sem recorte. Fica em px QHD; a câmera da GPU anda com cada plano na
    profundidade dele (o céu do shader anda assim) e a estrutura fica parada.

    ``animados()``: as ``Animados`` da tela agora (o relógio anda lá); ``ligada()``: a luz na GPU existe;
    ``frentes()``: (estrutura, plano perto) em px QHD, ``None`` o que falta; ``camera(mono)``: o deslocamento
    de cada plano agora (px QHD, ``{plano: (dx, dy)}``; sem a chave, parado). Na pintura de sempre (CPU) não
    pinta nada: lá é a ``Animados.pintar`` quem pinta."""

    plano = "ambiente"
    camada = "fundo"
    holograma = True

    def __init__(self, animados, ligada, frentes, camera=None) -> None:
        self.nome = "animados:gpu"
        self.animados, self.ligada, self.frentes = animados, ligada, frentes
        self.camera = camera or (lambda mono: {})
        self._s: dict[str, tuple[int, int]] = {}   # o deslocamento de cada plano neste quadro
        self.palco = None
        self.removido = False
        self._visto: tuple | None = None
        self._caixas: list[QRect] = []
        self._antes: list[QRect] = []
        self._prontas: dict[tuple, QImage] = {}   # o recorte de cada pose (uma vez por quadro, não por região)

    def _poses(self) -> list[tuple[Camada, Pose]]:
        a = self.animados()
        if not a or not self.ligada():
            return []
        return [(c, p) for c, p in zip(a.camadas, a.poses, strict=False) if p.desenhos]

    # ---- palco.Elemento

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        poses = self._poses()
        self._s = self.camera(mono) if poses else {}
        visto = (tuple((id(c), p.chave) for c, p in poses), tuple(sorted(self._s.items())))
        mudou = visto != self._visto
        if mudou:
            self._visto = visto
            self._antes, self._caixas = self._caixas, [self._caixa(c, p) for c, p in poses]
        return mudou, mono + 1.0   # o prazo é o das ``Animados`` (a tela)

    def _caixa(self, c: Camada, pose: Pose) -> QRect:
        """A caixa da pose onde a câmera a põe agora (px QHD)."""
        return pose.caixa().translated(*self._s.get(c.cfg.plano, (0, 0)))

    def rects(self) -> list:
        return [self._base(r) for r in self._caixas + self._antes if not r.isEmpty()]

    @staticmethod
    def _base(r: QRect):
        from PySide6.QtCore import QRectF

        from . import santuario_pontos as sp

        return QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height()))

    def paint(self, p: QPainter, mono: float, sky, **_) -> None:
        """Na pintura de sempre, nada (a tela pinta as ``Animados`` entre o céu e o quarto)."""

    def paint_gpu(self, p: QPainter) -> bool:
        """Na camada ``vivo`` da luz (painter na base 1920): cada camada no quadro de agora, recortada. False:
        nada aqui (o recorte do painter não toca nenhuma)."""
        from . import santuario_pontos as sp

        janela = p.clipBoundingRect()   # base 1920
        poses = [(c, pose) for c, pose in self._poses()
                 if not janela.isValid() or janela.intersects(self._base(self._caixa(c, pose)))]
        # de trás para a frente, como a ``Animados.pintar``: o longe, o perto, o vidro e o frente (o AV e o
        # táxi passam na frente das colunas; a ordem do ``tema.toml`` não é a da profundidade)
        poses.sort(key=lambda cp: PLANOS.index(cp[0].cfg.plano))
        if not poses:
            return False
        est, perto = self.frentes()
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)   # px QHD
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        try:
            prontas = {}
            for c, pose in poses:
                caixa = pose.caixa()
                if caixa.isEmpty():
                    continue
                s = self._s.get(c.cfg.plano, (0, 0))
                sp_ = self._s.get("perto", (0, 0))
                chave = (id(c), pose.chave, id(est), id(perto), s, sp_)
                img = self._prontas.get(chave)
                if img is None:
                    img = self._recortada(c, pose, caixa, est, perto, s, sp_)
                prontas[chave] = img
                p.drawImage(caixa.topLeft() + QPoint(*s), img)
            self._prontas.update(prontas)
            if len(self._prontas) > 4 * len(poses):   # só as do quadro de agora ficam
                self._prontas = prontas
        finally:
            p.restore()
        return True

    @staticmethod
    def _recortada(c: Camada, pose: Pose, caixa: QRect, est: QImage | None, perto: QImage | None,
                   s: tuple[int, int] = (0, 0), sp_: tuple[int, int] = (0, 0)) -> QImage:
        """A pose na caixa dela, sem o que a estrutura (parada) e o plano perto (andando ``sp_``) tampam: ela
        anda ``s``, então a estrutura cai em ``−(caixa + s)`` e o perto em ``sp_ − (caixa + s)``."""
        img = QImage(caixa.size(), ARGB)
        img.fill(0)
        q = QPainter(img)
        for im, x, y, op in pose.desenhos:
            q.setOpacity(op)
            q.drawImage(QPoint(x - caixa.x(), y - caixa.y()), im)
        q.setOpacity(1.0)
        if c.cfg.plano in ATRAS:
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
            o = caixa.topLeft() + QPoint(*s)
            for fr, d in ((est, QPoint(0, 0)), (perto if c.cfg.plano == "longe" else None, QPoint(*sp_))):
                if fr is not None and not fr.isNull():
                    q.drawImage(d - o, fr)
        q.end()
        return img

    def __repr__(self) -> str:
        return "<NaGpu animados>"

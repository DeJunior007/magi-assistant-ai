"""Telas dos computadores do santuário (``specs/santuario-telas``, fase 1: só código; 2026-12-10).

Cada computador do cenário de agora tem uma tela viva (``Tela``); todas andam num elemento só do palco
(``Telas``: plano do ambiente, camada "fundo", então ela e os pets passam na frente). As decisões do Pedro
(``APROVACAO-2026-12-10.md``):

- **D1, com jogo aberto**: as capturas da Steam daquele jogo (``santuario_animados.pasta_capturas``) se
  revezam, uma a cada ``TROCA_S`` (cada tela na sua hora e nunca a mesma nas duas), no px da tela (reduzidas
  com média e realçadas: contraste, as escuras clareadas, cor e nitidez; ``realcar``), tingidas de leve, com
  as linhas de varredura e a faixa clara descendo devagar. Nos jogos de emulador, as capturas do emulador
  (``capturas_emulador``). A troca é um esmaecer em degraus (Bayer 4×4) que termina
  num clarão curto ("tcham"). As capturas são achadas, lidas e reduzidas numa thread (``Capturas``), com um
  cache pequeno; nenhum caminho, appid ou conta vai para o log. Sem captura do jogo: num cenário inteiro (que
  é o do próprio jogo: o Night City, o Lumiose) a tela fica no jeito dela; no quarto, a tela "ativa" no tom do
  gênero (``tom_do``) ou, quando a arte do AI Studio chegar, a folha ``telas/<gênero>.png``
  (``folha_genero``);
- **D2, sem jogo**: fora da rotina do PC, quase apagadas (um brilho fraco e a scanline, ``APAGADA_FPS``); na
  rotina ``pc`` (``estado_pc``: ela no quiosque; o netrunner no Night City) ganham vida e, ao sair dela,
  voltam: as duas trocas em degraus, nunca secas;
- **D3**: o abstrato sai daqui, em pixel art: linhas de "código" subindo como quem digita e o cursor piscando
  (``Linhas``), o gráfico pulsando no 2º monitor do Night City (mais rápido com ela plugada), o terminal
  âmbar da Lumiose; no quiosque é a própria arte que anima (modo ``arte``: o vidro respira, a varredura desce,
  um brilho corre pelo traço do gato e o cursor pisca), sem desenho por cima. O gato piscando é arte
  (fase 2: ``GATO_FOLHA``; sem ela, nada muda).

As telas (``DefTela``) foram medidas na arte (px QHD, o vidro sem a moldura; em 3/4 o vidro é um quadrilátero
inclinado e o conteúdo vai recortado por ele): o quiosque do quarto de sempre (``QUARTO``, só com o
``ambiente.webp``) e as dos cenários inteiros (``TEMAS``, pelo nome da pasta do tema; ficam aqui e não no
``tema.toml``, para não mexer na conferência do tema).

Na GPU o elemento vai na camada ``vivo`` (``holograma`` + ``paint_gpu``, como os animados: brilha por cima da
luz e quem vem depois dele no palco o tampa); na CPU pinta no plano do ambiente (e, num tema com luz, sem o
véu: ``tela_santuario._tem_luz_propria``). Custo: só a caixa de cada tela repinta, no ritmo do estado
(apagada 2 quadros/s; ativa, capturas e trocas até 8/s); com ``graficos_animados = false``, paradas.
"""

from __future__ import annotations

import bisect
import logging
import math
import random
import threading
from collections import OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPainter

from . import santuario
from . import santuario_animados as sa
from . import santuario_pontos as sp
from .acessorio_regra import ACESSORIOS, SAIR_S, Debounce, Info, Jogo, Seletor, _niveis
from .folhas import BAYER4

log = logging.getLogger(__name__)

ARGB = QImage.Format.Format_ARGB32_Premultiplied

CEL = 2  # px QHD por célula: a grade das telas
TROCA_S = 10.0  # uma captura a cada tanto (D1: ~8–12 s)
#: as telas de um cenário trocam em horas diferentes: a ``j``-ésima, ``j × DEFASAGEM_S`` depois
DEFASAGEM_S = 4.0
MAX_CAPTURAS = 24  # as mais novas
CACHE = 8  # capturas reduzidas guardadas (cada uma tem ~2 KB)
#: (2026-12-10, o Pedro: "ficaram bem baixa qualidade") as capturas vão no px da tela, sem degraus de cor: o
#: contraste esticado (``CONTRASTE``: os percentis que viram o preto e o branco), as escuras clareadas, um
#: pouco mais de cor e de nitidez; o tom do monitor só tinge de leve
CONTRASTE = (2.0, 98.5)
SATURACAO = 1.18
NITIDEZ = 0.6
MISTURA_TOM = 0.06
VARREDURA = 0.9  # as linhas de varredura (uma linha de px a cada duas)

TRANS_FPS = 8.0  # o esmaecer e o clarão
ESMAECER_PASSOS = 5
CLARAO = (0.55, 0.25)  # o clarão no fim de quem acende: dois quadros, cada vez mais fraco
APAGADA_FPS = 2.0
APAGADA_BRILHO = 0.07
APAGADA_SCAN = 0.2
SCAN_PAUSA = 6  # células de folga entre duas passagens da scanline
CAPTURAS_FPS = 4.0
#: o passo da digitação (células por segundo): digitando, com ela plugada, ou só por perto
DIGITA_RAPIDO, DIGITA_DEVAGAR = 8.0, 2.5
GRAFICO_RAPIDO, GRAFICO_DEVAGAR = 8.0, 4.0
PISCA_CURSOR = 2.0  # o cursor acende e apaga duas vezes por segundo
FOLHA_FPS = 4.0

#: o tom de cada gênero (os ids do ``acessorio_regra``); os específicos usam a 1ª cor do acessório
TONS: dict[str, str] = {
    "luta": "#ff4a4a", "fps": "#ff6a3d", "party": "#ffb02e", "jrpg": "#ff8ad8", "cartas": "#ffd24a",
    "fazenda": "#9be15d", "sobrevivencia": "#7fd35a", "narrativa": "#e3b8ff", "esporte": "#55f08a",
    "rpg": "#f0c65a", "aventura": "#5ad1ff",
}

#: (fase 2) o gato do quiosque piscando: ``<MAGI_SANTUARIO_DIR>/telas/quiosque-gato.png``, quadros na
#: horizontal do tamanho de ``GATO`` (px QHD, 1:1); o 1º é o gato da arte, os outros tocam numa piscada de
#: tempos em tempos
GATO_FOLHA = "quiosque-gato.png"
GATO = (1665, 776, 43, 40)
GATO_PISCA_S = (4.0, 9.0)
#: os olhos do gato (px dentro de ``GATO``): o brilho do traço passa longe deles, senão acende o olho
#: aberto da arte no meio da piscada
GATO_OLHOS = ((6, 19, 18, 27), (25, 19, 37, 27))
#: (2026-12-10) o quiosque na rotina do PC anima a própria arte (o Pedro achou as colunas de traços
#: malfeitas):
#: um brilho corre pelo traço do gato (``GATO_VOLTA`` passos por volta), o vidro respira e a varredura desce
GATO_VOLTA = 24
GATO_LARGURA = 0.75  # rad: a largura do brilho no traço
#: as capturas dos emuladores (o Lumiose só existe com o Pokémon aberto, no emulador): ``MAGI_EMU_CAPTURAS``
#: por cima (pastas separadas por ``:``)
EMU_CAPTURAS = (".var/app/dev.eden_emu.eden/data/eden/screenshots", ".local/share/eden/screenshots",
                ".local/share/yuzu/screenshots", ".local/share/citron/screenshots", "Imagens/Ryujinx",
                "Pictures/Ryujinx")
EMULADOR = "emulador"  # o "appid" das telas para um jogo de emulador


# ---------------------------------------------------------------- as telas (medidas na arte)


@dataclass(frozen=True)
class DefTela:
    """Uma tela: ``vidro`` = o polígono do vidro (px QHD, nas bordas dos px; medido na arte), ``tom`` = a cor
    das linhas e do brilho, ``fundo`` = a cor com que o vidro acende (vazio: as linhas vão direto sobre a
    arte), ``modo`` = ``codigo`` | ``grafico`` | ``terminal`` | ``arte`` (a arte do vidro anima: o quiosque),
    ``paineis`` = onde as linhas vão (px QHD;
    vazio = a tela toda), ``gato`` = a caixa do gato da arte (o gancho da fase 2)."""

    nome: str
    vidro: tuple[tuple[int, int], ...]
    tom: str
    fundo: str = ""
    modo: str = "codigo"
    paineis: tuple[tuple[int, int, int, int], ...] = ()
    gato: tuple[int, int, int, int] | None = None
    semente: int = 0


#: o quiosque do gato (``santuario_pontos.QUIOSQUE_TELA``): o vidro roxo tem o gato no meio (x 1667–1705,
#: y 777–815); as linhas vão nas duas colunas livres dos lados
QUARTO: tuple[DefTela, ...] = (
    DefTela("quiosque",
            ((1663, 771), (1696, 769), (1724, 769), (1724, 780), (1716, 816), (1705, 822), (1657, 822),
             (1650, 819), (1650, 812), (1659, 776)),
            tom="#e4b4ff", modo="arte", gato=GATO, semente=3),
)

#: os cenários inteiros, pelo nome da pasta do tema (a arte é a ``estrutura-inteira.png``)
TEMAS: dict[str, tuple[DefTela, ...]] = {
    # os dois monitores do netrunner, inclinados (o da esquerda sobe para a direita, o outro desce)
    "night-city": (
        DefTela("netrunner-1", ((1018, 805), (1076, 799), (1076, 836), (1018, 845)),
                tom="#5ff2f2", fundo="#0d4f5e", modo="codigo", semente=11),
        DefTela("netrunner-2", ((1097, 800), (1160, 803), (1160, 841), (1097, 836)),
                tom="#5ff2f2", fundo="#0d4f5e", modo="grafico", semente=12),
    ),
    # o terminal antigo: o reflexo branco da arte (canto de cima à esquerda) fica de fora do vidro
    "lumiose": (
        DefTela("terminal",
                ((1673, 774), (1721, 774), (1723, 778), (1723, 791), (1714, 822), (1650, 822), (1650, 818),
                 (1655, 806), (1660, 804), (1659, 798), (1663, 785), (1672, 779)),
                tom="#ffb43c", modo="terminal", semente=21),
    ),
}


def defs_do_cenario(m) -> tuple[tuple, tuple[DefTela, ...]]:
    """(a chave do cenário, as telas dele) da ``Montagem`` ``m``."""
    if getattr(m, "inteiro", False):
        pasta = getattr(m, "pasta_cenario", None)
        nome = pasta.name if pasta is not None else ""
        return ("inteiro", nome), TEMAS.get(nome, ())
    if getattr(m, "pilha", None) is None:  # o quarto de sempre (o ``ambiente.webp``)
        return ("quarto",), QUARTO
    return ("pecas",), ()


def pasta_telas() -> Path:
    """``<MAGI_SANTUARIO_DIR>/telas`` (irmã de ``temas/`` e ``generos/``): a arte das telas, fora do repo."""
    from . import santuario_pecas as pc

    return pc.pastas_temas()[0].parent / "telas"


def folha_genero(id_: str | None, pasta: Path | None = None) -> Path | None:
    """(fase 2) A folha ``telas/<id>.png`` do gênero (ou específico), se já existe."""
    if not id_ or not id_.replace("-", "").replace("_", "").isalnum():
        return None
    f = (pasta or pasta_telas()) / f"{id_}.png"
    return f if f.is_file() else None


def tom_do(id_: str | None) -> str | None:
    """O tom de um gênero (``TONS``) ou de um específico (a 1ª cor do acessório); ``None`` sem nenhum."""
    if not id_:
        return None
    if id_ in TONS:
        return TONS[id_]
    a = ACESSORIOS.get(id_)
    return next((c for c in (a.cores if a is not None else ()) if c.startswith("#")), None)


# ---------------------------------------------------------------- a rotina do PC dela


def estado_pc(ator) -> str | None:
    """Ela na rotina ``pc`` e no PC: ``"plugada"`` (o netrunner plugado), ``"teclando"`` (digitando no
    quiosque) ou ``"ativa"`` (no PC, sem digitar); ``None`` fora dela (ou ainda andando até lá)."""
    if ator is None or getattr(getattr(ator, "diretor", None), "rotina", None) != "pc":
        return None
    pose = getattr(ator, "_pose", None)
    if pose is not None:
        tag = getattr(getattr(pose, "em", None), "tag", None)
        return "plugada" if tag in ("plugar", "plugada") else "ativa"
    atividade = getattr(ator, "atividade_pc", None)
    if atividade is not None:
        return "teclando" if atividade in ("teclando", "enter") else "ativa"
    geo = getattr(ator, "geo", None)
    ponto = geo.rotinas.get("pc") if geo is not None else None
    lugar = getattr(ator, "lugar", None)
    return "ativa" if lugar is not None and lugar in (ponto, "teclado") else None


# ---------------------------------------------------------------- o jogo aberto → (appid, gênero)


class JogoDasTelas:
    """Os jogos abertos → ``(appid, gênero)`` do mais recente (``atualizar`` a cada ciclo do chip), com o
    mesmo debounce do acessório. ``appid`` só nos da Steam (as capturas); nos de emulador, ``EMULADOR`` (as
    capturas do emulador: o Lumiose é do Pokémon); o gênero é o 1º id do acessório que
    existir (correção → específico → gênero), para o tom."""

    OLHAR_DE_NOVO_S = 10.0

    def __init__(self, loja=None, entrar: float = 5.0, sair: float = SAIR_S) -> None:
        self.loja = loja
        self._ordem = Seletor()
        self.debounce = Debounce(entrar, sair)
        self._generos: dict[tuple, tuple[str | None, float]] = {}

    def _genero(self, jogo: Jogo) -> str | None:
        info: Info | None = None
        correcao = None
        if jogo.appid and self.loja is not None:
            try:
                correcao, info = self.loja.correcao(jogo.appid), self.loja.info(jogo.appid)
            except Exception:  # noqa: BLE001 - loja quebrada: sem gênero
                log.exception("telas: a loja falhou")
        return next((i for i in _niveis(jogo, info, correcao) if i in ACESSORIOS), None)

    def atualizar(self, jogos: Iterable[Jogo], mono: float) -> tuple[str | None, str | None] | None:
        jogos = list(jogos)
        atual = self._ordem.atual(jogos, mono)
        abertos = {j.chave for j in jogos}
        self._generos = {k: v for k, v in self._generos.items() if k in abertos}
        cru = None
        if atual is not None:
            antes = self._generos.get(atual.chave)
            de_novo = antes is not None and mono - antes[1] >= self.OLHAR_DE_NOVO_S
            if antes is None or (antes[0] is None and atual.appid and de_novo):  # a loja pode estar buscando
                self._generos[atual.chave] = (self._genero(atual), mono)
            fonte = atual.appid if atual.fonte == "steam" else EMULADOR if atual.fonte == "emulador" else None
            cru = (fonte, self._generos[atual.chave][0])
        return self.debounce.passo(cru, mono)


# ---------------------------------------------------------------- pixels (float premultiplicado, por célula)


def _rgb(cor: str) -> np.ndarray:
    c = cor.lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def _por(arr: np.ndarray, onde, cor: np.ndarray, a: float) -> None:
    """Pinta ``cor`` com alfa ``a`` por cima de ``arr[onde]`` (premultiplicado)."""
    arr[onde] = np.concatenate([cor * a, [a]]).astype(np.float32) + arr[onde] * (1 - a)


def _clarear(arr: np.ndarray, k: float) -> np.ndarray:
    out = arr.copy()
    out[..., :3] += (out[..., 3:4] - out[..., :3]) * k
    return out


def poligono(pts, x0: int, y0: int, w: int, h: int) -> np.ndarray:
    """O polígono ``pts`` (px, nas bordas dos px) como máscara ``(h, w)`` a partir de ``(x0, y0)``: vale o
    centro de cada px (par-ímpar), sem suavizar."""
    yy, xx = np.mgrid[0:h, 0:w]
    px, py = xx + x0 + 0.5, yy + y0 + 0.5
    dentro = np.zeros((h, w), bool)
    for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1], strict=True):
        cruza = (ya > py) != (yb > py)
        xc = xa + (py - ya) * (xb - xa) / ((yb - ya) or 1e-9)
        dentro ^= cruza & (px < xc)
    return dentro


def reduzir(caminho: Path, w: int, h: int) -> np.ndarray | None:
    """Uma captura no px da tela: lida já pequena (no máximo 4× o tamanho), reduzida com média (sem
    serrilhar), cobrindo ``w × h`` (o que sobra sai pelos lados, no meio) e realçada (``realcar``). ``(h, w,
    3)`` RGB uint8, ou ``None`` se não abre. Roda na thread das capturas."""
    r = QImageReader(str(caminho))
    tam = r.size()
    if not tam.isValid() or tam.width() <= 0 or tam.height() <= 0:
        return None
    k = max(w / tam.width(), h / tam.height())
    sw, sh = max(w, round(tam.width() * k)), max(h, round(tam.height() * k))
    if tam.width() > 4 * sw:
        r.setScaledSize(QSize(4 * sw, round(tam.height() * 4 * sw / tam.width())))
    img = r.read()
    if img.isNull():
        return None
    while img.width() >= 2 * sw:  # metade por vez: cada px final é a média dos de baixo
        img = img.scaled(img.width() // 2, img.height() // 2, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    img = img.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(sh, img.bytesPerLine())
    a = a[:, :3 * sw].reshape(sh, sw, 3)
    x0, y0 = (sw - w) // 2, (sh - h) // 2
    return realcar(a[y0:y0 + h, x0:x0 + w])


def realcar(a: np.ndarray) -> np.ndarray:
    """O contraste esticado (os percentis ``CONTRASTE`` da luminância viram o preto e o branco), a captura
    escura clareada (gama), um pouco mais de cor (``SATURACAO``) e de nitidez (``NITIDEZ``): numa tela de
    70 px, uma captura de jogo à noite (o RDR2) virava uma mancha."""
    c = a.astype(np.float32) / 255
    lum = c @ np.array([0.299, 0.587, 0.114], np.float32)
    lo, hi = np.percentile(lum, CONTRASTE)
    if hi - lo > 0.02:
        c = (c - lo) / (hi - lo)
    c = np.clip(c, 0, 1)
    media = float((c @ np.array([0.299, 0.587, 0.114], np.float32)).mean())
    if media < 0.42:  # escura: o gama abre as sombras sem estourar o claro
        c = c ** max(0.6, math.log(0.42) / math.log(max(media, 0.05)))
    cinza = (c @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
    c = cinza + (c - cinza) * SATURACAO
    if NITIDEZ and min(c.shape[:2]) >= 3:
        pad = np.pad(c, ((1, 1), (1, 1), (0, 0)), mode="edge")
        borr = sum(pad[y:y + c.shape[0], x:x + c.shape[1]] for y in range(3) for x in range(3)) / 9
        c = c + (c - borr) * NITIDEZ
    return (np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8)


def ler_folha(caminho: Path, gw: int, gh: int) -> list[np.ndarray]:
    """(fase 2) A folha de um gênero: quadros na horizontal, cada um ``altura × 4/3`` de largura, levados ao
    px da tela (``gw × gh``: a folha já vem no tamanho da tela, a escala só acerta o resto). Quadros ``(gh, gw,
    4)`` float premultiplicados."""
    img = QImage(str(caminho))
    if img.isNull() or img.height() <= 0:
        return []
    img = img.convertToFormat(ARGB)
    fw = max(1, round(img.height() * 4 / 3))
    out = []
    for i in range(max(1, img.width() // fw)):
        q = img.copy(i * fw, 0, fw, img.height()).scaled(gw, gh, Qt.AspectRatioMode.IgnoreAspectRatio,
                                                          Qt.TransformationMode.SmoothTransformation)
        b = sa._np(q).astype(np.float32) / 255  # BGRA
        out.append(np.ascontiguousarray(b[..., [2, 1, 0, 3]]))
    return out


# ---------------------------------------------------------------- as linhas de "código"


class Linhas:
    """As linhas de um painel (``w × h`` células, uma linha a cada 2): um ciclo de ``N`` linhas sorteadas
    pela semente (recuo, palavras de 1–5 células); ``k`` = células já digitadas. A linha de baixo é a que está
    sendo digitada; quando acaba, todas sobem uma. ``prompt``: o terminal (cada linha começa com o sinal)."""

    N = 48
    ENTER = 2  # células de pausa no fim de cada linha (o enter)

    def __init__(self, w: int, h: int, semente: int, prompt: bool = False) -> None:
        self.w, self.h, self.prompt = w, h, prompt
        rnd = random.Random(semente)
        self.linhas: list[tuple[int, list[tuple[int, int]], int]] = []
        tira = 2 if prompt else 0
        for _ in range(self.N):
            recuo = 0 if prompt or w < 6 else rnd.choice((0, 0, 1, 2, 2, 3))
            larg = max(1, w - recuo - tira)
            comp = rnd.randint(max(1, larg // 3), larg)
            palavras, x = [], 0
            while x < comp:
                n = rnd.randint(1, 5)
                palavras.append((x, min(comp, x + n)))
                x += n + 1
            self.linhas.append((recuo, palavras, comp))
        self.acum = list(np.cumsum([c + self.ENTER for _, _, c in self.linhas]))
        self.total = int(self.acum[-1])

    def onde(self, k: int) -> tuple[int, int]:
        """(a linha que está sendo digitada, quantas células dela)."""
        k %= self.total
        i = bisect.bisect_right(self.acum, k)
        return i, k - (int(self.acum[i - 1]) if i else 0)

    def pintar(self, arr: np.ndarray, x0: int, y0: int, k: int, tom: np.ndarray, cursor: bool) -> None:
        linhas = max(1, (self.h + 1) // 2)
        i, p = self.onde(k)
        destaque = tom + (1 - tom) * 0.5
        tira = 2 if self.prompt else 0
        for r in range(linhas):
            idade = linhas - 1 - r
            j = (i - idade) % self.N
            recuo, palavras, comp = self.linhas[j]
            feito = min(p, comp) if idade == 0 else comp
            y = y0 + 2 * r
            a = 0.95 - 0.5 * idade / max(1, linhas - 1)
            if self.prompt:  # o sinal do terminal
                _por(arr, (y, slice(x0, x0 + 1)), destaque, a)
            for n, (xa, xb) in enumerate(palavras):
                xb = min(xb, feito)
                if xb <= xa:
                    break
                xi = x0 + recuo + tira
                cor, forca = (destaque, 1.0) if n == 0 else (tom, 0.8)  # a 1ª palavra é a "palavra-chave"
                _por(arr, (y, slice(xi + xa, xi + xb)), cor, a * forca)
            if idade == 0 and cursor:
                xc = x0 + recuo + tira + min(feito, comp)
                if xc < x0 + self.w:
                    _por(arr, (y, slice(xc, xc + 1)), destaque, 1.0)


# ---------------------------------------------------------------- uma tela


class Tela:
    """Uma tela (ver o topo do módulo). ``cena`` = o que está nela: ``("nada",)``, ``("apagada",)``,
    ``("ativa", tom)``, ``("captura", i)`` ou ``("folha", id)``; ``trans`` = (de, para, t0) durante uma troca.
    ``tick`` só guarda o quadro da vez (a chave e quem o desenha); ``pintar`` monta a imagem quando a chave
    muda."""

    def __init__(self, d: DefTela, j: int = 0, gato: list[QImage] | None = None,
                 arte: np.ndarray | None = None) -> None:
        self.d, self.j = d, j
        xs, ys = [x for x, _ in d.vidro], [y for _, y in d.vidro]
        self.caixa = QRect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
        w, h = self.caixa.width(), self.caixa.height()
        self.w, self.h = w, h
        self.mascara = poligono(list(d.vidro), self.caixa.x(), self.caixa.y(), w, h)
        self.gw, self.gh = math.ceil(w / CEL), math.ceil(h / CEL)
        self.tom = _rgb(d.tom)
        self.fundo = _rgb(d.fundo) if d.fundo else None
        b = np.tile(BAYER4, (self.gh // 4 + 1, self.gw // 4 + 1))[:self.gh, :self.gw]
        self._bayer = (b.astype(np.float32) + 0.5) / 16
        self._bayer_px = np.repeat(np.repeat(self._bayer, CEL, 0), CEL, 1)[:h, :w]  # degrau em blocos
        self._traco: np.ndarray | None = None
        if d.modo == "arte" and arte is not None and arte.shape[:2] == (h, w):
            self._preparar_arte(arte)
        cx, cy = self.caixa.x(), self.caixa.y()
        paineis = d.paineis or ((cx, cy, w, h),)
        self.linhas = []
        for n, (x, y, pw, ph) in enumerate(paineis):
            gx, gy = (x - cx) // CEL, (y - cy) // CEL
            lw, lh = max(1, pw // CEL), max(1, ph // CEL)
            if d.modo != "grafico":
                gx, lw = gx + 1, max(1, lw - 2)  # uma célula de margem dos lados
                gy, lh = gy + 1, max(1, lh - 1)
            self.linhas.append((Linhas(lw, lh, d.semente * 31 + n, d.modo == "terminal"), gx, gy))
        self.gato = gato or []
        self.cena: tuple = ("nada",)
        self.trans: tuple | None = None
        self._k = 0.0
        self._t: float | None = None
        self.chave: tuple | None = None
        self._fazer: Callable[[], np.ndarray] = lambda: np.zeros((self.gh, self.gw, 4), np.float32)
        self._gato_q = 0
        self._img: QImage | None = None
        self._chave_img: tuple | None = None
        self.capturas: Callable[[int], np.ndarray | None] = lambda i: None
        self.folhas: Callable[[str], list[np.ndarray]] = lambda i: []

    # ---- o que desenha cada cena

    def _preparar_arte(self, arte: np.ndarray) -> None:
        """(modo ``arte``) O traço claro do desenho no vidro (o gato do quiosque) e o ângulo de cada px em
        volta do centro dele (``gato``, senão o meio do vidro)."""
        lum = arte @ np.array([0.299, 0.587, 0.114], np.float32)
        fundo = float(np.median(lum[self.mascara]))
        self._traco = self.mascara & (lum > fundo + 0.12)
        g = self.d.gato
        if g:
            for x0, y0, x1, y1 in GATO_OLHOS:
                ox, oy = g[0] - self.caixa.x(), g[1] - self.caixa.y()
                self._traco[max(0, oy + y0):oy + y1, max(0, ox + x0):ox + x1] = False
        cx, cy = ((g[0] + g[2] / 2, g[1] + g[3] / 2) if g else
                  (self.caixa.x() + self.w / 2, self.caixa.y() + self.h / 2))
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        self._ang = np.arctan2(yy + 0.5 + self.caixa.y() - cy, xx + 0.5 + self.caixa.x() - cx)
        self._vidro = self.mascara & ~self._traco
        # o cursor: um bloco de CEL no canto de baixo à esquerda do vidro, dentro dele
        ys, xs = np.nonzero(self.mascara[:, :self.w // 4])
        fundo_y = int(ys.max()) - 2 * CEL if len(ys) else self.h - 3 * CEL
        linha = np.nonzero(self.mascara[fundo_y])[0]
        self._cursor = (fundo_y, int(linha.min()) + 2 * CEL if len(linha) else CEL)

    @staticmethod
    def _sobre(arr: np.ndarray, cor: np.ndarray, a: np.ndarray) -> None:
        """``cor`` com o alfa ``a`` (um por px) por cima de ``arr`` (premultiplicado)."""
        a = a[..., None].astype(np.float32)
        arr[..., :3] = cor * a + arr[..., :3] * (1 - a)
        arr[..., 3:] = a + arr[..., 3:] * (1 - a)

    def _arte(self, tom: np.ndarray, k: int, cursor: bool) -> np.ndarray:
        """A própria arte acesa (px): o vidro respira, a varredura desce e um brilho corre pelo traço do gato,
        em degraus (pixel art: 4 níveis), no passo da digitação; o cursor pisca no canto."""
        arr = np.zeros((self.h, self.w, 4), np.float32)
        respira = 0.05 + 0.035 * round(math.sin(2 * math.pi * k / 16) * 2) / 2
        self._sobre(arr, tom, self._vidro * respira)
        r = k % (self.h + 10)
        faixa = np.zeros((self.h, self.w), np.float32)
        faixa[r:r + 2] = 0.10
        self._sobre(arr, tom, faixa * self._vidro)
        fase = 2 * math.pi * (k % GATO_VOLTA) / GATO_VOLTA - math.pi
        d = np.abs((self._ang - fase + math.pi) % (2 * math.pi) - math.pi)
        g = np.floor(np.exp(-((d / GATO_LARGURA) ** 2)) * 4) / 4
        self._sobre(arr, tom + (1 - tom) * 0.9, self._traco * g)
        if cursor:
            y, x = self._cursor
            bloco = np.zeros((self.h, self.w), np.float32)
            bloco[y:y + CEL, x:x + CEL] = 0.95
            self._sobre(arr, tom + (1 - tom) * 0.5, bloco * self.mascara)
        return arr

    def _px(self, a: np.ndarray) -> np.ndarray:
        """Um quadro em células (``gh × gw``) levado ao px da tela; o que já está em px passa reto."""
        if a.shape[:2] == (self.h, self.w):
            return a
        return np.repeat(np.repeat(a, CEL, 0), CEL, 1)[:self.h, :self.w]

    def _apagada(self, s: int) -> np.ndarray:
        arr = np.zeros((self.gh, self.gw, 4), np.float32)
        _por(arr, (slice(None), slice(None)), self.tom, APAGADA_BRILHO)
        r = s % (self.gh + SCAN_PAUSA)
        if r < self.gh:
            _por(arr, (r, slice(None)), self.tom, APAGADA_SCAN)
        return arr

    def _ativa(self, tom: np.ndarray, k: int, cursor: bool) -> np.ndarray:
        if self._traco is not None:
            return self._arte(tom, k, cursor)
        arr = np.zeros((self.gh, self.gw, 4), np.float32)
        if self.fundo is not None:
            _por(arr, (slice(None), slice(None)), self.fundo, 0.9)
        _por(arr, (slice(None), slice(None)), tom, 0.08)
        if self.d.modo == "grafico":
            self._grafico(arr, tom, k, cursor)
        else:
            for lin, gx, gy in self.linhas:
                lin.pintar(arr, gx, gy, k, tom, cursor)
        return arr

    def _grafico(self, arr: np.ndarray, tom: np.ndarray, k: int, pisca: bool) -> None:
        """O gráfico pulsando: um cabeçalho, a grade fraca e as barras andando para a esquerda, com um pico
        a cada ``P`` colunas (o pulso)."""
        gw, gh = self.gw, self.gh
        destaque = tom + (1 - tom) * 0.5
        x0, x1 = 2, gw - 2
        _por(arr, (2, slice(x0 + 1, x0 + 5)), destaque, 0.95)
        _por(arr, (2, slice(x0 + 6, x0 + 13)), tom, 0.6)
        if pisca:
            _por(arr, (2, slice(x1 - 2, x1 - 1)), destaque, 1.0)
        topo, base = 5, gh - 3
        alt = max(2, base - topo)
        for y in range(topo, base + 1, 4):
            _por(arr, (y, slice(x0, x1)), tom, 0.12)
        rnd = random.Random(self.d.semente)
        ruido = [rnd.random() for _ in range(64)]
        P = 11
        for x in range(x0, x1):
            n = k + x
            f = n % P
            v = 0.25 + 0.15 * ruido[n % 64] + {0: 0.25, 1: 0.65, 2: -0.1, 3: 0.3}.get(f, 0.0)
            hx = max(1, min(alt, round(v * alt)))
            _por(arr, (slice(base - hx + 1, base + 1), slice(x, x + 1)), tom, 0.32)
            _por(arr, (base - hx + 1, slice(x, x + 1)), destaque if f == 1 else tom, 1.0)

    def _captura(self, img: np.ndarray, s: int) -> np.ndarray:
        """A captura no px da tela (já realçada na thread), tingida de leve, com as linhas de varredura e a
        faixa clara descendo."""
        c = img.astype(np.float32) / 255
        c = c * (1 - MISTURA_TOM) + self.tom * MISTURA_TOM
        c[1::2] *= VARREDURA
        arr = np.concatenate([c, np.ones((self.h, self.w, 1), np.float32)], -1)
        r = (s * CEL) % (self.h + SCAN_PAUSA * CEL)
        if r < self.h:
            arr[r:r + CEL, :, :3] += (1 - arr[r:r + CEL, :, :3]) * 0.12
        return arr

    # ---- o estado de agora

    def _passo(self, cena: tuple, mono: float, quieto: bool, rapido: bool) -> tuple[tuple, float, Callable]:
        """(a chave, o próximo prazo, quem desenha) da ``cena`` em ``mono``."""
        tipo = cena[0]
        if tipo == "apagada":
            s = 0 if quieto else int(mono * APAGADA_FPS)
            return ("apagada", s % (self.gh + SCAN_PAUSA)), (s + 1) / APAGADA_FPS, lambda: self._apagada(s)
        if tipo == "ativa":
            k = int(self._k)
            pisca = quieto or int(mono * PISCA_CURSOR) % 2 == 0
            ritmo = self._ritmo(rapido)
            prox = min(mono + (1 - self._k % 1) / ritmo, (int(mono * PISCA_CURSOR) + 1) / PISCA_CURSOR)
            tom = _rgb(cena[1]) if cena[1] else self.tom
            gato = self._gato_quadro(mono) if self.gato and not quieto else 0
            return ("ativa", cena[1], k, pisca, gato), prox, lambda: self._ativa(tom, k, pisca)
        if tipo == "captura":
            img = self.capturas(cena[1])
            if img is None:
                return ("vazia",), mono + 1.0, lambda: np.zeros((self.gh, self.gw, 4), np.float32)
            s = 0 if quieto else int(mono * CAPTURAS_FPS)
            return ("captura", cena[1], (s * CEL) % (self.h + SCAN_PAUSA * CEL)), (s + 1) / CAPTURAS_FPS, \
                lambda: self._captura(img, s)
        if tipo == "folha":
            qs = self.folhas(cena[1])
            if qs:
                s = 0 if quieto else int(mono * FOLHA_FPS)
                return ("folha", cena[1], s % len(qs)), (s + 1) / FOLHA_FPS, lambda: qs[s % len(qs)]
            return self._passo(("ativa", tom_do(cena[1]) or ""), mono, quieto, rapido)
        return ("nada",), math.inf, lambda: np.zeros((self.gh, self.gw, 4), np.float32)

    def _ritmo(self, rapido: bool) -> float:
        if self.d.modo == "grafico":
            return GRAFICO_RAPIDO if rapido else GRAFICO_DEVAGAR
        return DIGITA_RAPIDO if rapido else DIGITA_DEVAGAR

    def _gato_quadro(self, mono: float) -> int:
        """(fase 2) O quadro do gato: 0 (o da arte) quase sempre; numa piscada, os outros a 8/s."""
        n = len(self.gato)
        if n < 2:
            return 0
        lo, hi = GATO_PISCA_S
        ciclo = (lo + hi) / 2
        k = int(mono // ciclo)
        em = mono - k * ciclo - sa._hash01(self.d.nome, "gato", k) * (ciclo - n / TRANS_FPS)
        q = int(em * TRANS_FPS)
        return q if 0 < q < n else 0

    def tick(self, mono: float, alvo: tuple, quieto: bool = False,
             rapido: bool = False) -> tuple[bool, float]:
        """Anda para a cena ``alvo`` (troca em degraus, sem cortar outra troca no meio). (mudou, prazo)."""
        if self._t is not None and not quieto:  # a digitação (e o gráfico) anda no ritmo de agora
            self._k += max(0.0, mono - self._t) * self._ritmo(rapido)
        self._t = mono
        if self.trans is None and alvo != self.cena:
            if quieto:
                self.cena = alvo
            else:
                self.trans = (self.cena, alvo, mono)
        if self.trans is not None:
            de, para, t0 = self.trans
            n = int((mono - t0) * TRANS_FPS)
            tcham = para[0] not in ("apagada", "nada")
            fim = ESMAECER_PASSOS + (len(CLARAO) if tcham else 0)
            if n >= fim:
                self.cena, self.trans = para, None
            else:
                ca, _, fa = self._passo(de, mono, quieto, rapido)
                cb, _, fb = self._passo(para, mono, quieto, rapido)
                if n < ESMAECER_PASSOS:
                    f = (n + 1) / (ESMAECER_PASSOS + 1)

                    def fazer(fa=fa, fb=fb, f=f):
                        return np.where((self._bayer_px < f)[..., None], self._px(fb()), self._px(fa()))
                else:
                    k = CLARAO[n - ESMAECER_PASSOS]

                    def fazer(fb=fb, k=k):
                        return _clarear(fb(), k)
                self._guardar(("trans", ca, cb, n), fazer)
                return self._mudou, t0 + (n + 1) / TRANS_FPS
        chave, prazo, fazer = self._passo(self.cena, mono, quieto, rapido)
        self._guardar(chave, fazer)
        return self._mudou, (mono + 1.0 if quieto else prazo)

    def _guardar(self, chave: tuple, fazer: Callable[[], np.ndarray]) -> None:
        self._mudou = chave != self.chave
        if self._mudou:
            self.chave, self._fazer = chave, fazer

    # ---- a pintura

    def imagem(self) -> QImage | None:
        """O quadro de agora (px QHD da ``caixa``), recortado pelo vidro; ``None`` = nada a pintar."""
        if self.chave is None or self.chave[0] in ("nada", "vazia"):
            return None
        if self._chave_img != self.chave:
            self._chave_img, self._img = self.chave, self._montar(self._fazer())
        return self._img

    def _montar(self, cel: np.ndarray) -> QImage:
        w, h = self.w, self.h
        px = self._px(cel) * self.mascara[..., None]
        out = np.empty((h, w, 4), np.uint8)
        v = np.clip(px * 255 + 0.5, 0, 255).astype(np.uint8)
        out[..., 0], out[..., 1], out[..., 2], out[..., 3] = v[..., 2], v[..., 1], v[..., 0], v[..., 3]
        return sa._qimg(out)

    def pintar(self, p: QPainter) -> bool:
        """Pinta (painter na base 1920, plano do ambiente). False: nada a pintar."""
        img = self.imagem()
        q = self.chave[4] if self.chave and self.chave[0] == "ativa" and len(self.chave) > 4 else 0
        if img is None and not q:
            return False
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)  # px QHD
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        if q and self.d.gato is not None and q < len(self.gato):  # a piscada por baixo do brilho
            p.drawImage(self.d.gato[0], self.d.gato[1], self.gato[q])
        if img is not None:
            p.drawImage(self.caixa.topLeft(), img)
        p.restore()
        return True

    def rect_base(self) -> QRectF:
        r = self.caixa
        return QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height()))


# ---------------------------------------------------------------- as capturas do jogo (numa thread)


def capturas_emulador(quantas: int, pastas: list[Path] | None = None) -> list[Path]:
    """As ``quantas`` capturas mais novas dos emuladores (Eden, Yuzu, Citron, Ryujinx; ``MAGI_EMU_CAPTURAS``
    por cima), que abrem. Nenhum caminho vai para o log."""
    import os

    if pastas is None:
        env = os.environ.get("MAGI_EMU_CAPTURAS")
        pastas = ([Path(x).expanduser() for x in env.split(":") if x] if env is not None
                  else [Path.home() / r for r in EMU_CAPTURAS])
    arqs = []
    for pasta in pastas:
        try:
            arqs += [(f.stat().st_mtime, f) for f in pasta.iterdir()
                     if f.suffix.lower() in (".png", ".jpg", ".jpeg") and f.is_file()]
        except OSError:
            continue
    out = []
    for _, f in sorted(arqs, reverse=True):
        if len(out) >= quantas:
            break
        tam = QImageReader(str(f)).size()
        if tam.isValid() and tam.width() > 0 and tam.height() > 0:
            out.append(f)
    return out


class Capturas:
    """As capturas do jogo aberto: achadas (``pasta_capturas`` + ``listar_capturas``) e reduzidas numa thread
    só, com um cache de ``CACHE``. A thread nasce com o jogo e morre quando ele fecha. Só na memória: nada vai
    para o log ou para o disco."""

    def __init__(self) -> None:
        self._exe = None
        self._lock = threading.Lock()
        self._gen = 0
        self.arquivos: list[Path] | None = None  # None = ainda procurando
        self._prontas: OrderedDict[tuple, np.ndarray] = OrderedDict()
        self._pedidos: set[tuple] = set()
        self.ruins: set[int] = set()
        self.folhas: dict[tuple, list[np.ndarray]] = {}

    def _executor(self):
        if self._exe is None:
            from concurrent.futures import ThreadPoolExecutor

            self._exe = ThreadPoolExecutor(max_workers=1, thread_name_prefix="magi-telas")
        return self._exe

    def jogo(self, appid: str | None, genero: str | None = None) -> None:
        """Um jogo novo (procura as capturas dele) ou ``None`` (solta tudo)."""
        with self._lock:
            self._gen += 1
            self._prontas.clear()
            self._pedidos.clear()
            self.ruins = set()
            self.folhas = {}
            self.arquivos = None if appid else []
        if not appid:
            self.fechar()
            return
        gen = self._gen

        def procurar():
            if appid == EMULADOR:
                return capturas_emulador(MAX_CAPTURAS)
            pasta = sa.pasta_capturas(int(appid))
            return sa.listar_capturas(pasta, MAX_CAPTURAS) if pasta is not None else []

        def chegou(f, gen=gen):
            try:
                lista = f.result()
            except Exception:  # noqa: BLE001 - pasta estranha: sem capturas
                lista = []
            with self._lock:
                if gen == self._gen:
                    self.arquivos = lista
            log.info("telas: %d capturas do jogo aberto", len(lista))

        try:
            self._executor().submit(procurar).add_done_callback(chegou)
        except RuntimeError:  # o executor fechando
            self.arquivos = []

    def pronta(self, i: int, gw: int, gh: int) -> np.ndarray | None:
        with self._lock:
            a = self._prontas.get((i, gw, gh))
            if a is not None:
                self._prontas.move_to_end((i, gw, gh))
            return a

    def pedir(self, i: int, gw: int, gh: int) -> None:
        """Reduz a captura ``i`` para ``gw × gh`` px (uma vez só, na thread)."""
        chave = (i, gw, gh)
        with self._lock:
            arqs = self.arquivos
            if not arqs or chave in self._prontas or chave in self._pedidos or i in self.ruins:
                return
            self._pedidos.add(chave)
            arq, gen = arqs[i % len(arqs)], self._gen

        def chegou(f, gen=gen):
            try:
                a = f.result()
            except Exception:  # noqa: BLE001 - uma captura ruim só fica de fora
                a = None
            with self._lock:
                self._pedidos.discard(chave)
                if gen != self._gen:
                    return
                if a is None:
                    self.ruins.add(i)
                    return
                self._prontas[chave] = a
                while len(self._prontas) > CACHE:
                    self._prontas.popitem(last=False)

        try:
            self._executor().submit(reduzir, arq, gw, gh).add_done_callback(chegou)
        except RuntimeError:
            with self._lock:
                self._pedidos.discard(chave)

    def folha(self, id_: str, gw: int, gh: int) -> list[np.ndarray]:
        """(fase 2) Os quadros da folha do gênero ``id_`` na grade ``gw × gh`` (lidos na thread, uma vez)."""
        chave = (id_, gw, gh)
        with self._lock:
            if chave in self.folhas:
                return self.folhas[chave]
            self.folhas[chave] = []
            gen = self._gen
        caminho = folha_genero(id_)
        if caminho is None:
            return []

        def chegou(f, gen=gen):
            try:
                qs = f.result()
            except Exception:  # noqa: BLE001 - folha ruim: fica o código
                qs = []
            with self._lock:
                if gen == self._gen:
                    self.folhas[chave] = qs

        try:
            self._executor().submit(ler_folha, caminho, gw, gh).add_done_callback(chegou)
        except RuntimeError:
            pass
        return []

    def fechar(self) -> None:
        exe, self._exe = self._exe, None
        if exe is not None:
            exe.shutdown(wait=False, cancel_futures=True)


# ---------------------------------------------------------------- o elemento do palco


class Telas:
    """As telas do cenário de agora, como um elemento do palco (``palco.Elemento``). ``ator()``: a Condessa
    (a rotina do PC); ``quieto()``: ``graficos_animados = false``; ``montagem()``: a do santuário."""

    camada, plano = "fundo", "ambiente"
    holograma = True  # na GPU: a camada vivo, pelo ``paint_gpu`` (quem vem depois tampa)

    def __init__(self, ator: Callable[[], object] = lambda: None, quieto: Callable[[], bool] = lambda: False,
                 montagem: Callable[[], object] = santuario.montagem) -> None:
        self.nome = "telas"
        self.ator, self.quieto, self.montagem = ator, quieto, montagem
        self.telas: list[Tela] = []
        self._de: tuple | None = None
        self._saiu: list[QRectF] = []
        self.jogo: tuple[str | None, str | None] | None = None
        self._jogo_desde = 0.0
        self._tem_folha = False  # (fase 2) a folha ``telas/<gênero>.png`` do jogo aberto existe
        self.capturas = Capturas()

    # ---- o jogo

    def pedir_jogo(self, appid: str | None, genero: str | None = None, mono: float | None = None) -> None:
        """O jogo aberto (``appid`` da Steam, para as capturas; ``genero``, para o tom) ou nada (fechou)."""
        jogo = (appid, genero) if appid or genero else None
        if jogo == self.jogo:
            return
        antes = self.jogo[0] if self.jogo else None
        self.jogo = jogo
        if mono is None:
            import time

            mono = time.monotonic()
        self._jogo_desde = mono
        self._tem_folha = folha_genero(genero) is not None if jogo else False
        if appid != antes or jogo is None:
            self.capturas.jogo(appid if jogo else None, genero)

    def fechar(self) -> None:
        self.capturas.fechar()

    # ---- o cenário

    def _por_cenario(self) -> bool:
        chave, defs = defs_do_cenario(self.montagem())
        if chave == self._de:
            return False
        self._de = chave
        self._saiu = [t.rect_base() for t in self.telas]
        gato = self._gato() if any(d.gato for d in defs) else []
        self.telas = [Tela(d, j, gato if d.gato else None, self._arte(d) if d.modo == "arte" else None)
                      for j, d in enumerate(defs)]
        for t in self.telas:
            t.capturas = lambda i, t=t: self.capturas.pronta(i, t.w, t.h)
            t.folhas = lambda id_, t=t: self.capturas.folha(id_, t.w, t.h)
        return True

    @staticmethod
    def _arte(d: DefTela) -> np.ndarray | None:
        """(modo ``arte``) O recorte do ``ambiente`` no vidro de ``d``: ``(h, w, 3)`` float 0–1."""
        xs, ys = [x for x, _ in d.vidro], [y for _, y in d.vidro]
        caixa = QRect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
        try:
            r = QImageReader(str(santuario.caminhos()["ambiente"]))
            r.setClipRect(caixa)
            img = r.read()
        except (OSError, KeyError):
            return None
        if img.isNull() or img.size() != caixa.size():
            return None
        img = img.convertToFormat(QImage.Format.Format_RGB888)
        a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
        return a[:, :3 * img.width()].reshape(img.height(), img.width(), 3).astype(np.float32) / 255

    @staticmethod
    def _gato() -> list[QImage]:
        """(fase 2) Os quadros do gato do quiosque, se a folha já existe (uma imagem pequena)."""
        try:
            f = pasta_telas() / GATO_FOLHA
            img = QImage(str(f)) if f.is_file() else QImage()
        except OSError:
            return []
        w, h = GATO[2], GATO[3]
        if img.isNull() or img.height() != h or img.width() < w:
            return []
        img = img.convertToFormat(ARGB)
        return [img.copy(i * w, 0, w, h) for i in range(img.width() // w)]

    def _alvo(self, t: Tela, mono: float, pc: str | None) -> tuple:
        if self.jogo is not None:
            appid, genero = self.jogo
            arqs = self.capturas.arquivos if appid else []
            if arqs is None:  # ainda procurando: fica o que está
                return t.trans[1] if t.trans is not None else t.cena
            if arqs:
                return self._captura_da_vez(t, mono, len(arqs))
            if self._de is not None and self._de[0] == "inteiro":
                # o cenário inteiro é o do próprio jogo (o Night City do Cyberpunk, o Lumiose do Pokémon): sem
                # captura, a tela fica no jeito dela, nunca no tom de um gênero (o Pedro, 2026-12-10)
                return ("ativa", "")
            return ("folha", genero) if self._tem_folha else ("ativa", tom_do(genero) or "")
        if pc is not None:
            return ("ativa", "")
        return ("apagada",)

    def _captura_da_vez(self, t: Tela, mono: float, n: int) -> tuple:
        """A captura da vez da tela ``t`` (nunca a mesma em duas telas, se houver capturas); a próxima já é
        pedida. Se a da vez não chegou da thread, fica a que está."""
        nt = max(1, len(self.telas))
        q = max(0, int((mono - self._jogo_desde - t.j * DEFASAGEM_S) // TROCA_S))
        ruins = self.capturas.ruins
        boas = [i for i in range(n) if i not in ruins] or [0]
        i = boas[(q * nt + t.j) % len(boas)]
        prox = boas[((q + 1) * nt + t.j) % len(boas)]
        self.capturas.pedir(i, t.w, t.h)
        self.capturas.pedir(prox, t.w, t.h)
        if self.capturas.pronta(i, t.w, t.h) is not None:
            return ("captura", i)
        atual = t.trans[1] if t.trans is not None else t.cena
        return atual if atual[0] == "captura" else ("apagada",) if atual[0] == "nada" else atual

    # ---- palco.Elemento

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        mudou = self._por_cenario()
        if not mudou:
            self._saiu = []
        if not self.telas:
            return mudou, mono + 2.0
        quieto = bool(self.quieto())
        pc = estado_pc(self.ator()) if self.jogo is None else None
        rapido = pc in ("plugada", "teclando")
        prazo = math.inf
        for t in self.telas:
            m, p = t.tick(mono, self._alvo(t, mono, pc), quieto, rapido)
            mudou |= m
            prazo = min(prazo, p)
        if self.jogo is not None and self.capturas.arquivos is None:
            prazo = min(prazo, mono + 0.25)  # a thread ainda procura
        return mudou, max(mono + 0.02, min(prazo, mono + 2.0))

    def rects(self) -> list[QRectF]:
        return [t.rect_base() for t in self.telas] + self._saiu

    def paint(self, p: QPainter, mono: float, sky, **_) -> None:
        janela = p.clipBoundingRect()
        for t in self.telas:
            if not janela.isValid() or janela.intersects(t.rect_base()):
                t.pintar(p)

    def paint_gpu(self, p: QPainter) -> bool:
        """Na camada ``vivo`` da luz (painter na base 1920). False: nada aqui."""
        janela = p.clipBoundingRect()
        feito = False
        for t in self.telas:
            if not janela.isValid() or janela.intersects(t.rect_base()):
                feito |= t.pintar(p)
        return feito

    def __repr__(self) -> str:
        return f"<Telas {[t.d.nome for t in self.telas]}>"


__all__ = [
    "CEL", "DefTela", "GATO", "GATO_FOLHA", "JogoDasTelas", "Linhas", "QUARTO", "TEMAS", "TONS", "TROCA_S",
    "Capturas", "Tela", "Telas", "capturas_emulador", "realcar",
    "defs_do_cenario", "estado_pc", "folha_genero", "ler_folha", "pasta_telas",
    "poligono", "reduzir", "tom_do",
]

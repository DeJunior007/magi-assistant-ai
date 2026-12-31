"""O ninho em que ela dorme e os guardiões (fadinhas) em volta: varia por cenário e por jogo aberto.

A arte fica fora do repositório, em ``<santuario.papel_dir()>/ninhos/<id>/ninho.toml`` (tudo em px QHD)::

    [ninho]
    folha = "ninho.png"   # opcional: sem ela só o lugar (a cama que o cenário já desenha)
    caixa = [x, y]        # canto de cima da folha
    ela = [x, sobe]       # onde ela fica e quanto sobe acima do piso
    piso = "baixo"
    [[ninho.luz]]         # x, y, raio, cor
    [[guardiao]]          # nome, folha, x, y (canto), flutua = [px, s], luz = "#rrggbb"

``<id>`` (``escolher``): o do jogo ou gênero aberto, senão o tema do cenário, senão ``santuario``. Num cenário
inteiro só vale o ninho do próprio tema: as medidas dos outros são do quarto. Sem pasta, ou com o toml ruim
(aviso no log), nada muda: ela dorme como sempre.

Quem manda é o quadro dela: sentada ou dormindo no ponto ``ninho``, a ``Cama`` faz o ninho surgir em
pontilhado, a ergue até ``sobe`` e chama os guardiões, um a um; quando ela pede para levantar é o inverso, e
o player só toca o ``fogueira:levantar`` com ela de volta ao piso (``segura``). Tudo anda a partir de onde
está, então uma interrupção no meio não pula."""

from __future__ import annotations

import logging
import math
import os
import random
import tomllib
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QPainter

from . import santuario
from . import santuario_enfeites as se
from . import santuario_pontos as sp

log = logging.getLogger(__name__)

PONTO = "ninho"                 # o ponto dela na geometria
PADRAO = "santuario"
DESLIGA = "MAGI_NO_NINHO"       # "1": sem ninho (testes e prévias)
GRADE = 2                       # px QHD
SOBE_S = 1.2
SOBE_MIN_S = 0.45               # a volta de uma subida mal começada
DT_MAX = 0.06                   # um quadro atrasado anda isto: atrasa, mas não pula
DT_PARADO = 0.5                 # daqui para cima ninguém estava vendo (HUD escondido): anda o tempo todo
SURGE_S = se.SURGE_S
ERGUE_EM = 0.4                  # quanto do ninho já surgiu quando ela começa a subir
CHEGA_S = 0.5                   # cada guardião
CHEGA_ALTO = 24                 # px que ele desce ao chegar
VEZ_EM = 0.6                    # quanto do anterior já chegou quando vem o próximo
FPS, FPS_JOGO = 6, 2            # os guardiões (com jogo aberto, menos)
NIVEIS_LUZ = 5
PULSO_S = 5.0
LUZ_G = 0.32                    # a luz de um guardião: fraca
RAIO_G = 80
VIGIA_S = (12.0, 30.0)
LEVANTAR = "fogueira:levantar"
#: as tags em que ela está sentada, deitada ou entre as duas
SENTADAS = frozenset({"comer:cha"} | {f"fogueira:{t}" for t in (
    "sentada", "cochilar", "adormecer-sentada", "dormindo-sentada", "acordar", "deitar", "dormindo-deitada",
    "virar-dormindo", "erguer")})


# ---------------------------------------------------------------- a leitura


@dataclass(frozen=True)
class DefGuardiao:
    nome: str
    folha: Path
    x: int
    y: int
    flutua: tuple[float, float] = (6.0, 4.0)
    luz: str | None = None


@dataclass(frozen=True)
class DefNinho:
    id: str
    x: float
    sobe: int
    piso: str = "baixo"
    folha: Path | None = None
    caixa: tuple[int, int] = (0, 0)
    luzes: tuple[tuple[int, int, int, str], ...] = ()
    guardioes: tuple[DefGuardiao, ...] = ()


def pasta() -> Path:
    return santuario.papel_dir() / "ninhos"


def escolher(jogo: str | None, temas: tuple[str, ...] = (), inteiro: bool = False,
             raiz: Path | None = None) -> str | None:
    """O id do ninho de agora, ou ``None``. ``inteiro``: o cenário é de um tema do zero (só vale o dele)."""
    if os.environ.get(DESLIGA) == "1":
        return None
    raiz = raiz or pasta()
    for i in ((*temas,) if inteiro else (jogo, *temas, PADRAO)):
        if i and Path(i).name == i and (raiz / i / "ninho.toml").is_file():
            return i
    return None


def _num(v, nome: str, n: int = 2) -> list[float]:
    if not isinstance(v, list) or len(v) != n or not all(
            isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x) for x in v):
        raise ValueError(f"{nome} = {v!r}")
    return v


def _cor(v) -> str:
    from PySide6.QtGui import QColor

    if not isinstance(v, str) or not QColor(v).isValid():
        raise ValueError(f"cor {v!r}")
    return v


def _dentro(base: Path, nome) -> Path:
    if not isinstance(nome, str) or Path(nome).name != nome:
        raise ValueError(f"folha {nome!r}")
    return base / nome


def ler(id_: str, raiz: Path | None = None) -> DefNinho:
    """O ``ninho.toml`` conferido; ``ValueError``/``OSError`` se não serve."""
    base = (raiz or pasta()) / id_
    d = tomllib.loads((base / "ninho.toml").read_text(encoding="utf-8"))
    n = d.get("ninho")
    if not isinstance(n, dict):
        raise ValueError("sem [ninho]")
    x, sobe = _num(n.get("ela"), "ela")
    if not 0 <= sobe <= 400:
        raise ValueError(f"sobe {sobe}")
    folha = None if n.get("folha") is None else _dentro(base, n["folha"])
    caixa = _num(n.get("caixa", [0, 0] if folha is None else None), "caixa")
    luzes = tuple((*map(round, _num([v.get("x"), v.get("y"), v.get("raio")], "luz", 3)), _cor(v.get("cor")))
                  for v in n.get("luz", ()))
    if any(r < 1 for _x, _y, r, _c in luzes):
        raise ValueError("luz sem raio")
    gs = []
    for i, g in enumerate(d.get("guardiao", ())):
        gx, gy = _num([g.get("x"), g.get("y")], "guardiao")
        fl = _num(g.get("flutua", [6, 4]), "flutua")
        if fl[1] <= 0:
            raise ValueError(f"flutua {fl}")
        gs.append(DefGuardiao(str(g.get("nome", f"guardiao-{i}")), _dentro(base, g.get("folha")), round(gx),
                              round(gy), (fl[0], fl[1]), None if g.get("luz") is None else _cor(g["luz"])))
    return DefNinho(id_, x, round(sobe / GRADE) * GRADE, str(n.get("piso", "baixo")), folha,
                    (round(caixa[0]), round(caixa[1])), luzes, tuple(gs))


# ---------------------------------------------------------------- o que se mexe


class Altura:
    """Quanto ela está acima do piso (px QHD). Muda de alvo a qualquer hora, da altura e da velocidade em que
    está: a curva é a de Hermite (entra e sai devagar)."""

    def __init__(self) -> None:
        self.h = self.alvo = 0.0
        self._v = 0.0
        self._de = (0.0, 0.0, 0.0, 1.0)   # altura e velocidade na partida, tempo, duração

    @property
    def px(self) -> int:
        return round(self.h / GRADE) * GRADE

    def ja(self, h: float) -> None:
        self.h = self.alvo = float(h)
        self._v = 0.0

    def ir(self, alvo: float, cheia: float) -> None:
        if alvo != self.alvo:
            self.alvo = float(alvo)
            falta = min(1.0, abs(alvo - self.h) / max(1.0, cheia))
            self._de = (self.h, self._v, 0.0, max(SOBE_MIN_S, SOBE_S * math.sqrt(falta)))

    @property
    def parada(self) -> bool:
        return self.h == self.alvo

    def passo(self, dt: float) -> None:
        if self.parada:
            return
        h0, v0, t, dur = self._de
        t += dt
        self._de = (h0, v0, t, dur)
        u = t / dur
        if u >= 1:
            self.ja(self.alvo)
            return
        h = (((2 * u - 3) * u * u + 1) * h0 + ((u - 2) * u + 1) * u * dur * v0
             + (3 - 2 * u) * u * u * self.alvo)
        self._v = (6 * (u - 1) * u * (h0 - self.alvo)) / dur + ((3 * u - 4) * u + 1) * v0
        self.h = max(0.0, h)


def _rumo(v: float, alvo: float, passo: float) -> float:
    return min(alvo, v + passo) if v < alvo else max(alvo, v - passo)


@dataclass
class Guardiao:
    d: DefGuardiao
    folha: se.Folha
    luz: tuple | None
    fase: float = 0.0               # quanto já chegou
    n: int = 0                      # a ordem: cada um flutua fora do passo dos outros
    prox_vigia: float = math.inf
    vigia_t0: float | None = None
    vista: tuple = ()               # (quadro, dy, fase, nível da luz)

    def _na_tag(self, tag: str, t: float, laco: bool) -> int | None:
        idx = self.folha.tags[tag]
        durs = [self.folha.duracoes[i] for i in idx]
        total = sum(durs)
        if not laco and t >= total:
            return None
        t %= total
        for i, dur in zip(idx, durs, strict=True):
            if t < dur:
                return i
            t -= dur
        return idx[-1]

    def olhar(self, t: float, rng: random.Random) -> None:
        """O que ele mostra em ``t`` (já nos passos do relógio dos guardiões)."""
        tags = self.folha.tags
        q = None
        if self.fase < 1:
            self.prox_vigia = t + rng.uniform(*VIGIA_S)
            if "chega" in tags:
                c = tags["chega"]
                q = c[min(len(c) - 1, int(self.fase * len(c)))]
        elif "vigia" in tags:
            if self.vigia_t0 is None and t >= self.prox_vigia:
                self.vigia_t0 = t
            if self.vigia_t0 is not None:
                q = self._na_tag("vigia", t - self.vigia_t0, laco=False)
                if q is None:
                    self.vigia_t0, self.prox_vigia = None, t + rng.uniform(*VIGIA_S)
        fora = self.n * 0.37
        if q is None:
            q = self._na_tag("laco" if "laco" in tags else "parada", t + fora * 1.9, laco=True)
        px, s = self.d.flutua
        dy = px * math.sin(2 * math.pi * (t / s + fora)) - CHEGA_ALTO * (1 - self.fase) ** 2
        pulso = 0.5 + 0.5 * math.sin(2 * math.pi * (t / PULSO_S + fora))
        self.vista = (q, round(dy / GRADE) * GRADE, round(self.fase * 16) / 16,
                      round(pulso * (NIVEIS_LUZ - 1)))

    def caixa(self, dy: int | None = None) -> QRect:
        w, h = self.folha.tamanho()
        return QRect(self.d.x, self.d.y + (self.vista[1] if dy is None else dy), w, h)


@dataclass
class Ninho:
    """Um ninho carregado: as imagens e o quanto dele está à vista."""

    d: DefNinho
    folha: se.Folha | None
    luzes: list
    guardioes: list[Guardiao]
    fase: float = 0.0
    tcham: float | None = None
    corte: dict = field(default_factory=dict)   # quadro → sem o que o quarto põe na frente

    @property
    def caixa(self) -> QRect:
        if self.folha is None:
            return QRect()
        return QRect(*self.d.caixa, *self.folha.tamanho())

    @property
    def faixa(self) -> tuple[float, float] | None:
        """(x esquerdo, x direito) que o ninho ocupa no chão."""
        c = self.caixa
        return None if c.isEmpty() else (float(c.x()), float(c.x() + c.width()))

    @property
    def a_vista(self) -> bool:
        return self.fase > 0 or any(g.fase > 0 for g in self.guardioes)

    def quadro(self, t: float) -> int:
        f = self.folha
        tag = "laco" if "laco" in f.tags else "parada"
        return Guardiao._na_tag(SimpleNamespace(folha=f), tag, t, laco=True)


def _folha(png: Path) -> se.Folha:
    f = se.Folha(png)
    if "laco" not in f.tags and "parada" not in f.tags:
        raise ValueError(f"{png.name}: sem a tag laco (nem parada)")
    return f


def carregar(id_: str, raiz: Path | None = None) -> Ninho | None:
    """O ninho pronto, ou ``None`` com um aviso. Um guardião ruim só tira ele."""
    try:
        d = ler(id_, raiz)
        folha = None if d.folha is None else _folha(d.folha)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        log.warning("ninho %s fora: %s", id_, e)
        return None
    gs = []
    for g in d.guardioes:
        try:
            f = _folha(g.folha)
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("ninho %s: guardião %s fora: %s", id_, g.nome, e)
            continue
        w, h = f.tamanho()
        gs.append(Guardiao(g, f, None if g.luz is None else
                           se._halo(g.x + w // 2, g.y + h // 2, RAIO_G, g.luz), n=len(gs)))
    return Ninho(d, folha, [se._halo(*v) for v in d.luzes], gs)


# ---------------------------------------------------------------- quem manda


class Cama:
    """Do ator (``ator.cama``): escolhe o ninho, põe o ponto dele na geometria e o anima pelo quadro dela."""

    def __init__(self, ator, rng: random.Random | None = None) -> None:
        self.ator = ator
        self.jogo: str | None = None        # o id do jogo ou gênero aberto (``pedir``)
        self.ninho: Ninho | None = None
        self.saindo: list[Ninho] = []       # os de antes de uma troca, sumindo
        self.altura = Altura()
        self.rng = rng or random.Random()
        self._geos: dict = {}
        self._chave: tuple | None = None
        self._mono: float | None = None
        self._prazo = math.inf
        self._t = 0.0                       # o relógio dos guardiões, em passos de 1/fps
        self._elementos = [Camada(self, "frente"), Camada(self, "cima")]

    # -- o ninho de agora
    def pedir(self, id_: str | None) -> None:
        self.jogo = id_

    def _quer_chave(self, geo) -> tuple:
        try:
            temas = tuple(self.ator.cenario_temas())
        except Exception:  # noqa: BLE001 - sem saber o tema, o do quarto
            temas = ()
        if geo.do_tema:
            temas = (geo.tema,)
        return self.jogo, temas, geo.do_tema, geo.tema

    def _carregar(self, geo) -> Ninho | None:
        self._chave = chave = self._quer_chave(geo)
        if geo.nome != "santuario":
            return None
        id_ = escolher(*chave[:3])
        if id_ is None:
            return None
        n = carregar(id_)
        if n is None:
            return None
        lo, hi = geo.limites.get(n.d.piso, (1.0, 0.0))
        if not lo <= sp.base(n.d.x) <= hi:
            log.warning("ninho %s fora: x %s não cabe no piso %r", id_, n.d.x, n.d.piso)
            return None
        return n

    def na_geometria(self, geo, ocupado: bool = False):
        """``geo`` com o ponto do ninho (e, com ele à vista, a faixa em que os pets não param)."""
        geo = geo.sem_ninho or geo
        n = self.ninho
        if n is None:
            return geo
        chave = id(n), id(geo), ocupado
        if chave not in self._geos:
            f = n.faixa
            faixa = None if f is None else (sp.base(f[0]), sp.base(f[1]))
            self._geos = {k: g for k, g in self._geos.items() if k[:2] == chave[:2]}
            self._geos[chave] = geo.com_ninho(sp.base(n.d.x), n.d.piso, faixa, ocupado)
        return self._geos[chave]

    @property
    def a_vista(self) -> bool:
        return self.altura.h > 0 or (self.ninho is not None and self.ninho.a_vista)

    def trocar(self, geo, dormindo: bool):
        """(troca de cenário) O ninho da geometria nova; devolve ``geo`` com o ponto dele. Dormindo, ela já
        chega na altura dele (a areia a remonta ali) enquanto ele surge e o de antes some."""
        self._sai()
        self.ninho = self._carregar(geo)
        alto = self.ninho.d.sobe if dormindo and self.ninho is not None else 0
        self.altura.ja(alto)
        return self.na_geometria(geo, ocupado=dormindo)

    def _sai(self) -> None:
        if self.ninho is not None and self.ninho.a_vista:
            self.saindo.append(self.ninho)
        self.ninho = None

    def ja(self) -> None:
        """Tudo pronto: ela já dormia quando o HUD abriu."""
        n = self.ninho
        if n is not None:
            self.altura.ja(n.d.sobe)
            n.fase = 1.0
            for g in n.guardioes:
                g.fase = 1.0

    # -- ela
    def _deitada(self) -> bool:
        """Sentada ou dormindo no ponto do ninho, sem estar de saída."""
        a = self.ator
        p = a.player
        return self.ninho is not None and p.tag in SENTADAS and LEVANTAR not in p.fila and a.lugar == PONTO

    def segura(self, tag: str) -> bool:
        """O player pode tocar a ``tag`` agora? Não levanta com ela ainda no alto."""
        return tag == LEVANTAR and self.altura.h > 0

    # -- o tempo
    def _escolher(self) -> None:
        """O jogo ou o tema mudou: com o ninho guardado, troca já; com ela em cima, só para um no mesmo
        lugar (o novo surge sobre o de antes e ela desliza para a altura dele); senão, quando ela descer."""
        a = self.ator
        geo = a.geo.sem_ninho or a.geo
        if self._quer_chave(geo) == self._chave or a.teleportando or a.andando:
            return
        antes, chave = self.ninho, self._chave
        novo = self._carregar(geo)
        if novo is not None and antes is not None and novo.d.id == antes.d.id:
            return
        if self.a_vista or a.lugar == PONTO:
            if novo is None or antes is None or (novo.d.x, novo.d.piso) != (antes.d.x, antes.d.piso):
                self._chave = chave
                return
        self._sai()
        self.ninho = novo

    def _fps(self) -> int:
        a = self.ator
        jogo = getattr(a.diretor, "jogo", None)
        try:
            return 0 if a.quieto() else FPS_JOGO if jogo is not None and jogo() else FPS
        except Exception:  # noqa: BLE001 - na dúvida, o ritmo de sempre
            return FPS

    def passo(self, mono: float) -> None:
        dt = 0.0 if self._mono is None else max(0.0, mono - self._mono)
        if dt < DT_PARADO:
            dt = min(dt, DT_MAX)
        self._mono, self._prazo = mono, math.inf
        self._escolher()
        n = self.ninho
        if n is None and not self.saindo:
            self.altura.ja(0)
            self._geo(False)
            return
        quer = self._deitada()
        anda = False
        if n is not None:
            chegou = n.folha is None or n.fase >= ERGUE_EM
            self.altura.ir(n.d.sobe if quer and (chegou or self.altura.h > 0) else 0, n.d.sobe)
            fica = quer or self.altura.h > 0
            antes = n.fase
            n.fase = _rumo(n.fase, float(fica), dt / SURGE_S)
            if n.fase == 1 > antes or (antes == 1 > n.fase):
                n.tcham = mono
            anda |= fica and n.fase < 1 or not fica and n.fase > 0
            anda |= self._guardas(n, fica, dt)
        self.altura.passo(dt)
        anda |= not self.altura.parada
        for v in list(self.saindo):   # o de antes só some com o novo no lugar
            if n is None or n.fase >= 1 or n.folha is None:
                v.fase = _rumo(v.fase, 0.0, dt / SURGE_S)
            self._guardas(v, False, dt)
            anda = True
            if not v.a_vista:
                self.saindo.remove(v)
        for v in (n, *self.saindo):
            if v is not None and v.tcham is not None:
                anda = True
                if mono - v.tcham >= se.TCHAM_S:
                    v.tcham = None
        fps = self._fps()
        vivos = [g for v in (n, *self.saindo) if v is not None for g in v.guardioes if g.fase > 0]
        mexe = n is not None and n.fase > 0 and n.folha is not None and len(n.folha.quadros) > 1
        if fps and (vivos or mexe):
            self._t = math.floor(mono * fps + 1e-6) / fps
            self._prazo = self._t + 1 / fps + 1e-4
        for g in vivos:
            g.olhar(self._t, self.rng)
        if anda:
            self._prazo = min(self._prazo, mono + 1 / 30)
        self._geo(self.a_vista or getattr(self.ator.diretor, "rotina", None) == "noite")

    @staticmethod
    def _guardas(n: Ninho, fica: bool, dt: float) -> bool:
        """Chegam um a um (o primeiro com o ninho já no lugar) e saem na mesma ordem."""
        vez, anda = n.fase >= VEZ_EM if fica else True, False
        for g in n.guardioes:
            antes = g.fase
            if vez:
                g.fase = _rumo(g.fase, float(fica), dt / CHEGA_S)
            anda |= g.fase != antes
            vez = vez and (g.fase >= VEZ_EM if fica else g.fase <= 1 - VEZ_EM)
        return anda or any(g.fase != float(fica) for g in n.guardioes)

    def _geo(self, ocupado: bool) -> None:
        a = self.ator
        if (a.geo.sem_ninho is None and self.ninho is None) or a.teleportando:
            return
        g = self.na_geometria(a.geo, ocupado)
        if g is not a.geo:
            a.definir_geo(g)

    def prazo(self, mono: float) -> float:
        return max(self._prazo, mono + 1 / 60)

    def elementos(self) -> list:
        return list(self._elementos)


class Camada:
    """Um ``palco.Elemento``: ``"frente"`` = o ninho (atrás dela), ``"cima"`` = os guardiões."""

    plano = "ambiente"

    def __init__(self, cama: Cama, camada: str) -> None:
        self.cama, self.camada = cama, camada
        self.nome = "ninho" if camada == "frente" else "guardioes"
        # os guardiões brilham sozinhos: na GPU vão na camada ``vivo``, por cima de tudo e sem a luz do quarto
        # (na outra, ao lado da lanterna do poste, estouravam no branco)
        self.luz_propria = camada == "cima"
        self._visto: dict = {}
        self._sobra = False   # ``_rects`` ainda tem o lugar de antes
        self._rects: list[QRectF] = []

    def _ninhos(self) -> list[Ninho]:
        c = self.cama
        return [n for n in (*c.saindo, c.ninho) if n is not None and n.a_vista]

    def _partes(self, mono: float) -> dict:
        """O que está à vista: chave → (o que se vê, caixa em px QHD)."""
        out = {}
        for n in self._ninhos():
            if self.camada == "cima":
                for g in n.guardioes:
                    if g.fase > 0 and g.vista:
                        c = g.caixa()
                        out[id(n), g.n, "corpo"] = (g.vista[:3], c)
                        if g.luz is not None:
                            out[id(n), g.n, "luz"] = (g.vista[2:], g.luz[1])
            elif n.fase > 0:
                f = round(n.fase * 16)
                for i, (_im, r) in enumerate(n.luzes):
                    out[id(n), i, "luz"] = (f, r)
                if n.folha is not None:
                    k = None if n.tcham is None else int(max(0.0, mono - n.tcham) / 0.06)
                    c = n.caixa
                    out[id(n), "ninho"] = ((n.quadro(self.cama._t), f), c)
                    if k is not None:
                        out[id(n), "tcham"] = (k, c.adjusted(-24, -24, 24, 24))
        return out

    # -- palco.Elemento
    def tick(self, mono: float, sky) -> tuple[bool, float]:
        velho, novo = self._visto, self._partes(mono)
        mudou = novo != velho
        if mudou or self._sobra:
            caixas = [r for _v, r in novo.values()]
            if mudou:
                caixas += [r for _v, r in velho.values()]
            self._rects = [QRectF(*map(sp.base, c)) for c in dict.fromkeys(map(_tupla, caixas))]
        self._visto, self._sobra = novo, mudou
        return mudou, self.cama.prazo(mono)

    def rects(self) -> list[QRectF]:
        """O que está à vista e, no passo em que mudou, também onde estava."""
        return list(self._rects)

    def paint(self, p: QPainter, mono: float, sky, brilho: bool = True) -> None:
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        for n in self._ninhos():
            if self.camada == "cima":
                for g in n.guardioes:
                    if g.fase > 0 and g.vista:
                        self._por(p, g.folha.quadros[g.vista[0]], g.caixa(), g.vista[2])
            elif n.folha is not None and n.fase > 0:
                q = n.quadro(self.cama._t)
                self._por(p, self._cortado(n, q), n.caixa, n.fase)
        p.restore()
        if brilho:
            self.paint_brilho(p, mono)

    @staticmethod
    def _por(p: QPainter, img, r: QRect, fase: float) -> None:
        p.drawImage(r, img if fase >= 1 else se.Enfeite._pontilhado(img, fase))

    def _cortado(self, n: Ninho, q: int):
        """O quadro sem o que o quarto põe na frente (o terminal). Num cenário inteiro, a folha como veio."""
        from . import condessa_pontos as cp

        if self.cama.ator.geo.do_tema:
            return n.folha.quadros[q]
        if q not in n.corte:
            n.corte[q] = cp.cortar_profundidade(n.folha.quadros[q], n.caixa)
        return n.corte[q]

    def paint_brilho(self, p: QPainter, mono: float) -> None:
        from . import santuario_luz as luz

        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        for n in self._ninhos():
            if self.camada == "frente":
                for im, r in n.luzes:
                    p.setOpacity(luz.BRILHO_TEMA * n.fase)
                    p.drawImage(r.topLeft(), im)
                continue
            for g in n.guardioes:
                if g.luz is not None and g.fase > 0 and g.vista:
                    p.setOpacity(LUZ_G * g.vista[2] * (0.5 + 0.5 * g.vista[3] / (NIVEIS_LUZ - 1)))
                    p.drawImage(g.luz[1].topLeft(), g.luz[0])
        p.setOpacity(1.0)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.camada == "frente":
            for n in self._ninhos():
                if n.tcham is not None and n.folha is not None:
                    c = n.caixa
                    eu = SimpleNamespace(nivel=None, p=SimpleNamespace(caixa=_tupla(c)), d=SimpleNamespace(
                        nome=f"ninho-{zlib.crc32(n.d.id.encode())}", caixa_no_nivel=lambda cx, _n: cx))
                    se.Enfeite._estrelas(eu, p, int(max(0.0, mono - n.tcham) / 0.06))
        p.restore()


def _tupla(r: QRect) -> tuple[int, int, int, int]:
    return r.x(), r.y(), r.width(), r.height()


__all__ = ["Altura", "Cama", "Camada", "DefGuardiao", "DefNinho", "Guardiao", "Ninho", "PONTO", "carregar",
           "escolher", "ler", "pasta"]

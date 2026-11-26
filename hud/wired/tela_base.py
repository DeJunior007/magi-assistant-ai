"""Base das telas em pixel art (``tela_discreta`` e ``tela_cartao``): camadas, grade, composição e atores.

A arte (``hud/images/telas/``, copiada por ``hud/tools/telas_copiar.py``) vem em **1 px por célula**
e é ampliada aqui por vizinho mais próximo direto no tamanho do dispositivo (``ampliar``): em 2560×1440
(o monitor 2) cada célula vira um bloco inteiro (9×9 no Modo Discreto, 4×5 no Cartão Noturno), os mesmos
pixels das versões ``-9x``/``-4x5`` da pasta da arte (conferido pelo script de cópia). Em outro tamanho
as bordas das células caem arredondadas ao pixel do dispositivo (``Grade``), sem suavizar.

**Composição** (``compor``): a tela é sempre montada pela mesma sequência de operações, que só copia
pixels (``drawImage`` 1:1 em origem inteira, recorte por retângulo): o fundo liso, cada camada (ou um
pedaço dela, ``Op`` com recorte), os atores e por fim os textos (``Sobre``). A camada estática da tela
inteira é ``compor`` no retângulo todo; quando algo vivo muda, ``compor`` refaz só o retângulo sujo, por
cima do mesmo cache: como cada pixel só depende das operações que o cobrem, o resultado é idêntico,
pixel a pixel, ao da tela inteira refeita (``tests/hud/test_tela_discreta.py``/``test_tela_cartao.py``).

**Atores** (``Folha``/``Ator``): a Condessa e a gata em pixel art, coladas em escala inteira ``k``
(pixel do sprite menor que o do cenário, como no mockup), com o ponto de apoio de cada folha num ponto
do dispositivo. O loop toca pelas durações do Aseprite; quadros iguais seguidos não pedem repintura.

**Hora do dia** (``fase_em``): ``sky.sky_at`` dá a paleta; aqui ela vira degraus (``Fase``): quanto
de dia (pesos dos looks do ``cenario_ceu``, arredondados a 1/4), lua, vagalumes/estrelas, fração de
janelas acesas, lanterna e cochilo.
"""

from __future__ import annotations

import json
import logging
import math
import random
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from . import sky as _sky

log = logging.getLogger(__name__)

IMAGES = Path(__file__).resolve().parent.parent / "images"
TELAS_DIR = IMAGES / "telas"
ATORES_DIR = TELAS_DIR / "atores"
TELA_W, TELA_H = 2560, 1440  # a arte foi feita para o monitor 2

# ---------------------------------------------------------------- imagens (numpy RGBA <-> QImage)


def ler_png(path: Path) -> np.ndarray | None:
    """PNG → (h, w, 4) uint8 RGBA (sem pré-multiplicar); None se faltar."""
    img = QImage(str(path))
    if img.isNull():
        return None
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    buf = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes())
    return buf.reshape(h, img.bytesPerLine())[:, :w * 4].reshape(h, w, 4).copy()


def para_qimage(a: np.ndarray) -> QImage:
    """(h, w, 4) RGBA → QImage pré-multiplicada (o formato rápido do raster do Qt)."""
    a = np.ascontiguousarray(a, dtype=np.uint8)
    h, w = a.shape[:2]
    img = QImage(a.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def caixa_alfa(a: np.ndarray) -> tuple[int, int, int, int] | None:
    """Caixa (x0, y0, x1, y1), inclusiva, dos pixels com alfa > 0."""
    ys, xs = np.nonzero(a[..., 3])
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


# ---------------------------------------------------------------- grade (célula da arte → dispositivo)


@dataclass(frozen=True)
class Grade:
    """Célula (i, j) da arte começa em (``x(i)``, ``y(j)``) no dispositivo."""

    sx: float  # px do dispositivo por célula
    sy: float
    ox: int  # canto da célula (0, 0) no dispositivo
    oy: int
    piso: bool = False  # bordas por floor (2,5 px → linhas 2, 3, 2, 3… num padrão fixo) em vez de round

    def x(self, i: float) -> int:
        return self.ox + (math.floor(i * self.sx + 1e-9) if self.piso else round(i * self.sx))

    def y(self, j: float) -> int:
        return self.oy + (math.floor(j * self.sy + 1e-9) if self.piso else round(j * self.sy))

    def rect(self, x0: int, y0: int, x1: int, y1: int) -> QRect:
        """Caixa de células inclusiva → retângulo do dispositivo."""
        return QRect(self.x(x0), self.y(y0), self.x(x1 + 1) - self.x(x0), self.y(y1 + 1) - self.y(y0))

    def dx(self, celulas: int) -> int:
        """Deslocamento de ``celulas`` em px (o mesmo em toda a camada)."""
        return round(celulas * self.sx)

    def dy(self, celulas: int) -> int:
        return round(celulas * self.sy)


def ampliar(a: np.ndarray, grade: Grade,
            caixa: tuple[int, int, int, int] | None = None) -> tuple[QImage, QPoint]:
    """O pedaço ``caixa`` (células, inclusiva) da camada 1x ampliado por vizinho mais próximo na
    ``grade``: (imagem, canto no dispositivo). Sem suavizar: cada pixel do dispositivo copia a célula
    que o cobre."""
    if caixa is None:
        caixa = (0, 0, a.shape[1] - 1, a.shape[0] - 1)
    x0, y0, x1, y1 = caixa
    r = grade.rect(x0, y0, x1, y1)
    bx = np.array([grade.x(i) for i in range(x0, x1 + 2)])
    by = np.array([grade.y(j) for j in range(y0, y1 + 2)])
    cols = np.searchsorted(bx, np.arange(r.left(), r.left() + r.width()), side="right") - 1 + x0
    rows = np.searchsorted(by, np.arange(r.top(), r.top() + r.height()), side="right") - 1 + y0
    return para_qimage(a[rows][:, cols]), r.topLeft()


# ---------------------------------------------------------------- composição


@dataclass(frozen=True)
class Op:
    """Uma cópia de pixels: ``img`` com o canto em ``pos`` (dispositivo), só dentro de ``clip``."""

    img: QImage
    pos: QPoint
    clip: QRect | None = None

    def rect(self) -> QRect:
        r = QRect(self.pos, self.img.size())
        return r if self.clip is None else r.intersected(self.clip)


@dataclass(frozen=True)
class Sobre:
    """Algo desenhado por cima de tudo (texto, ornamento): ``desenhar(p)`` com o painter do
    dispositivo já recortado; só é chamado quando a área toca ``rect``."""

    rect: QRect
    desenhar: Callable[[QPainter], None]


def compor(p: QPainter, area: QRect, fundo: QColor, ops: list[Op], sobre: list[Sobre] = ()) -> None:
    """Remonta ``area`` (dispositivo) do zero: fundo liso, as cópias de pixels e os textos por cima."""
    if area.isEmpty():
        return
    p.save()
    p.resetTransform()
    p.setClipRect(area)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    p.fillRect(area, fundo)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    for op in ops:
        r = op.rect().intersected(area)
        if r.isEmpty():
            continue
        p.drawImage(r, op.img, r.translated(-op.pos.x(), -op.pos.y()))
    for s in sobre:
        if s.rect.intersects(area):
            p.save()
            s.desenhar(p)
            p.restore()
    p.restore()


def unir(rects: list[QRect]) -> list[QRect]:
    """Junta retângulos que se tocam (menos repinturas pequenas sobrepostas)."""
    out: list[QRect] = []
    for r in rects:
        if r.isEmpty():
            continue
        r = QRect(r)
        mudou = True
        while mudou:
            mudou = False
            for o in list(out):
                if o.intersects(r):
                    r = r.united(o)
                    out.remove(o)
                    mudou = True
        out.append(r)
    return out


# ---------------------------------------------------------------- cena (camadas de uma tela)


class Camadas:
    """As camadas 1x de uma tela (``hud/images/telas/<nome>/``) e o JSON dela."""

    def __init__(self, nome: str, base: Path | None = None) -> None:
        d = (base or TELAS_DIR) / nome
        self.nome = nome
        self.meta: dict = json.loads((d / f"{nome}.json").read_text())
        self.np: dict[str, np.ndarray] = {}
        for c in self.meta["camadas"]:
            a = ler_png(d / f"{c}.png")
            if a is None:
                raise FileNotFoundError(d / f"{c}.png")
            self.np[c] = a

    def caixa(self, nome: str) -> tuple[int, int, int, int] | None:
        return caixa_alfa(self.np[nome])


def ok(nome: str, base: Path | None = None) -> bool:
    """A tela ``nome`` tem tudo o que precisa (JSON e todas as camadas)?"""
    d = (base or TELAS_DIR) / nome
    try:
        meta = json.loads((d / f"{nome}.json").read_text())
        return all((d / f"{c}.png").is_file() for c in meta["camadas"])
    except (OSError, ValueError, KeyError):
        return False


# ---------------------------------------------------------------- hora do dia (degraus)


@dataclass(frozen=True)
class Fase:
    modo: str  # "ocioso" | "cartao"
    looks: tuple[tuple[str, float], ...]  # pesos dos looks do cenario_ceu, em quartos
    lua: bool  # a lua aparece (some de dia)
    noite: bool  # vagalumes, estrelas
    luzes: float  # fração das janelas da cidade acesas (0..1)
    lanterna: bool  # lanterna acesa (apaga de dia)
    cochilo: bool  # a Condessa cochila (madrugada/tarde da noite, no Modo Discreto)
    dia: bool  # claro (a gata fica sentada)
    tarde: bool = False  # 12h–18h: de dia, parada, a Condessa do overlay cochila de vez em quando

    @property
    def grad(self) -> tuple:
        """O que muda a camada estática (céu e prédios graduados, lua, lanterna)."""
        return (self.modo, self.looks, self.lua, self.lanterna)


def _pesos(sky) -> dict[str, float]:
    try:
        from . import cenario_ceu
        return cenario_ceu.pesos(sky)
    except Exception:  # noqa: BLE001 - sem o cenário do céu, tudo como à noite
        return {"noite": 1.0} if sky.key == _sky.NIGHT.key else {"dia": 1.0}


def _quartos(w: dict[str, float]) -> tuple[tuple[str, float], ...]:
    q = {k: round(v * 4) / 4 for k, v in w.items()}
    q = {k: v for k, v in q.items() if v > 0} or {max(w, key=w.get): 1.0}
    tot = sum(q.values())
    return tuple(sorted((k, v / tot) for k, v in q.items()))


def fator_luzes(hora: int) -> float:
    """A cidade dorme: menos janelas acesas de madrugada."""
    if 23 <= hora or hora < 1:
        return 0.75
    if 1 <= hora < 4:
        return 0.45
    if 4 <= hora < 6:
        return 0.6
    return 1.0


def e_noite(sky) -> bool:
    return sky.key == _sky.NIGHT.key


def fase_em(now: datetime, cartao: bool = False) -> Fase:
    """Degraus da hora ``now``. ``modo`` é sempre "ocioso" (a tela do Modo Discreto é o Modo Discreto a
    qualquer hora); ``cartao=True`` marca "cartao" à noite (só informativo, nada usa hoje)."""
    s = _sky.sky_at(now)
    looks = _quartos(_pesos(s))
    noite = s.moon >= 0.5
    h = now.hour
    return Fase(
        modo="cartao" if cartao and e_noite(s) else "ocioso",
        looks=looks,
        lua=s.moon >= 0.3,
        noite=noite,
        luzes=min(1.0, s.lights / _sky.NIGHT.lights) * fator_luzes(h),
        lanterna=s.sun < 0.45,
        cochilo=h >= 23 or h < 7,
        dia=dict(looks).get("dia", 0.0) >= 0.5,
        tarde=12 <= h < 18,
    )


# ---------------------------------------------------------------- céu e prédios graduados


def _look(nome: str):
    try:
        from . import cenario_ceu
        return cenario_ceu.LOOKS.get(nome)
    except Exception:  # noqa: BLE001
        return None


def graduar(a: np.ndarray, looks: tuple[tuple[str, float], ...], forca: float, linhas: tuple[int, int],
            gradiente: bool = True) -> np.ndarray:
    """A camada noturna ``a`` (1x) puxada para as cores do céu da hora: em cada linha de célula, a cor
    do look (topo → horizonte entre ``linhas``) misturada com ``forca`` × o peso do que não é noite.
    Constante por célula (a camada é 1x): nada de degradê dentro de um pixel da arte."""
    w_noite = dict(looks).get("noite", 0.0)
    if w_noite >= 1.0 or forca <= 0:
        return a
    h = a.shape[0]
    y0, y1 = linhas
    t = np.clip((np.arange(h) - y0) / max(1, y1 - y0), 0.0, 1.0)
    alvo = np.zeros((h, 3))
    peso = 0.0
    for nome, w in looks:
        if nome == "noite":
            continue
        lk = _look(nome)
        if lk is None:
            continue
        tt = t ** lk.gama
        topo, hz = np.array(lk.topo, float), np.array(lk.horiz, float)
        cor = topo[None, :] * (1 - tt[:, None]) + hz[None, :] * tt[:, None] if gradiente else \
            np.repeat(hz[None, :], h, axis=0)
        alvo += w * cor
        peso += w
    if peso <= 0:
        return a
    alvo /= peso
    k = forca * peso
    out = a.copy()
    rgb = a[..., :3].astype(float)
    out[..., :3] = np.clip(np.rint(rgb * (1 - k) + alvo[:, None, :] * k), 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------- atores (folhas de sprite)


class Folha:
    """Folha recortada por ``hud/tools/telas_copiar.py`` (``atores/<nome>.{png,json}``): quadros de
    tamanho único, por tag, e o ponto de apoio no quadro."""

    CACHE = 48  # quadros ampliados guardados (recortados: ~0,5 MB cada na k = 3)

    def __init__(self, nome: str, base: Path | None = None) -> None:
        d = base or ATORES_DIR
        meta = json.loads((d / f"{nome}.json").read_text())
        a = ler_png(d / f"{nome}.png")
        if a is None:
            raise FileNotFoundError(d / f"{nome}.png")
        self.w, self.h = meta["quadro"]
        self.apoio = tuple(meta["apoio"])
        self.tags: dict[str, list[tuple[np.ndarray, int]]] = {}
        self.ids: dict[str, list[int]] = {}  # quadros iguais pixel a pixel têm o mesmo id
        vistos: dict[bytes, int] = {}
        for tag, qs in meta["tags"].items():
            lst, ids = [], []
            for q in qs:
                f = a[q["y"]:q["y"] + self.h, q["x"]:q["x"] + self.w]
                lst.append((f, int(q["ms"])))
                ids.append(vistos.setdefault(f.tobytes(), len(vistos)))
            self.tags[tag], self.ids[tag] = lst, ids
        self._cache: OrderedDict[tuple, QImage] = OrderedDict()

    def imagem(self, tag: str, i: int, kx: float, ky: float) -> tuple[QImage, QPoint]:
        """Quadro ``i`` da tag, recortado aos pixels visíveis e ampliado por vizinho mais próximo
        (``kx``×``ky``): (imagem, canto dela dentro do quadro ampliado)."""
        chave = (self.ids[tag][i], kx, ky)
        got = self._cache.get(chave)
        if got is None:
            f = self.tags[tag][i][0]
            cx = caixa_alfa(f)
            if cx is None:
                got = (QImage(), QPoint(0, 0))
            else:
                x0, y0, x1, y1 = cx
                base = para_qimage(f[y0:y1 + 1, x0:x1 + 1])
                ox, oy = round(x0 * kx), round(y0 * ky)
                w, h = round((x1 + 1) * kx) - ox, round((y1 + 1) * ky) - oy
                img = base.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                                  Qt.TransformationMode.FastTransformation)
                got = (img, QPoint(ox, oy))
            self._cache[chave] = got
            while len(self._cache) > self.CACHE:
                self._cache.popitem(last=False)
        else:
            self._cache.move_to_end(chave)
        return got


class Ator:
    """Um loop de uma ``Folha`` colado com o apoio em ``apoio`` (dispositivo), escala ``k`` (× a escala
    da tela ``s``). ``definir`` troca tag/escala/lugar; ``tick`` avança pelo relógio."""

    def __init__(self, folha: Folha) -> None:
        self.folha = folha
        self.tag: str | None = None
        self.kx = self.ky = 1.0
        self.apoio = QPoint(0, 0)
        self.t0 = 0.0
        self.i = 0

    def rect(self) -> QRect:
        if self.tag is None:
            return QRect()
        f = self.folha
        x = self.apoio.x() - round(f.apoio[0] * self.kx)
        y = self.apoio.y() - round(f.apoio[1] * self.ky)
        return QRect(x, y, round(f.w * self.kx), round(f.h * self.ky))

    def definir(self, tag: str | None, k: float, apoio: QPoint, mono: float) -> list[QRect]:
        """Troca o que toca; devolve os retângulos sujos (antes e depois) se mudou."""
        if (tag, k, apoio) == (self.tag, self.kx, self.apoio):
            return []
        antes = self.rect()
        if tag != self.tag:
            self.t0, self.i = mono, 0
        self.tag, self.kx, self.ky, self.apoio = tag, k, k, QPoint(apoio)
        if tag is not None:
            self.i = self._indice(mono)[0]
        return [r for r in (antes, self.rect()) if not r.isEmpty()]

    def _indice(self, mono: float) -> tuple[int, float]:
        """(quadro em ``mono``, instante da próxima troca)."""
        qs = self.folha.tags[self.tag]
        total = sum(ms for _, ms in qs) / 1000.0
        if total <= 0:
            return 0, mono + 3600
        t = (mono - self.t0) % total
        acc = 0.0
        for i, (_, ms) in enumerate(qs):
            acc += ms / 1000.0
            if t < acc:
                return i, mono + (acc - t)
        return len(qs) - 1, mono + 0.05

    def tick(self, mono: float) -> tuple[bool, float]:
        if self.tag is None:
            return False, mono + 3600
        i, prazo = self._indice(mono)
        ids = self.folha.ids[self.tag]
        mudou = ids[i] != ids[self.i]
        self.i = i
        return mudou, max(prazo, mono + 0.005)

    def op(self) -> Op | None:
        if self.tag is None:
            return None
        img, off = self.folha.imagem(self.tag, self.i, self.kx, self.ky)
        if img.isNull():
            return None
        return Op(img, self.rect().topLeft() + off)


# ---------------------------------------------------------------- vento e piscas (degraus)


@dataclass
class Rajada:
    inicio: float
    forca: float
    sobe: float
    segura: float
    desce: float

    def valor(self, t: float) -> float:
        d = t - self.inicio
        if d <= 0:
            return 0.0
        if d < self.sobe:
            return self.forca * _suave(d / self.sobe)
        d -= self.sobe
        if d < self.segura:
            return self.forca
        d -= self.segura
        return self.forca * (1 - _suave(d / self.desce)) if d < self.desce else 0.0

    @property
    def fim(self) -> float:
        return self.inicio + self.sobe + self.segura + self.desce


def _suave(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Vento:
    """1 em calma + rajadas a cada ``intervalo`` s (como o ``cenario_vento``, numa versão curta)."""

    def __init__(self, rng: random.Random, intervalo=(20.0, 60.0), primeira=(6.0, 20.0)) -> None:
        self.rng, self.intervalo, self.primeira = rng, intervalo, primeira
        self.rajadas: list[Rajada] = []

    def _nova(self, inicio: float) -> Rajada:
        r = self.rng
        return Rajada(inicio, r.uniform(0.7, 1.0), r.uniform(1.0, 1.4), r.uniform(1.5, 3.0),
                      r.uniform(1.8, 2.6))

    def garantir(self, t: float) -> None:
        if not self.rajadas or self.rajadas[-1].fim < t - 120:  # voltou depois de muito tempo
            self.rajadas = [self._nova(t + self.rng.uniform(*self.primeira))]
        while self.rajadas[-1].inicio < t + 10:
            self.rajadas.append(self._nova(self.rajadas[-1].inicio + self.rng.uniform(*self.intervalo)))
        while len(self.rajadas) > 2 and self.rajadas[0].fim < t - 30:
            self.rajadas.pop(0)

    def forca(self, t: float) -> float:
        return 1.0 + sum(r.valor(t) for r in self.rajadas)

    def em_rajada(self, t: float) -> bool:
        return any(r.inicio <= t < r.fim for r in self.rajadas)


@dataclass(frozen=True)
class Faixa:
    """Uma peça que balança: ``v = ganho·W(t−lag)·sen(2π(t−lag)/T + φ)``, em níveis −max..+max."""

    ganho: float
    lag: float
    periodo: float
    fase: float
    maximo: int = 1


HISTERESE = 0.15


class Balanco:
    """Níveis inteiros (células) de várias faixas com histerese; vizinhas a no máximo 1 célula (a
    cadeia parte da primeira). ``tick`` diz quando um nível muda e prevê a próxima mudança."""

    PASSO = 0.04
    HORIZONTE = 3.0

    def __init__(self, faixas: list[Faixa], vento: Vento) -> None:
        self.faixas, self.vento = faixas, vento
        self.niveis = tuple(0 for _ in faixas)

    def _niveis(self, t: float, antes: tuple[int, ...]) -> tuple[int, ...]:
        out, ant = [], None
        for fx, n in zip(self.faixas, antes, strict=True):
            tt = t - fx.lag
            v = fx.ganho * self.vento.forca(tt) * math.sin(2 * math.pi * tt / fx.periodo + fx.fase)
            while n < fx.maximo and v > n + 0.5 + HISTERESE:
                n += 1
            while n > -fx.maximo and v < n - 0.5 - HISTERESE:
                n -= 1
            if ant is not None:
                n = max(ant - 1, min(ant + 1, n))
            out.append(n)
            ant = n
        return tuple(out)

    def tick(self, mono: float) -> tuple[bool, float]:
        self.vento.garantir(mono)
        novo = self._niveis(mono, self.niveis)
        mudou = novo != self.niveis
        self.niveis = novo
        t = mono
        while t < mono + self.HORIZONTE:
            t += self.PASSO
            if self._niveis(t, novo) != novo:
                return mudou, t
        return mudou, mono + self.HORIZONTE


class Janelas:
    """Janelas da cidade (caixas de células): acesas = a camada ``cidade`` recortada à janela, apagadas
    = a ``cidade_apagada``. Uma troca por vez, a cada ``intervalo`` s, rumo à fração da hora; parada na
    fração, de vez em quando uma acende e outra apaga (a cidade não congela)."""

    def __init__(self, caixas: list, rng: random.Random, intervalo=(5.0, 14.0)) -> None:
        self.caixas = [tuple(c) for c in caixas]
        self.rng, self.intervalo = rng, intervalo
        self.ordem = list(range(len(self.caixas)))
        rng.shuffle(self.ordem)
        self.acesas: set[int] = set()
        self.prox = 0.0

    def alvo(self, frac: float) -> int:
        return max(0, min(len(self.caixas), round(len(self.caixas) * frac)))

    def iniciar(self, frac: float, mono: float) -> None:
        self.acesas = set(self.ordem[:self.alvo(frac)])
        self.prox = mono + self.rng.uniform(*self.intervalo)

    def tick(self, mono: float, frac: float) -> tuple[list[int], float]:
        """(janelas que trocaram, próximo prazo)."""
        if mono < self.prox:
            return [], self.prox
        self.prox = mono + self.rng.uniform(*self.intervalo)
        n, alvo = len(self.acesas), self.alvo(frac)
        apagadas = [i for i in range(len(self.caixas)) if i not in self.acesas]
        trocas: list[int] = []
        if n < alvo and apagadas:
            trocas.append(self.rng.choice(apagadas))
        elif n > alvo:
            trocas.append(self.rng.choice(sorted(self.acesas)))
        elif self.acesas and apagadas and self.rng.random() < 0.5:
            trocas += [self.rng.choice(sorted(self.acesas)), self.rng.choice(apagadas)]
        for i in trocas:
            self.acesas ^= {i}
        return trocas, self.prox


class Piscas:
    """Pontos que aparecem e somem (vagalumes, poeira na luz, estrelas): cada um com o seu tempo
    aceso/apagado e, aceso, um degrau de deriva (``dy`` = −1 célula no meio do tempo aceso)."""

    def __init__(self, n: int, rng: random.Random, aceso=(2.5, 7.0), apagado=(1.5, 5.0),
                 deriva: bool = True) -> None:
        self.rng, self.aceso, self.apagado, self.deriva = rng, aceso, apagado, deriva
        self.vis = [False] * n
        self.dy = [0] * n
        self.troca = [0.0] * n  # quando muda a visibilidade
        self.meio = [0.0] * n  # quando deriva (aceso)

    def iniciar(self, mono: float, ligado: bool) -> None:
        for i in range(len(self.vis)):
            self.vis[i] = ligado and self.rng.random() < 0.55
            self.dy[i] = 0
            dur = self.rng.uniform(*(self.aceso if self.vis[i] else self.apagado))
            self.troca[i] = mono + self.rng.uniform(0.2, dur) if ligado else math.inf
            self.meio[i] = (mono + self.troca[i]) / 2 if self.vis[i] and self.deriva else math.inf

    def tick(self, mono: float, ligado: bool) -> tuple[list[tuple[int, bool, int, bool, int]], float]:
        """([(i, vis antes, dy antes, vis agora, dy agora)], próximo prazo)."""
        mudou = []
        for i in range(len(self.vis)):
            antes = (self.vis[i], self.dy[i])
            if not ligado:
                self.vis[i], self.dy[i] = False, 0
                self.troca[i], self.meio[i] = math.inf, math.inf
            else:
                if self.troca[i] == math.inf:
                    self.troca[i] = mono + self.rng.uniform(*self.apagado)
                if mono >= self.meio[i]:
                    self.dy[i], self.meio[i] = -1, math.inf
                if mono >= self.troca[i]:
                    self.vis[i] = not self.vis[i]
                    self.dy[i] = 0
                    dur = self.rng.uniform(*(self.aceso if self.vis[i] else self.apagado))
                    self.troca[i] = mono + dur
                    self.meio[i] = mono + dur / 2 if self.vis[i] and self.deriva else math.inf
            if (self.vis[i], self.dy[i]) != antes:
                mudou.append((i, antes[0], antes[1], self.vis[i], self.dy[i]))
        prazos = [t for t in self.troca + self.meio if t != math.inf]
        return mudou, (min(prazos) if prazos else mono + 3600)


def glifo_z(n: int) -> list[str]:
    """Um "Z" de ``n``×``n`` células (linha de cima, diagonal, linha de baixo)."""
    out = []
    for y in range(n):
        if y in (0, n - 1):
            out.append("#" * n)
        else:
            x = n - 1 - y
            out.append("".join("#" if i == x else "." for i in range(n)))
    return out


def bitmap(linhas: list[str], cores: dict[str, str]) -> np.ndarray:
    """Desenho em texto (um caractere por célula; '.' = vazio) → camada 1x RGBA."""
    h, w = len(linhas), max(len(lin) for lin in linhas)
    a = np.zeros((h, w, 4), np.uint8)
    for y, lin in enumerate(linhas):
        for x, ch in enumerate(lin):
            if ch in cores:
                c = QColor(cores[ch])
                a[y, x] = (c.red(), c.green(), c.blue(), 255)
    return a


def contorno(linhas: list[str], fora: str = "o") -> list[str]:
    """Põe uma borda de 1 célula (``fora``) em volta do desenho (8 vizinhos), com 1 de folga."""
    h, w = len(linhas) + 2, max(len(lin) for lin in linhas) + 2
    g = [["."] * w for _ in range(h)]
    for y, lin in enumerate(linhas):
        for x, ch in enumerate(lin):
            if ch != ".":
                g[y + 1][x + 1] = ch
    out = [r[:] for r in g]
    for y in range(h):
        for x in range(w):
            if g[y][x] == "." and any(0 <= y + dy < h and 0 <= x + dx < w
                                      and g[y + dy][x + dx] not in (".", fora)
                                      for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                out[y][x] = fora
    return ["".join(r) for r in out]


# ---------------------------------------------------------------- estado dela (texto)

ESTADOS = {"sleeping": "DORMINDO", "listening": "OUVINDO", "thinking": "PENSANDO", "speaking": "FALANDO"}


def estado_texto(magui: str | None, cochilando: bool = False) -> str:
    """O estado real dela para a placa: DORMINDO/COCHILANDO, OUVINDO, PENSANDO, FALANDO ou ACORDADA."""
    if magui in (None, "sleeping"):
        return "COCHILANDO" if cochilando else "DORMINDO"
    return ESTADOS.get(magui, "ACORDADA")


# ---------------------------------------------------------------- cena (base das duas telas)


class CenaBase:
    """O que as duas telas têm em comum: camadas no dispositivo para a escala da tela e a hora, os dois
    atores e as cópias de pixels (``Op``) por nome de camada. Subclasses: ``grade_para``,
    ``graduadas``, ``reiniciar``, ``estado``, ``tick``, ``ops`` e ``sobre``."""

    NOME = ""
    FUNDO = "#0e0b16"

    def __init__(self, camadas: Camadas, condessa: Folha, gata: Folha,
                 rng: random.Random | None = None) -> None:
        self.cam = camadas
        self.rng = rng or random.Random()
        self.condessa = Ator(condessa)
        self.gata = Ator(gata)
        self.grade: Grade | None = None
        self.s = 1.0
        self.dev: dict[str, tuple[QImage, QPoint]] = {}
        self._chave: tuple | None = None
        self.fase: Fase | None = None
        self.magui: str | None = "sleeping"
        #: o estado da Condessa comum a todas as telas (``condessa_estado.Estado``): quem cria a cena liga
        #: (``WiredUI``/overlay); sem ele, a regra pura com o ``magui`` daqui
        self.fonte_estado = None
        self._estado_aplicado: tuple | None = None

    def estado_condessa(self, magui: str | None = None):
        """O ``condessa_estado.Estado`` de agora (da fonte comum, ou a regra pura)."""
        from . import condessa_estado as ce
        if self.fonte_estado is not None:
            e = self.fonte_estado()
            if e is not None:
                return e
        return ce.estado(datetime.now(), self.magui if magui is None else magui)

    def estado_mudou(self, mono: float) -> list[QRect]:
        """Chamado no ``tick``: se o estado comum mudou (atividade, fala, humor), reaplica a pose."""
        e = self.estado_condessa()
        chave = (e.atividade, e.fala, e.humor)
        if chave == self._estado_aplicado:
            return []
        return self.estado(mono, self.magui)

    # -- a implementar
    def grade_para(self, s: float) -> Grade:
        raise NotImplementedError

    def graduadas(self, fase: Fase) -> dict[str, np.ndarray]:
        """Camadas 1x que mudam com a hora (as outras vão como estão)."""
        return {}

    def reiniciar(self, mono: float) -> None:
        """Estado vivo do zero para a fase nova (sem animação: a tela inteira vai ser refeita)."""

    def estado(self, mono: float, magui: str | None) -> list[QRect]:
        return []

    def tick(self, mono: float) -> tuple[list[QRect], float]:
        return [], mono + 3600

    def ops(self) -> list[Op]:
        raise NotImplementedError

    def sobre(self) -> list[Sobre]:
        return []

    # -- comum
    def pt(self, x: float, y: float) -> QPoint:
        """Ponto do espaço 2560×1440 → dispositivo."""
        return QPoint(round(x * self.s), round(y * self.s))

    def rect(self, x: float, y: float, w: float, h: float) -> QRect:
        a, b = self.pt(x, y), self.pt(x + w, y + h)
        return QRect(a, QSize(b.x() - a.x(), b.y() - a.y()))

    def preparar(self, size: QSize, fase: Fase, mono: float) -> bool:
        """Camadas no dispositivo para ``size`` e a hora; True se refez (a tela inteira muda)."""
        chave = (size.width(), size.height(), fase.grad)
        self.fase = fase
        if chave == self._chave:
            return False
        self.s = size.width() / TELA_W
        self.grade = self.grade_para(self.s)
        grad = self.graduadas(fase)
        self.dev = {}
        for nome, a in self.cam.np.items():
            a = grad.get(nome, a)
            cx = caixa_alfa(a)
            if cx is not None:
                self.dev[nome] = ampliar(a, self.grade, cx)
        self._chave = chave
        self.reiniciar(mono)
        self.estado(mono, self.magui)
        return True

    def op(self, nome: str, dx: int = 0, dy: int = 0, clip: QRect | None = None) -> Op | None:
        """A camada ``nome`` deslocada ``dx``,``dy`` células, recortada a ``clip`` (já deslocado)."""
        d = self.dev.get(nome)
        if d is None:
            return None
        img, pos = d
        g = self.grade
        return Op(img, QPoint(pos.x() + g.dx(dx), pos.y() + g.dy(dy)), clip)

    def cel(self, caixa, dx: int = 0, dy: int = 0) -> QRect:
        """Caixa de células (inclusiva) → dispositivo, deslocada ``dx``,``dy`` células."""
        g = self.grade
        return g.rect(*caixa).translated(g.dx(dx), g.dy(dy))

    def atores_ops(self) -> list[Op]:
        return [o for o in (self.gata.op(), self.condessa.op()) if o is not None]

    def tick_atores(self, mono: float) -> tuple[list[QRect], float]:
        sujos, prazo = [], mono + 3600
        for a in (self.gata, self.condessa):
            m, t = a.tick(mono)
            prazo = min(prazo, t)
            if m:
                sujos.append(a.rect())
        return sujos, prazo

    def mascote_rect(self) -> QRect:
        return self.condessa.rect()


__all__ = ["ATORES_DIR", "Ator", "Balanco", "Camadas", "CenaBase", "ESTADOS", "Faixa", "Fase", "Folha",
           "Grade", "Janelas", "Op", "Piscas", "Sobre", "TELAS_DIR", "TELA_H", "TELA_W", "Vento", "ampliar",
           "bitmap", "caixa_alfa", "compor", "contorno", "e_noite", "estado_texto", "fase_em", "glifo_z",
           "graduar", "ler_png", "ok", "para_qimage", "unir"]

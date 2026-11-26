"""Vento no palco (camada "frente"): o estandarte do gato e as plantas balançam.

Três objetos (``palco.Elemento``), cada um em peças rígidas preparadas por
``hud/tools/cenario_vento_preparar.py`` (``hud/images/palco/vento/``):

- **estandarte**: o corpo com o gato fica preso na vara; a ponta em 3 faixas (``barra``, ``meio``,
  ``ponta``), de cima para baixo;
- **planta_ponte** (o vaso na ponte): ``folhas`` de baixo e ``copa``; o pé das folhas fica no vaso;
- **planta_varanda** (a planta alta ao lado do computador): ``folhas`` de baixo e ``copa``.

Movimento: só translação horizontal, em **pixels da arte** (a célula medida de cada objeto, que em
2560×1440 é 5 px no estandarte e na planta da ponte e 4 px na planta do computador), nada esticado ou
reamostrado. Cada peça segue ``v(t) = ganho · W(t − atraso) · (1 − cos(2π(t − lag)/T + φ)) / 2`` e
vira um nível inteiro com histerese (``HISTERESE``): o cosseno segura nos extremos, a histerese não
deixa tremer na borda de um nível, e a ponta tem ``lag`` maior que a base (chega depois). Duas peças
vizinhas nunca ficam a mais de 1 célula uma da outra (a cadeia parte do que está preso). ``W`` é o
vento, comum aos três: 1 em calma e, a cada 20–60 s, uma rajada (sobe ~1,2 s, segura 1,5–3 s, desce
~2,2 s); cada objeto a sente com o seu atraso (o vento vem da esquerda) e tem período e fase
próprios (fora de fase entre si). Ciclos de 3,8–5,3 s.

Desenho (o que custa pouco e não borra): tudo nos pixels do dispositivo. Para cada objeto, na escala
``s`` do painter e na hora do dia (``sky.key``), uma vez:

1. **repouso**: a área do objeto tirada das próprias camadas do palco (``palco.paint_camadas``, o
   mesmo caminho do cache da tela, já graduado pela hora: a peça sai com a cor da noite ou do dia);
2. **plate**: o mesmo, mas com a frente "limpa" (os *clean plates* colados na ``frente.webp``, com o
   véu e a gradação do ``cenario_ceu.graduar`` da hora), no mesmo caminho do palco: camada no
   dispositivo, colada 1:1 em ``palco.origem_dispositivo`` (``palco._colar``);
3. as peças são os pixels em que (1) e (2) diferem, com o rótulo da peça (``<objeto>_pecas.png``).

Um quadro = o repouso com as peças trocadas pelo plate e redesenhadas deslocadas (cópia de pixels,
sem reamostrar); só os pixels que **diferem do repouso** vão para a tela (o resto do cache fica
intocado; nada de buraco: onde a peça saiu entra o plate). Em repouso não se desenha nada. Os
quadros ficam em cache por níveis. ``tick`` só diz "mudou" quando um nível muda e devolve como prazo
o próximo instante em que algum nível vai mudar (previsto), então entre um passo e outro não há
trabalho nenhum.

Limitação: onde a peça sai e o que está atrás é céu (fundo do palco), o plate é o céu da camada
fixa: uma nuvem ou janela animada do ``cenario_ceu`` passando bem atrás não aparece nessa faixa de
1–2 células enquanto a peça está deslocada.
"""

from __future__ import annotations

import json
import logging
import math
import random
from dataclasses import dataclass, field

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap, QTransform

from . import palco

log = logging.getLogger(__name__)

VENTO_DIR = palco.PALCO_DIR / "vento"
HISTERESE = 0.15  # o nível sobe só em L + 0,5 + h e desce só em L − 0,5 − h
PASSO_PREVISAO = 0.04  # s: varredura do próximo passo (refinada por bissecção)
HORIZONTE = 4.0  # s: até onde se procura o próximo passo
CACHE_QUADROS = 24  # quadros guardados por objeto (por escala e hora)


@dataclass(frozen=True)
class Peca:
    nome: str
    ganho: float  # amplitude (em células) com vento de calma
    lag: float  # s: atraso em relação ao começo do objeto (ação sobreposta)
    maximo: int  # nível máximo (células)


@dataclass(frozen=True)
class Objeto:
    nome: str
    periodo: float  # s
    fase: float  # rad
    atraso: float  # s: quando a rajada chega aqui (o vento vem da esquerda)
    pecas: tuple[Peca, ...]  # na ordem da cadeia: da que está presa para a ponta
    inclinar: float = 0.4  # com rajada, o quanto a peça fica inclinada (não volta toda ao repouso)


# Os nomes das peças são os de ``vento.json`` (rótulos de cima para baixo).
OBJETOS: tuple[Objeto, ...] = (
    Objeto("planta_ponte", periodo=3.8, fase=1.3, atraso=0.0, pecas=(
        Peca("folhas", 0.7, 0.0, 1), Peca("copa", 1.2, 0.3, 2))),
    Objeto("estandarte", periodo=4.6, fase=0.0, atraso=0.4, pecas=(
        Peca("barra", 0.55, 0.0, 1), Peca("meio", 0.85, 0.22, 2), Peca("ponta", 1.25, 0.45, 2))),
    Objeto("planta_varanda", periodo=5.3, fase=2.6, atraso=0.9, pecas=(
        Peca("folhas", 0.7, 0.0, 1), Peca("copa", 1.15, 0.35, 2))),
)


def _suave(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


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


class Vento:
    """O vento comum aos objetos: 1 em calma, + as rajadas (a cada 20–60 s)."""

    INTERVALO = (20.0, 60.0)

    def __init__(self, rng: random.Random | None = None, primeira: tuple[float, float] = (8.0, 30.0)):
        self.rng = rng or random.Random()
        self.rajadas: list[Rajada] = []
        self._primeira = primeira

    def _garantir(self, t: float) -> None:
        if not self.rajadas:
            self.rajadas.append(self._nova(t + self.rng.uniform(*self._primeira)))
        while self.rajadas[-1].inicio < t + HORIZONTE + 5:
            self.rajadas.append(self._nova(self.rajadas[-1].inicio + self.rng.uniform(*self.INTERVALO)))
        while len(self.rajadas) > 2 and self.rajadas[0].fim < t - 30:
            self.rajadas.pop(0)

    def _nova(self, inicio: float) -> Rajada:
        r = self.rng
        return Rajada(inicio, forca=r.uniform(0.7, 1.0), sobe=r.uniform(1.0, 1.4), segura=r.uniform(1.5, 3.0),
                      desce=r.uniform(1.8, 2.6))

    def forca(self, t: float) -> float:
        """W(t) ≥ 1 (só lê; as rajadas já têm de estar geradas até ``t``)."""
        return 1.0 + sum(r.valor(t) for r in self.rajadas)


def _niveis_brutos(obj: Objeto, vento: Vento, t: float, antes: list[int]) -> list[int]:
    """Níveis com histerese a partir de ``antes`` (sem a restrição da cadeia)."""
    out = []
    for pc, n in zip(obj.pecas, antes, strict=True):
        tt = t - pc.lag
        w = vento.forca(tt - obj.atraso)
        v = pc.ganho * (w * (1 - math.cos(2 * math.pi * tt / obj.periodo + obj.fase)) / 2
                        + (w - 1) * obj.inclinar)
        while n < pc.maximo and v > n + 0.5 + HISTERESE:
            n += 1
        while n > 0 and v < n - 0.5 - HISTERESE:
            n -= 1
        out.append(n)
    return out


def _cadeia(brutos: list[int]) -> tuple[int, ...]:
    """Peças vizinhas a no máximo 1 célula (a primeira, presa ao que não mexe, a no máximo 1)."""
    out, ant = [], 0
    for n in brutos:
        ant = max(ant - 1, min(ant + 1, n))
        out.append(ant)
    return tuple(out)


# ---------------------------------------------------------------- dados preparados (px da arte)


@dataclass
class Dados:
    caixa: tuple[int, int, int, int]
    celula: float
    nomes: list[str]
    fundo: QImage  # plate da caixa (RGBA, px da arte)
    rotulos: np.ndarray  # (h, w) uint8


_DADOS: dict[str, Dados | None] = {}


def dados(nome: str) -> Dados | None:
    if nome not in _DADOS:
        try:
            meta = json.loads((VENTO_DIR / "vento.json").read_text())[nome]
            fundo = QImage(str(VENTO_DIR / f"{nome}_fundo.png"))
            rot = QImage(str(VENTO_DIR / f"{nome}_pecas.png"))
            rot = rot.convertToFormat(QImage.Format.Format_Grayscale8)
            if fundo.isNull() or rot.isNull():
                raise FileNotFoundError(nome)
            _DADOS[nome] = Dados(tuple(meta["caixa"]), float(meta["celula"]), list(meta["pecas"]),
                                 fundo.convertToFormat(QImage.Format.Format_ARGB32), _qimg_cinza(rot))
        except (OSError, KeyError, ValueError):
            log.warning("vento: sem os dados de %s em %s", nome, VENTO_DIR)
            _DADOS[nome] = None
    return _DADOS[nome]


def _qimg_cinza(im: QImage) -> np.ndarray:
    w, h, bpl = im.width(), im.height(), im.bytesPerLine()
    a = np.frombuffer(im.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)
    return a[:, :w].copy()


def _qimg_np(im: QImage) -> np.ndarray:
    """QImage ARGB32_Premultiplied → array (h, w, 4) uint8 (B, G, R, A), cópia."""
    w, h, bpl = im.width(), im.height(), im.bytesPerLine()
    a = np.frombuffer(im.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)
    return a[:, :w * 4].reshape(h, w, 4).copy()


def _np_qimg(a: np.ndarray) -> QImage:
    h, w = a.shape[:2]
    a = np.ascontiguousarray(a)
    return QImage(a.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()


def _escala_arte() -> tuple[QRectF, float]:
    """(onde a camada da frente cai na base 1920, base por pixel da arte guardada)."""
    cr = palco.camada_rect()
    pm = palco._camada(str(palco.FRENTE_PATH))
    largura = pm.width() if pm is not None else round(palco.CROP_SRC[2] * palco.STORE_SCALE)
    return cr, cr.width() / largura


def caixa_base(d: Dados, folga_px: float) -> QRectF:
    """A caixa do objeto (px da arte) na base 1920, com ``folga_px`` (px da arte) dos dois lados."""
    cr, k = _escala_arte()
    x0, y0, x1, y1 = d.caixa
    return QRectF(cr.left() + (x0 - folga_px) * k, cr.top() + y0 * k, (x1 - x0 + 2 * folga_px) * k,
                  (y1 - y0) * k)


# ---------------------------------------------------------------- a frente limpa (com hora do dia)

_LIMPA: dict[tuple, QPixmap] = {}


def frente_limpa(sky) -> QPixmap | None:
    """A frente com os plates de todos os objetos colados, com o véu e a gradação da hora."""
    key = () if sky is None else tuple(sky.key)
    pm = _LIMPA.get(key)
    if pm is not None:
        return pm
    base = palco._camada(str(palco.FRENTE_PATH))
    if base is None:
        return None
    pm = QPixmap(base)
    p = QPainter(pm)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    for o in OBJETOS:
        d = dados(o.nome)
        if d is not None:
            p.drawImage(d.caixa[0], d.caixa[1], d.fundo)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)  # o véu, como _com_veu
    p.fillRect(pm.rect(), palco._veu(*palco.VEU_FRENTE))
    p.end()
    mod = palco.cenario_mod("cenario_ceu")
    if sky is not None and mod is not None and hasattr(mod, "graduar"):
        pm = mod.graduar("frente", pm, sky)
    _LIMPA.clear()  # uma hora do dia por vez
    _LIMPA[key] = pm
    return pm


_LIMPA_DISP: dict[tuple, QPixmap] = {}


def _frente_limpa_disp(s: float, sky) -> QPixmap | None:
    """A frente limpa no dispositivo, como ``palco._no_dispositivo(s, sky, "frente")`` faz com a
    frente de verdade (o mesmo desenho, para sair igual fora das peças); colada com ``palco._colar``."""
    camada = frente_limpa(sky)
    if camada is None:
        return None
    pal = palco.PALCO
    dw, dh = round(pal.width() * s), round(pal.height() * s)
    key = (dw, dh, () if sky is None else tuple(sky.key))
    pm = _LIMPA_DISP.get(key)
    if pm is None:
        pm = QPixmap(dw, dh)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        q.scale(s, s)
        q.translate(-pal.left(), -pal.top())
        q.drawPixmap(palco.camada_rect(), camada, QRectF(camada.rect()))
        q.end()
        _LIMPA_DISP.clear()
        _LIMPA_DISP[key] = pm
    return pm


def _area(x0: int, y0: int, w: int, h: int, s: float, pintar) -> np.ndarray:
    """Pinta (painter na base 1920 escalada, como na tela) e devolve a área do dispositivo."""
    im = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.translate(-x0, -y0)
    p.scale(s, s)
    pintar(p)
    p.end()
    return _qimg_np(im)


# ---------------------------------------------------------------- um objeto nos pixels do dispositivo


@dataclass
class Render:
    """Um objeto numa escala e numa hora: repouso, base (peças trocadas pelo plate), rótulos."""

    x0: int
    y0: int
    repouso: np.ndarray  # (h, w, 4)
    plate: np.ndarray  # a mesma área com a frente limpa (o que fica atrás das peças)
    base: np.ndarray
    rotulos: np.ndarray  # (h, w) 0 = parado
    passo: int  # px do dispositivo por célula da arte
    quadros: dict = field(default_factory=dict)

    def quadro(self, niveis: tuple[int, ...]) -> np.ndarray:
        """Os pixels do quadro (pré-multiplicado); onde não muda nada em relação ao repouso, A = 0."""
        q = self.quadros.get(niveis)
        if q is not None:
            return q
        out = self.base.copy()
        w = out.shape[1]
        for i, n in enumerate(niveis, start=1):
            ys, xs = np.nonzero(self.rotulos == i)
            xd = xs + n * self.passo
            ok = (xd >= 0) & (xd < w)
            out[ys[ok], xd[ok]] = self.repouso[ys[ok], xs[ok]]
        muda = np.any(out != self.repouso, axis=-1)
        out[~muda] = 0
        if len(self.quadros) >= CACHE_QUADROS:
            self.quadros.pop(next(iter(self.quadros)))
        self.quadros[niveis] = out
        return out

    def imagem(self, niveis: tuple[int, ...]) -> QImage:
        key = ("img", niveis)
        im = self.quadros.get(key)
        if im is None:
            im = _np_qimg(self.quadro(niveis))
            self.quadros[key] = im
        return im


def _mapear_rotulos(d: Dados, x0: int, y0: int, w: int, h: int, s: float) -> np.ndarray:
    """Rótulo da arte para cada pixel do dispositivo da área (vizinho mais próximo)."""
    cr, k = _escala_arte()
    o, pal = palco.origem_dispositivo(s), palco.PALCO  # as camadas são coladas 1:1 em ``o``
    bx = (np.arange(x0, x0 + w) - o.x() + 0.5) / s + pal.left()
    by = (np.arange(y0, y0 + h) - o.y() + 0.5) / s + pal.top()
    xs = np.floor((bx - cr.left()) / k).astype(int) - d.caixa[0]
    ys = np.floor((by - cr.top()) / k).astype(int) - d.caixa[1]
    rh, rw = d.rotulos.shape
    okx, oky = (xs >= 0) & (xs < rw), (ys >= 0) & (ys < rh)
    out = np.zeros((h, w), np.uint8)
    sub = d.rotulos[np.clip(ys, 0, rh - 1)][:, np.clip(xs, 0, rw - 1)]
    out[np.ix_(oky, okx)] = sub[np.ix_(oky, okx)]
    return out


def _espalhar(rot: np.ndarray, alvo: np.ndarray, voltas: int = 5) -> np.ndarray:
    """Dá a cada pixel de ``alvo`` sem rótulo o rótulo de um vizinho (até ``voltas`` px: a borda
    misturada da escala). Primeiro na mesma linha (a faixa de cada peça não invade a vizinha), depois
    em cima/embaixo (a franja de baixo da ponta)."""
    rot = rot.copy()
    for vizinhos in (((0, 1), (0, -1)), ((1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1))):
        for _ in range(voltas):
            falta = alvo & (rot == 0)
            if not falta.any():
                return rot
            viz = np.zeros_like(rot)
            for dy, dx in vizinhos:
                sh = np.roll(np.roll(rot, dy, 0), dx, 1)
                viz = np.where(viz == 0, sh, viz)
            rot = np.where(falta, viz, rot)
    return rot


def construir(obj: Objeto, d: Dados, s: float, sky) -> Render | None:
    folga = max(p.maximo for p in obj.pecas) * d.celula + 2
    r = caixa_base(d, folga)
    x0, y0 = math.floor(r.left() * s), math.floor(r.top() * s)
    w, h = math.ceil(r.right() * s) - x0, math.ceil(r.bottom() * s) - y0
    fundo, limpo = palco._no_dispositivo(s, sky, "fundo"), _frente_limpa_disp(s, sky)
    if fundo is None or limpo is None:
        return None

    def com_limpo(p: QPainter) -> None:  # o que ``paint_camadas`` faz, com a frente limpa
        palco._colar(p, fundo, None)
        palco._colar(p, limpo, None)

    repouso = _area(x0, y0, w, h, s, lambda p: palco.paint_camadas(p, s, sky=sky))
    plate = _area(x0, y0, w, h, s, com_limpo)
    difere = np.any(repouso != plate, axis=-1)
    rot = _espalhar(_mapear_rotulos(d, x0, y0, w, h, s), difere)
    rot = np.where(difere, rot, 0).astype(np.uint8)
    base = np.where((rot > 0)[..., None], plate, repouso)
    _, k = _escala_arte()
    passo = max(1, round(d.celula * k * s))
    return Render(x0, y0, repouso, plate, base, rot, passo)


_RENDERS: dict[tuple, Render | None] = {}


def render(obj: Objeto, s: float, sky) -> Render | None:
    key = (obj.nome, round(s, 6), () if sky is None else tuple(sky.key))
    if key not in _RENDERS:
        d = dados(obj.nome)
        if len(_RENDERS) >= 3 * len(OBJETOS):
            _RENDERS.clear()
        _RENDERS[key] = None if d is None else construir(obj, d, s, sky)
    return _RENDERS[key]


# ---------------------------------------------------------------- o elemento


class Balanco:
    """Um objeto ao vento (``palco.Elemento``, camada "frente")."""

    camada = "frente"

    def __init__(self, obj: Objeto, vento: Vento) -> None:
        self.obj, self.vento = obj, vento
        self.d = dados(obj.nome)
        if self.d is not None and [p.nome for p in obj.pecas] != [self.d.nomes[i] for i in self._ordem()]:
            raise ValueError(f"vento: peças de {obj.nome} não batem com vento.json")
        self._brutos = [0] * len(obj.pecas)
        self.niveis: tuple[int, ...] = (0,) * len(obj.pecas)
        self._prazo = -math.inf
        folga = max(p.maximo for p in obj.pecas) * (self.d.celula if self.d else 0) + 2
        self._rect = caixa_base(self.d, folga).adjusted(-1, -1, 1, 1) if self.d else QRectF()

    def _ordem(self) -> list[int]:
        """Índice (em ``vento.json``) de cada peça de ``obj.pecas``."""
        return [self.d.nomes.index(p.nome) for p in self.obj.pecas]

    def niveis_json(self) -> tuple[int, ...]:
        """Os níveis na ordem dos rótulos (``vento.json``: de cima para baixo)."""
        out = [0] * len(self.niveis)
        for i, n in zip(self._ordem(), self.niveis, strict=True):
            out[i] = n
        return tuple(out)

    def _avancar(self, t: float, brutos: list[int]) -> tuple[list[int], tuple[int, ...]]:
        b = _niveis_brutos(self.obj, self.vento, t, brutos)
        return b, _cadeia(b)

    def _proximo(self, t: float) -> float:
        """O próximo instante (> t) em que algum nível muda (varredura + bissecção)."""
        self.vento._garantir(t)
        brutos, atual = list(self._brutos), self.niveis
        a = t
        while a < t + HORIZONTE:
            b = a + PASSO_PREVISAO
            nb, nv = self._avancar(b, brutos)
            if nv != atual:
                lo, hi = a, b
                for _ in range(5):  # ~1 ms de precisão
                    mid = (lo + hi) / 2
                    if self._avancar(mid, brutos)[1] != atual:
                        hi = mid
                    else:
                        lo = mid
                return hi
            brutos, a = nb, b  # (um nível bruto pode mudar sem mudar o que aparece: segue dali)
        return t + HORIZONTE

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        if self.d is None:
            return False, mono + 3600.0
        if mono < self._prazo:
            return False, self._prazo
        self.vento._garantir(mono)
        self._brutos, novos = self._avancar(mono, self._brutos)
        mudou = novos != self.niveis
        self.niveis = novos
        self._prazo = self._proximo(mono) + 0.001
        return mudou, self._prazo

    def rects(self) -> list[QRectF]:
        return [self._rect] if self.d is not None else []

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if self.d is None or not any(self.niveis):
            return  # em repouso a tela já é a arte
        t = p.transform()
        s = t.m11()
        if s <= 0 or abs(t.m12()) > 1e-9 or abs(t.m21()) > 1e-9 or abs(t.m22() - s) > 1e-9:
            return
        try:
            r = render(self.obj, s, sky)
            im = None if r is None else r.imagem(self.niveis_json())
        except Exception:  # noqa: BLE001 - o vento não pode derrubar a pintura do HUD
            log.exception("vento: %s não montou; parado daqui em diante", self.obj.nome)
            self.d, self.niveis = None, (0,) * len(self.obj.pecas)
            return
        if im is None:
            return
        p.save()
        p.setTransform(QTransform.fromTranslate(round(t.dx()), round(t.dy())))
        p.drawImage(r.x0, r.y0, im)
        p.restore()


def criar(rng: random.Random | None = None) -> list[Balanco]:
    vento = Vento(rng)
    return [Balanco(o, vento) for o in OBJETOS if dados(o.nome) is not None]


__all__ = ["Balanco", "OBJETOS", "Objeto", "Peca", "Rajada", "Render", "Vento", "criar", "render"]

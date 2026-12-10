"""O braseiro vivo (L3/I11 do SDD ``santuario-vivo``): com o fogo aceso, fagulhas sobem do carvão de vez em
quando e uma fumaça leve sai em 3 fiapos que somem no alto.

Sem arte nova: são partículas como as pétalas e os vagalumes (``santuario_particulas``), em "pixels" de px
QHD inteiros, simuladas em passos fixos de 0,1 s (``vivo_tecnica.faixa_passos``) e levadas para a direita
pelo vento da tela (``vivo_tecnica.Vento``, V6: a tela o entrega em ``vento``; sem ele, só a calma).

- **Fagulhas** (``Fagulhas``, luz própria: na GPU vão na camada que brilha, como a chama): nascem no carvão
  (``santuario_pontos.BRASEIRO_CHAMA``) a cada 0,7–2,6 s, às vezes duas; sobem 40–110 px freando, com um
  zigue-zague de 1 px, e esfriam em 3 degraus (amarelo, laranja, vermelho) até sumir. No máximo
  ``MAX_FAGULHAS``.
- **Fumaça** (``Fumaca``, recebe a luz do quarto como ela): 3 fiapos que soltam um tufo a cada ~0,35 s da
  ponta da chama; o tufo sobe devagar, ondula, cresce e some em 4 degraus de opacidade.

Os dois são elementos do palco (plano do ambiente) criados logo depois do ``Braseiro`` (``condessa_pontos``),
na mesma camada "cima": pintados depois dele. Com o fogo apagando, param de nascer e os que estão no ar
terminam. Cada um repinta só quando algum "pixel" muda, num retângulo que cobre o antes e o depois; com tudo
apagado o prazo é longo e nada repinta.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QPainter

from . import santuario_pontos as SP
from . import vivo_tecnica

FPS = vivo_tecnica.FPS
PASSO = vivo_tecnica.PASSO
K = SP.BASE_K  # base 1920 por px QHD
ESPERA = 1.0  # s: o prazo com o fogo apagado e nada no ar

CARVAO = (SP.BRASEIRO_CHAMA[0], SP.BRASEIRO_CHAMA[1] - 16)  # px QHD: de onde saem as fagulhas
PONTA = (SP.BRASEIRO_CHAMA[0], SP.BRASEIRO_CHAMA[1] - 44)  # px QHD: a ponta da chama (a fumaça)
MAX_FAGULHAS = 5
PX_FAGULHA = 2
#: as cores da fagulha esfriando (por fração da vida)
CORES_FAGULHA = ((0.35, "#fff1a6"), (0.7, "#ffa63d"), (1.01, "#d6512b"))
PX_FUMACA = 3
FIAPOS = (-7, 0, 6)  # px QHD: onde cada fiapo sai, em relação à ponta
COR_FUMACA = "#a596b4"
ALFA_FUMACA = (0.20, 0.15, 0.10, 0.05)  # os 4 degraus, do tufo novo ao que some
TUFO_S = 0.35
VIDA_TUFO = (2.6, 3.4)


@dataclass
class _Ponto:
    x: float
    y: float
    vx: float
    vy: float
    idade: float
    vida: float
    fase: float


class Brasas:
    """A simulação das fagulhas e da fumaça de um braseiro (``br``: o ``condessa_pontos.Braseiro``)."""

    quer_vento = True

    def __init__(self, br, rng: random.Random | None = None) -> None:
        self.br = br
        self.rng = rng or random.Random()
        self.vento = None
        self.fagulhas: list[_Ponto] = []
        self.tufos: list[tuple[int, _Ponto]] = []
        self.passo: int | None = None
        self.t = 0.0
        self.prox_fagulha = 0.0
        self.prox_tufo = [0.0] * len(FIAPOS)

    @property
    def aceso(self) -> bool:
        return getattr(self.br, "nivel", 0) > 0

    def _sopro(self) -> float:
        """px/s para a direita: uma brisa de calma e as rajadas do vento da tela."""
        v = self.vento
        if v is None:
            return 4.0
        garantir = getattr(v, "_garantir", None)
        if garantir is not None:
            garantir(self.t)
        return 4.0 + 22.0 * max(0.0, v.forca(self.t) - 1.0)

    def _passo(self) -> None:
        r, t, dt = self.rng, self.t, PASSO
        sopro = self._sopro()
        if self.aceso and t >= self.prox_fagulha:
            for _ in range(2 if r.random() < 0.25 else 1):
                if len(self.fagulhas) < MAX_FAGULHAS:
                    x, y = CARVAO[0] + r.uniform(-10, 10), CARVAO[1] + r.uniform(-3, 3)
                    self.fagulhas.append(_Ponto(x, y, r.uniform(-6, 6), -r.uniform(55, 95), 0.0,
                                                r.uniform(1.0, 1.9), r.uniform(0, 6.283)))
            self.prox_fagulha = t + r.uniform(0.7, 2.6)
        for f in self.fagulhas:
            f.idade += dt
            f.vy *= 0.93  # freia subindo
            f.x += (f.vx + sopro + 14 * math.sin(f.fase + 9 * f.idade)) * dt
            f.y += f.vy * dt
        self.fagulhas = [f for f in self.fagulhas if f.idade < f.vida]
        for i, dx in enumerate(FIAPOS):
            if self.aceso and t >= self.prox_tufo[i]:
                y = PONTA[1] + r.uniform(-2, 2)
                self.tufos.append((i, _Ponto(PONTA[0] + dx, y, 0.0, -r.uniform(16, 23), 0.0,
                                             r.uniform(*VIDA_TUFO), r.uniform(0, 6.283))))
                self.prox_tufo[i] = t + TUFO_S * r.uniform(0.85, 1.2)
        for i, p in self.tufos:
            p.idade += dt
            p.x += (0.6 * sopro + 7 * math.sin(p.fase + 1.3 * p.idade + 0.9 * i)) * dt
            p.y += p.vy * dt
        self.tufos = [(i, p) for i, p in self.tufos if p.idade < p.vida]

    def avancar(self, mono: float) -> None:
        faixa = vivo_tecnica.faixa_passos(self.passo, mono, FPS, 0.0, vivo_tecnica.MAX_ATRASO)
        if faixa is None:
            return
        self.passo, alvo = faixa
        if not self.aceso and not self.fagulhas and not self.tufos:
            self.passo = alvo  # nada no ar: não simula os passos de espera
            self.t = alvo * PASSO
            return
        while self.passo < alvo:
            self.passo += 1
            self.t = self.passo * PASSO
            self._passo()

    def prazo(self, mono: float) -> float:
        if self.passo is None:
            return mono
        if self.aceso or self.fagulhas or self.tufos:
            return max(vivo_tecnica.prox_passo(self.passo, FPS), mono + 0.001)
        return mono + ESPERA

    # ------------------------------------------------------------ os "pixels"

    def celulas_fagulhas(self) -> tuple[tuple[int, int, int, str], ...]:
        d, out = PX_FAGULHA, []
        for f in self.fagulhas:
            k = f.idade / f.vida
            cor = next(c for lim, c in CORES_FAGULHA if k < lim)
            out.append((math.floor(f.x / d) * d, math.floor(f.y / d) * d, d, cor))
        return tuple(sorted(out))

    def celulas_fumaca(self) -> tuple[tuple[int, int, int, int], ...]:
        """(x, y, px, degrau de opacidade). O tufo cresce subindo (1, depois 2×2, depois 3×3 "pixels") e
        clareia em degraus; onde dois tufos se encontram fica o "pixel" mais forte."""
        d, cel = PX_FUMACA, {}
        for _i, p in self.tufos:
            k = p.idade / p.vida
            g = min(len(ALFA_FUMACA) - 1, int(k * len(ALFA_FUMACA)))
            n = 1 + min(2, int(k * 3.2))
            cx, cy = math.floor(p.x / d), math.floor(p.y / d)
            for i in range(n):
                for j in range(n):
                    if n == 3 and (i, j) in ((0, 0), (2, 0), (0, 2), (2, 2)):
                        continue  # o 3×3 sem os cantos: redondo
                    q = ((cx - n // 2 + i) * d, (cy - n // 2 + j) * d)
                    cel[q] = min(cel.get(q, g), g)
        return tuple(sorted((x, y, d, g) for (x, y), g in cel.items()))


def _caixa(cels) -> QRectF | None:
    if not cels:
        return None
    x0 = min(c[0] for c in cels)
    y0 = min(c[1] for c in cels)
    x1 = max(c[0] + c[2] for c in cels)
    y1 = max(c[1] + c[2] for c in cels)
    return QRectF(x0 * K, y0 * K, (x1 - x0) * K, (y1 - y0) * K)


def _unir(a: QRectF | None, b: QRectF | None) -> QRectF | None:
    if a is None:
        return b
    return a if b is None else a.united(b)


class _Elemento:
    """Um elemento do palco (plano do ambiente) sobre a simulação: repinta quando os "pixels" mudam."""

    camada = "cima"
    plano = "ambiente"

    def __init__(self, br: Brasas) -> None:
        self.br = br
        self._cels: tuple = ()
        self._sujo: list[QRectF] = []

    @property
    def vento(self):
        return self.br.vento

    @vento.setter
    def vento(self, v) -> None:
        self.br.vento = v

    @property
    def quer_vento(self) -> bool:
        return self.br.vento is None

    def celulas(self) -> tuple:
        raise NotImplementedError

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.br.avancar(mono)
        cels = self.celulas()
        mudou = cels != self._cels
        u = _unir(_caixa(self._cels), _caixa(cels)) if mudou else _caixa(cels)
        self._sujo = [] if u is None else [u]
        self._cels = cels
        return mudou, self.br.prazo(mono)

    def rects(self) -> list[QRectF]:
        return list(self._sujo)

    @staticmethod
    def _disp(p: QPainter, x: int, y: int, d: int) -> QRect:
        t = p.worldTransform()
        e, ox, oy = K * (t.m11() or 1.0), t.dx(), t.dy()
        x0, y0 = round(ox + x * e), round(oy + y * e)
        return QRect(x0, y0, round(ox + (x + d) * e) - x0, round(oy + (y + d) * e) - y0)


class Fagulhas(_Elemento):
    luz_propria = True  # na GPU, na camada que brilha (como a chama)

    def celulas(self) -> tuple:
        return self.br.celulas_fagulhas()

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if not self._cels:
            return
        rs = [(self._disp(p, x, y, d), QColor(c)) for x, y, d, c in self._cels]
        p.save()
        p.resetTransform()  # o recorte da cena continua valendo
        for r, c in rs:
            p.fillRect(r, c)
        p.restore()

    def __repr__(self) -> str:
        return "Brasas[fagulhas]"


class Fumaca(_Elemento):
    def celulas(self) -> tuple:
        return self.br.celulas_fumaca()

    def paint(self, p: QPainter, mono: float, sky) -> None:
        if not self._cels:
            return
        rs = [(self._disp(p, x, y, d), g) for x, y, d, g in self._cels]
        p.save()
        p.resetTransform()
        for r, g in rs:
            c = QColor(COR_FUMACA)
            c.setAlphaF(ALFA_FUMACA[g])
            p.fillRect(r, c)
        p.restore()

    def __repr__(self) -> str:
        return "Brasas[fumaça]"


def criar(braseiro, rng: random.Random | None = None) -> list[_Elemento]:
    """A fumaça e as fagulhas do ``braseiro``, nesta ordem (as fagulhas na frente da fumaça)."""
    br = Brasas(braseiro, rng)
    return [Fumaca(br), Fagulhas(br)]


__all__ = ["Brasas", "Fagulhas", "Fumaca", "criar"]

"""O voo do corvo (condessa-pets, ``VOO-E-GIROS`` seção 4): a curva, o ritmo e qual desenho toca em cada hora.
Sem Qt e sem geometria: quem põe na tela é o ``pets_witcher.Corvo``.

Um ``Voo`` é planejado inteiro na partida, em **trechos** (decolar, bater, planar, pousar) que tocam até o
fim: a asa nunca pula. O caminho é uma Bézier cúbica de (x, y) a (x, y) na base 1920, com o y para baixo, e
dura um número inteiro de batidas e planeios: ele acaba de frear, no ponto exato, no fim do 1º quadro do
pouso (o 2º já é no chão).

No ar, o desenho fica acima do ``ref`` dele: o y daqui é o do **chão embaixo do corvo**, e no pouso acaba no
do piso.
"""

from __future__ import annotations

import math
from bisect import bisect_left

VEL_VOO = 220.0             # base 1920 por segundo, a cheia
VEL_SALTO = 60.0            # com que sai do chão
ACELERA_S = 1.0
FREIA = 0.25                # os últimos 25% do tempo
VEL_POUSO = 40.0            # com que chega ao chão
ARCO, ARCO_MIN, ARCO_MAX = 0.18, 40.0, 160.0   # a altura da curva: fração da distância, e entre quanto
AMOSTRAS = 64


class Voo:
    """De ``de`` a ``para``. ``tempos``: quantos segundos duram o ``"decolar"``, o ``"bater"``, o
    ``"planar"``, o ``"pousar"`` e o 1º quadro do pouso (``"tocar"``). ``v0``: a velocidade (x, y) de quem
    já está no ar; ``None`` decola do chão. ``some``: o fim é escondido, no ar, sem frear nem pousar."""

    def __init__(self, de: tuple[float, float], para: tuple[float, float], tempos: dict[str, float],
                 v0: tuple[float, float] | None = None, some: bool = False) -> None:
        self.para, self.some = para, some
        self.lado = 1 if para[0] > de[0] else -1
        self._curva(de, para, v0)
        self.v0 = math.hypot(*v0) if v0 else VEL_SALTO
        self.v1 = VEL_VOO if some else VEL_POUSO
        toca = 0.0 if some else tempos["tocar"]
        ideal = self._duracao()
        self._ritmo(ideal)
        ar = self._trechos(ideal - toca, tempos, v0 is not None)
        self._ritmo(sum(tempos[n] for n in ar) + toca)
        nomes = ([] if v0 else ["decolar"]) + ar + ([] if some else ["pousar"])
        #: (nome, começo, fim) em segundos desde o começo do voo
        self.trechos: list[tuple[str, float, float]] = []
        t = 0.0
        for n in nomes:
            self.trechos.append((n, t, t + tempos[n]))
            t += tempos[n]
        self.dura = t
        self.sai_do_chao = 0.0 if v0 else tempos["decolar"]

    # -- a curva
    def _curva(self, de, para, v0) -> None:
        (x0, y0), (x1, y1) = de, para
        dx = x1 - x0
        reta = math.hypot(dx, y1 - y0)
        topo = min(y0, y1) - min(ARCO_MAX, max(ARCO_MIN, ARCO * reta))
        if v0 is not None:          # já no ar: sai na direção em que vinha, sem subir de novo
            n = max(1e-6, math.hypot(*v0))
            c1 = (x0 + v0[0] / n * reta / 3, y0 + v0[1] / n * reta / 3)
            topo = min(y0, y1)
        else:
            c1 = None
        yc = topo
        for _ in range(24):         # o controle sobe até a curva passar pela altura pedida
            a = c1 or (x0 + dx * 0.25, yc)
            b = (x1 - dx * 0.35, y1 if self.some else yc)
            self.pts = []
            for i in range(AMOSTRAS + 1):
                u = i / AMOSTRAS
                k = ((1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3)
                self.pts.append((k[0] * x0 + k[1] * a[0] + k[2] * b[0] + k[3] * x1,
                                 k[0] * y0 + k[1] * a[1] + k[2] * b[1] + k[3] * y1))
            falta = min(p[1] for p in self.pts) - topo
            if falta < 0.5 or c1 is not None and self.some:
                break
            yc -= falta
        self.arco = [0.0]
        for p, q in zip(self.pts, self.pts[1:], strict=False):
            self.arco.append(self.arco[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))

    # -- o ritmo: acelera, segue e freia, percorrendo a curva toda em ``T``
    def _duracao(self) -> float:
        parte = ACELERA_S * (1 - self.v0 / VEL_VOO) / 2
        chega = 0.0 if self.some else (1 - self.v1 / VEL_VOO) / 4
        return max(0.6, self.arco[-1] / VEL_VOO + parte + chega)

    def _ritmo(self, T: float) -> None:
        self.T = T
        self.ta = min(ACELERA_S, 0.4 * T)
        self.tf = FREIA * T
        pontas = (self.v0 * self.ta + self.v1 * self.tf) / 2
        self.vc = max(0.0, (self.arco[-1] - pontas) / (T - (self.ta + self.tf) / 2))

    def _andou(self, t: float) -> float:
        """Quanto da curva já percorreu em ``t`` segundos no ar."""
        t = min(self.T, max(0.0, t))
        a, f = min(t, self.ta), max(0.0, t - (self.T - self.tf))
        s = self.v0 * a + (self.vc - self.v0) * a * a / (2 * self.ta) + self.vc * (t - a - f)
        return min(self.arco[-1], s + self.vc * f + (self.v1 - self.vc) * f * f / (2 * self.tf))

    def _no_ar(self, t: float) -> tuple[float, float]:
        s = self._andou(t)
        if t >= self.T:
            return self.pts[-1]
        i = min(AMOSTRAS, max(1, bisect_left(self.arco, s)))
        d = self.arco[i] - self.arco[i - 1]
        f = (s - self.arco[i - 1]) / d if d else 0.0
        (xa, ya), (xb, yb) = self.pts[i - 1], self.pts[i]
        return xa + (xb - xa) * f, ya + (yb - ya) * f

    def _trechos(self, T: float, tempos, no_ar: bool) -> list[str]:
        """Bate subindo e acelerando; plana sem subir, depois de bater (duas vezes, se saiu do chão); antes do
        pouso vem sempre uma batida (a asa já em cima). O total fica o mais perto de ``T`` que dá."""
        b, p = tempos["bater"], tempos["planar"]
        out: list[str] = ["bater"]
        t = b
        while T - t > b / 2:
            sobe = self._no_ar(t + p / 2)[1] < self._no_ar(t)[1] - 8
            fim = 0.0 if self.some else b
            if out[-1] == "bater" and (len(out) > 1 or no_ar) and not sobe and t + p + fim <= T + b / 2:
                out.append("planar")
                t += p
            else:
                out.append("bater")
                t += b
        if out[-1] == "planar" and not self.some:
            out.append("bater")
        return out

    # -- a consulta
    def em(self, t: float) -> tuple[float, float]:
        """Onde ele está em ``t`` segundos do começo do voo."""
        return self._no_ar(t - self.sai_do_chao)

    def vel(self, t: float) -> tuple[float, float]:
        (xa, ya), (xb, yb) = self.em(t - 0.01), self.em(t + 0.01)
        return (xb - xa) / 0.02, (yb - ya) / 0.02

    def trecho(self, t: float) -> int:
        """Qual trecho toca em ``t``; ``len(trechos)`` quando acabou."""
        return sum(1 for _, _, fim in self.trechos if t >= fim - 1e-9)

    def no_chao(self, t: float) -> bool:
        """Ainda agachado, ou já tocou o chão."""
        return t < self.sai_do_chao or (not self.some and t >= self.sai_do_chao + self.T)


__all__ = ["VEL_VOO", "Voo"]

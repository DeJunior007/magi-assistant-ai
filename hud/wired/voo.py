"""A física de quem o mouse pega e joga (Pedro, 2026-12-31): a gata e a Condessa, soltas no ar do quarto.

``Voo`` é um ponto (os pés, na base 1920) com três momentos: na **mão** (uma mola atrás do mouse), no **ar** e
no **chão**. Tudo é curva, nada muda de velocidade de uma vez ("tinha que ser algo bem mais soft, com curvas
de velocidade"): a saída acelera em ``IMPULSO_S``, a força do mouse satura em vez de cortar, no alto ela
flutua, a queda tem velocidade limite e freia perto do chão. Os pisos só seguram quem vem de cima: jogada do
andar de baixo, ela atravessa o de cima subindo e cai nele.

O giro é da gata: ao soltar, o voo inteiro é previsto, e a volta (devagar, depressa, devagar) acaba antes do
pouso. Por isso ela **sempre** cai de pé.

Puro: sem Qt e sem relógio próprio (``mono`` vem de fora). Os passos são fixos: o voo é o mesmo em qualquer
taxa de quadros.
"""

from __future__ import annotations

import copy
import math
from collections import deque

PESO = 980.0  # base 1920 por s²
FLUTUA, FLUTUA_V = 0.55, 280.0  # no alto, abaixo desta velocidade, o peso cai até esta fração
EMPURRAO = 0.72  # quanto da velocidade do mouse vira arremesso
V_MAX = 900.0  # o arremesso chega perto disto e não passa, por mais forte que ele jogue
QUEDA = 680.0  # a velocidade limite caindo
COLCHAO, COLCHAO_F = 90.0, 0.5  # a esta altura do chão a queda começa a frear, até esta fração do limite
IMPULSO_S = 0.2  # da velocidade da mão à do arremesso
AR = 0.35  # quanto o ar segura de lado (1/s)
PAREDE = 0.35  # quanto da velocidade sobra ao bater
TETO, TETO_ALTURA = 20.0, 120.0  # a cabeça não passa daqui (y na base 1920); antes disso ela já vai freando
MOLA = 13.0  # na mão: quão depressa ela alcança o mouse (1/s), sem passar dele
JANELA_S = 0.09  # a velocidade do arremesso é a do mouse neste fim de movimento
BEIRA = 60.0  # o piso ainda segura quem cai este tanto fora do trecho em que se anda (há chão desenhado ali)
PASSO_S = 1 / 240
QUADRO_S = 1 / 60  # de quanto em quanto tempo o voo pede quadro
GIRO_V, GIRO_S = 320.0, 0.75  # jogada mais fraca, ou voo mais curto que isto, não gira
GIRO_ATE = 0.82  # a volta acaba nesta fração do voo; o resto ela desce de pé
VOLTA_S = 2.3  # voo mais longo que isto dá duas voltas
PULO = 330.0  # o pulinho para sair de cima de alguém ou de um móvel


def macio(f: float) -> float:
    """0 a 1 começando e acabando parado."""
    f = min(1.0, max(0.0, f))
    return f * f * f * (f * (6 * f - 15) + 10)


class Voo:
    def __init__(self, geo, x: float, y: float, alto: float, mono: float, *, gira: bool = False,
                 forca: float = 1.0, queda: float = QUEDA) -> None:
        self.pisos = dict(geo.pisos)
        self.limites = dict(geo.limites)
        lados = list(self.limites.values()) or [(-math.inf, math.inf)]
        self.lo, self.hi = min(a for a, _ in lados), max(b for _, b in lados)
        self.chao = max(self.pisos.values())
        self.topo = min(TETO + alto, min(self.pisos.values()))  # o y mais alto dos pés
        self.x, self.y, self.vx, self.vy = x, y, 0.0, 0.0
        self.gira, self.forca, self.queda = gira, forca, queda
        self.na_mao = True
        self.angulo = 0.0  # graus, no sentido do relógio
        self.lado = -1
        self.maior = 0.0  # a maior queda deste voo
        self._alvo = (x, y)
        self._mouse: deque[tuple[float, float, float]] = deque(maxlen=32)
        self._t, self._resto = mono, 0.0
        self._no_ar = 0.0  # há quanto tempo está solta
        self._falta_impulso = (0.0, 0.0)
        self._ar = AR
        self._volta: tuple[float, float] | None = None  # (graus, quanto tempo leva)
        self._alto_y = y

    # -- na mão
    def seguir(self, x: float, y: float, mono: float) -> None:
        """O mouse está em (``x``, ``y``), já com a distância de onde ele a pegou."""
        self._mouse.append((mono, x, y))
        self._alvo = min(self.hi, max(self.lo, x)), min(self.chao, max(self.topo, y))

    def soltar(self, mono: float) -> None:
        """Abriu a mão: a velocidade é a do mouse agora há pouco (parado antes de soltar, só cai)."""
        ps = [p for p in self._mouse if mono - p[0] <= JANELA_S]
        vx = vy = 0.0
        if len(ps) >= 2:
            dt = max(mono - ps[0][0], 1 / 120)
            vx, vy = ((ps[-1][i] - ps[0][i]) / dt * self.forca * EMPURRAO for i in (1, 2))
        self.lancar(vx, vy, mono)

    def lancar(self, vx: float, vy: float, mono: float) -> None:
        v = math.hypot(vx, vy)
        f = V_MAX * math.tanh(v / V_MAX) / v if v else 0.0
        vx, vy = vx * f, vy * f
        self._falta_impulso = vx - self.vx, vy - self.vy
        self.na_mao, self._t, self._resto, self._no_ar, self._ar = False, mono, 0.0, 0.0, AR
        self._alto_y, self._volta, self.angulo = self.y, None, 0.0
        if abs(vx) > 30:
            self.lado = 1 if vx > 0 else -1
        if self.gira and v * f >= GIRO_V:
            t = self.duracao()
            if t >= GIRO_S:
                self._volta = self.lado * (720.0 if t > VOLTA_S else 360.0), t * GIRO_ATE

    def pular_para(self, x: float, mono: float) -> None:
        """Um pulinho do chão até ``x`` (caiu em cima de alguém)."""
        self.vx = self.vy = 0.0
        self.lancar(0.0, -PULO, mono)
        self._volta, self._ar = None, 0.0
        self.vx = (x - self.x) / max(0.1, self.duracao())

    # -- no ar
    def piso_embaixo(self) -> str:
        """O piso que a seguraria caindo daqui."""
        abaixo = {p: y for p, y in self.pisos.items() if y >= self.y - 0.5}
        return min(abaixo or self.pisos, key=lambda p: self.pisos[p] if abaixo else -self.pisos[p])

    def duracao(self) -> float:
        """Quanto falta para ela pousar: o voo daqui para a frente, feito numa cópia."""
        v = copy.copy(self)
        t = 0.0
        while t < 12.0:
            t += PASSO_S
            if v._andar(PASSO_S) is not None:
                break
        return t

    def passo(self, mono: float) -> str | None:
        """Anda até ``mono``; o nome do piso no instante em que ela pousa."""
        self._resto += min(0.1, max(0.0, mono - self._t))
        self._t = mono
        while self._resto >= PASSO_S - 1e-9:
            self._resto -= PASSO_S
            if self.na_mao:
                self._na_mola(PASSO_S)
                continue
            pousou = self._andar(PASSO_S)
            if pousou is not None:
                self.angulo, self._volta, self._resto = 0.0, None, 0.0
                return pousou
        if self._volta is not None:
            graus, dura = self._volta
            self.angulo = graus * macio(self._no_ar / dura) % 360.0
        return None

    def _na_mola(self, h: float) -> None:
        """Mola no ponto certo: sai devagar, alcança e para sem passar do mouse."""
        ax = MOLA * MOLA * (self._alvo[0] - self.x) - 2 * MOLA * self.vx
        ay = MOLA * MOLA * (self._alvo[1] - self.y) - 2 * MOLA * self.vy
        self.vx += ax * h
        self.vy += ay * h
        self.x = min(self.hi, max(self.lo, self.x + self.vx * h))
        self.y = min(self.chao, max(self.topo, self.y + self.vy * h))

    def _peso(self) -> float:
        """A aceleração para baixo agora: flutua no alto e freia no teto, no limite da queda e no chão."""
        g = PESO * (FLUTUA + (1 - FLUTUA) * macio(abs(self.vy) / FLUTUA_V))
        if self.vy < 0:
            perto = 1 - macio((self.y - self.topo) / TETO_ALTURA)
            return g + perto * self.vy ** 2 / 40.0
        falta = self.pisos[self.piso_embaixo()] - self.y
        limite = self.queda * (COLCHAO_F + (1 - COLCHAO_F) * macio(falta / COLCHAO))
        return g * (1 - (self.vy / limite) ** 2)

    def _andar(self, h: float) -> str | None:
        antes = self.y
        if self._no_ar < IMPULSO_S:
            f = macio((self._no_ar + h) / IMPULSO_S) - macio(self._no_ar / IMPULSO_S)
            self.vx += self._falta_impulso[0] * f
            self.vy += self._falta_impulso[1] * f
        self._no_ar += h
        # enquanto a mão ainda empurra, o peso entra aos poucos
        self.vy += self._peso() * h * macio(self._no_ar / IMPULSO_S)
        self.vx -= self.vx * self._ar * h
        self.x += self.vx * h
        self.y += self.vy * h
        if not self.lo <= self.x <= self.hi:
            self.x = min(self.hi, max(self.lo, self.x))
            self.vx *= -PAREDE
            self._falta_impulso = -PAREDE * self._falta_impulso[0], self._falta_impulso[1]
        if self.y < self.topo:
            self.y, self.vy = self.topo, max(0.0, self.vy)
        self.y = min(self.y, self.chao)
        self._alto_y = min(self._alto_y, self.y)
        if self.vy < 0 or self._no_ar < IMPULSO_S and self._falta_impulso[1] < 0:
            return None
        for nome, y in sorted(self.pisos.items(), key=lambda p: p[1]):
            lo, hi = self.limites.get(nome, (self.lo, self.hi))
            segura = lo - BEIRA <= self.x <= hi + BEIRA or y == self.chao
            if segura and antes <= y + 1e-6 and self.y >= y - 1e-6:
                self.x, self.y = min(hi, max(lo, self.x)), y
                self.maior = max(self.maior, y - self._alto_y)
                return nome
        return None


__all__ = ["PESO", "QUADRO_S", "Voo", "macio"]

"""A física de quem o mouse pega e joga (Pedro, 2026-12-31): a gata e a Condessa, soltas no ar do quarto.

``Voo`` é um ponto (os pés, na base 1920) com três momentos: na **mão** (vai atrás do mouse), no **ar** (peso,
paredes que devolvem um pouco, teto) e no **chão**. Os pisos só seguram quem vem de cima: jogada do andar de baixo,
ela atravessa o de cima subindo e cai nele. O giro é da gata e em quartos de volta, que não mexem em nenhum pixel do
desenho; a volta final é contada para trás do pouso, então ela **sempre** cai de pé.

Puro: sem Qt e sem relógio próprio (``mono`` vem de fora).
"""

from __future__ import annotations

import math
from collections import deque

PESO = 2600.0  # base 1920 por s²
V_MAX = 2100.0  # base 1920 por s, por mais forte que ele jogue
PAREDE, TETO_VOLTA = 0.45, 0.2  # quanto da velocidade sobra ao bater
TETO = 20.0  # a cabeça não passa daqui (y na base 1920)
SEGUE = 24.0  # na mão: quão colada no mouse (1/s)
JANELA_S = 0.09  # a velocidade do arremesso é a do mouse neste fim de movimento
BEIRA = 60.0  # o piso ainda segura quem cai este tanto fora do trecho em que se anda (há chão desenhado ali)
PASSO_S = 1 / 240
QUADRO_S = 1 / 60  # de quanto em quanto tempo o voo pede quadro
GIRO_S, DESVIRA_S = 0.075, 0.06  # cada quarto de volta: girando e se acertando
DE_PE_S = 0.12  # de pé este tanto antes de encostar no chão
GIRO_V = 520.0  # jogada mais fraca que isto não gira
PULO = 430.0  # o pulinho para sair de cima de alguém ou de um móvel


class Voo:
    def __init__(self, geo, x: float, y: float, alto: float, mono: float, *, gira: bool = False,
                 forca: float = 1.0) -> None:
        self.pisos = dict(geo.pisos)
        self.limites = dict(geo.limites)
        lados = list(self.limites.values()) or [(-math.inf, math.inf)]
        self.lo, self.hi = min(a for a, _ in lados), max(b for _, b in lados)
        self.chao = max(self.pisos.values())
        self.topo = min(TETO + alto, min(self.pisos.values()))  # o y mais alto dos pés
        self.x, self.y, self.vx, self.vy = x, y, 0.0, 0.0
        self.gira, self.forca = gira, forca
        self.na_mao = True
        self.quarto = 0  # quartos de volta, no sentido do relógio
        self.lado = -1
        self.maior = 0.0  # a maior queda deste voo
        self._alvo = (x, y)
        self._mouse: deque[tuple[float, float, float]] = deque(maxlen=32)
        self._t = mono
        self._giro_em = math.inf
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
            vx, vy = ((ps[-1][i] - ps[0][i]) / dt * self.forca for i in (1, 2))
        self.lancar(vx, vy, mono)

    def lancar(self, vx: float, vy: float, mono: float) -> None:
        v = math.hypot(vx, vy)
        f = min(1.0, V_MAX / v) if v else 1.0
        self.vx, self.vy, self.na_mao, self._t = vx * f, vy * f, False, mono
        self._alto_y = self.y
        if abs(self.vx) > 30:
            self.lado = 1 if self.vx > 0 else -1
        if self.gira and v * f >= GIRO_V:
            self._giro_em = mono + GIRO_S

    # -- no ar
    def piso_embaixo(self) -> str:
        """O piso que a seguraria caindo daqui."""
        abaixo = {p: y for p, y in self.pisos.items() if y >= self.y - 0.5}
        return min(abaixo or self.pisos, key=lambda p: self.pisos[p] if abaixo else -self.pisos[p])

    def falta_s(self) -> float:
        """Quanto falta para os pés tocarem o chão que vai segurá-la."""
        topo = self.y - (self.vy ** 2 / (2 * PESO) if self.vy < 0 else 0.0)
        alvo = min((y for y in self.pisos.values() if y >= max(topo, self.topo) - 0.5), default=self.chao)
        return (-self.vy + math.sqrt(max(0.0, self.vy ** 2 + 2 * PESO * (alvo - self.y)))) / PESO

    def passo(self, mono: float) -> str | None:
        """Anda até ``mono``; o nome do piso no instante em que ela pousa."""
        dt, self._t = min(0.1, max(0.0, mono - self._t)), mono
        if self.na_mao:
            f = 1.0 - math.exp(-SEGUE * dt)
            self.x += (self._alvo[0] - self.x) * f
            self.y += (self._alvo[1] - self.y) * f
            return None
        self._girar(mono)
        while dt > 1e-9:
            h = min(PASSO_S, dt)
            dt -= h
            antes = self.y
            self.vy += PESO * h
            self.x += self.vx * h
            self.y += self.vy * h
            if not self.lo <= self.x <= self.hi:
                self.x = min(self.hi, max(self.lo, self.x))
                self.vx *= -PAREDE
            if self.y < self.topo:
                self.y, self.vy = self.topo, -self.vy * TETO_VOLTA
            self._alto_y = min(self._alto_y, self.y)
            if self.vy <= 0:
                continue
            for nome, y in sorted(self.pisos.items(), key=lambda p: p[1]):
                lo, hi = self.limites.get(nome, (self.lo, self.hi))
                if antes <= y + 1e-6 and self.y >= y and (lo - BEIRA <= self.x <= hi + BEIRA or y == self.chao):
                    self.x = min(hi, max(lo, self.x))
                    self.y, self.maior, self.quarto = y, max(self.maior, y - self._alto_y), 0
                    self._giro_em = math.inf
                    return nome
        return None

    def _girar(self, mono: float) -> None:
        """Um quarto de volta por vez. Quando só dá tempo de se acertar, volta a ficar de pé pelo lado mais
        curto e não gira mais."""
        while mono >= self._giro_em:
            acerto = DE_PE_S + DESVIRA_S * 2 + GIRO_S  # do pior caso (de ponta-cabeça) até ficar de pé
            if self.falta_s() > acerto:
                self.quarto = (self.quarto + self.lado) % 4
                self._giro_em += GIRO_S
            elif self.quarto:
                self.quarto = (self.quarto + (1 if self.quarto == 3 else -1)) % 4
                self._giro_em += DESVIRA_S
            else:
                self._giro_em = math.inf

    def pular_para(self, x: float, mono: float) -> None:
        """Um pulinho do chão até ``x`` (caiu em cima de alguém)."""
        t = 2 * PULO / PESO
        self.lancar((x - self.x) / t, -PULO, mono)
        self._giro_em = math.inf


__all__ = ["PESO", "QUADRO_S", "Voo"]

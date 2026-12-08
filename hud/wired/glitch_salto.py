"""(I10c) O salto pelo **glitch da Capri**: a troca de andar (e a ida longa) de Night City quando ela
escolhe o glitch, com a roupa do Cyberpunk. Em vez da areia (que fica só para a troca de cenário, I5), o
glitch aprovado (P/32, P/67 e a magia A3): as **lascas** vermelhas e verdes saem de trás dela, tremendo,
girando e mudando de forma, com brilhos nas pontas; o corpo inteiro falha (``acessorio_glitch.compor``) e
some por faixas horizontais. No destino, o caminho contrário: as lascas estouram de trás do lugar dela, o
corpo entra pelas faixas, o glitch acalma e o tcham fecha (clarão, eco, as lascas estouram e recolhem,
estrelinhas).

| fase | t (s) | o que se vê |
|---|---|---|
| falha | 0–0,45 | o corpo começa a falhar; as lascas saem de trás dela a partir de 0,1 |
| some | 0,45–0,95 | o corpo some por faixas (``limiares``), no glitch forte; as lascas recolhem no fim |
| vazio | 0,95–1,10 | nada (o salto) |
| chega | 1,10–1,75 | as lascas estouram de trás do lugar de cá; o corpo entra por faixas a partir de 1,20 |
| acalma | 1,75–2,05 | o glitch rareia; as lascas tremem |
| tcham | 2,05–2,40 | clarão (2 quadros), eco do glitch, as lascas estouram e recolhem, estrelinhas |

Tudo em **px do quadro** (a grade do sprite; o ator multiplica pela escala inteira ``k``). Cada quadro é o
canvas do quadro dela com ``acessorio_glitch.MARGEM`` em volta, no lugar de lá ou no de cá (``Quadro.x``,
``Quadro.y``); nada é guardado além do último quadro. Tudo sai de (semente, quadro): o mesmo instante
repinta igual. A mesma interface do ``glitch_areia.Teleporte`` (o ator não distingue).
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPolygon

from . import acessorio_glitch as glitch
from . import acessorio_magia as magia
from .glitch_areia import Quadro

QUADROS_S = magia.QUADROS_S
SOME = (0.45, 0.95)         # o corpo some por faixas
CHEGA = (1.10, 2.40)        # o lado de cá
ENTRA = (1.20, 1.75)        # o corpo entra por faixas
CLARAO = (2.05, 2.05 + 2 * QUADROS_S)
ECO = (2.12, 2.24)
DURACAO = CHEGA[1]
N_LASCAS = 12
GIRO = 0.05                 # rad por passo: as lascas giram devagar em volta dela
BRILHO = 0.45               # chance, por passo, de uma ponta brilhar
N_ESTRELAS = 6
ESTRELA = (1, 2, 2, 1)      # o braço das estrelinhas do tcham, por passo


def _rampa(t: float, pontos: tuple[tuple[float, float], ...]) -> float:
    return float(np.interp(t, [p[0] for p in pontos], [p[1] for p in pontos]))


def forca(t: float) -> float:
    """O quanto o corpo falha (0…1)."""
    if t < CHEGA[0]:
        return _rampa(t, ((0.0, 0.25), (0.25, 0.6), (0.45, 1.0), (SOME[1], 1.0)))
    if ECO[0] <= t < ECO[1]:
        return 0.5
    return _rampa(t, ((CHEGA[0], 1.0), (ENTRA[1], 1.0), (CLARAO[0], 0.0)))


def abre(t: float) -> float:
    """Quanto as lascas saem de trás dela (0 = recolhidas; ~1,1 = no máximo, o estouro)."""
    if t < CHEGA[0]:
        return _rampa(t, ((0.1, 0.0), (0.3, 1.1), (0.4, 0.95), (0.75, 1.0), (SOME[1], 0.0)))
    return _rampa(t, ((CHEGA[0], 0.0), (1.25, 1.15), (1.35, 0.95), (1.95, 0.85), (2.08, 1.25), (2.3, 0.0)))


def some(t: float) -> float:
    """Quanto do corpo já foi (0 = inteiro, 1 = sumiu)."""
    if t < CHEGA[0]:
        return _rampa(t, ((SOME[0], 0.0), (SOME[1], 1.0)))
    return _rampa(t, ((ENTRA[0], 1.0), (ENTRA[1], 0.0)))


def lascas(caixa: tuple[int, int, int, int], w: int, h: int, aberto: float, semente: int, passo: int
           ) -> list[tuple[str, list[tuple[int, int]], tuple[int, int]]]:
    """As lascas pontudas de trás da figura (``caixa`` = x0, y0, x1, y1 dela no canvas w×h): (cor, triângulo,
    ponta), vermelhas e verdes alternadas, como na P/67. A cada passo as pontas tremem, a largura muda e o
    leque gira um pouco: a forma se deforma e anda. Dentro do canvas."""
    x0, y0, x1, y1 = caixa
    mx, my = (x1 - x0) / 2, (y1 - y0) / 2
    cx, cy = (x0 + x1) / 2, y0 + 0.9 * my
    fixo, treme = glitch._rng(semente, 12), glitch._rng(semente, 13, passo)
    giro = GIRO * passo * (1 if fixo.random() < 0.5 else -1)
    out = []
    for k in range(N_LASCAS):
        ang = 2 * math.pi * k / N_LASCAS + fixo.uniform(-0.2, 0.2) + giro + treme.uniform(-0.06, 0.06)
        base, larg = fixo.uniform(0.18, 0.45), fixo.uniform(0.18, 0.38) * treme.uniform(0.75, 1.25)
        ponta = fixo.uniform(1.15, 1.6)
        ponta = base + (ponta * treme.uniform(0.9, 1.1) - base) * aberto
        if ponta <= base:
            continue
        rx, ry = max(mx, 45) + 8, max(my, 45)
        dx, dy = rx * ponta * math.cos(ang), ry * ponta * math.sin(ang)
        f = min(1.0, (w - 2 - cx) / dx if dx > 0 else 1.0, (1 - cx) / dx if dx < 0 else 1.0,
                (h - 2 - cy) / dy if dy > 0 else 1.0, (1 - cy) / dy if dy < 0 else 1.0)
        tip = (round(cx + dx * f), round(cy + dy * f))
        pts = [(cx + rx * base * math.cos(ang - larg), cy + ry * base * math.sin(ang - larg)), tip,
               (cx + rx * base * 1.4 * math.cos(ang + larg), cy + ry * base * 1.4 * math.sin(ang + larg))]
        out.append((glitch.VERM if k % 2 == 0 else glitch.VERDE, [(round(x), round(y)) for x, y in pts], tip))
    return out


class Salto:
    """Um salto pelo glitch em curso: ``img`` é o quadro dela (com o visual), ``a``/``b`` o canto do quadro
    (px do sprite, na grade da tela ÷ k) lá e cá. Relógio injetado (``t0``). Um desenho vazio dá
    ``ValueError``."""

    def __init__(self, img: QImage, a: tuple[int, int], b: tuple[int, int], t0: float, semente: int = 0
                 ) -> None:
        corpo = magia._np(img)
        op = corpo[..., 3] > 0
        if not op.any():
            raise ValueError("salto de um desenho vazio")
        self.t0, self.semente = t0, semente
        self._img = img.convertToFormat(QImage.Format.Format_RGBA8888)
        self._vazio = QImage(self._img.size(), QImage.Format.Format_RGBA8888)
        self._vazio.fill(0)
        self._a, self._b = a, b
        self.x = self.y = 0
        self.limiar = glitch.limiares(semente)
        me, mc, md, mb = glitch.MARGEM
        h0, w0 = op.shape
        self.w, self.h = w0 + me + md, h0 + mc + mb
        ys, xs = np.flatnonzero(op.any(1)), np.flatnonzero(op.any(0))
        self._caixa = (int(xs[0]) + me, int(ys[0]) + mc, int(xs[-1]) + me, int(ys[-1]) + mc)
        self.duracao = DURACAO
        self._cache: tuple[int, Quadro] | None = None

    # -------------------------------------------------------- a linha do tempo (a do Teleporte)

    def quadro_n(self, mono: float) -> int:
        return int(max(0.0, mono - self.t0) / QUADROS_S + 1e-6)

    def acabou(self, mono: float) -> bool:
        return mono - self.t0 >= self.duracao

    def chegando(self, mono: float) -> bool:
        return mono - self.t0 >= ENTRA[0]

    def prazo(self, mono: float) -> float:
        return mono + QUADROS_S

    def caixas(self) -> list[tuple[int, int, int, int]]:
        """O canvas lá e cá (x, y, w, h em px do quadro): onde a frente do piso vai por cima."""
        me, mc = glitch.MARGEM[0], glitch.MARGEM[1]
        return [(p[0] - me, p[1] - mc, self.w, self.h) for p in (self._a, self._b)]

    # -------------------------------------------------------- o desenho

    def quadro(self, mono: float) -> Quadro:
        q = self.quadro_n(mono)
        if self._cache is not None and self._cache[0] == q:
            return self._cache[1]
        r = self._desenhar(q)
        self._cache = (q, r)
        return r

    def _desenhar(self, q: int) -> Quadro:
        t = q * QUADROS_S
        me, mc = glitch.MARGEM[0], glitch.MARGEM[1]
        canto = self._a if t < CHEGA[0] else self._b
        x, y = canto[0] - me, canto[1] - mc
        ab, f, s = abre(t), forca(t), some(t)
        clarao = CLARAO[0] <= t < CLARAO[1]
        if ab <= 0 and s >= 1.0:
            return Quadro(QImage(), x, y, (0, 0, 0, 0))
        # o corpo: sumindo (lá, de ``img`` para o vazio) ou entrando (cá, do vazio para ``img``)
        if t < CHEGA[0]:
            antes, depois, troca = self._img, self._vazio, s
        else:
            antes, depois, troca = self._vazio, self._img, 1.0 - s
        if clarao:   # o corpo inteiro branco, menos o traço (o que "mudou" do vazio para ela)
            antes, depois, troca = self._vazio, self._img, 1.0
        e = glitch.Estado(q, f, 0.6 * f, troca, clarao, nivel=2)
        corpo = glitch.compor(antes, depois, e, self.semente, self.limiar) if s < 1.0 or clarao else None
        out = QImage(self.w, self.h, QImage.Format.Format_RGBA8888)
        out.fill(0)
        p = QPainter(out)
        ps = glitch.passo(q, self.semente, 0.0)
        if ab > 0:
            p.setPen(Qt.PenStyle.NoPen)
            pontas = []
            for cor, pts, tip in lascas(self._caixa, self.w, self.h, ab, self.semente, ps):
                p.setBrush(QColor(cor))
                p.drawPolygon(QPolygon([QPoint(px, py) for px, py in pts]))
                pontas.append(tip)
            rng = glitch._rng(self.semente, 14, ps)
            for k, (px, py) in enumerate(pontas):    # os brilhos nas pontas
                if rng.random() < BRILHO:
                    cor = (glitch.CIANO, "#ffffff", glitch.ROSA)[k % 3]
                    for dx, dy in magia.estrela_px(1, rng.random() < 0.5):
                        if 0 <= px + dx < self.w and 0 <= py + dy < self.h:
                            out.setPixelColor(px + dx, py + dy, QColor(cor))
        if corpo is not None:
            p.drawImage(0, 0, corpo)
        p.end()
        if CLARAO[1] <= t < CHEGA[1]:
            self._estrelas(out, t)
        return Quadro(out, x, y, (0, 0, self.w, self.h))

    def _estrelas(self, out: QImage, t: float) -> None:
        """O tcham: estrelinhas brancas, ciano e rosa em volta dela, crescendo e sumindo."""
        i = int((t - CLARAO[1]) / (2 * QUADROS_S))
        if i >= len(ESTRELA):
            return
        x0, y0, x1, y1 = self._caixa
        rng = glitch._rng(self.semente, 15)
        for k in range(N_ESTRELAS):
            px = int(rng.integers(max(1, x0 - 12), min(self.w - 2, x1 + 12)))
            py = int(rng.integers(max(1, y0 - 10), min(self.h - 2, y0 + (y1 - y0) // 2)))
            cor = QColor(("#ffffff", glitch.CIANO, glitch.ROSA)[k % 3])
            for dx, dy in magia.estrela_px(ESTRELA[i], i % 2 == 1):
                if 0 <= px + dx < self.w and 0 <= py + dy < self.h:
                    out.setPixelColor(px + dx, py + dy, cor)


__all__ = ["CHEGA", "DURACAO", "ENTRA", "SOME", "Salto", "abre", "forca", "lascas", "some"]

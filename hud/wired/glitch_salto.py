"""(I10c) O salto pelo **glitch da Capri**: a troca de andar (e a ida longa) de Night City quando ela
escolhe o glitch, com a roupa do Cyberpunk. Em vez da areia (que fica só para a troca de cenário, I5), o
glitch aprovado (P/32, P/67 e a magia A3): as **lascas** vermelhas e verdes saem de trás dela, tremendo,
girando e mudando de forma, com brilhos nas pontas; o corpo inteiro falha (``acessorio_glitch.compor``) e
some por faixas horizontais. No destino, o caminho contrário: as lascas estouram de trás do lugar dela, o
corpo entra pelas faixas, o glitch acalma e o tcham fecha (clarão, eco, as lascas estouram e recolhem,
estrelinhas).

(2026-12-08, Pedro: "o glitch na hora da ida fica um buraco no meio") Na ida as faixas sumiam em ordem
sorteada, então o meio do corpo podia ir antes das pontas, e as lascas só recolhiam depois de o corpo ter
ido: sobrava um anel de lascas com o vão vazio no centro. Agora a ida **fecha para o centro**: as faixas
somem de fora para dentro (``limiares_ida``: a cabeça e os pés primeiro, o peito por último), e o leque
inteiro encolhe junto com o que resta do corpo (``escala_ida``; a base das lascas mais rápido que a ponta,
para elas se encontrarem no meio) até virar um ponto no peito, que pisca numa estrelinha (``PONTO``) antes
do vazio. A chegada não muda.

| fase | t (s) | o que se vê |
|---|---|---|
| falha | 0–0,45 | o corpo começa a falhar; as lascas saem de trás dela a partir de 0,1 |
| some | 0,45–0,95 | o corpo some por faixas de fora para dentro (``limiares_ida``); o leque encolhe junto |
| ponto | 0,95–1,05 | a estrelinha branca no peito, onde tudo fechou |
| vazio | 1,05–1,10 | nada (o salto) |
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
PONTO = (SOME[1], 1.05)     # a estrelinha onde a ida fechou
PONTO_BRACO = (2, 1)        # o braço dela, por metade de ``PONTO``
FECHA = 0.6                 # o expoente do leque encolhendo na ida (``escala_ida``)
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
        return _rampa(t, ((0.1, 0.0), (0.3, 1.1), (0.4, 0.95), (0.85, 1.0), (SOME[1], 0.0)))
    return _rampa(t, ((CHEGA[0], 0.0), (1.25, 1.15), (1.35, 0.95), (1.95, 0.85), (2.08, 1.25), (2.3, 0.0)))


def some(t: float) -> float:
    """Quanto do corpo já foi (0 = inteiro, 1 = sumiu)."""
    if t < CHEGA[0]:
        return _rampa(t, ((SOME[0], 0.0), (SOME[1], 1.0)))
    return _rampa(t, ((ENTRA[0], 1.0), (ENTRA[1], 0.0)))


def escala_ida(t: float) -> float:
    """O tamanho do leque na ida (1 = inteiro): encolhe junto com o corpo que resta, até o ponto do peito. Um
    pouco mais devagar que o corpo (``FECHA``), para as pontas seguirem passando da faixa que sobra."""
    if t >= CHEGA[0]:
        return 1.0
    return max(0.0, 1.0 - some(t)) ** FECHA


def centro(caixa: tuple[int, int, int, int]) -> tuple[float, float]:
    """O ponto de onde as lascas saem e para onde a ida fecha: no meio, um pouco acima (o peito)."""
    x0, y0, x1, y1 = caixa
    return (x0 + x1) / 2, y0 + 0.45 * (y1 - y0)


def limiares_ida(semente: int, y0: int, y1: int, linhas: int) -> np.ndarray:
    """Como ``acessorio_glitch.limiares`` (as mesmas faixas de 3–9 px), mas a ordem vai de fora para dentro:
    as faixas longe do peito (``centro``, entre as linhas ``y0``–``y1`` do corpo) somem primeiro e as do
    peito por último, com um sorteio leve para a borda não andar reta. O meio nunca abre antes das pontas."""
    c = y0 + 0.45 * (y1 - y0)
    raio = max(c - y0, y1 - c, 1.0)
    rng, out, y = glitch._rng(semente, 16), np.empty(linhas), 0
    alto = 1.0 - glitch.FRENTE - 0.02
    while y < linhas:
        h = int(rng.integers(3, 10))
        d = min(1.0, abs(y + h / 2 - c) / raio)
        out[y:y + h] = 0.02 + alto * (0.82 * (1.0 - d) + 0.18 * rng.random())
        y += h
    return out


def lascas(caixa: tuple[int, int, int, int], w: int, h: int, aberto: float, semente: int, passo: int,
           escala: float = 1.0) -> list[tuple[str, list[tuple[int, int]], tuple[int, int]]]:
    """As lascas pontudas de trás da figura (``caixa`` = x0, y0, x1, y1 dela no canvas w×h): (cor, triângulo,
    ponta), vermelhas e verdes alternadas, como na P/67. A cada passo as pontas tremem, a largura muda e o
    leque gira um pouco: a forma se deforma e anda. Dentro do canvas. ``escala`` < 1 encolhe o leque inteiro
    para o centro, a base mais rápido que a ponta (as lascas se encontram no meio): a ida fechando sem deixar
    vão no meio."""
    x0, y0, x1, y1 = caixa
    mx, my = (x1 - x0) / 2, (y1 - y0) / 2
    cx, cy = centro(caixa)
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
        rx, ry = (max(mx, 45) + 8) * escala, max(my, 45) * escala
        dx, dy = rx * ponta * math.cos(ang), ry * ponta * math.sin(ang)
        f = min(1.0, (w - 2 - cx) / dx if dx > 0 else 1.0, (1 - cx) / dx if dx < 0 else 1.0,
                (h - 2 - cy) / dy if dy > 0 else 1.0, (1 - cy) / dy if dy < 0 else 1.0)
        tip = (round(cx + dx * f), round(cy + dy * f))
        b = base * escala   # fechando, a base vai para o centro mais rápido que a ponta: o miolo não abre
        pts = [(cx + rx * b * math.cos(ang - larg), cy + ry * b * math.sin(ang - larg)), tip,
               (cx + rx * b * 1.4 * math.cos(ang + larg), cy + ry * b * 1.4 * math.sin(ang + larg))]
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
        # (2026-12-08) a ida some de fora para dentro: o meio não abre antes das pontas
        self.limiar_ida = limiares_ida(semente, int(ys[0]), int(ys[-1]), h0)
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
        ponto = PONTO[0] <= t < PONTO[1]
        if ab <= 0 and s >= 1.0 and not ponto:
            return Quadro(QImage(), x, y, (0, 0, 0, 0))
        # o corpo: sumindo (lá, de ``img`` para o vazio) ou entrando (cá, do vazio para ``img``)
        if t < CHEGA[0]:
            antes, depois, troca = self._img, self._vazio, s
        else:
            antes, depois, troca = self._vazio, self._img, 1.0 - s
        if clarao:   # o corpo inteiro branco, menos o traço (o que "mudou" do vazio para ela)
            antes, depois, troca = self._vazio, self._img, 1.0
        e = glitch.Estado(q, f, 0.6 * f, troca, clarao, nivel=2)
        limiar = self.limiar_ida if t < CHEGA[0] else self.limiar
        corpo = glitch.compor(antes, depois, e, self.semente, limiar) if s < 1.0 or clarao else None
        out = QImage(self.w, self.h, QImage.Format.Format_RGBA8888)
        out.fill(0)
        p = QPainter(out)
        ps = glitch.passo(q, self.semente, 0.0)
        if ab > 0:
            p.setPen(Qt.PenStyle.NoPen)
            pontas = []
            for cor, pts, tip in lascas(self._caixa, self.w, self.h, ab, self.semente, ps, escala_ida(t)):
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
        if ponto:
            self._ponto(out, t)
        return Quadro(out, x, y, (0, 0, self.w, self.h))

    def _ponto(self, out: QImage, t: float) -> None:
        """Onde a ida fechou: uma estrelinha branca no peito, que encolhe e some (o fim da ida, não seco)."""
        meio = (PONTO[0] + PONTO[1]) / 2
        braco = PONTO_BRACO[0] if t < meio else PONTO_BRACO[1]
        cx, cy = (round(v) for v in centro(self._caixa))
        cor = QColor("#ffffff")
        for dx, dy in magia.estrela_px(braco, t >= meio):
            if 0 <= cx + dx < self.w and 0 <= cy + dy < self.h:
                out.setPixelColor(cx + dx, cy + dy, cor)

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


__all__ = ["CHEGA", "DURACAO", "ENTRA", "PONTO", "SOME", "Salto", "abre", "centro", "escala_ida", "forca",
           "lascas", "limiares_ida", "some"]

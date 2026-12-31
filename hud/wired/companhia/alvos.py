"""Em que parte dela o mouse está (c2, c3, c11): rosto, cabelo, botas, o chaveiro laranja, o ombro, a
mão ou o corpo.

Puro (numpy, sem Qt): recebe os pixels do quadro da folha, sem roupa trocada, e a âncora dele
(``acessorio_camada.Ancora``: o alto da cabeça, a base do pescoço e a vista). A cabeça sai da âncora, que já
vem certa virada, sentada, deitada e espelhada; dentro dela a pele é o rosto e o resto é cabelo. Pixel
transparente não é ela.
"""

from __future__ import annotations

import numpy as np

NADA, CORPO, CABELO, ROSTO, BOTAS, CHAVEIRO, OMBRO, MAO = range(8)
PARTES = (None, "corpo", "cabelo", "rosto", "botas", "chaveiro", "ombro", "mao")

BOTA_ALTA = 35  # px da folha, da sola ao cano
BOTA_LARGA = 50  # px do par de botas sentada ou deitada
MAO_FOLGA = 4  # px em volta da pele que ainda valem a mão: ela é pequena para o mouse
SEM_BOTAS = frozenset({"tomar-cha", "cha-segurar"})  # de joelhos, os pés ficam debaixo da saia


def _vizinhos(m: np.ndarray, r: int) -> np.ndarray:
    """Quantos pixels de ``m`` há no quadrado de raio ``r`` em volta de cada um."""
    s = np.pad(m.astype(np.int32), ((r + 1, r), (r + 1, r))).cumsum(0).cumsum(1)
    n = 2 * r + 1
    return s[n:, n:] - s[:-n, n:] - s[n:, :-n] + s[:-n, :-n]


def _fechar(m: np.ndarray, r: int) -> np.ndarray:
    """Tapa os buracos de ``m`` de até ``2r`` px (os olhos no rosto, as fivelas nas botas)."""
    maior = _vizinhos(np.pad(m, r), r) > 0
    return (_vizinhos(maior, r) == (2 * r + 1) ** 2)[r:-r, r:-r]


def classificar(rgba: np.ndarray, ancora=None) -> np.ndarray:
    """O mapa do quadro (altura × largura, ``uint8``): índice em ``PARTES`` de cada pixel. Sem âncora, só o
    que a cor diz (cabelo e chaveiro) e o corpo."""
    r, g, b = (rgba[..., i].astype(np.int16) for i in range(3))
    dela = rgba[..., 3] > 0
    mapa = np.where(dela, CORPO, NADA).astype(np.uint8)
    if not dela.any():
        return mapa
    alto, larg = dela.shape
    y, x = np.mgrid[:alto, :larg]
    vermelho = dela & (r - g > 35) & (b - g > 9)
    mapa[_fechar(vermelho, 2) & dela] = CABELO
    cabeca = np.zeros_like(dela)
    if ancora is not None:
        (cx, cy), (px, py) = ancora.cabeca, ancora.pescoco
        vx, vy = px - cx, py - cy
        lado = max(1.0, float(np.hypot(vx, vy)))
        # ao longo do eixo alto da cabeça → pescoço (0 a 1) e de través, na mesma medida
        t = ((x - cx) * vx + (y - cy) * vy) / lado ** 2
        u = ((x - cx) * vy - (y - cy) * vx) / lado ** 2
        cabeca = (t < 0.98) & (np.abs(u) < 0.7)
        no_topo = dela & (t > -0.2) & cabeca & (((t < 0.75) & (np.abs(u) < 0.58)) | vermelho)
        mapa[no_topo] = CABELO
        if ancora.tag not in SEM_BOTAS:
            mapa[_botas(r, g, b, dela, x, y, ancora)] = BOTAS
        if ancora.vista != "costas":
            pele = dela & (r > 165) & (g > 110) & (r - b > 55) & (g - b > 8)
            pele |= dela & (r > 165) & (r - b > 75) & (t > 0.55) & (np.abs(u) < 0.42)  # os olhos e a boca
            miolo = (t > 0.3) & (t < 1.02) & (np.abs(u) < 0.55)
            mapa[_fechar(pele & miolo, 6) & dela & miolo] = ROSTO
        ombro = dela & (mapa == CORPO) & (t >= 0.9) & (t < 1.42) & (np.abs(u) < 0.95)
        mapa[ombro] = OMBRO
        # a mão: pele do lado do corpo, entre o pescoço e a barra (ou erguida, acenando). O dourado da barra e
        # das borboletas é menos vermelho que ela
        pele = dela & (r > 150) & (r - g >= 28) & (g - b >= 8) & (r - b >= 55)
        pele &= (np.abs(u) > 0.6) & (t > -0.3) & (t < 2.05) | (np.abs(u) > 0.24) & (t > 1.02) & (t < 2.05)
        pele &= (_vizinhos(pele, 2) >= 7) & (_vizinhos(pele, 5) >= 32)  # o enfeite do casaco é menor
        mapa[(_vizinhos(pele, MAO_FOLGA) > 0) & dela & (mapa != ROSTO) & (mapa != BOTAS)] = MAO
    laranja = dela & ~cabeca & (r > 150) & (g > 55) & (g < 135) & (b < 75) & (r - g > 75)
    miudo = laranja & (_vizinhos(laranja, 4) >= 12)  # o chaveiro é um borrão; um pixel solto, não
    mapa[(_vizinhos(miudo, 1) > 0) & dela] = CHAVEIRO
    claro = dela & (rgba[..., :3].min(axis=2) > 150)
    solto = dela & (_vizinhos(dela, 5) < 34)  # os "z" do sono e o vapor do chá, no ar
    mapa[solto & (_vizinhos(claro & solto, 2) > 0)] = NADA
    return mapa


def _botas(r, g, b, m, x, y, ancora) -> np.ndarray:
    """As botas: o escuro da faixa de baixo; sentada, só do lado dos joelhos, e deitada, só na outra ponta."""
    ys, xs = np.nonzero(m & ~((r - g > 35) & (b - g > 9)))  # sem o cabelo, que passa dos pés deitada
    if not len(ys):
        return np.zeros_like(m)
    faixa = m & (y >= ys.max() + 1 - BOTA_ALTA)
    if ancora.vista in ("sentada", "deitada"):
        esquerda = (ancora.vista == "sentada") != ancora.espelho
        x0, x1 = xs.min(), xs.max()
        faixa &= (x <= x0 + BOTA_LARGA) if esquerda else (x >= x1 - BOTA_LARGA)
    escuro = faixa & (r < 90) & (g < 75) & (b < 90) & ~((g > r + 8) & (g > b + 4))  # o verde é a capa
    return _fechar(escuro, 3) & faixa


def parte(mapa: np.ndarray, x: float, y: float) -> str | None:
    """A parte dela no ponto do quadro; ``None`` fora dela."""
    i, j = int(np.floor(y)), int(np.floor(x))
    if not (0 <= i < mapa.shape[0] and 0 <= j < mapa.shape[1]):
        return None
    return PARTES[mapa[i, j]]


def contorno(alfa: np.ndarray) -> np.ndarray:
    """A borda de 1 px por fora da silhueta (o brilho de "dá para clicar", c13)."""
    m = alfa > 0
    return (_vizinhos(m, 1) > 0) & ~m


__all__ = ["PARTES", "classificar", "contorno", "parte"]

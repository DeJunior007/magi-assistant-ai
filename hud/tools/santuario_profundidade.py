"""Gera o mapa de profundidade do quarto de hoje (``specs/santuario-luz``). Nada do HUD usa isto.

    nice -n 19 .venv/bin/python hud/tools/santuario_profundidade.py PASTA

Lê ``ambiente.webp`` e grava em ``PASTA`` (px QHD, no recorte ``TEX``):

- ``mapa-profundidade.png`` (RGB): R = profundidade da frente (0 = céu, 255 = perto), G = profundidade do que
  está **atrás** de cada silhueta (0 = céu), B = material (255 piso, 128 vidro de lanterna ou tela);
- ``mapa-atras.png`` (RGB): a cor do que está atrás, só numa faixa de ``FAIXA`` px em volta das silhuetas. É o
  que aparece quando a câmera anda, no lugar do buraco.

A silhueta vem dos pixels, não de caixas: o alfa do ambiente (``santuario_recortes.py``) e, entre duas
peças pintadas, um contorno aproximado à mão refinado por cor e distância.
Precisa do scipy; quem lê os PNG não precisa.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

HUD = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HUD), str(HUD / "tools")]

import santuario_recortes as recortes  # noqa: E402
from wired import santuario  # noqa: E402
from wired import santuario_pontos as sp  # noqa: E402

REC = (690, 150, 1420, 870)  # o quarto visível (px QHD)
MARGEM = 48  # o que a câmera pode descobrir em volta
TEX = (REC[0] - MARGEM, REC[1] - MARGEM, REC[2] + 2 * MARGEM, REC[3] + 2 * MARGEM)
FAIXA = 26  # px de fundo refeito atrás de cada silhueta
NIVEIS = 32  # a busca do shader anda nestes degraus: toda superfície reta fica exatamente num deles
FUNDO, FRENTE = (
    14 / NIVEIS,
    28 / NIVEIS,
)  # o guarda-corpo de baixo e a borda da frente (px do piso: 925 e 1003)
Y_FUNDO, Y_FRENTE = 925, 1003


def piso(y: float | np.ndarray) -> float | np.ndarray:
    """A profundidade do piso na linha ``y`` (o pé de cada coisa diz a profundidade dela)."""
    return FUNDO + (FRENTE - FUNDO) * np.clip((y - Y_FUNDO) / (Y_FRENTE - Y_FUNDO), 0, 1)


def degrau(v: float | np.ndarray) -> np.ndarray:
    return np.round(np.asarray(v) * NIVEIS) / NIVEIS


#: contornos aproximados (px QHD): nome → (profundidade, polígonos, folga do refino em px)
PECAS: dict[str, tuple[float, list[list[tuple[int, int]]], int]] = {
    "poste-esq": (
        15 / NIVEIS,
        [
            [(806, 618), (852, 618), (852, 918), (860, 922), (860, 939), (806, 939)],
            [(852, 700), (932, 620), (905, 620), (852, 676)],
        ],
        4,
    ),
    "poste-meio": (
        15 / NIVEIS,
        [
            [(1488, 620), (1530, 620), (1531, 918), (1536, 922), (1536, 939), (1484, 939), (1488, 915)],
            [(1490, 708), (1490, 688), (1440, 622), (1412, 624)],
            [(1530, 700), (1605, 630), (1598, 620), (1570, 622), (1530, 665)],
        ],
        4,
    ),
    "vaso-esq": (
        float(degrau(piso(937))),
        [
            [
                (858, 752),
                (920, 748),
                (950, 764),
                (970, 795),
                (970, 832),
                (952, 850),
                (926, 862),
                (934, 862),
                (934, 878),
                (925, 937),
                (866, 939),
                (862, 880),
                (858, 860),
            ]
        ],
        5,
    ),
    "vaso-dir": (
        float(degrau(piso(959))),
        [
            [(1774, 903), (1838, 903), (1836, 918), (1829, 961), (1782, 961)],
            [
                (1792, 772),
                (1812, 764),
                (1832, 782),
                (1850, 800),
                (1848, 900),
                (1836, 906),
                (1774, 906),
                (1752, 874),
                (1748, 846),
                (1760, 800),
                (1776, 788),
            ],
        ],
        6,
    ),
    "cabo": (
        float(degrau(piso(965))),
        [
            [
                (1733, 828),
                (1745, 828),
                (1746, 882),
                (1739, 914),
                (1754, 935),
                (1773, 944),
                (1773, 955),
                (1746, 957),
                (1738, 969),
                (1722, 967),
                (1734, 950),
                (1726, 914),
                (1733, 880),
            ]
        ],
        4,
    ),
    "quiosque": (
        float(degrau(piso(982))),
        [
            [
                (1656, 754),
                (1740, 753),
                (1749, 766),
                (1738, 834),
                (1729, 838),
                (1727, 850),
                (1716, 872),
                (1718, 964),
                (1731, 967),
                (1730, 975),
                (1699, 985),
                (1622, 981),
                (1621, 971),
                (1642, 963),
                (1641, 874),
                (1614, 873),
                (1611, 862),
                (1640, 832),
                (1646, 805),
            ]
        ],
        5,
    ),
}


#: as linhas (y) de cada degrau da escada
DEGRAUS = (
    (617, 628),
    (663, 674),
    (695, 706),
    (725, 734),
    (756, 767),
    (796, 808),
    (844, 856),
    (894, 907),
    (944, 958),
)


def poligono(polis: list, forma: tuple[int, int]) -> np.ndarray:
    im = Image.new("1", (forma[1], forma[0]))
    d = ImageDraw.Draw(im)
    for p in polis:
        d.polygon([(x - TEX[0], y - TEX[1]) for x, y in p], fill=1)
    return np.array(im)


def refinar(m: np.ndarray, rgb: np.ndarray, folga: int, valido: np.ndarray) -> np.ndarray:
    """Na faixa de ``folga`` px em volta da borda de ``m``, cada pixel vai para o lado mais parecido."""
    dentro = ndi.binary_erosion(m, iterations=folga)
    fora = ~ndi.binary_dilation(m, iterations=folga)
    perto = ndi.binary_dilation(m, iterations=folga * 4)
    faixa = ~dentro & ~fora & valido

    def traco(q: np.ndarray) -> np.ndarray:
        y, x = np.nonzero(q)
        return np.column_stack([rgb[y, x], x * 2.2, y * 2.2])

    a, b = traco(dentro & valido), traco(fora & perto & valido)
    if not len(a) or not len(b) or not faixa.any():
        return m & valido
    alvo = traco(faixa)
    da = cKDTree(a).query(alvo, k=3)[0].mean(1)
    db = cKDTree(b).query(alvo, k=3)[0].mean(1)
    out = dentro.copy()
    out[faixa] = da < db
    # sem ilhas nem furos de poucos pixels: a borda sai em células, como a arte
    out = ndi.median_filter(out.astype(np.uint8), 5).astype(bool)
    return out & valido


def gerar() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    x0, y0, w, h = TEX
    amb = np.array(Image.open(santuario.AMBIENTE_PATH).convert("RGBA"))[y0 : y0 + h, x0 : x0 + w]
    rgb, cheio = amb[..., :3].astype(np.float32), amb[..., 3] >= 128
    ys, xs = np.mgrid[:h, :w]
    xs, ys = xs + x0, ys + y0

    d = np.full((h, w), 25 / NIVEIS, np.float32)  # o andar de cima
    d[ys < 174] = FRENTE  # a viga do teto
    d[(ys >= 448) & (ys < 615)] = FRENTE  # o guarda-corpo e a viga de cima
    d[recortes.plantas((h, w), (x0, y0))] = FRENTE  # as plantas apoiadas no guarda-corpo tampam junto com ele
    # atrás da grade de cima: os vasos e o canto (o que não é trave)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    vao = (ys >= 470) & (ys < 545) & (((xs > 782) & (xs < 915)) | ((xs > 1575) & (xs < 1985)))
    trave = (r > g * 2.1) & (r < 150) & (b > r * 0.62)
    trave = ndi.binary_opening(ndi.binary_closing(trave, iterations=2), np.ones((25, 5)))
    d[vao & ~trave] = 26 / NIVEIS
    d[(ys >= 615) & (ys < 656)] = FUNDO
    d[(ys >= 656) & (ys < 925)] = FUNDO
    chao = ys >= 925
    d[chao] = piso(ys[chao])
    # as paredes dos lados do andar de baixo: a profundidade do piso onde elas encostam
    base = 955 + (xs - 1990) * 0.39
    parede = (xs >= 1990) & (ys >= 622) & (ys < base)
    d[parede] = piso(base)[parede]
    atras_escada = (xs >= 1838) & (xs < 1990) & (ys >= 622) & (ys < 958)
    d[atras_escada] = degrau(piso(952))
    d[(xs < 808) & (ys >= 627) & (ys < 925)] = 15 / NIVEIS
    t, sob = (
        np.clip((ys - 613) / 14, 0, 1),
        (ys >= 613) & (ys < 627),
    )  # o lado de baixo da viga vai para o fundo
    d[sob] = (FRENTE + (np.broadcast_to(d[627 - y0], d.shape) - FRENTE) * t)[sob]
    material = np.zeros((h, w), np.uint8)
    material[(ys >= 925) & (ys < 1003) & (xs > 784) & ((xs < 1990) | (ys >= base)) & ~atras_escada] = 255

    pecas: list[np.ndarray] = []
    for nome, (prof, polis, folga) in PECAS.items():
        m = refinar(poligono(polis, (h, w)), rgb, folga, cheio)
        if nome == "quiosque":
            m |= poligono([[(1652, 770), (1724, 770), (1722, 820), (1645, 820)]], (h, w))
        # o contorno escuro é da peça, não do fundo
        m |= ndi.binary_dilation(m, iterations=3) & cheio & (r + g + b < 135) & (np.abs(d - prof) > 0.05)
        d[m], material[m] = prof, 0
        pecas.append(m)
    # a escada: as traves claras dentro da caixa dela, com o contorno escuro
    caixa = (xs >= 1846) & (xs < 1994) & (ys >= 585) & (ys < 987)
    esc = caixa & (r > 104) & (r > b * 0.85)
    esc &= (ys < 944) | (ys < 985) & ((xs < 1880) | (xs > 1966)) | (ys < 962) & (xs > 1876) & (xs < 1970)
    lados = ((xs > 1849) & (xs < 1877)) | ((xs > 1953 + (ys - 585) * 0.04) & (xs < 1980 + (ys - 585) * 0.03))
    esc |= caixa & lados & (ys < 984) & (r > 60)
    for a, z in DEGRAUS:
        esc |= (ys >= a) & (ys < z) & (xs >= 1866) & (xs < 1956 + (ys - 585) * 0.03)
    # embaixo, o banzo da esquerda é só o poste (da borda escura em x 1858 para a direita): o piso rosa na
    # frente dele era tomado por degrau, e a sombra do vaso da direita acabava num corte reto (2026-12-10)
    esc &= ~((ys >= 950) & (xs < 1857))
    esc = ndi.binary_opening(ndi.binary_closing(esc, iterations=2), iterations=2)
    esc = ndi.binary_dilation(esc, iterations=2) & caixa & cheio
    d[esc], material[esc] = degrau(piso(984)), 0
    pecas.append(esc)
    # migalhas do fundo presas na silhueta de uma peça (quiosque, cabo, vaso): vão com ela
    longe = cheio & (np.abs(d - FUNDO) < 0.001) & (ys > 745) & (ys < 925) & (xs > 1560) & (xs < 1842)
    longe &= (ys < 858) | (ys > 872) & (xs > 1722)
    rot, n = ndi.label(longe)
    migalha = longe & (ndi.sum_labels(longe, rot, np.arange(n + 1))[rot] < 260)
    _, (iy, ix) = ndi.distance_transform_edt(~np.any(pecas, axis=0), return_indices=True)
    d[migalha] = d[iy, ix][migalha]
    # quem fica na frente de tudo: as paredes de pedra dos lados e o que está abaixo do piso
    for m in ((xs < 783), (xs >= 1985) & (ys < 615), (xs >= 2128) & (ys < 1003)):
        d[m], material[m] = 29 / NIVEIS, 0
    # lanternas: o corpo inteiro na mesma profundidade, o vidro marcado
    for nome, lt in sp.LANTERNAS.items():
        x, y, lw, lh = lt["vidro"]
        corpo = (xs >= x - 10) & (xs < x + lw + 10) & (ys >= y - 45) & (ys < y + lh + 26) & cheio
        if nome == "poste-dir":
            corpo &= ~esc
        if nome != "parede-dir":
            d[corpo] = 26 / NIVEIS if nome.startswith("cima") else 15 / NIVEIS
        material[(xs >= x) & (xs < x + lw) & (ys >= y) & (ys < y + lh) & cheio & ~esc] = 128
    x, y, lw, lh = sp.QUIOSQUE_TELA
    material[(xs >= x) & (xs < x + lw) & (ys >= y) & (ys < y + lh)] = 128
    x, y, lw, lh = sp.ESTANDARTE_CAIXA
    d[(xs >= x - 4) & (xs < x + lw + 4) & (ys >= 174) & (ys < y + lh + 8) & cheio] = 24 / NIVEIS
    d[~cheio], material[~cheio] = 0.0, 0

    # o que está atrás: o pixel mais perto que é mais fundo, espelhado na borda (continua a textura)
    atras, cor = np.zeros((h, w), np.float32), np.zeros((h, w, 3), np.uint8)
    for k in range(NIVEIS, 14, -1):
        alvo = np.round(d * NIVEIS) == k
        fundo = d < (k - 1.5) / NIVEIS
        if not alvo.any():
            continue
        dist, (iy, ix) = ndi.distance_transform_edt(~fundo, return_indices=True)
        q = alvo & (dist <= FAIXA)
        yy, xx = np.nonzero(q)
        by, bx = iy[yy, xx], ix[yy, xx]
        my, mx = np.clip(2 * by - yy, 0, h - 1), np.clip(2 * bx - xx, 0, w - 1)
        ruim = np.abs(d[my, mx] - d[by, bx]) > 0.05  # o espelho caiu noutra peça: repete a borda
        my[ruim], mx[ruim] = by[ruim], bx[ruim]
        atras[yy, xx], cor[yy, xx] = d[by, bx], amb[my, mx, :3]
    return d, atras, material, cor


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    d, atras, material, cor = gerar()
    rgb = np.dstack([np.round(d * 255), np.round(atras * 255), material]).astype(np.uint8)
    Image.fromarray(rgb).save(pasta / "mapa-profundidade.png", optimize=True)
    Image.fromarray(cor).save(pasta / "mapa-atras.png", optimize=True)
    print(f"{TEX[2]}x{TEX[3]}: {(d > 0).mean():.0%} de cenário, {(atras > 0).mean():.0%} com fundo refeito")
    return 0


if __name__ == "__main__":
    sys.exit(main())

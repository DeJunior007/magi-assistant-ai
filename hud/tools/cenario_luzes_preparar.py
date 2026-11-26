"""Gera as imagens das luzes do palco (``hud/wired/cenario_luzes.py``) em ``hud/images/palco/luzes/``.

Uso (reprodutível; só lê ``hud/images/palco/frente.webp``):

    .venv/bin/python hud/tools/cenario_luzes_preparar.py

Todas as imagens são PNG em tons de cinza cujo valor é um **índice** (a cor sai em tempo de
execução, da arte graduada pela hora ou da luz somada):

- ``vidro.png`` (px do arquivo, caixa ``VIDRO``): 1 = caixilho; 2..5 = vidro, classe de distância à
  chama (0 = perto), com dither ordenado na fronteira; 6..9 = as mesmas classes nas células do reflexo
  (só aparece apagada). Células de 4 px alinhadas à grade global do arquivo;
- ``chama.png`` (células, 4 desenhos de 7×6 lado a lado): 1 = laranja, 2 = amarelo, 3 = miolo;
- ``halo.png`` (células, caixa ``HALO``): 1..3 = anel (3 = perto), dither ordenado 4×4;
- ``tela.png`` (px, caixa ``TELA``): 255 = dentro da tela (o fundo roxo e o que está nele);
- ``brilho.png`` (px, caixa ``BRILHO``): 1..2 = elipse do brilho da tela, 0 dentro da tela;
- ``olhos.png`` (px, 2 retalhos 11×12): 0 = arte, 1 = fundo da tela, 2 = pálpebra ("meio", "fechado").

Os desenhos à mão (chamas, pálpebras) são as grades de caracteres abaixo.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud"))

from wired.cenario_luzes import (  # noqa: E402
    BARRAS_X,
    BARRAS_Y,
    BRILHO,
    BRILHO_CENTRO,
    BRILHO_RAIOS,
    CEL,
    CHAMA_CENTRO,
    HALO,
    HALO_CENTRO,
    HALO_RAIOS,
    LUZES_DIR,
    OLHO_TAM,
    PAINEL,
    TELA,
    VIDRO,
)

FRENTE = ROOT / "hud" / "images" / "palco" / "frente.webp"

BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 15 / 32

# chamas no vão do meio (7×6 células): o = laranja, y = amarelo, w = miolo, . = vidro
CHAMAS = [
    [  # 0: baixa
        ".......",
        ".......",
        "...o...",
        "..oyo..",
        "..ywy..",
        "..oyo..",
    ],
    [  # 1: média
        ".......",
        "...o...",
        "...y...",
        "..oyo..",
        "..ywy..",
        "..oyo..",
    ],
    [  # 2: alta, puxada para a esquerda
        "..o....",
        "...o...",
        "..oy...",
        "..yyo..",
        "..ywy..",
        "..oyo..",
    ],
    [  # 3: alta, puxada para a direita
        "....o..",
        "...o...",
        "...yo..",
        "..oyy..",
        "..ywy..",
        "..oyo..",
    ],
]
CHAMA_IDX = {".": 0, "o": 1, "y": 2, "w": 3}

# pálpebras do gato da tela (px: o retalho 11×12 cobre o olho de 9×10 com 1 px de folga):
# . = a arte fica, b = fundo da tela, l = pálpebra (3 px, a espessura do contorno do gato)
OLHO_MEIO = [
    "...........",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "blllllllllb",
    "blllllllllb",
    "blllllllllb",
    "...........",
    "...........",
    "...........",
    "...........",
    "...........",
]
OLHO_FECHADO = [
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "blllllllllb",
    "blllllllllb",
    "blllllllllb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
    "bbbbbbbbbbb",
]
OLHO_IDX = {".": 0, "b": 1, "l": 2}

# vãos dos vidros (px do arquivo): colunas e linhas; o reflexo é uma diagonal de células no alto
VAOS_X = ((58, 67), (72, 99), (104, 113))
VAOS_Y = ((539, 555), (560, 583), (588, 598))
REFLEXO = {(0, 0): 1, (2, 0): 1, (1, 1): 2}  # (vão x, vão y): soma das células da diagonal


def _bayer(i: int, j: int) -> float:
    return float(BAYER[j % 4, i % 4])


def vidro() -> Image.Image:
    x0, y0, w, h = VIDRO
    out = np.zeros((h, w), np.uint8)
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if any(a <= x <= b for a, b in BARRAS_X) or any(a <= y <= b for a, b in BARRAS_Y):
                out[y - y0, x - x0] = 1
                continue
            i, j = x // CEL, y // CEL
            cx, cy = i * CEL + 1.5, j * CEL + 1.5
            d = math.hypot((cx - CHAMA_CENTRO[0]) / CEL, (cy - CHAMA_CENTRO[1]) / CEL) + _bayer(i, j)
            classe = sum(d >= t for t in (2.2, 3.6, 5.2))
            px = next(k for k, (a, b) in enumerate(VAOS_X) if a <= x <= b)
            py = next(k for k, (a, b) in enumerate(VAOS_Y) if a <= y <= b)
            # célula local no vão (a 1ª célula inteira é a 0); reflexo: diagonal perto do canto de cima
            li = i - math.ceil(VAOS_X[px][0] / CEL)
            lj = j - math.ceil(VAOS_Y[py][0] / CEL)
            k = REFLEXO.get((px, py))
            reflexo = k is not None and li >= 0 and lj >= 0 and li + lj == k
            out[y - y0, x - x0] = (6 if reflexo else 2) + classe
    return Image.fromarray(out, "L")


def chama() -> Image.Image:
    w, h = PAINEL[2] // CEL, PAINEL[3] // CEL
    out = np.zeros((h, w * len(CHAMAS)), np.uint8)
    for q, grade in enumerate(CHAMAS):
        assert len(grade) == h and all(len(ln) == w for ln in grade), f"chama {q}: {w}×{h}"
        for y, ln in enumerate(grade):
            for x, ch in enumerate(ln):
                out[y, q * w + x] = CHAMA_IDX[ch]
    return Image.fromarray(out, "L")


def halo() -> Image.Image:
    x0, y0, w, h = HALO
    assert x0 % CEL == 0 and y0 % CEL == 0 and w % CEL == 0 and h % CEL == 0
    out = np.zeros((h // CEL, w // CEL), np.uint8)
    for j in range(h // CEL):
        for i in range(w // CEL):
            gi, gj = x0 // CEL + i, y0 // CEL + j
            cx, cy = gi * CEL + 1.5, gj * CEL + 1.5
            d = math.hypot((cx - HALO_CENTRO[0]) / CEL, (cy - HALO_CENTRO[1]) / CEL) + 1.5 * _bayer(gi, gj)
            out[j, i] = 3 - sum(d >= r for r in HALO_RAIOS)
    return Image.fromarray(out, "L")


def tela_mascara(frente: np.ndarray) -> np.ndarray:
    """Dentro da tela: o fundo roxo saturado ligado (maior região) com os buracos (conteúdo)
    preenchidos, menos 1 px na borda (a transição para o bisel fica com a arte)."""
    from scipy import ndimage

    x0, y0, w, h = TELA
    sub = frente[y0:y0 + h, x0:x0 + w, :3].astype(int)
    r, g, b = sub[..., 0], sub[..., 1], sub[..., 2]
    fundo = (b > 170) & (r < 170) & (g < 90) & (b - r > 60)
    rot, _ = ndimage.label(fundo)
    maior = np.bincount(rot.ravel())[1:].argmax() + 1
    m = ndimage.binary_fill_holes(rot == maior)
    m = ndimage.binary_opening(m, iterations=2)  # tira o fiapo do bisel no canto de cima
    return ndimage.binary_erosion(m, iterations=1)


def brilho(mascara_tela: np.ndarray) -> Image.Image:
    x0, y0, w, h = BRILHO
    out = np.zeros((h, w), np.uint8)
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            tx, ty = x - TELA[0], y - TELA[1]
            if 0 <= tx < TELA[2] and 0 <= ty < TELA[3] and mascara_tela[ty, tx]:
                continue
            i, j = x // CEL, y // CEL
            cx, cy = i * CEL + 1.5, j * CEL + 1.5
            e = _bayer(i, j) * 0.18
            dx, dy = (cx - BRILHO_CENTRO[0]) / CEL, (cy - BRILHO_CENTRO[1]) / CEL
            nivel = 0
            for n, (rx, ry) in zip((2, 1), BRILHO_RAIOS, strict=True):
                if math.hypot(dx / rx, dy / ry) + e < 1.0:
                    nivel = n
                    break
            out[y - y0, x - x0] = nivel
    return Image.fromarray(out, "L")


def olhos() -> Image.Image:
    w, h = OLHO_TAM
    out = np.zeros((h, 2 * w), np.uint8)
    for q, grade in enumerate((OLHO_MEIO, OLHO_FECHADO)):
        assert len(grade) == h and all(len(ln) == w for ln in grade)
        for y, ln in enumerate(grade):
            for x, ch in enumerate(ln):
                out[y, q * w + x] = OLHO_IDX[ch]
    return Image.fromarray(out, "L")


def main() -> int:
    frente = np.asarray(Image.open(FRENTE).convert("RGBA"))
    LUZES_DIR.mkdir(parents=True, exist_ok=True)
    m = tela_mascara(frente)
    imgs = {"vidro.png": vidro(), "chama.png": chama(), "halo.png": halo(),
            "tela.png": Image.fromarray((m * 255).astype(np.uint8), "L"), "brilho.png": brilho(m),
            "olhos.png": olhos()}
    for nome, im in imgs.items():
        im.save(LUZES_DIR / nome, optimize=True)
        print(Path(LUZES_DIR / nome).relative_to(ROOT), im.size, sorted(np.unique(np.asarray(im)).tolist()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

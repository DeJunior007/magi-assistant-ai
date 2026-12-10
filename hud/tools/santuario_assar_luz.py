"""Assa o que é parado na profundidade do santuário (``specs/santuario-luz`` §10). Nada do HUD roda isto.

    nice -n 19 .venv/bin/python hud/tools/santuario_assar_luz.py PASTA

Lê ``ambiente.webp``, ``ceu.webp`` e ``mapa-profundidade.png`` de ``hud/images/santuario`` e grava em
``PASTA`` o ``mapa-quarto.png`` (RGB, px QHD no recorte ``TEX`` do ``santuario_profundidade``):

- R: a luz da janela no piso, em perspectiva a partir do ponto de fuga, pelos vãos da própria arte (o
  guarda-corpo e os postes fazem a sombra); quem dá a cor e a força é a hora;
- G: a sombra parada dos objetos que ficam no piso (terminal, vasos, escada): a deitada, para a frente e
  longe da lanterna mais perto, e a de contato;
- B: os planos da cidade de hoje (0 ar, 85 longe, 170 meio, 255 perto), pelo brilho da massa dos prédios.

A hora, a chuva e as lanternas entram no shader: isto é só a geometria. Precisa do scipy; quem lê o PNG não.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HUD = Path(__file__).resolve().parents[1]
IMG = HUD / "images" / "santuario"
REC, MG = (690, 150, 1420, 870), 48
TX, TY, TW, TH = REC[0] - MG, REC[1] - MG, REC[2] + 2 * MG, REC[3] + 2 * MG
FUGA = (1331 - TX, 734 - TY)  # px QHD do ponto de fuga do piso, no recorte
PISO0, PISO1 = 925 - TY, 1005 - TY  # o pé do guarda-corpo de baixo e a borda da frente
LINHAS_VAO = (892, 780)  # as linhas da arte de onde saem os vãos: a grade e, mais alto, os postes
#: objetos parados no piso: caixa (x0, y0, x1, y1), linha do pé, a faixa de profundidade dele no mapa e a
#: inclinação da sombra das lanternas (px de lado por px de piso; + = para a direita): a mesma do
#: ``santuario_gpu.OBJETOS`` (com sol e lua), a ``santuario_gpu_luz.inclinacao`` no meio da caixa. Até
#: 2026-12-10 era ±2 pelo lado do poste do meio, e o vaso da esquerda jogava a sombra na lanterna dele
OBJETOS = {
    "terminal": ((1630, 815, 1750, 986), 984, (0.72, 0.80), -0.5),
    "vaso-d": ((1755, 815, 1845, 962), 960, (0.58, 0.68), -0.61),
    "vaso-e": ((855, 800, 975, 934), 932, (0.42, 0.60), 2.0),
    "escada": ((1840, 600, 2045, 986), 984, (0.74, 0.84), 2.0),
}
ACHATA = 0.20  # px de piso por px de silhueta (a ``ach`` 5 do shader, ao contrário)


def _rgba(p: Path) -> np.ndarray:
    img = Image.open(p).convert("RGBA").crop((TX, TY, TX + TW, TY + TH))
    return np.asarray(img).astype(np.float32) / 255


def planos(ceu: np.ndarray) -> np.ndarray:
    """0 ar, 1 longe, 2 meio, 3 perto. Prédio é coluna: abaixo do topo é tudo dele, e a silhueta fica reta."""
    lum = ceu @ np.array([0.299, 0.587, 0.114], np.float32)
    massa = nd.grey_closing(nd.grey_opening(lum, size=(13, 13)), size=(9, 9))  # sem as janelinhas acesas
    cidade = (np.arange(TH)[:, None] + TY) > 600
    c1, c2, c3 = np.percentile(massa[680 - TY : 860 - TY], [20, 45, 68])
    out = np.zeros((TH, TW), np.uint8)
    feito = np.zeros((TH, TW), bool)
    for n, c in ((3, c1), (2, c2), (1, c3)):
        m = nd.binary_opening((massa <= c) & cidade, np.ones((15, 11)))
        m = np.maximum.accumulate(m, axis=0) & ~feito
        out[m], feito = n, feito | m
    return out


def janela(al: np.ndarray, piso: np.ndarray) -> np.ndarray:
    """A luz de fora no piso: cada ponto do piso olha, pela fuga, a linha do guarda-corpo; perto da frente,
    a linha dos postes."""
    yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
    k = (PISO0 - FUGA[1]) / np.maximum(yy - FUGA[1], 1)
    xb = np.clip(FUGA[0] + (xx - FUGA[0]) * k, 0, TW - 1).astype(int)
    grade, alto = (1 - al[y - TY] for y in LINHAS_VAO)
    t = np.clip((yy - PISO0) / (PISO1 - PISO0), 0, 1)
    lv = grade[xb] * (1 - np.clip(t * 1.8 - 0.75, 0, 1)) + alto[xb] * np.clip(t * 1.8 - 0.75, 0, 1)
    return nd.gaussian_filter(lv, (1.0, 2.2)) * piso * (1 - 0.45 * t)


def deitada(m: np.ndarray, pe: int, achata: float, inclina: float, some: float) -> np.ndarray:
    """A silhueta deitada no piso, para a frente, longe da luz, sumindo."""
    h = np.zeros((TH, TW), np.float32)
    ys = np.nonzero(m > 0.5)[0]
    alto = pe - ys.min()
    for y in range(pe, min(TH, pe + int(alto * achata) + 1)):
        t = (y - pe) / max(1, alto * achata)
        src = int(pe - t * alto)
        if src < 0:
            break
        h[y] = np.maximum(h[y], np.roll(m[src], int(inclina * t * alto)) * (1 - t * some))
    return nd.gaussian_filter(h, (1.2, 2.5))


def contato(m: np.ndarray, pe: int) -> np.ndarray:
    h = np.zeros((TH, TW), np.float32)
    h[pe - 3 : pe + 5] = m[max(0, pe - 16) : pe + 2].max(0)
    return np.clip(nd.gaussian_filter(h, (3.0, 5.0)) * 1.5, 0, 1)


def sombras(al: np.ndarray, prof: np.ndarray, piso: np.ndarray) -> np.ndarray:
    s = np.zeros((TH, TW), np.float32)
    for (x0, y0, x1, y1), pe, (a0, a1), incl in OBJETOS.values():
        m = np.zeros((TH, TW), np.float32)
        z = (slice(y0 - TY, y1 - TY), slice(x0 - TX, x1 - TX))
        m[z] = ((prof[z] > a0) & (prof[z] < a1) & (al[z] > 0.5)).astype(np.float32)
        if not m.any():
            continue
        # ``deitada`` anda ``inclina`` px por px de silhueta; o shader, ``incl`` por px de piso
        s = np.maximum(s, 0.62 * deitada(m, pe - TY, ACHATA, incl * ACHATA, 0.75))
        s = np.maximum(s, 0.75 * contato(m, pe - TY))
    frente = ((np.arange(TH) + TY > 985) & (np.arange(TH) + TY < 1030))[:, None]
    return s * (piso | frente)


def gerar() -> np.ndarray:
    amb = _rgba(IMG / "ambiente.webp")
    ceu = _rgba(IMG / "ceu.webp")[..., :3]
    mp = np.asarray(Image.open(IMG / "mapa-profundidade.png").convert("RGB")).astype(np.float32) / 255
    prof, piso = mp[..., 0], mp[..., 2] > 0.9
    al = amb[..., 3] * (prof > 0.02)
    r = janela(al, piso)
    g = sombras(al, prof, piso)
    b = planos(ceu).astype(np.float32) / 3
    return np.round(np.dstack([r, g, b]).clip(0, 1) * 255).astype(np.uint8)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    rgb = gerar()
    Image.fromarray(rgb).save(pasta / "mapa-quarto.png", optimize=True)
    print(f"{TW}x{TH}: janela em {(rgb[..., 0] > 8).mean():.0%}, sombra em {(rgb[..., 1] > 8).mean():.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

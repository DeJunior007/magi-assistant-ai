"""As molduras de MELCHIOR, BALTHASAR e CASPER, cada uma na sua cor (SDD specs/hud-graficos, A1 e D1).

    .venv/bin/python hud/tools/santuario_molduras_cor.py SAIDA.webp [--verde 0.6] [--entrada molduras.webp]

Parte da camada oficial (``hud/images/santuario/molduras.webp``) e grava uma **cópia** com a pedra das três
caixas recolorida, 1:1 (nenhuma reamostragem): a luz de cada pixel, o musgo e os rebites ficam; fora das três
caixas nenhum pixel muda. Não escreve por cima da entrada. ``--verde`` é a força da cor do BALTHASAR: 1 é a
forte (a da imagem ``13``); 0.6, a apagada. Confere no fim e imprime a distância entre as três (R12: ≥ 8; a
apagada fica em 6,9 entre verde e azul; a arte de antes tinha 3,3).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import graficos_medidas as gm  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from scipy import ndimage  # noqa: E402
from wired import santuario  # noqa: E402
from wired import santuario_layout as L  # noqa: E402

#: (x0, y0, x1, y1) em px QHD e a cor da unidade
UNIDADES = (((20, 279, 742, 429), "vi"), ((20, 432, 742, 578), "gr"), ((20, 579, 742, 739), "bl"))
VERDE_APAGADO = 0.6


def tingir(rec: np.ndarray, cor: str, forca: float = 1.0) -> None:
    """Recolore no lugar a moldura ``rec`` (RGB) para o matiz de ``cor``: a luz de cada pixel da arte fica, o
    musgo e os rebites também; o miolo escuro ganha só um fio do matiz. ``forca`` < 1 tira croma."""
    lab = gm.oklab(rec.astype(float))
    alvo = gm.oklab(gm.hexa(cor))
    c = np.hypot(lab[..., 1], lab[..., 2])
    hh = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    calvo = float(np.hypot(alvo[1], alvo[2]))
    u = alvo[1:] / calvo
    musgo = ndimage.binary_opening((hh > 95) & (hh < 150) & (c > .055) & (lab[..., 0] > .35))
    # o croma sobe com a luz da pedra (sombra quase neutra, brilho na cor), para ficar pastel e caber no sRGB
    brilho = np.clip(1.2 * lab[..., 0] / alvo[0], 0, 1)
    novo_c = np.where(lab[..., 0] < .27, np.clip(c, 0, .075), .95 * calvo * brilho)
    novo_c *= np.clip((lab[..., 0] - .08) / .12, 0, 1) * forca
    out = np.dstack([lab[..., 0], u[0] * novo_c, u[1] * novo_c])
    for _ in range(6):  # o que não cabe no sRGB perde croma, não muda de matiz
        lin = (out @ np.linalg.inv(gm._M2).T) ** 3 @ np.linalg.inv(gm._M1).T
        out[((lin < -.0005) | (lin > 1)).any(axis=2), 1:] *= .85
    liso = lab[..., 0] < .27  # o miolo: 40% do matiz da unidade, o resto o azul-noite de hoje
    out[liso, 1:] = .4 * out[liso, 1:] + .6 * lab[liso, 1:]
    fica = musgo | (lab[..., 0] > .9)
    r = 12  # os cantos arredondados da moldura: fora deles é a parede
    h, w = rec.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    dx = np.maximum(np.maximum(r - xx, xx - (w - 1 - r)), 0)
    dy = np.maximum(np.maximum(r - yy, yy - (h - 1 - r)), 0)
    fica |= np.hypot(dx, dy) > r
    rec[~fica] = gm.de_oklab(out)[~fica]


def recolorir(a: np.ndarray, verde: float = 1.0) -> np.ndarray:
    """``a`` (RGBA 2560×1440) com as três molduras recoloridas; o alfa fica."""
    out = a.copy()
    for (x0, y0, x1, y1), cor in UNIDADES:
        rec = out[y0:y1, x0:x1, :3].copy()
        tingir(rec, L.PALETA[cor], verde if cor == "gr" else 1.0)
        out[y0:y1, x0:x1, :3] = rec
    out[a[..., 3] == 0] = a[a[..., 3] == 0]
    return out


def distancias(a: np.ndarray) -> list[float]:
    """A distância (OKLab × 100) entre as cores médias: CPU × GPU, GPU × memória, CPU × memória."""
    m = [gm.media_moldura(a[..., :3], r) for r, _ in UNIDADES]
    return [float(100 * np.linalg.norm(m[i] - m[j])) for i, j in ((0, 1), (1, 2), (0, 2))]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("saida", type=Path)
    ap.add_argument("--verde", type=float, default=1.0)
    ap.add_argument("--entrada", type=Path, default=santuario.MOLDURAS_PATH)
    op = ap.parse_args(argv)
    if op.saida.resolve() == op.entrada.resolve():
        raise SystemExit("grave numa cópia: a saída é a própria entrada")
    a = np.asarray(Image.open(op.entrada).convert("RGBA"))
    b = recolorir(a, op.verde)
    Image.fromarray(b).save(op.saida, lossless=True, quality=100, method=6, exact=True)
    lido = np.asarray(Image.open(op.saida).convert("RGBA"))
    fora = np.ones(a.shape[:2], bool)
    for (x0, y0, x1, y1), _ in UNIDADES:
        fora[y0:y1, x0:x1] = False
    if not (lido == b).all() or (lido[fora] != a[fora]).any():
        raise SystemExit("a cópia gravada não confere")
    print(f"{op.saida}: {op.saida.stat().st_size / 1e6:.1f} MB; fora das caixas 0 px mudaram; "
          f"distância entre as molduras: antes {', '.join(f'{d:.1f}' for d in distancias(a))}; "
          f"depois {', '.join(f'{d:.1f}' for d in distancias(b))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

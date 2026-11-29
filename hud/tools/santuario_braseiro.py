"""A3 do santuário: recorta o braseiro gerado no AI Studio e grava ``hud/images/santuario/braseiro.png``.

    .venv/bin/python -I hud/tools/santuario_braseiro.py [--fonte DIR] [--previa saida.png]

R-ARTE (aprovação 2026-11-27): o braseiro não foi desenhado do zero. O recorte do andar de baixo
(``ref-braseiro.png``: QHD x 900–1700, y 620–1070, ampliado 2×) foi ao AI Studio com o prompt 56, que
devolveu o quarto com o braseiro no lugar (``09-braseiro.jpg``). Depois, numa conversa nova, o prompt 57
pintou de verde tudo o que não era braseiro nem sombra (``10-braseiro-verde.jpg``). Como nas camadas, o
verde serve **só de máscara** e as cores vêm do ``09``:

- verde claro = fundo; verde escuro = a sombra no chão; o resto = o braseiro (a maior mancha, sem furos);
- a sombra vira o contorno escuro do cenário com um alfa único, o que melhor reproduz o escurecimento das
  tábuas no ``09`` (mediana por pixel);
- o braseiro sai opaco, nos pixels do ``09``.

O quarto (``ambiente.webp``) **não tem grade de célula**: as bordas só são coerentes em 1 px QHD e os
traços têm 2–3 px. Por isso o braseiro fica na resolução das camadas (QHD, 1:1), como o
``frente-cima.png``, e não é reduzido à célula de 5,33 px do palco antigo. Reduzido assim, ele vira um
borrão: somem a borda, o carvão e as cintas.

Grava o recorte justo (sombra incluída) e imprime o canto, que vai em ``santuario_pontos.BRASEIRO_XY``.
Grava também ``braseiro-frente.png`` (C3): a faixa da bacia logo abaixo da borda da frente
(``BRASEIRO_BORDA_Y``), que o fogo pinta de novo por cima da base da chama.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import santuario_pontos as sp  # noqa: E402

FONTE = Path.home() / "Documentos/condessa-pet/pixel-art/fonte/santuario"
CAMADAS = RAIZ / "hud/images/santuario"
SAIDA = CAMADAS / "braseiro.png"
SAIDA_FRENTE = CAMADAS / "braseiro-frente.png"
FRENTE_ALTURA = 14  # px QHD da faixa da frente: cobre a base da chama (C3)
RECORTE = (900, 620, 800, 450)  # x, y, w, h do ``ref-braseiro.png`` no QHD
CONTORNO = np.array((23, 13, 42), np.float32)  # o contorno escuro do cenário
VERDE_DY = -1  # o ``10`` sai 1 px abaixo do ``09`` (medido: menor diferença dentro da máscara)


def _np(path: Path, w: int, h: int) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS)).astype(np.float32)


def _maior(m: np.ndarray, minimo: int = 0) -> np.ndarray:
    lab, n = nd.label(m)
    if n == 0:
        return m
    sz = nd.sum(m, lab, range(1, n + 1))
    if minimo:
        return np.isin(lab, 1 + np.nonzero(sz > minimo)[0])
    return lab == 1 + int(np.argmax(sz))


def quarto() -> Image.Image:
    ceu = Image.open(CAMADAS / "ceu.webp").convert("RGBA")
    return Image.alpha_composite(ceu, Image.open(CAMADAS / "ambiente.webp").convert("RGBA"))


def recortar(fonte: Path) -> tuple[Image.Image, tuple[int, int], float]:
    x0, y0, w, h = RECORTE
    orig = np.asarray(quarto().crop((x0, y0, x0 + w, y0 + h)).convert("RGB")).astype(np.float32)
    cor = _np(fonte / "09-braseiro.jpg", w, h)
    verde = np.roll(_np(fonte / "10-braseiro-verde.jpg", w, h), VERDE_DY, 0)
    r, g, b = verde[..., 0], verde[..., 1], verde[..., 2]
    verdeish = (g > r + 40) & (g > b + 40)
    fundo = verdeish & (g > 170)
    obj = nd.binary_fill_holes(_maior(~verdeish))
    sombra = _maior(nd.binary_opening(verdeish & ~fundo & ~obj, iterations=1), minimo=200)
    # alfa da sombra: orig·(1 − a) + contorno·a ≈ 09
    den = orig[sombra] - CONTORNO
    a_px = ((orig[sombra] - cor[sombra]) / np.where(np.abs(den) < 1, 1, den)).mean(-1)
    alfa = float(np.clip(np.median(a_px), 0.0, 0.9))
    out = np.zeros((h, w, 4), np.uint8)
    out[sombra, :3] = CONTORNO
    out[sombra, 3] = round(alfa * 255)
    out[obj, :3] = np.clip(np.round(cor[obj]), 0, 255)
    out[obj, 3] = 255
    ys, xs = np.nonzero(obj | sombra)
    caixa = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    img = Image.fromarray(out).crop(caixa)
    return img, (x0 + caixa[0], y0 + caixa[1]), alfa


def previa(braseiro: Image.Image, xy: tuple[int, int], saida: Path) -> None:
    """O andar de baixo com o braseiro e a Condessa (idle 7, k = 1) no ponto ``braseiro``, ampliado 3×."""
    sys.path.insert(0, str(RAIZ / "hud/tools"))
    from santuario_medir import CONDESSA, _colar, _quadro  # noqa: PLC0415
    tela = quarto()
    tela.alpha_composite(braseiro, xy)
    x, piso = sp.PONTOS["braseiro"]
    _colar(tela, _quadro(CONDESSA / "condessa-sheet.png", "idle", 7), x, sp.PISOS[piso])
    corte = tela.crop((960, 700, 1460, 1010))
    corte.resize((corte.width * 3, corte.height * 3), Image.NEAREST).save(saida)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fonte", type=Path, default=FONTE)
    ap.add_argument("--previa", type=Path)
    args = ap.parse_args()
    img, xy, alfa = recortar(args.fonte)
    img.save(SAIDA, optimize=True)
    y0 = sp.BRASEIRO_BORDA_Y - xy[1]
    img.crop((0, y0, img.width, y0 + FRENTE_ALTURA)).save(SAIDA_FRENTE, optimize=True)
    print(f"{SAIDA.relative_to(RAIZ)}: {img.width}×{img.height}, canto QHD {xy}, alfa da sombra {alfa:.2f}")
    if args.previa:
        previa(img, xy, args.previa)
        print(f"prévia: {args.previa}")


if __name__ == "__main__":
    main()

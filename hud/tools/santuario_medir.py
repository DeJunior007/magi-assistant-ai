"""M1 do santuário: a prévia dos pontos sobre as camadas de ``hud/images/santuario``.

    .venv/bin/python hud/tools/santuario_medir.py --previa saida.png

Composição com a Condessa (quadro idle 7 da folha oficial, k = 1) e a gata em cada ponto de
``santuario_pontos``, a frente de cima (``frente-cima.png``, feita por ``santuario_recortes.py``) por cima de
quem está no andar de cima, e as medidas marcadas.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import santuario_pontos as sp  # noqa: E402

SAIDA = RAIZ / "hud/images/santuario"
CONDESSA = RAIZ / "hud/images/condessa"


def _quadro(sheet: Path, tag: str, i: int) -> Image.Image:
    d = json.loads(sheet.with_suffix(".json").read_text())
    tags = {t["name"]: t for t in d["meta"]["frameTags"]}
    f = d["frames"][tags[tag]["from"] + i]["frame"]
    return Image.open(sheet).convert("RGBA").crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]))


def _colar(base: Image.Image, img: Image.Image, x: float, piso: float) -> None:
    b = img.getbbox()
    cx = (b[0] + b[2]) // 2
    base.alpha_composite(img, (int(round(x - cx)), int(round(piso - b[3]))))


def previa(saida: Path) -> None:
    ceu = Image.open(SAIDA / "ceu.webp").convert("RGBA")
    amb = Image.open(SAIDA / "ambiente.webp").convert("RGBA")
    mold = Image.open(SAIDA / "molduras.webp").convert("RGBA")
    tela = Image.alpha_composite(ceu, amb)
    frente = Image.open(SAIDA / "frente-cima.png").convert("RGBA")
    condessa = _quadro(CONDESSA / "condessa-sheet.png", "idle", 7)
    gata = _quadro(CONDESSA / "gato/gato-sheet.png", "gato-sentado", 0)
    for piso_nome in ("cima", "baixo"):  # cima primeiro: a frente de cima vai por cima só deles
        for nome, (x, piso) in sp.PONTOS.items():
            if piso == piso_nome and not nome.startswith("escada"):
                _colar(tela, condessa, x, sp.PISOS[piso])
        for nome, (x, piso) in sp.GATA_PONTOS.items():
            if piso == piso_nome and nome in ("casa", "varanda"):
                _colar(tela, gata, x, sp.PISOS[piso])
        if piso_nome == "cima":
            tela.alpha_composite(frente, sp.FRENTE_PADRAO_XY)
    tela = Image.alpha_composite(tela, mold)
    d = ImageDraw.Draw(tela)
    for nome, y in sp.PISOS.items():
        x0, x1 = sp.LIMITES[nome]
        d.line([(x0, y), (x1, y)], fill=(0, 255, 255), width=2)
        d.text((x0 + 4, y + 4), f"piso {nome} {y}", fill=(0, 255, 255))
    for nome, (x, piso) in sp.PONTOS.items():
        y = sp.PISOS[piso]
        d.line([(x, y - 8), (x, y + 8)], fill=(255, 255, 0), width=2)
        d.text((x + 4, y + 10), nome, fill=(255, 255, 0))
    (a, b), (c, e) = sp.ESCADA_TRILHOS
    d.rectangle([a, sp.ESCADA_TOPO, e, sp.ESCADA_PE], outline=(255, 0, 255), width=2)
    d.line([(sp.BORDA_ESQ, 150), (sp.BORDA_ESQ, 1020)], fill=(255, 80, 80), width=2)
    for r, cor in ((sp.QUIOSQUE, (0, 255, 120)), (sp.BALAO_AREA, (120, 120, 255))):
        x, y, w, h = r
        d.rectangle([x, y, x + w, y + h], outline=cor, width=2)
    tela.convert("RGB").save(saida)
    print("prévia:", saida)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--previa", type=Path, required=True)
    previa(ap.parse_args().previa)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""M1 do santuário: recorta a frente do andar de cima e gera a prévia dos pontos.

    .venv/bin/python hud/tools/santuario_medir.py [--camadas DIR] [--previa saida.png]

- ``--camadas``: pasta com ``1-ceu.png``, ``2-ambiente.png``, ``3-molduras.png`` (QHD RGBA). Padrão: a pasta
  de origem em ``~/Documentos/condessa-pet/pixel-art/fonte/santuario/camadas``.
- Grava ``hud/images/santuario/frente-cima.png``: o recorte do ambiente com o guarda-corpo e a viga do andar
  de cima (``santuario_pontos.FRENTE_CIMA_*``), desenhado **por cima** de quem está lá em cima.
- ``--previa``: composição com a Condessa (quadro idle 7 da folha oficial, k = 1) e a gata em cada ponto de
  ``santuario_pontos``, a frente de cima por cima de quem está no andar de cima, e as medidas marcadas.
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

ORIGEM = Path.home() / "Documentos/condessa-pet/pixel-art/fonte/santuario/camadas"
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


def frente_cima(ambiente: Image.Image) -> Image.Image:
    x, y = sp.FRENTE_CIMA_XY
    w, h = sp.FRENTE_CIMA_TAM
    return ambiente.crop((x, y, x + w, y + h))


def previa(camadas: Path, saida: Path) -> None:
    ceu = Image.open(camadas / "1-ceu.png").convert("RGBA")
    amb = Image.open(camadas / "2-ambiente.png").convert("RGBA")
    mold = Image.open(camadas / "3-molduras.png").convert("RGBA")
    tela = Image.alpha_composite(ceu, amb)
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
            tela.alpha_composite(frente_cima(amb), sp.FRENTE_CIMA_XY)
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
    for r, cor in ((sp.PLACA, (255, 160, 0)), (sp.QUIOSQUE, (0, 255, 120)), (sp.BALAO_AREA, (120, 120, 255))):
        x, y, w, h = r
        d.rectangle([x, y, x + w, y + h], outline=cor, width=2)
    tela.convert("RGB").save(saida)
    print("prévia:", saida)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--camadas", type=Path, default=ORIGEM)
    ap.add_argument("--previa", type=Path)
    a = ap.parse_args()
    amb = Image.open(a.camadas / "2-ambiente.png").convert("RGBA")
    if amb.size != sp.QHD:
        print("camadas fora de QHD:", amb.size, file=sys.stderr)
        return 1
    SAIDA.mkdir(parents=True, exist_ok=True)
    frente_cima(amb).save(SAIDA / "frente-cima.png", optimize=True)
    print("frente:", SAIDA / "frente-cima.png")
    if a.previa:
        previa(a.camadas, a.previa)
    return 0


if __name__ == "__main__":
    sys.exit(main())

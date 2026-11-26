"""Gera as imagens do palco e dos gatos da tela principal (nova UI pixel, 2026-11-09).

Uso (as artes do Pedro ficam fora do repositório; o script só lê):

    .venv/bin/python hud/tools/palco_camadas.py FUNDO.jpg FRENTE.jpg

- FUNDO (cidade, lua, sakuras) e FRENTE (ponte de pedra, estandarte, computador; fundo escuro sem
  transparência) têm 2752×1536 e, no mockup, cobrem a tela inteira (largura da tela, centradas na
  vertical). Aqui cada uma é recortada ao retângulo do palco (``palco.CROP_SRC``, com folga) e
  reduzida para a escala do monitor 2 (quadro de 2560 de largura), que é onde o HUD mora: lá a
  imagem sai 1:1, sem reamostrar de novo.
- FRENTE: o fundo escuro (#110920) vira transparente: o que está ligado à borda e, dentro das faixas
  ``VAOS_SRC`` (grades da ponte e da varanda, caixilho aberto da torre), os vãos fechados do mesmo
  escuro; fora delas o escuro fechado é sombra, argamassa ou porta e fica. 1 px de transição suave na borda do
  recorte. A redução é feita com alfa pré-multiplicado (sem halo escuro).
- Gatos (logo do topo e rodapé): grades de pixels traçadas da arte do HUD (``…3_13PM.jpg``), em
  ``GATO_LOGO``/``GATO_RODAPE``; saem em PNG 1 px por célula (o HUD amplia sem suavizar).

Saída: ``hud/images/palco/{fundo,frente}.webp`` e ``hud/images/gato-{logo,rodape}.png``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud"))

from wired.palco import CROP_SRC, SRC_SIZE, STORE_SCALE  # noqa: E402

OUT = ROOT / "hud" / "images"
FUNDO_FRENTE = (0x11, 0x09, 0x20)  # fundo escuro da camada da frente (mediana medida)
LIMIAR_FUNDO = 9.5  # distância RGB: até aqui é fundo (ruído do JPEG ≈ ±6)
LIMIAR_OPACO = 20.0  # a partir daqui, opaco (na borda do recorte, entre os dois: transição)
AREA_VAO = 40  # px da arte: vão fechado menor que isso fica opaco
# faixas (pixels da arte) onde os vãos fechados do mesmo escuro são abertos para o céu: entre as
# grades do parapeito da ponte, entre as grades da varanda e o caixilho aberto do alto da torre.
# Fora delas o escuro fechado é sombra, argamassa ou porta e fica opaco.
VAOS_SRC = ((880, 770, 970, 155), (2260, 465, 450, 115), (2170, 245, 370, 215))

# grades dos gatos: o = contorno rosa, k = preenchimento escuro, l = orelha, m = sobrancelha,
# e = olho, p = pálpebra de baixo, w = focinho/rosto claro, . = transparente (metade esquerda;
# a direita é o espelho)
GATO_LOGO = [
    "...oo......",
    "..okoo.....",
    "..okkoo....",
    "..oklkko...",
    "..okllkkooo",
    "..okllkkkkk",
    "..oklllkkkk",
    "..okkllmmkk",
    "..okkkmkkmk",
    ".ookkkkkkkm",
    ".okkkkkkkkk",
    "ookkkkkkkkk",
    "okkkeeeekkk",
    "okkkekkekkk",
    "okkkekkekkk",
    "okkkppppkkk",
    "ookkkkkkkkw",
    ".okkkkkkkwk",
    ".ookkkkkkkk",
    "..ooookkkkk",
    ".....oooooo",
]
GATO_RODAPE = [
    ".oo....",
    "okko...",
    "okwwooo",
    "owwwwkk",
    "owwwwwk",
    "owkkkww",
    "owkkkkw",
    "okeeekk",
    "okekekk",
    "okeeekw",
    "owkkkwk",
    ".owwwww",
    "..ooooo",
]
GATO_PAL = {"o": (240, 85, 156), "k": (23, 10, 36), "l": (243, 162, 216), "m": (240, 85, 156),
            "e": (236, 200, 247), "p": (226, 150, 214), "w": (248, 230, 251)}


def gato(metade: list[str]) -> Image.Image:
    linhas = [h + h[::-1] for h in metade]
    im = Image.new("RGBA", (len(linhas[0]), len(linhas)), (0, 0, 0, 0))
    for y, ln in enumerate(linhas):
        for x, ch in enumerate(ln):
            if ch in GATO_PAL:
                im.putpixel((x, y), (*GATO_PAL[ch], 255))
    return im


def recorte(im: Image.Image) -> Image.Image:
    x, y, w, h = CROP_SRC
    return im.crop((x, y, x + w, y + h))


def reduz(im: Image.Image) -> Image.Image:
    w, h = round(im.width * STORE_SCALE), round(im.height * STORE_SCALE)
    if im.mode == "RGBA":  # alfa pré-multiplicado: a borda não puxa o preto do fundo
        return im.convert("RGBa").resize((w, h), Image.LANCZOS).convert("RGBA")
    return im.resize((w, h), Image.LANCZOS)


def chroma(im: Image.Image) -> Image.Image:
    """Fundo escuro ligado à borda e vãos das grades → transparente (com 1 px de transição)."""
    from scipy import ndimage

    a = np.asarray(im.convert("RGB")).astype(np.float32)
    d = np.sqrt(((a - np.array(FUNDO_FRENTE, np.float32)) ** 2).sum(-1))
    fundo = d <= LIMIAR_FUNDO
    rot, n = ndimage.label(fundo)
    borda = np.unique(np.concatenate([rot[0], rot[-1], rot[:, 0], rot[:, -1]]))
    area = ndimage.sum_labels(np.ones_like(rot), rot, index=np.arange(n + 1))
    # o vazio é o fundo ligado à borda e os vãos fechados do mesmo escuro dentro de VAOS_SRC
    caixas = ndimage.find_objects(rot)
    manter = np.isin(np.arange(n + 1), borda)
    for i, sl in enumerate(caixas, start=1):
        if sl is None or area[i] < AREA_VAO:
            continue
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        manter[i] |= any(vx <= x0 and x1 <= vx + vw and vy <= y0 and y1 <= vy + vh
                         for vx, vy, vw, vh in VAOS_SRC)
    manter[0] = False
    vazio = manter[rot]
    alfa = np.ones(d.shape, np.float32)
    alfa[vazio] = 0.0
    # transição: vizinhos do vazio entre os dois limiares ganham alfa proporcional
    perto = ndimage.binary_dilation(vazio, iterations=1) & ~vazio
    t = np.clip((d - LIMIAR_FUNDO) / (LIMIAR_OPACO - LIMIAR_FUNDO), 0.0, 1.0)
    alfa[perto] = np.minimum(alfa[perto], t[perto])
    rgba = np.dstack([a, alfa * 255]).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    fundo, frente = (Image.open(p) for p in argv[1:3])
    for im in (fundo, frente):
        if im.size != SRC_SIZE:
            raise SystemExit(f"esperado {SRC_SIZE}, veio {im.size}")
    (OUT / "palco").mkdir(parents=True, exist_ok=True)
    reduz(recorte(fundo.convert("RGB"))).save(OUT / "palco" / "fundo.webp", quality=90, method=6)
    reduz(recorte(chroma(frente))).save(OUT / "palco" / "frente.webp", quality=92, alpha_quality=100,
                                        method=6)
    gato(GATO_LOGO).save(OUT / "gato-logo.png")
    gato(GATO_RODAPE).save(OUT / "gato-rodape.png")
    for p in sorted((OUT / "palco").iterdir()) + [OUT / "gato-logo.png", OUT / "gato-rodape.png"]:
        print(p.relative_to(ROOT), Image.open(p).size, f"{p.stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

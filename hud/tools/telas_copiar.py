"""Copia a arte das telas do HUD em pixel art (Modo Discreto e Cartão Noturno) para ``hud/images/telas/``.

Uso (as artes ficam fora do repositório; o script só lê):

    .venv/bin/python hud/tools/telas_copiar.py [PASTA_PIXEL_ART]

``PASTA_PIXEL_ART`` = a pasta ``pixel-art`` do projeto da Condessa (padrão:
``~/Documentos/condessa-pet/pixel-art``). Lê:

- ``telas/ocioso/*.png`` + ``ocioso.json`` e ``telas/cartao/*.png`` + ``cartao.json``: as camadas em
  1 px por célula (as versões ampliadas ``-9x``/``-4x5`` não são copiadas: o HUD amplia por vizinho
  mais próximo no tamanho do dispositivo, ``tela_base.ampliar``; aqui se confere que a ampliação dá
  exatamente os mesmos pixels que as ``-9x``/``-4x5`` de lá);
- ``aseprite/fogueira/fogueira-sheet.{png,json}`` (a Condessa: ``sentada``, ``cochilar``,
  ``dormindo-sentada``, ``dormindo-deitada``) e ``aseprite/gato/gato{.json,-sheet.png}`` (a gata
  Ayanami: ``gato-sentado``, ``gato-deitado``, ``gato-dormindo``): só os quadros dessas tags,
  recortados (sem reamostrar) à caixa comum de cada folha e postos numa folha pequena, com o ponto de
  apoio relativo ao recorte.

Saída: ``hud/images/telas/{ocioso,cartao}/`` (camadas 1x, com o RGB invisível sob alfa 0
zerado, e o JSON da cena) e
``hud/images/telas/atores/{condessa,gata}.{png,json}``.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "hud" / "images" / "telas"

TAGS_CONDESSA = ("sentada", "cochilar", "dormindo-sentada", "dormindo-deitada")
TAGS_GATA = ("gato-sentado", "gato-deitado", "gato-dormindo")
POR_LINHA = 8  # quadros por linha da folha de saída


def ampliar(img: np.ndarray, sx: int, sy: int, corte_x: int, w: int, h: int) -> np.ndarray:
    big = np.repeat(np.repeat(img, sy, axis=0), sx, axis=1)
    return big[:h, corte_x:corte_x + w]


def copiar_cena(src: Path, nome: str, sx: int, sy: int, sufixo: str) -> list[str]:
    meta = json.loads((src / f"{nome}.json").read_text())
    dst = OUT / nome
    dst.mkdir(parents=True, exist_ok=True)
    corte = int(meta.get("corte_tela_esquerda_px", 0))
    if nome == "ocioso":
        w, h = meta["tela"]
    else:
        w, h = meta["canvas_tela_px"]
    camadas = [c for c in meta["camadas"]]
    feitos = []
    for c in camadas:
        um = src / f"{c}.png"
        grande = src / f"{c}-{sufixo}.png"
        a = np.asarray(Image.open(um).convert("RGBA"))
        b = np.asarray(Image.open(grande).convert("RGBA"))
        amp = ampliar(a, sx, sy, corte, w, h)
        if amp.shape != b.shape or not np.array_equal(amp, b):
            raise SystemExit(f"{nome}/{c}: a ampliação do 1x não bate com {grande.name}")
        limpo = a.copy()
        limpo[limpo[..., 3] == 0] = 0  # o RGB escondido sob alfa 0 não aparece: zerado, o PNG encolhe
        Image.fromarray(limpo, "RGBA").save(dst / f"{c}.png", optimize=True)
        feitos.append(f"{nome}/{c}.png")
    shutil.copyfile(src / f"{nome}.json", dst / f"{nome}.json")
    feitos.append(f"{nome}/{nome}.json")
    return feitos


def _folha(quadros: list[tuple[str, Image.Image, int]], apoio: tuple[int, int], saida: Path,
           origem: str) -> None:
    """``quadros`` = [(tag, imagem do canvas inteiro, ms)]; recorta todos à caixa comum."""
    caixa = None
    for _, im, _ in quadros:
        bb = im.getbbox()
        if bb is None:
            continue
        caixa = bb if caixa is None else (min(caixa[0], bb[0]), min(caixa[1], bb[1]),
                                          max(caixa[2], bb[2]), max(caixa[3], bb[3]))
    x0, y0, x1, y1 = caixa
    cw, ch = x1 - x0, y1 - y0
    n = len(quadros)
    cols = min(POR_LINHA, n)
    linhas = (n + cols - 1) // cols
    folha = Image.new("RGBA", (cols * cw, linhas * ch), (0, 0, 0, 0))
    tags: dict[str, list[dict]] = {}
    for i, (tag, im, ms) in enumerate(quadros):
        x, y = (i % cols) * cw, (i // cols) * ch
        folha.paste(im.crop(caixa), (x, y))
        tags.setdefault(tag, []).append({"x": x, "y": y, "ms": int(ms)})
    folha.save(saida.with_suffix(".png"), optimize=True)
    info = {"origem": origem, "quadro": [cw, ch], "apoio": [apoio[0] - x0, apoio[1] - y0], "tags": tags}
    saida.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n")


def copiar_atores(base: Path) -> list[str]:
    dst = OUT / "atores"
    dst.mkdir(parents=True, exist_ok=True)
    # a Condessa (folha da fogueira, json-array do Aseprite)
    fog = base / "aseprite" / "fogueira"
    meta = json.loads((fog / "fogueira-sheet.json").read_text())
    sheet = Image.open(fog / "fogueira-sheet.png").convert("RGBA")
    tags = {t["name"]: t for t in meta["meta"]["frameTags"]}
    apoios = meta["condessa"]["apoio_por_quadro"]
    quadros, apoio = [], None
    for nome in TAGS_CONDESSA:
        t = tags[nome]
        for i in range(t["from"], t["to"] + 1):
            a = (apoios[i]["x"], apoios[i]["y"])
            if apoio is None:
                apoio = a
            if a != apoio:  # o player cola um ponto só; todos os quadros usados têm o mesmo
                raise SystemExit(f"condessa: apoio do quadro {i} difere ({a} != {apoio})")
            f = meta["frames"][i]["frame"]
            quadros.append((nome, sheet.crop((f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"])),
                            meta["frames"][i]["duration"]))
    _folha(quadros, apoio, dst / "condessa", "aseprite/fogueira/fogueira-sheet")
    # a gata Ayanami (gato.json próprio)
    gato = base / "aseprite" / "gato"
    gm = json.loads((gato / "gato.json").read_text())
    gs = Image.open(gato / gm.get("imagem", "gato-sheet.png")).convert("RGBA")
    quadros, apoio = [], None
    for nome in TAGS_GATA:
        t = gm["tags"][nome]
        for i in range(t["de"], t["ate"] + 1):
            q = gm["quadros"][i]
            a = tuple(q["apoio"])
            if apoio is None:
                apoio = a
            if a != apoio or q.get("desloca", 0):
                raise SystemExit(f"gata: quadro {i} com apoio/deslocamento diferente")
            quadros.append((nome, gs.crop((q["x"], q["y"], q["x"] + q["w"], q["y"] + q["h"])), q["ms"]))
    _folha(quadros, apoio, dst / "gata", "aseprite/gato/gato-sheet")
    return ["atores/condessa.png", "atores/condessa.json", "atores/gata.png", "atores/gata.json"]


def main() -> None:
    padrao = Path.home() / "Documentos/condessa-pet/pixel-art"
    base = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else padrao
    telas = base / "telas"
    feitos = copiar_cena(telas / "ocioso", "ocioso", 9, 9, "9x")
    feitos += copiar_cena(telas / "cartao", "cartao", 4, 5, "4x5")
    feitos += copiar_atores(base)
    for f in feitos:
        h = hashlib.sha256((OUT / f).read_bytes()).hexdigest()
        print(f"{h}  {f}")


if __name__ == "__main__":
    main()

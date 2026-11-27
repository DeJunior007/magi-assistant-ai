"""Gera a MAGI Pixel (``hud/fonts/MAGIPixel.ttf``), a fonte de pontos de todo o HUD (SDD santuario, F0/D7).

Roda com o python do venv da fonte (fora do repo; o ``.venv`` do repo não tem fonttools):

    ~/Documentos/condessa-pet/pixel-art/venv-fonte/bin/python hud/tools/fonte_magi_pixel.py \\
        [--dotgothic CAMINHO.ttf] [--saida hud/fonts/MAGIPixel.ttf]

Desenho:

- **Grade**: 1 px = 100 unidades, UPM 1300. Em 13 px (e 26, 39, 52, 65, 78...) cada ponto cai
  inteiro num pixel da tela: nada borra.
- **Latinas**: maiúsculas e algarismos em 5×9 (I e pontuação mais estreitos), linha de base embaixo da
  linha 8. **Minúsculas próprias**: altura-x 6 (linhas 3–8), ascendentes até a linha 0 e descendentes
  em 2 linhas abaixo da base. Acentos compostos: nas maiúsculas acima do versal (linhas -3/-2), nas
  minúsculas nas linhas 0/1; cedilha nas 2 linhas de baixo.
- **Japonês** (kana, kanji, 、。「」ー): derivado da DotGothic16 (SIL OFL 1.1, sem nome reservado;
  ``hud/fonts/OFL-dotgothic16.txt``). Ela é uma fonte de pontos desenhada em contorno numa grade de
  16 pontos por em (62,5 unidades de 1000; nítida em 16 px). Cada ponto é lido no centro da célula
  e vira um quadrado de 100 unidades. Para casar com as maiúsculas, o kanji cheio passa de 15 para
  13 pontos (13/9 ≈ 1,44× o versal): saem 2 linhas e 2 colunas **repetidas** (iguais à vizinha,
  isto é, só encurtam um traço reto; nenhum traço some). O kanji fica entre a linha -1 (um ponto
  abaixo da base, como na DotGothic16) e a 11; avanço de 14 pontos.
- A lista de caracteres vem de ``glifos_hud.py`` (o gerador falha se faltar algum).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import glifos_hud  # noqa: E402

PX = 100
UPM = 1300
CAP = 9
ASCENT, DESCENT = 1250, 250
DOTGOTHIC = Path.home() / "Documentos/condessa-pet/pixel-art/fonte/dotgothic16/DotGothic16-Regular.ttf"
SAIDA = Path(__file__).resolve().parents[1] / "fonts" / "MAGIPixel.ttf"
VERSAO = "1.0"

# maiúsculas, algarismos e símbolos: linhas de cima (0) para baixo; linhas >= 9 ficam abaixo da base
G = {
    "A": ".###.|#...#|#...#|#...#|#####|#...#|#...#|#...#|#...#",
    "B": "####.|#...#|#...#|#...#|####.|#...#|#...#|#...#|####.",
    "C": ".###.|#...#|#....|#....|#....|#....|#....|#...#|.###.",
    "D": "####.|#...#|#...#|#...#|#...#|#...#|#...#|#...#|####.",
    "E": "#####|#....|#....|#....|####.|#....|#....|#....|#####",
    "F": "#####|#....|#....|#....|####.|#....|#....|#....|#....",
    "G": ".###.|#...#|#....|#....|#.###|#...#|#...#|#...#|.###.",
    "H": "#...#|#...#|#...#|#...#|#####|#...#|#...#|#...#|#...#",
    "I": "###|.#.|.#.|.#.|.#.|.#.|.#.|.#.|###",
    "J": "..###|...#.|...#.|...#.|...#.|...#.|#..#.|#..#.|.##..",
    "K": "#...#|#..#.|#.#..|##...|##...|#.#..|#..#.|#...#|#...#",
    "L": "#....|#....|#....|#....|#....|#....|#....|#....|#####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#|#...#|#...#",
    "N": "#...#|##..#|##..#|#.#.#|#.#.#|#..##|#..##|#...#|#...#",
    "O": ".###.|#...#|#...#|#...#|#...#|#...#|#...#|#...#|.###.",
    "P": "####.|#...#|#...#|#...#|####.|#....|#....|#....|#....",
    "Q": ".###.|#...#|#...#|#...#|#...#|#...#|#.#.#|#..#.|.##.#",
    "R": "####.|#...#|#...#|#...#|####.|#.#..|#..#.|#...#|#...#",
    "S": ".###.|#...#|#....|#....|.###.|....#|....#|#...#|.###.",
    "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|#...#|#...#|.###.",
    "V": "#...#|#...#|#...#|#...#|#...#|#...#|.#.#.|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#...#|#.#.#|#.#.#|#.#.#|##.##|#...#",
    "X": "#...#|#...#|.#.#.|.#.#.|..#..|.#.#.|.#.#.|#...#|#...#",
    "Y": "#...#|#...#|#...#|.#.#.|..#..|..#..|..#..|..#..|..#..",
    "Z": "#####|....#|...#.|...#.|..#..|.#...|.#...|#....|#####",
    "0": ".###.|#...#|#..##|#.#.#|#.#.#|#.#.#|##..#|#...#|.###.",
    "1": "..#..|.##..|#.#..|..#..|..#..|..#..|..#..|..#..|#####",
    "2": ".###.|#...#|....#|....#|...#.|..#..|.#...|#....|#####",
    "3": ".###.|#...#|....#|....#|..##.|....#|....#|#...#|.###.",
    "4": "...#.|..##.|.#.#.|#..#.|#..#.|#####|...#.|...#.|...#.",
    "5": "#####|#....|#....|####.|....#|....#|....#|#...#|.###.",
    "6": ".###.|#....|#....|####.|#...#|#...#|#...#|#...#|.###.",
    "7": "#####|....#|....#|...#.|...#.|..#..|..#..|..#..|..#..",
    "8": ".###.|#...#|#...#|#...#|.###.|#...#|#...#|#...#|.###.",
    "9": ".###.|#...#|#...#|#...#|.####|....#|....#|....#|.###.",
    ":": "..|..|.#|..|..|..|.#|..|..",  # com folga: o relógio respira
    ".": ".|.|.|.|.|.|.|.|#",
    ",": ".|.|.|.|.|.|.|.|#|#",
    ";": ".|.|#|.|.|.|.|.|#|#",
    "·": ".|.|.|.|#|.|.|.|.",
    "-": "....|....|....|....|####|....|....|....|....",
    "–": ".....|.....|.....|.....|#####|.....|.....|.....|.....",
    "−": ".....|.....|.....|.....|#####|.....|.....|.....|.....",
    "—": ".......|.......|.......|.......|#######|.......|.......|.......|.......",
    "+": ".....|.....|..#..|..#..|#####|..#..|..#..|.....|.....",
    "=": ".....|.....|.....|#####|.....|#####|.....|.....|.....",
    "/": "....#|....#|...#.|...#.|..#..|.#...|.#...|#....|#....",
    "\\": "#....|#....|.#...|.#...|..#..|...#.|...#.|....#|....#",
    "%": "##..#|##..#|...#.|...#.|..#..|.#...|.#...|#..##|#..##",
    "!": "#|#|#|#|#|#|#|.|#",
    "?": ".###.|#...#|....#|...#.|..#..|..#..|..#..|.....|..#..",
    "(": ".#|#.|#.|#.|#.|#.|#.|#.|.#",
    ")": "#.|.#|.#|.#|.#|.#|.#|.#|#.",
    "[": "##|#.|#.|#.|#.|#.|#.|#.|##",
    "]": "##|.#|.#|.#|.#|.#|.#|.#|##",
    "{": ".##|.#.|.#.|.#.|#..|.#.|.#.|.#.|.##",
    "}": "##.|.#.|.#.|.#.|..#|.#.|.#.|.#.|##.",
    "<": "...#|..#.|.#..|#...|#...|.#..|..#.|...#|....",
    ">": "#...|.#..|..#.|...#|...#|..#.|.#..|#...|....",
    "|": "#|#|#|#|#|#|#|#|#",
    "_": ".....|.....|.....|.....|.....|.....|.....|.....|#####",
    "#": ".....|.#.#.|.#.#.|#####|.#.#.|#####|.#.#.|.#.#.|.....",
    "*": ".....|.....|#.#.#|.###.|#####|.###.|#.#.#|.....|.....",
    "&": ".##..|#..#.|#..#.|.##..|.##.#|#..#.|#..#.|#..##|.##.#",
    "@": ".###.|#...#|#.###|#.#.#|#.#.#|#.##.|#....|#...#|.###.",
    "$": "..#..|.####|#.#..|#.#..|.###.|..#.#|..#.#|####.|..#..",
    "^": "..#..|.#.#.|#...#",
    "`": "#.|.#",
    "~": ".....|.....|.....|.##.#|#.##.",
    "'": "#|#",
    "\"": "#.#|#.#",
    "‘": ".#|#.|##",
    "’": "##|.#|#.",
    "“": ".#..#|#..#.|##.##",
    "”": "##.##|.#..#|#..#.",
    "«": ".....|.....|..#.#|.#.#.|#.#..|.#.#.|..#.#",
    "»": ".....|.....|#.#..|.#.#.|..#.#|.#.#.|#.#..",
    "°": ".#.|#.#|.#.",
    "ª": ".###.|....#|.####|#...#|.####|.....|#####",
    "º": ".###.|#...#|#...#|.###.|.....|#####",
    "×": ".....|.....|#...#|.#.#.|..#..|.#.#.|#...#",
    "…": ".....|.....|.....|.....|.....|.....|.....|.....|#.#.#",
    "←": ".....|.....|..#..|.#...|#####|.#...|..#..",
    "→": ".....|.....|..#..|...#.|#####|...#.|..#..",
    "↓": "..#..|..#..|..#..|..#..|..#..|#.#.#|.###.|..#..",
    "↑": ".....|..#..|.###.|#.#.#|..#..|..#..|..#..|..#..|..#..",
    "≥": ".....|##...|..##.|....#|..##.|##...|.....|#####",
    "≤": ".....|...##|.##..|#....|.##..|...##|.....|#####",
    "◆": ".....|.....|..#..|.###.|#####|.###.|..#..",
    "●": ".....|.....|.###.|#####|#####|#####|.###.",
    "○": ".....|.....|.###.|#...#|#...#|#...#|.###.",
    "■": ".....|.....|#####|#####|#####|#####|#####",
    "♪": "..#..|..##.|..#.#|..#.#|..#..|.##..|###..|###..|.#...",
    "♫": "..###|..#.#|..#.#|..#.#|..#.#|.##.#|###.#|##.##|...##",
    "⚡": "...##|..##.|.##..|#####|..##.|.##..|##...|#....",
    "⚠": "...#...|...#...|..#.#..|..#.#..|.#.#.#.|.#.#.#.|#..#..#|#.....#|#######",
    "✕": ".....|#...#|.#.#.|.#.#.|..#..|.#.#.|.#.#.|#...#",
    "✗": ".....|....#|#..#.|.##..|..#..|.##..|#..#.|#...#",
}

# minúsculas próprias: altura-x nas linhas 3–8, descendentes nas 9–10
L = {
    "a": ".....|.....|.....|.###.|....#|.####|#...#|#...#|.####",
    "b": "#....|#....|#....|####.|#...#|#...#|#...#|#...#|####.",
    "c": ".....|.....|.....|.###.|#...#|#....|#....|#...#|.###.",
    "d": "....#|....#|....#|.####|#...#|#...#|#...#|#...#|.####",
    "e": ".....|.....|.....|.###.|#...#|#####|#....|#...#|.###.",
    "f": "..##|.#..|.#..|####|.#..|.#..|.#..|.#..|.#..",
    "g": ".....|.....|.....|.####|#...#|#...#|#...#|#...#|.####|....#|.###.",
    "h": "#....|#....|#....|#.##.|##..#|#...#|#...#|#...#|#...#",
    "i": "...|.#.|...|##.|.#.|.#.|.#.|.#.|###",
    "j": "....|...#|....|..##|...#|...#|...#|...#|...#|#..#|.##.",
    "k": "#....|#....|#....|#...#|#..#.|###..|#..#.|#...#|#...#",
    "l": "##.|.#.|.#.|.#.|.#.|.#.|.#.|.#.|..#",
    "m": ".....|.....|.....|##.#.|#.#.#|#.#.#|#.#.#|#.#.#|#.#.#",
    "n": ".....|.....|.....|#.##.|##..#|#...#|#...#|#...#|#...#",
    "o": ".....|.....|.....|.###.|#...#|#...#|#...#|#...#|.###.",
    "p": ".....|.....|.....|####.|#...#|#...#|#...#|#...#|####.|#....|#....",
    "q": ".....|.....|.....|.####|#...#|#...#|#...#|#...#|.####|....#|....#",
    "r": ".....|.....|.....|#.##.|##..#|#....|#....|#....|#....",
    "s": ".....|.....|.....|.####|#....|.###.|....#|....#|####.",
    "t": "....|.#..|.#..|####|.#..|.#..|.#..|.#..|..##",
    "u": ".....|.....|.....|#...#|#...#|#...#|#...#|#...#|.####",
    "v": ".....|.....|.....|#...#|#...#|#...#|.#.#.|.#.#.|..#..",
    "w": ".....|.....|.....|#...#|#...#|#.#.#|#.#.#|#.#.#|.#.#.",
    "x": ".....|.....|.....|#...#|.#.#.|..#..|..#..|.#.#.|#...#",
    "y": ".....|.....|.....|#...#|#...#|#...#|#...#|#...#|.####|....#|.###.",
    "z": ".....|.....|.....|#####|...#.|..#..|.#...|#....|#####",
    "µ": ".....|.....|.....|#...#|#...#|#...#|#...#|#...#|#####|#....|#....",
}
SEM_PINGO = {"i": "...|...|...|##.|.#.|.#.|.#.|.#.|###"}  # o i acentuado perde o pingo

# marcas de 5 colunas (centradas na largura da letra)
MARCAS = {
    "acute": ["...#.", "..#.."],
    "grave": [".#...", "..#.."],
    "circ": ["..#..", ".#.#."],
    "tilde": [".##.#", "#.##."],
    "uml": [".....", ".#.#."],
}
COMPOSTOS = {
    "Á": ("A", "acute"), "À": ("A", "grave"), "Â": ("A", "circ"), "Ã": ("A", "tilde"),
    "É": ("E", "acute"), "Ê": ("E", "circ"), "Í": ("I", "acute"),
    "Ó": ("O", "acute"), "Ô": ("O", "circ"), "Õ": ("O", "tilde"), "Ú": ("U", "acute"), "Ü": ("U", "uml"),
}


def linhas(spec: str) -> list[str]:
    return spec.split("|")


def contorno(pen, rows: list[str], top_row: int, x0: int = 0) -> None:
    """Um retângulo por corrida de '#'; ``top_row``: linha da grade da primeira (0 = topo do versal)."""
    for i, row in enumerate(rows):
        y_top = (CAP - (top_row + i)) * PX
        x = 0
        while x < len(row):
            if row[x] == "#":
                a = x
                while x < len(row) and row[x] == "#":
                    x += 1
                pen.moveTo(((x0 + a) * PX, y_top - PX))
                pen.lineTo(((x0 + a) * PX, y_top))
                pen.lineTo(((x0 + x) * PX, y_top))
                pen.lineTo(((x0 + x) * PX, y_top - PX))
                pen.closePath()
            else:
                x += 1


def _marca(nome: str, w: int) -> list[str]:
    m = MARCAS[nome]
    if w >= 5:
        return [r.center(w, ".") for r in m]
    corte = (5 - w) // 2
    return [r[corte:corte + w] for r in m]


def desenhar(rows: list[str], marca: str | None = None, marca_linha: int = -3, cedilha: bool = False):
    w = max(len(r) for r in rows)
    rows = [r.ljust(w, ".") for r in rows]
    pen = TTGlyphPen(None)
    contorno(pen, rows, 0)
    if marca:
        contorno(pen, _marca(marca, w), marca_linha)
    if cedilha:
        contorno(pen, ["..#..", ".##.."], CAP)
    return pen.glyph(), w


# --------------------------------------------------------------------------- japonês (DotGothic16)

# A DotGothic16 desenha cada ponto como um quadrado de ~72 unidades a cada 62 (um sobrepõe ~10 o
# vizinho). As linhas seguem uma grade única (o ponto de baixo do kanji vai de -89 a -17), mas as
# colunas são centradas glifo a glifo (um glifo de largura par fica meio ponto deslocado). Por isso a
# fase vem do próprio glifo: o canto de baixo à esquerda do contorno é o canto de um ponto.
DG_PASSO = 62.0
DG_BASE = -89  # base do ponto da linha -1 (um abaixo da linha de base)
JP_TIRA = 2  # linhas e colunas repetidas que saem do kanji cheio (15 -> 13 pontos)
JP_CHEIO = 15
JP_AVANCO = 14  # 13 pontos de kanji + 1 de folga


def _poligonos(glyphset, nome: str) -> list[list[tuple[float, float]]]:
    rp = RecordingPen()
    glyphset[nome].draw(rp)
    polys, cur = [], []
    for op, pts in rp.value:
        if op == "moveTo":
            cur = [pts[0]]
        elif op == "lineTo":
            cur.append(pts[0])
        elif op in ("closePath", "endPath"):
            polys.append(cur)
            cur = []
        else:  # a DotGothic16 só tem retas; uma curva seria sinal de outra fonte
            raise ValueError(f"{nome}: contorno com curva ({op})")
    return polys


def _dentro(polys, x: float, y: float) -> bool:
    """Regra do número de voltas (não-zero), como o rasterizador."""
    voltas = 0
    for p in polys:
        for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1], strict=True):
            if y1 <= y < y2 and (x2 - x1) * (y - y1) - (x - x1) * (y2 - y1) > 0:
                voltas += 1
            elif y2 <= y < y1 and (x2 - x1) * (y - y1) - (x - x1) * (y2 - y1) < 0:
                voltas -= 1
    return voltas != 0


def rasterizar(glyphset, nome: str):
    """Bitmap do glifo na grade de pontos da DotGothic16.

    Devolve ``(matriz, linha_de_baixo, centro_x)``: a matriz vai de cima para baixo; ``linha_de_baixo``
    conta da linha de base (-1 = um ponto abaixo dela); ``centro_x`` é o centro do contorno em
    unidades (o em tem 1000). Lê o centro de cada ponto e confere quatro pontos a 16 unidades dele:
    se discordarem, a grade está errada e o gerador para.
    """
    polys = _poligonos(glyphset, nome)
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    if not xs:
        return [], 0, 500.0
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    ncol = max(1, round((x1 - x0 - 10) / DG_PASSO))
    nlin = max(1, round((y1 - y0 - 10) / DG_PASSO))
    m = []
    for j in range(nlin - 1, -1, -1):
        linha = []
        for i in range(ncol):
            cx, cy = x0 + 31 + DG_PASSO * i, y0 + 31 + DG_PASSO * j
            v = _dentro(polys, cx, cy)
            for dx, dy in ((-16, -16), (16, 16), (-16, 16), (16, -16)):
                if _dentro(polys, cx + dx, cy + dy) != v:
                    raise ValueError(f"{nome}: ponto ({i}, {j}) ambíguo; a grade da DotGothic16 mudou?")
            linha.append(v)
        m.append(linha)
    baixo = round((y0 - DG_BASE) / DG_PASSO) - 1
    return m, baixo, (x0 + x1) / 2


def _tirar_repetidas(m: list[list[bool]], n: int) -> list[list[bool]]:
    """Tira até ``n`` linhas iguais à vizinha (a mais perto do meio primeiro): só encurta traços."""
    m = [list(r) for r in m]
    for _ in range(n):
        meio = (len(m) - 1) / 2
        cands = [k for k in range(1, len(m)) if m[k] == m[k - 1]]
        if not cands:
            break
        k = min(cands, key=lambda k: (abs(k - meio), k))
        del m[k]
    return m


def _transpor(m: list[list[bool]]) -> list[list[bool]]:
    return [list(c) for c in zip(*m, strict=True)]


def glifo_japones(glyphset, nome: str):
    """Bitmap da DotGothic16 reduzido (``JP_TIRA``) e posto na nossa grade: (glifo, avanço em pontos)."""
    m, baixo, cx_u = rasterizar(glyphset, nome)
    if not m or not any(any(r) for r in m):
        return TTGlyphPen(None).glyph(), JP_AVANCO
    alto, largo = len(m), len(m[0])
    escala = (JP_CHEIO - JP_TIRA) / JP_CHEIO
    m = _tirar_repetidas(m, round(JP_TIRA * alto / JP_CHEIO) if alto >= 8 else 0)
    m = _transpor(_tirar_repetidas(_transpor(m), round(JP_TIRA * largo / JP_CHEIO) if largo >= 8 else 0))
    novo_alto, novo_largo = len(m), len(m[0])
    # vertical: o centro escala a partir da linha -1 (o pé do kanji fica nela, como na DotGothic16)
    cy = -1 + ((baixo + (alto - 1) / 2) + 1) * escala
    novo_baixo = round(cy - (novo_alto - 1) / 2)
    # horizontal: o centro do em (500) vira o centro das 13 colunas
    cx = (JP_CHEIO - JP_TIRA - 1) / 2 + (cx_u - 500) / DG_PASSO * escala
    esq = min(max(0, round(cx - (novo_largo - 1) / 2)), JP_AVANCO - novo_largo)
    rows = ["".join("#" if v else "." for v in r) for r in m]
    pen = TTGlyphPen(None)
    topo = novo_baixo + novo_alto - 1  # linha do ponto de cima, contada da base para cima
    contorno(pen, rows, CAP - 1 - topo, x0=esq)
    return pen.glyph(), JP_AVANCO


# --------------------------------------------------------------------------- fonte


def construir(dotgothic: Path, saida: Path) -> dict[str, int]:
    nomes, cmap, glyphs, metrics = [".notdef", "space"], {32: "space", 0xA0: "space"}, {}, {}
    nd = TTGlyphPen(None)
    contorno(nd, ["#####", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", "#####"], 0)
    glyphs[".notdef"], metrics[".notdef"] = nd.glyph(), (6 * PX, 0)
    glyphs["space"], metrics["space"] = TTGlyphPen(None).glyph(), (4 * PX, 0)
    cont = {"latinos": 0, "japoneses": 0}

    def add(ch: str, glyph, avanco: int, tipo: str = "latinos") -> None:
        nome = f"uni{ord(ch):04X}"
        nomes.append(nome)
        glyphs[nome] = glyph
        metrics[nome] = (avanco * PX, 0)
        cmap[ord(ch)] = nome
        cont[tipo] += 1

    for ch, spec in {**G, **L}.items():
        g, w = desenhar(linhas(spec))
        add(ch, g, w + 1)
    for ch, (base, marca) in COMPOSTOS.items():
        g, w = desenhar(linhas(G[base]), marca)
        add(ch, g, w + 1)
        low = ch.lower()
        lb = base.lower()
        g, w = desenhar(linhas(SEM_PINGO.get(lb, L[lb])), marca, marca_linha=0)
        add(low, g, w + 1)
    g, w = desenhar(linhas(G["C"]), cedilha=True)
    add("Ç", g, w + 1)
    g, w = desenhar(linhas(L["c"]), cedilha=True)
    add("ç", g, w + 1)

    precisa = glifos_hud.caracteres()
    jp = sorted(glifos_hud.japoneses(precisa))
    dg = TTFont(str(dotgothic))
    dg_cmap, dg_gs = dg.getBestCmap(), dg.getGlyphSet()
    sem_base = [ch for ch in jp if ord(ch) not in dg_cmap]
    if sem_base:
        raise SystemExit(f"a DotGothic16 não tem: {''.join(sem_base)}")
    for ch in jp:
        g, av = glifo_japones(dg_gs, dg_cmap[ord(ch)])
        add(ch, g, av, "japoneses")

    falta = sorted(ch for ch in precisa if ord(ch) not in cmap)
    if falta:
        raise SystemExit(f"sem glifo na MAGI Pixel: {''.join(falta)}")

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(nomes)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=-DESCENT)
    origem = ("Glifos japoneses derivados da DotGothic16 (Copyright 2020 The DotGothic16 Project Authors, "
              "https://github.com/fontworks-fonts/DotGothic16), SIL Open Font License 1.1.")
    fb.setupNameTable({
        "familyName": "MAGI Pixel",
        "styleName": "Regular",
        "uniqueFontIdentifier": f"MAGI Pixel {VERSAO}",
        "fullName": "MAGI Pixel",
        "psName": "MAGIPixel-Regular",
        "version": f"Version {VERSAO}",
        "copyright": "MAGI Pixel: fonte de pontos do HUD da MAGI. " + origem,
        "description": "Grade de 100 unidades por ponto, UPM 1300: nítida em múltiplos de 13 px. " + origem,
        "licenseDescription": "SIL Open Font License, Version 1.1 (ver OFL-dotgothic16.txt).",
        "licenseInfoURL": "https://openfontlicense.org",
    })
    fb.setupOS2(sTypoAscender=ASCENT, sTypoDescender=-DESCENT, sTypoLineGap=0,
                usWinAscent=ASCENT, usWinDescent=DESCENT, sCapHeight=CAP * PX, sxHeight=6 * PX,
                ulCodePageRange1=(1 << 0) | (1 << 17))  # Latin 1 + JIS/Japão
    fb.setupPost()
    fb.save(str(saida))
    return cont


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dotgothic", type=Path, default=DOTGOTHIC)
    ap.add_argument("--saida", type=Path, default=SAIDA)
    a = ap.parse_args(argv)
    cont = construir(a.dotgothic, a.saida)
    print(f"ok {a.saida}: {cont['latinos']} latinos e símbolos, {cont['japoneses']} japoneses")
    return 0


if __name__ == "__main__":
    sys.exit(main())

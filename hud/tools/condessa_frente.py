"""Máscara do que passa NA FRENTE do peito da Condessa em cada quadro (acessórios do ponto ``pescoco``).

Uso::

    .venv/bin/python hud/tools/condessa_frente.py            # grava condessa-frente.{png,json}
    .venv/bin/python hud/tools/condessa_frente.py --confere  # compara com o gravado (sai 1 se difere)
    .venv/bin/python hud/tools/condessa_frente.py --previa DIR  # + contato com a máscara em magenta

O cachecol, o lenço e o medalhão são pintados por cima do quadro inteiro; sem isto eles cobrem a mão no
queixo, os braços cruzados, o onigiri, a caneca. A ``acessorio_camada`` fura a peça com a máscara daqui.

Como mede (só a forma, nunca a cor de um visual: a folha lida é sempre a oficial):

- **Poses** (``POSES``): os braços são peças rígidas coladas pelos roteiros, a mesma forma em vários quadros
  (às vezes transladada: a mão subindo até o bocejo). Cada pose tem um quadro-chave e o contorno do
  braço/mão inteiros marcado à mão nele (polígonos, ±1 px). O **ajuste** leva a borda para o contorno
  desenhado: numa faixa de ``FAIXA`` px em volta do polígono decide a bacia do gradiente (watershed), e o
  traço escuro encostado entra. É um pedaço inteiro, então não há fiapo (a diferença contra o idle, tentada
  antes, deixava ruído e cabelo).
- **Casamento:** cada quadro das tags da pose é comparado com o recorte do quadro-chave em todas as
  translações de ``DX``×``DY``; vale a maior fração de pixels iguais (``TOL``), se passar de ``MINIMO``. Um
  quadro sem pose fica sem máscara: a peça sai inteira, como antes.
- **O onigiri** muda de forma (mordidas) e de lugar a cada quadro: sai do branco do arroz (a maior mancha, o
  fecho convexo dela sem a pele/cabelo que a mordida mostra, e o contorno).
- **Folha com máscara própria** (``<folha>-frente.png`` ao lado do png da folha, mesmo tamanho e recortes, opaco = na
  frente do peito): quem monta a folha por camadas (o comer novo) exporta a camada dos braços e nada é medido; as
  poses e o onigiri daqui não valem para ela. O opaco amarelo (azul 0: o brilho do "tcham", os grãos que voam)
  vai para os ``simbolos``: na frente de todas as peças, sem o contorno do braço.
- **Quadros-chave** (``QUADROS_CHAVE``): onde o casamento erraria, a pose e a translação vão escritas, com o
  motivo.

Não entram: o braço erguido ao lado (``acenar``, ``pulinho``, ``piscadinha``) e a mão estendida
(``petala``), que saem de baixo da capa e não cruzam o peito; a peça continua na frente.

Saída (compacta): o png em tons de cinza é um atlas das máscaras distintas (255 = na frente), o json diz o
recorte de cada uma e, por folha, uma entrada por quadro: ``null`` ou ``[máscara, x, y]`` (px do quadro; do quadro
desvirado quando a âncora diz ``espelho``: o giro da ``pcsentada``).
Depois de mexer nas folhas (cores inclusive) rode de novo; o teste compara."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy.spatial import ConvexHull

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "hud" / "images" / "condessa"
SAIDA = PASTA / "condessa-frente.json"

FAIXA = 2                  # px em volta do polígono em que o desenho decide a borda
TRACO = 48                 # canal mais claro de um pixel de contorno
TOL = 20                   # diferença (canal) até a qual dois pixels são iguais
MINIMO = 0.62              # fração de pixels iguais para o quadro ser da pose
DX, DY = range(-4, 5), range(-8, 24)
FAIXAS = {"fogueira": (range(-12, 5), range(-16, 32)),      # ela escorrega para trás e desce ao sentar
          "escada": (range(-12, 13), range(-12, 13))}
LARGURA_ATLAS = 512

# pose: (folha, quadro-chave, tags, polígonos no quadro-chave)
_MAO = [[(53, 93), (58, 91), (62, 92), (67, 88), (70, 90), (69, 98), (66, 103), (62, 107), (60, 110),
         (61, 117),
         (59, 123), (55, 129), (51, 136), (44, 139), (38, 137), (35, 132), (36, 126), (40, 115), (43, 106),
         (47, 101), (52, 103), (53, 98)]]
_LIGA = {"sentar", "sentada", "cochilar", "adormecer-sentada", "deitar", "acordar", "levantar"}
POSES: dict[str, tuple[str, int, set[str], list]] = {
    "maos-na-bochecha": ("main", 205, {"happy"}, [[
        (44, 97), (46, 92), (50, 90), (53, 91), (58, 96), (61, 100), (62, 107), (66, 106), (71, 106),
        (74, 112),
        (80, 121), (84, 123), (92, 128), (98, 131), (96, 135), (90, 138), (84, 141), (74, 141), (68, 136),
        (60, 128), (57, 128), (57, 135), (56, 140), (48, 143), (39, 141), (37, 132), (39, 118), (39, 108),
        (44, 108)]]),
    "mao-na-boca": ("main", 250, {"alert"}, _MAO),
    "cruzados": ("main", 370, {"emburrada"}, [[
        (36, 124), (42, 120), (49, 120), (52, 120), (58, 124), (60, 126), (63, 127), (64, 124), (68, 124),
        (74, 123), (81, 121), (85, 122), (87, 125), (86, 131), (94, 133), (98, 135), (97, 142), (95, 149),
        (84, 150), (72, 150), (66, 148), (62, 148), (50, 150), (40, 148), (36, 141)]]),
    "mao-na-boca2": ("expr2", 34, {"rindo", "bocejo", "pensando"}, _MAO),
    "onigiri-baixo": ("comer", 0, {"comer-onigiri"}, [[
        (23, 134), (30, 130), (46, 130), (52, 128), (58, 127), (64, 128), (67, 130), (70, 130), (80, 133),
        (90, 134), (101, 136), (107, 138), (107, 153), (23, 153)]]),
    "onigiri-subindo": ("comer", 9, {"comer-onigiri"}, [[
        (25, 124), (32, 121), (38, 126), (42, 124), (50, 122), (58, 124), (61, 129), (70, 130), (76, 131),
        (86, 135), (100, 139), (107, 141), (107, 152), (32, 152), (30, 146), (26, 138), (24, 130)]]),
    "onigiri-boca": ("comer", 13, {"comer-onigiri"}, [
        [(34, 108), (40, 105), (46, 108), (48, 112), (48, 122), (52, 124), (52, 136), (56, 142), (56, 147),
         (47, 147), (40, 143), (35, 138), (32, 130), (31, 122), (35, 120)],
        [(60, 110), (66, 107), (72, 109), (75, 114), (76, 119), (80, 119), (84, 125), (88, 129), (96, 132),
         (107, 138), (107, 150), (94, 151), (80, 149), (71, 146), (62, 136), (60, 131)]]),
    "onigiri-mastigar": ("comer", 14, {"comer-onigiri", "comer-mastigar"}, [
        [(31, 113), (37, 110), (42, 112), (43, 118), (42, 126), (48, 126), (50, 128), (51, 136), (53, 146),
         (44, 148), (36, 143), (31, 137), (30, 126)],
        [(54, 117), (57, 112), (62, 110), (70, 110), (73, 115), (74, 121), (77, 121), (83, 128), (92, 132),
         (107, 138), (107, 149), (92, 150), (76, 149), (68, 141), (62, 135), (57, 130), (54, 124)]]),
    "cha": ("comer", 62, {"tomar-cha", "cha-segurar"}, [[
        (28, 158), (30, 153), (37, 150), (55, 150), (56, 159), (60, 161), (66, 163), (84, 163), (94, 167),
        (108, 171), (108, 185), (36, 185), (28, 172)]]),
    "cha-gole": ("comer", 70, {"tomar-cha"}, [[
        (30, 127), (33, 123), (39, 121), (56, 121), (57, 131), (62, 132), (66, 137), (67, 142), (71, 142),
        (75, 149), (84, 158), (96, 165), (109, 173), (109, 180), (80, 180), (66, 170), (60, 158), (57, 155),
        (57, 174), (46, 176), (36, 172), (34, 150), (31, 143)]]),
    "joelhos": ("fogueira", 14, _LIGA, [[
        (86, 206), (88, 201), (95, 199), (101, 201), (106, 198), (113, 197), (122, 199), (128, 203),
        (129, 207),
        (139, 208), (140, 222), (138, 230), (134, 240), (88, 240), (86, 222)]]),
    "joelhos-cochilo": ("fogueira", 28, _LIGA, [[
        (85, 207), (88, 203), (95, 200), (101, 198), (122, 198), (124, 204), (130, 206), (139, 211),
        (142, 216),
        (138, 222), (134, 240), (88, 240), (87, 219), (84, 213)]]),
    "joelhos-deitar": ("fogueira", 92, {"deitar"}, [[
        (78, 214), (85, 210), (88, 207), (101, 208), (115, 211), (125, 214), (139, 214), (142, 222),
        (138, 240),
        (88, 240), (88, 218), (80, 215)]]),
    "joelhos-acordar": ("fogueira", 163, {"acordar"}, [[
        (93, 220), (98, 215), (104, 213), (108, 212), (113, 214), (122, 215), (132, 212), (141, 212),
        (142, 222),
        (134, 240), (88, 240), (90, 226), (85, 222)]]),
    "dormindo-joelhos": ("fogueira", 49, {"adormecer-sentada", "dormindo-sentada", "acordar"}, [[
        (85, 199), (88, 194), (92, 191), (99, 192), (101, 195), (108, 196), (110, 194), (116, 192),
        (122, 194),
        (124, 200), (130, 202), (138, 205), (138, 212), (128, 215), (128, 240), (84, 240), (84, 205)]]),
    # as transições da fogueira e o parapeito (2026-12-02)
    "agachando": ("fogueira", 3, {"sentar", "levantar"}, [[
        (63, 184), (70, 175), (75, 172), (81, 169), (90, 170), (101, 168), (111, 163), (130, 158), (131, 165),
        (120, 172), (113, 175), (103, 182), (99, 185), (94, 189), (82, 190), (78, 183), (74, 189),
        (64, 188)]]),
    "sentando-joelho": ("fogueira", 6, {"sentar"}, [
        [(75, 201), (93, 202), (88, 206), (84, 213), (80, 219), (74, 221), (67, 228), (66, 233), (55, 233),
         (56, 226), (62, 217), (68, 205)],
        [(79, 218), (94, 212), (113, 208), (128, 212), (128, 245), (78, 245)]]),
    "sentando-saia": ("fogueira", 7, {"sentar"}, [[
        (81, 221), (85, 214), (95, 212), (103, 211), (113, 212), (121, 214), (127, 222), (128, 245),
        (80, 245)]]),
    "levantando": ("fogueira", 168, {"levantar"}, [[
        (66, 214), (71, 209), (77, 210), (90, 210), (108, 209), (113, 215), (124, 225), (124, 245),
        (68, 245)]]),
    "deitar-joelho": ("fogueira", 93, {"deitar"}, [[
        (78, 209), (87, 207), (106, 206), (112, 209), (118, 214), (127, 219), (133, 225), (131, 240),
        (128, 262),
        (70, 262), (72, 215)]]),
    "brucos": ("fogueira", 144, {"virar-dormindo"}, [[       # o rosto deitado sobre os braços
        (30, 195), (88, 195), (86, 215), (84, 232), (82, 240), (78, 246), (90, 247), (104, 248), (112, 252),
        (112, 264), (20, 264), (20, 195)]]),
    "acordando-bracos": ("fogueira", 152, {"acordar"}, [[
        (82, 201), (85, 198), (95, 197), (104, 196), (108, 194), (118, 194), (126, 193), (128, 198),
        (129, 206),
        (127, 212), (126, 222), (128, 262), (80, 262), (82, 215)]]),
    "espreguicar-punhos": ("fogueira", 156, {"acordar"}, [
        [(93, 162), (96, 156), (103, 154), (108, 158), (109, 166), (109, 172), (100, 172)],
        [(167, 163), (170, 156), (177, 154), (183, 157), (186, 163), (183, 170), (176, 172), (169, 170)]]),
    "parapeito-braco": ("terreno", 2, {"parapeito-chegar", "parapeito", "parapeito-sair"}, [[
        (60, 136), (66, 126), (74, 122), (80, 118), (86, 115), (92, 119), (95, 125), (99, 131), (106, 135),
        (110, 138), (106, 144), (100, 149), (88, 151), (80, 154), (68, 155), (54, 150), (46, 142)]]),
    "parapeito-apoio": ("terreno", 11, {"parapeito-chegar", "parapeito", "parapeito-sair"}, [[
        (72, 141), (74, 135), (80, 130), (86, 125), (92, 122), (102, 122), (108, 124), (116, 128), (122, 130),
        (127, 133), (126, 137), (122, 142), (104, 142), (74, 142)]]),
}
#: pose → linha (px do quadro-chave) abaixo da qual a peça não passa de onde há corpo: o parapeito esconde o resto
#: dela; de bruços, a franja não passa do chão
SEM_CORPO = {"parapeito-apoio": 141, "brucos": 225}
#: o que passa na frente do CHAPÉU (ponto ``cabeca``): punhos e mangas erguidos até a aba
_PUNHO_E = [(58, 89), (62, 86), (72, 86), (73, 90), (74, 94), (79, 95), (78, 101), (78, 125),
            (58, 125), (59, 102)]
_PUNHO_D = [(152, 86), (157, 82), (165, 83), (170, 86), (173, 90), (174, 94), (170, 99), (173, 104),
            (171, 110),
            (171, 120), (153, 120), (152, 104), (154, 98), (156, 94), (152, 92)]
_SOBE = {"subir-escada", "subir-escada-ciclo", "chegar-topo", "descer-escada", "descer-escada-ciclo", "sair-escada"}
MAOS: dict[str, tuple[str, int, set[str], list]] = {
    "pulinho": ("main", 185, {"pulinho"}, [
        [(8, 26), (12, 23), (18, 22), (24, 26), (26, 33), (31, 35), (34, 45), (36, 50), (36, 75),
         (4, 75), (4, 58),
         (8, 50), (13, 42), (8, 34)],
        [(127, 27), (132, 22), (140, 22), (146, 27), (146, 36), (142, 42), (150, 60), (150, 75),
         (113, 75), (113, 62),
         (117, 48), (122, 35), (127, 37)]]),
    "degrau-esquerda": ("escada", 7, _SOBE, [_PUNHO_E]),
    "degrau-direita": ("escada", 9, _SOBE, [_PUNHO_D]),
    "espreguicar": ("fogueira", 157, {"acordar"}, [
        [(88, 138), (91, 134), (97, 132), (102, 133), (102, 148), (106, 151), (106, 165), (93, 165),
         (94, 149),
         (89, 144)],
        [(169, 143), (173, 136), (177, 137), (180, 134), (189, 133), (194, 138), (194, 145),
         (189, 149), (189, 165),
         (167, 165), (167, 148)]]),
    "espreguicar-alto": ("fogueira", 158, {"acordar"}, [
        [(83, 136), (87, 132), (93, 131), (98, 135), (98, 165), (87, 165), (87, 147)],
        [(171, 136), (176, 133), (183, 134), (188, 139), (187, 146), (183, 149), (184, 165),
         (165, 165), (166, 152),
         (171, 146)]]),
}
ONIGIRI = {"comer-onigiri", "comer-mastigar"}
# (folha, quadro) → (pose ou None, dx, dy, motivo); vence o casamento
QUADROS_CHAVE: dict[tuple[str, int], tuple[str | None, int, int, str]] = {}


def ler_folha(rel: str) -> list[np.ndarray]:
    j = PASTA / rel
    d = json.loads(j.read_text(encoding="utf-8"))
    fr = d["frames"]
    fr = list(fr.values()) if isinstance(fr, dict) else fr
    im = np.asarray(Image.open(j.parent / d["meta"]["image"]).convert("RGBA"))
    return [im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] for r in (f["frame"] for f in fr)]


def mascara_da_folha(rel: str) -> list[tuple[np.ndarray, np.ndarray]] | None:
    """(o que passa na frente do peito, os símbolos) de cada quadro, exportados com a folha
    (``<folha>-frente.png``), ou ``None`` se ela não tem."""
    j = PASTA / rel
    d = json.loads(j.read_text(encoding="utf-8"))
    folha = j.parent / d["meta"]["image"]
    png = folha.with_name(f"{folha.stem}-frente.png")
    if not png.exists():
        return None
    im = Image.open(png).convert("RGBA")
    if im.size != Image.open(folha).size:
        raise ValueError(f"{png.name} com {im.size}, diferente da folha")
    px = np.asarray(im)
    opaco, amarelo = px[..., 3] > 0, (px[..., 3] > 0) & (px[..., 2] == 0)
    fr = d["frames"]
    fr = list(fr.values()) if isinstance(fr, dict) else fr
    cortes = [(slice(r["y"], r["y"] + r["h"]), slice(r["x"], r["x"] + r["w"]))
              for r in (f["frame"] for f in fr)]
    return [(opaco[c] & ~amarelo[c], amarelo[c]) for c in cortes]


def folhas() -> dict[str, tuple[str, list[np.ndarray], list[str]]]:
    """nome → (json relativo, quadros, tag de cada quadro), na ordem da ``condessa-ancora.json``."""
    a = json.loads((PASTA / "condessa-ancora.json").read_text(encoding="utf-8"))
    tudo = {"main": a, **a["temas"]}
    return {n: (d["folha"], ler_folha(d["folha"]), [(q or {}).get("tag", "") for q in d["quadros"]])
            for n, d in tudo.items()}


def ajustar(q: np.ndarray, polis: list) -> np.ndarray:
    """O polígono marcado à mão, com a borda no contorno desenhado (ver o docstring do módulo)."""
    im = Image.new("1", (q.shape[1], q.shape[0]))
    d = ImageDraw.Draw(im)
    for p in polis:
        d.polygon(p, fill=1, outline=1)
    m = np.asarray(im).copy()
    cruz = nd.generate_binary_structure(2, 1)
    dentro = nd.binary_erosion(m, cruz, FAIXA)
    fora = ~nd.binary_dilation(m, cruz, FAIXA)
    rgb = q[..., :3].astype(float) * (q[..., 3:] / 255.0)
    g = sum(np.hypot(nd.sobel(rgb[..., c], 0), nd.sobel(rgb[..., c], 1)) for c in range(3))
    marcas = np.where(dentro, 1, 0) + np.where(fora, 2, 0)
    r = nd.watershed_ift(np.clip(g / 6, 0, 255).astype(np.uint8), marcas.astype(np.int16)) == 1
    r = nd.binary_fill_holes(nd.binary_opening(r, cruz) | dentro)
    escuro = (q[..., :3].max(-1) < TRACO) & (q[..., 3] > 0) & ~fora
    r |= nd.binary_dilation(r, cruz) & escuro
    r &= q[..., 3] > 0
    lab, n = nd.label(r)
    z = nd.sum(r, lab, range(1, n + 1))
    return np.isin(lab, [k + 1 for k in range(n) if z[k] > 60])


def onigiri(q: np.ndarray) -> np.ndarray:
    """O onigiri (arroz, alga e contorno) ou nada."""
    vazio = np.zeros(q.shape[:2], bool)
    v = q.astype(int)
    arroz = (v[..., 3] > 0) & (v[..., 0] > 228) & (v[..., 1] > 228) & (v[..., 2] > 195)
    arroz &= v[..., 0] - v[..., 2] > 4
    arroz[:88] = arroz[:, 80:] = False          # olhos e o botão de caveira
    lab, n = nd.label(nd.binary_closing(np.pad(arroz, 8), np.ones((3, 3)), iterations=5)[8:-8, 8:-8])
    if not n:
        return vazio
    z = nd.sum(arroz, lab, range(1, n + 1))
    if z.max() < 80:
        return vazio
    ys, xs = np.nonzero(arroz & (lab == 1 + int(np.argmax(z))))
    pts = np.c_[xs, ys]
    casca = pts[ConvexHull(pts).vertices]
    im = Image.new("1", (q.shape[1], q.shape[0]))
    ImageDraw.Draw(im).polygon([tuple(int(c) for c in p) for p in casca], fill=1, outline=1)
    m = np.asarray(im).copy()
    quente = m & (v[..., 0] - v[..., 1] > 16)    # pele/cabelo que a mordida mostra (ligado à borda de cima)
    topo = m & ~np.roll(m, 1, 0)
    lab, _ = nd.label(quente)
    m &= ~np.isin(lab, [k for k in np.unique(lab[topo]) if k])
    viz = nd.binary_dilation(m)
    return m | (viz & (v[..., :3].max(-1) < 80) & (v[..., 3] > 0))


def casar(q: np.ndarray, chave: np.ndarray, m: np.ndarray, rx=DX, ry=DY) -> tuple[float, int, int]:
    """(fração de pixels iguais, dx, dy) da melhor translação do recorte ``m`` do quadro-chave em ``q``."""
    ys, xs = np.nonzero(m)
    cor = chave[ys, xs, :3].astype(int)
    h, w = q.shape[:2]

    def nota(dx, dy, passo):
        y, x = ys[::passo] + dy, xs[::passo] + dx
        ok = (y >= 0) & (y < h) & (x >= 0) & (x < w)
        c = q[y[ok], x[ok]].astype(int)
        f = float(((np.abs(c[:, :3] - cor[::passo][ok]).max(1) <= TOL) & (c[:, 3] > 0)).sum()) / len(y)
        return f, -abs(dx) - abs(dy), dx, dy

    # peneira com 1 px em 13, depois a conta inteira nas melhores translações
    finos = sorted((nota(dx, dy, 13) for dy in ry for dx in rx), reverse=True)[:12]
    f, _d, dx, dy = max(nota(dx, dy, 1) for _f, _d, dx, dy in finos)
    return f, dx, dy


def simbolos(q: np.ndarray) -> np.ndarray:
    """Os símbolos claros soltos no ar (pontinhos de pensar, "z", brilhos do pulinho): passam na frente de tudo."""
    op = q[..., 3] > 0
    lab, n = nd.label(op, np.ones((3, 3)))
    m = np.zeros_like(op)
    if n < 2:
        return m
    z = nd.sum(op, lab, range(1, n + 1))
    claro = nd.maximum(q[..., :3].min(-1), lab, range(1, n + 1))
    corpo = 1 + int(np.argmax(z))
    alto = nd.find_objects(lab)[corpo - 1][0].start
    for k, s in enumerate(nd.find_objects(lab), 1):
        if k != corpo and z[k - 1] < 150 and claro[k - 1] > 170 and s[0].start < alto + 70:
            m |= lab == k
    return m


def ofuda(q: np.ndarray, a: dict, molde: tuple[np.ndarray, np.ndarray] | None = None) -> np.ndarray:
    """O brinco de papel (branco com selos vermelhos, no lado da orelha) com o contorno: na frente do lenço.
    ``molde`` = (quadro, máscara) do brinco do idle, para quando algo claro encostou nele (a caveira, a orelha)."""
    m = np.zeros(q.shape[:2], bool)
    v = q[..., :3].astype(int)
    claro = (v.min(-1) > 130) & (v.max(-1) - v.min(-1) < 60) & (q[..., 3] > 0)
    lab, n = nd.label(nd.binary_closing(claro, np.ones((3, 3))), np.ones((3, 3)))
    (px, py), e = a["pescoco"], a.get("escala") or 1
    melhor = None
    for k, s in enumerate(nd.find_objects(lab), 1):
        h, w = s[0].stop - s[0].start, s[1].stop - s[1].start
        area = int((lab[s] == k).sum())
        cx, cy = (s[1].start + s[1].stop) / 2 - px, (s[0].start + s[0].stop) / 2 - py
        giz = 10 <= max(h, w) <= 24 * e and 4 <= min(h, w) <= 14 and area >= 40
        giz &= a["vista"] == "deitada" or h > 1.3 * w          # a caveira da capa é quadrada
        if giz and 8 < cx < 48 * e and -45 * e < cy < 14 and (melhor is None or area > melhor[0]):
            melhor = (area, k)
    if melhor is None and molde is not None:
        ys, xs = np.nonzero(molde[1])
        x0, y0 = int(xs.min()), int(ys.min())
        f, dx, dy = casar(q, *molde, range(px + 8 - x0, px + 44 - x0), range(py - 45 - y0, py + 8 - y0))
        return _mover(molde[1], dx, dy, m.shape) if f > 0.75 else m
    if melhor is None:
        return m
    m = nd.binary_fill_holes(lab == melhor[1])
    if a["vista"] != "deitada":                   # o que encostou embaixo (a caveira, no pulinho) não é ele
        topo = int(np.nonzero(m)[0].min())
        m[topo + round(14 * e):] = False
        m &= m[topo + 2:topo + 9].sum(0) >= 4     # só as colunas do papel
    return nd.binary_dilation(m, np.ones((3, 3))) & (q[..., 3] > 0) & (m | (v.max(-1) < 90))


def _mover(m: np.ndarray, dx: int, dy: int, forma: tuple[int, int]) -> np.ndarray:
    out = np.zeros(forma, bool)
    ys, xs = np.nonzero(m)
    ys, xs = ys + dy, xs + dx
    ok = (ys >= 0) & (ys < forma[0]) & (xs >= 0) & (xs < forma[1])
    out[ys[ok], xs[ok]] = True
    return out


def rosto_deitado(q: np.ndarray) -> np.ndarray:
    """O rosto e as mãos (pele, com o contorno) nas poses deitadas: o lenço e o cachecol ficam embaixo do queixo."""
    v = q[..., :3].astype(int)
    r, g, b = v[..., 0], v[..., 1], v[..., 2]
    pele = (r > 140) & (g > 90) & (b > 60) & (r - b > 35) & (r - g < 75) & (q[..., 3] > 0)
    lab, n = nd.label(nd.binary_closing(pele, np.ones((3, 3))))
    z = nd.sum(lab > 0, lab, range(1, n + 1))
    m = np.isin(lab, [k + 1 for k in range(n) if z[k] > 60])
    return nd.binary_fill_holes(m) | (nd.binary_dilation(m) & (v.max(-1) < 90) & (q[..., 3] > 0))


def desvirar(a: dict, w: int) -> dict:
    """A âncora de um quadro que a folha traz espelhado, no quadro desvirado (as máscaras são medidas e gravadas
    nele; quem vira é a ``acessorio_camada``, como nos espelhos que o HUD monta)."""
    return {**a, "cabeca": [w - a["cabeca"][0], a["cabeca"][1]], "pescoco": [w - a["pescoco"][0], a["pescoco"][1]],
            "inclina": -a["inclina"]}


def _da_pose(q, f: str, tag: str, i: int, moldes: dict, chaves: dict) -> tuple[float, int, int, str | None]:
    fixo = chaves.get((f, i))
    if fixo is not None:
        return 2.0, fixo[1], fixo[2], fixo[0]
    notas = [(*casar(q, mo[2], mo[3], *FAIXAS.get(f, (DX, DY))), n) for n, mo in moldes.items()
             if mo[0] == f and tag in mo[1]]
    return max(notas, default=(0.0, 0, 0, None))


CANAIS = ("quadros", "maos", "simbolos", "ofuda")


def mascaras(fs: dict | None = None, relato: list | None = None) -> dict[str, dict[str, list[np.ndarray | None]]]:
    """folha → canal (``CANAIS``) → a máscara de cada quadro (``None`` = nada na frente)."""
    fs = fs or folhas()
    anc = json.loads((PASTA / "condessa-ancora.json").read_text(encoding="utf-8"))
    anc = {"main": anc["quadros"], **{n: t["quadros"] for n, t in anc["temas"].items()}}
    moldes = [{nome: (f, tags, fs[f][1][i], ajustar(fs[f][1][i], polis)) for nome, (f, i, tags, polis) in tab.items()}
              for tab in (POSES, MAOS)]
    idle = fs["main"][1][1]
    papel = (idle, ofuda(idle, anc["main"][1]))
    out: dict[str, dict[str, list[np.ndarray | None]]] = {}
    for f, (rel, quadros, tags) in fs.items():
        propria = mascara_da_folha(rel)
        listas: dict[str, list] = {c: [] for c in CANAIS}
        visto: dict[tuple, list] = {}
        for i, (q, tag) in enumerate(zip(quadros, tags, strict=True)):
            a = anc[f][i]
            if a and a.get("espelho"):
                q, a = q[:, ::-1], desvirar(a, q.shape[1])
                if propria is not None:
                    propria[i] = tuple(m[:, ::-1] for m in propria[i])
            chave = (tag, q.tobytes(), json.dumps(a and a["pescoco"]), (f, i) if (f, i) in QUADROS_CHAVE else 0,
                     propria and (propria[i][0].tobytes(), propria[i][1].tobytes()))
            r = visto.get(chave)
            if r is None:                 # quadro idêntico: as mesmas máscaras
                corpo = q[..., 3] > 0
                r = []
                for mol, chaves in zip(moldes, (QUADROS_CHAVE, {}), strict=True):
                    m = np.zeros(corpo.shape, bool)
                    nota, dx, dy, pose = _da_pose(q, f, tag, i, mol, chaves)
                    if pose is not None and nota >= MINIMO:
                        m |= _mover(mol[pose][3], dx, dy, m.shape) & corpo
                        if pose in SEM_CORPO:
                            m[SEM_CORPO[pose] + dy:] |= ~corpo[SEM_CORPO[pose] + dy:]
                    r.append(m)
                    if relato is not None and pose is not None:
                        relato.append((f, i, tag, pose, round(nota, 2), dx, dy, int(m.sum())))
                if propria is not None:
                    r[0] = propria[i][0] & corpo
                elif f == "comer" and tag in ONIGIRI:
                    r[0] |= onigiri(q)
                if f == "fogueira" and a and a["vista"] == "deitada":
                    r[0] |= rosto_deitado(q)
                r.append(simbolos(q) if propria is None else propria[i][1] & corpo)
                r.append(ofuda(q, a, papel) if a and a["vista"] != "costas" else np.zeros(corpo.shape, bool))
                r = visto[chave] = [m if m.any() else None for m in r]
            for c, m in zip(CANAIS, r, strict=True):
                listas[c].append(m)
        out[f] = listas
    return out


def empacotar(ms: dict[str, dict[str, list[np.ndarray | None]]], rels: dict[str, str]) -> tuple[np.ndarray, dict]:
    """(atlas em cinza, json): as máscaras distintas em prateleiras."""
    ids: dict[tuple, int] = {}
    rec: list[np.ndarray] = []
    por_folha = {}
    for f, canais in ms.items():
        por_folha[f] = {"folha": rels[f]}
        for canal, lista in canais.items():
            linhas = por_folha[f][canal] = []
            for m in lista:
                if m is None:
                    linhas.append(None)
                    continue
                ys, xs = np.nonzero(m)
                y, x = int(ys.min()), int(xs.min())
                c = m[y:ys.max() + 1, x:xs.max() + 1]
                k = ids.setdefault((c.shape, c.tobytes()), len(rec))
                if k == len(rec):
                    rec.append(c)
                linhas.append([k, x, y])
    pos, x, y, alt = [], 0, 0, 0
    for c in rec:
        h, w = c.shape
        if x + w > LARGURA_ATLAS:
            x, y, alt = 0, y + alt, 0
        pos.append([x, y, w, h])
        x, alt = x + w, max(alt, h)
    atlas = np.zeros((max(1, y + alt), LARGURA_ATLAS), np.uint8)
    for c, (x, y, w, h) in zip(rec, pos, strict=True):
        atlas[y:y + h, x:x + w] = c * np.uint8(255)
    return atlas, {"meta": {"gerado_por": "hud/tools/condessa_frente.py",
                            "image": SAIDA.with_suffix(".png").name},
                   "mascaras": pos, "folhas": por_folha}


def gerar(relato: list | None = None) -> tuple[np.ndarray, dict]:
    fs = folhas()
    return empacotar(mascaras(fs, relato), {n: v[0] for n, v in fs.items()})


def previa(ms: dict, destino: Path) -> Path:
    """Um quadro por desenho: braços em magenta, mãos (chapéu) em ciano, símbolos em amarelo, brinco em azul."""
    fs = folhas()
    ims, cores = [], ((255, 0, 255), (0, 255, 255), (255, 255, 0), (60, 90, 255))
    for f, canais in ms.items():
        visto = set()
        for i, q in enumerate(fs[f][1]):
            mm = [canais[c][i] for c in CANAIS]
            chave = tuple(None if m is None else m.tobytes() for m in mm)
            if chave in visto or not any(m is not None for m in mm):
                continue
            visto.add(chave)
            a = np.full((*q.shape[:2], 3), (110, 150, 190), np.uint8)
            a[q[..., 3] > 0] = q[q[..., 3] > 0][:, :3]
            for m, cor in zip(mm, cores, strict=True):
                if m is not None:
                    a[m] = (a[m] * 0.5 + np.array(cor) * 0.5).astype(np.uint8)
            t = Image.fromarray(a[:, :232])
            ImageDraw.Draw(t).text((1, 0), f"{f[:3]}{i}", fill=(255, 255, 255))
            ims.append(t)
    cols = 12
    folha = Image.new("RGB", (cols * 234, (len(ims) + cols - 1) // cols * 302), (255, 255, 255))
    for k, t in enumerate(ims):
        folha.paste(t, (k % cols * 234, k // cols * 302))
    destino.mkdir(parents=True, exist_ok=True)
    folha.save(destino / "frente.png")
    return destino / "frente.png"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--confere", action="store_true")
    ap.add_argument("--relato", action="store_true", help="a nota do casamento de cada quadro")
    ap.add_argument("--previa", type=Path)
    a = ap.parse_args()
    relato: list = []
    fs = folhas()
    ms = mascaras(fs, relato)
    atlas, d = empacotar(ms, {n: v[0] for n, v in fs.items()})
    if a.relato:
        for r in relato:
            print(*r)
    if a.previa:
        print(previa(ms, a.previa))
    png = SAIDA.with_suffix(".png")
    if a.confere:
        igual = (SAIDA.exists() and json.loads(SAIDA.read_text(encoding="utf-8")) == d
                 and np.array_equal(np.asarray(Image.open(png).convert("L")), atlas))
        print("igual ao gravado" if igual else "DIFERE do gravado: rode hud/tools/condessa_frente.py")
        return 0 if igual else 1
    Image.fromarray(atlas).convert("1", dither=Image.Dither.NONE).save(png, optimize=True)
    SAIDA.write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    com = sum(any(q) for v in d["folhas"].values() for q in zip(*(v[c] for c in CANAIS), strict=True))
    print(f"{len(d['mascaras'])} máscaras distintas, {com}"
          f" quadros com máscara; {png.stat().st_size + SAIDA.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

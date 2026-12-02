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
- **Quadros-chave** (``QUADROS_CHAVE``): onde o casamento erraria, a pose e a translação vão escritas, com o
  motivo.

Não entram: o braço erguido ao lado (``acenar``, ``pulinho``, ``piscadinha``) e a mão estendida
(``petala``), que saem de baixo da capa e não cruzam o peito; a peça continua na frente.

Saída (compacta): o png em tons de cinza é um atlas das máscaras distintas (255 = na frente), o json diz o
recorte de cada uma e, por folha, uma entrada por quadro: ``null`` ou ``[máscara, x, y]`` (px do quadro).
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
DX_SENTA, DY_SENTA = range(-12, 5), range(-9, 5)   # fogueira: ela escorrega para trás ao sentar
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
    melhor = (0.0, 0, 0)
    for dy in ry:
        for dx in rx:
            y, x = ys + dy, xs + dx
            ok = (y >= 0) & (y < h) & (x >= 0) & (x < w)
            c = q[y[ok], x[ok]].astype(int)
            f = float(((np.abs(c[:, :3] - cor[ok]).max(1) <= TOL) & (c[:, 3] > 0)).sum()) / len(ys)
            if (f, -abs(dx) - abs(dy)) > (melhor[0], -abs(melhor[1]) - abs(melhor[2])):
                melhor = (f, dx, dy)
    return melhor


def _mover(m: np.ndarray, dx: int, dy: int, forma: tuple[int, int]) -> np.ndarray:
    out = np.zeros(forma, bool)
    ys, xs = np.nonzero(m)
    ys, xs = ys + dy, xs + dx
    ok = (ys >= 0) & (ys < forma[0]) & (xs >= 0) & (xs < forma[1])
    out[ys[ok], xs[ok]] = True
    return out


def mascaras(fs: dict | None = None, relato: list | None = None) -> dict[str, list[np.ndarray | None]]:
    """nome da folha → a máscara de cada quadro (``None`` = nada na frente)."""
    fs = fs or folhas()
    moldes = {}
    for nome, (f, i, tags, polis) in POSES.items():
        moldes[nome] = (f, tags, fs[f][1][i], ajustar(fs[f][1][i], polis))
    out: dict[str, list[np.ndarray | None]] = {}
    for f, (_rel, quadros, tags) in fs.items():
        lista: list[np.ndarray | None] = []
        visto: dict[tuple, np.ndarray | None] = {}
        for i, (q, tag) in enumerate(zip(quadros, tags, strict=True)):
            chave = (tag, q.tobytes())
            fixo = QUADROS_CHAVE.get((f, i))
            if fixo is None and chave in visto:      # quadro idêntico: a mesma máscara
                lista.append(visto[chave])
                continue
            m = np.zeros(q.shape[:2], bool)
            if fixo is not None:
                pose, dx, dy, _motivo = fixo
                nota = (2.0, dx, dy, pose)
            else:
                faixa = (DX_SENTA, DY_SENTA) if f == "fogueira" else (DX, DY)
                notas = [(*casar(q, mo[2], mo[3], *faixa), n) for n, mo in moldes.items()
                         if mo[0] == f and tag in mo[1]]
                nota = max(notas, default=(0.0, 0, 0, None))
            if nota[3] is not None and nota[0] >= MINIMO:
                m |= _mover(moldes[nota[3]][3], nota[1], nota[2], m.shape) & (q[..., 3] > 0)
            if f == "comer" and tag in ONIGIRI:
                m |= onigiri(q)
            if relato is not None and nota[3] is not None:
                relato.append((f, i, tag, nota[3], round(nota[0], 2), nota[1], nota[2], int(m.sum())))
            r = m if m.any() else None
            visto[chave] = r
            lista.append(r)
        out[f] = lista
    return out


def empacotar(ms: dict[str, list[np.ndarray | None]], rels: dict[str, str]) -> tuple[np.ndarray, dict]:
    """(atlas em cinza, json): as máscaras distintas em prateleiras."""
    ids: dict[tuple, int] = {}
    rec: list[np.ndarray] = []
    por_folha = {}
    for f, lista in ms.items():
        linhas = []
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
        por_folha[f] = {"folha": rels[f], "quadros": linhas}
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
    fs = folhas()
    ims = []
    for f, lista in ms.items():
        visto = set()
        for i, m in enumerate(lista):
            q = fs[f][1][i]
            if m is None or q.tobytes() in visto:
                continue
            visto.add(q.tobytes())
            a = np.full((*q.shape[:2], 3), (110, 150, 190), np.uint8)
            a[q[..., 3] > 0] = q[q[..., 3] > 0][:, :3]
            a[m] = (a[m] * 0.5 + np.array([255, 0, 255]) * 0.5).astype(np.uint8)
            y0 = 60 if f in ("main", "expr2", "comer") and q.shape[0] == 260 and m[:130].any() else 110
            x0 = 10 if f != "fogueira" else 60
            t = Image.fromarray(a[y0:y0 + 110, x0:x0 + 110])
            ImageDraw.Draw(t).text((1, 0), f"{f[:3]}{i}", fill=(255, 255, 0))
            ims.append(t)
    cols = 18
    folha = Image.new("RGB", (cols * 112, (len(ims) + cols - 1) // cols * 112), (255, 255, 255))
    for k, t in enumerate(ims):
        folha.paste(t, (k % cols * 112, k // cols * 112))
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
    com = sum(q is not None for v in d["folhas"].values() for q in v["quadros"])
    print(f"{len(d['mascaras'])} máscaras distintas, {com}"
          f" quadros com máscara; {png.stat().st_size + SAIDA.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Gera as máscaras e a variante "limpa" do céu do palco (``hud/wired/cenario_ceu.py``).

Uso (a arte do Pedro fica fora do repositório; o script só lê):

    .venv/bin/python hud/tools/cenario_ceu_mascaras.py FUNDO.jpg [PASTA_DEBUG]

FUNDO é a arte da cidade (``…3_09PM.jpg``, 2752×1536), a mesma de ``palco_camadas.py``. A arte é
pixel art de 480 células na largura (célula de 2752/480 ≈ 5,733 px da arte; na escala do monitor 2,
2560/480 ≈ 5,333 px do dispositivo; medido pelo período das bordas, igual nas duas artes). Tudo é
medido na grade de células (a cor de cada célula é a mediana do miolo dela) e depois volta para o
arquivo do palco pelo mesmo caminho do ``palco_camadas`` (vizinho mais próximo até 2752×1536, recorte
``CROP_SRC``, Lanczos para a escala do monitor 2), para as bordas terem a mesma maciez da arte.

Regiões (células):

- **céu**: inundação a partir da borda de cima por passos pequenos de cor (``PASSO_CEU``); buracos
  fechados dentro dele que não são rosa (estrelas, miolo das nuvens) também são céu;
- **lua**: o disco claro (componente mais claro), e **halo**: o céu num raio ``RAIO_HALO`` × o
  raio da lua (até onde o brilho volta ao fundo);
- **estrelas**: células do céu bem mais claras que a vizinhança, pequenas;
- **sakura**: rosa denso (copas) e as pétalas soltas no céu;
- **janelas**: fora do céu e das copas, pontos claros pequenos (até ``JANELA_MAX`` células) sobre a
  fachada; os maiores são letreiros e ficam como estão.

Saída em ``hud/images/palco/ceu/``:

- ``ceu.png``, ``sakura.png``, ``janelas.png``, ``astros.png`` (lua + halo + estrelas): máscaras em
  cinza (0..255) no tamanho do arquivo do palco;
- ``limpo.webp`` (sem perdas): a arte com o céu sem lua, halo e estrelas (preenchido por Laplace a
  partir da borda) e com as janelas apagadas (cor da fachada em volta); só vale dentro das máscaras;
- ``ceu.json``: a grade, a lua (centro e raio em células), o perfil do céu por linha de células e a
  lista das janelas (caixa em células, visível ou não no HUD e a ordem em que apagam).
"""

from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud"))

from wired.palco import CROP_SRC, SRC_SIZE, STORE_SCALE  # noqa: E402

OUT = ROOT / "hud" / "images" / "palco" / "ceu"
CELULAS_X = 480  # células na largura da arte (medido: período de 5,733 px nas duas artes)
CEL = SRC_SIZE[0] / CELULAS_X
CELULAS_Y = int(np.ceil(SRC_SIZE[1] / CEL))  # 268 (a última linha é parcial)
PASSO_CEU = 16.0  # inundação do céu: diferença máxima (RGB) entre células vizinhas
RAIO_HALO = 2.3  # halo: até 2,3 × o raio da lua
ESTRELA_DL = 14.0  # estrela: mais clara que a mediana 5×5 do céu por isso (média RGB)
JANELA_DL = 15.0  # janela: mais clara que a fachada (mediana 7×7) por isso
JANELA_MAX = (3, 4, 8)  # altura, largura, área máximas (células) de uma janela; maior = letreiro
SEMENTE = 20261109


def celulas(arte: np.ndarray) -> np.ndarray:
    """Cor de cada célula: mediana do miolo (sem a borda de 1 px, que o JPEG mistura)."""
    out = np.zeros((CELULAS_Y, CELULAS_X, 3), np.float32)
    for j in range(CELULAS_Y):
        y0, y1 = round(j * CEL + 1), min(SRC_SIZE[1], round((j + 1) * CEL - 1))
        if y1 <= y0:
            y0, y1 = min(round(j * CEL), SRC_SIZE[1] - 1), SRC_SIZE[1]
        for i in range(CELULAS_X):
            x0, x1 = round(i * CEL + 1), round((i + 1) * CEL - 1)
            out[j, i] = np.median(arte[y0:y1, x0:x1].reshape(-1, 3), axis=0)
    return out


def inunda(c: np.ndarray, passo: float) -> np.ndarray:
    h, w, _ = c.shape
    m = np.zeros((h, w), bool)
    q: deque = deque()
    for i in range(w):
        m[0, i] = True
        q.append((0, i))
    while q:
        j, i = q.popleft()
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            y, x = j + dj, i + di
            if 0 <= y < h and 0 <= x < w and not m[y, x]:
                if float(np.sqrt(((c[y, x] - c[j, i]) ** 2).sum())) < passo:
                    m[y, x] = True
                    q.append((y, x))
    return m


def laplace(c: np.ndarray, buraco: np.ndarray, iters: int = 3000) -> np.ndarray:
    """Preenche ``buraco`` (bool) pela média dos vizinhos (Laplace), a partir da borda."""
    out = c.copy()
    ys, xs = np.nonzero(buraco)
    y0, y1, x0, x1 = max(0, ys.min() - 1), ys.max() + 2, max(0, xs.min() - 1), xs.max() + 2
    sub, m = out[y0:y1, x0:x1], buraco[y0:y1, x0:x1]
    # começa pela média da borda (converge mais rápido)
    borda = ndimage.binary_dilation(m) & ~m
    sub[m] = sub[borda].mean(axis=0)
    for _ in range(iters):
        viz = (np.roll(sub, 1, 0) + np.roll(sub, -1, 0) + np.roll(sub, 1, 1) + np.roll(sub, -1, 1)) / 4
        sub[m] = viz[m]
    return out


def regioes(c: np.ndarray) -> dict:
    R, G = c[..., 0], c[..., 1]
    L = c.mean(-1)
    ceu = inunda(c, PASSO_CEU)
    rosa = (R - G > 60) & (R > 120)

    # lua: o componente claro maior, com os buracos (crateras) preenchidos
    rot, n = ndimage.label(L > 175)
    k = 1 + int(np.argmax(ndimage.sum_labels(np.ones_like(L), rot, range(1, n + 1))))
    lua = ndimage.binary_fill_holes(rot == k)
    ys, xs = np.nonzero(lua)
    cx, cy = xs.mean() + 0.5, ys.mean() + 0.5
    raio = float(np.sqrt(lua.sum() / np.pi))
    jj, ii = np.mgrid[0:c.shape[0], 0:c.shape[1]]
    dist = np.hypot(ii + 0.5 - cx, jj + 0.5 - cy)
    lua = dist <= raio + 0.5  # disco (a borda da arte é um círculo em escada)

    # buracos dentro do céu: estrelas, miolos de nuvem (céu) e pétalas (sakura)
    fora = ~ceu & ~lua
    rot, n = ndimage.label(fora)
    borda_img = set(np.unique(np.concatenate([rot[-1], rot[:, 0], rot[:, -1]]))) - {0}
    petalas = np.zeros_like(ceu)
    for k, sl in enumerate(ndimage.find_objects(rot), start=1):
        if k in borda_img or sl is None:
            continue
        comp = rot[sl] == k
        if comp.sum() > 400:  # grande e fechado: não é buraco do céu
            continue
        if rosa[sl][comp].mean() > 0.4:
            petalas[sl] |= comp
        else:
            ceu[sl] |= comp
    ceu |= lua
    halo = (dist <= raio * RAIO_HALO) & ceu & ~petalas

    # estrelas: pequenas e claras no céu (longe da lua)
    Lm = ndimage.median_filter(L, size=5)
    est = ceu & ~halo & (L - Lm > ESTRELA_DL)
    rot, n = ndimage.label(est)
    for k, sl in enumerate(ndimage.find_objects(rot), start=1):
        if sl is not None and (sl[0].stop - sl[0].start > 2 or sl[1].stop - sl[1].start > 2):
            est[sl] &= rot[sl] != k

    # sakura: rosa denso (copas) + pétalas soltas
    dens = ndimage.uniform_filter(rosa.astype(np.float32), size=7)
    sakura = (rosa & (dens > 0.3)) | petalas
    sakura = ndimage.binary_closing(sakura, iterations=1) & ~ceu | petalas

    # janelas: claras e pequenas sobre a fachada (fora do céu e das copas)
    Lf = ndimage.median_filter(L, size=7)
    copa = ndimage.binary_dilation(sakura, iterations=2)
    cand = ~ceu & ~copa & (L - Lf > JANELA_DL)
    rot, n = ndimage.label(cand)
    janelas = []
    jan = np.zeros_like(ceu)
    for k, sl in enumerate(ndimage.find_objects(rot), start=1):
        if sl is None:
            continue
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        comp = rot[sl] == k
        if h <= JANELA_MAX[0] and w <= JANELA_MAX[1] and comp.sum() <= JANELA_MAX[2]:
            caixa = (slice(max(0, sl[0].start - 1), sl[0].stop + 1),
                     slice(max(0, sl[1].start - 1), sl[1].stop + 1))
            if jan[caixa].any():  # encosta noutra janela (caixas sobrepostas): fica como na arte
                continue
            janelas.append((sl[1].start, sl[0].start, w, h))
            jan[sl] |= comp
    return {"ceu": ceu, "lua": lua, "halo": halo, "estrelas": est, "sakura": sakura, "janelas": jan,
            "lista": janelas, "lua_c": (cx, cy, raio)}


def fachada(c: np.ndarray, jan: np.ndarray, ceu: np.ndarray) -> np.ndarray:
    """Janelas apagadas: cada célula de janela vira a mediana da fachada em volta (sem janelas e
    sem céu), procurando numa vizinhança que cresce até achar fachada."""
    out = c.copy()
    ok = ~jan & ~ceu
    for j, i in zip(*np.nonzero(jan), strict=True):
        for r in (2, 3, 4, 6):
            y0, y1, x0, x1 = max(0, j - r), j + r + 1, max(0, i - r), i + r + 1
            m = ok[y0:y1, x0:x1]
            if m.sum() >= 4:
                out[j, i] = np.median(c[y0:y1, x0:x1][m], axis=0)
                break
    return out


def para_palco(cel: np.ndarray, modo: str) -> np.ndarray:
    """Células → arquivo do palco pelo caminho do ``palco_camadas``: vizinho mais próximo até o
    tamanho da arte, recorte, Lanczos para a escala do monitor 2."""
    ix = np.minimum(((np.arange(SRC_SIZE[0]) + 0.5) / CEL).astype(int), CELULAS_X - 1)
    iy = np.minimum(((np.arange(SRC_SIZE[1]) + 0.5) / CEL).astype(int), CELULAS_Y - 1)
    full = cel[iy][:, ix]
    x, y, w, h = CROP_SRC
    full = full[y:y + h, x:x + w]
    tw, th = round(w * STORE_SCALE), round(h * STORE_SCALE)
    if modo == "F":
        return np.asarray(Image.fromarray(full.astype(np.float32), "F").resize((tw, th), Image.LANCZOS))
    im = Image.fromarray(np.clip(full.round(), 0, 255).astype(np.uint8), "RGB")
    im = im.resize((tw, th), Image.LANCZOS)
    return np.asarray(im)


def mascara(m: np.ndarray, dilata: int = 0) -> Image.Image:
    a = np.clip(para_palco(m.astype(np.float32), "F"), 0, 1)
    if dilata:
        a = ndimage.maximum_filter(a, size=2 * dilata + 1)
    return Image.fromarray((a * 255).round().astype(np.uint8), "L")


def visiveis(lista: list) -> list[bool]:
    """Janela visível no HUD (2560×1440): fora dos cards e do balão, quase sem frente por cima."""
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QGuiApplication

    _app = QGuiApplication.instance() or QGuiApplication([])
    from wired import main_screen as ms
    from wired import palco

    frente = np.asarray(Image.open(palco.FRENTE_PATH))[..., 3]
    # cards e balão com a sombra/contorno de fora (o recorte do palco tira só o card)
    tapam = [r.adjusted(-8, -8, 8, 8) for r in ms.CARDS.values()] + [palco.BALAO.adjusted(-8, -8, 8, 8)]
    out = []
    for i, j, w, h in lista:
        # caixa da janela na base 1920
        r = QRectF(i * CEL * palco.LAYER_K, palco.LAYER_TOP + j * CEL * palco.LAYER_K,
                   w * CEL * palco.LAYER_K, h * CEL * palco.LAYER_K)
        if not palco.PALCO.contains(r.adjusted(-4, -4, 4, 4)) or any(t.intersects(r) for t in tapam):
            out.append(False)
            continue
        # no arquivo do palco
        x0 = int((i * CEL - CROP_SRC[0]) * STORE_SCALE)
        y0 = int((j * CEL - CROP_SRC[1]) * STORE_SCALE)
        x1 = int(np.ceil(((i + w) * CEL - CROP_SRC[0]) * STORE_SCALE))
        y1 = int(np.ceil(((j + h) * CEL - CROP_SRC[1]) * STORE_SCALE))
        # quase toda à vista (a frente por cima é reposta pelo palco, idêntica ao cache)
        a = frente[max(0, y0):y1, max(0, x0):x1]
        out.append(a.size > 0 and float((a < 128).mean()) > 0.9)
    return out


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    arte = Image.open(argv[1]).convert("RGB")
    if arte.size != SRC_SIZE:
        raise SystemExit(f"esperado {SRC_SIZE}, veio {arte.size}")
    c = celulas(np.asarray(arte).astype(np.float32))
    reg = regioes(c)
    ceu, lua, halo, est, jan = reg["ceu"], reg["lua"], reg["halo"], reg["estrelas"], reg["janelas"]

    # perfil do céu por linha de células (mediana do céu sem lua/halo/estrelas, na faixa do palco)
    x0, x1 = int(CROP_SRC[0] / CEL), int((CROP_SRC[0] + CROP_SRC[2]) / CEL)
    puro = ceu & ~halo & ~est & ~reg["sakura"]
    perfil, ult = [], None
    for j in range(CELULAS_Y):
        m = puro[j, x0:x1]
        if m.sum() >= 8:
            ult = np.median(c[j, x0:x1][m], axis=0)
        perfil.append(ult)
    primeiro = next(p for p in perfil if p is not None)
    perfil = [primeiro if p is None else p for p in perfil]
    # suaviza (média de 5 linhas): o perfil é a "luz" média do céu, não a textura
    perfil = ndimage.uniform_filter1d(np.array(perfil, np.float32), size=5, axis=0, mode="nearest")
    linha_ceu = int(max(np.nonzero(puro[:, x0:x1].sum(1) >= 8)[0]))  # última linha com céu

    # variante limpa: céu sem astros (estrelas pela mediana, lua+halo por Laplace) e janelas apagadas
    limpo = c.copy()
    limpo[est] = ndimage.median_filter(c, size=(5, 5, 1))[est]
    limpo = laplace(limpo, lua | halo)
    limpo = fachada(limpo, jan, ceu)
    astros = lua | halo | est

    OUT.mkdir(parents=True, exist_ok=True)
    mascaras = (("ceu", ceu, 0), ("sakura", reg["sakura"], 0), ("janelas", jan, 1), ("astros", astros, 1))
    for nome, m, d in mascaras:
        mascara(m, d).save(OUT / f"{nome}.png", optimize=True)
    # a limpa só importa dentro das máscaras de janelas/astros: fora delas fica a arte reduzida
    lim = para_palco(limpo, "RGB")
    usa = (np.asarray(Image.open(OUT / "janelas.png")) > 0) | (np.asarray(Image.open(OUT / "astros.png")) > 0)
    lim = np.where(usa[..., None], lim, 0).astype(np.uint8)
    Image.fromarray(lim, "RGB").save(OUT / "limpo.webp", lossless=True, quality=100, method=6)

    lista = reg["lista"]
    vis = visiveis(lista)
    rng = np.random.default_rng(SEMENTE)
    ordem = rng.permutation(len(lista))  # ordem em que as janelas apagam quando a noite acaba
    cx, cy, raio = reg["lua_c"]
    meta = {
        "celulas": [CELULAS_X, CELULAS_Y], "cel_src": CEL,
        "lua": {"cx": round(cx, 2), "cy": round(cy, 2), "raio": round(raio, 2), "halo": RAIO_HALO},
        "linha_ceu": linha_ceu,
        "perfil_ceu": [[round(float(v), 1) for v in p] for p in perfil],
        "janelas": [{"cel": list(map(int, b)), "visivel": v, "ordem": int(o)}
                    for b, v, o in zip(lista, vis, np.argsort(ordem), strict=True)],
    }
    (OUT / "ceu.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"lua: centro ({cx:.1f}, {cy:.1f}) raio {raio:.1f} células; céu até a linha {linha_ceu}")
    print(f"janelas: {len(lista)} ({sum(vis)} visíveis no HUD); estrelas: {int(est.sum())} células")
    for p in sorted(OUT.iterdir()):
        print(p.relative_to(ROOT), f"{p.stat().st_size / 1024:.0f} KB")

    if len(argv) == 3:  # conferência: as regiões pintadas por cima das células
        dbg = Path(argv[2])
        dbg.mkdir(parents=True, exist_ok=True)
        v = c * 0.45
        for m, cor in ((ceu, (40, 160, 60)), (reg["sakura"], (230, 60, 200)), (halo, (60, 120, 230)),
                       (lua, (250, 250, 120)), (est, (255, 255, 255)), (jan, (255, 60, 40))):
            v[m] = v[m] * 0.4 + np.array(cor) * 0.6
        for (i, j, w, h), vv in zip(lista, vis, strict=True):
            if vv:
                v[j:j + h, i:i + w] = (255, 200, 0)
        x0c, y0c = int(CROP_SRC[0] / CEL), int(CROP_SRC[1] / CEL)
        im = Image.fromarray(v.round().astype(np.uint8)).crop((x0c, y0c, CELULAS_X, y0c + 150))
        im.resize((im.width * 4, im.height * 4), Image.NEAREST).save(dbg / "regioes.png")
        im = Image.fromarray(np.clip(limpo, 0, 255).round().astype(np.uint8))
        im = im.crop((x0c, y0c, CELULAS_X, y0c + 150))
        im.resize(((CELULAS_X - x0c) * 4, 600), Image.NEAREST).save(dbg / "limpo_celulas.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

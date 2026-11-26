"""Prepara as peças do vento do palco (``hud/wired/cenario_vento.py``): estandarte e plantas.

Uso (lê só ``hud/images/palco/frente.webp``, a camada da frente já na escala do monitor 2):

    .venv/bin/python hud/tools/cenario_vento_preparar.py [PASTA_DE_PREVIA]

Para cada objeto de ``OBJETOS`` (coordenadas em pixels da arte guardada, ``frente.webp``, que em
2560×1440 sai 1:1 na tela) grava em ``hud/images/palco/vento/``:

- ``<objeto>_fundo.png``: o *clean plate* da caixa do objeto (RGBA, como a ``frente.webp``): o que
  fica atrás das peças, pintado por código a partir da própria arte. Onde não há nada da frente atrás
  (céu, cidade) ele é transparente: o fundo do palco aparece ali, como em volta;
- ``<objeto>_pecas.png``: os rótulos (cinza, 1 byte por pixel): 0 = fica parado, ``i`` = peça ``i``
  de ``vento.json`` (de cima para baixo);
- ``vento.json``: caixa, tamanho da célula de pixel da arte (medido) e nomes das peças.

Como cada objeto é separado (tudo dado aqui, reprodutível):

- **peças** (``pecas``): faixas de linhas da arte, cortadas na borda das células (a grade medida com
  ``celula``); cada faixa é uma peça rígida que só anda na horizontal, em células inteiras;
- **o que é peça** (``mascara``): ``"alfa"`` = tudo o que é opaco na faixa (o estandarte, que só tem
  céu atrás); ``"diferenca"`` = o que difere do *plate* (a planta da ponte, que tem o parapeito atrás);
  ``"cor"`` = folha (verde/verde-azulado) e o contorno escuro colado nela (a planta do computador, na
  frente da estante); ``tirar``/``por`` = retângulos de ajuste à mão; ``parado`` = retângulos que
  ficam presos (a base do caule no vaso);
- **o plate** (``fundo``), por faixa de linhas: ``"transparente"``; ``"interpolar"`` = a cor de cada
  linha entre as amostras da esquerda e da direita (barra lisa do parapeito); ``"repetir"`` = cada
  trecho escondido é preenchido célula a célula com as últimas células visíveis de cada lado (metade
  esquerda pela esquerda, metade direita pela direita), na mesma textura de pixel; ``"esticar"`` = cada
  trecho escondido em cor chapada, a do pixel visível logo à esquerda (pelo menos 2 células: o vento
  só empurra para a direita, então é a borda esquerda que aparece) e a da direita no resto.

Com ``PASTA_DE_PREVIA`` grava ``preparar_<objeto>.png`` (arte | máscara | rótulos | plate, 4×).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
FRENTE = ROOT / "hud" / "images" / "palco" / "frente.webp"
OUT = ROOT / "hud" / "images" / "palco" / "vento"

# Caixas em pixels da arte guardada (frente.webp, 1854×1223). As células foram medidas pela FFT do
# gradiente de cada objeto (período da grade) e as bordas das faixas caem na grade medida.
OBJETOS: dict[str, dict] = {
    # o estandarte do gato: o corpo com o gato fica preso na vara; a ponta balança em 3 faixas
    "estandarte": {
        "caixa": (866, 226, 1032, 346),
        "celula": 4.85,
        "pecas": [("barra", 232, 261), ("meio", 261, 300), ("ponta", 300, 346)],
        "mascara": "alfa",
        "fundo": [("transparente", 226, 346)],
    },
    # o vaso da ponte: a folhagem de cima e as folhas de baixo; atrás, a barra do parapeito e o céu
    "planta_ponte": {
        "caixa": (846, 526, 990, 641),
        "celula": 4.55,
        # as últimas linhas (pé das folhas, na boca do vaso) ficam presas
        "pecas": [("copa", 526, 592), ("folhas", 592, 622)],
        "mascara": "diferenca",
        # a barra inteira, com a franja de cima e a de baixo (senão a franja andaria com a planta)
        "fundo": [("transparente", 526, 576), ("interpolar", 576, 600, (846, 854), (963, 972)),
                  ("transparente", 600, 641)],
        # os dois pilares do parapeito (o da esquerda e o da direita, com a ponta da barra) e o
        # contorno de cima da barra logo à direita da folha amarela
        "tirar": [(846, 598, 853, 641), (973, 560, 990, 641), (956, 576, 973, 581)],
    },
    # a planta alta ao lado do computador (no terraço da torre): a copa e o par de folhas de baixo
    "planta_varanda": {
        "caixa": (1196, 100, 1336, 236),
        "celula": 4.05,
        "pecas": [("copa", 100, 196), ("folhas", 196, 236)],
        "mascara": "cor",
        # o caule (verde-escuro, entre as folhas) vai junto com a faixa em que está
        "caule": (1262, 120, 1280, 236),
        "fundo": [("esticar", 100, 236)],
    },
}

LIMIAR_DIF = 14.0  # "diferenca": distância (RGB pré-multiplicado, máx. por canal) que já é peça
ILHA_MAX = 80  # px: pedaço solto menor que isso numa faixa vai com a faixa de cima (ver ``ilhas``)
AREA_MIN = 6  # componentes menores que isso (px) não são peça (ruído da redução da arte)


def _pre(a: np.ndarray) -> np.ndarray:
    """RGBA uint8 → RGB pré-multiplicado (float)."""
    return a[..., :3].astype(np.float32) * (a[..., 3:4].astype(np.float32) / 255.0)


def _limpar(m: np.ndarray, area_min: int = AREA_MIN) -> np.ndarray:
    rot, n = ndimage.label(m, structure=np.ones((3, 3)))
    if n == 0:
        return m
    area = ndimage.sum_labels(np.ones_like(rot), rot, index=np.arange(n + 1))
    keep = area >= area_min
    keep[0] = False
    return keep[rot]


def _faixas(obj: dict, h: int, y0: int) -> np.ndarray:
    """Rótulo de peça por linha da caixa (0 fora das faixas)."""
    lab = np.zeros(h, np.uint8)
    for i, (_nome, a, b) in enumerate(obj["pecas"], start=1):
        lab[max(0, a - y0):max(0, b - y0)] = i
    return lab


def mascara_alfa(arte: np.ndarray) -> np.ndarray:
    """Tudo o que tem alfa ligado ao corpo opaco (a franja de 1 px da redução vai junto)."""
    a = arte[..., 3]
    corpo = _limpar(a > 128, 20)
    perto = ndimage.binary_dilation(corpo, iterations=2)
    return (a > 0) & perto


def mascara_cor(arte: np.ndarray, caule: tuple | None = None) -> np.ndarray:
    """Folha (verde / verde-azulado), o contorno escuro colado nela e a franja de 1 px (a mistura da
    borda com o fundo vai junto com a peça: parada ali, viraria um fantasma do contorno)."""
    rgb = arte[..., :3].astype(np.int16)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    opaco = arte[..., 3] > 0
    lum = rgb.max(-1)
    folha = opaco & (g > r + 6) & (g + 14 >= b) & (lum > 40)
    folha = _limpar(folha, 10)
    # contorno: escuro e não roxo (o fundo da estante é roxo-escuro: R > G), colado na folha
    escuro = opaco & (lum < 56) & (g + 2 >= r) & (b - g < 24)
    perto = ndimage.binary_dilation(folha, iterations=3)
    m = folha | (escuro & perto)
    # buracos de 1–2 px dentro da folha (pixel de cor intermediária) entram
    m = ndimage.binary_closing(m, structure=np.ones((3, 3)), iterations=1) & opaco
    if caule is not None:  # caule: verde-escuro (G >= R), a tábua atrás é marrom (R > G)
        cx0, cy0, cx1, cy1 = caule
        c = np.zeros_like(m)
        c[cy0:cy1, cx0:cx1] = True
        m |= c & opaco & (g + 2 >= r) & (lum < 110)
    m = _limpar(m, 10)
    return ndimage.binary_dilation(m, iterations=1) & opaco


def _trechos(row: np.ndarray) -> list[tuple[int, int]]:
    """Trechos [a, b) de True numa linha."""
    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
    return list(zip(np.nonzero(d == 1)[0].tolist(), np.nonzero(d == -1)[0].tolist(), strict=True))


def fundo_faixa(arte: np.ndarray, m: np.ndarray, plate: np.ndarray, faixa: tuple, y0: int, x0: int,
                cel: int) -> None:
    modo, a, b = faixa[:3]
    ys = range(max(0, a - y0), min(arte.shape[0], b - y0))
    if modo == "transparente":
        for y in ys:
            plate[y][m[y]] = 0
        return
    if modo == "interpolar":
        (la, lb), (ra, rb) = faixa[3], faixa[4]
        for y in ys:
            cl = arte[y, la - x0:lb - x0].astype(np.float32).mean(0)  # cor média da amostra
            cl[3] = arte[y, la - x0:lb - x0, 3].max()  # alfa: o da barra (a amostra pega a franja)
            cr = arte[y, ra - x0:rb - x0].astype(np.float32).mean(0)
            cr[3] = arte[y, ra - x0:rb - x0, 3].max()
            xs = np.nonzero(m[y])[0]
            if len(xs) == 0:
                continue
            t = (xs - (lb - x0)) / max(1.0, (ra - x0) - (lb - x0))
            t = np.clip(t, 0.0, 1.0)[:, None]
            cor = cl * (1 - t) + cr * t
            # alfa: o dos vizinhos visíveis de cada trecho (a borda de cima da barra é meio
            # transparente na arte só em alguns lugares; o trecho escondido segue os vizinhos dele)
            for a, b in _trechos(m[y]):
                if a > 0 and b < m.shape[1] and not m[y, a - 1] and not m[y, b]:
                    tt = (np.arange(a, b) - (a - 1)) / (b - (a - 1))
                    sel = np.searchsorted(xs, np.arange(a, b))
                    cor[sel, 3] = arte[y, a - 1, 3] * (1 - tt) + arte[y, b, 3] * tt
            plate[y, xs] = np.round(cor).astype(np.uint8)
        return
    if modo == "esticar":
        # cada trecho escondido: a metade esquerda com o pixel visível logo à esquerda, a direita com o
        # da direita (cor chapada, como o pixel art pinta uma tábua ou uma parede; sem listras nem
        # degradê). O vento só empurra para a direita: o que aparece é sempre a borda esquerda.
        w = arte.shape[1]
        for y in ys:
            row = m[y]
            x = 0
            while x < w:
                if not row[x]:
                    x += 1
                    continue
                ini = x
                while x < w and row[x]:
                    x += 1
                fim = x
                meio = ini + max(2 * cel, (fim - ini) // 2) if ini > 0 else ini
                if fim >= w:
                    meio = fim
                esq = plate[y, ini - 1] if ini > 0 else plate[y, min(w - 1, fim)]
                dire = plate[y, fim] if fim < w else esq
                plate[y, ini:min(meio, fim)] = esq
                plate[y, min(meio, fim):fim] = dire
        return
    if modo == "repetir":
        w = arte.shape[1]
        for y in ys:
            row = m[y]
            x = 0
            while x < w:
                if not row[x]:
                    x += 1
                    continue
                ini = x
                while x < w and row[x]:
                    x += 1
                fim = x  # trecho escondido [ini, fim)
                meio = (ini + fim) / 2
                for xx in range(ini, fim):
                    if (xx < meio and ini > 0) or fim >= w:  # pela esquerda: repete as últimas células
                        src = ini - cel + ((xx - ini) % cel)
                        while src >= 0 and m[y, src] and src < ini:
                            src -= cel
                        src = max(0, src)
                    else:  # pela direita
                        src = fim + ((xx - fim) % cel)
                        src = min(w - 1, src)
                    plate[y, xx] = plate[y, src] if src < ini or src >= fim else arte[y, src]
        return
    raise ValueError(modo)


def preparar(nome: str, obj: dict, frente: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x0, y0, x1, y1 = obj["caixa"]
    arte = frente[y0:y1, x0:x1].copy()
    h, w = arte.shape[:2]
    cel = round(obj["celula"])
    faixa_lab = _faixas(obj, h, y0)
    na_faixa = (faixa_lab > 0)[:, None] & np.ones((1, w), bool)
    plate = arte.copy()
    if obj["mascara"] == "alfa":
        m = mascara_alfa(arte)
    elif obj["mascara"] == "cor":
        cl = obj.get("caule")
        m = mascara_cor(arte, None if cl is None else (cl[0] - x0, cl[1] - y0, cl[2] - x0, cl[3] - y0))
    elif obj["mascara"] == "diferenca":
        # o plate não depende da máscara aqui (transparente / interpolar): pinta a caixa toda e compara
        tudo = np.ones((h, w), bool)
        for f in obj["fundo"]:
            fundo_faixa(arte, tudo, plate, f, y0, x0, cel)
        d = np.abs(_pre(arte) - _pre(plate)).max(-1)
        m = _limpar(d > LIMIAR_DIF)
        m = ndimage.binary_closing(m, structure=np.ones((3, 3))) & (arte[..., 3] > 0)
        # a franja (1 px, qualquer diferença) e, até 3 px da peça, o que ainda difere do plate (pontinhos
        # da borda macia, a sombra escura da folha sobre a barra): parados ali, sobrariam quando ela anda
        m |= ndimage.binary_dilation(m, iterations=1) & (d > 3)
        m |= ndimage.binary_dilation(m, iterations=3) & (d > 6)
        plate = arte.copy()
    else:
        raise ValueError(obj["mascara"])
    for (ax, ay, bx, by) in obj.get("tirar", ()):
        m[max(0, ay - y0):by - y0, max(0, ax - x0):bx - x0] = False
    for (ax, ay, bx, by) in obj.get("por", ()):
        sub = arte[max(0, ay - y0):by - y0, max(0, ax - x0):bx - x0, 3] > 0
        m[max(0, ay - y0):by - y0, max(0, ax - x0):bx - x0] |= sub
    for (ax, ay, bx, by) in obj.get("parado", ()):
        m[max(0, ay - y0):by - y0, max(0, ax - x0):bx - x0] = False
    m &= na_faixa
    for f in obj["fundo"]:
        fundo_faixa(arte, m, plate, f, y0, x0, cel)
    lab = np.where(m, faixa_lab[:, None], 0).astype(np.uint8)
    return arte, plate, ilhas(lab)


def ilhas(lab: np.ndarray) -> np.ndarray:
    """Pedaço solto de uma faixa (separado do corpo dela, ex.: o fim das caudas laterais do estandarte
    numa faixa de baixo) vai com a faixa de cima em que encosta: sozinho, ele andaria descolado."""
    lab = lab.copy()
    for i in range(2, int(lab.max()) + 1):
        rot, n = ndimage.label(lab == i, structure=np.ones((3, 3)))
        if n < 2:
            continue
        area = ndimage.sum_labels(np.ones_like(rot), rot, index=np.arange(1, n + 1))
        maior = 1 + int(np.argmax(area))
        for c in range(1, n + 1):
            if c == maior or area[c - 1] >= ILHA_MAX:  # folha inteira do outro lado é peça, não ilha
                continue
            comp = rot == c
            viz = lab[ndimage.binary_dilation(comp, structure=np.ones((3, 3))) & ~comp]
            cima = [v for v in viz if 0 < v < i]
            if cima:
                lab[comp] = max(cima)
    return lab


CORES_ROT = [(0, 0, 0), (255, 80, 80), (80, 220, 255), (255, 220, 60), (120, 255, 120)]


def previa(arte: np.ndarray, plate: np.ndarray, lab: np.ndarray, k: int = 4) -> Image.Image:
    def sobre(a: np.ndarray, cor=(255, 0, 255)) -> Image.Image:
        im = Image.new("RGBA", (a.shape[1], a.shape[0]), (*cor, 255))
        im.alpha_composite(Image.fromarray(a, "RGBA"))
        return im.convert("RGB")

    base = np.asarray(sobre(arte)).copy()
    mk = base.copy()
    mk[lab > 0] = (mk[lab > 0] * 0.35 + np.array([255, 40, 40]) * 0.65).astype(np.uint8)
    rot = np.zeros_like(base)
    for i, c in enumerate(CORES_ROT):
        rot[lab == i] = c
    rot[lab == 0] = (base[lab == 0] * 0.3).astype(np.uint8)
    pl = np.asarray(sobre(plate))
    h, w = lab.shape
    out = Image.new("RGB", (w * 4 * k + 30, h * k), (20, 20, 20))
    for i, a in enumerate((base, mk, rot, pl)):
        out.paste(Image.fromarray(a).resize((w * k, h * k), Image.NEAREST), (i * (w * k + 10), 0))
    return out


def main(argv: list[str]) -> int:
    frente = np.asarray(Image.open(FRENTE).convert("RGBA"))
    OUT.mkdir(parents=True, exist_ok=True)
    prev = Path(argv[1]) if len(argv) > 1 else None
    if prev:
        prev.mkdir(parents=True, exist_ok=True)
    meta = {}
    for nome, obj in OBJETOS.items():
        arte, plate, lab = preparar(nome, obj, frente)
        Image.fromarray(plate, "RGBA").save(OUT / f"{nome}_fundo.png", optimize=True)
        Image.fromarray(lab, "L").save(OUT / f"{nome}_pecas.png", optimize=True)
        meta[nome] = {"caixa": list(obj["caixa"]), "celula": obj["celula"],
                      "pecas": [p[0] for p in obj["pecas"]]}
        n = [int((lab == i).sum()) for i in range(1, len(obj["pecas"]) + 1)]
        pecas = dict(zip(meta[nome]["pecas"], n, strict=True))
        print(f"{nome}: caixa {obj['caixa']} célula {obj['celula']} peças {pecas}")
        if prev:
            previa(arte, plate, lab).save(prev / f"preparar_{nome}.png")
    (OUT / "vento.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

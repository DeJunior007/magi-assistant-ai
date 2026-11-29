"""E0 do santuário em peças: mede nas camadas o que a tabela das peças precisa e desenha a prévia.

    .venv/bin/python -I hud/tools/santuario_pecas_medir.py [--previa scratch/santuario-pecas/e0/caixas.png]

Lê ``hud/images/santuario/{ambiente,molduras}.webp`` (QHD, 1:1, o ambiente não tem grade de célula) e
imprime o que vai para ``hud/wired/santuario_pecas_medidas.py``, medido pelos pixels:

- **aberturas**: os componentes de alfa 0 do ambiente com ≥ 5000 px (onde o céu aparece);
- **degraus da escada**: as faixas claras (luminância média > 45) entre os trilhos, de y 600 ao pé; o
  degrau é a 1ª linha da faixa (onde o pé apoia); faixas com pico < 70 (a borda da viga, o chão) ficam fora;
- **piso de baixo**: a fração de tábua laranja por linha em ``LIMITES["baixo"]``; a borda da frente é a
  última linha com ≥ 50%; o x das tábuas na linha 990;
- **guarda-corpos**: o topo é a 1ª linha opaca (≥ 90% em x 940–1800) abaixo da abertura; a base do de cima
  é o fim dos vãos entre as grades;
- **pé do quiosque**: a última linha com base escura (luminância < 45) em x 1640–1735;
- **correntes**: os componentes opacos pendurados na abertura de cima em x 1040–1497 (entre a lanterna
  da esquerda e a de cima-dir);
- **gancho das lanternas**: nas duas de cima, subindo pelo alfa a partir do vidro, a 1ª linha em que a
  janela de 81 px em volta da haste fica toda opaca (a viga do teto); nas quatro sobre parede/viga o alfa não
  ajuda, e o gancho foi lido na prévia ampliada ×3 (``GANCHOS_LIDOS``);
- **vasos**: o fundo do vaso (a última linha com ≥ 30% de terracota no terço central, abaixo do pé,
  atravessando até 8 linhas sem ela: as faixas escuras do vaso). A máscara vaza no corrimão e nas tábuas:
  o ``VASO_FUNDO`` do arquivo é o lido na prévia ×3 (esta medida é a referência de cima);
- **vasinhos, sakura, trepadeiras, escada lateral**: componentes de cor (verde, rosa, madeira quente);
- **zona visível**: o ambiente que pode aparecer fora das molduras (α < 230), dilatado pela folga do
  parallax (``FOLGA_PARALLAX``).

A mão dela no quiosque (``MAOS_PC``) foi medida no quadro ``costas2:digitando`` (pele clara em volta do
terminal, ``santuario_condessa_check.Cena``): esq. 1615–1630 × 838–849, dir. 1744–1776 × 825–854.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import santuario_pontos as sp  # noqa: E402

CAMADAS = RAIZ / "hud/images/santuario"
OPACO = 230
#: lidos na prévia ampliada ×3 (a haste encontra a viga ou o suporte da parede); ± 3 px
GANCHOS_LIDOS = {
    "poste-esq": (823, 614),
    "poste-meio": (1508, 614),
    "poste-dir": (1832, 616),
    "parede-dir": (2037, 628),
}


def carregar() -> tuple[np.ndarray, np.ndarray]:
    amb = np.asarray(Image.open(CAMADAS / "ambiente.webp").convert("RGBA")).astype(np.int32)
    mold = np.asarray(Image.open(CAMADAS / "molduras.webp").convert("RGBA")).astype(np.int32)
    return amb, mold


def _lum(a: np.ndarray) -> np.ndarray:
    return (a[..., 0] * 299 + a[..., 1] * 587 + a[..., 2] * 114) // 1000


def _bbox(m: np.ndarray, x0: int = 0, y0: int = 0, minimo: int = 1):
    lab, n = nd.label(m)
    if n == 0:
        return None
    tam = nd.sum(m, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, t in enumerate(tam) if t >= minimo])
    ys, xs = np.nonzero(keep)
    if len(xs) == 0:
        return None
    return (
        int(xs.min() + x0),
        int(ys.min() + y0),
        int(xs.max() - xs.min() + 1),
        int(ys.max() - ys.min() + 1),
    )


def aberturas(A: np.ndarray) -> list[tuple]:
    lab, n = nd.label(A == 0)
    out = []
    for i, s in enumerate(nd.find_objects(lab)):
        if (lab[s] == i + 1).sum() >= 5000:
            out.append((s[1].start, s[0].start, s[1].stop - s[1].start, s[0].stop - s[0].start))
    return sorted(out, key=lambda c: (c[1], c[0]))


def degraus(L: np.ndarray) -> tuple[int, ...]:
    (_, t0), (t1, _) = sp.ESCADA_TRILHOS
    perfil = L[:, t0 + 4 : t1 - 4].mean(1)
    out, y = [], 600
    while y < sp.ESCADA_PE - 8:
        if perfil[y] > 45 and perfil[y + 1] > 45:
            fim = y
            while perfil[fim + 1] > 45:
                fim += 1
            pico = perfil[y : fim + 1].max()
            if pico >= 70:  # degrau de verdade (a borda da viga e o chão ficam < 70)
                if out and y - out[-1][1] <= 6:  # duas faixas coladas: fica a mais clara
                    if pico > out[-1][2]:
                        out[-1] = (y, fim, pico)
                else:
                    out.append((y, fim, pico))
            y = fim
        y += 1
    return tuple(int(d[0]) for d in out)


def piso_baixo(a: np.ndarray) -> dict:
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    tab = (R > 120) & (R > B + 20) & (G > 50)
    x0, x1 = sp.LIMITES["baixo"]
    frac = tab[:, x0:x1].mean(1)
    frente = max(y for y in range(940, 1040) if frac[y] >= 0.5)
    linha = nd.binary_closing(tab[990], iterations=6)
    lab, n = nd.label(linha)
    maior = lab == (int(np.argmax(nd.sum(linha, lab, range(1, n + 1)))) + 1)
    xs = np.nonzero(maior)[0]
    return {"frente": int(frente), "x": (int(xs.min()), int(xs.max()))}


def guarda_corpos(A: np.ndarray, ab: list[tuple]) -> dict:
    cima = next(c for c in ab if c[1] < 300)
    baixo_fim = max(c[1] + c[3] for c in ab if c[1] > 600)
    opaco = (A[:, 940:1800] == 255).mean(1)
    topo_cima = next(y for y in range(cima[1] + cima[3] - 1, 600) if opaco[y] >= 0.9)
    vaos = A[topo_cima:600, 940:1800] == 0
    base_cima = topo_cima + int(np.nonzero(vaos.any(1))[0].max()) + 1
    topo_baixo = next(y for y in range(baixo_fim - 1, 1000) if opaco[y] >= 0.9)
    return {"cima": (topo_cima, base_cima), "baixo_topo": topo_baixo}


def quiosque_pe(L: np.ndarray) -> int:
    escuro = (L[:, 1640:1735] < 45).mean(1)
    return int(max(y for y in range(940, 1010) if escuro[y] >= 0.3))


def correntes(A: np.ndarray, ab: list[tuple]) -> list[tuple]:
    cima = next(c for c in ab if c[1] < 300)
    y0, x0, x1 = cima[1], 1040, 1497
    m = A[y0 : y0 + 170, x0:x1] > 0
    lab, n = nd.label(m)
    out = []
    for i, s in enumerate(nd.find_objects(lab)):
        if s[0].start <= 2 and (lab[s] == i + 1).sum() >= 30:  # penduradas: tocam o teto
            out.append((s[1].start + x0, s[0].start + y0, s[1].stop - s[1].start, s[0].stop - s[0].start))
    return sorted(out)


def ganchos(A: np.ndarray) -> dict[str, tuple[int, int]]:
    out = dict(GANCHOS_LIDOS)
    for nome in ("cima-esq", "cima-dir"):
        vx, vy, vw, _ = sp.LANTERNAS[nome]["vidro"]
        cx = vx + vw // 2
        for y in range(vy - 1, 100, -1):
            if (A[y, cx - 40 : cx + 41] > 0).all():  # a viga do teto: a janela de 81 px toda opaca
                out[nome] = (cx, y + 1)
                break
    return {n: out[n] for n in sp.LANTERNAS}


def fundo_vasos(a: np.ndarray) -> dict[str, int]:
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    terra = (R > 90) & (R - G > 30) & (R - B > 5)
    out = {}
    for nome, v in sp.VASOS.items():
        fx, _, fw, _ = v["folhas"]
        px, py = v["pe"]
        c0, c1 = px - fw // 6, px + fw // 6
        y = py
        for yy in range(py + 1, py + 80):
            if terra[yy, c0:c1].mean() >= 0.3:
                y = yy
            elif yy - y > 8:  # 8 linhas sem terracota (as faixas escuras do vaso passam)
                break
        out[nome] = int(y)
    return out


def verde(a: np.ndarray) -> np.ndarray:
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return ((G > R + 8) & (B < G + 30) & (G > 30)) & (a[..., 3] > 0)


def vasinhos(a: np.ndarray) -> list[tuple]:
    v = verde(a)
    out = []
    for x0, y0, x1, y1 in ((775, 470, 880, 550), (1848, 480, 1890, 550)):
        out.append(_bbox(nd.binary_opening(v[y0:y1, x0:x1]), x0, y0, minimo=10))
    return out


def sakura(a: np.ndarray) -> tuple:
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    x0, y0, x1, y1 = 600, 100, 1010, 340
    rosa = (R > 150) & (B > 100) & (R > G + 50)
    return _bbox(nd.binary_opening(rosa[y0:y1, x0:x1]), x0, y0, minimo=20)


def trepadeiras(a: np.ndarray, zona: np.ndarray) -> tuple:
    return _bbox(nd.binary_opening(verde(a) & zona), minimo=40)


def escada_lateral(a: np.ndarray) -> tuple:
    R, B = a[..., 0], a[..., 2]
    x0, y0, x1, y1 = 2280, 450, 2470, 1200
    madeira = (R > 110) & (R > B + 15)
    m = nd.binary_closing(madeira[y0:y1, x0:x1], iterations=3)
    lab, n = nd.label(m)
    tam = nd.sum(m, lab, range(1, n + 1))
    keep = lab == (int(np.argmax(tam)) + 1)
    return _bbox(keep, x0, y0)


def zona_visivel(mold: np.ndarray) -> np.ndarray:
    """O ambiente que pode aparecer: α < 230 nas molduras, deslocado por todo o parallax."""
    vis = mold[..., 3] < OPACO
    f = sp.FOLGA_PARALLAX
    est = np.ones((f["+y"] + f["-y"] + 1, f["+x"] + f["-x"] + 1), bool)
    return nd.binary_dilation(vis, structure=est, origin=((f["-y"] - f["+y"]) // 2, 0))


def medir() -> dict:
    amb, mold = carregar()
    A, L = amb[..., 3], _lum(amb)
    ab = aberturas(A)
    zona = zona_visivel(mold)
    return {
        "aberturas": ab,
        "degraus": degraus(L),
        "piso_baixo": piso_baixo(amb),
        "guarda_corpos": guarda_corpos(A, ab),
        "quiosque_pe": quiosque_pe(L),
        "correntes": correntes(A, ab),
        "ganchos": ganchos(A),
        "fundo_vasos": fundo_vasos(amb),
        "vasinhos": vasinhos(amb),
        "sakura": sakura(amb),
        "trepadeiras": trepadeiras(amb, zona),
        "escada_lateral": escada_lateral(amb),
        "zona_visivel": _bbox(zona),
    }


# ---------------------------------------------------------------- prévia

CORES = {"atras": (0, 230, 255), "frente": (255, 200, 0), "molduras": (255, 80, 200)}


def previa(saida: Path) -> None:
    from wired import santuario_pecas as pc

    D = CAMADAS
    img = Image.open(D / "ceu.webp").convert("RGBA")
    img.alpha_composite(Image.open(D / "ambiente.webp").convert("RGBA"))
    img.alpha_composite(Image.open(D / "molduras.webp").convert("RGBA"))
    img = Image.blend(img, Image.new("RGBA", img.size, (0, 0, 0, 255)), 0.35)
    d = ImageDraw.Draw(img)
    for p in pc.PECAS + pc.PECAS_MOLDURAS:
        if p.nome in ("paredes", "trepadeiras", "musgo"):
            continue  # a tela inteira: só poluiria
        cor = CORES[p.plano]
        x, y, w, h = p.caixa
        d.rectangle((x, y, x + w - 1, y + h - 1), outline=cor + (255,), width=2)
        d.text((x + 3, y + 2), f"{p.ordem} {p.nome}", fill=cor + (255,))
        for a in p.ancoras:
            _ancora(d, a)
    saida.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(saida)
    for p in pc.PECAS:
        if p.nome in ("lanterna-cima-esq", "escada", "quiosque", "vaso-baixo-dir"):
            x, y, w, h = p.caixa
            m = 30
            rec = img.crop((x - m, y - m, x + w + m, y + h + m))
            k = max(1, min(3, 500 // max(rec.size)))
            rec.resize((rec.width * k, rec.height * k), Image.NEAREST).convert("RGB").save(
                saida.with_name(f"{saida.stem}-{p.nome}.png")
            )


def _ancora(d: ImageDraw.ImageDraw, a) -> None:
    cor = (255, 60, 60, 255)
    if a.tipo == "ponto":
        x, y = a.valor
        d.line((x - 6, y, x + 6, y), fill=cor, width=2)
        d.line((x, y - 6, x, y + 6), fill=cor, width=2)
    elif a.tipo == "linha_y":
        y, x0, x1 = a.valor
        d.line((x0, y, x1, y), fill=cor, width=1)
    elif a.tipo == "linha_x":
        x, y0, y1 = a.valor
        d.line((x, y0, x, y1), fill=cor, width=1)
    elif a.tipo == "caixa":
        x, y, w, h = a.valor
        d.rectangle((x, y, x + w - 1, y + h - 1), outline=(255, 255, 255, 255), width=1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--previa", type=Path, help="grava as caixas e âncoras sobre o quarto")
    ap.add_argument("--sem-medir", action="store_true")
    args = ap.parse_args()
    if not args.sem_medir:
        for k, v in medir().items():
            print(f"{k} = {v}")
    if args.previa:
        previa(args.previa)
        print("prévia:", args.previa)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

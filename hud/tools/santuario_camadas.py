"""Gera as camadas do santuário do HUD (SDD specs/santuario, T1).

Uso (as artes do Pedro ficam fora do repositório; o script só lê):

    .venv/bin/python hud/tools/santuario_camadas.py [--fonte DIR] [--papel-saida PAPEL.png]

- Entrada: ``DIR/{1-ceu,2-ambiente,3-molduras}.png`` (RGBA, 2560×1440, já no tamanho do monitor DP-1),
  feitas por ``condessa-pet/pixel-art/santuario_camadas.py``. Padrão de ``DIR``:
  ``~/Documentos/condessa-pet/pixel-art/fonte/santuario/camadas``.
- O recorte do ambiente é refeito por ``santuario_recortes.py`` a partir de
  ``DIR/../02-ambiente.jpg`` (a arte inteira, antes da máscara).
- Saída: ``hud/images/santuario/{ceu,ambiente,molduras}.webp`` (webp sem perdas, com o alfa, 2560×1440).
- Nas molduras o **papel preso no card da rádio sai**: o miolo do papel (sem a borda e sem os pregos)
  vira papel liso no tom do próprio papel (um plano ajustado às bordas, com um ruído leve em blocos
  tirado delas). O desenho do papel é de terceiros e nunca entra no repo.
- ``--papel-saida PAPEL.png``: grava o recorte ORIGINAL do papel (RGBA) nesse caminho e a posição
  dele em QHD em ``papel.json`` ao lado (``x, y, w, h``). O HUD cola esse recorte por cima das
  molduras se ele existir (``santuario.py``: ``MAGI_SANTUARIO_DIR`` ou ``~/.local/share/magi/santuario/``).
  Sem o argumento nada é gravado. Nunca aponte para dentro do repo.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage, stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud" / "tools"))

import santuario_recortes as recortes  # noqa: E402

SAIDA = ROOT / "hud" / "images" / "santuario"
FONTE = Path.home() / "Documentos" / "condessa-pet" / "pixel-art" / "fonte" / "santuario" / "camadas"
QHD = (2560, 1440)
MESTRE = (2752, 1536)  # quadro-mestre da arte
PAPEL_RADIO = (698, 902, 2466, 2692)  # y0, y1, x0, x1 do papel (com os pregos) no quadro-mestre
CAMADAS = (
    ("1-ceu.png", "ceu.webp"),
    ("2-ambiente.png", "ambiente.webp"),
    ("3-molduras.png", "molduras.webp"),
)

CLARO = 100  # luminância acima da qual o pixel é papel (a madeira do card fica abaixo de ~80)
BORDA = 7  # px do papel que ficam como estão (contorno e realce da borda)
FORA = 6  # px para fora da folha remendados onde o desenho passa da borda
CONTORNO = 1  # px da beira da folha que nunca mudam (a transição para o contorno escuro)
ESCURO = 14  # níveis abaixo do tom do papel a partir dos quais o pixel do anel é desenho
PREGO = 17  # raio (px) em volta de cada canto do papel que fica como está (o prego)
BLOCO = 5  # lado (px) dos blocos do ruído: segue a célula da arte, não pixel a pixel
RUIDO_MAX = 3.0  # desvio máximo do ruído (níveis de 0–255)


def papel_qhd() -> tuple[int, int, int, int]:
    """Retângulo do papel em QHD: (x, y, w, h), arredondado para fora."""
    y0, y1, x0, x1 = PAPEL_RADIO
    k = QHD[0] / MESTRE[0]
    x, y = math.floor(x0 * k), math.floor(y0 * k)
    return x, y, math.ceil(x1 * k) - x, math.ceil(y1 * k) - y


def mascara_papel(rgb: np.ndarray) -> tuple[np.ndarray, dict]:
    """A folha inteira (com o desenho) dentro do recorte: o quadrilátero das quatro bordas do claro.

    Cada borda é uma reta ajustada por Theil–Sen (mediana) aos extremos do claro em cada linha ou
    coluna: o desenho escuro chega nas bordas (o cabelo em cima, os ombros embaixo) e esses extremos
    são minoria, então ficam de fora do ajuste. Devolve também as retas de cima e de baixo e as
    colunas em que o claro não chega na reta (onde o desenho cruza a borda)."""
    claro = rgb.mean(-1) > CLARO
    claro = ndimage.binary_opening(claro, iterations=1)
    rot, n = ndimage.label(claro)
    if n == 0:
        raise SystemExit("papel da rádio não encontrado")
    areas = ndimage.sum(claro, rot, range(1, n + 1))
    claro = rot == 1 + int(np.argmax(areas))
    linhas = np.flatnonzero(claro.any(1))
    colunas = np.flatnonzero(claro.any(0))
    esq = [np.flatnonzero(claro[y])[0] for y in linhas]
    dir_ = [np.flatnonzero(claro[y])[-1] for y in linhas]
    topo = [np.flatnonzero(claro[:, x])[0] for x in colunas]
    base = [np.flatnonzero(claro[:, x])[-1] for x in colunas]
    yy, xx = np.mgrid[: claro.shape[0], : claro.shape[1]]

    def reta(t, v):
        inc, ori, *_ = stats.theilslopes(v, t)
        return ori, inc

    (e0, e1), (d0, d1) = reta(linhas, esq), reta(linhas, dir_)
    (t0, t1), (b0, b1) = reta(colunas, topo), reta(colunas, base)
    folha = ((xx >= e0 + e1 * yy) & (xx <= d0 + d1 * yy)
             & (yy >= t0 + t1 * xx) & (yy <= b0 + b1 * xx))
    sujas_topo = colunas[np.asarray(topo) - (t0 + t1 * colunas) > 2]
    sujas_base = colunas[(b0 + b1 * colunas) - np.asarray(base) > 2]
    return folha, {"topo": (t0, t1, sujas_topo, -1), "base": (b0, b1, sujas_base, 1)}


def remendar_bordas(out: np.ndarray, bordas: dict, x0: float, x1: float) -> None:
    """Onde o desenho cruza a borda de cima ou de baixo (e passa um pouco para fora da folha), a
    faixa da borda (``FORA`` px para fora até ``BORDA`` para dentro) é copiada da coluna limpa mais
    próxima, deslocada pela reta. Só entre ``x0`` e ``x1`` (fora dos pregos)."""
    h = out.shape[0]
    for r0, r1, sujas, lado in bordas.values():
        sujas = sujas[(sujas >= x0) & (sujas <= x1)]
        if not len(sujas):
            continue
        suja = np.zeros(out.shape[1], bool)
        suja[sujas] = True
        # logo dentro da folha a borda é o realce claro do papel: a coluna com escuro ali (um traço do
        # desenho que cruza a borda) também é suja
        lum = out[..., :3].astype(np.float64).mean(-1)
        cols = np.arange(int(np.ceil(x0)), int(x1) + 1)
        for d in range(2, 6):
            ys = np.clip(np.rint(r0 + r1 * cols).astype(int) - lado * d, 0, h - 1)
            suja[cols[lum[ys, cols] < CLARO]] = True
        suja = ndimage.binary_dilation(suja, iterations=3)
        limpas = np.flatnonzero(~suja)
        limpas = limpas[(limpas >= x0) & (limpas <= x1)]
        for x in np.flatnonzero(suja):
            if not (x0 <= x <= x1) or not len(limpas):
                continue
            fonte = limpas[np.argmin(np.abs(limpas - x))]
            for d in range(-BORDA, FORA + 1):
                y = round(r0 + r1 * x) + lado * d
                yf = round(r0 + r1 * fonte) + lado * d
                if 0 <= y < h and 0 <= yf < h:
                    out[y, x] = out[yf, fonte]


def alisar_papel(rgba: np.ndarray) -> np.ndarray:
    """Devolve o recorte do papel com o miolo liso (o desenho sai; borda e pregos ficam)."""
    out = rgba.copy()
    rgb = rgba[..., :3].astype(np.float64)
    folha, bordas = mascara_papel(rgb)
    miolo = ndimage.binary_erosion(folha, iterations=BORDA)
    ys, xs = np.nonzero(folha)
    yy, xx = np.mgrid[: folha.shape[0], : folha.shape[1]]
    pregos = np.zeros_like(folha)
    for cy in (ys.min(), ys.max()):
        for cx in (xs.min(), xs.max()):
            pregos |= (yy - cy) ** 2 + (xx - cx) ** 2 <= PREGO**2
    alvo = miolo & ~pregos
    # tom: plano (a + b·x + c·y) ajustado ao papel claro do anel da borda, por canal; o anel com o
    # desenho (escuro) e os pregos ficam de fora do ajuste
    anel = ndimage.binary_erosion(folha, iterations=2) & ~miolo & ~pregos
    lum = rgb.mean(-1)
    amostra = anel & (lum > np.percentile(lum[anel], 25))
    a = np.column_stack([np.ones(amostra.sum()), xx[amostra], yy[amostra]])
    tom = np.empty_like(rgb)
    resid = []
    for c in range(3):
        coef, *_ = np.linalg.lstsq(a, rgb[..., c][amostra], rcond=None)
        tom[..., c] = coef[0] + coef[1] * xx + coef[2] * yy
        resid.append(rgb[..., c][amostra] - a @ coef)
    # ruído leve em blocos (BLOCO px), com o desvio da textura do anel (limitado a RUIDO_MAX)
    desvio = min(RUIDO_MAX, float(np.std(np.mean(resid, axis=0))))
    rng = np.random.default_rng(2026_11_27)
    bh, bw = -(-folha.shape[0] // BLOCO), -(-folha.shape[1] // BLOCO)
    ruido = rng.normal(0.0, desvio, (bh, bw)).repeat(BLOCO, 0).repeat(BLOCO, 1)
    ruido = ruido[: folha.shape[0], : folha.shape[1]]
    liso = np.clip(np.rint(tom + ruido[..., None]), 0, 255).astype(np.uint8)
    # no anel da borda (fora o contorno e os pregos) o que for bem mais escuro que o papel é desenho
    contorno = ndimage.binary_erosion(folha, iterations=CONTORNO)
    escuro = lum < tom.mean(-1) - ESCURO
    alvo |= contorno & ~pregos & ndimage.binary_dilation(escuro & contorno, iterations=1)
    remendar_bordas(out, bordas, xs.min() + PREGO, xs.max() - PREGO)
    out[..., :3][alvo] = liso[alvo]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fonte", type=Path, default=FONTE, help="pasta com 1-ceu/2-ambiente/3-molduras.png")
    ap.add_argument("--saida", type=Path, default=SAIDA, help="pasta dos webp (padrão: hud/images/santuario)")
    ap.add_argument("--papel-saida", type=Path, default=None,
                    help="grava aqui o papel ORIGINAL da rádio (PNG) e papel.json ao lado; nunca no repo")
    args = ap.parse_args(argv)

    papel_dest = args.papel_saida.expanduser().resolve() if args.papel_saida else None
    if papel_dest is not None and papel_dest.is_relative_to(ROOT):
        raise SystemExit("o papel da rádio é arte de terceiros: não grave dentro do repo")

    args.saida.mkdir(parents=True, exist_ok=True)
    x, y, w, h = papel_qhd()
    for origem, destino in CAMADAS:
        img = Image.open(args.fonte / origem).convert("RGBA")
        if img.size != QHD:
            raise SystemExit(f"{origem}: {img.size}, esperado {QHD}")
        if destino == "ambiente.webp":  # a máscara do céu sai torta
            arte = recortes.abrir_arte(args.fonte.parent)
            img = Image.fromarray(recortes.consertar(np.asarray(img), arte), "RGBA")
        if destino == "molduras.webp":
            a = np.asarray(img).copy()
            recorte = a[y:y + h, x:x + w]
            if papel_dest is not None:
                papel_dest.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(recorte.copy(), "RGBA").save(papel_dest)
                (papel_dest.parent / "papel.json").write_text(
                    json.dumps({"x": x, "y": y, "w": w, "h": h}) + "\n", encoding="utf-8")
                print(f"papel original: {papel_dest}")
            a[y:y + h, x:x + w] = alisar_papel(recorte)
            img = Image.fromarray(a, "RGBA")
        out = args.saida / destino
        img.save(out, "WEBP", lossless=True, quality=100, method=6, exact=True)
        print(f"{out.name}: {img.size[0]}×{img.size[1]}, {out.stat().st_size / 1024:.0f} KiB")
    print(f"papel da rádio (QHD): x={x} y={y} w={w} h={h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

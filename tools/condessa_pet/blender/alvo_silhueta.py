"""B1 v5 — máscaras-alvo das fichas neutras (``concepts/condessa-pet/18-*.jpg`` e ``19-*.jpg``).

Roda fora do Blender (Pillow + numpy):

    python3 tools/condessa_pet/blender/alvo_silhueta.py --saida ~/.local/share/magi/condessa-pet/blender/alvo

Método: o contorno escuro do desenho é barreira; o fundo cinza liso (~#D3D5DB, inclusive a sombra
elíptica do chão e as linhas tracejadas, que são mais claras que o contorno) é inundado a partir das
bordas; figura = o que o fundo não alcança. As vistas são os componentes conexos maiores. As linhas-guia
tracejadas (cinza médio nas margens esquerda/direita) dão topo da cabeça, queixo e chão.

Grava ``<saida>/alvo.npz`` (máscaras por vista, recortadas na largura da vista e na altura da imagem)
e ``<saida>/alvo.json`` (linhas-guia, colunas de cada vista, olho de cada vista de cabeça).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[3]
FICHAS = {
    "corpo": (
        REPO / "concepts/condessa-pet/18-neutro-corpo.jpg",
        ("frente", "lado", "costas", "tres_quartos"),
    ),
    "cabeca": (REPO / "concepts/condessa-pet/19-neutro-cabeca.jpg", ("frente", "lado", "tres_quartos")),
}
BARREIRA = 125  # luminância abaixo disto = contorno (o tracejado e a sombra ficam acima)


def luminancia(caminho: Path) -> tuple[np.ndarray, np.ndarray]:
    rgb = np.asarray(Image.open(caminho).convert("RGB"), dtype=np.float32)
    return rgb, rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)


def linhas_guia(lum: np.ndarray) -> list[int]:
    """Linhas tracejadas: linhas com muito cinza médio fora da figura (pega o centro de cada faixa)."""
    margem = np.concatenate([lum[:, :30], lum[:, -30:]], axis=1)
    rows = np.flatnonzero((margem < 185).sum(axis=1) >= 12)
    grupos: list[list[int]] = []
    for r in rows:
        if grupos and r - grupos[-1][-1] <= 3:
            grupos[-1].append(int(r))
        else:
            grupos.append([int(r)])
    return [int(round(np.mean(g))) for g in grupos]


def _filtro(m: np.ndarray, r: int, minimo: bool) -> np.ndarray:
    out = m.copy()
    for eixo in (0, 1):
        acc = out.copy()
        for d in range(1, r + 1):
            for s in (d, -d):
                sh = np.roll(out, s, axis=eixo)
                acc = (acc & sh) if minimo else (acc | sh)
        out = acc
    return out


def abrir(m: np.ndarray, r: int) -> np.ndarray:
    """Abertura morfológica (erosão + dilatação, janela quadrada 2r+1)."""
    return _filtro(_filtro(m, r, True), r, False)


def segmentar(caminho: Path, fechar_em: int | None = None) -> tuple:
    """Figura = o que o fundo não alcança. Na ficha 19 as linhas-guia são apagadas antes (escuras,
    cruzam o pescoço); ``fechar_em`` traça uma barreira nessa linha (o pescoço da 19 não tem contorno
    embaixo)."""
    rgb, lum = luminancia(caminho)
    guias = linhas_guia(lum)
    for g in guias if fechar_em is not None else []:  # só a 19 tem tracejado escuro (1 px) que vira barreira
        lum[g - 1 : g + 2] = np.minimum(lum[g - 3], lum[g + 3])
    if fechar_em is not None:
        lum[fechar_em] = 0
    passa = Image.fromarray(np.where(lum < BARREIRA, 0, 255).astype(np.uint8)).copy()
    h, w = lum.shape
    for semente in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0)):
        if passa.getpixel(semente) == 255:
            ImageDraw.floodfill(passa, semente, 128)
    figura = abrir(np.asarray(passa) != 128, 4)  # tira os traços soltos do tracejado
    if fechar_em is not None:
        figura[fechar_em:] = False
    return rgb, guias, figura


def separar_vistas(figura: np.ndarray, n: int) -> list[np.ndarray]:
    """Componentes conexos (inundação do Pillow), os ``n`` maiores, em ordem de x (cada um imagem inteira)."""
    img = Image.fromarray(np.where(figura, 255, 0).astype(np.uint8)).copy()
    comps = []
    for rotulo in range(1, 250):
        arr = np.asarray(img)
        livres = np.argwhere(arr == 255)
        if not len(livres):
            break
        y, x = livres[0]
        ImageDraw.floodfill(img, (int(x), int(y)), rotulo)
        comps.append(np.asarray(img) == rotulo)
    comps = sorted(comps, key=lambda c: -c.sum())[:n]
    if len(comps) != n:
        raise SystemExit(f"esperava {n} vistas, achei {len(comps)}")
    return sorted(comps, key=lambda c: np.flatnonzero(c.any(axis=0)).mean())


def linha_olho(rgb: np.ndarray, mascara: np.ndarray, topo: int, queixo: int) -> int:
    """Linha dos olhos: linha com mais pixels de íris (marrom escuro saturado) entre topo e queixo."""
    r, b = rgb[..., 0], rgb[..., 2]
    iris = mascara & (r - b > 40) & (r < 190) & (r > 60)
    cont = iris[topo:queixo].sum(axis=1).astype(float)
    cont = np.convolve(cont, np.ones(15) / 15, mode="same")
    return int(topo + np.argmax(cont))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--saida", type=Path, required=True)
    saida = p.parse_args().saida.expanduser()
    saida.mkdir(parents=True, exist_ok=True)
    mascaras, info = {}, {}
    for ficha, (caminho, nomes) in FICHAS.items():
        guias = linhas_guia(luminancia(caminho)[1])
        # cabeça: corta no tracejado da base do pescoço; corpo: rótulos abaixo do chão
        rgb, guias, figura = segmentar(caminho, guias[-2] if ficha == "cabeca" else None)
        figura[max(guias) + 2 :] = False
        info[ficha] = {"arquivo": caminho.name, "guias": guias, "vistas": {}}
        for nome, comp in zip(nomes, separar_vistas(figura, len(nomes)), strict=True):
            xs = np.flatnonzero(comp.any(axis=0))
            x0, x1 = int(xs[0]) - 4, int(xs[-1]) + 5
            m = comp[:, x0:x1]
            ys = np.flatnonzero(m.any(axis=1))
            vi = {"x0": x0, "x1": x1, "topo": int(ys[0]), "base": int(ys[-1])}
            if ficha == "cabeca":
                vi["olho"] = linha_olho(rgb[:, x0:x1], m, guias[0], guias[2])
            mascaras[f"{ficha}_{nome}"] = m
            info[ficha]["vistas"][nome] = vi
            Image.fromarray((m * 255).astype(np.uint8)).save(saida / f"{ficha}_{nome}.png")
    np.savez_compressed(saida / "alvo.npz", **mascaras)
    (saida / "alvo.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()

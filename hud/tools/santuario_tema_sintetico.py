"""Um tema SINTÉTICO do santuário, só para testes e prévias: cinza, listrado, com céus chapados.

    .venv/bin/python hud/tools/santuario_tema_sintetico.py PASTA

Grava ``PASTA/{fundo,cenario,graficos}/*.png`` no formato de entrada da T1 (``santuario_pecas_tema.py``).
Não é arte e não
vai para o HUD: as formas saem do alfa das camadas de hoje, em cinza neutro com listras, e os vidros das
lanternas
apagados. Serve para ver a luz por hora, a troca e a conferência sem depender de arte nova.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import santuario_pecas as pc  # noqa: E402
from wired import santuario_pontos as sp  # noqa: E402

NOME = "teste-sintetico"
LUZ = "#ffb060"
CEUS = {
    "ceu-dia": ((150, 190, 235), (225, 235, 245)),
    "ceu-tarde": ((110, 60, 130), (250, 150, 90)),
    "ceu": ((10, 10, 34), (44, 30, 80)),
}


def _neutro(camada: str, listra: int) -> np.ndarray:
    a = np.asarray(Image.open(pc.PASTA_IMAGENS / f"{camada}.webp").convert("RGBA")).astype(np.float32)
    lum = a[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    lum = 60 + 130 * np.clip(lum / 110, 0, 1)
    ys, xs = np.mgrid[: a.shape[0], : a.shape[1]]
    lum *= np.where(((xs + ys) // listra) % 8 == 0, 0.82, 1.0)
    out = np.zeros(a.shape, np.uint8)
    out[..., :3] = lum[..., None] * np.array([1.0, 0.97, 0.92])
    out[..., 3] = np.where(a[..., 3] >= 128, 255, 0)
    return out


def gravar(pasta: Path) -> Path:
    """As três camadas em ``pasta``."""
    for c in pc.CAMADAS:
        (pasta / c).mkdir(parents=True, exist_ok=True)
    w, h = pc.TELA
    ys, xs = np.mgrid[:h, :w]
    for nome, (cima, baixo) in CEUS.items():
        t = np.clip(ys / 900, 0, 1)[..., None]
        img = np.array(cima) * (1 - t) + np.array(baixo) * t
        predio = ys > 560 + 90 * ((xs // 70 * 37) % 5) / 5  # a mesma silhueta nos três
        img[predio] *= 0.55
        Image.fromarray(img.astype(np.uint8)).convert("RGBA").save(pasta / "fundo" / f"{nome}.png")
    amb = _neutro("ambiente", 40)
    for lt in sp.LANTERNAS.values():
        x, y, vw, vh = lt["vidro"]
        amb[y : y + vh, x : x + vw, :3] = (46, 50, 60)
    Image.fromarray(amb).save(pasta / "cenario" / "estrutura.png")
    for p in pc.PECAS:
        if p.elemento or p.nome in (*pc.ESTRUTURA_COBRE, *pc.OPCIONAIS):
            continue
        x, y, pw, ph = p.caixa
        img = amb[y : y + ph, x : x + pw].copy()
        if p.nome == "correntes":  # saíram do ambiente de hoje, mas um tema ainda pode trazer: barras lisas
            for cx, cy, cw, ch in p.partes:
                meio = cx - x + cw // 2
                img[cy - y : cy - y + ch, meio - 12 : meio + 12] = (120, 116, 110, 255)
        Image.fromarray(img).save(pasta / "cenario" / f"{p.nome}.png")
    mold = _neutro("molduras", 16)
    mold[..., :3] = mold[..., :3] * np.array([0.25, 0.34, 0.42])
    Image.fromarray(mold).save(pasta / "graficos" / "molduras.png")
    return pasta


def instalar(raiz: Path) -> str:
    """O tema pronto em ``raiz/teste-sintetico`` (pela T1, sem a conferência das âncoras). Devolve o nome."""
    sys.path.insert(0, str(RAIZ / "hud" / "tools"))
    import tempfile

    import santuario_pecas_tema as t1

    with tempfile.TemporaryDirectory() as tmp:
        prontas, res = t1.preparar(gravar(Path(tmp)), None)
    for r in res.values():  # um bloco cinza não tem as bordas das âncoras: aqui só interessa a montagem
        r.resultado = "ok"
    t1.gravar(raiz / NOME, NOME, prontas, res, pc.BASE, LUZ, "SINTÉTICO, só para testes")
    return NOME


if __name__ == "__main__":
    print(gravar(Path(sys.argv[1])))

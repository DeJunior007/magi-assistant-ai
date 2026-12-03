"""Tira a placa de madeira da Condessa, e as duas correntes dela, da camada das molduras (2026-12-03).

    .venv/bin/python hud/tools/santuario_sem_placa.py SAIDA.webp [--entrada molduras.webp]

Grava uma **cópia** 1:1. Dentro de ``REGIAO`` tudo abaixo da tira da viga vira transparente (aparecem o céu
e o ambiente); na tira da viga, as colunas em que a corrente descia (``PESCOCOS``) ficam iguais às da
viga ao lado. Fora da região nenhum pixel muda, e isso é conferido no arquivo gravado. Rodar de novo numa
camada já sem a placa não muda nada. As correntes pintadas no ``ambiente.webp`` não são daqui.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HUD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUD))

from wired import santuario  # noqa: E402

REGIAO = (1010, 160, 1516, 350)  # x0, y0, x1, y1 (px QHD, x1 e y1 de fora)
VIGA_FIM = 163  # a tira da viga das molduras acaba na linha 162 (alfa 40)
PESCOCOS = ((1072, 1091), (1426, 1445))  # onde a corrente sai da tira da viga
AO_LADO = 1200  # uma coluna limpa da tira


def tirar(a: np.ndarray) -> np.ndarray:
    """``a`` (RGBA 2560×1440) sem a placa e sem as correntes dela."""
    out = a.copy()
    x0, y0, x1, y1 = REGIAO
    out[VIGA_FIM:y1, x0:x1] = 0
    for c0, c1 in PESCOCOS:
        out[y0:VIGA_FIM, c0:c1, 3] = a[y0:VIGA_FIM, AO_LADO, 3][:, None]
    return out


def contar(a: np.ndarray, b: np.ndarray) -> tuple[int, int, int]:
    """(pixels mudados na região, deles os que eram visíveis, mudados fora dela)."""
    d = (a != b).any(axis=2)
    x0, y0, x1, y1 = REGIAO
    dentro = d[y0:y1, x0:x1]
    return int(dentro.sum()), int((dentro & (a[y0:y1, x0:x1, 3] >= 8)).sum()), int(d.sum() - dentro.sum())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("saida", type=Path)
    ap.add_argument("--entrada", type=Path, default=santuario.MOLDURAS_PATH)
    op = ap.parse_args(argv)
    if op.saida.resolve() == op.entrada.resolve():
        raise SystemExit("grave numa cópia: a saída é a própria entrada")
    a = np.asarray(Image.open(op.entrada).convert("RGBA"))
    b = tirar(a)
    Image.fromarray(b).save(op.saida, "WEBP", lossless=True, quality=100, method=6, exact=True)
    lido = np.asarray(Image.open(op.saida).convert("RGBA"))
    n, vis, fora = contar(a, lido)
    if fora or not (lido == b).all():
        raise SystemExit("a cópia gravada não confere")
    print(f"{op.saida}: {n} px mudados na região {REGIAO} ({vis} visíveis antes); fora dela {fora}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

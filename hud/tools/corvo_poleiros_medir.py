"""Mede, no ``ambiente.webp``, a beira debaixo das patas do corvo em cada poleiro e confere a tabela.

Uso, da raiz do repo: ``PYTHONPATH=hud python hud/tools/corvo_poleiros_medir.py [ambiente.webp]``. Sai com
1 se algum está fora. Uma pata está na beira quando a última linha dela cai de ``MIN`` a ``MAX`` px abaixo da
primeira linha opaca da arte (em 0 ela pisa o contorno), e atrás do corpo só há céu.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wired import corvo_poleiros as po  # noqa: E402

AMBIENTE = Path(__file__).resolve().parents[1] / "images/santuario/ambiente.webp"
MIN, MAX = 0, 2


def medir(alfa: np.ndarray) -> list[tuple[str, float, int, int, int]]:
    """De cada um: nome, y da tabela, quanto a pata passa da beira (de, a) e px opacos atrás do corpo."""
    out = []
    for p in po.POLEIROS["santuario"]:
        x, y = int(p.x), int(p.y)
        pes = alfa[y - 12:y + 12, x + po.PATAS[0]:x + po.PATAS[1] + 1] > 127
        topo = np.where(pes.any(0), pes.argmax(0), 99) + y - 12
        e, d, h = po.CORPO
        corpo = int((alfa[y - h:y - 4, x - e:x + d] > 127).sum())
        passa = y - 1 - topo
        out.append((p.nome, p.y, int(passa.min()), int(passa.max()), corpo))
    return out


def main() -> int:
    alfa = np.asarray(Image.open(sys.argv[1] if len(sys.argv) > 1 else AMBIENTE).convert("RGBA"))[..., 3]
    ruins = 0
    for nome, y, lo, hi, corpo in medir(alfa):
        ok = MIN <= lo and hi <= MAX and corpo == 0
        ruins += not ok
        print(f"{nome:18} y {y:4}  patas {lo}..{hi} px abaixo da beira, {corpo} px da arte atrás dele"
              f"{'' if ok else '  FORA'}")
    return 1 if ruins else 0


if __name__ == "__main__":
    raise SystemExit(main())

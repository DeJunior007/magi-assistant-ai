"""O player de sprites mudou para ``hud/wired/sprites.py`` (o HUD usa o mesmo player); este módulo
só o reexporta para o protótipo (``palco.py``, ``test_sprites.py``) continuar rodando como antes,
com ``hud/pet2d`` no ``sys.path``."""

from __future__ import annotations

import sys
from pathlib import Path

_HUD = str(Path(__file__).resolve().parent.parent)
if _HUD not in sys.path:
    sys.path.insert(0, _HUD)

from wired.sprites import (  # noqa: E402,F401
    LOOPS,
    PASSO_PRESSA_MS,
    REGRAS,
    Folha,
    Player,
    Quadro,
    Regra,
    Tag,
    equivalencias,
)

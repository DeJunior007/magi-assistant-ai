"""O jeito dela trocar de piso em cada gênero (``specs/condessa-companhia/subidas.md``).

``SUBIDAS``: o gênero do jogo aberto → a chance do jeito dele a cada troca (no resto, a escada). Cada gênero é
um módulo daqui com ``criar(ctx, t0) -> Cena | None``, importado só na hora; ``cartas`` é a ``subida_carta``."""

from __future__ import annotations

import importlib

from .base import Cena, Ctx
from .bolso import NoBolso, Objeto

#: um gênero só entra aqui com o módulo pronto e a prévia conferida
SUBIDAS: dict[str, float] = dict.fromkeys((
    "cartas", "jrpg", "rpg", "witcher", "sonserina", "lego", "luta", "fps", "esporte", "party", "rdr2",
    "fazenda", "sobrevivencia", "narrativa", "aventura"), 0.75)
#: de dia o breu vira uma bola preta no meio do quarto (Pedro, 2026-12-31)
SO_DE_NOITE = frozenset({"sobrevivencia"})


def criar(genero: str, ctx: Ctx, t0: float) -> Cena | None:
    """A cena do gênero, ou ``None`` (sem a arte no PC, por exemplo): ela vai pela escada."""
    return importlib.import_module(f"{__name__}.{genero}").criar(ctx, t0)


__all__ = ["SO_DE_NOITE", "SUBIDAS", "Cena", "Ctx", "NoBolso", "Objeto", "criar"]

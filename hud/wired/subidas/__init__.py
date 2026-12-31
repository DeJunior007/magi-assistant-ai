"""O jeito dela trocar de piso em cada gênero (``specs/condessa-companhia/subidas.md``).

``SUBIDAS``: o gênero do jogo aberto → a chance do jeito dele a cada troca (no resto, a escada). Cada gênero é um
módulo daqui com ``criar(ctx, t0) -> Cena | None``, importado só na hora; ``cartas`` é a ``subida_carta``."""

from __future__ import annotations

import importlib

from .base import Cena, Ctx

#: um gênero só entra aqui com o módulo pronto e a prévia conferida
SUBIDAS: dict[str, float] = {"cartas": 0.75}


def criar(genero: str, ctx: Ctx, t0: float) -> Cena | None:
    """A cena do gênero, ou ``None`` (sem a arte no PC, por exemplo): ela vai pela escada."""
    return importlib.import_module(f"{__name__}.{genero}").criar(ctx, t0)


__all__ = ["SUBIDAS", "Cena", "Ctx", "criar"]

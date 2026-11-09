"""Duração pelo HowLongToBeat, com cache por chave (spec §17.6, RL.20, D29, DSJ7). Dono: IL6.3.

``buscar`` padrão = ``howlongtobeatpy`` (``HowLongToBeat().async_search(nome)``, maior ``similarity``
≥ 0,8, ``main_story``/``main_extra``/``completionist``), importado só na hora (DSJ7). Sem pacote, erro
ou sem resultado → ``None``; falha não é gravada, "sem resultado" é. Cache ``~/.cache/magi/hltb.json``.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from magi.games.tipos import Duracao

SIMILARIDADE_MIN = 0.8

# buscar(nome) -> Duracao | None; None = sem resultado (gravado); exceção = falha (não gravada)
Buscar = Callable[[str], Awaitable[Duracao | None]]


class HltbCache:
    """Implementa :class:`magi.games.tipos.Hltb`. ``path`` None = ``~/.cache/magi/hltb.json``."""

    def __init__(
        self,
        path: Path | None = None,
        agora: Callable[[], float] = time.time,
        ttl_dias: float = 30.0,
        buscar: Buscar | None = None,
    ) -> None:
        raise NotImplementedError("IL6.3")

    async def duracao(self, nome: str, chave: str) -> Duracao | None:
        raise NotImplementedError("IL6.3")

    def get(self, chave: str) -> Duracao | None:
        """Só o cache."""
        raise NotImplementedError("IL6.3")

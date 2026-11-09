"""Horas dos jogos fora da Steam, pelas sessões do ``GameWatcher`` (spec §17.5, RL.14). Dono: IL6.2."""

from __future__ import annotations

import time
from collections.abc import Callable

from magi.core.game_context import GameEvent
from magi.games.tipos import SessoesRepo

MIN_SESSAO_S = 60.0  # sessão mais curta que isso é ignorada


class RegistroSessoes:
    """Ouvinte do ``GameWatcher``: em ``closed`` de jogo **sem appid**, soma a sessão
    (``inicio = game.since``, ``fim = event.at``), ignorando < 1 min."""

    def __init__(self, repo: SessoesRepo, agora: Callable[[], float] = time.time) -> None:
        raise NotImplementedError("IL6.2")

    async def on_game(self, event: GameEvent) -> None:
        raise NotImplementedError("IL6.2")

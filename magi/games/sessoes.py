"""Horas dos jogos fora da Steam, pelas sessões do ``GameWatcher`` (spec §17.5, RL.14). Dono: IL6.2."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from magi.core.game_context import GameEvent
from magi.games.tipos import SessoesRepo, chave_local

log = logging.getLogger(__name__)

MIN_SESSAO_S = 60.0  # sessão mais curta que isso é ignorada


class RegistroSessoes:
    """Ouvinte do ``GameWatcher``: em ``closed`` de jogo **sem appid**, soma a sessão
    (``inicio = game.since``, ``fim = event.at``), ignorando < 1 min."""

    def __init__(self, repo: SessoesRepo, agora: Callable[[], float] = time.time) -> None:
        self._repo = repo
        self._agora = agora

    async def on_game(self, event: GameEvent) -> None:
        game = event.game
        if event.kind != "closed" or game.appid is not None or not game.name:
            return  # jogos da Steam têm horas pela própria Steam
        fim = event.at or self._agora()
        if fim - game.since < MIN_SESSAO_S:
            return
        chave = chave_local(game.name)
        await self._repo.somar(chave, game.name, game.since, fim)
        log.info("sessão de %s somada: %.0f min", chave, (fim - game.since) / 60)

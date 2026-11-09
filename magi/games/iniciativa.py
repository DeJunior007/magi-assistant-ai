"""Iniciativa de jogo: lembrete de parado e pergunta de zerado (spec §17.8, RL.21, D22, D26). Dono: IL6.5.

Brecha: ``brecha_apos_fechar_s`` depois de fechar um jogo, ou quando a Steam abre com o PC ligado há
≥ 10 min. Sai se tem jogo aberto, call, ou se a cota do dia (``game_iniciativa``, DSJ8) acabou.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable

from magi.common.contracts import ActionResult
from magi.core.game_context import GameEvent
from magi.core.proactive.sink import ProactiveSink
from magi.core.steam_local import Achievement
from magi.games.config import GamesConfig
from magi.games.tipos import IniciativaRepo, Jogo

FINAL_RE = re.compile(
    r"final|ending|epílogo|epilogue|credits|créditos|zer(ou|ar)|beat the game"
    r"|finish(ed)? the (game|story)|complete(d)? the (game|story)",
    re.IGNORECASE,
)

KIND = "jogo"  # kind do ProactiveSink.deliver


class IniciativaJogos:
    """``escolher_parado``: (jogo, gancho) do parado da vez ou ``None``; ``conquistas_novas(appid,
    since, at)``: conquistas desbloqueadas na sessão; ``marcar_zerado``/``abrir``: aceites da
    ``Offer``; ``dormir``: espera injetável (testes passam uma falsa)."""

    def __init__(
        self,
        sink: ProactiveSink,
        repo: IniciativaRepo,
        cfg: GamesConfig,
        agora: Callable[[], float],
        jogo_aberto: Callable[[], bool],
        escolher_parado: Callable[[], Awaitable[tuple[Jogo, str] | None]],
        conquistas_novas: Callable[[int, float, float], list[Achievement]],
        marcar_zerado: Callable[[Jogo], Awaitable[None]],
        abrir: Callable[[Jogo], Awaitable[ActionResult]],
        dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        raise NotImplementedError("IL6.5")

    @property
    def ultimo(self) -> Jogo | None:
        """Último jogo lembrado ou perguntado (alvo do "esquece esse jogo")."""
        raise NotImplementedError("IL6.5")

    async def on_game(self, event: GameEvent) -> None:
        """Ouvinte do ``GameWatcher``: no ``closed``, guarda o jogo e as conquistas novas, espera a
        brecha e chama ``tentar("fechou")``."""
        raise NotImplementedError("IL6.5")

    async def on_steam_aberta(self) -> None:
        """Chamado pela montagem quando a Steam abre com o PC ligado há ≥ 10 min."""
        raise NotImplementedError("IL6.5")

    async def tentar(self, motivo: str) -> bool:
        """Tenta uma fala (``motivo``: ``"fechou"`` ou ``"steam"``); ``True`` se entregou."""
        raise NotImplementedError("IL6.5")

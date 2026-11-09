"""Ações das intents de jogos (spec §17.9, DSJ6). Dono: IL6.6.

``jogo.marcar`` resolve o ``{text}`` pela biblioteca (o ``{game}`` do roteador só conhece os
instalados); "esquece esse jogo" usa o último lembrado pela iniciativa (``ultimo``). ``jogos.recusar``
só vale até ``RECUSA_JANELA_S`` depois de uma indicação. ``lazer.backlog`` atende "quanto falta" e
"o que cabe".
"""

from __future__ import annotations

import time
from collections.abc import Callable

from magi.common.contracts import ActionRequest, ActionResult, IntentId
from magi.games.servico import ServicoJogos
from magi.games.tipos import Jogo

RECUSA_JANELA_S = 120.0


class JogosHandler:
    """``ActionHandler`` das intents da biblioteca de jogos. ``ultimo``: () → último jogo lembrado
    (``IniciativaJogos.ultimo``)."""

    intents = frozenset(
        {
            IntentId.JOGO_MARCAR.value,
            IntentId.JOGOS_INDICAR.value,
            IntentId.JOGOS_PARADOS.value,
            IntentId.JOGOS_FAVORITO.value,
            IntentId.JOGOS_RECUSAR.value,
            IntentId.LAZER_BACKLOG.value,
        }
    )

    def __init__(
        self,
        servico: ServicoJogos,
        ultimo: Callable[[], Jogo | None] | None = None,
        agora: Callable[[], float] = time.time,
    ) -> None:
        raise NotImplementedError("IL6.6")

    async def run(self, req: ActionRequest) -> ActionResult:
        raise NotImplementedError("IL6.6")

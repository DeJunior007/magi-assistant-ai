"""O "Quero" da sugestão de música sem login do Spotify (leva 3, P2): play no que ele ouvia por último.

Sem conta nem chave no Magi: só o MPRIS do próprio Spotify. Fechado, ele abre (minimizado, sem tirar o
foco do jogo: ``launch_flatpak``). Recém-aberto, ele aparece no barramento antes de aceitar o Play, então o
pedido se repete a cada ``PLAY_DE_NOVO_S`` até ``ESPERA_S``. Ela só diz que tocou depois de ler
``PlaybackStatus == "Playing"``; se não deu, diz isso.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from magi.common.contracts import ActionResult, Expression
from magi.core.actions.spotify_mpris import SAY_DBUS_FAILED, MprisError, PlayerState

log = logging.getLogger(__name__)

ESPERA_S = 12.0
PLAY_DE_NOVO_S = 3.0
PASSO_S = 0.5
FAIXA_S = 2.0  # tocando, mas ainda sem o nome da faixa: espera isso por ele

SAY_NAO_ABRIU = "O Spotify não abriu, fico te devendo o som."
SAY_NAO_TOCOU = "O Spotify abriu, mas não quis tocar nada."
SAY_TOCANDO = "Pronto, o som voltou de onde você parou."


def _tocando(st: PlayerState) -> str:
    artista = st.artists[0] if st.artists else ""
    return f"Pronto, tá tocando {st.title}, de {artista}." if st.title and artista else SAY_TOCANDO


async def retomar(
    player: Any,
    *,
    espera_s: float = ESPERA_S,
    dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> ActionResult:
    """Dá play no Spotify e confere. ``player``: ``SpotifyMpris``."""
    try:
        if not await player.ensure_running():
            return ActionResult(ok=False, speech=SAY_NAO_ABRIU, expression=Expression.CONFUSED)
        st = await _tocar(player, clock() + espera_s, dormir, clock)
    except (MprisError, OSError) as e:
        log.warning("retomar: o MPRIS falhou: %r", e)
        return ActionResult(ok=False, speech=SAY_DBUS_FAILED, expression=Expression.CONFUSED)
    if st is None:
        log.info("retomar: o Spotify não começou a tocar em %.0f s", espera_s)
        return ActionResult(ok=False, speech=SAY_NAO_TOCOU, expression=Expression.CONFUSED)
    return ActionResult(ok=True, speech=_tocando(st), expression=Expression.HAPPY)


async def _tocar(player: Any, fim: float, dormir: Any, clock: Callable[[], float]) -> PlayerState | None:
    """O estado tocando, ou ``None`` se não tocou até ``fim``."""
    pedido = faixa_ate = None
    while True:
        st = await _estado(player)
        agora = clock()
        if st is not None and st.playing:
            faixa_ate = agora + FAIXA_S if faixa_ate is None else faixa_ate
            if st.title or agora >= faixa_ate:
                return st
        elif agora >= fim:
            return None
        elif pedido is None or agora - pedido >= PLAY_DE_NOVO_S:
            pedido = agora
            if not await player.is_running():  # ele fechou no meio: não abre de novo
                return None
            try:
                await player.play()
            except MprisError as e:  # no barramento, mas ainda subindo
                log.info("retomar: o Play ainda não passou: %r", e)
        await dormir(PASSO_S)


async def _estado(player: Any) -> PlayerState | None:
    try:
        return await player.state()
    except MprisError:
        return None

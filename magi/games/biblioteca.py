"""Biblioteca inteira: instalados, não instalados e fora da Steam (spec §17.4, RL.12, RL.13). Dono: IL6.1.

``jogos()`` une, nesta ordem: appids do ``librarycache`` com ``AppInfo.tipo == "game"`` → horas do
``SteamLocal.playtime`` → ``instalado`` pelos ``appmanifest`` (``catalog.scan_games``) → coleções →
conquistas (``SteamLocal.achievements``, contadas) → ``[[game.custom]]`` e ``conhecidos`` como
``local:<slug>`` com horas de ``sessoes()``. Recache só se o ``mtime`` do ``appinfo.vdf`` mudar.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from pathlib import Path

from magi.common.contracts import Game
from magi.core.steam_local import SteamLocal
from magi.games.tipos import Jogo

AVISO_CACHE = "lista aproximada (cache da Steam)"
AVISO_QUEDA = "só os instalados e os que têm horas (não consegui ler o appinfo)"


class BibliotecaLocal:
    """Implementa :class:`magi.games.tipos.Biblioteca`. ``conhecidos``: processo → nome (os jogos
    fora da Steam que o ``GameWatcher`` reconhece); ``sessoes``: chave → (minutos, última vez)."""

    def __init__(
        self,
        steam_root: Path,
        steam: SteamLocal,
        custom: list[Game],
        conhecidos: Mapping[str, str],
        sessoes: Callable[[], Mapping[str, tuple[int, float]]],
        agora: Callable[[], float] = time.time,
    ) -> None:
        raise NotImplementedError("IL6.1")

    @property
    def aproximada(self) -> bool:
        raise NotImplementedError("IL6.1")

    @property
    def aviso(self) -> str:
        raise NotImplementedError("IL6.1")

    def jogos(self) -> list[Jogo]:
        raise NotImplementedError("IL6.1")

    def achar(self, nome: str, limite: int = 3) -> list[tuple[Jogo, float]]:
        """Candidatos por nome com nota 0–1 (``catalog.normalize``/``_score``), melhor primeiro."""
        raise NotImplementedError("IL6.1")

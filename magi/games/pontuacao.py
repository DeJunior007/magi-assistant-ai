"""Pontuação de favorito, ranking e parados (spec §17.7, RL.15, RL.16). Dono: IL6.4. Funções puras.

``status``: chave → :class:`StatusJogo` (o que está no ``game_status``); ``agora``: epoch.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from magi.games.config import GamesConfig
from magi.games.tipos import Conta, Jogo, StatusJogo


def favorito(jogo: Jogo, status: StatusJogo | None, cfg: GamesConfig, agora: float) -> Conta:
    """``peso_horas·ln(1 + h)`` + recente + conquistas + gosto falado + favorito da Steam, cada
    termo ≠ 0 como :class:`Parcela` com rótulo em PT."""
    raise NotImplementedError("IL6.4")


def ranking(
    jogos: Sequence[Jogo], status: Mapping[str, StatusJogo], cfg: GamesConfig, agora: float
) -> list[Conta]:
    """Contas em ordem decrescente, sem os Ocultos."""
    raise NotImplementedError("IL6.4")


def parados(
    jogos: Sequence[Jogo], status: Mapping[str, StatusJogo], cfg: GamesConfig, agora: float
) -> list[tuple[Jogo, Conta]]:
    """Jogos parados (RL.16), ordenados pela pontuação."""
    raise NotImplementedError("IL6.4")


def explicar(conta: Conta) -> str:
    """"102 h (+4,6), jogou há 3 dias (+1), 64% das conquistas (+1,3), você disse que adora (+6): 12,9"."""
    raise NotImplementedError("IL6.4")

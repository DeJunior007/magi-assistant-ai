"""Horas dos jogos fora da Steam pelo ``GameWatcher`` (IL6.2, spec §17.5, RL.14)."""

from __future__ import annotations

from magi.core.game_context import GameEvent, RunningGame
from magi.games.sessoes import RegistroSessoes
from magi.memory.game_status_repo import InMemorySessoesRepo

T0 = 1_773_000_000.0


async def test_soma_so_closed_sem_appid_e_com_1_min():
    repo = InMemorySessoesRepo()
    reg = RegistroSessoes(repo, agora=lambda: T0 + 9999)
    mine = RunningGame("Minecraft", pid=10, since=T0)
    steam = RunningGame("Hades", pid=11, since=T0, appid=1145360)

    await reg.on_game(GameEvent("opened", mine, T0))
    await reg.on_game(GameEvent("closed", steam, T0 + 3600))          # Steam conta sozinha
    await reg.on_game(GameEvent("closed", mine, T0 + 59))              # < 1 min
    assert await repo.horas() == {}

    await reg.on_game(GameEvent("closed", mine, T0 + 45 * 60))
    assert await repo.horas() == {"local:minecraft": (45, T0 + 45 * 60)}

    # sem `at`, o relógio injetado fecha a sessão
    await reg.on_game(GameEvent("closed", RunningGame("Minecraft", pid=12, since=T0 + 9000), 0.0))
    assert await repo.horas() == {"local:minecraft": (61, T0 + 9999)}

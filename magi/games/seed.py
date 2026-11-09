"""Seed do que o Pedro já contou (spec §17.5, DSJ5, D28). Dono: IL6.2.

``aplicar_seed`` resolve cada nome do ``seed.toml`` pela ``Biblioteca.achar`` (nota ≥ 0,85; senão
``local:<slug>`` com o nome dado), grava com fonte ``fala`` e marca a versão em ``game_seed``: a 2ª
chamada com a mesma versão não grava nada (devolve 0).
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from magi.games.tipos import Biblioteca, StatusRepo

SEED_PATH = Path(__file__).with_name("seed.toml")
NOTA_MIN = 0.85


@runtime_checkable
class SeedRepo(StatusRepo, Protocol):
    """``StatusRepo`` que também guarda as versões aplicadas do seed (tabela ``game_seed``)."""

    async def seed_aplicado(self, versao: int) -> bool: ...

    async def marcar_seed(self, versao: int) -> None: ...


async def aplicar_seed(
    repo: SeedRepo, biblioteca: Biblioteca, caminho: Path = SEED_PATH, versao: int = 1
) -> int:
    """Grava o seed uma vez por versão; devolve quantos jogos gravou."""
    raise NotImplementedError("IL6.2")


def pesos_tag(caminho: Path = SEED_PATH) -> dict[str, float]:
    """Tabela ``[tags]`` do seed: tag do SteamSpy → peso."""
    raise NotImplementedError("IL6.2")

"""Repos da biblioteca de jogos: status, sessões, iniciativa e indicações (spec §17.3, §17.5). Dono: IL6.2.

``Pg*`` usam a ``SerialConn`` do núcleo (tabelas da migração 007); ``InMemory*`` passam nos mesmos
testes (sem banco). Regra do ``marcar`` (CA-I51): linha com fonte ``fala`` só muda com outra fala;
campo ``None`` na entrada mantém o que já existe. Os repos de status também guardam o ``game_seed``
(:class:`magi.games.seed.SeedRepo`).
"""

from __future__ import annotations

from datetime import date

from magi.games.tipos import StatusJogo
from magi.memory.conn import SerialConn


class PgStatusRepo:
    def __init__(self, conn: SerialConn) -> None:
        raise NotImplementedError("IL6.2")

    async def get(self, chave: str) -> StatusJogo | None:
        raise NotImplementedError("IL6.2")

    async def todos(self) -> list[StatusJogo]:
        raise NotImplementedError("IL6.2")

    async def marcar(self, s: StatusJogo) -> bool:
        raise NotImplementedError("IL6.2")

    async def seed_aplicado(self, versao: int) -> bool:
        raise NotImplementedError("IL6.2")

    async def marcar_seed(self, versao: int) -> None:
        raise NotImplementedError("IL6.2")


class PgSessoesRepo:
    def __init__(self, conn: SerialConn) -> None:
        raise NotImplementedError("IL6.2")

    async def somar(self, chave: str, nome: str, inicio: float, fim: float) -> None:
        raise NotImplementedError("IL6.2")

    async def horas(self) -> dict[str, tuple[int, float]]:
        raise NotImplementedError("IL6.2")


class PgIniciativaRepo:
    def __init__(self, conn: SerialConn) -> None:
        raise NotImplementedError("IL6.2")

    async def registrar(self, tipo: str, chave: str, quando: float) -> None:
        raise NotImplementedError("IL6.2")

    async def no_dia(self, dia: date) -> int:
        raise NotImplementedError("IL6.2")

    async def ultima(self, chave: str) -> float | None:
        raise NotImplementedError("IL6.2")


class PgIndicacoesRepo:
    def __init__(self, conn: SerialConn) -> None:
        raise NotImplementedError("IL6.2")

    async def registrar(self, chaves_ou_nomes: list[str], quando: float) -> None:
        raise NotImplementedError("IL6.2")

    async def recentes(self, desde: float) -> set[str]:
        raise NotImplementedError("IL6.2")

    async def recusar(self, chave_ou_nome: str, quando: float) -> None:
        raise NotImplementedError("IL6.2")

    async def recusas(self) -> dict[str, int]:
        raise NotImplementedError("IL6.2")


class InMemoryStatusRepo:
    def __init__(self) -> None:
        raise NotImplementedError("IL6.2")

    async def get(self, chave: str) -> StatusJogo | None:
        raise NotImplementedError("IL6.2")

    async def todos(self) -> list[StatusJogo]:
        raise NotImplementedError("IL6.2")

    async def marcar(self, s: StatusJogo) -> bool:
        raise NotImplementedError("IL6.2")

    async def seed_aplicado(self, versao: int) -> bool:
        raise NotImplementedError("IL6.2")

    async def marcar_seed(self, versao: int) -> None:
        raise NotImplementedError("IL6.2")


class InMemorySessoesRepo:
    def __init__(self) -> None:
        raise NotImplementedError("IL6.2")

    async def somar(self, chave: str, nome: str, inicio: float, fim: float) -> None:
        raise NotImplementedError("IL6.2")

    async def horas(self) -> dict[str, tuple[int, float]]:
        raise NotImplementedError("IL6.2")


class InMemoryIniciativaRepo:
    def __init__(self) -> None:
        raise NotImplementedError("IL6.2")

    async def registrar(self, tipo: str, chave: str, quando: float) -> None:
        raise NotImplementedError("IL6.2")

    async def no_dia(self, dia: date) -> int:
        raise NotImplementedError("IL6.2")

    async def ultima(self, chave: str) -> float | None:
        raise NotImplementedError("IL6.2")


class InMemoryIndicacoesRepo:
    def __init__(self) -> None:
        raise NotImplementedError("IL6.2")

    async def registrar(self, chaves_ou_nomes: list[str], quando: float) -> None:
        raise NotImplementedError("IL6.2")

    async def recentes(self, desde: float) -> set[str]:
        raise NotImplementedError("IL6.2")

    async def recusar(self, chave_ou_nome: str, quando: float) -> None:
        raise NotImplementedError("IL6.2")

    async def recusas(self) -> dict[str, int]:
        raise NotImplementedError("IL6.2")

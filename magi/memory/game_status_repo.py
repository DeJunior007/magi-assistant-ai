"""Repos da biblioteca de jogos: status, sessões, iniciativa e indicações (spec §17.3, §17.5). Dono: IL6.2.

``Pg*`` usam a ``SerialConn`` do núcleo (tabelas da migração 007); ``InMemory*`` passam nos mesmos
testes (sem banco). Regra do ``marcar`` (CA-I51): linha com fonte ``fala`` só muda com outra fala;
campo ``None`` na entrada mantém o que já existe. Os repos de status também guardam o ``game_seed``
(:class:`magi.games.seed.SeedRepo`).

Tempos entram e saem como epoch ``float``; no banco viram ``timestamptz`` (``to_timestamp``). O dia
do ``no_dia`` é o dia **local** (meia-noite a meia-noite no fuso da máquina). ``atualizado_em = 0``
na entrada do ``marcar`` = agora. Uma recusa é uma linha nova com ``recusada = true`` (conta também
como indicação recente).
"""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import date, datetime, timedelta

from magi.games.tipos import StatusJogo
from magi.memory.conn import SerialConn


def _limites_do_dia(dia: date) -> tuple[float, float]:
    """(início, fim) do dia local em epoch; fim exclusivo (DST incluso)."""
    ini = datetime(dia.year, dia.month, dia.day).timestamp()
    prox = dia + timedelta(days=1)
    return ini, datetime(prox.year, prox.month, prox.day).timestamp()


def _minutos(inicio: float, fim: float) -> int:
    return max(0, int((fim - inicio) // 60))


def _mesclar(atual: StatusJogo | None, s: StatusJogo, agora: float) -> StatusJogo | None:
    """Regra do ``marcar``: ``None`` = inferido sobre fala (nada muda); senão a linha nova."""
    quando = s.atualizado_em or agora
    if atual is None:
        return replace(s, atualizado_em=quando)
    if atual.fonte == "fala" and s.fonte == "inferido":
        return None
    return StatusJogo(
        chave=s.chave,
        nome=s.nome or atual.nome,
        status=s.status if s.status is not None else atual.status,
        gosto=s.gosto if s.gosto is not None else atual.gosto,
        nota=s.nota if s.nota is not None else atual.nota,
        fonte=s.fonte,
        atualizado_em=quando,
    )


# --- Postgres --------------------------------------------------------------------------------

_COLS_STATUS = "chave, nome, status, gosto, nota, fonte, extract(epoch FROM atualizado_em)"


def _status_de_linha(row: tuple) -> StatusJogo:
    chave, nome, status, gosto, nota, fonte, quando = row
    return StatusJogo(
        chave=chave,
        nome=nome,
        status=status,
        gosto=None if gosto is None else int(gosto),
        nota=None if nota is None else int(nota),
        fonte=fonte,
        atualizado_em=float(quando),
    )


class PgStatusRepo:
    def __init__(self, conn: SerialConn) -> None:
        self._conn = conn

    async def get(self, chave: str) -> StatusJogo | None:
        async with self._conn.transaction():
            cur = await self._conn.execute(
                f"SELECT {_COLS_STATUS} FROM game_status WHERE chave = %s", [chave]
            )
            row = await cur.fetchone()
        return _status_de_linha(row) if row else None

    async def todos(self) -> list[StatusJogo]:
        async with self._conn.transaction():
            cur = await self._conn.execute(f"SELECT {_COLS_STATUS} FROM game_status ORDER BY chave")
            rows = await cur.fetchall()
        return [_status_de_linha(r) for r in rows]

    async def marcar(self, s: StatusJogo) -> bool:
        # Um comando só: o WHERE do DO UPDATE barra inferido sobre fala (nenhuma linha volta).
        async with self._conn.transaction():
            cur = await self._conn.execute(
                "INSERT INTO game_status AS g (chave, nome, status, gosto, nota, fonte, atualizado_em)"
                " VALUES (%s, %s, %s, %s, %s, %s,"
                "         CASE WHEN %s > 0 THEN to_timestamp(%s) ELSE now() END)"
                " ON CONFLICT (chave) DO UPDATE SET"
                "   nome = COALESCE(NULLIF(EXCLUDED.nome, ''), g.nome),"
                "   status = COALESCE(EXCLUDED.status, g.status),"
                "   gosto = COALESCE(EXCLUDED.gosto, g.gosto),"
                "   nota = COALESCE(EXCLUDED.nota, g.nota),"
                "   fonte = EXCLUDED.fonte,"
                "   atualizado_em = EXCLUDED.atualizado_em"
                " WHERE NOT (g.fonte = 'fala' AND EXCLUDED.fonte = 'inferido')"
                " RETURNING chave",
                [s.chave, s.nome, s.status, s.gosto, s.nota, s.fonte,
                 s.atualizado_em, s.atualizado_em],
            )
            row = await cur.fetchone()
        return row is not None

    async def seed_aplicado(self, versao: int) -> bool:
        async with self._conn.transaction():
            cur = await self._conn.execute("SELECT 1 FROM game_seed WHERE versao = %s", [versao])
            row = await cur.fetchone()
        return row is not None

    async def marcar_seed(self, versao: int) -> None:
        async with self._conn.transaction():
            await self._conn.execute(
                "INSERT INTO game_seed (versao) VALUES (%s) ON CONFLICT (versao) DO NOTHING", [versao]
            )


class PgSessoesRepo:
    def __init__(self, conn: SerialConn) -> None:
        self._conn = conn

    async def somar(self, chave: str, nome: str, inicio: float, fim: float) -> None:
        async with self._conn.transaction():
            await self._conn.execute(
                "INSERT INTO game_sessoes (chave, nome, inicio, fim, minutos)"
                " VALUES (%s, %s, to_timestamp(%s), to_timestamp(%s), %s)",
                [chave, nome, inicio, fim, _minutos(inicio, fim)],
            )

    async def horas(self) -> dict[str, tuple[int, float]]:
        async with self._conn.transaction():
            cur = await self._conn.execute(
                "SELECT chave, sum(minutos), extract(epoch FROM max(fim)) FROM game_sessoes GROUP BY chave"
            )
            rows = await cur.fetchall()
        return {c: (int(m), float(u)) for c, m, u in rows}


class PgIniciativaRepo:
    def __init__(self, conn: SerialConn) -> None:
        self._conn = conn

    async def registrar(self, tipo: str, chave: str, quando: float) -> None:
        async with self._conn.transaction():
            await self._conn.execute(
                "INSERT INTO game_iniciativa (tipo, chave, quando) VALUES (%s, %s, to_timestamp(%s))",
                [tipo, chave, quando],
            )

    async def no_dia(self, dia: date) -> int:
        ini, fim = _limites_do_dia(dia)
        async with self._conn.transaction():
            cur = await self._conn.execute(
                "SELECT count(*) FROM game_iniciativa"
                " WHERE quando >= to_timestamp(%s) AND quando < to_timestamp(%s)",
                [ini, fim],
            )
            row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def ultima(self, chave: str) -> float | None:
        async with self._conn.transaction():
            cur = await self._conn.execute(
                "SELECT extract(epoch FROM max(quando)) FROM game_iniciativa WHERE chave = %s", [chave]
            )
            row = await cur.fetchone()
        return float(row[0]) if row and row[0] is not None else None


class PgIndicacoesRepo:
    def __init__(self, conn: SerialConn) -> None:
        self._conn = conn

    async def registrar(self, chaves_ou_nomes: list[str], quando: float) -> None:
        if not chaves_ou_nomes:
            return
        async with self._conn.transaction():
            async with self._conn.cursor() as cur:
                await cur.executemany(
                    "INSERT INTO game_indicacoes (chave, quando) VALUES (%s, to_timestamp(%s))",
                    [(c, quando) for c in chaves_ou_nomes],
                )

    async def recentes(self, desde: float) -> set[str]:
        async with self._conn.transaction():
            cur = await self._conn.execute(
                "SELECT DISTINCT chave FROM game_indicacoes WHERE quando >= to_timestamp(%s)", [desde]
            )
            rows = await cur.fetchall()
        return {r[0] for r in rows}

    async def recusar(self, chave_ou_nome: str, quando: float) -> None:
        async with self._conn.transaction():
            await self._conn.execute(
                "INSERT INTO game_indicacoes (chave, quando, recusada) VALUES (%s, to_timestamp(%s), true)",
                [chave_ou_nome, quando],
            )

    async def recusas(self) -> dict[str, int]:
        async with self._conn.transaction():
            cur = await self._conn.execute(
                "SELECT chave, count(*) FROM game_indicacoes WHERE recusada GROUP BY chave"
            )
            rows = await cur.fetchall()
        return {c: int(n) for c, n in rows}


# --- memória ---------------------------------------------------------------------------------


class InMemoryStatusRepo:
    def __init__(self) -> None:
        self._linhas: dict[str, StatusJogo] = {}
        self._seeds: set[int] = set()

    async def get(self, chave: str) -> StatusJogo | None:
        return self._linhas.get(chave)

    async def todos(self) -> list[StatusJogo]:
        return [self._linhas[c] for c in sorted(self._linhas)]

    async def marcar(self, s: StatusJogo) -> bool:
        nova = _mesclar(self._linhas.get(s.chave), s, time.time())
        if nova is None:
            return False
        self._linhas[s.chave] = nova
        return True

    async def seed_aplicado(self, versao: int) -> bool:
        return versao in self._seeds

    async def marcar_seed(self, versao: int) -> None:
        self._seeds.add(versao)


class InMemorySessoesRepo:
    def __init__(self) -> None:
        self._sessoes: list[tuple[str, str, float, float, int]] = []

    async def somar(self, chave: str, nome: str, inicio: float, fim: float) -> None:
        self._sessoes.append((chave, nome, inicio, fim, _minutos(inicio, fim)))

    async def horas(self) -> dict[str, tuple[int, float]]:
        out: dict[str, tuple[int, float]] = {}
        for chave, _nome, _ini, fim, minutos in self._sessoes:
            m, ultima = out.get(chave, (0, fim))
            out[chave] = (m + minutos, max(ultima, fim))
        return out


class InMemoryIniciativaRepo:
    def __init__(self) -> None:
        self._falas: list[tuple[str, str, float]] = []

    async def registrar(self, tipo: str, chave: str, quando: float) -> None:
        if tipo not in ("parado", "zerado"):  # o CHECK da tabela
            raise ValueError(f"tipo de iniciativa inválido: {tipo!r}")
        self._falas.append((tipo, chave, quando))

    async def no_dia(self, dia: date) -> int:
        ini, fim = _limites_do_dia(dia)
        return sum(1 for _t, _c, q in self._falas if ini <= q < fim)

    async def ultima(self, chave: str) -> float | None:
        quandos = [q for _t, c, q in self._falas if c == chave]
        return max(quandos) if quandos else None


class InMemoryIndicacoesRepo:
    def __init__(self) -> None:
        self._linhas: list[tuple[str, float, bool]] = []

    async def registrar(self, chaves_ou_nomes: list[str], quando: float) -> None:
        self._linhas.extend((c, quando, False) for c in chaves_ou_nomes)

    async def recentes(self, desde: float) -> set[str]:
        return {c for c, q, _r in self._linhas if q >= desde}

    async def recusar(self, chave_ou_nome: str, quando: float) -> None:
        self._linhas.append((chave_ou_nome, quando, True))

    async def recusas(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for c, _q, recusada in self._linhas:
            if recusada:
                out[c] = out.get(c, 0) + 1
        return out

"""Repos da biblioteca de jogos (IL6.2, spec §17.3, §17.5, CA-I51): os mesmos testes rodam no
``InMemory*`` e no ``Pg*`` (marca ``db``, schema temporário; sem banco, pula)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import psycopg
import pytest
from psycopg import sql

from magi.games import tipos
from magi.games.seed import SeedRepo
from magi.games.tipos import StatusJogo
from magi.memory import game_status_repo as gr
from magi.memory import migrate as mig
from magi.memory.conn import SerialConn

T0 = datetime(2026, 3, 10, 15, 0).timestamp()  # meio da tarde, hora local


@pytest.fixture(params=["mem", pytest.param("pg", marks=pytest.mark.db)])
async def repos(request):
    if request.param == "mem":
        yield SimpleNamespace(
            status=gr.InMemoryStatusRepo(),
            sessoes=gr.InMemorySessoesRepo(),
            iniciativa=gr.InMemoryIniciativaRepo(),
            indicacoes=gr.InMemoryIndicacoesRepo(),
        )
        return
    name = f"test_jogos_{uuid.uuid4().hex[:10]}"
    try:
        admin = psycopg.connect(mig.dsn_from_env(), autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as exc:
        pytest.skip(f"Postgres indisponível: {exc}")
    try:
        with psycopg.connect(mig.dsn_from_env()) as c:
            mig.migrate(c, schema=name, memories_dim=3, news_dim=2)
        raw = await psycopg.AsyncConnection.connect(mig.dsn_from_env(), autocommit=True)
        await raw.execute("SELECT set_config('search_path', %s, false)", [f'"{name}", public'])
        conn = SerialConn(raw)
        try:
            yield SimpleNamespace(
                status=gr.PgStatusRepo(conn),
                sessoes=gr.PgSessoesRepo(conn),
                iniciativa=gr.PgIniciativaRepo(conn),
                indicacoes=gr.PgIndicacoesRepo(conn),
            )
        finally:
            await raw.close()
    finally:
        admin.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(name)))
        admin.close()


async def test_protocolos(repos):
    assert isinstance(repos.status, tipos.StatusRepo) and isinstance(repos.status, SeedRepo)
    assert isinstance(repos.sessoes, tipos.SessoesRepo)
    assert isinstance(repos.iniciativa, tipos.IniciativaRepo)
    assert isinstance(repos.indicacoes, tipos.IndicacoesRepo)


async def test_marcar_regra_fala_inferido_none(repos):
    r = repos.status
    assert await r.get("steam:1") is None and await r.todos() == []

    assert await r.marcar(StatusJogo("steam:1", "Jogo A", status="zerado", fonte="fala", atualizado_em=T0))
    a = await r.get("steam:1")
    assert (a.nome, a.status, a.gosto, a.fonte) == ("Jogo A", "zerado", None, "fala")
    assert a.atualizado_em == pytest.approx(T0)

    # inferido sobre fala: False e nada muda
    assert not await r.marcar(StatusJogo("steam:1", "Jogo A", status="largado", fonte="inferido",
                                         atualizado_em=T0 + 10))
    assert await r.get("steam:1") == a

    # fala "adoro X": gosto entra, o zerado fica (None mantém)
    assert await r.marcar(StatusJogo("steam:1", "Jogo A", gosto=2, fonte="fala", atualizado_em=T0 + 20))
    b = await r.get("steam:1")
    assert (b.status, b.gosto, b.nota) == ("zerado", 2, None)
    assert b.atualizado_em == pytest.approx(T0 + 20)

    # fala sobre fala troca
    assert await r.marcar(StatusJogo("steam:1", "", status="largado", nota=4, fonte="fala",
                                     atualizado_em=T0 + 30))
    c = await r.get("steam:1")
    assert (c.nome, c.status, c.gosto, c.nota, c.fonte) == ("Jogo A", "largado", 2, 4, "fala")

    # inferido sobre inferido troca; fala depois vence o inferido
    assert await r.marcar(StatusJogo("local:x", "X", status="jogando", fonte="inferido", atualizado_em=T0))
    assert await r.marcar(StatusJogo("local:x", "X", status="largado", fonte="inferido",
                                     atualizado_em=T0 + 1))
    assert (await r.get("local:x")).status == "largado"
    assert await r.marcar(StatusJogo("local:x", "X", gosto=-1, fonte="fala", atualizado_em=T0 + 2))
    x = await r.get("local:x")
    assert (x.status, x.gosto, x.fonte) == ("largado", -1, "fala")
    assert not await r.marcar(StatusJogo("local:x", "X", status="zerado", fonte="inferido"))

    assert [s.chave for s in await r.todos()] == ["local:x", "steam:1"]


async def test_marcar_sem_data_usa_agora(repos):
    assert await repos.status.marcar(StatusJogo("steam:2", "B", status="quero_jogar"))
    s = await repos.status.get("steam:2")
    assert s.atualizado_em > T0


async def test_seed_marca(repos):
    r = repos.status
    assert not await r.seed_aplicado(1)
    await r.marcar_seed(1)
    await r.marcar_seed(1)  # idempotente
    assert await r.seed_aplicado(1) and not await r.seed_aplicado(2)


async def test_sessoes_somam(repos):
    s = repos.sessoes
    assert await s.horas() == {}
    await s.somar("local:minecraft", "Minecraft", T0, T0 + 90 * 60)
    await s.somar("local:minecraft", "Minecraft", T0 + 3600 * 5, T0 + 3600 * 5 + 30 * 60 + 59)
    await s.somar("local:outro", "Outro", T0, T0 + 61)
    h = await s.horas()
    assert set(h) == {"local:minecraft", "local:outro"}
    assert h["local:minecraft"][0] == 120
    assert h["local:minecraft"][1] == pytest.approx(T0 + 3600 * 5 + 30 * 60 + 59)
    assert h["local:outro"] == (1, pytest.approx(T0 + 61))


async def test_iniciativa_cota_por_dia_local(repos):
    i = repos.iniciativa
    dia = date(2026, 3, 10)
    meia_noite = datetime(2026, 3, 10).timestamp()
    assert await i.no_dia(dia) == 0 and await i.ultima("steam:1") is None
    await i.registrar("parado", "steam:1", meia_noite)          # 00:00 conta no dia
    await i.registrar("zerado", "steam:2", T0)
    await i.registrar("parado", "steam:1", meia_noite - 1)      # 23:59:59 da véspera
    await i.registrar("parado", "steam:1", datetime(2026, 3, 11).timestamp())  # dia seguinte
    assert await i.no_dia(dia) == 2
    assert await i.no_dia(dia - timedelta(days=1)) == 1
    assert await i.no_dia(dia + timedelta(days=1)) == 1
    assert await i.ultima("steam:1") == pytest.approx(datetime(2026, 3, 11).timestamp())
    assert await i.ultima("steam:2") == pytest.approx(T0)


async def test_indicacoes_recentes_e_recusas(repos):
    d = repos.indicacoes
    assert await d.recentes(0) == set() and await d.recusas() == {}
    await d.registrar(["steam:1", "nome:jogo-novo"], T0)
    await d.registrar([], T0)
    await d.registrar(["steam:3"], T0 + 100)
    assert await d.recentes(T0) == {"steam:1", "nome:jogo-novo", "steam:3"}
    assert await d.recentes(T0 + 50) == {"steam:3"}
    await d.recusar("steam:1", T0 + 200)
    await d.recusar("steam:1", T0 + 300)
    await d.recusar("nome:jogo-novo", T0 + 300)
    assert await d.recusas() == {"steam:1": 2, "nome:jogo-novo": 1}
    assert await d.recentes(T0 + 250) == {"steam:1", "nome:jogo-novo"}


class _Bib:
    aproximada = True
    aviso = ""

    def jogos(self):
        return []

    def achar(self, nome, limite=3):
        if not nome.startswith("Red Dead"):
            return []
        return [(tipos.Jogo("steam:1174180", nome, appid=1174180), 1.0)]


async def test_aplicar_seed_uma_vez(repos):
    from magi.games.seed import aplicar_seed

    assert await aplicar_seed(repos.status, _Bib()) == 15
    assert (await repos.status.get("steam:1174180")).status == "zerado"
    assert (await repos.status.get("local:undertale")).gosto == 1
    assert await aplicar_seed(repos.status, _Bib()) == 0
    assert len(await repos.status.todos()) == 15

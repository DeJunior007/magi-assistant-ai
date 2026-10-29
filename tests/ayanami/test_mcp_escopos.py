"""CA-P7, CA-P8, CA-P9 (ayanami-plataforma spec §4; DSP3–DSP5): escopos novos, ``tools/list`` por
token, módulos ``ayanami.mcp_tools`` e auditoria ``escopo= ms= bytes=`` / ``alvo=`` / ``q=``."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Annotated, Any

import httpx2
import psycopg
import pytest
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from procrastinate import testing
from pydantic import Field

from ayanami import fila, mcp_tools
from ayanami.api.app import criar_app
from ayanami.api.auth import ESCOPOS_PADRAO, criar_dispositivo
from ayanami.config import de_dict
from ayanami.mcp_server import (
    ESCOPO_DAS_TOOLS,
    ESCOPO_DAS_TOOLS_ANTIGAS,
    resumo_auditoria,
)
from ayanami.mcp_tools._base import registrar_stub
from ayanami.migrar import migrar
from ayanami.relogio import RelogioFalso

URL_BASE = "https://ayanami.exemplo.ts.net"
# tabela da spec §4 (nome → escopo)
TABELA = {
    "ci_falhas": "dev-ler", "ci_log_resumo": "dev-ler", "pr_status": "dev-ler", "ci_deploys": "dev-ler",
    "sessoes_ultimas": "dev-ler", "sessoes_buscar": "dev-ler", "sessoes_pendencias": "dev-ler",
    "codigo_buscar": "codigo-ler", "codigo_simbolo": "codigo-ler", "codigo_semelhante": "codigo-ler",
    "ops_status": "ops-ler", "ops_incidentes": "ops-ler", "ops_backup": "ops-ler", "ops_filas": "ops-ler",
    "web_buscar": "web", "rss_novidades": "web", "rss_assinar": "web",
    "memoria_diario": "pessoal-ler",
    "sql_schema": "prod-ler", "sql_ler": "prod-ler", "prod_erros": "prod-ler",
    "email_buscar": "email-ler", "email_importantes": "email-ler",
}
ANTIGAS_PADRAO = {"noticias_buscar", "noticias_ultimas", "tarefas_listar", "tarefa_ver", "estado",
                  "tarefa_criar", "tarefa_cancelar", "servidor"}
TODOS_ESCOPOS = ["ler", "tarefas", "dev-ler", "codigo-ler", "ops-ler", "web", "pessoal-ler",
                 "prod-ler", "email-ler"]
D13_MCP = ["ler", "tarefas", "dev-ler", "codigo-ler", "ops-ler", "web"]
SQL_FALSO = "SELECT segredo_falso_xyz FROM clientes_falsos"


# --------------------------------------------------------------------------- CA-P9 (sem banco)


def test_ca_p9_escopo_das_tools_cobre_a_tabela():
    assert ESCOPO_DAS_TOOLS == {**ESCOPO_DAS_TOOLS_ANTIGAS, **TABELA}
    assert mcp_tools.escopo_das_tools() == TABELA
    nomes = [m.__name__.rsplit(".", 1)[1] for m in mcp_tools.MODULOS]
    assert nomes == ["ci", "sessoes", "codigo", "ops", "web", "rss", "pessoal", "prod", "email"]
    for m in mcp_tools.MODULOS:
        assert m.TOOLS and set(m.TOOLS.items()) <= set(TABELA.items()), m.__name__
        assert callable(m.registrar) and "dono:" in (m.__doc__ or "")


class _McpFalso:
    def __init__(self) -> None:
        self.nomes: list[str] = []

    def tool(self, name: str, description: str = "") -> Any:
        def deco(fn: Any) -> Any:
            self.nomes.append(name)
            return fn
        return deco


def test_ca_p9_so_registra_tool_com_escopo_ligado():
    mcp, srv = _McpFalso(), SimpleNamespace(escopos=frozenset({"dev-ler"}))
    for m in mcp_tools.MODULOS:
        m.registrar(mcp, srv)
    assert set(mcp.nomes) == {n for n, e in TABELA.items() if e == "dev-ler"}
    vazio = _McpFalso()
    assert registrar_stub(vazio, SimpleNamespace(escopos=frozenset({""})), {"sem": ""}, "X") == []
    assert vazio.nomes == []


def test_escopos_padrao_d13():
    assert {"ops-ler", "web", "pessoal-ler", "sessoes-escrever"} <= set(ESCOPOS_PADRAO["pc"])
    assert {"ops-ler", "web", "pessoal-ler"} <= set(ESCOPOS_PADRAO["celular"])
    assert "sessoes-escrever" not in ESCOPOS_PADRAO["celular"]
    for tipo, escopos in ESCOPOS_PADRAO.items():
        assert not {"prod-ler", "email-ler"} & set(escopos), tipo


def test_resumo_auditoria_hash_curto_sem_texto_livre():
    r = resumo_auditoria("prod-ler", 12, 345, "x", recurso="loja\nfalsa", livre=SQL_FALSO)
    q = hashlib.sha256(SQL_FALSO.encode()).hexdigest()[:8]
    assert r == f"escopo=prod-ler ms=12 bytes=345 alvo=loja_falsa q={q} x"
    assert "segredo_falso_xyz" not in r
    assert resumo_auditoria("ler", 0, 0) == "escopo=ler ms=0 bytes=0"


# --------------------------------------------------------------------------- CA-P7/CA-P8 (pg)


class _Db:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self.dsn) as conn:
            yield conn


@pytest.fixture
def db(pg_nova_base) -> _Db:
    dsn = pg_nova_base("ayanami_mcp_escopos")
    with psycopg.connect(dsn) as conn:
        migrar(conn)
    return _Db(dsn)


def _token(db: _Db, nome: str, escopos: list[str]) -> str:
    with db.connection() as conn:
        token, _ = criar_dispositivo(conn, nome, "mcp", escopos)
    return token


def _app(db: _Db, escopos: list[str]) -> Any:
    relogio = RelogioFalso(datetime(2026, 10, 29, 12, 0, tzinfo=UTC))
    app = criar_app(de_dict({"geral": {"url_base": URL_BASE}, "mcp": {"escopos": escopos}}), db, relogio)
    app.state.ctx.extras["fila"] = fila.montar(None, testing.InMemoryConnector(), periodicas=False)
    return app


@asynccontextmanager
async def _sessao(app: Any, token: str):
    async with app.router.lifespan_context(app):
        async with httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), timeout=10,
                                      headers={"Authorization": f"Bearer {token}"}) as http:
            async with Client(streamable_http_client("http://127.0.0.1/mcp/", http_client=http)) as cli:
                yield cli


async def _nomes(db: _Db, escopos: list[str], token: str) -> set[str]:
    async with _sessao(_app(db, escopos), token) as cli:  # session_manager roda uma vez por app
        return {t.name for t in (await cli.list_tools()).tools}


def _texto(res: Any) -> str:
    return " ".join(getattr(c, "text", "") for c in res.content)


def _auditoria(db: _Db) -> list[tuple]:
    with db.connection() as conn:
        return conn.execute("SELECT alvo, ok, resumo FROM auditoria WHERE tipo = 'mcp'"
                            " ORDER BY id").fetchall()


@pytest.mark.pg
async def test_ca_p7_tools_list_por_token(db):
    d13 = await _nomes(db, TODOS_ESCOPOS, _token(db, "claude-code", D13_MCP))
    assert {"ci_falhas", "codigo_buscar", "ops_status", "web_buscar"} <= d13
    assert not {"sql_ler", "email_buscar", "memoria_diario"} & d13
    sem_dev = await _nomes(db, TODOS_ESCOPOS, _token(db, "sem-dev", ["ler", "codigo-ler"]))
    assert not any(n.startswith(("ci_", "pr_", "sessoes_")) for n in sem_dev) and "codigo_buscar" in sem_dev
    assert await _nomes(db, TODOS_ESCOPOS, _token(db, "antigo", ["ler", "tarefas"])) == ANTIGAS_PADRAO
    # escopo fora de [mcp] escopos nem registra, mesmo com o token tendo o escopo
    so_ler = await _nomes(db, ["ler", "tarefas"], _token(db, "tudo", TODOS_ESCOPOS))
    assert so_ler == ANTIGAS_PADRAO


def _app_com_prod_teste(db: _Db) -> Any:
    app = _app(db, TODOS_ESCOPOS)
    srv = app.state.ctx.extras["mcp"]

    @srv.mcp.tool()
    async def prod_teste(projeto: Annotated[str, Field(max_length=64)], sql: str) -> dict[str, Any]:
        """Tool só do teste: usa ``chamar`` como a ``sql_ler`` real (P1.5) vai usar."""
        async def corpo(_: int | None) -> Any:
            return {"colunas": ["n"], "linhas": [[1]]}
        return await srv.chamar("sql_ler", "prod-ler", "", corpo, recurso=projeto, livre=sql)

    return app


@pytest.mark.pg
async def test_ca_p8_escopo_faltando_e_auditoria(db):
    async with _sessao(_app_com_prod_teste(db), _token(db, "claude-code", D13_MCP)) as cli:
        r = await cli.call_tool("sql_ler", {})
        assert r.is_error and "escopo: falta 'prod-ler'" in _texto(r)
        r = await cli.call_tool("prod_teste", {"projeto": "loja", "sql": SQL_FALSO})
        assert r.is_error and "escopo: falta 'prod-ler'" in _texto(r)
        assert not (await cli.call_tool("noticias_ultimas", {})).is_error
    async with _sessao(_app_com_prod_teste(db), _token(db, "com-prod", [*D13_MCP, "prod-ler"])) as cli:
        assert not (await cli.call_tool("prod_teste", {"projeto": "loja", "sql": SQL_FALSO})).is_error
        r = await cli.call_tool("sql_ler", {})
        assert r.is_error and "nao_implementado (dono: P1.5, P1.6)" in _texto(r)

    linhas = _auditoria(db)
    q = hashlib.sha256(SQL_FALSO.encode()).hexdigest()[:8]
    assert linhas[0][:2] == ("sql_ler", False) and linhas[0][2].startswith("escopo=prod-ler ")
    assert linhas[1][:2] == ("sql_ler", False) and f"alvo=loja q={q}" in linhas[1][2]
    ok = [x for x in linhas if x[0] == "noticias_ultimas"][0]
    assert ok[1] is True and re.match(r"^escopo=ler ms=\d+ bytes=\d+ ", ok[2])
    assert linhas[3][:2] == ("sql_ler", True)
    assert re.match(rf"^escopo=prod-ler ms=\d+ bytes=[1-9]\d* alvo=loja q={q}$", linhas[3][2])
    assert linhas[4][:2] == ("sql_ler", False)
    assert not any("segredo_falso_xyz" in resumo or "SELECT" in resumo for *_, resumo in linhas)

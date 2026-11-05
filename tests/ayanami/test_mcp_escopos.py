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
    "web_buscar": "web", "rss_novidades": "web", "rss_assinar": "web",
    "memoria_diario": "pessoal-ler",
    "email_buscar": "email-ler", "email_importantes": "email-ler",
    # ideias-assistente spec §4 (CA-I7)
    "memoria_buscar": "pessoal-ler", "nota_criar": "pessoal-escrever", "gatilho_criar": "pessoal-escrever",
    "compras_ver": "pessoal-ler", "compras_editar": "pessoal-escrever",
    "desejos_ver": "pessoal-ler", "desejo_criar": "pessoal-escrever",
    "agenda_ver": "pessoal-ler",
    "encomendas_ver": "pessoal-ler", "encomenda_criar": "pessoal-escrever",
    "clima_hoje": "pessoal-ler",
    "jogos_desejo_ver": "pessoal-ler", "onde_assistir": "pessoal-ler",
    "progresso_marcar": "pessoal-escrever", "onde_parei": "pessoal-ler",
    "lazer_semana": "pessoal-ler", "backlog": "pessoal-ler",
    "revisao_proxima": "pessoal-ler", "revisao_responder": "pessoal-escrever",
    "estudo_criar": "pessoal-escrever",
}
ANTIGAS_PADRAO = {"noticias_buscar", "noticias_ultimas", "tarefas_listar", "tarefa_ver", "estado",
                  "tarefa_criar", "tarefa_cancelar", "servidor"}
TODOS_ESCOPOS = ["ler", "tarefas", "web", "pessoal-ler", "email-ler", "pessoal-escrever"]
D13_MCP = ["ler", "tarefas", "web"]  # D13 revisto (P0.7)
CONSULTA_FALSA = "boleto segredo_falso_xyz do banco falso"


# --------------------------------------------------------------------------- CA-P9 (sem banco)


def test_ca_p9_escopo_das_tools_cobre_a_tabela():
    assert ESCOPO_DAS_TOOLS == {**ESCOPO_DAS_TOOLS_ANTIGAS, **TABELA}
    assert mcp_tools.escopo_das_tools() == TABELA
    nomes = [m.__name__.rsplit(".", 1)[1] for m in mcp_tools.MODULOS]
    assert nomes == ["web", "rss", "pessoal", "email", "notas", "listas", "lazer", "revisao"]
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


def test_ca_i7_nenhuma_tool_de_gastos_cofre_documentos_ou_casa():  # DSI4
    for nome in ESCOPO_DAS_TOOLS:
        assert not re.search("gasto|cofre|documento|casa", nome), nome
    assert "pessoal-escrever" not in D13_MCP


def test_ca_p9_so_registra_tool_com_escopo_ligado():
    mcp, srv = _McpFalso(), SimpleNamespace(escopos=frozenset({"web"}))
    for m in mcp_tools.MODULOS:
        m.registrar(mcp, srv)
    assert set(mcp.nomes) == {n for n, e in TABELA.items() if e == "web"}
    vazio = _McpFalso()
    assert registrar_stub(vazio, SimpleNamespace(escopos=frozenset({""})), {"sem": ""}, "X") == []
    assert vazio.nomes == []


def test_escopos_padrao_d13():
    assert {"web", "pessoal-ler"} <= set(ESCOPOS_PADRAO["pc"])
    assert {"web", "pessoal-ler"} <= set(ESCOPOS_PADRAO["celular"])
    podados = {"ops-ler", "sessoes-escrever", "dev-ler", "codigo-ler", "prod-ler"}  # P0.7
    for tipo, escopos in ESCOPOS_PADRAO.items():
        assert not ({"email-ler"} | podados) & set(escopos), tipo


def test_resumo_auditoria_hash_curto_sem_texto_livre():
    r = resumo_auditoria("email-ler", 12, 345, "x", recurso="INBOX\nfalsa", livre=CONSULTA_FALSA)
    q = hashlib.sha256(CONSULTA_FALSA.encode()).hexdigest()[:8]
    assert r == f"escopo=email-ler ms=12 bytes=345 alvo=INBOX_falsa q={q} x"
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
    assert {"web_buscar", "rss_novidades"} <= d13
    assert not {"email_buscar", "memoria_diario"} & d13
    assert ANTIGAS_PADRAO <= d13
    assert await _nomes(db, TODOS_ESCOPOS, _token(db, "antigo", ["ler", "tarefas"])) == ANTIGAS_PADRAO
    # escopo fora de [mcp] escopos nem registra, mesmo com o token tendo o escopo
    so_ler = await _nomes(db, ["ler", "tarefas"], _token(db, "tudo", TODOS_ESCOPOS))
    assert so_ler == ANTIGAS_PADRAO


@pytest.mark.pg
async def test_ca_i7_tools_list_das_ideias(db):
    """``pessoal-ler`` lista a busca e não a escrita; ``+pessoal-escrever`` lista a escrita (DSI3). O
    token no padrão D13 revisto não tem ``pessoal-ler`` (ver *Sobras* da I0.1): não lista nenhuma."""
    d13 = await _nomes(db, TODOS_ESCOPOS, _token(db, "padrao", D13_MCP))
    assert not {"memoria_buscar", "nota_criar"} & d13
    leitor = await _nomes(db, TODOS_ESCOPOS, _token(db, "leitor", [*D13_MCP, "pessoal-ler"]))
    assert {"memoria_buscar", "compras_ver", "onde_assistir", "revisao_proxima"} <= leitor
    assert not {"nota_criar", "gatilho_criar", "compras_editar", "progresso_marcar", "estudo_criar"} & leitor
    escritor = await _nomes(db, TODOS_ESCOPOS, _token(db, "escritor", [*D13_MCP, "pessoal-escrever"]))
    assert "nota_criar" in escritor and "memoria_buscar" not in escritor
    # fora de [mcp] escopos nem registra, mesmo com o escopo no token
    assert "nota_criar" not in await _nomes(db, D13_MCP, _token(db, "tudo", TODOS_ESCOPOS))


@pytest.mark.pg
async def test_ca_i8_escrita_sem_pessoal_escrever(db):
    async with _sessao(_app(db, TODOS_ESCOPOS), _token(db, "so-leitura", [*D13_MCP, "pessoal-ler"])) as cli:
        r = await cli.call_tool("nota_criar", {})
        assert r.is_error and "escopo: falta 'pessoal-escrever'" in _texto(r)
    linhas = _auditoria(db)
    assert len(linhas) == 1
    assert linhas[0][:2] == ("nota_criar", False)
    assert linhas[0][2].startswith("escopo=pessoal-escrever ")
    token = _token(db, "com-escrita", [*D13_MCP, "pessoal-escrever"])
    async with _sessao(_app(db, TODOS_ESCOPOS), token) as cli:
        r = await cli.call_tool("nota_criar", {})
        assert r.is_error and "nao_implementado (dono: IN2.1)" in _texto(r)


def _app_com_email_teste(db: _Db) -> Any:
    app = _app(db, TODOS_ESCOPOS)
    srv = app.state.ctx.extras["mcp"]

    @srv.mcp.tool()
    async def email_teste(pasta: Annotated[str, Field(max_length=64)], consulta: str) -> dict[str, Any]:
        """Tool só do teste: usa ``chamar`` como a ``email_buscar`` real (P2.5) vai usar."""
        async def corpo(_: int | None) -> Any:
            return {"itens": [{"assunto": "falso"}]}
        return await srv.chamar("email_buscar", "email-ler", "", corpo, recurso=pasta, livre=consulta)

    return app


@pytest.mark.pg
async def test_ca_p8_escopo_faltando_e_auditoria(db):
    async with _sessao(_app_com_email_teste(db), _token(db, "claude-code", D13_MCP)) as cli:
        r = await cli.call_tool("email_buscar", {})
        assert r.is_error and "escopo: falta 'email-ler'" in _texto(r)
        r = await cli.call_tool("email_teste", {"pasta": "INBOX", "consulta": CONSULTA_FALSA})
        assert r.is_error and "escopo: falta 'email-ler'" in _texto(r)
        assert not (await cli.call_tool("noticias_ultimas", {})).is_error
    async with _sessao(_app_com_email_teste(db), _token(db, "com-email", [*D13_MCP, "email-ler"])) as cli:
        ok = await cli.call_tool("email_teste", {"pasta": "INBOX", "consulta": CONSULTA_FALSA})
        assert not ok.is_error
        r = await cli.call_tool("email_buscar", {})
        assert r.is_error and "nao_implementado (dono: P2.5)" in _texto(r)

    linhas = _auditoria(db)
    q = hashlib.sha256(CONSULTA_FALSA.encode()).hexdigest()[:8]
    assert linhas[0][:2] == ("email_buscar", False) and linhas[0][2].startswith("escopo=email-ler ")
    assert linhas[1][:2] == ("email_buscar", False) and f"alvo=INBOX q={q}" in linhas[1][2]
    ok = [x for x in linhas if x[0] == "noticias_ultimas"][0]
    assert ok[1] is True and re.match(r"^escopo=ler ms=\d+ bytes=\d+ ", ok[2])
    assert linhas[3][:2] == ("email_buscar", True)
    assert re.match(rf"^escopo=email-ler ms=\d+ bytes=[1-9]\d* alvo=INBOX q={q}$", linhas[3][2])
    assert linhas[4][:2] == ("email_buscar", False)
    assert not any("segredo_falso_xyz" in resumo or "boleto" in resumo for *_, resumo in linhas)

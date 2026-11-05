"""CA-I4 (ideias-assistente spec §3, com os stubs da I0.1): cada rota da tabela exige o escopo dela
(token sem → 403; com → 501 enquanto a tarefa dona não troca o stub), ``ESCOPO_DE_ROTA`` cobre
exatamente as rotas novas e ``gastos`` só está no padrão ``celular``. + ``IntentId`` da §13."""

from __future__ import annotations

import importlib
import re
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
import psycopg
import pytest

from ayanami.api.app import ROTEADORES, criar_app
from ayanami.api.auth import ESCOPO_DE_ROTA, ESCOPOS_PADRAO, Exigencia, criar_dispositivo
from ayanami.config import de_dict
from ayanami.migrar import migrar
from ayanami.relogio import RelogioFalso
from magi.common.contracts import IntentId

MODULOS = ("sinais", "presenca", "notas", "compras", "gastos", "cofre", "datas")
# tabela da spec §3: (método, caminho) → escopo, dono do stub
TABELA = {
    ("POST", "/v1/sinais"): ("sinais", "IN1.1"),
    ("GET", "/v1/presenca"): ("feed", "IN1.1"),
    ("POST", "/v1/presenca/foco"): ("sinais", "IP1.1"),
    ("DELETE", "/v1/presenca/foco"): ("sinais", "IP1.1"),
    ("POST", "/v1/porteiro/{id}/adiada"): ("sinais", "IN1.2"),
    ("POST", "/v1/notas"): ("pessoal-escrever", "IN2.1"),
    ("GET", "/v1/notas"): ("pessoal-ler", "IN2.2"),
    ("DELETE", "/v1/notas/{id}"): ("pessoal-escrever", "IN2.1"),
    ("POST", "/v1/notas/{id}/transcricao"): ("pessoal-escrever", "IA3.1"),
    ("GET", "/v1/compras"): ("pessoal-ler", "IV3.1"),
    ("POST", "/v1/compras/sincronizar"): ("pessoal-escrever", "IV3.1"),
    ("POST", "/v1/gastos"): ("gastos", "IV5.1"),
    ("GET", "/v1/gastos/total"): ("gastos", "IV5.1"),
    ("GET", "/v1/cofre"): ("pessoal-ler", "IP2.1"),
    ("POST", "/v1/cofre/{id}"): ("pessoal-escrever", "IP2.1"),
    ("DELETE", "/v1/cofre/{id}"): ("pessoal-escrever", "IP2.1"),
    ("GET", "/v1/datas"): ("pessoal-ler", "IV4.1"),
    ("GET", "/v1/widget"): ("feed", "IP4.1"),
}
# §13, só a coluna Intent (as frases vêm com a tarefa dona)
INTENTS = (
    "nota.criar", "memoria.buscar", "gatilho.criar", "compras.por", "compras.ver", "compras.enviar",
    "foco.ligar", "foco.desligar", "progresso.marcar", "assistir.comecar", "lazer.onde_assistir",
    "lazer.onde_parei", "lazer.backlog", "agenda.ver", "manutencao.feita", "gastos.total",
    "encomendas.ver", "bem_estar.bebi", "dormir.hoje_nao", "revisao.comecar", "youtube.resumir",
    "tela.guardar", "esquece", "cofre.ver",
)


def _rotas_dos_modulos() -> set[tuple[str, str]]:
    return {
        (m, r.path)
        for nome in MODULOS
        for r in importlib.import_module(f"ayanami.api.{nome}").router.routes
        for m in r.methods
        if m != "HEAD"
    }


def test_escopo_de_rota_cobre_exatamente_as_rotas_novas():
    assert set(MODULOS) <= set(ROTEADORES)
    assert _rotas_dos_modulos() == set(TABELA)
    for rota, (escopo, _) in TABELA.items():
        assert ESCOPO_DE_ROTA[rota] == Exigencia(escopos=(escopo,)), rota


def test_escopos_padrao():
    assert {"sinais", "pessoal-escrever"} <= set(ESCOPOS_PADRAO["pc"])
    assert {"sinais", "pessoal-escrever", "gastos"} <= set(ESCOPOS_PADRAO["celular"])
    assert [t for t, es in ESCOPOS_PADRAO.items() if "gastos" in es] == ["celular"]
    assert not {"sinais", "pessoal-escrever", "gastos"} & set(ESCOPOS_PADRAO["mcp"])  # DSI3, DSI4
    assert not {"sinais", "pessoal-escrever", "gastos"} & set(ESCOPOS_PADRAO["casa"])


def test_intent_id_da_secao_13():
    valores = {i.value for i in IntentId}
    assert set(INTENTS) <= valores
    assert len({m for m in IntentId.__members__}) == len(IntentId)  # nenhum virou apelido de outro


# --------------------------------------------------------------------------- com banco


class _Db:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        with psycopg.connect(self.dsn) as conn:
            yield conn


@pytest.fixture
def db(pg_nova_base) -> _Db:
    dsn = pg_nova_base("ayanami_rotas_ideias")
    with psycopg.connect(dsn) as conn:
        migrar(conn)
    return _Db(dsn)


def _cliente(app, db: _Db, nome: str, escopos: list[str]) -> httpx.AsyncClient:
    with db.connection() as conn:
        token, _ = criar_dispositivo(conn, nome, "celular", escopos)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("100.64.0.1", 1)),
                             base_url="http://t", headers={"Authorization": f"Bearer {token}"})


def _app(db: _Db):
    return criar_app(de_dict({"geral": {"url_base": "https://x.exemplo.ts.net"}}), db, RelogioFalso())


def _pedir(cl: httpx.AsyncClient, metodo: str, caminho: str):
    c = re.sub(r"\{[^}]+\}", "01J0000000000000000000000X", caminho)
    return cl.request(metodo, c, json={} if metodo == "POST" else None)


@pytest.mark.pg
@pytest.mark.parametrize(("rota", "dado"), TABELA.items(), ids=[f"{m} {c}" for m, c in TABELA])
async def test_cada_rota_exige_o_escopo_dela(db, rota, dado):
    escopo, dono = dado
    app = _app(db)
    outros = sorted({e for e, _ in TABELA.values()} - {escopo})
    async with _cliente(app, db, "sem-o-escopo", outros) as cl:
        r = await _pedir(cl, *rota)
    assert r.status_code == 403, r.text
    assert r.json()["erro"] == "escopo_faltando"
    async with _cliente(app, db, "com-o-escopo", [escopo]) as cl:
        r = await _pedir(cl, *rota)
    assert r.status_code == 501, r.text
    assert r.json()["erro"] == "nao_implementado" and dono in r.json()["msg"]


@pytest.mark.pg
async def test_sem_token_e_401(db):
    app = _app(db)
    transporte = httpx.ASGITransport(app=app, client=("100.64.0.1", 1))
    async with httpx.AsyncClient(transport=transporte, base_url="http://t") as cl:
        for rota in TABELA:
            assert (await _pedir(cl, *rota)).status_code == 401, rota

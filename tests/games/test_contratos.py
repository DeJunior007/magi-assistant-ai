"""Contratos da biblioteca de jogos (IL6.0, spec §17.1–§17.3, §17.5, §17.9).

Os marcados com ``db`` aplicam as migrações num schema temporário do ``MAGI_DB_DSN`` (o
``ayanami-pg-teste``); sem banco no ar eles são pulados.
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import logging
import tomllib
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

from magi.common.config import ConfigError
from magi.common.contracts import IntentId
from magi.games import tipos
from magi.games.config import GamesConfig
from magi.memory import migrate as mig

ROOT = Path(__file__).resolve().parents[2]

STUBS = [
    "magi.games.appinfo", "magi.games.colecoes", "magi.games.biblioteca", "magi.games.sessoes",
    "magi.games.seed", "magi.games.protondb", "magi.games.loja", "magi.games.hltb",
    "magi.games.pontuacao", "magi.games.indicar", "magi.games.novos", "magi.games.iniciativa",
    "magi.games.servico", "magi.memory.game_status_repo", "magi.agent.tools.jogos",
    "magi.core.actions.jogos",
]


# --- tipos -----------------------------------------------------------------------------------


def test_tipos_congelados_com_padroes():
    j = tipos.Jogo("steam:1", "X")
    assert (j.appid, j.instalado, j.minutos, j.conquistas) == (None, False, None, None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        j.nome = "Y"  # type: ignore[misc]
    assert tipos.StatusJogo("steam:1", "X").fonte == "fala"
    assert tipos.Preco(100).moeda == "BRL"
    assert tipos.Pedido().tipo == "hoje"
    assert tipos.Resposta("oi") == tipos.Resposta("oi", "", True)
    ind = tipos.Indicacao("X", "novo", "porque sim")
    assert ind.chave is None and ind.pontos == 0.0
    for cls in (tipos.Jogo, tipos.StatusJogo, tipos.Duracao, tipos.Preco, tipos.InfoLoja,
                tipos.Parcela, tipos.Conta, tipos.Indicacao, tipos.Pedido, tipos.Resposta):
        assert hasattr(cls, "__slots__"), cls


def test_chaves_dsj2():
    assert tipos.chave_steam(1174180) == "steam:1174180"
    assert tipos.chave_local("Kingdom Come: Deliverance II") == "local:kingdom-come-deliverance-2"
    assert tipos.STATUS == ("zerado", "jogando", "largado", "nao_curti", "quero_jogar", "nunca_abri")


def test_protocolos_runtime_checkable():
    class Hl:
        async def duracao(self, nome, chave):
            return None

        def get(self, chave):
            return None

    assert isinstance(Hl(), tipos.Hltb)
    assert not isinstance(Hl(), tipos.FonteLoja)


@pytest.mark.parametrize("mod", STUBS)
def test_stubs_importam(mod):
    importlib.import_module(mod)


def test_assinaturas_principais():
    from magi.games import biblioteca, iniciativa, seed, servico

    params = list(inspect.signature(seed.aplicar_seed).parameters)
    assert params == ["repo", "biblioteca", "caminho", "versao"]
    assert seed.SEED_PATH.is_file()
    assert list(inspect.signature(biblioteca.BibliotecaLocal).parameters) == [
        "steam_root", "steam", "custom", "conhecidos", "sessoes", "agora"]
    assert list(inspect.signature(servico.ServicoJogos).parameters) == [
        "biblioteca", "status", "sessoes", "indicacoes", "loja", "hltb", "pesquisa", "cfg", "agora",
        "lembrar", "pesos_tag"]
    assert list(inspect.signature(iniciativa.IniciativaJogos).parameters)[-1] == "dormir"
    assert iniciativa.FINAL_RE.search("Watched the Credits")
    assert iniciativa.FINAL_RE.search("Zerou a campanha")
    assert iniciativa.FINAL_RE.search("Finished the story")
    assert not iniciativa.FINAL_RE.search("Primeiro tiro")


def test_intents_novos():
    assert IntentId.JOGO_MARCAR == "jogo.marcar"
    assert {IntentId.JOGOS_INDICAR, IntentId.JOGOS_PARADOS, IntentId.JOGOS_FAVORITO,
            IntentId.JOGOS_RECUSAR} == {"jogos.indicar", "jogos.parados", "jogos.favorito", "jogos.recusar"}
    from magi.core.actions.jogos import JogosHandler

    assert IntentId.LAZER_BACKLOG.value in JogosHandler.intents


def test_tools_specs():
    from magi.agent.tools import jogos

    assert [t.spec.name for t in (jogos.JogosIndicarTool, jogos.JogosVerTool, jogos.JogosMarcarTool)] == [
        "jogos_indicar", "jogos_ver", "jogos_marcar"]
    assert jogos.JogosMarcarTool.danger is False


# --- config ----------------------------------------------------------------------------------


def test_config_padroes_sem_secao():
    cfg = GamesConfig.de_raw({})
    assert cfg == GamesConfig()
    assert (cfg.enabled, cfg.fala_max, cfg.cota_dia, cfg.proton_esconde) == (True, 3, 1, ("borked",))
    assert GamesConfig.de_raw(None) == GamesConfig()


def test_config_example_igual_aos_padroes():
    data = tomllib.loads((ROOT / "config.example.toml").read_text(encoding="utf-8"))
    assert set(data["games"]) == {f.name for f in dataclasses.fields(GamesConfig)}
    assert GamesConfig.de_raw(data) == GamesConfig()


def test_config_desligada_desconhecida_e_invalida(caplog):
    with caplog.at_level(logging.WARNING):
        cfg = GamesConfig.de_raw({"games": {"enabled": False, "fala_max": 2, "xyz": 1,
                                            "proton_esconde": ["Borked", "bronze"]}})
    assert cfg.enabled is False and cfg.fala_max == 2
    assert cfg.proton_esconde == ("borked", "bronze")
    assert "xyz" in caplog.text
    with pytest.raises(ConfigError):
        GamesConfig.de_raw({"games": {"fala_max": "muitos"}})
    with pytest.raises(ConfigError):
        GamesConfig.de_raw({"games": {"proton_avisa_abaixo": "ouro"}})
    with pytest.raises(ConfigError):
        GamesConfig.de_raw({"games": {"enabled": "sim"}})
    with pytest.raises(ConfigError):
        GamesConfig.de_raw({"games": 3})


# --- seed ------------------------------------------------------------------------------------


def test_seed_toml_d28():
    from magi.games.seed import SEED_PATH

    data = tomllib.loads(SEED_PATH.read_text(encoding="utf-8"))
    assert data["versao"] == 1
    jogos = {j["nome"]: j for j in data["jogo"]}
    zerados = {n for n, j in jogos.items() if j.get("status") == "zerado"}
    assert zerados == {"Red Dead Redemption 2", "Kingdom Come: Deliverance II", "Ghost of Tsushima",
                       "Baldur's Gate 3", "Clair Obscur: Expedition 33", "Metaphor: ReFantazio", "Subnautica"}
    assert jogos["Red Dead Redemption 2"]["gosto"] == 2
    assert {n for n, j in jogos.items() if j.get("gosto") == 1} == {
        "Detroit: Become Human", "Undertale", "Inscryption", "Slay the Princess", "The Forest", "REMATCH",
        "Unturned", "Totally Accurate Battle Simulator"}
    assert all(set(j) <= {"nome", "status", "gosto"} for j in jogos.values())
    assert all(j.get("status") in (None, *tipos.STATUS) for j in jogos.values())
    assert len(data["tags"]) == 10 and data["tags"]["RPG"] == 0.8


# --- banco -----------------------------------------------------------------------------------


@pytest.fixture
def schema():
    name = f"test_jogos_{uuid.uuid4().hex[:10]}"
    try:
        admin = psycopg.connect(mig.dsn_from_env(), autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as exc:
        pytest.skip(f"Postgres indisponível: {exc}")
    try:
        yield name
    finally:
        admin.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(name)))
        admin.close()


@pytest.mark.db
def test_migracao_007_aplica_e_restringe(schema):
    with psycopg.connect(mig.dsn_from_env(), connect_timeout=3) as conn:
        assert "007" in mig.migrate(conn, schema=schema, memories_dim=3, news_dim=2)
        assert mig.migrate(conn, schema=schema) == []
        tabelas = {r[0] for r in conn.execute(
            "SELECT table_name FROM information_schema.tables"
            " WHERE table_schema = %s AND table_name LIKE 'game_%%'",
            [schema]).fetchall()}
        assert tabelas == {"game_status", "game_sessoes", "game_iniciativa", "game_indicacoes", "game_seed"}
        with conn.transaction():
            conn.execute("INSERT INTO game_status (chave, nome, status, gosto, fonte)"
                         " VALUES ('steam:1', 'X', 'zerado', 2, 'fala')")
            conn.execute("INSERT INTO game_indicacoes (chave) VALUES ('nome:jogo-novo')")
            conn.execute("INSERT INTO game_seed (versao) VALUES (1)")
        row = conn.execute("SELECT recusada FROM game_indicacoes").fetchone()
        assert row == (False,)
        for bad in (
            "INSERT INTO game_status (chave, nome, status, fonte) VALUES ('a', 'a', 'platinado', 'fala')",
            "INSERT INTO game_status (chave, nome, gosto, fonte) VALUES ('a', 'a', 3, 'fala')",
            "INSERT INTO game_status (chave, nome, nota, fonte) VALUES ('a', 'a', 0, 'fala')",
            "INSERT INTO game_status (chave, nome, fonte) VALUES ('a', 'a', 'chute')",
            "INSERT INTO game_iniciativa (tipo, chave) VALUES ('outro', 'a')",
        ):
            with pytest.raises(psycopg.errors.CheckViolation):
                with conn.transaction():
                    conn.execute(bad)

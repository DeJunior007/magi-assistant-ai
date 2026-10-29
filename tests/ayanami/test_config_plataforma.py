"""CA-P4, CA-P5 (ayanami-plataforma spec §2) + ``EventoTipo`` novos (§9) e ``urgencia`` do push (DSP9)."""

from __future__ import annotations

import logging
import re
import tomllib
from pathlib import Path

import pytest

from ayanami import config, push
from ayanami.config import ConfigError
from magi.elo.mensagens import EventoTipo

RAIZ = Path(__file__).resolve().parents[2]
EXEMPLO = RAIZ / "deploy" / "ayanami" / "ayanami.example.toml"
ENV_EXEMPLO = RAIZ / "deploy" / "ayanami" / "env.example"
NOVAS = ("plataforma", "web", "rss", "llm_local", "noite", "email")
PODADAS = ("ci", "sessoes", "codigo", "node1", "sandbox", "ops", "audiolivro", "gateway")  # P0.7


def _dados() -> dict:
    return tomllib.loads(EXEMPLO.read_text(encoding="utf-8"))


def _base(**secoes: dict) -> dict:
    return {"geral": {"url_base": "https://x.exemplo"}, **secoes}


# --------------------------------------------------------------------------- CA-P4


def test_exemplo_tem_as_secoes_novas_e_padroes_da_tabela():
    dados = _dados()
    assert set(NOVAS) <= set(dados)
    assert not set(PODADAS) & set(dados)
    cfg = config.de_dict(dados)
    padrao = config.de_dict(_base())
    for nome in NOVAS:
        assert getattr(cfg, nome) == getattr(padrao, nome), nome
    assert cfg.budget.teto_lote_usd == padrao.budget.teto_lote_usd == 1.0


def test_padroes_batem_com_a_spec():
    c = config.de_dict(_base())
    p = c.plataforma
    assert (p.janela, p.cpus_dia, p.cpus_noite, p.ceder_apos_s, p.ceder_max_s, p.ping_ligado) == (
        "00:00-07:00", 3, 6, 2.0, 900, False)
    assert c.web.searxng_url == "http://searxng:8080"
    assert c.web.motores == ("brave", "duckduckgo", "bing", "mojeek", "wikipedia")
    assert (c.rss.ligado, c.rss.miniflux_url) == (False, "http://miniflux:8080")
    ll = c.llm_local
    assert (ll.ligado, ll.url, ll.modelo, ll.timeout_s, ll.tarefas_aprovadas) == (
        False, "http://llm-local:8080/v1", "qwen3-4b-q4_k_m", 600, ())
    assert (c.noite.bom_dia, c.noite.diario, c.noite.aula, c.noite.opt_in_api) == ("05:30", True, True, ())
    assert (c.email.ligado, c.email.servidor, c.email.pastas) == (False, "imap.exemplo.invalid", ("INBOX",))
    assert c.mcp.escopos == ("ler", "tarefas", "web")  # D13 revisto
    assert "email-ler" not in c.mcp.escopos
    for nome in PODADAS:
        assert not hasattr(c, nome), nome


@pytest.mark.parametrize(
    ("secoes", "caminho"),
    [
        ({"plataforma": {"janela": "25:00-07:00"}}, "plataforma.janela"),
        ({"plataforma": {"cpus_noite": 0}}, "plataforma.cpus_noite"),
        ({"noite": {"bom_dia": "5h30"}}, "noite.bom_dia"),
        ({"budget": {"teto_lote_usd": 9.0}}, "budget.teto_lote_usd"),
        ({"mcp": {"escopos": ["ler", "admin"]}}, "mcp.escopos"),
        ({"mcp": {"escopos": ["ler", "ops-ler"]}}, "mcp.escopos"),  # escopo podado
        ({"inventada": {}}, "inventada"),
    ],
)
def test_valores_invalidos_dao_config_error(secoes, caminho):
    with pytest.raises(ConfigError) as e:
        config.de_dict(_base(**secoes))
    assert e.value.caminho == caminho


def test_mcp_aceita_escopos_novos():
    c = config.de_dict(_base(mcp={"escopos": ["ler", "web", "pessoal-ler", "email-ler"]}))
    assert c.mcp.escopos == ("ler", "web", "pessoal-ler", "email-ler")


def test_secao_podada_no_toml_real_sobe_com_aviso(caplog):
    """Um ``ayanami.toml`` antigo com seções que a P0.7 tirou não derruba o boot (aviso e ignora)."""
    dados = _base(ops={"ping_ligado": True, "alvos": {"x": "y"}}, audiolivro={"dir": "/dados/a"},
                  gateway={"servidores": []}, ci={}, sessoes={}, codigo={}, node1={}, sandbox={})
    with caplog.at_level(logging.WARNING, logger="ayanami.config"):
        c = config.de_dict(dados)
    assert c.plataforma.ping_ligado is False
    assert "seções podadas" in caplog.text and "audiolivro" in caplog.text


def _valores(d):
    if isinstance(d, dict):
        for v in d.values():
            yield from _valores(v)
    elif isinstance(d, list):
        for v in d:
            yield from _valores(v)
    elif isinstance(d, str):
        yield d


def test_exemplo_sem_host_real_nem_dominio_de_cliente():
    for v in _valores(_dados()):
        for host in re.findall(r"[\w.-]+\.ts\.net", v):
            assert "exemplo" in host, v
        assert not re.search(r"multivideos\.|gold-?crm\.|wedding\.", v), v
    texto = EXEMPLO.read_text(encoding="utf-8") + ENV_EXEMPLO.read_text(encoding="utf-8")
    for host in re.findall(r"[\w.-]+\.ts\.net", texto):
        assert "exemplo" in host, host


# --------------------------------------------------------------------------- CA-P5


def test_env_example_tem_os_nomes_novos():
    linhas = ENV_EXEMPLO.read_text().splitlines()
    nomes = {ln.split("=", 1)[0] for ln in linhas if ln and not ln.startswith("#")}
    assert set(config.SEGREDOS_PLATAFORMA) <= nomes
    assert set(config.SEGREDOS_PLATAFORMA) == {
        "IMAP_USUARIO", "IMAP_SENHA", "MINIFLUX_TOKEN", "MINIFLUX_DB_SENHA", "SEARXNG_SECRET",
        "BESZEL_AGENTE_CHAVE", "HC_PING_URL"}
    assert set(config.SEGREDOS_FRENTES) == {"email", "rss"}
    assert not {"GITHUB_PAT_RO", "NODE1_SSH_KEY_FILE", "SANDBOX_DSN", "SANDBOX_SAL",
                "OPS_WEBHOOK_TOKEN"} & nomes


def test_sem_segredos_as_frentes_ficam_desligadas_e_o_log_so_tem_nomes(caplog):
    cfg = config.de_dict(_base())
    env = {"POSTGRES_PASSWORD": "x", "IMAP_USUARIO": "valor-falso-imap",
           "MINIFLUX_DB_SENHA": "valor-falso-db"}
    with caplog.at_level(logging.WARNING, logger="ayanami.config"):
        s = config.ler_segredos(cfg, env=env)
    assert set(s.desligadas) == {"email", "rss"}
    assert not s.frente_ligada("email") and not s.frente_ligada("rss")
    # opcionais da plataforma não viram "faltando" (a API não fica degradada por eles)
    assert not set(s.faltando) & set(config.SEGREDOS_PLATAFORMA)
    log = caplog.text
    assert "IMAP_SENHA" in log and "MINIFLUX_TOKEN" in log
    assert "valor-falso" not in log and "valor-falso" not in repr(s)


def test_frentes_ligadas_com_segredos():
    cfg = config.de_dict(_base())
    env = {n: "f" for ns in config.SEGREDOS_FRENTES.values() for n in ns}
    s = config.ler_segredos(cfg, env=env)
    assert s.desligadas == () and s.frente_ligada("email") and s.frente_ligada("rss")


# --------------------------------------------------------------------------- §9 / DSP9


def test_evento_tipo_novos_e_antigos_intactos():
    assert {e.value for e in EventoTipo} >= {
        "tarefa_pronta", "tarefa_falhou", "monitor", "lembrete", "noticia_bomba", "backup_falhou",
        "confirmacao", "dispositivo", "bom_dia.pronto", "aula.pronta", "pesquisa.pronta", "vencimento"}
    assert not {e.value for e in EventoTipo} & {"incidente.aberto", "incidente.fechado", "ci.vermelho",
                                                   "ci.verde"}  # P0.7


def test_urgencia_sobrescreve_a_politica():
    pol = push.POLITICAS["tarefa"]
    assert push.com_urgencia(pol, "high").urgencia == "high"
    assert push.com_urgencia(pol, "high").ttl == pol.ttl
    assert push.com_urgencia(pol, None) is pol and push.com_urgencia(pol, "urgentissimo") is pol

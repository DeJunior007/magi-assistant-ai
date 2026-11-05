"""CA-P11 (ayanami-plataforma spec §6, P0.7): a poda ao aprovado não deixa resto das frentes recusadas.

Recusadas pelo Pedro (APROVACAO-2026-10-29): CI, sessões do Claude Code, código multi-repo, ``sql_ler``/
sandbox, ops/SRE sobre o node 1, gateway MCP de terceiros e o audiolivro no servidor.
"""

from __future__ import annotations

import dataclasses
import importlib
import re
from pathlib import Path

import pytest

from ayanami import config, mcp_tools
from ayanami.api.app import ROTEADORES
from ayanami.api.auth import ESCOPO_DE_ROTA, ESCOPOS_PADRAO, Exigencia
from ayanami.redator import ORIGENS
from magi.elo.mensagens import EventoTipo

RAIZ = Path(__file__).resolve().parents[2]
RECUSADOS = (
    "sessoes-dev", "ops/alerta", "audiolivro", "ci_falhas", "codigo_buscar", "sql_ler", "ops_status",
    "prod-ler", "dev-ler", "codigo-ler", "ops-ler", "OPS_WEBHOOK_TOKEN", "GITHUB_PAT_RO", "SANDBOX_",
    "NODE1_", "incidente.",
)
# Só a lista de seções podadas que o config ainda aceita com aviso (tolerância de uma versão) cita
# nomes recusados; ela se marca com "histórico".
_HISTORICO = re.compile(r"#.*hist[oó]rico", re.IGNORECASE)


def _arquivos() -> list[Path]:
    saida = sorted((RAIZ / "ayanami").rglob("*.py"))
    saida += sorted(p for p in (RAIZ / "deploy" / "ayanami").rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts)
    saida.append(RAIZ / "magi" / "elo" / "mensagens.py")
    return saida


def test_nenhum_nome_recusado_no_codigo_nem_no_deploy():
    achados = []
    for p in _arquivos():
        try:
            texto = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n, linha in enumerate(texto.splitlines(), 1):
            if _HISTORICO.search(linha):
                continue
            for nome in RECUSADOS:
                if nome in linha:
                    achados.append(f"{p.relative_to(RAIZ)}:{n}: {nome}")
    assert achados == []


@pytest.mark.parametrize("modulo", [
    "ayanami.api.sessoes_dev", "ayanami.api.ops", "ayanami.api.audiolivro",
    "ayanami.mcp_tools.ci", "ayanami.mcp_tools.sessoes", "ayanami.mcp_tools.codigo",
    "ayanami.mcp_tools.ops", "ayanami.mcp_tools.prod",
])
def test_modulos_podados_nao_existem(modulo):
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(modulo)


def test_escopo_de_rota_so_com_as_linhas_aprovadas_da_plataforma():
    plataforma = {k: v for k, v in ESCOPO_DE_ROTA.items()
                  if k[1].startswith(("/v1/bom-dia", "/v1/learning"))}
    assert plataforma == {
        ("GET", "/v1/bom-dia/hoje"): Exigencia(escopos=("conversa",)),
        ("GET", "/v1/bom-dia/{data}.opus"): Exigencia(escopos=("conversa",)),
        ("POST", "/v1/learning/obs"): Exigencia(escopos=("backup",), tipos=("pc",)),
    }
    for _, caminho in ESCOPO_DE_ROTA:
        assert not caminho.startswith(("/v1/sessoes-dev", "/v1/ops", "/v1/audiolivro")), caminho


def test_roteadores_e_modulos_mcp():
    assert {"bom_dia", "learning"} <= set(ROTEADORES)
    assert not {"sessoes_dev", "ops", "audiolivro"} & set(ROTEADORES)
    assert [m.__name__.rsplit(".", 1)[1] for m in mcp_tools.MODULOS] == [
        "web", "rss", "pessoal", "email", "notas", "listas", "lazer", "revisao"]  # + ideias-assistente I0.1


def test_escopos_padrao_e_mcp_sem_os_recusados():
    recusados = {"ops-ler", "sessoes-escrever", "dev-ler", "codigo-ler", "prod-ler"}
    for tipo, escopos in ESCOPOS_PADRAO.items():
        assert not recusados & set(escopos), tipo
    assert not recusados & config.ESCOPOS_MCP
    assert config.ESCOPOS_MCP_PADRAO == ("ler", "tarefas", "web")


def test_config_sem_os_campos_que_sairam():
    campos = {f.name for f in dataclasses.fields(config.AyanamiConfig)}
    assert not {"ci", "sessoes", "codigo", "node1", "sandbox", "ops", "audiolivro", "gateway"} & campos
    assert {f.name for f in dataclasses.fields(config.Plataforma)} >= {"ping_ligado"}
    assert set(config.SEGREDOS_FRENTES) == {"email", "rss"}


def test_evento_tipo_e_origens_do_redator():
    valores = {e.value for e in EventoTipo}
    assert not {"incidente.aberto", "incidente.fechado", "ci.vermelho", "ci.verde"} & valores
    assert ORIGENS == {"email", "web", "rss"}

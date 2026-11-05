"""Tools MCP ``lazer``: jogos, onde assistir, progresso e backlog (spec §4, DSI3).

Stub (dono: cada tarefa de :data:`DONOS`): nasce na I0.1 com ``TOOLS`` (nome → escopo, da tabela da
spec §4) e um ``registrar`` que só põe stubs ``nao_implementado``. A tarefa dona troca o stub dela pela
tool real, sem mudar nome nem escopo.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "jogos_desejo_ver": "pessoal-ler",
    "onde_assistir": "pessoal-ler",
    "progresso_marcar": "pessoal-escrever",
    "onde_parei": "pessoal-ler",
    "lazer_semana": "pessoal-ler",
    "backlog": "pessoal-ler",
}
DONOS: dict[str, str] = {
    "jogos_desejo_ver": "IL1.1",
    "onde_assistir": "IL2.2",
    "progresso_marcar": "IL2.1",
    "onde_parei": "IL3.1",
    "lazer_semana": "IL3.1",
    "backlog": "IL3.2",
}


def registrar(mcp: Any, srv: Any) -> None:
    for nome, escopo in TOOLS.items():
        registrar_stub(mcp, srv, {nome: escopo}, DONOS[nome])

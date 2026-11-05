"""Tools MCP ``notas``: caixa de entrada, busca e gatilhos (spec §4, DSI3).

Stub (dono: cada tarefa de :data:`DONOS`): nasce na I0.1 com ``TOOLS`` (nome → escopo, da tabela da
spec §4) e um ``registrar`` que só põe stubs ``nao_implementado``. A tarefa dona troca o stub dela pela
tool real, sem mudar nome nem escopo.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "memoria_buscar": "pessoal-ler",
    "nota_criar": "pessoal-escrever",
    "gatilho_criar": "pessoal-escrever",
}
DONOS: dict[str, str] = {
    "memoria_buscar": "IN2.2",
    "nota_criar": "IN2.1",
    "gatilho_criar": "IN3.1",
}


def registrar(mcp: Any, srv: Any) -> None:
    for nome, escopo in TOOLS.items():
        registrar_stub(mcp, srv, {nome: escopo}, DONOS[nome])

"""Tools MCP ``revisao``: revisão espaçada e estudo dirigido (spec §4, DSI3).

Stub (dono: cada tarefa de :data:`DONOS`): nasce na I0.1 com ``TOOLS`` (nome → escopo, da tabela da
spec §4) e um ``registrar`` que só põe stubs ``nao_implementado``. A tarefa dona troca o stub dela pela
tool real, sem mudar nome nem escopo.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "revisao_proxima": "pessoal-ler",
    "revisao_responder": "pessoal-escrever",
    "estudo_criar": "pessoal-escrever",
}
DONOS: dict[str, str] = {
    "revisao_proxima": "IA1.1",
    "revisao_responder": "IA1.1",
    "estudo_criar": "IA3.3",
}


def registrar(mcp: Any, srv: Any) -> None:
    for nome, escopo in TOOLS.items():
        registrar_stub(mcp, srv, {nome: escopo}, DONOS[nome])

"""Tools MCP ``listas``: compras, desejos, agenda, encomendas e clima (spec §4, DSI3).

Stub (dono: cada tarefa de :data:`DONOS`): nasce na I0.1 com ``TOOLS`` (nome → escopo, da tabela da
spec §4) e um ``registrar`` que só põe stubs ``nao_implementado``. A tarefa dona troca o stub dela pela
tool real, sem mudar nome nem escopo.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "compras_ver": "pessoal-ler",
    "compras_editar": "pessoal-escrever",
    "desejos_ver": "pessoal-ler",
    "desejo_criar": "pessoal-escrever",
    "agenda_ver": "pessoal-ler",
    "encomendas_ver": "pessoal-ler",
    "encomenda_criar": "pessoal-escrever",
    "clima_hoje": "pessoal-ler",
}
DONOS: dict[str, str] = {
    "compras_ver": "IV3.1",
    "compras_editar": "IV3.1",
    "desejos_ver": "IV2.1",
    "desejo_criar": "IV2.1",
    "agenda_ver": "IV4.1",
    "encomendas_ver": "IV5.2",
    "encomenda_criar": "IV5.2",
    "clima_hoje": "IV1.1",
}


def registrar(mcp: Any, srv: Any) -> None:
    for nome, escopo in TOOLS.items():
        registrar_stub(mcp, srv, {nome: escopo}, DONOS[nome])

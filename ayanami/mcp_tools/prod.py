"""Tools MCP ``prod`` (stub; dono: P1.5, P1.6; ayanami-plataforma spec §4, DSP3).

Nasce na P0.2 com ``TOOLS`` (nome → escopo, da tabela da spec §4) e um ``registrar`` que só põe
stubs ``nao_implementado``. A tarefa dona troca o corpo de :func:`registrar` pelas tools reais.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "sql_schema": "prod-ler",
    "sql_ler": "prod-ler",
    "prod_erros": "prod-ler",
}


def registrar(mcp: Any, srv: Any) -> None:
    registrar_stub(mcp, srv, TOOLS, "P1.5, P1.6")

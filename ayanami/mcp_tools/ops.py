"""Tools MCP ``ops`` (stub; dono: P2.4, P2.7; ayanami-plataforma spec §4, DSP3).

Nasce na P0.2 com ``TOOLS`` (nome → escopo, da tabela da spec §4) e um ``registrar`` que só põe
stubs ``nao_implementado``. A tarefa dona troca o corpo de :func:`registrar` pelas tools reais.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "ops_status": "ops-ler",
    "ops_incidentes": "ops-ler",
    "ops_backup": "ops-ler",
    "ops_filas": "ops-ler",
}


def registrar(mcp: Any, srv: Any) -> None:
    registrar_stub(mcp, srv, TOOLS, "P2.4, P2.7")

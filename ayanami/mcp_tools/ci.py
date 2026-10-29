"""Tools MCP ``ci`` (stub; dono: P1.1; ayanami-plataforma spec §4, DSP3).

Nasce na P0.2 com ``TOOLS`` (nome → escopo, da tabela da spec §4) e um ``registrar`` que só põe
stubs ``nao_implementado``. A tarefa dona troca o corpo de :func:`registrar` pelas tools reais.
"""

from __future__ import annotations

from typing import Any

from ayanami.mcp_tools._base import registrar_stub

TOOLS: dict[str, str] = {
    "ci_falhas": "dev-ler",
    "ci_log_resumo": "dev-ler",
    "pr_status": "dev-ler",
    "ci_deploys": "dev-ler",
}


def registrar(mcp: Any, srv: Any) -> None:
    registrar_stub(mcp, srv, TOOLS, "P1.1")

"""Apoio dos módulos de tools MCP (dono: P0.2; ayanami-plataforma spec §4, DSP3).

:func:`registrar_stub` registra, para cada tool de ``TOOLS`` cujo escopo esteja ligado em
``[mcp] escopos`` (``srv.escopos``), uma tool sem parâmetros que passa por ``srv.chamar`` (escopo
checado e auditado) e responde ``is_error`` "nao_implementado (dono: <ID>)". A tarefa dona troca o
stub pela tool real com a entrada da tabela da spec §4, sem mudar o nome nem o escopo.
"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver.exceptions import ToolError


def ligada(srv: Any, escopo: str) -> bool:
    """Tool com ``escopo`` só registra se o escopo estiver em ``[mcp] escopos`` (DSP4)."""
    return bool(escopo) and escopo in srv.escopos


def registrar_stub(mcp: Any, srv: Any, tools: dict[str, str], dono: str) -> list[str]:
    """Registra os stubs ligados; devolve os nomes registrados."""
    feitas: list[str] = []
    for nome, escopo in tools.items():
        if not ligada(srv, escopo):
            continue
        mcp.tool(name=nome, description=f"Ainda não implementada (dono: {dono}).")(
            _stub(srv, nome, escopo, dono))
        feitas.append(nome)
    return feitas


def _stub(srv: Any, nome: str, escopo: str, dono: str) -> Any:
    async def tool() -> dict[str, Any]:
        async def corpo(_: int | None) -> Any:
            raise ToolError(f"nao_implementado (dono: {dono})")
        return await srv.chamar(nome, escopo, "", corpo)

    tool.__name__ = nome
    return tool

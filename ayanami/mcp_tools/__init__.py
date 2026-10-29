"""Módulos de tools MCP da plataforma (dono: P0.2; ayanami-plataforma spec §4, DSP3).

Cada módulo de :data:`MODULOS` expõe ``TOOLS: dict[str, str]`` (nome → escopo) e
``registrar(mcp, srv)``. O ``ayanami.mcp_server`` só itera :data:`MODULOS`; ``ESCOPO_DAS_TOOLS`` =
tools antigas ∪ :func:`escopo_das_tools`.
"""

from __future__ import annotations

from ayanami.mcp_tools import ci, codigo, email, ops, pessoal, prod, rss, sessoes, web

MODULOS = (ci, sessoes, codigo, ops, web, rss, pessoal, prod, email)


def escopo_das_tools() -> dict[str, str]:
    """``TOOLS`` de todos os módulos; nome repetido é erro."""
    tudo: dict[str, str] = {}
    for m in MODULOS:
        repetidas = set(tudo) & set(m.TOOLS)
        if repetidas:
            raise ValueError(f"tool repetida em {m.__name__}: {sorted(repetidas)}")
        tudo.update(m.TOOLS)
    return tudo

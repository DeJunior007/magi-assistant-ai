"""Cofre de afeto (só rota, nunca tool MCP: DSI4) (stub; dono: IP2.1; spec §3).

Nasce na I0.1 só com as linhas de :data:`ayanami.api.auth.ESCOPO_DE_ROTA` respondendo
``501 nao_implementado``. A tarefa dona troca cada stub pela rota real da tabela da spec §3.
"""

from __future__ import annotations

from fastapi import APIRouter

from ayanami.api.auth import rota_stub

router = APIRouter()

rota_stub(router, "GET", "/v1/cofre", "IP2.1")
rota_stub(router, "POST", "/v1/cofre/{id}", "IP2.1")
rota_stub(router, "DELETE", "/v1/cofre/{id}", "IP2.1")

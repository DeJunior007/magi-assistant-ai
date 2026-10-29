"""``POST /v1/sessoes-dev`` (stub; dono: P1.2; ayanami-plataforma spec §6).

Nasce na P0.2 só com a linha de :data:`ayanami.api.auth.ESCOPO_DE_ROTA` registrada como
``501 nao_implementado``. A P1.2 troca pela rota real (``201 {id}``, ``uid`` idempotente, redigido).
"""

from __future__ import annotations

from fastapi import APIRouter

from ayanami.api.auth import rota_stub

router = APIRouter()

rota_stub(router, "POST", "/v1/sessoes-dev", "P1.2")

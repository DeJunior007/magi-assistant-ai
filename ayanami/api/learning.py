"""``POST /v1/learning/obs`` (stub; dono: P3.3; ayanami-plataforma spec §6).

Nasce na P0.2 só com a linha de :data:`ayanami.api.auth.ESCOPO_DE_ROTA` registrada como
``501 nao_implementado``. A P3.3 troca pela rota real (``{gravadas}``).
"""

from __future__ import annotations

from fastapi import APIRouter

from ayanami.api.auth import rota_stub

router = APIRouter()

rota_stub(router, "POST", "/v1/learning/obs", "P3.3")

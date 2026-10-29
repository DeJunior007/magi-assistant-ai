"""``/v1/bom-dia/*`` (stub; dono: P3.1; ayanami-plataforma spec §6).

Nasce na P0.2 só com as linhas de :data:`ayanami.api.auth.ESCOPO_DE_ROTA` registradas como
``501 nao_implementado``. A P3.1 troca pelas rotas reais (card do dia, áudio com ``Range``).
"""

from __future__ import annotations

from fastapi import APIRouter

from ayanami.api.auth import rota_stub

router = APIRouter()

for _metodo, _caminho in (("GET", "/v1/bom-dia/hoje"), ("GET", "/v1/bom-dia/{data}.opus")):
    rota_stub(router, _metodo, _caminho, "P3.1")

"""``/v1/audiolivro*`` (stub; dono: P3.4; ayanami-plataforma spec §6).

Nasce na P0.2 só com as linhas de :data:`ayanami.api.auth.ESCOPO_DE_ROTA` registradas como
``501 nao_implementado``. A P3.4 troca pelas rotas reais (EPUB, lista, áudio com ``Range``, marcador).
"""

from __future__ import annotations

from fastapi import APIRouter

from ayanami.api.auth import rota_stub

router = APIRouter()

for _metodo, _caminho in (
    ("POST", "/v1/audiolivro"),
    ("GET", "/v1/audiolivro"),
    ("GET", "/v1/audiolivro/{id}/{n}.opus"),
    ("PUT", "/v1/audiolivro/{id}/marcador"),
):
    rota_stub(router, _metodo, _caminho, "P3.4")

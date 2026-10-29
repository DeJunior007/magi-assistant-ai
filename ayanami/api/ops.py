"""``POST /v1/ops/alerta?fonte=…`` (stub; dono: P2.3; ayanami-plataforma spec §6, DSP7).

Sem token de dispositivo (linha ``NENHUM`` em :data:`ayanami.api.auth.ESCOPO_DE_ROTA`): a P2.3
autentica por ``Authorization: Bearer <OPS_WEBHOOK_TOKEN>`` (tempo constante), fora do limite 60/min,
corpo ≤ 64 kB → ``202``. Até lá responde ``501 nao_implementado``.
"""

from __future__ import annotations

from fastapi import APIRouter

from ayanami.api.auth import ErroApi

router = APIRouter()


@router.post("/v1/ops/alerta", status_code=501)
def stub_post_v1_ops_alerta() -> None:
    raise ErroApi(501, "nao_implementado", "rota ainda não implementada (dono: P2.3)")

"""Job ``retrato.gerar`` (dono: M1.3; condessa-celular spec §9.3; corpo chamado por ``ayanami.fila``).

Fila ``lenta``, prazo 15 min, sem retry, ``lock="retrato"``. Gera os pacotes de
``<dados>/retrato/<versao>/`` (:func:`ayanami.retrato.gerar_versao`), aponta ``atual`` para a versão
nova e mantém só a atual e a anterior. Falha (``retrato_grande``, tar ruim, Pillow) → apaga a
pasta da versão (o PC reenvia), grava um evento de operação "Retrato falhou" e relança a exceção.

``deps.extras["retrato_tetos"]`` (testes) troca os tetos dos zips.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from procrastinate import JobContext

from ayanami import retrato
from ayanami.deps import Deps

log = logging.getLogger(__name__)


async def _avisar_falha(deps: Deps, versao: str, motivo: str) -> None:
    from ayanami.eventos import criar_evento
    from magi.elo.mensagens import EventoTipo

    try:  # sem tipo próprio no elo: BACKUP_FALHOU é o evento de operação (push "operacao")
        await asyncio.to_thread(criar_evento, deps.db, EventoTipo.BACKUP_FALHOU, "Retrato falhou",
                                f"retrato {versao[:12]}: {motivo}"[:200], None, agora=deps.relogio.agora())
    except Exception as e:  # noqa: BLE001 - o aviso não pode esconder a falha original
        log.warning("retrato.gerar: evento não gravado (%s)", type(e).__name__)


async def gerar(deps: Deps, contexto: JobContext, *, versao: str) -> dict[str, Any]:
    """``retrato.gerar``: pacotes 512/768, ``modelos.zip``, ``ok``, ponteiro ``atual`` (dono: M1.3)."""
    raiz = deps.dados / "retrato"
    tetos = deps.extras.get("retrato_tetos", retrato.TETOS)
    try:
        info = await asyncio.to_thread(retrato.gerar_versao, raiz, versao, tetos=tetos)
        apagadas = await asyncio.to_thread(retrato.publicar, raiz, versao)
    except Exception as e:
        motivo = getattr(e, "codigo", None) or type(e).__name__
        log.error("retrato.gerar %s falhou: %s", versao[:12], motivo)
        await asyncio.to_thread(retrato.descartar, raiz, versao)
        await _avisar_falha(deps, versao, motivo)
        raise
    return {"texto": f"retrato {versao[:12]} gerado",
            "dados": {"versao": versao, "pacotes": info["pacotes"], "apagadas": apagadas}}

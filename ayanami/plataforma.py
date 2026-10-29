"""Janela da noite e cessão de CPU dos jobs lentos (dono: P0.5; ayanami-plataforma spec §7, D3, DSP10).

- :func:`na_janela`: ``agora`` cai em ``[plataforma] janela`` (hora local BRT = UTC−3 fixo, DSP10;
  janela que cruza a meia-noite vale).
- :func:`threads_lote`: ``cpus_noite`` na janela, senão ``cpus_dia``; :func:`env_threads` monta o
  ``OMP_NUM_THREADS``/``MKL_NUM_THREADS`` do subprocesso e :func:`baixar_prioridade` é o ``preexec_fn``
  (``os.nice(10)``) dos subprocessos pesados.
- :func:`ceder`: fora da janela, enquanto a fila ``rapida`` tiver job ``todo`` esperando há mais de
  ``ceder_apos_s``, dorme pelo relógio injetado em passos de 1 s até ``ceder_max_s`` (depois segue e loga).
  Todo job lento longo chama entre etapas.
"""

from __future__ import annotations

import inspect
import logging
import os
import re
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime, time, timedelta, timezone
from typing import Any

from ayanami.config import AyanamiConfig, Plataforma
from ayanami.relogio import Relogio

log = logging.getLogger(__name__)

BRT = timezone(timedelta(hours=-3), "BRT")  # DSP10: sem horário de verão
PASSO_S = 1.0
_JANELA = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$")

# idade (s) do job ``todo`` mais antigo da fila ``rapida``; ``None``/0 = fila vazia
IdadeRapida = Callable[[], float | None | Awaitable[float | None]]


def _plat(cfg: AyanamiConfig | Plataforma) -> Plataforma:
    return getattr(cfg, "plataforma", cfg)


def _limites(janela: str) -> tuple[time, time]:
    m = _JANELA.match(janela)
    if not m:
        raise ValueError(f"janela inválida: {janela!r}")
    h1, m1, h2, m2 = (int(x) for x in m.groups())
    return time(h1, m1), time(h2, m2)


def hora_local(agora: datetime) -> datetime:
    """``agora`` em BRT (sem fuso = já é hora local)."""
    return agora.replace(tzinfo=BRT) if agora.tzinfo is None else agora.astimezone(BRT)


def na_janela(agora: datetime, cfg: AyanamiConfig | Plataforma) -> bool:
    inicio, fim = _limites(_plat(cfg).janela)
    t = hora_local(agora).time()
    if inicio == fim:
        return False
    if inicio < fim:
        return inicio <= t < fim
    return t >= inicio or t < fim  # cruza a meia-noite


def threads_lote(agora: datetime, cfg: AyanamiConfig | Plataforma) -> int:
    p = _plat(cfg)
    return p.cpus_noite if na_janela(agora, p) else p.cpus_dia


def env_threads(n: int, base: Mapping[str, str] | None = None) -> dict[str, str]:
    """Ambiente do subprocesso com ``n`` threads (``torch``/OpenMP/MKL/OpenBLAS)."""
    env = dict(os.environ if base is None else base)
    for nome in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        env[nome] = str(max(1, int(n)))
    return env


def baixar_prioridade() -> None:
    """``preexec_fn`` dos subprocessos pesados."""
    os.nice(10)


async def _idade(f: IdadeRapida) -> float:
    v: Any = f()
    if inspect.isawaitable(v):
        v = await v
    return float(v or 0.0)


async def ceder(profundidade_rapida: IdadeRapida, relogio: Relogio, cfg: AyanamiConfig | Plataforma) -> float:
    """Dorme enquanto a fila ``rapida`` espera (só fora da janela); devolve os segundos dormidos."""
    p = _plat(cfg)
    dormido = 0.0
    while not na_janela(relogio.agora(), p):
        if await _idade(profundidade_rapida) <= p.ceder_apos_s:
            break
        if dormido >= p.ceder_max_s:
            log.warning("ceder: fila rapida ocupada há %.0f s; seguindo (ceder_max_s)", dormido)
            break
        await relogio.dormir(PASSO_S)
        dormido += PASSO_S
    return dormido

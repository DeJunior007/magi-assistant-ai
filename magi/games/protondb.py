"""Tier do ProtonDB por appid, com cache (spec §17.6, RL.18, D27). Dono: IL6.3.

``GET https://www.protondb.com/api/v1/reports/summaries/{appid}.json`` → ``tier`` (ou
``trendingTier`` se ``tier`` faltar); 404 → ``None`` gravado como "sem relatório"; erro de rede →
``None`` sem gravar, nova tentativa em 1 h. Cache ``~/.cache/magi/protondb.json``.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

import httpx

URL = "https://www.protondb.com/api/v1/reports/summaries/{appid}.json"
RETRY_S = 3600.0


class ProtonDb:
    """``path`` None = ``~/.cache/magi/protondb.json``; ``client``: fábrica de ``httpx.AsyncClient``
    (como no ``SteamTags``; testes passam um com ``MockTransport``)."""

    def __init__(
        self,
        path: Path | None = None,
        client: Callable[[], httpx.AsyncClient] | None = None,
        agora: Callable[[], float] = time.time,
        ttl_dias: float = 30.0,
    ) -> None:
        raise NotImplementedError("IL6.3")

    async def tier(self, appid: int) -> str | None:
        """Tier (minúsculo) do cache válido ou da rede; ``None`` = sem relatório ou erro."""
        raise NotImplementedError("IL6.3")

    def get(self, appid: int) -> str | None:
        """Só o cache, sem rede."""
        raise NotImplementedError("IL6.3")

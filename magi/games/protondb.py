"""Tier do ProtonDB por appid, com cache (spec §17.6, RL.18, D27). Dono: IL6.3.

``GET https://www.protondb.com/api/v1/reports/summaries/{appid}.json`` → ``tier`` (ou
``trendingTier`` se ``tier`` faltar); 404 → ``None`` gravado como "sem relatório"; erro de rede →
``None`` sem gravar, nova tentativa em 1 h. Cache ``~/.cache/magi/protondb.json``.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger(__name__)

URL = "https://www.protondb.com/api/v1/reports/summaries/{appid}.json"
RETRY_S = 3600.0
CACHE_FILE = "protondb.json"


def caminho_cache(nome: str) -> Path:
    """``$XDG_CACHE_HOME/magi/<nome>`` (ou ``~/.cache/magi/<nome>``)."""
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return Path(base) / "magi" / nome


def ler_cache(path: Path) -> dict[str, dict[str, Any]]:
    """Lê um cache JSON ``{chave: {...}}``; ausente ou ilegível → vazio."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("cache ilegível (%s): %s", path, exc)
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): v for k, v in raw.items() if isinstance(v, dict)}


def gravar_cache(path: Path, dados: dict[str, dict[str, Any]]) -> None:
    """Grava atômico (tmp + rename); falha de disco só vira log."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(dict(sorted(dados.items())), ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        log.warning("não deu para gravar o cache (%s): %s", path, exc)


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
        self.path = Path(path) if path is not None else caminho_cache(CACHE_FILE)
        self.client = client or (lambda: httpx.AsyncClient(timeout=10.0, follow_redirects=True))
        self.agora = agora
        self.ttl_s = ttl_dias * 86400
        self._dados: dict[str, dict[str, Any]] | None = None
        self._falhas: dict[int, float] = {}

    def _cache(self) -> dict[str, dict[str, Any]]:
        if self._dados is None:
            self._dados = ler_cache(self.path)
        return self._dados

    def _entrada(self, appid: int) -> dict[str, Any] | None:
        return self._cache().get(str(int(appid)))

    def get(self, appid: int) -> str | None:
        """Só o cache, sem rede (mesmo vencido)."""
        e = self._entrada(appid)
        tier = e.get("tier") if e else None
        return str(tier) if tier else None

    async def tier(self, appid: int) -> str | None:
        """Tier (minúsculo) do cache válido ou da rede; ``None`` = sem relatório ou erro."""
        appid = int(appid)
        e = self._entrada(appid)
        if e is not None and self.agora() - float(e.get("em") or 0.0) < self.ttl_s:
            return self.get(appid)
        falha = self._falhas.get(appid)
        if falha is not None and self.agora() - falha < RETRY_S:
            return self.get(appid)
        try:
            async with self.client() as c:
                r = await c.get(URL.format(appid=appid))
                if r.status_code == 404:
                    tier = None
                else:
                    r.raise_for_status()
                    corpo = r.json() or {}
                    bruto = corpo.get("tier") or corpo.get("trendingTier")
                    tier = str(bruto).strip().lower() if bruto else None
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            log.info("ProtonDB indisponível para %s: %s", appid, exc)
            self._falhas[appid] = self.agora()
            return self.get(appid)
        self._falhas.pop(appid, None)
        self._cache()[str(appid)] = {"tier": tier, "em": self.agora()}
        gravar_cache(self.path, self._cache())
        return tier

"""Loja Steam: tags, categorias, tier, busca por nome e preço BR (spec §17.6, RL.17, RL.19). Dono: IL6.3.

``info`` junta ``SteamAppInfo`` (do ``SteamTags``) + tier do ProtonDB; ``buscar`` usa o
``storesearch`` (``l=portuguese&cc=br``) e aceita o 1º item com ``catalog._score ≥ 0,85``; ``preco`` usa
``appdetails?appids=&cc=br&filters=price_overview`` (grátis → ``Preco(0)``; sem preço → ``None``).
Preço não vai para cache em disco, só memória por 1 h.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from magi.core.catalog import _Key, _score, normalize
from magi.core.steam_tags import SteamAppInfo, SteamTags
from magi.games.protondb import ProtonDb
from magi.games.tipos import InfoLoja, Preco

log = logging.getLogger(__name__)

URL_BUSCA = "https://store.steampowered.com/api/storesearch/"
URL_DETALHES = "https://store.steampowered.com/api/appdetails"
BUSCA_NOTA_MIN = 0.85
PRECO_TTL_S = 3600.0
_GRATIS = "free to play"


def _info(appid: int, app: SteamAppInfo | None, tier: str | None) -> InfoLoja | None:
    if app is None and tier is None:
        return None
    if app is None:
        return InfoLoja(appid=appid, proton=tier)
    return InfoLoja(appid=appid, tags=app.tags, generos=app.genres, categorias=app.categories,
                    proton=tier)


class LojaSteam:
    """Implementa :class:`magi.games.tipos.FonteLoja`. ``client``: fábrica de ``httpx.AsyncClient``."""

    def __init__(
        self,
        tags: SteamTags,
        proton: ProtonDb,
        client: Callable[[], httpx.AsyncClient] | None = None,
        agora: Callable[[], float] = time.time,
    ) -> None:
        self.tags = tags
        self.proton = proton
        self.client = client or (lambda: httpx.AsyncClient(timeout=10.0, follow_redirects=True))
        self.agora = agora
        self._precos: dict[int, tuple[Preco | None, float]] = {}

    async def info(self, appid: int) -> InfoLoja | None:
        appid = int(appid)
        app = await self.tags.fetch(appid)
        tier = await self.proton.tier(appid)
        return _info(appid, app, tier)

    def get(self, appid: int) -> InfoLoja | None:
        """Só cache (tags + tier), sem rede."""
        appid = int(appid)
        return _info(appid, self.tags.get(appid), self.proton.get(appid))

    async def buscar(self, nome: str) -> int | None:
        """Appid do resultado do ``storesearch`` com nome idêntico (normalizado) ou, senão, do 1º com nota
        ≥ 0,85 contra ``nome``; senão ``None``."""
        consulta = normalize(nome)
        if not consulta:
            return None
        try:
            async with self.client() as c:
                r = await c.get(URL_BUSCA, params={"term": nome, "l": "portuguese", "cc": "br"})
                r.raise_for_status()
                itens = (r.json() or {}).get("items") or []
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            log.info("busca na loja Steam falhou para %r: %s", nome, exc)
            return None
        candidatos: list[tuple[int, str]] = []
        for item in itens:
            if not isinstance(item, dict) or item.get("type", "app") != "app":
                continue
            try:
                candidatos.append((int(item["id"]), str(item.get("name") or "")))
            except (KeyError, TypeError, ValueError):
                continue
        # nome idêntico ganha do 1º da lista: o _score ignora subtítulo, e "Hollow Knight" daria 100
        # para "Hollow Knight: Silksong" também
        for appid, nome_loja in candidatos:
            if normalize(nome_loja) == consulta:
                return appid
        for appid, nome_loja in candidatos:
            nota, _ = _score(consulta, _Key(nome_loja))
            if nota >= BUSCA_NOTA_MIN * 100:
                return appid
        return None

    async def preco(self, appid: int) -> Preco | None:
        """Preço BR (``final`` em centavos, ``discount_percent``); grátis → ``Preco(0)``; sem preço
        → ``None``. Memória por 1 h; erro de rede não é guardado."""
        appid = int(appid)
        guardado = self._precos.get(appid)
        if guardado is not None and self.agora() - guardado[1] < PRECO_TTL_S:
            return guardado[0]
        try:
            async with self.client() as c:
                r = await c.get(URL_DETALHES, params={"appids": str(appid), "cc": "br",
                                                      "filters": "price_overview"})
                r.raise_for_status()
                entrada = (r.json() or {}).get(str(appid)) or {}
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            log.info("preço da Steam para %s indisponível: %s", appid, exc)
            return None
        preco = self._ler_preco(appid, entrada)
        self._precos[appid] = (preco, self.agora())
        return preco

    def _ler_preco(self, appid: int, entrada: dict[str, Any]) -> Preco | None:
        if not entrada.get("success"):
            return None
        data = entrada.get("data")
        po = data.get("price_overview") if isinstance(data, dict) else None
        if isinstance(po, dict) and "final" in po:
            try:
                return Preco(centavos=int(po["final"]), desconto_pct=int(po.get("discount_percent") or 0),
                             moeda=str(po.get("currency") or "BRL"))
            except (TypeError, ValueError):
                return None
        # Com filters=price_overview, jogo grátis vem com data vazio (sem is_free): o gênero
        # "Free to Play" do cache de tags decide.
        if isinstance(data, dict) and data.get("is_free"):
            return Preco(0)
        app = self.tags.get(appid)
        if app is not None and any(g.casefold() == _GRATIS for g in app.genres):
            return Preco(0)
        return None

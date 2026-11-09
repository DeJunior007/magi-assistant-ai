"""Loja Steam: tags, categorias, tier, busca por nome e preço BR (spec §17.6, RL.17, RL.19). Dono: IL6.3.

``info`` junta ``SteamAppInfo`` (do ``SteamTags``) + tier do ProtonDB; ``buscar`` usa o
``storesearch`` (``l=portuguese&cc=br``) e aceita o 1º item com ``catalog._score ≥ 0,85``; ``preco`` usa
``appdetails?appids=&cc=br&filters=price_overview`` (grátis → ``Preco(0)``; sem preço → ``None``).
Preço não vai para cache em disco, só memória por 1 h.
"""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx

from magi.core.steam_tags import SteamTags
from magi.games.protondb import ProtonDb
from magi.games.tipos import InfoLoja, Preco

URL_BUSCA = "https://store.steampowered.com/api/storesearch/"
URL_DETALHES = "https://store.steampowered.com/api/appdetails"
BUSCA_NOTA_MIN = 0.85
PRECO_TTL_S = 3600.0


class LojaSteam:
    """Implementa :class:`magi.games.tipos.FonteLoja`. ``client``: fábrica de ``httpx.AsyncClient``."""

    def __init__(
        self,
        tags: SteamTags,
        proton: ProtonDb,
        client: Callable[[], httpx.AsyncClient] | None = None,
        agora: Callable[[], float] = time.time,
    ) -> None:
        raise NotImplementedError("IL6.3")

    async def info(self, appid: int) -> InfoLoja | None:
        raise NotImplementedError("IL6.3")

    async def buscar(self, nome: str) -> int | None:
        raise NotImplementedError("IL6.3")

    async def preco(self, appid: int) -> Preco | None:
        raise NotImplementedError("IL6.3")

    def get(self, appid: int) -> InfoLoja | None:
        """Só cache (tags + tier), sem rede."""
        raise NotImplementedError("IL6.3")

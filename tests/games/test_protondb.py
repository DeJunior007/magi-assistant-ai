"""ProtonDB (IL6.3, CA-I52): tier, cache, 404 gravado, erro não gravado; aquecimento do SteamTags."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx

from magi.core.steam_tags import SteamTags
from magi.games.protondb import RETRY_S, ProtonDb

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "games" / "http"
NOW = 1_800_000_000.0


class Relogio:
    def __init__(self, t: float = NOW) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class Servidor:
    """Responde por appid: ``dict`` = 200 com JSON, ``int`` = status, ``"erro"`` = falha de conexão."""

    def __init__(self, respostas: dict[int, object]) -> None:
        self.respostas = respostas
        self.chamadas: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.chamadas.append(request.url.path)
        appid = int(request.url.path.rsplit("/", 1)[-1].removesuffix(".json"))
        r = self.respostas[appid]
        if r == "erro":
            raise httpx.ConnectError("sem rede", request=request)
        if isinstance(r, int):
            return httpx.Response(r)
        return httpx.Response(200, json=r)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self))


def fixture(nome: str) -> dict:
    return json.loads((FIX / nome).read_text(encoding="utf-8"))


def test_tier_e_cache(tmp_path: Path):
    srv = Servidor({10: fixture("protondb_summary.json"), 20: fixture("protondb_summary_trending.json")})
    relogio = Relogio()
    path = tmp_path / "protondb.json"
    p = ProtonDb(path, client=srv.client, agora=relogio, ttl_dias=30)
    assert asyncio.run(p.tier(10)) == "gold"
    assert asyncio.run(p.tier(20)) == "silver"  # sem tier → trendingTier, minúsculo
    assert srv.chamadas == ["/api/v1/reports/summaries/10.json", "/api/v1/reports/summaries/20.json"]
    assert asyncio.run(p.tier(10)) == "gold" and len(srv.chamadas) == 2  # cache válido
    # outro processo lê o arquivo, sem rede
    p2 = ProtonDb(path, client=srv.client, agora=relogio)
    assert p2.get(10) == "gold" and p2.get(99) is None
    # vencido → busca de novo
    relogio.t += 31 * 86400
    srv.respostas[10] = {"tier": "Platinum"}
    assert asyncio.run(p2.tier(10)) == "platinum"
    assert len(srv.chamadas) == 3


def test_404_gravado_erro_nao(tmp_path: Path):
    srv = Servidor({404: 404, 500: "erro", 503: 503})
    relogio = Relogio()
    path = tmp_path / "protondb.json"
    p = ProtonDb(path, client=srv.client, agora=relogio)
    assert asyncio.run(p.tier(404)) is None
    assert asyncio.run(p.tier(500)) is None
    assert asyncio.run(p.tier(503)) is None
    gravado = json.loads(path.read_text(encoding="utf-8"))
    assert set(gravado) == {"404"} and gravado["404"]["tier"] is None
    # 404 é "sem relatório" no cache: não pergunta de novo
    n = len(srv.chamadas)
    assert asyncio.run(p.tier(404)) is None and len(srv.chamadas) == n
    # erro: espera 1 h antes de tentar de novo
    assert asyncio.run(p.tier(500)) is None and len(srv.chamadas) == n
    relogio.t += RETRY_S + 1
    srv.respostas[500] = {"tier": "borked"}
    assert asyncio.run(p.tier(500)) == "borked"
    assert len(srv.chamadas) == n + 1


# --- SteamTags.aquecer (o Escreve da IL6.3 inclui só esse método) ------------------------------


class Loja:
    def __init__(self) -> None:
        self.appids: list[int] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "store.steampowered.com":
            appid = int(request.url.params["appids"])
            self.appids.append(appid)
            if appid == 666:
                return httpx.Response(503)
            data = {"name": f"Jogo {appid}", "genres": [{"description": "Action"}], "categories": []}
            return httpx.Response(200, json={str(appid): {"success": True, "data": data}})
        return httpx.Response(200, json={"tags": {"Roguelite": 10}})

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self))


def test_aquecer_so_sem_cache_um_por_vez_e_para(tmp_path: Path):
    loja = Loja()
    relogio = Relogio()
    tags = SteamTags(tmp_path / "steam-tags.json", client=loja.client, clock=relogio)
    asyncio.run(tags.fetch(1))  # já em cache
    loja.appids.clear()
    sonos: list[float] = []

    async def dormir(s: float) -> None:
        sonos.append(s)

    feitos = asyncio.run(tags.aquecer([1, 2, 2, 3, 666], 2.0, lambda: False, dormir=dormir))
    assert feitos == 3 and loja.appids == [2, 3, 666]
    assert sonos == [2.0, 2.0]  # só entre buscas
    assert tags.get(2) is not None and tags.get(666) is None
    # de novo: 666 está na espera de retry_s, o resto em cache → nada
    assert asyncio.run(tags.aquecer([1, 2, 3, 666], 2.0, lambda: False, dormir=dormir)) == 0
    assert loja.appids == [2, 3, 666]

    # jogo abre no meio: para antes da próxima busca
    abertos = iter([False, True])
    feitos = asyncio.run(tags.aquecer([10, 11, 12], 0.5, lambda: next(abertos), dormir=dormir))
    assert feitos == 1 and loja.appids[-1] == 10
    # jogo já aberto: nada
    assert asyncio.run(tags.aquecer([11], 0.5, lambda: True, dormir=dormir)) == 0

"""Loja Steam (IL6.3, CA-I52): info (tags + tier), buscar com nota ≥ 0,85, preço BR em memória por 1 h."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx

from magi.core.steam_tags import SteamTags
from magi.games.loja import PRECO_TTL_S, LojaSteam
from magi.games.protondb import ProtonDb
from magi.games.tipos import FonteLoja, InfoLoja, Preco

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "games" / "http"
NOW = 1_800_000_000.0


def fixture(nome: str) -> dict:
    return json.loads((FIX / nome).read_text(encoding="utf-8"))


class Relogio:
    def __init__(self, t: float = NOW) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class Steam:
    """Store (appdetails com e sem filtro, storesearch), SteamSpy e ProtonDB num MockTransport só."""

    def __init__(self) -> None:
        self.reqs: list[httpx.Request] = []
        self.busca: dict = fixture("storesearch.json")
        self.fora = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.reqs.append(request)
        if self.fora:
            raise httpx.ConnectError("sem rede", request=request)
        url = request.url
        if url.host == "www.protondb.com":
            return httpx.Response(200, json=fixture("protondb_summary.json"))
        if url.host == "steamspy.com":
            return httpx.Response(200, json={"tags": {"Metroidvania": 900, "Souls-like": 400}})
        if url.path == "/api/storesearch/":
            return httpx.Response(200, json=self.busca)
        appid = url.params["appids"]
        if url.params.get("filters") == "price_overview":
            if appid == "367520":
                return httpx.Response(200, json=fixture("appdetails_preco.json"))
            if appid == "1":
                return httpx.Response(200, json={"1": {"success": False}})
            return httpx.Response(200, json={appid: {"success": True, "data": []}})
        genres = [{"description": "Free to Play"}] if appid == "570" else [{"description": "Action"}]
        data = {"name": "Jogo", "genres": genres,
                "categories": [{"description": "Single-player"}, {"description": "Online Co-op"}]}
        return httpx.Response(200, json={appid: {"success": True, "data": data}})

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self))

    def caminhos(self) -> list[str]:
        return [r.url.path for r in self.reqs]


def montar(tmp_path: Path, steam: Steam, relogio: Relogio) -> LojaSteam:
    tags = SteamTags(tmp_path / "steam-tags.json", client=steam.client, clock=relogio)
    proton = ProtonDb(tmp_path / "protondb.json", client=steam.client, agora=relogio)
    return LojaSteam(tags, proton, client=steam.client, agora=relogio)


def test_info_junta_tags_e_tier(tmp_path: Path):
    steam, relogio = Steam(), Relogio()
    loja = montar(tmp_path, steam, relogio)
    assert isinstance(loja, FonteLoja)
    assert loja.get(367520) is None
    info = asyncio.run(loja.info(367520))
    assert info == InfoLoja(367520, tags=("Metroidvania", "Souls-like"), generos=("Action",),
                            categorias=("Single-player", "Online Co-op"), proton="gold")
    n = len(steam.reqs)
    assert loja.get(367520) == info and len(steam.reqs) == n  # só cache


def test_buscar_aceita_nota_e_recusa_diferente(tmp_path: Path):
    steam, relogio = Steam(), Relogio()
    loja = montar(tmp_path, steam, relogio)
    # nome idêntico ganha do 1º item ("Hollow Knight: Silksong" também daria 100 sem o subtítulo)
    assert asyncio.run(loja.buscar("Hollow Knight")) == 367520
    req = steam.reqs[-1]
    assert req.url.params["term"] == "Hollow Knight"
    assert (req.url.params["l"], req.url.params["cc"]) == ("portuguese", "br")
    # grafia aproximada ≥ 0,85: o 1º que passa
    assert asyncio.run(loja.buscar("hollow knight silksong")) == 1030300
    assert asyncio.run(loja.buscar("Holow Knigt")) == 1030300
    # nome diferente: recusa
    assert asyncio.run(loja.buscar("Celeste")) is None
    steam.busca = {"total": 0, "items": []}
    assert asyncio.run(loja.buscar("Hollow Knight")) is None
    steam.fora = True
    assert asyncio.run(loja.buscar("Hollow Knight")) is None
    assert asyncio.run(loja.buscar("   ")) is None


def test_preco_br_memoria_1h(tmp_path: Path):
    steam, relogio = Steam(), Relogio()
    loja = montar(tmp_path, steam, relogio)
    assert asyncio.run(loja.preco(367520)) == Preco(1879, 60, "BRL")
    req = steam.reqs[-1]
    assert (req.url.params["cc"], req.url.params["filters"]) == ("br", "price_overview")
    n = len(steam.reqs)
    assert asyncio.run(loja.preco(367520)) == Preco(1879, 60) and len(steam.reqs) == n
    relogio.t += PRECO_TTL_S + 1
    asyncio.run(loja.preco(367520))
    assert len(steam.reqs) == n + 1
    # preço só em memória: nada em disco
    assert sorted(p.name for p in tmp_path.iterdir()) == []


def test_preco_gratis_sem_preco_e_erro(tmp_path: Path):
    steam, relogio = Steam(), Relogio()
    loja = montar(tmp_path, steam, relogio)
    # data vazio: grátis só se o gênero "Free to Play" estiver no cache de tags
    assert asyncio.run(loja.preco(570)) is None
    asyncio.run(loja.info(570))
    loja._precos.clear()
    assert asyncio.run(loja.preco(570)) == Preco(0)
    assert asyncio.run(loja.preco(1)) is None  # success false
    steam.fora = True
    assert asyncio.run(loja.preco(2)) is None
    steam.fora = False
    assert asyncio.run(loja.preco(2)) is None  # erro não ficou guardado: perguntou de novo
    assert steam.caminhos().count("/api/appdetails") >= 3


def test_buscar_limite_na_escala_0_a_100(tmp_path, monkeypatch):
    """``_score`` devolve 0..100: 0,85 vira 85 (84,9 recusa, 85 aceita; 0,85 cru recusaria tudo)."""
    from magi.games import loja as mod

    steam, relogio = Steam(), Relogio()
    steam.busca = {"total": 1, "items": [{"type": "app", "name": "Outro Nome", "id": 42}]}
    lj = montar(tmp_path, steam, relogio)
    monkeypatch.setattr(mod, "_score", lambda q, k: (84.9, 84.9))
    assert asyncio.run(lj.buscar("Nome Pedido")) is None
    monkeypatch.setattr(mod, "_score", lambda q, k: (85.0, 85.0))
    assert asyncio.run(lj.buscar("Nome Pedido")) == 42
    monkeypatch.setattr(mod, "_score", lambda q, k: (0.9, 0.9))  # 0,9 em 0..100 é nota baixíssima
    assert asyncio.run(lj.buscar("Nome Pedido")) is None

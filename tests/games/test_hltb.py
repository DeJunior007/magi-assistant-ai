"""HowLongToBeat (CA-I52, DSJ7): cache por chave; "sem resultado" gravado, falha não; sem pacote → None."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

from magi.games import hltb
from magi.games.hltb import HltbCache
from magi.games.tipos import Duracao

NOW = 1_800_000_000.0


class Relogio:
    def __init__(self, t: float = NOW) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class Busca:
    def __init__(self, respostas: dict[str, object]) -> None:
        self.respostas = respostas
        self.nomes: list[str] = []

    async def __call__(self, nome: str) -> Duracao | None:
        self.nomes.append(nome)
        r = self.respostas[nome]
        if isinstance(r, Exception):
            raise r
        return r  # type: ignore[return-value]


def test_cache_por_chave(tmp_path: Path):
    hk = Duracao(26.5, 41.0, 63.0)
    busca = Busca({"Hollow Knight": hk, "Jogo Obscuro": None})
    relogio = Relogio()
    path = tmp_path / "hltb.json"
    h = HltbCache(path, agora=relogio, ttl_dias=30, buscar=busca)
    assert asyncio.run(h.duracao("Hollow Knight", "steam:367520")) == hk
    assert asyncio.run(h.duracao("Hollow Knight", "steam:367520")) == hk
    assert busca.nomes == ["Hollow Knight"]
    # sem resultado é gravado: não pergunta de novo
    assert asyncio.run(h.duracao("Jogo Obscuro", "local:jogo-obscuro")) is None
    assert asyncio.run(h.duracao("Jogo Obscuro", "local:jogo-obscuro")) is None
    assert busca.nomes == ["Hollow Knight", "Jogo Obscuro"]
    gravado = json.loads(path.read_text(encoding="utf-8"))
    assert gravado["local:jogo-obscuro"]["vazio"] is True
    # outro processo, só cache
    h2 = HltbCache(path, agora=relogio, buscar=busca)
    assert h2.get("steam:367520") == hk and h2.get("local:jogo-obscuro") is None
    assert h2.get("steam:1") is None
    # vencido → busca de novo
    relogio.t += 31 * 86400
    busca.respostas["Hollow Knight"] = Duracao(27.0, 42.0, 64.0)
    assert asyncio.run(h2.duracao("Hollow Knight", "steam:367520")) == Duracao(27.0, 42.0, 64.0)


def test_falha_nao_gravada(tmp_path: Path):
    busca = Busca({"Celeste": RuntimeError("HLTB fora do ar")})
    relogio = Relogio()
    path = tmp_path / "hltb.json"
    h = HltbCache(path, agora=relogio, buscar=busca)
    assert asyncio.run(h.duracao("Celeste", "steam:504230")) is None
    assert not path.exists()
    assert asyncio.run(h.duracao("Celeste", "steam:504230")) is None
    assert busca.nomes == ["Celeste"]  # espera 1 h
    relogio.t += hltb.RETRY_S + 1
    busca.respostas["Celeste"] = Duracao(8.0, 19.0, 38.0)
    assert asyncio.run(h.duracao("Celeste", "steam:504230")) == Duracao(8.0, 19.0, 38.0)
    assert path.exists()


def test_sem_pacote_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(sys.modules, "howlongtobeatpy", None)  # import levanta ImportError
    path = tmp_path / "hltb.json"
    h = HltbCache(path, agora=Relogio())
    assert asyncio.run(h.duracao("Hades", "steam:1145360")) is None
    assert h.get("steam:1145360") is None and not path.exists()


class _Res:
    def __init__(self, nome: str, sim: float, main: float, extra: float, comp: float) -> None:
        self.game_name, self.similarity = nome, sim
        self.main_story, self.main_extra, self.completionist = main, extra, comp


def test_buscar_padrao_com_pacote_falso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import types

    respostas: dict[str, object] = {
        "Hades": [_Res("Hades II", 0.7, 30, 50, 90), _Res("Hades", 1.0, 22.4, 48.0, 95.3)],
        "Xyz": [_Res("Abc", 0.2, 1, 2, 3)],
        "Fora": None,
    }

    class HowLongToBeat:
        async def async_search(self, nome: str):
            return respostas[nome]

    monkeypatch.setitem(sys.modules, "howlongtobeatpy", types.SimpleNamespace(HowLongToBeat=HowLongToBeat))
    path = tmp_path / "hltb.json"
    h = HltbCache(path, agora=Relogio())
    assert asyncio.run(h.duracao("Hades", "steam:1145360")) == Duracao(22.4, 48.0, 95.3)
    assert asyncio.run(h.duracao("Xyz", "local:xyz")) is None  # similaridade < 0,8: sem resultado
    assert asyncio.run(h.duracao("Fora", "local:fora")) is None  # lib devolveu None: falha
    gravado = json.loads(path.read_text(encoding="utf-8"))
    assert set(gravado) == {"steam:1145360", "local:xyz"}

"""Jogos novos pela pesquisa com fontes (IL6.4, spec §17.7, CA-I55). Pesquisa e loja falsas."""

from __future__ import annotations

import asyncio
import re
from types import MappingProxyType

from magi.common.contracts import SearchResult
from magi.core.catalog import _Key, _score, normalize
from magi.games.config import GamesConfig
from magi.games.novos import montar_prompt, sugerir
from magi.games.tipos import Biblioteca, FonteLoja, InfoLoja, Jogo, Pesquisa, Preco, StatusJogo

AGORA = 1_800_000_000.0
CFG = GamesConfig()

RESPOSTA = """Aqui vão sugestões:
Nome | motivo curto
1. Hades | Roguelike de ação na mitologia grega. Cada tentativa muda a sala [1].
2. **Red Dead Redemption 2** | Faroeste de mundo aberto.
- The Witcher 3 | RPG de mundo aberto com escolhas.
- Disco Elysium | RPG de investigação só de diálogo.
- Quebradão | Jogo que não roda no Linux.
- Celeste | Plataforma difícil e delicada.
- Outer Wilds | Exploração espacial num sistema em loop.
"""

LOJA = {
    "hades": 1145360,
    "the witcher 3": 292030,  # o mesmo appid do que ele tem com outro nome
    "disco elysium": 632470,
    "quebradao": 999,
    "celeste": 504230,
    "outer wilds": 753640,
}


class Pesq:
    def __init__(self, resposta: SearchResult | None = None, erro: bool = False) -> None:
        self.resposta, self.erro, self.prompts = resposta, erro, []

    async def lookup(self, prompt: str):
        self.prompts.append(prompt)
        if self.erro:
            raise RuntimeError("fora do ar")
        return self.resposta, False


class Loja:
    def __init__(self) -> None:
        self.buscas: list[str] = []

    async def info(self, appid: int):
        return InfoLoja(appid, tags=("Indie",), proton="borked" if appid == 999 else "platinum")

    async def buscar(self, nome: str):
        self.buscas.append(nome)
        return LOJA.get(normalize(nome))

    async def preco(self, appid: int):
        return Preco(4799, desconto_pct=10)

    def get(self, appid: int):
        return None


class Bib:
    aproximada = True
    aviso = "lista aproximada (cache da Steam)"

    def __init__(self, jogos: list[Jogo]) -> None:
        self._jogos = jogos

    def jogos(self):
        return list(self._jogos)

    def achar(self, nome: str, limite: int = 3):
        q = normalize(nome)
        notas = sorted(((j, _score(q, _Key(j.nome))[0] / 100) for j in self._jogos), key=lambda t: -t[1])
        return notas[:limite]


JOGOS = [
    Jogo("steam:1174180", "Red Dead Redemption 2", appid=1174180, minutos=100 * 60),
    Jogo("steam:292030", "TW3 Complete Edition", appid=292030, minutos=50 * 60),
    Jogo("steam:2", "Detroit: Become Human", appid=2, minutos=16 * 60),
]
STATUS = {
    "local:disco-elysium": StatusJogo("local:disco-elysium", "Disco Elysium", status="zerado"),
    "steam:2": StatusJogo("steam:2", "Detroit: Become Human", status="jogando", gosto=2),
}


def _sugerir(pesq, cfg=CFG, status=STATUS, **kw):
    return asyncio.run(sugerir(pesq, Loja(), Bib(JOGOS), status, cfg, agora=AGORA, **kw))


def test_fakes_seguem_os_protocolos():
    assert isinstance(Pesq(), Pesquisa) and isinstance(Loja(), FonteLoja) and isinstance(Bib([]), Biblioteca)


def test_sete_nomes_filtrados_com_preco():
    pesq = Pesq(SearchResult(RESPOSTA))
    status = MappingProxyType(dict(STATUS))  # somente leitura: nada é gravado no game_status
    r = _sugerir(pesq, status=status)
    assert [i.nome for i in r] == ["Hades", "Celeste", "Outer Wilds"]
    assert len(r) <= GamesConfig().novos_max
    assert all(i.origem == "novo" and i.info is not None and i.info.preco == Preco(4799, 10) for i in r)
    assert r[0].appid == 1145360 and r[0].chave == "steam:1145360"
    assert r[0].motivo == "Roguelike de ação na mitologia grega"
    assert dict(status) == STATUS
    # prompt: favoritos calculados pelo ranking, zerados e o que tem, sem horas
    p = pesq.prompts[0]
    assert "Red Dead Redemption 2" in p and "Disco Elysium" in p and "Detroit: Become Human" in p
    assert "de PC" in p and "Nome | motivo curto" in p
    assert "100" not in p and not re.search(r"\d+ ?h\b", p)


def test_corta_em_novos_max():
    r = _sugerir(Pesq(SearchResult(RESPOSTA)), cfg=GamesConfig(novos_max=2))
    assert [i.nome for i in r] == ["Hades", "Celeste"]


def test_sem_appid_entra_sem_preco():
    r = _sugerir(Pesq(SearchResult("Jogo Desconhecido | Puzzle curto de lógica")))
    assert len(r) == 1 and r[0].appid is None and r[0].chave is None and r[0].info is None


def test_pesquisa_falhou():
    assert _sugerir(Pesq(None)) == []
    assert _sugerir(Pesq(erro=True)) == []
    assert _sugerir(Pesq(SearchResult("não sei"))) == []


def test_top_dado_e_prompt_sem_pessoal():
    pesq = Pesq(SearchResult(""))
    _sugerir(pesq, top=["Hollow Knight"])
    assert "Meus favoritos: Hollow Knight." in pesq.prompts[0]
    p = montar_prompt(["A"], [], ["C"], ["A", "B"], 5)
    assert p.splitlines()[0].startswith("Sugira 5 jogos de PC")
    assert "Já zerei" not in p
    assert "Não curti (evite parecidos): C." in p and "Já tenho (não sugira): A; B." in p
    assert "sem enredo" in p

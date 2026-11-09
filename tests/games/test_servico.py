"""IL6.6 / CA-I57: ``ServicoJogos`` de ponta a ponta com biblioteca falsa, repos em memória, loja,
HLTB e pesquisa falsas; e a vigia da Steam aberta sobre um ``/proc`` de mentira."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import pytest

from magi.common.contracts import SearchResult
from magi.core.catalog import _Key, _score, normalize
from magi.games.config import GamesConfig
from magi.games.servico import ServicoJogos, fmt_preco, steam_rodando, uptime_s, vigiar_steam
from magi.games.tipos import Duracao, InfoLoja, Jogo, Pedido, Preco, StatusJogo, chave_steam
from magi.memory.game_status_repo import (
    InMemoryIndicacoesRepo,
    InMemorySessoesRepo,
    InMemoryStatusRepo,
)

AGORA = datetime(2026, 11, 9, 20, 0).timestamp()
DIA = 86400.0
AVISO = "lista aproximada (cache da Steam)"


def jogo(appid: int, nome: str, **kw) -> Jogo:
    return Jogo(chave_steam(appid), nome, appid=appid, **kw)


RDR2 = jogo(1174180, "Red Dead Redemption 2", minutos=6000, ultima_vez=AGORA - 200 * DIA,
            desenvolvedores=("Rockstar Games",), franquias=("Red Dead",), instalado=True)
SUB = jogo(264710, "Subnautica", minutos=3000, ultima_vez=AGORA - 100 * DIA, instalado=True)
HK = jogo(367520, "Hollow Knight", minutos=1800, ultima_vez=AGORA - 90 * DIA, instalado=True,
          conquistas=(30, 63))
SILK = jogo(1030300, "Hollow Knight: Silksong", minutos=0)
RDR1 = jogo(2668510, "Red Dead Redemption", minutos=0, desenvolvedores=("Rockstar Games",),
            franquias=("Red Dead",))
GHOST = jogo(2215430, "Ghost of Tsushima", minutos=0, instalado=True)
CELESTE = jogo(504230, "Celeste", minutos=0)
OCULTO = jogo(1, "Jogo Escondido", minutos=0, oculto_steam=True)
JOGOS = [RDR2, SUB, HK, SILK, RDR1, GHOST, CELESTE, OCULTO]

INFOS = {
    RDR2.appid: InfoLoja(RDR2.appid, tags=("Open World", "Story Rich", "Western")),
    RDR1.appid: InfoLoja(RDR1.appid, tags=("Open World", "Western")),
    GHOST.appid: InfoLoja(GHOST.appid, tags=("Open World", "Action")),
    SILK.appid: InfoLoja(SILK.appid, tags=("Metroidvania",)),
    CELESTE.appid: InfoLoja(CELESTE.appid, tags=("Platformer",)),
    HK.appid: InfoLoja(HK.appid, tags=("Metroidvania",)),
}


class Bib:
    aproximada = True

    def __init__(self, jogos: list[Jogo], aviso: str = AVISO) -> None:
        self._jogos = jogos
        self.aviso = aviso

    def jogos(self) -> list[Jogo]:
        return list(self._jogos)

    def achar(self, nome: str, limite: int = 3) -> list[tuple[Jogo, float]]:
        q = normalize(nome)
        out = [(j, _score(q, _Key(j.nome))[0] / 100) for j in self._jogos]
        out = [x for x in out if x[1] > 0]
        out.sort(key=lambda x: -x[1])
        return out[:limite]


class Loja:
    def __init__(self, infos: dict[int, InfoLoja], busca: dict[str, int] | None = None,
                 precos: dict[int, Preco] | None = None) -> None:
        self.infos, self.busca, self.precos = infos, busca or {}, precos or {}

    def get(self, appid: int) -> InfoLoja | None:
        return self.infos.get(appid)

    async def info(self, appid: int) -> InfoLoja | None:
        return self.infos.get(appid)

    async def buscar(self, nome: str) -> int | None:
        return self.busca.get(nome)

    async def preco(self, appid: int) -> Preco | None:
        return self.precos.get(appid)


class Hltb:
    def __init__(
        self, cache: dict[str, Duracao] | None = None, rede: dict[str, Duracao] | None = None
    ) -> None:
        self.cache = dict(cache or {})
        self.rede = rede or {}
        self.pedidos: list[str] = []

    def get(self, chave: str) -> Duracao | None:
        return self.cache.get(chave)

    async def duracao(self, nome: str, chave: str) -> Duracao | None:
        self.pedidos.append(chave)
        d = self.cache.get(chave) or self.rede.get(chave)
        if d is not None:
            self.cache[chave] = d
        return d


class Pesquisa:
    def __init__(self, answer: str | None) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    async def lookup(self, prompt: str) -> tuple[SearchResult | None, bool]:
        self.prompts.append(prompt)
        return (SearchResult(self.answer) if self.answer is not None else None), False


class Relogio:
    def __init__(self, t: float = AGORA) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def montar(jogos: list[Jogo] | None = None, *, hltb: Hltb | None = None, pesquisa: Pesquisa | None = None,
           loja: Loja | None = None, lembrar: bool = True, relogio: Relogio | None = None):
    status = InMemoryStatusRepo()
    ind = InMemoryIndicacoesRepo()
    memorias: list[str] = []

    async def guardar(texto: str) -> None:
        memorias.append(texto)

    servico = ServicoJogos(
        Bib(JOGOS if jogos is None else jogos), status, InMemorySessoesRepo(), ind, loja or Loja(INFOS),
        hltb or Hltb(), pesquisa, GamesConfig(), relogio or Relogio(), guardar if lembrar else None,
        {"Open World": 1.0},
    )
    return servico, status, ind, memorias


async def _zerado_rdr2(status: InMemoryStatusRepo) -> None:
    await status.marcar(StatusJogo(RDR2.chave, RDR2.nome, "zerado", gosto=2, fonte="fala", atualizado_em=1.0))


def _nomes_na_fala(fala: str) -> list[str]:
    """Nome de cada item da fala ("Que tal A: motivo; B: motivo; ou C: motivo.")."""
    corpo = re.sub(r"^(Que tal|Tá\. Então|Parados:)\s*", "", fala)
    out = []
    for seg in corpo.split("; "):
        seg = seg.removeprefix("ou ").removeprefix("e ")
        nomes = [j.nome for j in JOGOS if seg.startswith(j.nome + ":")]
        if nomes:
            out.append(max(nomes, key=len))
    return out


# -- indicar ------------------------------------------------------------------------------------


async def test_o_que_eu_jogo_hoje_fala_ate_3_com_motivo_e_legenda_com_aviso() -> None:
    hltb = Hltb({GHOST.chave: Duracao(principal=25.0)})
    servico, status, ind, _ = montar(hltb=hltb)
    await _zerado_rdr2(status)

    r = await servico.indicar(Pedido())

    assert r.ok
    nomes = _nomes_na_fala(r.fala)
    assert 1 <= len(nomes) <= 3
    assert r.fala.startswith("Que tal ")
    assert "(lista aproximada)" in r.fala  # 1ª resposta do dia
    assert "é da série Red Dead" in r.fala  # motivo pelo favorito
    assert "Hollow Knight:" in r.fala  # o parado entra em 2º no "hoje"
    linhas = r.legenda.splitlines()
    assert linhas[-1] == f"— {AVISO}"
    assert all(ln.startswith("- ") for ln in linhas[:-1])
    assert any("Ghost of Tsushima" in ln and "~25 h de história (HLTB)" in ln for ln in linhas)
    assert "Jogo Escondido" not in r.legenda
    # o que foi falado vai para game_indicacoes
    assert await ind.recentes(AGORA - 1) == {
        j.chave for j in JOGOS if j.nome in nomes
    }
    assert servico.ultima_indicada == nomes[0] or servico.ultima_indicada in nomes

    r2 = await servico.indicar(Pedido(tipo="biblioteca"))
    assert "lista aproximada" not in r2.fala  # só na 1ª do dia
    assert r2.legenda.endswith(f"— {AVISO}")
    assert not set(_nomes_na_fala(r2.fala)) & set(nomes)  # recentes não repetem


async def test_aviso_volta_na_fala_no_dia_seguinte() -> None:
    relogio = Relogio()
    servico, *_ = montar(relogio=relogio)
    assert "lista aproximada" in (await servico.favoritos()).fala
    assert "lista aproximada" not in (await servico.parados()).fala
    relogio.t += DIA
    assert "lista aproximada" in (await servico.parados()).fala


async def test_tipo_x_e_esse_nao() -> None:
    servico, status, ind, _ = montar()
    await _zerado_rdr2(status)

    r = await servico.indicar(Pedido(tipo="biblioteca", parecido_com="red dead redemption 2"))
    assert r.ok and _nomes_na_fala(r.fala)[0] == "Red Dead Redemption"
    falados = _nomes_na_fala(r.fala)

    rec = await servico.recusar_ultima()
    recusas = await ind.recusas()
    assert {j.chave for j in JOGOS if j.nome in falados} <= set(recusas)
    assert rec.fala.startswith("Tá")  # próximos ou "não tenho outro" (nota 0 fica fora)
    assert not set(_nomes_na_fala(rec.fala)) & set(falados)


async def test_recusar_sem_indicacao() -> None:
    servico, *_ = montar()
    r = await servico.recusar_ultima()
    assert not r.ok and r.fala == "Não indiquei nenhum jogo agora."


async def test_novos_com_preco_e_pesquisa_falha() -> None:
    pesquisa = Pesquisa("Elden Ring | mundo aberto difícil. Tem chefes.\nCeleste | plataforma")
    loja = Loja(INFOS | {1245620: InfoLoja(1245620, tags=("Souls-like",))}, busca={"Elden Ring": 1245620},
                precos={1245620: Preco(22990, 40)})
    servico, status, ind, _ = montar(pesquisa=pesquisa, loja=loja)
    r = await servico.indicar(Pedido(tipo="novos"))
    assert r.ok
    assert r.fala == "Pra comprar: Elden Ring (R$ 229,90, -40%): mundo aberto difícil."
    assert "Celeste" not in r.legenda  # ele já tem
    assert await status.todos() == []  # nada vai para o game_status
    assert await ind.recentes(0) == {chave_steam(1245620)}

    sem, *_ = montar(pesquisa=Pesquisa(None))
    assert (await sem.indicar(Pedido(tipo="novos"))).fala == "Não consegui pesquisar agora."
    nada, *_ = montar(pesquisa=None)
    assert (await nada.indicar(Pedido(tipo="novos"))).fala == "Não consegui pesquisar agora."


def test_fmt_preco() -> None:
    assert fmt_preco(Preco(0)) == "grátis"
    assert fmt_preco(Preco(4999)) == "R$ 49,99"
    assert fmt_preco(None) == ""


# -- marcar, por que, nomes ---------------------------------------------------------------------


async def test_ja_zerei_o_subnautica_grava_e_lembra_o_motivo() -> None:
    servico, status, _, memorias = montar()
    r = await servico.marcar("o Subnautica", status="zerado", motivo="o final no vulcão foi lindo")
    assert r.ok and r.fala == "Anotado: você zerou Subnautica."
    s = await status.get(SUB.chave)
    assert s is not None and (s.status, s.fonte) == ("zerado", "fala")
    assert memorias == ["Zerou Subnautica: o final no vulcão foi lindo"]

    r = await servico.marcar("Celeste", gosto=2)
    assert r.fala == "Anotado: você adora Celeste."
    assert memorias == ["Zerou Subnautica: o final no vulcão foi lindo"]  # sem motivo, não lembra
    assert (await status.get(CELESTE.chave)).gosto == 2

    r = await servico.marcar("Celeste")
    assert not r.ok and r.fala == "Marco o quê de Celeste?"


async def test_marcar_sem_lembrar_configurado() -> None:
    servico, status, _, memorias = montar(lembrar=False)
    r = await servico.marcar("Subnautica", status="largado", motivo="cansei")
    assert r.ok and memorias == [] and (await status.get(SUB.chave)).status == "largado"


async def test_nome_ambiguo_pergunta_e_exato_resolve() -> None:
    servico, status, *_ = montar()
    r = await servico.marcar("red dead", status="zerado")
    assert not r.ok
    assert r.fala in ("Qual: Red Dead Redemption 2 ou Red Dead Redemption?",
                      "Qual: Red Dead Redemption ou Red Dead Redemption 2?")
    assert await status.todos() == []

    r = await servico.marcar("hollow knight", status="zerado")  # Silksong também dá 100
    assert r.ok and (await status.get(HK.chave)).status == "zerado"


async def test_nao_achado() -> None:
    servico, *_ = montar()
    r = await servico.por_que("Zelda")
    assert not r.ok and r.fala == "Não achei Zelda na sua biblioteca."


async def test_por_que_mostra_a_conta() -> None:
    servico, status, *_ = montar()
    await _zerado_rdr2(status)
    r = await servico.por_que("Red Dead Redemption 2")
    assert r.ok
    assert r.fala.startswith("Red Dead Redemption 2: a conta dele: 100 h (+")
    assert "você disse que adora (+6)" in r.fala

    await servico.indicar(Pedido())
    alvo = servico.ultima_indicada
    assert alvo is not None
    r = await servico.por_que(alvo)
    assert "indiquei porque" in r.fala


async def test_favoritos_e_parados() -> None:
    servico, status, *_ = montar()
    await _zerado_rdr2(status)
    f = await servico.favoritos()
    assert f.fala.startswith("Pelas horas e pelo que você disse: Red Dead Redemption 2 (100 h)")
    assert f.legenda.splitlines()[0].startswith("1. Red Dead Redemption 2: ")
    p = await servico.parados()
    assert "Hollow Knight: você tem 30 h e parou há" in p.fala
    assert "Red Dead Redemption 2" not in p.fala  # zerado não é parado
    assert p.legenda.endswith(f"— {AVISO}")


# -- HLTB ---------------------------------------------------------------------------------------


async def test_quanto_falta_sem_duracao_e_com() -> None:
    servico, *_ = montar()
    r = await servico.quanto_falta("Hollow Knight")
    assert not r.ok and r.fala == "Não sei a duração de Hollow Knight."

    servico, *_ = montar(hltb=Hltb(rede={HK.chave: Duracao(principal=40.0)}))
    r = await servico.quanto_falta("Hollow Knight")
    assert r.ok and r.fala.startswith("Faltam umas 10 h da história principal de Hollow Knight")


async def test_o_que_cabe_consulta_hltb_e_sem_duracao_diz_nao_sei() -> None:
    hltb = Hltb(rede={CELESTE.chave: Duracao(principal=8.0), GHOST.chave: Duracao(principal=25.0)})
    servico, *_ = montar(hltb=hltb)
    r = await servico.cabe(10)
    assert r.ok and r.fala.startswith("Em 10 h cabe: Celeste")
    assert "Ghost" not in r.fala
    assert hltb.pedidos and GHOST.chave in hltb.pedidos
    assert r.legenda.endswith(f"— {AVISO}")

    servico, *_ = montar()
    r = await servico.cabe(10)
    assert not r.ok and r.fala.startswith("Não sei a duração")


# -- Steam aberta -------------------------------------------------------------------------------


def _proc(root: Path, uptime: float, steam: bool) -> None:
    root.mkdir(exist_ok=True)
    (root / "uptime").write_text(f"{uptime} 1000.0\n")
    (root / "1").mkdir(exist_ok=True)
    (root / "1" / "comm").write_text("systemd\n")
    d = root / "4242"
    if steam:
        d.mkdir(exist_ok=True)
        (d / "comm").write_text("steam\n")
    elif d.exists():
        (d / "comm").unlink()
        d.rmdir()


@pytest.mark.parametrize(("uptime", "espera"), [(900.0, 1), (300.0, 0)])
async def test_vigia_chama_quando_a_steam_aparece(tmp_path: Path, uptime: float, espera: int) -> None:
    proc = tmp_path / "proc"
    _proc(proc, uptime, steam=False)
    chamadas: list[int] = []
    voltas = iter([True, True, False])

    async def aberta() -> None:
        chamadas.append(1)

    async def dormir(_s: float) -> None:
        nxt = next(voltas, None)
        if nxt is not None:
            _proc(proc, uptime, steam=nxt)

    await vigiar_steam(aberta, proc=proc, dormir=dormir, voltas=4)
    assert len(chamadas) == espera  # aparece 1 vez; continuar aberta não chama de novo


async def test_vigia_ignora_steam_ja_aberta_na_subida(tmp_path: Path) -> None:
    proc = tmp_path / "proc"
    _proc(proc, 5000.0, steam=True)
    chamadas: list[int] = []

    async def aberta() -> None:
        chamadas.append(1)

    async def dormir(_s: float) -> None:
        return None

    await vigiar_steam(aberta, proc=proc, dormir=dormir, voltas=3)
    assert chamadas == []
    assert steam_rodando(proc) and uptime_s(proc) == 5000.0
    assert not steam_rodando(tmp_path / "nada") and uptime_s(tmp_path / "nada") == 0.0


# -- montagem -----------------------------------------------------------------------------------


class _Watcher:
    def __init__(self) -> None:
        self.ouvintes: list = []

    def subscribe(self, f) -> None:
        self.ouvintes.append(f)

    def running(self):
        return None


async def test_wire_jogos_sem_banco_liga_handler_e_tools(tmp_path: Path) -> None:
    import asyncio
    from types import SimpleNamespace

    from magi.core.actions.jogos import JogosHandler
    from magi.core.assemble import Core, NullBudget, SwitchBudget, _wire_jogos
    from magi.core.proactive.sink import ProactiveSink
    from magi.core.steam_local import SteamLocal
    from magi.core.turn import TurnDeps

    core = Core(deps=TurnDeps(), budget=SwitchBudget(NullBudget()))
    core.steam = SteamLocal(tmp_path / "Steam")
    core.game = _Watcher()
    core.proactive = ProactiveSink(SimpleNamespace(send=None))
    config = SimpleNamespace(raw={}, paths=SimpleNamespace(cache_dir=tmp_path / "cache"))
    found = _wire_jogos(core, config, [])  # type: ignore[arg-type]
    tarefas = list(core.tasks)
    for t in tarefas:  # nada roda de verdade: nem aquecimento nem a vigia do /proc real
        t.cancel()
    await asyncio.gather(*tarefas, return_exceptions=True)

    assert [type(h) for h in found] == [JogosHandler]
    assert isinstance(core.jogos, ServicoJogos)
    assert len(core.game.ouvintes) == 1
    assert any("sem banco" in w for w in core.warnings)
    assert {t.get_name() for t in tarefas} == {"jogos-fundo", "jogos-steam"}

    desligado = Core(deps=TurnDeps(), budget=SwitchBudget(NullBudget()))
    desligado.steam = core.steam
    cfg_off = SimpleNamespace(raw={"games": {"enabled": False}}, paths=config.paths)
    assert _wire_jogos(desligado, cfg_off, []) == []  # type: ignore[arg-type]
    assert desligado.jogos is None and desligado.tasks == []

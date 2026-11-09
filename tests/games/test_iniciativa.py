"""IniciativaJogos (spec §17.8, CA-I56): brecha, cota diária, pausa por jogo, pergunta de zerado."""

from __future__ import annotations

import asyncio
from datetime import date, datetime

from magi.common.contracts import ActionResult
from magi.core.game_context import GameEvent, RunningGame
from magi.core.proactive.sink import Offer, Outcome, Priority
from magi.core.steam_local import Achievement
from magi.games.config import GamesConfig
from magi.games.iniciativa import KIND, IniciativaJogos
from magi.games.tipos import Jogo, StatusJogo, chave_local, chave_steam

DIA = 86400.0
T0 = datetime(2026, 11, 9, 15, 0).timestamp()  # meio da tarde, longe da virada do dia

SUBNAUTICA = Jogo(chave=chave_steam(264710), nome="Subnautica", appid=264710, minutos=600)
HOLLOW = Jogo(chave=chave_steam(367520), nome="Hollow Knight", appid=367520, minutos=900)


class Relogio:
    def __init__(self, t: float = T0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class SinkFalso:
    """Mesma interface do ``ProactiveSink``: ``deliver(...)`` e ``in_call()``."""

    def __init__(self, saida: Outcome = Outcome.QUEUED) -> None:
        self.call = False
        self.saida = saida
        self.entregas: list[dict] = []

    def in_call(self) -> bool:
        return self.call

    async def deliver(
        self, kind, speech, card=None, priority=Priority.VOICE, *, expression=None, offer=None,
        translate=True,
    ) -> Outcome:
        self.entregas.append(
            {"kind": kind, "speech": speech, "priority": priority, "offer": offer}
        )
        return self.saida


class RepoFalso:
    """``IniciativaRepo`` em memória (dia pelo fuso local, como ``date.fromtimestamp``)."""

    def __init__(self) -> None:
        self.linhas: list[tuple[str, str, float]] = []

    async def registrar(self, tipo: str, chave: str, quando: float) -> None:
        self.linhas.append((tipo, chave, quando))

    async def no_dia(self, dia: date) -> int:
        return sum(1 for _, _, q in self.linhas if date.fromtimestamp(q) == dia)

    async def ultima(self, chave: str) -> float | None:
        qs = [q for _, c, q in self.linhas if c == chave]
        return max(qs) if qs else None


class StatusFalso:
    def __init__(self, **status: str) -> None:
        self.s = {k: StatusJogo(chave=k, nome=k, status=v) for k, v in status.items()}

    async def get(self, chave: str) -> StatusJogo | None:
        return self.s.get(chave)


class Montagem:
    def __init__(
        self,
        *,
        parado: tuple[Jogo, str] | None = (HOLLOW, "102 h e parado há 40 dias"),
        conquistas: list[Achievement] | None = None,
        status: StatusFalso | None = None,
        saida: Outcome = Outcome.QUEUED,
        cfg: GamesConfig | None = None,
    ) -> None:
        self.relogio = Relogio()
        self.sink = SinkFalso(saida)
        self.repo = RepoFalso()
        self.aberto = False
        self.parado = parado
        self.conquistas = conquistas or []
        self.pedidos_conquistas: list[tuple[int, float, float]] = []
        self.zerados: list[Jogo] = []
        self.abertos: list[Jogo] = []
        self.sonos: list[float] = []

        async def escolher() -> tuple[Jogo, str] | None:
            return self.parado

        def novas(appid: int, since: float, at: float) -> list[Achievement]:
            self.pedidos_conquistas.append((appid, since, at))
            return self.conquistas

        async def marcar(j: Jogo) -> None:
            self.zerados.append(j)

        async def abrir(j: Jogo) -> ActionResult:
            self.abertos.append(j)
            return ActionResult(ok=True, speech=f"Abrindo {j.nome}.")

        async def dormir(s: float) -> None:
            self.sonos.append(s)

        self.ini = IniciativaJogos(
            self.sink, self.repo, cfg or GamesConfig(), self.relogio, lambda: self.aberto,
            escolher, novas, marcar, abrir, status=status, dormir=dormir,
        )

    async def fechar(self, jogo: Jogo = SUBNAUTICA, duracao_s: float = 3600) -> None:
        g = RunningGame(name=jogo.nome, pid=1234, since=self.relogio.t - duracao_s, appid=jogo.appid)
        await self.ini.on_game(GameEvent("closed", g, self.relogio.t))


FINAL = Achievement(api="ACH_END", name="Watched the Credits", desc="Saia do planeta", got=True)
COMUM = Achievement(api="ACH_1", name="Primeiro tiro", desc="Acerte um peixe", got=True)


async def test_jogo_aberto_nada() -> None:
    m = Montagem()
    m.aberto = True
    await m.fechar()
    assert await m.ini.tentar("steam") is False
    assert m.sink.entregas == [] and m.repo.linhas == []
    assert m.ini.ultimo is None


async def test_call_nada() -> None:
    m = Montagem(conquistas=[FINAL])
    m.sink.call = True
    await m.fechar()
    assert m.sink.entregas == [] and m.repo.linhas == []


async def test_fechou_espera_a_brecha_e_lembra_parado() -> None:
    m = Montagem()
    await m.fechar()
    assert m.sonos == [120.0]
    assert m.pedidos_conquistas == [(SUBNAUTICA.appid, T0 - 3600, T0)]
    [e] = m.sink.entregas
    assert e["kind"] == KIND and e["priority"] is Priority.VOICE
    assert e["speech"] == "Hollow Knight: 102 h e parado há 40 dias. Bora voltar?"
    assert m.repo.linhas == [("parado", HOLLOW.chave, T0)]
    assert m.ini.ultimo == HOLLOW
    assert isinstance(e["offer"], Offer)
    r = await e["offer"].accept()
    assert r.ok and m.abertos == [HOLLOW]


async def test_steam_aberta_tenta() -> None:
    m = Montagem()
    await m.ini.on_steam_aberta()
    assert len(m.sink.entregas) == 1 and m.sonos == []


async def test_cota_de_um_por_dia_somando_os_tipos() -> None:
    m = Montagem(conquistas=[FINAL])
    await m.fechar()  # pergunta de zerado
    assert [t for t, _, _ in m.repo.linhas] == ["zerado"]
    m.conquistas = []
    m.relogio.t += 3 * 3600
    await m.fechar()  # lembrete de parado: cota já gasta
    await m.ini.on_steam_aberta()
    assert len(m.sink.entregas) == 1
    m.relogio.t += DIA  # outro dia libera
    await m.fechar()
    assert [t for t, _, _ in m.repo.linhas] == ["zerado", "parado"]


async def test_dois_fechamentos_ao_mesmo_tempo_uma_fala() -> None:
    m = Montagem()
    await asyncio.gather(m.fechar(), m.fechar(HOLLOW))
    assert len(m.sink.entregas) == 1 and len(m.repo.linhas) == 1


async def test_cota_configuravel() -> None:
    m = Montagem(cfg=GamesConfig(cota_dia=2, pausa_jogo_dias=0))
    await m.fechar()
    await m.fechar()
    await m.fechar()
    assert len(m.sink.entregas) == 2


async def test_pausa_de_14_dias_por_jogo() -> None:
    m = Montagem()
    await m.ini.tentar("steam")
    m.relogio.t += 5 * DIA
    assert await m.ini.tentar("steam") is False
    m.relogio.t += 8 * DIA  # 13 dias
    assert await m.ini.tentar("steam") is False
    m.parado = (SUBNAUTICA, "parado há 50 dias")  # outro jogo pode
    assert await m.ini.tentar("steam") is True
    m.parado = (HOLLOW, "102 h")
    m.relogio.t += 1.5 * DIA  # 14,5 dias depois do primeiro
    assert await m.ini.tentar("steam") is True
    assert [c for _, c, _ in m.repo.linhas] == [HOLLOW.chave, SUBNAUTICA.chave, HOLLOW.chave]


async def test_conquista_de_final_pergunta_e_accept_marca_zerado() -> None:
    m = Montagem(conquistas=[COMUM, FINAL])
    await m.fechar()
    [e] = m.sink.entregas
    assert e["speech"] == "Vi a conquista Watched the Credits em Subnautica. Zerou? Marco como zerado?"
    assert m.repo.linhas == [("zerado", SUBNAUTICA.chave, T0)]
    assert m.ini.ultimo is not None and m.ini.ultimo.chave == SUBNAUTICA.chave
    assert m.zerados == []  # só o "sim" grava
    r = await e["offer"].accept()
    assert r.ok and [j.chave for j in m.zerados] == [SUBNAUTICA.chave]


async def test_final_na_descricao_e_em_portugues() -> None:
    a = Achievement(api="X", name="Até logo", desc="Zerou a campanha principal", got=True)
    m = Montagem(conquistas=[a])
    await m.fechar()
    assert m.sink.entregas[0]["speech"].startswith("Vi a conquista Até logo em Subnautica.")


async def test_sem_conquista_de_final_vai_para_parado() -> None:
    m = Montagem(conquistas=[COMUM])
    await m.fechar()
    assert m.repo.linhas == [("parado", HOLLOW.chave, T0)]


async def test_jogo_ja_zerado_nao_pergunta() -> None:
    m = Montagem(conquistas=[FINAL], status=StatusFalso(**{SUBNAUTICA.chave: "zerado"}))
    await m.fechar()
    assert m.repo.linhas == [("parado", HOLLOW.chave, T0)]
    m.parado = None
    m.relogio.t += DIA
    await m.fechar()
    assert len(m.sink.entregas) == 1  # nada a dizer, e a cota do dia segue livre
    assert await m.repo.no_dia(date.fromtimestamp(m.relogio.t)) == 0


async def test_pergunta_uma_vez_por_sessao() -> None:
    m = Montagem(conquistas=[FINAL], cfg=GamesConfig(cota_dia=5), parado=None)
    await m.fechar()
    await m.ini.on_steam_aberta()
    assert [t for t, _, _ in m.repo.linhas] == ["zerado"]


async def test_jogo_fora_da_steam_nao_le_conquistas() -> None:
    m = Montagem(conquistas=[FINAL])
    local = Jogo(chave=chave_local("Celeste"), nome="Celeste")
    await m.fechar(local)
    assert m.pedidos_conquistas == []
    assert m.repo.linhas == [("parado", HOLLOW.chave, T0)]


async def test_legenda_tambem_conta_na_cota() -> None:
    m = Montagem(saida=Outcome.SCREEN)
    assert await m.ini.tentar("steam") is True
    assert len(m.repo.linhas) == 1
    m.parado = (SUBNAUTICA, "parado")
    assert await m.ini.tentar("steam") is False
    assert len(m.sink.entregas) == 1


async def test_sem_parado_nada_e_desligado_nada() -> None:
    m = Montagem(parado=None)
    assert await m.ini.tentar("steam") is False
    assert m.repo.linhas == []
    m2 = Montagem(cfg=GamesConfig(enabled=False), conquistas=[FINAL])
    await m2.fechar()
    assert await m2.ini.tentar("steam") is False
    assert m2.sink.entregas == []

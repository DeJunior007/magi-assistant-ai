"""IL6.6 / CA-I57: as 3 tools da biblioteca de jogos chamam o ``ServicoJogos`` (fala curta,
``full_text`` = legenda, ``danger = False``)."""

from __future__ import annotations

from datetime import datetime

from magi.agent.tools.jogos import (
    JogosIndicarTool,
    JogosMarcarTool,
    JogosVerTool,
    jogos_tools,
)
from magi.common.contracts import Expression, TurnContext, WakeSource
from magi.games.tipos import Duracao
from tests.games.test_servico import AVISO, HK, RDR2, SUB, Hltb, _zerado_rdr2, montar

CTX = TurnContext(satellite="local", source=WakeSource.PTT, started_at=datetime(2026, 11, 9))


def test_tools_tem_specs_e_nao_sao_perigosas() -> None:
    servico, *_ = montar()
    tools = jogos_tools(servico)
    assert [t.name for t in tools] == ["jogos_indicar", "jogos_ver", "jogos_marcar"]
    assert all(t.danger is False for t in tools)


async def test_jogos_indicar_hoje() -> None:
    servico, status, *_ = montar()
    await _zerado_rdr2(status)
    res = await JogosIndicarTool(servico).run({"tipo": "hoje"}, CTX)
    assert res.ok and res.speech.startswith("Que tal ")
    assert res.full_text is not None and res.full_text.endswith(f"— {AVISO}")


async def test_jogos_indicar_tipo_invalido_vira_hoje_e_jogadores_zero_some() -> None:
    servico, *_ = montar()
    res = await JogosIndicarTool(servico).run({"tipo": "pizza", "jogadores": 0}, CTX)
    assert res.ok


async def test_jogos_marcar_com_motivo() -> None:
    servico, status, _, memorias = montar()
    res = await JogosMarcarTool(servico).run(
        {"jogo": "Subnautica", "status": "zerado", "motivo": "adorei o oceano"}, CTX
    )
    assert res.ok and res.speech == "Anotado: você zerou Subnautica."
    assert (await status.get(SUB.chave)).status == "zerado"
    assert memorias == ["Zerou Subnautica: adorei o oceano"]


async def test_jogos_marcar_ambiguo_fica_confuso() -> None:
    servico, *_ = montar()
    res = await JogosMarcarTool(servico).run({"jogo": "red dead", "status": "zerado"}, CTX)
    assert not res.ok and res.speech.startswith("Qual: ")
    assert res.expression is Expression.CONFUSED


async def test_jogos_ver_cada_o_que() -> None:
    servico, status, *_ = montar(hltb=Hltb(rede={HK.chave: Duracao(principal=40.0)}))
    await _zerado_rdr2(status)
    ver = JogosVerTool(servico)

    fav = await ver.run({"o_que": "favoritos"}, CTX)
    assert fav.ok and RDR2.nome in fav.speech
    par = await ver.run({"o_que": "parados"}, CTX)
    assert par.ok and "Hollow Knight" in par.speech
    pq = await ver.run({"o_que": "por_que", "jogo": "Red Dead Redemption 2"}, CTX)
    assert "a conta dele" in pq.speech
    falta = await ver.run({"o_que": "quanto_falta", "jogo": "Hollow Knight"}, CTX)
    assert falta.ok and "faltam umas 10 h" in falta.speech.casefold()
    cabe = await ver.run({"o_que": "cabe", "horas": 12}, CTX)
    assert cabe.ok and "Hollow Knight" in cabe.speech
    assert not (await ver.run({"o_que": "cabe"}, CTX)).ok
    assert (await ver.run({"o_que": "quanto_falta"}, CTX)).speech == "Qual jogo?"


async def test_por_que_sem_jogo_usa_a_ultima_indicacao() -> None:
    servico, status, *_ = montar()
    await _zerado_rdr2(status)
    await JogosIndicarTool(servico).run({"tipo": "hoje"}, CTX)
    res = await JogosVerTool(servico).run({"o_que": "por_que"}, CTX)
    assert res.ok and res.speech.startswith(f"{servico.ultima_indicada}: indiquei porque")

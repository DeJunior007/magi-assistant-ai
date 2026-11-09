"""IL6.6 / CA-I58: frases da biblioteca de jogos no roteador de regras (tabela da §17.9 e
variações), sem roubar "não curti" da notícia, "esquece isso" nem o "não" da confirmação; e o
``JogosHandler`` do texto à resposta."""

from __future__ import annotations

from datetime import datetime

import pytest

from magi.common.contracts import ActionRequest, IntentId, RouteKind, SlotName, TurnContext, WakeSource
from magi.core.actions.jogos import RECUSA_JANELA_S, JogosHandler
from magi.core.router import LocalRouter
from tests.games.test_servico import AGORA, HK, SUB, Relogio, _zerado_rdr2, montar

CTX = TurnContext(satellite="local", source=WakeSource.PTT, started_at=datetime(2026, 11, 9))


@pytest.fixture(scope="module")
def router() -> LocalRouter:
    return LocalRouter()


CASOS: list[tuple[str, IntentId, dict[str, str]]] = [
    # jogo.marcar (tabela + variações)
    ("já zerei o Subnautica", IntentId.JOGO_MARCAR, {"text": "subnautica", "query": "zerado"}),
    ("zerei Hollow Knight", IntentId.JOGO_MARCAR, {"text": "hollow knight", "query": "zerado"}),
    ("eu já zerei o Subnautica", IntentId.JOGO_MARCAR, {"query": "zerado"}),
    ("zerei o jogo Subnautica", IntentId.JOGO_MARCAR, {"text": "subnautica"}),
    ("platinei o Hades", IntentId.JOGO_MARCAR, {"text": "hades", "query": "zerado"}),
    ("desisti de Starfield", IntentId.JOGO_MARCAR, {"text": "starfield", "query": "largado"}),
    ("desisti do jogo Starfield", IntentId.JOGO_MARCAR, {"query": "largado"}),
    ("não curti o jogo Forspoken", IntentId.JOGO_MARCAR, {"text": "forspoken", "query": "nao_curti"}),
    ("odiei o jogo Forspoken", IntentId.JOGO_MARCAR, {"query": "nao_curti:-2"}),
    ("eu odiei o jogo Forspoken", IntentId.JOGO_MARCAR, {"query": "nao_curti:-2"}),
    ("adoro o jogo Celeste", IntentId.JOGO_MARCAR, {"text": "celeste", "query": ":2"}),
    ("eu adoro o jogo Celeste", IntentId.JOGO_MARCAR, {"query": ":2"}),
    ("esquece esse jogo", IntentId.JOGO_MARCAR, {"query": "largado"}),
    ("esquece esse jogo aí", IntentId.JOGO_MARCAR, {"query": "largado"}),
    # jogos.indicar
    ("o que eu jogo hoje", IntentId.JOGOS_INDICAR, {}),
    ("o que eu jogo agora", IntentId.JOGOS_INDICAR, {}),
    ("que jogo eu jogo hoje", IntentId.JOGOS_INDICAR, {}),
    ("o que eu jogo hoje Condessa", IntentId.JOGOS_INDICAR, {}),
    ("me indica um jogo", IntentId.JOGOS_INDICAR, {}),
    ("me indica algo tipo Red Dead", IntentId.JOGOS_INDICAR, {"text": "red dead"}),
    ("me indica um jogo tipo Hollow Knight", IntentId.JOGOS_INDICAR, {"text": "hollow knight"}),
    ("tenho o que de coop", IntentId.JOGOS_INDICAR, {"query": "coop"}),
    ("tenho o que de co-op", IntentId.JOGOS_INDICAR, {"query": "coop"}),
    ("me indica um jogo pra comprar", IntentId.JOGOS_INDICAR, {"query": "novos"}),
    ("indica um jogo pra comprar", IntentId.JOGOS_INDICAR, {"query": "novos"}),
    # jogos.parados
    ("quais jogos eu larguei", IntentId.JOGOS_PARADOS, {}),
    ("que jogo eu parei", IntentId.JOGOS_PARADOS, {}),
    ("quais jogos eu parei", IntentId.JOGOS_PARADOS, {}),
    ("que jogos eu larguei", IntentId.JOGOS_PARADOS, {}),
    ("quais jogos estão parados", IntentId.JOGOS_PARADOS, {}),
    # jogos.favorito
    ("qual meu jogo favorito", IntentId.JOGOS_FAVORITO, {}),
    ("quais meus jogos favoritos", IntentId.JOGOS_FAVORITO, {}),
    ("qual é meu jogo favorito", IntentId.JOGOS_FAVORITO, {}),
    ("qual o meu jogo favorito", IntentId.JOGOS_FAVORITO, {}),
    ("quais meus favoritos", IntentId.JOGOS_FAVORITO, {}),
    # jogos.recusar
    ("esse não", IntentId.JOGOS_RECUSAR, {}),
    ("esse jogo não", IntentId.JOGOS_RECUSAR, {}),
    ("outro jogo", IntentId.JOGOS_RECUSAR, {}),
    ("me indica outro", IntentId.JOGOS_RECUSAR, {}),
    ("me indica outro jogo", IntentId.JOGOS_RECUSAR, {}),
    # lazer.backlog
    ("quanto falta do Subnautica", IntentId.LAZER_BACKLOG, {"text": "subnautica", "query": "falta"}),
    ("o que cabe no feriado", IntentId.LAZER_BACKLOG, {"query": "cabe"}),
    ("o que cabe no fim de semana", IntentId.LAZER_BACKLOG, {"query": "cabe"}),
    ("o que da pra jogar em 10 horas", IntentId.LAZER_BACKLOG, {"amount": "10", "query": "cabe"}),
    ("o que dá pra jogar em dez horas", IntentId.LAZER_BACKLOG, {"amount": "10"}),
    ("o que cabe em 5 horas", IntentId.LAZER_BACKLOG, {"amount": "5", "query": "cabe"}),
]


@pytest.mark.parametrize(("texto", "intent", "slots"), CASOS)
def test_frase_cai_no_intent_certo(router: LocalRouter, texto: str, intent: IntentId, slots: dict) -> None:
    res = router.route(texto, CTX)
    assert res.kind is RouteKind.LOCAL, (texto, res.kind, res.score)
    assert res.intent is not None and res.intent.id == intent.value
    for nome, valor in slots.items():
        s = res.intent.slot(nome)
        assert s is not None and s.value == valor, (texto, nome)


def test_quanto_falta_em_pergunta_antes(router: LocalRouter) -> None:
    """O "em" antes do rabo livre leva a pena de rabo vago: "você quis dizer…?" no intent certo."""
    res = router.route("quanto falta em Hollow Knight", CTX)
    assert res.kind is RouteKind.ASK and res.intent is not None
    assert res.intent.id == IntentId.LAZER_BACKLOG.value


@pytest.mark.parametrize(
    ("texto", "intent"),
    [
        ("não curti", IntentId.NEWS_DISLIKE),
        ("não curti essa notícia", IntentId.NEWS_DISLIKE),
        ("não gostei dessa notícia", IntentId.NEWS_DISLIKE),
        ("esquece isso", IntentId.MEMORY_FORGET),
        ("esquece o que eu falei", IntentId.MEMORY_FORGET),
        ("não", IntentId.CONFIRM_NO),
        ("esquece", IntentId.CONFIRM_NO),
        ("larguei Cyberpunk", IntentId.NEWS_DROP),
        ("abre o hollow knight", IntentId.GAME_OPEN),
        ("fecha o jogo", IntentId.GAME_CLOSE),
        ("coloca uma música", IntentId.MUSIC_PLAY),
    ],
)
def test_sem_colisao_com_o_que_ja_existia(router: LocalRouter, texto: str, intent: IntentId) -> None:
    res = router.route(texto, CTX)
    assert res.intent is not None and res.intent.id == intent.value, (texto, res.intent)


# -- do texto à resposta --------------------------------------------------------------------------


def _req(router: LocalRouter, texto: str) -> ActionRequest:
    res = router.route(texto, CTX)
    assert res.intent is not None
    return ActionRequest(intent=res.intent, ctx=CTX, text=texto)


async def test_ja_zerei_pelo_handler(router: LocalRouter) -> None:
    servico, status, *_ = montar()
    h = JogosHandler(servico)
    res = await h.run(_req(router, "já zerei o Subnautica"))
    assert res.ok and res.speech == "Anotado: você zerou Subnautica."
    assert (await status.get(SUB.chave)).status == "zerado"


async def test_esquece_esse_jogo_usa_o_ultimo_lembrado(router: LocalRouter) -> None:
    servico, status, *_ = montar()
    assert (await JogosHandler(servico).run(_req(router, "esquece esse jogo"))).speech == "Qual jogo?"
    h = JogosHandler(servico, ultimo=lambda: HK)
    res = await h.run(_req(router, "esquece esse jogo"))
    assert res.ok and (await status.get(HK.chave)).status == "largado"


async def test_esse_nao_so_vale_na_janela(router: LocalRouter) -> None:
    relogio = Relogio()
    servico, status, ind, _ = montar(relogio=relogio)
    await _zerado_rdr2(status)
    h = JogosHandler(servico, agora=relogio)
    ind_res = await h.run(_req(router, "o que eu jogo hoje"))
    assert ind_res.ok and ind_res.full_text

    relogio.t = AGORA + RECUSA_JANELA_S + 1
    fora = await h.run(_req(router, "esse não"))
    assert fora.speech == "Tá." and await ind.recusas() == {}

    relogio.t = AGORA
    await h.run(_req(router, "o que eu jogo hoje"))
    relogio.t = AGORA + 30
    dentro = await h.run(_req(router, "esse não"))
    assert dentro.speech.startswith("Tá") and await ind.recusas()


async def test_backlog_e_listas_pelo_handler(router: LocalRouter) -> None:
    servico, status, *_ = montar()
    await _zerado_rdr2(status)
    h = JogosHandler(servico)
    assert "Hollow Knight" in (await h.run(_req(router, "quais jogos eu larguei"))).speech
    assert "Red Dead Redemption 2" in (await h.run(_req(router, "qual meu jogo favorito"))).speech
    falta = await h.run(_req(router, "quanto falta do Hollow Knight"))
    assert falta.speech == "Não sei a duração de Hollow Knight."
    cabe = await h.run(_req(router, "o que cabe em 5 horas"))
    assert cabe.speech.startswith("Não sei a duração")
    novos = await h.run(_req(router, "me indica um jogo pra comprar"))
    assert novos.speech == "Não consegui pesquisar agora."
    assert _req(router, "o que cabe no feriado").intent.slot(SlotName.AMOUNT) is None

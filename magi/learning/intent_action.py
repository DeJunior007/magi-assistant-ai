"""Entrar/sair do Learning Mode por voz (tarefa LM1.4; design §10; spec §10; LM-005, P8).

Intents ``learning.start`` / ``learning.stop`` (``magi/core/intents.yaml``, frases PT e EN) →
``LearningIntentAction`` → ``LearningWiring.set_mode(on, reason="voice")``: o mesmo caminho do
``lm_mode`` do botão (cria/retoma ou fecha a sessão e confirma ``lm_mode`` aos clientes). Já no
estado pedido, só confirma, sem efeito. A resposta curta sai em português no código e vira inglês
pelo i18n (``en-gb.yaml``), o idioma da aula.

A ``LearningWiring`` nasce depois do ``assemble`` (``magi.core.service``); a ação a acha em tempo
de execução pelo gancho que a instalação deixa em ``TurnDeps.learning`` (``wiring_of``).

Sem atalho global e sem comando de terminal (P8): voz e botão no HUD são as únicas entradas.

Tema por voz (LM1.8, LM-014): ``learning.topic.{free,interview,game,news}`` →
``LearningTopicAction`` → ``LearningWiring.set_topic(tema, "voice")``, a mesma ação do botão. As
frases só existem no roteador **com sessão ativa** (filtro no ``best`` do roteador, ``_gate``):
fora da aula "vamos falar do jogo" segue o caminho antigo. A ação guarda o ``TopicBuilder`` com as
fontes do núcleo (``GameWatcher``, Steam, ``NewsRepo``); a ``LearningWiring`` o acha por
``builder_of``.
Roleplay (LI4.2, spec imersivo §12): ``learning.topic.roleplay`` traz o id do cenário no slot
constante ``text`` de cada frase ("let's roleplay a hotel check-in" → ``hotel_checkin``).

Entrevista pela vaga (LI1.4): ``learning.interview.job|last`` (só com sessão ativa) pedem a vaga
ao HUD (``lm_job_req``, D1) ou recarregam a última; ``learning.interview.next|skip|pause|end``
(só com simulação viva) são os comandos da spec §5.3 → ``LearningWiring.interview_command``.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from magi.common.config import ConfigError
from magi.common.contracts import ActionHandler, ActionRequest, ActionResult, IntentId
from magi.learning.contracts import Topic
from magi.learning.topic import NO_GAME, NO_NEWS, NO_SCENARIO, TopicBuilder

if TYPE_CHECKING:
    from magi.learning.wiring import LearningWiring

__all__ = [
    "INTENTS",
    "SAY_ALREADY_ON",
    "SAY_FAILED",
    "SAY_NOT_ON",
    "SAY_OFF",
    "SAY_ON",
    "SAY_UNAVAILABLE",
    "TOPIC_INTENTS",
    "INTERVIEW_INTENTS",
    "LearningIntentAction",
    "LearningInterviewAction",
    "LearningTopicAction",
    "builder_of",
    "enabled",
    "wire",
    "wire_persona",
    "wiring_of",
]

log = logging.getLogger(__name__)

INTENTS = frozenset({IntentId.LEARNING_START.value, IntentId.LEARNING_STOP.value})
#: Intent de voz → tema (LM1.8).
TOPIC_OF: dict[str, Topic] = {
    IntentId.LEARNING_TOPIC_FREE.value: Topic.FREE,
    IntentId.LEARNING_TOPIC_INTERVIEW.value: Topic.INTERVIEW,
    IntentId.LEARNING_TOPIC_GAME.value: Topic.GAME,
    IntentId.LEARNING_TOPIC_NEWS.value: Topic.NEWS,
    IntentId.LEARNING_TOPIC_ROLEPLAY.value: Topic.ROLEPLAY,  # cenário no slot ``text`` (LI4.2)
}
TOPIC_INTENTS = frozenset(TOPIC_OF)
#: Slot constante das frases de ``learning.topic.roleplay`` com o id do cenário (``intents.yaml``).
SCENARIO_SLOT = "text"
#: Entrevista pela vaga (LI1.4): vaga (com sessão) e comandos (com simulação viva) → ``cmd``.
JOB_INTENTS = frozenset({IntentId.LEARNING_INTERVIEW_JOB.value, IntentId.LEARNING_INTERVIEW_LAST.value})
RUN_CMD_OF: dict[str, str] = {
    IntentId.LEARNING_INTERVIEW_NEXT.value: "next",
    IntentId.LEARNING_INTERVIEW_SKIP.value: "skip_stage",
    IntentId.LEARNING_INTERVIEW_PAUSE.value: "pause",
    IntentId.LEARNING_INTERVIEW_END.value: "end",
}
RUN_INTENTS = frozenset(RUN_CMD_OF)
INTERVIEW_INTENTS = JOB_INTENTS | RUN_INTENTS
#: Marca no roteador de que o filtro "só com sessão" já foi instalado.
_GATED = "_learning_topic_gate"

# Frases em português (o i18n troca pelo inglês da aula, ``en-gb.yaml``).
SAY_ON = "Modo aula ligado. Bora conversar."
SAY_OFF = "Aula encerrada. Mandou bem."
SAY_ALREADY_ON = "O modo aula já está ligado."
SAY_NOT_ON = "Não tem aula aberta."
SAY_UNAVAILABLE = "Modo aula indisponível agora."
SAY_FAILED = "Não consegui trocar o modo aula."
SAY_TOPIC: dict[Topic, str] = {
    Topic.FREE: "Conversa livre, então.",
    Topic.INTERVIEW: "Beleza, entrevista técnica.",
    Topic.GAME: "Bora falar do jogo.",
    Topic.NEWS: "Bora falar das notícias.",
    Topic.ROLEPLAY: "Bora simular, então.",
}
SAY_TOPIC_FALLBACK: dict[str, str] = {
    NO_GAME: "Não vi jogo nenhum aberto. Conversa livre, então.",
    NO_NEWS: "Não tem notícia de hoje. Conversa livre, então.",
    NO_SCENARIO: "Não conheço esse cenário. Conversa livre, então.",
}
SAY_TOPIC_FAILED = "Não consegui trocar o tema."
SAY_JOB_ASKED = "Pegando a vaga que você copiou."
SAY_JOB_LAST = "Bora de novo com a última vaga."
SAY_NO_LAST_JOB = "Não tenho vaga nenhuma guardada."
SAY_NO_INTERVIEW = "Não tem entrevista rolando."
SAY_INTERVIEW_FAILED = "Não consegui mexer na entrevista."
SAY_RUN_CMD: dict[str, str] = {
    "next": "Beleza.",
    "skip_stage": "Próxima etapa, então.",
    "pause": "Entrevista pausada.",
    "end": "Entrevista encerrada.",
}

WiringRef = Callable[[], "LearningWiring | None"]


class LearningIntentAction:
    """``ActionHandler`` de ``learning.start`` / ``learning.stop`` (voz, ``end_reason = "voice"``)."""

    intents = INTENTS

    def __init__(self, wiring: WiringRef) -> None:
        self._wiring = wiring

    async def run(self, req: ActionRequest) -> ActionResult:
        wiring = self._wiring()
        if wiring is None:
            return ActionResult(ok=False, speech=SAY_UNAVAILABLE)
        on = req.intent.id == IntentId.LEARNING_START.value
        was_on = wiring.session.active
        try:
            await wiring.set_mode(on, "voice")
        except Exception:
            log.exception("learning: falha ao %s o modo por voz", "ligar" if on else "desligar")
            return ActionResult(ok=False, speech=SAY_FAILED)
        if on:
            return ActionResult(ok=True, speech=SAY_ALREADY_ON if was_on else SAY_ON)
        return ActionResult(ok=True, speech=SAY_OFF if was_on else SAY_NOT_ON)


class LearningTopicAction:
    """``ActionHandler`` de ``learning.topic.*`` (voz): mesma ação do botão ``lm_topic``."""

    intents = TOPIC_INTENTS

    def __init__(self, wiring: WiringRef, builder: TopicBuilder | None = None) -> None:
        self._wiring = wiring
        self.builder = builder

    async def run(self, req: ActionRequest) -> ActionResult:
        wiring = self._wiring()
        if wiring is None:
            return ActionResult(ok=False, speech=SAY_UNAVAILABLE)
        if not wiring.session.active:
            return ActionResult(ok=False, speech=SAY_NOT_ON)
        try:
            slot = req.intent.slot(SCENARIO_SLOT)  # roleplay: id do cenário na frase (LI4.2)
            ctx = await wiring.set_topic(TOPIC_OF[req.intent.id], "voice",
                                         scenario=slot.value if slot is not None else None)
        except Exception:
            log.exception("learning: falha ao trocar o tema por voz")
            return ActionResult(ok=False, speech=SAY_TOPIC_FAILED)
        if ctx is None:
            return ActionResult(ok=False, speech=SAY_NOT_ON)
        if ctx.detail in SAY_TOPIC_FALLBACK:
            return ActionResult(ok=True, speech=SAY_TOPIC_FALLBACK[ctx.detail])
        return ActionResult(ok=True, speech=SAY_TOPIC[ctx.topic])


class LearningInterviewAction:
    """``ActionHandler`` de ``learning.interview.*`` (voz): vaga copiada, última vaga e comandos."""

    intents = INTERVIEW_INTENTS

    def __init__(self, wiring: WiringRef) -> None:
        self._wiring = wiring

    async def run(self, req: ActionRequest) -> ActionResult:
        wiring = self._wiring()
        if wiring is None:
            return ActionResult(ok=False, speech=SAY_UNAVAILABLE)
        if not wiring.session.active:
            return ActionResult(ok=False, speech=SAY_NOT_ON)
        iid = req.intent.id
        try:
            if iid == IntentId.LEARNING_INTERVIEW_JOB.value:
                await wiring.request_job()
                return ActionResult(ok=True, speech=SAY_JOB_ASKED)
            if iid == IntentId.LEARNING_INTERVIEW_LAST.value:
                if await wiring.last_job():
                    return ActionResult(ok=True, speech=SAY_JOB_LAST)
                return ActionResult(ok=False, speech=SAY_NO_LAST_JOB)
            cmd = RUN_CMD_OF[iid]
            if wiring.live_run() is None:
                return ActionResult(ok=False, speech=SAY_NO_INTERVIEW)
            await wiring.interview_command(cmd, "voice")
        except Exception:
            log.exception("learning: falha no comando de entrevista %s", iid)
            return ActionResult(ok=False, speech=SAY_INTERVIEW_FAILED)
        return ActionResult(ok=True, speech=SAY_RUN_CMD[cmd])


def builder_of(deps: Any) -> TopicBuilder | None:
    """``TopicBuilder`` deixado pelo ``wire`` na ação de tema (``None`` = sem ação/fontes)."""
    by_intent = getattr(getattr(deps, "actions", None), "_by_intent", None) or {}
    handler = by_intent.get(IntentId.LEARNING_TOPIC_FREE.value)
    builder = getattr(handler, "builder", None)
    return builder if isinstance(builder, TopicBuilder) else None


def _gate(router: Any, active: Callable[[], bool], live: Callable[[], bool] = lambda: False) -> None:
    """Intents de tema e de vaga só com sessão ativa; comandos da entrevista só com simulação
    viva (``live``): fora disso o ``best`` do roteador não as vê."""
    if router is None or not hasattr(router, "intents") or getattr(router, _GATED, False):
        return
    inner = router.best

    def best(text: str) -> Any:
        on = active()
        hidden = (frozenset() if on else TOPIC_INTENTS | JOB_INTENTS) | (
            frozenset() if on and live() else RUN_INTENTS)
        if not hidden:
            return inner(text)
        saved = router.intents
        router.intents = [s for s in saved if s.id not in hidden]
        try:
            return inner(text)
        finally:
            router.intents = saved

    router.best = best
    setattr(router, _GATED, True)


def wiring_of(deps: Any) -> LearningWiring | None:
    """``LearningWiring`` instalada no núcleo (``install`` põe ``wiring.on_turn`` em
    ``TurnDeps.learning``), ou ``None`` com o modo desligado/não instalado."""
    from magi.learning.wiring import LearningWiring

    owner = getattr(getattr(deps, "learning", None), "__self__", None)
    return owner if isinstance(owner, LearningWiring) else None


def session_active(deps: Any) -> bool:
    """Há uma aula aberta agora."""
    wiring = wiring_of(deps)
    return wiring is not None and wiring.session.active


def enabled(config: Any) -> bool:
    """``[learning] enabled`` (config inválida = desligado, como no ``wiring.install``)."""
    from magi.learning.config import learning_config

    try:
        return learning_config(config).enabled
    except (ConfigError, AttributeError, TypeError) as e:
        log.debug("learning: config indisponível (%s); modo desligado", e)
        return False


def wire(
    config: Any, deps: Any, found: list[ActionHandler], *, topics: TopicBuilder | None = None,
) -> list[ActionHandler]:
    """Registro das ações no núcleo (``assemble``). Com o modo desligado, as frases somem do
    roteador e o núcleo fica como antes (vão ao agente). ``topics``: fontes do tema (LM1.8)."""
    router = getattr(deps, "router", None)
    if not enabled(config):
        if router is not None and hasattr(router, "intents"):
            router.intents = [s for s in router.intents
                              if s.id not in INTENTS | TOPIC_INTENTS | INTERVIEW_INTENTS]
        return found

    def active() -> bool:
        wiring = wiring_of(deps)
        return wiring is not None and wiring.session.active

    def live() -> bool:
        wiring = wiring_of(deps)
        return wiring is not None and wiring.live_run() is not None

    _gate(router, active, live)
    if not any(INTENTS & set(h.intents) for h in found):
        found = [*found, LearningIntentAction(lambda: wiring_of(deps))]
    if not any(TOPIC_INTENTS & set(h.intents) for h in found):
        found = [*found, LearningTopicAction(lambda: wiring_of(deps), topics)]
    if not any(INTERVIEW_INTENTS & set(h.intents) for h in found):
        found = [*found, LearningInterviewAction(lambda: wiring_of(deps))]
    return found


def wire_persona(config: Any, deps: Any) -> bool:
    """Persona do Learning Mode no agente (``persona.install``), ativa só com sessão aberta."""
    if not enabled(config):
        return False
    from magi.learning import persona

    def active() -> bool:
        wiring = wiring_of(deps)
        return wiring is not None and wiring.session.active

    def topic() -> str | None:
        wiring = wiring_of(deps)
        return wiring._topic_block() if wiring is not None else None  # run viva: run.block (LI1.4)

    return persona.install(deps.agent, active, topic=topic)

"""Entrega proativa (R15.1, R15.2, R15.6): o único caminho para o Magui falar sem ser chamado.

``ProactiveSink.deliver(kind, speech, card, priority)``:

- o ``card`` (se houver) vai para o HUD na hora: a tela nunca interrompe nada;
- ``Priority.SCREEN``, call no Discord (qualquer satélite com ``in_call``) ou nenhum satélite
  conectado → a frase vira legenda (``SubtitleMsg``), sem voz (R15.2);
- ``Priority.VOICE`` fora de call → a frase entra numa fila e é falada pelo satélite
  (``ProactiveTarget.announce``) só quando ele estiver dormindo e livre: nunca corta uma fala ou
  um turno em curso. Se a call começar enquanto espera, ou se o satélite seguir ocupado por
  ``max_wait_s``, a frase cai para legenda.

Usos: alertas (5.3, ``magi.core.proactive.alerts``), notícias (6.10: "bomba" com
``Priority.VOICE``, "alta" com ``Priority.SCREEN``) e sugestão de música (5.4).

``offer`` (5.4): pergunta com resposta. Falada, o satélite abre a escuta curta de confirmação;
"sim/bora/pode" chama ``Offer.accept`` (o resultado é falado), "não" chama ``Offer.decline``,
silêncio volta a dormir calado. Falada ou só na tela (call/sem satélite), ela também vai para o HUD
com botões (``AskMsg``, leva 3 P1), que valem por ``Offer.ttl_s``:

- voz e botão valem ao mesmo tempo e o primeiro ganha (``Offer.tomar``): o outro se cala;
- ``responder(id, v)`` é o botão: ``yes`` faz e fala o resultado, ``no`` é o "não" falado, ``skip`` (X,
  clicar fora) some sem fala e sem contar como recusa. Id velho não faz nada;
- uma pergunta por vez: a nova toma o lugar da anterior; ninguém respondeu, ela só vence.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Coroutine, Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol, runtime_checkable

from magi.common.contracts import (
    ActionRequest,
    ActionResult,
    AskEndMsg,
    AskMsg,
    CardMsg,
    Expression,
    HudSink,
    SubtitleMsg,
)
from magi.core.compose import compose
from magi.core.i18n import tr

log = logging.getLogger(__name__)

RETRY_S = 0.5
MAX_WAIT_S = 120.0
#: Quanto tempo os botões da pergunta ficam no HUD.
PERGUNTA_S = 60.0
#: Folga do núcleo sobre o prazo do HUD: o clique no último segundo ainda vale.
PERGUNTA_FOLGA_S = 3.0
#: Resposta a um "não" para uma pergunta proativa, falado ou no botão.
SAY_DECLINED = "Beleza."
SAY_FAILED = "Tentei e não consegui."


class Priority(StrEnum):
    """Como entregar: ``voice`` fala fora de call (e mostra); ``screen`` só mostra."""

    VOICE = "voice"
    SCREEN = "screen"


class Outcome(StrEnum):
    """Resultado de ``deliver``: ``queued`` = vai ser falada; ``screen`` = só na tela."""

    QUEUED = "queued"
    SCREEN = "screen"


@dataclass(frozen=True, slots=True)
class Offer:
    """Pergunta proativa com resposta (5.4): ``accept`` no "sim", ``decline`` no "não". ``sim``/``nao``:
    o que os botões dizem; ``ttl_s``: quanto tempo eles ficam; ``perigosa``: por voz, só "confirma" ou
    "sim" valem (R5.4), não um "beleza".

    ``vale`` e ``tomar`` são do ``ProactiveSink`` (quem cria a oferta não preenche): a pergunta ainda
    espera resposta?, e pegar a vez de responder (``False`` = o outro lado já respondeu)."""

    accept: Callable[[], Awaitable[ActionResult]]
    decline: Callable[[], Any] | None = None
    sim: str = "Quero"
    nao: str = "Agora não"
    ttl_s: float = PERGUNTA_S
    perigosa: bool = False
    vale: Callable[[], bool] | None = None
    tomar: Callable[[], bool] | None = None


@runtime_checkable
class ProactiveTarget(Protocol):
    """Satélite que pode falar um aviso (``magi.core.turn.TurnMachine``)."""

    @property
    def in_call(self) -> bool: ...

    async def announce(
        self, text: str, expression: Expression | None = None, *, offer: Offer | None = None
    ) -> bool:
        """Fala se estiver dormindo e livre; ``False`` = ocupado, tente depois. ``offer``: escuta
        a resposta depois da fala (5.4)."""
        ...


Targets = Callable[[], Iterable[ProactiveTarget]]


@dataclass(frozen=True, slots=True)
class _Item:
    kind: str
    speech: str
    expression: Expression | None
    pergunta: Pergunta | None = None


class Pergunta:
    """Uma ``Offer`` entregue: tem id e um dono só (quem ``tomar`` primeiro)."""

    def __init__(self, sink: ProactiveSink, kind: str, text: str, origem: Offer) -> None:
        self._sink = sink
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind
        # a mesma frase da legenda: a fala passa pelo ``compose`` (até duas frases, sem URL)
        self.text = compose(ActionResult(ok=True, speech=text)).speech
        self.origem = origem
        self.offer = dataclasses.replace(origem, vale=self.vale, tomar=self.tomar)
        self.ate: float | None = None  # ``None`` = ainda na fila, sem prazo correndo
        self._fechada = False

    def vale(self) -> bool:
        return not self._fechada and (self.ate is None or self._sink._clock() < self.ate)

    def tomar(self) -> bool:
        if not self.vale():
            return False
        self._fechada = True
        self._sink._respondida(self)
        return True

    def largar(self) -> None:
        """Outra pergunta tomou o lugar desta: ninguém mais responde."""
        self._fechada = True


class ProactiveSink:
    """Fila de avisos proativos. ``targets`` pode ser ligado depois (o serviço Wyoming nasce
    depois do ``assemble``); sem ele, tudo vai só para a tela."""

    def __init__(
        self,
        hud: HudSink,
        targets: Targets | None = None,
        *,
        retry_s: float = RETRY_S,
        max_wait_s: float = MAX_WAIT_S,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.hud = hud
        self.targets = targets
        self.retry_s = retry_s
        self.max_wait_s = max_wait_s
        self._sleep = sleep
        self._clock = clock
        self._queue: asyncio.Queue[_Item] = asyncio.Queue()
        self._worker: asyncio.Task[None] | None = None
        #: roda uma ação confirmada (``ActionRegistry.run``), para o resultado que pede "confirma"
        self.executar: Callable[[ActionRequest], Awaitable[ActionResult]] | None = None
        self._pergunta: Pergunta | None = None  # a que está nos botões do HUD
        self._na_fila: list[Pergunta] = []  # as que ainda esperam a vez de ser faladas
        self._tarefas: set[asyncio.Task[Any]] = set()

    def _targets(self) -> list[ProactiveTarget]:
        if self.targets is None:
            return []
        try:
            return list(self.targets())
        except Exception:
            log.exception("não consegui listar os satélites")
            return []

    def in_call(self) -> bool:
        return any(t.in_call for t in self._targets())

    async def deliver(
        self,
        kind: str,
        speech: str,
        card: CardMsg | None = None,
        priority: Priority = Priority.VOICE,
        *,
        expression: Expression | None = None,
        offer: Offer | None = None,
        translate: bool = True,
    ) -> Outcome:
        """Entrega um aviso (ver docstring do módulo). Não espera a fala terminar. Fala e título
        do card saem no idioma de ``[speech] language`` (``magi.core.i18n``); ``translate=False``
        manda como veio (texto com segredo, como o código de pareamento: o ``tr`` loga o que não
        traduz)."""
        if translate:
            speech = tr(speech)
        if card is not None:
            if translate and (title := tr(card.title)) != card.title:
                card = dataclasses.replace(card, title=title)
            await self.hud.send(card)
        pergunta = Pergunta(self, kind, speech, offer) if offer is not None and speech else None
        targets = self._targets()
        if priority is Priority.SCREEN or not targets or any(t.in_call for t in targets):
            if speech:
                await self.hud.send(SubtitleMsg(speech))
            await self._mostrar(pergunta)
            log.info("aviso %s só na tela: %s", kind, speech)
            return Outcome.SCREEN
        if speech:
            if pergunta is not None:
                self._na_fila.append(pergunta)
            self._queue.put_nowait(_Item(kind, speech, expression, pergunta))
            if self._worker is None or self._worker.done():
                self._worker = asyncio.create_task(self._run())
        return Outcome.QUEUED

    # -- perguntas com botão (leva 3, P1) --------------------------------------------------------

    async def _mostrar(self, p: Pergunta | None) -> None:
        """A pergunta começou a ser feita: os botões aparecem e o prazo corre."""
        if p is None or not p.vale():
            return
        if p in self._na_fila:
            self._na_fila.remove(p)
        if self._pergunta is not None:
            self._pergunta.largar()
        self._pergunta = p
        p.ate = self._clock() + p.offer.ttl_s + PERGUNTA_FOLGA_S
        await self.hud.send(AskMsg(p.id, p.text, yes=p.offer.sim, no=p.offer.nao, ttl=p.offer.ttl_s))

    def _respondida(self, p: Pergunta) -> None:
        if p in self._na_fila:
            self._na_fila.remove(p)
        if self._pergunta is p:
            self._pergunta = None
            self._spawn(self.hud.send(AskEndMsg(p.id)))

    def retirar(self, offer: Offer) -> None:
        """A pergunta perdeu o sentido (respondida noutro lugar, prazo do pedido): os botões somem."""
        for p in (self._pergunta, *self._na_fila):
            if p is not None and p.origem is offer:
                p.tomar()

    def responder(self, qid: str, v: str) -> bool:
        """O botão do HUD: ``yes``, ``no`` ou ``skip``. ``False`` = pergunta velha, já respondida ou
        resposta desconhecida (nada acontece). Não espera a ação: o leitor do socket segue livre."""
        p = self._pergunta
        if p is None or p.id != qid or v not in ("yes", "no", "skip") or not p.tomar():
            log.info("HUD: resposta %s de pergunta que não vale mais", v)
            return False
        log.info("aviso %s respondido no HUD: %s", p.kind, v)
        self._spawn(self._respondeu(p, v))
        return True

    async def _respondeu(self, p: Pergunta, v: str) -> None:
        for t in self._targets():  # a voz se cala: nem a pergunta segue, nem a escuta
            largar = getattr(t, "largar_oferta", None)
            if largar is not None:
                await largar(p.offer)
        if v == "skip":
            return
        if v == "no":
            if p.offer.decline is not None:
                p.offer.decline()
            await self.deliver(p.kind, SAY_DECLINED)
            return
        try:
            r = await p.offer.accept()
        except Exception:
            log.exception("aviso %s: o sim falhou", p.kind)
            r = ActionResult(ok=False, speech=SAY_FAILED, expression=Expression.CONFUSED)
        for card in r.cards:
            await self.hud.send(card)
        await self.deliver(p.kind, r.speech or "", expression=r.expression, offer=self._confirmar(r))

    def _confirmar(self, r: ActionResult) -> Offer | None:
        """O "sim" pediu confirmação (ação perigosa): vira outra pergunta, com os botões dela."""
        req, executar = r.on_confirm, self.executar
        if not r.needs_confirmation or req is None or executar is None:
            return None
        return Offer(accept=lambda: executar(req), sim="Confirmo", nao="Não", perigosa=r.dangerous)

    def _spawn(self, coro: Coroutine[Any, Any, Any]) -> None:
        t = asyncio.get_running_loop().create_task(coro)
        self._tarefas.add(t)
        t.add_done_callback(self._tarefas.discard)

    async def drain(self) -> None:
        """Espera a fila esvaziar (testes e desligamento ordenado)."""
        await self._queue.join()

    async def aclose(self) -> None:
        for t in list(self._tarefas):
            t.cancel()
        await asyncio.gather(*self._tarefas, return_exceptions=True)
        worker, self._worker = self._worker, None
        if worker is not None and not worker.done():
            worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await worker

    async def _run(self) -> None:
        while True:
            item = await self._queue.get()
            try:
                await self._speak(item)
            except Exception:
                log.exception("aviso %s falhou", item.kind)
            finally:
                self._queue.task_done()

    async def _speak(self, item: _Item) -> None:
        deadline = self._clock() + self.max_wait_s
        while True:
            targets = self._targets()
            if not targets or any(t.in_call for t in targets):
                break
            p = item.pergunta
            if p is not None and not p.vale():  # perdeu o sentido enquanto esperava a vez
                return
            extra = {"offer": p.offer} if p is not None else {}
            if await targets[0].announce(item.speech, item.expression, **extra):
                await self._mostrar(p)
                log.info("aviso %s falado: %s", item.kind, item.speech)
                return
            if self._clock() >= deadline:
                log.info("aviso %s esperou demais; vai para a tela", item.kind)
                break
            await self._sleep(self.retry_s)
        await self.hud.send(SubtitleMsg(item.speech))
        await self._mostrar(item.pergunta)

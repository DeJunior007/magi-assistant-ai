"""Ações das intents de jogos (spec §17.9, DSJ6). Dono: IL6.6.

``jogo.marcar`` resolve o ``{text}`` pela biblioteca (o ``{game}`` do roteador só conhece os
instalados); "esquece esse jogo" usa o último lembrado pela iniciativa (``ultimo``). ``jogos.recusar``
só vale até ``RECUSA_JANELA_S`` depois de uma indicação. ``lazer.backlog`` atende "quanto falta" e
"o que cabe".
"""

from __future__ import annotations

import time
from collections.abc import Callable

from magi.agent.tools.jogos import para_action
from magi.common.contracts import ActionRequest, ActionResult, IntentId, SlotName
from magi.games.servico import ServicoJogos
from magi.games.tipos import STATUS, Jogo, Pedido, Resposta, Status

RECUSA_JANELA_S = 120.0


class JogosHandler:
    """``ActionHandler`` das intents da biblioteca de jogos. ``ultimo``: () → último jogo lembrado
    (``IniciativaJogos.ultimo``)."""

    intents = frozenset(
        {
            IntentId.JOGO_MARCAR.value,
            IntentId.JOGOS_INDICAR.value,
            IntentId.JOGOS_PARADOS.value,
            IntentId.JOGOS_FAVORITO.value,
            IntentId.JOGOS_RECUSAR.value,
            IntentId.LAZER_BACKLOG.value,
        }
    )

    def __init__(
        self,
        servico: ServicoJogos,
        ultimo: Callable[[], Jogo | None] | None = None,
        agora: Callable[[], float] = time.time,
    ) -> None:
        self.servico = servico
        self.ultimo = ultimo
        self.agora = agora

    async def run(self, req: ActionRequest) -> ActionResult:
        iid = req.intent.id
        texto = _slot(req, SlotName.TEXT)
        modo = _slot(req, SlotName.QUERY)
        if iid == IntentId.JOGO_MARCAR.value:
            r = await self._marcar(texto, modo, req.text)
        elif iid == IntentId.JOGOS_INDICAR.value:
            tipo = modo if modo in ("novos", "coop", "biblioteca") else "hoje"
            r = await self.servico.indicar(Pedido(tipo=tipo, parecido_com=texto or None))  # type: ignore[arg-type]
        elif iid == IntentId.JOGOS_PARADOS.value:
            r = await self.servico.parados()
        elif iid == IntentId.JOGOS_FAVORITO.value:
            r = await self.servico.favoritos()
        elif iid == IntentId.JOGOS_RECUSAR.value:
            r = await self._recusar(req.text)
        elif iid == IntentId.LAZER_BACKLOG.value:
            r = await self._backlog(req, texto, modo)
        else:
            return ActionResult(ok=False, speech="Não sei fazer isso com jogos.")
        return para_action(r)

    async def _marcar(self, texto: str, modo: str, fala: str) -> Resposta:
        status, gosto = _modo_marcar(modo or "")
        if status is None and gosto is None:
            status, gosto = _modo_da_fala(fala)
        nome = texto
        if not nome:
            jogo = self.ultimo() if self.ultimo is not None else None
            if jogo is None:
                return Resposta("Qual jogo?", ok=False)
            nome = jogo.nome
        return await self.servico.marcar(nome, status=status, gosto=gosto)

    async def _recusar(self, fala: str) -> Resposta:
        quando = self.servico.indicado_em
        if quando is not None and self.agora() - quando <= RECUSA_JANELA_S:
            return await self.servico.recusar_ultima()
        if "outro" in fala.casefold():  # "outro jogo" sem indicação recente = "me indica um"
            return await self.servico.indicar(Pedido())
        return Resposta("Tá.")

    async def _backlog(self, req: ActionRequest, texto: str, modo: str) -> Resposta:
        if modo == "falta" or (texto and modo != "cabe"):
            return await self.servico.quanto_falta(texto) if texto else Resposta("Qual jogo?", ok=False)
        horas = _horas(_slot(req, SlotName.AMOUNT)) or FERIADO_H
        return await self.servico.cabe(horas)


FERIADO_H = 12.0  # "o que cabe no feriado" sem número: 3 dias de ~4 h
_STATUS_FALA: tuple[tuple[tuple[str, ...], Status | None, int | None], ...] = (
    (("odiei",), "nao_curti", -2),
    (("nao curti", "não curti"), "nao_curti", None),
    (("zerei", "platinei", "terminei"), "zerado", None),
    (("larguei", "desisti", "esquece"), "largado", None),
    (("adoro", "amo"), None, 2),
)


def _slot(req: ActionRequest, name: str) -> str:
    s = req.intent.slot(name)
    return (s.value if s is not None else "").strip()


def _horas(valor: str) -> float | None:
    try:
        h = float(valor.replace(",", "."))
    except ValueError:
        return None
    return h if h > 0 else None


def _modo_marcar(modo: str) -> tuple[Status | None, int | None]:
    """Slot constante do ``intents.yaml``: ``"status"``, ``"status:gosto"`` ou ``":gosto"``."""
    st, _, g = modo.partition(":")
    status = st if st in STATUS else None
    try:
        gosto = int(g) if g else None
    except ValueError:
        gosto = None
    return status, gosto  # type: ignore[return-value]


def _modo_da_fala(fala: str) -> tuple[Status | None, int | None]:
    f = fala.casefold()
    for palavras, status, gosto in _STATUS_FALA:
        if any(p in f for p in palavras):
            return status, gosto
    return None, None

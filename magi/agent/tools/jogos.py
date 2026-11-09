"""Tools da biblioteca de jogos para o agente local (spec §17.9, RL.14, RL.19). Dono: IL6.6.

Padrão do ``steam.py``: ``ToolSpec``, ``danger = False``, fala curta e ``full_text`` = legenda da
:class:`magi.games.tipos.Resposta`. Todas chamam o mesmo :class:`ServicoJogos` das intents.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from magi.agent.tools.base import arg_int, arg_str
from magi.common.contracts import ActionResult, Expression, ToolSpec, TurnContext
from magi.games.servico import ServicoJogos
from magi.games.tipos import STATUS, Pedido, Resposta

_TIPOS = ("hoje", "biblioteca", "novos", "coop")
SAY_QUAL_JOGO = "Qual jogo?"

JOGOS_INDICAR_SPEC = ToolSpec(
    name="jogos_indicar",
    description=(
        "Indica jogos para o Pedro: da biblioteca dele (nunca abertos, parados) ou novos para comprar, "
        "cada um com o motivo. tipo: hoje (padrão), biblioteca, novos ou coop; parecido_com: \"tipo X\"; "
        "jogadores: quantos no co-op; horas: o tempo que ele tem."
    ),
    parameters={
        "type": "object",
        "properties": {
            "tipo": {"type": "string", "enum": ["hoje", "biblioteca", "novos", "coop"]},
            "parecido_com": {"type": "string", "description": "Jogo de referência (\"tipo Red Dead\")"},
            "jogadores": {"type": "integer", "minimum": 1},
            "horas": {"type": "number", "minimum": 0},
        },
        "required": ["tipo"],
    },
)

JOGOS_VER_SPEC = ToolSpec(
    name="jogos_ver",
    description=(
        "Consulta a biblioteca de jogos do Pedro: favoritos, parados, por_que (a conta de um jogo), "
        "quanto_falta (HowLongToBeat menos as horas dele) ou cabe (o que dá para jogar em N horas)."
    ),
    parameters={
        "type": "object",
        "properties": {
            "o_que": {
                "type": "string",
                "enum": ["favoritos", "parados", "por_que", "quanto_falta", "cabe"],
            },
            "jogo": {"type": "string", "description": "Nome do jogo (por_que, quanto_falta)"},
            "horas": {"type": "number", "minimum": 0, "description": "Horas disponíveis (cabe)"},
        },
        "required": ["o_que"],
    },
)

JOGOS_MARCAR_SPEC = ToolSpec(
    name="jogos_marcar",
    description=(
        "Grava o que o Pedro disse de um jogo: status (zerado, jogando, largado, nao_curti, quero_jogar, "
        "nunca_abri), gosto (-2 a 2), nota (1 a 5) e o motivo, se ele deu."
    ),
    parameters={
        "type": "object",
        "properties": {
            "jogo": {"type": "string"},
            "status": {
                "type": "string",
                "enum": ["zerado", "jogando", "largado", "nao_curti", "quero_jogar", "nunca_abri"],
            },
            "gosto": {"type": "integer", "minimum": -2, "maximum": 2},
            "nota": {"type": "integer", "minimum": 1, "maximum": 5},
            "motivo": {"type": "string"},
        },
        "required": ["jogo"],
    },
)


def _num(args: Mapping[str, Any], key: str) -> float | None:
    v = args.get(key)
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def para_action(r: Resposta) -> ActionResult:
    """``Resposta`` → ``ActionResult``: fala curta e ``full_text`` = legenda."""
    return ActionResult(
        ok=r.ok, speech=r.fala, full_text=r.legenda or None,
        expression=None if r.ok else Expression.CONFUSED,
    )


class _JogosTool:
    spec: ToolSpec
    danger = False

    def __init__(self, servico: ServicoJogos) -> None:
        self.servico = servico

    @property
    def name(self) -> str:
        return self.spec.name

    async def run(self, args: Mapping[str, Any], ctx: TurnContext, text: str = "") -> ActionResult:
        return para_action(await self._chamar(args))

    async def _chamar(self, args: Mapping[str, Any]) -> Resposta:
        raise NotImplementedError


class JogosIndicarTool(_JogosTool):
    """``jogos_indicar`` → ``ServicoJogos.indicar``."""

    spec = JOGOS_INDICAR_SPEC

    async def _chamar(self, args: Mapping[str, Any]) -> Resposta:
        tipo = arg_str(args, "tipo") or "hoje"
        if tipo not in _TIPOS:
            tipo = "hoje"
        jogadores = arg_int(args, "jogadores")
        return await self.servico.indicar(Pedido(
            tipo=tipo,  # type: ignore[arg-type]
            parecido_com=arg_str(args, "parecido_com") or None,
            jogadores=jogadores if jogadores and jogadores > 0 else None,
            horas=_num(args, "horas"),
        ))


class JogosVerTool(_JogosTool):
    """``jogos_ver`` → o método do ``ServicoJogos`` com o nome de ``o_que``."""

    spec = JOGOS_VER_SPEC

    async def _chamar(self, args: Mapping[str, Any]) -> Resposta:
        o_que = arg_str(args, "o_que")
        jogo = arg_str(args, "jogo")
        if o_que == "favoritos":
            return await self.servico.favoritos()
        if o_que == "parados":
            return await self.servico.parados()
        if o_que == "por_que":
            jogo = jogo or self.servico.ultima_indicada or ""
            return await self.servico.por_que(jogo) if jogo else Resposta(SAY_QUAL_JOGO, ok=False)
        if o_que == "quanto_falta":
            return await self.servico.quanto_falta(jogo) if jogo else Resposta(SAY_QUAL_JOGO, ok=False)
        if o_que == "cabe":
            horas = _num(args, "horas")
            if horas is None or horas <= 0:
                return Resposta("Quantas horas você tem?", ok=False)
            return await self.servico.cabe(horas)
        return Resposta("Ver o quê: favoritos, parados, por que, quanto falta ou o que cabe?", ok=False)


class JogosMarcarTool(_JogosTool):
    """``jogos_marcar`` → ``ServicoJogos.marcar``."""

    spec = JOGOS_MARCAR_SPEC

    async def _chamar(self, args: Mapping[str, Any]) -> Resposta:
        st = arg_str(args, "status") or None
        return await self.servico.marcar(
            arg_str(args, "jogo"),
            status=st if st in STATUS else None,  # type: ignore[arg-type]
            gosto=arg_int(args, "gosto"),
            nota=arg_int(args, "nota"),
            motivo=arg_str(args, "motivo") or None,
        )


def jogos_tools(servico: ServicoJogos) -> list[_JogosTool]:
    """As 3 tools da biblioteca de jogos sobre o mesmo serviço das intents."""
    return [JogosIndicarTool(servico), JogosVerTool(servico), JogosMarcarTool(servico)]

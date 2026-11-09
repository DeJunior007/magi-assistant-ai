"""Tools da biblioteca de jogos para o agente local (spec §17.9, RL.14, RL.19). Dono: IL6.6.

Padrão do ``steam.py``: ``ToolSpec``, ``danger = False``, fala curta e ``full_text`` = legenda da
:class:`magi.games.tipos.Resposta`. Todas chamam o mesmo :class:`ServicoJogos` das intents.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from magi.common.contracts import ActionResult, ToolSpec, TurnContext
from magi.games.servico import ServicoJogos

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


class _JogosTool:
    spec: ToolSpec
    danger = False

    def __init__(self, servico: ServicoJogos) -> None:
        raise NotImplementedError("IL6.6")

    @property
    def name(self) -> str:
        return self.spec.name

    async def run(self, args: Mapping[str, Any], ctx: TurnContext, text: str = "") -> ActionResult:
        raise NotImplementedError("IL6.6")


class JogosIndicarTool(_JogosTool):
    """``jogos_indicar`` → ``ServicoJogos.indicar``."""

    spec = JOGOS_INDICAR_SPEC


class JogosVerTool(_JogosTool):
    """``jogos_ver`` → o método do ``ServicoJogos`` com o nome de ``o_que``."""

    spec = JOGOS_VER_SPEC


class JogosMarcarTool(_JogosTool):
    """``jogos_marcar`` → ``ServicoJogos.marcar``."""

    spec = JOGOS_MARCAR_SPEC

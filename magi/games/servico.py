"""Serviço da biblioteca de jogos: o que intents e tools chamam (spec §17.9, RL.14, RL.19). Dono: IL6.6.

Todos os métodos devolvem :class:`Resposta`. Nome ambíguo (2 candidatos a menos de 0,05) → "Qual: A
ou B?"; não achado → "Não achei {x} na sua biblioteca". Resposta de lista termina a legenda com o
``biblioteca.aviso``; a fala diz "lista aproximada" só na 1ª resposta do dia.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping

from magi.games.config import GamesConfig
from magi.games.tipos import (
    Biblioteca,
    FonteLoja,
    Hltb,
    IndicacoesRepo,
    Pedido,
    Pesquisa,
    Resposta,
    SessoesRepo,
    Status,
    StatusRepo,
)

AMBIGUO_DELTA = 0.05


class ServicoJogos:
    """``lembrar(texto)``: grava uma memória ("{verbo} {jogo}: {motivo}"); ``None`` = não grava."""

    def __init__(
        self,
        biblioteca: Biblioteca,
        status: StatusRepo,
        sessoes: SessoesRepo,
        indicacoes: IndicacoesRepo,
        loja: FonteLoja,
        hltb: Hltb,
        pesquisa: Pesquisa | None,
        cfg: GamesConfig,
        agora: Callable[[], float],
        lembrar: Callable[[str], Awaitable[None]] | None,
        pesos_tag: Mapping[str, float],
    ) -> None:
        raise NotImplementedError("IL6.6")

    async def indicar(self, pedido: Pedido) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def favoritos(self) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def parados(self) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def por_que(self, nome: str) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def marcar(
        self,
        nome: str,
        status: Status | None = None,
        gosto: int | None = None,
        nota: int | None = None,
        motivo: str | None = None,
    ) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def quanto_falta(self, nome: str) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def cabe(self, horas: float) -> Resposta:
        raise NotImplementedError("IL6.6")

    async def recusar_ultima(self) -> Resposta:
        raise NotImplementedError("IL6.6")

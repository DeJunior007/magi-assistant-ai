"""Indicação da biblioteca, motivo, quanto falta e o que cabe (spec §17.7, RL.17–RL.20). Dono: IL6.4.

Funções puras sobre os tipos da §17.1. ``infos``: appid → :class:`InfoLoja`; ``duracoes``: chave →
:class:`Duracao`; ``recentes``: chaves indicadas nos últimos ``nao_repetir_dias``; ``recusas``: chave →
quantas vezes recusou; ``pesos_tag``: tabela ``[tags]`` do seed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from magi.games.config import GamesConfig
from magi.games.tipos import Duracao, Indicacao, InfoLoja, Jogo, Pedido, StatusJogo


def indicar_biblioteca(
    jogos: Sequence[Jogo],
    status: Mapping[str, StatusJogo],
    infos: Mapping[int, InfoLoja],
    duracoes: Mapping[str, Duracao],
    cfg: GamesConfig,
    agora: float,
    pedido: Pedido,
    recentes: set[str],
    recusas: Mapping[str, int],
    pesos_tag: Mapping[str, float],
    parecido: Jogo | None,
) -> list[Indicacao]:
    """Candidatos nunca abertos / ``quero_jogar`` pontuados pelo top (passos 1–8 da §17.7)."""
    raise NotImplementedError("IL6.4")


def motivo(
    ind: Indicacao,
    top: Sequence[Jogo],
    *,
    jogo: Jogo | None = None,
    cfg: GamesConfig | None = None,
    agora: float = 0.0,
    ultima_conquista: str | None = None,
) -> str:
    """Uma frase, na ordem do que pesou mais ("é do mesmo estúdio do {fav}…", "é da série…",
    "tem {tag1} e {tag2}, como {fav}", parado: "você tem {h} h e parou há {tempo}"), mais o aviso do
    Proton abaixo de ``cfg.proton_avisa_abaixo``. ``jogo``: o candidato na biblioteca (devs,
    franquias, horas); ``ultima_conquista``: nome da última conquista do parado, se houver."""
    raise NotImplementedError("IL6.4")


def quanto_falta(jogo: Jogo, duracao: Duracao | None) -> str:
    """Frase com o que falta pela duração do HLTB menos as horas jogadas (RL.20)."""
    raise NotImplementedError("IL6.4")


def cabe(
    jogos: Sequence[Jogo],
    status: Mapping[str, StatusJogo],
    duracoes: Mapping[str, Duracao],
    horas: float,
) -> list[Jogo]:
    """Jogos cujo restante (HLTB principal − jogadas) cabe em ``horas`` (RL.20)."""
    raise NotImplementedError("IL6.4")

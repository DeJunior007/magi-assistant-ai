"""Pontuação de favorito, ranking e parados (spec §17.7, RL.15, RL.16). Dono: IL6.4. Funções puras.

``status``: chave → :class:`StatusJogo` (o que está no ``game_status``); ``agora``: epoch.
Números na fala em PT-BR ("12,9", "16 h"): ver :func:`fmt_num`, :func:`fmt_horas`, :func:`fmt_tempo`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from magi.games.config import GamesConfig
from magi.games.tipos import Conta, Jogo, Parcela, StatusJogo

DIA = 86400.0
# status que, ditos por ele, tiram o jogo dos parados (RL.16)
_FORA_DOS_PARADOS = frozenset({"zerado", "nao_curti", "largado"})
_GOSTO_ROTULO = {
    2: "você disse que adora",
    1: "você disse que gosta",
    -1: "você disse que não curtiu muito",
    -2: "você disse que não curtiu",
}


# --- formatação PT-BR --------------------------------------------------------------------------


def fmt_num(v: float, casas: int = 1) -> str:
    """``12.94`` → ``"12,9"``; ``1.0`` → ``"1"``; ``-6`` → ``"-6"``."""
    s = f"{v:.{casas}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("-0", ""):
        s = "0"
    return s.replace(".", ",")


def fmt_horas(minutos: int | float | None) -> str:
    """Horas para a fala: ``"102 h"``, ``"3,5 h"``; ≥ 10 h sem casa decimal."""
    h = (minutos or 0) / 60
    return f"{round(h)} h" if h >= 10 else f"{fmt_num(h)} h"


def fmt_tempo(segundos: float) -> str:
    """Tempo decorrido em palavras: ``"hoje"``, ``"1 dia"``, ``"3 dias"``, ``"2 meses"``, ``"1 ano"``."""
    dias = int(max(segundos, 0) // DIA)
    if dias == 0:
        return "hoje"
    if dias < 60:
        return "1 dia" if dias == 1 else f"{dias} dias"
    if dias < 365:
        m = dias // 30
        return "1 mês" if m == 1 else f"{m} meses"
    a = dias // 365
    return "1 ano" if a == 1 else f"{a} anos"


def gosto_efetivo(status: StatusJogo | None) -> int:
    """``gosto`` falado (fonte ``fala``); ``nao_curti`` sem gosto conta −2; senão 0."""
    if status is None:
        return 0
    if status.gosto is not None and status.fonte == "fala":
        return max(-2, min(2, int(status.gosto)))
    if status.gosto is None and status.status == "nao_curti":
        return -2
    return 0


# --- pontuação ---------------------------------------------------------------------------------


def favorito(jogo: Jogo, status: StatusJogo | None, cfg: GamesConfig, agora: float) -> Conta:
    """``peso_horas·ln(1 + h)`` + recente + conquistas + gosto falado + favorito da Steam, cada
    termo ≠ 0 como :class:`Parcela` com rótulo em PT."""
    partes: list[Parcela] = []
    horas = (jogo.minutos or 0) / 60
    if horas > 0 and cfg.peso_horas:
        partes.append(Parcela(fmt_horas(jogo.minutos), cfg.peso_horas * math.log1p(horas)))
    if jogo.ultima_vez is not None and cfg.bonus_recente:
        desde = agora - jogo.ultima_vez
        if desde <= cfg.recente_dias * DIA:
            t = fmt_tempo(desde)
            partes.append(Parcela("jogou hoje" if t == "hoje" else f"jogou há {t}", cfg.bonus_recente))
    if jogo.conquistas is not None and cfg.peso_conquistas:
        feitas, total = jogo.conquistas
        if total > 0 and feitas > 0:
            frac = min(feitas / total, 1.0)
            partes.append(Parcela(f"{round(frac * 100)}% das conquistas", cfg.peso_conquistas * frac))
    g = gosto_efetivo(status)
    if g and cfg.peso_gosto:
        partes.append(Parcela(_GOSTO_ROTULO[g], cfg.peso_gosto * g))
    if jogo.favorito_steam and cfg.peso_favorito_steam:
        partes.append(Parcela("está nos Favoritos da Steam", cfg.peso_favorito_steam))
    return Conta(jogo.chave, sum(p.valor for p in partes), tuple(partes))


def _ordenar(itens: list[tuple[Jogo, Conta]]) -> list[tuple[Jogo, Conta]]:
    return sorted(itens, key=lambda jc: (-jc[1].total, jc[0].nome.casefold(), jc[0].chave))


def ranking_jogos(
    jogos: Sequence[Jogo], status: Mapping[str, StatusJogo], cfg: GamesConfig, agora: float
) -> list[tuple[Jogo, Conta]]:
    """Como :func:`ranking`, mas com o :class:`Jogo` de cada conta."""
    return _ordenar([(j, favorito(j, status.get(j.chave), cfg, agora)) for j in jogos if not j.oculto_steam])


def ranking(
    jogos: Sequence[Jogo], status: Mapping[str, StatusJogo], cfg: GamesConfig, agora: float
) -> list[Conta]:
    """Contas em ordem decrescente, sem os Ocultos."""
    return [c for _, c in ranking_jogos(jogos, status, cfg, agora)]


def e_parado(jogo: Jogo, status: StatusJogo | None, cfg: GamesConfig, agora: float) -> bool:
    """RL.16: ≥ ``parado_min_horas``, última vez há ≥ ``parado_dias``, fora dos Ocultos e sem
    ``zerado``/``nao_curti``/``largado`` dito por ele."""
    if jogo.oculto_steam or jogo.ultima_vez is None:
        return False
    if (jogo.minutos or 0) < cfg.parado_min_horas * 60:
        return False
    if agora - jogo.ultima_vez < cfg.parado_dias * DIA:
        return False
    return not (status is not None and status.fonte == "fala" and status.status in _FORA_DOS_PARADOS)


def parados(
    jogos: Sequence[Jogo], status: Mapping[str, StatusJogo], cfg: GamesConfig, agora: float
) -> list[tuple[Jogo, Conta]]:
    """Jogos parados (RL.16), ordenados pela pontuação."""
    return _ordenar([
        (j, favorito(j, status.get(j.chave), cfg, agora))
        for j in jogos
        if e_parado(j, status.get(j.chave), cfg, agora)
    ])


def explicar(conta: Conta) -> str:
    """"102 h (+4,6), jogou há 3 dias (+1), 64% das conquistas (+1,3), você disse que adora (+6): 12,9"."""
    if not conta.partes:
        return "nada conta ainda: 0"
    partes = ", ".join(
        f"{p.rotulo} ({'+' if p.valor >= 0 else ''}{fmt_num(p.valor)})" for p in conta.partes
    )
    return f"{partes}: {fmt_num(conta.total)}"

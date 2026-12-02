"""A vida da Condessa enquanto o Pedro joga (M1 do SDD ``specs/condessa-rotinas``): o catálogo das ações do
dia, o sorteio e a vigília da noite com jogo. Sem Qt; ``rng``, relógio e hora entram de fora.

Quem toca é o ``diretor``: aqui só saem **listas de passos**. Os tipos:

- ``("ir", ponto)``, ``("t", tag, loop de destino)`` e ``("ficar", faixa, extras[, "dia"])``: os de sempre
  (``Diretor._passo_rotina``);
- ``("bloco", marca)``: ela está num repouso. Se for para encerrar (cochilo, hora de dormir, o jogo fechou
  na vigília), o diretor pula direto para a ``marca``; senão, segue;
- ``("marca", nome)``: onde começa uma saída. Sozinha não faz nada.

**Ritmo** (R1, só no santuário): uma ação começa ``RITMO_S`` depois do começo da anterior, ou logo que a
anterior acabar, com um respiro (``RESPIRO_S``). **Reserva:** ``olhar`` e ``gesto`` (o virar da cabeça e os
gestos ociosos de sempre) só entram quando há menos de ``MIN_ACOES`` ações de verdade, para ela não repetir
o PC.

**Noite com jogo** (R3, "só acorda às vezes", Pedro 2026-12-02): ``Vigilia``."""

from __future__ import annotations

import random
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

RITMO_S = (60.0, 180.0)  # do começo de uma ação ao começo da outra
RESPIRO_S = (3.0, 8.0)  # no mínimo isto em casa entre duas ações
VOLTA_RITMO_S = (5.0, 15.0)  # de pé depois de acordar: a primeira ação
MIN_ACOES = 3  # menos ações de verdade que isto: a reserva entra no sorteio

VIGILIA_INTERVALO_S = (25 * 60.0, 45 * 60.0)  # dormindo com jogo aberto
VIGILIA_S = (4 * 60.0, 8 * 60.0)  # de acordar a adormecer
VIGILIA_RETORNO_S = 40.0  # o tempo reservado para parar a ação, andar até a fogueira e sentar
VIGILIA_FOLGA_S = 8.0  # (um cochilo em curso atrasa o adormecer isto)
VIGILIA_SOBRA_S = 45.0  # com menos que isto até a volta, nenhuma ação começa
VOLTA_ESPERA_S = (1.0, 3.0)  # parada em casa antes de voltar para a fogueira

C, D = "costas2:costas", "costas2:digitando"
S, DS, DD = "fogueira:sentada", "fogueira:dormindo-sentada", "fogueira:dormindo-deitada"
LOOPS_SONO = frozenset({"dormindo", DS, DD})


@dataclass(frozen=True)
class Contexto:
    """O que o sorteio e os passos precisam saber agora."""

    rng: random.Random
    pontos: Mapping[str, str]  # rotina → ponto
    casa: str
    disponiveis: frozenset = frozenset()  # o que as folhas permitem (``rotinas_disponiveis``)
    alcanca: frozenset = frozenset()
    dia: bool = True
    tarde: bool = False
    noite: bool = False
    gestos: tuple[str, ...] = ()


# ---------------------------------------------------------------- passos


def pc(c: Contexto) -> list:
    """A digitação de hoje, de costas no terminal (até as folhas ``pc*`` da onda 1)."""
    passos = [("ir", c.pontos["pc"]), ("bloco", "casa"), ("t", "costas2:virar-costas", C),
              ("ficar", (2.0, 5.0), [])]
    for _ in range(c.rng.randint(1, 3)):
        passos += [("bloco", "sair"), ("t", "costas2:comecar-digitar", D), ("ficar", (20.0, 60.0), []),
                   ("t", "costas2:parar-digitar", C), ("ficar", (3.0, 8.0), [])]
    return passos + [("marca", "sair"), ("t", "costas2:desvirar-costas", "idle"), ("marca", "casa"),
                     ("ir", c.casa)]


def parapeito(c: Contexto) -> list:
    return [("ir", c.pontos["parapeito"]), ("bloco", "casa"), ("t", "virar", "idle-virada"),
            ("t", "terreno:chegar", "terreno:parapeito"), ("ficar", (30.0, 90.0), []),
            ("t", "terreno:sair", "idle-virada"), ("ficar", (1.0, 3.0), []),
            ("t", "desvirar", "idle"), ("marca", "casa"), ("ir", c.casa)]


def _com_ida(c: Contexto, nome: str, passos: list) -> list:
    """Se a geometria manda a rotina ``nome`` a um ponto (no santuário, a pétala na varanda e o onigiri em
    casa): ir lá, ``passos`` e voltar para casa. Senão (o palco antigo), ``passos`` onde ela está."""
    ponto = c.pontos.get(nome)
    if ponto is None:
        return passos
    return [("ir", ponto), ("bloco", "casa"), *passos, ("marca", "casa"), ("ir", c.casa)]


def _de_lado(tag: str) -> list:
    return [("t", "virar", "idle-virada"), ("ficar", (1.0, 2.0), []), ("bloco", "desvira"),
            ("t", tag, "idle-virada"), ("ficar", (1.0, 3.0), []), ("marca", "desvira"),
            ("t", "desvirar", "idle")]


def petala(c: Contexto) -> list:
    return _com_ida(c, "petala", _de_lado("terreno:pegar-petala"))


def onigiri(c: Contexto) -> list:
    return _com_ida(c, "onigiri", _de_lado("comer:onigiri"))


def cha(c: Contexto) -> list:
    return [("ir", c.pontos["cha"]), ("bloco", "casa"), ("t", "virar", "idle-virada"),
            ("t", "fogueira:sentar", S), ("ficar", (5.0, 15.0), []), ("bloco", "levanta"),
            ("t", "comer:cha", S), ("ficar", (10.0, 30.0), []), ("marca", "levanta"),
            ("t", "fogueira:levantar", "idle-virada"), ("ficar", (1.0, 3.0), []),
            ("t", "desvirar", "idle"), ("marca", "casa"), ("ir", c.casa)]


def olhar(c: Contexto) -> list:
    """(reserva) Olha a cidade de casa, de lado, por um tempo."""
    return [("t", "virar", "idle-virada"), ("ficar", (8.0, 20.0), []), ("t", "desvirar", "idle")]


def gesto(c: Contexto) -> list:
    """(reserva) Um dos gestos ociosos de sempre."""
    return [("t", c.rng.choice(c.gestos), "idle")]


def noite(c: Contexto, resto: float | None = None, sentada: bool = False) -> list:
    """A noite na fogueira. ``resto``: a volta de uma vigília, com os segundos que ela ainda fica acordada
    junto do fogo (``None`` = a noite de sempre). ``sentada``: com jogo aberto ela não deita, porque é o
    acordar sentada que tem o espreguiçar."""
    rng = c.rng
    passos = [("ir", c.pontos["noite"]), ("t", "virar", "idle-virada"), ("t", "fogueira:sentar", S)]
    if resto is not None:
        espera = max(4.0, resto)
        passos += [("ficar", (espera, espera), [("fogueira:cochilar", (40.0, 80.0))])]
    else:
        passos += [("ficar", (40.0, 120.0), [("fogueira:cochilar", (20.0, 45.0))])]
        if "cha" in c.disponiveis and rng.random() < 0.35:
            passos += [("t", "comer:cha", S), ("ficar", (10.0, 30.0), [])]
        passos += [("ficar", (30.0, 90.0), [("fogueira:cochilar", (15.0, 35.0))])]
    if not sentada and rng.random() < 0.4:
        passos += [("t", "fogueira:deitar", DD),
                   ("ficar", None, [("fogueira:virar-dormindo", (120.0, 360.0))], "dia"),
                   ("t", "fogueira:erguer", S)]
    else:
        passos += [("t", "fogueira:adormecer-sentada", DS), ("ficar", None, [], "dia"),
                   ("t", "fogueira:acordar", S)]
    return passos + [("ficar", (4.0, 10.0), []), ("t", "fogueira:levantar", "idle-virada"),
                     ("ficar", (1.0, 3.0), []), ("t", "desvirar", "idle"), ("ir", c.casa)]


def cortar(passos: list, marca: str) -> list:
    """Os passos a partir da ``marca`` (o que falta para sair)."""
    for i, p in enumerate(passos):
        if p[0] == "marca" and p[1] == marca:
            return passos[i + 1:]
    return passos


# ---------------------------------------------------------------- catálogo e sorteio


def _sempre(c: Contexto) -> bool:
    return True


@dataclass(frozen=True)
class Acao:
    """``quando``: cabe agora? ``reserva``: só quando há poucas de verdade. ``folha``: o nome em
    ``rotinas_disponiveis`` (``""`` = a folha oficial basta)."""

    nome: str
    peso: int
    passos: Callable[[Contexto], list] = field(repr=False)
    quando: Callable[[Contexto], bool] = field(default=_sempre, repr=False)
    reserva: bool = False
    folha: str | None = None

    def cabe(self, c: Contexto) -> bool:
        folha = self.nome if self.folha is None else self.folha
        if folha and folha not in c.disponiveis or not self.quando(c):
            return False
        ponto = c.pontos.get(self.nome)
        return ponto is None or "andar" in c.disponiveis and ponto in c.alcanca


ACOES: tuple[Acao, ...] = (
    Acao("pc", 3, pc),
    Acao("parapeito", 2, parapeito),
    Acao("petala", 2, petala, lambda c: c.dia),
    Acao("onigiri", 1, onigiri, lambda c: not c.noite),
    Acao("cha", 2, cha, lambda c: c.tarde),
    Acao("olhar", 2, olhar, reserva=True, folha=""),
    Acao("gesto", 1, gesto, lambda c: bool(c.gestos), reserva=True, folha=""),
)
NOMES = frozenset(a.nome for a in ACOES)


def sortear(c: Contexto, ultima: str | None = None, acoes: tuple[Acao, ...] = ACOES,
            reserva: bool = True) -> Acao | None:
    """A próxima ação: nunca a ``ultima``, se houver outra. ``reserva=False``: só as de verdade (a primeira de
    uma vigília)."""
    ok = [a for a in acoes if not a.reserva and a.cabe(c)]
    if not ok or reserva and len(ok) < MIN_ACOES:
        ok += [a for a in acoes if a.reserva and a.cabe(c)]
    if len(ok) > 1:
        ok = [a for a in ok if a.nome != ultima]
    return c.rng.choices(ok, weights=[a.peso for a in ok])[0] if ok else None


# ---------------------------------------------------------------- a noite com jogo


class Vigilia:
    """Dormindo com um jogo aberto, ela acorda a cada 25–45 min por 4–8 min e faz uma ou duas ações.

    ``passo(agora, noite, jogo, dormindo)`` a cada tick do diretor (``noite`` = hora de dormir pelo relógio;
    ``dormindo`` = o loop dela é de sono); devolve ``"acorda"``, ``"volta"`` ou ``None``. O sono é contado do
    adormecer e recomeça se uma conversa a acorda ou se o jogo fecha. ``ativa`` vai do acordar ao adormecer;
    ``voltando``: as ações acabaram (ou o tempo, ou o jogo fechou) e ela vai para a fogueira, onde fica
    acordada o que faltar (``resto``)."""

    def __init__(self, rng: random.Random, intervalo: tuple[float, float] = VIGILIA_INTERVALO_S,
                 duracao: tuple[float, float] = VIGILIA_S) -> None:
        self.rng, self.intervalo, self.duracao = rng, intervalo, duracao
        self.ativa = self.voltando = False
        self.acoes = 0  # quantas ainda pode começar
        self.feitas = 0
        self._alvo = 0.0  # quando ela deve adormecer
        self._acabou = False
        self._prox: float | None = None

    def passo(self, agora: float, noite: bool, jogo: bool, dormindo: bool) -> str | None:
        if self.ativa:
            if not noite or self.voltando and dormindo:  # 6h: o dia começou com ela acordada; ou já dormiu
                self.ativa = self.voltando = False
                self._prox = None
                return None
            if not jogo:
                self._alvo = min(self._alvo, agora)
            if not self.voltando and (self._acabou or agora >= self._alvo - VIGILIA_RETORNO_S):
                self.voltando = True
                return "volta"
            return None
        if not (noite and jogo and dormindo):
            self._prox = None
        elif self._prox is None:
            self._prox = agora + self.rng.uniform(*self.intervalo)
        elif agora >= self._prox:
            self.ativa, self._acabou, self._prox = True, False, None
            self._alvo = agora + self.rng.uniform(self.duracao[0], self.duracao[1] - VIGILIA_FOLGA_S)
            self.acoes, self.feitas = self.rng.choice((1, 2, 2)), 0
            return "acorda"
        return None

    def pode(self, agora: float) -> bool:
        """Cabe começar mais uma ação nesta vigília?"""
        return (not self.voltando and self.acoes > 0
                and self._alvo - VIGILIA_RETORNO_S - agora >= VIGILIA_SOBRA_S)

    def comecou(self) -> None:
        self.acoes, self.feitas = self.acoes - 1, self.feitas + 1

    def acabou(self) -> None:
        """Uma ação acabou; a última manda para a fogueira."""
        self._acabou = self.acoes <= 0

    def resto(self, agora: float) -> float:
        """Quanto falta para adormecer."""
        return max(0.0, self._alvo - agora)


__all__ = ["ACOES", "Acao", "Contexto", "LOOPS_SONO", "NOMES", "RESPIRO_S", "RITMO_S", "VIGILIA_INTERVALO_S",
           "VIGILIA_S", "VOLTA_ESPERA_S", "VOLTA_RITMO_S", "Vigilia", "cortar", "sortear"]

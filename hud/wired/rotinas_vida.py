"""A vida da Condessa enquanto o Pedro joga (M1 do SDD ``specs/condessa-rotinas``): o catálogo das ações do
dia, o sorteio e a vigília da noite com jogo. Sem Qt; ``rng``, relógio e hora entram de fora.

Quem toca é o ``diretor``: aqui só saem **listas de passos**. Os tipos:

- ``("ir", ponto)``, ``("t", tag, loop de destino)`` e ``("ficar", faixa, extras[, "dia"])``: os de sempre
  (``Diretor._passo_rotina``);
- ``("bloco", marca)``: ela está num repouso. Se for para encerrar (cochilo, hora de dormir, o jogo fechou
  na vigília), o diretor pula direto para a ``marca``; senão, segue;
- ``("marca", nome)``: onde começa uma saída. Sozinha não faz nada;
- ``("licenca", ponto)`` (M4): pede aos pets que deixem o ``ponto`` livre e espera, no máximo
  ``condessa_pontos.Licenca.ESPERA_S``. ``com_licenca`` põe um antes de cada ``("ir", …)``;
- ``("assento", bool)`` (M4): o assento do PC surge (e ela espera ficar pronto; se não der, vai para a marca
  ``"some"``) ou some sozinho;
- ``("acao", nome)`` e ``("ate", s)`` (M4): uma ação dentro da visita ao PC começou; no repouso até ``s``
  segundos depois desse começo;
- ``("faz", fn, marca, espera)`` (T9a): chama ``fn(agora)``: ``True`` segue já (o passo seguinte sai no mesmo
  tick), ``None`` tenta de novo por até ``espera`` s, ``False`` (ou a espera vencida) pula para a ``marca``.

**Visita ao PC** (M4, ``visita``): com a folha ``pcsentada`` e um assento: chega ao ``teclado``, vira de
costas, a cadeira surge, senta, 2 a 4 ações sem repetir (a 1ª é ``teclar``), levanta, a cadeira some, volta.
Cada ação ocupa 60–180 s. Sem a folha ou sem assento, a digitação de sempre no ``terminal`` (R14).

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
ONIGIRI = "comer2:comer-onigiri"  # o onigiri novo: de frente, do idle ao idle
VIRAR_DORMINDO = "fogueira:virar-dormindo"
LOOPS_SONO = frozenset({"dormindo", DS, DD})

# a folha ``pcsentada`` (M4). O contrato dela: as tags ``entrar`` (idle → em-pe), ``em-pe`` (loop, costas),
# ``sentar`` (em-pe → sentada), ``sentada`` (loop, o repouso), ``levantar`` (sentada → em-pe), ``sair``
# (em-pe → idle) e as ações, que saem da ``sentada`` e voltam a ela. Sem uma ação a folha vale; sem
# as de ``PC_BASE``, não. O assento não vem no quadro; ``meta.magi.assento_dx``: do ponto ao centro do tampo,
# px do quadro.
TECLADO = "teclado"  # o ponto
#: o carinho na gata, no quarto padrão: o ponto e as tags (``carinho``)
NA_GATA = "carinho"
AGACHAR, CARINHO, ERGUER = "terreno:agachar-gata", "terreno:carinho", "terreno:erguer-gata"
PS = "pcsentada:"
EM_PE, SENTADA = PS + "em-pe", PS + "sentada"
PC_BASE = ("entrar", "em-pe", "sentar", "sentada", "levantar", "sair", "teclar")
PC_ACOES = ("teclar", "enter", "ler", "queixo", "cocar", "comemorar", "bufar", "espreguicar", "cafe")
LOOPS_PC = frozenset({EM_PE, SENTADA})
VISITA_S = (180.0, 360.0)  # (D5) de 3 a 6 min, com a chegada e a saída
ASSENTO_ESPERA_S = 8.0  # a cadeira não ficou pronta neste tempo: não senta
VISITA_FORA_S = 20.0  # a chegada e a saída, estimadas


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
    sentada: bool = False  # há folha ``pcsentada``, ponto ``teclado`` e assento
    humor: int | None = None  # termômetro 0..4
    #: (cenário inteiro, D5) a geometria é a de um tema: a ação que pede lugar e não tem ponto sai do sorteio
    tema: bool = False
    #: (netrunner) rotina → a pose do cenário para ela vale agora (``CondessaAtor.poses``); declarada e sem
    #: valer (sem a roupa do jogo), a rotina sai do sorteio: o lugar dela é da pose
    poses: Mapping[str, bool] = field(default_factory=dict)
    #: (T9a) os enfeites do gênero que ela pode usar agora (``enfeites_uso.Candidato``)
    enfeites: tuple = ()


# ---------------------------------------------------------------- passos


def com_licenca(passos: list) -> list:
    """Antes de cada ida, os pets dão licença no destino."""
    return [q for p in passos for q in ((("licenca", p[1]), p) if p[0] == "ir" else (p,))]


def _teclar(c: Contexto, s: float) -> list:
    """Grupos de rajadas, com pausas olhando a tela e, às vezes, o Enter no fim."""
    out = []
    for _ in range(max(1, round(s / 45))):
        for _ in range(c.rng.randint(2, 5)):
            out += [("t", PS + "teclar", SENTADA), ("ficar", (1.0, 4.0), [])]
        if PS + "enter" in c.disponiveis and c.rng.random() < 0.7:
            out += [("t", PS + "enter", SENTADA)]
        out += [("ficar", (4.0, 12.0), [])]
    return out


def _vezes(c: Contexto, tags: tuple[str, ...], n: int, pausa: tuple[float, float]) -> list:
    tags = tuple(PS + t for t in tags if PS + t in c.disponiveis)
    return [p for i in range(n) for p in (("t", tags[i % len(tags)], SENTADA), ("ficar", pausa, []))]


#: ação da visita → (tags de que precisa: uma basta, peso pelo humor, pode ser longa, passos)
NO_PC: dict[str, tuple] = {
    "ler": (("ler",), lambda h: 3, True, lambda c, s: _vezes(c, ("ler",), max(2, round(s / 15)), (3.0, 9.0))),
    "pensar": (("queixo", "cocar"), lambda h: 3, False,
               lambda c, s: _vezes(c, ("queixo", "cocar"), c.rng.randint(2, 3), (3.0, 10.0))),
    "comemorar": (("comemorar",), lambda h: (0, 1, 2, 3, 4)[h], False,
                  lambda c, s: _vezes(c, ("comemorar",), c.rng.randint(1, 2), (2.0, 5.0))),
    "bufar": (("bufar",), lambda h: (4, 3, 2, 1, 0)[h], False,
              lambda c, s: _vezes(c, ("bufar",), c.rng.randint(1, 2), (4.0, 9.0))),
    "espreguicar": (("espreguicar",), lambda h: 2, False,
                    lambda c, s: _vezes(c, ("espreguicar",), 1, (2.0, 5.0))),
    "cafe": (("cafe",), lambda h: 2, True,
             lambda c, s: _vezes(c, ("cafe",), max(2, round(s / 30)), (8.0, 18.0))),
}


def acoes_da_visita(c: Contexto) -> list[tuple[str, float]]:
    """(ação, quanto ela ocupa em s): 2 a 4 sem repetir, a 1ª ``teclar``; o humor pesa (D7)."""
    rng, humor = c.rng, 2 if c.humor is None else c.humor
    pesos = {n: peso(humor) for n, (tags, peso, _, _) in NO_PC.items()
             if peso(humor) and any(PS + t in c.disponiveis for t in tags)}
    n = rng.randint(2, 4)
    nomes = ["teclar"]
    while len(nomes) < n and pesos:
        nomes.append(rng.choices(list(pesos), weights=list(pesos.values()))[0])
        del pesos[nomes[-1]]
    dur = dict.fromkeys(nomes, RITMO_S[0])
    sobra = max(0.0, rng.uniform(*VISITA_S) - VISITA_FORA_S - sum(dur.values()))
    longas = [x for x in nomes if x == "teclar" or NO_PC[x][2]]
    for i, x in enumerate(longas):  # o resto do tempo vai para as que aguentam ser longas
        mais = min(RITMO_S[1] - RITMO_S[0], sobra / (len(longas) - i))
        dur[x] += mais
        sobra -= mais
    return list(dur.items())


def visita(c: Contexto) -> list:
    """A visita ao PC, sentada."""
    passos = [("ir", TECLADO), ("bloco", "casa"), ("t", PS + "entrar", EM_PE), ("assento", True),
              ("bloco", "some"), ("t", PS + "sentar", SENTADA), ("ficar", (1.0, 2.0), [])]
    for nome, s in acoes_da_visita(c):
        passos.append(("acao", nome))
        for p in _teclar(c, s) if nome == "teclar" else NO_PC[nome][3](c, s):
            passos += [("bloco", "levanta"), p] if p[0] == "t" else [p]
        passos += [("ate", s)]
    return passos + [("marca", "levanta"), ("t", PS + "levantar", EM_PE), ("marca", "some"),
                     ("assento", False), ("ficar", (1.8, 2.4), []), ("t", PS + "sair", "idle"),
                     ("marca", "casa"), ("ir", c.casa)]


def pc(c: Contexto) -> list:
    """No cenário com a pose do PC (o netrunner em Night City), a pose; sentada no quiosque (``visita``); ou,
    sem a folha ou o assento, a digitação de costas no terminal."""
    if c.poses.get("pc"):
        return [("ir", c.pontos["pc"]), ("bloco", "casa"), ("pose", "pc"), ("marca", "casa"), ("ir", c.casa)]
    if c.sentada:
        return visita(c)
    passos = [("ir", c.pontos["pc"]), ("bloco", "casa"), ("t", "costas2:virar-costas", C),
              ("ficar", (2.0, 5.0), [])]
    for _ in range(c.rng.randint(1, 3)):
        passos += [("bloco", "sair"), ("t", "costas2:comecar-digitar", D), ("ficar", (20.0, 60.0), []),
                   ("t", "costas2:parar-digitar", C), ("ficar", (3.0, 8.0), [])]
    return passos + [("marca", "sair"), ("t", "costas2:desvirar-costas", "idle"), ("marca", "casa"),
                     ("ir", c.casa)]


def parapeito(c: Contexto) -> list:
    """No quarto padrão, o carinho na gata; debruçada de lado, no parapeito dos outros. A gata vem com a
    licença (``condessa_pontos.Gata``): sem ela a ação cai fora antes de sair de casa."""
    if c.pontos["parapeito"] == NA_GATA:
        if c.poses.get("parapeito") is False:   # pedida pelo nome, sem gata: ela só olha a cidade
            return olhar(c)
        return [("ir", NA_GATA), ("bloco", "casa"), ("t", "virar", "idle-virada"),
                ("ficar", (0.8, 1.6), []), ("bloco", "desvira"), ("t", AGACHAR, CARINHO),
                ("ficar", (14.0, 32.0), []), ("t", ERGUER, "idle-virada"), ("ficar", (1.0, 2.5), []),
                ("marca", "desvira"), ("t", "desvirar", "idle"), ("marca", "casa"), ("ir", c.casa)]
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
    if ONIGIRI in c.disponiveis:
        return _com_ida(c, "onigiri", [("t", ONIGIRI, "idle"), ("ficar", (1.0, 3.0), [])])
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


def enfeite(c: Contexto) -> list:
    """(T9a) Ela vai até um dos enfeites do jogo aberto e mexe nele (``enfeites_uso``)."""
    return c.rng.choice(c.enfeites).passos(c) if c.enfeites else []


def noite(c: Contexto, resto: float | None = None, sentada: bool = False) -> list:
    """A noite na fogueira. ``resto``: a volta de uma vigília, com os segundos que ela ainda fica acordada
    junto do fogo (``None`` = a noite de sempre). ``sentada``: com jogo aberto ela não deita, porque é o
    acordar sentada que tem o espreguiçar."""
    rng = c.rng
    # (D5) sem ponto da noite no cenário: dorme sentada na casa (dormir nunca sai do sorteio)
    passos = [("ir", c.pontos.get("noite", c.casa)), ("t", "virar", "idle-virada"),
              ("t", "fogueira:sentar", S)]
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


def ja_dormindo(passos: list) -> tuple[str, list]:
    """(o loop de sono, os passos dali em diante) de uma ``noite``: ela já dormia."""
    i = next(i for i, p in enumerate(passos) if p[0] == "ficar" and p[-1] == "dia")
    return passos[i - 1][2], passos[i:]


def despertar(pose: str, bocejo: bool) -> list:
    """Acorda da ``pose`` de sono, boceja (de pé, que é como a folha tem) e volta a dormir na mesma pose."""
    boceja = [("t", "expr2:bocejo", "idle")] if bocejo else []
    if pose == "dormindo":
        return [("t", "acordar", "idle"), *boceja, ("t", "adormecer", "dormindo")]
    acorda, dorme = (("fogueira:erguer", "fogueira:deitar") if pose == DD
                     else ("fogueira:acordar", "fogueira:adormecer-sentada"))
    if boceja:
        boceja = [("t", "fogueira:levantar", "idle-virada"), ("t", "desvirar", "idle"), *boceja,
                  ("t", "virar", "idle-virada"), ("t", "fogueira:sentar", S)]
    return [("t", acorda, S), *boceja, ("t", dorme, pose)]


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
    ``rotinas_disponiveis`` (``""`` = a folha oficial basta). ``lugar``: a ação pede um lugar (o chá na
    fogueira, a pétala na varanda); num tema sem o ponto dela, sai do sorteio (D5)."""

    nome: str
    peso: int
    passos: Callable[[Contexto], list] = field(repr=False)
    quando: Callable[[Contexto], bool] = field(default=_sempre, repr=False)
    reserva: bool = False
    folha: str | None = None
    lugar: bool = True

    def cabe(self, c: Contexto) -> bool:
        folha = self.nome if self.folha is None else self.folha
        if folha and folha not in c.disponiveis or not self.quando(c) or c.poses.get(self.nome) is False:
            return False
        ponto = c.pontos.get(self.nome)
        if ponto is None:   # no palco antigo, onde ela está; num tema, sem lugar não cabe (D5)
            return not (c.tema and self.lugar)
        return "andar" in c.disponiveis and ponto in c.alcanca


ACOES: tuple[Acao, ...] = (
    Acao("pc", 3, pc),
    Acao("parapeito", 2, parapeito,
         lambda c: c.pontos.get("parapeito") != NA_GATA or "carinho" in c.disponiveis),
    Acao("petala", 2, petala, lambda c: c.dia),
    Acao("onigiri", 1, onigiri, lambda c: not c.noite),
    Acao("cha", 2, cha, lambda c: c.tarde),
    Acao("enfeite", 3, enfeite, lambda c: bool(c.enfeites), folha="", lugar=False),
    Acao("olhar", 2, olhar, reserva=True, folha="", lugar=False),
    Acao("gesto", 1, gesto, lambda c: bool(c.gestos), reserva=True, folha="", lugar=False),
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


__all__ = ["ACOES", "Acao", "Contexto", "EM_PE", "LOOPS_PC", "LOOPS_SONO",
           "PC_ACOES", "PC_BASE", "PS", "SENTADA", "NOMES", "RESPIRO_S", "RITMO_S", "VIGILIA_INTERVALO_S",
           "VIGILIA_S", "VOLTA_ESPERA_S", "VOLTA_RITMO_S", "Vigilia", "com_licenca",
           "cortar", "sortear", "visita"]

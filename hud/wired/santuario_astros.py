"""O sol e a lua do santuário andando pela hora, e a sombra que eles fazem (SDD ``specs/santuario-luz``,
"sol e lua", T1). Sem Qt.

- ``em(now, opcoes, arco=...)`` → ``Astros``: onde está cada um (px do recorte da luz, y para baixo), quanto
  aparece, a fase da lua e a direção da luz de fora para as sombras.
- **Arco** (``Opcoes.arco``): ``"janela"`` (o aprovado) nasce atrás dos prédios da abertura de baixo, passa
  por trás da varanda e sobe até o alto da abertura de cima; ``"alto"`` é mais aberto (perto do meio-dia o
  sol sai por cima do quadro e só a luz fica); ``"luz"``: nenhum disco, só a luz e as sombras andam. Num
  cenário inteiro o arco sai dos vãos do próprio tema (``arco_dos_vaos``), com as mesmas folgas do quarto.
- **Grade**: o sol e a lua andam de ``GRADE`` em ``GRADE`` px (a grade da arte); a sombra segue o ponto da
  grade, então nada muda entre um degrau e outro (os passes parados só são refeitos no degrau).
- **Lua** (``Opcoes.lua``): ``"noite"`` (o aprovado) cruza toda noite (das 18h45 às 5h45) com a fase do dia;
  ``"real"`` nasce e se põe na hora da fase. A fase é a do ``vivo_tecnica.fase_lua`` (sem rede), uma por dia:
  ela vira à meia-noite (quem anima a virada é o ``Deslize``).
- **Hemisfério**: o lado aceso do crescente. Vem da latitude do ``[hud] clima`` (``hemisferio``), que só é
  lida; sem ela, o sul.
- ``Deslize``: o que a tela mostra anda até o ``Astros`` novo sem salto (um degrau em ``DEGRAU_S``; depois
  de horas parado, ou na virada da fase, ``SALTO_S``), e a primeira lua cheia do mês ganha um brilho curto
  em degraus quando aparece inteira.
- **Sombra**: o sol atrás do quarto, de um lado ao outro (``AZ_MAX``) e com a altura do arco. A sombra cai
  para a frente e para o lado oposto: ``inclina`` (px de lado por px de piso para a frente) e ``achata``
  (px de altura do objeto por px de piso). Sol baixo: sombra comprida e deitada de lado; meio-dia: curta.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields, replace
from datetime import date, datetime

import numpy as np

from . import vivo_tecnica as vt

#: o raio do disco: o sol desenhado pelo shader e a lua da arte (1:1)
RAIO_SOL, RAIO_LUA = 40.0, 113.0
GRADE = 5  # px: a grade da arte


@dataclass(frozen=True)
class Arco:
    """O caminho dos dois, em px do recorte: x do nascer e do pôr, y do horizonte e do alto de cada um."""

    x0: float
    x1: float
    horizonte: float
    alto_sol: float
    alto_lua: float


ARCOS = {
    "janela": Arco(230.0, 1180.0, 650.0, 105.0, 150.0),
    "alto": Arco(120.0, 1300.0, 650.0, -300.0, -260.0),
    "luz": Arco(120.0, 1300.0, 650.0, -300.0, -260.0),
}
#: as folgas do arco "janela" contra os vãos do quarto (``arco_dos_vaos``): a fração da largura dos vãos de
#: cada lado, e px do alto do vão até o alto de cada um e da borda de baixo do vão mais baixo ao horizonte
FOLGA_X, FOLGA_SOL, FOLGA_LUA, FOLGA_HORIZONTE = 0.03, 80.0, 125.0, 115.0
VAO_LINHA = 0.25  # uma linha é do vão quando ao menos isto dela é céu
SOL_NASCE, SOL_POE = 5.75, 18.75  # horas: batem com o ``santuario_luz`` (tarde às 5h, noite às 19h15)
LUA_NOITE = (SOL_POE, SOL_NASCE)
TRANSITO_H = 24.0 / (1.0 - 1.0 / 29.530589)  # a lua passa no alto ~50 min mais tarde por dia
MEIA_VOLTA_H = 6.2  # do nascer ao alto da lua
AZ_MAX = math.radians(72.0)  # o sol no nascer: atrás e à esquerda; no pôr, atrás e à direita
ALT_MIN, ALT_MAX = math.radians(4.0), math.radians(74.0)
PISO = 0.30  # o encurtamento do piso: 1 px para a frente na tela são ~3 px de chão de verdade
INCLINA_MAX, ACHATA_MAX = 6.0, 14.0
PENUMBRA = {"suave": 1.0, "dura": 0.25}
CHUVAS = ("intensidade", "apaga", "igual")


@dataclass(frozen=True)
class Opcoes:
    arco: str = "janela"
    lua: str = "noite"
    hemisferio: str = "sul"
    sombra_ela: bool = True
    penumbra: float = PENUMBRA["suave"]  # 1 = suave (a penumbra cresce com a distância); 0,25 = dura
    chuva: str = "intensidade"  # "intensidade", "apaga" ou "igual"


@dataclass(frozen=True)
class Astros:
    sol: tuple[float, float] = (786.0, 67.0)
    sol_k: float = 0.0  # 0 a 1: quanto do disco aparece (some no horizonte)
    lua: tuple[float, float] = (815.0, 73.0)
    lua_k: float = 0.0
    fase: float = 0.5  # 0 nova, 0,5 cheia
    acesa: float = 1.0  # fração do disco iluminada
    hemi: float = -1.0  # -1: o lado aceso do crescente à esquerda (sul)
    luz: tuple[float, float] = (815.0, 73.0)  # quem manda na luz de fora (raios, contorno, sombra)
    luz_k: float = 0.0  # 0 a 1: força da sombra da luz de fora (o sol 1, a lua cheia ~0,45)
    inclina: float = 0.0
    achata: float = 4.6
    desenha: bool = True
    brilho: float = 0.0  # o brilho curto da primeira lua cheia do mês (``Deslize``)


def hemisferio(lat: float | None) -> str:
    """O hemisfério pela latitude (só o sinal dela importa); sem latitude, o sul."""
    return "norte" if lat is not None and lat > 0 else "sul"


def arco_dos_vaos(ar: np.ndarray, base: Arco = ARCOS["janela"]) -> Arco:
    """O arco ``base`` levado aos vãos de um cenário: ``ar`` (h × w, px do recorte) é True onde o céu aparece.
    Os x seguem a largura dos vãos, o alto segue a primeira linha de céu e o horizonte, a borda de baixo do
    vão mais baixo, com as folgas do quarto. Sem vão, fica o ``base``."""
    linhas = np.nonzero(ar.mean(1) >= VAO_LINHA)[0]
    if len(linhas) < 2:
        return base
    colunas = np.nonzero(ar[linhas].mean(0) >= 0.2)[0]
    if len(colunas) < 2:
        return base
    xa, xb = float(colunas[0]), float(colunas[-1])
    folga = (xb - xa) * FOLGA_X
    topo, fim = float(linhas[0]), float(linhas[-1])
    return Arco(
        _grade(xa + folga),
        _grade(xb - folga),
        _grade(fim - FOLGA_HORIZONTE),
        _grade(topo + FOLGA_SOL),
        _grade(topo + FOLGA_LUA),
    )


def _grade(v: float) -> float:
    return float(round(v / GRADE) * GRADE)


def _horas(now: datetime) -> float:
    return now.hour + now.minute / 60 + now.second / 3600


def posicao(u: float, arco: Arco, alto_y: float) -> tuple[float, float]:
    """O ponto ``u`` (0 nascer, 1 pôr) do arco, na grade."""
    x = arco.x0 + (arco.x1 - arco.x0) * u
    return (_grade(x), _grade(arco.horizonte - (arco.horizonte - alto_y) * math.sin(math.pi * u)))


def na_grade(u: float, arco: Arco) -> float:
    """O ``u`` do ponto da grade em que o astro está: a sombra só muda quando ele dá um degrau."""
    if arco.x1 == arco.x0:
        return u
    return min(1.0, max(0.0, (_grade(arco.x0 + (arco.x1 - arco.x0) * u) - arco.x0) / (arco.x1 - arco.x0)))


def sombra(u: float) -> tuple[float, float]:
    """(``inclina``, ``achata``) com o astro em ``u`` do arco (0 nascer, 1 pôr)."""
    az = (u - 0.5) * 2 * AZ_MAX
    alt = ALT_MIN + (ALT_MAX - ALT_MIN) * math.sin(math.pi * min(1.0, max(0.0, u)))
    comp = 1 / math.tan(alt)  # comprimento da sombra por altura, no chão de verdade
    frente = max(0.07, PISO * math.cos(az) * comp)
    lado = -math.sin(az) * comp
    return (max(-INCLINA_MAX, min(INCLINA_MAX, lado / frente)), min(ACHATA_MAX, 1 / frente))


def _sobe(v: float, ate: float) -> float:
    t = min(1.0, max(0.0, v / ate))
    return t * t * (3 - 2 * t)


def janela_lua(now: datetime, modo: str) -> tuple[float, float]:
    """(nascer, pôr) da lua em horas."""
    if modo == "noite":
        return LUA_NOITE
    transito = (12.0 + vt.fase_lua(now) * TRANSITO_H) % 24
    return ((transito - MEIA_VOLTA_H) % 24, (transito + MEIA_VOLTA_H) % 24)


def fase_do_dia(now: datetime) -> float:
    """A fase da lua do dia (a do meio-dia): vira uma vez, à meia-noite."""
    return vt.fase_lua(date(now.year, now.month, now.day))


PADRAO = Opcoes()


def em(now: datetime, op: Opcoes = PADRAO, fase: float | None = None, arco: Arco | None = None) -> Astros:
    h = _horas(now)
    arco = arco or ARCOS[op.arco]
    a_sol = vt.arco(h, SOL_NASCE, SOL_POE)
    a_lua = vt.arco(h, *janela_lua(now, op.lua))
    f = fase_do_dia(now) if fase is None else fase
    acesa = vt.fracao_iluminada(f)
    sol = posicao(a_sol[0], arco, arco.alto_sol) if a_sol else (0.0, 2000.0)
    lua = posicao(a_lua[0], arco, arco.alto_lua) if a_lua else (0.0, 2000.0)
    sol_k = _sobe(a_sol[1], 0.10) if a_sol else 0.0
    lua_k = _sobe(a_lua[1], 0.10) if a_lua else 0.0
    if a_sol and a_sol[1] > 0.02:
        luz, luz_k, u = sol, _sobe(a_sol[1], 0.18), na_grade(a_sol[0], arco)
    elif a_lua:
        luz, luz_k, u = lua, 0.45 * acesa * _sobe(a_lua[1], 0.18), na_grade(a_lua[0], arco)
    else:
        luz, luz_k, u = (815.0, -400.0), 0.0, 0.5
    inclina, achata = sombra(u)
    return Astros(
        sol=sol,
        sol_k=round(sol_k, 2),
        lua=lua,
        lua_k=round(lua_k, 2),
        fase=round(f, 4),
        acesa=round(acesa, 4),
        hemi=-1.0 if op.hemisferio == "sul" else 1.0,
        luz=luz,
        luz_k=round(luz_k, 2),
        inclina=round(inclina, 2),
        achata=round(achata, 2),
        desenha=op.arco != "luz",
    )


# ---------------------------------------------------------------- a animação (T5)

DEGRAU_S = 1.0  # um degrau de grade (ou a força que sobe e desce) anda nisto
SALTO_S = 2.0  # o HUD acordou depois de muito tempo, ou a fase virou: desliza nisto
SALTO_PX = 3 * GRADE  # mais longe que isto é um salto
BRILHO_S = 1.2  # o brilho da lua cheia
BRILHO_DEGRAUS = 4
CHEIA = 0.97  # a lua conta como cheia com esta fração acesa


def _entre(a: Astros, b: Astros, t: float) -> Astros:
    """O meio do caminho, com os pontos em px inteiros (o disco nunca fica entre dois px)."""
    out = {}
    for f in fields(Astros):
        va, vb = getattr(a, f.name), getattr(b, f.name)
        if isinstance(va, tuple):
            out[f.name] = tuple(float(round(x + (y - x) * t)) for x, y in zip(va, vb, strict=True))
        elif isinstance(va, bool) or f.name in ("hemi",):
            out[f.name] = vb
        else:
            out[f.name] = round(va + (vb - va) * t, 4)
    return Astros(**out)


class Deslize:
    """O que a tela mostra: anda do que está nela até o ``Astros`` de agora sem salto. O primeiro entra pronto
    (a entrada da luz já é animada por quem chama)."""

    def __init__(self) -> None:
        self._de: Astros | None = None
        self._para: Astros | None = None
        self._t0 = 0.0
        self._dur = DEGRAU_S
        self._cheia: tuple[int, int] | None = None  # (ano, mês) do último brilho
        self._brilho_t0: float | None = None

    def agora(self, alvo: Astros, mono: float, hoje: date | None = None) -> Astros:
        if self._para is None:
            self._de = self._para = alvo
            self._t0 = mono
        elif alvo != self._para:
            atual = self._mostra(mono)
            salto = max(
                abs(atual.sol[0] - alvo.sol[0]) * (alvo.sol_k > 0),
                abs(atual.lua[0] - alvo.lua[0]) * (alvo.lua_k > 0),
                abs(atual.luz[0] - alvo.luz[0]),
            ) > SALTO_PX or abs(atual.fase - alvo.fase) > 0.01
            # o astro que nasce de novo (estava escondido) entra já no lugar dele: não cruza o céu
            if atual.sol_k <= 0 and alvo.sol_k > 0:
                atual = replace(atual, sol=alvo.sol)
            if atual.lua_k <= 0 and alvo.lua_k > 0:
                atual = replace(atual, lua=alvo.lua)
            self._de, self._para, self._t0 = atual, alvo, mono
            self._dur = SALTO_S if salto else DEGRAU_S
        out = self._mostra(mono)
        return replace(out, brilho=self._brilho(out, mono, hoje))

    @property
    def andando(self) -> bool:
        return self._para is not None and self._de != self._para

    def _mostra(self, mono: float) -> Astros:
        t = min(1.0, max(0.0, (mono - self._t0) / self._dur))
        if t >= 1:
            self._de = self._para
            return self._para
        return _entre(self._de, self._para, t * t * (3 - 2 * t))

    def _brilho(self, a: Astros, mono: float, hoje: date | None) -> float:
        """A primeira lua cheia do mês, quando ela aparece inteira: sobe e desce em ``BRILHO_DEGRAUS``."""
        if hoje is not None and a.lua_k >= 1 and a.acesa >= CHEIA and self._cheia != (hoje.year, hoje.month):
            self._cheia, self._brilho_t0 = (hoje.year, hoje.month), mono
        if self._brilho_t0 is None:
            return 0.0
        t = (mono - self._brilho_t0) / BRILHO_S
        if t >= 1:
            self._brilho_t0 = None
            return 0.0
        return math.floor(math.sin(math.pi * max(0.0, t)) * BRILHO_DEGRAUS + 0.5) / BRILHO_DEGRAUS

    @property
    def brilhando(self) -> bool:
        return self._brilho_t0 is not None

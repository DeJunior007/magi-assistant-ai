"""As receitas de luz por hora do santuário na GPU e a mistura entre elas (SDD ``specs/santuario-luz``,
T3). Sem Qt.

- ``RECEITAS``: ``dia``, ``tarde``, ``noite`` e ``chuva_noite``, as quatro aprovadas pelo Pedro em
  2026-12-03 (a ``noite`` é a variante com mais contraste, prévia 11; a ``chuva_noite`` agora entra
  misturada com ela, ``NOITE_K``), mais ``chuva_dia`` e ``chuva_tarde``. ``amb`` 1 = a arte de hoje;
  ``deslav``: quanto da luz pintada sai antes; ``teto``: a partir de que brilho a lua e o sol somem
  atrás das nuvens.
- ``alvo(hora)``: os pesos e as lanternas da ``santuario_luz.Hora`` (quem manda na hora continua
  sendo o ``hora_em``).
- ``misturar(alvo, tempo)``: a receita pronta, com a chuva da hora e todo número misturado. Nada é
  trocado de uma vez.
- ``Transicao``: anda do que está na tela até o alvo em ``TRANSICAO_S`` (o degrau de minutos e o
  salto de hora).

Provisório (perguntas ainda abertas em DECISOES.md): **S4**, o céu de dia e de tarde é o de hoje
recolorido pelo shader (``ceu="noite"`` deixa a receita da noite o dia todo, até a arte nova);
**S5**, quem decide o quanto chove é o ``santuario_clima``; aqui a ``RampaChuva`` anima e o ``Clarao`` faz
a trovoada.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import NamedTuple

TRANSICAO_S = 2.0
CEUS = ("shader", "noite")  # S4
NOMES = ("dia", "tarde", "noite")  # a ordem de ``santuario_luz.CEUS``
NIVEL_CHEIO = 5  # o nível da madrugada já é a lanterna acesa inteira: a imagem aprovada é uma noite só
N_LANTERNAS = 6
#: segundos para ir de 0 a 1 e de 1 a 0, na ordem do ``Tempo``: céu, gotas, piso, escuro, raio
RITMO_S = ((40.0, 40.0), (30.0, 25.0), (30.0, 90.0), (40.0, 40.0), (10.0, 6.0))
MACIO_S = 2.5
PESO_RAIO = 0.2  # a trovoada pesa mais no céu que a mesma chuva sem ela
Receita = dict[str, float | tuple[float, ...]]

_SOL = dict(raio_sol=40.0, sol_k=1.0, sol_em=(786.0, 67.0))
_LUA = dict(raio_sol=40.0, sol_k=0.0, sol_em=(815.0, 73.0))  # o centro da lua da arte, px do recorte

#: ``amb``, ``ela``, ``piso``: a luz do quarto no cenário, nela e no piso; ``sol``, ``lamp``, ``ncor``: as
#: cores da luz de
#: fora, das lanternas e da névoa; ``forca``: das lanternas; ``min_ela``: o piso de luz dela (nunca some no
#: escuro)
RECEITAS: dict[str, Receita] = {
    "dia": dict(
        teto=1.0,
        mistura=1.0,
        topo=(0.30, 0.55, 0.90),
        horizonte=(0.80, 0.90, 0.96),
        predio=(0.47, 0.60, 0.76),
        disco=(1.0, 0.99, 0.93),
        janela=(0.80, 0.92, 1.0),
        amb=(1.32, 1.72, 1.12),
        ela=(1.06, 1.06, 1.0),
        piso=(1.30, 1.50, 1.05),
        sol=(1.0, 0.94, 0.76),
        lamp=(1.0, 0.66, 0.36),
        forca=0.0,
        deslav=0.62,
        nevoa=0.16,
        ncor=(0.80, 0.88, 0.96),
        raios=0.30,
        frestas=0.62,
        contorno=0.50,
        tom=(1.02, 1.0, 0.97),
        brilho=0.55,
        limiar=0.95,
        min_ela=1.0,
        vidro=0.86,
        poeira=0.35,
        ceu_k=1.0,
        **_SOL,
    ),
    "tarde": dict(
        teto=1.0,
        mistura=1.0,
        topo=(0.36, 0.28, 0.58),
        horizonte=(1.0, 0.62, 0.42),
        predio=(0.46, 0.28, 0.46),
        disco=(1.0, 0.86, 0.58),
        janela=(1.0, 0.82, 0.48),
        amb=(1.12, 0.96, 0.78),
        ela=(1.04, 0.90, 0.80),
        piso=(1.12, 0.98, 0.76),
        sol=(1.0, 0.56, 0.30),
        lamp=(1.0, 0.60, 0.28),
        forca=0.50,
        deslav=0.35,
        nevoa=0.26,
        ncor=(0.96, 0.58, 0.46),
        raios=0.62,
        frestas=0.80,
        contorno=0.95,
        tom=(1.04, 0.99, 0.94),
        brilho=0.75,
        limiar=0.80,
        min_ela=0.95,
        vidro=1.0,
        poeira=0.9,
        ceu_k=1.0,
        **_SOL,
    ),
    "noite": dict(
        teto=1.0,
        mistura=0.0,
        topo=(0.12, 0.10, 0.30),  # só contam no meio da mistura com a tarde: a noite é a arte
        horizonte=(0.40, 0.33, 0.66),
        predio=(0.16, 0.13, 0.34),
        disco=(0.92, 0.86, 0.96),
        janela=(0.80, 0.50, 0.80),
        amb=(0.36, 0.36, 0.60),
        ela=(0.74, 0.74, 0.90),
        piso=(0.98, 0.90, 0.86),
        sol=(0.56, 0.60, 1.0),
        lamp=(1.0, 0.62, 0.26),
        forca=2.1,
        deslav=0.0,
        nevoa=0.18,
        ncor=(0.38, 0.33, 0.70),
        raios=0.62,
        frestas=0.34,
        contorno=1.0,
        tom=(1.0, 0.99, 1.03),
        brilho=1.0,
        limiar=0.78,
        min_ela=0.88,
        vidro=1.08,
        poeira=0.8,
        ceu_k=0.70,
        **_LUA,
    ),
    # a chuva de cada hora (o Pedro em 2026-12-03: conforme a intensidade e o horário). O quanto cai e o piso
    # molhado vêm do ``Tempo``; a de noite é a aprovada na S3
    "chuva_dia": dict(
        teto=0.62,
        mistura=1.0,
        topo=(0.50, 0.55, 0.66),
        horizonte=(0.71, 0.74, 0.84),
        predio=(0.46, 0.50, 0.61),
        disco=(0.70, 0.74, 0.79),
        janela=(0.96, 0.84, 0.64),
        amb=(1.08, 1.42, 1.04),
        ela=(0.96, 0.98, 1.0),
        piso=(1.04, 1.26, 1.04),
        sol=(0.62, 0.68, 0.76),
        lamp=(1.0, 0.66, 0.36),
        forca=0.30,
        deslav=0.62,
        nevoa=0.30,
        ncor=(0.68, 0.71, 0.82),
        raios=0.0,
        frestas=0.0,
        contorno=0.25,
        tom=(0.99, 0.99, 1.03),
        brilho=0.55,
        limiar=0.95,
        min_ela=0.95,
        vidro=0.94,
        poeira=0.0,
        ceu_k=1.0,
        **_SOL,
    ),
    "chuva_tarde": dict(
        teto=0.42,
        mistura=1.0,
        topo=(0.34, 0.32, 0.46),
        horizonte=(0.68, 0.52, 0.52),
        predio=(0.36, 0.30, 0.42),
        disco=(0.58, 0.48, 0.54),
        janela=(1.0, 0.78, 0.50),
        amb=(0.92, 0.94, 0.84),
        ela=(0.92, 0.86, 0.86),
        piso=(0.98, 0.96, 0.84),
        sol=(0.58, 0.44, 0.46),
        lamp=(1.0, 0.62, 0.30),
        forca=0.75,
        deslav=0.35,
        nevoa=0.38,
        ncor=(0.60, 0.48, 0.54),
        raios=0.0,
        frestas=0.0,
        contorno=0.45,
        tom=(1.0, 0.99, 1.0),
        brilho=0.70,
        limiar=0.82,
        min_ela=0.90,
        vidro=1.02,
        poeira=0.0,
        ceu_k=1.0,
        **_SOL,
    ),
    "chuva_noite": dict(
        teto=0.27,
        mistura=0.85,
        topo=(0.17, 0.19, 0.33),
        horizonte=(0.40, 0.42, 0.58),
        predio=(0.22, 0.24, 0.38),
        disco=(0.46, 0.48, 0.62),
        janela=(0.98, 0.74, 0.52),
        amb=(0.70, 0.84, 0.92),
        ela=(0.76, 0.82, 0.92),
        piso=(0.84, 0.90, 0.86),
        sol=(0.36, 0.44, 0.66),
        lamp=(1.0, 0.66, 0.36),
        forca=1.05,
        deslav=0.15,
        nevoa=0.48,
        ncor=(0.40, 0.43, 0.60),
        raios=0.0,
        frestas=0.0,
        contorno=0.60,
        tom=(0.97, 1.0, 1.04),
        brilho=0.85,
        limiar=0.78,
        min_ela=0.86,
        vidro=1.08,
        poeira=0.0,
        ceu_k=1.0,
        **_LUA,
    ),
}

#: o peso das nuvens em que cada receita chuvosa vale como está na tabela
REF_CHUVA = {"dia": 0.45, "tarde": 0.45, "noite": 0.85}
NOITE_FICA, NOITE_K = ("amb", "ela", "piso", "forca", "contorno", "deslav"), 0.8
#: quanto cada coisa muda por ponto de ``escuro`` acima disso
ESCURECE = (
    (("topo", "horizonte", "predio", "disco", "teto"), -0.50),
    (("amb", "ela", "piso", "sol"), -0.32),
    (("ncor",), -0.40),
    (("nevoa", "forca"), 0.50),
)


class Tempo(NamedTuple):
    """A chuva que está na tela, 0 a 1 cada. ``gotas``: quanto cai; ``piso``: quanto molhou; ``escuro``: o
    peso das nuvens; ``raio``: se é trovoada."""

    ceu: float = 0.0
    gotas: float = 0.0
    piso: float = 0.0
    escuro: float = 0.0
    raio: float = 0.0


SEM_CHUVA = Tempo()


#: §10, a profundidade (só com ``luz_profundidade``), por receita. ``q_fundo``: o fundo do quarto recua (mais
#: frio e escuro); ``q_teto``: a sombra da varanda de cima; ``q_canto``: o canto do piso; ``q_viga``: o volume
#: da viga; ``q_jan``: a luz de fora entrando no piso pela grade (de dia mais forte e clara); ``q_lamp``: as
#: poças das lanternas; ``q_somb``: as sombras (paradas e dela); ``q_nevoa``, ``q_bruma``: a névoa nos planos
#: da cidade e a que sobe do pé dela; ``q_meio``, ``q_perto``: o tom frio e escuro dos planos mais perto
PROFUNDIDADE: dict[str, dict[str, float]] = {
    "dia": dict(
        q_fundo=0.45,
        q_teto=0.45,
        q_canto=0.70,
        q_viga=0.70,
        q_jan=1.00,
        q_lamp=0.0,
        q_somb=0.90,
        q_nevoa=0.80,
        q_bruma=0.60,
        q_meio=0.50,
        q_perto=0.60,
    ),
    "tarde": dict(
        q_fundo=0.70,
        q_teto=0.70,
        q_canto=0.90,
        q_viga=0.90,
        q_jan=0.85,
        q_lamp=0.40,
        q_somb=1.0,
        q_nevoa=1.0,
        q_bruma=0.90,
        q_meio=0.80,
        q_perto=0.90,
    ),
    "noite": dict(
        q_fundo=1.0,
        q_teto=1.0,
        q_canto=1.0,
        q_viga=1.0,
        q_jan=0.80,
        q_lamp=1.0,
        q_somb=1.0,
        q_nevoa=1.0,
        q_bruma=1.0,
        q_meio=1.0,
        q_perto=1.0,
    ),
    # na chuva a luz de fora é difusa: quase sem janela no piso e sombras mais fracas; mais névoa
    "chuva_dia": dict(
        q_fundo=0.60,
        q_teto=0.60,
        q_canto=0.80,
        q_viga=0.80,
        q_jan=0.35,
        q_lamp=0.20,
        q_somb=0.60,
        q_nevoa=1.30,
        q_bruma=1.20,
        q_meio=0.60,
        q_perto=0.70,
    ),
    "chuva_tarde": dict(
        q_fundo=0.80,
        q_teto=0.80,
        q_canto=0.90,
        q_viga=0.90,
        q_jan=0.30,
        q_lamp=0.50,
        q_somb=0.70,
        q_nevoa=1.30,
        q_bruma=1.20,
        q_meio=0.80,
        q_perto=0.90,
    ),
    "chuva_noite": dict(
        q_fundo=1.0,
        q_teto=1.0,
        q_canto=1.0,
        q_viga=1.0,
        q_jan=0.30,
        q_lamp=1.0,
        q_somb=0.85,
        q_nevoa=1.30,
        q_bruma=1.20,
        q_meio=1.0,
        q_perto=1.0,
    ),
}
for _n, _q in PROFUNDIDADE.items():
    RECEITAS[_n].update(_q)
del _n, _q
#: o mais perto que um fundo de tema chega (o ``PERTO`` do shader)
PERTO = 0.28


def planos_do_tema(fundo) -> tuple[tuple[float, float, float, float], ...]:
    """Os quatro planos do passe do fundo (§10) para um tema: o alfa do céu dele é a profundidade / ``PERTO``.
    Sem o plano do meio: o longe vai até a metade do caminho para o perto."""
    lv, pv = fundo.longe.profundidade / PERTO, fundo.perto.profundidade / PERTO
    return (
        (0.0, 0.30, 1.1, 0.0),
        (lv * 0.5, fundo.longe.nevoa, fundo.longe.foco, 0.0),
        (2.0, 0.0, 0.0, 0.0),
        ((lv + pv) * 0.5, fundo.perto.nevoa, fundo.perto.foco, 0.0),
    )


def molhado(gotas: float) -> float:
    """O piso que uma chuva deixa: a garoa rala só umedece, a forte enche as poças."""
    return min(1.0, 0.06 + gotas * 1.25) if gotas > 0.01 else 0.0


def cheio(forca: float, trovoada: bool = False) -> Tempo:
    """A chuva já assentada (prévias e testes)."""
    return Tempo(1.0, forca, molhado(forca), forca + PESO_RAIO * trovoada, float(trovoada))


@dataclass(frozen=True)
class Alvo:
    """Os pesos (dia, tarde, noite; somam 1) e cada lanterna à noite (0 a 1)."""

    pesos: tuple[float, float, float] = (0.0, 0.0, 1.0)
    lanternas: tuple[float, ...] = (1.0,) * N_LANTERNAS


def alvo(hora, ceu: str = "shader") -> Alvo:
    """O alvo de uma ``santuario_luz.Hora`` (só lê ``ceu`` e ``lampadas``)."""
    if ceu == "noite":
        return Alvo()
    de, para, t = hora.ceu
    pesos = [0.0, 0.0, 0.0]
    pesos[de] += 1 - t / 16
    pesos[para] += t / 16
    lanternas = tuple(min(1.0, n / NIVEL_CHEIO) for n in hora.lampadas)
    return Alvo((pesos[0], pesos[1], pesos[2]), lanternas)


def _media(partes: list[tuple[float, float | tuple[float, ...]]]) -> float | tuple[float, ...]:
    if isinstance(partes[0][1], tuple):
        return tuple(sum(p * v[i] for p, v in partes) for i in range(len(partes[0][1])))
    return sum(p * v for p, v in partes)


def _vezes(v, k: float):
    return tuple(x * k for x in v) if isinstance(v, tuple) else v * k


def chuvosa(nome: str, escuro: float) -> Receita:
    """A receita de chuva daquela hora com o peso das nuvens; em ``REF_CHUVA`` é a da tabela."""
    r, d = dict(RECEITAS[f"chuva_{nome}"]), escuro - REF_CHUVA[nome]
    if nome == "noite":  # a chuva da S3 clareava o quarto: ele fica quase o da noite variante
        r |= {c: _media([(1 - NOITE_K, r[c]), (NOITE_K, RECEITAS[nome][c])]) for c in NOITE_FICA}
        d *= 0.5
    for chaves, k in ESCURECE:
        for c in chaves:
            r[c] = _vezes(r[c], 1 + k * d)
    return r


def misturar(a: Alvo, tempo: Tempo = SEM_CHUVA) -> Receita:
    """A receita do alvo, mais ``lanternas``: a força de cada uma. As da noite acendem e apagam uma a
    uma, com a ``Hora``; as do dia, da tarde e da chuva são as da receita. A chuva é a da hora: cada
    peso (dia, tarde, noite) vai para a receita chuvosa dele."""
    partes = []  # (peso, receita, as lanternas seguem a Hora?)
    for p, n in zip(a.pesos, NOMES, strict=True):
        if p > 0 and tempo.ceu < 1:
            partes.append((p * (1 - tempo.ceu), RECEITAS[n], n == "noite"))
        if p > 0 and tempo.ceu > 0:
            partes.append((p * tempo.ceu, chuvosa(n, tempo.escuro), False))
    out = {k: _media([(p, r[k]) for p, r, _ in partes]) for k in RECEITAS["noite"]}
    out["lanternas"] = tuple(
        sum(p * r["forca"] * (aceso if segue else 1.0) for p, r, segue in partes) for aceso in a.lanternas
    )
    out["chuva"], out["molhado"] = tempo.gotas, tempo.piso
    out["nuvens"], out["clarao"] = tempo.ceu * (0.55 + 0.45 * tempo.escuro), 0.0
    return out


def _entre(a: Alvo, b: Alvo, t: float) -> Alvo:
    def m(x, y):
        return tuple(u + (v - u) * t for u, v in zip(x, y, strict=True))

    return Alvo(m(a.pesos, b.pesos), m(a.lanternas, b.lanternas))


class RampaChuva:
    """Leva a chuva da tela até a pedida (``santuario_clima.Chuva``), sem salto e em ordem. Chegando, em cerca
    de 1 min: o céu fecha, as gotas engrossam, o piso molha. Indo embora, em quase 2: as gotas rareiam, o
    céu abre, o piso seca. Entre dois níveis, cada coisa anda direto para o novo."""

    def __init__(self) -> None:
        self._v = [0.0] * 5  # o passo reto, na ordem do ``Tempo``
        self._s = [0.0] * 5  # o mesmo, com as pontas macias: é o que aparece
        self._mono: float | None = None

    def andar(self, chuva, mono: float) -> Tempo:
        dt = 0.0 if self._mono is None else max(0.0, mono - self._mono)
        self._mono = mono
        dt = min(dt, 600.0)  # a tela ficou escondida: 10 min bastam para qualquer caminho
        while dt > 0:
            passo = min(dt, 0.5)  # um passo grande não pula a ordem
            dt -= passo
            self._passo(chuva, passo)
        return Tempo(*self._s)

    def _passo(self, chuva, dt: float) -> None:
        ceu, gotas = self._v[:2]
        alvos = (
            1.0 if chuva.fechado or gotas > 0.05 else 0.0,
            chuva.forca if chuva.fechado and ceu >= 0.5 else 0.0,
            molhado(gotas),
            chuva.forca + PESO_RAIO * chuva.trovoada if chuva.fechado else 0.0,
            1.0 if chuva.fechado and chuva.trovoada and gotas > 0.5 else 0.0,
        )
        macio = 1 - math.exp(-dt / MACIO_S)
        for i, (alvo_i, (sobe, desce)) in enumerate(zip(alvos, RITMO_S, strict=True)):
            v = self._v[i]
            v = min(alvo_i, v + dt / sobe) if alvo_i > v else max(alvo_i, v - dt / desce)
            s = self._s[i] + (v - self._s[i]) * macio
            self._v[i], self._s[i] = v, v if v == alvo_i and abs(v - s) < 0.001 else s


class Clarao:
    """O clarão da trovoada, feito para não fazer mal a quem é fotossensível: um só por vez, que cresce em
    ``SOBE_S`` e some em ``DESCE_S``, com pelo menos ``ESPERA_S[0]`` de descanso. Nunca pisca duas vezes."""

    # (F0) a subida era 0,9 s: a 10 quadros/s o degrau entre quadros passava de 0,15; com 1,0 s, ≤ 0,143
    SOBE_S, DESCE_S = 1.0, 2.6
    ESPERA_S = (30.0, 100.0)

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self._em: float | None = None  # quando começa o próximo
        self._forca = 0.0

    @property
    def proximo(self) -> float | None:
        """Quando começa o próximo (o relógio do ``agora``); ``None`` antes do primeiro ``agora``."""
        return self._em

    def agora(self, raio: float, mono: float) -> float:
        """0 a 1. ``raio``: o do ``Tempo``."""
        if self._em is None or mono > self._em + self.SOBE_S + self.DESCE_S:
            self._em = mono + self.rng.uniform(*self.ESPERA_S)
            self._forca = self.rng.uniform(0.6, 1.0)
        t = mono - self._em
        if t <= 0:
            return 0.0
        k = t / self.SOBE_S if t < self.SOBE_S else 1 - (t - self.SOBE_S) / self.DESCE_S
        k = min(1.0, max(0.0, k))
        return self._forca * k * k * (3 - 2 * k) * raio


def com_clarao(r: Receita, k: float) -> Receita:
    """``r`` com o clarão ``k`` (0 a 1): o céu pelo shader, o quarto só um pouco."""
    if k <= 0:
        return r
    out = dict(r, clarao=k)
    for c in ("amb", "piso", "ela"):
        out[c] = _vezes(r[c], 1 + 0.08 * k)
    out["sol"] = tuple(v + u * 0.10 * k for v, u in zip(r["sol"], (0.8, 0.9, 1.0), strict=True))
    return out


def do_tema(r: Receita, fundo, pesos: tuple[float, float, float], tempo: Tempo) -> Receita:
    """``r`` com o céu de um tema (``fundo``: ``santuario_pecas.Fundo``). As cores do céu são as da arte dele,
    misturadas por ``pesos`` (dia, tarde, noite); a chuva só as fecha. Sem sol nem lua não há raios."""
    sol, lua = r["sol_k"] * fundo.sol, (1 - r["sol_k"]) * fundo.lua
    return dict(
        r,
        raios=r["raios"] * (sol + lua),
        nuvens=r["nuvens"] * fundo.nuvens,
        nevoa_ceu=float(fundo.nevoa),
        pesos=pesos,
        tem_sol=sol,
        tem_lua=lua,
        fecha=tempo.ceu,
        escuro=tempo.escuro,
        planos=planos_do_tema(fundo),
        **({**(nitido(fundo) if getattr(fundo, "nitido", False) else {}),
            **(neon(r, fundo, tempo) if getattr(fundo, "neon", False) else {}),
            **({"vmolhado": 1.0} if getattr(fundo, "vidro_molhado", False) else {})}),
    )


#: (2026-12-10, ``[fundo] neon``) a cidade de neon de noite (o Night City; o Pedro: "mais preto e detalhado",
#: não acinzentado). A névoa é um véu escuro na cor da cidade (magenta e índigo; na chuva, azul quase preto),
#: não o lilás claro do quarto de sempre; a bruma do pé da cidade quase some. Nos shaders, a névoa, a noite e a
#: chuva só pegam o que não brilha (``acesa``). ``cel``: os planos lidos pixel a pixel no ``nitido``
NEON = dict(ncor=(0.13, 0.07, 0.20), ncor_chuva=(0.09, 0.10, 0.16), bruma=0.25, cel=(1.0, 1.0))


def neon(r: Receita, fundo, tempo: Tempo) -> Receita:
    n, f = NEON, max(0.0, min(1.0, tempo.ceu))
    out = dict(neon=1.0, ncor=tuple(a + (b - a) * f for a, b in zip(n["ncor"], n["ncor_chuva"], strict=True)))
    if "q_bruma" in r:
        out["q_bruma"] = r["q_bruma"] * n["bruma"]
    if getattr(fundo, "nitido", False):
        out["nit_cel"] = tuple(n["cel"])
    return out


#: (2026-12-09, ``[fundo] nitido``) os planos de um tema em pixel art. ``cel``: o lado (px) da célula em que
#: o longe e o perto são lidos (1 = nítido: cada pixel da arte inteiro, sem borrão); ``nevoa``: o quanto
#: cada um some na cor do céu atrás (o longe mais, o perto quase nada), e o tanto a mais com o céu fechado;
#: ``gota``: a força dos riscos da chuva (que agora se misturam ao fundo, em vez de somar luz)
NITIDO = dict(cel=(2.0, 1.0), nevoa=(0.30, 0.06), chuva=(0.38, 0.16), gota=0.95)


def nitido(fundo) -> Receita:
    """O que a receita de um tema ``nitido`` leva para os shaders: onde começa cada plano (a profundidade do
    shader, ``PERTO`` = 0,28), a célula e a névoa deles."""
    lv, pv = fundo.longe.profundidade, fundo.perto.profundidade
    n = NITIDO
    return dict(
        nitido=1.0,
        nit_planos=(lv * 0.5, (lv + pv) * 0.5),
        nit_cel=tuple(n["cel"]),
        nit_nevoa=(n["nevoa"][0], n["nevoa"][1], n["chuva"][0], n["chuva"][1]),
        nit_gota=n["gota"],
    )


#: (2026-12-09) as luzes do plano longe (a torre do Lumiose) acendem com o céu fechado, mesmo de dia: acima
#: de ``LIGA`` de céu fechado acendem, abaixo de ``DESLIGA`` apagam; a força cresce com o peso das nuvens
LUZES_LIGA, LUZES_DESLIGA = 0.5, 0.3
LUZES_BASE, LUZES_ESCURO = 0.75, 0.5
LUZES_SOBE_S, LUZES_DESCE_S, LUZES_MACIO_S = 4.0, 6.0, 0.8


class Acende:
    """As luzes do longe pelo tempo (0 a 1): ``andar(tempo, mono)`` liga com o céu fechado (``LUZES_LIGA``,
    com folga até ``LUZES_DESLIGA``) na força do escuro, e sobe em ``LUZES_SOBE_S`` (desce em
    ``LUZES_DESCE_S``), macio nas pontas. Sem tcham."""

    def __init__(self) -> None:
        self.ligada = False
        self._v = self._s = 0.0
        self._mono: float | None = None

    def alvo(self, tempo: Tempo) -> float:
        self.ligada = tempo.ceu >= (LUZES_DESLIGA if self.ligada else LUZES_LIGA)
        return min(1.0, LUZES_BASE + LUZES_ESCURO * tempo.escuro) if self.ligada else 0.0

    def andar(self, tempo: Tempo, mono: float) -> float:
        dt = 0.0 if self._mono is None else min(60.0, max(0.0, mono - self._mono))
        self._mono = mono
        a = self.alvo(tempo)
        v = self._v
        self._v = min(a, v + dt / LUZES_SOBE_S) if a > v else max(a, v - dt / LUZES_DESCE_S)
        self._s += (self._v - self._s) * (1 - math.exp(-dt / LUZES_MACIO_S))
        if abs(self._s - self._v) < 0.002:
            self._s = self._v
        return round(self._s, 3)


class Transicao:
    """Do alvo que está na tela para o novo em ``TRANSICAO_S``, suave nas pontas. Um alvo novo no meio
    parte de onde está; o primeiro entra pronto (a entrada da GPU já é animada por quem chama)."""

    def __init__(self) -> None:
        self._de = self._para = None
        self._t0 = 0.0
        self._receita: tuple[Alvo, Receita] | None = None

    def agora(self, mono: float) -> Alvo:
        if self._para is None:
            return Alvo()
        t = min(1.0, max(0.0, (mono - self._t0) / TRANSICAO_S))
        return self._para if t >= 1 else _entre(self._de, self._para, t * t * (3 - 2 * t))

    def para(self, a: Alvo, mono: float) -> None:
        if a == self._para:
            return
        self._de = a if self._para is None else self.agora(mono)
        self._para, self._t0 = a, mono

    def receita(self, mono: float, tempo: Tempo = SEM_CHUVA) -> Receita:
        """``tempo``: a chuva da ``RampaChuva``, que tem o próprio passo e não espera esta transição."""
        chave = (self.agora(mono), tempo)
        if self._receita is None or self._receita[0] != chave:
            self._receita = (chave, misturar(*chave))
        return self._receita[1]

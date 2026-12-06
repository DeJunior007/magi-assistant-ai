"""O clima no topo do santuário (pedido do Pedro, 2026-12-06): no lugar do botão LEARNING, o tempo de fora.

A moldura do antigo LEARNING (o livro pintado sai da arte: ``santuario.tampar_livro``) mostra o ícone do
tempo, a condição, a temperatura e a linha da chuva. Os dados são os do ``santuario_clima`` (Open-Meteo, o
mesmo pedido da chuva do quarto, com a temperatura e a chance a mais); a condição da chuva é a **da força**
(``Chuva.forca``, a regra que o quarto usa: decisão "chuva pela força" do ``sol-e-lua``), então o topo e o
céu dizem a mesma coisa.

- ``visual(tempo, ...)`` (puro): o que mostrar (``Visual``): ícone, condição, temperatura e as fases da linha
  de baixo (a chuva agora, a chance de hoje, a mínima e a máxima), que se alternam a cada ``ALTERNA_S``.
- ``Topo``: a animação. Na primeira vez o ícone é impresso de cima para baixo, os textos são escritos letra
  por letra e tudo termina com o "tcham" (o ◆ e o brilho no canto do ícone). Depois, cada valor que muda
  anima: a condição e a linha apagam e escrevem (``santuario_letreiro``), a temperatura rola até o número
  novo e o ícone se desfaz em pixels e se refaz no novo; o tcham fecha cada troca. Com chuva, as gotas do
  ícone caem (``GOTAS_QPS``). Com jogo aberto ou ``graficos_animados = false``: troca direto e sem gotas.
- ``pintar(p, largura, mostra)``: o ícone em px de tela, na grade da arte (480 células na largura), nas cores
  do tema (``santuario_layout.cor``).

Sem clique: o topo é só leitura (o Learning Mode abre pela voz, "modo aula", e pelo ``[ LEARNING ]`` da
tela de espera).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

from . import santuario_clima as cl
from . import santuario_layout as L
from .santuario_letreiro import Letreiro

ESCREVE_S = 0.8  # a aparição: o ícone impresso e os textos escritos
TCHAM_S = 0.35
TROCA_S = 0.6  # um valor que muda (o ícone se desfaz e refaz; a condição e a linha apagam e escrevem)
ROLA_S = 0.8  # a temperatura rolando até o número novo
ALTERNA_S = 6.0  # as fases da linha de baixo
GOTAS_QPS = 3.0  # as gotas do ícone caindo
QPS = 10
OLHAR_S = 2.0  # de quanto em quanto a tela olha o clima (só lê um valor pronto)

#: a força (0 a 1, ``santuario_clima.Chuva.forca``) → o nome, as gotas do ícone. Os degraus são os do sorteio
#: (``SORTEIO_NIVEIS``): nublado (a garoa rala), garoa, fraca, moderada, forte
NIVEIS = ((0.10, "NUBLADO", 0), (0.29, "GAROA", 2), (0.48, "CHUVA FRACA", 3), (0.72, "CHUVA MODERADA", 4),
          (math.inf, "CHUVA FORTE", 5))
NEBLINA, NEVE = frozenset({45, 48}), frozenset({71, 73, 75, 77, 85, 86})

# ---------------------------------------------------------------- os ícones (11 × 9 células da arte)
#
# ``o`` contorno e ``f`` miolo da nuvem; ``s`` o sol; ``l`` a lua; ``r`` o raio; ``n`` a neblina; ``x`` a
# neve; ``?`` sem dado. As gotas são postas pela animação (``GOTAS``).

#: as cores (chaves da paleta: o tema troca). O sol e o raio no creme quente (o amarelo no night-city); o
#: resto nas cores do texto; o brilho do tcham no rosa dos enfeites
COR = {"o": "tx", "f": "fundo", "s": "cr", "l": "tx", "r": "cr", "n": "mu", "x": "tx", "?": "mu", "d": "tx",
       "*": "pk"}

_SOL = (
    ".....s.....",
    ".s.......s.",
    "...sssss...",
    "..sssssss..",
    "s.sssssss.s",
    "..sssssss..",
    "...sssss...",
    ".s.......s.",
    ".....s.....",
)
_LUA = (
    "....llll...",
    "..llll.....",
    ".lll.....s.",
    ".lll.......",
    ".lll.......",
    ".lll.......",
    ".llll......",
    "..lllll....",
    "....llll...",
)
_SOL_NUVEM = (
    "..s........",
    "s.sss......",
    ".sssss.....",
    "ssss.ooo...",
    ".ss.offfo..",
    "..ooffffoo.",
    ".offfffffoo",
    ".offffffffo",
    "..oooooooo.",
)
_LUA_NUVEM = (
    "..lll......",
    ".ll........",
    "ll.....s...",
    "ll...ooo...",
    "ll..offfo..",
    ".ooofffffo.",
    "offfffffffo",
    "offfffffffo",
    ".ooooooooo.",
)
_NUVEM = (
    "...........",
    "....ooo....",
    "...offfo...",
    ".oooffffoo.",
    "offfffffffo",
    "offfffffffo",
    "offfffffffo",
    ".ooooooooo.",
    "...........",
)
_NUVEM_CIMA = (
    "....ooo....",
    "...offfo...",
    ".oooffffoo.",
    "offfffffffo",
    "offfffffffo",
    ".ooooooooo.",
    "...........",
    "...........",
    "...........",
)
_TROVOADA = (
    "....ooo....",
    "...offfo...",
    ".oooffffoo.",
    "offfffffffo",
    "offfrrffffo",
    ".oooorrooo.",
    "......rr...",
    ".....rr....",
    "......r....",
)
_NEBLINA = (
    "...........",
    ".nnnnnnn...",
    "...........",
    "...nnnnnnnn",
    "...........",
    "nnnnnnn....",
    "...........",
    "..nnnnnnnn.",
    "...........",
)
_NEVE = (
    "....ooo....",
    "...offfo...",
    ".oooffffoo.",
    "offfffffffo",
    "offfffffffo",
    ".ooooooooo.",
    "..x...x....",
    "....x...x..",
    "..x...x....",
)
_SEM = (
    "...........",
    "....ooo....",
    "...o...o...",
    ".ooo.??.oo.",
    "o.....?...o",
    "o....?....o",
    "o.........o",
    ".ooooo?ooo.",
    "...........",
)
ICONES = {"sol": _SOL, "lua": _LUA, "sol-nuvem": _SOL_NUVEM, "lua-nuvem": _LUA_NUVEM, "nuvem": _NUVEM,
          "chuva": _NUVEM_CIMA, "trovoada": _TROVOADA, "neblina": _NEBLINA, "neve": _NEVE, "sem": _SEM}
ICONE_W, ICONE_H = 11, 9
#: as colunas das gotas por quantas são (a força): riscos de 2 células embaixo da nuvem, que descem e voltam
GOTAS = {2: (3, 7), 3: (2, 5, 8), 4: (2, 4, 6, 8), 5: (1, 3, 5, 7, 9)}
#: o canto do ícone (células da arte) e a célula do brilho do tcham (o centro da estrelinha)
ICONE_X, ICONE_Y = 313, 10
BRILHO = (ICONE_X + ICONE_W, ICONE_Y)
GRADE_H = 270  # células da arte na altura


def celula(c: int, r: int, largura: int, altura: int) -> tuple[int, int, int, int]:
    """A célula ``(c, r)`` da arte em px de tela: (x, y, w, h), sem buraco entre vizinhas."""
    x0, x1 = round(c * largura / L.GRADE_W), round((c + 1) * largura / L.GRADE_W)
    y0, y1 = round(r * altura / GRADE_H), round((r + 1) * altura / GRADE_H)
    return x0, y0, x1 - x0, y1 - y0


def area(largura: int, altura: int, brilho: bool = True) -> tuple[int, int, int, int]:
    """O ícone (e o brilho do tcham) em px de tela: (x, y, w, h)."""
    k = 1 if brilho else 0
    x, y, _, _ = celula(ICONE_X - k, ICONE_Y - k, largura, altura)
    c1, r1 = ICONE_X + ICONE_W + (2 if brilho else 0), ICONE_Y + ICONE_H + (1 if brilho else 0)
    x1, y1, _, _ = celula(c1, r1, largura, altura)
    return x, y, x1 - x, y1 - y


# ---------------------------------------------------------------- o que mostrar


@dataclass(frozen=True)
class Visual:
    icone: str = "sem"
    gotas: int = 0
    cond: str = "CLIMA"
    temp: float | None = None
    fases: tuple[str, ...] = ()  # a linha de baixo, em rodízio
    real: bool = False  # veio de uma leitura (não é o aviso de "sem lugar")


def mm(v: float) -> str:
    """mm/h com vírgula: uma casa abaixo de 10."""
    return f"{v:.1f}".replace(".", ",") if v < 10 else f"{v:.0f}"


def graus(v: float | None) -> str:
    return "– –°" if v is None else f"{round(v):d}°"


def nivel(forca: float) -> tuple[str, int]:
    """(o nome, as gotas) da força da chuva."""
    for teto, nome, gotas in NIVEIS:
        if forca < teto:
            return nome, gotas
    return NIVEIS[-1][1:]


def visual(tempo: cl.Tempo | None, tem_lugar: bool, agora: datetime, falhou: bool = False) -> Visual:
    """O ``Visual`` de agora. ``tempo`` é ``Clima.tempo()``; ``agora`` decide o dia quando a resposta não
    diz."""
    if tempo is None:
        aviso = ("SEM REDE" if falhou else "LENDO O TEMPO…") if tem_lugar else "SEM LUGAR NO CONFIG"
        return Visual(fases=(aviso,))
    x, chuva = tempo
    dia = x.dia if x.dia is not None else 6 <= agora.hour < 18
    molhando = chuva.fechado and (x.precipitacao > 0 or x.codigo in cl.CODIGOS)
    gotas = 0
    if chuva.trovoada:
        icone, cond = "trovoada", "TROVOADA"
    elif x.codigo in NEVE:
        icone, cond = "neve", "NEVE"
    elif molhando:
        cond, gotas = nivel(chuva.forca)
        icone = "chuva" if gotas else "nuvem"
    elif chuva.fechado or x.codigo == 3:
        icone, cond = "nuvem", "NUBLADO"
    elif x.codigo in NEBLINA:
        icone, cond = "neblina", "NEBLINA"
    elif x.codigo in (1, 2):
        icone = "sol-nuvem" if dia else "lua-nuvem"
        cond = "POUCAS NUVENS" if x.codigo == 1 else "ALGUMAS NUVENS"
    else:
        icone, cond = ("sol", "ENSOLARADO") if dia else ("lua", "CÉU LIMPO")
    fases = []
    if molhando and x.precipitacao > 0:
        chance = "" if x.chance is None else f" · CHANCE {x.chance:.0f}%"
        fases.append(f"{mm(x.precipitacao)} MM/H{chance}")
    elif x.chance is not None:
        fases.append(f"CHANCE DE CHUVA {x.chance:.0f}%")
    else:
        fases.append("CHOVENDO" if molhando else "SEM CHUVA AGORA")
    if x.chance_dia is not None:
        fases.append(f"CHUVA HOJE: ATÉ {x.chance_dia:.0f}%")
    if x.minima is not None and x.maxima is not None:
        fases.append(f"MÍN {graus(x.minima)} · MÁX {graus(x.maxima)}")
    return Visual(icone, gotas, cond, x.temperatura, tuple(fases), True)


# ---------------------------------------------------------------- a animação


def _suave(f: float) -> float:
    f = max(0.0, min(1.0, f))
    return f * f * (3 - 2 * f)


def _ordem(i: int) -> float:
    """Uma ordem embaralhada e fixa das células (0 a 1): o ícone se desfaz e refaz em pixels soltos."""
    return ((i * 37 + 11) % 97) / 97


@dataclass
class Topo:
    """O estado do clima na tela (ver o topo do módulo). ``tick`` → (o que repintar: "tudo", "icone" ou
    None; o próximo prazo)."""

    vis: Visual | None = None
    visto: bool = False
    cond: Letreiro = field(default_factory=lambda: Letreiro(troca_s=TROCA_S))
    linha: Letreiro = field(default_factory=lambda: Letreiro(troca_s=TROCA_S))
    _ap: float = -math.inf  # começo da aparição
    #: (antes, gotas, agora, gotas, t0)
    _ic: tuple[str, int, str, int, float] = ("sem", 0, "sem", 0, -math.inf)
    _temp: tuple[float | None, float | None, float] = (None, None, -math.inf)  # (de, para, t0)
    _tch_temp: float = -math.inf
    _rodizio: bool = False  # a última troca da linha foi só o rodízio (sem tcham)
    _fase0: float = 0.0
    _mono: float = -math.inf
    _gota: int = 0
    _quieto: bool = False
    _prox: float = -math.inf

    # -------------------------------------------------------- o relógio

    def _vivo(self) -> bool:
        m = self._mono
        return (m - self._ap < ESCREVE_S + TCHAM_S or m - self._ic[4] < TROCA_S + TCHAM_S
                or m - self._temp[2] < ROLA_S + TCHAM_S or m - self._tch_temp < TCHAM_S
                or self.cond.vivo or self.linha.vivo)

    def _fase(self, mono: float) -> tuple[int, float]:
        """(o índice da fase da linha de baixo, quando vira)."""
        n = len(self.vis.fases) if self.vis is not None else 0
        if n <= 1:
            return 0, math.inf
        k = math.floor((mono - self._fase0) / ALTERNA_S)
        return k % n, self._fase0 + (k + 1) * ALTERNA_S

    def tick(self, vis: Visual, mono: float, quieto: bool) -> tuple[str | None, float]:
        era = self._vivo()
        self._mono, self._quieto = mono, quieto
        sujo: str | None = None
        if not self.visto:
            self.visto, self.vis, self._fase0 = True, vis, mono
            self._ic = (vis.icone, vis.gotas, vis.icone, vis.gotas, -math.inf)
            self._temp = (vis.temp, vis.temp, -math.inf)
            self.cond.tick(vis.cond, mono, True)
            self.linha.tick(self._texto_fase(mono), mono, True)
            self._ap = -math.inf if quieto else mono
            sujo = "tudo"
        else:
            antes, self.vis = self.vis, vis
            if (vis.icone, vis.gotas) != (antes.icone, antes.gotas):
                self._ic = (self._ic[2], self._ic[3], vis.icone, vis.gotas, -math.inf if quieto else mono)
                sujo = "tudo"
            if vis.temp != self._temp[1]:
                de = self.temp_agora()
                novo = quieto or de is None or vis.temp is None
                self._temp = (de, vis.temp, -math.inf if novo else mono)
                self._tch_temp = -math.inf if quieto else (mono + (0 if novo else ROLA_S))
                sujo = "tudo"
            if vis.fases != antes.fases:
                self._fase0 = mono  # dado novo: a linha recomeça pela chuva de agora
            s1, _ = self.cond.tick(vis.cond, mono, quieto)
            texto = self._texto_fase(mono)
            if texto != self.linha.atual:
                self._rodizio = vis.fases == antes.fases  # só o rodízio: apaga e escreve, sem o tcham
            s2, _ = self.linha.tick(texto, mono, quieto)
            if s1 or s2:
                sujo = "tudo"
        vivo = self._vivo()
        if (era or vivo) and sujo is None and mono >= self._prox:
            sujo = "tudo"
        if sujo is not None or mono >= self._prox:
            self._prox = mono + 1 / QPS
        prazo = self._prox if vivo else math.inf
        _, vira = self._fase(mono)
        prazo = min(prazo, vira)
        if self.vis.gotas and not quieto:  # as gotas caindo
            g = math.floor(mono * GOTAS_QPS)
            if g != self._gota:
                self._gota = g
                sujo = sujo or "icone"
            prazo = min(prazo, (g + 1) / GOTAS_QPS)
        return sujo, prazo

    def _texto_fase(self, mono: float) -> str:
        if self.vis is None or not self.vis.fases:
            return ""
        return self.vis.fases[self._fase(mono)[0]]

    # -------------------------------------------------------- o quadro de agora

    def aparicao(self) -> float:
        """0 a 1: quanto da aparição já foi (parado, 1)."""
        return _suave((self._mono - self._ap) / ESCREVE_S)

    def tcham(self) -> bool:
        """O tcham da aparição ou da troca do ícone."""
        dt_ap, dt_ic = self._mono - self._ap, self._mono - self._ic[4]
        return ESCREVE_S <= dt_ap < ESCREVE_S + TCHAM_S or TROCA_S <= dt_ic < TROCA_S + TCHAM_S

    def temp_agora(self) -> float | None:
        de, para, t0 = self._temp
        f = (self._mono - t0) / ROLA_S
        if de is None or para is None or f >= 1 or f < 0:
            return para
        return de + (para - de) * _suave(f)

    def mostra(self) -> dict:
        """O que os textos e o ícone pintam neste quadro."""
        f_ap = self.aparicao()
        tch = self.tcham()
        cond, fc, tc = self.cond.mostra()
        linha, fl, tl = self.linha.mostra()
        tl = tl and not self._rodizio
        dt_t = self._mono - self._tch_temp
        tt = 0 <= dt_t < TCHAM_S
        antes, g_antes, agora, g_agora, t0 = self._ic
        return {
            "icone": (antes, g_antes, agora, g_agora, min(1.0, max(0.0, (self._mono - t0) / TROCA_S))),
            "revela": f_ap, "brilho": tch, "gota": self._gota if not self._quieto else 0,
            "cond": (_letras(cond or "", min(fc, f_ap)), "tx" if (tc or (tch and f_ap >= 1)) else None),
            "temp": (_letras(graus(self.temp_agora()), f_ap), "ti" if tt or tch else
                     (L.NA_COR if self.temp_agora() is None else None)),
            "linha": (_letras(linha or "", min(fl, f_ap)) + (" ◆" if tl or (tch and f_ap >= 1) else ""),
                      "ti" if tl or (tch and f_ap >= 1) else None),
        }


#: antes da primeira vez (a tela ainda não foi vista): nada, para a aparição escrever tudo
VAZIO = {"icone": ("sem", 0, "sem", 0, 1.0), "revela": 0.0, "brilho": False, "gota": 0,
         "cond": ("", None), "temp": ("", None), "linha": ("", None)}


def _letras(s: str, f: float) -> str:
    return s if f >= 1 else s[:math.ceil(max(0.0, f) * len(s))]


# ---------------------------------------------------------------- a pintura


def _celulas(nome: str, gotas: int, gota: int) -> list[tuple[int, int, str]]:
    """As células acesas do ícone (coluna, linha, cor) com as gotas na fase ``gota``."""
    desenho = ICONES.get(nome, _SEM)
    out = [(c, r, ch) for r, linha in enumerate(desenho) for c, ch in enumerate(linha) if ch != "."]
    for i, c in enumerate(GOTAS.get(gotas, ())):  # descem 1 linha por fase, cada uma no seu passo
        rr = 6 + (gota + i) % 3
        out += [(c, rr, "d")] + ([(c, rr + 1, "d")] if rr < ICONE_H - 1 else [])
    return out


def pintar(p, largura: int, altura: int, mostra: dict | None) -> None:
    """O ícone (e o brilho do tcham) em px de tela; o painter sem escala. ``mostra`` = ``Topo.mostra()``
    (``None``: o "sem dado", parado)."""
    from PySide6.QtGui import QColor

    m = mostra or {"icone": ("sem", 0, "sem", 0, 1.0), "revela": 1.0, "brilho": False, "gota": 0}
    antes, g_antes, agora, g_agora, f = m["icone"]
    revela, gota = m["revela"], m["gota"]
    caixa = L.CAIXAS.get("clima")
    cores = {k: QColor(L.cor(v, caixa)) for k, v in COR.items()}
    if m["brilho"]:  # o tcham: o contorno acende na cor do título
        cores["o"] = cores["d"] = QColor(L.cor("ti", caixa))

    def acesas(nome: str, gotas: int, quanto: float, saindo: bool) -> None:
        for i, (c, r, ch) in enumerate(_celulas(nome, gotas, gota)):
            if not 0 <= r < ICONE_H:
                continue
            o = _ordem(i)
            if (o < quanto) if saindo else (o >= quanto):
                continue
            if r >= revela * ICONE_H:  # a aparição imprime de cima para baixo
                continue
            p.fillRect(*celula(ICONE_X + c, ICONE_Y + r, largura, altura), cores[ch])

    if f < 0.5:
        acesas(antes, g_antes, f * 2, True)
    else:
        acesas(agora, g_agora, 1.0 if f >= 1 else (f - 0.5) * 2, False)
    if m["brilho"]:  # a estrelinha de 4 pontas no canto
        bx, by = BRILHO
        for dc, dr in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
            p.fillRect(*celula(bx + dc, by + dr, largura, altura), cores["*"])

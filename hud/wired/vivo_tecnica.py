"""Técnica comum das animações do palco (D5 do ``specs/santuario-vivo``): sem Qt e sem caminho fixo.

Saiu dos módulos do palco antigo, sem mudar o comportamento (eles importam daqui e mantêm os nomes):

- **looks do céu** (de ``cenario_ceu``): ``pesos(sky)`` dá os pesos dos 5 looks (noite, hora azul,
  amanhecer, dia, entardecer) para um ``sky.Sky``;
- **vento** (de ``cenario_vento``): ``Vento``/``Rajada`` (1 em calma + rajadas a cada 20–60 s),
  ``_suave`` e os níveis inteiros com histerese (``_niveis_brutos``, ``_cadeia``, ``HISTERESE``)
  das peças de um ``Objeto``;
- **passo fixo** (de ``cenario_particulas``): ``FPS``/``PASSO``/``MAX_ATRASO`` e ``faixa_passos`` /
  ``simular``: a simulação anda em passos de ``1/FPS`` s, igual para o mesmo ``rng``, e um salto
  grande (HUD parado) não é simulado passo a passo.

Novo (santuário vivo):

- ``fase_lua(data)``: idade da lua como fração do mês sinódico (0 = nova, 0,5 = cheia), pela lunação
  média desde a lua nova de 2000-01-06 18:14 UTC (sem rede; erro < 1 dia);
- ``degrau_fase(fase, n)``: a fase quantizada em ``n`` degraus (0 = nova, ``n/2`` = cheia);
- ``arco(t, ini, fim)``: onde está um astro no arco entre o nascer e o pôr (``(u, v)``, ``v`` = altura).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache

import numpy as np

# ---------------------------------------------------------------- looks do céu (de cenario_ceu)

_SEGMENTOS = (("noite", "amanhecer"), ("amanhecer", "dia"), ("dia", "entardecer"), ("entardecer", "noite"))


def _rgb_hex(h: str) -> list[float]:
    """``#rrggbb`` (ou ``#rgb``) em 0..1, bit a bit igual ao ``QColor(h).redF()`` do Qt 6 (16 bits por
    canal, dividido em ``float`` de 32 bits)."""
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return [float(np.float32(int(h[i:i + 2], 16) * 257) / np.float32(65535)) for i in (0, 2, 4)]


def _vetor(s) -> np.ndarray:
    numeros = [s.buildings, s.lights, s.moon, s.sun, s.fog * 4]
    return np.array(_rgb_hex(s.top) + _rgb_hex(s.horizon) + numeros, np.float64)


@lru_cache(maxsize=1)
def _chaves() -> dict:
    from . import sky as _sky  # o ``sky`` carrega o Qt; só quando o ``pesos`` é usado

    return {"noite": _sky.NIGHT, "amanhecer": _sky.DAWN, "dia": _sky.DAY, "entardecer": _sky.DUSK}


_PESOS_ULTIMO: list = [None, None]  # [sky, pesos]: o céu muda devagar e vários elementos perguntam por tick


def pesos(sky) -> dict[str, float]:
    """Pesos dos looks para o ``sky`` (somam 1): o segmento de ``sky.KEYS`` mais perto e o ponto nele.
    Nas passagens noite → amanhecer e pôr do sol → noite o meio é a hora azul (Bézier quadrática).
    O último céu fica guardado (o ``Sky`` é congelado); cada chamada recebe uma cópia."""
    params = getattr(type(sky), "__dataclass_params__", None)
    if params is None or not params.frozen:   # só o céu congelado é guardado: um mutável muda por dentro
        return _pesos(sky)
    if sky == _PESOS_ULTIMO[0]:
        return dict(_PESOS_ULTIMO[1])
    w = _pesos(sky)
    _PESOS_ULTIMO[:] = [sky, w]
    return dict(w)


def _pesos(sky) -> dict[str, float]:
    chaves = _chaves()
    if sky is None or sky == chaves["noite"]:
        return {"noite": 1.0}
    v = _vetor(sky)
    melhor = None
    for a, b in _SEGMENTOS:
        va, vb = _vetor(chaves[a]), _vetor(chaves[b])
        d = vb - va
        t = float(np.clip(np.dot(v - va, d) / np.dot(d, d), 0.0, 1.0))
        err = float(np.linalg.norm(v - (va + t * d)))
        if melhor is None or err < melhor[0] - 1e-12:
            melhor = (err, a, b, t)
    _, a, b, t = melhor
    if (a, b) in (("noite", "amanhecer"), ("entardecer", "noite")):
        w = {a: (1 - t) ** 2, "azul": 2 * t * (1 - t), b: t * t}
    else:
        w = {a: 1 - t, b: t}
    return {k: v for k, v in w.items() if v > 1e-9}


# ---------------------------------------------------------------- vento (de cenario_vento)

HISTERESE = 0.15  # o nível sobe só em L + 0,5 + h e desce só em L − 0,5 − h
HORIZONTE = 4.0  # s: até onde se procura o próximo passo (e até onde as rajadas ficam geradas)


@dataclass(frozen=True)
class Peca:
    nome: str
    ganho: float  # amplitude (em células) com vento de calma
    lag: float  # s: atraso em relação ao começo do objeto (ação sobreposta)
    maximo: int  # nível máximo (células)


@dataclass(frozen=True)
class Objeto:
    nome: str
    periodo: float  # s
    fase: float  # rad
    atraso: float  # s: quando a rajada chega aqui (o vento vem da esquerda)
    pecas: tuple[Peca, ...]  # na ordem da cadeia: da que está presa para a ponta
    inclinar: float = 0.4  # com rajada, o quanto a peça fica inclinada (não volta toda ao repouso)


def _suave(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


@dataclass
class Rajada:
    inicio: float
    forca: float
    sobe: float
    segura: float
    desce: float

    def valor(self, t: float) -> float:
        d = t - self.inicio
        if d <= 0:
            return 0.0
        if d < self.sobe:
            return self.forca * _suave(d / self.sobe)
        d -= self.sobe
        if d < self.segura:
            return self.forca
        d -= self.segura
        return self.forca * (1 - _suave(d / self.desce)) if d < self.desce else 0.0

    @property
    def fim(self) -> float:
        return self.inicio + self.sobe + self.segura + self.desce


class Vento:
    """O vento comum aos objetos: 1 em calma, + as rajadas (a cada 20–60 s)."""

    INTERVALO = (20.0, 60.0)

    def __init__(self, rng: random.Random | None = None, primeira: tuple[float, float] = (8.0, 30.0)):
        self.rng = rng or random.Random()
        self.rajadas: list[Rajada] = []
        self._primeira = primeira

    def _garantir(self, t: float) -> None:
        if not self.rajadas:
            self.rajadas.append(self._nova(t + self.rng.uniform(*self._primeira)))
        while self.rajadas[-1].inicio < t + HORIZONTE + 5:
            self.rajadas.append(self._nova(self.rajadas[-1].inicio + self.rng.uniform(*self.INTERVALO)))
        while len(self.rajadas) > 2 and self.rajadas[0].fim < t - 30:
            self.rajadas.pop(0)

    def _nova(self, inicio: float) -> Rajada:
        r = self.rng
        return Rajada(inicio, forca=r.uniform(0.7, 1.0), sobe=r.uniform(1.0, 1.4), segura=r.uniform(1.5, 3.0),
                      desce=r.uniform(1.8, 2.6))

    def forca(self, t: float) -> float:
        """W(t) ≥ 1 (só lê; as rajadas já têm de estar geradas até ``t``)."""
        return 1.0 + sum(r.valor(t) for r in self.rajadas)


def _niveis_brutos(obj: Objeto, vento: Vento, t: float, antes: list[int]) -> list[int]:
    """Níveis com histerese a partir de ``antes`` (sem a restrição da cadeia)."""
    out = []
    for pc, n in zip(obj.pecas, antes, strict=True):
        tt = t - pc.lag
        w = vento.forca(tt - obj.atraso)
        v = pc.ganho * (w * (1 - math.cos(2 * math.pi * tt / obj.periodo + obj.fase)) / 2
                        + (w - 1) * obj.inclinar)
        while n < pc.maximo and v > n + 0.5 + HISTERESE:
            n += 1
        while n > 0 and v < n - 0.5 - HISTERESE:
            n -= 1
        out.append(n)
    return out


def _cadeia(brutos: list[int]) -> tuple[int, ...]:
    """Peças vizinhas a no máximo 1 célula (a primeira, presa ao que não mexe, a no máximo 1)."""
    out, ant = [], 0
    for n in brutos:
        ant = max(ant - 1, min(ant + 1, n))
        out.append(ant)
    return tuple(out)


# ---------------------------------------------------------------- passo fixo (de cenario_particulas)

FPS = 10
PASSO = 1.0 / FPS
MAX_ATRASO = 30  # passos: um salto maior (HUD parado) não é simulado passo a passo


def faixa_passos(ultimo: int | None, mono: float, fps: float = FPS, aquecer_s: float = 0.0,
                 max_atraso: int = MAX_ATRASO) -> tuple[int, int] | None:
    """``(de, alvo)``: os passos a simular (``de + 1 … alvo``) para chegar ao passo de ``mono``.

    ``None`` se ``mono`` ainda está no passo ``ultimo``. Na 1ª vez (``ultimo is None``) simula
    ``aquecer_s`` segundos antes; um atraso maior que ``max_atraso`` passos é cortado."""
    alvo = math.floor(mono * fps + 1e-9)
    if ultimo is not None and alvo <= ultimo:
        return None
    if ultimo is None:
        ultimo = alvo - round(aquecer_s * fps)
    elif alvo - ultimo > max_atraso:
        ultimo = alvo - max_atraso
    return ultimo, alvo


def simular(ultimo: int | None, mono: float, passo: Callable[[], None], fps: float = FPS,
            aquecer_s: float = 0.0, max_atraso: int = MAX_ATRASO) -> int | None:
    """Chama ``passo()`` uma vez por passo até o de ``mono``; devolve o novo último passo
    (``None`` se não andou: ainda está no mesmo)."""
    faixa = faixa_passos(ultimo, mono, fps, aquecer_s, max_atraso)
    if faixa is None:
        return None
    de, alvo = faixa
    for _ in range(de, alvo):
        passo()
    return alvo


def prox_passo(ultimo: int, fps: float = FPS) -> float:
    """Instante (s, no relógio ``mono``) do passo seguinte a ``ultimo``."""
    return (ultimo + 1) / fps


# ---------------------------------------------------------------- lua (novo)

MES_SINODICO = 29.530588853  # dias
LUA_NOVA_REF = datetime(2000, 1, 6, 18, 14, tzinfo=UTC)


def _utc(data: date | datetime) -> datetime:
    if isinstance(data, datetime):
        # sem fuso: a hora local da máquina (como o ``sky.sky_at``)
        return data.astimezone(UTC)
    return datetime(data.year, data.month, data.day, 12, tzinfo=UTC)  # uma data: meio-dia UTC


def fase_lua(data: date | datetime) -> float:
    """Fase da lua em ``[0, 1)``: 0 = nova, 0,25 = quarto crescente, 0,5 = cheia, 0,75 = minguante.

    Lunação média desde a lua nova de referência (erro de até ~0,6 dia contra a lua verdadeira).
    ``date`` conta como meio-dia UTC; ``datetime`` sem fuso, como hora local."""
    dias = (_utc(data) - LUA_NOVA_REF) / timedelta(days=1)
    return (dias % MES_SINODICO) / MES_SINODICO


def degrau_fase(fase: float, n: int = 8) -> int:
    """A fase em ``n`` degraus: 0 = nova, ``n // 2`` = cheia (o degrau mais perto, com volta)."""
    return int(math.floor((fase % 1.0) * n + 0.5)) % n


def fracao_iluminada(fase: float) -> float:
    """Fração do disco iluminada (0 na nova, 1 na cheia)."""
    return (1.0 - math.cos(2.0 * math.pi * fase)) / 2.0


# ---------------------------------------------------------------- arco do sol e da lua (novo)


def arco(t: float, ini: float, fim: float, periodo: float = 24.0) -> tuple[float, float] | None:
    """Onde está o astro no arco entre o nascer ``ini`` e o pôr ``fim`` (horas do dia, por padrão).

    Devolve ``(u, v)``: ``u`` em 0..1 é a fração do caminho (0 no nascer, 1 no pôr) e
    ``v = sin(π u)`` a altura (0 nas pontas, 1 no meio). Se ``fim < ini`` o arco passa pela
    meia-noite (volta em ``periodo``). Fora do arco (abaixo do horizonte): ``None``."""
    dur = (fim - ini) % periodo
    if dur <= 0:
        return None
    d = (t - ini) % periodo
    if d > dur:
        return None
    u = d / dur
    return u, math.sin(math.pi * u)

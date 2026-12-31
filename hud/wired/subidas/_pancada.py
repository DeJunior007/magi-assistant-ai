"""O que as subidas de luta, fps, esporte, party e rdr2 usam em comum: curvas de movimento, giro e escala com
vizinho mais próximo, os quadros dela em sequência e os grãos (faísca, poeira, fumaça).

Nada aqui conhece um gênero. As cores dos grãos vêm sempre da peça (``cores``)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from ..subida_carta import Corpo
from .base import Cena, Ctx, Peca

#: a roda dela: de frente, virando para a esquerda, de costas e de volta (``~`` = espelhado). Não gira o
#: corpo:
#: são os quadros que ela já tem
RODA = (
    ("idle", 0),
    ("virar", 3),
    ("costas2:virar-costas", 7),
    ("costas2:virar-costas", 8),
    ("costas2:virar-costas~", 7),
    ("virar~", 3),
)


# ---------------------------------------------------------------- as curvas


def trecho(t: float, a: float, b: float) -> float:
    """Quanto de ``a`` a ``b`` já passou (0 a 1)."""
    return min(1.0, max(0.0, (t - a) / (b - a)))


def suave(f: float) -> float:
    return f * f * (3 - 2 * f)


def acelera(f: float, p: float = 2.0) -> float:
    return f**p


def freia(f: float, p: float = 2.0) -> float:
    return 1 - (1 - f) ** p


def entre(a: float, b: float, f: float) -> float:
    return a + (b - a) * f


def mola(t: float, freq: float, some: float) -> float:
    """1 em ``t`` = 0, balança a ``freq`` por segundo e morre em ``some`` s."""
    return math.cos(math.tau * freq * t) * math.exp(-4 * t / some) if t >= 0 else 0.0


def parabola(p0: Sequence[float], p1: Sequence[float], topo: float, f: float) -> tuple[float, float]:
    """O pulo de ``p0`` a ``p1`` passando por ``topo`` (y): freia na subida, pende lá em cima, acelera na
    queda."""
    sobe, cai = math.sqrt(max(0.0, p0[1] - topo)), math.sqrt(max(0.0, p1[1] - topo))
    x = entre(p0[0], p1[0], f)
    if sobe + cai == 0:
        return x, topo
    u = f * (sobe + cai) - sobe
    return x, topo + u * u


# ---------------------------------------------------------------- as peças


def girar(px: np.ndarray, graus: float) -> np.ndarray:
    """``px`` girado (sentido do relógio) no meio de um quadrado, com vizinho mais próximo."""
    h, w = px.shape[:2]
    lado = math.ceil(math.hypot(w, h)) | 1
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    y, x = np.mgrid[0:lado, 0:lado] - lado // 2
    fx = np.floor(x * c + y * s + w / 2).astype(int)
    fy = np.floor(-x * s + y * c + h / 2).astype(int)
    dentro = (fx >= 0) & (fx < w) & (fy >= 0) & (fy < h)
    r = np.zeros((lado, lado, 4), np.uint8)
    r[dentro] = px[fy[dentro], fx[dentro]]
    return r


def escalar(px: np.ndarray, sx: float, sy: float | None = None) -> np.ndarray:
    h, w = px.shape[:2]
    nw, nh = max(1, round(w * sx)), max(1, round(h * (sx if sy is None else sy)))
    if (nh, nw) == (h, w):
        return px
    return px[((np.arange(nh) + 0.5) * h / nh).astype(int)][:, ((np.arange(nw) + 0.5) * w / nw).astype(int)]


def justa(px: np.ndarray) -> np.ndarray:
    """Sem as margens vazias."""
    op = px[..., 3] > 0
    ys, xs = np.flatnonzero(op.any(1)), np.flatnonzero(op.any(0))
    return px[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1] if len(ys) else px


def cores(px: np.ndarray, n: int) -> list[tuple[int, int, int]]:
    """``n`` cores da peça, da mais clara à mais escura (a do meio de cada faixa de brilho)."""
    c = px[px[..., 3] > 200][:, :3].astype(int)
    c = c[np.argsort(-(c @ (3, 6, 1)), kind="stable")]
    return [tuple(int(v) for v in c[min(len(c) - 1, int(len(c) * (k + 0.5) / n))]) for k in range(n)]


def no_meio(px: np.ndarray, x: float, y: float, nivel: float = 1.0, frente: bool = True) -> Peca:
    return Peca(px, round(x) - px.shape[1] // 2, round(y) - px.shape[0] // 2, nivel, frente)


@lru_cache(maxsize=32)
def estrela(r: int, claro: tuple[int, int, int], cor: tuple[int, int, int]) -> np.ndarray:
    """O estalo de um golpe: oito pontas de raio ``r``, duas compridas."""
    y, x = np.mgrid[-r : r + 1, -r : r + 1]
    d, a = np.hypot(x, y), np.arctan2(y, x)
    ate = r * (0.3 + 0.7 * np.abs(np.cos(2 * a)) ** 5 + 0.42 * np.abs(np.sin(2 * a)) ** 7)
    out = np.zeros((2 * r + 1, 2 * r + 1, 4), np.uint8)
    out[d <= ate] = (*cor, 255)
    out[d <= ate * 0.62] = (*claro, 255)
    return out


# ---------------------------------------------------------------- os grãos


@dataclass(frozen=True)
class Grao:
    """Um grão: nasce em ``t`` em ``x``, ``y``, anda a ``vx``, ``vy`` (px/s), pesa ``g`` (px/s²), perde
    velocidade em ``freio`` (1/s), e o raio vai de ``r0`` a ``r1`` em ``vida`` s, andando pela ``rampa`` de
    cores (da 2ª em diante; a anterior é o brilho da bolinha). ``risco``: em vez da bolinha, um traço de
    ``risco`` s do caminho dele. ``brasa``: o claro no miolo (fogo), e não em cima (poeira)."""

    t: float
    x: float
    y: float
    vx: float
    vy: float
    vida: float
    r0: float
    r1: float
    rampa: tuple[tuple[int, int, int], ...]
    g: float = 0.0
    freio: float = 0.0
    risco: float = 0.0
    chao: float = 1e9
    brasa: bool = False

    def onde(self, dt: float) -> tuple[float, float]:
        k = (1 - math.exp(-self.freio * dt)) / self.freio if self.freio else dt
        return self.x + self.vx * k, min(self.chao, self.y + self.vy * k + self.g * dt * dt / 2)


@lru_cache(maxsize=128)
def _bola(r: int, brasa: bool) -> tuple[np.ndarray, np.ndarray]:
    """A bolinha de raio ``r`` e o pedaço claro dela."""
    y, x = np.mgrid[-r : r + 1, -r : r + 1]
    d = (r + 0.35) ** 2
    m = x * x + y * y <= d
    dx, dy = (0.0, 0.15) if brasa else (0.3, 0.42)
    return m, m & ((x + r * dx) ** 2 + (y + r * dy) ** 2 <= d * 0.42) if r >= 3 else m & False


def graos(lista: Iterable[Grao], t: float, frente: bool = True) -> list[Peca]:
    """Os grãos vivos em ``t``, numa imagem só (ou nada)."""
    vivos = []
    for g in lista:
        dt = t - g.t
        if not 0 <= dt < g.vida:
            continue
        f = dt / g.vida
        n = 1 + min(len(g.rampa) - 2, int(f * (len(g.rampa) - 1)))
        luz = g.rampa[n - 1]
        if g.risco:
            (x1, y1), (x0, y0) = g.onde(dt), g.onde(max(0.0, dt - g.risco))
            passos = max(1, int(max(abs(x1 - x0), abs(y1 - y0))))
            for k in range(passos + 1):
                vivos.append(
                    (
                        round(entre(x0, x1, k / passos)),
                        round(entre(y0, y1, k / passos)),
                        0,
                        g.rampa[n],
                        luz,
                        False,
                    )
                )
        else:
            r = round(entre(g.r0, g.r1, f))
            if r >= 0:
                x, y = g.onde(dt)
                vivos.append((round(x), round(y), r, g.rampa[n], luz, g.brasa))
    if not vivos:
        return []
    x0, y0 = min(x - r for x, _y, r, *_ in vivos), min(y - r for _x, y, r, *_ in vivos)
    x1, y1 = max(x + r for x, _y, r, *_ in vivos), max(y + r for _x, y, r, *_ in vivos)
    px = np.zeros((y1 - y0 + 1, x1 - x0 + 1, 4), np.uint8)
    # os claros todos por cima: as bolinhas juntas viram uma nuvem só
    for passo in (0, 1):
        for x, y, r, cor, luz, brasa in vivos:
            if r == 0:
                if passo:
                    px[y - y0, x - x0] = (*cor, 255)
                continue
            px[y - r - y0 : y + r + 1 - y0, x - r - x0 : x + r + 1 - x0][_bola(r, brasa)[passo]] = (
                *(luz if passo else cor),
                255,
            )
    return [Peca(px, x0, y0, 1.0, frente)]


def poeira(
    rng: np.random.Generator, t: float, x: float, y: float, rampa, n: int = 14, forca: float = 1.0
) -> list[Grao]:
    """O pouso: a poeira abre rente ao chão para os dois lados e sobe um pouco."""
    out = []
    for k in range(n):
        lado = -1 if k % 2 else 1
        v, alto = float(rng.uniform(30, 250)) * forca, float(rng.uniform(0, 1)) ** 1.6
        out.append(
            Grao(
                t + float(rng.uniform(0, 0.06)),
                x + lado * float(rng.uniform(2, 26)),
                y - 2,
                lado * v * (1 - 0.6 * alto),
                -(8 + 150 * alto) * forca,
                float(rng.uniform(0.35, 0.85)),
                float(rng.uniform(3, 7.5)) * min(1.5, forca),
                -0.6,
                tuple(rampa),
                freio=4.5,
                chao=y,
            )
        )
    return out


def faiscas(
    rng: np.random.Generator,
    t: float,
    x: float,
    y: float,
    rampa,
    n: int = 12,
    v: float = 320.0,
    arco: tuple[float, float] = (0.0, 360.0),
    g: float = 500.0,
) -> list[Grao]:
    """Riscos que saem de um ponto, entre os ângulos de ``arco`` (0 = direita, 90 = baixo)."""
    out = []
    for _ in range(n):
        a, f = math.radians(float(rng.uniform(*arco))), float(rng.uniform(0.45, 1.0))
        out.append(
            Grao(
                t,
                x,
                y,
                math.cos(a) * v * f,
                math.sin(a) * v * f,
                float(rng.uniform(0.22, 0.5)),
                0,
                0,
                tuple(rampa),
                g=g,
                freio=2.0,
                risco=0.035,
            )
        )
    return out


# ---------------------------------------------------------------- ela


class CenaDela(Cena):
    """``Cena`` com os quadros dela guardados (``~`` no fim da tag = espelhado) e o giro das peças em
    cache."""

    def __init__(self, ctx: Ctx, t0: float, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self._corpos: dict[tuple[str, int], Corpo] = {}
        self._giros: dict[tuple, np.ndarray] = {}

    def corpo(self, tag: str, i: int) -> Corpo:
        chave = tag, i
        if chave not in self._corpos:
            c = self.ctx.corpo(tag.removesuffix("~"), i)
            if tag.endswith("~"):
                c = Corpo(c.px[:, ::-1], (c.px.shape[1] - c.ref[0], c.ref[1]))
            self._corpos[chave] = c
        return self._corpos[chave]

    def para_la(self, tag: str) -> str:
        """A tag de lado (ela olha para a esquerda na folha), virada para onde ela vai."""
        return tag if self.ctx.lado < 0 else tag + "~"

    def tocar(self, passos: Sequence[tuple[float, str, int]], t: float) -> Corpo:
        """O quadro de ``passos`` (desde quando, tag, quadro) que vale em ``t``."""
        atual = passos[0]
        for p in passos:
            if t + 1e-6 < p[0]:
                break
            atual = p
        return self.corpo(*atual[1:]) if atual[1] else self.ctx.parada

    def roda(self, voltas: float) -> Corpo:
        """Ela dando a volta no lugar; ``voltas`` = 1 é uma volta inteira, de frente a de frente."""
        n = int(voltas * len(RODA) + 1e-6) % len(RODA)
        tag, i = RODA[n if self.ctx.lado < 0 else -n % len(RODA)]
        return self.ctx.parada if n == 0 else self.corpo(tag, i)

    def girada(self, nome: str, px: np.ndarray, graus: float, passo: int = 15) -> np.ndarray:
        g = round(graus / passo) * passo % 360
        chave = nome, g
        if chave not in self._giros:
            self._giros[chave] = girar(px, g)
        return self._giros[chave]


__all__ = [
    "CenaDela",
    "Grao",
    "acelera",
    "cores",
    "entre",
    "escalar",
    "estrela",
    "faiscas",
    "freia",
    "girar",
    "graos",
    "justa",
    "mola",
    "no_meio",
    "parabola",
    "poeira",
    "suave",
    "trecho",
]

"""O que as subidas de fazenda, sobrevivência, narrativa e aventura têm em comum: a curva do tempo, a peça que
gira e achata (``Recorte``), a atriz (os quadros dela pelo nome) e os grãos soltos (pena, palha, poeira).

Só as peças giram e achatam; ela, nunca. Giro e escala são por vizinho mais próximo, em passos, e ficam
guardados: um quadro novo quase só cola."""

from __future__ import annotations

import math
from collections import OrderedDict

import numpy as np
from PySide6.QtGui import QImage

from .. import acessorio_magia as magia
from ..glitch_areia import Quadro
from ..subida_carta import ALFA, PASSO_S, Corpo
from .base import Cena, Ctx, Peca, arte

GUARDA = 112  # px dos pés dela até passar do guarda-corpo do piso de cima
GRAU = 7.5  # o passo do giro
GUARDADOS = 96

# ---------------------------------------------------------------- o tempo


def preso(f: float) -> float:
    return min(1.0, max(0.0, f))


def parte(t: float, de: float, ate: float) -> float:
    """Quanto de ``de``..``ate`` já passou em ``t`` (0 a 1)."""
    return preso((t - de) / (ate - de))


def suave(f: float) -> float:
    """Acelera e freia."""
    f = preso(f)
    return f * f * (3 - 2 * f)


def freia(f: float, forca: float = 2.0) -> float:
    return 1 - (1 - preso(f)) ** forca


def acelera(f: float, forca: float = 2.0) -> float:
    return preso(f) ** forca


def entre(a: float, b: float, f: float) -> float:
    return a + (b - a) * f


def salto(f: float, alto: float) -> float:
    """A altura de um pulo de ``alto`` px na fração ``f``."""
    f = preso(f)
    return 4 * alto * f * (1 - f)


# ---------------------------------------------------------------- as peças


def recortar(px: np.ndarray, contorno: list[tuple[float, float]]) -> np.ndarray:
    """``px`` só dentro do polígono (cópia, no mesmo tamanho)."""
    h, w = px.shape[:2]
    y, x = np.mgrid[0:h, 0:w] + 0.5
    dentro = np.zeros((h, w), bool)
    for (x0, y0), (x1, y1) in zip(contorno, contorno[1:] + contorno[:1], strict=True):
        if y0 != y1:
            dentro ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    out = px.copy()
    out[~dentro] = 0
    return out


def aparar(px: np.ndarray) -> tuple[np.ndarray, int, int]:
    """Sem as bordas vazias: (imagem, x e y de onde ela começa)."""
    op = px[..., 3] > 0
    if not op.any():
        return px[:0, :0], 0, 0
    ys, xs = np.flatnonzero(op.any(1)), np.flatnonzero(op.any(0))
    return px[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1].copy(), int(xs[0]), int(ys[0])


def contornar(px: np.ndarray, cor: tuple[int, int, int]) -> np.ndarray:
    """1 px de traço em volta (a imagem cresce 1 px de cada lado)."""
    m = np.pad(px, ((1, 1), (1, 1), (0, 0)))
    op = m[..., 3] > 0
    perto = np.zeros_like(op)
    perto[1:] |= op[:-1]
    perto[:-1] |= op[1:]
    perto[:, 1:] |= op[:, :-1]
    perto[:, :-1] |= op[:, 1:]
    m[perto & ~op] = (*cor, 255)
    return m


_feitas: dict[tuple, tuple[list, object]] = {}


def feita(genero: str, nome: str, forma: tuple[int, int], montar):
    """``montar(quadros)`` do enfeite, uma vez só por arte; ``None`` sem ela no PC ou com outra medida (h, w),
    em que os recortes não valem."""
    q = arte(genero, nome)
    if not q or q[0].shape[:2] != forma:
        return None
    chave = genero, nome, montar
    if chave not in _feitas or _feitas[chave][0] is not q:
        _feitas[chave] = q, montar(q)
    return _feitas[chave][1]


class Recorte:
    """Uma peça e o eixo dela (x, y na imagem): gira, achata e espelha em volta dele."""

    def __init__(self, px: np.ndarray, eixo: tuple[float, float]) -> None:
        self.px, self.eixo = px, eixo
        self._prontos: OrderedDict = OrderedDict()

    @classmethod
    def de(cls, px: np.ndarray, eixo: tuple[float, float]) -> Recorte:
        """Aparada; ``eixo`` nas medidas de ``px``."""
        img, x, y = aparar(px)
        return cls(img, (eixo[0] - x, eixo[1] - y))

    def _pronto(self, graus: int, sx: int, sy: int) -> tuple[np.ndarray, int, int]:
        chave = graus, sx, sy
        r = self._prontos.get(chave)
        if r is not None:
            return r
        h, w = self.px.shape[:2]
        ex, ey = self.eixo
        a = math.radians(graus * GRAU)
        c, s, fx, fy = math.cos(a), math.sin(a), sx / 16, sy / 16
        cantos = [((x - ex) * fx, (y - ey) * fy) for x in (0, w) for y in (0, h)]
        xs = [x * c - y * s for x, y in cantos]
        ys = [x * s + y * c for x, y in cantos]
        x0, y0, x1, y1 = math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))
        y, x = np.mgrid[y0 : max(y1, y0 + 1), x0 : max(x1, x0 + 1)] + 0.5
        u = np.floor((x * c + y * s) / fx + ex).astype(int)
        v = np.floor((-x * s + y * c) / fy + ey).astype(int)
        ok = (u >= 0) & (u < w) & (v >= 0) & (v < h)
        out = np.zeros((*x.shape, 4), np.uint8)
        out[ok] = self.px[v[ok], u[ok]]
        r = self._prontos[chave] = out, x0, y0
        if len(self._prontos) > GUARDADOS:
            self._prontos.popitem(last=False)
        return r

    def em(
        self,
        x: float,
        y: float,
        graus: float = 0.0,
        sx: float = 1.0,
        sy: float = 1.0,
        nivel: float = 1.0,
        frente: bool = True,
    ) -> Peca:
        """A peça com o eixo em ``x``, ``y``. ``sx`` negativo espelha (o giro continua no sentido da tela)."""
        px, dx, dy = self._pronto(
            round(graus / GRAU) % round(360 / GRAU), round(sx * 16) or 1, max(1, round(sy * 16))
        )
        return Peca(px, round(x) + dx, round(y) + dy, nivel, frente)


# ---------------------------------------------------------------- a montagem

_PONTOS = np.tile(magia.BAYER, (128, 128))  # o pontilhado de 1024 px: um nível é só comparar
_COR, _FRENTE = np.uint32(0x00FFFFFF), np.uint32(ALFA << 24)  # RGBA lido como um número só (little-endian)


class CenaLeve(Cena):
    """A montagem da ``Cena`` com cada px como um número de 32 bits: o mesmo desenho, em um terço do tempo.
    Faz falta com peça grande (o escuro, a coluna)."""

    def _montar(self, n: int) -> tuple[Quadro, QImage]:
        ps = [p for p in self.pecas(n * PASSO_S) if p.nivel > 0 and p.px.size]
        if not ps:
            return Quadro(QImage(), 0, 0, (0, 0, 1, 1)), QImage()
        x0, y0 = min(p.x for p in ps), min(p.y for p in ps)
        w = max(p.x + p.px.shape[1] for p in ps) - x0
        h = max(p.y + p.px.shape[0] for p in ps) - y0
        corpo, frente = np.zeros((h, w), np.uint32), np.zeros((h, w), np.uint32)
        for p in ps:
            ch, cw = p.px.shape[:2]
            px = np.ascontiguousarray(p.px).view(np.uint32)[..., 0]
            m = px > _COR  # o alfa é o byte de cima
            if p.nivel < 1:
                m &= _PONTOS[:ch, :cw] < round(magia.NIVEIS * p.nivel)
            fatia = slice(p.y - y0, p.y - y0 + ch), slice(p.x - x0, p.x - x0 + cw)
            if p.frente:
                np.copyto(frente[fatia], (px & _COR) | _FRENTE, where=m)
            else:
                np.copyto(corpo[fatia], px, where=m)
        corpo[frente != 0] = 0
        corpo, frente = (a.view(np.uint8).reshape(h, w, 4) for a in (corpo, frente))
        return Quadro(magia._qimage(corpo), x0, y0, (0, 0, w, h)), magia._qimage(frente)


# ---------------------------------------------------------------- ela


class Atriz:
    """Os quadros dela pelo nome da animação; o que a folha não tem vira a pose em que ela está."""

    def __init__(self, ctx: Ctx) -> None:
        self.ctx = ctx
        self._q: dict[tuple[str, int], Corpo] = {}

    def q(self, tag: str, i: int = 0) -> Corpo:
        if not tag:
            return self.ctx.parada
        r = self._q.get((tag, i))
        if r is None:
            try:
                r = self.ctx.corpo(tag, i)
            except (KeyError, IndexError):
                r = self.ctx.parada
            self._q[tag, i] = r
        return r

    def em(self, t: float, cenas: tuple) -> Corpo:
        """``cenas``: (desde quando, tag, quadros, s de cada um), em ordem; o último quadro de cada segura."""
        agora = next((c for c in reversed(cenas) if t >= c[0]), cenas[0])
        de, tag, quadros, passo = agora
        return self.q(tag, quadros[min(len(quadros) - 1, max(0, int((t - de) / passo + 1e-6)))])


def topo(c: Corpo, largo: int = 40) -> int:
    """Quantos px dos pés ao alto da cabeça (a primeira linha com ``largo`` px: fio solto não conta)."""
    n = (c.px[..., 3] > 0).sum(1)
    linhas = np.flatnonzero(n >= min(largo, int(n.max()) or 1))
    return c.ref[1] - int(linhas[0]) if len(linhas) else 0


# ---------------------------------------------------------------- os grãos


class Graos:
    """Grãos soltos: cada um nasce em ``t0``, anda, cai e some no pontilhado. ``formas``: as imagens (de uns
    poucos px); ``vai``: quanto cada um balança de lado caindo (a pena);
    ``cheio``: o pontilhado de cada um (a poeira é rala); em ``fim``, nenhum fica."""

    def __init__(self, formas: list[np.ndarray], cheio: float = 1.0, fim: float = math.inf) -> None:
        self.formas, self.cheio, self.fim = formas, cheio, fim
        self._g: list[tuple] = []

    def soltar(
        self,
        rng: np.random.Generator,
        n: int,
        t0: float,
        x: tuple[float, float],
        y: tuple[float, float],
        vx: tuple[float, float],
        vy: tuple[float, float],
        vida: tuple[float, float],
        g: float = 0.0,
        dura: float = 0.0,
        vai: float = 0.0,
        chao: float | None = None,
        frente: bool = True,
    ) -> None:
        def u(p: float, q: float) -> float:
            return p + (q - p) * rng.random()

        for _ in range(n):
            nasce = t0 + dura * rng.random()
            dela = min(u(*vida), self.fim - nasce)
            if dela > 0:
                forma = int(rng.integers(len(self.formas)))
                self._g.append(
                    (nasce, u(*x), u(*y), u(*vx), u(*vy), dela, g, vai, u(0, 6.3), chao, frente, forma)
                )

    def pecas(self, t: float) -> list[Peca]:
        out, cheio = [], self.cheio
        for t0, x, y, vx, vy, vida, g, vai, fase, chao, frente, i in self._g:
            d = t - t0
            if not 0 <= d < vida:
                continue
            px = self.formas[i]
            yy = y + vy * d + g * d * d / 2
            if chao is not None:
                yy = min(yy, chao)
            xx = x + vx * (1 - math.exp(-2.2 * d)) / 2.2 + vai * math.sin(fase + 5 * d)
            if vai and math.sin(fase + 5 * d) < 0:
                px = px[:, ::-1]
            f = d / vida
            out.append(
                Peca(
                    px,
                    round(xx) - px.shape[1] // 2,
                    round(yy) - px.shape[0] // 2,
                    cheio * (1.0 if f < 0.6 else (1 - f) / 0.4),
                    frente,
                )
            )
        return out


def grao(cor, lado: int = 2) -> np.ndarray:
    """Um quadradinho de ``lado`` px na cor da peça, sem os cantos se for grande."""
    px = np.zeros((lado, lado, 4), np.uint8)
    px[...] = (*(int(c) for c in cor[:3]), 255)
    if lado > 3:
        px[0, 0] = px[0, -1] = px[-1, 0] = px[-1, -1] = 0
    return px


def fofo(cor, raio: int) -> np.ndarray:
    """Um tufo de poeira: um disco de ``raio`` px, mais claro em cima."""
    y, x = np.mgrid[-raio : raio + 1, -raio : raio + 1]
    px = np.zeros((*x.shape, 4), np.uint8)
    dentro = x * x + y * y <= raio * raio + 1
    px[dentro] = (*(int(c) for c in cor[:3]), 255)
    escuro = dentro & (y > raio // 3)
    px[escuro, :3] = (px[escuro, :3] * 0.82).astype(np.uint8)
    return px


def cores(px: np.ndarray, n: int = 6, claras: bool = True) -> list[tuple[int, int, int]]:
    """``n`` cores da própria peça, das mais claras (ou das mais escuras) às do meio."""
    c = px[px[..., 3] > 0][:, :3]
    if not len(c):
        return [(128, 128, 128)] * n
    c = c[np.argsort(c.astype(int).sum(1), kind="stable")]
    f = np.linspace(0.97, 0.6, n) if claras else np.linspace(0.05, 0.4, n)
    return [tuple(int(v) for v in c[int(i * (len(c) - 1))]) for i in f]


__all__ = [
    "GUARDA",
    "Atriz",
    "CenaLeve",
    "Graos",
    "Recorte",
    "acelera",
    "aparar",
    "contornar",
    "cores",
    "entre",
    "feita",
    "fofo",
    "freia",
    "grao",
    "parte",
    "preso",
    "recortar",
    "salto",
    "suave",
    "topo",
]

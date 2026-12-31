"""As ferramentas das subidas de magia (jrpg, rpg, witcher, sonserina, lego): recortar, girar e escalar uma
peça com vizinho mais próximo, faísca, poeira e as curvas de movimento. Nada aqui desenha arte: as cores e
as formas saem da peça.

Tudo em px do quadro dela, com o y para baixo."""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Callable, Iterable

import numpy as np

from .. import acessorio_magia as magia
from ..subida_carta import Corpo
from .base import Cena, Ctx, Peca

GRAUS = 15  # o giro anda de 15 em 15: menos quadros guardados, e o pixel não treme
_FIGS_MAX = 64

# ---------------------------------------------------------------- as curvas (0..1 → 0..1)


def preso(f: float) -> float:
    return min(1.0, max(0.0, f))


def fase(t: float, a: float, b: float) -> float:
    """Quanto da janela ``a``..``b`` já passou, preso em 0..1."""
    return preso((t - a) / (b - a)) if b > a else float(t >= b)


def freia(f: float) -> float:
    return 1 - (1 - f) ** 3


def acelera(f: float) -> float:
    return f * f


def macio(f: float) -> float:
    return f * f * (3 - 2 * f)


def mola(f: float, passa: float = 1.9) -> float:
    """Chega passando um pouco do ponto e volta."""
    g = f - 1
    return 1 + (passa + 1) * g**3 + passa * g * g


def entre(a, b, f: float) -> tuple[float, float]:
    return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f


def arco(a, b, alto: float, f: float) -> tuple[float, float]:
    """De ``a`` a ``b`` numa parábola que passa ``alto`` px acima do mais alto dos dois."""
    topo = min(a[1], b[1]) - alto
    s0, s1 = math.sqrt(max(0.0, a[1] - topo)), math.sqrt(max(0.0, b[1] - topo))
    u = -s0 + (s0 + s1) * f  # a queda livre: o tempo de cada lado é o da altura dele
    return a[0] + (b[0] - a[0]) * f, topo + u * u


# ---------------------------------------------------------------- as peças


def poligono(px: np.ndarray, pontos: Iterable[tuple[float, float]]) -> np.ndarray:
    """A cópia de ``px`` só com o que está dentro do polígono, já aparada."""
    h, w = px.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] + 0.5
    dentro = np.zeros((h, w), bool)
    p = list(pontos)
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1], strict=True):
        if y0 != y1:
            cruza = (yy < y0) != (yy < y1)
            dentro ^= cruza & (xx < x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
    return aparar(px, dentro)


def aparar(px: np.ndarray, mascara: np.ndarray | None = None) -> np.ndarray:
    """A cópia só com a ``mascara``, sem as bordas vazias (0×0 = não sobrou nada)."""
    out = px.copy()
    if mascara is not None:
        out[~mascara] = 0
    op = out[..., 3] > 0
    if not op.any():
        return np.zeros((0, 0, 4), np.uint8)
    ys, xs = np.flatnonzero(op.any(1)), np.flatnonzero(op.any(0))
    return out[ys[0] : ys[-1] + 1, xs[0] : xs[-1] + 1]


def cores(px: np.ndarray, n: int = 4) -> list[tuple[int, int, int]]:
    """``n`` cores da peça, da mais escura à mais clara."""
    c = px[px[..., 3] > 0][:, :3].astype(int)
    if not len(c):
        return [(255, 255, 255)] * n
    c = c[np.argsort(c.sum(1), kind="stable")]
    return [tuple(int(v) for v in c[min(len(c) - 1, round((k + 0.5) / n * len(c)))]) for k in range(n)]


class Fig:
    """Uma peça que gira e escala, guardando o que já fez. ``em`` a põe na tela pelo meio (ou pelo pé)."""

    def __init__(self, px: np.ndarray, fino: int = 24) -> None:
        self.px, self.fino = px, fino  # ``fino``: em quantos passos o tamanho anda
        self._feitas: OrderedDict = OrderedDict()

    @property
    def w(self) -> int:
        return self.px.shape[1]

    @property
    def h(self) -> int:
        return self.px.shape[0]

    def feita(self, graus: float = 0.0, sx: float = 1.0, sy: float = 1.0) -> np.ndarray:
        """Girada e depois escalada (``sx`` < 0 espelha)."""
        n = self.fino
        chave = round(graus / GRAUS) % (360 // GRAUS), round(sx * n) or 1, max(1, round(sy * n))
        if chave == (0, n, n):
            return self.px
        r = self._feitas.get(chave)
        if r is None:
            a, ex, ey = math.radians(chave[0] * GRAUS), chave[1] / n, chave[2] / n
            c, s = math.cos(a), math.sin(a)
            w = max(1, round((abs(self.w * c) + abs(self.h * s)) * abs(ex)))
            h = max(1, round((abs(self.w * s) + abs(self.h * c)) * ey))
            x = (np.arange(w, dtype=np.float32) + 0.5 - w / 2) / ex
            y = ((np.arange(h, dtype=np.float32) + 0.5 - h / 2) / ey)[:, None]
            fx = np.floor(x * c + y * s + self.w / 2).astype(np.int32)
            fy = np.floor(-x * s + y * c + self.h / 2).astype(np.int32)
            ok = (fx >= 0) & (fx < self.w) & (fy >= 0) & (fy < self.h)
            r = np.zeros((h, w, 4), np.uint8)
            r[ok] = self.px[fy[ok], fx[ok]]
            self._feitas[chave] = r
            if len(self._feitas) > _FIGS_MAX:
                self._feitas.popitem(last=False)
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
        pe: bool = False,
    ) -> Peca:
        p = self.feita(graus, sx, sy)
        h, w = p.shape[:2]
        return Peca(p, round(x - w / 2), round(y - h if pe else y - h / 2), preso(nivel), frente)


def cacos(px: np.ndarray, n: int, rng: np.random.Generator) -> list[tuple[np.ndarray, float, float]]:
    """A peça partida em ``n`` pedaços: (pedaço, x e y do meio dele a partir do meio da peça)."""
    h, w = px.shape[:2]
    op = px[::3, ::3, 3] > 0
    ys, xs = np.nonzero(op)
    if not len(ys):
        return []
    s = rng.choice(len(ys), min(n, len(ys)), replace=False)
    yy, xx = np.arange(op.shape[0])[:, None], np.arange(op.shape[1])
    dono = np.argmin(np.stack([(yy - ys[k]) ** 2 + (xx - xs[k]) ** 2 for k in s]), 0)
    dono = dono.repeat(3, 0).repeat(3, 1)[:h, :w]
    dono[px[..., 3] == 0] = -1
    out = []
    for k in range(len(s)):
        m = dono == k
        if not m.any():
            continue
        yk, xk = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0))
        corte = slice(yk[0], yk[-1] + 1), slice(xk[0], xk[-1] + 1)
        p = px[corte].copy()
        p[~m[corte]] = 0
        out.append((p, (xk[0] + xk[-1] + 1 - w) / 2, (yk[0] + yk[-1] + 1 - h) / 2))
    return out


_guardadas: OrderedDict = OrderedDict()


def guardado(chave: str, folha, fazer: Callable):
    """O que ``fazer`` tirou desta ``folha`` (a lista da ``base.arte``), refeito só se o arquivo mudou."""
    tem = _guardadas.get(chave)
    if tem is None or tem[0] is not folha:
        tem = _guardadas[chave] = folha, fazer(folha)
        while len(_guardadas) > 8:
            _guardadas.popitem(last=False)
    return tem[1]


# ---------------------------------------------------------------- faísca e poeira


def pontos(lista: Iterable[tuple], frente: bool = True) -> list[Peca]:
    """Faíscas ``(x, y, cor, tamanho)``; as de 3 px ou mais são uma cruz. Uma peça só, ou nenhuma."""
    ps = [(round(x), round(y), c, int(n)) for x, y, c, n in lista if n >= 1]
    if not ps:
        return []
    x0, y0 = min(p[0] - p[3] for p in ps), min(p[1] - p[3] for p in ps)
    w, h = max(p[0] + p[3] for p in ps) - x0 + 1, max(p[1] + p[3] for p in ps) - y0 + 1
    px = np.zeros((h, w, 4), np.uint8)
    for x, y, c, n in ps:
        x, y = x - x0, y - y0
        if n < 3:
            px[y : y + n, x : x + n] = (*c, 255)
        else:
            r = n // 2
            px[y - r : y + r + 1, x] = px[y, x - r : x + r + 1] = (*c, 255)
    return [Peca(px, x0, y0, 1.0, frente)]


def estouro(
    x: float, y: float, f: float, sorte: np.ndarray, cs: list, raio: float, cai: float = 0.0
) -> list[tuple]:
    """Faíscas que saem de ``x``, ``y`` e freiam. ``sorte``: linhas (ângulo 0..1, força, tamanho) em 0..1."""
    if not 0 <= f < 1:
        return []
    g = freia(f)
    out = []
    for k, (a, v, n) in enumerate(sorte):
        r = raio * (0.35 + 0.65 * v) * g
        tam = round((3 + 6 * n) * (1 - f * f))
        out.append(
            (
                x + r * math.cos(a * math.tau),
                y + r * math.sin(a * math.tau) + cai * f * f,
                cs[k % len(cs)],
                tam,
            )
        )
    return out


def _bola(r: int, cor) -> np.ndarray:
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    px = np.zeros((2 * r + 1, 2 * r + 1, 4), np.uint8)
    px[yy * yy + xx * xx <= r * r + r // 2] = (*cor, 255)
    return px


def poeira(
    x: float, y: float, f: float, sorte: np.ndarray, cs: list, largura: float, frente: bool = True
) -> list[Peca]:
    """A poeira do pouso: tufos rentes ao chão, para os dois lados."""
    if not 0 <= f < 1:
        return []
    g, out = freia(f), []
    for k, (a, v, n) in enumerate(sorte):
        r = round((3 + 5 * n) * (1 - 0.6 * f))
        dx = (1 if k % 2 else -1) * (0.25 + 0.75 * a) * largura * g
        p = _bola(r, cs[k % len(cs)])
        out.append(Peca(p, round(x + dx) - r, round(y - r - (3 + 12 * v) * g) - r + 2, 0.8 * (1 - f), frente))
    return out


def coluna(
    x: float, y0: float, y1: float, faixas: Iterable[tuple[float, tuple, float]], frente: bool = True
) -> list[Peca]:
    """Uma coluna de luz pontilhada: ``faixas`` (largura, cor, nível), a de fora primeiro. O pontilhado fica
    preso à
    tela, não à coluna: ela anda e ele não pisca."""
    faixas = [f for f in faixas if f[0] >= 1 and f[2] > 0]
    if not faixas or y1 - y0 < 1:
        return []
    larg = max(f[0] for f in faixas)
    ex, ey = round(x - larg / 2), round(y0)
    xs = np.arange(ex, round(x + larg / 2))
    cor, nivel = np.zeros((len(xs), 4), np.uint8), np.zeros(len(xs))
    for w, c, n in faixas:
        m = np.abs(xs + 0.5 - x) <= w / 2
        cor[m], nivel[m] = (*c, 255), n
    grade = magia.BAYER[np.arange(magia.LADO) + ey % magia.LADO - magia.LADO][:, xs % magia.LADO]
    bloco = cor[None] * (grade < nivel * magia.NIVEIS)[..., None]
    h = round(y1) - ey
    px = np.tile(bloco, (h // magia.LADO + 1, 1, 1))[:h].astype(np.uint8)
    return [Peca(px, ex, ey, 1.0, frente)]


# ---------------------------------------------------------------- ela


def sola(c: Corpo) -> int:
    """Quantos px a sola dela está acima do chão do quadro (no pulo, ela já sai do chão no próprio
    desenho)."""
    return c.ref[1] - int(np.flatnonzero((c.px[..., 3] > 0).any(1))[-1]) - 1


def virado(c: Corpo) -> Corpo:
    return Corpo(c.px[:, ::-1], (c.px.shape[1] - 1 - c.ref[0], c.ref[1]))


class Ato(Cena):
    """A ``Cena`` com os quadros dela guardados e virados para onde ela vai."""

    def __init__(self, ctx: Ctx, t0: float, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self._corpos: dict = {}

    def pose(self, tag: str, i: int = 0, lado: int = -1) -> Corpo:
        """O quadro ``i`` de ``tag`` (sem ele, como ela está). ``lado``: as folhas olham para a esquerda
        (-1)."""
        chave = tag, i, lado
        c = self._corpos.get(chave)
        if c is None:
            try:
                try:
                    c = self.ctx.corpo(tag + "~" if lado > 0 else tag, i)
                except KeyError:
                    c = self.ctx.corpo(tag, i)
                    c = virado(c) if lado > 0 else c
            except (KeyError, IndexError):
                c = self.ctx.parada
            self._corpos[chave] = c
        return c

    def anda(self, tag: str, f: float, de: int, ate: int, lado: int = -1) -> Corpo:
        """O quadro de ``tag`` em ``f`` (0..1), de ``de`` a ``ate``."""
        n = int(preso(f) * (abs(ate - de) + 1))
        return self.pose(tag, de + (1 if ate >= de else -1) * min(n, abs(ate - de)), lado)

    @staticmethod
    def corte(
        p: Peca,
        *,
        y0: float | None = None,
        y1: float | None = None,
        x0: float | None = None,
        x1: float | None = None,
    ) -> Peca:
        """Só o que fica dentro da janela (px do quadro)."""
        h, w = p.px.shape[:2]
        a, b = (
            max(0, round(y0) - p.y) if y0 is not None else 0,
            min(h, round(y1) - p.y) if y1 is not None else h,
        )
        c, d = (
            max(0, round(x0) - p.x) if x0 is not None else 0,
            min(w, round(x1) - p.x) if x1 is not None else w,
        )
        return Peca(p.px[a : max(a, b), c : max(c, d)], p.x + c, p.y + a, p.nivel, p.frente)


#: a mão dela, dos pés, com a coisa entre os dedos e aberta (``terreno:jogar-carta``, olhando para a esquerda)
DEDOS, PALMA = (-40, -152), (-47, -136)
JOGAR = "terreno:jogar-carta"


def gesto_de_jogar(ato: Ato, t: float, solta: float, lado: int) -> tuple[Corpo, tuple[int, int] | None]:
    """Ela pega algo entre os dedos e abre a mão em ``solta``: (o quadro, onde a coisa está, dos pés)."""
    n = 11 if lado < 0 else 14  # a folha espelhada tem a volta do rosto a mais
    x, y = PALMA if t >= solta else DEDOS
    mao = -x if lado > 0 else x, y
    if t >= solta:
        return ato.pose(JOGAR, n - 1, lado), mao
    i = min(n - 2, int(fase(t, 0.0, solta * 0.72) * (n - 1)))
    return ato.pose(JOGAR, i, lado), mao if i >= n - 5 else None

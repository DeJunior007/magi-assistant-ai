"""JRPG: o ponto de save. Subindo, ela reza, o cristal desce, fecha nela e se parte; os cacos sobem em
espiral e viram o cristal lá em cima. Descendo, ele é o elevador, e o pintinho pega carona no topo.

As peças: ``jrpg/cristal-de-save`` (o cristal, sem o pedestal) e ``jrpg/pintinho-e-cachecol`` (só o
pintinho)."""

from __future__ import annotations

import math

import numpy as np

from ._oficina import (
    Ato,
    Fig,
    acelera,
    aparar,
    cacos,
    cores,
    entre,
    estouro,
    fase,
    freia,
    guardado,
    macio,
    mola,
    poeira,
    poligono,
    pontos,
)
from .base import Cena, Ctx, Peca, arte

TAM = (125, 223)
PEDESTAL = 160  # daqui para baixo é a pedra
CHEIO = (2.6, 2.1)  # o cristal que cabe ela dentro
MEIO = 154  # px do chão ao meio do cristal: a ponta de baixo encosta no piso
FLUTUA = 26  # dentro dele ela fica no ar
TAM_AVE = (164, 143)
AVE = (
    (100, 8),
    (124, 8),
    (128, 22),
    (142, 27),
    (152, 44),
    (162, 60),
    (161, 72),
    (152, 78),
    (149, 82),
    (143, 90),
    (144, 97),
    (131, 97),
    (129, 93),
    (115, 93),
    (114, 98),
    (100, 98),
    (99, 92),
    (90, 86),
    (84, 79),
    (71, 72),
    (71, 60),
    (84, 48),
    (92, 32),
    (103, 22),
)
AVE_ESCALA = 0.55
N_CACOS = 26
REZA = "happy"  # as mãos juntas, de olho fechado


def _recortes(folha):
    px = folha[0].copy()
    px[PEDESTAL:] = 0
    px = aparar(px)
    if not px.size:
        return None
    luz = px[..., :3].astype(int).sum(2)
    op = px[..., 3] > 0
    miolo = op.copy()
    risco = np.zeros(op.shape, bool)  # as quinas das facetas: mais claras do que o que está dos dois lados
    for dy, dx in ((2, 0), (0, 2), (2, 2), (2, -2)):
        v = [np.roll(x, s, (0, 1)) for x in (luz, op) for s in ((dy, dx), (-dy, -dx))]
        miolo &= v[2] & v[3]
        risco |= (luz > v[0] + 30) & (luz > v[1] + 30)
    casca = px.copy()
    casca[miolo & ~risco] = 0
    grande = Fig(px).feita(0, *CHEIO)
    return (
        Fig(px),
        Fig(grande),
        Fig(Fig(casca).feita(0, *CHEIO)),
        cores(px, 5)[1:],
        cacos(grande, N_CACOS, np.random.default_rng(7)),
    )


def _ave(folha):
    return [Fig(poligono(q, AVE)) for q in folha]


class _Save(Ato):
    usa = ("cristal-de-save",)

    def __init__(self, ctx: Ctx, t0: float, recortes, ave, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.pequeno, self.grande, self.casca, self.cores, pedacos = recortes
        self.ave = ave
        r = ctx.rng
        self.cacos = [(Fig(p, 10), x, y) for p, x, y in pedacos]
        self.sorte = r.random((len(self.cacos), 4))
        self.brilho = r.random((18, 3))
        self.po = r.random((9, 3))
        self.sobe = r.random((16, 3))

    def cristal(self, pe, largura: float, vidro: float, sy: float = 1.0, cresce: float = 1.0) -> list[Peca]:
        """O cristal em volta dela. ``vidro``: 0 = maciço, 1 = dá para ver dentro."""
        x, y = pe[0], pe[1] - MEIO * sy
        out = [self.grande.em(x, y, 0, largura * cresce, sy * cresce, 1 - 0.75 * vidro)]
        if vidro > 0:
            out.append(self.casca.em(x, y, 0, largura * cresce, sy * cresce))
        return out

    def fagulhas(self, a, b, t: float, ini: float, fim: float, sobe: float = 60) -> list[Peca]:
        """O rastro no caminho: cada uma nasce quando o cristal passa e sobe devagar."""
        ps = []
        for k, (dx, q, n) in enumerate(self.sobe):
            f = (t - ini - (fim - ini) * macio(q)) / 0.6
            if 0 <= f < 1:
                x, y = entre(a, b, q)
                ps.append(
                    (x + (dx - 0.5) * 130, y - 40 - sobe * f, self.cores[k % 4], round((3 + 5 * n) * (1 - f)))
                )
        return pontos(ps)


class Subida(_Save):
    CHEGA, FECHA, CHEIO, PARTE, JUNTA, ABRE = 0.68, 0.95, 1.22, 1.6, 2.6, 3.0

    def __init__(self, ctx, t0, recortes, ave) -> None:
        super().__init__(ctx, t0, recortes, ave, duracao=4.0, entra=2.75, some=1.55, volta_ate=0.95)

    def _cacos(self, t: float) -> list[Peca]:
        """Os cacos estouram, param no ar e sobem em espiral até o lugar deles no cristal de lá."""
        (ax, ay), (bx, by), out = self.ctx.a, self.ctx.b, []
        for (fig, dx, dy), (s0, s1, s2, _s) in zip(self.cacos, self.sorte, strict=True):
            sai = self.PARTE + 0.02 + 0.3 * (0.5 - dy / self.grande.h) + 0.1 * s0
            f = macio(fase(t, sai, sai + 0.56))
            estoura = freia(fase(t, self.PARTE, self.PARTE + 0.2)) * (1 - fase(f, 0.75, 1.0))
            raio = 1 + (0.35 + 0.5 * s1) * estoura
            volta = math.tau * f * (1 if s2 > 0.5 else -1)
            x, y = entre((ax, ay - MEIO), (bx, by - MEIO), f)
            meio = math.sin(math.pi * f)
            x += dx * raio * math.cos(volta) + 78 * meio * math.sin(volta + s0 * 6)
            y += dy * raio * (1 - 0.35 * meio)
            out.append(fig.em(x, y, 360 * f * (1 if s1 > 0.5 else -1), 1 - 0.2 * meio, 1 - 0.2 * meio))
        return out

    def pecas(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.PARTE:
            out = []
            pes = (a[0], a[1] - FLUTUA * macio(fase(t, self.FECHA, self.CHEIO)))
            if t < self.CHEIO + 0.2:
                c = self.ctx.parada if t < 0.08 else self.anda(REZA, fase(t, 0.08, 0.6), 0, 5)
                out.append(self.ela(c, pes))
            alto = a[1] - 340
            if t < self.FECHA:  # desce do céu girando, para em cima dela e toma impulso
                y = (
                    alto
                    - 210 * (1 - freia(fase(t, 0.1, self.CHEGA)))
                    - 16 * math.sin(math.pi * fase(t, self.CHEGA, self.FECHA))
                )
                gira = 0.35 + 0.65 * abs(math.cos(t * 7.5))
                out.append(self.pequeno.em(a[0], y, 0, gira, 1, fase(t, 0.1, 0.3)))
                out += self.fagulhas((a[0], alto - 160), (a[0], alto + 60), t, 0.2, self.CHEGA, -10)
            else:
                f = fase(t, self.FECHA, self.CHEIO)
                cresce = 0.42 + 0.58 * mola(f)
                gira = 1.0 if f < 1 else 0.3 + 0.7 * abs(math.cos((t - self.CHEIO) * 13))
                centro = entre((a[0], alto + MEIO), a, min(1.0, acelera(f) * 1.15))
                out += self.cristal(centro, gira, 1 - fase(t, self.CHEIO, self.CHEIO + 0.12), 1.0, cresce)
                out += pontos(
                    estouro(a[0], a[1] - MEIO, (t - self.CHEIO + 0.05) / 0.4, self.brilho, self.cores, 170)
                )
            return out
        if t < self.JUNTA:
            return [
                *self._cacos(t),
                *self.fagulhas(a, b, t, self.PARTE + 0.1, self.JUNTA - 0.3),
                *pontos(
                    estouro(a[0], a[1] - MEIO, (t - self.PARTE) / 0.45, self.brilho, self.cores, 190, 30)
                ),
            ]
        c = self.ctx.parada
        if t < self.ABRE + 0.05:
            c = self.pose(REZA, 5)
        elif t < 3.85:
            c = self.anda("pulinho", fase(t, self.ABRE + 0.05, 3.85), 3, 17)
        cai = FLUTUA * (1 - acelera(fase(t, self.ABRE, self.ABRE + 0.14)))
        out = [self.ela(c, (b[0], b[1] - cai))] if t >= self.JUNTA + 0.1 else []
        if t < self.ABRE:
            pulsa = 1 + 0.08 * math.sin(math.pi * fase(t, self.JUNTA, self.JUNTA + 0.12))
            return out + self.cristal(b, 1.0, fase(t, self.JUNTA + 0.1, self.JUNTA + 0.25), 1.0, pulsa)
        for (fig, dx, dy), (s0, s1, _s, _z) in zip(self.cacos, self.sorte, strict=True):  # abre como uma flor
            f = (t - self.ABRE) / (0.45 + 0.3 * s0)
            if f < 1:
                g = freia(f)
                out.append(
                    fig.em(
                        b[0] + dx * (1 + 1.3 * g),
                        b[1] - MEIO + dy * (1 + 0.6 * g) + 90 * f * f,
                        300 * f * s1,
                        1 - 0.6 * f,
                        1 - 0.6 * f,
                        1.3 * (1 - f),
                    )
                )
        return out + pontos(
            estouro(b[0], b[1] - MEIO, (t - self.ABRE) / 0.7, self.brilho, self.cores, 180, 40)
        )


class Descida(_Save):
    leva = ("pintinho-e-cachecol",)
    CHEIO, AVE, DESCE, CHAO, PARTE = 0.7, 1.0, 1.15, 2.45, 2.65

    def __init__(self, ctx, t0, recortes, ave) -> None:
        super().__init__(ctx, t0, recortes, ave, duracao=4.3, entra=2.45, some=1.15, volta_ate=0.7)

    def _ave(self, t: float) -> list[Peca]:
        """O pintinho cai no topo, desce de carona, despenca na cabeça dela e sai pulando."""
        a, b = self.ctx.a, self.ctx.b
        if t < self.CHEIO or not self.ave:
            return []
        e, sx, sy, lado, nivel = AVE_ESCALA, 1.0, 1.0, self.ctx.lado, 1.0
        topo = 2 * MEIO - 1
        if t < self.AVE:
            f = acelera(fase(t, self.CHEIO, self.AVE))
            x, y = a[0], a[1] - topo - 230 * (1 - f)
            sx, sy = 0.88, 1.14
        elif t < self.PARTE:
            pe = self._pe(t)
            x, y = pe[0], pe[1] - topo
            amassa = 0.35 * math.exp(-7 * (t - self.AVE)) * math.cos(22 * (t - self.AVE))
            if t > self.CHAO:
                amassa = 0.3 * math.exp(-9 * (t - self.CHAO))
            sx, sy = 1 + amassa, 1 - amassa
        else:  # perdeu o chão: um instante parado, cai na cabeça, e dois pulos para fora
            cabeca, u = 219, t - self.PARTE
            if u < 0.42:
                f = acelera(fase(u, 0.16, 0.42))
                x, y = b[0], b[1] - topo + (topo - cabeca) * f
            elif u < 0.95:
                x, y = b[0], b[1] - cabeca
                amassa = 0.4 * math.exp(-6 * (u - 0.42)) * math.cos(20 * (u - 0.42))
                sx, sy = 1 + amassa, 1 - amassa
            else:
                f = fase(u, 0.95, 1.32)
                g = fase(u, 1.32, 1.6)
                x = b[0] - self.ctx.lado * (92 * f + 46 * g)
                y = (
                    b[1] - cabeca * (1 - f * f) - 46 * math.sin(math.pi * f)
                    if f < 1
                    else b[1] - 30 * math.sin(math.pi * g)
                )
                lado = -self.ctx.lado
                nivel = 1 - fase(u, 1.42, 1.6)
        bate = self.ave[int(t * 12) % min(10, len(self.ave))]
        return (
            [bate.em(x, y, 0, e * sx * (1 if lado > 0 else -1), e * sy, nivel, pe=True)] if nivel > 0 else []
        )

    def _pe(self, t: float) -> tuple[float, float]:
        f = macio(fase(t, self.DESCE, self.CHAO))
        x, y = entre(self.ctx.a, self.ctx.b, f)
        return x, y - 12 * math.sin(math.pi * fase(t, self.AVE + 0.05, self.DESCE + 0.12))

    def pecas(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        pe = self._pe(t)
        if t < self.PARTE + 0.4:
            c = self.ctx.parada if t < 0.08 else self.anda(REZA, fase(t, 0.08, 0.5), 0, 5)
        elif t < 3.75:
            c = self.anda("expr2:surpresa", fase(t, self.PARTE + 0.4, 3.75), 5, 18)
        else:
            c = self.ctx.parada
        no_ar = self.AVE < t < self.CHAO
        no_vidro = macio(fase(t, 0.35, self.CHEIO)) * (1 - acelera(fase(t, self.PARTE, self.PARTE + 0.14)))
        out = [self.ela(c, (pe[0], pe[1] - FLUTUA * no_vidro), frente=no_ar)]
        if 0.25 <= t < self.PARTE:
            f = fase(t, 0.25, self.CHEIO)
            bate = 0.07 * math.exp(-8 * (t - self.CHAO)) if t > self.CHAO else 0.0
            sy = 1 - bate
            cresce = 0.1 + 0.9 * mola(f)
            x, y = pe[0], pe[1] - MEIO * sy
            for fig, nivel in ((self.grande, 1 - 0.75 * f), (self.casca, 1.0)):
                out.append(fig.em(x, y, 0, (1 + bate) * cresce, sy * cresce, nivel))
        if t < self.DESCE:
            out += pontos(estouro(a[0], a[1] - MEIO, (t - 0.55) / 0.5, self.brilho, self.cores, 170))
        out += self.fagulhas((a[0], a[1] - 120), (b[0], b[1] - 120), t, self.DESCE + 0.1, self.CHAO, 90)
        out += poeira(b[0], b[1], (t - self.CHAO) / 0.5, self.po, self.cores[1:], 120)
        if t >= self.PARTE:
            for (fig, dx, dy), (s0, s1, s2, _z) in zip(self.cacos, self.sorte, strict=True):
                f = (t - self.PARTE) / (0.5 + 0.25 * s0)
                if f < 1:
                    x = b[0] + dx * (1 + 1.1 * freia(f))
                    y = min(b[1] - 6, b[1] - MEIO + dy - 40 * s2 * math.sin(math.pi * f) + 260 * f * f)
                    out.append(
                        fig.em(x, y, 260 * f * (s1 - 0.5) * 2, 1 - 0.55 * f, 1 - 0.55 * f, 1.4 * (1 - f))
                    )
            out += pontos(
                estouro(b[0], b[1] - MEIO, (t - self.PARTE) / 0.5, self.brilho, self.cores, 170, 40)
            )
        return out + self._ave(t)


def criar(ctx: Ctx, t0: float) -> Cena | None:
    folha = arte("jrpg", "cristal-de-save")
    if not folha or folha[0].shape[1::-1] != TAM:
        return None
    r = guardado("jrpg-cristal", folha, _recortes)
    if r is None:
        return None
    ave = arte("jrpg", "pintinho-e-cachecol")
    ave = guardado("jrpg-ave", ave, _ave) if ave and ave[0].shape[1::-1] == TAM_AVE else None
    return (Subida if ctx.sobe else Descida)(ctx, t0, r, ave)


__all__ = ["criar"]

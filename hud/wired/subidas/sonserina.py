"""Sonserina: pó de flu. Subindo, ela joga a pitada nos pés, a chama verde a engole, vira uma bola de fogo
até lá em cima e a cospe cheia de fuligem; o espirro limpa tudo e ainda sai uma labareda. Descendo é igual,
só que a primeira chama devolve o demiguise; ele olha, acha estranho, e a segunda troca por ela.

As peças: ``sonserina/lareira-de-flu`` (só o fogo, quadro a quadro, e a cor da pedra) e
``sonserina/demiguise``."""

from __future__ import annotations

import math

import numpy as np

from ..subida_carta import Corpo
from ._oficina import (
    Ato,
    Fig,
    acelera,
    aparar,
    arco,
    cores,
    estouro,
    fase,
    freia,
    gesto_de_jogar,
    guardado,
    mola,
    poeira,
    poligono,
    pontos,
)
from .base import Cena, Ctx, Peca, arte

TAM, BOCA = (218, 138), (74, 46, 150, 112)  # a lareira, e o vão onde o fogo queima (x0, y0, x1, y1)
TAM_BICHO = (135, 139)
BICHO = (
    (58, 3),
    (70, 0),
    (93, 0),
    (106, 8),
    (113, 22),
    (111, 50),
    (108, 68),
    (112, 90),
    (119, 100),
    (121, 122),
    (14, 122),
    (11, 114),
    (20, 106),
    (18, 98),
    (21, 78),
    (30, 50),
    (50, 22),
)
CABECA = (10, 17)  # a tag ``cabeca`` dele
N_FUNDO = 6  # quantos quadros do fogo entram na dança
ALTURA = 318  # px da chama que a cobre
ESPIRRO = "expr2:bocejo"  # o olho apertado e a mão na boca


def _recortes(folha):
    x0, y0, x1, y1 = BOCA
    fogos = []
    for q in folha[:: max(1, len(folha) // N_FUNDO)][:N_FUNDO]:
        q = q[y0:y1, x0:x1]
        c = q[..., :3].astype(int)
        fogo = aparar(q, (q[..., 3] > 0) & (c[..., 1] > 120) & (c[..., 1] - c[..., 0] > 45))
        if not fogo.size:
            return None
        fogos.append(Fig(fogo))
    return fogos, cores(fogos[0].px, 5)[1:], cores(folha[0][:y0], 8)[:3]


def _bicho(folha):
    return [Fig(poligono(q, BICHO)) for q in folha[: CABECA[1]]]


class _Flu(Ato):
    def __init__(self, ctx: Ctx, t0: float, recortes, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.fogos, self.cores, self.pedra = recortes
        r = ctx.rng
        self.pitada = r.random((44, 3))
        self.brilho = r.random((24, 3))
        self.po = r.random((12, 3))
        # manchas: o grão fino só passa onde o grosso deixa
        grosso = r.random((18, 18)).repeat(16, 0).repeat(16, 1)[:280, :280]
        grosso = sum(np.roll(grosso, d, (0, 1)) for d in ((0, 0), (5, 7), (11, 3), (7, 12))) / 4
        self._sujeira = r.random((140, 140)).repeat(2, 0).repeat(2, 1) + 1.6 * np.abs(grosso - 0.5)

    def chama(
        self, x: float, pe: float, alto: float, larg: float, t: float, nivel: float = 1.0
    ) -> list[Peca]:
        """Uma labareda alta atrás e três menores na frente, cada uma num quadro do fogo."""
        if alto < 0.03 or larg < 0.05:
            return []
        n, out = len(self.fogos), []
        for k, (dx, w, h, passo) in enumerate(
            ((0, 190, 1.0, 0), (-44, 104, 0.74, 2), (46, 100, 0.8, 4), (0, 128, 0.46, 1))
        ):
            f = self.fogos[(int(t * 15) + passo) % n]
            danca = 1 + 0.07 * math.sin(17 * t + 2.1 * k)
            out.append(
                f.em(
                    x + dx * larg + 3 * math.sin(13 * t + k),
                    pe,
                    0,
                    w * larg / f.w * (1 if k % 2 else -1),
                    ALTURA * h * alto * danca / f.h,
                    nivel,
                    True,
                    True,
                )
            )
        return out

    def engole(
        self, x: float, pe: float, t: float, ini: float, cheio: float, cai: float, fim: float
    ) -> list[Peca]:
        """A chama sobe estourando, segura e desaba."""
        if not ini <= t < fim:
            return []
        sobe, desce = mola(fase(t, ini, ini + 0.24), 1.4), acelera(fase(t, cai, fim))
        larg = 0.55 + 0.45 * freia(fase(t, ini, cheio)) + 0.25 * desce
        return self.chama(x, pe + 4, sobe * (1 - desce), larg, t)

    def brasas(self, x: float, pe: float, u: float, dur: float = 0.8, raio: float = 95) -> list[Peca]:
        """As fagulhas que sobem quando a chama acaba."""
        ps = []
        for k, (a, v, n) in enumerate(self.brilho):
            f = (u - 0.25 * v) / dur
            if 0 <= f < 1:
                ps.append(
                    (
                        x + (a - 0.5) * 2 * raio + 9 * math.sin(7 * f + 6 * a),
                        pe - 20 - (90 + 150 * v) * freia(f),
                        self.cores[k % 4],
                        round((2 + 4 * n) * (1 - f * f)),
                    )
                )
        return pontos(ps)

    def bola(self, de, para, t: float, ini: float, fim: float, alto: float) -> list[Peca]:
        """O fogo que leva ela: a cabeça e o rastro."""
        out = []
        for k in range(6, -1, -1):
            f = (t - ini - 0.028 * k) / (fim - ini)
            if 0 <= f < 1:
                x, y = arco(de, para, alto, f)
                e = 1.25 * (1 - 0.12 * k)
                fig = self.fogos[(int(t * 15) + k) % len(self.fogos)]
                out.append(fig.em(x, y, 0, e, e, 1 - 0.13 * k))
        return out

    def poe_o_po(self, t: float, solta: float, chao: float) -> list[Peca]:
        """O gesto, com a pitada escorrendo entre os dedos e depois caindo nos pés."""
        a, lado = self.ctx.a, self.ctx.lado
        c, mao = gesto_de_jogar(self, t, solta, lado)
        out, ps = [self.ela(c, a)], []
        if mao is not None:
            mx, my = a[0] + mao[0], a[1] + mao[1]
            for k, (u, v, n) in enumerate(self.pitada):
                if t < solta:  # escorre
                    f = (v + 1.6 * t) % 1.0
                    ps.append(
                        (
                            mx + (u - 0.5) * (12 + 10 * f),
                            my - 6 + 60 * f * f,
                            self.cores[k % 4],
                            round((3 + 3 * n) * (1 - 0.6 * f)),
                        )
                    )
                else:
                    f = fase(t, solta + 0.05 * v, chao + 0.05 * u)
                    x, y = arco((mx, my), (a[0] + (u - 0.5) * 90, a[1] - 4), 26 + 20 * v, f)
                    ps.append((x, y, self.cores[k % 4], 3 + round(4 * n)))
        return out + pontos(ps)

    def suja(self, c: Corpo, nivel: float) -> Corpo:
        """Ela com a fuligem pontilhada por cima (a cor é a da pedra da lareira)."""
        h, w = c.px.shape[:2]
        m = (self._sujeira[:h, :w] < nivel) & (c.px[..., 3] > 0)
        x, y = c.ref  # os olhos ficam limpos: é a graça
        boca = slice(max(0, y - 170), y - 146), slice(max(0, x - 38), x + 12)
        m[boca] &= self._sujeira[:h, :w][boca] < nivel * 0.65  # e embaixo deles, menos: senão vira barba
        m[max(0, y - 194) : y - 170, max(0, x - 38) : x + 12] = False
        px = c.px.copy()
        px[m] = (*self.pedra[0], 255)
        return Corpo(px, c.ref)


class Subida(_Flu):
    SOLTA, CHAO, CHEIA, CAI, SOME = 0.55, 0.78, 1.1, 1.3, 1.5
    ACESA, COSPE, POUSA, PUXA, ATCHIM, FIM = 1.88, 2.1, 2.42, 2.8, 3.15, 4.2

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM + 0.1, entra=self.COSPE, some=self.CHEIA, volta_ate=self.CHAO
        )

    def pecas(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        out: list[Peca] = []
        if t < self.CHAO:
            return self.poe_o_po(t, self.SOLTA, self.CHAO)
        if t < self.CHEIA:
            c = self.anda("expr2:surpresa", fase(t, self.CHAO, self.CHEIA), 2, 6)
            out.append(self.ela(c, a, 1 - fase(t, self.CHEIA - 0.14, self.CHEIA)))
        peito = -120
        if t < self.SOME + 0.8:
            out += self.engole(a[0], a[1], t, self.CHAO, self.CHEIA, self.CAI, self.SOME)
            out += self.brasas(a[0], a[1], t - self.CAI)
            out += pontos(estouro(a[0], a[1] - 30, (t - self.CHAO) / 0.45, self.brilho, self.cores, 150))
        out += self.bola(
            (a[0], a[1] + peito), (b[0], b[1] + peito), t, self.CAI - 0.02, self.ACESA + 0.03, 60
        )
        if t >= self.COSPE:
            out += self._la(t)
        return [*out, *self.engole(b[0], b[1], t, self.ACESA, self.COSPE, self.COSPE, self.POUSA)]

    def _la(self, t: float) -> list[Peca]:
        b = self.ctx.b
        sujo = 0.62 * (1 - fase(t, self.ATCHIM, self.ATCHIM + 0.1))
        x, y = b
        if t < self.POUSA:  # cuspida para fora do fogo
            f = fase(t, self.COSPE, self.POUSA)
            y -= 34 * math.sin(math.pi * f)
            c = self.pose("expr2:surpresa", 6)
        elif t < self.PUXA:
            c = self.pose("expr2:surpresa", 6 if (t - self.POUSA) % 0.26 < 0.2 else 0)
        elif t < self.ATCHIM:  # puxa o ar, tremendo
            c = self.anda(ESPIRRO, fase(t, self.PUXA, self.ATCHIM), 1, 3)
            y -= round(4 * fase(t, self.PUXA, self.ATCHIM))
            x += round(1.5 * math.sin(55 * t))
        elif t < self.ATCHIM + 0.5:
            c = self.pose(ESPIRRO, 10)
            y += round(7 * math.exp(-9 * (t - self.ATCHIM)))
        else:
            c = self.anda("expr2:envergonhada", fase(t, self.ATCHIM + 0.5, self.FIM), 6, 29)
        if sujo > 0:
            c = self.suja(c, sujo)
        out = [self.ela(c, (x, y))]
        u = t - self.POUSA
        out += poeira(b[0], b[1], u / 0.5, self.po, self.pedra, 105)
        for k, (p, v, n) in enumerate(self.po[:7]):  # a fumacinha que sai dela
            f = (t - self.POUSA - 0.1 * k) / 0.7
            if 0 <= f < 1 and t < self.ATCHIM:
                out += poeira(
                    b[0] + (p - 0.5) * 70,
                    b[1] - 215 - 50 * f,
                    0.35 + 0.65 * f,
                    np.array([[v, 0.2, 0.2 + 0.6 * n]]),
                    self.pedra[1:],
                    16,
                )
        u = (t - self.ATCHIM) / 0.55
        if 0 <= u < 1:  # a fuligem vai embora de uma vez, e a labareda sai junto
            boca = b[0] - 14, b[1] - 160
            sai = []
            for k, (p, v, n) in enumerate(np.concatenate([self.brilho, self.pitada])):
                g = freia(u)
                sai.append(
                    (
                        b[0] + (p - 0.5) * (90 + 190 * g),
                        b[1] - 20 - 200 * v - 26 * g + 60 * u * u,
                        self.pedra[k % 3],
                        round((3 + 3 * n) * (1 - u)),
                    )
                )
            out += pontos(sai)
            f = self.fogos[int(t * 15) % len(self.fogos)]
            e = 1.5 * math.sin(math.pi * min(1.0, u * 1.25) ** 0.6)
            if e > 0.1 and u < 0.8:
                out.append(f.em(boca[0] - 62 * freia(u) - 8, boca[1] + 6, 270, e, e * 0.9))
        return out


class Descida(_Flu):
    leva = ("demiguise",)
    SOLTA, CHAO, CHEIA, CAI, SOME = 0.55, 0.75, 1.05, 1.2, 1.4
    ACESA, BICHO, CAIU, OLHA, OUTRA, ELA, FIM = 1.62, 1.85, 2.1, 2.35, 2.95, 3.22, 4.4

    def __init__(self, ctx, t0, recortes, bicho) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM + 0.1, entra=self.BICHO, some=self.CHEIA, volta_ate=self.CHAO
        )
        self.bicho = bicho

    def pecas(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.CHAO:
            return self.poe_o_po(t, self.SOLTA, self.CHAO)
        out: list[Peca] = []
        if t < self.CHEIA:
            c = self.anda("happy", fase(t, self.CHAO, self.CHEIA), 0, 3)
            out.append(self.ela(c, a, 1 - fase(t, self.CHEIA - 0.14, self.CHEIA)))
        out += self.engole(a[0], a[1], t, self.CHAO, self.CHEIA, self.CAI, self.SOME)
        if self.CAI < t < self.CAI + 1.1:
            out += self.brasas(a[0], a[1], t - self.CAI)
        out += self.bola((a[0], a[1] - 120), (b[0], b[1] - 100), t, self.CAI - 0.04, self.ACESA + 0.03, 30)
        if self.BICHO <= t < self.ELA:
            q = (
                0
                if t < self.OLHA
                else CABECA[0] + int(fase(t, self.OLHA, self.OLHA + 0.42) * (CABECA[1] - CABECA[0]))
            )
            fig = self.bicho[min(q, len(self.bicho) - 1)]
            senta = (
                1 + 0.12 * math.exp(-8 * (t - self.CAIU)) * math.cos(18 * (t - self.CAIU))
                if t > self.CAIU
                else 1.0
            )
            # acorda sem entender: um pulinho quando a segunda chama nasce embaixo dele
            pulo = (
                30 * math.sin(math.pi * fase(t, self.OUTRA - 0.04, self.ELA))
                if t > self.OUTRA - 0.04
                else 0.0
            )
            out.append(
                fig.em(
                    b[0] + self.ctx.lado * 4,
                    b[1] + 2 - pulo,
                    0,
                    1.12 * senta * (1 if self.ctx.lado < 0 else -1),
                    1.12 * (2 - senta),
                    frente=False,
                    pe=True,
                )
            )
        if t >= self.ELA:
            if t < self.ELA + 0.75:
                c = self.anda("expr2:surpresa", fase(t, self.ELA, self.ELA + 0.75), 3, 14)
            else:
                c = self.anda("confused", fase(t, self.ELA + 0.75, self.FIM), 4, 20)
            out.append(self.ela(c, b))
            out += poeira(b[0], b[1], (t - self.ELA - 0.1) / 0.5, self.po, self.pedra, 105)
        out += self.engole(b[0], b[1], t, self.ACESA, self.BICHO, self.BICHO, self.CAIU)
        out += self.engole(b[0], b[1], t, self.OUTRA, self.ELA, self.ELA, self.ELA + 0.28)
        for ini in (self.BICHO, self.ELA):
            if ini < t < ini + 1.1:
                out += self.brasas(b[0], b[1], t - ini)
        return out


def criar(ctx: Ctx, t0: float) -> Cena | None:
    folha = arte("sonserina", "lareira-de-flu")
    if not folha or folha[0].shape[1::-1] != TAM:
        return None
    r = guardado("sonserina-fogo", folha, _recortes)
    if r is None:
        return None
    if ctx.sobe:
        return Subida(ctx, t0, r)
    bicho = arte("sonserina", "demiguise")
    if not bicho or bicho[0].shape[1::-1] != TAM_BICHO or len(bicho) < CABECA[1]:
        return None
    return Descida(ctx, t0, r, guardado("sonserina-demiguise", bicho, _bicho))


__all__ = ["criar"]

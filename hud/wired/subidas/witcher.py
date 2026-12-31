"""Witcher: portais, que ela odeia tanto quanto ele. Subindo, a pedra do lugar de poder brota do chão, as
runas saltam dela e abrem um portal; ela cruza os braços, entra assim mesmo e é cuspida um metro acima do
piso, tonta, com as runas em volta da cabeça. Descendo, ela joga uma runa no chão, o portal abre embaixo
dela, há um instante para entender, e ela cai de cara lá embaixo.

A peça: ``witcher/lugar-de-poder`` (a pedra sem a sombra, e as três runas). O portal é só faísca e
pontilhado, nas cores das runas."""

from __future__ import annotations

import math

import numpy as np

from .. import acessorio_magia as magia
from ._oficina import (
    Ato,
    Fig,
    acelera,
    aparar,
    arco,
    cores,
    entre,
    estouro,
    fase,
    freia,
    gesto_de_jogar,
    guardado,
    macio,
    mola,
    poeira,
    poligono,
    pontos,
)
from .base import Cena, Ctx, Peca, arte

TAM = (101, 165)
PEDRA = (
    (40, 0),
    (60, 0),
    (71, 13),
    (76, 30),
    (81, 50),
    (82, 72),
    (85, 95),
    (85, 112),
    (87, 130),
    (91, 133),
    (91, 151),
    (12, 151),
    (12, 138),
    (17, 128),
    (20, 106),
    (31, 106),
    (31, 91),
    (21, 82),
    (21, 62),
    (33, 60),
    (34, 50),
    (26, 42),
    (26, 30),
    (31, 12),
)
RUNAS = ((45, 27, 69, 61), (45, 65, 69, 101), (45, 102, 69, 135))  # x0, y0, x1, y1
ALTO = 330  # px do piso ao portal de onde ela cai
N_POEIRA, N_BORDA = 420, 190


def _recortes(folha):
    px = folha[0]
    pedra = poligono(px, PEDRA)
    if not pedra.size:
        return None
    runas = []
    for x0, y0, x1, y1 in RUNAS:
        r = px[y0:y1, x0:x1]
        c = r[..., :3].astype(int)
        g = aparar(r, (r[..., 3] > 0) & (c[..., 1] > 150) & (c[..., 1] - c[..., 0] > 12))
        if not g.size:
            return None
        runas.append(Fig(g))
    c = cores(np.concatenate([r.px.reshape(-1, 1, 4) for r in runas]), 4)
    escuro = cores(pedra, 12)[0]
    return Fig(pedra), runas, c, escuro, cores(pedra, 5)[1:4]


class _Portal(Ato):
    usa = ("lugar-de-poder",)

    def __init__(self, ctx: Ctx, t0: float, recortes, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.pedra, self.runas, self.cores, self.escuro, self.terra = recortes
        r = ctx.rng
        self.grao = r.random((N_POEIRA, 3))
        self.borda = r.random((N_BORDA, 3))
        self.po = r.random((10, 3))
        self.brilho = r.random((22, 3))
        self._tons = np.array([(*c, 255) for c in (self.escuro, *self.cores, (255, 255, 255))], np.uint8)

    def portal(
        self, x: float, y: float, rx: float, ry: float, abre: float, t: float, frente: bool = False
    ) -> list[Peca]:
        """O redemoinho: o fundo escuro pontilhado, a poeira que cai para o meio e o aro. ``abre``: 0..1
        (passa)."""
        rx, ry = rx * abre, ry * abre
        if rx < 3 or ry < 2:
            return []
        w, h = round(rx) + 9, round(ry) + 9
        ex, ey = round(x) - w, round(y) - h
        xs, ys = np.arange(2 * w + 1), np.arange(2 * h + 1)
        d = ((xs - w) / rx) ** 2 + ((ys[:, None] - h) / ry) ** 2
        px = np.zeros((2 * h + 1, 2 * w + 1, 4), np.uint8)
        grade = magia.BAYER[(ys + ey) % magia.LADO][:, (xs + ex) % magia.LADO] / magia.NIVEIS
        dentro = d < 1
        px[dentro & (grade < 1.2 - 0.4 * d)] = self._tons[0]
        # os braços do redemoinho: três faixas de luz, mais fortes perto do aro
        ang = np.arctan2((ys[:, None] - h) / ry, (xs - w) / rx)
        r = np.sqrt(d)
        onda = 0.5 + 0.5 * np.sin(3 * ang - 11 * r - 9 * t)
        luz = onda**2 * (0.25 + 0.6 * r)
        px[dentro & (grade < luz)] = self._tons[1]
        px[dentro & (grade < luz * 1.5 - 0.72)] = self._tons[2]

        def por(r, ang, tom, tam: int) -> None:
            px_x, px_y = (w + rx * r * np.cos(ang)).astype(int), (h + ry * r * np.sin(ang)).astype(int)
            for dy in range(tam):
                for dx in range(tam):
                    px[np.clip(px_y + dy, 0, 2 * h), np.clip(px_x + dx, 0, 2 * w)] = self._tons[tom]

        a, q, n = self.grao.T
        r = ((q - 0.55 * t) % 1.0) ** 0.65  # cai para o meio, em três braços
        braco = np.floor(a * 3) * math.tau / 3 + (a * 3 % 1 - 0.5) * 0.9
        por(r, braco + 5.0 * r + 5 * t, 2 + (2.9 * r * (0.5 + 0.5 * n)).astype(int), 2)
        a, q, n = self.borda.T
        por(1 + 0.09 * (q - 0.5), a * math.tau + (2.5 + 2 * n) * t, 3 + (n > 0.45).astype(int) + (n > 0.8), 3)
        return [Peca(px, ex, ey, 1.0, frente)]

    def roda(
        self,
        x: float,
        y: float,
        rx: float,
        ry: float,
        t: float,
        e: float,
        nivel: float = 1.0,
        frente: bool = False,
    ) -> list[Peca]:
        """As três runas em órbita."""
        out = []
        for k, r in enumerate(self.runas):
            a = math.tau * k / 3 + t
            out.append(r.em(x + rx * math.cos(a), y + ry * math.sin(a), 0, e, e, nivel, frente))
        return out

    def tontura(self, x: float, y: float, t: float, nivel: float, ela: Peca) -> list[Peca]:
        """As runas em volta da cabeça, como passarinhos: metade da volta por trás dela."""
        tras, frente = [], []
        for k, r in enumerate(self.runas):
            a = math.tau * k / 3 + 5.5 * t
            p = r.em(x + 58 * math.cos(a), y + 15 * math.sin(a), 0, 0.9, 0.9, nivel, True)
            (frente if math.sin(a) > 0 else tras).append(Peca(p.px, p.x, p.y, p.nivel, ela.frente))
        return [*tras, ela, *frente]


class Subida(_Portal):
    BROTA, SALTA, ABRE, ANDA, ENTRA, FECHA = 0.1, 0.55, 0.85, 1.3, 1.85, 2.05
    CAI, CHAO, TONTA, PASSOU, FIM = 2.2, 2.55, 2.85, 3.7, 4.4

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM + 0.1, entra=self.CAI, some=self.ENTRA, volta_ate=self.ANDA
        )
        self.px = ctx.a[0] + ctx.lado * 128
        self.meio = ctx.a[1] - 122

    def _embaixo(self, t: float) -> list[Peca]:
        a, lado, x = self.ctx.a, self.ctx.lado, self.px
        out: list[Peca] = []
        if t < self.ABRE + 0.4:  # a pedra brota tremendo, e o portal a engole
            f = mola(fase(t, self.BROTA, self.SALTA - 0.05), 1.2)
            afunda = acelera(fase(t, self.ABRE, self.ABRE + 0.4))
            e = 1.25
            treme = round(2.4 * math.sin(t * 60)) if t < self.SALTA - 0.05 else 0
            p = self.pedra.em(
                x + treme, a[1] + self.pedra.h * e * (1 - f + afunda) + 4, 0, e, e, frente=False, pe=True
            )
            out.append(self.corte(p, y1=a[1] + 4))
            for k in (0, 1):
                out += poeira(
                    x, a[1] + 4, (t - self.BROTA - 0.17 * k) / 0.45, self.po[k * 4 :], self.terra, 85
                )
        abre = mola(fase(t, self.ABRE, self.ABRE + 0.32), 2.4) * (
            1 - acelera(fase(t, self.ENTRA, self.FECHA))
        )
        out += self.portal(x, self.meio, 66, 128, abre, t)
        g = macio(fase(t, self.SALTA, self.ABRE + 0.1))  # as runas saltam da pedra e viram o aro
        if t >= self.SALTA:
            for k, r in enumerate(self.runas):
                ang = math.tau * k / 3 - math.pi / 2 + 2.6 * (t - self.SALTA)
                de = x, a[1] - 1.25 * (120 - 37 * k)
                para = x + 84 * abre * math.cos(ang), self.meio + 146 * abre * math.sin(ang)
                p = entre(de, para, g)
                salta = 30 * math.sin(math.pi * g)
                e = 1.25 + 0.35 * math.sin(math.pi * g)
                out.append(
                    r.em(p[0] - lado * salta, p[1], 0, e, e, 1 - fase(t, self.ENTRA, self.FECHA), False)
                )
        if t < 0.3:
            c = self.ctx.parada
        elif t < self.SALTA + 0.15:
            c = self.anda("expr2:surpresa", fase(t, 0.3, self.SALTA + 0.15), 2, 6)
        elif t < self.ANDA:
            c = self.anda("emburrada", fase(t, self.SALTA + 0.15, self.ANDA), 1, 11)
        else:
            c = self.pose("andar", int((t - self.ANDA) * 19) % 18, lado)
        f = fase(t, self.ANDA, self.ENTRA)
        fundo = 85  # o quanto do meio dela até a ponta do cabelo
        pes = a[0] + (x + lado * fundo - a[0]) * f, a[1]
        ela = self.ela(c, pes)
        if f > 0:
            ela = self.corte(ela, **({"x0": x} if lado < 0 else {"x1": x}))
        if t < self.ENTRA:
            out.append(ela)
        if ela.px.shape[1] and abs(pes[0] - x) < 70 and self.ANDA < t < self.ENTRA:  # a linha do corte
            linha = [
                (
                    x + 4 * math.sin(9 * v + 30 * t + k),
                    a[1] - 232 * ((u + 0.37 * k) % 1),
                    self.cores[2 + (n > 0.5)],
                    2 + round(4 * n),
                )
                for u, v, n in self.brilho
                for k in range(4)
            ]
            out += pontos(linha, False)
        out += pontos(estouro(x, self.meio, (t - self.ABRE) / 0.5, self.brilho, self.cores[1:], 170), False)
        return out + pontos(
            estouro(x, self.meio, (t - self.FECHA + 0.05) / 0.4, self.brilho, self.cores[1:], 90), False
        )

    def pecas(self, t: float) -> list[Peca]:
        b, lado = self.ctx.b, self.ctx.lado
        if t < self.FECHA - 0.05:
            return self._embaixo(t)
        out = self._embaixo(t) if t < self.FECHA + 0.35 else []
        alto = b[1] - ALTO
        abre = mola(fase(t, self.FECHA - 0.05, self.CAI)) * (
            1 - acelera(fase(t, self.CHAO + 0.05, self.CHAO + 0.3))
        )
        out += self.portal(b[0], alto, 92, 21, abre, t)
        if t < self.CAI:
            return out
        if t < self.CHAO:
            f = acelera(fase(t, self.CAI, self.CHAO))
            ela = self.ela(self.pose("expr2:surpresa", 6), (b[0], alto + (b[1] - alto) * f))
            return [*out, self.corte(ela, y0=alto)]
        if t < self.TONTA:
            i = 3 + int(fase(t, self.CHAO, self.TONTA) * 3)
            out.append(self.ela(self.pose("fogueira:levantar", i, lado), b))
        elif t < self.PASSOU:  # em pé, mas o piso roda (sentada, o guarda-corpo tamparia a cara dela)
            u = t - self.TONTA
            c = self.pose("expr2:bocejo", 3 if u < 0.62 else 17)
            x = b[0] + round(6 * math.sin(8.5 * u) * (1 - 0.5 * fase(t, self.TONTA, self.PASSOU)))
            nivel = min(fase(u, 0, 0.12), 1 - fase(t, self.PASSOU - 0.15, self.PASSOU))
            out += self.tontura(x, b[1] - 240, t, nivel, self.ela(c, (x, b[1])))
        else:
            out.append(self.ela(self.anda("emburrada", fase(t, self.PASSOU, self.FIM), 1, 22), b))
        return out + poeira(b[0], b[1], (t - self.CHAO) / 0.5, self.po, self.terra, 125)


class Descida(_Portal):
    SOLTA, ABRE, CAI, FUNDO, FECHA = 0.55, 0.8, 1.3, 1.52, 1.72
    CUSPIDA, CHAO, ERGUE, SENTA, LEVANTA, FIM = 1.75, 2.08, 2.75, 3.0, 3.5, 4.5

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM, entra=self.CUSPIDA, some=self.FUNDO, volta_ate=self.ABRE
        )

    def _em_cima(self, t: float) -> list[Peca]:
        a, lado = self.ctx.a, self.ctx.lado
        out: list[Peca] = []
        abre = mola(fase(t, self.ABRE, self.ABRE + 0.25)) * (1 - acelera(fase(t, self.FUNDO, self.FECHA)))
        out += self.portal(a[0], a[1] + 6, 100, 24, abre, t, True)
        if t >= self.ABRE:
            out += self.roda(a[0], a[1] + 4, 124 * abre, 34 * abre, 3 * t, 0.9, abre, True)
        if t < self.ABRE:
            c, mao = gesto_de_jogar(self, t, self.SOLTA, lado)
            ela = self.ela(c, a)
        elif t < self.CAI:  # olha para baixo, no ar, e entende
            c, mao = self.anda("expr2:surpresa", fase(t, self.ABRE + 0.08, self.CAI), 1, 8), None
            pe = a[1] - 9 * freia(fase(t, self.ABRE, self.ABRE + 0.12))
            ela = self.ela(c, (a[0] + (round(1.6 * math.sin(t * 50)) if t > self.CAI - 0.2 else 0), pe))
        else:
            f = acelera(fase(t, self.CAI, self.FUNDO))
            mao = None
            ela = self.corte(
                self.ela(self.pose("expr2:surpresa", 8), (a[0], a[1] - 9 + 260 * f)), y1=a[1] + 6
            )
        if t < self.FUNDO:
            out.append(ela)
        if mao is not None:  # a runa entre os dedos, e a queda dela até os pés
            p0 = a[0] + mao[0], a[1] + mao[1] - 8
            if t < self.SOLTA:
                e = 0.8 * mola(fase(t, 0.24, 0.42))
                out.append(self.runas[1].em(*p0, 0, max(e, 0.05), max(e, 0.05), frente=False))
            else:
                f = fase(t, self.SOLTA, self.ABRE)
                x, y = arco(p0, (a[0] + lado * 20, a[1] - 8), 34, f)
                out.append(self.runas[1].em(x, y, lado * 360 * f, 0.8, 0.8, frente=False))
        return out + pontos(estouro(a[0], a[1] - 6, (t - self.ABRE) / 0.45, self.brilho, self.cores[1:], 130))

    def pecas(self, t: float) -> list[Peca]:
        b, lado = self.ctx.b, self.ctx.lado
        out = self._em_cima(t) if t < self.ABRE + 0.95 else []
        if t < self.FUNDO:
            return out
        alto = b[1] - ALTO + 4
        abre = mola(fase(t, self.FUNDO, self.CUSPIDA)) * (
            1 - acelera(fase(t, self.CHAO + 0.05, self.CHAO + 0.3))
        )
        out += self.portal(b[0], alto, 92, 21, abre, t, True)
        if t < self.CUSPIDA:
            return out
        tonta = 1 - fase(t, self.LEVANTA - 0.2, self.LEVANTA)
        if t < self.CHAO:
            f = acelera(fase(t, self.CUSPIDA, self.CHAO))
            ela = self.ela(self.pose("expr2:surpresa", 8), (b[0], alto + (b[1] - alto) * f), frente=True)
            return [*out, self.corte(ela, y0=alto)]
        if t < self.ERGUE:  # de cara no chão, com um quique
            u = t - self.CHAO
            c = self.pose("fogueira:deitar", 6 if u < 0.07 else 8, lado)
            quica = 12 * math.sin(math.pi * fase(u, 0.07, 0.24))
            ela = self.ela(c, (b[0], b[1] - quica))
            out += self.tontura(b[0] + lado * 24, b[1] - 104, t, fase(u, 0.2, 0.35), ela)
        elif t < self.LEVANTA:
            c = (
                self.anda("fogueira:erguer", fase(t, self.ERGUE, self.SENTA), 3, 5, lado)
                if t < self.SENTA
                else self.pose("fogueira:erguer", 6 + int(t * 3.4) % 2, lado)
            )
            x = b[0] + (lado * 24 if t < self.SENTA else -lado * 24)
            out += self.tontura(x, b[1] - (128 if t < self.SENTA else 148), t, tonta, self.ela(c, b))
        elif t < self.LEVANTA + 0.32:
            out.append(
                self.ela(
                    self.anda("fogueira:levantar", fase(t, self.LEVANTA, self.LEVANTA + 0.32), 2, 6, lado), b
                )
            )
        else:
            out.append(
                self.ela(self.anda("expr2:brava", fase(t, self.LEVANTA + 0.32, self.FIM - 0.05), 3, 28), b)
            )
        return out + poeira(b[0], b[1], (t - self.CHAO) / 0.55, self.po, self.terra, 150)


def criar(ctx: Ctx, t0: float) -> Cena | None:
    folha = arte("witcher", "lugar-de-poder")
    if not folha or folha[0].shape[1::-1] != TAM:
        return None
    r = guardado("witcher", folha, _recortes)
    return None if r is None else (Subida if ctx.sobe else Descida)(ctx, t0, r)


__all__ = ["criar"]

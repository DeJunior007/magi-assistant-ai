"""Fazenda: um bando de galinhas se junta embaixo dela e bate asa até o outro piso. Para descer, ela pula no
bando e ele plana. Uma subida em três é a troca do ninja: fica o espantalho, e o chapéu dele voa até ela.

A galinha é o enfeite do ninho recortado (o corpo e a asa, que gira no ombro); o espantalho, o do canteiro."""

from __future__ import annotations

import math

import numpy as np

from ._roca import (
    GUARDA,
    Atriz,
    CenaLeve,
    Graos,
    Recorte,
    acelera,
    contornar,
    cores,
    entre,
    feita,
    fofo,
    freia,
    parte,
    recortar,
    salto,
    suave,
    topo,
)
from .base import Cena, Ctx, Peca

GALINHA = (103, 122)  # h, w do quadro: outra medida = outra arte, e os recortes não valem
ESPANTALHO = (245, 146)
# a galinha sem o ninho (a barriga segue o fundo dela) e a asa
CORPO = [
    (18, 0),
    (108, 0),
    (108, 52),
    (102, 56),
    (99, 60),
    (95, 65),
    (90, 67),
    (84, 70),
    (76, 71),
    (68, 70),
    (60, 71),
    (44, 72),
    (40, 71),
    (34, 70),
    (30, 68),
    (26, 66),
    (23, 60),
    (21, 52),
    (18, 40),
]
ASA = [
    (50, 42),
    (50, 58),
    (54, 62),
    (60, 65),
    (68, 66),
    (78, 64),
    (84, 60),
    (88, 54),
    (89, 48),
    (84, 44),
    (78, 41),
    (72, 38),
    (60, 41),
    (54, 42),
]
OMBRO = (54, 45)
PES = (63, 71)
COSTAS = 37  # px do chão até onde ela pisa
LUGARES = ((-36, -13), (36, -13), (-64, 0), (0, 4), (64, 0))  # as duas primeiras ficam atrás dela
BATE_HZ = 5.0
CHANCE_ESPANTALHO = 1 / 3


class _Galinha:
    """A galinha recortada, com a asa solta."""

    def __init__(self, q: list[np.ndarray]) -> None:
        px = q[0]
        corpo = recortar(px, CORPO)
        asa = recortar(corpo, ASA)
        m = asa[..., 3] > 0
        # no lugar da asa, a barriga: a mesma linha, alguns px à frente dela
        ys, xs = np.nonzero(m)
        fundo = corpo[ys, np.maximum(xs % 9 + 38, 0)]
        ok = fundo[:, 3] > 0
        corpo[ys[ok], xs[ok]] = fundo[ok]
        self.traco = cores(px, 1, claras=False)[0]
        self.corpo = Recorte.de(np.pad(corpo, ((1, 1), (1, 1), (0, 0))), (PES[0] + 1, PES[1] + 1))
        self.asa = Recorte.de(contornar(asa, self.traco), (OMBRO[0] + 1, OMBRO[1] + 1))
        barriga, laranja = cores(px[50:70, 30:80], 3), cores(asa, 2, claras=False)[1]
        self.penas = [_pena(c, laranja, n) for c, n in ((barriga[0], 14), (barriga[1], 19), (laranja, 16))]
        self.po = [fofo(c, r) for c, r in zip(barriga, (3, 5, 7), strict=True)]

    def pecas(
        self,
        x: float,
        y: float,
        vira: int,
        asa: float,
        sy: float = 1.0,
        graus: float = 0.0,
        nivel: float = 1.0,
        frente: bool = True,
    ) -> list[Peca]:
        """``vira``: 1 = olha para a esquerda (como na folha), -1 = para a direita. ``asa``: graus acima."""
        a = math.radians(graus)
        dx, dy = vira * (OMBRO[0] - PES[0]), (OMBRO[1] - PES[1]) * sy
        ox, oy = x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a)
        aberta = 1.0 if asa < 12 else 1.5
        out = []
        if asa >= 12:
            out.append(
                self.asa.em(ox + 8 * vira, oy - 2, vira * -(asa + 15) + graus, vira * 1.4, 1.4, nivel, frente)
            )
        out.append(self.corpo.em(x, y, graus, vira * (2 - sy if sy < 1 else 1.0), sy, nivel, frente))
        out.append(self.asa.em(ox, oy, vira * -asa + graus, vira * aberta, aberta, nivel, frente))
        return out


def _pena(clara, escura, n: int) -> np.ndarray:
    """Uma peninha curva de ``n`` px, nas cores da asa e da barriga."""
    px = np.zeros((9, n, 4), np.uint8)
    for x in range(n):
        f = x / (n - 1)
        y = 3 + round(2 * f * f)
        gorda = round(2.7 * math.sin(math.pi * min(1.0, f * 1.25))) if f < 0.8 else 0
        px[y - gorda : y + gorda + 1, x] = (*clara, 255)
        px[y, x] = (*escura, 255)
    return px


def _bate(t: float, fase: float, hz: float = BATE_HZ) -> float:
    """Os graus da asa batendo: desce rápido, sobe devagar."""
    f = (t * hz + fase) % 1.0
    return entre(110, 12, f / 0.4) if f < 0.4 else entre(12, 110, (f - 0.4) / 0.6)


class _Bando(CenaLeve):
    """O que a subida e a descida têm em comum: as galinhas, as penas e o pó."""

    leva = ("galinha",)

    def __init__(self, ctx: Ctx, t0: float, g: _Galinha, **tempos) -> None:
        super().__init__(ctx, t0, **tempos)
        self.g, self.eu = g, Atriz(ctx)
        self.vira = 1 if ctx.lado < 0 else -1
        self.fases = ctx.rng.uniform(0, 1, len(LUGARES))
        self.penas, self.po = Graos(g.penas, fim=self.duracao), Graos(g.po, 0.7, self.duracao)

    def _penas(self, n: int, t0: float, x: float, y: float, dura: float = 0.0, forca: float = 1.0) -> None:
        self.penas.soltar(
            self.ctx.rng,
            n,
            t0,
            (x - 70, x + 70),
            (y - 50, y - 10),
            (-190 * forca, 190 * forca),
            (-60 * forca, 30),
            (0.7, 1.3),
            g=70,
            dura=dura,
            vai=9,
        )

    def _poeira(self, n: int, t0: float, x: float, y: float, frente: bool = True) -> None:
        for s in (-1, 1):
            self.po.soltar(
                self.ctx.rng,
                n,
                t0,
                (x + s * 10, x + s * 45),
                (y - 6, y - 1),
                (s * 60, s * 190),
                (-45, -10),
                (0.3, 0.55),
                g=40,
                frente=frente,
            )

    def _bando(
        self,
        t: float,
        x: float,
        y: float,
        sy: float,
        asa,
        treme: float,
        abre: float = 1.0,
        graus: float = 0.0,
        frente: bool = True,
    ) -> tuple[list[Peca], list[Peca]]:
        """(as de trás, as da frente) com o meio do bando em ``x``, ``y``."""
        tras, frentes = [], []
        for i, (dx, dy) in enumerate(LUGARES):
            tr = treme * math.sin(2 * math.pi * (7 * t + self.fases[i]))
            ps = self.g.pecas(
                x + dx * abre + tr,
                y + dy + 3 * math.sin(6.3 * (t * 2 + self.fases[i])) * (treme > 0),
                self.vira,
                asa(i),
                sy,
                graus,
                frente=frente,
            )
            (tras if i < 2 else frentes).extend(ps)
        return tras, frentes


# ---------------------------------------------------------------- subir

CHEGA, PULA, PISA, TENTA, CAI, SOBE = 0.6, 0.62, 0.95, 1.2, 1.5, 1.72
SOLTA, POUSA, CABECA, SAI, FIM = 2.95, 3.17, 3.45, 4.05, 4.45


class Voo(_Bando):
    """Elas chegam aos pulos, ela sobe nas costas, a primeira batida não dá conta, a segunda vai."""

    def __init__(self, ctx: Ctx, t0: float, g: _Galinha) -> None:
        super().__init__(ctx, t0, g, duracao=FIM, entra=SOLTA, some=SOBE, volta_ate=TENTA)
        (ax, ay), (bx, by) = ctx.a, ctx.b
        self.alto = by - GUARDA - 7
        self._penas(4, PISA, ax, ay)
        self._penas(7, TENTA, ax, ay, dura=0.5)
        self._penas(5, CAI + 0.18, ax, ay)
        for i in range(8):  # o rastro da subida
            x, y, *_ = self._voo(SOBE + 0.12 * (i + 1))
            self._penas(2, SOBE + 0.12 * (i + 1), x, y, forca=0.6)
        self._penas(12, SOLTA, bx, by - 60, forca=1.5)
        self._penas(4, CABECA, bx, by - 190)
        self._poeira(4, PISA, ax, ay)
        self._poeira(5, CAI + 0.2, ax, ay)
        self._poeira(6, POUSA, bx, by, frente=False)
        self.cabeca = topo(self.eu.q("expr2:rindo", 4)) - 7

    def _voo(self, t: float) -> tuple[float, float, float, float]:
        """(x, y do chão do bando, achatadas, tremor)."""
        (ax, ay), bx = self.ctx.a, self.ctx.b[0]
        if t < TENTA:
            sq = 1 - 0.38 * math.sin(math.pi * parte(t, PISA, TENTA)) if t >= PISA else 1.0
            return ax, ay, sq, 0.0
        if t < SOBE:  # a primeira tentativa: sobe um palmo, desiste e bate no chão
            alto = 46 * freia(parte(t, TENTA + 0.08, CAI)) * (1 - acelera(parte(t, CAI, CAI + 0.17)))
            sq = 1 - 0.3 * math.sin(math.pi * parte(t, CAI + 0.17, SOBE))
            return ax, ay - alto, sq, 2.0
        f = parte(t, SOBE, SOLTA)
        y = entre(ay, self.alto, suave(f / 0.82))
        x = entre(ax, bx, suave((f - 0.25) / 0.7))
        return x, y + 5 * math.sin(2 * math.pi * BATE_HZ * t) * (f < 0.9), 1.0, 1.5

    def _chegando(self, t: float, i: int) -> list[Peca]:
        """Aos pulos, cada uma do seu lado, olhando para ela."""
        dx, dy = LUGARES[i]
        s = 1 if dx > 0 or (dx == 0 and self.vira > 0) else -1
        ini = 0.05 * i
        f = parte(t, ini, ini + CHEGA - 0.24)
        x = self.ctx.a[0] + dx + s * 150 * (1 - f)
        pulo = salto((f * 2) % 1.0, 26) if f < 1 else 0
        asa = 60.0 if 0 < pulo > 9 else 0.0
        vira = s if f < 1 else (s if t < PULA - 0.1 else self.vira)
        return self.g.pecas(x, self.ctx.a[1] + dy - pulo, vira, asa, nivel=parte(t, ini, ini + 0.12))

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        eu = self.eu
        if t < TENTA and t < PISA:
            gal = [self._chegando(t, i) for i in range(len(LUGARES))]
            f = parte(t, PULA, PISA)
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.12, "expr2:surpresa", (2, 3, 4, 5), 0.07),
                    (PULA, "pulinho", (4, 5, 6, 7), 0.07),
                ),
            )
            y = ay - COSTAS * freia(f) - salto(f, 46)
            ela = self.ela(corpo, (ax, y), frente=f > 0)
            return [*sum(gal[:2], []), ela, *sum(gal[2:], []), *self._soltos(t)]
        if t < SOLTA:
            x, y, sq, treme = self._voo(t)
            parada = t < TENTA or CAI + 0.17 <= t < SOBE
            asa = (lambda i: 0.0) if parada else (lambda i: _bate(t, self.fases[i] * 0.35))
            tras, frente = self._bando(t, x, y, sq, asa, treme)
            corpo = eu.em(
                t,
                (
                    (PISA, "expr2:surpresa", (4, 5, 6), 0.07),
                    (TENTA + 0.1, "pulinho", (6, 7, 8, 9), 0.08),
                    (CAI, "expr2:surpresa", (5, 6, 7, 8), 0.07),
                    (SOBE + 0.25, "pulinho", (5, 6, 7, 8, 9, 10), 0.09),
                ),
            )
            return [*tras, self.ela(corpo, (x, y - COSTAS * sq), frente=True), *frente, *self._soltos(t)]
        # estouram para os lados e ela cai de pé
        f = parte(t, SOLTA, POUSA)
        y = entre(self.alto - COSTAS, by, acelera(f, 1.6))
        corpo = eu.em(
            t,
            (
                (SOLTA, "expr2:surpresa", (6, 7, 8), 0.07),
                (CABECA, "expr2:surpresa", (9, 10), 0.06),
                (CABECA + 0.12, "expr2:rindo", (3, 4, 5, 6, 7, 8, 9, 10), 0.06),
                (FIM - 0.1, "", (0,), 1),
            ),
        )
        out = [self.ela(corpo, (bx, y))]
        meio = self._na_cabeca(t)
        out = [*out, *meio] if t > SOLTA + 0.24 else [*meio, *out]  # passa por trás dela até ficar por cima
        for i, (dx, dy) in enumerate(LUGARES):
            if i != 3:
                out += self._estoura(t, i, dx, dy)
        return [*out, *self._soltos(t)]

    def _estoura(self, t: float, i: int, dx: int, dy: int) -> list[Peca]:
        d = t - SOLTA
        s = 1 if dx > 0 else -1
        x = self.ctx.b[0] + dx + s * (250 + 40 * (i % 2)) * freia(d / 0.8, 1.6)
        y = self.alto + dy - (120 - 25 * i) * math.sin(math.pi * min(1.0, d / 0.75) * 0.8)
        nivel = 1 - parte(d, 0.4, 0.75)
        if nivel <= 0:
            return []
        return self.g.pecas(x, y, -s, _bate(t, self.fases[i], 6), graus=-7.5 * s, nivel=nivel)

    def _na_cabeca(self, t: float) -> list[Peca]:
        """A do meio fica para trás, paira e senta na cabeça dela."""
        bx, by = self.ctx.b
        em_cima = by - self.cabeca
        if t < CABECA:
            f = parte(t, SOLTA, CABECA)
            y = (
                entre(self.alto + 4, em_cima - 60, freia(f / 0.55))
                if f < 0.55
                else entre(em_cima - 60, em_cima, acelera((f - 0.55) / 0.45))
            )
            return self.g.pecas(
                bx + 26 * math.sin(math.pi * f), y, self.vira, _bate(t, 0, 7), frente=t > SOLTA + 0.24
            )
        if t < SAI:
            sq = 1 - 0.34 * math.sin(math.pi * parte(t, CABECA, CABECA + 0.16))
            sq -= (
                0.08 * (math.sin(2 * math.pi * 4 * t) > 0) * (t > CABECA + 0.25)
            )  # ela ri, a galinha balança
            vira = self.vira if t < CABECA + 0.36 else -self.vira
            return self.g.pecas(bx, em_cima, vira, 0.0, sq)
        f = parte(t, SAI, FIM - 0.04)
        return self.g.pecas(
            bx + self.vira * 120 * f,
            em_cima - salto(f * 0.62, 70),
            -self.vira,
            _bate(t, 0, 6),
            nivel=1 - parte(f, 0.45, 1),
        )

    def _soltos(self, t: float) -> list[Peca]:
        return [*self.po.pecas(t), *self.penas.pecas(t)]


# ---------------------------------------------------------------- descer

D_SOBEM, D_PULA, D_PISA, D_PLANA, D_FREIA, D_CHAO, D_DESCE, D_FIM = 0.5, 0.55, 1.05, 1.3, 2.75, 3.15, 3.4, 4.3


class Planar(_Bando):
    """Elas pairam do lado de fora do guarda-corpo, ela pula de braço aberto e o bando plana em curva."""

    def __init__(self, ctx: Ctx, t0: float, g: _Galinha) -> None:
        super().__init__(ctx, t0, g, duracao=D_FIM, entra=D_CHAO, some=D_PISA, volta_ate=D_PULA + 0.1)
        (ax, ay), (bx, by) = ctx.a, ctx.b
        self.fora = ax, ay - 52
        self._penas(5, 0.1, ax, ay, dura=0.4, forca=0.6)
        self._penas(6, D_PISA, ax, ay - 50)
        for i in range(9):
            t = D_PLANA + 0.16 * i
            x, y, *_ = self._voo(t)
            self._penas(1, t, x, y - 20, forca=0.4)
        self._penas(9, D_FREIA + 0.05, bx, by - 30, dura=0.35)
        self._poeira(7, D_CHAO, bx, by)
        self._poeira(3, D_FREIA + 0.1, bx, by)
        self._poeira(3, D_DESCE + 0.22, bx, by)
        self.ultima = topo(self.eu.q("expr2:piscadinha", 4))

    def _voo(self, t: float) -> tuple[float, float, float, float, float]:
        """(x, y do bando, achatadas, tremor, giro)."""
        (x0, y0), (bx, by) = self.fora, self.ctx.b
        if t < D_PISA:
            f = freia(parte(t, 0.0, D_SOBEM))
            return x0, y0 + 90 * (1 - f) + 4 * math.sin(12 * t), 1.0, 1.5, 0.0
        if t < D_PLANA:  # o peso dela: afundam e seguram
            f = parte(t, D_PISA, D_PLANA)
            return x0, y0 + 34 * math.sin(math.pi * f * 0.8), 1 - 0.3 * math.sin(math.pi * f), 2.0, 0.0
        f = parte(t, D_PLANA, D_CHAO)
        fundo = 34 * math.sin(math.pi * 0.8)
        y = entre(y0 + fundo, by, suave(f**0.95))
        onda = math.sin(2 * math.pi * 1.25 * f) * (1 - f) ** 0.6
        vel = math.cos(2 * math.pi * 1.25 * f)
        return (
            entre(x0, bx, suave(f)) - self.ctx.lado * 78 * onda,
            y,
            1.0,
            0.0,
            (-self.ctx.lado * 7.5 * vel if f < 0.8 else 0.0),
        )

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        eu, soltos = self.eu, [*self.po.pecas(t), *self.penas.pecas(t)]
        x, y, sq, treme, graus = self._voo(min(t, D_CHAO))
        if t < D_PISA:
            f = parte(t, D_PULA, D_PISA)
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.1, "expr2:surpresa", (2, 3, 4), 0.07),
                    (0.36, "", (0,), 1),
                    (D_PULA, "pulinho", (4, 5, 6, 7, 8), 0.08),
                ),
            )
            pes = entre(ay, y - COSTAS, f) - salto(f, 95)
            por_fora = f > 0.2 and ay - pes > GUARDA or f > 0.5
            tras, frente = self._bando(t, x, y, sq, lambda i: _bate(t, self.fases[i] * 0.4), treme)
            nivel = parte(t, 0.0, 0.18)
            bando = [Peca(p.px, p.x, p.y, nivel, True) for p in (*tras, *frente)]
            n = len(tras)
            return [*bando[:n], self.ela(corpo, (ax, pes), frente=por_fora), *bando[n:], *soltos]
        if t < D_CHAO:
            if D_PLANA + 0.1 <= t < D_FREIA:  # planando: asa aberta, uma batida de vez em quando

                def asa(i):
                    return 62 + 14 * math.sin(2 * math.pi * (1.6 * t + self.fases[i]))
            else:

                def asa(i):
                    return _bate(t, self.fases[i] * 0.4, 6)

            tras, frente = self._bando(t, x, y, sq, asa, treme, graus=graus)
            corpo = eu.em(
                t,
                (
                    (D_PISA, "expr2:surpresa", (5, 6), 0.07),
                    (D_PLANA, "pulinho", (5, 6, 7, 8, 9, 10), 0.1),
                    (D_FREIA, "expr2:surpresa", (5, 6), 0.07),
                ),
            )
            return [*tras, self.ela(corpo, (x, y - COSTAS * sq), frente=True), *frente, *soltos]
        # no chão: o bando abre e vai embora aos pulos, ela desce do meio
        f = parte(t, D_DESCE - 0.13, D_DESCE + 0.09)
        sq = 1 - 0.36 * math.sin(math.pi * parte(t, D_CHAO, D_CHAO + 0.2))
        corpo = eu.em(
            t,
            (
                (D_CHAO, "expr2:surpresa", (6,), 1),
                (D_DESCE - 0.1, "expr2:piscadinha", tuple(range(1, 16)), 0.055),
                (D_FIM - 0.1, "", (0,), 1),
            ),
        )
        pes = by - COSTAS * sq * (1 - acelera(f)) - (salto(f, 10) if f < 1 else 0)
        tras, frentes = [], []
        for i, (dx, dy) in enumerate(LUGARES):
            ps = self._vai(t, i, dx, dy, sq)
            (tras if i < 2 else frentes).extend(ps)
        return [*tras, self.ela(corpo, (bx, pes)), *frentes, *soltos]

    def _vai(self, t: float, i: int, dx: int, dy: int, sq: float) -> list[Peca]:
        ini = D_DESCE - 0.16 + 0.03 * i
        f = parte(t, ini, ini + 0.7)
        s = 1 if dx > 0 or (dx == 0 and self.vira < 0) else -1
        nivel = 1 - parte(f, 0.6, 1)
        if nivel <= 0:
            return []
        pulo = salto((f * 3) % 1.0, 24) if f > 0 else 0
        return self.g.pecas(
            self.ctx.b[0] + dx + s * 190 * f,
            self.ctx.b[1] + dy - pulo,
            -s if f > 0 else self.vira,
            60.0 if pulo > 8 else 0.0,
            sq if f <= 0 else 1.0,
            nivel=nivel,
        )


# ---------------------------------------------------------------- a troca do ninja

K_PUF, K_TOMBA, K_CHAPEU, K_BATE, K_CHEGA = 0.62, 0.95, 1.0, 1.5, 2.05
K_VESTE, K_SAI, K_FIM = 2.35, 3.35, 3.8
CHAPEU = [(28, 0), (118, 0), (118, 36), (98, 33), (94, 27), (72, 25), (52, 28), (46, 36), (28, 41)]
SEM_CHAPEU = [
    (0, 58),
    (50, 58),
    (46, 36),
    (52, 28),
    (72, 25),
    (94, 27),
    (98, 33),
    (98, 58),
    (146, 58),
    (146, 100),
    (86, 145),
    (84, 219),
    (107, 219),
    (107, 232),
    (42, 232),
    (42, 219),
    (64, 219),
    (64, 145),
    (0, 100),
]
PE_DO_PAU = (74, 231)
ABA = (72, 33)  # o meio da aba do chapéu


class _Espantalho:
    def __init__(self, q: list[np.ndarray]) -> None:
        px = q[0]
        self.corpo = Recorte.de(recortar(px, SEM_CHAPEU), PE_DO_PAU)
        self.chapeu = Recorte.de(recortar(px, CHAPEU), ABA)
        palha = cores(px[126:138, 56:92], 4)
        self.palha = [_fio(c, n, d) for c, n, d in zip(palha, (6, 8, 10, 7), (1, -1, 1, 0), strict=True)]
        self.po = [fofo(c, r) for c, r in zip(palha, (7, 10, 13, 5), strict=True)]


def _fio(cor, n: int, cai: int) -> np.ndarray:
    """Um fio de palha de ``n`` px."""
    px = np.zeros((4, n, 4), np.uint8)
    for x in range(n):
        px[1 + round(cai * (x / n - 0.5) * 2), x] = (*cor, 255)
    return px


class Troca(CenaLeve):
    """Ela pisca, puf: é o espantalho. Ele tomba, o chapéu voa até lá em cima e cai na cabeça dela."""

    usa = ("espantalho",)

    def __init__(self, ctx: Ctx, t0: float, e: _Espantalho) -> None:
        super().__init__(ctx, t0, duracao=K_FIM, entra=K_CHEGA, some=K_PUF, volta_ate=K_PUF - 0.06)
        self.e, self.eu = e, Atriz(ctx)
        self.palha, self.po = Graos(e.palha, fim=K_FIM), Graos(e.po, 0.8, K_FIM)
        (ax, ay), (bx, by), r = ctx.a, ctx.b, ctx.rng
        for t, x, y in ((K_PUF - 0.05, ax, ay), (K_CHEGA - 0.05, bx, by)):
            frente = y == ay
            self.po.soltar(
                r, 64, t, (x - 46, x + 46), (y - 218, y - 8), (-190, 190), (-70, 20), (0.22, 0.6), frente=True
            )
            self.palha.soltar(
                r,
                26,
                t,
                (x - 40, x + 40),
                (y - 200, y - 40),
                (-330, 330),
                (-260, -20),
                (0.5, 0.9),
                g=620,
                chao=y - 2,
                frente=frente,
            )
        cai = ctx.lado * -1
        self.palha.soltar(
            r,
            22,
            K_BATE,
            (ax + cai * 60 - 70, ax + cai * 60 + 130),
            (ay - 40, ay - 6),
            (-220, 220),
            (-300, -80),
            (0.5, 0.9),
            g=900,
            chao=ay - 2,
        )
        self.po.soltar(
            r,
            14,
            K_BATE,
            (ax + min(0, cai * 220), ax + max(0, cai * 220)),
            (ay - 8, ay - 2),
            (-120, 120),
            (-50, -10),
            (0.3, 0.6),
        )
        self.palha.soltar(
            r,
            16,
            1.8,
            (ax + min(0, cai * 200), ax + max(0, cai * 200)),
            (ay - 40, ay - 6),
            (-60, 60),
            (-160, -40),
            (0.4, 0.7),
            g=500,
            chao=ay - 2,
        )
        self.palha.soltar(
            r, 10, K_SAI, (bx - 40, bx + 40), (by - 225, by - 205), (-90, 90), (-60, 20), (0.4, 0.8), g=420
        )
        self.cabeca = topo(self.eu.q("orgulhosa", 8)) - 17

    def _tomba(self, t: float) -> float:
        """Os graus: um instante parado, balança para cá e cai para lá, quica."""
        if t < K_TOMBA:
            return -7.5 * math.sin(math.pi * parte(t, K_PUF + 0.16, K_TOMBA))
        if t < K_BATE:
            return 90 * acelera(parte(t, K_TOMBA, K_BATE), 2.4)
        return 90 - 9 * math.sin(math.pi * parte(t, K_BATE, K_BATE + 0.2))

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        cai = -self.ctx.lado
        out: list[Peca] = []
        if t < K_PUF:
            out.append(
                self.ela(
                    self.eu.em(t, ((0, "", (0,), 1), (0.05, "expr2:piscadinha", tuple(range(2, 14)), 0.05))),
                    (ax, ay),
                )
            )
        elif t < 2.05:
            pe = self.e.corpo.em(
                ax + cai * 10 * parte(t, K_TOMBA, K_BATE),
                ay - 2,
                cai * self._tomba(t),
                nivel=1 - parte(t, 1.75, 2.05),
            )
            out.append(pe)
        if t >= K_CHEGA:
            corpo = self.eu.em(
                t,
                (
                    (K_CHEGA, "orgulhosa", (5, 6, 7, 8), 0.07),
                    (K_VESTE, "expr2:surpresa", (4, 5), 0.06),
                    (K_VESTE + 0.16, "orgulhosa", (8, 9, 10, 11, 12, 13), 0.12),
                    (K_FIM - 0.1, "", (0,), 1),
                ),
            )
            out.append(self.ela(corpo, (bx, by), nivel=0.35 + 0.65 * parte(t, K_CHEGA, K_CHEGA + 0.1)))
        if t >= K_PUF:
            out += self._chapeu(t, cai)
        return [*out, *self.palha.pecas(t), *self.po.pecas(t)]

    def _chapeu(self, t: float, cai: int) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        em_cima = by - self.cabeca
        solto = ax, ay - 2 - (PE_DO_PAU[1] - ABA[1])
        if t < K_CHAPEU:
            a = math.radians(cai * round(self._tomba(t) / 7.5) * 7.5)
            r = PE_DO_PAU[1] - ABA[1]
            return [self.e.chapeu.em(ax + r * math.sin(a), ay - 2 - r * math.cos(a), math.degrees(a))]
        if t < K_VESTE:  # o arco: passa do guarda-corpo e desce devagar, girando
            f = freia(parte(t, K_CHAPEU, K_VESTE), 1.35)
            cx, cy = (solto[0] + bx) / 2, em_cima - 210
            g = 1 - f
            x = g * g * solto[0] + 2 * g * f * cx + f * f * bx
            y = g * g * solto[1] + 2 * g * f * cy + f * f * em_cima
            return [self.e.chapeu.em(x, y, 720 * f * self.ctx.lado)]
        sq = 1 - 0.3 * math.sin(math.pi * parte(t, K_VESTE, K_VESTE + 0.15))
        return [self.e.chapeu.em(bx, em_cima, 0, 1.0, sq, 1 - parte(t, K_SAI, K_SAI + 0.25))]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    g = feita("fazenda", "galinha", GALINHA, _Galinha)
    if g is None:
        return None
    if not ctx.sobe:
        return Planar(ctx, t0, g)
    e = (
        feita("fazenda", "espantalho", ESPANTALHO, _Espantalho)
        if ctx.rng.random() < CHANCE_ESPANTALHO
        else None
    )
    return Voo(ctx, t0, g) if e is None else Troca(ctx, t0, e)


__all__ = ["Planar", "Troca", "Voo", "criar"]

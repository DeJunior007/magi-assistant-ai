"""Aventura: um pedestal sai do chão com um ídolo em cima. Ela pega o ídolo, fica no lugar dele, e o pedestal
vira elevador de templo. Para descer é a armadilha: a coluna despenca, ela fica um instante no ar, e o ídolo
cai de volta no lugar, como se nada tivesse acontecido.

Tudo sai do enfeite ``idolo``: o ídolo, o tampo, a faixa de hieróglifos (repetida, é a coluna) e a base, em
dobro. As lascas são pedaços da própria pedra; o ouro das faíscas é o dele."""

from __future__ import annotations

import math

import numpy as np

from ..subida_carta import Corpo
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

QUADRO = (169, 115)  # h, w
IDOLO = [(16, 0), (98, 0), (98, 58), (92, 74), (85, 80), (85, 96), (28, 96), (28, 80), (22, 74), (16, 58)]
TAMPO = (88, 114, 12, 101)  # y0, y1, x0, x1
PES_DO_IDOLO = (8, 17, 73)  # no tampo: as linhas de cima e as colunas que os pés dele cobriam
FAIXA = (115, 139, 20, 94)
BASE = (138, 157, 13, 102)
VEZES = 2
MEIO = 57  # a coluna do meio do pedestal
PISA = 16  # px do alto do tampo até onde ela pisa
FRENTE = 14  # px que a base avança do pé dela para a frente
FUNDO = 112  # px abaixo do chão em que nem o ídolo aparece
SOBRA = 74  # e acima do piso de cima em que a coluna para (mais, e o ídolo bate no teto)
BAIXINHO = 92  # a altura do pedestal com o ídolo em cima, antes de subir


class _Templo:
    def __init__(self, q: list[np.ndarray]) -> None:
        px = q[0]
        self.idolo = Recorte.de(recortar(px, IDOLO), (MEIO, 95))
        y0, y1, x0, x1 = TAMPO
        tampo = px[y0:y1, x0:x1].copy()
        fim, de, ate = PES_DO_IDOLO
        tampo[:fim, de:ate] = tampo[:fim, de - 3 : de - 2]  # a pedra lisa ao lado, onde estavam os pés
        y0, y1, fx0, fx1 = FAIXA
        faixa = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
        faixa[:, fx0 - x0 : fx1 - x0] = px[y0:y1, fx0:fx1]
        self.coluna = self._dobro(np.concatenate([tampo, *[faixa] * 13]))
        self.tampo = tampo.shape[0] * VEZES
        self.dx = (MEIO - x0) * VEZES
        y0, y1, x0, x1 = BASE
        self.base = Recorte(self._dobro(px[y0:y1, x0:x1].copy()), ((MEIO - x0) * VEZES, (y1 - y0) * VEZES))
        escuro = cores(px, 1, claras=False)[0]
        self.lascas = [
            contornar(px[y : y + h, x : x + w].copy(), escuro)
            for y, x, h, w in ((98, 30, 6, 8), (98, 60, 8, 6), (120, 30, 9, 9), (144, 40, 5, 7))
        ]
        pedra = cores(px[98:112, 20:92], 3)
        self.po = [fofo(c, r) for c, r in zip(pedra, (5, 8, 11), strict=True)]
        self.ouro = [_faisca(c, r) for c, r in zip(cores(px[10:60, 30:85], 3), (2, 3, 4), strict=True)]

    @staticmethod
    def _dobro(px: np.ndarray) -> np.ndarray:
        return px.repeat(VEZES, 0).repeat(VEZES, 1)


def _faisca(cor, r: int) -> np.ndarray:
    """Um brilho em cruz de ``r`` px de ponta."""
    px = np.zeros((2 * r + 1, 2 * r + 1, 4), np.uint8)
    px[r, :] = px[:, r] = (*cor, 255)
    return px


class _Pedestal(CenaLeve):
    usa = ("idolo",)

    def __init__(self, ctx: Ctx, t0: float, g: _Templo, **tempos) -> None:
        super().__init__(ctx, t0, **tempos)
        self.g, self.eu = g, Atriz(ctx)
        self.po = Graos(g.po, 0.75, self.duracao)
        self.lascas = Graos(g.lascas, fim=self.duracao)
        self.ouro = Graos(g.ouro, fim=self.duracao)
        self.chao = max(ctx.a[1], ctx.b[1]) + FRENTE
        self.no_alto = topo(self.eu.q("pulinho", 8)) - 5  # dos pés dela ao pé do ídolo erguido

    def _poeira(self, t0: float, x: float, y: float, n: int, dura: float = 0.0, forca: float = 1.0) -> None:
        for s in (-1, 1):
            self.po.soltar(
                self.ctx.rng,
                n,
                t0,
                (x + s * 50, x + s * 100),
                (y - 8, y + 10),
                (s * 40 * forca, s * 210 * forca),
                (-70 * forca, -8),
                (0.35, 0.7),
                dura=dura,
            )

    def _pedras(self, t0: float, x: float, y: float, n: int, chao: float, dura: float = 0.0) -> None:
        self.lascas.soltar(
            self.ctx.rng,
            n,
            t0,
            (x - 95, x + 95),
            (y - 6, y + 20),
            (-150, 150),
            (-190, -20),
            (0.5, 0.9),
            g=900,
            dura=dura,
            chao=chao,
        )

    def _brilha(self, t0: float, x: float, y: float, n: int, dura: float) -> None:
        self.ouro.soltar(
            self.ctx.rng,
            n,
            t0,
            (x - 58, x + 58),
            (y - 100, y + 4),
            (-14, 14),
            (-26, 4),
            (0.18, 0.4),
            dura=dura,
        )

    def _coluna(self, x: float, chao: float, alto: float) -> list[Peca]:
        """A coluna com o tampo a ``alto`` px do chão, saindo de dentro da base."""
        linhas = round(alto) + FRENTE
        if linhas <= 0:
            return []
        g, y = self.g, round(chao) - round(alto)
        base = g.base.em(x, chao + FRENTE + 8)
        fica = min(linhas, g.base.px.shape[0])  # a base sobe junto só no começo
        base = Peca(base.px[:fica], base.x, round(chao) + FRENTE + 8 - fica)
        return [Peca(g.coluna[:linhas], round(x) - g.dx, y), base]

    def _idolo(self, x: float, y: float, graus: float = 0.0, sy: float = 1.0, nivel: float = 1.0) -> Peca:
        p = self.g.idolo.em(x, y, graus, 1.0, sy, nivel)
        return Peca(p.px[: max(0, self.chao - p.y)], p.x, p.y, nivel)  # dentro do chão não aparece

    def _na_cabeca(self, corpo: Corpo) -> int:
        """Dos pés dela ao pé do ídolo: a altura da cabeça muda com a pose."""
        return topo(corpo) - 5

    def _soltos(self, t: float) -> list[Peca]:
        return [*self.lascas.pecas(t), *self.po.pecas(t), *self.ouro.pecas(t)]


def _treme(t: float, de: float, ate: float, px: float = 3.0) -> float:
    return px * math.copysign(1, math.sin(70 * t)) if de <= t < ate else 0.0


# ---------------------------------------------------------------- subir

SURGE, PULA, POSE, TREME, SOBE = 0.42, 0.62, 0.92, 1.4, 1.62
CHEGA, SALTA, POUSA, GUARDA_O, FIM = 2.75, 2.85, 3.2, 3.8, 4.3


class Elevador(_Pedestal):
    def __init__(self, ctx: Ctx, t0: float, g: _Templo) -> None:
        super().__init__(ctx, t0, g, duracao=FIM, entra=SALTA + 0.2, some=PULA, volta_ate=PULA)
        (ax, ay), (bx, by) = ctx.a, ctx.b
        self.px = ax + ctx.lado * 116
        self.alto = ay - by + SOBRA + PISA
        self._poeira(0.02, self.px, ay, 9, dura=0.35)
        self._pedras(0.05, self.px, ay, 6, ay + 14, dura=0.3)
        self._brilha(POSE, self.px, ay - BAIXINHO - self.no_alto, 14, TREME - POSE)
        self._poeira(POSE, self.px, ay, 4)
        self._poeira(TREME, self.px, ay, 12, dura=0.35)
        self._pedras(TREME, self.px, ay, 12, ay + 14, dura=0.4)
        self._poeira(SOBE, self.px, ay, 12, dura=0.9)
        for i in range(8):  # as lascas que caem da coluna subindo
            t = SOBE + 0.1 + 0.12 * i
            self._pedras(t, self.px, ay - self._altura(t) + 50, 3, ay + 14)
        self._pedras(CHEGA, self.px, by - SOBRA + 50, 10, ay + 14)
        self._poeira(CHEGA, self.px, by - SOBRA + 40, 6)
        self._brilha(POUSA, bx, by - self.no_alto, 22, GUARDA_O + 0.1 - POUSA)
        self._poeira(3.3, self.px, ay, 12, dura=0.45)

    def _altura(self, t: float) -> float:
        """Do chão ao alto do tampo: surge, afunda no clique, treme, dispara, freia no fim e volta."""
        if t < POSE:
            f = parte(t, 0.0, SURGE)
            return BAIXINHO * freia(f) + 8 * math.sin(math.pi * f) - FUNDO * (1 - f)
        baixo = BAIXINHO - 10 * freia(parte(t, POSE, POSE + 0.07))
        if t < SALTA:
            f = parte(t, SOBE, CHEGA)
            return entre(baixo, self.alto, suave(f) * 0.6 + f * 0.4) + 12 * math.sin(
                math.pi * parte(t, CHEGA - 0.06, SALTA)
            )
        return entre(self.alto, -FRENTE, acelera(parte(t, SALTA + 0.06, 3.7), 1.5))

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        eu, alto = self.eu, self._altura(t)
        x = self.px + _treme(t, TREME, SOBE + 0.25)
        cima = ay - alto + PISA
        col = self._coluna(x, ay, alto)
        if t < POSE:  # ela vê, pula em cima e o ídolo pula para a mão dela
            f = parte(t, PULA, POSE)
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.12, "expr2:surpresa", (0, 2, 3, 5), 0.06),
                    (PULA - 0.02, "pulinho", (4, 5, 6, 7), 0.07),
                ),
            )
            ela = self.ela(
                corpo, (entre(ax, self.px, suave(f)), entre(ay, cima, f) - salto(f, 74)), frente=f > 0
            )
            g = parte(t, PULA + 0.02, POSE)
            idolo = self._idolo(self.px, entre(cima, cima - self.no_alto, freia(g)) - salto(g, 60))
            return [*col, idolo, ela, *self._soltos(t)]
        if t < SALTA:
            corpo = eu.em(
                t,
                (
                    (POSE, "pulinho", (7, 8, 9, 10, 11, 12), 0.08),
                    (TREME, "expr2:surpresa", (2, 3, 5, 7), 0.08),
                    (SOBE + 0.3, "pulinho", (5, 6, 7, 8, 9, 10, 11), 0.09),
                ),
            )
            return [
                *col,
                self._erguido(corpo, x, cima, t),
                self.ela(corpo, (x, cima), frente=True),
                *self._soltos(t),
            ]
        f = parte(t, SALTA, POUSA)
        pes = entre(ay - self.alto + PISA, by, f) - salto(f, 76)
        onde = entre(self.px, bx, suave(f))
        corpo = eu.em(
            t,
            (
                (SALTA, "pulinho", (6, 7, 8, 9), 0.08),
                (POUSA, "pulinho", (10, 11, 12, 13), 0.1),
                (GUARDA_O, "happy", (1, 3, 4), 0.1),
                (FIM - 0.1, "", (0,), 1),
            ),
        )
        ela = self.ela(corpo, (onde, pes), frente=f < 0.5)
        idolo = [self._erguido(corpo, onde, pes, t)] if t < GUARDA_O + 0.2 else []
        return [*col, *idolo, ela, *self._soltos(t)]

    def _erguido(self, corpo: Corpo, x: float, pes: float, t: float) -> Peca:
        """Em cima da cabeça, entre as mãos; quica de leve quando ela para."""
        quica = 5 * abs(math.sin(9 * t)) * (TREME <= t < SOBE + 0.3)
        quica -= 44 * math.sin(math.pi * parte(t, CHEGA, POUSA))  # no pulo ela o abaixa: o teto é logo ali
        quica += 12 * math.sin(math.pi * parte(t, POUSA, POUSA + 0.2))
        return self._idolo(
            x, pes - self._na_cabeca(corpo) - quica, nivel=1 - parte(t, GUARDA_O, GUARDA_O + 0.2)
        )


# ---------------------------------------------------------------- descer

D_SURGE, D_PULA, D_POSE, D_TREME, D_CAI, D_FUNDO = 0.5, 0.58, 0.95, 1.38, 1.56, 1.88
D_PERCEBE, D_CHAO, D_IDOLO, D_DESCE, D_FIM = 2.05, 2.5, 2.85, 3.55, 4.3


class Armadilha(_Pedestal):
    def __init__(self, ctx: Ctx, t0: float, g: _Templo) -> None:
        super().__init__(ctx, t0, g, duracao=D_FIM, entra=D_CHAO - 0.06, some=D_PULA + 0.12, volta_ate=D_PULA)
        ay, (bx, by) = ctx.a[1], ctx.b
        self.px = bx - ctx.lado * 116
        self.alto = by - ay + SOBRA + PISA
        self._poeira(0.0, self.px, by, 10, dura=0.4)
        for i in range(4):
            self._pedras(0.05 + 0.1 * i, self.px, by - self._altura(0.05 + 0.1 * i) + 40, 3, by + 14)
        self._brilha(D_POSE, self.px, ay - SOBRA - self.no_alto, 14, D_TREME - D_POSE)
        self._pedras(D_TREME, self.px, ay - SOBRA + 50, 10, by + 14, dura=0.2)
        self._poeira(D_TREME, self.px, ay - SOBRA + 40, 5, dura=0.15)
        self._poeira(D_FUNDO, self.px, by, 22, forca=1.5)
        self._pedras(D_FUNDO, self.px, by - 60, 16, by + 14)
        self._poeira(D_CHAO, bx, by, 10)
        self._poeira(D_IDOLO, self.px, by - BAIXINHO + 20, 6)
        self._brilha(D_IDOLO + 0.05, self.px, by - BAIXINHO + 10, 12, 0.5)
        self._poeira(D_DESCE, self.px, by, 9, dura=0.4)

    def _altura(self, t: float) -> float:
        if t < D_POSE:
            f = parte(t, 0.0, D_SURGE)
            return entre(-FUNDO, self.alto, freia(f, 1.7)) + 16 * math.sin(
                math.pi * parte(t, D_SURGE - 0.12, D_SURGE + 0.08)
            )
        alto = self.alto - 10 * freia(parte(t, D_POSE, D_POSE + 0.07))
        if t < D_FUNDO:
            return entre(alto, BAIXINHO, acelera(parte(t, D_CAI, D_FUNDO), 2.0))
        fica = BAIXINHO + 12 * math.sin(math.pi * parte(t, D_FUNDO, D_FUNDO + 0.16))
        fica -= 9 * math.sin(math.pi * parte(t, D_IDOLO, D_IDOLO + 0.14))
        return entre(fica, -FUNDO, acelera(parte(t, D_DESCE, D_DESCE + 0.5), 1.5))

    def pecas(self, t: float) -> list[Peca]:
        ax, ay = self.ctx.a
        bx, by = self.ctx.b
        eu, alto = self.eu, self._altura(t)
        x = self.px + _treme(t, D_TREME, D_CAI) + _treme(t, D_FUNDO, D_FUNDO + 0.12)
        cima = by - alto + PISA
        col = self._coluna(x, by, alto)
        if t < D_POSE:
            f = parte(t, D_PULA, D_POSE)
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.14, "expr2:surpresa", (0, 2, 3, 5), 0.06),
                    (D_PULA - 0.02, "pulinho", (4, 5, 6, 7), 0.07),
                ),
            )
            pes = entre(ay, cima, f) - salto(f, 84)
            por_fora = ay - pes > GUARDA or f > 0.5
            ela = self.ela(corpo, (entre(ax, self.px, suave(f)), pes), frente=por_fora)
            g = parte(t, D_PULA + 0.06, D_POSE)
            idolo = self._idolo(self.px, entre(cima, cima - self.no_alto, freia(g)) - salto(g, 16))
            return [*col, idolo, ela, *self._soltos(t)]
        parada = by - self.alto + 10 + PISA  # onde os pés dela ficam no ar
        pes = entre(parada, by, acelera(parte(t, D_PERCEBE, D_CHAO), 2.0))
        if t < D_CAI:
            pes = cima
        onde = entre(self.px, bx, parte(t, D_PERCEBE, D_CHAO)) + (x - self.px if t < D_CAI else 0)
        corpo = eu.em(
            t,
            (
                (D_POSE, "pulinho", (7, 8, 9, 10, 11), 0.08),
                (D_TREME, "expr2:surpresa", (2, 3, 5), 0.08),
                (D_CAI, "confused", (3, 4, 6), 0.1),
                (D_PERCEBE - 0.14, "expr2:surpresa", (5, 7, 8, 10, 12), 0.12),
                (D_IDOLO + 0.12, "expr2:envergonhada", (2, 4, 6, 8, 10), 0.09),
                (D_DESCE + 0.1, "expr2:rindo", (2, 4, 5, 7), 0.09),
                (D_FIM - 0.1, "", (0,), 1),
            ),
        )
        ela = self.ela(corpo, (onde, pes), frente=t < D_CHAO)
        return [*col, self._volta(t, corpo, cima, parada), ela, *self._soltos(t)]

    def _volta(self, t: float, corpo: Corpo, cima: float, parada: float) -> Peca:
        """O ídolo fica no ar mais que ela, cai em pé no pedestal e desce com ele."""
        no_ar = parada - self._na_cabeca(self.eu.q("confused", 4))
        if t < D_CAI:
            return self._idolo(self.px + _treme(t, D_TREME, D_CAI), cima - self._na_cabeca(corpo))
        if t < D_IDOLO:
            f = parte(t, D_PERCEBE + 0.24, D_IDOLO)
            return self._idolo(self.px, entre(no_ar, cima, acelera(f)), 360 * suave(f))
        sy = 1 - 0.25 * math.sin(math.pi * parte(t, D_IDOLO, D_IDOLO + 0.14))
        return self._idolo(self.px, cima, sy=sy)


def criar(ctx: Ctx, t0: float) -> Cena | None:
    g = feita("aventura", "idolo", QUADRO, _Templo)
    return None if g is None else (Elevador if ctx.sobe else Armadilha)(ctx, t0, g)


__all__ = ["Armadilha", "Elevador", "criar"]

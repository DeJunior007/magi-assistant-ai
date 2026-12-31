"""esporte: em cima da bola, quicando cada vez mais alto (``specs/condessa-companhia/subidas.md``).

Subir: a bola vem rolando, ela monta agachada em cima e quica três vezes; na terceira passa do guarda-corpo, a
bola bate no corrimão e volta para baixo, e a taça cai na mão dela. Descer: a bola cai do céu na cabeça dela e
foge por cima do guarda-corpo; ela pula atrás, quica nela lá embaixo e chega de joelhos, na comemoração de
gol; a bola volta rolando até o pé dela."""

from __future__ import annotations

import math

import numpy as np

from . import _pancada as p
from .base import Cena, Ctx, Peca, arte

BOLA, TACA = (44, 78), (44, 60)
VISTA = 172  # dali para cima o painel tampa
CORRIMAO = 98  # px do piso até o alto do corrimão
MAO = (57, -210)  # o punho do ``pulinho``, dos pés: a base da taça fica atrás dele
PULO = 13  # px que os pés já sobem no quadro do ``pulinho``
AMASSA = 12  # px que a bola afunda com ela em cima


class _Arte:
    def __init__(self, bola: np.ndarray, taca: list[np.ndarray]) -> None:
        self.bola = p.justa(bola)
        self.d = self.bola.shape[0]
        self.taca = taca
        couro = self.bola[self.bola[..., :3].astype(int).sum(2) > 420][None]
        claro = p.cores(couro, 4) if couro.size else p.cores(self.bola, 4)
        self.po = tuple(claro)
        self.ouro = tuple(p.cores(taca[0][:40], 5)[:4])


class _Esporte(p.CenaDela):
    def __init__(self, ctx: Ctx, t0: float, a: _Arte, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.arte = a
        self.lado = -1 if ctx.lado < 0 else 1
        self.graos: list[p.Grao] = []

    def bola(
        self, x: float, base: float, giro: float, amassa: int = 0, nivel: float = 1.0, frente: bool = True
    ) -> Peca:
        """A bola com o pé em ``base``; ``amassa``: px que ela perde de altura (e ganha de largura)."""
        q = self.girada("bola", self.arte.bola, giro)
        m = (q.shape[0] - self.arte.d) // 2
        q = q[m : m + self.arte.d, m : m + self.arte.d]
        if amassa:
            q = p.escalar(q, 1 + 0.8 * amassa / self.arte.d, 1 - amassa / self.arte.d)
        return Peca(q, round(x) - q.shape[1] // 2, round(base) - q.shape[0], nivel, frente)

    def taca(self, pes, t: float, chega: float, vai: float) -> list[Peca]:
        """A taça cai na mão em ``chega``, brilha e some em ``vai``."""
        if t < chega - 0.3 or t > vai + 0.2:
            return []
        y = pes[1] + MAO[1] - 330 * (1 - p.acelera(p.trecho(t, chega - 0.3, chega), 1.6))
        if chega <= t < chega + 0.12:
            y += 5
        n = int((t - chega - 0.3) / 0.1)
        q = self.arte.taca[n if 0 <= n < len(self.arte.taca) else 0]
        return [
            Peca(
                q, round(pes[0] + MAO[0]) - 22, round(y) - q.shape[0], 1 - p.trecho(t, vai, vai + 0.2), False
            )
        ]


class Subir(_Esporte):
    usa = ("bola", "trofeu")
    ROLA, MONTA = 0.55, 0.85
    #: (começo, fim, altura, quanto do caminho de lado): os quiques; o último passa do guarda-corpo
    QUIQUES = ((0.95, 1.37, 80, 0.12), (1.49, 2.05, 205, 0.4))
    LANCA, TOPO, POUSA = 2.18, 2.78, 3.13

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.ganha = self.POUSA + 0.36
        self.fim = self.ganha + 0.8
        super().__init__(
            ctx,
            t0,
            a,
            duracao=self.fim + 0.25,
            entra=self.POUSA,
            some=self.QUIQUES[0][0],
            volta_ate=self.QUIQUES[0][0],
        )
        de, para, rng = ctx.a, ctx.b, ctx.rng
        self.alto = p.entre(de[0], para[0], 0.9), max(VISTA + 245, para[1] - 128)
        x = de[0]
        for (_ini, fim, _h, f), forca in zip(self.QUIQUES, (0.8, 1.25), strict=True):
            self.graos += p.poeira(rng, fim, p.entre(de[0], para[0], f), de[1], a.po, 16, forca)
        self.graos += p.poeira(rng, self.MONTA, x, de[1], a.po, 10, 0.6)
        self.graos += p.poeira(rng, self.POUSA, para[0], para[1], a.po, 14, 0.8)
        self.graos += p.faiscas(rng, self.ganha, para[0] + MAO[0], para[1] + MAO[1] - 20, a.ouro, 16, 330)

    def _chao(self, t: float) -> tuple[float, float, int]:
        """O x, o pé e o quanto a bola está amassada, com ela em cima (até o último quique)."""
        a, b = self.ctx.a, self.ctx.b
        f0 = 0.0
        for ini, fim, h, f1 in self.QUIQUES:
            if t < ini:
                break
            if t < fim:
                u = p.trecho(t, ini, fim)
                return p.entre(a[0], b[0], p.entre(f0, f1, u)), a[1] - 4 * h * u * (1 - u), 0
            f0 = f1
        return p.entre(a[0], b[0], f0), a[1], AMASSA

    def _bola(self, t: float) -> list[Peca]:
        a, b, s = self.ctx.a, self.ctx.b, self.lado
        if t < self.ROLA + 0.1:  # vem rolando do lado para onde ela vai
            f = p.freia(p.trecho(t, 0, self.ROLA + 0.1), 1.6)
            x = a[0] + s * 330 * (1 - f)
            return [self.bola(x, a[1] + 3, (x - a[0]) * 2.9, nivel=p.trecho(t, 0.0, 0.12))]
        if t < self.LANCA:
            x, base, amassa = self._chao(t)
            if t < self.MONTA:
                amassa = 0
            return [self.bola(x, base + (3 if base == a[1] else 0), (x - a[0]) * 2.9, amassa)]
        if t < self.TOPO:
            x, y = self._sobe(t)
            return [self.bola(x, y, (x - a[0]) * 2.9)]
        x0 = self.alto[0]
        bate, chao = self.TOPO + 0.26, self.TOPO + 1.05
        x1, x2 = b[0] + s * 92, b[0] + s * 190
        if t < bate:  # cai no corrimão
            x, y = p.parabola(
                (x0, self.alto[1] + self.arte.d),
                (x1, b[1] - CORRIMAO),
                self.alto[1] + self.arte.d,
                p.trecho(t, self.TOPO, bate),
            )
            return [self.bola(x, y, t * 500 * s)]
        if t < chao:  # e volta lá para baixo
            x, y = p.parabola(
                (x1, b[1] - CORRIMAO), (x2, a[1]), b[1] - CORRIMAO - 62, p.trecho(t, bate, chao)
            )
            return [self.bola(x, y, t * 500 * s, 8 if t < bate + 0.05 else 0)]
        if t < chao + 1.0:
            dt = t - chao
            x = x2 + s * 150 * p.freia(p.trecho(dt, 0, 1.0))
            quica = 46 * abs(math.cos(math.pi * (dt / 0.42 + 0.5))) * math.exp(-2.6 * dt)
            return [
                self.bola(x, a[1] - quica, t * 400 * s, 7 if dt < 0.05 else 0, 1 - p.trecho(dt, 0.7, 1.0))
            ]
        return []

    def _sobe(self, t: float) -> tuple[float, float]:
        """O pé da bola no lance que passa do guarda-corpo."""
        f = p.trecho(t, self.LANCA, self.TOPO)
        x0 = p.entre(self.ctx.a[0], self.ctx.b[0], self.QUIQUES[-1][3])
        return p.entre(x0, self.alto[0], f), p.entre(
            self.ctx.a[1], self.alto[1] + self.arte.d, p.freia(f, 1.9)
        )

    def _ela(self, t: float) -> list[Peca]:
        a, b, d = self.ctx.a, self.ctx.b, self.arte.d
        baixa = self.para_la("fogueira:sentar")
        if t < self.ROLA:
            c = self.tocar(
                (
                    (0.0, "", 0),
                    (0.1, self.para_la("virar"), 2),
                    (0.2, self.para_la("virar"), 3),
                    (self.ROLA - 0.12, baixa, 3),
                ),
                t,
            )
            return [self.ela(c, a)]
        if t < self.MONTA:  # o pulinho para cima da bola
            f = p.trecho(t, self.ROLA, self.MONTA)
            _x, y = p.parabola(a, (a[0], a[1] - d + 6), a[1] - d - 34, f)
            return [self.ela(self.corpo("pulinho", 6), (a[0], y), 1.0, True)]
        if t < self.LANCA:
            x, base, amassa = self._chao(t)
            no_ar = amassa == 0
            u = next((p.trecho(t, i, f) for i, f, *_ in self.QUIQUES if i <= t < f), 0.0)
            solta = no_ar and 0.15 < u < 0.75
            c = self.corpo("pulinho", 6) if solta else self.corpo(baixa, 4 if no_ar else 5)
            folga = 10 * math.sin(math.pi * u) if no_ar else 0  # no alto ela descola da bola
            y = base - d + amassa + 3 - folga + (PULO if solta else 0)
            return [self.ela(c, (x - 4 * self.lado, y), 1.0, True)]
        if t < self.TOPO:
            x, y = self._sobe(t)
            f = p.trecho(t, self.LANCA, self.TOPO)
            return [
                self.ela(
                    self.corpo("pulinho", 6 if f > 0.1 else 3),
                    (x, y - d + 3 - 16 * f + (PULO if f > 0.1 else 0)),
                    1.0,
                    True,
                )
            ]
        if t < self.POUSA:
            f = p.trecho(t, self.TOPO, self.POUSA)
            x, y = p.entre(self.alto[0], b[0], f), p.entre(self.alto[1], b[1], p.acelera(f))
            return [self.ela(self.corpo("pulinho", 8), (x, y), 1.0, y < b[1] - CORRIMAO)]
        dt = t - self.POUSA
        if dt < 0.14:
            return [self.ela(self.corpo(baixa, 4), b)]
        if t < self.fim:
            i = 3 if dt < 0.2 else 4 if dt < 0.26 else 6 + int((t - self.POUSA) / 0.15) % 5
            tranco = 3 if self.ganha <= t < self.ganha + 0.1 else 0
            return [self.ela(self.corpo("pulinho", i), (b[0], b[1] + tranco))]
        c = self.tocar(((0.0, "pulinho", 3), (0.08, "happy", 0), (0.18, "", 0)), t - self.fim)
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        return [
            *self._bola(t),
            *self.taca(self.ctx.b, t, self.ganha, self.fim - 0.1),
            *self._ela(t),
            *p.graos(self.graos, t),
        ]


class Descer(_Esporte):
    usa = ("bola",)
    BONC, PULA, PASSA, QUICA, JOELHO, PARA = 0.4, 1.0, 1.35, 1.8, 2.4, 3.0

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.fim = self.PARA + 1.2
        super().__init__(
            ctx, t0, a, duracao=self.fim + 0.1, entra=self.PARA, some=self.PULA + 0.05, volta_ate=self.PULA
        )
        de, para, rng, s = ctx.a, ctx.b, ctx.rng, self.lado
        self.x_quica, self.x_joelho = para[0] - s * 176, para[0] - s * 118
        self.passa = p.entre(de[0], self.x_quica, 0.45), de[1] - 124
        self.testa = de[0], de[1] - 226
        self.graos += p.faiscas(rng, self.BONC, de[0], de[1] - 224, a.po, 10, 260, (180, 360))
        self.graos += p.poeira(rng, self.QUICA, self.x_quica, para[1], a.po, 24, 1.4)
        self.graos += p.poeira(rng, self.JOELHO, self.x_joelho, para[1], a.po, 16, 1.0)
        for k in range(40):  # o rastro dos joelhos
            q = self.JOELHO + (self.PARA - self.JOELHO) * 0.8 * k / 40
            x = self._desliza(q) + s * 26
            self.graos.append(
                p.Grao(
                    q,
                    x,
                    para[1] - 3,
                    -s * float(rng.uniform(20, 130)),
                    -float(rng.uniform(10, 90)),
                    float(rng.uniform(0.25, 0.55)),
                    float(rng.uniform(3, 7)),
                    -0.6,
                    a.po,
                    freio=3.0,
                    chao=para[1],
                )
            )

    def _desliza(self, t: float) -> float:
        return p.entre(self.x_joelho, self.ctx.b[0], p.freia(p.trecho(t, self.JOELHO, self.PARA), 2.4))

    def _bola(self, t: float) -> list[Peca]:
        b, s = self.ctx.b, self.lado
        giro = t * 420 * s
        if t < self.BONC - 0.28:
            return []
        if t < self.BONC:
            f = p.trecho(t, self.BONC - 0.28, self.BONC)
            return [self.bola(self.testa[0], p.entre(VISTA - 20, self.testa[1], p.acelera(f, 1.4)), giro)]
        cai = 1.12
        if t < cai:  # da cabeça dela por cima do guarda-corpo até o piso de baixo
            f = p.trecho(t, self.BONC, cai)
            x, y = p.parabola(self.testa, (self.x_quica, b[1]), max(VISTA + 42, self.testa[1] - 62), f)
            return [self.bola(x, y, giro, 9 if t < self.BONC + 0.06 else 0)]
        if t < self.QUICA:  # quica sozinha e está no chão quando ela chega
            u = p.trecho(t, cai, self.QUICA)
            return [self.bola(self.x_quica, b[1] - 4 * 120 * u * (1 - u), giro, 8 if u < 0.08 else 0)]
        if t < self.QUICA + 0.13:
            return [self.bola(self.x_quica, b[1] + 3, giro, 18)]
        volta = self.PARA + 0.15
        if t < volta:  # espirra para o alto e vem atrás dela
            f = p.trecho(t, self.QUICA + 0.13, volta)
            x, y = p.parabola((self.x_quica, b[1]), (b[0] - s * 112, b[1]), b[1] - 300, f)
            return [self.bola(x, y, giro)]
        dt = t - volta
        x = b[0] - s * p.entre(112, 52, p.freia(p.trecho(dt, 0, 0.5)))
        quica = 40 * abs(math.sin(math.pi * dt / 0.3)) * math.exp(-5 * dt) if dt < 0.6 else 0
        return [self.bola(x, b[1] + 2 - quica, x * 2.9, 0, 1 - p.trecho(t, self.fim - 0.3, self.fim))]

    def _ela(self, t: float) -> list[Peca]:
        a, b, d = self.ctx.a, self.ctx.b, self.arte.d
        baixa = self.para_la("fogueira:sentar")
        if t < self.PULA:
            c = self.tocar(
                (
                    (0.0, "", 0),
                    (self.BONC, "expr2:rindo", 11),
                    (self.BONC + 0.25, "expr2:surpresa", 6),
                    (self.PULA - 0.25, baixa, 4),
                    (self.PULA - 0.12, baixa, 5),
                ),
                t,
            )
            return [self.ela(c, (a[0], a[1] + (5 if self.BONC <= t < self.BONC + 0.1 else 0)))]
        if t < self.PASSA:
            f = p.trecho(t, self.PULA, self.PASSA)
            x, y = p.entre(a[0], self.passa[0], p.acelera(f, 1.6)), p.entre(a[1], self.passa[1], p.freia(f))
            return [self.ela(self.corpo("pulinho", 6), (x, y), 1.0, y < a[1] - CORRIMAO)]
        em_cima = b[1] - d + 18
        if t < self.QUICA:
            f = p.trecho(t, self.PASSA, self.QUICA)
            x, y = p.entre(self.passa[0], self.x_quica, f), p.entre(self.passa[1], em_cima, p.acelera(f, 1.8))
            return [
                self.ela(self.corpo("pulinho", 6) if f < 0.55 else self.corpo(baixa, 5), (x, y), 1.0, True)
            ]
        if t < self.QUICA + 0.13:
            return [self.ela(self.corpo(baixa, 5), (self.x_quica, em_cima + 3), 1.0, True)]
        if t < self.JOELHO:
            f = p.trecho(t, self.QUICA + 0.13, self.JOELHO)
            pes = p.parabola((self.x_quica, em_cima), (self.x_joelho, b[1]), b[1] - 118, f)
            return [
                self.ela(
                    self.corpo("pulinho", 6) if f < 0.7 else self.corpo(self.para_la("fogueira:levantar"), 2),
                    pes,
                    1.0,
                    True,
                )
            ]
        if t < self.PARA + 0.3:
            return [
                self.ela(
                    self.corpo(self.para_la("fogueira:levantar"), 2),
                    (self._desliza(t), b[1]),
                    1.0,
                    t < self.PARA,
                )
            ]
        lev = self.para_la("fogueira:levantar")
        c = self.tocar(
            (
                (0.0, lev, 3),
                (0.1, lev, 4),
                (0.2, lev, 5),
                (0.3, "pulinho", 3),
                (0.4, "pulinho", 6),
                (0.55, "pulinho", 9),
                (0.75, "pulinho", 3),
                (0.88, "", 0),
            ),
            t - self.PARA - 0.3,
        )
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        return [*self._bola(t), *self._ela(t), *p.graos(self.graos, t)]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    bola, taca = arte("esporte", "bola"), arte("esporte", "trofeu")
    if not bola or not taca or bola[0].shape[:2] != BOLA[::-1] or taca[0].shape[:2] != TACA[::-1]:
        return None
    return (Subir if ctx.sobe else Descer)(ctx, t0, _Arte(bola[0], taca))

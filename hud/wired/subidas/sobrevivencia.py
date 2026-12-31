"""Sobrevivência: um lampião desce pelas cordas, o escuro fecha em volta e a luz falha. A cada apagão ela está
noutro lugar; no último só os olhos sobem, e quando a chama volta ela já está lá em cima, parada, de costas.

Para descer é o lampião que leva o susto: ela some, ele desce procurando, e ela aparece do lado dele. A luz
apaga no máximo duas vezes por segundo. O escuro é pontilhado, da cor do contorno do lampião, só em volta."""

from __future__ import annotations

import math

import numpy as np

from .. import acessorio_magia as magia
from ..subida_carta import Corpo
from ._roca import Atriz, CenaLeve, Recorte, acelera, cores, entre, feita, freia, grao, parte, preso, suave
from .base import Cena, Ctx, Peca

LAMPIAO = (190, 76)  # h, w do quadro
CORDAS = 60  # as primeiras linhas são só as duas cordas: repetem até o alto da tela
CHAMA = (37, 140)
FUNDO = (37, 188)
VIDRO = (slice(108, 153), slice(20, 56))
AO_LADO = 112  # px dela ao lampião, sempre do lado de fora: o do enfeite fica entre um ponto e o outro
PENDURA = 78  # px do chão ao fundo dele
RAIO = (304, 240)  # o escuro (meia largura, meia altura), em volta da chama
PASSOS_LUZ = 6


class _Lampiao:
    def __init__(self, q: list[np.ndarray]) -> None:
        self.aceso = [Recorte(a[CORDAS:], (FUNDO[0], FUNDO[1] - CORDAS)) for a in q]
        self.corda = q[0][:CORDAS].copy()
        self.apagado = Recorte(self._apagar(q[0])[CORDAS:], (FUNDO[0], FUNDO[1] - CORDAS))
        self.breu = cores(q[0], 1, claras=False)[0]
        self.brasa = grao(cores(q[0], 1)[0], 3)
        rx, ry = RAIO
        y, x = np.ogrid[-ry:ry, -rx:rx]
        self._longe = np.sqrt((x / rx) ** 2 + (y / ry) ** 2).astype(np.float32)  # da chama: 0 a 1 na borda
        self._escuros: dict[int, np.ndarray] = {}

    @staticmethod
    def _apagar(px: np.ndarray) -> np.ndarray:
        """O quadro sem a chama: os px claros e quentes viram o vidro mais escuro da própria arte."""
        px = px.copy()
        v = px[VIDRO]
        c = v[..., :3].astype(int)
        quente = (c[..., 0] - c[..., 2] > 45) & (c[..., 1] > 110)
        frio = v[~quente & (v[..., 3] > 0)]
        if len(frio):
            v[quente, :3] = np.median(frio[:, :3], axis=0).astype(np.uint8)
            v[..., :3] = (v[..., :3] * 0.6).astype(np.uint8)
        return px

    def escuro(self, luz: float) -> np.ndarray:
        """O breu pontilhado, com o furo da ``luz`` (0 a 1) no meio."""
        n = round(preso(luz) * PASSOS_LUZ)
        r = self._escuros.get(n)
        if r is None:
            nivel = np.minimum(1, (1 - self._longe) / 0.42)
            if n:
                nivel *= np.clip((self._longe - 0.62 * n / PASSOS_LUZ) / 0.16, 0, 1)
            h, w = nivel.shape
            fica = np.tile(magia.BAYER, (h // magia.LADO, w // magia.LADO)) < nivel * magia.NIVEIS
            r = np.zeros((h, w, 4), np.uint8)
            r.view(np.uint32)[..., 0][fica] = np.array([*self.breu, 255], np.uint8).view(np.uint32)[0]
            self._escuros[n] = r
        return r


def _olhos(c: Corpo, aberto: float = 1.0) -> tuple[np.ndarray, int, int] | None:
    """Só os olhos dela (o branco e a íris), recortados do quadro; ``aberto``: o quanto dá para ver."""
    (rx, ry), partes = c.ref, []
    for x0, x1 in ((-32, -19), (-10, 8)):
        y0, y1 = ry - 187, ry - 173
        if rx + x0 < 0 or y0 < 0 or rx + x1 > c.px.shape[1]:
            return None
        f = c.px[y0:y1, rx + x0 : rx + x1]
        cor = f[..., :3].astype(int)
        branco = (cor.min(2) > 165) | (cor[..., 0] - cor[..., 1] > 75) & (cor[..., 1] < 110)
        partes.append((x0, np.where((branco & (f[..., 3] > 0))[..., None], f, 0)))
    out = np.zeros((14, 40, 4), np.uint8)
    for x0, f in partes:
        out[:, x0 + 32 : x0 + 32 + f.shape[1]] = f
    fecha = round(7 * (1 - aberto))
    if fecha:
        out[:fecha] = out[14 - fecha :] = 0
    return out, -32, -187


class _Breu(CenaLeve):
    """O lampião nas cordas, a luz, o escuro e os olhos."""

    usa = ("lampiao",)

    def __init__(self, ctx: Ctx, t0: float, g: _Lampiao, **tempos) -> None:
        super().__init__(ctx, t0, **tempos)
        self.g, self.eu = g, Atriz(ctx)

    def _lampiao(self, t: float, x: float, y: float, luz: float, nivel: float = 1.0) -> list[Peca]:
        """Pendurado do alto da tela; ``x``, ``y``: o fundo dele."""
        g, out = self.g, []
        topo = round(y) - (FUNDO[1] - CORDAS)
        while topo > 0:
            h = min(CORDAS, topo)
            out.append(Peca(g.corda[CORDAS - h :], round(x) - FUNDO[0], topo - h, nivel))
            topo -= h
        r = g.aceso[int(t * 12) % len(g.aceso)] if luz > 0.12 else g.apagado
        p = r.em(x, y, nivel=nivel)
        fora = max(0, -p.y)  # o que ainda está acima da tela
        return [*out, Peca(p.px[fora:], p.x, p.y + fora, nivel)]

    def _escuro(self, x: float, y: float, luz: float, nivel: float) -> list[Peca]:
        """O breu em volta do lampião (``y``: o fundo dele)."""
        if nivel <= 0:
            return []
        cima = round(y) - (FUNDO[1] - CHAMA[1]) - RAIO[1]
        corta = max(0, -cima)
        return [Peca(self.g.escuro(luz)[corta:], round(x) - RAIO[0], cima + corta, nivel)]

    def _par(self, pes: tuple[float, float], aberto: float = 1.0) -> list[Peca]:
        r = _olhos(self.eu.q("expr2:surpresa", 6), aberto) if aberto > 0.05 else None
        return [Peca(r[0], round(pes[0]) + r[1], round(pes[1]) + r[2])] if r else []


def _falha(t: float, apaga: float, acende: float) -> float:
    """A luz em volta de um apagão: treme antes, some de vez, volta de um golpe e assenta."""
    if t < apaga - 0.14:
        return 1.0
    if t < apaga:
        return 0.85
    if t < acende:
        return 0.0
    return entre(0.7, 1.0, parte(t, acende, acende + 0.12))


# ---------------------------------------------------------------- subir

DESCE, BREU = 0.6, 0.5
A1, L1, A2, L2, A3, L3 = 0.98, 1.24, 1.68, 1.96, 2.3, 3.14  # apaga e acende, três vezes
VIRA, EMBORA, FIM = 3.5, 3.72, 4.4


class Subir(_Breu):
    def __init__(self, ctx: Ctx, t0: float, g: _Lampiao) -> None:
        super().__init__(ctx, t0, g, duracao=FIM, entra=L3, some=A2, volta_ate=A1)

    def _onde(self, t: float) -> tuple[float, float]:
        """O fundo do lampião: cai, quica nas cordas, balança; no último apagão é puxado para cima."""
        (ax, ay), (bx, by), s = self.ctx.a, self.ctx.b, self.ctx.lado
        y = entre(-20, ay - PENDURA, freia(parte(t, 0, DESCE), 2.4))
        y += 16 * math.sin(math.pi * parte(t, DESCE * 0.75, DESCE + 0.2))
        x = ax - s * AO_LADO + 7 * math.sin(4.2 * t) * parte(t, 0.3, 0.8)
        if t >= A3:
            f = suave(parte(t, A3 + 0.1, L3 - 0.12))
            x, y = entre(x, bx + s * AO_LADO, f), entre(y, by - PENDURA, f)
        if t >= EMBORA:
            y = entre(y, -20, acelera(parte(t, EMBORA, FIM - 0.1), 2.2))
        return x, y

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by), s = self.ctx.a, self.ctx.b, self.ctx.lado
        x, y = self._onde(t)
        luz = min(_falha(t, A1, L1), _falha(t, A2, L2), _falha(t, A3, L3))
        lamp = self._lampiao(t, x, y, luz)
        nivel = parte(t, BREU, BREU + 0.3) * (1 - parte(t, VIRA, VIRA + 0.45))
        sobe = suave(parte(t, A3 + 0.12, L3 - 0.2))
        breu = self._escuro(x, y, luz, nivel)
        eu, ela, olhos = self.eu, [], []
        if t < A1:  # ela olha para o lampião que chegou
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.25, "expr2:surpresa", (0, 2, 3, 5, 7), 0.07),
                    (0.74, "alert", (0, 1), 0.07),
                ),
            )
            ela = [self.ela(corpo, (ax, ay), frente=False)]
        elif t < L1:
            ela, olhos = (
                [self.ela(eu.q("alert", 1), (ax, ay))],
                self._par((ax, ay), self._pisca(t, A1 + 0.12)),
            )
        elif t < A2:  # um passo mais perto, de costas, quieta
            ela = [self.ela(eu.q("costas2:costas", 0), (ax + s * 26, ay))]
        elif t < L2:  # os olhos onde ela não podia estar: no alto
            olhos = self._par((ax + s * 10, ay - 66))
        elif t >= A3 and t < L3:  # só os olhos, subindo
            olhos = self._par(
                (entre(ax, bx, sobe), entre(ay, by, sobe)),
                self._pisca(t, L3 - 0.3) * parte(t, A3, A3 + 0.1) * (1 - parte(t, L3 - 0.1, L3 - 0.03)),
            )
        elif t >= L3:
            corpo = eu.em(
                t,
                (
                    (L3, "costas2:costas", (0,), 1),
                    (VIRA, "costas2:desvirar-costas", tuple(range(10)), 0.033),
                    (VIRA + 0.33, "expr2:piscadinha", (2, 4, 6, 9, 11, 13), 0.07),
                    (FIM - 0.07, "", (0,), 1),
                ),
            )
            ela = [self.ela(corpo, (bx, by))]
        return [*ela, *lamp, *breu, *self._acesa(lamp, luz), *olhos]

    @staticmethod
    def _pisca(t: float, quando: float) -> float:
        return abs(parte(t, quando - 0.06, quando + 0.06) * 2 - 1) if abs(t - quando) < 0.06 else 1.0

    @staticmethod
    def _acesa(lamp: list[Peca], luz: float) -> list[Peca]:
        """Aceso, o lampião fica por cima do breu."""
        return lamp[-1:] if luz > 0.12 else []


# ---------------------------------------------------------------- descer

D_CHEGA, D_A1, D_L1, D_PROCURA, D_BAIXO, D_A2, D_L2 = 0.5, 0.85, 1.15, 1.6, 2.3, 2.5, 3.0
D_RI, D_FOGE, D_FIM = 3.3, 3.25, 4.2


class Descer(_Breu):
    def __init__(self, ctx: Ctx, t0: float, g: _Lampiao) -> None:
        super().__init__(ctx, t0, g, duracao=D_FIM, entra=D_L2, some=D_A1 + 0.05, volta_ate=D_A1)

    def _onde(self, t: float) -> tuple[float, float]:
        """Ele chega, ela some; olha para um lado, para o outro, desce procurando e foge do susto."""
        (ax, ay), (bx, by), s = self.ctx.a, self.ctx.b, self.ctx.lado
        y = entre(-20, ay - PENDURA, freia(parte(t, 0, D_CHEGA), 2.4))
        y += 14 * math.sin(math.pi * parte(t, D_CHEGA * 0.75, D_CHEGA + 0.2))
        x = ax - s * AO_LADO
        x += -s * 34 * math.sin(2 * math.pi * parte(t, D_L1 + 0.05, D_PROCURA + 0.05))
        f = suave(parte(t, D_PROCURA, D_BAIXO))
        x, y = entre(x, bx + s * AO_LADO, f), entre(y, by - PENDURA, f)
        x += 16 * math.sin(math.pi * 2 * parte(t, D_BAIXO - 0.1, D_A2 + 0.1))
        if t >= D_L2:  # o susto: pula, treme e some para cima
            x += s * 30 * freia(parte(t, D_L2, D_L2 + 0.12)) + 5 * math.sin(75 * t) * (
                1 - parte(t, D_L2, D_FOGE + 0.2)
            )
            y -= 26 * freia(parte(t, D_L2, D_L2 + 0.1))
            y = entre(y, -20, acelera(parte(t, D_FOGE, D_FOGE + 0.6), 2.0))
        return x, y

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        x, y = self._onde(t)
        luz = min(_falha(t, D_A1, D_L1), _falha(t, D_A2, D_L2))
        lamp = self._lampiao(t, x, y, luz)
        nivel = parte(t, 0.4, 0.7) * (1 - parte(t, D_L2 + 0.25, D_L2 + 0.65))
        breu = self._escuro(x, y, luz, nivel)
        eu, ela, olhos = self.eu, [], []
        if t < D_A1:
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.2, "alert", (0, 1), 0.07),
                    (D_A1 - 0.22, "expr2:piscadinha", (2, 6, 9), 0.07),
                ),
            )
            ela = [self.ela(corpo, (ax, ay))]
        elif t < D_L1:  # os olhos fecham devagar e pronto, sumiu
            olhos = self._par((ax, ay), 1 - parte(t, D_A1 + 0.1, D_L1 - 0.06))
            if t < D_A1 + 0.05:
                ela = [self.ela(eu.q("expr2:piscadinha", 9), (ax, ay))]
        elif D_A2 <= t < D_L2:  # abrem bem do lado dele
            olhos = self._par((bx, by), parte(t, D_A2 + 0.1, D_A2 + 0.3))
        elif t >= D_L2:
            d = t - D_L2
            alto = 34 * math.sin(math.pi * min(1.0, d / 0.26))
            corpo = eu.em(
                t,
                (
                    (D_L2, "pulinho", (6, 7, 8, 9), 0.08),
                    (D_RI, "expr2:rindo", (2, 4, 5, 7, 5, 7, 9, 11), 0.09),
                    (D_FIM - 0.07, "", (0,), 1),
                ),
            )
            ela = [self.ela(corpo, (bx, by - alto))]
        return [*ela, *lamp, *breu, *Subir._acesa(lamp, luz), *olhos]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    g = feita("sobrevivencia", "lampiao", LAMPIAO, _Lampiao)
    return None if g is None else (Subir if ctx.sobe else Descer)(ctx, t0, g)


__all__ = ["Descer", "Subir", "criar"]

"""Narrativa: um livro gigante abre no chão, ela mergulha na página e vira texto: a frase "ERA UMA VEZ UMA
CONDESSA" voa letra por letra até o livro de cima, e ela salta de dentro dele. Para descer, o livro a engole,
fecha, pula o guarda-corpo, cai no chão e a cospe; aí vem o "FIM".

O livro aberto é o enfeite (``livros``), o fechado é a capa do ``diario-e-pena``, em dobro. As letras são de
poucos px, na tinta e no papel das páginas."""

from __future__ import annotations

import math

import numpy as np

from .. import acessorio_magia as magia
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
)
from .base import Cena, Ctx, Peca

LIVRO = (77, 137)  # h, w do quadro
DIARIO = (113, 184)
ABERTO = [(0, 0), (137, 0), (137, 61), (0, 61)]  # sem a prateleira
CAPA = [(28, 46), (71, 51), (72, 58), (62, 78), (56, 98), (18, 99), (18, 106), (9, 106), (9, 60), (22, 56)]
LOMBADA = (68, 61)
VEZES = 2
FRENTE = 36  # px que o livro avança do pé dela para a frente
PAGINA = 13  # e a altura, dos pés dela, da linha em que ela some na página
FUNDO = 246  # px até ela sumir inteira
FRASE = "ERA UMA VEZ UMA CONDESSA"
LETRAS = {
    "A": "01110100011000111111100011000110001",
    "C": "01110100011000010000100001000101110",
    "D": "11110100011000110001100011000111110",
    "E": "11111100001000011110100001000011111",
    "F": "11111100001000011110100001000010000",
    "I": "11111001000010000100001000010011111",
    "M": "10001110111010110101100011000110001",
    "N": "10001110011010110011100011000110001",
    "O": "01110100011000110001100011000101110",
    "R": "11110100011000111110101001001010001",
    "S": "01111100001000001110000010000111110",
    "U": "10001100011000110001100011000101110",
    "V": "10001100011000110001100010101000100",
    "Z": "11111000010001000100010001000011111",
}


def _dobro(px: np.ndarray, vezes: int = VEZES) -> np.ndarray:
    return px.repeat(vezes, 0).repeat(vezes, 1)


class _Livro:
    def __init__(self, q: list[np.ndarray]) -> None:
        eixo = LOMBADA[0] * VEZES, LOMBADA[1] * VEZES
        self.aberto = [Recorte(_dobro(recortar(a, ABERTO)), eixo) for a in q]
        papel = q[0][14:44, 30:52]
        self.papel, self.tinta = cores(papel, 1)[0], cores(q[0], 1, claras=False)[0]
        self.letras = {c: self._letra(b) for c, b in LETRAS.items()}
        self.grandes = {c: _dobro(self.letras[c]) for c in "FIM"}
        # pedaços da própria página, com o texto dela
        self.pedacos = [
            contornar(q[0][y : y + h, x : x + w].copy(), self.tinta)
            for x, y, w, h in ((24, 14, 12, 8), (38, 20, 9, 10), (92, 14, 13, 8), (100, 26, 10, 9))
        ]
        self.po = [fofo(c, r) for c, r in zip(cores(papel, 3), (4, 6, 8), strict=True)]
        self._pocas: dict[int, np.ndarray] = {}

    def _letra(self, bits: str) -> np.ndarray:
        px = np.zeros((7, 5, 4), np.uint8)
        px[np.array([b == "1" for b in bits]).reshape(7, 5)] = (*self.papel, 255)
        return contornar(_dobro(px, 3), self.tinta)

    def poca(self, f: float) -> np.ndarray:
        """A tinta aberta na página: uma elipse de borda pontilhada."""
        n = max(1, round(f * 8))
        r = self._pocas.get(n)
        if r is None:
            y, x = np.mgrid[-15:16, -80:81]
            d = np.hypot(x / (80 * n / 8), y / (15 * n / 8))
            r = np.zeros((31, 161, 4), np.uint8)
            r[magia.BAYER[y % magia.LADO, x % magia.LADO] < np.clip((1 - d) / 0.3, 0, 1) * magia.NIVEIS] = (
                *self.tinta,
                255,
            )
            self._pocas[n] = r
        return r


def _capa(q: list[np.ndarray]) -> Recorte:
    """O livro fechado, com o eixo no meio dele."""
    r = Recorte.de(_dobro(recortar(q[0], CAPA)), (0, 0))
    h, w = r.px.shape[:2]
    return Recorte(r.px, (w / 2, h / 2))


class _Pagina(CenaLeve):
    """O livro no chão, a tinta e ela entrando e saindo da página."""

    usa = ("livros",)

    def __init__(self, ctx: Ctx, t0: float, g: _Livro, **tempos) -> None:
        super().__init__(ctx, t0, **tempos)
        self.g, self.eu = g, Atriz(ctx)
        letras = [g.letras[c] for c in "AEMUZN"]
        self.soltas = Graos([*letras, *g.pedacos], fim=self.duracao)
        self.po = Graos(g.po, 0.75, self.duracao)

    def caixas(self) -> list[tuple[int, int, int, int]]:
        """O livro é mais largo que ela: a frente do piso vai por cima dele todo."""
        return [(x - 90, y, w + 180, h + 40) for x, y, w, h in super().caixas()]

    def _espirra(self, t0: float, x: float, y: float, n: int = 16) -> None:
        self.soltas.soltar(
            self.ctx.rng,
            n,
            t0,
            (x - 50, x + 50),
            (y - 20, y - 8),
            (-240, 240),
            (-330, -120),
            (0.5, 0.95),
            g=560,
            dura=0.12,
        )

    def _livro(self, t: float, x: float, y: float, f: float) -> list[Peca]:
        """``f``: 0 fechado em pé, 1 aberto. As páginas passam enquanto abre."""
        if f <= 0.02:
            return []
        i = int(t * 16) % (len(self.g.aberto) - 1) + 1 if len(self.g.aberto) > 1 else 0
        sx, sy = max(0.1, f), 1 + 0.4 * max(0.0, 1 - f) - 0.25 * max(0.0, f - 1)
        return [self.g.aberto[i].em(x, y + FRENTE, sx=sx, sy=sy, frente=False)]

    def _poca(self, x: float, y: float, f: float) -> list[Peca]:
        if f <= 0:
            return []
        px = self.g.poca(f)
        return [Peca(px, round(x) - px.shape[1] // 2, round(y) - PAGINA - px.shape[0] // 2, 1.0, False)]

    def _cortada(self, corpo: Corpo, x: float, pes: float, chao: float) -> list[Peca]:
        """Ela até a linha da página (o resto já virou texto)."""
        cima = round(pes) - corpo.ref[1]
        linhas = round(chao) - PAGINA + 6 - cima
        if linhas <= 0:
            return []
        return [Peca(corpo.px[:linhas], round(x) - corpo.ref[0], cima, 1.0, False)]


def _abre(t: float, de: float, dura: float = 0.34) -> float:
    """Abre passando um pouco do ponto e assenta."""
    f = parte(t, de, de + dura)
    return freia(f / 0.7) * 1.12 if f < 0.7 else entre(1.12, 1.0, suave((f - 0.7) / 0.3))


# ---------------------------------------------------------------- subir

PULA, CAI, SUMIU, FECHA = 0.42, 0.66, 0.98, 1.1
VOA, PASSO_LETRA, VOO = 0.84, 0.03, 1.2
ABRE_LA, SAI, CHAO, FOLGA, FIM = 1.5, 2.66, 3.16, 3.6, 4.2


class Mergulho(_Pagina):
    def __init__(self, ctx: Ctx, t0: float, g: _Livro) -> None:
        super().__init__(ctx, t0, g, duracao=FIM, entra=SAI, some=CAI + 0.05, volta_ate=CAI)
        (ax, ay), (bx, by) = ctx.a, ctx.b
        self._espirra(CAI + 0.06, ax, ay - PAGINA)
        self._espirra(SAI, bx, by - PAGINA, 20)
        r = ctx.rng
        self.po.soltar(
            r, 12, 0.12, (ax - 130, ax + 130), (ay + 20, ay + 34), (-90, 90), (-30, -5), (0.3, 0.5)
        )
        self.po.soltar(
            r, 10, FECHA + 0.16, (ax - 30, ax + 30), (ay + 16, ay + 32), (-160, 160), (-50, -8), (0.3, 0.55)
        )
        self.po.soltar(
            r,
            10,
            FOLGA + 0.2,
            (bx - 30, bx + 30),
            (by - 20, by - 2),
            (-160, 160),
            (-50, -8),
            (0.3, 0.5),
            frente=False,
        )
        # a primeira letra vai na frente; indo para a direita, a frase voa de trás para a frente e se lê igual
        self.frase = FRASE if ctx.lado < 0 else FRASE[::-1]
        self.sorte = r.uniform(-1, 1, (len(self.frase), 2))

    def _letras(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        out = []
        for k, c in enumerate(self.frase):
            f = (t - VOA - k * PASSO_LETRA) / VOO
            if c == " " or not 0 <= f < 1:
                continue
            f = suave(f) * 0.35 + f * 0.65
            g, s = 1 - f, self.ctx.lado
            pesos = g * g * g, 3 * g * g * f, 3 * g * f * f, f * f * f
            # sobe por fora, atravessa por cima dos dois e entra no livro: é ali no alto que se lê
            x = sum(p * v for p, v in zip(pesos, (ax, ax - s * 190, bx + s * 330, bx), strict=True))
            y = sum(p * v for p, v in zip(pesos, (ay - PAGINA, by - 420, by - 440, by - PAGINA), strict=True))
            y += 7 * math.sin(9 * t + k * 0.5)
            px = self.g.letras[c]
            nivel = min(1.0, f / 0.06, (1 - f) / 0.05)
            out.append(Peca(px, round(x) - px.shape[1] // 2, round(y) - px.shape[0] // 2, nivel))
        return out

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        eu, out = self.eu, []
        if t < FECHA + 0.22:
            f = _abre(t, 0.05) * (1 - acelera(parte(t, FECHA, FECHA + 0.2)))
            out += self._livro(t, ax, ay, f)
            out += self._poca(ax, ay, parte(t, PULA, CAI) - parte(t, SUMIU, SUMIU + 0.12))
        if t < SUMIU:
            corpo = eu.em(
                t,
                (
                    (0, "", (0,), 1),
                    (0.12, "expr2:surpresa", (0, 2, 3, 5), 0.06),
                    (PULA, "pulinho", (4, 5, 6, 7, 8, 9, 10), 0.06),
                ),
            )
            pes = ay - salto(parte(t, PULA, CAI), 44) + FUNDO * acelera(parte(t, CAI, SUMIU), 1.7)
            out += [self.ela(corpo, (ax, pes))] if t < CAI else self._cortada(corpo, ax, pes, ay)
        if t >= ABRE_LA:
            f = _abre(t, ABRE_LA) * (1 - acelera(parte(t, FOLGA, FOLGA + 0.24)))
            out += self._livro(t, bx, by, f)
            out += self._poca(
                bx, by, parte(t, ABRE_LA + 0.3, ABRE_LA + 0.5) - parte(t, CHAO - 0.16, CHAO - 0.02)
            )
        if t >= SAI:
            out += self._salta(t)
        return [*out, *self._letras(t), *self.soltas.pecas(t), *self.po.pecas(t)]

    def _salta(self, t: float) -> list[Peca]:
        """Sai da página de uma vez, como livro de dobrar, passa do ponto e pousa; pula quando ele fecha."""
        bx, by = self.ctx.b
        corpo = self.eu.em(
            t,
            (
                (SAI, "pulinho", (6, 7, 8, 9, 10, 11, 12), 0.07),
                (CHAO, "happy", (1, 3, 4, 6, 7, 9), 0.11),
                (FIM - 0.12, "", (0,), 1),
            ),
        )
        sobe = 0.3
        if t < SAI + sobe:
            pes = by + entre(FUNDO, -52, freia(parte(t, SAI, SAI + sobe), 1.8))
            return self._cortada(corpo, bx, pes, by) if pes > by - PAGINA else [self.ela(corpo, (bx, pes))]
        pes = by - 52 * (1 - acelera(parte(t, SAI + sobe, CHAO)))
        return [self.ela(corpo, (bx, pes - salto(parte(t, FOLGA, FOLGA + 0.3), 26)))]


# ---------------------------------------------------------------- descer

D_FECHA, D_TREME, D_PULA, D_BATE, D_QUICA, D_ABRE, D_SAI = 1.0, 1.2, 1.5, 2.2, 2.45, 2.7, 2.86
D_CHAO, D_FOLGA, D_FIM = 3.3, 3.85, 4.4


class Engolida(_Pagina):
    usa = ("livros", "diario-e-pena")

    def __init__(self, ctx: Ctx, t0: float, g: _Livro, capa: Recorte) -> None:
        super().__init__(ctx, t0, g, duracao=D_FIM, entra=D_SAI, some=CAI + 0.05, volta_ate=CAI)
        self.capa = capa
        self.meio = capa.px.shape[0] / 2
        (ax, ay), (bx, by), r = ctx.a, ctx.b, ctx.rng
        self._espirra(CAI + 0.06, ax, ay - PAGINA, 12)
        self._espirra(D_SAI, bx, by - PAGINA, 22)
        for t0_, x, y, n, frente in (
            (D_FECHA + 0.14, ax, ay, 9, False),
            (D_BATE, bx, by, 20, True),
            (D_QUICA, bx, by, 8, True),
            (D_FOLGA + 0.2, bx, by, 8, True),
        ):
            self.po.soltar(
                r,
                n,
                t0_,
                (x - 60, x + 60),
                (y - 4, y + 16),
                (-230, 230),
                (-60, -8),
                (0.3, 0.6),
                frente=frente,
            )

    def _fechado(self, t: float) -> list[Peca]:
        """Com ela dentro: treme, dá dois pulinhos, salta o guarda-corpo, cai girando e quica."""
        (ax, ay), (bx, by), s = self.ctx.a, self.ctx.b, self.ctx.lado
        giro, x, y, frente = 0.0, ax, ay, False
        sx = sy = 1.0
        if t < D_PULA:
            f = parte(t, D_TREME, D_PULA)
            y = ay - salto((f * 2) % 1.0, 16 + 14 * (f > 0.5)) * (f > 0)
            giro = 7.5 * math.copysign(1, math.sin(40 * t)) * (0 < f < 1)
            sy = 1 - 0.25 * math.sin(math.pi * parte(t, D_FECHA + 0.12, D_TREME))
        elif t < D_BATE:
            f = parte(t, D_PULA, D_BATE)
            x = entre(ax, bx, f)
            g = 1 - f
            y = g * g * ay + 2 * g * f * (ay - 440) + f * f * by
            giro, frente = s * 360 * f, ay - y > GUARDA or f > 0.35
        else:
            x, frente = bx, True
            y = by - salto(parte(t, D_BATE, D_QUICA), 34)
            sy = 1 - 0.35 * math.sin(math.pi * parte(t, D_BATE - 0.02, D_BATE + 0.12))
            sy -= 0.2 * math.sin(math.pi * parte(t, D_QUICA, D_QUICA + 0.12))
            giro = 7.5 * math.sin(60 * t) if t > D_QUICA + 0.12 else 0.0
            sx = 2 - sy
        return [self.capa.em(x, y + 14 - self.meio * sy, giro, sx, sy, frente=frente)]

    def pecas(self, t: float) -> list[Peca]:
        (ax, ay), (bx, by) = self.ctx.a, self.ctx.b
        eu, out = self.eu, []
        if t < D_FECHA + 0.12:
            out += self._livro(t, ax, ay, _abre(t, 0.05) * (1 - acelera(parte(t, D_FECHA, D_FECHA + 0.14))))
            out += self._poca(ax, ay, parte(t, PULA, CAI) - parte(t, SUMIU - 0.04, D_FECHA + 0.04))
            if t < SUMIU:
                corpo = eu.em(
                    t,
                    (
                        (0, "", (0,), 1),
                        (0.12, "expr2:surpresa", (0, 2, 3, 5), 0.06),
                        (PULA, "pulinho", (4, 5, 6, 7), 0.06),
                        (CAI, "expr2:surpresa", (5,), 1),
                    ),
                )
                pes = ay - salto(parte(t, PULA, CAI), 44) + FUNDO * acelera(parte(t, CAI, SUMIU), 1.7)
                out += [self.ela(corpo, (ax, pes))] if t < CAI else self._cortada(corpo, ax, pes, ay)
        elif t < D_ABRE:
            out += self._fechado(t)
        else:
            out += self._livro(
                t, bx, by, _abre(t, D_ABRE, 0.26) * (1 - acelera(parte(t, D_FOLGA, D_FOLGA + 0.24)))
            )
            out += self._poca(bx, by, parte(t, D_ABRE + 0.06, D_SAI) - parte(t, D_CHAO - 0.16, D_CHAO - 0.02))
        if t >= D_SAI:
            out += [*self._fim(t), *self._cuspida(t)]
        return [*out, *self.soltas.pecas(t), *self.po.pecas(t)]

    def _cuspida(self, t: float) -> list[Peca]:
        bx, by = self.ctx.b
        corpo = self.eu.em(
            t,
            (
                (D_SAI, "expr2:surpresa", (5, 7), 0.1),
                (D_CHAO, "confused", (3, 4, 6, 7, 9, 10), 0.1),
                (D_FOLGA, "expr2:rindo", (2, 4, 5, 7), 0.09),
                (D_FIM - 0.1, "", (0,), 1),
            ),
        )
        sobe = 0.26
        if t < D_SAI + sobe:
            pes = by + entre(FUNDO, -84, freia(parte(t, D_SAI, D_SAI + sobe), 1.8))
            return self._cortada(corpo, bx, pes, by) if pes > by - PAGINA else [self.ela(corpo, (bx, pes))]
        pes = by - 84 * (1 - acelera(parte(t, D_SAI + sobe, D_CHAO)))
        return [self.ela(corpo, (bx, pes - salto(parte(t, D_FOLGA, D_FOLGA + 0.3), 24)))]

    def _fim(self, t: float) -> list[Peca]:
        """F, I, M: saem com ela, uma de cada vez, e param em cima da cabeça."""
        bx, by = self.ctx.b
        out = []
        for k, c in enumerate("FIM"):
            ini = D_SAI + 0.24 + 0.1 * k
            f = parte(t, ini, ini + 0.36)
            if f <= 0:
                continue
            px = self.g.grandes[c]
            y = entre(by - 120, by - 278, freia(f, 2.6)) + 9 * math.sin(
                math.pi * parte(t, ini + 0.3, ini + 0.5)
            )
            x = bx + (k - 1) * 44 * freia(f)
            nivel = min(1.0, f / 0.2) * (1 - parte(t, D_FIM - 0.3 + 0.05 * k, D_FIM - 0.1 + 0.05 * k))
            out.append(Peca(px, round(x) - px.shape[1] // 2, round(y) - px.shape[0] // 2, nivel, False))
        return out


def criar(ctx: Ctx, t0: float) -> Cena | None:
    g = feita("narrativa", "livros", LIVRO, _Livro)
    if g is None:
        return None
    if ctx.sobe:
        return Mergulho(ctx, t0, g)
    capa = feita("narrativa", "diario-e-pena", DIARIO, _capa)
    return None if capa is None else Engolida(ctx, t0, g, capa)


__all__ = ["Engolida", "Mergulho", "criar"]

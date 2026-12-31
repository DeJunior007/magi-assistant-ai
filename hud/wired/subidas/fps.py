"""fps: pulo de foguete com giro de 360 (``specs/condessa-companhia/subidas.md``).

Subir: ela planta a carga, a luz pisca duas vezes e **bum**: ela sobe girando na fumaça, o alvo levanta de
trás do guarda-corpo como em barraca de tiro, e no ar mesmo ela atira de dedo: furo no meio, o X de acerto, o
alvo cai. Ela pousa e sopra a fumaça do dedo (os quadros dela soprando a pétala). Descer: a correntinha das
dog-tags, gigante, desce como corda; ela pula nela e desce de rapel aos trancos, com faísca na freada, e a
corrente sobe de volta."""

from __future__ import annotations

import math

import numpy as np

from . import _pancada as p
from .base import Cena, Ctx, Peca, arte

ALVO, MIOLO = (72, 172), (36, 66)  # o quadro do alvo e o meio dos círculos
PLAQUINHAS, CORRENTE, GOMO = (68, 96), (24, 46), (14, 48)
VISTA = 172  # dali para cima o painel tampa
DEDO = (-68, -137)  # a ponta da mão estendida (``terreno:petala`` 33), dos pés
CHAO = (-62, -8)  # a mão no chão (``terreno:petala`` 4)
CORRIMAO = 90  # px do piso até o meio do corrimão
AGARRA = (75, -128)  # a mão na corda (``pcsentada:sentar`` 12)


class _Arte:
    def __init__(self, alvo: np.ndarray, tags: np.ndarray) -> None:
        self.alvo = alvo
        papel, vulto = alvo[14:40, 8:28], alvo[44:92, 16:58]
        claro, escuro = p.cores(papel, 4), p.cores(vulto, 5)
        ferro, madeira = p.cores(tags[56:92, 14:52], 5), p.cores(alvo[100:168], 6)
        self.branco = claro[0]
        ponta = np.vstack([tags[1:9, 30:42], tags[1:9, 30:42]])
        laranja = p.cores(ponta[ponta[..., 0].astype(int) > ponta[..., 2].astype(int) + 40][None], 3)
        self.fogo = (claro[0], claro[1], claro[3], laranja[0], laranja[1], madeira[2], escuro[4])
        self.fumaca = (ferro[0], ferro[1], ferro[2], ferro[3], escuro[0])
        self.brilho = (claro[0], ferro[0], claro[3], madeira[0])
        self.luz = madeira[0]
        self.carga = p.escalar(tags[56:94, 12:36], 0.5)
        x0, x1 = CORRENTE
        self.gomo = tags[GOMO[0] : GOMO[1], x0:x1]
        self.pingente = tags[GOMO[1] :]
        self.furado = alvo.copy()
        mx, my = MIOLO
        y, x = np.mgrid[: alvo.shape[0], : alvo.shape[1]]
        d = np.hypot(x - mx + 0.5, y - my + 0.5)
        self.furado[(d < 6.2) & (alvo[..., 3] > 0)] = (*claro[1], 255)
        self.furado[d < 4.2] = 0
        n = 17
        y, x = np.mgrid[-n : n + 1, -n : n + 1]
        x_ = np.abs(np.abs(x) - np.abs(y)) <= 1
        self.acerto = np.zeros((2 * n + 1, 2 * n + 1, 4), np.uint8)
        self.acerto[x_ & (np.abs(x) > 6)] = (*claro[0], 255)


class _Fps(p.CenaDela):
    def __init__(self, ctx: Ctx, t0: float, a: _Arte, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.arte = a
        self.lado = -1 if ctx.lado < 0 else 1
        self.graos: list[p.Grao] = []

    def soprando(self, i: int, pes, frente: bool = False) -> Peca:
        """Os quadros da pétala, sem a pétala: de mão estendida, para onde ela vai."""
        chave = "sem-petala", i
        if chave not in self._corpos:
            c = self.corpo("terreno:petala", i)
            px = c.px.copy()
            px[:, : max(0, c.ref[0] + DEDO[0] - 2)] = 0
            c = type(c)(
                px if self.lado < 0 else px[:, ::-1],
                c.ref if self.lado < 0 else (px.shape[1] - c.ref[0], c.ref[1]),
            )
            self._corpos[chave] = c
        return self.ela(self._corpos[chave], pes, 1.0, frente)


class Subir(_Fps):
    usa = ("alvo",)
    PLANTA, CARREGA, BUM, SOBE, CAI = 0.3, 1.1, 1.35, 0.75, 0.3
    MIRA, TIRO, SEGURA, CHEGA = 2.35, 2.6, 2.85, 0.3

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.pousa = self.SEGURA + self.CHEGA
        self.fim = self.pousa + 1.35
        super().__init__(
            ctx,
            t0,
            a,
            duracao=self.fim + 0.15,
            entra=self.pousa,
            some=self.BUM + 0.05,
            volta_ate=self.BUM - 0.02,
        )
        de, para, rng, s = ctx.a, ctx.b, ctx.rng, self.lado
        self.alto = para[0], max(VISTA + 232, para[1] - 150)
        self.mira = para[0], para[1] - 104  # onde o tempo quase para
        self.mina = de[0] - s * CHAO[0] - s * 4, de[1] - 6
        self.pe_alvo = para[0] + s * 168, para[1] - 106
        self.miolo = self.pe_alvo[0], self.pe_alvo[1] - ALVO[1] + MIOLO[1]
        self.dedo = self.mira[0] - s * DEDO[0], self.mira[1] + DEDO[1]
        self.bola = []
        for _ in range(64):  # a explosão: uma cúpula de fogo que vira fumaça
            g, v = math.radians(float(rng.uniform(190, 350))), float(rng.uniform(80, 900))
            self.bola.append(
                p.Grao(
                    self.BUM,
                    de[0] + float(rng.uniform(-24, 24)),
                    de[1] - 10,
                    math.cos(g) * v,
                    math.sin(g) * v,
                    float(rng.uniform(0.4, 0.75)),
                    float(rng.uniform(18, 34)),
                    0,
                    a.fogo,
                    freio=5.0,
                    chao=de[1] - 2,
                    brasa=True,
                )
            )
        self.fumo = []
        for _ in range(34):
            g, v = math.radians(float(rng.uniform(190, 350))), float(rng.uniform(80, 760))
            self.fumo.append(
                p.Grao(
                    self.BUM + float(rng.uniform(0.12, 0.3)),
                    de[0] + float(rng.uniform(-40, 40)),
                    de[1] - 14,
                    math.cos(g) * v,
                    math.sin(g) * v - 30,
                    float(rng.uniform(0.7, 1.3)),
                    float(rng.uniform(14, 26)),
                    -0.6,
                    a.fumaca[1:],
                    freio=4.0,
                    chao=de[1],
                )
            )
        for k in range(60):  # o rastro dela
            q = self.BUM + self.SOBE * k / 60
            x, y = self._voo(q)
            self.fumo.append(
                p.Grao(
                    q,
                    x + float(rng.uniform(-16, 16)),
                    y - 10,
                    float(rng.uniform(-20, 20)),
                    float(rng.uniform(0, 40)),
                    float(rng.uniform(0.5, 0.9)),
                    float(rng.uniform(7, 14)),
                    -0.6,
                    a.fumaca,
                )
            )
        self.graos += p.faiscas(rng, self.BUM, de[0], de[1] - 8, a.brilho, 30, 760, (190, 350), 900)
        self.graos += p.faiscas(rng, self.TIRO, *self.miolo, a.brilho, 14, 300)
        self.graos += p.poeira(rng, self.pousa, *para, a.fumaca, 16, 0.9)
        for k in range(16):  # o fio de fumaça do dedo, que ela sopra
            q = self.pousa + 0.15 + 0.055 * k
            sopra = q > self.pousa + 0.5
            self.graos.append(
                p.Grao(
                    q,
                    para[0] - s * DEDO[0],
                    para[1] + DEDO[1] - 4,
                    s * (110 if sopra else 6) + float(rng.uniform(-8, 8)),
                    -34 if sopra else -48,
                    0.55,
                    1.2,
                    4.2,
                    a.fumaca[:4],
                    freio=1.0,
                )
            )

    def _voo(self, t: float) -> tuple[float, float]:
        f = p.freia(p.trecho(t, self.BUM, self.BUM + self.SOBE), 2.2)
        a, b = self.ctx.a, self.alto
        return p.entre(a[0], b[0], f), p.entre(a[1], b[1], f)

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.BUM:
            lado = self.para_la
            c = self.tocar(
                (
                    (0.0, "", 0),
                    (0.1, lado("virar"), 2),
                    (0.2, lado("virar"), 3),
                    (self.PLANTA, lado("fogueira:sentar"), 3),
                    (self.PLANTA + 0.1, lado("terreno:petala"), 4),
                    (0.75, lado("terreno:petala"), 6),
                    (self.CARREGA, lado("fogueira:sentar"), 4),
                    (self.CARREGA + 0.1, lado("fogueira:sentar"), 5),
                ),
                t,
            )
            return [self.ela(c, a)]
        if t < self.BUM + self.SOBE:
            f = p.trecho(t, self.BUM, self.BUM + self.SOBE)
            pes = self._voo(t)
            if f < 0.12:
                return [self.ela(self.corpo("pulinho", 6), pes, 1.0, True)]
            return [self.ela(self.roda((f - 0.12) / 0.8 * 1.17), pes, 1.0, True)]
        if t < self.pousa:
            if t < self.MIRA:
                f = p.trecho(t, self.BUM + self.SOBE, self.MIRA)
                y = p.entre(self.alto[1], self.mira[1], p.acelera(f, 1.6))
            elif t < self.SEGURA:
                y = self.mira[1] + 8 * p.trecho(t, self.MIRA, self.SEGURA)
            else:
                y = p.entre(self.mira[1] + 8, b[1], p.acelera(p.trecho(t, self.SEGURA, self.pousa), 1.5))
            x = b[0] - (self.lado * 5 if self.TIRO <= t < self.TIRO + 0.1 else 0)  # o coice
            return [self.soprando(33, (x, y))]
        dt = t - self.pousa
        if dt < 0.12:
            return [self.ela(self.corpo(self.para_la("fogueira:sentar"), 4), b)]
        if dt < 1.1:
            i = 33 if dt < 0.5 or dt > 1.0 else 20 + 2 * min(3, int((dt - 0.5) / 0.13))
            return [self.soprando(i, b)]
        if dt < 1.32:
            return [self.ela(self.corpo(self.para_la("virar"), 3 if dt < 1.22 else 2), b)]
        return [self.ela(self.ctx.parada, b)]

    def _mina(self, t: float) -> list[Peca]:
        if not self.PLANTA + 0.15 <= t < self.BUM:
            return []
        x, y = self.mina
        out = [p.no_meio(self.arte.carga[:, ::-1] if self.lado > 0 else self.arte.carga, x, y - 4)]
        for ini in (0.62, 0.97):  # os dois bipes
            if ini <= t < ini + 0.16:
                out.append(p.no_meio(p.estrela(13, self.arte.branco, self.arte.luz), x, y - 12))
        return out

    def _alvo(self, t: float) -> list[Peca]:
        sobe, cai = self.BUM + self.SOBE - 0.1, self.TIRO + 0.16
        if t < sobe or t > cai + 0.4:
            return []
        img = self.arte.alvo if t < self.TIRO else self.arte.furado
        x, y = self.pe_alvo
        if t < cai:
            f = p.trecho(t, sobe, sobe + 0.2)
            y += 190 * (1 - p.freia(f)) - (7 * p.mola(t - sobe - 0.2, 3, 0.35) if f == 1 else 0)
            graus = self.lado * 4 * p.mola(t - self.TIRO, 5, 0.3) if t > self.TIRO else 0
        else:  # tomba para trás
            f = p.acelera(p.trecho(t, cai, cai + 0.4), 1.7)
            y, graus = y + 120 * f, self.lado * 80 * f
        h = ALVO[1] / 2
        r = math.radians(graus)
        g = self.girada(f"alvo{t >= self.TIRO}", img, graus, 4) if graus else img
        q = p.no_meio(g, x + math.sin(r) * h, y - math.cos(r) * h, 1.0, False)
        # preso atrás do corrimão: nada dele aparece entre as grades
        return [Peca(q.px[: max(0, self.ctx.b[1] - CORRIMAO - q.y)], q.x, q.y, 1.0, False)]

    def _tiro(self, t: float) -> list[Peca]:
        dt = t - self.TIRO
        out = []
        if 0 <= dt < 0.12:
            (x0, y0), (x1, y1) = self.dedo, self.miolo
            n = int(abs(x1 - x0))
            px = np.zeros((int(abs(y1 - y0)) + 3, n + 1, 4), np.uint8)
            for k in range(n + 1):
                yy = round(p.entre(y0, y1, k / n) - min(y0, y1))
                px[yy : yy + 2, k if x1 > x0 else n - k] = (*self.arte.branco, 255)
            out.append(Peca(px, round(min(x0, x1)), round(min(y0, y1))))
            out.append(p.no_meio(p.estrela(22, self.arte.branco, self.arte.fogo[2]), x0, y0))
        if 0 <= dt < 0.42:
            q = self.arte.acerto if dt < 0.12 else self.arte.acerto[3:-3, 3:-3]
            out.append(p.no_meio(q, *self.miolo))
        return out

    def pecas(self, t: float) -> list[Peca]:
        perto = t < self.BUM + 0.25
        ela = self._ela(t)
        return [
            *self._alvo(t),
            *p.graos(self.fumo, t),
            *([] if perto else p.graos(self.bola, t)),
            *ela,
            *(p.graos(self.bola, t) if perto else []),
            *self._mina(t),
            *self._tiro(t),
            *p.graos(self.graos, t),
        ]


class Descer(_Fps):
    usa = ("dog-tags",)
    CORDA, PULA, AGARRA, SOLTA = 0.3, 0.7, 1.15, 2.5
    TRANCOS = ((1.25, 1.6, 0.36), (1.68, 2.03, 0.34), (2.11, 2.45, 0.30))

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.fim = self.SOLTA + 1.1
        super().__init__(
            ctx, t0, a, duracao=self.fim + 0.1, entra=self.SOLTA, some=self.PULA + 0.1, volta_ate=self.PULA
        )
        de, para, rng, s = ctx.a, ctx.b, ctx.rng, self.lado
        self.pega = de[0] + max(-210, min(210, para[0] - de[0])), de[1] - 112
        self.ponta = para[1] - 14
        n = len(a.gomo)
        self._corda = np.vstack([a.gomo] * (self.ponta // n + 2))
        for _ini, fim, _q in self.TRANCOS:  # a freada na corrente
            x, y = self._desce(fim)
            self.graos += p.faiscas(
                rng,
                fim - 0.05,
                x + s * AGARRA[0],
                y + AGARRA[1],
                a.brilho,
                18,
                380,
                (200, 340) if fim < 2.4 else (0, 360),
            )
        self.graos += p.poeira(rng, self.SOLTA - 0.02, *para, a.fumaca, 22, 1.2)

    def _desce(self, t: float) -> tuple[float, float]:
        f = 0.0
        for ini, fim, quanto in self.TRANCOS:
            f += quanto * p.suave(p.trecho(t, ini, fim))
        (x0, y0), b = self.pega, self.ctx.b
        balanco = 9 * math.sin(math.tau * 1.15 * (t - self.AGARRA)) * (1 - f)
        return p.entre(x0, b[0], p.suave(f)) + balanco, p.entre(y0, b[1], f)

    def _x_corda(self, t: float) -> float:
        dx = self.lado * AGARRA[0]
        return (self.pega[0] if t < self.AGARRA else self._desce(min(t, self.SOLTA))[0]) + dx

    def _corrente(self, t: float) -> list[Peca]:
        volta = self.SOLTA + 0.45
        if t < self.CORDA or t > volta + 0.4:
            return []
        f = p.trecho(t, self.CORDA, self.CORDA + 0.4)
        ponta = p.entre(VISTA - 60, self.ponta, p.acelera(f, 1.7))
        if f == 1:
            ponta -= 10 * abs(p.mola(t - self.CORDA - 0.45, 3, 0.4)) if t > self.CORDA + 0.45 else 0
        ponta = p.entre(ponta, VISTA - 60, p.acelera(p.trecho(t, volta, volta + 0.4), 1.8))
        x = round(self._x_corda(t))
        corda = self._corda[-max(1, round(ponta) - len(self.arte.pingente)) :]
        alto = round(ponta) - len(self.arte.pingente)
        meio = (CORRENTE[0] + CORRENTE[1]) // 2
        return [
            Peca(corda, x - meio + CORRENTE[0], alto - len(corda)),
            Peca(self.arte.pingente, x - meio, alto),
        ]

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        m = "" if self.lado > 0 else "~"  # a mão da corda fica do lado para onde ela vai
        if t < self.PULA:
            c = self.tocar(
                (
                    (0.0, "", 0),
                    (0.2, "expr2:surpresa", 0),
                    (0.3, self.para_la("virar"), 3),
                    (0.5, self.para_la("fogueira:sentar"), 4),
                    (0.6, self.para_la("fogueira:sentar"), 5),
                ),
                t,
            )
            return [self.ela(c, a)]
        if t < self.AGARRA:
            f = p.trecho(t, self.PULA, self.AGARRA)
            x, y = p.parabola(a, self.pega, min(a[1], self.pega[1]) - 26, f)
            c = (
                self.corpo("pulinho", 6)
                if f < 0.45
                else self.corpo("costas2:virar-costas" + m, 8)
                if f < 0.75
                else self.corpo("pcsentada:sentar" + m, 6)
            )
            return [self.ela(c, (x, max(y, VISTA + 236)), 1.0, y < a[1] - 98)]
        if t < self.SOLTA:
            freando = not any(ini < t < fim - 0.08 for ini, fim, _q in self.TRANCOS)
            x, y = self._desce(t)
            return [self.ela(self.corpo("pcsentada:sentar" + m, 12 if freando else 9), (x, y), 1.0, True)]
        c = self.tocar(
            (
                (0.0, "pcsentada:levantar" + m, 5),
                (0.1, "pcsentada:levantar" + m, 7),
                (0.2, "costas2:desvirar-costas", 1),
                (0.4, "costas2:desvirar-costas", 3),
                (0.5, "costas2:desvirar-costas", 4),
                (0.6, "costas2:desvirar-costas", 6),
                (0.7, "expr2:piscadinha", 1),
                (0.8, "expr2:piscadinha", 8),
                (1.0, "expr2:piscadinha", 23),
                (1.1, "", 0),
            ),
            t - self.SOLTA,
        )
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        return [*self._corrente(t), *self._ela(t), *p.graos(self.graos, t)]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    alvo, tags = arte("fps", "alvo"), arte("fps", "dog-tags")
    if not alvo or not tags or alvo[0].shape[:2] != ALVO[::-1] or tags[0].shape[:2] != PLAQUINHAS[::-1]:
        return None
    return (Subir if ctx.sobe else Descer)(ctx, t0, _Arte(alvo[0], tags[0]))

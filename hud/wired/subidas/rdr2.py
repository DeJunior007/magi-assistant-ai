"""rdr2: ela se esconde atrás da placa de WANTED e vira a procurada (``specs/condessa-companhia/subidas.md``).

Subir: a placa cai pelas cordas na frente dela, ela se abaixa atrás, a foto do gato vira **ela**, as cordas
puxam a placa aos trancos (a foto pisca o olho no caminho) e, lá em cima, ela levanta de trás e a placa vai
embora. Descer: a corda arrebenta de um lado, a foto leva um susto, arrebenta a outra e a placa despenca com
ela dentro; ela sai de trás dos destroços, emburrada. A foto é um recorte reduzido do próprio quadro dela; o
papel, da própria placa."""

from __future__ import annotations

import numpy as np

from . import _pancada as p
from .base import Cena, Ctx, Peca, arte

TAM = (175, 200)  # o quadro da placa; outra medida = outra arte, e os recortes não valem
PLACA = (6, 48, 169, 199)  # x0, y0, x1, y1: a madeira com os nós das cordas
MEIO = 87  # o x do meio da madeira
CORDAS = ((25, 36), (139, 151))
GOMO = (8, 46)  # as linhas de corda que se repetem para cima
ANEIS = (30 - PLACA[0], 145 - PLACA[0])  # o x de cada nó no recorte
FOTO = (57, 99, 120, 156)  # dentro da moldura
PAPEL = 102  # uma linha da foto só com papel
ROSTO = (-45, -230, 45, -149)  # a cabeça dela, dos pés
ALTA = PLACA[3] - PLACA[1]


class _Placa:
    """Os recortes da placa: a madeira, a corda, o papel e o gato."""

    def __init__(self, px: np.ndarray) -> None:
        px = px.copy()
        c = px[..., :3].astype(int)
        px[(c.min(2) > 120) & (c[..., 2] > c[..., 1] + 8)] = 0  # a franja lilás que sobrou do fundo da arte
        x0, y0, x1, y1 = PLACA
        self.madeira = px[y0:y1, x0:x1].copy()
        self.gato = px[FOTO[1] : FOTO[3], FOTO[0] : FOTO[2]].copy()
        self.papel = np.repeat(px[PAPEL : PAPEL + 1, FOTO[0] : FOTO[2]], FOTO[3] - FOTO[1], 0)
        self.cordas = [px[GOMO[0] : GOMO[1], a:b] for a, b in CORDAS]
        self.terra = p.cores(self.madeira, 7)
        claro = p.cores(self.papel, 3)
        self.po = (claro[0], claro[1], claro[2], self.terra[0])

    def corda(self, lado: int, alto: int) -> np.ndarray:
        g = self.cordas[lado]
        n = len(g)
        return np.vstack([g] * (alto // n + 1))[-alto:] if alto > 0 else g[:0]


class Procurada(p.CenaDela):
    usa = ("wanted",)

    def __init__(self, ctx: Ctx, t0: float, placa: _Placa, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.placa = placa
        self._fotos: dict = {}
        self.graos: list[p.Grao] = []

    # ------------------------------------------------ a foto

    def _rosto(self, tag: str, i: int) -> np.ndarray:
        """A foto dela: a cabeça do quadro, reduzida, no papel da placa."""
        c = self.corpo(tag, i) if tag else self.ctx.parada
        x0, y0 = max(0, c.ref[0] + ROSTO[0]), max(0, c.ref[1] + ROSTO[1])
        r = c.px[y0 : c.ref[1] + ROSTO[3], x0 : c.ref[0] + ROSTO[2]]
        out = self.placa.papel.copy()
        h, w = out.shape[:2]
        if r.size:
            r = p.escalar(r, w / r.shape[1], h / r.shape[0])
            out[r[..., 3] > 0] = r[r[..., 3] > 0]
        return out

    def madeira(self, foto: tuple[str, int] | None, vira: float = 1.0) -> np.ndarray:
        """A placa com a foto (``None`` = o gato), virando como carta (``vira`` = a largura dela)."""
        larg = max(1, round((FOTO[2] - FOTO[0]) * vira))
        chave = foto, larg
        if chave not in self._fotos:
            f = self.placa.gato if foto is None else self._rosto(*foto)
            m = self.placa.madeira.copy()
            y, x = FOTO[1] - PLACA[1], FOTO[0] - PLACA[0]
            h, w = f.shape[:2]
            m[y : y + h, x : x + w] = self.placa.papel
            q = p.escalar(f, larg / w, 1.0)
            dx = x + (w - larg) // 2
            m[y : y + h, dx : dx + larg] = q
            self._fotos[chave] = m
        return self._fotos[chave]

    def foto(self, trocas, t: float) -> np.ndarray:
        """``trocas``: (quando, foto, s de virada). A anterior fecha e a nova abre; 0 = troca seca."""
        antes = trocas[0][1]
        for quando, qual, dur in trocas[1:]:
            if t < quando:
                break
            if t < quando + dur:
                f = (t - quando) / dur
                return self.madeira(antes, 1 - 2 * f) if f < 0.5 else self.madeira(qual, 2 * f - 1)
            antes = qual
        return self.madeira(antes)

    # ------------------------------------------------ as peças

    def cordas(self, x: float, base: float, lados=(0, 1)) -> list[Peca]:
        """As cordas do alto da tela até a placa com a base em ``base``."""
        topo = round(base) - ALTA
        out = []
        for k in lados:
            c = self.placa.corda(k, topo + 8)
            if c.size:
                out.append(Peca(c, round(x) - MEIO + CORDAS[k][0], topo - len(c)))
        return out

    def pendurada(self, x: float, base: float, img: np.ndarray) -> list[Peca]:
        return [*self.cordas(x, base), Peca(img, round(x) - MEIO + PLACA[0], round(base) - ALTA)]

    def atras(self, corpo, pes: tuple[int, int], desce: int = 0, dx: int = 0) -> Peca:
        """Ela abaixada atrás da placa: ``desce`` px a mais, cortada no chão."""
        q = self.ela(corpo, (pes[0] + dx, pes[1] + desce))
        return Peca(q.px[: max(0, pes[1] + 2 - q.y)], q.x, q.y, 1.0, False)


#: (desde quando, tag, quadro, px a mais para baixo): ela some atrás da placa
ABAIXA = ((0.0, 3, 0), (0.07, 4, 0), (0.14, 5, 4), (0.21, 5, 14), (0.28, 5, 28))
LEVANTA = ((0.0, 3, 26), (0.07, 3, 10), (0.14, 4, 0), (0.22, 5, 0), (0.32, 6, 0))


class Subir(Procurada):
    CAI, SUSTO, AGACHA, VIRA, PUXA, CHEGA, SAI = 0.12, 0.42, 0.92, 1.3, 2.0, 2.95, 3.6

    def __init__(self, ctx: Ctx, t0: float, placa: _Placa) -> None:
        super().__init__(ctx, t0, placa, duracao=4.75, entra=3.05, some=1.3, volta_ate=1.25)
        self.bate = self.CAI + 0.36
        a, b = ctx.a, ctx.b
        self.graos = [
            *p.poeira(ctx.rng, self.bate, a[0] - 40, a[1] + 4, placa.po, 12, 1.1),
            *p.poeira(ctx.rng, self.bate, a[0] + 40, a[1] + 4, placa.po, 12, 1.1),
            *p.poeira(ctx.rng, self.PUXA + 0.1, a[0], a[1] + 2, placa.po, 14, 0.7),
            *p.poeira(ctx.rng, self.SAI + 0.08, b[0], b[1], placa.po, 10, 0.6),
        ]

    def _base(self, t: float) -> tuple[float, float]:
        """O x do meio e a base da placa."""
        a, b = self.ctx.a, self.ctx.b
        if t < self.bate:
            return a[0], p.entre(-10, a[1] + 4, p.acelera(p.trecho(t, self.CAI, self.bate), 1.6))
        if t < self.PUXA:
            quica = 13 * abs(p.mola(t - self.bate - 0.06, 3.4, 0.4)) if t > self.bate + 0.04 else 0
            afunda = 5 * p.suave(p.trecho(t, self.PUXA - 0.16, self.PUXA - 0.04))
            return a[0], a[1] + 4 - quica + afunda
        if t < self.CHEGA + 0.4:  # três trancos, cada um mais curto que o anterior
            f = 0.0
            for ini, fim, quanto in ((0.0, 0.3, 0.3), (0.32, 0.62, 0.36), (0.64, 0.95, 0.34)):
                f += quanto * p.freia(p.trecho(t, self.PUXA + ini, self.PUXA + fim), 2.4)
            passa = 9 * p.mola(t - self.CHEGA + 0.12, 2.6, 0.45) if t > self.CHEGA - 0.12 else 0
            return p.entre(a[0], b[0], p.suave(f)), p.entre(a[1] + 9, b[1] + 4, f) - passa
        f = p.trecho(t, self.SAI, self.SAI + 0.42)
        afunda = 7 * p.suave(p.trecho(t, self.SAI - 0.14, self.SAI))
        return b[0], p.entre(b[1] + 4, -10, p.acelera(f, 2.2)) + (afunda if f == 0 else 7)

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.AGACHA:
            c = self.tocar(
                (
                    (0.0, "", 0),
                    (0.3, "expr2:surpresa", 1),
                    (self.SUSTO, "expr2:surpresa", 4),
                    (0.66, "expr2:surpresa", 9),
                ),
                t,
            )
            pula = 6 if self.bate <= t < self.bate + 0.1 else 0  # o baque a tira do chão
            return [self.ela(c, (a[0], a[1] - pula))]
        if t < self.some:
            _q, i, desce = [x for x in ABAIXA if t - self.AGACHA + 1e-6 >= x[0]][-1]
            return [self.atras(self.corpo(self.para_la("fogueira:sentar"), i), a, desce)]
        if t < self.CHEGA + 0.1:
            return []
        dt = t - self.CHEGA - 0.1
        if dt < 0.42:
            _q, i, desce = [x for x in LEVANTA if dt + 1e-6 >= x[0]][-1]
            return [self.atras(self.corpo(self.para_la("fogueira:levantar"), i), b, desce)]
        t -= self.CHEGA + 0.52
        c = self.tocar(
            (
                (0.0, "virar~" if self.ctx.lado > 0 else "virar", 3),
                (0.09, "", 0),
                (0.3, "expr2:piscadinha", 1),
                (0.36, "expr2:piscadinha", 4),
                (0.44, "expr2:piscadinha", 8),
                (0.88, "expr2:piscadinha", 20),
                (0.96, "expr2:piscadinha", 23),
                (1.04, "", 0),
            ),
            t,
        )
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        out = self._ela(t)
        trocas = (
            (0.0, None, 0.0),
            (self.VIRA, ("", 0), 0.3),
            (2.35, ("expr2:piscadinha", 8), 0.0),
            (2.75, ("", 0), 0.0),
            (3.02, None, 0.3),
        )
        if self.CAI <= t < self.SAI + 0.42:
            x, base = self._base(t)
            out += self.pendurada(x, base, self.foto(trocas, t))
        return out + p.graos(self.graos, t)


class Descer(Procurada):
    CAI, AGACHA, VIRA, ARREBENTA, DESPENCA, SAI, TOMBA = 0.1, 0.62, 0.98, 1.5, 2.15, 3.0, 3.35
    TOMBO = 13  # graus com uma corda só

    def __init__(self, ctx: Ctx, t0: float, placa: _Placa) -> None:
        super().__init__(ctx, t0, placa, duracao=4.7, entra=2.6, some=0.95, volta_ate=0.9)
        self.bate = self.DESPENCA + 0.4
        a, b, rng = ctx.a, ctx.b, ctx.rng
        self.para = a[1] + 4
        self.solto = 0 if ctx.lado < 0 else 1  # arrebenta do lado para onde ela vai
        self.sinal = -1 if self.solto == 0 else 1
        fiapo = tuple(p.cores(placa.cordas[0], 3))
        no = a[0] - MEIO + PLACA[0] + ANEIS[self.solto], self.para - ALTA
        outro = a[0] - MEIO + PLACA[0] + ANEIS[1 - self.solto], self.para - ALTA
        self.graos = [
            *p.poeira(rng, self.CAI + 0.34, a[0], a[1] + 4, placa.po, 12, 0.8),
            *p.faiscas(rng, self.ARREBENTA, *no, fiapo, 10, 260),
            *p.faiscas(rng, self.DESPENCA, *outro, fiapo, 10, 260),
        ]
        for dx in (-60, -20, 20, 60):
            self.graos += p.poeira(rng, self.bate, b[0] + dx, b[1] + 4, placa.po, 14, 1.6)
        self.graos += p.faiscas(
            rng, self.bate, b[0], b[1] - 10, tuple(placa.terra[1:4]), 16, 520, (200, 340), 1100
        )
        self.graos += p.poeira(rng, self.TOMBA + 0.28, b[0], b[1] + 6, placa.po, 18, 1.2)
        for k in range(3):  # ela bate a poeira da roupa
            self.graos += p.poeira(
                rng, 3.75 + 0.2 * k, b[0] + (-34, 30, -20)[k], b[1] - 70, placa.po[:3], 5, 0.45
            )

    def _quina(self, img: np.ndarray, graus: float, x: float, base: float) -> Peca:
        """A placa girada em volta do nó que ainda segura."""
        g = self.girada(str(id(img)), img, graus, 1)
        h, w = img.shape[:2]
        px, py = x - MEIO + PLACA[0] + ANEIS[1 - self.solto], base - ALTA + 4
        vx, vy = w / 2 - ANEIS[1 - self.solto], h / 2 - 4
        c, s = np.cos(np.radians(graus)), np.sin(np.radians(graus))
        return p.no_meio(g, px + vx * c - vy * s, py + vx * s + vy * c)

    def _placa(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        trocas = (
            (0.0, None, 0.0),
            (self.VIRA, ("", 0), 0.26),
            (self.ARREBENTA + 0.06, ("expr2:surpresa", 6), 0.0),
            (self.bate, ("emburrada", 6), 0.0),
        )
        img = self.foto(trocas, t)
        if t < self.CAI:
            return []
        if t < self.ARREBENTA:
            f = p.trecho(t, self.CAI, self.CAI + 0.34)
            quica = 9 * abs(p.mola(t - self.CAI - 0.4, 3.4, 0.35)) if t > self.CAI + 0.38 else 0
            return self.pendurada(a[0], p.entre(-10, self.para, p.acelera(f, 1.5)) - quica, img)
        out = []
        voa = p.acelera(
            p.trecho(t, self.ARREBENTA, self.ARREBENTA + 0.3), 1.6
        )  # a corda solta chicoteia para cima
        if voa < 1:
            out += self.cordas(a[0], p.entre(self.para, 40, voa), (self.solto,))
        if t < self.DESPENCA:
            dt = t - self.ARREBENTA
            graus = self.sinal * self.TOMBO * (1 - p.mola(dt, 1.9, 0.75))
            return [
                *out,
                *self.cordas(a[0], self.para, (1 - self.solto,)),
                self._quina(img, graus, a[0], self.para),
            ]
        voa = p.acelera(p.trecho(t, self.DESPENCA, self.DESPENCA + 0.3), 1.6)
        if voa < 1:
            out += self.cordas(a[0], p.entre(self.para, 40, voa), (1 - self.solto,))
        if t < self.bate:
            f = p.trecho(t, self.DESPENCA, self.bate)
            return [
                *out,
                self._quina(
                    img,
                    self.sinal * self.TOMBO * (1 - f),
                    p.entre(a[0], b[0], f),
                    p.entre(self.para, b[1] + 6, p.acelera(f, 1.9)),
                ),
            ]
        h, w = img.shape[:2]
        if t < self.TOMBA:
            dt = t - self.bate
            amassa = 1 - 0.16 * p.mola(dt, 3.0, 0.3)
            pula = 10 * abs(p.mola(dt - 0.1, 2.6, 0.3)) if dt > 0.1 else 0
            q = p.escalar(img, 1.0, round(amassa * 40) / 40)
        else:  # tomba para a frente e some
            f = p.trecho(t, self.TOMBA, self.TOMBA + 0.28)
            pula = 0
            q = p.escalar(img, 1.0, max(0.1, round((1 - p.acelera(f, 2.4)) * 40) / 40))
        nivel = 1 - p.trecho(t, self.TOMBA + 0.32, self.TOMBA + 0.62)
        return [Peca(q, round(b[0]) - MEIO + PLACA[0], round(b[1] + 6 - pula) - len(q), nivel)]

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        lado = self.para_la("fogueira:sentar")
        if t < self.AGACHA:
            c = self.tocar(((0.0, "", 0), (0.24, "expr2:surpresa", 1), (0.36, "expr2:surpresa", 6)), t)
            pula = 5 if self.CAI + 0.34 <= t < self.CAI + 0.44 else 0
            return [self.ela(c, (a[0], a[1] - pula))]
        if t < self.some:
            _q, i, desce = [x for x in ABAIXA if t - self.AGACHA + 1e-6 >= x[0]][-1]
            return [self.atras(self.corpo(lado, i), a, desce)]
        if t < self.SAI:
            return []
        dt = t - self.SAI
        if dt < 0.42:
            _q, i, desce = [x for x in LEVANTA if dt + 1e-6 >= x[0]][-1]
            return [self.atras(self.corpo(self.para_la("fogueira:levantar"), i), b, desce)]
        c = self.tocar(
            (
                (0.0, self.para_la("virar"), 3),
                (0.09, "emburrada", 2),
                (0.2, "emburrada", 5),
                (0.75, "emburrada", 12),
                (1.12, "emburrada", 1),
                (1.2, "", 0),
            ),
            dt - 0.42,
        )
        return [self.ela(c, b)]

    def pecas(self, t: float) -> list[Peca]:
        return [*self._ela(t), *self._placa(t), *p.graos(self.graos, t)]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    q = arte("rdr2", "wanted")
    if not q or q[0].shape[:2] != TAM[::-1]:
        return None
    return (Subir if ctx.sobe else Descer)(ctx, t0, _Placa(q[0]))

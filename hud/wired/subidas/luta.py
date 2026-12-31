"""luta: gancho giratório até a placa de K.O. (``specs/condessa-companhia/subidas.md``).

Subir: as luvas caem nas mãos dela, ela se abaixa e carrega; o gancho sai girando com fogo atrás, acerta a
placa apagada, tudo congela um instante (o *hitstop* dos jogos de luta) e a placa acende em cima dela, de
braços erguidos. Descer: salta por cima do guarda-corpo, para no ar e mergulha; pousa de joelho no chão com a
onda de poeira, e o cinturão de campeã cai na cintura. As luvas, a placa e o cinturão são os enfeites do
gênero."""

from __future__ import annotations

import math

import numpy as np

from . import _pancada as p
from .base import Cena, Ctx, Peca, arte

LUVA = (10, 36, 46, 92)  # a luva da esquerda no quadro das duas
CORRENTE = 24  # as linhas de corrente em cima da placa
ACESA, APAGADA = 0, 4
MAOS = ((-61, -221, -14), (57, -221, 14))  # os punhos do ``pulinho``: x e y dos pés, e o giro da luva
PUNHO = (-60, -198, -12)  # a mão de cima do ``acenar``
VISTA = 172  # dali para cima o painel tampa


class _Arte:
    def __init__(self, luvas: np.ndarray, placa: list[np.ndarray], cinturao: list[np.ndarray]) -> None:
        x0, y0, x1, y1 = LUVA
        self.luva = p.justa(luvas[y0:y1, x0:x1])[::-1]  # o punho para cima
        self.acesa, self.apagada = placa[ACESA], placa[APAGADA]
        neon = self.acesa[36:78, 18:122]
        c = neon[..., :3].astype(int)
        self.fogo = p.cores(neon[(c[..., 0] > 150) & (c[..., 0] > c[..., 2] + 40)][None], 4)
        self.fogo.append(p.cores(self.acesa, 6)[4])
        self.po = tuple(p.cores(luvas[2:36, 32:54], 6)[:4])
        self.cinturao = [p.escalar(q, 0.5) for q in cinturao]
        self.ouro = tuple(p.cores(cinturao[0][10:50, 45:90], 4))


class _Luta(p.CenaDela):
    def __init__(self, ctx: Ctx, t0: float, a: _Arte, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.arte = a
        self.graos: list[p.Grao] = []
        self.lado = -1 if ctx.lado < 0 else 1

    def luva(
        self, x: float, y: float, graus: float, vira: bool = False, nivel: float = 1.0, frente: bool = False
    ) -> Peca:
        """A luva com o meio em ``x``, ``y``; ``graus`` = 0 é o punho para cima."""
        img = self.arte.luva[:, ::-1] if vira else self.arte.luva
        return p.no_meio(self.girada(f"luva{vira}", img, graus), x, y, nivel, frente)

    def bracos(
        self, pes, i: int, frente: bool = False, caindo: float = 0.0, nivel: float = 1.0
    ) -> list[Peca]:
        """Ela de braços erguidos com as duas luvas; ``caindo``: px que faltam para as luvas chegarem."""
        c = self.corpo("pulinho", i)
        sobe = {3: 9, 4: 5}.get(i, 0)
        return [
            self.ela(c, pes, 1.0, frente),
            *(
                self.luva(pes[0] + x, pes[1] + y + sobe - caindo, g, k == 1, nivel, frente)
                for k, (x, y, g) in enumerate(MAOS)
            ),
        ]

    def guarda(self, pes, i: int, treme: int = 0) -> list[Peca]:
        """Abaixada, com as luvas na frente do corpo."""
        s, y = -self.lado, {3: -74, 4: -60, 5: -46}[i]
        pes = pes[0] + treme, pes[1]
        c = self.ela(self.corpo(self.para_la("fogueira:sentar"), i), pes)
        # a folha olha para a esquerda: a luva aponta para onde ela olha
        return [
            self.luva(pes[0] - s * 28, pes[1] + y - 6, 90 * self.lado, self.lado > 0),
            c,
            self.luva(pes[0] - s * 48, pes[1] + y, 90 * self.lado, self.lado > 0),
        ]

    def calca(self, t: float, bate: float) -> list[Peca]:
        """As luvas caem do alto nas mãos dela e encaixam em ``bate``."""
        a = self.ctx.a
        if t < bate - 0.3:
            return [self.ela(self.ctx.parada, a)]
        i = 3 if t < bate - 0.24 else 4 if t < bate - 0.18 else 6
        falta = 330 * (1 - p.acelera(p.trecho(t, bate - 0.26, bate), 1.7))
        tranco = 4 if bate <= t < bate + 0.07 else 0
        return self.bracos((a[0], a[1] + tranco), i, caindo=falta, nivel=1.0 if t > bate - 0.26 else 0.0)

    def chama(self, t: float, x: float, y: float, r: float, vida: float) -> p.Grao:
        """Uma língua do fogo que fica no caminho."""
        f, rng = self.arte.fogo, self.ctx.rng
        return p.Grao(
            t,
            x,
            y,
            float(rng.uniform(-25, 25)),
            float(rng.uniform(-40, 30)),
            vida * float(rng.uniform(0.7, 1.2)),
            r * float(rng.uniform(0.7, 1.15)),
            -0.6,
            (f[0], f[1], f[1], f[2], f[2], f[4]),
            brasa=True,
        )

    def riscos(self, t: float, x: float, y: float) -> list[p.Grao]:
        f = self.arte.fogo
        return p.faiscas(self.ctx.rng, t, x, y, (f[0], f[0], f[1], f[2]), 26, 620)

    def estalo(self, t: float, x: float, y: float, r: int, dura: float = 0.24) -> list[Peca]:
        """A estrela do golpe: abre de uma vez e murcha."""
        if not 0 <= t < dura:
            return []
        q = r if t < dura / 2 else round(r * 0.6)
        return [p.no_meio(p.estrela(q, self.arte.fogo[0], self.arte.fogo[1]), x, y)]


class Subir(_Luta):
    CALCA, ABAIXA, SAI, SOBE, TRAVA, CAI = 0.5, 0.75, 1.25, 0.6, 0.2, 0.4

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.bate = self.SAI + self.SOBE
        self.pousa = self.bate + self.TRAVA + self.CAI
        self.fim = self.pousa + 1.2
        super().__init__(
            ctx, t0, a, duracao=self.fim + 0.45, entra=self.pousa, some=self.SAI + 0.04, volta_ate=self.SAI
        )
        de, para, rng, f = ctx.a, ctx.b, ctx.rng, a.fogo
        # os pés no fim do gancho: a luva bate perto do meio da placa, que está em cima de onde ela pousa
        self.alto = para[0] - self.lado * 34, max(VISTA + 306, para[1] - 88)
        self.placa_y = self.alto[1] - 290  # o topo da placa (sem a corrente) na hora do golpe
        self.graos = [
            *p.poeira(rng, self.SAI, de[0], de[1], a.po, 22, 1.25),
            *p.poeira(rng, self.pousa, para[0], para[1], a.po, 14, 0.8),
        ]
        for lado in (-1, 1):
            x, y = de[0] + (MAOS[0] if lado < 0 else MAOS[1])[0], de[1] - 215
            self.graos += p.faiscas(rng, self.CALCA, x, y, (f[0], f[1], f[2]), 7, 260)
        for _ in range(34):  # a carga: as brasas vêm para as luvas
            ang, r, vida = rng.uniform(0, math.tau), rng.uniform(70, 120), rng.uniform(0.22, 0.34)
            x, y = de[0] + self.lado * 34, de[1] - 58
            q = float(rng.uniform(self.ABAIXA + 0.02, self.SAI - 0.3))
            vx, vy = -math.cos(ang) * r / vida, -math.sin(ang) * r / vida
            self.graos.append(
                p.Grao(
                    q,
                    x - vx * vida,
                    min(de[1] - 1, y - vy * vida),
                    vx,
                    vy,
                    float(vida),
                    2.4,
                    0.6,
                    (f[2], f[2], f[1], f[0]),
                    risco=0.03 if rng.random() < 0.5 else 0.0,
                )
            )
        self.fogo = []
        for k in range(120):  # o fogo sobe em espiral pelo caminho do gancho
            q = self.SAI + self.SOBE * (k / 120) ** 1.3
            (x, y), g = self._voo(q), math.tau * k / 14
            self.fogo.append(
                self.chama(q, x + (12 + 26 * (k % 2)) * math.cos(g), y - 14 - 40 * (k % 3), 18, 0.5)
            )
        self.mao = self.alto[0] + self.lado * 60, self.alto[1] - 224
        self.graos += self.riscos(self.bate, *self.mao)

    def _voo(self, t: float) -> tuple[float, float]:
        f = p.freia(p.trecho(t, self.SAI, self.bate), 1.9)
        a, b = self.ctx.a, self.alto
        return p.entre(a[0], b[0], f), p.entre(a[1], b[1], f)

    def _gancho(self, t: float) -> list[Peca]:
        """Um quadro do gancho: a volta no meio do caminho e o punho no alto no fim."""
        x, y = self._voo(t)
        f = p.trecho(t, self.SAI, self.bate)
        s = self.lado
        if 0.12 <= f < 0.72:
            v = (f - 0.12) / 0.6
            ang = math.tau * v
            q = self.luva(x + s * 58 * math.cos(ang), y - 205, 12 * math.cos(ang) * s, s > 0, 1.0, True)
            corpo = self.ela(self.roda(v), (x, y), 1.0, True)
            return [q, corpo] if math.sin(ang) > 0 else [corpo, q]
        px, py, g = PUNHO
        tag = "acenar" if s < 0 else "acenar~"
        return [
            self.ela(self.corpo(tag, 10), (x, y), 1.0, True),
            self.luva(x - s * px, y + py, -s * g, s > 0, 1.0, True),
        ]

    def _ela(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < self.ABAIXA:
            return self.calca(t, self.CALCA)
        if t < self.SAI:
            dt = t - self.ABAIXA
            i = 3 if dt < 0.06 else 4 if dt < 0.13 else 5
            treme = (int(t * 30) % 2) * 2 - 1 if t > self.SAI - 0.24 else 0
            return self.guarda(a, i, treme)
        if t < self.bate + self.TRAVA:
            t = min(t, self.bate)
            return self._gancho(t)
        if t < self.pousa:
            f = p.trecho(t, self.bate + self.TRAVA, self.pousa)
            s, (px, py, g) = self.lado, PUNHO
            y = p.entre(self.alto[1], b[1], p.acelera(f))
            return [
                self.ela(self.corpo("acenar" if s < 0 else "acenar~", 10), (b[0], y)),
                self.luva(b[0] - s * px, y + py, -s * g, s > 0),
            ]
        dt = t - self.pousa
        if dt < 0.13:
            return self.guarda(b, 4)
        if t < self.fim:
            i = 3 if dt < 0.17 else 4 if dt < 0.21 else 5 + min(6, int((dt - 0.21) / 0.12))
            return self.bracos(b, i)
        dt = t - self.fim
        if dt < 0.12:
            return self.bracos(b, 3, caindo=-6, nivel=1 - dt / 0.12)
        return [self.ela(self.ctx.parada, b)]

    def _placa(self, t: float) -> list[Peca]:
        desce, sobe = 0.45, self.fim - 0.1
        if t < desce or t > sobe + 0.32:
            return []
        fora = VISTA - 80
        y = p.entre(fora, self.placa_y, p.freia(p.trecho(t, desce, desce + 0.4), 2.2))
        if desce + 0.2 < t < self.bate:
            y += 5 * p.mola(t - desce - 0.2, 2.2, 0.5) - 5 * (t < desce + 0.2)
        acesa, graus = t >= self.bate, 0.0
        if acesa:
            dt = t - self.bate - self.TRAVA
            y -= (
                9
                * p.trecho(t, self.bate, self.bate + 0.03)
                * (1 - p.trecho(t, self.bate + 0.2, self.bate + 0.5))
            )
            if dt > 0:
                graus = self.lado * 9 * math.sin(math.tau * 1.7 * dt) * math.exp(-3.2 * dt)
            # desce até ficar logo em cima dela
            y = p.entre(y, self.ctx.b[1] - 250 - 72, p.suave(p.trecho(t, self.bate + 0.25, self.pousa + 0.2)))
            if 0.1 < t - self.bate < 0.2:
                acesa = False  # o tubo falha uma vez antes de pegar
        y = p.entre(y, fora, p.acelera(p.trecho(t, sobe, sobe + 0.3)))
        img = self.arte.acesa if acesa else self.arte.apagada
        x = self.ctx.b[0] if t > 0 else 0
        h, w = img.shape[:2]
        topo = y - CORRENTE
        r = math.radians(graus)  # balança pela corrente, 40 px acima
        g = self.girada(f"placa{acesa}", img, graus, 1)
        cy = h / 2 + 40
        return [p.no_meio(g, x - math.sin(r) * cy, topo - 40 + math.cos(r) * cy)]

    def pecas(self, t: float) -> list[Peca]:
        congela = min(max(0.0, t - self.bate), self.TRAVA) if t > self.bate else 0.0
        return [
            *self._placa(t),
            *p.graos(self.fogo, t, t < self.bate + self.TRAVA),
            *self._ela(t),
            *p.graos(self.graos, t - congela * 0.6),
            *self.estalo(t - self.bate, *self.mao, 46),
        ]


class Descer(_Luta):
    CALCA, ABAIXA, SALTA, TOPO, MERGULHA, QUEDA = 0.45, 0.65, 0.85, 1.25, 1.5, 0.36

    def __init__(self, ctx: Ctx, t0: float, a: _Arte) -> None:
        self.bate = self.MERGULHA + self.QUEDA
        self.levanta = self.bate + 0.6
        self.cinto = self.levanta + 0.7
        self.fim = self.cinto + 0.8
        super().__init__(
            ctx, t0, a, duracao=self.fim + 0.3, entra=self.bate, some=self.SALTA, volta_ate=self.SALTA
        )
        de, para, rng, f = ctx.a, ctx.b, ctx.rng, a.fogo
        self.alto = de[0] + self.lado * 14, max(VISTA + 240, de[1] - 116)
        self.graos = [*p.poeira(rng, self.SALTA, de[0], de[1], a.po, 10, 0.7)]
        for lado in (-1, 1):
            x = de[0] + (MAOS[0] if lado < 0 else MAOS[1])[0]
            self.graos += p.faiscas(rng, self.CALCA, x, de[1] - 215, (f[0], f[1], f[2]), 7, 260)
        self.fogo = []
        for k in range(110):
            q = self.MERGULHA + self.QUEDA * k / 110
            x, y = self._mergulho(q)
            self.fogo.append(self.chama(q, x + float(rng.uniform(-34, 34)), y - 14 - 42 * (k % 3), 18, 0.45))
        for k in range(4):  # a onda corre pelo chão para os dois lados
            for s in (-1, 1):
                x = para[0] + s * (20 + 46 * k)
                self.graos += p.poeira(rng, self.bate + 0.06 * k, x, para[1] + 2, a.po, 9, 1.5 - 0.2 * k)
        self.graos += self.riscos(self.bate, para[0] + self.lado * 6, para[1] - 8)
        self.graos += p.faiscas(rng, self.cinto, para[0], para[1] - 104, a.ouro, 14, 300)

    def _mergulho(self, t: float) -> tuple[float, float]:
        f = p.acelera(p.trecho(t, self.MERGULHA, self.bate), 1.5)
        return p.entre(self.alto[0], self.ctx.b[0], f), p.entre(self.alto[1], self.ctx.b[1], f)

    def _voadora(self, x: float, y: float) -> list[Peca]:
        s = self.lado
        return [
            self.ela(self.corpo(self.para_la("fogueira:levantar"), 2), (x, y), 1.0, True),
            self.luva(x - s * 14, y - 24, 180, s > 0, 1.0, True),
        ]

    def _ela(self, t: float) -> list[Peca]:
        a, b, s = self.ctx.a, self.ctx.b, self.lado
        if t < self.ABAIXA:
            return self.calca(t, self.CALCA)
        if t < self.SALTA:
            return self.guarda(a, 4 if t < self.ABAIXA + 0.06 else 5)
        if t < self.TOPO:
            f = p.freia(p.trecho(t, self.SALTA, self.TOPO), 2)
            x, y = p.entre(a[0], self.alto[0], f), p.entre(a[1], self.alto[1], f)
            return self.bracos((x, y), 6, frente=False)
        if t < self.MERGULHA:  # para no ar e se vira
            x, y = self.alto
            y -= 5 * math.sin(math.pi * p.trecho(t, self.TOPO, self.MERGULHA))
            return self.bracos((x, y), 8, frente=True) if t < self.TOPO + 0.1 else self._voadora(x, y)
        if t < self.bate:
            x, y = self._mergulho(t)
            return self._voadora(x, y)
        dt = t - self.bate
        if t < self.levanta:  # o joelho e o punho no chão
            c = self.corpo(self.para_la("fogueira:levantar"), 2)
            tranco = 3 if dt < 0.07 else 0
            return [
                self.ela(c, (b[0], b[1] + tranco)),
                self.luva(b[0] - s * 14, b[1] - 24 + tranco, 180, s > 0),
            ]
        dt = t - self.levanta
        if dt < 0.4:
            i = 3 if dt < 0.1 else 4 if dt < 0.2 else 5 if dt < 0.3 else 6
            return [self.ela(self.corpo(self.para_la("fogueira:levantar"), i), b)]
        c = self.tocar(
            (
                (0.0, self.para_la("virar"), 3),
                (0.1, "orgulhosa", 0),
                (0.2, "orgulhosa", 3),
                (0.6, "orgulhosa", 8),
                (0.7, "orgulhosa", 11),
                (1.15, "orgulhosa", 14),
                (1.25, "", 0),
            ),
            dt - 0.4,
        )
        return [self.ela(c, b), *self._cinto(t)]

    def _cinto(self, t: float) -> list[Peca]:
        """O cinturão cai do alto, passa da cintura e volta."""
        if t < self.cinto - 0.24 or t > self.fim:
            return []
        b = self.ctx.b
        f = p.acelera(p.trecho(t, self.cinto - 0.24, self.cinto), 1.6)
        y = b[1] - 102 - 330 * (1 - f)
        if t > self.cinto:
            y += 5 * p.mola(t - self.cinto, 3.2, 0.35) if t - self.cinto < 0.35 else 0
        n = int((t - self.cinto - 0.25) / 0.07)
        q = self.arte.cinturao[n if 0 <= n < len(self.arte.cinturao) else 0]
        nivel = 1 - p.trecho(t, self.fim - 0.14, self.fim)
        return [p.no_meio(q, b[0] - 2, y, nivel, False)]

    def pecas(self, t: float) -> list[Peca]:
        return [
            *p.graos(self.fogo, t, t < self.bate),
            *self._ela(t),
            *p.graos(self.graos, t),
            *self.estalo(t - self.bate, self.ctx.b[0] - self.lado * 14, self.ctx.b[1] - 6, 40),
        ]


def criar(ctx: Ctx, t0: float) -> Cena | None:
    luvas, placa, cinto = (arte("luta", n) for n in ("luvas", "placa-ko", "cinturao"))
    if not luvas or not placa or not cinto or len(placa) <= APAGADA:
        return None
    if luvas[0].shape[:2] != (94, 86) or placa[0].shape[:2] != (92, 136) or cinto[0].shape[:2] != (60, 134):
        return None
    return (Subir if ctx.sobe else Descer)(ctx, t0, _Arte(luvas[0], placa, cinto))

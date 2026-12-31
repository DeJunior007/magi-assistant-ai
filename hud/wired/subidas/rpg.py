"""RPG: o d20. Subindo, ela joga o dado, que cresce quicando. Tirou 20 (1 em 4): a coluna de luz a leva em
pé no dado, de rainha. Não tirou: ele a pega por baixo e a arremessa; ela cai de pé, faz cara de quem quis,
e o dado volta do céu na cabeça dela. Descendo, o dado despenca da beirada com ela correndo em cima.

A peça: ``rpg/dado-de-vinte`` (só o dado, sem o pedestal; os quadros 1 a 11 acendem o 20)."""

from __future__ import annotations

import math

from ._oficina import (
    Ato,
    Fig,
    acelera,
    arco,
    coluna,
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
    sola,
)
from .base import Cena, Ctx, Peca, arte

TAM = (116, 201)
DADO = ((50, 0), (60, 0), (99, 22), (99, 77), (55, 101), (51, 101), (8, 77), (8, 22))
ACESO = (1, 12)  # a tag ``vinte``
CHANCE_20 = 0.25
NA_MAO, GRANDE = 0.3, 1.25
SOLTA = 0.6
FOLGA = 4  # px que os pés afundam no alto do dado
VEZES_POR_VOLTA = 360 / (math.tau * 46)  # graus por px rolado, no tamanho 1


def _recortes(folha):
    dados = [Fig(poligono(q, DADO)) for q in folha[: ACESO[1]]]
    if not dados[0].px.size:
        return None
    return dados, cores(dados[0].px, 6)[2:]


class _Dado(Ato):
    usa = ("dado-de-vinte",)

    def __init__(self, ctx: Ctx, t0: float, recortes, **tempos: float) -> None:
        super().__init__(ctx, t0, **tempos)
        self.dados, self.cores = recortes
        self.alto = self.dados[0].h  # do pé ao topo, no tamanho 1
        r = ctx.rng
        self.po = r.random((10, 3))
        self.brilho = r.random((20, 3))
        self.chuva = r.random((26, 3))

    def dado(
        self,
        x: float,
        pe: float,
        graus: float,
        e: float,
        amassa: float = 0.0,
        nivel: float = 1.0,
        aceso: int = 0,
    ) -> Peca:
        """O dado com o pé em ``pe`` (``amassa`` > 0: achatado)."""
        meio = pe - self.alto * e * (1 - amassa) / 2
        return self.dados[aceso].em(x, meio, graus, e * (1 + amassa), e * (1 - amassa), nivel)

    def jogada(self, t: float) -> tuple[list[Peca], tuple[float, float] | None]:
        """O gesto e os dois quiques, até o dado parar grande na frente dela: (as peças, onde ele está)."""
        a, lado = self.ctx.a, self.ctx.lado
        c, mao = gesto_de_jogar(self, t, SOLTA, lado)
        out = [self.ela(c, a)]
        if mao is None:
            return out, None
        p0 = a[0] + mao[0], a[1] + mao[1]
        if t < SOLTA:
            e = NA_MAO * mola(fase(t, SOLTA * 0.45, SOLTA * 0.7))
            out.append(self.dados[0].em(p0[0], p0[1] - 6, 15 * lado, max(e, 0.05), max(e, 0.05)))
            return out, None
        chao1, chao2 = a[0] + lado * 105, a[0] + lado * 150
        t1, t2 = SOLTA + 0.34, SOLTA + 0.7
        if t < t1:
            f = (t - SOLTA) / (t1 - SOLTA)
            e = NA_MAO + (0.75 - NA_MAO) * f
            x, y = arco(p0, (chao1, a[1]), 60, f)
            out.append(self.dado(x, y, lado * 420 * f, e))
        elif t < t2:
            f = (t - t1) / (t2 - t1)
            e = 0.75 + (GRANDE - 0.75) * f
            x, y = arco((chao1, a[1]), (chao2, a[1]), 78, f)
            out.append(self.dado(x, y, lado * (420 + 300 * f), e, 0.25 * max(0.0, 1 - f * 5)))
            out += poeira(chao1, a[1], (t - t1) / 0.35, self.po, self.cores[1:], 70)
        else:
            return out, (chao2, a[1])
        return out, None


class Vinte(_Dado):
    """20 natural."""

    LUZ, SOBE, CHEGA, FIM = 1.55, 1.95, 3.05, 4.2

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM + 0.1, entra=self.CHEGA, some=self.SOBE, volta_ate=SOLTA
        )

    def luz(
        self, x: float, y0: float, y1: float, larg: float, nivel: float, frente: bool = True
    ) -> list[Peca]:
        c = self.cores
        return coluna(
            x,
            y0,
            y1,
            (
                (larg, c[2], 0.3 * nivel),
                (larg * 0.62, c[3], 0.42 * nivel),
                (larg * 0.25, (255, 255, 255), 0.6 * nivel),
            ),
            frente,
        )

    def pecas(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        if t < SOLTA + 0.7:
            return self.jogada(t)[0]
        aceso = ACESO[0] + min(ACESO[1] - ACESO[0] - 1, int(fase(t, 1.32, 1.7) * (ACESO[1] - ACESO[0])))
        aceso = min(aceso, len(self.dados) - 3) if t > 1.5 else aceso
        meio = a[0] + self.ctx.lado * 150
        topo = self.alto * GRANDE - FOLGA
        if t < self.LUZ:  # parou no 20: assenta e acende
            f = fase(t, SOLTA + 0.7, self.LUZ)
            c = self.pose("alert", 5)
            amassa = 0.22 * math.exp(-5 * f) * math.cos(12 * f)
            return [
                self.ela(c, a),
                self.dado(meio, a[1], 0, GRANDE, amassa, aceso=aceso),
                *poeira(meio, a[1], f, self.po, self.cores[1:], 110),
                *pontos(estouro(meio, a[1] - topo / 2, (t - 1.33) / 0.5, self.brilho, self.cores, 120)),
            ]
        if t < self.CHEGA:
            f = fase(t, self.LUZ, self.SOBE)  # ela pula no dado, já dentro da luz
            g = macio(fase(t, self.SOBE, self.CHEGA))
            x = meio + (b[0] - meio) * g
            pe = a[1] + (b[1] + topo - a[1]) * g
            pes = arco(a, (meio, a[1] - topo), 46, f) if f < 1 else (x, pe - topo)
            c = self.pose("pulinho", 4) if f < 1 else self.pose("pulinho", 7 + int(t * 10) % 5)
            if f >= 1:
                pes = pes[0], pes[1] + sola(c)
            amassa = 0.16 * math.exp(-9 * (t - self.SOBE)) if t > self.SOBE else 0.0
            luz = self.luz(x, b[1] - 420, pe + 4, 176 * mola(fase(t, self.LUZ, self.LUZ + 0.25)), 1.0)
            fagulhas = []
            for k, (u, v, n) in enumerate(self.chuva):
                q = (v + t * (0.7 + 0.6 * n)) % 1.0
                fagulhas.append(
                    (
                        x + (u - 0.5) * 165,
                        pe - 620 * q,
                        (self.cores[3], (255, 255, 255))[k % 2],
                        3 + round(5 * n),
                    )
                )
            fagulhas = [p for p in fagulhas if p[1] > b[1] - 420]
            return [
                *luz,
                self.dado(x, pe, 0, GRANDE, amassa, aceso=aceso),
                self.ela(c, pes, frente=True),
                *pontos(fagulhas),
            ]
        u = t - self.CHEGA
        c = (
            self.anda("orgulhosa", fase(t, self.CHEGA + 0.15, self.FIM), 0, 21)
            if u > 0.12
            else self.pose("pulinho", 14)
        )
        f = fase(u, 0.0, 0.35)
        out = [*self.luz(b[0], b[1] - 420, b[1] + topo * (1 - f), 176 * (1 - f), 1.0, False), self.ela(c, b)]
        if f < 1:  # o dado encolhe embaixo do piso e vira faísca
            out.append(
                self.dado(
                    b[0],
                    b[1] + topo + 70 * f * f,
                    0,
                    GRANDE * (1 - 0.7 * f),
                    nivel=1.2 * (1 - f),
                    aceso=aceso,
                )
            )
        return out + pontos(estouro(b[0], b[1] - 110, u / 0.75, self.brilho, self.cores, 190, 60))


class Arremesso(_Dado):
    """Qualquer outro número."""

    ROLA, PEGA, JOGA, CHEGA, CABECA, FIM = 1.42, 1.6, 1.74, 2.5, 3.3, 4.2

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM + 0.1, entra=self.CHEGA, some=self.JOGA, volta_ate=SOLTA
        )

    def pecas(self, t: float) -> list[Peca]:
        a, b, lado = self.ctx.a, self.ctx.b, self.ctx.lado
        if t < SOLTA + 0.7:
            return self.jogada(t)[0]
        meio, alto = a[0] + lado * 150, self.alto * GRANDE
        volta = VEZES_POR_VOLTA / GRANDE
        if t < self.JOGA:  # encosta, toma impulso para trás e vem para baixo dela
            f = fase(t, SOLTA + 0.7, self.ROLA)
            x = meio + lado * 26 * math.sin(math.pi / 2 * f)
            if t >= self.ROLA:
                x = meio + lado * 26 + (a[0] - meio - lado * 26) * acelera(fase(t, self.ROLA, self.PEGA))
            perto = max(0.0, 1 - abs(x - a[0]) / (alto * 0.55))
            sobe = (alto - FOLGA) * math.sqrt(1 - (1 - perto) ** 2) if t >= self.ROLA else 0.0
            amassa = 0.3 * math.sin(math.pi / 2 * fase(t, self.PEGA, self.JOGA))
            sobe *= 1 - amassa
            graus = lado * 720 + (x - meio) * volta
            c = self.pose("expr2:surpresa", 3 if t < self.ROLA else 6)
            return [
                self.dado(x, a[1], graus, GRANDE, amassa),
                self.ela(c, (a[0], a[1] - sobe), frente=sobe > 0),
                *poeira(meio, a[1], (t - SOLTA - 0.7) / 0.35, self.po, self.cores[1:], 90),
            ]
        de = a[0], a[1] - alto * 0.7
        out: list[Peca] = []
        u = t - self.JOGA
        if t < self.CHEGA:
            f = fase(t, self.JOGA, self.CHEGA)
            pes = arco(de, b, 105, f)
            desce = f > 0.5 and arco(de, b, 105, f - 0.02)[1] < pes[1]
            out.append(self.ela(self.pose("expr2:surpresa", 6), pes, frente=not desce))
        else:
            v = t - self.CHEGA
            if v < 0.34:
                c = self.pose("fogueira:levantar", 3 + int(v / 0.115), lado)
            elif t < self.CABECA:
                c = self.anda("orgulhosa", fase(t, self.CHEGA + 0.34, self.CABECA), 0, 10)
            elif t < self.CABECA + 0.55:
                c = self.anda("expr2:bocejo", fase(t, self.CABECA, self.CABECA + 0.3), 3, 3)
            else:
                c = self.anda("emburrada", fase(t, self.CABECA + 0.55, self.FIM), 8, 21)
            abaixa = 5 if self.CABECA <= t < self.CABECA + 0.1 else 0
            out.append(self.ela(c, (b[0], b[1] + abaixa)))
            out += poeira(b[0], b[1], v / 0.45, self.po, self.cores[1:], 115)
        # o dado sobe mais rápido que ela, some no alto e volta pequeno
        if u < 0.6:
            f = u / 0.6
            y = a[1] - (a[1] - b[1] + 560) * freia(f)
            amassa = 0.3 * math.cos(20 * u) * math.exp(-8 * u)
            out.insert(
                0,
                self.dado(
                    a[0] + (b[0] - a[0]) * f * 0.8,
                    y,
                    lado * (720 - 900 * f),
                    GRANDE * (1 - 0.5 * f),
                    -abs(amassa),
                ),
            )
            out += poeira(a[0], a[1], u / 0.45, self.po, self.cores[1:], 130)
        cabeca = b[1] - 224
        if t > self.CABECA - 0.45:
            if t < self.CABECA:
                f = acelera(fase(t, self.CABECA - 0.45, self.CABECA))
                x, y, nivel = b[0], cabeca - 330 * (1 - f), 1.0
            else:
                f = fase(t, self.CABECA, self.CABECA + 0.7)
                x, y = arco((b[0], cabeca), (b[0] - lado * 105, b[1]), 48, f)
                nivel = 1 - fase(f, 0.8, 1.0)
            if nivel > 0:
                out.append(self.dado(x, y, -lado * 540 * f, 0.42, nivel=nivel))
        return out + pontos(estouro(b[0], cabeca, (t - self.CABECA) / 0.4, self.brilho[:9], self.cores, 70))


class Descida(_Dado):
    CAI, PEGA, RODA, BEIRA, CHAO, PARA, FIM = 0.42, 0.72, 1.0, 1.35, 1.95, 2.75, 4.0

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, recortes, duracao=self.FIM + 0.1, entra=self.CHAO, some=self.BEIRA, volta_ate=self.CAI
        )

    def _caminho(self, t: float) -> tuple[float, float, float]:
        """(x, pé, amassado) do dado."""
        a, b, lado = self.ctx.a, self.ctx.b, self.ctx.lado
        longe = a[0] + lado * 170
        if t < self.CAI:
            return longe, a[1] - 420 * (1 - acelera(fase(t, 0.1, self.CAI))), 0.0
        if t < self.RODA:
            f = fase(t, self.PEGA - 0.14, self.RODA)
            bate = 0.28 * math.exp(-12 * (t - self.CAI)) * math.cos(20 * (t - self.CAI))
            return longe + (a[0] - longe) * macio(f), a[1], bate
        beira = a[0] + lado * 74
        if t < self.BEIRA:
            return a[0] + (beira - a[0]) * acelera(fase(t, self.RODA, self.BEIRA)), a[1], 0.0
        chao = b[0] - lado * 90
        if t < self.CHAO:
            f = fase(t, self.BEIRA, self.CHAO)
            return (*arco((beira, a[1]), (chao, b[1]), 34, f), -0.1 * f)
        f = fase(t, self.CHAO, self.CHAO + 0.34)
        u = t - self.CHAO
        x = (
            chao
            + (b[0] - chao) * fase(t, self.CHAO, self.PARA)
            + lado * 260 * macio(fase(t, self.PARA, self.FIM))
        )
        return x, b[1] - 34 * math.sin(math.pi * f), 0.3 * math.exp(-14 * u) * math.cos(18 * u)

    def pecas(self, t: float) -> list[Peca]:
        a, b, lado = self.ctx.a, self.ctx.b, self.ctx.lado
        x, pe, amassa = self._caminho(t)
        alto = self.alto * GRANDE * (1 - amassa)
        graus = (x - a[0]) * VEZES_POR_VOLTA / GRANDE
        monta = freia(fase(t, self.PEGA + 0.02, self.RODA - 0.02))
        nivel = 1 - fase(t, self.FIM - 0.5, self.FIM)
        out = [self.dado(x, pe, graus, GRANDE, amassa, nivel)] if t > 0.1 else []
        if t < self.PEGA:
            c = (
                self.ctx.parada
                if t < self.CAI
                else self.pose("expr2:surpresa", 3 + int(fase(t, self.CAI, self.PEGA) * 4))
            )
            pulo = 14 * math.sin(math.pi * fase(t, self.CAI, self.CAI + 0.2))  # o tranco do dado no piso
            ela = self.ela(c, (a[0], a[1] - pulo))
        elif t < self.PARA:  # correndo em cima; quanto mais rápido ele roda, mais ela corre
            c = self.pose("andar", int(t * 34) % 18, lado)
            treme = 5 * abs(math.sin(t * 17))
            pes = (x, pe - alto + FOLGA - treme) if monta >= 1 else entre(a, (x, pe - alto), monta)
            if self.CHAO <= t:
                pes = pes[0], pes[1] - 30 * math.sin(math.pi * fase(t, self.CHAO + 0.02, self.CHAO + 0.36))
            ela = self.ela(c, pes, frente=True)
        else:
            f = fase(t, self.PARA, self.PARA + 0.4)
            topo = b[0], b[1] - self.alto * GRANDE + FOLGA
            if f < 1:
                ela = self.ela(self.pose("pulinho", 6), arco(topo, b, 42, f), frente=True)
            else:
                v = t - self.PARA - 0.4
                c = (
                    self.pose("fogueira:levantar", 4, lado)
                    if v < 0.12
                    else self.anda("expr2:rindo", fase(v, 0.12, 0.85), 2, 20)
                )
                ela = self.ela(c, b)
        out.append(ela)
        out += poeira(a[0] + lado * 170, a[1], (t - self.CAI) / 0.4, self.po, self.cores[1:], 110)
        out += poeira(b[0] - lado * 90, b[1], (t - self.CHAO) / 0.45, self.po, self.cores[1:], 140)
        return out + poeira(b[0], b[1], (t - self.PARA - 0.4) / 0.35, self.po[:6], self.cores[1:], 70)


def criar(ctx: Ctx, t0: float) -> Cena | None:
    folha = arte("rpg", "dado-de-vinte")
    if not folha or folha[0].shape[1::-1] != TAM or len(folha) < ACESO[1]:
        return None
    r = guardado("rpg-dado", folha, _recortes)
    if r is None:
        return None
    if not ctx.sobe:
        return Descida(ctx, t0, r)
    return (Vinte if ctx.rng.random() < CHANCE_20 else Arremesso)(ctx, t0, r)


__all__ = ["criar"]

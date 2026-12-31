"""Lego: subindo, ela vira o mosaico de peças dela mesma, dos pés à cabeça, entende o que aconteceu e
desmonta num monte; as peças voam para o outro piso e a remontam, e o cabelo, que nem peruca de boneco,
encaixa por último. Descendo, uma torre de blocos cresce até ela; ela pula em cima, toda orgulhosa, e as
peças de baixo saem voando, cada vez mais rápido.

As peças: o corpo dela (cada bloco é a cor daquele pedaço dela) e ``lego/torre`` (as fatias da torre e a
tampa)."""

from __future__ import annotations

import math

import numpy as np

from ..subida_carta import Corpo
from ._oficina import (
    Ato,
    Fig,
    acelera,
    aparar,
    arco,
    cores,
    estouro,
    fase,
    guardado,
    macio,
    poeira,
    pontos,
)
from .base import Cena, Ctx, Peca, arte

LADO = 8  # px do bloco do mosaico: maior que isto, o rosto não se lê
BASE_DO_MONTE = 30  # blocos na fileira de baixo do monte
PERUCA, PAIRA = (
    -186,
    74,
)  # dali para cima (px dos pés) é o cabelo, e a que altura ele espera antes de encaixar

TAM, NIVEL_CHEIO = (107, 299), 4  # a torre: o quadro com ela inteira
QUINA, INCLINA = 69, 0.71  # onde a frente vira o lado, e quanto o lado sobe por px
PRIMEIRA, FATIA, PASSO = 57, 21, 20  # a 1ª divisa (px do quadro), a altura da fatia e o passo na torre
CORES = (5, 0, 1, 3)  # quais fatias entram, de baixo para cima: verde, amarela, azul, vermelha
PISA = 13  # px da divisa de cima até os pés dela, no tampo


# ---------------------------------------------------------------- o mosaico dela


class Mosaico:
    """O corpo em blocos de ``LADO``: a imagem de cada um e onde ele fica, dos pés."""

    def __init__(self, c: Corpo) -> None:
        h, w = c.px.shape[:2]
        x0, y0 = c.ref[0] % LADO - LADO, c.ref[1] % LADO - LADO  # a grade casa com os pés
        self.blocos: list[tuple[np.ndarray, int, int]] = []
        for y in range(y0, h, LADO):
            for x in range(x0, w, LADO):
                q = c.px[max(0, y) : y + LADO, max(0, x) : x + LADO]
                op = q[..., 3] > 0
                if op.sum() >= LADO * LADO * 0.36:
                    c3 = q[op][:, :3].astype(int)
                    claro = c3.min(1) > 215  # o branco do olho arregalado não pode sumir na mediana
                    cor = np.median(c3[claro] if claro.mean() > 0.12 else c3, 0)
                    self.blocos.append((_bloco(cor), x - c.ref[0], y - c.ref[1]))
        self.blocos.sort(key=lambda b: (-b[2], b[1]))  # dos pés à cabeça


def _bloco(cor: np.ndarray) -> np.ndarray:
    """O bloco de frente: a cor do pedaço, a borda e o pino, com a luz de cima."""
    n = LADO
    claro, escuro = np.minimum(255, cor * 1.22 + 22), cor * 0.62
    px = np.empty((n, n, 4), np.uint8)
    px[..., 3] = 255
    px[..., :3] = cor
    px[0, :, :3] = px[:, 0, :3] = claro
    px[-1, :, :3] = px[:, -1, :3] = escuro
    yy, xx = np.mgrid[0:n, 0:n] - (n - 1) / 2
    r = np.hypot(yy, xx)
    aro = (r > 0.29 * n - 1) & (r <= 0.29 * n)
    px[aro & (yy + xx < 0), :3] = claro
    px[aro & (yy + xx >= 0), :3] = escuro
    return px


def _colar(blocos: list[tuple[np.ndarray, float, float]], frente: bool) -> list[Peca]:
    """Os blocos numa peça só (são mais de cem: um por um custaria caro)."""
    if not blocos:
        return []
    pos = [(b, round(x), round(y)) for b, x, y in blocos]
    x0, y0 = min(p[1] for p in pos), min(p[2] for p in pos)
    w, h = max(p[1] for p in pos) - x0 + LADO, max(p[2] for p in pos) - y0 + LADO
    px = np.zeros((h, w, 4), np.uint8)
    for b, x, y in pos:
        px[y - y0 : y - y0 + LADO, x - x0 : x - x0 + LADO] = b
    return [Peca(px, x0, y0, 1.0, frente)]


def _aceso(b: np.ndarray, f: float) -> np.ndarray:
    """O bloco clareado (o "clic" do encaixe)."""
    if f <= 0:
        return b
    out = b.copy()
    out[..., :3] = (b[..., :3] + (255 - b[..., :3].astype(int)) * min(1.0, f)).astype(np.uint8)
    return out


class Subida(Ato):
    VIRA, VIROU, DESABA, MONTE, VOA, QUASE, CLIC, FIM = 0.3, 0.8, 1.05, 1.62, 1.75, 2.75, 3.12, 4.2
    VOO = 0.46
    G = 1900  # px/s²

    def __init__(self, ctx, t0, recortes) -> None:
        super().__init__(
            ctx, t0, duracao=self.FIM + 0.1, entra=self.QUASE, some=self.DESABA, volta_ate=self.VIROU
        )
        self.m = Mosaico(self.pose("expr2:surpresa", 6))
        self.cores = recortes[2]
        r = ctx.rng
        n = len(self.m.blocos)
        self.sorte = r.random((max(1, n), 4))
        self.brilho = r.random((22, 3))
        self.po = r.random((10, 3))
        # o monte: as fileiras, de baixo para cima; quem está embaixo nela cai primeiro e fica embaixo
        self.vagas: list[tuple[float, float]] = []
        larg, nivel, niveis = BASE_DO_MONTE, 1, []
        while len(self.vagas) < n:
            niveis += [nivel] * larg
            self.vagas += [((q - (larg - 1) / 2) * (LADO + 1) - LADO / 2, -LADO * nivel) for q in range(larg)]
            larg, nivel = max(5, larg - 1 - nivel % 2), nivel + 1
        ate = self.QUASE - self.VOO - self.VOA
        self.sai = [self.VOA + ate * k / max(1, n - 1) for k in range(n)]  # dos pés à cabeça
        # quando cada fileira do monte ficou vazia: as de cima descem um degrau
        self.vazia = (
            [self.sai[max(i for i in range(n) if niveis[i] == q)] for q in range(1, niveis[n - 1] + 1)]
            if n
            else []
        )

    def _vaga(self, i: int, t: float) -> tuple[float, float]:
        """Onde o bloco ``i`` está entre o desabar e o monte."""
        a = self.ctx.a
        _b, dx, dy = self.m.blocos[i]
        vx, vy = self.vagas[i]
        u = t - self.DESABA - 0.0011 * -dy - 0.05 * self.sorte[i, 0]
        if u <= 0:
            return a[0] + dx, a[1] + dy
        cai = vy - dy
        dur = math.sqrt(2 * max(1.0, cai) / self.G)
        x = a[0] + dx + (vx - dx) * min(1.0, u / max(dur, 0.12))
        vy += LADO * sum(acelera(fase(t, v, v + 0.07)) for v in self.vazia[: max(0, round(-vy / LADO) - 1)])
        if u < dur:
            return x, a[1] + dy + self.G * u * u / 2
        v = u - dur
        quica = (8 + 16 * self.sorte[i, 1]) * math.sin(math.pi * min(1.0, v / 0.2))
        return x, a[1] + vy - max(0.0, quica)

    def pecas(self, t: float) -> list[Peca]:
        a, b, m = self.ctx.a, self.ctx.b, self.m.blocos
        if t < self.DESABA:
            c = (
                self.ctx.parada
                if t < 0.1
                else self.anda("expr2:surpresa", fase(t, 0.1, self.VIRA + 0.2), 0, 6)
            )
            if t < self.VIRA:
                return [self.ela(c, a)]
            onda = -252 * fase(t, self.VIRA, self.VIROU)  # a altura em que ela está virando peça
            out = [self.corte(self.ela(c, a), y1=a[1] + onda)] if t < self.VIROU else []
            treme = round(2 * math.sin(70 * t)) if t > self.VIROU + 0.1 else 0
            return out + _colar(
                [
                    (_aceso(px, 0.85 - (dy - onda) / 46), a[0] + dx + treme, a[1] + dy)
                    for px, dx, dy in m
                    if dy >= onda
                ],
                False,
            )
        no_chao, voando, prontos = [], [], []
        espera = PAIRA * (1 - acelera(fase(t, self.CLIC - 0.13, self.CLIC)))
        if espera == PAIRA:
            espera += 5 * math.sin(9 * (t - self.QUASE)) * fase(t, self.QUASE - 0.1, self.QUASE)
        for i, (px, dx, dy) in enumerate(m):
            u = t - self.sai[i]
            if dy <= PERUCA:
                dy -= espera
            if u < 0:
                x, y = self._vaga(i, t)
                if t > self.MONTE and self.sai[i] - t < 0.12:  # treme antes de sair
                    x += round(1.5 * math.sin(90 * t + i))
                no_chao.append((px, x, y))
            elif u < self.VOO:
                f = u / self.VOO
                g = macio(f)
                x, y = arco(self._vaga(i, self.sai[i]), (b[0] + dx, b[1] + dy), 40 + 60 * self.sorte[i, 2], g)
                x += 26 * (self.sorte[i, 3] - 0.5) * math.sin(math.pi * f)
                voando.append((px, x, y))
            else:
                (voando if m[i][2] <= PERUCA and espera else prontos).append(
                    (_aceso(px, 0.9 - (u - self.VOO) / 0.13), b[0] + dx, b[1] + dy)
                )
        out = [*_colar(no_chao, False)]
        u = t - self.CLIC
        if u < 0:
            out += _colar(prontos, False) + _colar(voando, True)
        else:  # encaixou: a luz desce do alto e ela é ela de novo, no pulinho
            onda = -252 * (1 - fase(u, 0.05, 0.3))
            c = self.anda("pulinho", fase(u, 0.05, 0.95), 1, 18)
            out.append(self.corte(self.ela(c, b), y1=b[1] + onda))
            if u < 0.3:
                out += _colar(
                    [
                        (_aceso(px, 0.9 - (dy - onda) / 40), b[0] + dx, b[1] + dy)
                        for px, dx, dy in m
                        if dy >= onda
                    ],
                    False,
                )
        out += poeira(a[0], a[1], (t - self.DESABA - 0.3) / 0.5, self.po, self.cores[2:], 130)
        return out + pontos(estouro(b[0], b[1] - 225, u / 0.5, self.brilho, self.cores, 120, 30))


# ---------------------------------------------------------------- a torre


def _recortes(folha):
    px = folha[NIVEL_CHEIO]
    h, w = px.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    divisa = yy + np.maximum(0, xx - QUINA) * INCLINA - (xx - 12) / 57 * 2 * (xx <= QUINA) - 2 * (xx > QUINA)
    dentro = (px[..., 3] > 0) & (xx >= 12) & (xx < 95)
    fatias = []
    for k in CORES:
        ini = PRIMEIRA + 20.75 * k
        m = dentro & (divisa >= ini) & (divisa < ini + FATIA)
        if not m.any():
            return None
        p = px[:, 12:95].copy()
        p[~m[:, 12:95]] = 0
        ys = np.flatnonzero(m.any(1))
        fatias.append((p[ys[0] : ys[-1] + 1], round(ini) - int(ys[0])))  # a 2ª: da ponta de cima até a divisa
    m = dentro & (divisa < PRIMEIRA + 1)
    if not m.any():
        return None
    ys = np.flatnonzero(m.any(1))
    p = px[:, 12:95].copy()
    p[~m[:, 12:95]] = 0
    tampa = p[ys[0] : ys[-1] + 1], PRIMEIRA - int(ys[0])
    soltas = [Fig(_solta(f, alto, tampa)) for f, alto in fatias]
    vivas = [tuple(int(v) for v in np.median(f[f[..., 3] > 0][:, :3], 0)) for f, _a in fatias]
    return fatias, tampa, [*vivas, *cores(tampa[0], 3)[1:]], soltas


def _solta(fatia: np.ndarray, alto: int, tampa: tuple[np.ndarray, int]) -> np.ndarray:
    """O bloco inteiro de uma cor: a fatia e a tampa, tingida com a cor dela."""
    t, ta = tampa
    lum = t[..., :3].astype(float).mean(2)
    cor = np.median(fatia[fatia[..., 3] > 0][:, :3].astype(float), 0)
    tinta = np.clip(cor * (lum / max(1.0, np.median(lum[t[..., 3] > 0])))[..., None], 0, 255)
    topo = max(alto, ta)
    px = np.zeros((topo + max(fatia.shape[0] - alto, t.shape[0] - ta), fatia.shape[1], 4), np.uint8)
    for im, sobe, rgb in ((t, ta, tinta), (fatia, alto, None)):
        alvo = px[topo - sobe : topo - sobe + im.shape[0]]
        m = im[..., 3] > 0
        alvo[m] = im[m]
        if rgb is not None:
            alvo[m, :3] = rgb[m]
    return aparar(px)


class Descida(Ato):
    usa = ("torre",)
    CRESCE, PRONTA, PULA, EM_CIMA, ORGULHO, FIM = 0.15, 0.8, 0.85, 1.17, 1.55, 4.1

    def __init__(self, ctx, t0, recortes) -> None:
        self.fatias, self.tampa, self.cores, self.soltas = recortes
        self.alto = max(PASSO * 2, ctx.b[1] - ctx.a[1])
        self.n = max(2, round((self.alto - PISA) / PASSO))
        # as saídas: devagar, e cada vez mais rápido
        passos = 0.05 + 0.13 * np.linspace(1, 0, self.n) ** 1.8
        self.saidas = self.ORGULHO + np.cumsum(passos) - passos[0]
        self.chao = float(self.saidas[-1]) + 0.12
        super().__init__(
            ctx,
            t0,
            duracao=max(self.FIM, self.chao + 1.1),
            entra=self.chao,
            some=self.PULA,
            volta_ate=self.PULA,
        )
        r = ctx.rng
        self.sorte = r.random((self.n, 4))
        self.brilho = r.random((18, 3))
        self.po = r.random((10, 3))

    def _foram(self, t: float) -> float:
        """Quantas peças de baixo já saíram, com a queda de cada uma (0 → 1, acelerando)."""
        return sum(acelera(fase(t, s, s + 0.085)) for s in self.saidas)

    def _x(self, foram: float) -> float:
        """Cada peça que sai empurra a torre um pouco para onde ela vai."""
        return self.ctx.a[0] + (self.ctx.b[0] - self.ctx.a[0]) * foram / self.n

    def torre(self, t: float, foram: float) -> list[Peca]:
        """As fatias de baixo para cima; ``foram`` já saíram."""
        b, out = self.ctx.b, []
        x = self._x(foram) - self.tampa[0].shape[1] / 2
        cai = 0.0
        for j in range(self.n):
            if t >= self.saidas[j]:
                continue
            y = b[1] - PASSO * (j + 1 - foram)
            if t < self.PRONTA + 0.1:  # chega de cima e encaixa
                f = (t - self.CRESCE - (self.PRONTA - self.CRESCE - 0.1) * j / self.n) / 0.1
                if f < 0:
                    break
                y -= 46 * (1 - acelera(min(1.0, f)))
            p, sobe = self.fatias[j % len(self.fatias)]
            balanca = (
                round(2.2 * math.sin(26 * t + 0.35 * j) * j / self.n) if self.ORGULHO < t < self.chao else 0
            )
            out.append(Peca(p, round(x) + balanca, round(y) - sobe))
            cai = y, balanca
        if cai:
            p, sobe = self.tampa
            out.append(Peca(p, round(x) + cai[1], round(cai[0]) - sobe + 1))
        return out

    def voam(self, t: float) -> list[Peca]:
        """As que saíram: para os lados, girando, um quique e somem."""
        b, out = self.ctx.b, []
        for j, s in enumerate(self.saidas):
            u = t - s
            if not 0 <= u < 0.75:
                continue
            lado = 1 if j % 2 else -1
            v0, v1, v2, _v = self.sorte[j]
            x = self._x(j) + lado * (30 + (330 + 170 * v0) * u)
            y = b[1] - 14 - (190 + 260 * v1) * u + 1150 * u * u / 2
            fig = self.soltas[j % len(self.soltas)]
            if y > b[1] - 14:  # quica
                q = max(0.0, u - ((190 + 260 * v1) * 2 / 1150))
                y = b[1] - 14 - abs(math.sin(math.pi * q / 0.3)) * 34 * max(0.0, 1 - q / 0.45)
            out.append(fig.em(x, y, lado * (120 + 420 * v2) * u, 0.86, 0.86, 1 - fase(u, 0.55, 0.75)))
        return out

    def pecas(self, t: float) -> list[Peca]:
        a, b = self.ctx.a, self.ctx.b
        foram = self._foram(t)
        x, topo = self._x(foram), b[1] - PASSO * (self.n - foram) - PISA
        out = self.torre(t, foram) if t >= self.CRESCE else []
        if t < self.PULA:
            c = self.ctx.parada if t < 0.2 else self.anda("expr2:surpresa", fase(t, 0.2, self.PULA), 1, 15)
            ela = self.ela(c, a)
            out.insert(0, ela)
        elif t < self.EM_CIMA:
            f = fase(t, self.PULA, self.EM_CIMA)
            out.append(self.ela(self.pose("pulinho", 5), arco(a, (x, topo), 52, f), frente=True))
        elif t < self.chao:
            if t < self.ORGULHO:
                c = self.anda("orgulhosa", fase(t, self.EM_CIMA, self.EM_CIMA + 0.2), 0, 3)
            elif foram < 1.6:
                c = self.pose("orgulhosa", 5)
            else:
                c = self.pose("expr2:surpresa", 6)
            out.append(self.ela(c, (x, min(b[1], topo)), frente=True))
        else:
            u = t - self.chao
            if u < 0.16:
                c = self.pose("fogueira:levantar", 3 + int(u / 0.08), self.ctx.lado)
            elif u < 0.95:
                c = self.anda("expr2:rindo", fase(u, 0.16, 0.95), 2, 21)
            else:
                c = self.ctx.parada
            out.append(self.ela(c, b))
        out += self.voam(t)
        out += pontos(estouro(a[0], topo, (t - self.EM_CIMA) / 0.35, self.brilho[:10], self.cores, 70))
        return out + poeira(b[0], b[1], (t - self.chao) / 0.45, self.po, self.cores[4:], 120)


def criar(ctx: Ctx, t0: float) -> Cena | None:
    folha = arte("lego", "torre")
    if not folha or folha[0].shape[1::-1] != TAM or len(folha) <= NIVEL_CHEIO:
        return None
    r = guardado("lego-torre", folha, _recortes)
    return None if r is None else (Subida if ctx.sobe else Descida)(ctx, t0, r)


__all__ = ["criar"]

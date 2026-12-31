"""O objeto da subida é o do quarto, não uma cópia (Pedro, 2026-12-31).

Se o enfeite que a cena usa está à vista, ela o puxa para o bolso num fio de areia antes, ele fica fora do
lugar a cena inteira, e no fim a areia sai do bolso e o refaz onde estava. O bicho (``leva``) não vai para o
bolso: ele some do lugar quando aparece na cena, e volta depois.

``NoBolso`` embrulha a cena pronta (``subidas.Cena`` ou ``subida_carta.Salto``) com a mesma interface. O
enfeite só pergunta ``nivel(nome, mono)`` (1 = no lugar, 0 = no bolso): largada no meio, ele volta sozinho."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from PySide6.QtGui import QImage

from ..glitch_areia import Quadro
from ..subida_carta import PASSO_S, PRESSA, Corpo
from .base import Cena, Ctx, Peca

GESTO_S = 0.3  # vira para o objeto, de mão aberta
AREIA_S = 0.95  # o fio inteiro, do primeiro ao último grão
VOO_S = 0.5  # cada grão
PUXA_S = GESTO_S + AREIA_S + 0.2
N_GRAOS = 6000
GROSSO = 0.6  # a parte dos grãos de 2 px (o resto tem 1)
BOLSO = (12, -78)  # dos pés: a barra do casaco (o x vai para o lado do objeto)
ARCO = 40  # px que o fio sobe no meio
BICHO_S = 0.25


@dataclass(frozen=True)
class Objeto:
    """Um enfeite no quarto, em px do quadro dela: as células de agora e o canto."""

    nome: str
    px: np.ndarray
    x: int
    y: int


class _Fio(Cena):
    """A areia do objeto até o bolso (``f`` de 0 a 1; de trás para a frente, ela devolve)."""

    def __init__(self, ctx: Ctx, objetos: list[Objeto], gesto: Callable[[int], list[Corpo]]) -> None:
        super().__init__(ctx, 0.0, duracao=PUXA_S, entra=PUXA_S, some=PUXA_S, volta_ate=PUXA_S)
        cx = sum(o.x + o.px.shape[1] / 2 for o in objetos) / len(objetos)
        self.para = -1 if cx < ctx.a[0] else 1
        self.gesto = gesto(self.para)
        de, cor = [], []
        for o in objetos:
            ys, xs = np.nonzero(o.px[..., 3] > 127)
            if len(ys) > N_GRAOS // len(objetos):
                sel = ctx.rng.choice(len(ys), N_GRAOS // len(objetos), replace=False)
                ys, xs = ys[sel], xs[sel]
            de.append(np.stack([xs + o.x, ys + o.y], 1))
            cor.append(o.px[ys, xs, :3])
        self.de, self.cor = np.concatenate(de).astype(float), np.concatenate(cor)
        n, self.centro = len(self.de), self.de.mean(0)
        self.sai = ctx.rng.random(n) * (AREIA_S - VOO_S)
        self.grosso = ctx.rng.random(n) < GROSSO
        self.torto = ctx.rng.normal(0, 4, (n, 2))
        self.bolso = np.array([ctx.a[0] + self.para * BOLSO[0], ctx.a[1] + BOLSO[1]], float)

    def pecas(self, t: float) -> list[Peca]:
        out = [self.ela(self._corpo(t), self.ctx.a)]
        f = (t - GESTO_S - self.sai) / VOO_S
        voa = (f > 0) & (f < 1)
        if not voa.any():
            return out
        u = f[voa, None] ** 1.6
        # junta num fio antes de chegar: o meio da curva é quase o mesmo para todos
        meio = 0.45 * self.centro + 0.55 * self.bolso + 0.2 * (self.de[voa] - self.centro) - (0, ARCO)
        p = (1 - u) ** 2 * self.de[voa] + 2 * u * (1 - u) * meio + u ** 2 * self.bolso
        p += self.torto[voa] * np.sin(np.pi * u)
        p = np.rint(p).astype(int)
        x0, y0 = p.min(0)
        w, h = p.max(0) - (x0, y0) + 2
        px = np.zeros((h, w, 4), np.uint8)
        cor, grosso = np.pad(self.cor[voa], ((0, 0), (0, 1)), constant_values=255), self.grosso[voa]
        for dx, dy, quais in ((0, 1, grosso), (1, 1, grosso), (1, 0, grosso), (0, 0, slice(None))):
            px[p[quais, 1] - y0 + dy, p[quais, 0] - x0 + dx] = cor[quais]
        return [*out, Peca(px, int(x0), int(y0))]

    def _corpo(self, t: float) -> Corpo:
        g = self.gesto
        if not g:
            return self.ctx.parada
        perto = min(t, PUXA_S - t) / GESTO_S
        return g[min(len(g) - 1, int(max(0.0, perto) * len(g)))]


class NoBolso:
    """Puxa → a cena → devolve. A cena só começa a contar quando o bolso fechou."""

    por_tema = True

    def __init__(self, cena, ctx: Ctx, t0: float, bolso: list[Objeto], bichos: list[str],
                 gesto: Callable[[int], list[Corpo]]) -> None:
        self.cena, self.t0 = cena, t0
        self.nomes, self.bichos = {o.nome for o in bolso}, set(bichos)
        self._puxa = _Fio(ctx, bolso, gesto) if bolso else None
        self._ctx, self._bolso, self._gesto = ctx, bolso, gesto
        self._larga: _Fio | None = None
        self.x = self.y = 0
        self.t1 = t0 + (PUXA_S if bolso else 0.0)
        cena.t0 = self.t1
        self._fim_cena: float | None = None  # quando ela acabou
        self._corte: float | None = None  # interrompida ainda puxando: quando
        self._cache: tuple[int, tuple[Quadro, QImage]] | None = None

    # -------------------------------------------------------- a linha do tempo

    @property
    def voltou(self) -> bool:
        return self._corte is not None or self.cena.voltou

    def _fase(self, mono: float) -> tuple[str, float]:
        """(``puxa`` | ``cena`` | ``larga`` | ``fim``, quanto do bolso está cheio: 0 a ``PUXA_S``)."""
        if self._corte is not None:
            u = (self._corte - self.t0) - PRESSA * (mono - self._corte)
            return ("puxa", u) if u > 0 else ("fim", 0.0)
        if mono < self.t1:
            return "puxa", max(0.0, mono - self.t0)
        if self._fim_cena is None:
            if not self.cena.acabou(mono):
                return "cena", PUXA_S
            self._fim_cena = mono
        u = PUXA_S - (mono - self._fim_cena)
        return ("larga", u) if self._bolso and u > 0 else ("fim", 0.0)

    def interromper(self, mono: float) -> None:
        fase, _u = self._fase(mono)
        if fase == "puxa" and self._corte is None:
            self._corte = mono
        elif fase == "cena":
            self.cena.interromper(mono)

    def acabou(self, mono: float) -> bool:
        return self._fase(mono)[0] == "fim"

    def sumida(self, mono: float) -> bool:
        return self._fase(mono)[0] == "cena" and self.cena.sumida(mono)

    def chegando(self, mono: float) -> bool:
        fase = self._fase(mono)[0]
        return not self.voltou and (fase in ("larga", "fim") or fase == "cena" and self.cena.chegando(mono))

    def quadro_n(self, mono: float) -> int:
        return int(max(0.0, mono - self.t0) / PASSO_S + 1e-6)

    def prazo(self, mono: float) -> float:
        return mono + PASSO_S

    def caixas(self) -> list[tuple[int, int, int, int]]:
        return self.cena.caixas()

    def nivel(self, nome: str, mono: float) -> float:
        """Quanto do enfeite está no lugar dele."""
        fase, u = self._fase(mono)
        if fase == "fim":
            return 1.0
        if nome in self.nomes:
            return 1.0 - min(1.0, max(0.0, (u - GESTO_S) / (AREIA_S - VOO_S)))
        if nome in self.bichos and fase == "cena":
            return max(0.0, 1.0 - (mono - self.t1) / BICHO_S)
        return 1.0

    # -------------------------------------------------------- o desenho

    def _agora(self, mono: float) -> tuple[Quadro, QImage]:
        fase, u = self._fase(mono)
        if fase in ("cena", "fim") or self._puxa is None:
            return self.cena.quadro(mono), self.cena.cartas(mono)
        n = self.quadro_n(mono)
        if self._cache is None or self._cache[0] != n:
            fio = self._puxa
            if fase == "larga":
                if self._larga is None:
                    c = self._ctx
                    la = c.a if self.cena.voltou else c.b
                    self._larga = _Fio(Ctx(la, la, c.parada, c.corpo, c.rng, c.lado, c.sobe), self._bolso,
                                       self._gesto)
                fio = self._larga
            self._cache = n, fio._montar(int(u / PASSO_S))
        return self._cache[1]

    def quadro(self, mono: float) -> Quadro:
        return self._agora(mono)[0]

    def cartas(self, mono: float) -> QImage:
        return self._agora(mono)[1]


__all__ = ["NoBolso", "Objeto"]

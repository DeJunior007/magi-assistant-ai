"""Subir (e descer) por tema: em roguelike e jogo de carta ela joga uma carta para o outro piso e aparece onde
a carta caiu, como o Gambit (Pedro, 2026-12-31; ``specs/condessa-companhia/leva3.md``, E1).

``subidas.SUBIDAS`` é a tabela: o gênero do jogo aberto (``santuario_luz_genero.genero_da_tela``) → a chance do jeito
dele a cada troca de piso; no resto das vezes, e em qualquer gênero fora da tabela, a escada de sempre.

| fase | o que se vê |
|---|---|
| gesto | ela se vira para onde vai, com a carta entre os dedos (a pose da pétala), e abre a mão |
| voo | a carta gira num arco até o outro piso, com rastro |
| cartas | ela vira cartas dos pés à cabeça; elas voam pelo mesmo arco e ela se junta onde a carta parou |

``Salto`` tem a interface do ``glitch_areia.Teleporte`` (o ator não distingue), mais ``cartas(mono)``: a
camada que vai por cima de tudo, até do guarda-corpo de cima. Tudo em px do quadro dela; o mesmo instante
repinta igual.

**A arte da carta** é a do enfeite ``carta-coringa`` de ``cartas``, do PC do Pedro (fora do repo): ``ler`` só
a endireita e reduz (vizinho mais próximo). Sem ela, ``None``: ela vai pela escada.
"""

from __future__ import annotations

import logging
import math
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

from . import acessorio_magia as magia
from . import santuario_generos as sg
from .glitch_areia import Quadro
from .glitch_salto import _rampa

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- a arte
FOLHA = ("cartas", "carta-coringa.png")
TAM_QUADRO = (138, 205)  # o 1º quadro da folha; outra medida = outra arte, e os cantos não valem
CANTOS = ((42, 24), (111, 23), (124, 123), (52, 125))  # a face da carta no cavalete, sem a borda
CARTA = (26, 38)
TRACO = (34, 14, 58)  # o contorno, na cor do contorno da própria arte
ALFA = 249  # o "na frente de tudo" da luz na GPU (``santuario_gpu_luz.ALFA_FRENTE``)

# ---------------------------------------------------------------- o tempo (s; ``solta`` = o fim do gesto)
VOO = 0.75
PASSO_S = magia.QUADROS_S
N_CARTAS = 14
SOME = 0.45  # ela vira cartas
VOO_CARTAS = 0.5
CHEGA = 0.45  # ela se junta
DEPOIS = 0.2  # a carta dela se desfaz
RASTRO = (0.035, 4)  # s entre as cópias e quantas
ARCO = 95  # px que o arco passa do piso mais alto
PEITO = 145  # px dos pés até onde a carta para
VOLTAS = 3
PRESSA = 2.2  # interrompida: o resto corre assim


def _face(im: QImage) -> np.ndarray:
    """A carta endireitada, em ``CARTA``, com o contorno de 1 px."""
    a = magia._np(im)
    w, h = CARTA
    v, u = np.mgrid[0:h, 0:w]
    u, v = (u + 0.5) / w, (v + 0.5) / h
    pesos = ((1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v)
    x, y = (sum(p * c[i] for p, c in zip(pesos, CANTOS, strict=True)).astype(int) for i in (0, 1))
    out = np.zeros((h + 2, w + 2, 4), np.uint8)
    out[...] = (*TRACO, 255)
    out[0, 0, 3] = out[0, -1, 3] = out[-1, 0, 3] = out[-1, -1, 3] = 0
    out[1:-1, 1:-1] = a[y, x]
    return out


class Carta:
    def __init__(self, face: np.ndarray) -> None:
        self.face = face
        self._giros: OrderedDict = OrderedDict()

    def girada(self, graus: float, largura: float = 1.0) -> np.ndarray:
        """A carta girada (de 15 em 15 graus) e virada de lado (``largura`` 0..1), no meio de um quadrado."""
        chave = round(graus / 15) % 24, max(1, round(abs(largura) * 8))
        r = self._giros.get(chave)
        if r is None:
            h, w = self.face.shape[:2]
            lado = math.ceil(math.hypot(w, h)) | 1
            c, s = math.cos(math.radians(chave[0] * 15)), math.sin(math.radians(chave[0] * 15))
            y, x = np.mgrid[0:lado, 0:lado] - lado // 2
            fx = np.floor((x * c + y * s) * 8 / chave[1] + w / 2).astype(int)
            fy = np.floor(-x * s + y * c + h / 2).astype(int)
            dentro = (fx >= 0) & (fx < w) & (fy >= 0) & (fy < h)
            r = np.zeros((lado, lado, 4), np.uint8)
            r[dentro] = self.face[fy[dentro], fx[dentro]]
            self._giros[chave] = r
            if len(self._giros) > 64:
                self._giros.popitem(last=False)
        return r


@lru_cache(maxsize=2)
def _ler(caminho: str, _mtime: int) -> Carta | None:
    im = QImage(caminho)
    if im.isNull() or im.height() != TAM_QUADRO[1] or im.width() % TAM_QUADRO[0]:
        log.warning("subida: %s não é a folha esperada; ela vai pela escada", caminho)
        return None
    face = _face(im.copy(0, 0, *TAM_QUADRO))
    if (face[1:-1, 1:-1, 3] < 255).any():
        log.warning("subida: a carta de %s tem furo; ela vai pela escada", caminho)
        return None
    return Carta(face)


def ler(raiz: Path | None = None) -> Carta | None:
    """A carta do PC, ou ``None``. Só relê quando o arquivo muda."""
    arq = (raiz or sg.pasta_generos()).joinpath(*FOLHA)
    try:
        return _ler(str(arq), arq.stat().st_mtime_ns)
    except OSError:
        return None


# ---------------------------------------------------------------- o salto


@dataclass(frozen=True)
class Corpo:
    """Um quadro dela (com a roupa e o acessório) e onde ficam os pés nele."""

    px: np.ndarray
    ref: tuple[int, int]


@dataclass(frozen=True)
class Passo:
    """Um quadro do gesto: quanto dura (s) e onde a carta está, dos pés (``None`` = sem carta)."""

    dur: float
    corpo: Corpo
    mao: tuple[int, int] | None = None


class Salto:
    """``gesto``: os quadros dela até soltar a carta (o último, de mão aberta, fica até ela sumir);
    ``depois``: como ela aparece lá; ``a``/``b``: os pés lá e cá (px do quadro, na grade da tela ÷ k)."""

    por_tema = True
    usa, leva = ("carta-coringa",), ()   # (``subidas.bolso``)

    def __init__(self, gesto: list[Passo], depois: Corpo, a: tuple[int, int], b: tuple[int, int],
                 carta: Carta, t0: float, semente: int = 0) -> None:
        maos = [p.mao for p in gesto if p.mao is not None]
        if not maos or not all((c.px[..., 3] > 0).any() for c in (depois, *(p.corpo for p in gesto))):
            raise ValueError("subida: um quadro vazio ou o gesto sem a mão")
        self.gesto, self.depois, self.carta, self.t0 = gesto, depois, carta, t0
        self.a, self.b = a, b
        self.x = self.y = 0
        self._mao = maos[-1]
        self._pega = sum(p.dur for p in gesto[:next(i for i, p in enumerate(gesto) if p.mao is not None)])
        self.solta = sum(p.dur for p in gesto[:-1])
        self.some = self.solta + VOO - 0.1
        self.entra = self.some + VOO_CARTAS + 0.05
        self.duracao = self.entra + CHEGA + DEPOIS
        self._giro = -1 if b[0] < a[0] else 1
        self._ida, self._volta = self._caixa(gesto[-1].corpo, a), self._caixa(depois, b)
        rng = np.random.default_rng(semente)
        # de onde cada carta sai e onde chega: espalhadas nela, dos pés à cabeça
        self._sorte = rng.uniform((-0.35, 0.0, -0.35, 0.0), (0.35, 1.0, 0.35, 1.0), (N_CARTAS, 4))
        self._corte: tuple[float, float] | None = None  # interrompida: (quando, o t de então)
        self.voltou = False
        self._cache: tuple[int, tuple[Quadro, QImage]] | None = None

    @staticmethod
    def _caixa(c: Corpo, pes: tuple[int, int]) -> tuple[int, int, int, int]:
        op = c.px[..., 3] > 0
        ys, xs = np.flatnonzero(op.any(1)), np.flatnonzero(op.any(0))
        x, y = pes[0] - c.ref[0], pes[1] - c.ref[1]
        return x + int(xs[0]), y + int(ys[0]), x + int(xs[-1]) + 1, y + int(ys[-1]) + 1

    # -------------------------------------------------------- a linha do tempo

    def tempo(self, mono: float) -> float:
        if self._corte is None:
            return max(0.0, mono - self.t0)
        quando, t = self._corte
        return max(0.0, t + (-1 if self.voltou else 1) * PRESSA * (mono - quando))

    def interromper(self, mono: float) -> None:
        """A conversa chegou: com a carta ainda na mão, desfaz o gesto e fica; depois, corre até chegar."""
        if self._corte is None:
            t = self.tempo(mono)
            self._corte, self.voltou = (mono, t), t < self.solta

    def quadro_n(self, mono: float) -> int:
        return int(self.tempo(mono) / PASSO_S + 1e-6)

    def acabou(self, mono: float) -> bool:
        t = self.tempo(mono)
        return t <= 0.0 if self.voltou else t >= self.duracao

    def sumida(self, mono: float) -> bool:
        """Nem lá nem cá: ela é só cartas (não faz sombra)."""
        return self.some + SOME / 2 <= self.tempo(mono) < self.entra

    def chegando(self, mono: float) -> bool:
        return self.tempo(mono) >= self.entra

    def prazo(self, mono: float) -> float:
        return mono + PASSO_S

    def caixas(self) -> list[tuple[int, int, int, int]]:
        """Onde ela está lá e cá (x, y, w, h): só ali a frente do piso vai por cima."""
        def de(c: Corpo, pes):
            h, w = c.px.shape[:2]
            return pes[0] - c.ref[0], pes[1] - c.ref[1], w, h
        x, y, w, h = zip(*(de(p.corpo, self.a) for p in self.gesto), strict=True)
        x1, y1 = max(map(sum, zip(x, w, strict=True))), max(map(sum, zip(y, h, strict=True)))
        return [(min(x), min(y), x1 - min(x), y1 - min(y)), de(self.depois, self.b)]

    # -------------------------------------------------------- o desenho

    def _arco(self, p0, p1, f: float) -> tuple[int, int]:
        """O arco de ``p0`` a ``p1``: sobe acima do piso mais alto e desce até lá (freando no fim)."""
        f = 1 - (1 - min(1.0, max(0.0, f))) ** 1.7
        cx, cy = (p0[0] + p1[0]) / 2, min(p0[1], p1[1]) - ARCO
        g = 1 - f
        return (round(g * g * p0[0] + 2 * g * f * cx + f * f * p1[0]),
                round(g * g * p0[1] + 2 * g * f * cy + f * f * p1[1]))

    def _passo(self, t: float) -> tuple[Passo, float]:
        """O quadro do gesto em ``t`` e quando ele começou."""
        ini = 0.0
        for p in self.gesto[:-1]:
            if t < ini + p.dur:
                return p, ini
            ini += p.dur
        return self.gesto[-1], ini

    def _cartas(self, t: float) -> list[tuple[np.ndarray, int, int, int]]:
        """As cartas em ``t``, de trás para a frente: (imagem, x e y do meio, nível do pontilhado)."""
        cheio, out = magia.NIVEIS, []
        mao = self.a[0] + self._mao[0], self.a[1] + self._mao[1]
        alvo = self.b[0], self.b[1] - PEITO
        for k, (dx0, dy0, dx1, dy1) in enumerate(self._sorte):  # as dela
            f = (t - self.some - SOME * k / N_CARTAS) / VOO_CARTAS
            if not 0 <= f < 1:
                continue
            (x0, y0, x1, y1), (u0, v0, u1, v1) = self._ida, self._volta
            # as dos pés saem antes, como ela some
            alto = y1 - (y1 - y0) * (k + dy0) / N_CARTAS
            de = (x0 + x1) / 2 + dx0 * (x1 - x0), alto
            para = (u0 + u1) / 2 + dx1 * (u1 - u0), v1 - (v1 - v0) * (0.45 + 0.5 * dy1)
            nivel = _rampa(f, ((0.0, 0.4), (0.12, 1.0), (0.85, 1.0), (1.0, 0.0)))
            giro = self._giro * 360 * (k % 3 + 1) * f + 40 * k
            out.append((self.carta.girada(giro, math.cos(math.pi * 2 * f + k)), *self._arco(de, para, f),
                        round(cheio * nivel)))
        if t < self._pega:
            return out
        if t < self.solta:  # entre os dedos
            nivel = min(1.0, (t - self._pega) / 0.2)
            return [*out, (self.carta.girada(15 * self._giro), *mao, round(cheio * nivel))]
        dt, n = RASTRO
        for k in range(n, -1, -1):  # voando, com o rastro
            f = (t - self.solta - k * dt) / VOO
            if f < 0 or k and f >= 1:
                continue
            f = min(1.0, f)
            nivel = 1.0 if k == 0 else 0.5 * (1 - k / (n + 1))
            if k == 0:
                nivel = min(1.0, max(0.0, (self.duracao - t) / DEPOIS))
            giro = 15 + (360 * VOLTAS - 15) * f
            vira = 1.0 if f < 1 else math.cos((t - self.solta - VOO) * 7)
            out.append((self.carta.girada(self._giro * giro, vira), *self._arco(mao, alvo, f),
                        round(cheio * nivel)))
        return out

    def _ela(self, t: float) -> tuple[Corpo, tuple[int, int], float] | None:
        """O quadro dela, os pés e quanto dela já virou carta (dos pés à cabeça); ``None`` = nada dela."""
        if t < self.some + SOME:
            return self._passo(t)[0].corpo, self.a, max(0.0, (t - self.some) / SOME)
        if t >= self.entra:
            return self.depois, self.b, -max(0.0, 1 - (t - self.entra) / CHEGA)
        return None

    def _montar(self, n: int) -> tuple[Quadro, QImage]:
        t = n * PASSO_S
        ela, cartas = self._ela(t), self._cartas(t)
        caixas = [(x - im.shape[1] // 2, y - im.shape[0] // 2, im.shape[1], im.shape[0])
                  for im, x, y, _n in cartas]
        if ela is not None:
            c, pes, foi = ela
            caixas.append((pes[0] - c.ref[0], pes[1] - c.ref[1], c.px.shape[1], c.px.shape[0]))
        if not caixas:
            return Quadro(QImage(), 0, 0, (0, 0, 1, 1)), QImage()
        x0, y0 = min(c[0] for c in caixas), min(c[1] for c in caixas)
        w, h = max(c[0] + c[2] for c in caixas) - x0, max(c[1] + c[3] for c in caixas) - y0
        frente, corpo = np.zeros((h, w, 4), np.uint8), np.zeros((h, w, 4), np.uint8)
        for (im, _x, _y, nivel), (x, y, cw, ch) in zip(cartas, caixas, strict=False):
            yy, xx = np.mgrid[0:ch, 0:cw]
            m = (im[..., 3] > 0) & (magia.BAYER[yy % magia.LADO, xx % magia.LADO] < nivel)
            alvo = frente[y - y0:y - y0 + ch, x - x0:x - x0 + cw]
            alvo[m] = im[m]
            alvo[m, 3] = ALFA
        if ela is not None:
            x, y, cw, ch = caixas[-1]
            px = c.px
            if foi:  # dos pés à cabeça, com a borda pontilhada: indo (> 0) some, chegando (< 0) aparece
                cima, baixo = (self._ida if foi > 0 else self._volta)[1::2]
                yy, xx = np.mgrid[0:ch, 0:cw]
                alto = (baixo - (yy + y)) / max(1, baixo - cima)
                limiar = 0.8 * alto + 0.2 * magia.BAYER[yy % magia.LADO, xx % magia.LADO] / magia.NIVEIS
                fica = limiar >= foi if foi > 0 else limiar < 1 + foi
                px = px * fica[..., None].astype(np.uint8)
            corpo[y - y0:y - y0 + ch, x - x0:x - x0 + cw] = px
            corpo[frente[..., 3] > 0] = 0  # o alfa da carta tem de chegar inteiro (``ALFA``)
        return Quadro(magia._qimage(corpo), x0, y0, (0, 0, w, h)), magia._qimage(frente)

    def _agora(self, mono: float) -> tuple[Quadro, QImage]:
        n = self.quadro_n(mono)
        if self._cache is None or self._cache[0] != n:
            self._cache = n, self._montar(n)
        return self._cache[1]

    def quadro(self, mono: float) -> Quadro:
        return self._agora(mono)[0]

    def cartas(self, mono: float) -> QImage:
        """Por cima de tudo, no mesmo lugar do ``quadro``."""
        return self._agora(mono)[1]


__all__ = ["CARTA", "Carta", "Corpo", "Passo", "Salto", "ler"]

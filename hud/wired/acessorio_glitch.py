"""A3 do SDD condessa-acessorios: o GLITCH da Capri como magia do Cyberpunk 2077 (P/67, aprovado).

``MagiaGlitch`` é a ``acessorio_magia.Magia`` com a mesma linha do tempo (entrar 3,0 s, sair 2,0 s,
30 quadros/s, clarão, estouro e estrelinhas no fim); no lugar do pontilhado Bayer e das faíscas em espiral,
o corpo inteiro passa pelo ``compor``:

| fase | t (entrar) | o que se vê |
|---|---|---|
| aviso | 0–0,6 s | poucas fatias finas, linhas rosa; as lascas saem de trás dela a partir de 0,25 s |
| troca | 0,6–1,7 s | o visual novo entra por **faixas horizontais** sorteadas (ver abaixo) |
| acalma | 1,7–2,25 s | as fatias rareiam e as lascas voltam para trás dela |
| tcham | 2,25–3,0 s | clarão, as lascas estouram e recolhem, um eco curto, estouro e estrelinhas |

A faixa que acabou de trocar pula para o lado, pisca entre os dois visuais e ganha a sombra vermelha/verde.

Sair é o caminho contrário de 2,25 s a 0, sem o tcham. ``Pulso`` é o glitch curto com o visual já vestido
(0,3–0,5 s, a cada 40–120 s), só fatias, blocos e linhas, no molde do ``acessorio_vivo.Vibra``.

Tudo sai de (semente, quadro): o mesmo instante repinta igual. O desenho cabe sempre no canvas do quadro
com a margem ``MARGEM`` (a caixa suja do ator).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPolygon

from . import acessorio_magia as magia

IDS = frozenset({"cyberpunk"})      # os acessórios cuja magia é o glitch
VERM, VERDE, ROSA, ESCURO = "#ec141e", "#10b048", "#ff4f97", "#14101c"
CORES = (VERM, VERDE, ROSA)         # o estouro e as estrelinhas do tcham
MARGEM = (40, 24, 40, 10)           # px do quadro: esquerda, cima, direita, baixo
PASSO_Q = 2                         # as fatias mudam a cada 2 quadros (15/s): o glitch é aos trancos
N_CACOS = 12
FATIAS, CANAIS, BLOCOS, LINHAS = 9, 3, 6, 8   # com força 1
FRENTE = 0.12                       # a fração da troca em que a faixa nova ainda falha
SAIDA_T = magia.SURGIR[1]           # a saída começa aqui na linha do tempo da entrada (sem o tcham)
ECO = (2.38, 2.62)
CACOS_TCHAM = (2.25, 2.35, 2.8)     # abre, cheio, recolhido

PULSO_S = (0.3, 0.5)
PULSO_INTERVALO_S = (40.0, 120.0)
PULSO_FORCA = 0.6


@dataclass(frozen=True)
class Estado:
    quadro: int
    forca: float = 0.0      # 0…1: quantas fatias, blocos e linhas
    cacos: float = 0.0      # 0…~1,1: quanto as lascas saem de trás dela
    troca: float = 1.0      # 0 = o visual de antes, 1 = o novo
    clarao: bool = False

    @property
    def parado(self) -> bool:
        return self.troca >= 1.0 and self.forca <= 0 and self.cacos <= 0 and not self.clarao


def _rampa(t: float, pontos: tuple[tuple[float, float], ...]) -> float:
    return float(np.interp(t, [p[0] for p in pontos], [p[1] for p in pontos]))


def _forca(t: float) -> float:
    return _rampa(t, ((0.0, 0.0), (0.1, 0.25), (0.6, 0.55), (0.85, 1.0), (1.7, 1.0), (SAIDA_T, 0.0)))


def _cacos(t: float) -> float:
    return _rampa(t, ((0.25, 0.0), (0.5, 1.08), (0.6, 0.95), (0.8, 1.0), (1.75, 1.0), (SAIDA_T, 0.0)))


class MagiaGlitch(magia.Magia):
    def __post_init__(self):
        super().__post_init__()
        self.limiar = limiares(self.semente)

    def t(self, mono: float) -> float:
        d = min(max(mono - self.t0, 0.0), self.duracao)
        return d if self.entrando else SAIDA_T * (1.0 - d / magia.SAIR_S)

    def estrela(self, mono: float):
        return None

    def particulas(self, mono: float, centro, raio):
        return []

    def estado(self, mono: float) -> Estado:
        q = self.quadro(mono)
        t = self.t(self.t0 + (q + 1e-6) * magia.QUADROS_S)
        forca, cacos = _forca(t), _cacos(t)
        if self.entrando and t >= SAIDA_T:
            a, b, c = CACOS_TCHAM
            cacos = _rampa(t, ((a, 0.0), (b, 1.1), (c, 0.0)))
            forca = 0.4 if ECO[0] <= t < ECO[1] else 0.0
        a, b = magia.ROUPA
        return Estado(q, forca, cacos, min(1.0, max(0.0, (t - a) / (b - a))), self.clarao(mono))


class Pulso:
    """O glitch curto de vez em quando, com o visual vestido (relógio injetado)."""

    def __init__(self, mono: float, semente: int = 0) -> None:
        self._rnd = random.Random(semente)
        self.semente = semente
        self.inicio: float | None = None
        self.dura = 0.0
        self.proximo = mono + self._rnd.uniform(*PULSO_INTERVALO_S)

    def disparar(self, mono: float) -> None:
        self.inicio, self.dura = mono, self._rnd.uniform(*PULSO_S)
        self.semente = self._rnd.randrange(1 << 16)

    def tick(self, mono: float) -> None:
        if self.inicio is not None and mono - self.inicio >= self.dura:
            self.inicio = None
            self.proximo = mono + self._rnd.uniform(*PULSO_INTERVALO_S)
        if self.inicio is None and mono >= self.proximo:
            self.disparar(mono)

    def ativo(self, mono: float) -> bool:
        return self.inicio is not None and 0.0 <= mono - self.inicio < self.dura

    def prazo(self, mono: float) -> float:
        return mono + magia.QUADROS_S if self.ativo(mono) else self.proximo

    def estado(self, mono: float) -> Estado | None:
        if not self.ativo(mono):
            return None
        q = int((mono - self.inicio) / magia.QUADROS_S)
        u = q * magia.QUADROS_S / self.dura
        return Estado(q, PULSO_FORCA * (0.5 + 0.5 * math.sin(math.pi * min(1.0, u))))


# ---------------------------------------------------------------- o desenho


def _rng(semente: int, *chave: int) -> np.random.Generator:
    return np.random.default_rng((semente & 0xffffffff, *chave))


def limiares(semente: int, linhas: int = 512) -> np.ndarray:
    """Por linha do quadro, o ponto da troca (0…1) em que ela passa ao visual novo, em faixas de 3–9 px."""
    rng, out, y = _rng(semente, 1), np.empty(linhas), 0
    while y < linhas:
        h = int(rng.integers(3, 10))
        out[y:y + h] = rng.uniform(0.02, 1.0 - FRENTE)
        y += h
    return out


def _cor(hexa: str) -> tuple[int, int, int, int]:
    c = QColor(hexa)
    return c.red(), c.green(), c.blue(), 255


_VERM, _VERDE, _ROSA, _ESCURO = map(_cor, (VERM, VERDE, ROSA, ESCURO))


def cacos(w: int, h: int, caixa: tuple[int, int, int, int], abre: float, semente: int, passo: int
          ) -> list[tuple[str, list[tuple[int, int]]]]:
    """As lascas pontudas (cor, triângulo) de trás da figura (``caixa`` = x0, y0, x1, y1 dela no canvas
    w×h), vermelhas e verdes alternadas, com as pontas tremendo a cada passo e dentro do canvas."""
    x0, y0, x1, y1 = caixa
    mx, my = (x1 - x0) / 2, (y1 - y0) / 2
    cx, cy = (x0 + x1) / 2, y0 + 0.9 * my
    fixo, treme = _rng(semente, 2), _rng(semente, 3, passo)
    out = []
    for k in range(N_CACOS):
        ang = 2 * math.pi * k / N_CACOS + fixo.uniform(-0.2, 0.2)
        base, larg = fixo.uniform(0.18, 0.45), fixo.uniform(0.18, 0.38)
        ponta = fixo.uniform(1.15, 1.6)
        ponta = base + (ponta * treme.uniform(0.93, 1.07) - base) * abre
        if ponta <= base:
            continue
        # o raio acompanha a figura (elipse da caixa), com um mínimo para a pose deitada/de lado
        rx, ry = max(mx, 45) + 8, max(my, 45)
        dx, dy = rx * ponta * math.cos(ang), ry * ponta * math.sin(ang)
        f = min(1.0, (w - 2 - cx) / dx if dx > 0 else 1.0, (1 - cx) / dx if dx < 0 else 1.0,
                (min(h - 2, y1 + 2) - cy) / dy if dy > 0 else 1.0, (1 - cy) / dy if dy < 0 else 1.0)
        pts = [(cx + rx * base * math.cos(ang - larg), cy + ry * base * math.sin(ang - larg)),
               (cx + dx * f, cy + dy * f),
               (cx + rx * base * 1.4 * math.cos(ang + larg), cy + ry * base * 1.4 * math.sin(ang + larg))]
        out.append((VERM if k % 2 == 0 else VERDE, [(round(x), round(y)) for x, y in pts]))
    return out


def _fundo(w: int, h: int, caixa, abre: float, semente: int, passo: int) -> np.ndarray:
    im = QImage(w, h, QImage.Format.Format_RGBA8888)
    im.fill(0)
    if abre > 0:
        p = QPainter(im)
        p.setPen(Qt.PenStyle.NoPen)
        for cor, pts in cacos(w, h, caixa, abre, semente, passo):
            p.setBrush(QColor(cor))
            p.drawPolygon(QPolygon([QPoint(x, y) for x, y in pts]))
        p.end()
    return magia._np(im)


def _deslocar(a: np.ndarray, dx: int) -> np.ndarray:
    """As linhas de ``a`` andam ``dx`` px; o que entra pelo lado é vazio."""
    out = np.zeros_like(a)
    if dx > 0:
        out[:, dx:] = a[:, :-dx]
    elif dx < 0:
        out[:, :dx] = a[:, -dx:]
    else:
        out[:] = a
    return out


def _canais(a: np.ndarray, ys: slice, d: int = 3) -> None:
    """A sombra do canal fora do lugar: vermelha para a esquerda, verde para a direita da silhueta."""
    f = a[ys]
    op = f[..., 3] > 0
    f[_deslocar(op, -d) & ~op] = _VERM
    f[_deslocar(op, d) & ~op] = _VERDE


def _faixas(m: np.ndarray) -> list[slice]:
    """Os trechos seguidos de True."""
    b = np.flatnonzero(np.diff(np.concatenate(([0], m.astype(np.int8), [0]))))
    return [slice(int(i), int(j)) for i, j in zip(b[::2], b[1::2], strict=True)]


def compor(antes: QImage, depois: QImage, e: Estado, semente: int, limiar: np.ndarray | None = None
           ) -> QImage:
    """O corpo no meio do glitch, no canvas do quadro com ``MARGEM``: as lascas atrás, o corpo (as faixas já
    trocadas mostram ``depois``), as fatias deslocadas, os blocos e as linhas por cima."""
    if e.clarao:
        depois = magia.pontilhar_visual(antes, depois, magia.NIVEIS, None, True)
    corpo = magia._np(depois)
    h0, w0 = corpo.shape[:2]
    me, mc, md, mb = MARGEM
    w, h = w0 + me + md, h0 + mc + mb
    passo = e.quadro // PASSO_Q
    frente = np.zeros(h0, bool)
    if e.troca < 1.0 and antes is not depois:
        a = magia._np(antes)
        lim = (limiares(semente) if limiar is None else limiar)[:h0]
        if a.shape == corpo.shape and len(lim) == h0:
            novo = lim <= e.troca if e.troca > 0 else np.zeros(h0, bool)
            frente = novo & (lim > e.troca - FRENTE)
            if passo % 2:                   # a faixa que acabou de trocar ainda falha
                novo = novo & ~frente
            corpo = np.where(novo[:, None, None], corpo, a)
    linhas = np.flatnonzero((corpo[..., 3] > 0).any(1))
    if not len(linhas):
        return magia._qimage(np.zeros((h, w, 4), np.uint8))
    cols = np.flatnonzero((corpo[..., 3] > 0).any(0))
    y0, y1, x0, x1 = (int(v) for v in (linhas[0] + mc, linhas[-1] + mc, cols[0] + me, cols[-1] + me))
    out = _fundo(w, h, (x0, y0, x1, y1), e.cacos, semente, passo)
    dentro = out[mc:mc + h0, me:me + w0]
    al = corpo[..., 3:].astype(np.uint16)
    meio = (al[..., 0] > 0) & (al[..., 0] < 255) & (dentro[..., 3] > 0)
    cheio = (al[..., 0] == 255) | ((al[..., 0] > 0) & ~meio)
    if meio.any():                          # a borda translúcida sobre a lasca
        m = (corpo[meio, :3] * al[meio] + dentro[meio, :3] * (255 - al[meio])) // 255
        dentro[meio, :3] = m.astype(np.uint8)
    dentro[cheio] = corpo[cheio]
    if e.forca <= 0:
        return magia._qimage(out)

    rng, f = _rng(semente, 4, passo), e.forca
    alto = y1 - y0 + 1

    def n(maximo: int) -> int:
        return int(maximo * f + rng.random())

    for s in _faixas(frente):               # as faixas da troca pulam
        ys = slice(s.start + mc, s.stop + mc)
        out[ys] = _deslocar(out[ys], int(rng.choice((-1, 1)) * rng.integers(3, 9)))
        _canais(out, ys)
    for _ in range(n(FATIAS)):              # fatias deslocadas
        y = y0 + int(rng.integers(0, alto))
        ys = slice(y, min(y1 + 1, y + int(rng.integers(1, 6))))
        out[ys] = _deslocar(out[ys], int(rng.choice((-1, 1)) * rng.integers(2, 5 + round(8 * f))))
    for _ in range(n(CANAIS)):              # canal fora do lugar
        y = y0 + int(rng.integers(0, alto))
        _canais(out, slice(y, min(y1 + 1, y + int(rng.integers(2, 5)))))
    for _ in range(n(BLOCOS)):              # blocos de pixel: pedaço do corpo fora do lugar ou cor cheia
        bw, bh = int(rng.integers(3, 13)), int(rng.integers(2, 6))
        y = y0 + int(rng.integers(0, max(1, alto - bh)))
        x = x0 + int(rng.integers(0, max(1, x1 - x0 - bw)))
        x2 = min(w - bw, max(0, x + int(rng.choice((-1, 1)) * rng.integers(6, 17))))
        y2 = y
        if rng.random() < 0.6:
            b = out[y:y + bh, x:x + bw].copy()
            alvo = out[y2:y2 + bh, x2:x2 + bw]
            v = b[..., 3] > 0
            alvo[v] = b[v]
        else:
            bw = bh = int(rng.integers(2, 5))
            out[y2:min(y1 + 1, y2 + bh), x2:x2 + bw] = (_VERM, _VERDE)[int(rng.integers(0, 2))]
    for _ in range(n(LINHAS)):              # linhas finas de 1 px, quase todas rosa
        y = y0 + int(rng.integers(0, alto))
        x = int(rng.integers(max(x0 - 28, 0), max(x0 - 27, min(x1 + 12, w - 20))))
        r = rng.random()
        cor = _ROSA if r < 0.65 else _VERM if r < 0.8 else _VERDE if r < 0.93 else _ESCURO
        out[y, x:x + int(rng.integers(6, 20))] = cor
    return magia._qimage(out)


def itens(depois: QImage) -> list[tuple[int, int]]:
    """Onde piscam estrelinhas do tcham: os olhos e o emblema mais alto (a caveira) no quadro recolorido."""
    from .visual_recolor import VISUAIS
    v, a = VISUAIS["rebecca"], magia._np(depois)
    val = (a[..., 0].astype(np.uint32) << 16) | (a[..., 1].astype(np.uint32) << 8) | a[..., 2]
    out = []

    def meio(m: np.ndarray) -> None:
        ys, xs = np.nonzero(m)
        if len(ys) >= 4:
            out.append((int(np.median(xs)), int(np.median(ys))))

    op = a[..., 3] > 0
    olho = op & np.isin(val, [int(c, 16) for c in v["olho"][3:5]])
    xs = np.flatnonzero(olho.any(0))
    if len(xs) and xs[-1] - xs[0] > 14:     # os dois olhos à vista
        c = int(xs[0] + xs[-1]) // 2
        esq = olho.copy()
        esq[:, c:] = False
        meio(esq)
        meio(olho & ~esq)
    else:
        meio(olho)
    emb = op & np.isin(val, [int(c, 16) for c in v["emblema"][1:4]])
    ys, xs = np.nonzero(emb)
    if len(ys):                             # só o emblema mais alto, não a mediana de todos
        y, x = int(ys[0]), int(xs[0])
        alto = np.zeros_like(emb)
        alto[y:y + 14, max(0, x - 8):x + 9] = True
        meio(emb & alto)
    return out


__all__ = ["CORES", "Estado", "IDS", "MARGEM", "MagiaGlitch", "Pulso", "cacos", "compor", "itens", "limiares"]

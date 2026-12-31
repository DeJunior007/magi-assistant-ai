"""A base das subidas por tema: o tempo, a interrupção e a montagem das camadas. O gênero só diz o que se vê.

Tudo em px do quadro dela (1 px do sprite), o mesmo instante repinta igual (sorteio só no ``rng`` do ``ctx``, na
criação) e nada roda fora da animação. ``Cena`` tem a interface que o ``condessa_ator`` espera."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from PySide6.QtGui import QImage

from .. import acessorio_magia as magia
from .. import santuario_generos as sg
from ..glitch_areia import Quadro
from ..subida_carta import ALFA, PASSO_S, PRESSA, Corpo


@dataclass(frozen=True)
class Peca:
    """Uma imagem RGBA com o canto em ``x``, ``y``. ``nivel``: 0 a 1, o pontilhado (não é transparência).
    ``frente``: por cima de tudo, até do guarda-corpo; senão, na camada dela (a frente do piso vai por cima)."""

    px: np.ndarray
    x: int
    y: int
    nivel: float = 1.0
    frente: bool = True


@dataclass
class Ctx:
    """``a``/``b``: os pés dela aqui e lá. ``parada``: como ela está agora. ``corpo(tag, i)``: o quadro ``i`` da
    animação ``tag`` com roupa e acessório (``KeyError`` se a folha não tem). ``lado``: -1 = ela vai para a
    esquerda. ``sobe``: ``False`` = está descendo."""

    a: tuple[int, int]
    b: tuple[int, int]
    parada: Corpo
    corpo: Callable[[str, int], Corpo]
    rng: np.random.Generator
    lado: int
    sobe: bool
    extra: dict = field(default_factory=dict)


@lru_cache(maxsize=24)
def _folha(png: str, _mtime: int) -> list[np.ndarray] | None:
    im = QImage(png)
    if im.isNull():
        return None
    a = magia._np(im)
    with open(png[:-4] + ".json", encoding="utf-8") as f:
        q = json.load(f)["frames"]
    q = list(q.values()) if isinstance(q, dict) else q
    return [a[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]] for f in (x["frame"] for x in q)]


def arte(genero: str, nome: str) -> list[np.ndarray] | None:
    """Os quadros RGBA do enfeite aprovado, do PC do Pedro (fora do repo), ou ``None``. Não escreva neles.
    ``subidas/``, ao lado de ``generos/``: as peças de um gênero sem conjunto instalado."""
    raiz = sg.pasta_generos()
    for arq in (raiz / genero / f"{nome}.png", raiz.parent / "subidas" / genero / f"{nome}.png"):
        try:
            return _folha(str(arq), arq.stat().st_mtime_ns)
        except (OSError, ValueError, KeyError):
            continue
    return None


class Cena:
    """O gênero herda, põe os tempos no ``__init__`` e escreve ``pecas(t)``.

    ``volta_ate``: interrompida antes disto, desfaz e ela fica; depois, corre até chegar. ``entra``: daqui em
    diante ela já é do outro piso. ``some``: de quando a ``entra`` ela não faz sombra."""

    #: os enfeites que ela usa (vão para o bolso se estão no quarto) e os bichos que vêm sozinhos: ``bolso``
    usa: tuple[str, ...] = ()
    leva: tuple[str, ...] = ()

    por_tema = True

    def __init__(self, ctx: Ctx, t0: float, *, duracao: float, entra: float, some: float,
                 volta_ate: float) -> None:
        if not 0 <= volta_ate <= some <= entra <= duracao:
            raise ValueError("subida: os tempos fora de ordem")
        self.ctx, self.t0 = ctx, t0
        self.duracao, self.entra, self.some, self.volta_ate = duracao, entra, some, volta_ate
        self.x = self.y = 0
        self.voltou = False
        self._corte: tuple[float, float] | None = None
        self._cache: tuple[int, tuple[Quadro, QImage]] | None = None

    def pecas(self, t: float) -> list[Peca]:
        """O que se vê em ``t``, de trás para a frente."""
        raise NotImplementedError

    def ela(self, corpo: Corpo, pes: tuple[int, int], nivel: float = 1.0, frente: bool = False) -> Peca:
        """Ela inteira com os pés em ``pes`` (``frente=True`` no ar, entre um piso e outro)."""
        return Peca(corpo.px, round(pes[0]) - corpo.ref[0], round(pes[1]) - corpo.ref[1], nivel, frente)

    # -------------------------------------------------------- a linha do tempo

    def tempo(self, mono: float) -> float:
        if self._corte is None:
            return max(0.0, mono - self.t0)
        quando, t = self._corte
        return max(0.0, t + (-1 if self.voltou else 1) * PRESSA * (mono - quando))

    def interromper(self, mono: float) -> None:
        if self._corte is None:
            t = self.tempo(mono)
            self._corte, self.voltou = (mono, t), t < self.volta_ate

    def quadro_n(self, mono: float) -> int:
        return int(self.tempo(mono) / PASSO_S + 1e-6)

    def acabou(self, mono: float) -> bool:
        t = self.tempo(mono)
        return t <= 0.0 if self.voltou else t >= self.duracao

    def sumida(self, mono: float) -> bool:
        return self.some <= self.tempo(mono) < self.entra

    def chegando(self, mono: float) -> bool:
        return self.tempo(mono) >= self.entra

    def prazo(self, mono: float) -> float:
        return mono + PASSO_S

    def caixas(self) -> list[tuple[int, int, int, int]]:
        """Onde ela para, lá e cá: só ali a frente do piso vai por cima."""
        c, folga = self.ctx.parada, 24
        h, w = c.px.shape[:2]
        return [(p[0] - c.ref[0] - folga, p[1] - c.ref[1] - folga, w + 2 * folga, h + 2 * folga)
                for p in (self.ctx.a, self.ctx.b)]

    # -------------------------------------------------------- a montagem

    def _montar(self, n: int) -> tuple[Quadro, QImage]:
        ps = [p for p in self.pecas(n * PASSO_S) if p.nivel > 0 and p.px.size]
        if not ps:
            return Quadro(QImage(), 0, 0, (0, 0, 1, 1)), QImage()
        x0, y0 = min(p.x for p in ps), min(p.y for p in ps)
        w = max(p.x + p.px.shape[1] for p in ps) - x0
        h = max(p.y + p.px.shape[0] for p in ps) - y0
        corpo, frente = np.zeros((h, w, 4), np.uint8), np.zeros((h, w, 4), np.uint8)
        for p in ps:
            ch, cw = p.px.shape[:2]
            m = p.px[..., 3] > 0
            if p.nivel < 1:
                yy, xx = np.mgrid[0:ch, 0:cw]
                m = m & (magia.BAYER[yy % magia.LADO, xx % magia.LADO] < round(magia.NIVEIS * p.nivel))
            fatia = slice(p.y - y0, p.y - y0 + ch), slice(p.x - x0, p.x - x0 + cw)
            alvo = (frente if p.frente else corpo)[fatia]
            alvo[m] = p.px[m]
            if p.frente:
                alvo[m, 3] = ALFA
        corpo[frente[..., 3] > 0] = 0  # o alfa da frente tem de chegar inteiro na luz da GPU
        return Quadro(magia._qimage(corpo), x0, y0, (0, 0, w, h)), magia._qimage(frente)

    def _agora(self, mono: float) -> tuple[Quadro, QImage]:
        n = self.quadro_n(mono)
        if self._cache is None or self._cache[0] != n:
            self._cache = n, self._montar(n)
        return self._cache[1]

    def quadro(self, mono: float) -> Quadro:
        return self._agora(mono)[0]

    def cartas(self, mono: float) -> QImage:
        """A camada por cima de tudo (o nome é o da primeira subida)."""
        return self._agora(mono)[1]


__all__ = ["Cena", "Ctx", "Peca", "arte"]

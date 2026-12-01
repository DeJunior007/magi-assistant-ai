"""W4 do SDD condessa-acessorios: os pets do The Witcher 3 no palco, o **corvo** e o **lobo branco**.

Os dois são pets de chão no molde do Pikachu (``pikachu.Pikachu`` é a base): com o acessório ``witcher`` à
vista na Condessa (``ator.acessorio``), eles **chegam andando** pela borda dos pets (R10: por enquanto
todos chegam andando, como o Pikachu), ficam no lugar deles (``Geometria.pontos_do_pet``) e, quando o
medalhão sai, **vão embora andando** pela mesma borda.

- **corvo**: chega logo; parado, pisca de vez em quando. A gata não liga para ele.
- **lobo**: chega ``ATRASO_LOBO`` (2–5 min, D9) depois do corvo; a gata desconfia dele na chegada (D6); só no
  andar de baixo (D7: com ela lá em cima, ele espera deitado no pé da escada); quando ele aparece, o medalhão
  vibra (``ator.vibrar``); sentado, deitado e dormindo
  (mais à noite) e, de vez em quando, um uivo (mais à noite). ``MAGI_LOBO_ATRASO_S`` muda o atraso (prévias).

Arte de jogo: as folhas ficam **fora do repo**, em ``$MAGI_ACESSORIOS_DIR/pets/{lobo,corvo}/``
(``condessa-pet/pixel-art/witcher_folha.py``); sem elas, nada aparece. As folhas de 2026-11-30 são
provisórias (as poses dos protótipos aprovados, sem pernas novas no andar).
"""

from __future__ import annotations

import logging
import os
import random
from pathlib import Path

from . import condessa_pontos as cp
from .geometria import Geometria
from .pikachu import Pikachu

log = logging.getLogger(__name__)

PETS_DIR = Path(os.environ.get("MAGI_ACESSORIOS_DIR") or Path.home() / ".local/share/magi/acessorios") / "pets"
ACESSORIO = "witcher"
ATRASO_LOBO = (120.0, 300.0)   # s depois do corvo (D9)


def _atraso_lobo(rng: random.Random) -> float:
    v = os.environ.get("MAGI_LOBO_ATRASO_S")
    if v:
        try:
            return max(0.0, float(v))
        except ValueError:
            log.warning("MAGI_LOBO_ATRASO_S inválido: %r", v)
    return rng.uniform(*ATRASO_LOBO)


class _PetDoJogo(Pikachu):
    """Base dos pets do Witcher: aparecem com o acessório à vista e se evitam no chão."""

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.vizinho: _PetDoJogo | None = None   # o outro pet do Witcher (para não parar em cima dele)

    def _witcher(self) -> bool:
        return getattr(self.ator, "acessorio", None) == ACESSORIO

    def _ativo(self) -> bool:
        return self._witcher()

    def _pontos(self):
        return self.geo.pontos_do_pet(self.NOME)

    def _outros(self, piso: str) -> list[tuple[float, float]]:
        v = self.vizinho
        if v is None or not v.visivel or v.andando or v.piso != piso:
            return []
        return [self.geo.faixa(v.NOME, v.x)]

    def tick(self, mono, sky):
        self.eventos.clear()   # só o Pikachu tem quem leia os eventos (o rosto dela)
        return super().tick(mono, sky)


class Corvo(_PetDoJogo):
    NOME = "corvo"
    PRE = "cv"
    POSES = ("em-pe",)
    EXTRAS = ("piscar",)
    CHEGADA = "piscar"
    DESCONFIA = False
    VEL = 70.0

    def _ocioso(self, mono: float, ms: float) -> None:
        if self.rng.random() < 0.6:
            self._one_shot("cv:piscar", ms)
        self._prox = mono + self.rng.uniform(6, 20)


class Lobo(_PetDoJogo):
    NOME = "lobo"
    PRE = "lb"
    POSES = ("em-pe", "sentado", "deitado", "dormindo")
    EXTRAS = ("uivar",)
    CHEGADA = None          # chega, para em pé e senta (o uivo fica para depois)
    DESCONFIA = True        # D6: a gata desconfia dele
    VEL = 95.0

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self._desde: float | None = None     # quando o medalhão apareceu
        self._atraso = _atraso_lobo(self.rng)

    def _ativo(self) -> bool:
        if not self._witcher():
            self._desde = None
            return False
        agora = self._t or 0.0
        if self._desde is None:
            self._desde, self._atraso = agora, _atraso_lobo(self.rng)
        return agora - self._desde >= self._atraso or self.visivel

    def _cerebro(self, mono: float) -> None:
        antes = self.visivel
        super()._cerebro(mono)
        if self.visivel and not antes:   # o medalhão sente o lobo chegando
            vibrar = getattr(self.ator, "vibrar", None)
            if vibrar is not None:
                vibrar(mono)

    def _ocioso(self, mono: float, ms: float) -> None:
        noite, r = self._noite(), self.rng.random()
        p = self.pose
        if p == "em-pe":
            if r < (0.25 if noite else 0.08):
                self._para("sentado", ms)
                self.player.tocar("lb:uivar", ms, loop=False, destino="lb:sentado")
            else:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(20, 50)
        elif p == "sentado":
            if r < (0.6 if noite else 0.4):
                self._para("deitado", ms)
            elif r < (0.7 if noite else 0.5):
                self.player.tocar("lb:uivar", ms, loop=False, destino="lb:sentado")
            elif r < 0.75:
                self._para("em-pe", ms)
            self._prox = mono + self.rng.uniform(40, 120)
        elif p == "deitado":
            if r < (0.7 if noite else 0.35):
                self._para("dormindo", ms)
            elif r < 0.8:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(60, 180)
        elif p == "dormindo":
            if not noite or r < 0.15:
                self._para("deitado", ms)
            self._prox = mono + self.rng.uniform(120, 360) * (2 if noite else 1)
        else:
            self._para("sentado", ms)
            self._prox = mono + 5


def criar(ator, gata=None, geo: Geometria | None = None) -> list[_PetDoJogo]:
    """[corvo, lobo] com as folhas no PC (fora do repositório); sem elas, nenhum. ``MAGI_NO_ACESSORIOS=1``
    desliga (R12)."""
    if os.environ.get("MAGI_NO_ACESSORIOS") == "1":
        return []
    geo = geo or cp.GEO
    out: list[_PetDoJogo] = []
    for cls in (Corvo, Lobo):
        js = PETS_DIR / cls.NOME / f"{cls.NOME}-sheet.json"
        if not js.exists() or cls.NOME not in geo.bordas:
            continue
        try:
            out.append(cls(ator, gata, json_path=js, geo=geo))
        except (OSError, KeyError, ValueError) as e:
            log.warning("%s desligado: %s", cls.NOME, e)
    if len(out) == 2:
        out[0].vizinho, out[1].vizinho = out[1], out[0]
    return out


__all__ = ["ACESSORIO", "ATRASO_LOBO", "Corvo", "Lobo", "PETS_DIR", "criar"]

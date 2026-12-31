"""Pegar com o mouse e jogar para cima (Pedro, 2026-12-31): a gata por qualquer parte; a Condessa pelo corpo ou
pela mão, puxando para cima. O peso, as paredes e o cair de pé são do ``voo``; aqui ficam o que conta como
"puxou para cima", a distância de onde ele pegou e o que a Condessa comenta.

``quem``: a ``condessa_pontos.Gata`` ou o ``condessa_ator.CondessaAtor`` (os dois têm ``pegar`` e ``voo``).
``x`` e ``y`` são do mouse na base 1920.
"""

from __future__ import annotations

import math
from collections import deque

PUXA = 14.0  # o mouse anda isto até contar como puxão
RAPIDO, RAPIDO_S = 60.0, 0.1  # levando pela mão: subiu isto neste tempo, era para jogar
ALTO = 130.0  # queda menor que isto não rende comentário
FALA_S = 20.0  # entre dois comentários
MUITAS, MUITAS_S = 3, 40.0  # a gata jogada tantas vezes neste tempo
RECLAMA_S = 0.8  # na mão dele por este tempo, a Condessa reclama


def para_cima(dx: float, dy: float) -> bool:
    """O movimento foi um puxão para cima (e não para o lado)?"""
    return -dy >= PUXA and -dy > 1.2 * abs(dx)


class Rastro:
    """O caminho recente do mouse com a mão dela segura."""

    def __init__(self) -> None:
        self._ps: deque[tuple[float, float, float]] = deque(maxlen=32)

    def subiu(self, x: float, y: float, mono: float) -> bool:
        self._ps.append((mono, x, y))
        while mono - self._ps[0][0] > RAPIDO_S:
            self._ps.popleft()
        _, x0, y0 = self._ps[0]
        return y0 - y >= RAPIDO and para_cima(x - x0, y - y0)


class Pega:
    """Uma delas na mão dele."""

    def __init__(self, quem, x: float, y: float, mono: float) -> None:
        self.quem, self.desde = quem, mono
        v = quem.voo
        self._dx, self._dy = v.x - x, v.y - y
        self.reclamou = False
        self.seguir(x, y, mono)

    def seguir(self, x: float, y: float, mono: float) -> None:
        if self.quem.voo is not None:
            self.quem.voo.seguir(x + self._dx, y + self._dy, mono)

    def soltar(self, mono: float) -> None:
        if self.quem.voo is not None:
            self.quem.voo.soltar(mono)


class Comentarios:
    """O que a Condessa diz: pouco, e nunca duas seguidas."""

    def __init__(self) -> None:
        self._em = -math.inf
        self._gata: deque[float] = deque(maxlen=MUITAS)

    def _dizer(self, chave: str, mono: float) -> str | None:
        if mono - self._em < FALA_S:
            return None
        self._em = mono
        return chave

    def gata(self, queda: float, mono: float) -> str | None:
        if queda < ALTO:
            return None
        self._gata.append(mono)
        muitas = len(self._gata) == MUITAS and mono - self._gata[0] <= MUITAS_S
        return self._dizer("gata-2" if muitas else "gata", mono)

    def na_mao(self, pega: Pega, mono: float) -> str | None:
        if pega.reclamou or mono - pega.desde < RECLAMA_S:
            return None
        pega.reclamou = True
        return self._dizer("pega", mono)

    def ela(self, queda: float, subiu: bool, mono: float) -> str | None:
        """Ela mesma foi jogada: isso sempre merece resposta."""
        if queda < ALTO and not subiu:
            return None
        self._em = mono
        return "andar" if subiu else "voa"


__all__ = ["Comentarios", "Pega", "Rastro", "para_cima"]

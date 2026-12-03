"""Um valor da tela que troca de estado (o STEAM do NETWORK, as unidades): apaga letra por letra, escreve o
novo e termina com o "tcham" (o losango no lugar da bolinha). Sem Qt. Com jogo aberto ou
``graficos_animados = false``, troca direto."""

from __future__ import annotations

from dataclasses import dataclass

TROCA_S = 0.6
TCHAM_S = 0.3
QPS = 10


@dataclass
class Letreiro:
    atual: str | None = None  # o estado na tela (o novo, durante a troca)
    antes: str | None = None
    visto: bool = False
    troca_s: float = TROCA_S
    _t0: float = float("-inf")
    _mono: float = float("-inf")
    _prox: float = float("-inf")

    @property
    def vivo(self) -> bool:
        return self._mono - self._t0 < self.troca_s + TCHAM_S

    def tick(self, valor: str | None, mono: float, quieto: bool) -> tuple[bool, float]:
        """(repintar?, próximo prazo)"""
        era = self.vivo
        self._mono = mono
        if valor != self.atual or not self.visto:
            mudou = self.visto
            self.antes, self.atual = self.atual, valor
            self._t0 = mono if mudou and not quieto else float("-inf")
            self.visto = True
            self._prox = mono + 1 / QPS
            return mudou, self._prox if self.vivo else float("inf")
        if quieto:
            self._t0 = float("-inf")
        if not era and not self.vivo:
            return False, float("inf")
        if self.vivo and mono < self._prox:
            return False, self._prox
        self._prox = mono + 1 / QPS
        return True, self._prox if self.vivo else float("inf")

    def andamento(self) -> float:
        """0 a 1: quanto da troca já passou (parado, 1)."""
        return min(1.0, (self._mono - self._t0) / self.troca_s)

    def mostra(self) -> tuple[str | None, float, bool]:
        """(estado, fração das letras, tcham?) do quadro de agora."""
        f = self.andamento()
        if f < 0.5:
            return self.antes, 1 - 2 * f, False
        return self.atual, min(1.0, 2 * f - 1), self.vivo and f >= 1

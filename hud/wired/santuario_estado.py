"""O estado das unidades MAGI (SDD hud-graficos, D6): nível 0, 1 ou 2 de cada uma, calculado do dado dela.

Não é alarme: só diz o que mudou. MELCHIOR (CPU) e BALTHASAR (GPU) olham **só a temperatura**: GPU com a
carga ou a VRAM no alto é normal. CASPER olha só a memória. Sem Qt e sem medidor novo.

A mudança precisa se manter um pouco antes de valer, e para descer o valor passa com folga. Sem leitura,
o estado fica como está; se a falta durar, vira ``None`` ("– –"). Falta de dado nunca sobe o nível."""

from __future__ import annotations

import math
from dataclasses import dataclass

TEMP = ((80.0, 90.0), (77.0, 87.0))  # °C: (sobe para 1 e 2), (abaixo disto, desce)
MEMORIA = ((88.0, 95.0), (85.0, 92.0))  # %
#: (o campo do ``Snapshot``, os limites), na ordem da tela
UNIDADES = (("cpu_temp", TEMP), ("gpu_temp", TEMP), ("ram", MEMORIA))

SOBE_S = 5.0  # o tempo que a mudança precisa durar
DESCE_S = 15.0
SEM_DADO_S = 30.0


def leitura(snap, u: int) -> float | None:
    """O valor da unidade; ``None`` se falta ou não faz sentido (0 °C é sensor parado)."""
    v = getattr(snap, UNIDADES[u][0])
    if v is None or not math.isfinite(v) or v < 0 or (v == 0 and UNIDADES[u][1] is TEMP):
        return None
    return float(v)


def nivel(u: int, v: float | None) -> int | None:
    """O nível do valor sozinho, sem memória."""
    return None if v is None else sum(v >= x for x in UNIDADES[u][1][0])


@dataclass
class Unidade:
    u: int
    nivel: int | None = None
    _visto: float | None = None  # a última leitura boa
    _desde: float | None = None  # desde quando o valor pede outro nível
    _alvo: int = 0

    def tick(self, v: float | None, mono: float) -> int | None:
        if v is None:
            self._desde = None
            if self._visto is not None and mono - self._visto >= SEM_DADO_S:
                self.nivel = self._visto = None
            return self.nivel
        self._visto = mono
        sobe, desce = UNIDADES[self.u][1]
        if self.nivel is None:
            self.nivel = sum(v >= x for x in sobe)
            return self.nivel
        alvo = max(sum(v >= x for x in sobe), min(self.nivel, sum(v >= x for x in desce)))
        if alvo == self.nivel:
            self._desde = None
            return self.nivel
        subindo = alvo > self.nivel
        if self._desde is None or subindo != (self._alvo > self.nivel):
            self._desde, self._alvo = mono, alvo
        else:  # vale o que se manteve o tempo todo
            self._alvo = min(self._alvo, alvo) if subindo else max(self._alvo, alvo)
        if mono - self._desde >= (SOBE_S if subindo else DESCE_S):
            self.nivel, self._desde = self._alvo, None
        return self.nivel

    def prazo(self) -> float:
        """Quando a mudança pendente vale."""
        if self._desde is None or self.nivel is None:
            return float("inf")
        return self._desde + (SOBE_S if self._alvo > self.nivel else DESCE_S)

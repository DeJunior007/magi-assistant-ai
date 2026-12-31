"""O que ela lembra entre as sessões, num lugar só: o baralho de falas, o teto dos balões, o vínculo e as
cenas. Puro, sem Qt. Um dono só (o HUD): dois processos no mesmo arquivo apagariam a memória um do outro."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

from .baralho import Baralho
from .dialogo.cena import carregar, carregar_saidas
from .dialogo.vinculo import Vinculo
from .falas import PASTA as FALAS
from .teto import Teto

log = logging.getLogger(__name__)

POS_SAIDA_S = 3 * 3600.0  # depois de um tchau, este tempo sem fala de beicinho


def pasta_estado() -> Path:
    env = os.environ.get("MAGI_COMPANHIA_ESTADO")
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi"


class Memoria:
    def __init__(self, pasta: Path | None = None, clock: Callable[[], float] = time.time) -> None:
        pasta = pasta or pasta_estado()
        self.clock = clock
        self.baralho = Baralho(FALAS, pasta / "condessa-baralho.json", clock)
        self.teto = Teto(pasta / "condessa-teto.json", clock)
        self.vinculo = Vinculo(pasta / "condessa-vinculo.json", clock)
        self.cenas, problemas = carregar()
        self.saidas, mais = carregar_saidas()
        for p in [*problemas, *mais]:
            log.warning("cenas: %s", p)
        self.saiu_em = float("-inf")  # a última vez que ele encerrou uma conversa

    def condicoes(self) -> dict:
        """O que filtra as falas do baralho agora: o jeito de hoje e se ele acabou de dar tchau."""
        return {"jeito": self.vinculo.jeito(), "pos_saida": 0 <= self.clock() - self.saiu_em < POS_SAIDA_S}

    def gravar(self) -> None:
        self.vinculo.gravar_agora()


__all__ = ["Memoria", "pasta_estado"]

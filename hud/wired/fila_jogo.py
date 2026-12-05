"""A fila das trocas de jogo: o HUD abre calmo e só depois o santuário se veste para o jogo. Sem Qt.

Pedido do Pedro (2026-12-04): com o jogo começando, a Condessa travava porque tudo trocava junto (roupa com
magia, bandeiras, Pikachu) enquanto o jogo ainda carregava. Agora:

1. o HUD abre com o cenário e a roupa de sempre (a abertura "Boot MAGI");
2. depois da abertura **e** do jogo aparecer, espera ``ESPERA_S`` (10 s fixos: ele achou 15 s muito);
3. as trocas saem **uma por vez**, na ordem de ``ETAPAS`` (cenário → roupa → bandeiras → Pikachu): a próxima
   só sai quando a anterior acabou (``ocupado`` diz que não, o tcham já passou) e depois de ``FOLGA_S`` dela.

Sem jogo, nada fica preso: tudo é liberado na hora (o jogo fechou, a roupa sai com a magia dela).
Um jogo novo (outro appid ou outro emulador) recomeça a fila.

A etapa ``cenario`` é o tema do santuário pelo jogo (``santuario_jogo``): o debounce dele (5 s) anda junto
com a espera, mas o pedido só chega na tela na vez do ``cenario`` (``WiredUI._pedir_tema_jogo``), e a roupa
espera a magia do tema acabar. Voltar à escolha, com o jogo fechado, não espera.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable

ESPERA_S = 10.0
ETAPAS = ("cenario", "roupa", "bandeiras", "pikachu")
#: o mínimo de cada etapa antes da próxima (s): as bandeiras desenrolam uma a uma, ~3 s as seis
FOLGA_S = {"cenario": 1.0, "roupa": 1.0, "bandeiras": 4.0, "pikachu": 0.0}


class FilaJogo:
    def __init__(self, espera: float = ESPERA_S, etapas: tuple[str, ...] = ETAPAS,
                 folga: dict[str, float] | None = None) -> None:
        self.espera = espera
        self.etapas = etapas
        self.folga = dict(FOLGA_S if folga is None else folga)
        self.aberto_em: float | None = None  # o fim da abertura; None = ainda abrindo
        self._jogo: Hashable | None = None
        self._visto: float | None = None  # quando o jogo de agora apareceu
        self._i = 0  # etapas já liberadas (as ``_i`` primeiras)
        self._desde: float | None = None  # quando a última etapa liberada saiu

    def abertura_acabou(self, mono: float) -> None:
        if self.aberto_em is None:
            self.aberto_em = mono

    @property
    def jogo(self) -> Hashable | None:
        return self._jogo

    def comeca_em(self) -> float | None:
        """Quando a primeira troca pode sair (None = sem jogo ou o HUD ainda abrindo)."""
        if self._jogo is None or self._visto is None or self.aberto_em is None:
            return None
        return max(self._visto, self.aberto_em) + self.espera

    def passo(self, jogo: Hashable | None, mono: float,
              ocupado: Callable[[str], bool] = lambda _e: False) -> frozenset[str]:
        """``jogo``: a chave do jogo aberto (None = nenhum). Devolve as etapas liberadas agora."""
        if jogo is None:
            self._jogo, self._visto, self._i, self._desde = None, None, 0, None
            return frozenset(self.etapas)
        if jogo != self._jogo:
            self._jogo, self._visto, self._i, self._desde = jogo, mono, 0, None
        inicio = self.comeca_em()
        if inicio is None or mono < inicio:
            return frozenset()
        if self._i == 0:
            self._i, self._desde = 1, mono
        elif self._i < len(self.etapas):  # no máximo uma etapa por passo: respira
            atual = self.etapas[self._i - 1]
            if not ocupado(atual) and mono - (self._desde or mono) >= self.folga.get(atual, 0.0):
                self._i, self._desde = self._i + 1, mono
        return frozenset(self.etapas[: self._i])

    def liberadas(self) -> frozenset[str]:
        """As de agora, sem andar a fila."""
        return frozenset(self.etapas) if self._jogo is None else frozenset(self.etapas[: self._i])


__all__ = ["ESPERA_S", "ETAPAS", "FOLGA_S", "FilaJogo"]

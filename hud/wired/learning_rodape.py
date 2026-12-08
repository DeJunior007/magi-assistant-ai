"""O LEARNING do rodapé (2026-12-06, Pedro: "deixa no rodapé, do lado do META+M"): o clique que abre o
Learning Mode depois que o botão do topo deu lugar ao clima.

Nas três telas com o rodapé do HUD (o santuário, a tela pixel e o Modo Discreto), "LEARNING · " entra antes
do "META+M · CONDESSA · …", na mesma fonte e na mesma cor. O alvo do clique é ``"learning_rodape"``: o HUD
faz o mesmo que o botão antigo (pede ``lm_mode`` ao núcleo; ``gamerhud.wired_click``).

Nada seco: o ponteiro em cima acende a palavra aos poucos (``SOBE_S``) e ela apaga do mesmo jeito; o clique
dá o tcham (um brilho rosa que se desfaz em ``TCHAM_S``). Com jogo aberto, o hover acende direto, sem a
rampa (o clique ainda dá o tcham: é a resposta ao clique). Só números e cores: sem Qt.
"""

from __future__ import annotations

import math

ROTULO = "LEARNING"
SEP = " · "
ALVO = "learning_rodape"  # o alvo do clique e do hover em todas as telas
SOBE_S, DESCE_S = 0.16, 0.24  # o hover acendendo e apagando
TCHAM_S = 0.45  # o brilho do clique
PASSOS = 4  # degraus da rampa do hover (cada um, uma repintura da palavra)
TCHAM_PASSOS = 6
QPS = 30


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def misturar(a: str, b: str, t: float) -> str:
    """O hex entre ``a`` (t = 0) e ``b`` (t = 1)."""
    t = min(1.0, max(0.0, t))
    x, y = _hex(a), _hex(b)
    return "#" + "".join(f"{round(u + (v - u) * t):02x}" for u, v in zip(x, y, strict=True))


class Realce:
    """O hover e o tcham da palavra. ``tick(mono)`` devolve (mudou?, próximo prazo); ``cor(base, acesa,
    tcham)`` a cor do quadro."""

    def __init__(self) -> None:
        self.em_cima = False
        self.quieto = False
        self.nivel = 0.0  # 0 apagada (a cor do rodapé), 1 acesa
        self._mono: float | None = None
        self._tcham_em: float | None = None
        self._visto: tuple[float, float] = (0.0, 0.0)

    def hover(self, em_cima: bool) -> bool:
        """O ponteiro entrou ou saiu; True = mudou."""
        mudou = em_cima != self.em_cima
        self.em_cima = em_cima
        return mudou

    def apertar(self, mono: float) -> None:
        """O clique: o tcham."""
        self._tcham_em = mono

    def tcham(self, mono: float) -> float:
        """1 no clique, 0 depois de ``TCHAM_S`` (em degraus)."""
        if self._tcham_em is None:
            return 0.0
        t = (mono - self._tcham_em) / TCHAM_S
        if t >= 1 or t < 0:
            return 0.0
        return math.ceil((1 - t) * TCHAM_PASSOS) / TCHAM_PASSOS

    def tick(self, mono: float, quieto: bool = False) -> tuple[bool, float]:
        dt = 0.0 if self._mono is None else max(0.0, mono - self._mono)
        self._mono = mono
        alvo = 1.0 if self.em_cima else 0.0
        if quieto:
            self.nivel = alvo
        elif self.nivel < alvo:
            self.nivel = min(alvo, self.nivel + dt / SOBE_S)
        elif self.nivel > alvo:
            self.nivel = max(alvo, self.nivel - dt / DESCE_S)
        agora = (self.mostra(), self.tcham(mono))
        mudou, self._visto = agora != self._visto, agora
        anda = self.nivel != alvo or agora[1] > 0
        return mudou, mono + 1 / QPS if anda else math.inf

    @property
    def ultimo(self) -> float:
        """O relógio do último ``tick`` (a pintura usa o mesmo, para a cor bater com a repintura pedida)."""
        return 0.0 if self._mono is None else self._mono

    def mostra(self) -> float:
        """O nível em degraus (o que está na tela)."""
        return round(self.nivel * PASSOS) / PASSOS

    def cor(self, base: str, acesa: str, tcham_cor: str, mono: float) -> str:
        c = misturar(base, acesa, self.mostra())
        return misturar(c, tcham_cor, self.tcham(mono))


__all__ = ["ALVO", "PASSOS", "QPS", "ROTULO", "Realce", "SEP", "SOBE_S", "TCHAM_S", "misturar"]

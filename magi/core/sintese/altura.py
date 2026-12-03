"""A altura de cada sílaba: pontuação, sílaba forte e emoção viram semitons (specs/condessa-voz, R4 e R5).

Recebe os ``Pulso(t, letra, silaba, tom, forte)`` de ``fala_texto`` (serve qualquer objeto com esses campos) e
não sabe de som: devolve ``Nota``. Não há melodia: a altura sai do texto, e o timbre a encaixa numa escala.
"""

from __future__ import annotations

import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any

PAUSA = "pausa"  # = fala_texto.PAUSA
SOBE, DESCE = 4.0, 2.0  # semitons, no mínimo, do meio ao fim do trecho (R4); a escala ainda arredonda


@dataclass(frozen=True, slots=True)
class Emocao:
    tom: float = 0.0  # semitons somados à altura base
    alcance: float = 1.4  # quanto a altura passeia (semitons)
    queda: float = 0.8  # semitons perdidos do começo ao fim do trecho


@dataclass(frozen=True, slots=True)
class Nota:
    t: float  # segundos desde o começo da frase
    dur: float
    silaba: str
    tom: float  # semitons sobre a altura base
    forte: bool
    fim: bool  # a última do trecho (antes de uma pausa)


#: As quatro falas das amostras aprovadas, escolhidas pelo sinal do fim da frase.
CALMA, PERGUNTA = Emocao(), Emocao(0.8, 1.5, 0.3)
ANIMADA, IRONIA = Emocao(3.0, 2.4, 0.3), Emocao(-1.0, 0.6, 1.2)
#: O que a expressão do turno soma por cima: (semitons, multiplica o alcance).
EXPRESSOES = {"happy": (1.0, 1.15), "confused": (0.5, 1.0), "alert": (1.5, 1.2)}


def emocao(texto: str, expressao: str | None = None) -> Emocao:
    """A emoção de uma frase: pelo fim dela e pela expressão do turno (R5: fica dentro de ±5 semitons)."""
    fim = texto.rstrip(" \"')]}»”’*_")
    if "..." in fim or "…" in fim:
        e = IRONIA
    elif fim.endswith(("!", "?!", "!?")):
        e = ANIMADA
    elif fim.endswith("?"):
        e = PERGUNTA
    else:
        e = CALMA
    tom, alcance = EXPRESSOES.get(expressao or "", (0.0, 1.0))
    return Emocao(e.tom + tom, e.alcance * alcance, e.queda)


def _acaso(silaba: str, n: int) -> float:
    """-1..1 fixo para a mesma sílaba no mesmo lugar: a mesma frase soa sempre igual."""
    return (zlib.crc32(f"{silaba}{n % 5}".encode()) % 2001) / 1000 - 1


def notas(texto: str, pulsos: Sequence[Any], e: Emocao, silaba_s: float, ritmo: float = 1.0) -> list[Nota]:
    """``pulsos`` (a lista de ``texto``) com a altura de cada sílaba. ``ritmo`` multiplica o tempo."""
    out: list[Nota] = []
    trecho: list[Any] = []

    def fechar(sinal: str) -> None:
        tons: list[float] = []
        for q, p in enumerate(trecho):
            resta = len(trecho) - 1 - q
            tom = e.tom - e.queda * q / max(1, len(trecho) - 1)
            tom += e.alcance * (0.6 * _acaso(p.silaba.lower(), q) + (0.9 if p.forte else -0.2))
            if sinal == "?" and resta < 3:
                tom += (1.5, 3.5, 6.5)[2 - resta]
            elif sinal in (".", "…") and resta < 2:
                tom -= (1.0, 2.2)[1 - resta]
            elif sinal == "!" and resta < 2:
                tom += (2.0, 0.5)[1 - resta]
            elif sinal == "," and resta == 0:
                tom += 1.0
            tons.append(tom)
        if len(tons) > 2:  # o fim se distingue do meio mesmo quando o acaso da sílaba não deixa
            meio = median(tons[:-1])
            if sinal == "?":
                tons[-1] = max(tons[-1], meio + SOBE)
            elif sinal in (".", "…"):
                tons[-1] = min(tons[-1], meio - DESCE)
        for p, tom in zip(trecho, tons, strict=True):
            out.append(Nota(p.t * ritmo, silaba_s * ritmo, p.silaba, tom, p.forte, p is trecho[-1]))
        trecho.clear()

    for p in pulsos:
        if p.tom == PAUSA:
            fechar(texto[p.letra])
        else:
            trecho.append(p)
    fechar("")
    return out

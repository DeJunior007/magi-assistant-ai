"""A voz sintetizada da Condessa (specs/condessa-voz): um som por sílaba, feito do zero, só com numpy.

- ``altura``: a lista de sílabas (``fala_texto.pulsos``) e a emoção viram notas;
- ``timbre``: as notas viram som, no timbre aprovado pelo Pedro (o ``32``).

O tempo e a separação de sílabas vêm prontos na lista: aqui nada separa sílaba nem calcula pausa (R2). Nenhuma
amostra, voicebank, gravação ou melodia. A mesma frase com a mesma emoção dá sempre os mesmos bytes (R6).
"""

from magi.core.sintese.altura import Emocao, Nota, emocao, notas
from magi.core.sintese.timbre import TAXA, VOCAL_75, Timbre, cantar, frase_pcm

__all__ = ["TAXA", "VOCAL_75", "Emocao", "Nota", "Timbre", "cantar", "emocao", "frase_pcm", "notas"]

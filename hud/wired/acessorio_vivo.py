"""W2/A4 do SDD condessa-acessorios: o ``vivo`` das peças (design §4.2). Por ora só o ``vibra`` do medalhão.

``Vibra`` é só a linha do tempo (relógio injetado, como a ``Magia``): de tempos em tempos (40–120 s,
sorteado) o medalhão **treme 1 px** para os lados por ``DURACAO_S`` (0,6 s) e **brilha fraco** (os pixels
da peça puxados para um azul-prata pálido, até ``BRILHO_MAX``, subindo e descendo). ``disparar(mono)``
começa um tremor já (quando o lobo do W4 entra, por exemplo).

O ator pergunta ``estado(mono)`` → ``(dx, nível do brilho)`` ou ``None`` (parado), e pinta a peça com
``brilhar(img, nivel)``; o nível vai de 1 a ``NIVEIS`` para caber num cache pequeno.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PySide6.QtGui import QColor, QImage

DURACAO_S = 0.6
INTERVALO_S = (40.0, 120.0)
QUADROS_S = 1 / 24            # o tremor repinta a 24 quadros/s
PASSO_S = 0.05                # o lado do tremor muda a cada 50 ms
TREMOR = (1, -1, 1, 0, -1, 1, -1, 0, 1, -1, 1, 0)   # 12 passos de 50 ms = 0,6 s
BRILHO = "#d8ecff"            # a prata "acordando" do medalhão do lobo
BRILHO_MAX = 0.45
NIVEIS = 6
VIVOS = ("vibra",)


class Vibra:
    def __init__(self, mono: float, semente: int = 0) -> None:
        self._rnd = random.Random(semente)
        self.inicio: float | None = None
        self.proximo = mono + self._rnd.uniform(*INTERVALO_S)

    def disparar(self, mono: float) -> None:
        self.inicio = mono

    def tick(self, mono: float) -> None:
        """Começa o tremor quando chega a hora; agenda o próximo quando ele acaba."""
        if self.inicio is not None and mono - self.inicio >= DURACAO_S:
            self.inicio = None
            self.proximo = mono + self._rnd.uniform(*INTERVALO_S)
        if self.inicio is None and mono >= self.proximo:
            self.inicio = mono

    def ativo(self, mono: float) -> bool:
        return self.inicio is not None and 0.0 <= mono - self.inicio < DURACAO_S

    def prazo(self, mono: float) -> float:
        """Quando o ator tem de acordar de novo por causa do medalhão."""
        return mono + QUADROS_S if self.ativo(mono) else self.proximo

    def estado(self, mono: float) -> tuple[int, int] | None:
        """(dx em px do quadro, nível do brilho 0…NIVEIS) no instante, ou ``None`` parado."""
        if not self.ativo(mono):
            return None
        d = mono - self.inicio
        dx = TREMOR[min(len(TREMOR) - 1, int(d / PASSO_S))]
        nivel = round(NIVEIS * math.sin(math.pi * d / DURACAO_S))
        return dx, max(0, min(NIVEIS, nivel))


def brilhar(img: QImage, nivel: int) -> QImage:
    """A peça com os pixels opacos puxados para ``BRILHO`` em ``BRILHO_MAX × nivel/NIVEIS`` (alfa igual)."""
    if nivel <= 0:
        return img
    im = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())
    a = a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).astype(np.float32)
    c = QColor(BRILHO)
    f = BRILHO_MAX * min(nivel, NIVEIS) / NIVEIS
    alvo = np.array((c.red(), c.green(), c.blue()), np.float32)
    op = a[..., 3] > 0
    a[..., :3][op] = a[..., :3][op] * (1 - f) + alvo * f
    out = np.ascontiguousarray(np.rint(a).astype(np.uint8))
    return QImage(out.tobytes(), im.width(), im.height(), im.width() * 4,
                  QImage.Format.Format_RGBA8888).copy()


__all__ = ["DURACAO_S", "INTERVALO_S", "NIVEIS", "VIVOS", "Vibra", "brilhar"]

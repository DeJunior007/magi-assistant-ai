"""O gato do canto de cima à esquerda é o interruptor escondido da luz na GPU (Pedro, 2026-12-29): segurando
``SEGURAR_S`` nele, ele pisca e a luz liga ou desliga. Uma piscada lenta = desligou; duas rápidas e uma
estrelinha na orelha = ligou. Nada na tela diz que ele é um botão.

O gato é pintado na arte das molduras de cada tema. ``olhos_de`` acha os olhos pela própria arte (as caixas
medidas em ``OLHOS``) e a piscada os cobre com a cor do rosto. Num tema sem gato ali (o Rotom Phone), o
``gato-logo.png`` aparece só enquanto pisca. Medidas em px QHD.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter

SEGURAR_S = 2.0
AREA = QRect(30, 8, 130, 124)  # o gato inteiro, com as orelhas e a estrelinha
ROSTO = (96, 84)  # entre os olhos: a cor do rosto
#: (ponto que só é olho neste desenho, (os dois olhos)): o do quarto de sempre e o do Night City
OLHOS = (
    ((61, 80), (QRect(59, 77, 22, 22), QRect(110, 77, 22, 22))),
    ((66, 78), (QRect(64, 76, 16, 16), QRect(112, 76, 16, 16))),
)
LOGO = Path(__file__).resolve().parents[1] / "images" / "gato-logo.png"
LOGO_CEL = 4
ESTRELA = (142, 22)
CEL = 4
PASSO_S = 0.05
#: por passo: 0 aberto, 1 meio fechado, 2 fechado
LENTA = (1, 2, 2, 2, 2, 2, 2, 2, 1, 0)
DUPLA = (1, 2, 2, 1, 0, 0, 1, 2, 2, 1, 0, 0)
ESTRELA_PASSOS = 6


@dataclass(frozen=True)
class Olhos:
    caixas: tuple[QRect, QRect]
    rosto: QColor
    traco: QColor


def _longe(a: QColor, b: QColor) -> bool:
    return abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue()) > 60


def olhos_de(molduras: QImage, led: QImage | None = None) -> Olhos | None:
    """Os olhos do gato na arte (px QHD); ``None`` = o tema não tem gato ali. ``led``: a luz acesa do tema,
    que dá a cor do traço quando o gato é de neon."""
    rosto = molduras.pixelColor(*ROSTO)
    rosto.setAlpha(255)
    for ponto, caixas in OLHOS:
        cor = molduras.pixelColor(*ponto)
        if _longe(cor, rosto):
            if led is not None and led.pixelColor(*ponto).alpha() > 128:
                cor = led.pixelColor(*ponto)
            cor.setAlpha(255)
            return Olhos(caixas, rosto, cor)
    return None


class Gato:
    """A piscada no tempo (``mono``, s). ``tick`` diz se há o que repintar."""

    def __init__(self) -> None:
        self._t0: float | None = None
        self._seq: tuple[int, ...] = ()
        self._ligou = False
        self._visto: int | None = None
        self.olhos: Olhos | None = None
        self._logo: QImage | None = None

    @property
    def vivo(self) -> bool:
        return self._t0 is not None

    def piscar(self, ligou: bool, olhos: Olhos | None, mono: float) -> None:
        self._seq, self._ligou = (DUPLA if ligou else LENTA), ligou
        self.olhos, self._t0, self._visto = olhos, mono, None

    def _passo(self, mono: float) -> int:
        return int((mono - self._t0) / PASSO_S + 1e-6)

    def tick(self, mono: float) -> tuple[bool, float]:
        """(repintar ``AREA``?, próximo prazo)"""
        if self._t0 is None:
            return False, float("inf")
        n = self._passo(mono)
        if n >= len(self._seq) + (ESTRELA_PASSOS if self._ligou else 0):
            self._t0 = None
            return True, float("inf")
        mudou, self._visto = n != self._visto, n
        return mudou, self._t0 + (n + 1) * PASSO_S

    def pintar(self, p: QPainter, k: float) -> None:
        """No painter sem escala; ``k`` = px do dispositivo por px QHD."""
        if self._t0 is None or self._visto is None:
            return
        n = self._visto
        nivel = self._seq[n] if n < len(self._seq) else 0
        p.save()
        p.scale(k, k)
        olhos = self.olhos if self.olhos is not None else self._emprestado(p)
        if nivel:
            for r in olhos.caixas:
                p.fillRect(r, olhos.rosto)
                alto = r.height() // 2 if nivel == 1 else CEL
                p.fillRect(QRect(r.x(), r.y() + (r.height() - alto) // 2 + 2, r.width(), alto), olhos.traco)
        if n >= len(self._seq):
            self._estrela(p, n - len(self._seq), olhos.traco)
        p.restore()

    def _emprestado(self, p: QPainter) -> Olhos:
        """O tema não tem gato: o logo aparece no lugar dele enquanto pisca."""
        if self._logo is None:
            self._logo = QImage(str(LOGO))
        w, h = self._logo.width() * LOGO_CEL, self._logo.height() * LOGO_CEL
        x, y = 48, 26
        p.drawImage(QRect(x, y, w, h), self._logo)
        c = LOGO_CEL
        caixas = (QRect(x + 4 * c, y + 12 * c, 4 * c, 4 * c), QRect(x + 14 * c, y + 12 * c, 4 * c, 4 * c))
        return Olhos(caixas, self._logo.pixelColor(11, 11), self._logo.pixelColor(4, 12))

    @staticmethod
    def _estrela(p: QPainter, i: int, cor: QColor) -> None:
        x, y = ESTRELA
        braco = (0, 1, 2, 2, 1, 0)[min(i, 5)] * CEL
        p.fillRect(QRect(x, y, CEL, CEL), QColor("#ffffff"))
        if braco:
            p.fillRect(QRect(x - braco, y, braco, CEL), cor)
            p.fillRect(QRect(x + CEL, y, braco, CEL), cor)
            p.fillRect(QRect(x, y - braco, CEL, braco), cor)
            p.fillRect(QRect(x, y + CEL, CEL, braco), cor)


__all__ = ["AREA", "SEGURAR_S", "Gato", "Olhos", "olhos_de"]

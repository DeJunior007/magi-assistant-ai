"""O cartaz da Ayanami pelo jogo aberto (Pedro, D10 de ``specs/pc-leve-ayanami``, 2026-12-29): no card da
rádio, ela veste a roupa do jogo ou do gênero. Fechou o jogo, volta o de sempre.

A arte fica fora do repo: ``<MAGI_SANTUARIO_DIR>/papeis/<id>.png``, do tamanho e no lugar do ``papel.png``
(a caixa é a do ``papel.json``). ``<id>``: um id do ``acessorio_regra`` (o do jogo ou o do gênero). Sem o arquivo,
fica o de sempre.

O ``papel.png`` continua colado nas molduras; o do jogo é pintado por cima delas. A troca é um pontilhado na
grade da arte, em ``PASSOS`` degraus, e termina com o tcham (os cantos do papel brilham).

O lacre, as chaves e a lanterna dela (``ayanami_pecas``) são pintados por cima do cartaz.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from . import ayanami_pecas, santuario
from . import santuario_pecas as pc

log = logging.getLogger(__name__)

CEL = 2  # px QHD: a célula do cartaz
PASSOS = 8
PASSO_S = 0.1
TCHAM_PASSOS = 3
_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16


def pasta() -> Path:
    return santuario.papel_dir() / "papeis"


def ler(id_: str | None) -> QImage | None:
    if not id_ or not pc.nome_valido(id_):
        return None
    arq = pasta() / f"{id_}.png"
    if not arq.is_file():
        return None
    img = QImage(str(arq))
    if img.isNull():
        log.warning("cartaz: %s ilegível: fica o de sempre", arq)
        return None
    return img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def pontilhar(img: QImage, f: float) -> QImage:
    """``img`` com a fração ``f`` das células à vista."""
    out = img.copy()
    h, w = out.height(), out.width()
    a = np.frombuffer(out.bits(), np.uint8).reshape(h, out.bytesPerLine())[:, : 4 * w].reshape(h, w, 4)
    y, x = np.mgrid[0:h, 0:w] // CEL
    a[_BAYER[y % 4, x % 4] >= f] = 0
    return out


class Cartaz:
    def __init__(self) -> None:
        self._pedido: str | None = None
        self.id: str | None = None  # o que está na tela (``None``: o de sempre)
        self._img: QImage | None = None
        self._antes: QImage | None = None
        self._t0: float | None = None
        self._visto = -1
        self._quadro: QImage | None = None
        self.pecas = ayanami_pecas.Pecas()

    def pedir(self, id_: str | None) -> None:
        self._pedido = id_

    @staticmethod
    def caixa() -> QRect | None:
        """Onde o papel está (px QHD); ``None`` sem o papel de fora."""
        chave = santuario._papel_chave()
        r = santuario.papel_caixa(chave) if chave else None
        return QRect(r) if r is not None else None

    def tick(self, mono: float, quieto: bool = False) -> tuple[bool, float]:
        """(repintar?, próximo prazo). ``quieto``: troca direto."""
        sujo, prazo = self._tick_cartaz(mono, quieto)
        das_pecas, prazo_pecas = self.pecas.tick(mono, self.caixa(), quieto)
        return sujo or das_pecas, min(prazo, prazo_pecas)

    def _tick_cartaz(self, mono: float, quieto: bool) -> tuple[bool, float]:
        mudou = False
        if self._t0 is None and self._pedido != self.id:
            nova = ler(self._pedido)
            self.id = self._pedido
            if nova is None and self._img is None:
                return False, float("inf")
            self._antes, self._img = self._img, nova
            self._t0, self._visto, mudou = mono, -1, True
        if self._t0 is None:
            return False, float("inf")
        n = PASSOS + TCHAM_PASSOS if quieto else int((mono - self._t0) / PASSO_S + 1e-6)
        if n >= PASSOS + TCHAM_PASSOS:
            self._t0 = self._antes = self._quadro = None
            return True, mono if self._pedido != self.id else float("inf")
        if n != self._visto:
            self._visto, mudou = n, True
            f = min(1.0, (n + 1) / PASSOS)
            alvo = self._img if self._img is not None else self._antes
            self._quadro = pontilhar(alvo, f if self._img is not None else 1 - f)
        return mudou, self._t0 + (n + 1) * PASSO_S

    def pintar(self, p: QPainter, k: float) -> None:
        """Por cima das molduras, no painter sem escala; ``k`` = px do dispositivo por px QHD."""
        self._pintar_cartaz(p, k)
        self.pecas.pintar(p, self.caixa(), k)

    def _pintar_cartaz(self, p: QPainter, k: float) -> None:
        if self._img is None and self._t0 is None:
            return
        r = self.caixa()
        if r is None:
            return
        alvo = QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k)
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, k != 1)
        if self._t0 is None:
            p.drawImage(alvo, self._img)
        else:
            if self._antes is not None and self._img is not None:
                p.drawImage(alvo, self._antes)
            if self._quadro is not None:
                p.drawImage(alvo, self._quadro)
            if self._visto >= PASSOS:
                self._tcham(p, r, k, self._visto - PASSOS)
        p.restore()

    @staticmethod
    def _tcham(p: QPainter, r: QRect, k: float, i: int) -> None:
        p.scale(k, k)
        c, braco = 2 * CEL, (2, 1, 0)[min(i, 2)] * 2 * CEL
        for x, y in ((r.x() + 18, r.y() + 22), (r.right() - 30, r.y() + 22),
                     (r.x() + 18, r.bottom() - 22), (r.right() - 30, r.bottom() - 22)):
            p.fillRect(QRect(x - braco, y, 2 * braco + c, c), QColor("#ecc0d2"))
            p.fillRect(QRect(x, y - braco, c, 2 * braco + c), QColor("#ecc0d2"))
            p.fillRect(QRect(x, y, c, c), QColor("#ffffff"))


__all__ = ["Cartaz", "ler", "pasta", "pontilhar"]

"""As peças do cartaz da Ayanami (frente D do ``specs/pc-leve-ayanami``: D14, D15 e D16), presas no papel.

A arte vem do AI Studio (pedidos em ``specs/quarto-vivo/arte-identidade.md``) e fica fora do repo, em
``<MAGI_SANTUARIO_DIR>/ayanami/<nome>.png``. Cada peça só aparece com **as duas coisas**: a imagem na pasta e
o dado de verdade. Sem uma delas, nada muda na tela; nada é simulado.

- ``lacre`` (D14), a assinatura dela: ``lacre = True`` com uma estação no ar (``tela_santuario._radio_tick``).
- ``chave`` e ``chave-alerta`` (D15), uma por coisa vigiada: ``chaves = (em alerta?, …)``. O HUD ainda **não**
  recebe a lista do que ela vigia: fica ``None``.
- ``lanterna`` e ``lanterna-acesa`` (D16): ``plantao = True`` com o lote rodando no node. O HUD ainda **não**
  recebe isso: fica ``None``.

A troca é o pontilhado do cartaz (``santuario_cartaz``), célula a célula, e termina no tcham em cima do que
mudou.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QImage, QPainter

from . import santuario

log = logging.getLogger(__name__)

OLHAR_S = 30.0  # de quanto em quanto tempo a pasta é relida
PASSOS, PASSO_S, TCHAM_PASSOS, CEL = 8, 0.1, 3, 2
MAX_CHAVES = 5

#: (px QHD, a partir do canto do papel de 212×191) o lugar de cada peça; provisório até a arte chegar
LACRE = QRect(10, 134, 40, 40)
CHAVE, CHAVE_PASSO = QRect(12, 24, 16, 32), 10
LANTERNA = QRect(12, 66, 36, 56)
_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16


def pasta() -> Path:
    return santuario.papel_dir() / "ayanami"


def _px(img: QImage) -> np.ndarray:
    h, w = img.height(), img.width()
    return np.frombuffer(img.bits(), np.uint8).reshape(h, img.bytesPerLine())[:, : 4 * w].reshape(h, w, 4)


def _meio(antes: QImage, depois: QImage, f: float) -> QImage:
    """``depois`` na fração ``f`` das células e ``antes`` no resto: o que não mudou fica parado."""
    out = antes.copy()
    a = _px(out)
    y, x = np.mgrid[0 : a.shape[0], 0 : a.shape[1]] // CEL
    novas = _BAYER[y % 4, x % 4] < f
    a[novas] = _px(depois.copy())[novas]
    return out


class Pecas:
    def __init__(self) -> None:
        self.lacre: bool | None = None
        self.chaves: tuple[bool, ...] | None = None  # uma por coisa vigiada; True = em alerta
        self.plantao: bool | None = None
        self._artes: dict[str, QImage] = {}
        self._mtimes: dict[str, int] = {}
        self._olhado = -float("inf")
        self._postas: tuple = ()  # o que está na tela: ((nome, x, y, w, h, mtime), …)
        self._img: QImage | None = None
        self._antes: QImage | None = None
        self._quadro: QImage | None = None
        self._mudou: list[QPoint] = []
        self._t0: float | None = None
        self._visto = -1

    # ------------------------------------------------------------ o que deve estar no papel

    def _olhar(self) -> None:
        achadas: dict[str, int] = {}
        try:
            achadas = {a.stem: a.stat().st_mtime_ns for a in pasta().glob("*.png")}
        except OSError:
            pass
        if achadas == self._mtimes:
            return
        self._mtimes, self._artes = achadas, {}
        for nome in achadas:
            img = QImage(str(pasta() / f"{nome}.png"))
            if img.isNull():
                log.warning("peça da Ayanami ilegível: %s.png", nome)
                continue
            self._artes[nome] = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

    def _pedidas(self) -> tuple:
        out: list[tuple[str, QRect]] = []
        if self.lacre:
            out.append(("lacre", LACRE))
        for i, alerta in enumerate((self.chaves or ())[:MAX_CHAVES]):
            out.append(("chave-alerta" if alerta else "chave", CHAVE.translated(i * CHAVE_PASSO, 0)))
        if self.plantao is not None:
            out.append(("lanterna-acesa" if self.plantao else "lanterna", LANTERNA))
        return tuple((n, *r.getRect(), self._mtimes[n]) for n, r in out if n in self._artes)

    def _montar(self, postas: tuple, papel: QRect) -> QImage:
        img = QImage(papel.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        for nome, x, y, w, h, _ in postas:  # inteira no lugar dela, sem esticar
            arte = self._artes[nome]
            k = min(w / arte.width(), h / arte.height())
            lw, lh = max(1, round(arte.width() * k)), max(1, round(arte.height() * k))
            p.drawImage(QRect(x + (w - lw) // 2, y + (h - lh) // 2, lw, lh), arte)
        p.end()
        return img

    # ------------------------------------------------------------ a animação e a pintura

    def tick(self, mono: float, papel: QRect | None, quieto: bool = False) -> tuple[bool, float]:
        """(repintar o papel?, o próximo prazo). A pasta é relida de carona nos tiques
        da cena, a cada ``OLHAR_S``: parado, nada pede quadro."""
        if papel is None:
            return False, float("inf")
        if mono - self._olhado >= OLHAR_S:
            self._olhado = mono
            self._olhar()
        if self._t0 is None:
            pedidas = self._pedidas()
            if pedidas == self._postas:
                return False, float("inf")
            diff = set(pedidas) ^ set(self._postas)
            self._mudou = [QRect(x, y, w, h).center() for _n, x, y, w, h, _m in sorted(diff)]
            self._antes = self._img or self._montar((), papel)
            self._img = self._montar(pedidas, papel)
            self._postas, self._t0, self._visto = pedidas, mono, -1
        n = PASSOS + TCHAM_PASSOS if quieto else int((mono - self._t0) / PASSO_S + 1e-6)
        if n >= PASSOS + TCHAM_PASSOS:
            self._t0 = self._antes = self._quadro = None
            if not self._postas:
                self._img = None
            return True, mono if self._pedidas() != self._postas else float("inf")
        sujo = n != self._visto
        if sujo:
            self._visto = n
            self._quadro = _meio(self._antes, self._img, min(1.0, (n + 1) / PASSOS))
        return sujo, self._t0 + (n + 1) * PASSO_S

    def pintar(self, p: QPainter, papel: QRect | None, k: float) -> None:
        """Por cima do papel, no painter sem escala; ``k`` = px do dispositivo por px QHD."""
        img = self._quadro if self._t0 is not None else self._img
        if img is None or papel is None:
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, k != 1)
        p.scale(k, k)
        p.drawImage(papel.topLeft(), img)
        if self._t0 is not None and self._visto >= PASSOS:
            braco = (4, 2, 0)[min(self._visto - PASSOS, 2)] * CEL
            for c in self._mudou:
                x, y = papel.x() + c.x(), papel.y() + c.y()
                p.fillRect(QRect(x - braco, y, 2 * braco + CEL, CEL), QColor("#ffffff"))
                p.fillRect(QRect(x, y - braco, CEL, 2 * braco + CEL), QColor("#ffffff"))
        p.restore()


__all__ = ["CHAVE", "LACRE", "LANTERNA", "Pecas", "pasta"]

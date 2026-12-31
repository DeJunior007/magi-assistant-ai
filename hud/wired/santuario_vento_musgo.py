"""O musgo pendurado nas molduras balançando de leve com o vento (W2/I13 do SDD ``santuario-vivo``), na CPU.

As molduras são paradas (fora do parallax) e ficam fora da GPU, então o musgo é como as flores do canto
(``santuario_vento_canto``), só que por cima das molduras:

- um elemento do palco (``tick``/``rects``, plano ``"molduras"``): no degrau do vento (``PASSOS_S`` por
  segundo) ele vê, tufo a tufo, se algum px mudou de lugar e, só então, pede a repintura daquele tufo. O
  ``paint`` do palco não faz nada;
- quem pinta (``pintar``): a ``TelaSantuario`` o chama logo depois das molduras. Ele cola cada tufo
  deslocado (a moldura em volta é opaca: o buraco que o fiapo deixa vira a moldura do lado); um tufo no
  lugar não cola nada.

Os tufos são os de ``santuario_vento.musgo()`` (presos na linha de cima: a ponta dos fiapos anda 1–2 px numa
rajada e quase nada em calma), com a máscara ``mapa-vento-musgo.png``
(``hud/tools/santuario_vento_mascara.py``).
Só com as molduras de sempre (sem as de um tema nem enfeites por cima).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter

from . import santuario
from . import santuario_pontos as sp
from . import santuario_vento as sv
from .santuario_vento_canto import PASSOS_S, PREENCHE, deslocar

log = logging.getLogger(__name__)

MARGEM = sv.FOLGA + PREENCHE  # px: o recorte de cada tufo cresce isto dos lados (para andar e tapar)


def _de_sempre() -> bool:
    m = santuario.montagem()
    return not getattr(m, "molduras", None) and not getattr(m, "enfeites", ())


@dataclass
class _Tufo:
    obj: sv.Balanco
    x0: int  # px QHD: onde começa o recorte (a caixa menos a ``MARGEM``)
    arte: np.ndarray  # o recorte das molduras (BGRA pré-multiplicado)
    dono: np.ndarray  # a máscara no recorte (1 = o tufo)
    visto: tuple | None = None  # o deslocamento por linha (None = no lugar)
    img: QImage | None = None
    buf: np.ndarray | None = None

    @property
    def caixa_local(self) -> tuple[int, int, int, int]:
        x, _y, w, h = self.obj.caixa
        return x - self.x0, 0, w, h

    @property
    def recorte(self) -> tuple[int, int, int, int]:
        _x, y, _w, h = self.obj.caixa
        return self.x0, y, self.arte.shape[1], h


class Musgo:
    camada, plano = "cima", "molduras"

    def __init__(self, vento, mold: QImage | None = None, dono: np.ndarray | None = None) -> None:
        self.vento = vento
        self.tufos: list[_Tufo] = []
        self._sujos: list[_Tufo] = []
        self._degrau: int | None = None  # o degrau já olhado: dentro dele nada muda de lugar
        dono = dono if dono is not None else sv.ler_mascara(santuario.SANTUARIO_DIR / sv.MAPA_MUSGO, sv.REF)
        try:
            img = mold if mold is not None else santuario._original(santuario.caminhos()["molduras"])
        except Exception:  # noqa: BLE001 - sem a arte o musgo só não balança
            img = None
        if dono is None:
            log.info("vento do musgo: sem %s", sv.MAPA_MUSGO)
            return
        if img is None or (img.width(), img.height()) != sv.REF:
            return
        img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        for k, o in enumerate(sv.musgo()):
            x, y, w, h = o.caixa
            x0, x1 = max(0, x - MARGEM), min(sv.REF[0], x + w + MARGEM)
            c = img.copy(x0, y, x1 - x0, h)
            linhas = np.frombuffer(c.constBits(), np.uint8).reshape(h, c.bytesPerLine())
            arte = linhas[:, : 4 * (x1 - x0)].reshape(h, x1 - x0, 4).copy()
            d = (dono[y: y + h, x0:x1] == k + 1).astype(np.uint8)
            if d.any():
                self.tufos.append(_Tufo(o, x0, arte, d))

    # ------------------------------------------------------------ o palco

    @property
    def ativo(self) -> bool:
        return bool(self.tufos) and _de_sempre()

    def linhas(self, mono: float) -> list[tuple]:
        """O deslocamento (px, para a direita) de cada linha de cada tufo no degrau de ``mono``."""
        t = math.floor(mono * PASSOS_S) / PASSOS_S
        objs = tuple(tf.obj for tf in self.tufos)
        out = []
        for o, mov in zip(objs, sv.estado(objs, self.vento, t), strict=True):
            _x, y, _w, h = o.caixa
            out.append(tuple(sv.deslocamento(o, mov, o.pivo[0], yy) for yy in range(y, y + h)))
        return out

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self._sujos = []
        if not self.ativo:
            self._degrau = None
            for tf in self.tufos:
                if tf.visto is not None:
                    tf.visto, tf.img = None, None
                    self._sujos.append(tf)
            return bool(self._sujos), mono + 5.0
        n = math.floor(mono * PASSOS_S)
        prazo = (n + 1) / PASSOS_S
        if n == self._degrau:  # o palco chama ~4 vezes por degrau (as pétalas, ela)
            return False, prazo
        self._degrau = n
        for tf, v in zip(self.tufos, self.linhas(mono), strict=True):
            v = v if any(v) else None
            if v != tf.visto:
                tf.visto, tf.img = v, None
                self._sujos.append(tf)
        return bool(self._sujos), prazo

    def rects(self) -> list[QRectF]:
        """Os tufos que mudaram no último ``tick`` (base 1920)."""
        return [QRectF(sp.base(x), sp.base(y), sp.base(w), sp.base(h))
                for x, y, w, h in (tf.recorte for tf in self._sujos)]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        """Nada: quem pinta é ``pintar``, depois das molduras."""

    # ------------------------------------------------------------ a pintura

    @staticmethod
    def quadro(tf: _Tufo) -> np.ndarray | None:
        """O recorte com o tufo deslocado (BGRA pré-multiplicado), ou ``None`` com ele no lugar."""
        if tf.visto is None:
            return None
        out = tf.arte.copy()
        deslocar(out, tf.arte, tf.dono, 1, tf.caixa_local, tf.visto)
        return out

    def pintar(self, p: QPainter, k: float) -> None:
        """Cola os tufos fora do lugar (``k``: px do dispositivo por px QHD), com o painter sem escala."""
        if not self.ativo:
            return
        clip = p.clipBoundingRect() if p.hasClipping() else None
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        for tf in self.tufos:
            if tf.visto is None:
                continue
            x, y, w, h = tf.recorte
            alvo = QRectF(x * k, y * k, w * k, h * k)
            if clip is not None and not clip.intersects(alvo):
                continue
            if tf.img is None:
                q = self.quadro(tf)
                if q is None:
                    continue
                tf.buf = np.ascontiguousarray(q)
                tf.img = QImage(tf.buf.data, w, h, 4 * w, QImage.Format.Format_ARGB32_Premultiplied)
            p.drawImage(alvo, tf.img)
        p.restore()

    def __repr__(self) -> str:
        return f"Musgo[vento, {len(self.tufos)} tufos]"

"""As flores do canto de baixo à direita balançando com o vento (2026-12-10, pedido do Pedro), na CPU.

O canto fica fora do recorte da GPU (``santuario_gpu.REC``) e fora do recorte do palco (``QUARTO``), então
não entra no passe ``vento`` nem pinta como os outros elementos. ``Canto`` é as duas coisas:

- um elemento do palco (``tick``/``rects``): no degrau do vento (``PASSOS_S`` por segundo) ele vê se algum
  px mudou de lugar e, só então, pede a repintura da caixa ``santuario_vento.CANTO``. O ``paint`` do palco
  não faz nada (o recorte do palco não chega ali);
- quem pinta (``pintar``): a ``TelaSantuario`` o chama logo depois do fundo em cache, por baixo das
  molduras (transparentes ali). Ele cola a caixa com as flores deslocadas; com tudo no lugar não cola nada.

A conta é a do ``santuario_vento`` (as peças de ``canto()``, o mesmo vento da tela), sem o ``x`` na fase:
o deslocamento é por linha, e o quadro só é refeito quando ele muda. A máscara é o
``mapa-vento-canto.png`` (``hud/tools/santuario_vento_mascara.py``). Só com o ambiente de sempre (sem tema
de cenário).
"""

from __future__ import annotations

import logging
import math

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter

from . import santuario
from . import santuario_pontos as sp
from . import santuario_vento as sv

log = logging.getLogger(__name__)

PASSOS_S = 8.0  # degraus por segundo (a CPU: menos que os 12 da GPU)
PREENCHE = 12  # px: até onde se procura o fundo do lado de onde a peça saiu
#: blocos deslocados guardados por peça (o balanço repete: em calma ~55 estados por peça; ~100 KB cada)
CACHE = 64  # ~13 MB nas duas peças; menos que o ciclo da calma e o LRU erra sempre


def deslocar(out: np.ndarray, arte: np.ndarray, dono: np.ndarray, id_: int, caixa: tuple[int, int, int, int],
             desl) -> None:
    """Em ``out`` (uma cópia de ``arte``), os px da peça ``id_`` (``dono``) da ``caixa`` (px de ``arte``)
    andam ``desl[linha]`` px para a direita; o buraco que ela deixa vira o fundo do lado de onde saiu (até
    ``PREENCHE`` px). Também o musgo das molduras (``santuario_vento_musgo``)."""
    bx, by, bw, bh = caixa
    d = np.asarray(desl, int)[:, None]
    if not d.any():
        return
    hh, ww = dono.shape
    xa, xb = max(0, bx - sv.FOLGA), min(ww, bx + bw + sv.FOLGA)
    xs = np.arange(xa, xb)[None, :]
    ys = np.arange(by, by + bh)[:, None]
    src = np.clip(xs - d, 0, ww - 1)
    dela_src = dono[ys, src] == id_
    dela_aqui = dono[ys, xs] == id_
    bloco = out[by:by + bh, xa:xb]
    bloco[dela_src] = arte[np.broadcast_to(ys, src.shape)[dela_src], src[dela_src]]
    falta = dela_aqui & ~dela_src & (d != 0)
    sg = np.sign(d)
    for j in range(1, PREENCHE + 1):
        if not falta.any():
            break
        q = np.clip(xs - sg * j, 0, ww - 1)
        ok = falta & (dono[np.broadcast_to(ys, q.shape), q] != id_)
        bloco[ok] = arte[np.broadcast_to(ys, q.shape)[ok], q[ok]]
        falta &= ~ok


def _de_sempre() -> bool:
    m = santuario.montagem()
    return not m.pilha and not m.inteiro and not m.luz


class Canto:
    camada, plano = "fundo", "ambiente"

    def __init__(self, vento, amb: QImage | None = None, dono: np.ndarray | None = None) -> None:
        self.vento = vento
        self.objs = sv.canto()
        self.arte: np.ndarray | None = None
        self.dono = dono if dono is not None else sv.ler_mascara(santuario.SANTUARIO_DIR / sv.MAPA_CANTO,
                                                                  sv.CANTO[2:])
        try:
            img = amb if amb is not None else santuario._original(santuario.caminhos()["ambiente"])
        except Exception:  # noqa: BLE001 - sem a arte o canto só não balança
            img = None
        if self.dono is not None and img is not None and (img.width(), img.height()) == santuario.REF:
            x, y, w, h = sv.CANTO
            c = img.copy(x, y, w, h).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            linhas = np.frombuffer(c.constBits(), np.uint8).reshape(h, c.bytesPerLine())
            self.arte = linhas[:, : 4 * w].reshape(h, w, 4).copy()
        elif self.dono is None:
            log.info("vento do canto: sem %s", sv.MAPA_CANTO)
        self._degrau: int | None = None  # o degrau já olhado: dentro dele nada muda de lugar
        self._visto: tuple | None = None  # o deslocamento por linha de cada peça (None = parado/desligado)
        self._img: QImage | None = None
        self._buf: np.ndarray | None = None
        #: (peça, deslocamento por linha) → o bloco da peça deslocada (o mais usado por último no fim)
        self._cache: dict[tuple, np.ndarray] = {}

    # ------------------------------------------------------------ o palco

    @property
    def ativo(self) -> bool:
        return self.arte is not None and _de_sempre()

    def linhas(self, mono: float) -> tuple:
        """O deslocamento (px, para a direita) de cada linha de cada peça no degrau de ``mono``."""
        t = math.floor(mono * PASSOS_S) / PASSOS_S
        out = []
        estado = sv.estado(self.objs, self.vento, t)
        for o, (inclina, balanca, fase, _) in zip(self.objs, estado, strict=True):
            _x, y, _w, h = o.caixa
            ys = np.arange(y, y + h, dtype=np.float64)
            s = np.clip((o.pivo[1] - ys) / o.comp, 0.0, 1.0)
            v = s ** 1.6 * (inclina + balanca * np.sin(fase - 1.5 * s))
            out.append(tuple(np.floor(v + 0.5).astype(int).tolist()))
        return tuple(out)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        if not self.ativo:
            mudou, self._visto, self._img, self._degrau = self._visto is not None, None, None, None
            return mudou, mono + 5.0
        n = math.floor(mono * PASSOS_S)
        prazo = (n + 1) / PASSOS_S
        if n == self._degrau:  # o palco chama ~4 vezes por degrau (as pétalas, ela)
            return False, prazo
        self._degrau = n
        v = self.linhas(mono)
        if not any(any(ls) for ls in v):
            v = None
        mudou = v != self._visto
        if mudou:
            self._visto, self._img = v, None
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        x, y, w, h = sv.CANTO
        return [QRectF(sp.base(x), sp.base(y), sp.base(w), sp.base(h))]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        """Nada: o recorte do palco não chega ao canto (quem pinta é ``pintar``)."""

    # ------------------------------------------------------------ a pintura

    def quadro(self) -> np.ndarray | None:
        """A caixa com as peças deslocadas (BGRA pré-multiplicado), ou ``None`` com tudo no lugar."""
        if self._visto is None or self.arte is None:
            return None
        out = self.arte.copy()
        x0, y0 = sv.CANTO[:2]
        ww = self.arte.shape[1]
        for k, (o, desl) in enumerate(zip(self.objs, self._visto, strict=True)):
            if not any(desl):
                continue
            bx, by, bw, bh = o.caixa
            bx, by = bx - x0, by - y0
            xa, xb = max(0, bx - sv.FOLGA), min(ww, bx + bw + sv.FOLGA)
            # os blocos das peças não se tocam (uma em cima da outra): cada um vem do cache sozinho
            bloco = self._cache.pop((k, desl), None)
            if bloco is None:
                deslocar(out, self.arte, self.dono, k + 1, (bx, by, bw, bh), desl)
                bloco = out[by:by + bh, xa:xb].copy()
            else:
                out[by:by + bh, xa:xb] = bloco
            self._cache[(k, desl)] = bloco
            while len(self._cache) > CACHE * len(self.objs):
                self._cache.pop(next(iter(self._cache)))
        return out

    def pintar(self, p: QPainter, k: float, desl: tuple[int, int]) -> None:
        """Cola o canto deslocado (``k``: px do dispositivo por px QHD; ``desl``: o deslocamento do ambiente,
        px do dispositivo). Com o painter sem escala."""
        if self._visto is None or not self.ativo:
            return
        if self._img is None:
            q = self.quadro()
            if q is None:
                return
            self._buf = np.ascontiguousarray(q)
            h, w = q.shape[:2]
            self._img = QImage(self._buf.data, w, h, 4 * w, QImage.Format.Format_ARGB32_Premultiplied)
        x, y, w, h = sv.CANTO
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRectF(x * k + desl[0], y * k + desl[1], w * k, h * k), self._img)
        p.restore()

    def __repr__(self) -> str:
        return "Canto[vento]"

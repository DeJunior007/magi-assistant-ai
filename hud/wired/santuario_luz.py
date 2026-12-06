"""Luz e hora do santuário (SDD ``santuario-pecas``, PROPOSTA §4; D24 aprovada em 2026-12-02).

- ``hora_em(now)`` → ``Hora``: a mistura de dois céus (dia, entardecer, noite), o véu do cenário, o véu
  dela (bem
  mais leve) e o nível de cada lanterna (0–8). Tudo em degraus: a ``Hora`` só muda quando a imagem muda.
- **Só vale para tema que traz a luz**: o fundo com os três céus, o cenário com ``luz = "#rrggbb"`` no
  ``tema.toml``
  (peças apagadas). No tema padrão a luz está pintada na arte, e nada daqui é chamado.
- **Lanterna**: vidro aceso (a peça ``lanterna-*-acesa``, só dentro da caixa do vidro, ou uma cor por
  código), halo em
  3 anéis e poça no piso, por código a partir da âncora, **recortados pelo alfa do cenário** (não vazam
  para o céu).
- O véu e as lanternas formam um **mapa de luz** que multiplica o cenário: perto da lanterna a textura
  volta, em vez de
  clarear por cima. Um brilho fraco (*screen*) completa.
- **Nela e nos pets** (``iluminar``): o mesmo mapa, com o véu dela, recortado pela silhueta.
- ``Chama``: o tremor do vidro, um elemento do palco por lanterna (só a caixa do vidro repinta).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache

import numpy as np
from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from . import santuario_pontos as sp

CEUS = ("dia", "tarde", "noite")
NOITE, TARDE, DIA = 2, 1, 0
NIVEIS = 8
CEL = 5  # a célula da arte, px QHD
#: céu por hora: (minuto do dia, céu); entre dois pontos diferentes, mistura
_CEU = (
    (0, NOITE),
    (300, NOITE),
    (375, TARDE),
    (450, DIA),
    (1020, DIA),
    (1095, TARDE),
    (1155, NOITE),
    (1440, NOITE),
)
#: véu do cenário (peças neutras, de dia nublado): (minuto, r, g, b, alfa)
_VEU = (
    (0, 22, 14, 52, 0.78),
    (60, 22, 14, 52, 0.80),
    (270, 22, 14, 52, 0.80),
    (330, 34, 24, 70, 0.62),
    (390, 190, 110, 130, 0.30),
    (450, 255, 255, 255, 0.0),
    (1020, 255, 190, 120, 0.0),
    (1080, 255, 150, 80, 0.30),
    (1125, 150, 70, 90, 0.45),
    (1155, 24, 16, 58, 0.70),
    (1380, 24, 16, 58, 0.74),
    (1440, 22, 14, 52, 0.78),
)
#: véu dela e dos pets: de leve (D25 a), até 30% na madrugada (D8 do vivo)
_VEU_ELA = (
    (0, 20, 12, 41, 0.18),
    (60, 20, 12, 41, 0.30),
    (270, 20, 12, 41, 0.30),
    (390, 60, 40, 80, 0.06),
    (450, 255, 190, 120, 0.0),
    (1020, 255, 170, 100, 0.0),
    (1095, 255, 150, 80, 0.12),
    (1155, 30, 24, 80, 0.12),
    (1380, 30, 24, 80, 0.14),
    (1440, 20, 12, 41, 0.18),
)
ACENDE, APAGA, RAMPA = 18 * 60 + 15, 5 * 60 + 30, 10  # uma a uma, em 1 h
MADRUGADA = 5  # o nível delas entre 23h30 e o apagar
DISCRETO = 50  # degraus do véu


@dataclass(frozen=True)
class Hora:
    ceu: tuple[int, int, int] = (NOITE, NOITE, 0)  # (de, para, t em 1/16)
    veu: tuple[int, int, int, int] = (0, 0, 0, 0)  # r, g, b, alfa
    veu_ela: tuple[int, int, int, int] = (0, 0, 0, 0)
    lampadas: tuple[int, ...] = (NIVEIS,) * 6

    @property
    def cena(self) -> tuple:
        return (self.veu, self.lampadas)


def _curva(c: tuple, m: float) -> tuple[int, int, int, int]:
    for (m0, *a), (m1, *b) in zip(c, c[1:], strict=False):
        if m0 <= m <= m1:
            t = (m - m0) / (m1 - m0)
            v = [x + (y - x) * t for x, y in zip(a, b, strict=True)]
            alfa = round(v[3] * DISCRETO) / DISCRETO
            if alfa == 0:
                return (0, 0, 0, 0)
            return (*(round(x / 8) * 8 if x < 252 else 255 for x in v[:3]), round(alfa * 255))
    return (0, 0, 0, 0)


def hora_em(now: datetime) -> Hora:
    m = now.hour * 60 + now.minute
    de = para = NOITE
    t = 0
    for (m0, a), (m1, b) in zip(_CEU, _CEU[1:], strict=False):
        if m0 <= m < m1:
            de, para, t = a, b, round((m - m0) / (m1 - m0) * 16) if a != b else 0
            break
    if t == 16:
        de, t = para, 0
    if t == 0:
        para = de
    lampadas = []
    for i in range(6):
        sobe = (m - ACENDE - i * RAMPA) / RAMPA
        desce = (m - APAGA - i * RAMPA) / RAMPA
        if m >= 12 * 60:
            n = NIVEIS * min(1.0, max(0.0, sobe))
            if m > 23 * 60:
                n += (MADRUGADA - n) * min(1.0, (m - 23 * 60) / 30)
        else:
            n = MADRUGADA * (1 - min(1.0, max(0.0, desce)))
        lampadas.append(round(n))
    return Hora((de, para, t), _curva(_VEU, m), _curva(_VEU_ELA, m), tuple(lampadas))


def sombra(veu: tuple[int, int, int, int]) -> QColor:
    """O véu como fator de luz: branco (nada) até a cor dele, pelo alfa."""
    k = veu[3] / 255
    return QColor(*(round(255 + (c - 255) * k) for c in veu[:3]))


BRILHO = 0.22  # o *screen* por cima do mapa, em nível cheio


def _multiplicar(img: QImage, mapa_luz: QImage) -> None:
    """``img`` × ``mapa_luz`` (opaco), sem mudar o alfa dela."""
    CM = QPainter.CompositionMode
    q = QPainter(mapa_luz)
    q.setCompositionMode(CM.CompositionMode_DestinationIn)
    q.drawImage(0, 0, img)
    q.end()
    q = QPainter(img)
    q.setCompositionMode(CM.CompositionMode_Multiply)
    q.drawImage(0, 0, mapa_luz)
    q.end()


def escurecer(img: QImage, veu: tuple[int, int, int, int]) -> None:
    """Só o véu em ``img``, no lugar (o braseiro do tema)."""
    m = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
    m.fill(sombra(veu))
    _multiplicar(img, m)


def salto(a: Hora, b: Hora) -> bool:
    """A diferença entre as duas é grande demais para trocar sem animação (o HUD ficou parado)."""
    if a.ceu[:2] != b.ceu[:2] and not {a.ceu[0], a.ceu[1]} & {b.ceu[0], b.ceu[1]}:
        return True
    return (
        abs(a.veu[3] - b.veu[3]) > 26
        or max(abs(x - y) for x, y in zip(a.lampadas, b.lampadas, strict=True)) > 3
        or (a.ceu[:2] == b.ceu[:2] and abs(a.ceu[2] - b.ceu[2]) > 4)
    )


# ------------------------------------------------------------------ imagens por lanterna


def _poca(nome: str) -> tuple[int, int, int, int] | None:
    """(cx, cy, raio x, raio y) da poça, na superfície debaixo da lanterna."""
    x, y = sp.LANTERNAS[nome]["chama"]
    if nome.startswith("parede"):
        return None
    return (x, 563, 130, 22) if y < 500 else (x, 962, 170, 37)


@lru_cache(maxsize=16)
def mapa(nome: str, cor: str) -> tuple[QImage, QRect]:
    """A luz da lanterna em nível cheio (fundo preto, para somar): halo em 3 anéis pontilhados e poça."""
    x, y = sp.LANTERNAS[nome]["chama"]
    r_halo = 190
    rect = QRect(x - r_halo, y - r_halo, 2 * r_halo, 2 * r_halo)
    po = _poca(nome)
    if po is not None:
        rect = rect.united(QRect(po[0] - po[2], po[1] - po[3], 2 * po[2], 2 * po[3]))
    x0, y0 = rect.x() // CEL * CEL, rect.y() // CEL * CEL
    nx, ny = math.ceil((rect.right() + 1 - x0) / CEL), math.ceil((rect.bottom() + 1 - y0) / CEL)
    gx, gy = np.meshgrid(x0 + (np.arange(nx) + 0.5) * CEL, y0 + (np.arange(ny) + 0.5) * CEL)
    xadrez = (np.add.outer(np.arange(ny), np.arange(nx)) % 2) * 0.16

    def aneis(d: np.ndarray, forcas: tuple[float, float, float]) -> np.ndarray:
        d = d + xadrez * (d > 0.2)  # a fronteira dos anéis sai pontilhada
        return np.select([d < 0.34, d < 0.66, d < 1.0], forcas, 0.0)

    luz = aneis(np.hypot(gx - x, gy - y) / r_halo, (0.95, 0.55, 0.22))
    if po is not None:
        luz = np.maximum(luz, aneis(np.hypot((gx - po[0]) / po[2], (gy - po[1]) / po[3]), (0.85, 0.55, 0.26)))
    c = QColor(cor)
    rgb = (luz[..., None] * np.array([c.blue(), c.green(), c.red()])).round().astype(np.uint8)
    a = np.full((ny, nx, 4), 255, np.uint8)
    a[..., :3] = rgb
    a = np.ascontiguousarray(a.repeat(CEL, 0).repeat(CEL, 1))
    img = QImage(
        a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format.Format_ARGB32_Premultiplied
    ).copy()
    return img, QRect(x0, y0, img.width(), img.height())


# ------------------------------------------------------------------ (I7) as lâmpadas do cenário inteiro

#: o *screen* das lâmpadas do tema, em nível cheio (a arte do cenário inteiro já vem com a luz pintada: a
#: lâmpada só acende em volta dela)
BRILHO_TEMA = 0.30


def nivel_noite(hora: Hora) -> int:
    """O nível das lâmpadas do tema (0 … ``NIVEIS``): o das lanternas do quarto, que acendem com a noite."""
    return max(hora.lampadas, default=0)


@lru_cache(maxsize=32)
def mapa_luz(x: int, y: int, raio: int, cor: str) -> tuple[QImage, QRect]:
    """A luz de uma lâmpada do tema em nível cheio (fundo preto, para somar): o halo em 3 anéis pontilhados,
    na grade da arte, sem poça (px QHD)."""
    rect = QRect(x - raio, y - raio, 2 * raio, 2 * raio)
    x0, y0 = rect.x() // CEL * CEL, rect.y() // CEL * CEL
    nx, ny = math.ceil((rect.right() + 1 - x0) / CEL), math.ceil((rect.bottom() + 1 - y0) / CEL)
    gx, gy = np.meshgrid(x0 + (np.arange(nx) + 0.5) * CEL, y0 + (np.arange(ny) + 0.5) * CEL)
    xadrez = (np.add.outer(np.arange(ny), np.arange(nx)) % 2) * 0.16
    d = np.hypot(gx - x, gy - y) / raio
    d = d + xadrez * (d > 0.2)
    forca = np.select([d < 0.34, d < 0.66, d < 1.0], (0.95, 0.55, 0.22), 0.0)
    c = QColor(cor)
    a = np.full((ny, nx, 4), 255, np.uint8)
    a[..., :3] = (forca[..., None] * np.array([c.blue(), c.green(), c.red()])).round().astype(np.uint8)
    a = np.ascontiguousarray(a.repeat(CEL, 0).repeat(CEL, 1))
    img = QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format.Format_ARGB32_Premultiplied
                 ).copy()
    return img, QRect(x0, y0, img.width(), img.height())


def luz_recortada(amb: QImage, x: int, y: int, raio: int, cor: str) -> tuple[QImage, QRect]:
    """A luz da lâmpada só onde há cenário em ``amb`` (px QHD): não passa para o céu nem para os vãos."""
    img, r = mapa_luz(x, y, raio, cor)
    luz = img.copy()
    q = QPainter(luz)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    q.drawImage(0, 0, amb.copy(r))
    q.end()
    return luz, r


def aplicar_luzes(amb: QImage, luzes, nivel: int) -> None:
    """(I7) As lâmpadas do ``[[cenario.luz]]`` (as sem ``elemento``: essas o elemento pinta) em ``amb``, no
    lugar, recortadas pelo alfa dele, no ``nivel`` da noite."""
    if not nivel:
        return
    feitas = [luz_recortada(amb, v.x, v.y, v.raio, v.cor) for v in luzes if not v.elemento]
    p = QPainter(amb)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
    p.setOpacity(BRILHO_TEMA * nivel / NIVEIS)
    for img, r in feitas:
        p.drawImage(r.topLeft(), img)
    p.end()


def aplicar(
    amb: QImage,
    hora: Hora,
    cor: str,
    lanternas: dict[str, QImage],
    acesas: dict[str, QImage],
    caixas: dict[str, tuple],
) -> None:
    """O véu, os vidros e a luz das lanternas em ``amb`` (px QHD, com alfa), no lugar. ``lanternas`` e
    ``acesas``: as
    peças por nome de lanterna, na caixa de ``caixas``."""
    CM = QPainter.CompositionMode
    alfa = {n: amb.copy(mapa(n, cor)[1]) for n, k in zip(sp.LANTERNAS, hora.lampadas, strict=True) if k}
    if hora.veu[3]:
        m = QImage(amb.size(), QImage.Format.Format_ARGB32_Premultiplied)
        m.fill(sombra(hora.veu))
        q = QPainter(m)
        q.setCompositionMode(CM.CompositionMode_Plus)
        for n, k in zip(sp.LANTERNAS, hora.lampadas, strict=True):
            if k:
                q.setOpacity(k / NIVEIS)
                img, r = mapa(n, cor)
                q.drawImage(r.topLeft(), img)
        q.end()
        _multiplicar(amb, m)
    p = QPainter(amb)
    for nome, nivel in zip(sp.LANTERNAS, hora.lampadas, strict=True):
        if not nivel:
            continue
        img, r = mapa(nome, cor)
        luz = img.copy()
        q = QPainter(luz)
        q.setCompositionMode(CM.CompositionMode_DestinationIn)  # só onde há cenário: não passa para o céu
        q.drawImage(0, 0, alfa[nome])
        q.end()
        p.setOpacity(BRILHO * nivel / NIVEIS)
        p.setCompositionMode(CM.CompositionMode_Screen)
        p.drawImage(r.topLeft(), luz)
        p.setOpacity(nivel / NIVEIS)
        p.setCompositionMode(CM.CompositionMode_SourceAtop)
        v = QRect(*sp.LANTERNAS[nome]["vidro"])
        if nome in caixas:
            canto = QPoint(*caixas[nome][:2])
            vidro = (acesas.get(nome) or lanternas[nome]).copy(v.translated(-canto))
            if nome not in acesas:  # sem a peça acesa: a cor da luz no que é vidro
                q = QPainter(vidro)
                q.setCompositionMode(CM.CompositionMode_SourceAtop)
                c = QColor(cor)
                c.setAlpha(205)
                q.fillRect(vidro.rect(), c)
                q.end()
            p.drawImage(v.topLeft(), vidro)
    p.end()


def iluminar(img: QImage, hora: Hora, cor: str, s: float, origem: tuple[float, float]) -> None:
    """O véu dela e a luz das lanternas na camada ``img`` (dispositivo; o (0, 0) QHD cai em ``origem``;
    ``s``: px do
    dispositivo por px QHD), só onde ela tem alfa."""
    CM = QPainter.CompositionMode
    perto = []
    for nome, nivel in zip(sp.LANTERNAS, hora.lampadas, strict=True):
        luz, r = mapa(nome, cor)
        d = QRectF(r.x() * s + origem[0], r.y() * s + origem[1], r.width() * s, r.height() * s).toRect()
        if nivel and d.intersects(img.rect()):
            perto.append((luz, d, nivel / NIVEIS))
    if not hora.veu_ela[3] and not perto:
        return
    m = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
    m.fill(sombra(hora.veu_ela))
    q = QPainter(m)
    q.setCompositionMode(CM.CompositionMode_Plus)
    for luz, d, k in perto:
        q.setOpacity(k)
        q.drawImage(d, luz)
    q.end()
    _multiplicar(img, m)
    if perto:
        m.fill(Qt.GlobalColor.black)
        q = QPainter(m)
        q.setCompositionMode(CM.CompositionMode_Plus)
        for luz, d, k in perto:
            q.setOpacity(BRILHO * k)
            q.drawImage(d, luz)
        q.setOpacity(1)
        q.setCompositionMode(CM.CompositionMode_DestinationIn)
        q.drawImage(0, 0, img)
        q.end()
        q = QPainter(img)
        q.setCompositionMode(CM.CompositionMode_Screen)
        q.drawImage(0, 0, m)
        q.end()


# ------------------------------------------------------------------ a chama


class Chama:
    """O tremor de uma lanterna (``palco.Elemento``, plano do ambiente): 3 degraus, só a caixa do vidro."""

    camada, plano = "fundo", "ambiente"
    PASSO_S = 0.25
    GRAUS: Sequence[int] = (0, 1, 2, 1, 0, 2, 1, 0, 1, 2, 0, 1)

    def __init__(self, i: int, nome: str, cor: str, hora) -> None:
        self.i, self.nome, self.cor, self._hora = i, nome, cor, hora
        self._visto: tuple | None = None

    def _agora(self, mono: float) -> tuple[int, int]:
        k = int(mono / self.PASSO_S + self.i * 0.37)
        nivel = self._hora().lampadas[self.i]
        return (nivel, self.GRAUS[(k * 5 + self.i * 7 + k // 12) % len(self.GRAUS)] if nivel else 0)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        v = self._agora(mono)
        mudou, self._visto = v != self._visto, v
        fase = (mono / self.PASSO_S + self.i * 0.37) % 1.0
        return mudou, mono + (max(0.01, (1 - fase) * self.PASSO_S) if v[0] else 1.0)

    def rects(self) -> list[QRectF]:
        x, y, w, h = sp.LANTERNAS[self.nome]["vidro"]
        return [QRectF(sp.base(x), sp.base(y), sp.base(w), sp.base(h))]

    def paint(self, p: QPainter, mono: float, sky) -> None:
        nivel, grau = self._visto or self._agora(mono)
        if not nivel:
            return
        x, y = sp.LANTERNAS[self.nome]["chama"]
        p.save()
        p.setClipRect(self.rects()[0], Qt.ClipOperation.IntersectClip)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        c = QColor(self.cor)
        for raio, alfa in ((2 + grau // 2, 60), (1, 95 + 45 * grau)):  # em células
            c.setAlpha(min(255, alfa * nivel // NIVEIS))
            p.fillRect(
                QRectF(
                    sp.base(x - (raio + 0.5) * CEL),
                    sp.base(y - (raio + 1) * CEL),
                    sp.base((2 * raio + 1) * CEL),
                    sp.base((2 * raio + 2) * CEL),
                ),
                c,
            )
        p.restore()

    def __repr__(self) -> str:
        return f"Chama[{self.nome}]"

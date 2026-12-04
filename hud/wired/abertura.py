"""Abertura "Boot MAGI" e fechamento do HUD (pedido do Pedro, 2026-12-04).

Antes, ao abrir, a Condessa do overlay sumia, ficava a área de trabalho com o relógio grande por 2–3 s e o HUD
entrava de uma vez, com o efeito do KWin. Ao fechar, o KWin encolhia o HUD enquanto o papel de parede era
trocado por baixo, e apareciam números e letras embaralhados. Agora:

**Abrir.** ``Capa`` é uma janela escura que surge esmaecendo (o efeito do KWin numa janela transparente não
aparece) e cobre o monitor enquanto o HUD carrega. O HUD nasce pintando a mesma capa (o gato respira), depois
``Abertura``:

1. o gato MAGI se apaga devagar;
2. os painéis acendem em cascata, cada um esmaecendo com uma faixa de luz suave que desce;
3. o santuário clareia;
4. a Condessa aparece: a silhueta exata dela (``mascara``) fica escura enquanto a cena clareia, ganha um
   brilho lilás esfumado que sobe dos pés e se desfaz devagar, mostrando-a; depois o **tcham** (um clarão
   redondo e esfumado + estrelas de pixel).

Nada de retângulo nem de bloco: tudo em degradê (a 1ª versão tinha blocos e um clarão quadrado, e o Pedro
achou "quadradão" e pouco suave).

**Fechar.** O mesmo, de trás para a frente e mais rápido (``inverso``), até a capa escura com "ENCERRANDO", que
o HUD segura enquanto o papel de parede volta por baixo.

Tudo é pintado a partir de uma foto do HUD (``foto``, ``QPixmap`` do tamanho da tela), tirada quando a
sequência começa; no fim o HUD volta a pintar ao vivo.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (QColor, QFont, QImage, QLinearGradient, QPainter, QPixmap, QRadialGradient)
from PySide6.QtWidgets import QApplication, QWidget

FUNDO = QColor(11, 7, 20)
ACENTO = QColor(201, 168, 255)  # o lilás da magia (santuario_troca.CORES_ESTRELA)
BRILHO = QColor(233, 184, 255)  # santuario_troca.COR_BRILHO
CORES_ESTRELA = ("#ffffff", "#ffd6f4", "#c9a8ff")
LOGO = Path(__file__).resolve().parents[1] / "images" / "gato-logo.png"
BASE_W, BASE_H = 1920.0, 1080.0
TEXTO_ABRIR, TEXTO_FECHAR = "MAGI  //  INICIANDO", "MAGI  //  ENCERRANDO"

#: os painéis na ordem da cascata (unidades 1920×1080, as de ``tela_santuario.CAIXAS_RECT`` com a moldura)
PAINEIS = (
    QRectF(0, 0, 1920, 122),  # cabeçalho: título, fala, learning, relógio
    QRectF(14, 146, 544, 412),  # MAGI SYSTEM: MELCHIOR, BALTHASAR, CASPER
    QRectF(1560, 148, 348, 292),  # NOW PLAYING
    QRectF(28, 566, 530, 178),  # SYSTEM ACTIVITY
    QRectF(1570, 438, 340, 302),  # RÁDIO AYANAMI
    QRectF(22, 768, 544, 230),  # NETWORK
    QRectF(576, 768, 616, 234),  # LOAD HISTORY
    QRectF(1220, 768, 392, 248),  # UNIT SPEC
    QRectF(0, 1034, 1920, 46),  # rodapé
)

# a linha do tempo (s) da abertura; o fechamento passa de trás para a frente, ``VEL_FECHAR`` vezes mais rápido
LOGO_SAI = (0.0, 0.8)
PAINEL_0, PAINEL_PASSO, PAINEL_S = 0.3, 0.11, 0.6
CENA = (1.0, 2.1)
SOMBRA = (1.9, 3.0)  # a silhueta escura dela some, dos pés para a cabeça
AURA = (1.6, 2.3, 3.3)  # o brilho lilás dela: começa, no máximo, acaba
TCHAM = (2.9, 3.6)
DURACAO = TCHAM[1]
VEL_FECHAR = 1.7
FECHAR_DE = AURA[2]  # o fechamento começa sem o tcham (ela se apaga no brilho)
ESPERA_LUZ_S = 1.0  # a capa espera a luz da hora no máximo isto (mais que isso, a luz entra esmaecendo)
CAPA_MIN_S = 0.3
FOLGA_SIL = 28  # px em volta da silhueta, para o brilho esfumado
N_ESTRELAS = 10
ESTRELA = (1, 2, 3, 3, 2, 1)


def _passo(t: float, a: float, b: float) -> float:
    """0 → 1 entre ``a`` e ``b``, suave (smootherstep)."""
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    u = (t - a) / (b - a)
    return u * u * u * (u * (u * 6 - 15) + 10)


def _sino(t: float, a: float, m: float, b: float) -> float:
    """0 → 1 → 0 (sobe de ``a`` a ``m``, desce até ``b``)."""
    return _passo(t, a, m) if t < m else 1 - _passo(t, m, b)


def escala(size: QSize) -> float:
    return min(size.width() / BASE_W, size.height() / BASE_H)


def paineis_dispositivo(size: QSize) -> list[QRect]:
    s = escala(size)
    return [QRect(round(r.x() * s), round(r.y() * s), round(r.width() * s), round(r.height() * s)) for r in PAINEIS]


_logo: QImage | None = None


def logo() -> QImage | None:
    global _logo
    if _logo is None:
        img = QImage(str(LOGO))
        _logo = None if img.isNull() else img
    return _logo


def pintar_capa(p: QPainter, size: QSize, alfa: float = 1.0, fundo: bool = True, texto: str = TEXTO_ABRIR,
                respiro: float = 0.0) -> None:
    """O fundo escuro, o gato MAGI no meio e o texto. ``respiro`` (0–1) acende um halo em volta do gato."""
    if alfa <= 0:
        return
    w, h = size.width(), size.height()
    s = escala(size)
    p.save()
    if fundo:
        c = QColor(FUNDO)
        c.setAlphaF(alfa)
        p.fillRect(QRect(0, 0, w, h), c)
    img = logo()
    k = max(1, round(9 * s))
    cy = h // 2 - round(40 * s)
    lw, lh = (img.width() * k, img.height() * k) if img is not None else (0, 0)
    if respiro > 0:
        g = QRadialGradient(QPointF(w / 2, cy), max(lw, 60) * 1.3)
        c = QColor(ACENTO)
        c.setAlphaF(0.16 * respiro * alfa)
        g.setColorAt(0.0, c)
        c.setAlphaF(0.0)
        g.setColorAt(1.0, c)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(w / 2, cy), max(lw, 60) * 1.3, max(lw, 60) * 1.3)
    p.setOpacity(alfa)
    if img is not None:
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRect(w // 2 - lw // 2, cy - lh // 2, lw, lh), img)
        cy += lh // 2
    f = QFont("Hack")
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setPixelSize(max(10, round(22 * s)))
    f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 6 * s)
    f.setBold(True)
    p.setFont(f)
    p.setPen(ACENTO)
    p.drawText(QRect(0, cy + round(24 * s), w, round(36 * s)), Qt.AlignmentFlag.AlignCenter, texto)
    p.restore()


def silhueta(mascara: QImage | None) -> tuple[QRect, QImage, QImage] | None:
    """(caixa no dispositivo, silhueta escura, brilho esfumado) da máscara dela, ou None se vazia. As duas
    imagens têm o tamanho da caixa, que já inclui ``FOLGA_SIL`` em volta."""
    if mascara is None or mascara.isNull():
        return None
    img = mascara.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = img.width(), img.height()
    a = np.frombuffer(img.constBits(), np.uint8, count=img.bytesPerLine() * h)
    alfa = a.reshape(h, img.bytesPerLine())[:, : w * 4].reshape(h, w, 4)[:, :, 3]
    ys, xs = np.nonzero(alfa > 40)
    if not len(xs):
        return None
    caixa = QRect(QPoint(int(xs.min()), int(ys.min())), QPoint(int(xs.max()), int(ys.max())))
    caixa = caixa.adjusted(-FOLGA_SIL, -FOLGA_SIL, FOLGA_SIL, FOLGA_SIL).intersected(QRect(0, 0, w, h))
    rec = img.copy(caixa)
    sombra = QImage(rec.size(), QImage.Format.Format_ARGB32_Premultiplied)
    sombra.fill(FUNDO)
    q = QPainter(sombra)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    q.drawImage(0, 0, rec)
    q.end()
    # o brilho: a silhueta lilás, borrada (reduzir e ampliar suave) e por cima a silhueta nítida mais fraca
    lil = QImage(rec.size(), QImage.Format.Format_ARGB32_Premultiplied)
    lil.fill(BRILHO)
    q = QPainter(lil)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    q.drawImage(0, 0, rec)
    q.end()
    pequena = lil.scaled(max(1, lil.width() // 8), max(1, lil.height() // 8), Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    borrada = pequena.scaled(lil.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    brilho = QImage(rec.size(), QImage.Format.Format_ARGB32_Premultiplied)
    brilho.fill(Qt.GlobalColor.transparent)
    q = QPainter(brilho)
    q.drawImage(0, 0, borrada)
    q.drawImage(0, 0, borrada)
    q.setOpacity(0.7)
    q.drawImage(0, 0, lil)
    q.end()
    return caixa, sombra, brilho


def _de_baixo(img: QImage, frente: float, pena: float = 0.35, mostrar_abaixo: bool = False) -> QImage:
    """``img`` com um degradê vertical: acima de ``frente`` (0 = pés, 1 = cabeça) fica, abaixo some (ou o
    contrário com ``mostrar_abaixo``). A borda tem ``pena`` da altura."""
    out = QImage(img)
    h = out.height()
    y = h * (1 - frente)  # a linha da frente, de baixo para cima
    g = QLinearGradient(0, y - pena * h / 2, 0, y + pena * h / 2)
    cheio, vazio = QColor(0, 0, 0, 255), QColor(0, 0, 0, 0)
    g.setColorAt(0.0, vazio if mostrar_abaixo else cheio)
    g.setColorAt(1.0, cheio if mostrar_abaixo else vazio)
    q = QPainter(out)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    q.fillRect(out.rect(), g)
    q.end()
    return out


class Abertura:
    """A sequência; ``comecar`` com a foto e a máscara dela, ``pintar`` a cada quadro."""

    def __init__(self, size: QSize, inverso: bool = False, semente: int = 7) -> None:
        self.size = QSize(size)
        self.inverso = inverso
        self.t0: float | None = None  # None = ainda na capa
        self.foto: QPixmap | None = None
        self.sil: tuple[QRect, QImage, QImage] | None = None
        self.rng = random.Random(semente)
        self.estrelas: list[tuple[int, int, str, float]] = []
        self.respiro = 0.0  # o halo do gato na capa (o HUD anima)

    # ------------------------------------------------------------ tempo

    def comecar(self, mono: float, foto: QPixmap, mascara: QImage | None = None) -> None:
        self.t0 = mono
        self.foto = foto
        self.sil = silhueta(mascara)
        if self.sil is not None:
            r = self.sil[0].adjusted(FOLGA_SIL, FOLGA_SIL, -FOLGA_SIL, -FOLGA_SIL)
            for _ in range(N_ESTRELAS):
                x = self.rng.randint(r.left() - r.width() // 2, r.right() + r.width() // 2)
                y = self.rng.randint(r.top() - r.height() // 8, r.bottom() - r.height() // 10)
                self.estrelas.append((x, y, self.rng.choice(CORES_ESTRELA), self.rng.uniform(0.0, 0.3)))

    def tempo(self, mono: float) -> float:
        """O ponto da linha do tempo da abertura (no fechamento, correndo para trás)."""
        if self.t0 is None:
            return FECHAR_DE if self.inverso else 0.0
        u = mono - self.t0
        return max(0.0, FECHAR_DE - u * VEL_FECHAR) if self.inverso else u

    def acabou(self, mono: float) -> bool:
        if self.t0 is None:
            return False
        t = self.tempo(mono)
        return t <= 0.0 if self.inverso else t >= (DURACAO if self.sil else CENA[1])

    # ------------------------------------------------------------ pintura

    def pintar(self, p: QPainter, mono: float) -> None:
        size = self.size
        full = QRect(QPoint(0, 0), size)
        texto = TEXTO_FECHAR if self.inverso else TEXTO_ABRIR
        if self.t0 is None or self.foto is None:
            pintar_capa(p, size, 1.0, texto=texto, respiro=self.respiro)
            return
        t = self.tempo(mono)
        p.save()
        p.fillRect(full, FUNDO)
        cena = _passo(t, *CENA)
        if cena > 0:
            p.drawPixmap(0, 0, self.foto)
            if cena < 1:
                c = QColor(FUNDO)
                c.setAlphaF(1 - cena)
                p.fillRect(full, c)
        if cena < 1:
            self._paineis(p, t)
        self._condessa(p, t)
        if not self.inverso:
            self._tcham(p, t)
        logo_a = 1 - _passo(t, *LOGO_SAI)
        if logo_a > 0:
            pintar_capa(p, size, logo_a, fundo=False, texto=texto, respiro=self.respiro * logo_a)
        p.restore()

    def _paineis(self, p: QPainter, t: float) -> None:
        """Cada painel esmaece e uma faixa de luz suave desce por ele."""
        for i, r in enumerate(paineis_dispositivo(self.size)):
            a = PAINEL_0 + i * PAINEL_PASSO
            k = _passo(t, a, a + PAINEL_S)
            if k <= 0:
                continue
            p.save()
            p.setClipRect(r)
            p.setOpacity(k)
            p.drawPixmap(r, self.foto, r)
            p.restore()
            if k < 1:
                y = r.y() + r.height() * k
                faixa = max(12.0, r.height() * 0.35)
                g = QLinearGradient(0, y - faixa, 0, y + faixa * 0.25)
                c = QColor(ACENTO)
                c.setAlpha(0)
                g.setColorAt(0.0, c)
                c.setAlphaF(0.22 * math.sin(math.pi * k))
                g.setColorAt(0.8, c)
                c.setAlpha(0)
                g.setColorAt(1.0, c)
                p.save()
                p.setClipRect(r)
                p.fillRect(QRectF(r.x(), y - faixa, r.width(), faixa * 1.25), g)
                p.restore()

    def _condessa(self, p: QPainter, t: float) -> None:
        if self.sil is None:
            return
        caixa, sombra, brilho = self.sil
        # a sombra: inteira até a cena clarear; some dos pés para a cabeça
        some = _passo(t, *SOMBRA)
        if some < 1:
            entra = _passo(t, CENA[0], CENA[0] + 0.4)  # o véu da cena já a cobre antes disso
            img = _de_baixo(sombra, some) if some > 0 else sombra
            p.save()
            p.setOpacity(entra)
            p.drawImage(caixa.topLeft(), img)
            p.restore()
        aura = _sino(t, *AURA)
        if aura > 0:
            sobe = _passo(t, AURA[0], AURA[1] + 0.2)
            img = _de_baixo(brilho, sobe, mostrar_abaixo=True) if sobe < 1 else brilho
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.setOpacity(0.85 * aura)
            p.drawImage(caixa.topLeft(), img)
            p.restore()

    def _tcham(self, p: QPainter, t: float) -> None:
        if self.sil is None or not (TCHAM[0] <= t < TCHAM[1]):
            return
        u = (t - TCHAM[0]) / (TCHAM[1] - TCHAM[0])
        caixa = self.sil[0]
        c = QPointF(caixa.center())
        raio = max(caixa.width(), caixa.height()) * (0.45 + 0.25 * u)
        forca = math.sin(math.pi * min(1.0, u * 1.6)) if u < 0.625 else 0.0
        if forca > 0:
            g = QRadialGradient(c, raio)
            b = QColor(255, 244, 255)
            b.setAlphaF(0.30 * forca)
            g.setColorAt(0.0, b)
            b2 = QColor(BRILHO)
            b2.setAlphaF(0.12 * forca)
            g.setColorAt(0.45, b2)
            b2.setAlphaF(0.0)
            g.setColorAt(1.0, b2)
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, raio, raio)
            p.restore()
        cel = max(2, round(3 * escala(self.size)))
        for x, y, cor, atraso in self.estrelas:
            v = (u - atraso) / max(0.01, 1 - atraso)
            if not 0 <= v < 1:
                continue
            braco = ESTRELA[min(len(ESTRELA) - 1, int(v * len(ESTRELA)))]
            q = QColor(cor)
            some = math.sin(math.pi * v)
            q.setAlphaF(some)
            p.fillRect(x - cel // 2, y - cel // 2, cel, cel, q)
            for d in range(1, braco + 1):
                q.setAlphaF(some * max(0.15, 1 - d / (braco + 1)))
                for ex, ey in ((d, 0), (-d, 0), (0, d), (0, -d)):
                    p.fillRect(x - cel // 2 + ex * cel, y - cel // 2 + ey * cel, cel, cel, q)


class Capa(QWidget):
    """A janela escura que cobre o monitor enquanto o HUD carrega. Surge esmaecendo (``abrir``)."""

    def __init__(self) -> None:
        super().__init__()
        self.alfa = 0.0
        self.setWindowTitle("MAGI Gamer")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def abrir(self, segundos: float = 0.3, passo: float = 0.016) -> None:
        import time

        self.showFullScreen()
        t0 = time.monotonic()
        while True:
            u = (time.monotonic() - t0) / segundos
            self.alfa = _passo(min(1.0, u), 0.0, 1.0)
            self.repaint()
            QApplication.processEvents()
            if u >= 1:
                break
            time.sleep(passo)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        pintar_capa(p, self.size(), self.alfa)
        p.end()


__all__ = ["Abertura", "CAPA_MIN_S", "Capa", "DURACAO", "ESPERA_LUZ_S", "PAINEIS", "TEXTO_FECHAR", "pintar_capa",
           "silhueta"]

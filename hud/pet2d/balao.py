"""Balão de fala do palco, no estilo do mockup (caixa roxa escura, borda rosa, "◆ Condessa").

O texto é revelado 1 caractere por vez. Com a duração da fala (``speech.dur`` do HUD) a
velocidade é ``len(texto) / dur``, para terminar junto com o áudio; sem ela, ``CPS_PADRAO``.
Terminado o texto aparece o ``▼`` (parado: nada pisca) e o balão some ``SEGURA_S`` depois.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF

CPS_PADRAO = 28.0  # caracteres por segundo sem duração
CPS_MIN, CPS_MAX = 8.0, 60.0
SEGURA_S = 4.0  # o balão fica esse tempo depois do texto completo

FUNDO = QColor(22, 14, 38, 235)
BORDA = QColor(214, 86, 190)
BORDA_INT = QColor(70, 40, 96)
TITULO = QColor(255, 120, 200)
TEXTO = QColor(232, 226, 244)


@dataclass
class Fala:
    texto: str = ""
    inicio: float = 0.0  # ms
    cps: float = CPS_PADRAO
    ativo: bool = False

    def falar(self, texto: str, agora: float, dur_s: float | None = None) -> None:
        self.texto = " ".join(texto.split())
        self.inicio = agora
        cps = len(self.texto) / dur_s if dur_s and dur_s > 0 else CPS_PADRAO
        self.cps = min(CPS_MAX, max(CPS_MIN, cps))
        self.ativo = bool(self.texto)

    def calar(self) -> None:
        self.ativo = False

    def _fim_texto(self) -> float:
        return self.inicio + len(self.texto) * 1000.0 / self.cps

    def visiveis(self, agora: float) -> int:
        if not self.ativo:
            return 0
        return min(len(self.texto), max(0, int((agora - self.inicio) * self.cps / 1000.0) + 1))

    def completo(self, agora: float) -> bool:
        return self.ativo and agora >= self._fim_texto()

    def avancar(self, agora: float) -> None:
        if self.ativo and agora >= self._fim_texto() + SEGURA_S * 1000:
            self.ativo = False

    def proximo_ms(self, agora: float) -> float:
        """Próximo instante em que o desenho do balão muda."""
        if not self.ativo:
            return float("inf")
        fim = self._fim_texto()
        if agora < fim:
            n = self.visiveis(agora)
            return self.inicio + n * 1000.0 / self.cps
        return fim + SEGURA_S * 1000


class DesenhoBalao:
    """Mede e desenha o balão. ``rect`` depende do texto inteiro (não pula enquanto escreve)."""

    LARGURA = 470
    PAD = 16

    def __init__(self, familia: str = "JetBrains Mono") -> None:
        self.f_titulo = QFont(familia, 15)
        self.f_titulo.setWeight(QFont.Weight.DemiBold)
        self.f_texto = QFont(familia, 14)
        for f in (self.f_titulo, self.f_texto):
            f.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
        self.m_titulo = QFontMetrics(self.f_titulo)
        self.m_texto = QFontMetrics(self.f_texto)

    def _linhas(self, texto: str) -> list[str]:
        larg = self.LARGURA - 2 * self.PAD
        linhas: list[str] = []
        atual = ""
        for palavra in texto.split(" "):
            teste = f"{atual} {palavra}" if atual else palavra
            if self.m_texto.horizontalAdvance(teste) <= larg or not atual:
                atual = teste
            else:
                linhas.append(atual)
                atual = palavra
        if atual:
            linhas.append(atual)
        return linhas

    def tamanho(self, texto: str) -> tuple[int, int]:
        n = max(1, len(self._linhas(texto)))
        h = self.PAD + self.m_titulo.height() + 10 + n * self.m_texto.lineSpacing() + self.PAD + 6
        return self.LARGURA, h

    def desenhar(self, p: QPainter, rect: QRect, fala: Fala, agora: float, nome: str = "Condessa") -> None:
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        r = QRectF(rect)
        # caixa: fundo, borda interna escura, borda rosa de 2 px e cantos "chanfrados" de pixel
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(FUNDO)
        p.drawRect(r.adjusted(2, 2, -2, -2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(BORDA, 2))
        c = 6.0
        x0, y0, x1, y1 = r.left() + 1, r.top() + 1, r.right() - 1, r.bottom() - 1
        p.drawPolygon(QPolygonF([QPointF(x0 + c, y0), QPointF(x1 - c, y0), QPointF(x1, y0 + c),
                                 QPointF(x1, y1 - c), QPointF(x1 - c, y1), QPointF(x0 + c, y1),
                                 QPointF(x0, y1 - c), QPointF(x0, y0 + c)]))
        p.setPen(QPen(BORDA_INT, 1))
        p.drawRect(r.adjusted(5, 5, -6, -6))
        # título: losango + nome
        tx = r.left() + self.PAD
        ty = r.top() + self.PAD
        lh = self.m_titulo.height()
        cy = ty + lh / 2
        p.setPen(QPen(TITULO, 2))
        p.drawPolygon(QPolygonF([QPointF(tx + 7, cy - 7), QPointF(tx + 14, cy), QPointF(tx + 7, cy + 7),
                                 QPointF(tx, cy)]))
        p.setFont(self.f_titulo)
        p.drawText(QPointF(tx + 24, ty + self.m_titulo.ascent()), nome)
        # texto revelado
        p.setFont(self.f_texto)
        p.setPen(TEXTO)
        restante = fala.visiveis(agora)
        y = ty + lh + 10 + self.m_texto.ascent()
        for linha in self._linhas(fala.texto):
            if restante <= 0:
                break
            p.drawText(QPointF(tx + 6, y), linha[:restante])
            restante -= len(linha) + 1  # +1: o espaço que virou quebra
            y += self.m_texto.lineSpacing()
        if fala.completo(agora):  # ▼ parado no canto
            ax, ay = r.right() - self.PAD - 4, r.bottom() - self.PAD + 2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(TEXTO)
            p.drawPolygon(QPolygonF([QPointF(ax - 6, ay - 5), QPointF(ax + 6, ay - 5), QPointF(ax, ay + 2)]))
        p.restore()

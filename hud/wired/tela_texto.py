"""Textos e moldura do HUD nas telas do HUD em pixel art (Modo Discreto e Cartão Noturno).

Mesmo estilo da tela principal (nova UI pixel, ``docs/design/nova-ui/PIXEL.md``): JetBrains Mono 500
nos textos, Barlow Condensed 600 nos nomes e no relógio, Zen Kaku no japonês, a paleta ``PX_*`` e os
ornamentos do ``kit``. O topo (gato, "汎用監視システム", data e relógio) é o da tela principal sem a caixa
da frase nem o botão LEARNING; o rodapé é o dela com "META+M · CONDESSA · LOW PROFILE", na altura do
mockup do Modo Discreto. Os retângulos dos textos da arte vêm dos JSONs (``textos_tela`` / ``textos``),
em px do espaço 2560×1440.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen

from . import kit
from .main_screen import (
    B_CLOCK,
    B_GATO_RODAPE,
    B_LOGO,
    GATO_RODAPE_PATH,
    JP_DAYS,
    LOGO_PATH,
    MOCK_W,
    PT_DAYS,
    PT_MONTHS,
    TOP_RULE_Y,
    C,
    F,
    R,
    mid,
    pixel_pixmap,
    tw,
    tx,
)
from .theme import PX_DIM, PX_PINK, PX_PINK_ORN, PX_RULE_FOOT, PX_RULE_TOP, PX_TEXT, color

FOOT_RIGHT = "META+M · CONDESSA · LOW PROFILE"
FOOT_LEFT = "MULTI AGENT GUIDANCE INTERFACE"
RODAPE_Y = 859.5  # regra do rodapé no espaço do mockup 1672 (o Modo Discreto a põe mais alto: y 1316 em 2560)
TOPO_H = TOP_RULE_Y + 8  # altura do topo (mockup)
ROTULO, ROTULO_JP = "MODO DISCRETO", "控えめ"
TITULO = "Tudo em ordem, sem barulho."
AVISO = "Meta+M volta ao painel completo."
TEXTO = "#e9dcf7"
TEXTO2 = "#b9a3d9"
DIM = "#9f86c6"


def _mock(p: QPainter, largura: int) -> None:
    """Painter do dispositivo → espaço do mockup 1672."""
    k = largura / MOCK_W
    p.scale(k, k)


def _2560(p: QPainter, largura: int) -> None:
    k = largura / 2560
    p.scale(k, k)


def mock_rect(largura: int, x: float, y: float, w: float, h: float):
    from PySide6.QtCore import QRect
    k = largura / MOCK_W
    return QRect(int(x * k) - 2, int(y * k) - 2, int(w * k) + 5, int(h * k) + 5)


# ---------------------------------------------------------------- moldura do HUD (na camada estática)


def topo(p: QPainter, largura: int) -> None:
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    _mock(p, largura)
    logo = pixel_pixmap(str(LOGO_PATH))
    if logo is not None:
        kit.pixmap_nitido(p, QRectF(*B_LOGO), logo)
    tx(p, 126, 53.5, "汎用監視システム", key="jp", px=36, weight=500, c="#f7e5fd")
    tx(p, 126, 81, "MAGI GAMER // GENERAL PURPOSE MONITORING SYSTEM", px=13, c="#cbb1e1")
    y = TOP_RULE_Y
    hi, lo = PX_RULE_TOP
    p.fillRect(QRectF(30, y - 1, 1615, 4), color("#05030f"))
    p.fillRect(QRectF(30, y, 1615, 1), color(hi))
    p.fillRect(QRectF(30, y + 1, 1615, 1), color(lo))
    kit.losango(p, 20.5, y + 1, 11, PX_PINK_ORN)
    kit.losango(p, 28.5, y + 1, 5, "#d070e0")
    kit.losango(p, 1651.5, y + 1, 11, PX_PINK_ORN)  # sem o botão LEARNING (só no painel completo)


def rodape(p: QPainter, largura: int, y: float = RODAPE_Y) -> None:
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    _mock(p, largura)
    top, core, bottom = PX_RULE_FOOT
    for x0, x1 in ((0, 22), (68, 1650)):
        p.fillRect(QRectF(x0, y - 1, x1 - x0, 5), color("#05030f"))
        p.fillRect(QRectF(x0, y, x1 - x0, 1), color(top))
        p.fillRect(QRectF(x0, y + 1, x1 - x0, 1), color(core))
        p.fillRect(QRectF(x0, y + 2, x1 - x0, 1), color(bottom))
    kit.losango(p, 1651.5, y + 1, 11, PX_PINK_ORN)
    gato = pixel_pixmap(str(GATO_RODAPE_PATH))
    if gato is not None:
        bx, by, bw, bh = B_GATO_RODAPE
        kit.pixmap_nitido(p, QRectF(bx, y - 4.5, bw, bh), gato)
    base = y + 25
    tx(p, 84, base, "MAGI", key="cond", px=18, weight=600, ls=0.06, c=PX_TEXT)
    tx(p, 145, base, "//", px=13, c=PX_DIM)
    tx(p, 179, base, FOOT_LEFT, px=12.5, ls=0.02, c="#ad7eb7")
    tx(p, 1640, base, FOOT_RIGHT, px=12, ls=0.02, c="#a776af", align=R)


def rodape_rect(largura: int, y: float = RODAPE_Y):
    return mock_rect(largura, 0, y - 8, MOCK_W, 44)


def topo_rect(largura: int):
    return mock_rect(largura, 0, 0, MOCK_W, TOPO_H)


# ---------------------------------------------------------------- grupos ao vivo (painter na base 1920)

CLOCK = (B_CLOCK[0] - 150, B_CLOCK[1], B_CLOCK[2] + 150, B_CLOCK[3])  # data + relógio (mockup)


def relogio(p: QPainter, now: datetime) -> None:
    """Data e relógio do topo (igual ao da tela principal, sem o LIVE da rádio)."""
    p.save()
    p.scale(F, F)
    tx(p, 1621, 75, now.strftime("%H:%M"), key="cond", px=58, weight=600, c="#efd9fc", align=R)
    tx(p, 1632, 72.5, f"{now.second:02d}", key="cond", px=27, weight=600, c=PX_PINK)
    tx(p, 1467, 51, JP_DAYS[now.weekday()], key="jp", px=18, c="#c7a6e7", align=R)
    date = f"{PT_DAYS[now.weekday()]} {now.day:02d} {PT_MONTHS[now.month - 1]} {now.year}"
    tx(p, 1467, 72, date, px=13.5, c="#cfbae1", align=R)
    p.restore()


def _px_para(s: str, largura: float, px: float, key: str = "mono", weight: int | None = None) -> float:
    """Tamanho de ``s`` que ocupa ``largura`` (no máximo ``px``)."""
    w = tw(s, key, 100, weight)
    return min(px, round(100 * largura / max(1.0, w) * 2) / 2)


# ---------------------------------------------------------------- Modo Discreto (espaço 2560)


def discreto_fixos(p: QPainter, largura: int, textos: dict) -> None:
    """Rótulo "// MODO DISCRETO 控えめ" com a linha fina, o título e o aviso com moldura (na camada
    estática). Os textos são os do Modo Discreto (``ROTULO``/``TITULO``/``AVISO``); do JSON da arte vêm
    só os retângulos."""
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    _2560(p, largura)
    x0, y0, x1, y1 = textos["rotulo_modo"]["rect"]
    cy = (y0 + y1) / 2
    px = 25
    w = tx(p, x0, mid(cy, "mono", px), "//", px=px, c="#7d64a6")
    w2 = tx(p, x0 + w + 26, mid(cy, "mono", px), ROTULO, px=px, ls=0.04, c=TEXTO2)
    w2 += 14 + tx(p, x0 + w + 26 + w2 + 14, mid(cy, "jp", 20), ROTULO_JP, key="jp", px=20, c="#7d64a6")
    xl = x0 + w + 26 + w2 + 26
    p.fillRect(QRectF(xl, cy, x1 - xl, 2), color("#3a2858"))
    x0, y0, x1, y1 = textos["titulo"]["rect"]
    s = TITULO
    px = _px_para(s, x1 - x0, 66)
    tx(p, x0, mid((y0 + y1) / 2, "mono", px), s, px=px, c=TEXTO)
    # aviso: caixa de 2 px, (i) à esquerda, losango à direita; um "+" pequeno em cima, como no mockup
    x0, y0, x1, y1 = textos["aviso"]["rect"]
    r = QRectF(x0, y0, x1 - x0, y1 - y0)
    kit.moldura(p, r, fill="#120b22", border="#5e3689", lw=2, chamfer=4)
    cy = r.center().y()
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QPen(color("#c7a6e7"), 2.5))
    p.drawEllipse(QPointF(x0 + 44, cy), 15, 15)
    p.restore()
    tx(p, x0 + 44, mid(cy, "mono", 19, 700), "i", px=19, weight=700, c="#c7a6e7", align=C)
    s = AVISO
    px = _px_para(s, (x1 - x0) - 170, 22)
    tx(p, x0 + 98, mid(cy, "mono", px), s, px=px, c="#d6c4e8")
    kit.losango(p, x1 - 30, cy, 14, "#c88af0")
    p.fillRect(QRectF(x0 + 6, y0 - 22, 10, 2), color("#4a3a6e"))
    p.fillRect(QRectF(x0 + 10, y0 - 26, 2, 10), color("#4a3a6e"))


def subtitulo(p: QPainter, rect2560, texto: str, ref: str, cor_humor: str | None = None) -> None:
    """Subtítulo (grupo; painter na base 1920): o tamanho é o que faz ``ref`` caber no retângulo; à
    esquerda, um pontinho na cor do humor dela (o mesmo da placa do overlay)."""
    x0, y0, x1, y1 = rect2560
    p.save()
    p.scale(0.75, 0.75)  # base 1920 → espaço 2560
    px = _px_para(ref, x1 - x0, 40)
    cy = (y0 + y1) / 2
    if cor_humor:
        p.fillRect(QRectF(x0 - 30, round(cy - 6), 12, 12), color(cor_humor))
    tx(p, x0, mid(cy, "mono", px), texto, px=px, c=DIM, max_w=1300)
    p.restore()


# ---------------------------------------------------------------- Cartão Noturno


def _gema(p: QPainter, cx: float, cy: float, k: float, cor: str, escuro: str) -> None:
    """O ◆ rosa da placa: quatro losangos em cruz (blocos de pixel, como no mockup)."""
    for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
        kit.losango(p, cx + dx * k * 0.95, cy + dy * k * 0.95, k * 1.3, cor)
    kit.losango(p, cx, cy, k * 0.55, escuro)


def titulo_cartao(p: QPainter, cena, r) -> None:
    """"◆ CONDESSA // MAGI · PET" na placa do título (``r`` = retângulo do texto, dispositivo)."""
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    k = cena.s
    p.scale(k, k)
    x0, y0, h = r.x() / k, r.y() / k, r.height() / k
    cy = y0 + h / 2
    _gema(p, x0 + 28, cy, 12, "#ff4fa8", "#5a1438")
    px = 58
    x = x0 + 74
    x += tx(p, x, mid(cy, "cond", px, 600), "CONDESSA", key="cond", px=px, weight=600, ls=0.05, c="#f4e3fb")
    x += 40
    tx(p, x, mid(cy + 1, "mono", 30), "// MAGI · PET", px=30, ls=0.04, c="#a87fd0")


def estado_cartao(p: QPainter, cena, texto: str, cor: str) -> None:
    """"● DORMINDO" (o estado real) centrado na placa do estado (grupo; painter na base 1920)."""
    r = cena.texto_rect("placa_estado")
    k = cena.s
    p.save()
    p.resetTransform()
    p.scale(k, k)
    x0, y0, w, h = r.x() / k, r.y() / k, r.width() / k, r.height() / k
    cy = y0 + h / 2
    px = 32
    tw_ = tw(texto, "mono", px, None, 0.06)
    total = 16 + 18 + tw_
    x = x0 + (w - total) / 2
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(QColor(0, 0, 0, 0))
    p.setBrush(color(cor))
    p.drawEllipse(QPointF(x + 8, cy), 8, 8)
    p.restore()
    tx(p, x + 34, mid(cy, "mono", px), texto, px=px, ls=0.06, c="#e3cff5")
    p.restore()


# ---------------------------------------------------------------- overlay (cartão a 1 px por célula)

TITULO_PX = (20, 13)  # "CONDESSA" (cond 600) e "// MAGI · PET" (mono), px inteiros
ESTADO_PX = 14


def titulo_pequeno(p: QPainter, r, esc: float = 1.0) -> None:
    """"◆ CONDESSA // MAGI · PET" no retângulo de texto da placa do título (overlay, px reais); a fonte
    segue ``esc`` (L/576) e encolhe em px inteiros se não couber."""
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    cy = r.y() + r.height() / 2
    px, px2 = (max(6, round(v * esc)) for v in TITULO_PX)
    g0, g1 = round(22 * esc), round(10 * esc)
    def largura(a: int, b: int) -> float:
        return g0 + tw("CONDESSA", "cond", a, 600, 0.06) + g1 + tw("// MAGI · PET", "mono", b)

    while px > 6 and largura(px, px2) > r.width():
        px, px2 = px - 1, max(6, px2 - 1)
    _gema(p, r.x() + 9 * esc, cy, 5 * esc, "#ff4fa8", "#5a1438")
    x = r.x() + g0
    x += tx(p, x, round(mid(cy, "cond", px, 600)), "CONDESSA", key="cond", px=px, weight=600, ls=0.06,
            c="#f4e3fb")
    tx(p, x + g1, round(mid(cy, "mono", px2)), "// MAGI · PET", px=px2, c="#a87fd0")


def estado_pequeno(p: QPainter, r, texto: str, cor: str, esc: float = 1.0) -> None:
    """"● DORMINDO" centrado no retângulo de texto da placa do estado (overlay); se não couber, o
    estado sai abreviado."""
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    px = max(6, round(ESTADO_PX * esc))
    larg = r.width() - 16 * esc
    if tw(texto, "mono", px, None, 0.04) > larg:
        texto = texto[:4] + "."
    d = max(2, round(6 * esc))
    w = 2 * d + tw(texto, "mono", px, None, 0.04)
    x = round(r.x() + (r.width() - w) / 2)
    cy = r.y() + r.height() / 2
    p.fillRect(QRectF(x, round(cy - d / 2), d, d), color(cor))  # o ponto, em pixel
    tx(p, x + 2 * d, round(mid(cy, "mono", px)), texto, px=px, ls=0.04, c="#e3cff5")


__all__ = ["CLOCK", "FOOT_RIGHT", "RODAPE_Y", "estado_cartao", "discreto_fixos", "relogio", "rodape",
           "rodape_rect", "subtitulo", "titulo_cartao", "titulo_pequeno", "estado_pequeno", "topo",
           "topo_rect"]

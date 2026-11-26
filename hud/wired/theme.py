"""Tokens de cor do handoff "wired" e tingimento das unidades MAGI pelo LED (R23.6)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor

BG = "#09080d"
PANEL = "#0f0e15"
LINE = "#26232f"
LINE_STRONG = "#3a3646"
SEG_OFF = "#1d1b25"
TEXT = "#d8d3e6"
TEXT_DIM = "#8f89a6"
DECO = "#5c576b"
CPU = "#b392f0"  # Melchior
GPU = "#5fd38d"  # Balthasar
RAM = "#c9c4d6"  # Casper
WARN = "#e8b04a"
FOCUS = "#5fd0e0"  # ouvindo/pensando (a mesma cor do humor "focus" do retrato)
HOT = "#e5695b"
# cores auxiliares do canvas (cenário, botões)
SCENE_BG = "#13111a"
WIRE = "#050408"
BUTTON = "#14121b"
BUTTON_LINE = "#2f2b3a"

TOKENS = {
    "bg": BG, "panel": PANEL, "line": LINE, "line-strong": LINE_STRONG, "seg-off": SEG_OFF,
    "text": TEXT, "text-dim": TEXT_DIM, "deco": DECO, "cpu": CPU, "gpu": GPU, "ram": RAM,
    "warn": WARN, "hot": HOT,
}

# borda e fundo de cada unidade com o LED desligado (valores do canvas)
UNIT_OFF = {
    CPU: ("#3b2f55", "#141120"),
    GPU: ("#244a33", "#0f1712"),
    RAM: ("#2f2b3a", "#121118"),
}

_cache: dict[str, QColor] = {}


def color(c: str | QColor) -> QColor:
    """QColor a partir de um token ("text-dim"), hex ("#rrggbb"/"#rrggbbaa") ou QColor."""
    if isinstance(c, QColor):
        return QColor(c)
    q = _cache.get(c)
    if q is None:
        s = TOKENS.get(c, c)
        if len(s) == 9 and s.startswith("#"):  # #rrggbbaa (CSS), o QColor lê #aarrggbb
            q = QColor(s[:7])
            q.setAlpha(int(s[7:], 16))
        else:
            q = QColor(s)
        if not q.isValid():
            raise ValueError(f"cor inválida: {c!r}")
        _cache[c] = q
    return QColor(q)


def alpha(c: str | QColor, a: int) -> QColor:
    q = color(c)
    q.setAlpha(a)
    return q


@dataclass(frozen=True)
class Tint:
    color: QColor  # texto/nome da unidade
    border: QColor
    bg: QColor
    seg: QColor  # segmentos acesos


def tint(base: str | QColor, rgb: str | QColor | None, led_on: bool) -> Tint:
    """Cores de uma unidade MAGI. LED ligado: rgb no texto e segmentos, borda rgb+0x88, fundo rgb+0x14.

    Desligado: a cor própria da unidade, com borda/fundo do canvas (ou derivados da base).
    Sem cor do OpenRGB (`rgb=None`), comporta-se como desligado.
    """
    if led_on and rgb is not None:
        c = color(rgb)
        c.setAlpha(255)
        return Tint(QColor(c), alpha(c, 0x88), alpha(c, 0x14), QColor(c))
    b = color(base)
    key = b.name()
    if key in UNIT_OFF:
        border, bg = (color(x) for x in UNIT_OFF[key])
    else:
        border, bg = mix(b, PANEL, 0.3), mix(b, PANEL, 0.06)
    return Tint(QColor(b), border, bg, QColor(b))


def mix(a: str | QColor, b: str | QColor, t: float) -> QColor:
    """Mistura opaca: `t` de `a` sobre `b` (0 = b, 1 = a)."""
    ca, cb = color(a), color(b)
    return QColor(round(ca.red() * t + cb.red() * (1 - t)), round(ca.green() * t + cb.green() * (1 - t)),
                  round(ca.blue() * t + cb.blue() * (1 - t)))


# ---------------------------------------------------------------- nova UI pixel (2026-11-09)
# Paleta medida no mockup "pixel edition" (docs/design/nova-ui/PIXEL.md): fundo roxo-noite, painéis
# quase da cor do fundo separados pela moldura lilás de 2 px, acentos rosa/magenta nas regras e
# ornamentos, losangos dourados ao lado dos títulos.
PX_BG = "#140c29"  # fundo do painel
PX_BG_FOOT = "#0f0921"  # faixa abaixo da regra do rodapé
PX_PANEL = "#150d2b"  # miolo dos cards
PX_SHADOW = "#0b0619"  # contorno escuro por fora da moldura
PX_BORDER = "#5e3689"  # moldura dos cards (2 px)
PX_BORDER_HI = "#7b4da2"  # moldura acesa (botões ativos)
PX_RULE = "#4a2f6e"  # divisórias internas
PX_RULE_DIM = "#3a2858"  # sublinhados e trilhos
PX_GRID = "#2f204f"  # grade do gráfico
PX_TEXT = "#f4e9fc"  # títulos e números grandes
PX_TEXT2 = "#d6c4e8"  # valores
PX_DIM = "#a183c2"  # subtítulos e rótulos
PX_DIM2 = "#8c6bb0"  # rótulos secundários (CPU/GPU sob o nome, NORMAL)
PX_PINK = "#ff5fb4"  # segundos, nome no balão, equalizador
PX_PINK_ORN = "#ff6aa8"  # losangos das regras
PX_RULE_TOP = ("#b858c0", "#ee6ae0")  # regra do topo (2 px: de cima, de baixo)
PX_RULE_FOOT = ("#d04f98", "#ff6abb", "#a03070")  # regra do rodapé (3 px)
PX_GOLD = "#efc58a"  # losango ao lado dos títulos
PX_LILAC = "#c060f5"  # MELCHIOR, CPU
PX_GREEN = "#3fe680"  # BALTHASAR, GPU, 正常, pontos de "ok"
PX_GREEN_TXT = "#3fd07a"  # texto verde pequeno (システム監視中)
PX_BLUE = "#6b78de"  # CASPER, memória
PX_RAM_LINE = "#6d8bf0"  # série RAM do LOAD HISTORY
PX_SELF_BAR = "#8a68ee"  # barras do uso próprio
PX_TEAL = "#7fd6d0"  # nota do Spotify parado
# unidades MAGI com o LED desligado: (nome, fundo, borda, segmento apagado)
PX_UNIT = {
    "cpu": ("#c95ef9", "#1d1137", "#5e3c8d", "#31224f"),
    "gpu": ("#46f685", "#181a2f", "#2d5c57", "#1d3a37"),
    "ram": ("#fbeffe", "#150d2a", "#2d2858", "#3a2760"),
}

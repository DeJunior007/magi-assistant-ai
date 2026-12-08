"""Painel completo "wired" (nova UI pixel, 2026-11-09): o mockup "pixel edition" do Pedro
(docs/design/nova-ui/PIXEL.md, 1672×941, a mesma grade do mockup de 2026-10-08) desenhado ao vivo no
QPainter com os dados (U2 + HUD). O centro é o PALCO em pixel art (``palco.py``) onde a Condessa
mora; os cards ficam por cima dele, com a moldura lilás de 2 px.

Entrada desacoplada: um `Snapshot` com tudo o que a tela mostra; campo `None`/vazio vira "– –"
ou estado vazio (R23.3) — nada é simulado aqui. Desenho na grade lógica 1920×1080 com
`painter.scale(size.width() / 1920)` (2560×1440 → 4/3); os cards são desenhados nas medidas do
mockup com mais um `scale(F)` (F = 1920/1672).

Desempenho (R23.8): fundo, as duas camadas do palco, cards e rótulos fixos ficam num QPixmap do
tamanho do dispositivo (cache por tamanho). O resto é dividido em grupos com retângulo próprio;
`dirty_regions(snap, now, size)` compara a chave de cada grupo com a do último desenho e devolve só
os retângulos (pixels do dispositivo) que mudaram — o relógio todo segundo, os dados quando mudam.
O sprite da Condessa (``self.palco.ator``, o ``condessa_ator``) anima à parte:
`scene_tick(mono, size)` diz quando e onde redesenhar; o balão de fala é o grupo ``talk``. No
`paintEvent`, passe `region=event.rect()` para `paint`: o fundo sai do cache e só os grupos tocados
são redesenhados.

`hit_test(pos, size)` devolve "learning" (botão do topo), "led", "prev", "playpause", "next",
"card:cpu", "card:gpu", "card:ram" (as unidades MELCHIOR/BALTHASAR/CASPER) ou None (pos em pixels
do dispositivo). O espaço dela no palco (``MASCOT_RECT``) é o "face" do ``WiredUI.hit``.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

from . import fonts, kit, palco, scene, sky
from . import learning_rodape as LR
from . import learning_summary as lsum
from . import pairing_card as pcard
from .caption_scroll import CaptionScroll
from .mascot import Mascot
from .theme import (
    BG,
    BUTTON_LINE,
    CPU,
    FOCUS,
    GPU,
    HOT,
    LINE_STRONG,
    PX_BG,
    PX_BG_FOOT,
    PX_BLUE,
    PX_BORDER,
    PX_BORDER_HI,
    PX_DIM,
    PX_DIM2,
    PX_GOLD,
    PX_GREEN,
    PX_GREEN_TXT,
    PX_GRID,
    PX_LILAC,
    PX_PANEL,
    PX_PINK,
    PX_PINK_ORN,
    PX_RAM_LINE,
    PX_RULE,
    PX_RULE_DIM,
    PX_RULE_FOOT,
    PX_RULE_TOP,
    PX_SELF_BAR,
    PX_SHADOW,
    PX_TEAL,
    PX_TEXT,
    PX_TEXT2,
    PX_UNIT,
    SEG_OFF,
    TEXT,
    TEXT_DIM,
    WARN,
    alpha,
    color,
    mix,
)
from .typewriter import Typewriter

log = logging.getLogger(__name__)

W, H = 1920.0, 1080.0
NA = "– –"
R = Qt.AlignmentFlag.AlignRight
C = Qt.AlignmentFlag.AlignHCenter
L = Qt.AlignmentFlag.AlignLeft


# ====================================================================== entrada


@dataclass
class Pilot:
    """Controle conectado (de `gamerhud.controllers()`: label, bateria, conexão, carregando)."""
    name: str
    battery: int | str | None = None  # %
    conn: str = ""  # "BT" | "USB" | ""
    charging: bool = False


@dataclass
class Track:
    """Faixa do Spotify (de `data.NowPlaying`)."""
    title: str | None = None
    artist: str | None = None
    album: str | None = None
    year: str | int | None = None
    position: float | None = None  # s
    length: float | None = None  # s
    playing: bool = False
    cover: QPixmap | None = None


@dataclass
class Snapshot:
    """Tudo o que as telas mostram num instante. `None`/vazio = sem dado (R23.3)."""
    gaming: bool = False  # jogo detectado (chip, falas)
    # sensores (Sensors.data): carga em %, temperatura em °C, potência em W
    cpu: float | None = None
    cpu_temp: float | None = None
    gpu: float | None = None
    gpu_temp: float | None = None
    gpu_w: float | None = None
    ram: float | None = None
    ram_txt: str | None = None  # "11.4/32G"
    vram: float | None = None
    vram_txt: str | None = None  # "4.7/16G"
    # specs: rótulos curtos dos cards e linhas do Unit spec (system_info)
    cpu_label: str | None = None  # "i5-11400F · 6C/12T"
    gpu_label: str | None = None  # "RX 9060 XT"
    ram_label: str | None = None  # "32GB DDR4 3200"
    specs: list[tuple[str, str]] = field(default_factory=list)
    pilots: list[Pilot] = field(default_factory=list)
    # rede (data.NetRate), bytes/s
    net_down: float | None = None
    net_up: float | None = None
    net_series: list[float] = field(default_factory=list)
    net_series_up: list[float] = field(default_factory=list)
    net_total: tuple[int, int] | None = None  # (↓, ↑) bytes desde que o PC ligou (data.NetRate.total)
    steam: str | None = None  # "online" | "offline" | "fechada" | "aberta" (steam_estado); None = sem dado
    energia: Any = None  # energia.Leitura: watts de agora, média e kWh desde o boot; None = sem dado
    # histórico de 60 min (data.LoadHistory): séries cpu/gpu/ram e eixo [(0..1, "HH:MM")]
    history: dict[str, list[float | None]] = field(default_factory=dict)
    history_axis: list[tuple[float, str]] = field(default_factory=list)
    # FPS (data.FpsStats.snapshot()); None = sem jogo
    fps: float | None = None
    fps_min: float | None = None
    fps_avg: float | None = None
    fps_max: float | None = None
    fps_series: list[float] = field(default_factory=list)
    track: Track | None = None
    events: list[str] = field(default_factory=list)  # EventLog.ticker()
    led_on: bool = False
    led_rgb: str | None = None  # "#rrggbb" do OpenRGB; None = sem cor (visual "off")
    magui_state: str = "sleeping"  # uma das 7 expressões do R17
    mouth_level: float = 0.0
    caption: str | None = None  # legenda da fala da Magui
    chip: str | None = None  # fase do turno (turn_phase) p/ o chip; None = pela expressão
    chip_tool: str | None = None  # ferramenta da espera (turn_phase.chip_tool) p/ o rótulo do thinking
    mood: int | None = None  # termômetro de humor 0 (pega leve) .. 4 (pode zoar), R13.7; None = sem dado
    # medidor dela (acordo §6, spec §10): ânimo −1..+1 na cor do fundo, o momento e as 3 últimas causas
    mood_dela: float | None = None  # None = sem dado (cai no termômetro antigo)
    mood_dela_cor: str | None = None  # estado.COR_FAIXA; None = acento
    momento: str | None = None  # vida.Momento (valor)
    causas: tuple = ()  # até 3, a mais nova por último: (texto, Δ ânimo, há quantos s)
    # hover do medidor (acordo-pj §3–§4): placar, "ajustes: N" e as 3 últimas expressões com ✗
    placar: str | None = None  # "Condessa X × Y Pedro · semana X × Y"; None = sem placar
    placar_ultimos: tuple = ()  # os 3 últimos pontos com a fonte
    ajustes: int | None = None  # pesos que o "sem sentido" ajusta agora; None = sem dado
    expressoes: tuple = ()  # até 3, a mais nova por último: (texto, há quantos s) — alvos do ✗
    news: list[tuple[str, str]] = field(default_factory=list)  # Rádio Ayanami: (HH:MM, manchete), novas 1º
    claude: Any = None  # data.ClaudeView: consumo e sessões do Claude Code; None = sem dado
    lm_on: bool = False  # Learning Mode ligado (``LearningModel.mode_on``; momento Estudando/No flow)
    self_usage: Any = None  # data.SelfView: cpu/ram/gpu/vram dos processos da Condessa; None = sem dado
    # extras da nova UI (data.SysExtra, data.net_info, data.GitStatus); None = sem dado
    cpu_mhz: float | None = None
    swap_used_gb: float | None = None
    swap_total_gb: float | None = None
    disk_pct: float | None = None
    net_ip: str | None = None
    net_gateway: str | None = None
    net_dns: str | None = None
    project: str | None = None  # pasta do projeto (git do card CLAUDE CODE)
    git_branch: str | None = None
    git_added: int | None = None
    git_removed: int | None = None
    git_head: str | None = None  # hash curto do HEAD (data.GitStatus.head); reação 75
    turn_tag: tuple[str, float] | None = None  # (tag do turno, time.monotonic() da chegada); R2.B
    volume: tuple[float, bool] | None = None  # (pct 0–150, mudo) do wpctl; None sem wpctl; R2.D
    notif: tuple[int, int, float] | None = None  # (contador, urgência 0–2, monotônico); R2.E
    fan: tuple[float, float] | None = None  # (rpm, média 5 min) do hwmon; R2.G
    reinicio: bool | None = None  # dnf needs-restarting -r: True = precisa; None = sem dado; R2.G
    captura: float | None = None  # mtime (epoch) da captura de tela mais nova; None sem pasta; R2.G
    claude_online: bool | None = None  # Claude Code rodando (processo de fora, ``ClaudeStats``)


def led_lit(snap: Snapshot) -> bool:
    return bool(snap.led_on and snap.led_rgb)


# chip de estado da Condessa: ouvindo/pensando acendem na cor de foco (o Pedro vê quando ela ativou)
CHIP_STATES = {"listening": "Listening · 聴取中", "thinking": "Thinking · 思考中",
               "speaking": "Speaking · 発話中"}
# rótulo do thinking com ferramenta rodando (espera viva, spec §2.4); fora daqui = "Thinking"
CHIP_TOOLS = {"Searching · 検索中": ("search", "news_query"),
              "Checking · 確認中": ("steam_game", "game_help"),
              "Working · 作業中": ("spotify_play", "spotify_pick", "spotify_control", "open_game",
                                  "close_game", "volume", "rgb", "hud", "screenshot")}
CHIP_TOOL_LABEL = {tool: lbl for lbl, tools in CHIP_TOOLS.items() for tool in tools}


def chip_label(snap: Snapshot) -> tuple[str, str, bool]:
    """(texto, cor, aceso) do chip: ouvindo/pensando/falando, senão jogando (Active) ou Standby.
    A fase vem de ``snap.chip`` (``turn_phase``, estável nas transições); sem ela, da expressão.
    No ``thinking``, ``snap.chip_tool`` troca o rótulo (``CHIP_TOOL_LABEL``), mesma cor/aceso."""
    state = snap.chip if snap.chip is not None else snap.magui_state
    lbl = CHIP_STATES.get(state)
    if state == "thinking" and snap.chip_tool is not None:
        lbl = CHIP_TOOL_LABEL.get(snap.chip_tool, lbl)
    if lbl is not None:
        return lbl, FOCUS, True
    if snap.gaming:
        return "Active · 稼働中", GPU, False
    return "Standby · 待機中", TEXT, False


def state_chip(p: QPainter, x: float, y: float, snap: Snapshot) -> QRectF:
    """Desenha o chip de estado em (x, y) (canto superior esquerdo); devolve o retângulo."""
    lbl, fg, lit = chip_label(snap)
    f_w = width(lbl.upper(), "cond", 18, 600, 0.04)
    chip = QRectF(x, y, f_w + 30, 35.6)
    if lit:  # aceso: fundo translúcido e borda na cor de foco
        bg = color(FOCUS)
        bg.setAlphaF(0.14)
        p.fillRect(chip, bg)
        p.setPen(QPen(color(FOCUS), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(chip.adjusted(1, 1, -1, -1))
    else:
        p.setPen(color(LINE_STRONG))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(chip.adjusted(0.5, 0.5, -0.5, -0.5))
    heading(p, chip.left() + 15, chip.top() + 26, lbl, px=18, color_=fg)
    return chip


def accent(snap: Snapshot) -> QColor:
    """Cor de acento: a do RGB com o LED ligado, senão a da Melchior."""
    return color(snap.led_rgb) if led_lit(snap) else color(CPU)


# ====================================================================== formatação


def num(v, fmt: str = "{:.0f}", suffix: str = "") -> str:
    if v is None:
        return NA
    try:
        return fmt.format(float(v)) + suffix
    except (TypeError, ValueError):
        return NA


def gb(txt: str | None) -> str:
    """"11.4/32G" → "11.4 / 32 GB"."""
    if not txt or txt.strip() in ("--", ""):
        return NA
    t = txt.strip()
    if t.endswith("G"):
        t = t[:-1].replace("/", " / ") + " GB"
    return t


def mmss(sec: float | None) -> str:
    if sec is None or sec < 0:
        return NA
    s = int(sec)
    return f"{s // 60}:{s % 60:02d}"


def rate(bps: float | None) -> str:
    from .data import fmt_rate
    return fmt_rate(bps)


JP_DAYS = ["月曜日", "火曜日", "水曜日", "木曜日", "金曜日", "土曜日", "日曜日"]  # weekday()
PT_DAYS = ["SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM"]
PT_MONTHS = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


# ====================================================================== texto


@lru_cache(maxsize=128)
def _metrics(key: str, px: float, weight: int | None, spacing: float) -> QFontMetricsF:
    return QFontMetricsF(fonts.font(key, px, weight, spacing))


def baseline(key: str, px: float, top: float, lh: float | None = None, weight: int | None = None) -> float:
    """Linha de base de um texto cuja caixa de linha CSS começa em `top` (line-height `lh` px)."""
    fm = _metrics(key, px, weight, 0.0)
    a, d = fm.ascent(), fm.descent()
    lh = a + d if lh is None else lh
    return top + (lh - (a + d)) / 2 + a


def text(p: QPainter, x: float, y: float, s: str, *, key: str = "mono", px: float = 12,
         color_=TEXT, weight: int | None = None, spacing: float = 0.0, align=L,
         max_w: float | None = None, upper: bool = False) -> QRectF:
    """`kit.text` com corte por reticências em `max_w`."""
    s = s.upper() if upper else s
    if max_w is not None:
        fm = _metrics(key, px, weight, spacing)
        if fm.horizontalAdvance(s) > max_w:
            s = fm.elidedText(s, Qt.TextElideMode.ElideRight, max_w)
    return kit.text(p, QPointF(x, y), s, key=key, px=px, color_=color_, weight=weight,
                    spacing=spacing, align=align)


def label(p: QPainter, x: float, y: float, s: str, *, px: float = 12, color_=TEXT_DIM, upper=True,
          align=L, max_w: float | None = None) -> QRectF:
    return text(p, x, y, s, key="mono", px=px, color_=color_, spacing=0.08, align=align,
                max_w=max_w, upper=upper)


def heading(p: QPainter, x: float, y: float, s: str, *, px: float = 22, color_=TEXT, align=L) -> QRectF:
    return kit.heading(p, QPointF(x, y), s, px=px, color_=color_, align=align)


def width(s: str, key: str = "mono", px: float = 12, weight: int | None = None,
          spacing: float = 0.0) -> float:
    w = _metrics(key, px, weight, spacing).horizontalAdvance(s)
    return w - px * spacing if spacing else w


def wrap_lines(s: str, w: float, *, key: str = "jp", px: float = 16, spacing: float = 0.0) -> list[str]:
    """Quebra ``s`` em linhas de até ``w`` (por palavra; palavra longa por caractere)."""
    fm = _metrics(key, px, None, spacing)
    words, lines = s.split(), []
    cur = ""
    for wd in words:  # quebra por palavra; palavra (ou frase CJK) longa quebra por caractere
        cand = f"{cur} {wd}" if cur else wd
        if fm.horizontalAdvance(cand) <= w:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = ""
        for ch in wd:
            if fm.horizontalAdvance(cur + ch) > w and cur:
                lines.append(cur)
                cur = ""
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def wrapped(p: QPainter, rect: QRectF, s: str, *, key: str = "jp", px: float = 16, color_=TEXT,
            spacing: float = 0.0, line_h: float | None = None, max_lines: int = 4) -> None:
    """Texto com quebra de linha (o Qt quebra também entre ideogramas) e reticências na última."""
    f = fonts.font(key, px, None, spacing)
    fm = _metrics(key, px, None, spacing)
    lh = line_h or fm.height()
    lines = wrap_lines(s, rect.width(), key=key, px=px, spacing=spacing)
    if len(lines) > max_lines:
        last = " ".join(lines[max_lines - 1:])
        lines = lines[:max_lines - 1] + [fm.elidedText(last + "…", Qt.TextElideMode.ElideRight, rect.width())]
    p.save()
    p.setFont(f)
    p.setPen(color(color_))
    a = fm.ascent()
    for i, ln in enumerate(lines):
        p.drawText(QPointF(rect.left(), rect.top() + (lh - fm.height()) / 2 + a + i * lh), ln)
    p.restore()


def human_tokens(n: int | None) -> str:
    """Tokens em forma curta: 950, 12,3 mil, 271 mi."""
    if n is None:
        return NA
    if n >= 10**8:
        return f"{n / 1e6:.0f} mi"
    if n >= 10**6:
        return f"{n / 1e6:.1f} mi".replace(".", ",")
    if n >= 1000:
        return f"{n / 1e3:.1f} mil".replace(".", ",")
    return str(n)


def dev_rect(r: QRectF, s: float) -> QRect:
    d = QRectF(r.left() * s, r.top() * s, r.width() * s, r.height() * s)
    return d.toAlignedRect().adjusted(-1, -1, 1, 1)


_COVERS: dict[tuple, QPixmap] = {}


def cover_scaled(pm: QPixmap | None, w: float, h: float, s: float) -> QPixmap | None:
    """Capa recortada para preencher w×h lógicos, em pixels do dispositivo (memorizada)."""
    if pm is None or pm.isNull():
        return None
    dw, dh = max(1, round(w * s)), max(1, round(h * s))
    key = (pm.cacheKey(), dw, dh)
    out = _COVERS.get(key)
    if out is None:
        sc = pm.scaled(dw, dh, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                       Qt.TransformationMode.SmoothTransformation)
        out = sc.copy((sc.width() - dw) // 2, (sc.height() - dh) // 2, dw, dh)
        out.setDevicePixelRatio(s)
        if len(_COVERS) > 8:
            _COVERS.clear()
        _COVERS[key] = out
    return out


def draw_cover(p: QPainter, r: QRectF, cover: QPixmap | None, s: float, ring: float, stroke: float,
               dot: float) -> None:
    """Moldura da capa: a capa real (com scanlines) ou o disco decorativo do canvas (sem dado)."""
    p.fillRect(r, color("#1a1823"))
    inner = r.adjusted(1, 1, -1, -1)
    pm = cover_scaled(cover, inner.width(), inner.height(), s)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if pm is not None:
        p.drawPixmap(inner, pm, QRectF())
        p.restore()
        kit.draw_scanlines(p, inner)
        p.save()
    else:
        c = r.center()
        p.setPen(QPen(color(BUTTON_LINE), stroke))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, ring, ring)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(alpha(WARN, round(0.7 * 255)))
        p.drawEllipse(c, dot, dot)
    p.restore()
    p.setPen(color(LINE_STRONG))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(r.adjusted(0.5, 0.5, -0.5, -0.5))


def led_dot(p: QPainter, c: QPointF, r: float, snap: Snapshot) -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    if led_lit(snap):
        rgb = color(snap.led_rgb)
        g = QRadialGradient(c, r * 2.2)
        g.setColorAt(0.0, alpha(rgb, 150))
        g.setColorAt(1.0, alpha(rgb, 0))
        p.setBrush(g)
        p.drawEllipse(c, r * 2.2, r * 2.2)
        p.setBrush(rgb)
    else:
        p.setBrush(color(LINE_STRONG))
    p.drawEllipse(c, r, r)
    p.restore()


# ====================================================================== termômetro (R13.7)

MOOD_LEVELS = 5  # 0 pega leve .. 4 pode zoar pesado


def mood_color(snap: Snapshot) -> QColor | None:
    """Cor do termômetro: 0 hot, 1 warn, 2 text-dim, 3–4 verde (ou a cor do LED ligado)."""
    m = snap.mood
    if m is None:
        return None
    m = max(0, min(MOOD_LEVELS - 1, int(m)))
    if m <= 1:
        return color(HOT if m == 0 else WARN)
    if m == 2:
        return color(TEXT_DIM)
    return color(snap.led_rgb) if led_lit(snap) else color(GPU)


def mood_key(snap: Snapshot) -> tuple:
    c = mood_color(snap)
    return (snap.mood, c.rgb() if c is not None else None)


def draw_mood(p: QPainter, r: QRectF, snap: Snapshot, *, legend: bool = True, bar_w: float = 8.0) -> None:
    """Termômetro vertical fino: `mood + 1` segmentos acesos de baixo pra cima. A quantidade de
    segmentos (e o número, com `legend`) carrega a informação, não só a cor (R23.7)."""
    col = mood_color(snap)
    lit = 0 if col is None else max(0, min(MOOD_LEVELS - 1, int(snap.mood))) + 1
    top, bottom = r.top(), r.bottom()
    cx = r.center().x()
    if legend:
        text(p, cx, top + 12, "気", key="jp", px=12, color_=TEXT_DIM, align=C)
        text(p, cx, bottom - 3, "–" if snap.mood is None else str(lit - 1), px=12,
             color_=TEXT if col is not None else TEXT_DIM, align=C)
        top, bottom = top + 20, bottom - 20
    gap = 3.0
    h = (bottom - top - gap * (MOOD_LEVELS - 1)) / MOOD_LEVELS
    off = color(SEG_OFF)
    for i in range(MOOD_LEVELS):  # i = 0 é o de baixo
        y = bottom - (i + 1) * h - i * gap
        p.fillRect(QRectF(cx - bar_w / 2, y, bar_w, h), col if i < lit else off)


# ====================================================================== medidor dela (acordo §6)

MOMENTO_NOME = {"conversa": "conversa", "alerta": "alerta", "jogando": "pilotando", "esperando": "esperando",
                "no_flow": "no flow", "trabalhando_junto": "trabalhando junto", "estudando": "estudando",
                "curtindo": "curtindo", "aturando": "aturando", "ouvindo": "ouvindo",
                "pedro_sumiu": "Pedro sumiu", "tedio": "tédio", "a_toa": "à toa"}
TIP_W, TIP_LINE, TIP_PAD = 250.0, 17.0, 8.0  # caixa das causas no hover
TIP_MAX = 11  # linhas no hover: placar + 3 pontos + ajustes + 3 causas + 3 expressões com ✗
TIP_X = 14.0  # coluna do ✗ ("isso foi sem sentido"), à direita da linha da expressão


def momento_nome(m: str | None) -> str:
    return "" if not m else MOMENTO_NOME.get(str(m), str(m).replace("_", " "))


def mood_dela_color(snap: Snapshot) -> QColor:
    return color(snap.mood_dela_cor) if snap.mood_dela_cor else accent(snap)


def mood_dela_key(snap: Snapshot) -> tuple:
    v = None if snap.mood_dela is None else round(max(-1.0, min(1.0, snap.mood_dela)), 2)
    return (v, mood_dela_color(snap).rgb(), snap.momento)


def draw_mood_dela(p: QPainter, r: QRectF, snap: Snapshot, *, px: float = 9, bar_w: float = 3.0) -> None:
    """Barra vertical do ânimo dela (−1 embaixo, 0 no meio, +1 no topo) na cor do fundo e, embaixo, o
    nome do momento escrito de lado. O comprimento da barra carrega o valor, não só a cor."""
    nome = momento_nome(snap.momento)
    name_h = tw(nome, "mono", px) + 8 if nome else 0.0
    top, bottom = r.top() + 2, r.bottom() - name_h - 2
    cx = r.center().x()
    p.fillRect(QRectF(cx - bar_w / 2, top, bar_w, bottom - top), color("#1d1b28"))
    mid = (top + bottom) / 2
    p.fillRect(QRectF(cx - bar_w, mid, 2 * bar_w, 1), color(TEXT_DIM))  # o zero
    if snap.mood_dela is not None:
        v = max(-1.0, min(1.0, snap.mood_dela))
        y = mid - v * (bottom - top) / 2
        col = mood_dela_color(snap)
        p.fillRect(QRectF(cx - bar_w / 2, min(y, mid), bar_w, abs(mid - y)), alpha(col, 170))
        p.fillRect(QRectF(cx - bar_w - 1, y - 0.5, 2 * bar_w + 2, 1.5), col)
    if nome:
        p.save()
        p.translate(cx, r.bottom() - 2)
        p.rotate(-90)
        text(p, 0, px * 0.35, nome, px=px, color_=TEXT_DIM, align=L)
        p.restore()


def _ha(seg: float) -> str:
    seg = max(0.0, float(seg))
    if seg < 60:
        return "agora"
    if seg < 3600:
        return f"há {int(seg // 60)} min"
    return f"há {int(seg // 3600)} h"


def causas_linhas(causas) -> list[str]:
    """As 3 últimas causas, a mais nova em cima: ``+0,30 Ado · há 2 min``."""
    out = []
    for texto, delta, ha in list(causas)[-3:][::-1]:
        out.append(f"{delta:+.2f}".replace(".", ",") + f" {texto} · {_ha(ha)}")
    return out


def tip_linhas(snap: Snapshot) -> list[tuple[str, int | None]]:
    """Linhas do hover do medidor, de cima para baixo: placar e os 3 últimos pontos, "ajustes: N",
    as 3 causas do ânimo e as 3 últimas expressões (a mais nova em cima). O 2º item é o índice da
    expressão em ``snap.expressoes`` (a linha tem ✗) ou None."""
    out: list[tuple[str, int | None]] = []
    if snap.placar:
        out += [(snap.placar, None)] + [(str(u), None) for u in list(snap.placar_ultimos)[-3:]]
    if snap.ajustes is not None:
        out.append((f"ajustes: {snap.ajustes}", None))
    out += [(ln, None) for ln in causas_linhas(snap.causas)]
    n = len(snap.expressoes)
    for i in range(n - 1, max(-1, n - 4), -1):
        texto, ha = snap.expressoes[i]
        out.append((f"{texto} · {_ha(ha)}", i))
    return out or [("sem causa ainda", None)]


def tip_rect(anchor: QRectF, n: int = TIP_MAX) -> QRectF:
    """Caixa do hover à esquerda do medidor (à direita, se não couber), rente ao pé dele."""
    h = 2 * TIP_PAD + max(1, n) * TIP_LINE
    x = anchor.left() - 8 - TIP_W
    if x < 0:
        x = anchor.right() + 8
    return QRectF(x, max(0.0, anchor.bottom() - h), TIP_W, h)


def tip_x_rects(box: QRectF, snap: Snapshot) -> list[tuple[QRectF, int]]:
    """Caixas clicáveis do ✗ (espaço de pintura do hover) com o índice da expressão em ``snap``."""
    x = box.right() - TIP_PAD - TIP_X
    return [(QRectF(x, box.top() + TIP_PAD + k * TIP_LINE, TIP_X, TIP_LINE), i)
            for k, (_, i) in enumerate(tip_linhas(snap)) if i is not None]


def draw_tip(p: QPainter, box: QRectF, snap: Snapshot) -> None:
    p.fillRect(box, alpha(color(M_PANEL), 235))
    p.setPen(color(LINE_STRONG))
    p.drawRect(box.adjusted(0.5, 0.5, -0.5, -0.5))
    for k, (ln, i) in enumerate(tip_linhas(snap)):
        y = box.top() + TIP_PAD + (k + 0.75) * TIP_LINE
        text(p, box.left() + TIP_PAD, y, ln, px=11, color_=TEXT,
             max_w=box.width() - 2 * TIP_PAD - (TIP_X + 4 if i is not None else 0))
        if i is not None:
            text(p, box.right() - TIP_PAD - TIP_X / 2, y, "✗", px=11, color_=M_LILAC, align=C)


def draw_causas(p: QPainter, box: QRectF, causas) -> None:
    linhas = causas_linhas(causas) or ["sem causa ainda"]
    p.fillRect(box, alpha(color(M_PANEL), 235))
    p.setPen(color(LINE_STRONG))
    p.drawRect(box.adjusted(0.5, 0.5, -0.5, -0.5))
    for i, ln in enumerate(linhas):
        text(p, box.left() + TIP_PAD, box.top() + TIP_PAD + (i + 0.75) * TIP_LINE, ln, px=11, color_=TEXT,
             max_w=box.width() - 2 * TIP_PAD)


# ====================================================================== base


class Screen:
    """Base das duas telas: cache da camada estática, grupos com chave e retângulo, mascote."""

    MASCOT_RECT = QRectF()
    SCENE_KIND = "main"

    def __init__(self, mascot: Mascot | None = None, anim: scene.SceneAnimator | None = None):
        self.mascot = mascot or Mascot("sleeping")
        self.anim = anim or scene.SceneAnimator(self.SCENE_KIND)
        self.sky = sky.NIGHT
        # camada estática: (tamanho + céu, {variante: pixmap}); a variante é da tela e trocar de
        # variante não invalida as outras
        self._static: tuple[tuple, dict[tuple, QPixmap]] | None = None
        self._keys: dict[str, tuple] = {}
        self._snap: Snapshot | None = None
        self.hover: str | None = None  # área sob o ponteiro (``hover_rects``), ex.: "mood"
        self.learning = LR.Realce()  # (2026-12-06) o LEARNING do rodapé: o hover e o tcham do clique
        self._learning_sujos: list[QRect] = []  # os do último ``_learning_tick``

    def hover_rects(self) -> dict[str, QRectF]:
        """Áreas com hover: o medidor mostra as 3 últimas causas (acordo §6); o LEARNING do rodapé acende."""
        mood = self.groups().get("mood")
        out = {"mood": mood[0]} if mood else {}
        r = self.learning_rect()
        if r is not None:
            out[LR.ALVO] = r
        return out

    def learning_rect(self) -> QRectF | None:
        """(2026-12-06) O LEARNING do rodapé (base 1920), o alvo ``learning_rodape``; None = sem ele."""
        return None

    def learning_apertado(self, mono: float) -> None:
        """O clique no LEARNING do rodapé: o tcham (quem pede o ``lm_mode`` é o HUD)."""
        self.learning.apertar(mono)

    def _learning_tick(self, mono: float, size: QSize) -> tuple[list[QRect], float]:
        """O hover e o tcham do LEARNING do rodapé: (o retângulo dele, se mudou; o próximo prazo). Com jogo
        aberto o hover acende direto."""
        r = self.learning_rect()
        if r is None:
            return [], math.inf
        quieto = self._snap is not None and self._snap.gaming
        sujo, prazo = self.learning.tick(mono, quieto)
        self._learning_sujos = [dev_rect(r, self.scale(size))] if sujo else []
        return self._learning_sujos, prazo

    TIP_F = 1.0  # escala do espaço de pintura do hover para a base 1920 (a principal pinta em F)

    def tip_anchor(self) -> QRectF | None:
        """Medidor no espaço de pintura do hover (None = tela sem hover)."""
        return None

    def tip_box(self, snap: Snapshot | None) -> QRectF | None:
        a = self.tip_anchor()
        return None if a is None or snap is None else tip_rect(a, len(tip_linhas(snap)))

    def _tip_base(self, r: QRectF) -> QRectF:
        f = self.TIP_F
        return QRectF(r.x() * f, r.y() * f, r.width() * f, r.height() * f)

    def hover_test(self, pos: QPoint | QPointF, size: QSize) -> str | None:
        """Área em hover; com o hover aberto, a caixa dele também conta (o ponteiro vai até o ✗)."""
        s = self.scale(size)
        pt = QPointF(pos.x() / s, pos.y() / s)
        hit = next((n for n, r in self.hover_rects().items() if r.contains(pt)), None)
        if hit is None and self.hover == "mood":
            box = self.tip_box(self._snap)
            if box is not None and self._tip_base(box).contains(pt):
                hit = "mood"
        return hit

    def tip_hit(self, pos: QPoint | QPointF, size: QSize) -> int | None:
        """Índice da expressão (em ``snap.expressoes``) cujo ✗ está sob ``pos``, com o hover aberto."""
        snap = self._snap
        if snap is None or not self.tip_key(snap)[0]:
            return None
        s = self.scale(size)
        pt = QPointF(pos.x() / s, pos.y() / s)
        return next((i for r, i in tip_x_rects(self.tip_box(snap), snap)
                     if self._tip_base(r).contains(pt)), None)

    def _g_mood_tip(self, p, snap, now, s):
        if self.tip_key(snap)[0]:
            draw_tip(p, self.tip_box(snap), snap)

    def set_hover(self, name: str | None) -> bool:
        """Muda a área em hover; True se mudou (quem chama pede repintura pelo ``dirty_regions`` e o
        ``scene_tick`` anda a rampa do LEARNING do rodapé)."""
        changed = name != self.hover
        self.hover = name
        self.learning.hover(name == LR.ALVO)
        return changed

    def tip_key(self, snap: Snapshot) -> tuple:
        on = self.hover == "mood" and snap.mood_dela is not None
        return (on, tuple(tip_linhas(snap)) if on else ())

    # -- a implementar
    def groups(self) -> dict[str, list[QRectF]]:
        raise NotImplementedError

    def group_key(self, name: str, snap: Snapshot, now: datetime) -> tuple:
        raise NotImplementedError

    def draw_group(self, name: str, p: QPainter, snap: Snapshot, now: datetime, s: float) -> None:
        raise NotImplementedError

    def draw_static(self, p: QPainter, s: float) -> None:
        raise NotImplementedError

    def paint_scene(self, p: QPainter, snap: Snapshot, mono: float, s: float) -> None:
        """Camada animada do cenário (painter na grade lógica, recortado à região)."""
        raise NotImplementedError

    def scene_rects(self) -> list[QRectF]:
        raise NotImplementedError

    def static_variant(self) -> tuple:
        """Variante da camada estática (as duas ficam em cache: alternar não refaz o fundo)."""
        return ()

    def static_hora(self) -> tuple:
        """O que, na hora do dia, muda a camada estática (a chave dela)."""
        return self.sky.key

    def set_time(self, now: datetime) -> None:
        """Dia e noite: paleta do céu para ``now`` (o fundo em cache muda junto, a cada 5 min).
        Chamado a cada pintura: só recalcula quando muda o degrau de ``sky.STEP_MIN`` minutos."""
        degrau = (now.hour * 60 + now.minute) // sky.STEP_MIN
        if getattr(self, "_sky_degrau", None) == degrau:
            return
        self._sky_degrau = degrau
        self.sky = sky.sky_at(now)
        self.anim.set_sky(self.sky)

    # -- comum
    @staticmethod
    def scale(size: QSize) -> float:
        return size.width() / W

    def sync(self, snap: Snapshot) -> None:
        """Repassa o estado da Magui ao mascote (expressão e boca)."""
        try:
            self.mascot.set_expression(snap.magui_state)
        except ValueError:
            self.mascot.set_expression("sleeping")
        self.mascot.set_level(snap.mouth_level)

    def static_pixmap(self, size: QSize) -> QPixmap:
        key = (size.width(), size.height(), self.static_hora())
        if self._static is None or self._static[0] != key:
            self._static = (key, {})
            self._keys.clear()
        var = self.static_variant()
        pm = self._static[1].get(var)
        if pm is None:
            s = self.scale(size)
            pm = QPixmap(size)
            pm.fill(color(BG))
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            p.scale(s, s)
            self.draw_static(p, s)
            p.end()
            self._static[1][var] = pm
        return pm

    def paint(self, p: QPainter, size: QSize, snap: Snapshot, now: datetime | None = None,
              mono: float | None = None, region: QRect | None = None) -> None:
        """Desenha a tela (painter sem transformação, em pixels do dispositivo). `region`: só essa
        área (o fundo sai do cache e só os grupos que a tocam são redesenhados)."""
        now = now or datetime.now()
        mono = time.monotonic() if mono is None else mono
        self.set_time(now)
        s = self.scale(size)
        full = QRect(0, 0, size.width(), size.height())
        dev = full if region is None else region.intersected(full)
        static = self.static_pixmap(size)
        self.sync(snap)
        self._snap = snap
        p.save()
        p.setClipRect(dev)
        p.drawPixmap(dev, static, dev)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.scale(s, s)
        for name, rects in self.groups().items():
            drs = [dev_rect(r, s) for r in rects]
            if not any(dev.intersects(d) for d in drs):
                continue
            if name == "mascot":
                self.mascot.paint(p, self.MASCOT_RECT, accent(snap), mono)
            elif name == "scene":
                self.paint_scene(p, snap, mono, s)
            else:
                self.draw_group(name, p, snap, now, s)
            if all(dev.contains(d.intersected(full)) for d in drs):
                self._keys[name] = self.group_key(name, snap, now)
        p.restore()

    def dirty_regions(self, snap: Snapshot, now: datetime | None = None,
                      size: QSize | None = None) -> list[QRect]:
        """Retângulos (dispositivo) cujos dados mudaram desde o último `paint`. Vazio = nada a fazer."""
        now = now or datetime.now()
        size = size or QSize(round(W), round(H))
        s = self.scale(size)
        self.set_time(now)
        if self._static is None or self._static[0] != (size.width(), size.height(), self.static_hora()):
            return [QRect(0, 0, size.width(), size.height())]
        out = []
        for name, rects in self.groups().items():
            if self._keys.get(name) != self.group_key(name, snap, now):
                out += [dev_rect(r, s) for r in rects]
        return out

    def group_rects(self, name: str, size: QSize | None = None) -> list[QRect]:
        """Retângulos (dispositivo) do grupo ``name``: para invalidar só ele (ex.: a legenda)."""
        s = self.scale(size or QSize(round(W), round(H)))
        return [dev_rect(r, s) for r in self.groups().get(name, ())]

    def mascot_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[QRect | None, float]:
        """Avança o mascote; (retângulo a redesenhar ou None, próximo prazo em monotonic)."""
        size = size or QSize(round(W), round(H))
        redraw, nxt = self.mascot.tick(mono)
        # só a área do rosto (sem a faixa do humor ao lado: ela não muda a cada quadro)
        rect = getattr(self, "MASCOT_DIRTY", None) or self.MASCOT_RECT
        return (dev_rect(rect, self.scale(size)) if redraw else None), nxt

    def scene_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[list[QRect], float]:
        """Avança o cenário animado (fios, janelas, névoa, pássaro); (retângulos a redesenhar,
        próximo prazo em monotonic)."""
        size = size or QSize(round(W), round(H))
        moved, nxt = self.anim.tick(mono)
        if not moved:
            return [], nxt
        s = self.scale(size)
        full = QRect(0, 0, size.width(), size.height())
        return [dev_rect(r, s).intersected(full) for r in self.scene_rects()], nxt

    def hit_rects(self, snap: Snapshot | None = None) -> dict[str, QRectF]:
        return {}

    def hit_test(self, pos: QPoint | QPointF, size: QSize) -> str | None:
        """Área clicável sob `pos` (pixels do dispositivo) ou None."""
        s = self.scale(size)
        pt = QPointF(pos.x() / s, pos.y() / s)
        for name, r in self.hit_rects(self._snap).items():
            if r.contains(pt):
                return name
        return None


# ====================================================================== geometria do painel (nova UI pixel)
#
# Fonte da verdade: o mockup "pixel edition" do Pedro (2026-11-09, 1672×941, a mesma grade do mockup
# de 2026-10-08), medido em docs/design/nova-ui/PIXEL.md. Tudo aqui é medido em coordenadas do
# mockup e convertido para a base 1920 pelo fator F (o painter desenha os cards com
# ``p.scale(F, F)``). Caixas de clique e de repintura (base 1920) vêm de ``mq`` (0,5 px).
# As caixas dos cards são as externas, com a moldura de 2 px por dentro.

MOCK_W, MOCK_H = 1672.0, 941.0
F = W / MOCK_W  # 1,14833


def _h(v: float) -> float:
    return round(v * F * 2) / 2


def mq(x: float, y: float, w: float, h: float) -> QRectF:
    """Caixa do mockup (x, y, w, h) → base 1920, arredondada a 0,5 px."""
    return QRectF(_h(x), _h(y), _h(x + w) - _h(x), _h(y + h) - _h(y))


# paleta do mockup (nomes antigos mantidos para quem importa; valores da nova UI)
M_BG = PX_BG
M_PANEL = PX_PANEL
M_LINE = PX_BORDER
M_RULE = PX_RULE
M_TEXT = PX_TEXT2
M_TEXT2 = PX_TEXT2
M_BRIGHT = PX_TEXT
M_DIM = PX_DIM
M_LILAC = "#b49af0"  # cursor da fala, ✗ do hover, chip falando
M_GREEN = PX_GREEN
M_SPARK = PX_DIM
M_OFF = "#2c1b4a"  # barra apagada
M_DARK = "#4a3a6e"  # LED/LEARNING apagados, borda do chip parado
M_OK_LINE = "#3a2a5e"
LH = {"mono": 1.32, "cond": 1.2, "jp": 1.448, "mincho": 1.448}  # line-height "normal" (em)

# caixas do mockup (x, y, w, h), externas
B_MAGI = (16, 132, 469, 348)
B_ACT = (16, 495, 462, 198)
B_NET = (16, 703, 462, 163)
B_HIST = (491, 645, 546, 225)
B_SPEC = (1052, 646, 351, 247)
B_NP = (1360, 132, 296, 247)
B_RADIO = (1360, 390, 296, 215)
MAGI = mq(*B_MAGI)
CARD_ACT = mq(*B_ACT)
CARD_NET = mq(*B_NET)
HIST = mq(*B_HIST)
SPEC = mq(*B_SPEC)
NP = mq(*B_NP)
RADIO = mq(*B_RADIO)
CARDS = {"magi": MAGI, "activity": CARD_ACT, "network": CARD_NET, "history": HIST, "spec": SPEC,
         "player": NP, "radio": RADIO}
TOP_RULE_Y, FOOT_RULE_Y = 101.0, 900.0  # regras do topo (2 px) e do rodapé (3 px), mockup

# palco (o centro e o canto de baixo à direita; os cards vão por cima) e a Condessa nele
PALCO = palco.PALCO
B_ATOR = palco.B_ATOR
MASCOT_MAIN = palco.ATOR_AREA  # o espaço dela no palco (clique = push-to-talk); 272×272 do retrato
# área livre do palco entre as colunas, acima do LOAD HISTORY/UNIT SPEC: o painel de detalhes por
# processo cobre esta área (como cobria o "cam 01")
SCENE = mq(500, 125, 845, 505)
CAM = SCENE  # nome antigo

# topo
B_LOGO = (25.0, 14.0, 22 * 3.35, 21 * 3.35)  # gato 22×21 células
B_FRASE = (608, 19, 442, 78)
B_LEARN = (1074, 19, 244, 68)
LEARN_BTN = mq(*B_LEARN)
LEARN_W = LEARN_BTN.width()
B_CLOCK = (1340, 22, 322, 66)  # data + relógio
HEADER_CLOCK = mq(*B_CLOCK)
LOGO_PATH = palco.IMAGES / "gato-logo.png"
GATO_RODAPE_PATH = palco.IMAGES / "gato-rodape.png"
B_GATO_RODAPE = (25.5, 895.5, 14 * 2.85, 13 * 2.85)

# MAGI SYSTEM: botão LED + três unidades
B_LED = (332.0, 143.0, 137.0, 33.0)
LED_BTN = mq(*B_LED)
LED_W = B_LED[2]
U_BOXES = [(33.0, y, 436.0, 84.0) for y in (191.0, 287.0, 381.0)]
UNITS = [mq(*b) for b in U_BOXES]
UNIT_NAMES = (("MELCHIOR", "CPU"), ("BALTHASAR", "GPU"), ("CASPER", "MEMORY"))
UNIT_KEYS = ("cpu", "gpu", "ram")
UNIT_BAR_COLOR = (PX_LILAC, PX_GREEN, "#e4c6f8")
UNIT_SUB_COLOR = (PX_DIM2, PX_DIM2, "#9388d4")
UNIT_ACCENT = ("#b75df5", PX_GREEN, PX_BLUE)
SEG_X, SEG_W, SEG_GAP = 253.0, 4.5, 1.5  # barras de segmentos (coordenadas do mockup)
BARS = 11
BAR_AREA = BARS * (SEG_W + SEG_GAP) - SEG_GAP
CLOCK_MAX_MHZ = 5000.0  # escala da barra do clock (5 GHz = cheia)
ROW_DY = (29.0, 48.5, 68.0)  # linhas de base das 3 linhas da unidade (a partir do topo dela)

# SYSTEM ACTIVITY (corpo) e NETWORK (corpo)
ACT_BODY = (30.0, 538.0, 432.0, 150.0)
ACT_SELF_X = 284.0  # coluna "MAGI 自己 · USO PRÓPRIO"
SELF_ROWS_Y = (583.0, 611.0, 638.5, 666.0)  # centros das 4 linhas
NET_BODY = (30.0, 738.0, 432.0, 122.0)

# balão de fala no palco (o que era o card CONDESSA): "◆ Condessa", chip, fala, medidor de humor
B_BALAO = palco.B_BALAO
BALAO = palco.BALAO
TALK = BALAO
TALK_PX, TALK_LH = 15, 23.0  # mono 15, linhas a cada 23 (mockup)
TALK_TEXT = (656.0, 225.5, 238.0, 2 * TALK_LH)  # x, topo da 1ª linha, largura, altura
CAPTION_VISIBLE = 2
CAPTION_LH = TALK_LH * F
CAPTION_RECT = mq(TALK_TEXT[0], TALK_TEXT[1], TALK_TEXT[2], CAPTION_VISIBLE * TALK_LH)
TALK_PROMPT = ""  # sem "›": o balão já diz quem fala
B_CHIP = (797.0, 198.0, 110.0, 18.0)  # canto direito do cabeçalho do balão (largura máxima)
CHIP_RECT = mq(*B_CHIP)
CHIP_TOP = CHIP_RECT.top()
B_GAUGE = (630.0, 222.0, 12.0, 56.0)  # régua do humor, sob o ◆ do balão
MOOD_MAIN = mq(*B_GAUGE)
_TIP = tip_rect(QRectF(*B_GAUGE))
TIP_MAIN = mq(_TIP.x(), _TIP.y(), _TIP.width(), _TIP.height())
# cartão LAST SESSION (LM4.6, P13) e código de pareamento: por cima do topo do UNIT SPEC
SUMMARY_PX = 11
B_SUMMARY = (B_SPEC[0], B_SPEC[1], B_SPEC[2], lsum.card_height(SUMMARY_PX))
SUMMARY_RECT = mq(*B_SUMMARY)

# NOW PLAYING
B_COVER = (1381.0, 187.0, 87.0, 88.0)
COVER = mq(*B_COVER)
B_BTNS = {k: (1380.0 + i * 46.5, 327.0, 37.0, 35.0) for i, k in enumerate(("prev", "playpause", "next"))}
BTNS = {k: mq(*b) for k, b in B_BTNS.items()}
NP_PROG_Y = 294.0
EQ_N = 16  # blocos do medidor do player
EQ_LIT = range(3, 13)  # acesos (rosa) tocando; os das pontas ficam lilás apagado

# RÁDIO AYANAMI
B_REI = (1511.0, 421.0, 126.0, 128.0)
REI_PATH = palco.IMAGES / "rei.png"
RADIO_LINES = 2  # manchetes à vista (as duas mais novas, uma linha cada)
RADIO_LIST_TOP = 545.0
RADIO_ITEM_H = 22.0

PROJECT_CWD = str(Path(__file__).resolve().parents[2])  # repositório da MAGI (GitStatus)

LIVE = mq(1540, 404, 100, 20)
FOOTER = mq(420, 908, 960, 22)
FOOT_Y = 925.0  # linha de base do rodapé
FOOT_LEFT = "MULTI AGENT GUIDANCE INTERFACE"
FOOT_RIGHT = "META+M · CONDESSA · PIXEL EDITION"
FOOT_COR, FOOT_ACESO = "#a776af", "#f6e6ff"  # o rodapé da direita; o LEARNING com o ponteiro em cima


# ====================================================================== texto (coordenadas do mockup)


MONO_W = 500  # o mono do mockup é mais encorpado que o 400 do canvas antigo


def _fs(key: str, px: float, weight: int | None, ls: float) -> tuple[QFont, int]:
    """Fonte e fator: tamanho fracionário (10,5 px) vira fonte 2× desenhada com o painter a ½."""
    if key == "mono" and weight is None:
        weight = MONO_W
    k = 1 if float(px).is_integer() else 2
    return fonts.font(key, px * k, weight, ls), k


@lru_cache(maxsize=512)
def _fm(key: str, px: float, weight: int | None, ls: float) -> tuple[QFontMetricsF, int]:
    f, k = _fs(key, px, weight, ls)
    return QFontMetricsF(f), k


def tw(s: str, key: str = "mono", px: float = 11, weight: int | None = None, ls: float = 0.0) -> float:
    """Largura do texto (com o letter-spacing do último glifo, como no CSS)."""
    fm, k = _fm(key, px, weight, ls)
    return fm.horizontalAdvance(s) / k


def asc(key: str, px: float, weight: int | None = None) -> float:
    fm, k = _fm(key, px, weight, 0.0)
    return fm.ascent() / k


def dsc(key: str, px: float, weight: int | None = None) -> float:
    fm, k = _fm(key, px, weight, 0.0)
    return fm.descent() / k


def mid(cy: float, key: str, px: float, weight: int | None = None) -> float:
    """Linha de base de um texto (line-height normal) centrado verticalmente em ``cy``."""
    a, d = asc(key, px, weight), dsc(key, px, weight)
    return cy - (a + d) / 2 + a


def top_base(top: float, key: str, px: float, lh: float | None = None, weight: int | None = None) -> float:
    """Linha de base de uma caixa de linha que começa em ``top`` (``lh`` px; None = normal)."""
    a, d = asc(key, px, weight), dsc(key, px, weight)
    lh = a + d if lh is None else lh
    return top + (lh - (a + d)) / 2 + a


def elide(s: str, max_w: float, key: str = "mono", px: float = 11, weight: int | None = None,
          ls: float = 0.0) -> str:
    if tw(s, key, px, weight, ls) <= max_w:
        return s
    fm, k = _fm(key, px, weight, ls)
    return fm.elidedText(s, Qt.TextElideMode.ElideRight, max_w * k)


def tx(p: QPainter, x: float, y: float, s: str, *, key: str = "mono", px: float = 11, c=M_TEXT,
       weight: int | None = None, ls: float = 0.0, align=L, max_w: float | None = None) -> float:
    """Texto com a linha de base em ``y`` (coordenadas do mockup); devolve a largura."""
    if max_w is not None:
        s = elide(s, max_w, key, px, weight, ls)
    w = tw(s, key, px, weight, ls)
    if align & R:
        x -= w
    elif align & C:
        x -= w / 2
    f, k = _fs(key, px, weight, ls)
    p.save()
    p.setFont(f)
    p.setPen(color(c))
    if k == 1:
        p.drawText(QPointF(x, y), s)
    else:
        p.translate(x, y)
        p.scale(1 / k, 1 / k)
        p.drawText(QPointF(0, 0), s)
    p.restore()
    return w


TITLE_PX = 21.5


def title(p: QPainter, x: float, y: float, s: str, jp: str | None = None, *, px: float = TITLE_PX,
          jp_px: float = 10, ls: float = 0.0, gap: float = 8, gem=PX_GOLD) -> float:
    """Título de card: Barlow Condensed 600, o losango dourado e o japonês pequeno, mesma linha de
    base. ``gem=None`` = sem losango."""
    w = tx(p, x, y, s, key="cond", px=px, weight=600, ls=ls, c=PX_TEXT)
    if gem is not None:
        kit.losango(p, x + w + gap + 4.5, y - px * 0.33, 9, gem)
        w += gap + 9
    if jp:
        w += gap + tx(p, x + w + gap, y - 1, jp, key="jp", px=jp_px, c=PX_DIM)
    return w


def box(p: QPainter, r: QRectF, bg=None, border=None, lw: float = 1.0) -> None:
    """Retângulo do mockup: fundo e borda de ``lw`` por dentro (box-sizing: border-box)."""
    if bg is not None:
        p.fillRect(r, color(bg))
    if border is not None:
        b = color(border)
        p.fillRect(QRectF(r.left(), r.top(), r.width(), lw), b)
        p.fillRect(QRectF(r.left(), r.bottom() - lw, r.width(), lw), b)
        p.fillRect(QRectF(r.left(), r.top(), lw, r.height()), b)
        p.fillRect(QRectF(r.right() - lw, r.top(), lw, r.height()), b)


def card(p: QPainter, b: tuple, bg=PX_PANEL, border=PX_BORDER) -> None:
    """Card da nova UI: moldura lilás de 2 px com cantos chanfrados e contorno escuro por fora."""
    kit.moldura(p, QRectF(*b), fill=bg, border=border, shadow=PX_SHADOW)


def dot(p: QPainter, cx: float, cy: float, d: float, c, *, ring: bool = False) -> None:
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    if ring:
        p.setPen(QPen(color(c), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), d / 2 - 0.75, d / 2 - 0.75)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color(c))
        p.drawEllipse(QPointF(cx, cy), d / 2, d / 2)
    p.restore()


def polyline(p: QPainter, pts, c, w: float) -> None:
    path = QPainterPath(QPointF(*pts[0]))
    for pt in pts[1:]:
        path.lineTo(QPointF(*pt))
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color(c), w)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.restore()


def spark(p: QPainter, r: QRectF, vals, c, w: float, *, vmin: float | None = None,
          vmax: float | None = None, n: int = 60) -> None:
    vals = [v for v in vals]
    nums = [v for v in vals if v is not None]
    if len(nums) < 2:
        return
    lo = min(nums) if vmin is None else vmin
    hi = max(nums) if vmax is None else vmax
    if hi <= lo:
        hi = lo + 1.0
    kit.sparkline(p, r, vals, c, w, vmin=lo, vmax=hi, n=max(n, len(vals)))


@lru_cache(maxsize=1)
def rei_pixmap() -> QPixmap | None:
    pm = QPixmap(str(REI_PATH))
    return None if pm.isNull() else pm


REI_TINTA = (0xb4, 0x8c, 0xf0)  # o traço da Rei no mockup: lilás forte


@lru_cache(maxsize=1)
def rei_tingida() -> QPixmap | None:
    """A Rei (desenho escuro, traço até ~#50566f) levada ao lilás do mockup: o brilho de cada pixel
    acima do fundo do desenho, normalizado pelo mais claro, vira a intensidade do lilás (é desenhada
    com Lighten, então o fundo some no card)."""
    pm = rei_pixmap()
    if pm is None:
        return None
    img = pm.toImage().convertToFormat(QImage.Format.Format_RGB32)
    w, h = img.width(), img.height()
    lum = [[max(QColor(img.pixel(x, y)).getRgb()[:3]) for x in range(w)] for y in range(h)]
    top = max(1, max(max(r) for r in lum))
    piso = sorted(v for r in lum for v in r)[len(lum) * w // 2]  # o fundo do desenho (mediana) vira 0
    for y in range(h):
        for x in range(w):
            k = min(1.0, (max(0, lum[y][x] - piso) / max(1, top - piso)) ** 0.8 * 1.15)
            img.setPixel(x, y, QColor(*(round(c * k) for c in REI_TINTA)).rgb())
    return QPixmap.fromImage(img)


@lru_cache(maxsize=4)
def pixel_pixmap(path: str) -> QPixmap | None:
    pm = QPixmap(path)
    return None if pm.isNull() else pm


# ====================================================================== formatação dos cards


def mb(v: float | None) -> str:
    """MB → "610M" / "1.2G" (arredondado a 10 MB, para o número não piscar à toa)."""
    if v is None:
        return NA
    if v >= 1000:
        return f"{v / 1024:.1f}G"
    return f"{round(v, -1):.0f}M"


def total_gb(txt: str | None) -> float | None:
    """"11.4/32G" → 32.0 (o total do sensor, para as barras do uso próprio)."""
    try:
        return float((txt or "").rstrip("G").split("/")[1])
    except (IndexError, ValueError):
        return None


def self_rows(snap: Snapshot) -> list[tuple[str, str, float]] | None:
    """Linhas "MAGI 自己 · USO PRÓPRIO": [(rótulo, valor, % da máquina)] já arredondados (é também
    a chave do grupo) ou None sem dado. CPU em % do total de núcleos (a barra é relativa à máquina)."""
    u = snap.self_usage
    if u is None:
        return None
    cpu = getattr(u, "cpu_total", None)
    ram_t, vram_t = total_gb(snap.ram_txt), total_gb(snap.vram_txt)
    ram_pct = 100 * u.ram_mb / 1024 / ram_t if ram_t else 0.0
    vram_pct = 100 * u.vram_mb / 1024 / vram_t if vram_t else 0.0
    return [("CPU", num(cpu, suffix="%"), round(cpu or 0.0)),
            ("GPU", num(u.gpu, suffix="%"), round(u.gpu or 0.0)),
            ("RAM", mb(u.ram_mb), round(ram_pct, 1)), ("VRAM", mb(u.vram_mb), round(vram_pct, 1))]


def self_line(snap: Snapshot) -> list[tuple[str, str]] | None:
    """[(rótulo, valor)] do uso próprio (compatível com a linha antiga do MAGI SYSTEM)."""
    rows = self_rows(snap)
    return None if rows is None else [(k.lower(), v) for k, v, _ in rows]


def unit_rows(snap: Snapshot) -> list[list[tuple[str, float | None, int | None, str]]]:
    """As três unidades 3×3: [(rótulo, % da barra, índice do alerta, valor)]."""
    def pct(a, b):
        return None if a is None or not b else 100.0 * a / b

    mhz = snap.cpu_mhz
    swap = NA if snap.swap_total_gb is None else \
        f"{snap.swap_used_gb or 0:.1f}/{snap.swap_total_gb:.0f}G"
    warn = round(BARS * 0.75)
    return [
        [("負荷 load", snap.cpu, None, num(snap.cpu, suffix="%")),
         ("温度 temp", snap.cpu_temp, warn, num(snap.cpu_temp, suffix="°C")),
         ("周波 clock", pct(mhz, CLOCK_MAX_MHZ), None,
          num(None if mhz is None else mhz / 1000, "{:.1f}", "GHz"))],
        [("負荷 load", snap.gpu, None, num(snap.gpu, suffix="%")),
         ("温度 temp", snap.gpu_temp, warn, num(snap.gpu_temp, suffix="°C")),
         ("映像 vram", snap.vram, None, (snap.vram_txt or NA).replace("--", NA))],
        [("主記 ram", snap.ram, None, snap.ram_txt or NA),
         ("交換 swap", pct(snap.swap_used_gb, snap.swap_total_gb), None, swap),
         ("記憶 disk", snap.disk_pct, None, num(snap.disk_pct, suffix="%"))],
    ]


def is_speaking(snap: Snapshot) -> bool:
    return (snap.chip if snap.chip is not None else snap.magui_state) == "speaking"


def main_chip(snap: Snapshot) -> tuple[str, str, str, bool]:
    """(rótulo, japonês, cor, aceso) do chip do balão: falando em lilás, ouvindo/pensando na cor de
    foco, parada em branco com borda apagada."""
    lbl, fg, lit = chip_label(snap)
    en, _, jp = lbl.partition(" · ")
    if is_speaking(snap):
        fg = M_LILAC
    elif not lit:
        fg = GPU if snap.gaming else M_BRIGHT
    return f"{en.upper()} ·", jp, fg, lit


# ====================================================================== desenhos pequenos


def draw_learning_btn(p: QPainter, x: float, y: float, *, px: float = 12, color_=TEXT) -> float:
    """``[ LEARNING // 学習 ]`` com a linha de base em ``y`` (tela de espera, LM1.7); devolve a
    largura. Só texto: os colchetes fazem o papel da borda, como o rodapé."""
    x0 = x
    for t, jp in (("[ learning // ", False), ("学習", True), (" ]", False)):
        if jp:
            x += text(p, x, y, t, key="jp", px=px, color_=color_).width()
        else:
            x += label(p, x, y, t, px=px, color_=color_).width()
    return x - x0


def _livro(p: QPainter, x: float, y: float, c) -> None:
    """Ícone do livro aberto do botão LEARNING (31×26 no mockup), em traços de pixel."""
    col = color(c)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    for rx, ry, rw, rh in ((0, 4, 2, 20), (29, 4, 2, 20), (2, 22, 12, 2), (17, 22, 12, 2), (14, 24, 3, 2),
                           (2, 2, 4, 2), (6, 0, 7, 2), (13, 2, 2, 20), (16, 2, 2, 20), (18, 0, 7, 2),
                           (25, 2, 4, 2), (5, 7, 6, 2), (5, 12, 6, 2), (20, 7, 6, 2), (20, 12, 6, 2)):
        p.fillRect(QRectF(x + rx, y + ry, rw, rh), col)
    p.restore()


def draw_learning_box(p: QPainter, r: QRectF, active: bool = False, sub: str = "ENGLISH · B2") -> None:
    """Botão LEARNING do topo do painel (LM1.7): livro, LEARNING 学習 e a linha de baixo, numa caixa
    com a moldura da nova UI. ``r`` na base 1920; desenhado nas medidas do mockup (244×68)."""
    p.save()
    p.translate(r.left(), r.top())
    p.scale(r.width() / B_LEARN[2], r.height() / B_LEARN[3])
    kit.moldura(p, QRectF(0, 0, B_LEARN[2], B_LEARN[3]), fill="#2a174c" if active else "#130c26",
                border=PX_BORDER_HI if active else PX_BORDER, chamfer=4)
    _livro(p, 22, 21, "#f0e2fb" if not active else PX_PINK)
    tx(p, 70, 30, "LEARNING", key="cond", px=18, weight=600, c="#fae8fe")
    tx(p, 147, 31, "学習", key="jp", px=14, c="#bc9ddc")
    tx(p, 70, 53, sub, px=12, c="#b998d2")
    p.restore()


def _icon(p: QPainter, r: QRectF, kind: str, c) -> None:
    """Ícones do player em blocos de pixel (⏮ ▶ ⏭ e pausa), centrados em ``r``."""
    col = color(c)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    cx, cy = round(r.center().x()), round(r.center().y())

    def tri(x0: float, right: bool) -> None:  # triângulo de 4 colunas de 2 px
        for i in range(4):
            h = 12 - i * 3
            x = x0 + (i * 2 if right else -i * 2 - 2)
            p.fillRect(QRectF(x, cy - h / 2, 2, h), col)

    if kind == "prev":
        p.fillRect(QRectF(cx - 6, cy - 6, 2, 12), col)
        tri(cx + 5, False)
    elif kind == "next":
        p.fillRect(QRectF(cx + 4, cy - 6, 2, 12), col)
        tri(cx - 5, True)
    elif kind == "pause":
        p.fillRect(QRectF(cx - 5, cy - 6, 3, 12), col)
        p.fillRect(QRectF(cx + 2, cy - 6, 3, 12), col)
    else:
        tri(cx - 3, True)
    p.restore()


def _bolt(p: QPainter, c: QPointF, col: QColor) -> None:
    pts = [(1.5, -6), (-3, 0.8), (0, 0.8), (-1.5, 6), (3, -0.8), (0, -0.8)]
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(col)
    path = QPainterPath(QPointF(c.x() + pts[0][0], c.y() + pts[0][1]))
    for x, y in pts[1:]:
        path.lineTo(QPointF(c.x() + x, c.y() + y))
    path.closeSubpath()
    p.drawPath(path)
    p.restore()


def _nota(p: QPainter, x: float, y: float, c) -> None:
    """♫ do Spotify em blocos (12×13), canto superior esquerdo em (x, y)."""
    col = color(c)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    for rx, ry, rw, rh in ((3, 0, 9, 2), (3, 2, 2, 8), (10, 2, 2, 7), (0, 9, 5, 4), (7, 8, 5, 4)):
        p.fillRect(QRectF(x + rx, y + ry, rw, rh), col)
    p.restore()


def talk_lines(snap: Snapshot) -> tuple[list[str], str]:
    """Fala parada do balão quando ela não está falando (o mockup: "Aqui é o MAGI. Tudo certo por
    enquanto."). A de temperatura só aparece se estiver mesmo quente."""
    if snap.gaming:
        hot = any(t is not None and t >= 75 for t in (snap.cpu_temp, snap.gpu_temp))
        if hot:
            return ["「同期完了。見ているよ。」", "「温度、少し上がってる。」"], \
                "Sincronizada, tô de olho. A temperatura subiu um pouco."
        return ["「同期完了。見ているよ。」", "「異常なし。」"], \
            "Sincronizada, tô de olho. Nada fora do normal."
    return ["「システムは正常です。」", "「少し眠いです…」"], "Aqui é o MAGI. Tudo certo por enquanto."


# ====================================================================== tela


def learning_rodape_caixa(resto: str, base: float) -> tuple[float, QRectF]:
    """(2026-12-06) O "LEARNING · " antes do ``resto`` do rodapé (alinhado à direita em x 1640, linha de base
    ``base``; espaço do mockup): (o x onde o ``resto`` começa, a caixa do LEARNING com uma folga para o
    clique)."""
    xr = 1640 - tw(resto, px=12, ls=0.02)
    ws, wl = tw(LR.SEP, px=12, ls=0.02), tw(LR.ROTULO, px=12, ls=0.02)
    return xr, QRectF(xr - ws - wl - 4, base - 15, wl + 8, 21)


def draw_learning_rodape(p: QPainter, resto: str, base: float, cor: str) -> None:
    """"LEARNING · " antes do ``resto`` (que já está na camada estática), na fonte e na cor do rodapé; a
    palavra na ``cor`` (a do hover e do tcham)."""
    xr, _ = learning_rodape_caixa(resto, base)
    tx(p, xr, base, LR.SEP, px=12, ls=0.02, c=FOOT_COR, align=R)
    tx(p, xr - tw(LR.SEP, px=12, ls=0.02), base, LR.ROTULO, px=12, ls=0.02, c=cor, align=R)


def learning_rodape_cor(realce: LR.Realce, mono: float) -> str:
    """A cor do LEARNING do rodapé das telas pixel: a do rodapé, acesa no hover, rosa no tcham."""
    return realce.cor(FOOT_COR, FOOT_ACESO, PX_PINK, mono)


class MainScreen(Screen):
    """Painel completo (nova UI pixel, docs/design/nova-ui/PIXEL.md)."""

    MASCOT_RECT = MASCOT_MAIN
    MASCOT_DIRTY = MASCOT_MAIN
    TIP_F = F  # o hover pinta no espaço do mockup (``p.scale(F, F)``)
    CAPTION_RECT = CAPTION_RECT
    SUMMARY_RECT = SUMMARY_RECT
    summary = None  # () -> dict | None: resumo visível agora (o WiredUI liga, LM4.6)
    pairing = None  # () -> dict | None: card do código de pareamento visível agora (Y6.6c)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cap = CaptionScroll(CAPTION_VISIBLE)  # rolagem do balão (acompanha / lê para trás)
        self.tw = Typewriter()  # a fala digitada 1 caractere por vez
        self._cap_lines: tuple[str, list[str]] = ("", [])
        self.clock = time.monotonic  # relógio da animação (os testes trocam)
        self.palco = palco.Palco()  # o sprite da Condessa entra em ``self.palco.ator`` (condessa_ator)
        self._clip_palco = palco.clip_palco(list(CARDS.values()))

    def tip_anchor(self) -> QRectF:
        return QRectF(*B_GAUGE)

    # ---------------------------------------------------------------- fala (digitação + rolagem)

    def caption_lines(self, txt: str | None) -> list[str]:
        """Linhas do balão para o texto já digitado."""
        txt = txt or ""
        if self._cap_lines[0] != txt:
            self._cap_lines = (txt, wrap_lines(TALK_PROMPT + txt, TALK_TEXT[2], key="mono", px=TALK_PX)
                               if txt else [])
        return self._cap_lines[1]

    def caption_feed(self, txt: str | None, now: float | None = None) -> bool:
        """Texto novo da fala (o já dito, da ``SpeechCaption``); ``True`` = o balão precisa
        redesenhar (caractere novo ou rolagem)."""
        now = self.clock() if now is None else now
        changed = self.tw.feed(txt, now)
        shown = self.tw.shown
        old = self.cap.text
        changed = self.cap.feed(shown, len(self.caption_lines(shown)), now) or changed
        if shown and not (old and shown.startswith(old[:max(1, len(old) // 2)])) and self.tw.typing:
            # fala nova ainda sendo digitada: o 1º salto da digitação pode passar das 2 linhas do
            # balão, mas o resto vem embaixo; acompanha (a roda do mouse ainda volta para ler)
            self.cap.acompanhar(now)
        return changed or self.cap.animating(now)

    def caption_deadline(self, now: float | None = None) -> float | None:
        now = self.clock() if now is None else now
        ds = [d for d in (self.tw.deadline(now), self.cap.deadline(now)) if d is not None]
        return min(ds) if ds else None

    def caption_wheel(self, lines: float, now: float | None = None) -> bool:
        """Roda do mouse no balão: ``lines`` > 0 volta para ler. ``True`` = rolou."""
        return self.cap.wheel(lines, self.clock() if now is None else now)

    def caption_hit(self, pos: QPoint | QPointF, size: QSize) -> bool:
        s = self.scale(size)
        return TALK.contains(QPointF(pos.x() / s, pos.y() / s))

    # ---------------------------------------------------------------- palco (sprite)

    def mascot_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[QRect | None, float]:
        """O retrato não aparece mais no painel (a Condessa é o sprite do palco): o mascote segue
        vivo para as outras telas, mas aqui nunca pede repintura."""
        _, nxt = self.mascot.tick(mono)
        return None, nxt

    def scene_rects(self) -> list[QRectF]:
        return self.palco.rects()

    def scene_tick(self, mono: float | None = None, size: QSize | None = None) -> tuple[list[QRect], float]:
        """Avança o sprite do palco (se houver); (retângulos a redesenhar, próximo prazo)."""
        size = size or QSize(round(W), round(H))
        mono = time.monotonic() if mono is None else mono
        self.palco.sky = getattr(self, "sky", None)
        moved, nxt = self.palco.tick(mono)
        learn, prazo = self._learning_tick(mono, size)  # o LEARNING do rodapé acendendo (hover, tcham)
        nxt = min(nxt, prazo)
        if not moved:
            return learn, nxt
        s = self.scale(size)
        full = QRect(0, 0, size.width(), size.height())
        return [dev_rect(r, s).intersected(full) for r in self.palco.sujos()] + learn, nxt

    def paint_scene(self, p: QPainter, snap: Snapshot, mono: float, s: float) -> None:
        self.palco.paint(p, mono, self._clip_palco)

    # ---------------------------------------------------------------- estático

    def draw_static(self, p: QPainter, s: float) -> None:
        p.fillRect(QRectF(0, 0, W, H), color(PX_BG))
        p.fillRect(QRectF(0, _h(FOOT_RULE_Y + 3), W, H), color(PX_BG_FOOT))
        palco.paint_camadas(p, s, PX_BG, getattr(self, "sky", None))
        p.save()
        p.scale(F, F)
        self._static_topo(p)
        self._static_cards(p)
        self._static_rodape(p)
        p.restore()
        draw_learning_box(p, LEARN_BTN)  # Learning Mode (LM1.7)

    def _static_topo(self, p: QPainter) -> None:
        logo = pixel_pixmap(str(LOGO_PATH))
        if logo is not None:
            kit.pixmap_nitido(p, QRectF(*B_LOGO), logo)
        tx(p, 126, 53.5, "汎用監視システム", key="jp", px=36, weight=500, c="#f7e5fd")
        tx(p, 126, 81, "MAGI GAMER // GENERAL PURPOSE MONITORING SYSTEM", px=13, c="#cbb1e1")
        for cx in (588.5, 1066.5):
            kit.coluna_losangos(p, cx, 39.5, PX_PINK_ORN, "#5a1438")
        kit.moldura(p, QRectF(*B_FRASE), fill="#130c26", border=PX_BORDER, chamfer=4)
        cx = B_FRASE[0] + B_FRASE[2] / 2
        tx(p, cx, 53.5, "私は、ここにいる。", key="jp", px=19, ls=0.06, c="#ecdcf5", align=C)
        tx(p, cx, 78, "// I AM HERE. - NODE 01 ONLINE", px=13, ls=0.08, c="#a183c2", align=C)
        # regra do topo: losango, a pontinha e a linha de 2 px; lacinho perto do relógio
        y = TOP_RULE_Y
        hi, lo = PX_RULE_TOP
        p.fillRect(QRectF(30, y - 1, 1615, 4), color("#05030f"))
        p.fillRect(QRectF(30, y, 1615, 1), color(hi))
        p.fillRect(QRectF(30, y + 1, 1615, 1), color(lo))
        kit.losango(p, 20.5, y + 1, 11, PX_PINK_ORN)
        kit.losango(p, 28.5, y + 1, 5, "#d070e0")
        kit.losango(p, 1651.5, y + 1, 11, PX_PINK_ORN)
        p.fillRect(QRectF(1340, y - 1, 20, 4), color(PX_BG))
        kit.laco(p, 1350, y, PX_PINK_ORN, "#5a1438")

    def _static_cards(self, p: QPainter) -> None:
        for b in (B_MAGI, B_ACT, B_NET, B_HIST, B_SPEC, B_NP, B_RADIO):
            card(p, b)
        # MAGI SYSTEM
        tx(p, 35, 166, "MAGI SYSTEM", key="cond", px=23, weight=600, c=PX_TEXT)
        dot(p, 161, 158.5, 9, PX_GREEN)
        tx(p, 177, 164, "システム監視中", key="jp", px=12, weight=500, c=PX_GREEN_TXT)
        # SYSTEM ACTIVITY
        title(p, 35, 526, "SYSTEM ACTIVITY", "システム動作状況")
        tx(p, 36, 555, "FPS", key="cond", px=15, weight=500, c=PX_TEXT2)
        tx(p, 37, 617, "ネットワーク", key="jp", px=12, c=PX_TEXT2)
        p.fillRect(QRectF(271, 545, 2, 145), color(PX_RULE))
        x = ACT_SELF_X
        x += tx(p, x, 554, "MAGI", key="cond", px=15, weight=600, c=PX_TEXT) + 4
        x += tx(p, x, 554, "自己", key="jp", px=11, c=PX_DIM) + 4
        tx(p, x, 554, "· USO PRÓPRIO", px=12, c=PX_TEXT2)
        p.fillRect(QRectF(ACT_SELF_X, 561, 458 - ACT_SELF_X, 1), color(PX_RULE_DIM))
        for i, k in enumerate(("CPU", "GPU", "RAM", "VRAM")):
            tx(p, 286, mid(SELF_ROWS_Y[i], "mono", 12), k, px=12, c=PX_TEXT2)
        # NETWORK
        title(p, 35, 735, "NETWORK", "ネットワーク接続", gem="#b4d48a")
        for i, k in enumerate(("IP", "GATEWAY", "DNS")):
            tx(p, 36, 784 + i * 22, k, px=12, c=PX_TEXT2)
        p.fillRect(QRectF(235, 756, 2, 90), color(PX_RULE))
        # LOAD HISTORY: título, legenda, grade e eixo y
        title(p, 509, 677, "LOAD HISTORY", "負荷履歴")
        for x, name, col in ((847, "CPU", "#b455f0"), (907, "GPU", "#34e97a"), (966, "RAM", PX_RAM_LINE)):
            p.fillRect(QRectF(x, 665, 10, 10), color(col))
            tx(p, x + 15, 675, name, px=13, c=PX_TEXT2)
        grid = color(PX_GRID)
        for gy in (697, 761, 825):
            p.fillRect(QRectF(556, gy, 452, 1), grid)
        for gx in (660, 765, 870, 976):
            p.fillRect(QRectF(gx, 697, 1, 128), grid)
        p.fillRect(QRectF(556, 697, 1.5, 129), color("#5a4588"))
        p.fillRect(QRectF(553, 824.5, 7, 1.5), color("#5a4588"))
        for lbl, ly in (("100%", 702), ("50%", 765), ("0%", 829)):
            tx(p, 538, ly, lbl, px=12, c=PX_DIM, align=R)
        # UNIT SPEC + PILOTS
        title(p, 1072, 678, "UNIT SPEC", "動作情報")
        p.fillRect(QRectF(1070, 803, 320, 1.5), color(PX_RULE))
        title(p, 1071, 826, "PILOTS", "操縦者", px=16.5, jp_px=9)
        for i in range(2):
            kit.moldura(p, QRectF(1070, 834 + i * 28, 320, 24), fill=None, border=M_OK_LINE, lw=1.5,
                        chamfer=2)
        # NOW PLAYING
        title(p, 1379, 164, "NOW PLAYING", None, px=22, gem="#f0a07a")
        p.fillRect(QRectF(1380, NP_PROG_Y, 256, 2), color("#6b4691"))
        # RÁDIO AYANAMI
        rei = rei_tingida()
        if rei is not None:
            p.save()
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Lighten)
            # sem os 3 px da moldura da própria imagem
            p.drawPixmap(QRectF(*B_REI), rei, QRectF(rei.rect()).adjusted(0, 0, -3, -3))
            p.restore()
        x = 1379 + title(p, 1379, 422, "RÁDIO AYANAMI", None, px=22, gem=None) + 10
        x += tx(p, x, 420, "//", px=13, c=PX_DIM) + 8
        kit.losango(p, x + 3, 414, 5, PX_PINK_ORN)

    def _static_rodape(self, p: QPainter) -> None:
        y = FOOT_RULE_Y
        top, core, bottom = PX_RULE_FOOT
        for x0, x1 in ((0, 22), (68, 1650)):
            p.fillRect(QRectF(x0, y - 1, x1 - x0, 5), color("#05030f"))
            p.fillRect(QRectF(x0, y, x1 - x0, 1), color(top))
            p.fillRect(QRectF(x0, y + 1, x1 - x0, 1), color(core))
            p.fillRect(QRectF(x0, y + 2, x1 - x0, 1), color(bottom))
        for cx in (632, 1040):
            kit.divisa(p, cx, y + 2, PX_PINK_ORN, "#c49ae0")
        kit.trio(p, 835, y, PX_PINK_ORN)
        gato = pixel_pixmap(str(GATO_RODAPE_PATH))
        if gato is not None:
            kit.pixmap_nitido(p, QRectF(*B_GATO_RODAPE), gato)
        tx(p, 84, FOOT_Y, "MAGI", key="cond", px=18, weight=600, ls=0.06, c=PX_TEXT)
        tx(p, 145, FOOT_Y, "//", px=13, c=PX_DIM)
        tx(p, 179, FOOT_Y, FOOT_LEFT, px=12.5, ls=0.02, c="#ad7eb7")
        tx(p, 1640, FOOT_Y, FOOT_RIGHT, px=12, ls=0.02, c="#a776af", align=R)

    # ---------------------------------------------------------------- grupos

    def groups(self) -> dict[str, list[QRectF]]:
        return {
            "scene": self.scene_rects(),  # o sprite do palco (vazio sem ator); o balão vai por cima
            "clock": [HEADER_CLOCK, LIVE],
            "magi": [mq(33, 143, 436, 322)],
            "activity": [mq(*ACT_BODY)],
            "network": [mq(*NET_BODY)],
            "talk": [BALAO],  # balão: chip + fala (o medidor vem logo depois, por cima)
            "mood": [MOOD_MAIN],
            "history": [mq(500, 684, 525, 176)],
            "spec": [mq(1066, 688, 330, 200)],
            "player": [mq(1372, 140, 278, 232)],
            "radio": [mq(1372, RADIO_LIST_TOP - 15, 278, RADIO_LINES * RADIO_ITEM_H + 12)],
            "footer": [FOOTER],
            "learning_rodape": [self.learning_rect()],  # (2026-12-06) o clique do Learning Mode no rodapé
            "lm_summary": [SUMMARY_RECT],  # por último: sobrepõe o SPEC (LM4.6)
            "pairing": [SUMMARY_RECT],  # código de pareamento (Y6.6c): por cima do LAST SESSION
            "mood_tip": [TIP_MAIN],  # hover do medidor: por cima de tudo
        }

    def group_key(self, name: str, snap: Snapshot, now: datetime) -> tuple:
        sn = snap
        if name == "clock":
            return (now.strftime("%Y%m%d%H%M%S"),)
        if name == "magi":
            return (led_lit(sn), accent(sn).rgb(), sn.cpu, sn.cpu_temp, sn.cpu_mhz, sn.gpu, sn.gpu_temp,
                    sn.vram, sn.vram_txt, sn.ram, sn.ram_txt, sn.swap_used_gb, sn.swap_total_gb, sn.disk_pct)
        if name == "activity":
            return (sn.fps, tuple(sn.fps_series), sn.gaming, rate(sn.net_down), rate(sn.net_up),
                    tuple(self_rows(sn) or ()))
        if name == "network":
            return (sn.net_ip, sn.net_gateway, sn.net_dns, rate(sn.net_down), rate(sn.net_up),
                    tuple(sn.net_series))
        if name == "scene":
            return (self.sky.key,)
        if name == "mood":
            return mood_dela_key(sn) if sn.mood_dela is not None else mood_key(sn)
        if name == "mood_tip":
            return self.tip_key(sn)
        if name == "talk":
            mono = self.clock()
            self.caption_feed(sn.caption, mono)
            return (main_chip(sn), is_speaking(sn), self.tw.shown, sn.caption is None,
                    round(self.cap.offset(mono) * CAPTION_LH * 2), talk_lines(sn)[1],
                    momento_nome(sn.momento))
        if name == "history":
            return (tuple((k, tuple(v)) for k, v in sorted(sn.history.items())), tuple(sn.history_axis))
        if name == "spec":
            return (tuple(sn.specs), tuple((x.name, x.battery, x.conn, x.charging) for x in sn.pilots))
        if name == "player":
            t = sn.track
            if t is None:
                return (None,)
            pos = None if t.position is None else int(t.position)
            return (t.title, t.artist, t.album, t.year, pos, t.length, t.playing,
                    t.cover.cacheKey() if t.cover is not None else None)
        if name == "radio":
            return tuple(sn.news[:RADIO_LINES])
        if name == "learning_rodape":
            return (learning_rodape_cor(self.learning, self.learning.ultimo),)
        if name == "footer":
            return tuple(sn.events)
        if name == "lm_summary":
            return lsum.card_key(self.summary() if self.summary else None)
        if name == "pairing":
            return pcard.card_key(self.pairing() if self.pairing else None)
        return ()

    def draw_group(self, name: str, p: QPainter, snap: Snapshot, now: datetime, s: float) -> None:
        if name == "scene":
            return
        p.save()
        p.scale(F, F)
        getattr(self, f"_g_{name}")(p, snap, now, s)
        p.restore()

    # ---------------------------------------------------------------- topo

    def _g_clock(self, p, snap, now, s):
        tx(p, 1621, 75, now.strftime("%H:%M"), key="cond", px=58, weight=600, c="#efd9fc", align=R)
        tx(p, 1632, 72.5, f"{now.second:02d}", key="cond", px=27, weight=600, c=PX_PINK)
        tx(p, 1467, 51, JP_DAYS[now.weekday()], key="jp", px=18, c="#c7a6e7", align=R)
        date = f"{PT_DAYS[now.weekday()]} {now.day:02d} {PT_MONTHS[now.month - 1]} {now.year}"
        tx(p, 1467, 72, date, px=13.5, c="#cfbae1", align=R)
        tx(p, 1636, 418, f"LIVE {now:%H:%M}", px=12, ls=0.08, c="#d6c4e8", align=R)  # rádio

    # ---------------------------------------------------------------- MAGI SYSTEM

    def _g_magi(self, p, snap, now, s):
        lit = led_lit(snap)
        rgb = color(snap.led_rgb) if lit else None
        # botão LED (消灯 LED OFF / 点灯 LED ON)
        jp, lbl = ("点灯", "LED ON") if lit else ("消灯", "LED OFF")
        b = QRectF(*B_LED)
        kit.moldura(p, b, fill=alpha(rgb, 26) if lit else PX_PANEL,
                    border=mix(rgb, PX_PANEL, 0.6) if lit else "#5e3d89")
        cy = b.center().y()
        if lit:  # brilho do LED aceso
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            g = QRadialGradient(QPointF(b.left() + 19, cy), 10)
            g.setColorAt(0.0, alpha(rgb, 170))
            g.setColorAt(1.0, alpha(rgb, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(b.left() + 19, cy), 10, 10)
            p.restore()
        dot(p, b.left() + 19, cy, 9, rgb if lit else "#8e78c0")
        fg = rgb if lit else color(PX_TEXT2)
        x = b.left() + 33
        x += tx(p, x, mid(cy, "jp", 12), jp, key="jp", px=12, c=fg) + 8
        tx(p, x, mid(cy, "mono", 12), lbl, px=12, ls=0.08, c=fg)
        # unidades
        for i, (bx, (name, sub), rows) in enumerate(zip(U_BOXES, UNIT_NAMES, unit_rows(snap), strict=True)):
            fg_c, bg, border, off = PX_UNIT[UNIT_KEYS[i]]
            bar_c, left, sub_c, ok_c = UNIT_BAR_COLOR[i], UNIT_ACCENT[i], UNIT_SUB_COLOR[i], PX_GREEN
            if lit:
                fg_c = bar_c = left = ok_c = rgb
                bg, border, off = alpha(rgb, 22), mix(rgb, PX_PANEL, 0.4), mix(rgb, PX_PANEL, 0.18)
            x0, y0, w, h = bx
            kit.moldura(p, QRectF(*bx), fill=bg, border=border, lw=1.5)
            p.fillRect(QRectF(x0 + 1, y0 + 2, 6, h - 4), color(left))
            tx(p, x0 + 21, y0 + 40, name, key="cond", px=22, weight=600, c=fg_c)
            tx(p, x0 + 21, y0 + 60, sub, px=12, c=sub_c)
            for j, (k, pct, warn, val) in enumerate(rows):
                yb = y0 + ROW_DY[j]
                kj, _, ke = k.partition(" ")
                xl = 173 + tx(p, 173, yb, kj, key="jp", px=12.5, c="#bb98d8") + 4
                tx(p, xl, yb, ke, px=12, c="#a077bf")
                kit.segments(p, QRectF(SEG_X, yb - 10.5, BAR_AREA, 11), BARS, pct or 0.0, bar_c,
                             warn_from=warn, gap=SEG_GAP, off=off)
                tx(p, 384, yb, val, px=12, c=PX_TEXT2 if pct is not None else PX_DIM, align=R, max_w=62)
            tx(p, 434, y0 + 42, "正常", key="jp", px=15, weight=500, c=ok_c, align=C)
            tx(p, 434, y0 + 58, "NORMAL", px=9, ls=0.06, c="#925dbb", align=C)

    # ---------------------------------------------------------------- SYSTEM ACTIVITY e NETWORK

    def _g_activity(self, p, snap, now, s):
        val = num(snap.fps) if snap.fps is not None else NA
        tx(p, 37, 587, val, key="cond", px=30, weight=600, c=PX_TEXT if snap.fps is not None else PX_DIM)
        spark(p, QRectF(108, 566, 138, 22), snap.fps_series, PX_GREEN, 1.4, vmin=0.0, n=60)
        up = snap.net_down is not None or snap.net_up is not None
        c = PX_TEXT2 if up else PX_DIM
        tx(p, 38, 639, f"↓  {rate(snap.net_down)}", px=12, c=c)
        tx(p, 136, 639, f"↑  {rate(snap.net_up)}", px=12, c=c)
        if snap.gaming or snap.fps is not None:
            w = tx(p, 36, 678, "SIGNAL OK", key="cond", px=18, weight=600, c=PX_GREEN)
            tx(p, 36 + w + 12, 678, "ゲーム検出", key="jp", px=12, c=PX_TEXT2)
        else:
            w = tx(p, 36, 678, "NO SIGNAL", key="cond", px=18, weight=600, c="#bc66f3")
            tx(p, 36 + w + 13, 678, "ゲーム未検出", key="jp", px=12, c=PX_TEXT2)
        # uso próprio
        rows = self_rows(snap)
        for i in range(4):
            cy = SELF_ROWS_Y[i]
            _, v, pct = rows[i] if rows else (None, NA, 0.0)
            bar = QRectF(333, cy - 3.5, 83, 9)
            p.fillRect(bar, color("#2f1d51"))
            if rows:
                p.fillRect(QRectF(bar.left(), bar.top(), bar.width() * max(pct, 4.0) / 100 if pct < 100
                                  else bar.width(), bar.height()), color(PX_SELF_BAR))
            tx(p, 457, mid(cy, "mono", 12), v, px=12, c=PX_TEXT2 if rows else PX_DIM, align=R)

    def _g_network(self, p, snap, now, s):
        up = snap.net_down is not None or snap.net_up is not None or bool(snap.net_ip)
        # linha + "接続中" + ● no cabeçalho (o texto diz o estado; a cor nunca vai sozinha)
        st = "接続中" if up else "未接続"
        sw = tw(st, "jp", 10)
        p.fillRect(QRectF(34, 744, 443 - sw - 8 - 34, 1), color(PX_RULE_DIM))
        tx(p, 445, 748, st, key="jp", px=10, c=PX_DIM, align=R)
        dot(p, 455.5, 744.5, 9, PX_GREEN if up else M_DARK)
        vals = [snap.net_ip or NA, snap.net_gateway or NA, snap.net_dns or NA]
        for i, v in enumerate(vals):
            tx(p, 119, 784 + i * 22, v, px=12, c=PX_TEXT2 if v != NA else PX_DIM, max_w=112)
        c = PX_TEXT2 if up else PX_DIM
        tx(p, 256, 777, f"↓  {rate(snap.net_down)}", px=12, c=c)
        tx(p, 357, 777, f"↑  {rate(snap.net_up)}", px=12, c=c)
        vals = list(snap.net_series)
        if len(vals) >= 2:
            hi = max(max((v for v in vals if v is not None), default=1.0), 1.0)
            spark(p, QRectF(256, 806, 202, 42), vals, PX_DIM, 1.3, vmin=0.0, vmax=hi * 1.1, n=60)

    # ---------------------------------------------------------------- balão da Condessa (no palco)

    def _g_mood(self, p, snap, now, s):
        """Régua do humor sob o ◆ do balão: o traço marca o humor (0 em baixo, 4 no topo, R13.7);
        com o medidor dela (acordo §6), a barra do ânimo (−1 embaixo, +1 em cima) na cor do fundo
        dela. O comprimento da barra carrega o valor (e o hover mostra as causas)."""
        x, y, w, h = B_GAUGE
        cx = x + w / 2
        p.fillRect(QRectF(cx - 1.5, y, 3, h), color("#2a1d44"))
        if snap.mood_dela is not None:
            mid_y = y + h / 2
            p.fillRect(QRectF(cx - 4, mid_y, 8, 1), color(PX_DIM))  # o zero
            v = max(-1.0, min(1.0, snap.mood_dela))
            ty = mid_y - v * h / 2
            col = mood_dela_color(snap)
            p.fillRect(QRectF(cx - 1.5, min(ty, mid_y), 3, abs(mid_y - ty)), alpha(col, 170))
            p.fillRect(QRectF(cx - 5, ty - 0.75, 10, 1.5), col)
            return
        col = mood_color(snap)
        if snap.mood is None:
            ty = y + 2
        else:
            m = max(0, min(MOOD_LEVELS - 1, int(snap.mood)))
            ty = y + h - 2 - (h - 4) * m / (MOOD_LEVELS - 1)
            p.fillRect(QRectF(cx - 1.5, ty, 3, y + h - ty), alpha(col, 120))
        p.fillRect(QRectF(cx - 5, ty, 10, 1.5), col if col is not None else color(PX_DIM))

    def _g_talk(self, p, snap, now, s):
        # a moldura do balão acende com o chip (ouvindo/pensando na cor de foco, falando em lilás)
        en, jp, fg, lit = main_chip(snap)
        b = QRectF(*B_BALAO)
        kit.moldura(p, b, fill="#170c2e", border=fg if lit else "#5a3a86", shadow=PX_SHADOW)
        kit.losango(p, 636.5, 205.5, 17, PX_PINK, hollow=3.2)
        x = 656 + tx(p, 656, 211, "Condessa", px=15, c=PX_PINK)
        # chip de estado à direita do cabeçalho; o momento (vida) entre o nome e o chip
        cw = 10 + tw(en, "cond", 12, 600, 0.04) + 4 + tw(jp, "jp", 11)
        chip = QRectF(B_CHIP[0] + B_CHIP[2] - cw, B_CHIP[1], cw, B_CHIP[3])
        if lit:
            p.fillRect(chip, alpha(fg, 34))
        kit.moldura(p, chip, fill=None, border=fg if lit else M_DARK, lw=1.0, chamfer=2)
        xb = chip.left() + 5 + tx(p, chip.left() + 5, chip.top() + 13.5, en, key="cond", px=12, weight=600,
                                  ls=0.04, c=fg)
        tx(p, xb + 4, chip.top() + 13.5, jp, key="jp", px=11, c=fg)
        nome = momento_nome(snap.momento)
        if nome:
            tx(p, x + 8, 211, f"· {nome}", px=11, c=PX_DIM, max_w=chip.left() - x - 16)
        speaking = is_speaking(snap)
        if snap.caption is None:  # sem fala: a linha parada, inteira (nada é digitado nem pisca)
            lines = wrap_lines(talk_lines(snap)[1], TALK_TEXT[2], key="mono", px=TALK_PX)
            self._term_lines(p, lines, 0.0, None)
            self._seta(p, False)
            return
        mono = self.clock()
        self.caption_feed(snap.caption, mono)
        lines = self.caption_lines(self.tw.shown)
        self._term_lines(p, lines, self.cap.offset(mono), mono, cursor=speaking)
        self._seta(p, len(lines) > CAPTION_VISIBLE and self.cap.offset(mono) < self.cap.max_off - 0.01)

    def _seta(self, p: QPainter, more: bool) -> None:
        """▼ no canto do balão (estilo caixa de diálogo); acesa quando há texto abaixo."""
        c = color("#f0c8ff" if more else "#b89ad8")
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for i, w in enumerate((10, 8, 6, 4, 2)):
            p.fillRect(QRectF(903.5 - w / 2, 268 + i * 1.5, w, 1.5), c)
        p.restore()

    def _term_lines(self, p: QPainter, lines: list[str], off: float, mono: float | None,
                    cursor: bool = False) -> None:
        """Linhas da fala no balão; cursor em bloco fixo no fim enquanto ela fala."""
        x, y, w, h = TALK_TEXT
        p.save()
        p.setClipRect(QRectF(x - 2, y, w + 4, CAPTION_VISIBLE * TALK_LH), Qt.ClipOperation.IntersectClip)
        first = max(0, int(math.floor(off)) - 1)
        end_x = end_y = None
        for i in range(first, min(len(lines), first + CAPTION_VISIBLE + 3)):
            top = y + (i - off) * TALK_LH
            yb = top_base(top, "mono", TALK_PX, TALK_LH)
            a = 1.0 if mono is None else self.cap.alpha(i, mono)
            c = color("#e3d2f2")
            c.setAlphaF(a)
            lw = tx(p, x, yb, lines[i], px=TALK_PX, c=c)
            end_x, end_y = x + lw, yb
        p.restore()
        if cursor:
            if end_x is None:
                end_x, end_y = x, top_base(y, "mono", TALK_PX, TALK_LH)
            if end_y < y + CAPTION_VISIBLE * TALK_LH:
                cx = min(end_x + 2, x + w)
                p.fillRect(QRectF(cx, end_y + 2 - 15, 8, 15), color(M_LILAC))
        if mono is not None and len(lines) > CAPTION_VISIBLE:  # trilho de rolagem na borda direita
            track = QRectF(x + w + 6, y + 2, 2, CAPTION_VISIBLE * TALK_LH - 14)
            p.fillRect(track, color(PX_RULE_DIM))
            th = max(6.0, track.height() * CAPTION_VISIBLE / len(lines))
            pos = self.cap.offset(mono) / max(1, self.cap.max_off)
            p.fillRect(QRectF(track.left(), track.top() + (track.height() - th) * pos, 2, th),
                       color(PX_DIM if self.cap.follow else M_LILAC))

    # ---------------------------------------------------------------- LOAD HISTORY e UNIT SPEC

    def _g_history(self, p, snap, now, s):
        plot = QRectF(556, 697, 452, 128)
        ram = snap.history.get("ram") or []
        if len([v for v in ram if v is not None]) >= 2:  # área sob a RAM, translúcida
            n = max(120, len(ram))
            dx = plot.width() / (n - 1)
            x0 = plot.right() - dx * (len(ram) - 1)
            path, last = QPainterPath(), None
            for i, v in enumerate(ram):
                if v is None:
                    continue
                pt = QPointF(x0 + i * dx, plot.bottom() - min(100.0, max(0.0, v)) / 100 * plot.height())
                if last is None:
                    path.moveTo(QPointF(pt.x(), plot.bottom()))
                path.lineTo(pt)
                last = pt
            path.lineTo(QPointF(last.x(), plot.bottom()))
            path.closeSubpath()
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.fillPath(path, alpha("#3c6a8a", 70))
            p.restore()
        for k, col, wd in (("ram", PX_RAM_LINE, 1.6), ("gpu", "#34e97a", 1.5), ("cpu", "#b455f0", 1.5)):
            vals = snap.history.get(k) or []
            if len(vals) >= 2:
                kit.sparkline(p, plot, vals, col, wd, n=max(120, len(vals)))
        axis = snap.history_axis
        if not axis:
            tx(p, 556, 852, NA, px=12, c=PX_DIM, align=C)
            return
        for frac, hhmm in axis:
            tx(p, 556 + frac * 420, 852, hhmm, px=12, c="#d0b8e6", align=C)

    def _g_spec(self, p, snap, now, s):
        rows = snap.specs[:6] or [("CPU", NA)]
        for i, (k, v) in enumerate(rows):
            yb = 703 + i * 17.5
            tx(p, 1072, yb, str(k).upper(), px=11.5, c="#c9b4e2", max_w=60)
            tx(p, 1140, yb, str(v or NA).upper(), px=11.5, c=PX_TEXT2, max_w=250)
        for i in range(2):
            top = 834 + i * 28
            yb = top + 17
            if i < len(snap.pilots):
                pl = snap.pilots[i]
                bat = num(pl.battery, suffix="%")
                try:
                    low = float(pl.battery) < 30
                except (TypeError, ValueError):
                    low = False
                bc = WARN if (pl.charging or low) and pl.battery is not None else \
                    (PX_TEXT2 if pl.battery is not None else PX_DIM)
                bw = tx(p, 1366, yb, bat, px=11.5, c=bc, align=R)
                if pl.charging:  # ⚡ desenhado (a JetBrains Mono não tem o glifo)
                    _bolt(p, QPointF(1366 - bw - 7, yb - 4), color(bc))
                dot(p, 1378.5, top + 12, 8, PX_GREEN)
                tx(p, 1085, yb, f"{i + 1:02d}", px=11.5, c=PX_TEXT2)
                name = pl.name + (f" {pl.conn}" if pl.conn else "")
                tx(p, 1122, yb, name.upper(), px=11.5, c=PX_TEXT2, max_w=1366 - bw - 20 - 1122)
            else:
                tx(p, 1085, yb, f"{i + 1:02d}", px=11.5, c=PX_DIM)
                x = 1122 + tx(p, 1122, yb, "未接続", key="jp", px=11.5, c=PX_DIM)
                tx(p, x, yb, " - empty", px=11.5, c=PX_DIM)
                dot(p, 1378.5, top + 12, 9, PX_DIM, ring=True)

    # ---------------------------------------------------------------- NOW PLAYING e RÁDIO

    def _g_player(self, p, snap, now, s):
        t = snap.track
        active = t is not None and bool(t.title)
        w = tx(p, 1636, 162, "Spotify", px=12.5, c=PX_TEXT2 if active else "#bcb9e2", align=R)
        _nota(p, 1636 - w - 18, 150, PX_GREEN if active else PX_TEAL)
        cover = QRectF(*B_COVER)
        pm = cover_scaled(t.cover if active else None, cover.width() * F, cover.height() * F, s)
        if pm is not None:
            p.drawPixmap(cover, pm, QRectF())
            box(p, cover, None, "#4a3470", 1.5)
        else:  # disco parado (o mockup)
            p.fillRect(cover, color("#2a1f45"))
            box(p, cover, None, "#3e2c63", 1.5)
            c = cover.center()
            dot(p, c.x() + 1, c.y(), 62, "#1f1636")
            dot(p, c.x() + 1, c.y(), 44, "#4a3a72", ring=True)
            dot(p, c.x() + 1, c.y(), 5, "#140c26")
            polyline(p, [(c.x() + 1, c.y()), (c.x() + 26, c.y() + 6)], "#4a3a72", 1.5)
        x, wd = 1488.0, 1636 - 1488.0
        if active:
            tx(p, x, 207, t.title, key="cond", px=21, weight=600, c=PX_TEXT, max_w=wd)
            tx(p, x, 231, t.artist or NA, px=12, c=PX_TEXT2, max_w=wd)
            alb = " · ".join(str(v) for v in (t.album, t.year) if v) or NA
            tx(p, x, 250, alb, px=11, c=PX_DIM, max_w=wd)
        else:
            tx(p, x, 207, NA, px=12, c=PX_DIM)
            tx(p, x, 232, "nada tocando", px=12, c=PX_TEXT2)
        if active and t.position is not None and t.length:
            frac = min(1.0, max(0.0, t.position / t.length))
            p.fillRect(QRectF(1380, NP_PROG_Y, 256 * frac, 2), color(PX_PINK))
        tx(p, 1381, 312, mmss(t.position) if active else NA, px=12, c=PX_DIM)
        tx(p, 1636, 312, mmss(t.length) if active else NA, px=12, c=PX_DIM, align=R)
        playing = active and t.playing
        for k, bx in B_BTNS.items():
            r = QRectF(*bx)
            kit.moldura(p, r, fill="#1c1234", border="#5f3988", lw=1.5, chamfer=2)
            ic = PX_PINK if k == "playpause" else "#e3b0f2"
            _icon(p, r, ("pause" if playing else "play") if k == "playpause" else k, ic if active else
                  ("#d070c8" if k == "playpause" else "#b48ad0"))
        x0 = 1636 - EQ_N * 5 + 1
        for i in range(EQ_N):
            on = playing and i in EQ_LIT
            p.fillRect(QRectF(x0 + i * 5, 353, 4, 7), color(PX_PINK if on else "#5b3f86"))

    def _g_radio(self, p, snap, now, s):
        x0, x1 = 1379.0, 1636.0
        y0 = RADIO_LIST_TOP + 12
        if not snap.news:
            tx(p, x0, y0, "nenhuma notícia ainda", px=12, c="#e0d0f0")
            tx(p, x0, y0 + RADIO_ITEM_H, 'diga "novidades"', px=12, c="#e0d0f0")
            return
        hora_w = tw("00:00", "mono", 11) + 8
        for i, (hhmm, ttl) in enumerate(snap.news[:RADIO_LINES]):
            y = y0 + i * RADIO_ITEM_H
            atual = i == 0
            tx(p, x0, y, hhmm, px=11, c=PX_PINK if atual else PX_DIM)
            tx(p, x0 + hora_w, y, ttl, px=12, c="#e0d0f0" if atual else PX_DIM, max_w=x1 - x0 - hora_w)

    # ---------------------------------------------------------------- rodapé e cartões

    def _g_pairing(self, p, snap, now, s):
        cur = self.pairing() if self.pairing else None
        if cur is not None:
            pcard.paint_card(p, QRectF(*B_SUMMARY), cur, px=SUMMARY_PX)

    def _g_lm_summary(self, p, snap, now, s):
        cur = self.summary() if self.summary else None
        if cur is not None:
            lsum.paint_card(p, QRectF(*B_SUMMARY), cur, px=SUMMARY_PX)

    def _g_learning_rodape(self, p, snap, now, s):
        draw_learning_rodape(p, FOOT_RIGHT, FOOT_Y, learning_rodape_cor(self.learning, self.learning.ultimo))

    def learning_rect(self) -> QRectF | None:
        r = learning_rodape_caixa(FOOT_RIGHT, FOOT_Y)[1]
        return mq(r.x(), r.y(), r.width(), r.height())

    def _g_footer(self, p, snap, now, s):
        """Log de eventos no meio do rodapé (o mockup deixa o espaço vazio; o log continua)."""
        msg = " · ".join(snap.events) if snap.events else ""
        if msg:
            tx(p, 900, FOOT_Y, msg, px=11, ls=0.02, c="#7d5f9a", align=C, max_w=900)

    # ---------------------------------------------------------------- cliques

    def hit_rects(self, snap: Snapshot | None = None) -> dict[str, QRectF]:
        # unidades MAGI abrem o detalhe por processo; LEARNING no topo (LM1.7) e no rodapé (2026-12-06)
        return {"learning": LEARN_BTN, "led": LED_BTN, **BTNS, "card:cpu": UNITS[0], "card:gpu": UNITS[1],
                "card:ram": UNITS[2], LR.ALVO: self.learning_rect()}


__all__ = ["CAM", "CARDS", "F", "LEARN_BTN", "LEARN_W", "MainScreen", "NA", "PALCO",
           "Pilot", "Screen", "Snapshot", "Track", "accent", "draw_learning_box", "draw_learning_btn",
           "draw_causas", "draw_learning_rodape", "draw_mood", "draw_mood_dela", "learning_rodape_caixa",
           "learning_rodape_cor", "led_lit", "mood_color", "mood_dela_key", "mq", "tip_rect"]

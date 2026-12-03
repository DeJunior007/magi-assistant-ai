"""Santuário (SDD specs/santuario, T2): pinta os textos, as barras e os gráficos da tabela
``santuario_layout`` por cima das molduras, todos em MAGI Pixel (D7) e presos às caixas (D8).

``desenhar(p, s, dados, caixas=None)``: o painter vem como o da tela (base 1920 escalada por ``s``; a
translação dele é respeitada). Tudo é pintado em **px de tela** (``resetTransform``): a fonte sai em
múltiplos de 13 px (nítida), barras e gráficos em pixels retos, sem antialias, com as âncoras na grade
da arte. ``dados`` é um dicionário com as chaves do ``main_screen.Snapshot`` (``track`` e ``pilots``
podem ir como dict) mais ``agora`` (datetime) e os opcionais ``net_mac``, ``net_ping``,
``net_series_up`` e ``learning_sub``. ``caixas`` limita a pintura a esses nomes de caixa (grupos sujos).

Devolve a lista de ``Registro`` (caixa, retângulo de tinta em px de tela, texto): é o que o
``hud/tools/santuario_check.py`` e os testes conferem. Valor que não cabe é cortado com "…";
caractere sem glifo na MAGI Pixel vira a letra base (Ñ → N) ou "?" e conta em ``trocas``.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, fields
from datetime import datetime
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QRawFont

from . import fonts
from . import main_screen as ms
from . import santuario_layout as L

NA = ms.NA
MIOLO = "#1a1245"  # o azul-noite do miolo das molduras: o anel do ponto de agora
CHIP_CEDE = 13  # (placa) com o momento mais comprido que "· PEDRO SUMIU", o chip dá o lugar a ele
VS15 = "︎"  # seletor de texto: o ⚡ sai da MAGI Pixel, não da fonte de emoji

ROT_FPS = {"fps_min": "MÍN", "fps_avg": "MÉD", "fps_max": "MÁX"}


@dataclass
class Registro:
    caixa: str
    rect: QRect  # tinta, em px de tela (sem a translação do painter)
    texto: str  # "" para barra e gráfico
    tipo: str = "texto"
    px: int = 0  # o tamanho da fonte, a cor e o texto pedido (antes do corte): só nos textos
    cor: str = ""
    pedido: str = ""


trocas: list[str] = []  # caracteres trocados na última pintura (sem glifo)
_raw: QRawFont | None = None


def _suporta(ch: str) -> bool:
    global _raw
    if _raw is None:
        _raw = QRawFont(str(fonts.FONT_DIR / "MAGIPixel.ttf"), 13, QFont.HintingPreference.PreferFullHinting)
    return ch in " " + VS15 or _raw.supportsCharacter(ord(ch))


def sem_glifo(s: str) -> str:
    """Os caracteres de ``s`` sem glifo na MAGI Pixel."""
    return "".join(ch for ch in s if not _suporta(ch))


def limpar(s: str) -> str:
    out = []
    for ch in s:
        if not _suporta(ch):
            base = unicodedata.normalize("NFD", ch)[:1]
            trocas.append(ch)
            ch = base if base and _suporta(base) else "?"
        out.append(ch)
    return "".join(out)


# ------------------------------------------------------------------ dados


def snapshot(dados: dict) -> ms.Snapshot:
    campos = {f.name for f in fields(ms.Snapshot)}
    d = {k: v for k, v in dados.items() if k in campos}
    if isinstance(d.get("track"), dict):
        d["track"] = ms.Track(**d["track"])
    d["pilots"] = [ms.Pilot(**pl) if isinstance(pl, dict) else pl for pl in d.get("pilots", [])]
    return ms.Snapshot(**d)


def valor(chave: str, snap: ms.Snapshot, dados: dict, agora: datetime) -> tuple[str, str | None]:
    """(texto, cor ou None = a do item) do dado ``chave``. Texto vazio = nada a pintar."""
    nome, _, resto = chave.partition(".")
    if nome == "learning":
        return "LEARNING", "pk" if snap.lm_on else None
    if nome == "learning_sub":
        return dados.get("learning_sub") or "ENGLISH · B2", None
    if nome == "dia_jp":
        return ms.JP_DAYS[agora.weekday()], None
    if nome == "data":
        dia, mes = ms.PT_DAYS[agora.weekday()], ms.PT_MONTHS[agora.month - 1]
        return f"{dia} {agora.day:02d} {mes} {agora.year}", None
    if nome == "hora":
        return f"{agora:%H:%M}", None
    if nome == "segundos":
        return f"{agora.second:02d}", None
    if nome == "live":
        return f"◆ LIVE {agora:%H:%M}", None
    if nome == "momento":
        if "placa" in dados:  # a tela passa o texto da placa (``placa_momento.dados_placa``, I6)
            return (f"· {dados['placa']}" if dados["placa"] else ""), None
        m = ms.momento_nome(snap.momento)
        return (f"· {m}" if m else ""), None
    if nome == "chip":
        if len(valor("momento", snap, dados, agora)[0]) > CHIP_CEDE:
            return "", None
        lbl, _, lit = ms.chip_label(snap)
        return lbl.partition(" · ")[0], "pk" if lit else "ok"
    if nome == "led_luz":
        return "●", snap.led_rgb if ms.led_lit(snap) else None
    if nome == "led":
        return ("点灯 LED ON", "tx") if ms.led_lit(snap) else ("消灯 LED OFF", None)
    if nome == "fps":
        return (ms.num(snap.fps), None) if snap.fps is not None else (NA, L.NA_COR)
    if nome in ROT_FPS:
        return f"{ROT_FPS[nome]} {ms.num(getattr(snap, nome))}", None
    if nome == "taxas":
        return f"↓ {ms.rate(snap.net_down)}  ↑ {ms.rate(snap.net_up)}", None
    if nome in ("sinal", "sinal_jp"):
        ok = snap.gaming or snap.fps is not None
        if nome == "sinal":
            return ("SIGNAL OK", None) if ok else ("NO SIGNAL", "pk")
        return "ゲーム検出" if ok else "ゲーム未検出", None
    if nome == "rede_estado":
        up = snap.net_down is not None or snap.net_up is not None or bool(snap.net_ip)
        return ("接続中 ●", None) if up else ("未接続 ○", "mu")
    if nome in ("rede_down", "rede_up"):
        seta = "↓ " if nome == "rede_down" else "↑ "
        return seta + ms.rate(getattr(snap, nome.replace("rede", "net"))), None
    if nome in ("net_ip", "net_gateway", "net_dns", "net_mac", "net_ping"):
        v = getattr(snap, nome, None) if nome in ("net_ip", "net_gateway", "net_dns") else dados.get(nome)
        return (str(v), None) if v else (NA, L.NA_COR)
    if nome == "pico_rede":
        vs = [v for v in snap.net_series if v is not None]
        return (f"PICO {ms.rate(max(vs))}" if vs else ""), None
    if nome == "agora":  # a legenda do LOAD HISTORY, com o valor
        return f"{resto} {ms.num(getattr(snap, resto), suffix='%')}", None
    if nome == "eixo":
        axis = snap.history_axis
        i = int(resto)
        if not axis:
            return (NA, L.NA_COR) if i == 0 else ("", None)
        return (axis[i][1], None) if i < len(axis) else ("", None)
    if nome == "spec":
        i, campo = resto.split(".")
        rows = snap.specs[:5] or [("CPU", NA)]
        if int(i) >= len(rows):
            return "", None
        k, v = rows[int(i)]
        return (str(k), None) if campo == "k" else (str(v or NA), None if v else L.NA_COR)
    if nome == "piloto":
        i, campo = resto.split(".")
        pls = snap.pilots
        if int(i) >= len(pls):
            return ("○", "mu") if campo == "bateria" else ("VAZIO", "mu")
        pl = pls[int(i)]
        if campo == "nome":
            return pl.name + (f" {pl.conn}" if pl.conn else ""), None
        try:
            low = float(pl.battery) < 30
        except (TypeError, ValueError):
            low = False
        raio = "⚡" + VS15 if pl.charging else ""
        return f"{raio}{ms.num(pl.battery, suffix='%')} ●", "alerta" if low and not pl.charging else None
    if nome == "unidade":
        u, j, campo = (int(x) if x.isdigit() else x for x in resto.split("."))
        k, pct, _warn, val = ms.unit_rows(snap)[u][j]
        if campo == "k":
            return k, None
        return val, None if pct is not None else L.NA_COR
    if nome == "rotulo":  # o rótulo da linha sem o japonês
        u, j = (int(x) for x in resto.split("."))
        return ms.unit_rows(snap)[u][j][0].split()[-1], None
    if nome == "proprio":
        rows = ms.self_rows(snap)
        return (rows[int(resto.split(".")[0])][1], None) if rows else (NA, L.NA_COR)
    t = snap.track
    ativo = t is not None and bool(t.title)
    if nome == "spotify":
        return "♫ SPOTIFY", None if ativo else "mu"
    if nome == "eventos":
        return " · ".join(snap.events), None
    raise KeyError(chave)


def fracao(chave: str, snap: ms.Snapshot) -> float | None:
    """Fração 0..1 de uma barra (None = sem dado: só o trilho)."""
    nome, _, resto = chave.partition(".")
    if nome == "unidade":
        u, j, _ = resto.split(".")
        pct = ms.unit_rows(snap)[int(u)][int(j)][1]
    else:
        rows = ms.self_rows(snap)
        pct = rows[int(resto.split(".")[0])][2] if rows else None
    return None if pct is None else max(0.0, min(1.0, float(pct) / 100))


def serie(chave: str, snap: ms.Snapshot, dados: dict) -> list[float | None]:
    if chave.startswith("history."):
        return list(snap.history.get(chave.split(".")[1]) or [])
    if chave == "net_series":
        return list(snap.net_series)
    return list(dados.get(chave) or [])


# ------------------------------------------------------------------ pintura


def _cortar(s: str, fm: QFontMetrics, larg: int) -> str:
    if fm.horizontalAdvance(s) <= larg:
        return s
    while s and fm.horizontalAdvance(s.rstrip() + "…") > larg:
        s = s[:-1]
    return (s.rstrip() + "…") if s else ""


def _quebrar(s: str, fm: QFontMetrics, larg: int, n: int) -> list[str]:
    """Quebra por palavras em até ``n`` linhas; a última corta com "…"."""
    linhas, atual = [], ""
    palavras = s.split()
    for i, w in enumerate(palavras):
        tent = f"{atual} {w}".strip()
        if fm.horizontalAdvance(tent) <= larg or not atual:
            atual = tent
            continue
        linhas.append(atual)
        atual = w
        if len(linhas) == n - 1:
            atual = " ".join(palavras[i:])
            break
    linhas.append(atual)
    return [_cortar(x, fm, larg) for x in linhas[:n]]


class _Tela:
    def __init__(self, p: QPainter, w: int, h: int, regs: list[Registro]):
        self.p, self.w, self.h, self.regs = p, w, h, regs

    def caixa(self, nome: str) -> tuple[int, int, int, int]:
        return L.caixa_tela(L.CAIXAS[nome], self.w, self.h)

    def texto(self, it: L.Texto, s: str, cor: str | None, x: float | None = None) -> None:
        if not s:
            return
        cx = L.CAIXAS[it.caixa]
        x0, _y0, x1, _y1 = self.caixa(it.caixa)
        pedido = s = limpar(s.upper())
        ax = L.grade_x(it.x if x is None else x, self.w)
        lim = None if it.ate is None else (L.tela_x(it.ate, self.w))
        if it.alinha == "l":
            larg = min(x1, int(lim) if lim is not None else x1) - ax
        elif it.alinha == "r":
            larg = ax - max(x0, -int(-lim) if lim is not None else x0)
        else:
            larg = x1 - x0
        px = L.px_fonte(it.pontos, self.w)
        fm = QFontMetrics(fonts.font("pixel", px))
        if it.pontos > L.PONTOS_MIN and fm.horizontalAdvance(s) > larg:
            px = L.px_fonte(L.PONTOS_MIN, self.w)
            fm = QFontMetrics(fonts.font("pixel", px))
        s = _cortar(s, fm, larg)
        if not s:
            return
        adv = fm.horizontalAdvance(s)
        if it.alinha == "l":
            xx = ax
        elif it.alinha == "r":
            xx = ax - adv
        else:
            xx = min(max(round(ax - adv / 2), x0), x1 - adv)
        dot = px / L.PX_PONTO
        base = round(L.tela_y(it.y, self.h) + 9 * dot / 2)
        self.p.setFont(fonts.font("pixel", px))
        hexa = L.cor(cor or it.cor, cx)
        self.p.setPen(QColor(hexa))
        self.p.drawText(QPoint(xx, base), s)
        tinta = fm.tightBoundingRect(s).translated(xx, base)
        self.regs.append(Registro(it.caixa, tinta, s, px=px, cor=hexa, pedido=pedido))

    def bloco(self, caixa: str, x: float, ys: tuple[float, ...], ate: float, s: str, cor: str) -> int:
        """``s`` quebrado em até ``len(ys)`` linhas de 26 px (``ys`` em px QHD). Se não couber: "…" ou, com
        ``PONTOS_MIN = 1``, 13 px a cada 17 px na mesma altura. Devolve o número de linhas."""
        s = limpar(s.upper())
        larg = int(L.tela_x(L.qx(ate), self.w)) - L.grade_x(L.qx(x), self.w)
        for pontos in (2, 1):
            px = L.px_fonte(pontos, self.w)
            yy = ys if pontos == 2 else tuple(range(round(ys[0]) - 5, round(ys[-1]) + 6, 17))
            linhas = _quebrar(s, QFontMetrics(fonts.font("pixel", px)), larg, len(yy))
            if not linhas[-1].endswith("…") or px == L.px_fonte(L.PONTOS_MIN, self.w):
                break
        for y, v in zip(yy, linhas, strict=False):
            self.texto(L._t(caixa, x, y, pontos, cor=cor, ate=ate), v, None)
        return len(linhas)

    def player(self, t) -> None:
        """NOW PLAYING: o título (até 2 linhas), o artista, a barra de progresso e os tempos."""
        c = L.PLAYER
        x, ate, direita = c["x"], c["ate"], c["ate"] - 8
        if t is None or not t.title:
            self.texto(L._t("player", x, c["titulo"][0] + 24, 2), "NADA TOCANDO", None)
            self.texto(L._t("player", x, c["titulo"][0] + 58, 2, cor="mu", ate=ate), "ABRA O SPOTIFY", None)
            return
        n = self.bloco("player", x, c["titulo"], ate, t.title, "tx")
        self.texto(L._t("player", x, c["artista"][n > 1], 2, cor="mu", ate=ate), t.artist or NA, None)
        cel = max(2, round(self.w / L.GRADE_W))
        bx0, bx1 = L.grade_x(L.qx(x), self.w), L.grade_x(L.qx(direita), self.w)
        r = QRect(bx0, round(L.tela_y(L.qy(c["barra"]), self.h)), bx1 - bx0, 2 * cel)
        self.p.fillRect(r, QColor(L.PALETA["fundo"]))
        f = min(1.0, max(0.0, (t.position or 0) / t.length)) if t.length else 0.0
        cheio = min(r.width(), round(r.width() * f / cel) * cel)
        if cheio:
            self.p.fillRect(QRect(bx0, r.y(), cheio, 2 * cel), QColor(L.PALETA["pk"]))
        self.regs.append(Registro("player", r, "", "barra"))
        self.texto(L._t("player", x, c["tempos"], 2, cor="mu"), ms.mmss(t.position), None)
        self.texto(L._t("player", direita, c["tempos"], 2, cor="mu", alinha="r"), ms.mmss(t.length), None)

    def barra(self, b: L.Barra, v: float | None) -> None:
        cx = L.CAIXAS[b.caixa]
        x0, x1 = L.grade_x(b.x, self.w), L.grade_x(b.x + b.w, self.w)
        hh = max(2, round(b.celulas * self.w / L.GRADE_W))
        y0 = round(L.tela_y(b.y, self.h) - hh / 2)
        trilho = QRect(x0, y0, x1 - x0, hh)
        self.p.fillRect(trilho, QColor(L.cor("fundo", cx)))
        if v is not None:
            cel = round(b.w * L.GRADE_W / L.MOCK_W)  # largura em células da arte
            n = max(round(max(v, b.minimo) * cel), 1 if v > 0 or b.minimo else 0)
            if n:
                fim = x0 + round(min(n, cel) * self.w / L.GRADE_W)
                self.p.fillRect(QRect(x0, y0, min(fim, x1) - x0, hh), QColor(L.cor(b.cor, cx)))
        self.regs.append(Registro(b.caixa, trilho, "", "barra"))

    def grafico(self, g: L.Grafico, series: list[tuple[list, str]]) -> None:
        """Linhas de 3 px, grade pontilhada na célula da arte e o ponto de agora marcado."""
        cx = L.CAIXAS[g.caixa]
        x0, x1 = L.grade_x(g.x, self.w), L.grade_x(g.x + g.w, self.w)
        y0, y1 = round(L.tela_y(g.y, self.h)), round(L.tela_y(g.y + g.h, self.h))
        r = QRect(x0, y0, x1 - x0, y1 - y0)
        cel = max(2, round(self.w / L.GRADE_W))
        p = self.p
        p.save()
        p.setClipRect(r, Qt.ClipOperation.IntersectClip)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for i in range(g.grade + 1):  # 0, 50 e 100% contínuas; as outras, pontilhadas
            cheia = i in (0, g.grade) or i * 2 == g.grade
            yy = y0 + round(i * (r.height() - 2) / g.grade)
            if cheia:
                p.fillRect(QRect(x0, yy, r.width(), 2), QColor(L.cor("grade", cx)))
                continue
            for xx in range(x0, x1, 3 * cel):
                p.fillRect(QRect(xx, yy, cel, 1), QColor(L.cor("grade", cx)))
        hist = g.caixa == "historico"
        vmax = 100.0 if hist else max([1.0] + [v for vs, _ in series for v in vs if v is not None]) * 1.1
        folga = 2 * cel  # para o ponto de agora caber inteiro
        for vals, c in series:
            n = max(120 if hist else 60, len(vals))
            if len([v for v in vals if v is not None]) < 2:
                continue
            dx = (r.width() - 1 - folga) / (n - 1)
            xs = r.right() - folga - dx * (len(vals) - 1)
            cor = QColor(L.cor(c, cx))
            pen = QPen(cor, max(2, round(3 * L.fator(self.w))))
            pen.setCapStyle(Qt.PenCapStyle.SquareCap)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            p.setPen(pen)
            trecho: list[QPointF] = []
            for i, v in enumerate(vals + [None]):
                if v is None:
                    if len(trecho) >= 2:
                        p.drawPolyline(trecho)
                    trecho = []
                    continue
                frac = max(0.0, min(1.0, float(v) / vmax))
                trecho.append(QPointF(round(xs + i * dx), round(r.bottom() - 2 - frac * (r.height() - 6))))
            if vals[-1] is not None:
                frac = max(0.0, min(1.0, float(vals[-1]) / vmax))
                y = round(r.bottom() - 2 - frac * (r.height() - 6))
                y = max(r.top() + cel, min(y, r.bottom() + 1 - cel))
                q = QRect(r.right() + 1 - 2 * cel, y - cel, 2 * cel, 2 * cel)
                p.fillRect(q.adjusted(-2, -2, 0, 2), QColor(MIOLO))
                p.fillRect(q, cor)
        p.restore()
        self.regs.append(Registro(g.caixa, r, "", "grafico"))

    def radio(self, news: list[tuple[str, str]]) -> None:
        if not news:
            for it in L.RADIO_VAZIO:
                self.texto(it, it.fixo, None)
            return
        x, y = L.RADIO_HORA
        hhmm, ttl = news[0]
        self.texto(L._t("radio", x, y, 2), hhmm, None)
        x, ate, ys = L.RADIO_NOVA
        self.bloco("radio", x, ys, ate, ttl, "tx")
        if len(news) > 1:
            x, ate, ys = L.RADIO_SEGUNDA
            self.bloco("radio", x, ys, ate, " ".join(news[1]), "mu")


def desenhar(p: QPainter, s: float, dados: dict, caixas=None) -> list[Registro]:
    """Pinta a tabela inteira (ou só as ``caixas``) e devolve o que pintou."""
    trocas.clear()
    snap = snapshot(dados)
    agora = dados.get("agora") or datetime.now()
    w, h = round(1920 * s), round(1080 * s)
    so = None if caixas is None else set(caixas)
    regs: list[Registro] = []
    t = p.worldTransform()
    p.save()
    p.resetTransform()
    p.translate(round(t.dx()), round(t.dy()))
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    tela = _Tela(p, w, h, regs)
    for it in L.TEXTOS:
        if so is not None and it.caixa not in so:
            continue
        if it.chave is None:
            tela.texto(it, it.fixo, None)
            continue
        s_, c = valor(it.chave, snap, dados, agora)
        x = None
        if it.chave.startswith("eixo.") and snap.history_axis and s_:
            g = next(g for g in L.GRAFICOS if g.caixa == "historico")
            x = g.x + snap.history_axis[int(it.chave.split(".")[1])][0] * g.w
        tela.texto(it, s_, c, x)
    for b in L.BARRAS:
        if so is None or b.caixa in so:
            tela.barra(b, fracao(b.chave, snap))
    for g in L.GRAFICOS:
        if so is None or g.caixa in so:
            tela.grafico(g, [(serie(k, snap, dados), c) for k, c in g.series])
    if so is None or "radio" in so:
        tela.radio(list(snap.news))
    if so is None or "player" in so:
        tela.player(snap.track)
    p.restore()
    return regs


# ------------------------------------------------------------------ dados de exemplo


def dados_exemplo() -> dict:
    """Uma tarde comum (os valores do layout.js)."""
    import math
    hist = {"cpu": [18 + 6 * math.sin(i / 7) for i in range(120)],
            "gpu": [45 + 25 * math.sin(i / 3) for i in range(120)],
            "ram": [40 + (i % 3) for i in range(120)]}
    return {
        "agora": datetime(2026, 11, 26, 16, 59, 52),
        "gaming": True, "cpu": 15, "cpu_temp": 44, "cpu_mhz": 4200, "gpu": 67, "gpu_temp": 49,
        "vram": 36, "vram_txt": "5.8/16G", "ram": 39, "ram_txt": "12.6/32G", "swap_used_gb": 3.1,
        "swap_total_gb": 17, "disk_pct": 63, "fps": 30,
        "net_down": 1400, "net_up": 508, "net_ip": "192.168.0.212", "net_gateway": "192.168.0.1",
        "net_dns": "100.100.100.100", "net_mac": "3C:7C:3F:A1:09:52", "net_ping": "12 MS",
        "net_series": [6, 5, 7, 6, 5, 6, 8, 6, 5, 7, 6, 5, 9, 7, 6, 5, 6, 70, 12, 6, 5, 6, 7, 6, 5, 8, 6, 5,
                       6, 7, 6, 5, 6, 22, 8, 6, 5, 6, 7, 6],
        "net_series_up": [3, 3, 4, 3, 3, 3, 4, 3, 3, 4, 3, 3, 5, 4, 3, 3, 3, 20, 5, 3, 3, 3, 4, 3, 3, 4, 3,
                          3, 3, 4, 3, 3, 3, 9, 4, 3, 3, 3, 4, 3],
        "history": hist,
        "history_axis": [(0.0, "16:00"), (0.25, "16:14"), (0.5, "16:29"), (0.75, "16:44"), (1.0, "16:59")],
        "specs": [("CPU", "Intel Core i5-11400F · 6C/12T"), ("GPU", "AMD Radeon RX 9060 XT · 16 GB"),
                  ("M/B", "Gigabyte Z490 AORUS PRO AX"), ("RAM", "32 GB"), ("OS", "Nobara Linux 44 · 7.2.9")],
        "pilots": [{"name": "DualSense", "battery": 100, "conn": "BT", "charging": True}],
        "track": None, "news": [], "momento": "jogando", "magui_state": "idle",
        "self_usage": SimpleNamespace(cpu_total=1, gpu=6, ram_mb=960, vram_mb=0),
        "events": ["jogo detectado: Hades II"],
    }


def dados_extremos() -> dict:
    """Os valores mais longos que a tela pode receber."""
    d = dados_exemplo()
    longo = "Notícia extraordinariamente comprida sobre a atualização gigantesca do kernel Linux " * 2
    d.update({
        "agora": datetime(2026, 12, 26, 23, 59, 59),  # SÁB, o dia com acento
        "cpu": 100, "cpu_temp": 999, "cpu_mhz": 99999, "gpu": 100, "gpu_temp": 999, "vram": 100,
        "vram_txt": "127.9/128G", "ram": 100, "ram_txt": "1023.9/1024G", "swap_used_gb": 999.9,
        "swap_total_gb": 1024, "disk_pct": 100, "fps": 9999,
        "net_down": 999.9e9, "net_up": 999.9e9, "net_ip": "255.255.255.255", "net_gateway": "255.255.255.254",
        "net_dns": "255.255.255.253", "net_mac": "FF:FF:FF:FF:FF:FF", "net_ping": "9999 MS",
        "history": {k: [100.0] * 120 for k in ("cpu", "gpu", "ram")},
        "history_axis": [(0.0, "23:00"), (0.25, "23:14"), (0.5, "23:29"), (0.75, "23:44"), (1.0, "23:59")],
        "specs": [("CPU", "AMD Ryzen Threadripper PRO 7995WX · 96C/192T @ 5.1 GHz"),
                  ("GPU", "NVIDIA GeForce RTX 5090 Founders Edition · 32 GB GDDR7"),
                  ("M/B", "ASUS ProArt X870E-CREATOR WIFI (BIOS 2603)"),
                  ("RAM", "1024 GB DDR5 6400 MT/s ECC Registered"),
                  ("OS", "Nobara Linux 44 (KDE Plasma Desktop Edition) · 7.2.9-200.nobara.fc44")],
        "pilots": [{"name": "DualSense Edge Wireless Controller", "battery": 100, "conn": "USB",
                    "charging": True},
                   {"name": "8BitDo Ultimate 2.4G Wireless Controller", "battery": 5, "conn": "BT"}],
        "track": {"title": "The Unforgiving Girl She Wants To Be (Remastered 2026 Deluxe Edition)",
                  "artist": "Hatsune Miku feat. Über Orquestra Sinfônica & Coral",
                  "album": "Greatest Hits Vol. 9999", "year": 2026, "position": 5999, "length": 5999,
                  "playing": True},
        "news": [("23:59", longo), ("23:58", "Ação, emoção e ÇÃÕÉ: " + longo)],
        "momento": "trabalhando_junto", "chip": "thinking", "chip_tool": "search",
        "led_on": True, "led_rgb": "#e070c0", "lm_on": True, "learning_sub": "ENGLISH · B2 · UNIT 12 REVIEW",
        "self_usage": SimpleNamespace(cpu_total=100, gpu=100, ram_mb=1048000, vram_mb=131000),
        "events": [f"evento comprido número {i} com muito texto" for i in range(12)],
    })
    return d

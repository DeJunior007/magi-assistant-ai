"""Santuário (SDD specs/santuario, T2): pinta os textos, as barras e os gráficos da tabela
``santuario_layout`` por cima das molduras, todos em MAGI Pixel (D7) e presos às caixas (D8).

``desenhar(p, s, dados, caixas=None)``: o painter vem como o da tela (base 1920 escalada por ``s``; a
translação dele é respeitada). Tudo é pintado em **px de tela** (``resetTransform``): a fonte sai em
múltiplos de 13 px (nítida), barras e gráficos em pixels retos, sem antialias, com as âncoras na grade
da arte. ``dados`` é um dicionário com as chaves do ``main_screen.Snapshot`` (``track`` e ``pilots``
podem ir como dict) mais ``agora`` (datetime) e os opcionais ``clima`` (``Topo.mostra``) ou ``clima_vis``,
``learning_sub`` e
``steam_troca`` (``Letreiro.mostra``) e ``estados`` (``estado_unidade``). ``caixas`` limita a pintura a esses
nomes de caixa (grupos sujos).

Devolve a lista de ``Registro`` (caixa, retângulo de tinta em px de tela, texto): é o que o
``hud/tools/santuario_check.py`` e os testes conferem. Valor que não cabe é cortado com "…";
caractere sem glifo na MAGI Pixel vira a letra base (Ñ → N) ou "?" e conta em ``trocas``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, fields
from datetime import datetime
from types import SimpleNamespace

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QRawFont

from . import energia as EN
from . import fonts
from . import learning_rodape as LR
from . import main_screen as ms
from . import radio_dial as RD
from . import santuario_clima_topo as CT
from . import santuario_estado as SE
from . import santuario_layout as L

NA = ms.NA
MIOLO = "#1a1245"  # o azul-noite do miolo das molduras: o anel do ponto de agora
VS15 = "︎"  # seletor de texto: o ⚡ sai da MAGI Pixel, não da fonte de emoji

STEAM = {"online": ("ONLINE ●", None), "offline": ("OFFLINE ○", "alerta"), "fechada": ("FECHADA ○", "mu"),
         "aberta": ("ABERTA ●", None)}

#: o estado de cada unidade: (em cima, a palavra, a cor) dos níveis 0, 1 e 2; fora do normal, a palavra é só o
#: limite que passou (``santuario_estado``; D6, opção C)
_TEMP = (("正常", "NORMAL", "ok"), ("温度", "80°+", "cr"), ("温度", "90°+", "alerta"))
ESTADOS = (_TEMP, _TEMP, (("正常", "NORMAL", "ok"), ("主記", "88%+", "cr"), ("主記", "95%+", "alerta")))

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


#: a marca na frente da CPU e da GPU, que só ocupa lugar
MARCA = re.compile(r"^(?:INTEL CORE|AMD RADEON|NVIDIA GEFORCE|INTEL|AMD|NVIDIA)\s+", re.I)


def curto(peca: str, v: str) -> str:
    """O nome da peça sem a marca, para caber na coluna ("INTEL CORE I5-…" → "I5-…"). Na placa-mãe, que vem
    como "fabricante modelo", sai a primeira palavra."""
    if peca == "M/B":
        return v.partition(" ")[2] or v
    return MARCA.sub("", v) if peca in ("CPU", "GPU") else v


def total(b: float) -> str:
    """Bytes em até 6 letras: "980 MB", "12.3 GB", "999 TB"."""
    for un in ("B", "KB", "MB", "GB", "TB"):
        if b < 999.5 or un == "TB":
            break
        b /= 1000
    return f"{b:.1f} {un}" if un in ("GB", "TB") and b < 99.95 else f"{min(b, 999):.0f} {un}"


def bateria(pl: ms.Pilot) -> float | None:
    try:
        return float(pl.battery)
    except (TypeError, ValueError):
        return None


def cor_bateria(pl: ms.Pilot) -> str | None:
    v = bateria(pl)
    return "alerta" if v is not None and v < 30 and not pl.charging else None


def _meio(a: str, b: str, f: float) -> str:
    """A cor entre ``a`` e ``b`` (nomes da paleta), em "#rrggbb"."""
    return L.misturar_hex(L.cor(a), L.cor(b), f)


def estado_unidade(u: int, campo: str, snap: ms.Snapshot, dados: dict) -> tuple[str, str, str]:
    """(texto do quadro, cor, texto inteiro) do estado da unidade ``u``: ``campo`` "k" (em cima) ou "v" (a
    palavra). ``dados["estados"]``: por unidade, (nível de antes, nível de agora, 0 a 1 da troca, tcham?);
    sem ele, o nível sai do valor. Na troca a cor muda aos poucos, a palavra vira letra por letra e um ◆
    corre na frente do kanji."""
    def do(n: int | None) -> tuple[str, str, str]:
        return ("", NA, L.NA_COR) if n is None else ESTADOS[u][n]

    if dados.get("estados"):
        antes, agora, f, tcham = dados["estados"][u]
    else:
        antes = agora = SE.nivel(u, SE.leitura(snap, u))
        f, tcham = 1.0, False
    de, para = do(antes), do(agora)
    cor = para[2] if f >= 1 else _meio(de[2], para[2], f)
    cheio = (de if f < .5 else para)[campo == "v"]
    if f < .5:
        return cheio[:round((1 - 2 * f) * len(cheio))], cor, cheio
    if campo == "v":
        return cheio[:round((2 * f - 1) * len(cheio))], cor, cheio
    if cheio and (f < 1 or tcham):
        return cheio[:tcham] + "◆", cor, cheio
    return cheio, cor, cheio


def valor(chave: str, snap: ms.Snapshot, dados: dict, agora: datetime) -> tuple[str, str | None]:
    """(texto, cor ou None = a do item) do dado ``chave``. Texto vazio = nada a pintar."""
    nome, _, resto = chave.partition(".")
    if nome == "clima":
        return valor_clima(resto, dados)
    if nome == "learning":  # (sem caixa no santuário desde 2026-12-06: o botão volta depois, noutro lugar)
        return "LEARNING", "pk" if snap.lm_on else None
    if chave == "rodape.direita":  # "LEARNING · META+M · …": a cor é a da palavra (o hover e o tcham)
        return LR.ROTULO + LR.SEP + L.RODAPE_DIREITA, dados.get("learning_cor")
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
    if nome in ("net_down", "net_up"):  # a velocidade de agora
        v = getattr(snap, nome)
        return ms.rate(v), None if v is not None else L.NA_COR
    if nome in ("net_ip", "net_gateway", "net_dns"):
        v = getattr(snap, nome)
        return (str(v), None) if v else (NA, L.NA_COR)
    if nome == "pico_rede":  # o maior dos 60 s, nas duas linhas: é a escala do gráfico
        vs = [v for v in (*snap.net_series, *snap.net_series_up) if v is not None]
        return (f"PICO {ms.rate(max(vs))}" if vs else ""), None
    if nome == "net_total":  # desde que o PC ligou (os contadores da placa de rede)
        if snap.net_total is None:
            return NA, L.NA_COR
        return "↓ {} ↑ {}".format(*(total(v) for v in snap.net_total)), None
    if nome == "steam":
        estado, f, tcham = dados.get("steam_troca") or (snap.steam, 1.0, False)
        txt, c = STEAM.get(estado, (NA, L.NA_COR))
        if tcham:
            return txt[:-1] + "◆", "ti"
        return txt[:round(f * len(txt))], c
    if nome == "energia":
        return valor_energia(resto, snap, dados)
    if nome == "estado":
        u, campo = resto.split(".")
        return estado_unidade(int(u), campo, snap, dados)[:2]
    if nome == "agora":  # a legenda do LOAD HISTORY, com o valor
        return f"{resto} {ms.num(getattr(snap, resto), suffix='%')}", None
    if nome == "eixo":
        axis = snap.history_axis
        i = int(resto)
        if not axis:
            return (NA, L.NA_COR) if i == 0 else ("", None)
        return (axis[i][1], None) if i < len(axis) else ("", None)
    if nome == "spec_so":  # só o sistema, sem a versão do kernel
        return str(dict(snap.specs).get("OS") or NA).split(" · ")[0], None
    if nome.startswith("spec_"):
        peca = nome[5:]
        txt = dict(snap.specs).get(peca)
        return (curto(peca, str(txt)), None) if txt else (NA, L.NA_COR)
    if nome == "piloto":
        i, campo = resto.split(".")
        pls = snap.pilots
        if int(i) >= len(pls):
            return ("VAZIO", "mu") if campo == "nome" else ("", None)
        pl = pls[int(i)]
        if campo == "nome":
            return pl.name, None
        if campo == "conn":
            return pl.conn, None
        raio = "⚡" + VS15 if pl.charging else ""
        return f"{raio}{ms.num(pl.battery, suffix='%')}", cor_bateria(pl)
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


def valor_clima(campo: str, dados: dict) -> tuple[str, str | None]:
    """O clima do topo (``santuario_clima_topo``): ``dados["clima"]`` é o ``Topo.mostra()`` do quadro (as
    letras e o tcham); sem ele, o ``Visual`` de ``dados["clima_vis"]`` parado (ou o "sem lugar")."""
    m = dados.get("clima")
    if m is not None:
        return m[campo]
    v = dados.get("clima_vis") or CT.Visual(fases=("SEM LUGAR NO CONFIG",))
    if campo == "cond":
        return v.cond, None
    if campo == "temp":
        return CT.graus(v.temp), L.NA_COR if v.temp is None else None
    return (v.fases[0] if v.fases else ""), None


def valor_energia(campo: str, snap: ms.Snapshot, dados: dict) -> tuple[str, str | None]:
    """Os pedaços da linha da energia. ``dados["energia_mostra"]`` (``energia.Mostrador.mostra``): (leitura do
    quadro, fração das letras, tcham?); ``dados["energia_fim"]`` (``Letreiro.mostra`` da fase do pedaço da
    direita: "kwh", "desde" ou "custo")."""
    lt, f, tcham = dados.get("energia_mostra") or (snap.energia, 1.0, False)
    tx = EN.textos(lt)
    sem = lt is None
    if campo == "rot":
        return "ENERGIA", "ti" if tcham else None
    if campo in ("agora", "media"):
        return EN.escrever(tx[campo], f, False), (L.NA_COR if sem else ("ti" if tcham else None))
    if tcham:  # campo "fim": o ◆ do tcham da aparição
        return "◆", "ti"
    fase, fg, tg = dados.get("energia_fim") or ("kwh", 1.0, False)
    s = tx.get(fase or "kwh") or tx["kwh"]
    cor = "ti" if tg else (L.NA_COR if sem or fase == "desde" else None)
    return EN.escrever(s, min(f, fg), False), cor


def fracao(chave: str, snap: ms.Snapshot) -> float | None:
    """Fração 0..1 de uma barra (None = sem dado: só o trilho)."""
    nome, _, resto = chave.partition(".")
    if nome == "unidade":
        u, j, _ = resto.split(".")
        pct = ms.unit_rows(snap)[int(u)][int(j)][1]
    elif nome == "piloto":
        i = int(resto.split(".")[0])
        pct = bateria(snap.pilots[i]) if i < len(snap.pilots) else None
    else:
        rows = ms.self_rows(snap)
        pct = rows[int(resto.split(".")[0])][2] if rows else None
    return None if pct is None else max(0.0, min(1.0, float(pct) / 100))


LEITURA = (1, 1, 0)  # a linha de cada unidade que é a leitura do estado: TEMP, TEMP e RAM


def quente_barra(chave: str, snap: ms.Snapshot, dados: dict) -> str | None:
    """A cor do estado (80°+, 90°+…) para a barra da leitura da unidade quando ele subiu; None no normal. O
    tema diz quanto ela pesa (``L.cor_quente``): nos de hoje, nada."""
    nome, _, resto = chave.partition(".")
    if nome != "unidade":
        return None
    u, j = (int(x) for x in resto.split(".")[:2])
    if j != LEITURA[u]:
        return None
    n = dados["estados"][u][1] if dados.get("estados") else SE.nivel(u, SE.leitura(snap, u))
    return ESTADOS[u][n][2] if n else None


def cor_barra(chave: str, snap: ms.Snapshot) -> str | None:
    """A cor que troca a da tabela (a bateria fraca)."""
    nome, _, resto = chave.partition(".")
    i = int(resto.split(".")[0]) if nome == "piloto" else 0
    return cor_bateria(snap.pilots[i]) if nome == "piloto" and i < len(snap.pilots) else None


def serie(chave: str, snap: ms.Snapshot, dados: dict) -> list[float | None]:
    if chave.startswith("history."):
        return list(snap.history.get(chave.split(".")[1]) or [])
    return list(getattr(snap, chave) or [])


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


def learning_rodape(w: int, h: int) -> tuple[QRect, int, int, int]:
    """O LEARNING do rodapé na tela ``w``×``h``: (a caixa de clique em px de tela, o x dele, o x do resto,
    a linha de base). A mesma conta da pintura (``_Tela.rodape_direita``)."""
    it = next(t for t in L.TEXTOS if t.chave == "rodape.direita")
    px = L.px_fonte(it.pontos, w)
    fm = QFontMetrics(fonts.font("pixel", px))
    resto = limpar((LR.SEP + L.RODAPE_DIREITA).upper())
    xr = L.grade_x(it.x, w) - fm.horizontalAdvance(resto)
    xl = xr - fm.horizontalAdvance(LR.ROTULO)
    base = round(L.tela_y(it.y, h) + 9 * (px / L.PX_PONTO) / 2)
    folga = px // 2  # o clique pega um pouco em volta das letras
    direita = xr + fm.horizontalAdvance(" ") // 2  # à direita, só até o meio do espaço antes do "·"
    caixa = QRect(xl - folga, base - fm.ascent() - folga, direita - (xl - folga),
                  fm.ascent() + fm.descent() + 2 * folga)
    return caixa, xl, xr, base


class _Tela:
    def __init__(self, p: QPainter, w: int, h: int, regs: list[Registro]):
        self.p, self.w, self.h, self.regs = p, w, h, regs

    def rodape_direita(self, it: L.Texto, cor: str | None) -> None:
        """"LEARNING · META+M · CONDESSA · PIXEL EDITION" alinhado à direita: a palavra na ``cor`` (a do
        hover; None = a do rodapé), o resto na do rodapé."""
        cx = L.CAIXAS[it.caixa]
        _, xl, xr, base = learning_rodape(self.w, self.h)
        px = L.px_fonte(it.pontos, self.w)
        fm = QFontMetrics(fonts.font("pixel", px))
        self.p.setFont(fonts.font("pixel", px))
        fixo = L.cor(it.cor, cx)
        resto = limpar((LR.SEP + L.RODAPE_DIREITA).upper())
        for x, s, hexa in ((xl, LR.ROTULO, cor or fixo), (xr, resto, fixo)):
            hexa = hexa if hexa.startswith("#") else L.cor(hexa, cx)
            self.p.setPen(QColor(hexa))
            self.p.drawText(QPoint(x, base), s)
            tinta = fm.tightBoundingRect(s).translated(x, base)
            self.regs.append(Registro(it.caixa, tinta, s, px=px, cor=hexa, pedido=s))

    def caixa(self, nome: str) -> tuple[int, int, int, int]:
        return L.caixa_tela(L.CAIXAS[nome], self.w, self.h)

    def texto(self, it: L.Texto, s: str, cor: str | None, x: float | None = None, cheio: str = "") -> None:
        """``cheio``: o texto inteiro do centrado que ainda está sendo escrito (as letras não andam)."""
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
            xx = min(max(round(ax - max(adv, fm.horizontalAdvance(cheio)) / 2), x0), x1 - adv)
        dot = px / L.PX_PONTO
        base = round(L.tela_y(it.y, self.h) + 9 * dot / 2)
        self.p.setFont(fonts.font("pixel", px))
        hexa = L.cor(cor or it.cor, cx, "linha" if it.fixo in L.MARCAS_DE_LINHA else "texto")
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
        self.p.fillRect(r, QColor(L.cor("fundo", papel="barra")))
        f = min(1.0, max(0.0, (t.position or 0) / t.length)) if t.length else 0.0
        cheio = min(r.width(), round(r.width() * f / cel) * cel)
        if cheio:
            self.p.fillRect(QRect(bx0, r.y(), cheio, 2 * cel), QColor(L.cor("pk", papel="barra")))
        self.regs.append(Registro("player", r, "", "barra"))
        self.texto(L._t("player", x, c["tempos"], 2, cor="mu"), ms.mmss(t.position), None)
        self.texto(L._t("player", direita, c["tempos"], 2, cor="mu", alinha="r"), ms.mmss(t.length), None)

    def barra(self, b: L.Barra, v: float | None, cor: str | None = None, quente: str | None = None) -> None:
        cx = L.CAIXAS[b.caixa]
        x0, x1 = L.grade_x(b.x, self.w), L.grade_x(b.x + b.w, self.w)
        hh = max(2, round(b.celulas * self.w / L.GRADE_W))
        y0 = round(L.tela_y(b.y, self.h) - hh / 2)
        trilho = QRect(x0, y0, x1 - x0, hh)
        self.p.fillRect(trilho, QColor(L.cor("fundo", cx, "barra")))
        if v is not None:
            cel = round(b.w * L.GRADE_W / L.MOCK_W)  # largura em células da arte
            n = max(round(max(v, b.minimo) * cel), 1 if v > 0 or b.minimo else 0)
            if n:
                fim = x0 + round(min(n, cel) * self.w / L.GRADE_W)
                hexa = L.cor(cor, cx, "barra") if cor else L.cor_quente(b.cor, quente, cx) if quente else \
                    L.cor(b.cor, cx, "barra")
                self.p.fillRect(QRect(x0, y0, min(fim, x1) - x0, hh), QColor(hexa))
        self.regs.append(Registro(b.caixa, trilho, "", "barra"))

    def _tracar(self, r: QRect, cheia: bool, cx: L.Caixa) -> None:
        """Um traço da grade: cheio ou pontilhado na célula da arte."""
        cor = QColor(L.cor("grade", cx, "linha"))
        if cheia:
            self.p.fillRect(r, cor)
            return
        cel = max(2, round(self.w / L.GRADE_W))
        for xx in range(r.left(), r.right() + 1, 3 * cel):
            self.p.fillRect(QRect(xx, r.y(), min(cel, r.right() + 1 - xx), r.height()), cor)

    def linha(self, ln: L.Linha) -> None:
        x0, y0 = L.grade_x(ln.x, self.w), round(L.tela_y(ln.y, self.h))
        if ln.vertical:
            r = QRect(x0, y0, 2, round(L.tela_y(ln.y + ln.comp, self.h)) - y0)
        else:
            r = QRect(x0, y0, L.grade_x(ln.x + ln.comp, self.w) - x0, 2 if ln.cheia else 1)
        self._tracar(r, ln.cheia, L.CAIXAS[ln.caixa])
        self.regs.append(Registro(ln.caixa, r, "", "linha"))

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
        for i in range(g.grade + 1 if g.grade else 0):  # 0, 50 e 100% contínuas; as outras, pontilhadas
            cheia = i in (0, g.grade) or i * 2 == g.grade
            yy = y0 + round(i * (r.height() - 2) / g.grade)
            self._tracar(QRect(x0, yy, r.width(), 2 if cheia else 1), cheia, cx)
        hist = g.caixa in ("historico", "spec")
        vmax = 100.0 if hist else max([1.0] + [v for vs, _ in series for v in vs if v is not None]) * 1.1
        folga = 2 * cel  # para o ponto de agora caber inteiro
        self._buracos(r, series, 120 if hist else 60, folga, cx)
        for vals, c in series:
            n = max(120 if hist else 60, len(vals))
            if len([v for v in vals if v is not None]) < 2:
                continue
            dx = (r.width() - 1 - folga) / (n - 1)
            xs = r.right() - folga - dx * (len(vals) - 1)
            cor = QColor(L.cor(c, cx, "linha"))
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

    def _buracos(self, r: QRect, series: list[tuple[list, str]], n_min: int, folga: int, cx: L.Caixa) -> None:
        """O tempo em que o HUD esteve fechado (``graficos_estado``: todas as séries ``None`` entre pontos):
        uma faixa apagada na cor da grade, com as bordas pontilhadas. Não liga o antes ao depois e não finge
        que era zero."""
        vals = [vs for vs, _ in series if vs]
        if not vals:
            return
        m = max(len(v) for v in vals)
        n = max(n_min, m)
        dx = (r.width() - 1 - folga) / (n - 1)
        xs = r.right() - folga - dx * (m - 1)

        def vazio(i: int) -> bool:  # i no comprimento da maior série (as outras alinhadas à direita)
            return all(i - (m - len(v)) < 0 or v[i - (m - len(v))] is None for v in vals)

        cel = max(2, round(self.w / L.GRADE_W))
        cor = QColor(L.cor("grade", cx))
        fundo = QColor(cor)
        fundo.setAlpha(70)
        i, visto = 0, False
        while i < m:
            if not vazio(i):
                visto, i = True, i + 1
                continue
            j = i
            while j < m and vazio(j):
                j += 1
            if visto and j < m and j - i >= 2:  # entre pontos, de 2 intervalos para cima
                x0, x1 = round(xs + (i - 1) * dx), round(xs + j * dx)
                self.p.fillRect(QRect(x0, r.top(), x1 - x0, r.height()), fundo)
                for x in (x0, x1 - 1):
                    for y in range(r.top(), r.bottom() + 1, 3 * cel):
                        self.p.fillRect(QRect(x, y, 1, min(cel, r.bottom() + 1 - y)), cor)
            i = j

    # ------------------------------------------------------------ RÁDIO AYANAMI (o dial de sintonia)

    def _rx(self, x: float) -> int:
        return L.grade_x(L.qx(x), self.w)

    def _ry(self, y: float) -> int:
        return round(L.tela_y(L.qy(y), self.h))

    def radio(self, vis: RD.Visual, pags: dict[str, tuple]) -> None:
        """A página da estação no ar (e a que sai, na troca), a estática, o tcham, o ❚❚ e a escala."""
        p = self.p
        if vis.pausado:
            self._radio_pausa()
        if vis.atual is None:
            for it in L.RADIO_VAZIO:
                self.texto(it, it.fixo, None)
        else:
            if vis.sai is not None and vis.alfa_sai > 0 and vis.sai in pags:
                p.save()
                p.setOpacity(vis.alfa_sai)
                self._radio_pagina(pags[vis.sai], vis.desvio, 0.0)
                p.restore()
            titulo = None
            if vis.alfa_entra > 0 and vis.atual in pags:
                p.save()
                p.setOpacity(vis.alfa_entra)
                titulo = self._radio_pagina(pags[vis.atual], vis.desvio, vis.clarao)
                p.restore()
            if vis.estatica > 0:
                self._radio_estatica(vis.estatica, vis.semente)
            if vis.faiscas is not None and titulo is not None:
                self._radio_faiscas(vis.faiscas, titulo)
        self._radio_escala(vis)

    def _radio_pagina(self, linhas: tuple, dx: int, clarao: float) -> QRect | None:
        """A primeira linha é o título da página: no tcham ela acende (clarão branco, depois rosado).
        Devolve a tinta do título (as faíscas ficam em volta dela)."""
        x, ate = L.RADIO_COL
        ys = L.RADIO_LINHAS
        titulo = None
        for i, (s, cor) in enumerate(linhas):
            if s == "@bloco":  # o texto da manchete nas linhas que sobram
                self.bloco("radio", x + dx, ys[i:], ate, cor, "tx")
                break
            if s == "@anilhas":
                self._radio_anilhas(x + dx, ys[i], *cor)
                continue
            if clarao > 0 and i == 0:
                cor = "#ffffff" if clarao > 0.5 else "#ffd8f0"
            antes = len(self.regs)
            self.texto(L._t("radio", x + dx, ys[i], 2, cor=cor, ate=ate), s, None)
            if i == 0 and len(self.regs) > antes:
                titulo = QRect(self.regs[-1].rect)
        return titulo

    def _radio_anilhas(self, x: float, y: float, feitos: int, total: int) -> None:
        """Os treinos da semana como anilhas: cheias as feitas. Até 7; o número ao lado."""
        p, k = self.p, L.fator(self.w)
        cx_ = L.CAIXAS["radio"]
        anel, miolo = QColor(L.cor("tx", cx_)), QColor(L.cor("mu", cx_))
        cheia = QColor(L.cor("pk", cx_))
        n = max(0, min(total, 7))
        r, passo = max(3, round(7 * k)), max(8, round(20 * k))
        x0, yc = self._rx(x) + r + 1, self._ry(y)
        for i in range(n):
            cx = x0 + i * passo
            if i < feitos:
                p.setBrush(cheia)
            else:
                p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(anel, max(1, round(2 * k))))
            p.drawEllipse(QPoint(cx, yc), r, r)
            m = max(1, round(1.5 * k))
            p.fillRect(QRect(cx - m, yc - m, 2 * m, 2 * m), miolo)
        p.setBrush(Qt.BrushStyle.NoBrush)
        xq = x + n * 20 * 1.0 + 4
        self.texto(L._t("radio", xq, y, 2, ate=L.RADIO_COL[1]), f"{feitos}/{total}", None)
        self.regs.append(Registro("radio", QRect(x0 - r, yc - r, n * passo, 2 * r + 1), "", "anilhas"))

    def _radio_estatica(self, forca: float, semente: int) -> None:
        """O chiado da sintonia: células da arte em tons da madeira e do texto, e faixas que correm."""
        import random

        rnd = random.Random(semente)
        cx_ = L.CAIXAS["radio"]
        cores = [QColor(L.cor("tx", cx_)), QColor(L.cor("mu", cx_)), QColor("#5a3448"), QColor("#3b2236"),
                 QColor("#8a5a6a")]
        x0, y0, x1, y1 = L.RADIO_ESTATICA
        X0, Y0, X1, Y1 = self._rx(x0), self._ry(y0), self._rx(x1), self._ry(y1)
        cel = max(2, round(self.w / L.GRADE_W))
        for y in range(Y0, Y1, cel):
            if rnd.random() < 0.18 * forca:
                c = QColor(rnd.choice(cores))
                c.setAlpha(round(140 * forca))
                self.p.fillRect(QRect(X0, y, X1 - X0, cel), c)
            for x in range(X0, X1, cel):
                if rnd.random() < 0.35 * forca:
                    c = QColor(rnd.choice(cores))
                    c.setAlpha(round(200 * forca))
                    self.p.fillRect(QRect(x, y, cel, cel), c)

    def _radio_faiscas(self, t: float, titulo: QRect) -> None:
        """O tcham: quatro cruzinhas nos cantos do título da página (fora das letras), abrindo e sumindo."""
        k = L.fator(self.w)
        c = QColor("#ffffff")
        c.setAlpha(round(255 * (1 - t)))
        x0 = self.caixa("radio")[0]
        m = round(8 * k)  # o raio maior: as de dentro da caixa nunca saem dela
        cantos = ((titulo.left() + 2 * m, titulo.top() - m), (titulo.right() + m, titulo.top() - m // 2),
                  (titulo.right() + m, titulo.bottom() + m), (titulo.left() + m, titulo.bottom() + m))
        for X, Y in cantos:
            X = max(X, x0 + m)
            r, g = round((3 + 5 * t) * k), max(1, round(2 * k))
            self.p.fillRect(QRect(X - r, Y, 2 * r + 1, g), c)
            self.p.fillRect(QRect(X, Y - r, g, 2 * r + 1), c)

    def _radio_pausa(self) -> None:
        x0, y0, x1, y1 = L.RADIO_PAUSA
        X0, Y0, X1, Y1 = self._rx(x0), self._ry(y0), self._rx(x1) + 1, self._ry(y1)
        larg = max(2, (X1 - X0) * 2 // 7)
        c = QColor(L.cor("pk", L.CAIXAS["radio"]))
        self.p.fillRect(QRect(X0, Y0, larg, Y1 - Y0), c)
        self.p.fillRect(QRect(X1 - larg, Y0, larg, Y1 - Y0), c)
        self.regs.append(Registro("radio", QRect(X0, Y0, X1 - X0, Y1 - Y0), "", "pausa"))

    def _radio_escala(self, vis: RD.Visual) -> None:
        """A escala com os riscos, os nomes das estações (a do ar acesa, as fora do ar apagadas) e o
        ponteiro."""
        p, k = self.p, L.fator(self.w)
        cx_ = L.CAIXAS["radio"]
        x0, x1, y = L.RADIO_ESCALA
        X0, X1, Y = self._rx(x0), self._rx(x1), self._ry(y)
        linha = QColor("#c49a86")
        risco = QColor("#a87e72")
        g = max(1, round(2 * k))
        p.fillRect(QRect(X0, Y, X1 - X0, g), linha)
        passo = 8
        for i, x in enumerate(range(x0, x1 + 1, passo)):
            alto = round((5 if i % 5 == 0 else 2) * k) or 1
            X = self._rx(x)
            p.fillRect(QRect(X, Y - alto, g, alto), risco)
        for est, (x, alinha, _) in zip(RD.ESTACOES, L.RADIO_ESTACOES, strict=True):
            no_ar = est in vis.no_ar
            p.save()
            if est == vis.atual:
                cor = "tx"
            else:
                cor = "mu"
                p.setOpacity(0.6 if no_ar else 0.28)
            self.texto(L._t("radio", x, L.RADIO_ROTULO_Y, 2, cor=cor, alinha=alinha), RD.ROTULOS[est], None)
            p.restore()
        if vis.atual is None:
            return
        xs = [c for _, _, c in L.RADIO_ESTACOES]
        i = max(0.0, min(len(xs) - 1.0, vis.agulha))
        j = min(int(i), len(xs) - 2)
        xa = xs[j] + (xs[j + 1] - xs[j]) * (i - j)
        X = round(L.tela_x(L.qx(xa), self.w))
        pk = QColor(L.cor("pk", cx_))
        brilho = QColor(pk)
        brilho.setAlpha(60)
        topo, base = self._ry(y - 13), self._ry(y + 8)
        larg = max(1, round(1.5 * k))
        p.fillRect(QRect(X - 2 * larg, topo + 2, 4 * larg + 1, base - topo - 2), brilho)
        p.fillRect(QRect(X - larg, topo, 2 * larg + 1, base - topo), pk)
        t = max(2, round(5 * k))
        for d in range(t):  # o triângulo no topo
            p.fillRect(QRect(X - t + d, topo - t + d, 2 * (t - d) + 1, 1), pk)
        tinta = QRect(X - t, topo - t, 2 * t + 1, base - topo + t)
        self.regs.append(Registro("radio", tinta, "", "ponteiro"))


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
    for ln in L.LINHAS:
        if so is None or ln.caixa in so:
            tela.linha(ln)
    for it in L.TEXTOS:
        if so is not None and it.caixa not in so:
            continue
        if it.chave is None:
            tela.texto(it, it.fixo, None)
            continue
        if it.chave == "rodape.direita":
            tela.rodape_direita(it, dados.get("learning_cor"))
            continue
        s_, c = valor(it.chave, snap, dados, agora)
        x = None
        if it.chave.startswith("eixo.") and snap.history_axis and s_:
            g = next(g for g in L.GRAFICOS if g.caixa == "historico")
            x = g.x + snap.history_axis[int(it.chave.split(".")[1])][0] * g.w
        cheio = ""
        if it.chave.startswith("estado."):
            cheio = estado_unidade(int(it.chave[7]), it.chave[9:], snap, dados)[2]
        tela.texto(it, s_, c, x, cheio)
    for b in L.BARRAS:
        if so is None or b.caixa in so:
            tela.barra(b, fracao(b.chave, snap), cor_barra(b.chave, snap), quente_barra(b.chave, snap, dados))
    for g in L.GRAFICOS:
        if so is None or g.caixa in so:
            tela.grafico(g, [(serie(k, snap, dados), c) for k, c in g.series])
    if so is None or "radio" in so:
        pags = dados.get("radio_paginas")
        if pags is None:
            pags = RD.paginas(dados.get("gym"), list(snap.news))
        vis = dados.get("radio_vis") or RD.parado(tuple(pags))
        tela.radio(vis, pags)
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
        "net_down": 1400, "net_up": 508, "net_total": (12.3e9, 1.1e9), "steam": "online",
        "net_ip": "10.0.0.24", "net_gateway": "10.0.0.1", "net_dns": "10.0.0.1",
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
        "energia": EN.Leitura(142.0, 118.0, 1.42, None, 64.0, 30.0, True,
                              datetime(2026, 11, 26, 8, 3).timestamp(), tensao=EN.TENSAO_V),
        "clima_vis": CT.Visual("chuva", 3, "CHUVA FRACA", 24.0, ("1,6 MM/H · CHANCE 70%",), True),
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
        "net_down": 999.9e9, "net_up": 999.9e9, "net_total": (999e15, 999e15), "steam": "offline",
        "net_ip": "255.255.255.255", "net_gateway": "255.255.255.254",
        "net_dns": "255.255.255.253", "net_series": [999.9e9] * 60, "net_series_up": [999.9e9] * 60,
        "history": {k: [100.0] * 120 for k in ("cpu", "gpu", "ram")},
        "energia": EN.Leitura(9999.0, 9999.0, 9999.0, 99999.99, 999.0, 999.0, True,
                              datetime(2026, 12, 26, 23, 59).timestamp(), tensao=100.0),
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
        "clima_vis": CT.Visual("trovoada", 5, "CHUVA MODERADA", -88.0, ("99,9 MM/H · CHANCE 100%",), True),
    })
    return d

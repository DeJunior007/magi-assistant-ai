"""A visão geral da ACADEMIA (o clique na RÁDIO AYANAMI; conceito C aprovado pelo Pedro em 2026-12-10, prévias
``condessa-pet/pixel-art/aprovacao/radio-estudos/12-visao-geral-*.png``).

Abre no lugar do painel do MELCHIOR (por cima do quarto, ✕ fechar, fecha sozinho em 45 s), em MAGI Pixel:

- à esquerda, a ficha de hoje: os exercícios na ordem, com as séries feitas em barra e "4×6-8" (sem kg), e o
  cardio; no descanso, a caminhada e o próximo treino em tom apagado;
- à direita, a semana do plano em anilhas (cheia = feito, anel duplo = hoje, × = faltou, ponto = descanso), a
  trilha S1–S8, o nível com a barra de XP, o último PR e a articulação.

Nada aparece seco: o painel abre vindo do lado da rádio, as linhas entram uma a uma (40 ms entre elas), a
barra de XP enche e termina no tcham (clarão de 40 ms e faíscas), e a anilha de hoje pulsa em degraus.

``pintar(p, r, v, t, largura)`` pinta em px de tela (``r`` é o retângulo do painel no dispositivo); ``t`` é o
tempo desde que o painel abriu (ou desde que os dados chegaram).
"""

from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen

from . import fonts
from . import gym_hoje as G
from . import santuario_layout as L

#: o painel da prévia (em QHD): as posições abaixo são relativas a ele e escalam com o retângulo de verdade
REF_W, REF_H = 1294, 774
DIA_COR = {"A": "#ff5c50", "B": "#5b9bff", "C": "#ffcc33", "D": "#4cc562", "E": "#f0a0d0", "F": "#a2dbff"}
MIOLO = "#141026"
NOME_DIA = {0: "DOM", 1: "SEG", 2: "TER", 3: "QUA", 4: "QUI", 5: "SEX", 6: "SÁB"}
NOME_DIA_LONGO = {0: "DOMINGO", 1: "SEGUNDA", 2: "TERÇA", 3: "QUARTA", 4: "QUINTA", 5: "SEXTA", 6: "SÁBADO"}
ESTADO_JUNTA = {"ok": "OK", "incomodo": "INCÔMODO", "dor": "DOR"}

ABRIR_S = 0.18  # o painel abrindo do lado da rádio
LINHA_S = 0.04  # entre uma linha e a seguinte
FADE_S = 0.12  # cada linha aparecendo
XP_INICIO, XP_DUR = 0.55, 0.40  # a barra de XP enchendo
CLARAO_S = 0.04
FAISCAS_S = 0.32
PULSO_S = 0.25  # o degrau do pulso da anilha de hoje
ANIM_FIM = XP_INICIO + XP_DUR + FAISCAS_S


def animando(t: float) -> bool:
    """Ainda há quadro de animação (abrir, linhas, XP, faíscas); depois, só o pulso em degraus."""
    return t < ANIM_FIM


def _ease_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _alfa_linha(t: float, i: int) -> float:
    return max(0.0, min(1.0, (t - ABRIR_S - LINHA_S * i) / FADE_S))


class _P:
    """O pincel do painel: as posições da prévia (QHD) escaladas para o retângulo de verdade."""

    def __init__(self, p: QPainter, r: QRect, largura: int) -> None:
        self.p, self.r = p, r
        self.kx, self.ky = r.width() / REF_W, r.height() / REF_H
        self.px = L.px_fonte(2, largura)
        self.px_titulo = L.px_fonte(3, largura)
        self.px_mini = L.px_fonte(1, largura)
        self.k = largura / L.QHD_W
        self.alfa = 1.0

    def x(self, v: float) -> int:
        return self.r.left() + round(v * self.kx)

    def y(self, v: float) -> int:
        return self.r.top() + round(v * self.ky)

    def cor(self, c: str, a: float = 1.0) -> QColor:
        q = QColor(L.PALETA.get(c, c))
        q.setAlphaF(max(0.0, min(1.0, q.alphaF() * a * self.alfa)))
        return q

    def texto(
        self,
        x: float,
        y: float,
        s: str,
        cor: str = "tx",
        px: int | None = None,
        alinha: str = "l",
        ate: float | None = None,
        a: float = 1.0,
    ) -> int:
        """``x``/``y`` na prévia (``y`` é o centro da linha); ``ate`` corta com "…". Devolve a largura."""
        px = px or self.px
        f = fonts.font("pixel", px)
        fm = QFontMetrics(f)
        s = s.upper()
        if ate is not None:
            s = fm.elidedText(s, Qt.TextElideMode.ElideRight, max(0, self.x(ate) - self.x(x)))
        w = fm.horizontalAdvance(s)
        X = self.x(x)
        if alinha == "r":
            X -= w
        elif alinha == "c":
            X -= w // 2
        self.p.setFont(f)
        self.p.setPen(self.cor(cor, a))
        dot = px / L.PX_PONTO
        self.p.drawText(QPoint(X, round(self.y(y) + 9 * dot / 2)), s)
        return w

    def barra(
        self, x: float, y: float, w: float, h: float, n: int, acesos: float, cor: str, a: float = 1.0
    ) -> None:
        """``n`` segmentos; ``acesos`` pode ser fracionado (a barra enchendo)."""
        if n <= 0:
            return
        gap = max(2, round(4 * self.k))
        X0, W = self.x(x), round(w * self.kx)
        sw = (W - gap * (n - 1)) / n
        for i in range(n):
            q = QRect(round(X0 + i * (sw + gap)), self.y(y), max(1, round(sw)), max(2, round(h * self.ky)))
            self.p.fillRect(q, self.cor("fundo", a))
            parte = max(0.0, min(1.0, acesos - i))
            if parte > 0:
                self.p.fillRect(
                    QRect(q.x(), q.y(), max(1, round(q.width() * parte)), q.height()), self.cor(cor, a)
                )

    def anel(
        self,
        cx: float,
        cy: float,
        raio: float,
        cor: str,
        cheio: bool = False,
        largura: float = 3,
        a: float = 1.0,
    ) -> None:
        c = self.cor(cor, a)
        rr = max(2, round(raio * self.k))
        self.p.setPen(QPen(c, max(1, round(largura * self.k))))
        self.p.setBrush(c if cheio else Qt.BrushStyle.NoBrush)
        self.p.drawEllipse(QPoint(self.x(cx), self.y(cy)), rr, rr)
        self.p.setBrush(Qt.BrushStyle.NoBrush)

    def cruz(self, cx: int, cy: int, raio: int, a: float) -> None:
        c = self.cor("#ffffff", a)
        g = max(1, round(2 * self.k))
        self.p.fillRect(QRect(cx - raio, cy, 2 * raio + 1, g), c)
        self.p.fillRect(QRect(cx, cy - raio, g, 2 * raio + 1), c)


def _data_curta(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}" if len(iso) >= 10 else iso


def _reps(it: G.Item) -> str:
    a, b = it.reps
    return f"{it.series}×{a}" if a == b else f"{it.series}×{a}-{b}"


def _linhas_esquerda(v: G.Visao) -> tuple[str, str, list[tuple], str]:
    """(cabeçalho, o lado direito dele, as linhas, o rodapé).

    Cada linha: (nome, séries, feitas, o texto da direita, apagada)."""
    h = v.resumo
    linhas: list[tuple] = []
    if h.dia == "R":
        cab, cab_dir = "HOJE: DESCANSO", f"SEMANA {h.ciclo_semana} DE 8"
        for tipo, minutos, _quando in v.cardio:
            linhas.append((f"{tipo} · {minutos} min", 4, 0, f"{minutos} MIN", False))
        if not v.cardio:
            linhas.append(("Descanso livre", 0, 0, "", False))
        rodape = f"{h.feitos} DE {h.planejados} TREINOS NA SEMANA"
    else:
        cab = f"TREINO {h.dia} · {h.titulo}" + (" · FEITO" if h.feito else "")
        cab_dir = f"~{v.minutos} MIN" if v.minutos else ""
        for it in v.itens:
            linhas.append((it.nome, it.series, it.feitas, _reps(it), False))
        for tipo, minutos, quando in v.cardio:
            nome = f"{tipo} · pós-treino" if quando == "pos_treino" else tipo
            linhas.append((nome, 4, 4 if h.feito else 0, f"{minutos} MIN", False))
        feitas = sum(i.feitas for i in v.itens)
        total = sum(i.series for i in v.itens)
        rodape = f"{feitas} DE {total} SÉRIES FEITAS"
    if v.proximo is not None:
        quando = NOME_DIA_LONGO.get(_dia_semana(v.proximo.data, v), _data_curta(v.proximo.data))
        linhas.append((f"Próximo: treino {v.proximo.dia} · {v.proximo.titulo}", 0, 0, quando, True))
        for it in v.proximo.itens:
            linhas.append((it.nome, 0, 0, _reps(it), True))
    return cab, cab_dir, linhas[:8], rodape


def _dia_semana(data: str, v: G.Visao) -> int:
    for d in v.dias:
        if d.data == data:
            return d.dia_semana
    try:
        return (dt.date.fromisoformat(data).weekday() + 1) % 7
    except ValueError:
        return -1


def pintar(p: QPainter, r: QRect, v: G.Visao | None, t: float, largura: int, falhou: bool = False,
           lida_em: dt.datetime | None = None) -> None:
    """O painel inteiro, no momento ``t`` da animação. ``falhou`` com uma visão antiga: ela fica, com a hora
    em que foi lida (``lida_em``)."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    abre = _ease_out(t / ABRIR_S)
    larg = max(1, round(r.width() * abre))
    p.setClipRect(QRect(r.right() + 1 - larg, r.top(), larg, r.height()), Qt.ClipOperation.IntersectClip)
    pc = _P(p, r, largura)
    dia = v.resumo.dia if v is not None else "R"
    ac = DIA_COR.get(dia, L.PALETA["pk"])
    fundo = QColor(MIOLO)
    fundo.setAlpha(242)
    p.fillRect(r, fundo)
    b = max(2, round(3 * pc.k))
    borda = pc.cor(ac, 0.67)
    for q in (
        QRect(r.left(), r.top(), r.width(), b),
        QRect(r.left(), r.bottom() + 1 - b, r.width(), b),
        QRect(r.left(), r.top(), b, r.height()),
        QRect(r.right() + 1 - b, r.top(), b, r.height()),
    ):
        p.fillRect(q, borda)
    pc.texto(32, 46, "ACADEMIA", ac, pc.px_titulo)
    if v is not None and falhou and lida_em is not None:
        pc.texto(230, 48, f"SEM SINAL · LIDO {lida_em:%d/%m} ÀS {lida_em:%H:%M}", "ay", ate=900)
    else:
        pc.texto(230, 48, "訓練 · TREINO DE HOJE E A SEMANA", "mu", ate=900)
    pc.texto(REF_W - 32, 46, "✕ FECHAR · 閉じる", "tx", alinha="r")
    p.fillRect(
        QRect(pc.x(32), pc.y(84), pc.x(REF_W - 32) - pc.x(32), max(1, round(2 * pc.k))), pc.cor("grade")
    )
    if v is None:
        msg = "SEM SINAL DA ACADEMIA" if falhou else "SINTONIZANDO" + "." * (1 + int(t * 3) % 3)
        pc.texto(REF_W / 2, REF_H / 2, msg, "mu", alinha="c")
        p.restore()
        return
    _esquerda(pc, v, t, ac)
    p.fillRect(
        QRect(pc.x(810), pc.y(104), max(1, round(2 * pc.k)), pc.y(REF_H - 36) - pc.y(104)), pc.cor("grade")
    )
    _direita(pc, v, t, ac)
    p.restore()


def _esquerda(pc: _P, v: G.Visao, t: float, ac: str) -> None:
    L0, L1 = 32, 770
    cab, cab_dir, linhas, rodape = _linhas_esquerda(v)
    a = _alfa_linha(t, 0)
    pc.texto(L0, 124, cab, "tx", ate=(L1 - 160) if cab_dir else L1, a=a)
    if cab_dir:
        pc.texto(L1, 124, cab_dir, "mu", alinha="r", a=a)
    y = 180
    for i, (nome, series, feitas, direita, apagada) in enumerate(linhas):
        a = _alfa_linha(t, i + 1)
        if a <= 0:
            break
        dx = round(12 * (1 - a))
        if i % 2 == 0 and not apagada:
            z = pc.cor(ac, 0.07 * a)
            pc.p.fillRect(
                QRect(pc.x(L0 - 10), pc.y(y - 26), pc.x(L1 + 10) - pc.x(L0 - 10), round(52 * pc.ky)), z
            )
        cor = "mu" if apagada else "tx"
        pc.texto(L0 + dx, y, f"{i + 1:02d}", "mu" if apagada else ac, a=a)
        fim_nome = (L0 + 382) if series else (L1 - 150)
        pc.texto(L0 + 52 + dx, y, nome, cor, ate=fim_nome, a=a)
        if series:
            pc.barra(L0 + 400 + dx, y - 8, 150, 16, series, feitas, ac, a=a)
        if direita:
            pc.texto(L1, y, direita, "mu", alinha="r", a=a)
        y += 62
    pc.texto(L0, REF_H - 40, rodape, "mu", a=_alfa_linha(t, len(linhas) + 1))


def _direita(pc: _P, v: G.Visao, t: float, ac: str) -> None:
    R0, R1 = 846, REF_W - 32
    h = v.resumo
    a = _alfa_linha(t, 0)
    pc.texto(
        R0, 124, f"SEMANA {h.ciclo_semana} DE 8 · {h.feitos} DE {h.planejados} TREINOS", "tx", ate=R1, a=a
    )
    passo = (R1 - R0) / 7
    pulso = 1.0 if int(t / PULSO_S) % 2 == 0 else 0.45
    a = _alfa_linha(t, 1)
    for i, d in enumerate(v.dias):
        cx = R0 + passo * i + passo / 2
        pc.texto(
            cx, 172, NOME_DIA.get(d.dia_semana, "?"), "pk" if d.estado == "hoje" else "mu", alinha="c", a=a
        )
        cy = 222
        if d.dia == "R":
            if d.estado == "hoje":
                pc.anel(cx, cy, 14, "pk", largura=2, a=a * pulso)
            pc.anel(cx, cy, 6, "mu", cheio=True, a=a * 0.5)
            continue
        cor = DIA_COR.get(d.dia, ac)
        if d.estado == "feito":
            pc.anel(cx, cy, 20, cor, cheio=True, a=a)
            pc.texto(cx, cy, d.dia, MIOLO, alinha="c", a=a)
        elif d.estado == "hoje":
            pc.anel(cx, cy, 26, cor, largura=2, a=a * 0.6 * pulso)
            pc.anel(cx, cy, 20, cor, largura=4, a=a)
            pc.texto(cx, cy, d.dia, cor, alinha="c", a=a)
        elif d.estado == "faltou":
            pc.anel(cx, cy, 20, "mu", a=a * 0.5)
            pc.texto(cx, cy, "×", "mu", alinha="c", a=a)
        else:
            pc.anel(cx, cy, 20, cor, a=a * 0.45)
            pc.texto(cx, cy, d.dia, "mu", alinha="c", a=a)
    # a trilha das 8 semanas
    a = _alfa_linha(t, 2)
    ty = 300
    pc.p.fillRect(
        QRect(pc.x(R0 + 14), pc.y(ty) - 1, pc.x(R1 - 14) - pc.x(R0 + 14), max(1, round(2 * pc.k))),
        pc.cor("grade", a),
    )
    tp = ((R1 - R0) - 28) / 7
    for i, (estado, estrela) in enumerate(v.semanas[:8]):
        cx = R0 + 14 + tp * i
        n = i + 1
        if n == h.ciclo_semana:
            pc.anel(cx, ty, 11, "pk", largura=3, a=a)
            pc.anel(cx, ty, 4, "pk", cheio=True, a=a)
        elif estado in ("cheia", "salva"):
            pc.anel(cx, ty, 9, "pk", cheio=True, a=a)
            if estrela:
                pc.anel(cx, ty, 3, "#ffffff", cheio=True, a=a)
        elif estado == "perdida":
            pc.anel(cx, ty, 8, "mu", a=a * 0.5)
        else:
            pc.anel(cx, ty, 8, "grade", cheio=True, a=a)
        pc.texto(cx, ty + 30, f"S{n}", "pk" if n <= h.ciclo_semana else "mu", pc.px_mini, alinha="c", a=a)
    # o nível e a barra de XP (enche e termina no tcham)
    a = _alfa_linha(t, 3)
    pc.texto(R0, 384, f"NÍVEL {v.nivel}", "tx", a=a)
    pc.texto(R1, 384, f"{v.xp}/{v.xp_proximo} XP", "mu", alinha="r", a=a)
    faixa = max(1, v.xp_proximo - v.xp_nivel)
    alvo = 10 * max(0.0, min(1.0, (v.xp - v.xp_nivel) / faixa))
    enche = _ease_out((t - XP_INICIO) / XP_DUR)
    fim = XP_INICIO + XP_DUR
    cor_barra = "#ffffff" if fim <= t < fim + CLARAO_S else "pk"
    pc.barra(R0, 410, R1 - R0, 16, 10, alvo * enche, cor_barra, a=a)
    if fim <= t < fim + FAISCAS_S:
        k = (t - fim) / FAISCAS_S
        x_fim = pc.x(R0) + round((pc.x(R1) - pc.x(R0)) * alvo / 10)
        raio = round((3 + 5 * k) * pc.k)
        for dx, dy in ((0, -22), (14, -10), (0, 34), (-12, 26)):
            pc.cruz(x_fim + round(dx * pc.k), pc.y(418) + round(dy * pc.k), raio, 1 - k)
    # o último PR e a articulação
    a = _alfa_linha(t, 4)
    pc.texto(R0, 476, "ÚLTIMO PR", "mu", a=a)
    if h.ultimo_pr is not None:
        pc.texto(R0, 510, f"{h.ultimo_pr[0]} · {_data_curta(h.ultimo_pr[1])}", "tx", ate=R1, a=a)
    else:
        pc.texto(R0, 510, "NENHUM AINDA", "tx", a=a)
    a = _alfa_linha(t, 5)
    if h.articulacao is not None:
        junta, ultimo = h.articulacao
        pc.texto(R0, 572, junta, "mu", ate=R1, a=a)
        estado = ESTADO_JUNTA.get(ultimo, ultimo)
        if v.sem_dor:
            txt = f"{estado} · {v.sem_dor} {'CHECK' if v.sem_dor == 1 else 'CHECKS'} SEM DOR"
        else:
            txt = estado
        pc.texto(R0, 606, txt, "tx", ate=R1, a=a)
    else:
        pc.texto(R0, 572, "ARTICULAÇÃO", "mu", a=a)
        pc.texto(R0, 606, "SEM CHECK AINDA", "tx", a=a)
    seq = h.sequencia
    esc = v.escudos
    pc.texto(
        R0,
        REF_H - 40,
        f"SEQUÊNCIA {seq} {'SEMANA' if seq == 1 else 'SEMANAS'} · "
        f"{esc} {'ESCUDO' if esc == 1 else 'ESCUDOS'}",
        "mu",
        ate=R1,
        a=_alfa_linha(t, 6),
    )


__all__ = ["ANIM_FIM", "PULSO_S", "animando", "pintar"]

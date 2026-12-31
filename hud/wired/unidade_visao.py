"""O painel de uma unidade (clique no MELCHIOR, BALTHASAR ou CASPER): quem está usando a CPU, a GPU ou a
memória, no mesmo desenho da visão geral da ACADEMIA (``radio_visao``; Pedro, 2026-12-31: o painel antigo "é
mais feio" e tinha "umas interações estranhas").

- à esquerda, os 8 programas que mais usam, com a barra e o número;
- à direita, a leitura de agora (uso, temperatura e o que mais a unidade tem) e a última hora em gráfico.

Os números andam suaves e a ordem só muda quando um passa o outro de verdade (``Lista``): antes as linhas
pulavam de lugar a cada segundo. ``pintar`` pinta em px de tela, como em ``radio_visao``.
"""

from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter

from . import radio_visao as RV

NOMES = {"cpu": ("MELCHIOR", "vi"), "gpu": ("BALTHASAR", "gr"), "mem": ("CASPER", "bl")}
O_QUE = {"cpu": "PROCESSADOR", "gpu": "PLACA DE VÍDEO", "mem": "MEMÓRIA"}
SERIE = {"cpu": "cpu", "gpu": "gpu", "mem": "ram"}
LINHAS = 8
SUAVE = 0.4  # quanto a leitura nova puxa o número
PASSA = 1.15  # só troca de lugar com quem ele passa por esta folga
ANIM_FIM = RV.ABRIR_S + RV.LINHA_S * (LINHAS + 2) + RV.FADE_S


class Uso(NamedTuple):
    nome: str
    valor: float  # % (CPU e GPU) ou GB (memória)
    extra: str


class Lista:
    """As linhas à vista: o valor de cada programa suavizado e a ordem que não treme."""

    def __init__(self) -> None:
        self._v: dict[str, float] = {}
        self._ordem: list[str] = []
        self.linhas: list[Uso] | None = None  # ``None``: ainda sem leitura

    def ler(self, rows) -> None:
        if rows is None:
            return
        extra = {n: e or "" for n, _, e in rows}
        novo = {n: float(v) for n, v, _ in rows}
        for n in [n for n in self._v if n not in novo]:  # saiu dos 8 primeiros: desce até sumir
            novo[n] = 0.0
        antes = self._v
        self._v = {n: antes[n] + (v - antes[n]) * SUAVE if n in antes else v for n, v in novo.items()}
        self._v = {n: v for n, v in self._v.items() if n in extra or v >= 0.05}
        ordem = [n for n in self._ordem if n in self._v]
        if not ordem:
            ordem = sorted(self._v, key=self._v.__getitem__, reverse=True)
        ordem += sorted((n for n in self._v if n not in ordem), key=self._v.__getitem__, reverse=True)
        for _ in ordem:
            for i in range(len(ordem) - 1):
                a, b = ordem[i], ordem[i + 1]
                if self._v[b] > self._v[a] * PASSA + 0.05:
                    ordem[i], ordem[i + 1] = b, a
        self._ordem = ordem
        self.linhas = [Uso(n, self._v[n], extra.get(n, "")) for n in ordem[:LINHAS]]


def animando(t: float) -> bool:
    return t < ANIM_FIM


def _num(v: float | None, fim: str, casas: int = 0) -> str:
    return "– –" if v is None else f"{v:.{casas}f}{fim}"


def leituras(kind: str, snap) -> tuple[tuple[str, str, float | None], ...]:
    """(rótulo, texto, % da barra ou ``None``) do lado direito, a do uso primeiro."""
    if kind == "cpu":
        ghz = None if snap.cpu_mhz is None else snap.cpu_mhz / 1000
        return (("USO", _num(snap.cpu, "%"), snap.cpu), ("TEMPERATURA", _num(snap.cpu_temp, " °C"), None),
                ("VELOCIDADE", _num(ghz, " GHZ", 1), None))
    if kind == "gpu":
        return (("USO", _num(snap.gpu, "%"), snap.gpu), ("TEMPERATURA", _num(snap.gpu_temp, " °C"), None),
                ("CONSUMO", _num(snap.gpu_w, " W"), None), ("VRAM", snap.vram_txt or "– –", snap.vram))
    swap = ("– –" if snap.swap_used_gb is None or snap.swap_total_gb is None
            else f"{snap.swap_used_gb:.1f}/{snap.swap_total_gb:.0f}G")
    return (("RAM", snap.ram_txt or "– –", snap.ram), ("SWAP", swap, None),
            ("VRAM", snap.vram_txt or "– –", snap.vram))


def valor(kind: str, v: float) -> str:
    return f"{v:.1f} GB" if kind == "mem" else f"{v:.1f}%"


def _extra(kind: str, e: str) -> str:
    """Na CPU o "% de 1 núcleo" repete o número da linha; na GPU e na memória é a VRAM dele."""
    return "" if kind == "cpu" else e.replace("VRAM ", "")


def pintar(p: QPainter, r: QRect, kind: str, linhas: list[Uso] | None, snap, t: float, largura: int) -> None:
    """O painel inteiro no momento ``t`` da animação (segundos desde que abriu)."""
    nome, ac = NOMES[kind]
    pc = RV._P(p, r, largura)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    larg = max(1, round(r.width() * RV._ease_out(t / RV.ABRIR_S)))
    p.setClipRect(QRect(r.right() + 1 - larg, r.top(), larg, r.height()), Qt.ClipOperation.IntersectClip)
    fundo = QColor(RV.MIOLO)
    fundo.setAlpha(242)
    p.fillRect(r, fundo)
    b = max(2, round(3 * pc.k))
    for q in (QRect(r.left(), r.top(), r.width(), b), QRect(r.left(), r.bottom() + 1 - b, r.width(), b),
              QRect(r.left(), r.top(), b, r.height()), QRect(r.right() + 1 - b, r.top(), b, r.height())):
        p.fillRect(q, pc.cor(ac, 0.67))
    w = pc.texto(32, 46, nome, ac, pc.px_titulo)
    modelo = {"cpu": snap.cpu_label, "gpu": snap.gpu_label, "mem": snap.ram_label}[kind]
    pc.texto(32 + w / pc.kx + 24, 48, " · ".join(x for x in (O_QUE[kind], modelo) if x), "mu", ate=930)
    pc.texto(RV.REF_W - 32, 46, "✕ FECHAR · 閉じる", "tx", alinha="r")
    fino = max(1, round(2 * pc.k))
    p.fillRect(QRect(pc.x(32), pc.y(84), pc.x(RV.REF_W - 32) - pc.x(32), fino), pc.cor("grade"))
    p.fillRect(QRect(pc.x(810), pc.y(104), fino, pc.y(RV.REF_H - 36) - pc.y(104)), pc.cor("grade"))
    _programas(pc, kind, linhas, t, ac)
    _leituras(pc, kind, snap, t, ac)
    p.restore()


def _programas(pc: RV._P, kind: str, linhas: list[Uso] | None, t: float, ac: str) -> None:
    x0, x1 = 32, 770
    pc.texto(x0, 124, "QUEM ESTÁ USANDO", "tx", a=RV._alfa_linha(t, 0))
    if linhas is None:
        pc.texto((x0 + x1) / 2, RV.REF_H / 2, "MEDINDO" + "." * (1 + int(t * 3) % 3), "mu", alinha="c")
        return
    if not linhas:
        pc.texto((x0 + x1) / 2, RV.REF_H / 2, "NINGUÉM AGORA", "mu", alinha="c")
        return
    topo = max(linhas[0].valor, 2.0 if kind == "mem" else 10.0)
    y = 180
    for i, u in enumerate(linhas):
        a = RV._alfa_linha(t, i + 1)
        if a <= 0:
            break
        dx = round(12 * (1 - a))
        if i % 2 == 0:
            faixa = QRect(pc.x(x0 - 10), pc.y(y - 26), pc.x(x1 + 10) - pc.x(x0 - 10), round(52 * pc.ky))
            pc.p.fillRect(faixa, pc.cor(ac, 0.07 * a))
        pc.texto(x0 + dx, y, f"{i + 1:02d}", ac, a=a)
        extra = _extra(kind, u.extra)
        pc.texto(x0 + 52 + dx, y, u.nome, "tx", ate=x0 + 330, a=a)
        pc.barra(x0 + 346 + dx, y - 8, 150, 16, 10, 10 * min(1.0, u.valor / topo), ac, a=a)
        if extra:
            pc.texto(x1 - 112, y, extra, "mu", alinha="r", a=a)
        pc.texto(x1, y, valor(kind, u.valor), "tx", alinha="r", a=a)
        y += 62
    pc.texto(x0, RV.REF_H - 40, "OS 8 QUE MAIS USAM · A COLUNA DO MEIO É A VRAM" if kind != "cpu"
             else "OS 8 QUE MAIS USAM · 100% = O PROCESSADOR INTEIRO", "mu", ate=x1,
             a=RV._alfa_linha(t, len(linhas) + 1))


def _leituras(pc: RV._P, kind: str, snap, t: float, ac: str) -> None:
    x0, x1 = 846, RV.REF_W - 32
    y = 124
    for i, (rotulo, txt, pct) in enumerate(leituras(kind, snap)):
        a = RV._alfa_linha(t, i)
        pc.texto(x0, y, rotulo, "mu", a=a)
        pc.texto(x1, y, txt, "tx", alinha="r", a=a)
        if pct is not None:
            enche = RV._ease_out((t - RV.ABRIR_S - RV.LINHA_S * i) / RV.XP_DUR)
            pc.barra(x0, y + 24, x1 - x0, 16, 20, 20 * max(0.0, min(1.0, pct / 100)) * enche, ac, a=a)
            y += 40
        y += 50
    serie = [v for v in (snap.history or {}).get(SERIE[kind], ())]
    lidos = [v for v in serie if v is not None]
    a = RV._alfa_linha(t, 5)
    g0, g1 = 470, RV.REF_H - 76
    pc.texto(x0, 436, "ÚLTIMA HORA", "mu", a=a)
    if not lidos:
        pc.texto((x0 + x1) / 2, (g0 + g1) / 2, "SEM LEITURA AINDA", "mu", alinha="c", a=a)
        return
    pc.texto(x1, 436, f"PICO {max(lidos):.0f}%", "tx", alinha="r", a=a)
    fino = max(1, round(2 * pc.k))
    for q in (0, 0.5, 1):
        yy = pc.y(g1 - (g1 - g0) * q)
        pc.p.fillRect(QRect(pc.x(x0), yy, pc.x(x1) - pc.x(x0), fino), pc.cor("grade", a))
    n, w0, w = len(serie), pc.x(x0), pc.x(x1) - pc.x(x0)
    base = pc.y(g1)
    for i, v in enumerate(serie):
        if v is None:
            continue
        xa, xb = w0 + w * i // n, w0 + w * (i + 1) // n
        alto = round((base - pc.y(g0)) * max(0.0, min(1.0, v / 100)))
        pc.p.fillRect(QRect(xa, base - alto, max(1, xb - xa), alto), pc.cor(ac, 0.28 * a))
        pc.p.fillRect(QRect(xa, base - alto, max(1, xb - xa), fino + 1), pc.cor(ac, a))
    eixo = snap.history_axis or []
    if eixo:
        pc.texto(x0, RV.REF_H - 40, eixo[0][1], "mu", a=a)
        pc.texto(x1, RV.REF_H - 40, "AGORA", "mu", alinha="r", a=a)


__all__ = ["ANIM_FIM", "Lista", "Uso", "animando", "leituras", "pintar", "valor"]

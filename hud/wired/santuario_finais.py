"""Os finais da magia (D10): o que acontece depois que a varredura dos blocos acaba.

O padrão da tela (``TelaSantuario.final_magia``) é o **ab**, aprovado em 2026-12-02; os outros são
protótipos. A mudança de hora e a ``Troca`` sem ``final`` usam o clarão com estrelas. O começo e a varredura
são os mesmos. Nada aqui é arte: tudo é desenhado por código, menos o gato do logo, que é o
``gato-logo.png`` do HUD, ponto a ponto.

- **a — a joia** (``Joia``): blocos com as cores do tema que saiu voltam em espiral para a mão dela, viram
  uma joia e estouram no gato do logo, atrás dela, que se desmancha em pontos. Ela pisca com a mão erguida.
- **b — o despertar** (``Despertar``): a varredura deixa as lanternas apagadas; uma onda volta da borda até
  ela e o que ela toca acorda: lanternas, plantas e estandarte. Quando a onda chega, ela comemora.
- **c — o final do tema** (``DoTema``): ela ergue os braços e solta o que é do tema (``POR_TEMA``): neon que
  liga falhando, pétalas, folhas ou morcegos; gatinhos no tema sem final próprio.

A pose sai da folha oficial, pedida ao player pela regra dela (``pedir``: entra no quadro certo do loop); se
ela está ocupada, o final acontece sem pose. Contrato com a ``Troca``: ``carregar`` fora da linha do
desenho; ``comecar``; ``avancar(passo)``; ``fundo`` (atrás dela) e ``frente`` (por cima das molduras, atrás
dos textos).
"""

from __future__ import annotations

import math
import random
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPoint, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from . import santuario, santuario_luz
from . import santuario_pontos as sp

CM = QPainter.CompositionMode
BLOCO = 40  # px QHD
CEL = 5
#: a mão erguida (acenar, piscadinha) e o ponto entre os punhos (pulinho), em px da folha a partir dos pés
MAO, PUNHOS, PEITO = (-67, -216), (0, -226), (0, -130)
COM_MAO = ("acenar", "expr2:piscadinha")


def _sprite(linhas: tuple[str, ...], cores: dict[str, str], k: int) -> QImage:
    img = QImage(len(linhas[0]) * k, len(linhas) * k, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    for y, lin in enumerate(linhas):
        for x, c in enumerate(lin):
            if c in cores:
                p.fillRect(x * k, y * k, k, k, QColor(cores[c]))
    p.end()
    return img


class Final:
    """A base: a escala, onde ela está e a pose."""

    passos = 30
    pose: str | None = None
    pose_em = 0  # passo do final em que a pose é pedida (negativo: ainda na varredura)

    def __init__(self, troca, ator, escala) -> None:
        self.t, self.ator, self._escala = troca, ator, escala
        self.w, self.h = troca.tam.width(), troca.tam.height()
        self.s = self.w / 2560  # px do dispositivo por px QHD
        self.cel = max(2, round(CEL * self.s))
        self._pediu = False
        self.k = -999

    # ---- a vida dele

    def carregar(self) -> None:
        """Fora da linha do desenho: as imagens já estão em ``troca._imgs``."""

    def comecar(self) -> None:
        pass

    def avancar(self, k: int) -> list[QRect] | None:
        """O passo ``k`` (0 = acabou a varredura). Devolve o que mudou no fundo em cache (``[]``: nada)."""
        self.k = k
        if getattr(self.ator, "teleportando", False):   # (cenário inteiro) ainda é areia: a pose espera
            return []
        if k >= self.pose_em and not self._pediu and self.pose:
            self._pediu = True
            pl = getattr(self.ator, "player", None)
            if pl is not None and pl.loop_atual == "idle" and not pl.ocupado():
                pl.pedir(self.pose, pressa=True)
        return []

    def terminar(self) -> None:
        pass

    def sujo(self) -> QRect:
        return QRect(0, 0, self.w, self.h)

    def fundo(self, p: QPainter, dev: QRect) -> None:
        pass

    def frente(self, p: QPainter, dev: QRect) -> None:
        pass

    def dorme(self, i: int) -> bool:
        """A lanterna ``i`` ainda está apagada?"""
        return False

    # ---- apoio

    def ponto(self, desvio: tuple[int, int]) -> tuple[float, float]:
        """Um ponto do corpo dela (px da folha a partir dos pés) no dispositivo."""
        a = self.ator
        try:
            s, o = self._escala()
            q = a.folha.quadros[a.player.indice]
            d = a.rect_dispositivo(s, o)
            k = d.width() / max(1, q.w)
            return d.x() + (q.ref[0] + desvio[0]) * k, d.y() + (q.ref[1] + desvio[1]) * k
        except Exception:  # noqa: BLE001 - sem ator, ou sem as peças dele: a origem da magia
            return self.t.origem[0] * self.w, self.t.origem[1] * self.h

    def mao(self) -> tuple[float, float]:
        pl = getattr(self.ator, "player", None)
        return self.ponto(MAO if pl is not None and pl.tag in COM_MAO else PEITO)

    def qhd(self, x: float, y: float, w: float, h: float) -> QRect:
        return QRectF(x * self.s, y * self.s, w * self.s, h * self.s).toRect()

    def grade(self, v: float) -> int:
        return round(v / self.cel) * self.cel

    def bola(self, p: QPainter, x: float, y: float, raio: float, cor: QColor) -> None:
        """Um disco em degraus de pixel."""
        c = 2 * self.cel
        n = max(1, round(raio / c))
        for j in range(-n, n + 1):
            meio = round(math.sqrt(max(0, (n + 0.4) ** 2 - j * j)))
            p.fillRect(self.grade(x) - meio * c, self.grade(y) + j * c, (2 * meio + 1) * c, c, cor)

    def estrela(self, p: QPainter, x: float, y: float, a: int, n: int, dev: QRect) -> None:
        from .santuario_troca import CORES_ESTRELA

        self.t._estrela(p, round(x), round(y), a, self.cel, CORES_ESTRELA[n % 3], dev)


# ---------------------------------------------------------------- a: a joia

JOIAS = (
    ("..ab..", ".aabc.", "aabbcc", ".abcc.", "..bc.."),
    (
        "...aabb...",
        "..aaabbc..",
        ".aaaabbcc.",
        "aaaabbbccc",
        ".aaabbccc.",
        "..aabbcc..",
        "...abcc...",
        "....bc....",
    ),
)
N_BLOCOS = 84


class Joia(Final):
    passos = 38
    pose, pose_em = "expr2:piscadinha", -11
    CHEGAM, ESTOURA, DESMANCHA = 15, 18, 25

    def comecar(self) -> None:
        # as cores de antes: a tela que está saindo, um ponto por bloco
        img = QImage(64, 36, QImage.Format.Format_RGB32)
        img.fill(QColor(santuario.FALLBACK))
        p = QPainter(img)
        b = santuario.borda_ambiente(self.w)
        for nome in ("ceu", "ambiente", "molduras"):
            pm = santuario._EM_TROCA.get(nome)
            if pm is None:
                pm = (
                    santuario.ambiente_estendido(self.t.tam)[0]
                    if nome == "ambiente"
                    else santuario.no_dispositivo(nome, self.t.tam)
                )
            if pm is not None:
                x = b if nome == "ambiente" else 0
                p.drawPixmap(QRect(0, 0, 64, 36), pm, QRect(x, 0, self.w, self.h))
        p.end()
        rnd = random.Random(21)
        ox, oy = self.t.origem[0] * 64, self.t.origem[1] * 36
        self.blocos = []
        for n in range(N_BLOCOS):
            ang = n * math.tau / N_BLOCOS * 5 + rnd.uniform(-0.2, 0.2)
            r = rnd.uniform(0.22, 1.0)
            c = min(63, max(0, int(ox + math.cos(ang) * 34 * r)))
            j = min(35, max(0, int(oy + math.sin(ang) * 24 * r)))
            cor = QColor(img.pixelColor(c, j))
            hh, ss, vv, _ = cor.getHsv()
            cor.setHsv(
                max(0, hh), min(255, ss + 30), min(255, max(150, vv + 70))
            )  # acesos, para ler no escuro
            self.blocos.append(((c + 0.5) * self.w / 64, (j + 0.5) * self.h / 36, rnd.randrange(5), cor))
        self.logo = QImage(str(santuario.IMAGES / "gato-logo.png"))
        self.pontos = [
            (x, y)
            for y in range(self.logo.height())
            for x in range(self.logo.width())
            if self.logo.pixelColor(x, y).alpha() > 120 and self.logo.pixelColor(x, y).lightness() > 110
        ]
        rnd = random.Random(4)
        self.voo = {pt: (rnd.uniform(-1, 1), rnd.uniform(-1.6, 0.3), rnd.randrange(5)) for pt in self.pontos}

    def fundo(self, p: QPainter, dev: QRect) -> None:
        """O gato do logo, atrás dela."""
        i = self.k - self.ESTOURA
        if i < 0 or self.k >= self.passos:
            return
        u = max(1, round((9, 15, 20, 18, 18)[min(i, 4)] * self.s))  # cresce com quique
        cx, cy = self.ponto((0, -185))
        x0, y0 = round(cx - self.logo.width() * u / 2), round(cy - self.logo.height() * u / 2)
        d = self.k - self.DESMANCHA
        rosa, claro, halo = QColor("#ff7fd0"), QColor("#fff0fb"), QColor("#e070c0")
        halo.setAlpha((150, 120, 90, 70)[min(i, 3)] if d < 0 else 0)
        for (x, y), (vx, vy, atraso) in self.voo.items():
            px, py, lado = x0 + x * u, y0 + y * u, u
            cor = claro if i < 2 else rosa
            e = d - atraso
            if e > 0:  # desmancha de baixo para cima, subindo como fagulha
                if e > 8:
                    continue
                px += round(vx * e * 9 * self.s)
                py += round((vy * e * 11 - e) * self.s)
                lado = max(self.cel, u * (8 - e) // 8 // self.cel * self.cel)
            elif halo.alpha():
                p.fillRect(px - u // 2, py - u // 2, 2 * u, 2 * u, halo)
            p.fillRect(px, py, lado, lado, cor)

    def frente(self, p: QPainter, dev: QRect) -> None:
        k = self.k
        mx, my = self.mao()
        chegaram = 0
        if k < self.ESTOURA:
            for bx, by, atraso, cor in self.blocos:
                for rastro in (2, 1, 0):
                    t = (k - atraso - rastro * 0.45) / (self.CHEGAM - 4)
                    if rastro == 0:  # quem ainda espera a vez já está aceso no lugar
                        t = max(0.0, t)
                    if t >= 1:
                        chegaram += rastro == 0
                        continue
                    if t < 0:
                        continue
                    f = t**1.5
                    r = math.hypot(bx - mx, by - my) * (1 - f)
                    ang = math.atan2(by - my, bx - mx) + f * 3.6
                    lado = max(self.cel, self.grade(BLOCO * self.s * (1 - 0.72 * f) * (1 - 0.22 * rastro)))
                    c = QColor(cor)
                    c.setAlpha((255, 120, 55)[rastro])
                    x, y = self.grade(mx + math.cos(ang) * r), self.grade(my + math.sin(ang) * r)
                    p.fillRect(x - lado // 2, y - lado // 2, lado, lado, c)
                    if rastro == 0 and lado > 2 * self.cel:  # o canto aceso de bloco
                        p.fillRect(x - lado // 2, y - lado // 2, lado, self.cel, QColor(255, 255, 255, 110))
            if chegaram > 6:
                cheia = chegaram > N_BLOCOS * 0.6
                cores = {"a": "#ffe9fb", "b": "#ff7fd0", "c": "#9a4fe0"}
                if k % 4 == 3 or k >= self.ESTOURA - 2:
                    cores = {"a": "#ffffff", "b": "#ffd6f4", "c": "#ff7fd0"}
                g = _sprite(JOIAS[cheia], cores, self.cel)
                treme = (0, self.cel, 0, -self.cel)[k % 4] if k >= self.CHEGAM else 0
                self.bola(p, mx, my, g.width() * 0.8, QColor(255, 190, 240, 60))
                p.drawImage(self.grade(mx) - g.width() // 2 + treme, self.grade(my) - g.height() // 2, g)
            return
        i = k - self.ESTOURA
        if i < 7:  # o estouro: um anel de blocos e as lascas da joia
            raio = (40, 110, 190, 260, 320, 365, 400)[i] * self.s
            c = QColor(255, 236, 250, (235, 200, 150, 105, 70, 40, 20)[i])
            lado = self.grade((30, 30, 25, 20, 15, 10, 10)[i] * self.s) or self.cel
            for n in range(28):
                a = n * math.tau / 28 + i * 0.05
                x, y = self.grade(mx + math.cos(a) * raio), self.grade(my + math.sin(a) * raio)
                p.fillRect(x - lado // 2, y - lado // 2, lado, lado, c)
            if i == 0:
                for raio in (70, 42):
                    self.bola(p, mx, my, raio * self.s, QColor(255, 255, 255, 150))
        rnd = random.Random(9)
        for n in range(14):
            a, r, at = rnd.uniform(0, math.tau), rnd.uniform(150, 420) * self.s, rnd.randrange(9)
            e = i - 2 - at
            if 0 <= e < 8:
                self.estrela(
                    p, mx + math.cos(a) * r, my + math.sin(a) * r * 0.7, (1, 2, 4, 4, 3, 2, 1, 1)[e], n, dev
                )


# ---------------------------------------------------------------- b: o despertar

#: o pano inteiro do estandarte, com a franja da direita e a ponta (a ``ESTANDARTE_CAIXA`` é menor)
PANO = ((1590, 186, 128, 204), (1718, 258, 14, 132))
BALANCO = (0, 7, 10, 4, -5, -8, -3, 4, 5, 2, -2, -2, 0)
DESENROLA = (1.0, 0.7, 0.35, 0.12, 0.12, 0.3, 0.6, 0.95, 0.86, 1.0, 0.95, 1.0)


class Despertar(Final):
    passos = 32
    pose, pose_em = "happy", 12
    ONDA = 18  # passos da borda até ela

    def _dist(self, x: float, y: float) -> float:
        """px QHD até ela."""
        return math.hypot(x - self.t.origem[0] * 2560, y - self.t.origem[1] * 1440)

    def _raio(self, k: int) -> float:
        t = min(1.0, max(0.0, k / self.ONDA))
        return self.longe * (1 - t * t * (3 - 2 * t) * 0.55 - t * 0.45)

    def _toca(self, x: float, y: float) -> int:
        d = self._dist(x, y)
        return next((k for k in range(self.ONDA + 1) if self._raio(k) <= d), self.ONDA)

    def __init__(self, troca, ator, escala) -> None:
        super().__init__(troca, ator, escala)
        # a onda nasce na borda do quarto (o resto da tela não tem o que acordar)
        self.longe = max(self._dist(x, y) for x in (700, 2100) for y in (170, 1000))
        self.acende = {n: self._toca(*lt["chama"]) for n, lt in sp.LANTERNAS.items()}
        self.ordem = sorted(self.acende, key=lambda n: (self.acende[n], n))
        self.plantas = [(v["folhas"], v["pe"], self._toca(*v["pe"])) for v in sp.VASOS.values()]
        x, y, w, h = sp.ESTANDARTE_CAIXA
        self.pano = self._toca(x + w / 2, y + h / 2)
        self._quarto = True   # (I7) no cenário inteiro não há vasos, estandarte nem as lanternas do quarto
        self.aceso: QImage | None = None  # o ambiente com todas
        self.trechos: dict[str, tuple[QImage, QRect]] = {}
        self._acesas: set[str] = set()

    def carregar(self) -> None:
        """As lanternas apagadas para a varredura, e o trecho que cada uma acende, na ordem da onda."""
        t = self.t
        if getattr(t.para, "inteiro", False):
            self._quarto, self.plantas, self.pano = False, [], 10 ** 6
            self.acende, self.ordem = {}, []
            return
        if "ambiente" not in t._imgs or not t.para.luz or not any(t.hora.lampadas):
            return
        nomes = list(sp.LANTERNAS)
        niveis = [0] * 6
        self.aceso = t._imgs["ambiente"]

        def com(niv: list[int]) -> QImage:
            return santuario.imagens(("ambiente",), t.para, t.tam, replace(t.hora, lampadas=tuple(niv)))[
                "ambiente"
            ]

        t._imgs["ambiente"] = com(niveis)
        b = santuario.borda_ambiente(self.w)
        for n in self.ordem:
            i = nomes.index(n)
            niveis[i] = t.hora.lampadas[i]
            img = com(niveis) if n != self.ordem[-1] else self.aceso
            m = santuario_luz.mapa(n, t.para.luz)[1]
            r = self.qhd(m.x(), m.y(), m.width(), m.height()).adjusted(-2, -2, 2, 2)
            r = r.intersected(QRect(0, 0, self.w, self.h))
            self.trechos[n] = (img.copy(r.translated(b, 0)), r)

    def avancar(self, k: int) -> list[QRect]:
        super().avancar(k)
        out = []
        for n in self.ordem:
            if k < self.acende[n] or n in self._acesas:
                continue
            self._acesas.add(n)
            if n not in self.trechos:
                continue
            img, r = self.trechos[n]
            p = QPainter(santuario._EM_TROCA["ambiente"])
            p.setCompositionMode(CM.CompositionMode_Source)
            p.drawImage(r.x() + santuario.borda_ambiente(self.w), r.y(), img)
            p.end()
            fr = (self.t.frentes or {}).get("frente-cima.png")
            if fr is not None:
                d = r.intersected(fr[1])
                if not d.isEmpty():
                    p = QPainter(fr[0])
                    p.setCompositionMode(CM.CompositionMode_Source)
                    p.drawImage(d.translated(-fr[1].topLeft()), img, d.translated(-r.topLeft()))
                    p.end()
            dx, dy = santuario.deslocamento()
            out.append(r.translated(dx, dy))
        return out

    def terminar(self) -> None:
        if self.aceso is not None:
            self.t._novas["ambiente"] = QPixmap.fromImage(self.aceso)
            santuario._FRENTES.clear()  # os recortes foram feitos com as lanternas apagadas
            santuario.frentes(self.t.para, self.t.tam, self.aceso, self.t.hora)

    def dorme(self, i: int) -> bool:
        """Só depois que a varredura passou por ela: até lá é a chama do tema que está saindo."""
        n = list(sp.LANTERNAS)[i]
        if self.aceso is None or n in self._acesas:
            return False
        x, y = sp.LANTERNAS[n]["chama"]
        return self.t.passo >= self.t._quando[int(x // BLOCO), int(y // BLOCO)]

    def sujo(self) -> QRect:
        return self.qhd(690, 150, 1420, 870)

    def _onda(self, p: QPainter) -> None:
        if not 0 <= self.k <= self.ONDA + 1:
            return
        xs, ys = np.meshgrid(np.arange(64) * 40 + 20, np.arange(36) * 40 + 20)
        d = np.hypot(xs - self.t.origem[0] * 2560, ys - self.t.origem[1] * 1440)
        fora = d - self._raio(self.k)  # atrás da onda (já passou) é positivo
        ruido = np.random.default_rng(3).uniform(-22, 22, d.shape)
        e = fora + ruido
        a = np.select([(e > -20) & (e <= 25), (e > 25) & (e <= 70), (e > 70) & (e <= 125)], [140, 75, 30], 0)
        rgb = np.where(e <= 25, 0xFFF0C8, 0xFFB0E8).astype(np.uint32)
        arr = np.ascontiguousarray(a.astype(np.uint32) << 24 | rgb, np.uint32)
        img = QImage(arr.data, 64, 36, 256, QImage.Format.Format_ARGB32).convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied
        )
        p.save()
        p.setClipRect(self.sujo(), Qt.ClipOperation.IntersectClip)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRect(0, 0, self.w, self.h), img)
        p.restore()

    def fundo(self, p: QPainter, dev: QRect) -> None:
        k = self.k
        if k < 0:
            return
        amb, b = santuario.ambiente_estendido(self.t.tam)
        ceu = santuario.no_dispositivo("ceu", self.t.tam)
        dx, dy = santuario.deslocamento()
        fc = santuario.FRACAO_CEU

        def por_ceu(r: QRect) -> None:
            p.save()
            p.setClipRect(r.translated(dx, dy), Qt.ClipOperation.IntersectClip)
            if ceu is not None:
                p.drawPixmap(round(dx * fc), round(dy * fc), ceu)
            p.restore()

        def faixa(x: int, y: int, r: QRect) -> None:
            if amb is not None:
                p.drawPixmap(QPoint(x + dx, y + dy), amb, r.translated(b, 0))

        for (fx, fy, fw, _fh), (_, pe), quando in self.plantas:
            i = k - quando
            if not 0 < i < len(BALANCO) - 1:
                continue
            r = self.qhd(fx, fy, fw, pe - fy)
            por_ceu(r)
            p.save()
            p.setClipRect(r.translated(dx, dy), Qt.ClipOperation.IntersectClip)
            for y in range(r.y(), r.bottom() + 1, self.cel):  # a ponta balança mais, o pé fica
                alto = 1 - (y - r.y()) / max(1, r.height())
                d = round(BALANCO[i] * alto * self.s)
                faixa(
                    r.x() + d - 12, y, QRect(r.x() - 12, y, r.width() + 24, min(self.cel, r.bottom() + 1 - y))
                )
            p.restore()
        i = k - self.pano
        if 0 < i < len(DESENROLA) - 1:
            r = self.qhd(1590, 186, 142, 204)
            h = max(round(24 * self.s), round(r.height() * DESENROLA[i]))
            rolo = round(16 * self.s)
            for caixa in PANO:
                q = self.qhd(*caixa)
                por_ceu(q)
                q.setBottom(min(q.bottom(), r.y() + h - 1))
                if q.height() > 0:
                    faixa(q.x(), q.y(), q)
            if DESENROLA[i] < 1:  # o rolo do pano que ainda não desceu
                m = round(10 * self.s)
                y = r.y() + h - rolo // 2
                x, w = r.x() + m + dx, r.width() - 2 * m
                cor = (
                    amb.copy(r.center().x() + b, r.y() + round(40 * self.s), 1, 1).toImage().pixelColor(0, 0)
                )
                p.fillRect(x, y + dy, w, rolo, cor.darker(260))
                p.fillRect(
                    x + self.cel // 2, y + dy + self.cel // 2, w - self.cel, rolo - self.cel, cor.lighter(115)
                )
                p.fillRect(
                    x + self.cel // 2,
                    y + dy + rolo // 2,
                    w - self.cel,
                    rolo // 2 - self.cel // 2,
                    cor.darker(140),
                )
        # o estalo de cada lanterna
        cor = self.t.para.luz or "#ffb060"
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.setCompositionMode(CM.CompositionMode_Screen)
        for n, quando in self.acende.items():
            i = k - quando
            if 0 <= i < 7:
                vx, vy, vw, vh = sp.LANTERNAS[n]["vidro"]
                c = QColor(cor)
                c.setAlpha((255, 90, 230, 150, 200, 110, 50)[i])
                v = self.qhd(vx - 5, vy - 5, vw + 10, vh + 10).translated(dx, dy)
                p.fillRect(v, c)
                c.setAlpha(c.alpha() // 4)
                g = round(20 * self.s)
                p.fillRect(v.adjusted(-g, -g // 2, g, g // 2), c)
                p.fillRect(v.adjusted(-g // 2, -g, g // 2, g), c)
        p.restore()
        self._onda(p)

    def frente(self, p: QPainter, dev: QRect) -> None:
        k = self.k
        for j, (x, y, quando) in enumerate(
            [(*sp.LANTERNAS[n]["chama"], q) for n, q in self.acende.items()]
            + [(f[0] + f[2] / 2, f[1] + 10, q) for f, _, q in self.plantas]
            + [(sp.ESTANDARTE_CAIXA[0] + 60, sp.ESTANDARTE_CAIXA[1] + 100, self.pano)]
        ):
            i = k - quando - 1
            if 0 <= i < 6:
                self.estrela(p, (x + 26) * self.s, (y - 26) * self.s, (1, 3, 4, 3, 2, 1)[i], j, dev)
        i = k - self.ONDA
        if 0 <= i < 14:  # a onda chegou nela: estrelas sobem em volta
            cx, cy = self.ponto(PEITO)
            for n in range(12):
                e = i - n % 4
                if 0 <= e < 9:
                    a = n * math.tau / 12 + e * 0.12
                    r = (40 + 17 * e) * self.s
                    y = cy + math.sin(a) * r * 1.25 - e * 5 * self.s
                    self.estrela(p, cx + math.cos(a) * r, y, (1, 2, 3, 4, 3, 3, 2, 1, 1)[e], n, dev)


# ---------------------------------------------------------------- c: o final do tema

#: o tema do cenário → o que ela solta (o nome do tema começa com a chave)
POR_TEMA = {
    "futurista": "neon",
    "templo": "petalas",
    "estufa": "folhas",
    "castelo": "morcegos",
    "gotico": "morcegos",
}
DESENHOS = {
    "petalas": (
        ({"a": "#ffd9ec", "b": "#ff9fcb", "c": "#d9679f"}, 1),
        (
            ("..aa", ".aab", "aabc", ".bc."),
            (".aa.", "aabb", ".bbc", "..c."),
            ("aaab", ".bbc"),
            ("a.", "ab", "bb", "bc", ".c"),
        ),
    ),
    "folhas": (
        ({"a": "#b8e06a", "b": "#5fae4a", "c": "#2f6e3c"}, 1),
        (
            ("...aab", "..aabb", ".aabbc", "aabbc.", "cbbc..", "c....."),
            ("..a...", ".aab..", "aacbb.", ".abbbc", "..bcc.", "....c."),
            ("a......", ".aabbb.", "..bbbcc"),
            (".ab.", "aabb", "acbb", "aabc", ".bc.", "..c."),
        ),
    ),
    "morcegos": (
        ({"a": "#c9a4f2", "b": "#7448b4", "c": "#ffe070"}, 1),
        (
            ("a...b.b...a", "ab..bbb..ba", "bbbbcbcbbbb", ".bbbbbbbbb.", "..b.bbb.b..", ".....b....."),
            ("....a.a....", "....bbb....", "..bbcbcbb..", ".bbbbbbbbb.", "abb.bbb.bba", "b....b....b"),
        ),
    ),
    "gatinhos": (
        ({"a": "#ff7fd0", "b": "#2a1650", "c": "#fff0fb"}, 1),
        (
            ("a.....a", "aa...aa", "aaaaaaa", "abbabba", "abcabca", "aaabaaa", ".aaaaa."),
            ("a.....a", "aa...aa", "aaaaaaa", "aaaaaaa", "abbabba", "aaabaaa", ".aaaaa."),
        ),
    ),
}
#: quantos voam
N_VOO = {"petalas": 120, "folhas": 80, "morcegos": 40, "gatinhos": 30, "neon": 0}
#: os tubos de neon (px QHD): x0, y0, x1, y1, cor
NEON = (
    (860, 1001, 2040, 1001, 0),
    (800, 862, 1495, 862, 1),
    (1535, 862, 1840, 862, 1),
    (800, 588, 2000, 588, 0),
    (800, 447, 1500, 447, 1),
    (1500, 447, 2000, 447, 1),
    (829, 655, 829, 925, 0),
    (1512, 655, 1512, 925, 0),
    (1836, 655, 1836, 925, 0),
    (1854, 590, 1854, 980, 1),
    (1972, 590, 1972, 980, 1),
    (835, 180, 1905, 180, 0),
    (835, 180, 835, 440, 1),
    (1903, 180, 1903, 440, 1),
)
LIGA = (1, 0, 0, 1, 1, 0, 1, 0, 1)  # o tubo falhando ao ligar


class DoTema(Final):
    passos = 44
    pose, pose_em = "pulinho", -7
    ERGUE = 8  # passos da pose até os braços estarem em cima (0,36 a 0,40 s da folha)
    TARDE = 9  # sem pose, solta neste passo

    def __init__(self, troca, ator, escala, tipo: str | None = None) -> None:
        super().__init__(troca, ator, escala)
        tema = troca.cfg.da_camada("cenario") if troca.cfg is not None else ""
        self.tipo = tipo or next((v for k, v in POR_TEMA.items() if tema.startswith(k)), "gatinhos")
        if self.tipo in DESENHOS:
            (cores, _), quadros = DESENHOS[self.tipo]
            self.quadros = [_sprite(q, cores, self.cel) for q in quadros]
        self.solta = self.TARDE
        self._ergueu: int | None = None
        rnd = random.Random(31)
        self.voos = [
            (
                n * 2.39996 % math.tau,  # o ângulo de ouro: espalha por igual
                rnd.uniform(0.3, 1.0),
                rnd.randrange(7),
                rnd.randrange(8),
                rnd.uniform(-1, 1),
            )
            for n in range(N_VOO[self.tipo])
        ]

    def sujo(self) -> QRect:
        return self.qhd(690, 150, 1420, 870)

    def avancar(self, k: int) -> list[QRect] | None:
        out = super().avancar(k)
        pl = getattr(self.ator, "player", None)
        if self._ergueu is None and self._pediu and pl is not None and pl.tag == self.pose:
            self._ergueu = k  # solta quando os braços dela sobem, não antes
            if k < self.solta:  # depois de soltar, mudar a hora faria tudo pular no ar
                self.solta = max(3, k + self.ERGUE)
        return out

    # ---- o que voa

    def _lugar(self, n: int, e: int) -> tuple[float, float]:
        """Onde a coisa ``n`` está ``e`` passos depois de solta, em px QHD a partir da mão dela."""
        ang, forca, _, _, desvio = self.voos[n]
        sai = 1 - math.exp(-e / 5.0)
        if self.tipo == "morcegos":  # revoada: sobe em leque, batendo asa
            a = -math.pi / 2 + (ang / math.tau - 0.5) * 2.9
            return (
                math.cos(a) * 46 * e * forca + desvio * 30 * math.sin(e * 0.7),
                math.sin(a) * 27 * e * forca + 12 * math.sin(e * 0.9 + n),
            )
        a = ang + sai * 1.3  # redemoinho que abre, e depois cai
        raio = 620 * forca * sai
        cai = {"petalas": 0.16, "folhas": 0.24, "gatinhos": 0.2}[self.tipo] * e * e
        return (math.cos(a) * raio + 22 * math.sin(e * 0.45 + n), math.sin(a) * raio * 0.62 - 190 * sai + cai)

    def _voo(self, p: QPainter, frente: bool) -> None:
        cx, cy = self.ponto(PUNHOS)
        fim = self.passos - 1
        p.save()
        p.setClipRect(self.sujo(), Qt.ClipOperation.IntersectClip)
        for n, (_, _, atraso, fase, _) in enumerate(self.voos):
            e = self.k - self.solta - atraso
            if e < 0 or (n % 3 == 0) != frente:  # um terço passa na frente dela
                continue
            x, y = self._lugar(n, e)
            resta = fim - n % 9 - self.k
            if resta <= 0:
                continue
            img = self.quadros[(e // (2 if self.tipo == "morcegos" else 3) + fase) % len(self.quadros)]
            p.setOpacity(min(1.0, resta / 5))
            p.drawImage(
                self.grade(cx + x * self.s) - img.width() // 2,
                self.grade(cy + y * self.s) - img.height() // 2,
                img,
            )
        p.restore()

    # ---- o neon

    def _neon(self, p: QPainter) -> None:
        ox, oy = self.t.origem[0] * 2560, self.t.origem[1] * 1440
        dx, dy = santuario.deslocamento()
        p.save()
        p.translate(dx, dy)
        p.setCompositionMode(CM.CompositionMode_Screen)
        for n, (x0, y0, x1, y1, qual) in enumerate(NEON):
            px, py = min(max(ox, x0), x1), min(max(oy, y0), y1)  # o ponto do tubo mais perto dela
            e = self.k - self.solta - int(math.hypot(px - ox, py - oy) / 75)
            if e < 0 or (e < len(LIGA) and not LIGA[(e + n) % len(LIGA) if e else 0]):
                continue
            corre = min(1.0, (e + 1) / 5)  # acende do ponto mais perto para as pontas
            a0, a1 = px + (x0 - px) * corre, px + (x1 - px) * corre
            b0, b1 = py + (y0 - py) * corre, py + (y1 - py) * corre
            forca = min(1.0, (self.passos - 1 - self.k) / 7) * (1.0 if e > 2 else 0.7)
            c = QColor(("#28e8ff", "#ff3ccf")[qual])
            for g, alfa in ((14, 38), (7, 85), (2, 255)):
                q = QColor("#eaffff") if g == 2 and e % 9 == 0 else QColor(c)
                q.setAlpha(round(alfa * forca))
                p.fillRect(self.qhd(a0 - g, b0 - g, a1 - a0 + 2 * g, b1 - b0 + 2 * g), q)
        p.restore()

    def _raios(self, p: QPainter) -> None:
        """Do punho dela ao primeiro tubo: fagulhas em zigue-zague."""
        i = self.k - self.solta
        if not 0 <= i < 7:
            return
        cx, cy = self.ponto(PUNHOS)
        rnd = random.Random(i)
        for n in range(7):
            x, y = cx, cy
            a = n * math.tau / 7 + rnd.uniform(-0.3, 0.3)
            cor = QColor(("#28e8ff", "#ff3ccf", "#eaffff")[n % 3])
            cor.setAlpha(230 - 25 * i)
            for _ in range(4 + i * 2):
                b = a + rnd.choice((-0.8, 0.8))
                x, y = x + math.cos(b) * 20 * self.s, y + math.sin(b) * 20 * self.s
                p.fillRect(self.grade(x), self.grade(y), 2 * self.cel, self.cel, cor)

    # ---- pintura

    def fundo(self, p: QPainter, dev: QRect) -> None:
        if self.k < 0:
            return
        if self.tipo == "neon":
            self._neon(p)
        else:
            self._voo(p, False)

    def frente(self, p: QPainter, dev: QRect) -> None:
        k = self.k
        if 0 <= k < self.solta + 4:  # a magia junta nos punhos e abre
            cx, cy = self.ponto(PUNHOS)
            for n in range(8):
                a = n * math.tau / 8 + k * 0.35
                r = abs(self.solta - k) * 26 * self.s + 8 * self.s
                self.estrela(
                    p, cx + math.cos(a) * r, cy + math.sin(a) * r, 3 if k < self.solta else 2, n, dev
                )
        if self.tipo == "neon":
            self._raios(p)
        else:
            self._voo(p, True)


# ---------------------------------------------------------------- ab: a joia e o despertar juntos


class JoiaDespertar(Final):
    """O pedido do Pedro (2026-12-02): a onda do ``b`` volta acordando o quarto e traz os blocos do ``a``, que
    viram a joia em cima dela. Ela dá um pulinho, a joia estoura no gato do logo e ela acaba na pose do ``b``.
    """

    passos = 46
    pose, pose_em = "pulinho", 3
    ERGUE = DoTema.ERGUE
    DEPOIS = "happy"

    def __init__(self, troca, ator, escala) -> None:
        super().__init__(troca, ator, escala)
        self.joia, self.desp = Joia(troca, ator, escala), Despertar(troca, ator, escala)
        self.joia.pose = self.desp.pose = None  # a pose é daqui
        self.joia.passos = self.passos
        self.joia.mao = lambda: self.ponto(PUNHOS)
        self._estoura(self.desp.ONDA)
        self._ergueu = False

    def _estoura(self, k: int) -> None:
        self.joia.ESTOURA, self.joia.DESMANCHA = k, k + Joia.DESMANCHA - Joia.ESTOURA

    def carregar(self) -> None:
        self.desp.carregar()

    def comecar(self) -> None:
        self.joia.comecar()
        self.joia.blocos = [  # o bloco sai quando a onda passa por ele
            (x, y, self.desp._toca(x / self.s, y / self.s) * 0.35, cor) for x, y, _, cor in self.joia.blocos
        ]

    def avancar(self, k: int) -> list[QRect] | None:
        super().avancar(k)
        self.joia.avancar(k)
        pl = getattr(self.ator, "player", None)
        if not self._ergueu and self._pediu and pl is not None and pl.tag == self.pose:
            self._ergueu = True
            if k < self.joia.ESTOURA:  # com os braços em cima; depois do estouro, não mexe
                self._estoura(max(self.desp.ONDA, k + self.ERGUE))
            pl.pedir(self.DEPOIS)  # sem pressa: o pulinho acaba inteiro
        return self.desp.avancar(k)

    def terminar(self) -> None:
        self.desp.terminar()

    def dorme(self, i: int) -> bool:
        return self.desp.dorme(i)

    def fundo(self, p: QPainter, dev: QRect) -> None:
        self.desp.fundo(p, dev)
        self.joia.fundo(p, dev)

    def frente(self, p: QPainter, dev: QRect) -> None:
        self.desp.frente(p, dev)
        if self.k >= 0:
            self.joia.frente(p, dev)


FINAIS = {"a": Joia, "b": Despertar, "c": DoTema, "ab": JoiaDespertar}


def criar(nome: str, troca, ator, escala) -> Final:
    """O final ``nome``: ``a``, ``b``, ``ab``, ``c`` ou ``c:<tipo>`` (o tipo à força, para a prévia)."""
    base, _, tipo = nome.partition(":")
    return FINAIS[base](troca, ator, escala, tipo) if tipo else FINAIS[base](troca, ator, escala)


__all__ = ["FINAIS", "Despertar", "DoTema", "Final", "Joia", "JoiaDespertar", "criar"]

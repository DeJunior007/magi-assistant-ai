"""Os elementos de um cenário inteiro (SDD ``santuario-cenario-inteiro``, I7): as peças próprias do tema
(``[[cenario.elemento]]``: a lareira, as lanternas, o chá e o vapor dele), animadas pelo HUD na CPU.

Cada elemento é um ``palco.Elemento`` no plano do ambiente: ``plano = "atras"`` pinta antes dela (camada
``fundo``) e ``"frente"`` depois (``cima``). A folha é a do tema (quadros na horizontal, com o ``.json`` ao
lado), com as tags:

- ``apagada`` → ``acender`` → ``acesa`` (em laço) → ``apagar`` → ``apagada``: liga e desliga com o ``quando``
  (``sempre``, ``noite``, ``rotina:<nome>``: ela parada no ponto da rotina, ou ``vezes:<fora>/<dentro>``: às
  vezes, sorteado, ``Vezes``). No fim do ``acender`` vem o **tcham** (estrelinhas na cor da magia), menos com
  ``tcham = false`` (um baú que espia de vez em quando não brilha a cada espiada);
- ou só ``parada``: um quadro só, sempre à vista.

Nada é seco: o elemento **surge** em pontilhado (Bayer, na grade de 2 px da arte) com o tcham quando o
tema entra, e **some** do mesmo jeito quando sai. A luz ligada a ele (``[[cenario.luz]]`` com ``elemento``)
acende e apaga junto (o nível dela segue o quadro), recortada pelo alfa da estrutura: não passa para o céu.
Um quadro todo vazio (o cristal que ainda não apareceu) não ganha o tcham de surgir.

``plano = "longe"``: o elemento mora no plano longe do fundo (um cristal brilhando na cidade). Os quadros
são recortados, na carga, pelo alfa da estrutura e do plano perto (``recortar``): só aparece nos vãos, atrás
dos telhados de perto. Pinta na camada do fundo, como o ``atras``; com o parallax ligado (desligado por
padrão) o recorte não anda com o céu.
"""

from __future__ import annotations

import json
import logging
import math
import random
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from . import santuario_luz as luz
from . import santuario_pecas as pc
from . import santuario_pontos as sp

log = logging.getLogger(__name__)

SURGE_S = 0.4      # o pontilhado de surgir e de sumir
TCHAM_S = 0.45     # as estrelinhas depois do acender (e do surgir)
CEL = 2            # px QHD: a grade do pontilhado
N_ESTRELAS = 5
ESTRELA = (1, 2, 3, 2, 1)
CORES_ESTRELA = ("#ffffff", "#ffd6f4", "#c9a8ff")
_BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16


class Folha:
    """A folha de um elemento: os quadros (QImage), as tags (nome → índices) e a duração de cada um (s)."""

    def __init__(self, png: Path) -> None:
        d = json.loads(png.with_suffix(".json").read_text(encoding="utf-8"))
        img = QImage(str(png)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        if img.isNull():
            raise ValueError(f"folha ilegível: {png.name}")
        fr = d["frames"]
        fr = list(fr.values()) if isinstance(fr, dict) else list(fr)
        self.quadros = [img.copy(q["x"], q["y"], q["w"], q["h"]) for q in (f["frame"] for f in fr)]
        self.duracoes = [max(0.02, f.get("duration", 100) / 1000.0) for f in fr]
        tags = d.get("meta", {}).get("frameTags", ())
        self.tags = {t["name"]: list(range(t["from"], t["to"] + 1)) for t in tags}
        if not self.quadros:
            raise ValueError(f"folha vazia: {png.name}")
        self.vazios = frozenset(i for i, q in enumerate(self.quadros) if not _alfa(q).any())

    @property
    def parada(self) -> bool:
        return "acesa" not in self.tags

    def tamanho(self) -> tuple[int, int]:
        q = self.quadros[0]
        return q.width(), q.height()


def _alfa(img: QImage) -> np.ndarray:
    """O alfa (cópia: a imagem pode ser temporária) de uma imagem ARGB32 (pré-multiplicada ou não)."""
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return a[:, :img.width(), 3].copy()


def conferir_folha(png: Path, caixa: tuple[int, int, int, int]) -> list[str]:
    """(T1, §5) A folha bate com a caixa e tem as tags (as quatro, ou só ``parada``)."""
    try:
        f = Folha(png)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [f"folha ilegível ({e})"]
    out = []
    if any((q.width(), q.height()) != tuple(caixa[2:]) for q in f.quadros):
        out.append(f"quadros de {f.tamanho()[0]}×{f.tamanho()[1]}; a caixa é {caixa[2]}×{caixa[3]}")
    if "parada" not in f.tags and not {"apagada", "acender", "acesa", "apagar"} <= set(f.tags):
        out.append("sem as tags apagada/acender/acesa/apagar (ou parada)")
    return out


class Elemento:
    """Um elemento do tema no palco. ``ligado()``: se ele deve estar aceso agora (o ``quando``); ``luzes``: as
    ``[[cenario.luz]]`` ligadas a ele (já recortadas pela estrutura, ``santuario_luz.luz_recortada``)."""

    plano = "ambiente"

    def __init__(self, def_, folha: Folha, ligado, luzes: tuple = (), mono: float = 0.0,
                 surgir: bool = True) -> None:
        self.d, self.folha, self.ligado = def_, folha, ligado
        self.nome = def_.nome
        self.camada = "fundo" if def_.plano in ("atras", "longe") else "cima"
        self._q = 0   # o último quadro mostrado
        self.luzes = tuple(luzes)   # (QImage, QRect) px QHD
        self._t0 = mono
        self.surge: tuple[float, bool] | None = (mono, True) if surgir else None   # (início, surgindo)
        self.tcham: float | None = None
        self.removido = False
        self.palco = None   # quem o pôs (ao sumir, ele sai sozinho)
        acesa = folha.parada or bool(self._ligado(mono))
        self.estado = "parada" if folha.parada else ("acesa" if acesa else "apagada")
        self._tag_t0 = mono
        self._visto: tuple | None = None
        self._antes: list[QRectF] = []

    def _ligado(self, mono: float | None = None) -> bool:
        try:
            return bool(_chamar(self.ligado, mono))
        except Exception:  # noqa: BLE001 - na dúvida, como estava
            log.exception("elemento %s: o quando falhou", self.nome)
            return self.estado in ("acesa", "acender")

    # ---- o estado

    def sumir(self, mono: float) -> None:
        """O tema saiu: some em pontilhado e sai do palco."""
        if self.surge is None or self.surge[1]:
            self.surge = (mono, False)

    def _quadro(self, mono: float) -> tuple[int, float]:
        """(índice do quadro, nível da luz 0…1) agora; troca o estado quando a tag acaba."""
        f = self.folha
        if f.parada:
            self._q = f.tags.get("parada", [0])[0]
            return self._q, 1.0
        quer = self._ligado(mono)
        if self.estado == "apagada" and quer:
            self.estado, self._tag_t0 = "acender", mono
        elif self.estado == "acesa" and not quer:
            self.estado, self._tag_t0 = "apagar", mono
        tag = f.tags[self.estado]
        durs = [f.duracoes[i] for i in tag]
        t = mono - self._tag_t0
        if self.estado in ("acesa", "apagada"):   # as que ficam: em laço
            t %= max(1e-6, sum(durs))
        k, acc = 0, 0.0
        while k < len(tag) and t >= acc + durs[k]:
            acc += durs[k]
            k += 1
        if k >= len(tag):   # a tag acabou: a próxima
            if self.estado == "acender":
                self.estado, self._tag_t0 = "acesa", mono
                if getattr(self.d, "tcham", True):
                    self.tcham = mono
            elif self.estado == "apagar":
                self.estado, self._tag_t0 = "apagada", mono
            else:   # não acontece (as que ficam estão em laço); por garantia, o último quadro
                return tag[-1], 1.0 if self.estado == "acesa" else 0.0
            return self._quadro(mono)
        nivel = {"apagada": 0.0, "acesa": 1.0}.get(self.estado)
        if nivel is None:
            u = (k + 1) / len(tag)
            nivel = u if self.estado == "acender" else 1 - u
        self._q = tag[k]
        return tag[k], nivel

    def _fase_surge(self, mono: float) -> float | None:
        """0…1 do pontilhado (1 = inteiro); ``None`` = sem pontilhado."""
        if self.surge is None:
            return None
        t0, surgindo = self.surge
        u = min(1.0, max(0.0, (mono - t0) / SURGE_S))
        if u >= 1 and surgindo:
            self.surge = None
            if self._q not in self.folha.vazios:   # surgir o nada não dá tcham
                self.tcham = mono
            return None
        return u if surgindo else 1 - u

    # ---- palco.Elemento

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        q, nivel = self._quadro(mono)
        fase = self._fase_surge(mono)
        if fase is not None and not self.surge[1] and fase <= 0:
            self.removido = True
            els = getattr(self.palco, "elementos", None)
            if els is not None and self in els:
                els.remove(self)
            return True, mono + 1.0
        k = None if self.tcham is None else int((mono - self.tcham) / 0.06)
        if k is not None and mono - self.tcham >= TCHAM_S:
            self.tcham, k = None, None
        visto = (q, round(nivel * 16), None if fase is None else round(fase * 16), k, self.removido)
        mudou = visto != self._visto
        self._visto = visto
        anim = fase is not None or k is not None or self.estado in ("acender", "apagar", "acesa")
        prazo = mono + (1 / 30 if anim else 1.0)
        return mudou, prazo

    def _caixa_tcham(self) -> QRect:
        x, y, w, h = self.d.caixa
        m = max(12, w // 3)
        return QRect(x - m, y - m, w + 2 * m, h + 2 * m)

    def rects(self) -> list[QRectF]:
        r = QRect(*self.d.caixa).united(self._caixa_tcham())
        for _img, lr in self.luzes:
            r = r.united(lr)
        return [QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height()))]

    def _pontilhado(self, img: QImage, fase: float) -> QImage:
        a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
        a = a[:, :img.width()].copy()
        h, w = a.shape[:2]
        b = np.tile(_BAYER, (h // (4 * CEL) + 1, w // (4 * CEL) + 1)).repeat(CEL, 0).repeat(CEL, 1)[:h, :w]
        a[b >= fase] = 0
        fmt = QImage.Format.Format_ARGB32_Premultiplied
        return QImage(np.ascontiguousarray(a).data, w, h, w * 4, fmt).copy()

    def nivel_luz(self, mono: float) -> float:
        """(I8) O nível (0…1) da luz ligada a ele agora, com o pontilhado de surgir e sumir."""
        if self.removido:
            return 0.0
        nivel = self._quadro(mono)[1]
        fase = self._fase_surge(mono)
        return nivel if fase is None else nivel * fase

    def paint(self, p: QPainter, mono: float, sky, com_luz: bool = True) -> None:
        """``com_luz=False``: só o desenho (na GPU, a luz dele é uma lâmpada do shader)."""
        if self.removido:
            return
        q, nivel = self._quadro(mono)
        fase = self._fase_surge(mono)
        img = self.folha.quadros[q]
        if fase is not None:
            img = self._pontilhado(img, fase)
            nivel *= fase
        x, y, w, h = self.d.caixa
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)   # px QHD
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRect(x, y, w, h), img)
        if com_luz and nivel > 0 and self.luzes:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            p.setOpacity(luz.BRILHO_TEMA * nivel)
            for li, lr in self.luzes:
                p.drawImage(lr.topLeft(), li)
            p.setOpacity(1.0)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.tcham is not None:
            self._estrelas(p, int((mono - self.tcham) / 0.06))
        p.restore()

    def _estrelas(self, p: QPainter, k: int) -> None:
        x, y, w, h = self.d.caixa
        cx, cy = x + w / 2, y + h / 2
        rnd = random.Random(hash(self.nome) & 0xffff)
        for i in range(N_ESTRELAS):
            ang = 2 * math.pi * i / N_ESTRELAS + rnd.uniform(-0.3, 0.3)
            r = rnd.uniform(0.7, 1.0)
            ex, ey = round(cx + (w / 2 + 8) * r * math.cos(ang)), round(cy + (h / 2 + 8) * r * math.sin(ang))
            j = k - i % 3
            if 0 <= j < len(ESTRELA):
                a, c = ESTRELA[j] * CEL, QColor(CORES_ESTRELA[i % 3])
                p.fillRect(QRect(ex - a, ey, 2 * a + CEL, CEL), c)
                p.fillRect(QRect(ex, ey - a, CEL, 2 * a + CEL), c)

    def __repr__(self) -> str:
        return f"Elemento({self.nome}, {self.estado})"


def _chamar(f, mono: float | None):
    """Chama o ``quando``: os que contam o tempo (``por_mono``) recebem o relógio do palco."""
    return f(mono) if getattr(f, "por_mono", False) else f()


class Vezes:
    """``quando = "vezes:<fora>/<dentro>"``: apagado por um tempo sorteado em ``fora`` (s), aceso por um
    sorteado em ``dentro``, e assim por diante. Começa apagado. O relógio é o ``mono`` do palco (sem ele,
    ``relogio()``); depois de um sumiço longo (o HUD parado), recomeça apagado."""

    por_mono = True
    PERDIDO_S = 3600.0

    def __init__(self, fora: tuple[float, float], dentro: tuple[float, float], relogio=time.monotonic,
                 rnd: random.Random | None = None) -> None:
        self.fora, self.dentro, self.relogio = fora, dentro, relogio
        self.rnd = rnd or random.Random()
        self.aceso = False
        self.ate: float | None = None

    def _sorteio(self) -> float:
        return self.rnd.uniform(*(self.dentro if self.aceso else self.fora))

    def __call__(self, mono: float | None = None) -> bool:
        t = self.relogio() if mono is None else mono
        if self.ate is None or t - self.ate > self.PERDIDO_S:
            self.aceso, self.ate = False, t
            self.ate = t + self._sorteio()
        while t >= self.ate:
            self.aceso = not self.aceso
            self.ate += self._sorteio()
        return self.aceso


def ligado_por(quando: str, noite, ator, relogio=time.monotonic,
               rnd: random.Random | None = None) -> callable:
    """O ``quando`` do elemento como função: ``sempre``; ``noite`` (``noite()``: as lâmpadas acesas);
    ``rotina:<nome>`` (ela parada no ponto da rotina, com a rotina em curso); ``vezes:<fora>/<dentro>``
    (``Vezes``); ``a|b``: qualquer um deles."""
    if "|" in quando:
        fs = [ligado_por(q, noite, ator, relogio, rnd) for q in quando.split("|")]

        def qualquer(mono: float | None = None) -> bool:
            return any(_chamar(f, mono) for f in fs)

        qualquer.por_mono = True
        return qualquer
    if quando == "sempre":
        return lambda: True
    if quando == "noite":
        return noite
    vezes = pc.ler_vezes(quando)
    if vezes is not None:
        return Vezes(*vezes, relogio=relogio, rnd=rnd)
    nome = quando.removeprefix("rotina:")

    def na_rotina() -> bool:
        d = getattr(ator, "diretor", None)
        geo = getattr(ator, "geo", None)
        ponto = geo.rotinas.get(nome) if geo is not None else None
        return (d is not None and getattr(d, "rotina", None) == nome and ponto is not None
                and getattr(ator, "lugar", None) == ponto)

    return na_rotina


def recortar(folha: Folha, caixa: tuple[int, int, int, int], *frentes: QImage | None) -> Folha:
    """(``plano = "longe"``) Os quadros só onde nenhuma das ``frentes`` (px QHD: a estrutura, o plano perto)
    tampa: cada pixel fica com ``(1 − alfa)`` de cada uma. Muda a folha no lugar e a devolve."""
    x, y, w, h = caixa
    keep = np.ones((h, w), np.float32)
    for fr in frentes:
        if fr is None or fr.isNull():
            continue
        a = _alfa(fr.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied))
        x0, y0, x1, y1 = max(0, x), max(0, y), min(a.shape[1], x + w), min(a.shape[0], y + h)
        if x1 > x0 and y1 > y0:
            keep[y0 - y:y1 - y, x0 - x:x1 - x] *= 1 - a[y0:y1, x0:x1] / 255.0
    fmt = QImage.Format.Format_ARGB32_Premultiplied
    novos = []
    for q in folha.quadros:
        q = q.convertToFormat(fmt)
        b = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine() // 4, 4)
        b = b[:, :q.width()]
        kh, kw = min(h, b.shape[0]), min(w, b.shape[1])
        c = b.astype(np.float32)
        c[:kh, :kw] *= keep[:kh, :kw, None]   # pré-multiplicado: os quatro canais juntos
        c = np.ascontiguousarray(c.round().astype(np.uint8))
        novos.append(QImage(c.data, c.shape[1], c.shape[0], c.shape[1] * 4, fmt).copy())
    folha.quadros = novos
    folha.vazios = frozenset(i for i, q in enumerate(novos) if not _alfa(q).any())
    return folha


def criar(m, noite, ator, amb: QImage | None, mono: float, surgir: bool = True,
          perto: QImage | None = None) -> list[Elemento]:
    """Os elementos da montagem ``m`` (cenário inteiro). ``amb``: a estrutura em px QHD (recorta a luz
    ligada e os elementos do plano longe); ``perto``: o plano perto do fundo (também recorta os do longe);
    ``noite()``: se as lâmpadas estão acesas. Uma folha ruim só tira aquele elemento."""
    out = []
    for d in getattr(m, "elementos", ()):
        try:
            f = Folha(d.folha)
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("elemento %s desligado: %s", d.nome, e)
            continue
        if d.plano == "longe":
            recortar(f, d.caixa, amb, perto)
        luzes = tuple(luz.luz_recortada(amb, v.x, v.y, v.raio, v.cor) if amb is not None
                      else luz.mapa_luz(v.x, v.y, v.raio, v.cor) for v in m.luzes if v.elemento == d.nome)
        out.append(Elemento(d, f, ligado_por(d.quando, noite, ator), luzes, mono, surgir))
    return out


__all__ = ["Elemento", "Folha", "Vezes", "conferir_folha", "criar", "ligado_por", "recortar"]

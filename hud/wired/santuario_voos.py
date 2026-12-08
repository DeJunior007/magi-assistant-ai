"""O que passa voando ao longe no céu de um cenário inteiro (``[[cenario.voo]]``): um bando, um par que sobe e
desce devagar, um balão. Sem detalhe e de perfil, de um lado ao outro da tela, de vez em quando.

``Passagens`` é um ``palco.Elemento`` por grupo (``[cenario.voos]``: ``<grupo> = [a, b]`` s): passa um voo
de cada vez, sorteado entre os do grupo (nunca o mesmo duas vezes seguidas, se houver outro), numa altura e
num sentido sorteados, e depois espera de ``a`` a ``b`` s. A arte olha para a direita; indo para a esquerda,
vira.

Mora no plano longe: cada quadro é recortado pelo que fica na frente do céu (a estrutura, o plano perto e o
plano longe: só aparece onde o céu aparece), desfocado como o plano longe (``foco`` do ``[fundo.longe]``) e
com a névoa dele na cor do céu da hora (``nevoa``). Pinta na camada do fundo, antes dela: ela e os pets
passam na frente; na GPU vai na camada dela e recebe a luz da hora como os elementos do tema.

Não tem tcham: entra e sai pela borda do céu. Se o tema sai no meio de uma passagem, some em pontilhado.
Anda em células inteiras (2 px QHD), como a arte.
"""

from __future__ import annotations

import logging
import math
import random

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QImage, QPainter

from . import santuario_pontos as sp
from .santuario_elementos import CEL, SURGE_S, Elemento, Folha, _alfa

log = logging.getLogger(__name__)

FPS = 24.0
#: a névoa do plano longe pesa menos num bicho pequeno que passa (a cidade toda some nela; ele, não)
NEVOA_K = 0.6
FMT = QImage.Format.Format_ARGB32_Premultiplied


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(FMT)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return a[:, :img.width()].copy()


def _qimg(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, FMT).copy()


def abertura(tam: tuple[int, int], *frentes: QImage | None) -> np.ndarray:
    """Onde o céu aparece (px QHD, ``tam`` = (w, h)): 255 onde nada das ``frentes`` (a estrutura, os planos)
    tampa, ``(1 − alfa)`` de cada uma multiplicado."""
    w, h = tam
    keep = np.ones((h, w), np.float32)
    for fr in frentes:
        if fr is None or fr.isNull():
            continue
        a = _alfa(fr.convertToFormat(FMT))
        hh, ww = min(h, a.shape[0]), min(w, a.shape[1])
        keep[:hh, :ww] *= 1 - a[:hh, :ww] / 255.0
    return (keep * 255).round().astype(np.uint8)


def cor_das_linhas(ceu: QImage | None, aberto: np.ndarray) -> np.ndarray | None:
    """A cor média de cada linha do céu (px QHD), só onde ele aparece (sem céu aparecendo na linha, a média
    da linha toda). ``None`` sem a imagem."""
    if ceu is None or ceu.isNull():
        return None
    a = _np(ceu)[..., :3][..., ::-1].astype(np.float32)   # BGRA → RGB
    h = min(a.shape[0], aberto.shape[0])
    a, m = a[:h], (aberto[:h, :a.shape[1]] > 127).astype(np.float32)[..., None]
    n = m.sum(1)
    tudo = a.mean(1)
    return np.where(n > 0, (a * m).sum(1) / np.maximum(n, 1), tudo)


def desfocar(a: np.ndarray, sigma: float) -> np.ndarray:
    """Desfoque gaussiano (separável) de uma imagem pré-multiplicada, com borda para o que espalha."""
    if sigma <= 0.05:
        return a
    r = max(1, math.ceil(2.5 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    b = np.pad(a.astype(np.float32), ((r, r), (r, r), (0, 0)))
    h, w = b.shape[:2]
    for eixo, n in ((0, h), (1, w)):
        c = np.zeros_like(b)
        for i, ki in enumerate(k):   # as linhas (e depois as colunas) deslocadas, pesadas pelo núcleo
            d = i - r
            src = slice(max(0, d), n + min(0, d))
            dst = slice(max(0, -d), n - max(0, d))
            if eixo == 0:
                c[dst] += ki * b[src]
            else:
                c[:, dst] += ki * b[:, src]
        b = c
    return b.clip(0, 255).round().astype(np.uint8)


def nevoar(a: np.ndarray, cor: np.ndarray, k: float) -> np.ndarray:
    """Puxa a cor (pré-multiplicada) para ``cor`` (RGB) em ``k``, sem mexer no alfa."""
    if k <= 0:
        return a
    out = a.astype(np.float32)
    al = out[..., 3:4] / 255.0
    bgr = np.asarray(cor, np.float32)[::-1]
    out[..., :3] = out[..., :3] * (1 - k) + bgr * al * k
    return out.clip(0, 255).round().astype(np.uint8)


class Ceu:
    """O que todas as passagens de um tema dividem: onde o céu aparece, a cor dele por linha em cada hora
    (dia, tarde, noite) e o plano longe (``foco`` em px, ``nevoa`` 0 a 1). ``pesos()``: os da hora agora
    (dia, tarde, noite; somam 1)."""

    def __init__(self, aberto: np.ndarray, cores: tuple, foco: float = 0.0, nevoa: float = 0.0,
                 pesos=lambda: (1.0, 0.0, 0.0)) -> None:
        self.aberto, self.cores, self.foco, self.nevoa, self.pesos = aberto, cores, foco, nevoa, pesos

    def cor(self, y: int) -> np.ndarray | None:
        """A cor do céu na linha ``y`` agora (a mistura das horas que existem), ou ``None``."""
        soma, peso = np.zeros(3, np.float32), 0.0
        try:
            ps = tuple(self.pesos())
        except Exception:  # noqa: BLE001 - na dúvida, o dia
            log.exception("voos: a hora falhou")
            ps = (1.0, 0.0, 0.0)
        for c, w in zip(self.cores, ps, strict=False):
            if c is None or w <= 0:
                continue
            soma += c[min(max(0, y), len(c) - 1)] * w
            peso += w
        return soma / peso if peso > 0 else None

    def faixa_x(self, y0: int, y1: int) -> tuple[int, int] | None:
        """As colunas (x0, x1) onde o céu aparece entre as linhas ``y0`` e ``y1``; ``None``: nenhuma."""
        sub = self.aberto[max(0, y0):max(0, y1)]
        if not sub.size:
            return None
        xs = np.flatnonzero((sub > 127).any(0))
        return (int(xs[0]), int(xs[-1]) + 1) if len(xs) else None


class Passagem:
    """Uma passagem em curso: o voo, o sentido (+1 para a direita), a altura do meio, o começo e a duração, e
    os quadros já virados, desfocados e com a névoa."""

    def __init__(self, voo, folha: Folha, ceu: Ceu, mono: float, y: int, sentido: int, dur: float,
                 fase_onda: float) -> None:
        self.voo, self.folha, self.y, self.sentido, self.dur = voo, folha, y, sentido, dur
        self.t0, self.fase_onda = mono, fase_onda
        cor = ceu.cor(y)
        k = ceu.nevoa * NEVOA_K
        self.quadros = []
        for q in folha.quadros:
            img = q.flipped(Qt.Orientation.Horizontal) if sentido < 0 else q
            a = desfocar(_np(img), ceu.foco)
            if cor is not None:
                a = nevoar(a, cor, k)
            self.quadros.append(a)
        self.h, self.w = self.quadros[0].shape[:2]
        fx = ceu.faixa_x(y - self.h // 2, y + self.h // 2) or (0, ceu.aberto.shape[1])
        ida = (fx[0] - self.w, fx[1])
        self.x0, self.x1 = ida if sentido > 0 else ida[::-1]
        ciclo = sum(folha.duracoes) or 1.0
        self._marcas = np.cumsum(folha.duracoes) / ciclo
        self._ciclo = ciclo

    def acabou(self, mono: float) -> bool:
        return mono - self.t0 >= self.dur

    def onde(self, mono: float) -> tuple[int, int, int]:
        """(x, y do canto, quadro) agora, em células inteiras."""
        u = min(1.0, max(0.0, (mono - self.t0) / self.dur))
        x = self.x0 + (self.x1 - self.x0) * u
        amp, per = self.voo.onda
        dy = amp * math.sin(2 * math.pi * ((mono - self.t0) / per + self.fase_onda)) if amp and per else 0.0
        y = self.y + dy - self.h / 2
        f = ((mono - self.t0) % self._ciclo) / self._ciclo
        q = min(int(np.searchsorted(self._marcas, f, side="right")), len(self.quadros) - 1)
        return round(x / CEL) * CEL, round(y / CEL) * CEL, q


class Passagens:
    """As passagens de um grupo (ver o topo do módulo). ``voos``: [(``VooTema``, ``Folha``)]; ``intervalo``:
    (a, b) s entre uma e outra. A primeira vem na metade de um intervalo sorteado."""

    plano = "ambiente"
    camada = "fundo"

    def __init__(self, grupo: str, intervalo: tuple[float, float], voos: list, ceu: Ceu, mono: float = 0.0,
                 rnd: random.Random | None = None) -> None:
        self.nome = f"voos:{grupo}"
        self.grupo, self.intervalo, self.voos, self.ceu = grupo, intervalo, list(voos), ceu
        self.rnd = rnd or random.Random()
        self.agora: Passagem | None = None
        self._ultimo: str | None = None
        self._prox = mono + self.rnd.uniform(*intervalo) / 2
        self._sumir: float | None = None
        self.removido = False
        self.palco = None
        self._visto: tuple | None = None
        self._caixa: QRect | None = None
        self._antes: QRect | None = None

    # ---- o sorteio

    def passar(self, mono: float, nome: str | None = None, sentido: int | None = None,
               y: int | None = None) -> Passagem | None:
        """Começa uma passagem já (o sorteio chama; as prévias e os testes escolhem)."""
        opcoes = [v for v in self.voos if nome is None or v[0].nome == nome]
        if nome is None and len(opcoes) > 1:
            opcoes = [v for v in opcoes if v[0].nome != self._ultimo] or opcoes
        if not opcoes:
            return None
        voo, folha = self.rnd.choice(opcoes)
        y = self.rnd.randint(*voo.altura) if y is None else y
        sentido = self.rnd.choice((-1, 1)) if sentido is None else sentido
        dur = self.rnd.uniform(*voo.travessia)
        self.agora = Passagem(voo, folha, self.ceu, mono, y, sentido, dur, self.rnd.random())
        self._ultimo = voo.nome
        return self.agora

    def sumir(self, mono: float) -> None:
        """O tema saiu: no meio de uma passagem, some em pontilhado; senão, sai já."""
        if self._sumir is None:
            self._sumir = mono

    def _fase(self, mono: float) -> float | None:
        if self._sumir is None:
            return None
        return max(0.0, 1 - (mono - self._sumir) / SURGE_S)

    # ---- palco.Elemento

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        fase = self._fase(mono)
        if fase is not None and (self.agora is None or fase <= 0):
            self.removido = True
            els = getattr(self.palco, "elementos", None)
            if els is not None and self in els:
                els.remove(self)
            return True, mono + 1.0
        if self.agora is None and fase is None and mono >= self._prox:
            self.passar(mono)
        if self.agora is not None and self.agora.acabou(mono):
            self.agora = None
            self._prox = mono + self.rnd.uniform(*self.intervalo)
        if self.agora is None:
            caixa, visto = None, None
            prazo = min(self._prox, mono + 5.0)
        else:
            x, y, q = self.agora.onde(mono)
            caixa = QRect(x, y, self.agora.w, self.agora.h)
            visto = (x, y, q, None if fase is None else round(fase * 16))
            prazo = mono + 1 / FPS
        mudou = visto != self._visto
        if mudou:
            self._antes, self._caixa = self._caixa, caixa
        self._visto = visto
        return mudou, prazo

    def rects(self) -> list[QRectF]:
        out = []
        for r in (self._caixa, self._antes):
            if r is not None:
                out.append(QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height())))
        return out

    def nivel_luz(self, mono: float) -> float:
        """Não tem luz própria (na GPU, vai na camada dela sem lâmpada)."""
        return 0.0

    def imagem(self, mono: float) -> tuple[QImage, int, int] | None:
        """O quadro de agora já recortado pelo céu, e onde ele cola (px QHD); ``None``: nada no céu."""
        if self.agora is None or self.removido:
            return None
        x, y, q = self.agora.onde(mono)
        a = self.agora.quadros[q].copy()
        h, w = a.shape[:2]
        ab = self.ceu.aberto
        keep = np.zeros((h, w), np.float32)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(ab.shape[1], x + w), min(ab.shape[0], y + h)
        if x1 <= x0 or y1 <= y0:
            return None
        keep[y0 - y:y1 - y, x0 - x:x1 - x] = ab[y0:y1, x0:x1] / 255.0
        a = (a.astype(np.float32) * keep[..., None]).round().astype(np.uint8)
        if not a[..., 3].any():
            return None
        img = _qimg(a)
        fase = self._fase(mono)
        if fase is not None:
            img = Elemento._pontilhado(self, img, fase)
        return img, x, y

    def paint(self, p: QPainter, mono: float, sky, com_luz: bool = True) -> None:
        r = self.imagem(mono)
        if r is None:
            return
        img, x, y = r
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)   # px QHD
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRect(x, y, img.width(), img.height()), img)
        p.restore()

    def __repr__(self) -> str:
        return f"<Passagens {self.grupo} {len(self.voos)} voos>"


def pesos_da_hora(hora) -> tuple[float, float, float]:
    """(dia, tarde, noite) de uma ``santuario_luz.Hora`` (o ``ceu``: de, para, t em 1/16)."""
    de, para, t = hora.ceu
    p = [0.0, 0.0, 0.0]
    p[de] += 1 - t / 16
    p[para] += t / 16
    return p[0], p[1], p[2]


def criar(m, amb: QImage | None, longe: QImage | None, perto: QImage | None, ceus: tuple, pesos,
          mono: float, rnd: random.Random | None = None) -> list[Passagens]:
    """As passagens da montagem ``m`` (cenário inteiro): uma por grupo. ``amb``: a estrutura; ``longe`` e
    ``perto``: os planos do fundo (px QHD; recortam o céu); ``ceus``: as imagens do céu (dia, tarde, noite;
    ``None`` a que falta); ``pesos()``: os da hora agora. Uma folha ruim só tira aquele voo."""
    voos = getattr(m, "voos", ())
    if not voos:
        return []
    tam = (pc_tela() if amb is None or amb.isNull() else (amb.width(), amb.height()))
    aberto = abertura(tam, amb, perto, longe)
    cores = tuple(cor_das_linhas(c, aberto) for c in ceus)
    fundo = getattr(m, "fundo", None)
    plano = getattr(fundo, "longe", None)
    ceu = Ceu(aberto, cores, getattr(plano, "foco", 0.0), getattr(plano, "nevoa", 0.0), pesos)
    out = []
    for grupo, intervalo in getattr(m, "grupos_voo", ()):
        lidos = []
        for v in voos:
            if v.grupo != grupo:
                continue
            try:
                lidos.append((v, Folha(v.folha)))
            except (OSError, ValueError, KeyError, TypeError) as e:
                log.warning("voo %s desligado: %s", v.nome, e)
        if lidos:
            out.append(Passagens(grupo, intervalo, lidos, ceu, mono, rnd))
    return out


def pc_tela() -> tuple[int, int]:
    from . import santuario_pecas as pc

    return pc.TELA


__all__ = ["Ceu", "Passagem", "Passagens", "abertura", "cor_das_linhas", "criar", "desfocar", "nevoar",
           "pesos_da_hora"]

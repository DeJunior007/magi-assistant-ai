"""(2026-12-10) O neon da própria arte falhando: um tubo pisca, engasga, troca de cor ou morre um tempo e
volta. Sem arte nova: os tubos saem do que já brilha na arte do tema (``[fundo.falha]``,
``santuario_pecas.Falha``).

- **cidade** (camada ``vivo`` da luz na GPU, como os hologramas): os tubos são achados sozinhos nos planos
  longe e perto (o que brilha com cor, do tamanho de um letreiro ou de uma janela acesa) e andam com a câmera
  na profundidade do plano deles; a estrutura (e, no longe, o plano perto) os tampa;
- **casa** (a camada dela, que recebe a luz do quarto como a parede): os circuitos do apartamento, um por
  caixa do ``tubos``, falham mais raro.

Um tubo de cada vez por grupo. O estado de cada passo vem pintado por cima da arte: apagado (a própria cor,
escura; o brilho em volta vira a parede), meia luz, ou a cor pulada (os canais girados). As falhas andam na
batida de 40 ms (``specs/condessa-pets/NUCLEO-ANIMACAO.md``; conferidas com ``anim_check``). Só com a luz
na GPU e com o HUD animado (PC leve)."""

from __future__ import annotations

import math
import random
from collections import deque
from typing import NamedTuple

import numpy as np
from PySide6.QtCore import QPoint, QRect, QRectF
from PySide6.QtGui import QImage, QPainter

from . import santuario_pontos as sp

ARGB = QImage.Format.Format_ARGB32_Premultiplied
JANELA = (690, 150, 2110, 1020)   # px QHD: o que aparece (``santuario_gpu.REC``)
TAM_CIDADE = (12, 4000)           # px de um tubo da cidade (um letreiro, uma janela acesa, a torre)
APAGADO = 0.28                    # o tubo morto: a própria cor, escura
MEIA = 0.55                       # a meia luz: entre aceso e apagado
ESPERA = 4.0                      # s depois de o tema chegar para achar os tubos (fora da troca)

ACESO, MORTO, COR, MEIO = 1, 0, 2, 3
#: (estado, ms) de cada falha, na batida de 40 ms; no fim, aceso de novo. Os papéis (``anim_check``):
FALHAS = (
    ((MORTO, 40), (ACESO, 80), (MORTO, 40), (ACESO, 80), (MORTO, 200), (MEIO, 120)),
    # impacto, segue, impacto, segue, segura, volta: o pisca-pisca
    ((MEIO, 80), (MORTO, 40), (MEIO, 120), (MORTO, 160), (MEIO, 80)),
    # segue, impacto, segue, segura, volta: engasga
    ((COR, 40), (ACESO, 80), (COR, 200), (ACESO, 80), (COR, 40), (MEIO, 80)),
    # impacto, segue, segura, segue, impacto, volta: a cor pula
    ((MORTO, 40), (ACESO, 80), (MORTO, 1200), (MEIO, 80), (MORTO, 40), (MEIO, 120)),
    # impacto, segue, segura, segue, impacto, volta: morre um tempo e volta
)
PESOS = (4, 3, 2, 1)   # o pisca-pisca é o mais comum; morrer, o mais raro


class Tubo(NamedTuple):
    plano: str            # "longe", "perto" ou "casa"
    caixa: QRect          # px QHD
    imagens: dict         # estado → QImage (o tamanho da caixa), o que vai por cima da arte


def _np(img: QImage) -> np.ndarray:
    """RGBA 8 bits (sem pré-multiplicar), h × w × 4."""
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, : img.width() * 4].reshape(img.height(), img.width(), 4).copy()


def _qimage(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a, np.uint8)
    h, w = a.shape[:2]
    return QImage(a.data, w, h, w * 4, QImage.Format.Format_RGBA8888).convertToFormat(ARGB)


def _suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def brilho_proprio(c: np.ndarray) -> np.ndarray:
    """O mesmo ``propria`` dos shaders (o que brilha por si: cor forte e clara, ou quase branco), 0 a 1."""
    if c.ndim == 3:   # uma imagem: a conta só onde pode dar algo (o escuro fica 0)
        out = np.zeros(c.shape[:2], np.float32)
        mx = c[..., :3].max(-1)
        ys, xs = np.nonzero(mx > 76)
        out[ys, xs] = brilho_proprio(c[ys, xs])
        return out
    c = c[..., :3].astype(np.float32) / 255
    mx, mn = c.max(-1), c.min(-1)
    return np.maximum(_suave(0.30, 0.58, mx) * _suave(0.20, 0.42, mx - mn), _suave(0.62, 0.86, mx))


def _croma(c: np.ndarray) -> np.ndarray:
    c = c[..., :3].astype(np.float32) / 255
    return c.max(-1) - c.min(-1)


def _dilatar(m: np.ndarray, n: int) -> np.ndarray:
    out = m.copy()
    for _ in range(n):
        d = out.copy()
        d[1:] |= out[:-1]
        d[:-1] |= out[1:]
        d[:, 1:] |= out[:, :-1]
        d[:, :-1] |= out[:, 1:]
        out = d
    return out


def _grupos(m: np.ndarray, junta: int = 4) -> list[np.ndarray]:
    """Os pedaços de ``m`` (bool), juntando o que cai em células de ``junta`` px vizinhas (um letreiro com
    falhas no traço é um só). Cada um: as coordenadas (y, x) dos pixels de ``m``. A busca anda nas células
    (rápida o bastante para a troca de tema)."""
    h, w = m.shape
    H, W = -(-h // junta), -(-w // junta)
    pad = np.zeros((H * junta, W * junta), bool)
    pad[:h, :w] = m
    cel = pad.reshape(H, junta, W, junta).any(axis=(1, 3))
    rotulo = np.zeros((H, W), np.int32)
    livres = set(zip(*np.nonzero(cel), strict=True))
    n = 0
    while livres:
        semente = livres.pop()
        n += 1
        fila = deque([semente])
        rotulo[semente] = n
        while fila:
            y, x = fila.popleft()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    v = (y + dy, x + dx)
                    if v in livres:
                        livres.discard(v)
                        rotulo[v] = n
                        fila.append(v)
    pts = np.argwhere(m)
    if not len(pts):
        return []
    lab = rotulo[pts[:, 0] // junta, pts[:, 1] // junta]
    ordem = np.argsort(lab, kind="stable")
    pts, lab = pts[ordem], lab[ordem]
    cortes = np.nonzero(np.diff(lab))[0] + 1
    return np.split(pts, cortes)


def _estados(arte: np.ndarray, nucleo: np.ndarray, brilho: np.ndarray, base: np.ndarray) -> dict:
    """As imagens de cada estado na caixa: ``nucleo`` (o tubo) escurece na própria cor; ``brilho`` (o halo
    em volta) vira ``base`` (a parede sem a luz). Fora dos dois, transparente."""
    rgb = arte[..., :3].astype(np.float32)
    mascara = nucleo | brilho
    morto = np.where(nucleo[..., None], rgb * APAGADO, base[None, None, :])
    cor = rgb[..., (2, 0, 1)]   # os canais girados: o rosa vira azul, o ciano vira verde
    out = {}
    for estado, c in ((MORTO, morto), (MEIO, rgb * (1 - MEIA) + morto * MEIA), (COR, cor)):
        a = np.zeros(arte.shape[:2] + (4,), np.uint8)
        a[..., :3] = np.clip(c, 0, 255).astype(np.uint8)
        a[..., 3] = np.where(mascara, arte[..., 3], 0)
        out[estado] = _qimage(a)
    return out


def tubos_da_cidade(plano: str, arte: QImage, visivel: np.ndarray | None) -> list[Tubo]:
    """Os tubos de um plano do céu (px QHD inteiro): o que brilha com cor, em pedaços do tamanho de um
    letreiro, só os que aparecem pelas janelas (``visivel``: bool, px QHD; ``None`` = tudo)."""
    a = _np(arte)
    x0, y0, x1, y1 = JANELA
    rec = a[y0:y1, x0:x1]
    r, g, b = rec[..., 0], rec[..., 1], rec[..., 2]
    mx = np.maximum(np.maximum(r, g), b)
    cand = (mx > 76) & ((mx - np.minimum(np.minimum(r, g), b)) > 46) & (rec[..., 3] > 128)  # o barato antes
    m = np.zeros(cand.shape, bool)
    ys, xs = np.nonzero(cand)
    m[ys, xs] = brilho_proprio(rec[ys, xs]) > 0.5
    vis = visivel[y0:y1, x0:x1] if visivel is not None else np.ones(m.shape, bool)
    out = []
    for pts in _grupos(m):
        n = len(pts)
        if not TAM_CIDADE[0] <= n <= TAM_CIDADE[1] or vis[pts[:, 0], pts[:, 1]].mean() < 0.5:
            continue
        (ya, xa), (yb, xb) = pts.min(0), pts.max(0) + 1
        nucleo = np.zeros((yb - ya, xb - xa), bool)
        nucleo[pts[:, 0] - ya, pts[:, 1] - xa] = True
        caixa = QRect(x0 + xa, y0 + ya, xb - xa, yb - ya)
        base = np.zeros(3, np.float32)
        out.append(Tubo(plano, caixa, _estados(rec[ya:yb, xa:xb], nucleo, np.zeros_like(nucleo), base)))
    return out


def tubos_da_casa(arte: QImage, caixas) -> list[Tubo]:
    """Um circuito por caixa (px QHD) da estrutura: o tubo (o que brilha com cor) e o halo dele (a cor fraca
    até 4 px em volta), que apagado vira a parede (a mediana do que está logo depois do halo)."""
    a = _np(arte)
    out = []
    for x, y, w, h in caixas:
        g = 6
        X0, Y0 = max(0, x - g), max(0, y - g)
        X1, Y1 = min(a.shape[1], x + w + g), min(a.shape[0], y + h + g)
        rec = a[Y0:Y1, X0:X1]
        dentro = np.zeros(rec.shape[:2], bool)
        dentro[y - Y0 : y - Y0 + h, x - X0 : x - X0 + w] = True
        nucleo = dentro & (brilho_proprio(rec) > 0.5) & (_croma(rec) > 0.25) & (rec[..., 3] > 128)
        if not nucleo.any():
            continue
        # um circuito é de uma cor: a da maioria (âmbar ou ciano); o resto na caixa (um poste de vidro) fica
        quente = rec[..., 0].astype(np.int16) > rec[..., 2].astype(np.int16)
        nucleo &= quente if (nucleo & quente).sum() * 2 >= nucleo.sum() else ~quente
        perto = _dilatar(nucleo, 4)
        anel = _dilatar(nucleo, 6) & ~perto & (rec[..., 3] > 128)
        base = (np.median(rec[anel][:, :3], 0) if anel.any() else rec[nucleo][:, :3].mean(0) * APAGADO)
        halo = perto & ~nucleo & (_croma(rec) > 0.12) & (rec[..., 3] > 128) & (
            rec[..., :3].astype(np.float32).max(-1) > base.max() + 12) & (quente == quente[nucleo][0])
        ys, xs = np.nonzero(nucleo | halo)
        ya, yb, xa, xb = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        caixa = QRect(X0 + xa, Y0 + ya, xb - xa, yb - ya)
        out.append(Tubo("casa", caixa, _estados(rec[ya:yb, xa:xb], nucleo[ya:yb, xa:xb], halo[ya:yb, xa:xb],
                                                 base.astype(np.float32))))
    return out


class Neon:
    """Um grupo (``"cidade"`` ou ``"casa"``) como elemento do palco. ``montagem()``: a do tema agora;
    ``ligada()``: a luz na GPU existe; ``ativo()``: o HUD está animado; ``camera(mono)``: o deslocamento
    de cada plano (``{plano: (dx, dy)}``, px QHD, como o do ``NaGpu``); ``frentes()``: (estrutura, plano
    perto), px QHD, o que tampa a cidade."""

    plano = "ambiente"
    camada = "fundo"

    def __init__(self, grupo: str, montagem, ligada, ativo, camera=None, frentes=None, rng=None) -> None:
        self.grupo = grupo
        self.nome = f"neon:{grupo}"
        self.holograma = grupo == "cidade"   # a cidade na camada que brilha; a casa recebe a luz do quarto
        self.montagem, self.ligada, self.ativo = montagem, ligada, ativo
        self.camera = camera or (lambda mono: {})
        self.frentes = frentes or (lambda: (None, None))
        self.rng = rng or random.Random()
        self.palco = None
        self.removido = False
        self._de: tuple | None = None
        self._espera: tuple | None = None   # (chave, quando): os tubos do tema novo, depois da troca
        self.tubos: list[Tubo] = []
        self._intervalo = (0.0, 0.0)
        self._prox = math.inf
        self._agora: tuple[Tubo, tuple, float] | None = None   # (tubo, falha, início)
        self._visto: tuple | None = None
        self._caixa = QRect()
        self._antes = QRect()
        self._s = (0, 0)
        self._pronta: tuple | None = None   # (chave, imagem recortada)
        self._estado: tuple[Tubo, int] | None = None
        self._mono = 0.0

    # ---- os tubos do tema

    def _carregar(self, mono: float) -> None:
        m = self.montagem()
        f = getattr(getattr(m, "fundo", None), "falha", None)
        if f is None:
            chave = None
        elif self.grupo == "cidade":
            longe, perto = m.plano("longe", 2), m.plano("perto", 2)
            chave = ("cidade", f.cidade, *(str(a.caminho) if a is not None else None for a in (longe, perto)))
        else:
            est = m.pilha[0].caminho if (getattr(m, "inteiro", False) and m.pilha) else None
            chave = ("casa", f.casa, f.tubos, str(est) if est else None)
        if chave == self._de:
            return
        if chave is not None and (self._espera is None or self._espera[0] != chave):
            # (a troca de tema anda agora: achar os tubos custa ~0,2 s, então fica para depois dela)
            self._espera = (chave, mono + ESPERA)
            self.tubos, self._agora, self._prox = [], None, math.inf
            return
        if chave is not None and mono < self._espera[1]:
            return
        self._de, self.tubos, self._agora, self._espera = chave, [], None, None
        if chave is None:
            self._prox = math.inf
            return
        self._intervalo = f.cidade if self.grupo == "cidade" else f.casa
        if self.grupo == "cidade":
            est, _ = self.frentes()
            livre = (_np(est)[..., 3] < 128) if est is not None and not est.isNull() else None
            perto_img = QImage(chave[3]) if chave[3] else QImage()
            for nome, c in (("longe", chave[2]), ("perto", chave[3])):
                if not c:
                    continue
                vis = livre
                if nome == "longe" and not perto_img.isNull():
                    sem_perto = _np(perto_img)[..., 3] < 128
                    vis = sem_perto if vis is None else (vis & sem_perto)
                self.tubos += tubos_da_cidade(nome, QImage(c), vis)
        elif chave[3]:
            self.tubos = tubos_da_casa(QImage(chave[3]), f.tubos)
        self._agendar(mono)

    def _agendar(self, mono: float) -> None:
        a, b = self._intervalo
        self._prox = mono + self.rng.uniform(a, b) if self.tubos and b > 0 else math.inf

    # ---- palco.Elemento

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self._mono = mono
        if not self.ligada():
            self._de, self.tubos, self._agora = None, [], None
            return self._mudou(None, 0), math.inf
        self._carregar(mono)
        if self._espera is not None:
            return self._mudou(None, 0), self._espera[1]
        if not self.ativo():   # parado: a falha de agora acaba e a próxima espera
            self._agora = None
            if self._prox < math.inf:
                self._prox = max(self._prox, mono + 1.0)
            return self._mudou(None, 0), mono + 1.0 if self.tubos else math.inf
        if self._agora is None and mono >= self._prox:
            pesos = PESOS if self.grupo == "cidade" else (4, 3, 0, 1)   # a casa não troca de cor
            falha = self.rng.choices(FALHAS, weights=pesos)[0]
            self._agora = (self.rng.choice(self.tubos), falha, mono)
        if self._agora is None:
            return self._mudou(None, 0), self._prox
        tubo, falha, t0 = self._agora
        ms, fim = (mono - t0) * 1000, 0.0
        for estado, dur in falha:
            fim += dur
            if ms < fim - 1e-3:   # na borda (o prazo exato), já é o passo seguinte
                return self._mudou(tubo, estado), t0 + fim / 1000
        self._agora = None
        self._agendar(mono)
        return self._mudou(None, 0), self._prox

    def _mudou(self, tubo: Tubo | None, estado: int) -> bool:
        s = self.camera(self._mono) if tubo is not None and tubo.plano != "casa" else {}
        self._s = s.get(tubo.plano, (0, 0)) if tubo is not None else (0, 0)
        ligado = tubo is not None and estado != ACESO
        visto = (id(tubo), estado, self._s) if ligado else None
        if visto == self._visto:
            return False
        self._visto = visto
        self._antes, self._caixa = self._caixa, (tubo.caixa.translated(*self._s) if ligado else QRect())
        self._estado = (tubo, estado) if ligado else None
        return True

    def rects(self) -> list:
        return [QRectF(sp.base(r.x()), sp.base(r.y()), sp.base(r.width()), sp.base(r.height()))
                for r in (self._caixa, self._antes) if not r.isEmpty()]

    def _imagem(self) -> tuple[QPoint, QImage] | None:
        e = self._estado
        if e is None:
            return None
        tubo, estado = e
        img = tubo.imagens[estado]
        if tubo.plano == "casa":
            return tubo.caixa.topLeft(), img
        est, perto = self.frentes()
        sp_ = self.camera(self._mono).get("perto", (0, 0))
        chave = (id(tubo), estado, self._s, sp_, id(est), id(perto))
        if self._pronta is None or self._pronta[0] != chave:
            o = tubo.caixa.topLeft() + QPoint(*self._s)
            out = img.copy()
            q = QPainter(out)
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
            for fr, d in ((est, QPoint(0, 0)), (perto if tubo.plano == "longe" else None, QPoint(*sp_))):
                if fr is not None and not fr.isNull():
                    q.drawImage(d - o, fr)
            q.end()
            self._pronta = (chave, out)
        return self._caixa.topLeft(), self._pronta[1]

    def _desenhar(self, p: QPainter) -> bool:
        pronto = self._imagem()
        if pronto is None:
            return False
        canto, img = pronto
        p.save()
        p.scale(sp.BASE_K, sp.BASE_K)   # px QHD
        p.drawImage(canto, img)
        p.restore()
        return True

    def paint(self, p: QPainter, mono: float, sky, **_) -> None:
        """A casa: na camada dela (a luz do quarto em cima, como na parede). A cidade, na pintura de sempre,
        nada (só na GPU)."""
        if self.grupo == "casa" and self.ligada():
            self._desenhar(p)

    def paint_gpu(self, p: QPainter) -> bool:
        """A cidade, na camada ``vivo`` (painter na base 1920)."""
        return self._desenhar(p)

    def __repr__(self) -> str:
        return f"<Neon {self.grupo}: {len(self.tubos)} tubos>"


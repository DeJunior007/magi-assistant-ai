"""Nuvens proporcionais ao céu de verdade (Pedro aprovou em 2026-12-08, nos três cenários, na GPU e na CPU).

O ``cloud_cover`` do Open-Meteo (``santuario_clima.Clima.cobertura``) vira nuvens que passam devagar no céu:

- abaixo de ``SURGE`` não há nuvem; de ``DE`` (20%) em diante elas aumentam em número e tamanho, até o céu
  fechar em ``CHEIO`` (70%, o ``NUBLADO`` do clima: a partir daí a chuva compartilhada também fecha o céu e
  põe a garoa rala);
- passam a uns ``VEL_PX`` px QHD por segundo, para a esquerda;
- **só no céu**: atrás dos planos de longe e de perto, das torres que a arte pintou no céu e dos prédios do
  quarto (o mesmo "ar" do sol e da lua); na frente do sol e da lua;
- **a mudança de cobertura é sempre animada**: ``RampaNuvens`` leva a cobertura da tela até a pedida em
  ``RITMO_S`` (de 0 a 1), com as pontas macias. A tela empresta a dela à ``LuzGpu`` (como a ``RampaChuva``):
  a placa caindo não faz as nuvens pularem.

Na GPU, quem desenha é o passe da luz (``santuario_gpu_shaders.LUZ``, ``nuvem_k``): três oitavas de ruído por
ponto do céu, sem textura nova. A cena escreve no alfa quanto cada ponto do fundo é ar (``NAO_AR``).

Na CPU (``NuvensCpu``), uma camada pronta (``LARGURA_K`` vezes a largura do vão, que dá a volta) é recortada
no céu e no vão e repintada a cada ``PASSO_PX`` px; o limiar só é refeito quando a cobertura muda de degrau.
Com jogo aberto ou ``graficos_animados = false`` elas param e a cobertura anda em degraus maiores.

A forma das nuvens é a do estudo aprovado (``nuvens-custo``); a cor sai do céu atrás e da névoa da hora.
"""

from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QImage, QPainter

from . import santuario
from . import santuario_gpu as gpu
from . import santuario_gpu_horas as horas

log = logging.getLogger(__name__)

SURGE = (0.05, 0.20)  # a cobertura em que as primeiras nuvens aparecem (somem em degradê abaixo disso)
DE, CHEIO = 0.20, 0.70  # de onde elas crescem até onde fecham o céu (o ``NUBLADO`` do clima)
LIMIAR = (0.70, 0.12)  # o corte do ruído: em ``DE`` só as pontas passam, em ``CHEIO`` quase tudo
BORDA = 0.10  # a borda macia da nuvem, no ruído
OPACA = 0.88  # o miolo deixa passar um pouco do céu (o sol e a lua velados, não apagados)
ESCALA = (340.0, 95.0)  # px QHD de uma célula do ruído (largas e baixas)
VEL = 0.012  # células por segundo: ``VEL * ESCALA[0]`` ≈ 4 px QHD/s
VEL_PX = VEL * ESCALA[0]
DERIVA = 0.007  # (GPU) a segunda oitava anda um pouco mais devagar: a nuvem muda de forma
OITAVAS = ((0.55, 1.0), (0.30, 2.1), (0.15, 4.3))  # (peso, frequência); na CPU 1, 2 e 4 (dá a volta)
FAIXA = (600.0, 940.0)  # y do recorte da luz: somem perto do horizonte (no vão de baixo há cidade)
NAO_AR = 0.05  # (GPU) a cena guarda (1 - ar) × isto no alfa do fundo: 0 = céu aberto
RITMO_S = 90.0  # de 0 a 1 de cobertura (20 pontos: 18 s)
MACIO_S = 2.5

# CPU
PASSO_PX = 2  # px QHD por repintura: ~2 por segundo
PASSOS, PASSOS_QUIETO = 20, 5  # degraus da cobertura na tela (cada um refaz o limiar e repinta o vão)
OCIOSO_S = 2.0
ENTRADA_S, ENTRADA_PASSOS = 2.0, 4  # a camada que acabou de ficar pronta (outro tema) entra devagar
MARGEM = 24  # px QHD em volta do vão: o céu anda 3,6× a câmera (±3 px), e a máscara dele vai junto
LARGURA_K = 2  # a camada tem pelo menos isto vezes a largura do vão (dá a volta)
CEU_ALFA = 51  # vão do céu no ambiente: o mesmo corte das gotas


def _suave(a: float, b: float, v: float) -> float:
    t = min(1.0, max(0.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def forma(cobertura: float) -> tuple[float, float]:
    """(o limiar do ruído, a presença 0 a 1) para a ``cobertura`` (0 a 1): o ``nuvem_k`` do shader."""
    pres = _suave(SURGE[0], SURGE[1], cobertura)
    k = min(1.0, max(0.0, (cobertura - DE) / (CHEIO - DE)))
    return round(LIMIAR[0] + (LIMIAR[1] - LIMIAR[0]) * k, 4), round(pres, 4)


def cobertura_de(clima) -> float:
    """A cobertura (0 a 1) de um ``santuario_clima.Clima``; 0 sem ele (ou num que não sabe das nuvens)."""
    ler = getattr(clima, "cobertura", None)
    return float(ler()) if callable(ler) else 0.0


class RampaNuvens:
    """Leva a cobertura da tela até a pedida, sem salto: ``RITMO_S`` de 0 a 1, com as pontas macias."""

    def __init__(self) -> None:
        self._v = 0.0  # o passo reto
        self._s = 0.0  # o que aparece
        self._mono: float | None = None

    @property
    def agora(self) -> float:
        return self._s

    def andar(self, alvo: float, mono: float) -> float:
        alvo = min(1.0, max(0.0, float(alvo)))
        dt = 0.0 if self._mono is None else max(0.0, mono - self._mono)
        self._mono = mono
        dt = min(dt, 600.0)  # a tela ficou escondida: 10 min bastam para qualquer caminho
        while dt > 0:
            passo = min(dt, 0.5)
            dt -= passo
            v = self._v
            v = min(alvo, v + passo / RITMO_S) if alvo > v else max(alvo, v - passo / RITMO_S)
            s = self._s + (v - self._s) * (1 - math.exp(-passo / MACIO_S))
            self._v, self._s = v, v if v == alvo and abs(v - s) < 0.001 else s
        return self._s

    def chegou(self, alvo: float) -> bool:
        return abs(self._s - min(1.0, max(0.0, alvo))) < 0.001


def ncor(pesos: tuple[float, float, float]) -> tuple[float, float, float]:
    """A cor da névoa da hora (a das receitas da GPU) para os ``pesos`` (dia, tarde, noite)."""
    out = [0.0, 0.0, 0.0]
    for w, nome in zip(pesos, horas.NOMES, strict=True):
        for i, v in enumerate(horas.RECEITAS[nome]["ncor"]):
            out[i] += w * v
    return out[0], out[1], out[2]


def cor_base(lum: np.ndarray, nc: tuple[float, float, float]) -> np.ndarray:
    """A cor da nuvem (0 a 1) sobre um céu de brilho ``lum`` (0 a 1): a do shader (cinza claro puxado para a
    névoa da hora; mais escura num céu escuro)."""
    nc = np.asarray(nc, np.float32)
    ln = max(float(nc @ np.array([0.299, 0.587, 0.114], np.float32)), 0.01)
    lum = np.asarray(lum, np.float32)[..., None]
    return 0.5 * (0.62 + 0.38 * lum) + 0.5 * (nc / ln) * (0.35 + 0.6 * lum)


# ---------------------------------------------------------------- a CPU


def _hash(a: np.ndarray, b) -> np.ndarray:
    h = (np.asarray(a, np.int64) * 374761393 + np.asarray(b, np.int64) * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def _vnoise_x(xs: np.ndarray, ys: np.ndarray, periodo: int, semente: int) -> np.ndarray:
    """Ruído de valor suave que dá a volta em x a cada ``periodo`` células (``xs``, ``ys`` em células). Os
    sorteios são feitos só nos nós da grade (poucos) e depois lidos por índice."""
    x0, y0 = np.floor(xs).astype(np.int64), np.floor(ys).astype(np.int64)
    fx, fy = (xs - x0).astype(np.float32), (ys - y0).astype(np.float32)
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    yl = np.arange(int(y0.min()), int(y0.max()) + 2)
    g = _hash(np.arange(periodo)[None, :], yl[:, None] * 7919 + semente)  # (nós em y, nós em x)
    iy = y0 - yl[0]
    X0, X1 = x0 % periodo, (x0 + 1) % periodo
    lin0, lin1 = g[iy], g[iy + 1]  # (linhas, nós em x)
    a = lin0[:, X0] + (lin0[:, X1] - lin0[:, X0]) * fx[None, :]
    b = lin1[:, X0] + (lin1[:, X1] - lin1[:, X0]) * fx[None, :]
    return a + (b - a) * fy[:, None]


def campo(largura: int, altura: int, y0: float) -> np.ndarray:
    """O ruído das nuvens (0 a 255, uint8) numa camada de ``largura`` px QHD (múltiplo de ``ESCALA[0]``: dá a
    volta) e ``altura`` px, a partir da linha ``y0`` do recorte da luz."""
    cel = round(largura / ESCALA[0])
    xs = np.arange(largura, dtype=np.float64) / ESCALA[0]
    ys = (np.arange(altura, dtype=np.float64) + y0) / ESCALA[1]
    f = np.zeros((altura, largura), np.float32)
    for n, (peso, _) in enumerate(OITAVAS):
        k = 2**n  # na CPU as frequências são inteiras: a camada dá a volta sem emenda
        f += peso * _vnoise_x(xs * k, ys * k + 3.0 * n, cel * k, 13 + 101 * n)
    return np.clip(f * 255 + 0.5, 0, 255).astype(np.uint8)


def _rgba(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return a[:, : 4 * img.width()].reshape(img.height(), img.width(), 4).copy()


def _alfa8(a: np.ndarray) -> QImage:
    """Uma máscara (0 a 1) como imagem de alfa (o ``DestinationIn`` só lê o alfa)."""
    b = np.ascontiguousarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8))
    return QImage(b.data, b.shape[1], b.shape[0], b.shape[1], QImage.Format.Format_Alpha8).copy()


def _escalar(img: QImage, k: float) -> QImage:
    if k == 1.0:
        return img
    w, h = max(1, round(img.width() * k)), max(1, round(img.height() * k))
    return img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


_AR: dict[tuple, np.ndarray] = {}  # só o último (a chuva e as nuvens da CPU pedem o mesmo)
_AR_TRAVA = threading.Lock()


def ar_do_ceu(m, ceu: QImage) -> np.ndarray:
    """``_ar_do_ceu`` guardado: o último, pela arte do céu (a do tema ou a de hoje). Não mexa no que volta."""
    fundo = m.fundo.longe.profundidade if m.fundo is not None else None
    chave = (m.ceu, m.ceu_prof, m.planos, fundo) if m.ceu is not None else ("hoje", ceu.size().width())
    with _AR_TRAVA:
        if chave in _AR:
            return _AR[chave]
    ar = _ar_do_ceu(m, ceu)
    with _AR_TRAVA:
        _AR.clear()
        _AR[chave] = ar
    return ar


def _ar_do_ceu(m, ceu: QImage) -> np.ndarray:
    """Quanto cada px QHD do céu de agora é ar (0 a 1; fora do recorte ``gpu.TEX``, 0): o mesmo do shader.
    O céu de hoje: o que não é prédio na arte (o brilho relativo de ``gpu.ceu_relativo``). Um tema: o que
    está bem longe no mapa dele (os planos, as torres que a arte pintou no céu:
    ``santuario_gpu_luz.ceus_do_tema``).
    """
    x, y, w, h = gpu.TEX
    out = np.zeros((santuario.REF[1], santuario.REF[0]), np.float32)
    if m.ceu is None:
        r = _rgba(gpu.ceu_relativo(ceu.copy(x, y, w, h)))[..., 3].astype(np.float32) / 63.75
        ys = (np.arange(h, dtype=np.float32) + y - gpu.REC[1])[:, None]
        t = np.clip((r - 0.95) / (0.80 - 0.95), 0, 1)
        u = np.clip((ys - 380.0) / 50.0, 0, 1)
        ar = 1 - (t * t * (3 - 2 * t)) * (u * u * (3 - 2 * u))
    else:
        from . import santuario_gpu_luz as gl

        ceus = gl.ceus_do_tema((m.ceu, (), m.ceu_prof, m.planos, m.fundo), torres=True)
        if not ceus:
            return out
        prof = _rgba(next(iter(ceus.values())))[..., 3].astype(np.float32) / 255 * 0.28
        t = np.clip((prof - 0.03) / (0.01 - 0.03), 0, 1)
        ar = t * t * (3 - 2 * t)
    out[y: y + h, x: x + w] = ar
    return out


@dataclass
class Camada:
    """O que as nuvens da CPU precisam de um tema num tamanho. ``rect``: o vão (px do dispositivo, no plano
    do ambiente); ``vao``: a máscara dele; ``ar``: a do céu (com ``MARGEM`` em volta, no plano do céu);
    ``campo``: o ruído (px QHD, ``largura`` dá a volta); ``lum``: o brilho do céu em cada linha (0 a 1)."""

    k: float
    rect: QRect
    vao: QImage
    ar: QImage
    campo: np.ndarray
    largura: int
    lum: np.ndarray
    y0: int  # a primeira linha (QHD) da camada (a do ``ar``)
    ar_em: QPoint  # onde a máscara do ar (e a camada) começa, em px do dispositivo a partir do ``rect``


def _pedir_camadas() -> tuple:
    """(o ambiente, o céu, a montagem) de agora para ``camada_de``: o que já está no cache da pintura vem
    pronto (``QImage``; os ``QPixmap`` só na linha da interface); o resto vai como (nome, montagem, hora) e é
    composto noutra thread (``santuario._compor`` só usa ``QImage``)."""
    m, h = santuario.montagem(), santuario._hora
    ref = QSize(*santuario.REF)
    out = []
    for nome in ("ambiente", "ceu"):
        pm = santuario._NO_DISP.get((nome, ref.width(), ref.height(), None, santuario.chave_tema(nome, m, h)))
        out.append(pm.toImage() if pm is not None else (nome, m, h))
    return out[0], out[1], m


def camada(tam: QSize) -> Camada | None:
    """A ``Camada`` do tema de agora no tamanho ``tam``, nesta thread (prévias e testes)."""
    return camada_de(*_pedir_camadas(), tam)


def camada_de(amb, ceu, m, tam: QSize) -> Camada | None:
    """A ``Camada`` de ``m`` (``amb`` e ``ceu`` de ``_pedir_camadas``) no tamanho ``tam`` (``None``: sem as
    camadas ou sem céu à vista). Só ``QImage`` e numpy: roda fora da linha da interface."""
    amb, ceu = (santuario._compor(*v) if isinstance(v, tuple) else v for v in (amb, ceu))
    ref = QSize(*santuario.REF)
    if amb is None or ceu is None or amb.size() != ref or ceu.size() != ref:
        return None
    k = tam.width() / santuario.REF[0]
    ar = ar_do_ceu(m, ceu)
    vao = _rgba(amb)[..., 3] < CEU_ALFA
    rx, ry, rw, rh = gpu.REC
    dentro = np.zeros(vao.shape, bool)
    dentro[ry: min(ry + rh, ry + round(FAIXA[1])), rx: rx + rw] = True
    vao &= dentro
    ve = vao & (ar > 0.01)
    if not ve.any():
        return None
    ys, xs = np.where(ve)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
    mx0, my0 = max(0, x0 - MARGEM), max(0, y0 - MARGEM)
    mx1, my1 = min(ar.shape[1], x1 + MARGEM), min(ar.shape[0], y1 + MARGEM)
    largura = math.ceil(LARGURA_K * (mx1 - mx0) / ESCALA[0]) * round(ESCALA[0])
    c = campo(largura, my1 - my0, my0 - ry)
    lum = _rgba(ceu.copy(mx0, my0, mx1 - mx0, my1 - my0))[..., :3].astype(np.float32) @ np.array(
        [0.299, 0.587, 0.114], np.float32) / 255
    a = ar[my0:my1, mx0:mx1]
    linhas = np.full(my1 - my0, np.nan, np.float32)
    for i in range(len(linhas)):
        s = a[i] > 0.5
        if s.any():
            linhas[i] = float(np.median(lum[i][s]))
    ok = ~np.isnan(linhas)
    if ok.any():
        linhas = np.interp(np.arange(len(linhas)), np.where(ok)[0], linhas[ok])
    else:
        linhas = np.zeros_like(linhas)
    rect = QRect(round(x0 * k), round(y0 * k), max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k)))
    return Camada(
        k=k,
        rect=rect,
        vao=_escalar(_alfa8(vao[y0:y1, x0:x1].astype(np.float32)), k),
        ar=_escalar(_alfa8(a), k),
        campo=c,
        largura=largura,
        lum=linhas.astype(np.float32),
        y0=my0,
        ar_em=QPoint(round((mx0 - x0) * k), round((my0 - y0) * k)),
    )


def pintar_camada(c: Camada, cobertura: float, nc: tuple[float, float, float]) -> QImage | None:
    """As nuvens da ``cobertura`` (a camada inteira, px do dispositivo, premultiplicada); ``None`` sem
    nuvem."""
    lim, pres = forma(cobertura)
    if pres <= 0:
        return None
    f = c.campo.astype(np.float32) / 255
    t = np.clip((f - lim) / BORDA, 0, 1)
    ys = (np.arange(f.shape[0], dtype=np.float32) + c.y0 - gpu.REC[1])[:, None]
    u = np.clip((FAIXA[1] - ys) / (FAIXA[1] - FAIXA[0]), 0, 1)
    a = (t * t * (3 - 2 * t)) * (u * u * (3 - 2 * u)) * (pres * OPACA)
    sh = np.clip((f - 0.4) / 0.5, 0, 1)
    sh = 0.92 + 0.16 * sh * sh * (3 - 2 * sh)
    rgb = np.clip(cor_base(c.lum, nc)[:, None, :] * sh[..., None], 0, 1)
    out = np.empty(f.shape + (4,), np.uint8)
    out[..., :3] = np.clip(rgb * a[..., None] * 255 + 0.5, 0, 255)
    out[..., 3] = np.clip(a * 255 + 0.5, 0, 255)
    out = np.ascontiguousarray(out)
    img = QImage(out.data, out.shape[1], out.shape[0], out.shape[1] * 4,
                 QImage.Format.Format_RGBA8888_Premultiplied).convertToFormat(
        QImage.Format.Format_ARGB32_Premultiplied)
    return _escalar(img, c.k)


class _Carga:
    """Monta a ``Camada`` fora da linha do desenho (uns 0,3 a 0,9 s, uma vez por tema e tamanho)."""

    def __init__(self, chave: tuple, tam: QSize, sincrona: bool) -> None:
        self.chave, self.c, self.pronta = chave, None, threading.Event()
        self._pedido = (*_pedir_camadas(), QSize(tam))
        if sincrona:
            self._abrir()
        else:
            threading.Thread(target=self._abrir, name="santuario-nuvens", daemon=True).start()

    def _abrir(self) -> None:
        try:
            self.c = camada_de(*self._pedido)
        except Exception:  # noqa: BLE001 - arte ruim não derruba o HUD: fica sem nuvens na CPU
            log.exception("nuvens na CPU: a camada não abriu")
        finally:
            self._pedido = None
            self.pronta.set()


class NuvensCpu:
    """As nuvens do céu na CPU. ``tick`` anda a rampa e diz o que repintar; ``pintar`` pinta (atrás dela e da
    chuva, logo depois do céu e do ambiente). A ``Camada`` de cada tema é montada noutra thread assim que o
    clima pede nuvem (``sincrona``: na hora, para testes e prévias); quando fica pronta com nuvem já pedida
    (a troca de tema), entra em ``ENTRADA_S``."""

    def __init__(self) -> None:
        self.rampa = RampaNuvens()
        self.sincrona = False
        self.mostra = 0.0  # a cobertura na tela (em degraus)
        self.entrada = 1.0  # a camada nova aparecendo (em degraus)
        self.ativa = False
        self.quieto = False
        self._passo = 0
        self._chave: tuple | None = None  # a do tema e do tamanho de ``_c``
        self._c: Camada | None = None
        self._carga: _Carga | None = None
        self._pronta_em: float | None = None
        self._img: tuple[tuple, QImage | None] | None = None
        self._quadro: tuple[tuple, QImage] | None = None
        self._rect: QRect | None = None  # o último vão pintado (px da tela)

    @property
    def visiveis(self) -> bool:
        return self.ativa and self._c is not None and self.entrada > 0 and forma(self.mostra)[1] > 0

    def tick(self, alvo: float, mono: float, ativa: bool, quieto: bool,
             tam: QSize) -> tuple[list[QRect], float]:
        """``alvo``: a cobertura do clima (0 a 1; 0 sem clima ou num tema sem nuvens); ``ativa``: a pintura da
        CPU aparece (sem a GPU mandando, fora de uma troca). Devolve (o que repintar, o próximo prazo)."""
        cob = self.rampa.andar(alvo, mono)
        n = PASSOS_QUIETO if quieto else PASSOS
        mostra = round(cob * n) / n if cob > 0.004 else 0.0
        antes = (self.visiveis, self.mostra, self.entrada, self._c)
        self.mostra, self.ativa, self.quieto = mostra, ativa, quieto
        prazo = mono + (OCIOSO_S if self.rampa.chegou(alvo) else 0.5)
        if ativa and (alvo > 0 or mostra > 0):  # a camada do tema de agora (montada noutra thread)
            if not self._pegar(tam, mono):
                prazo = min(prazo, mono + 0.1)
        if self._pronta_em is not None:
            k = min(1.0, (mono - self._pronta_em) / ENTRADA_S)
            self.entrada = math.floor(k * ENTRADA_PASSOS) / ENTRADA_PASSOS
            if k < 1:
                degrau = ENTRADA_S / ENTRADA_PASSOS
                prazo = min(prazo, self._pronta_em + (self.entrada * ENTRADA_PASSOS + 1) * degrau)
            else:
                self._pronta_em = None
        sujo = antes != (self.visiveis, self.mostra, self.entrada, self._c) and (antes[0] or self.visiveis)
        if self.visiveis and not quieto:
            passo = int(mono * VEL_PX / PASSO_PX)
            if passo != self._passo:
                self._passo = passo
                sujo = True
            prazo = min(prazo, (passo + 1) * PASSO_PX / VEL_PX)
        if not sujo:
            return [], prazo
        rects = [self._rect] if self._rect is not None else []
        if self.visiveis:
            dx, dy = santuario.deslocamento()
            self._rect = self._c.rect.translated(dx, dy)
            rects = [self._rect] if not rects or rects[0] == self._rect else [*rects, self._rect]
        return rects, prazo

    def _pegar(self, tam: QSize, mono: float) -> bool:
        """A camada do tema e do tamanho de agora está pronta? Se não, pede (noutra thread)."""
        from . import santuario_chuva_cpu as cc

        ch = (cc.chave(), tam.width(), tam.height())
        if ch == self._chave:
            return True
        if self._carga is None or self._carga.chave != ch:
            self._carga = _Carga(ch, tam, self.sincrona)
        if not self._carga.pronta.is_set():
            return False
        com_nuvem = self._c is not None or forma(self.mostra)[1] > 0
        self._chave, self._c, self._carga = ch, self._carga.c, None
        self._img = self._quadro = None
        if com_nuvem:  # já havia nuvem (outro tema): a nova entra devagar
            self._pronta_em, self.entrada = mono, 0.0
        return True

    def camada(self, tam: QSize) -> Camada | None:
        """A camada pronta, se é a do tema e do tamanho de agora."""
        from . import santuario_chuva_cpu as cc

        return self._c if self._chave == (cc.chave(), tam.width(), tam.height()) else None

    def _camada_pintada(self, c: Camada, pesos: tuple[float, float, float]) -> QImage | None:
        nc = tuple(round(v, 2) for v in ncor(pesos))
        ch = (self.mostra, nc, id(c))
        if self._img is None or self._img[0] != ch:
            self._img = (ch, pintar_camada(c, self.mostra, nc))
            self._quadro = None
        return self._img[1]

    def pintar(self, p: QPainter, dev: QRect, tam: QSize,
               pesos: tuple[float, float, float] = (0.0, 0.0, 1.0)) -> None:
        """As nuvens do passo de agora, com ``p`` em px do dispositivo. ``pesos``: os da hora (a cor)."""
        if not self.visiveis:
            return
        c = self.camada(tam)
        if c is None:
            return
        dx, dy = santuario.deslocamento()
        onde = c.rect.translated(dx, dy)
        if not dev.intersects(onde):
            return
        img = self._camada_pintada(c, pesos)
        if img is None:
            return
        # o céu anda mais que o ambiente
        cx, cy = round(dx * santuario.FRACAO_CEU) - dx, round(dy * santuario.FRACAO_CEU) - dy
        ch = (self._passo, cx, cy, id(img))
        if self._quadro is None or self._quadro[0] != ch:
            q_img = QImage(c.rect.size(), QImage.Format.Format_ARGB32_Premultiplied)
            q_img.fill(0)
            q = QPainter(q_img)
            # a camada e a máscara do ar estão no plano do céu; a do vão, no do ambiente
            ox, oy = cx + c.ar_em.x(), cy + c.ar_em.y()
            lw = img.width()
            x = ox - round(self._passo * PASSO_PX * c.k) % lw  # para a esquerda, dando a volta
            while x > 0:
                x -= lw
            while x < q_img.width():
                q.drawImage(x, oy, img)
                x += lw
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            q.drawImage(ox, oy, c.ar)
            q.drawImage(0, 0, c.vao)
            q.end()
            self._quadro = (ch, q_img)
        if self.entrada < 1:
            p.save()
            p.setOpacity(self.entrada)
        p.drawImage(onde.topLeft(), self._quadro[1])
        if self.entrada < 1:
            p.restore()
        self._rect = onde


__all__ = [
    "CHEIO", "DE", "NAO_AR", "NuvensCpu", "RampaNuvens", "VEL_PX", "ar_do_ceu", "camada", "campo",
    "cobertura_de", "forma",
    "ncor", "pintar_camada",
]

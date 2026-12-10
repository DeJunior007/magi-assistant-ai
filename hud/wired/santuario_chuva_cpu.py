"""A chuva do quarto sem a placa (2026-12-06, Pedro: "tá chovendo mas não tá chovendo pra Condessa").

A chuva do quarto (S5 da ``santuario-luz``) só existia no shader. Com a luz na CPU (``[hud] luz`` sem
``"gpu"``, o disjuntor aberto depois de uma queda, a placa que não coube no teto), o topo dizia chuva e o
quarto ficava seco. Aqui ela existe sem a placa, barata e no mesmo ritmo:

- a mesma ``RampaChuva`` e o mesmo ``Clarao`` da luz na GPU (a tela empresta os dela à ``LuzGpu``): a placa
  caindo no meio da chuva não faz a chuva pular, e a CPU começa de onde ela estava;
- **o véu**: o céu fechando escurece o quarto na cor da hora (dia, tarde, noite), em ``PASSOS`` degraus (cada
  degrau, uma repintura da tela);
- **as gotas**: riscos em duas distâncias, como as do shader, só nos vãos do céu (o alfa do ambiente), a
  ``GOTAS_QPS`` quadros por segundo e atrás dela;
- **o piso molhado**: a garoa só umedece (o piso escurece); a chuva forte enche as poças, que espelham o
  quarto parado na linha de cada piso (a do quarto, ou as da ``[geometria]`` do tema). Só onde molha: no
  quarto, o piso todo (é varanda); num cenário inteiro, o que fica ao ar livre ou embaixo de uma janela
  (``santuario_gpu_inteiro.exposto``, o mesmo mapa da GPU);
- **o clarão** da trovoada: o mesmo, só nos vãos (``[hud] clima_clarao``).

Com jogo aberto ou ``graficos_animados = false`` (``quieto``): as gotas param no lugar, sem clarão, e o véu e
o piso andam em degraus maiores. Com a GPU mandando (``LuzGpu.manda``), nada daqui pinta.

As máscaras (os vãos, o piso, o reflexo) saem do ambiente da montagem de agora, uma vez por tema e tamanho
(``Mascaras``), e só quando chove.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QLineF, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from . import santuario
from . import santuario_gpu as gpu
from . import santuario_gpu_horas as horas
from . import santuario_gpu_inteiro as gi
from . import santuario_nuvens as nuvens

GOTAS_QPS = 6  # os quadros das gotas por segundo (o shader anda a 10–15; aqui cada um repinta os vãos)
CLARAO_QPS = 10
PASSOS = 20  # degraus do véu e do piso: a rampa de 30 a 90 s vira uma repintura a cada 1,5–4,5 s
PASSOS_QUIETO = 5
CLARAO_PASSOS = 10
OCIOSO_S = 2.0  # sem nada andando, olha a chuva pedida a cada tanto (o clima muda devagar)

CEU_ALFA = gi.CEU_ALFA  # vão do céu: o mesmo corte das gotas do shader (``s.a < 0.2``)
FAIXA_MIN = 20  # px QHD de vão numa linha para ela contar
FAIXA_AREA = 4000  # px QHD: vãos menores não repintam sozinhos (as gotas ali nem se veem)

#: as duas distâncias das gotas, como no shader (px QHD): largura da coluna, altura da célula, velocidade
#: (células/s), peso e a espessura do risco
CAMADAS_GOTAS = ((6.0, 110.0, 5.0, 0.16, 3.0), (14.0, 190.0, 6.5, 0.30, 5.0))
GOTA_COR = (140, 158, 217)  # vec3(0.55, 0.62, 0.85)

#: o véu da chuva por hora: (cor, opacidade com o céu fechado e as nuvens pesadas)
VEU = {"dia": ((58, 70, 96), 0.28), "tarde": ((70, 52, 84), 0.30), "noite": ((6, 8, 24), 0.30)}
#: as nuvens fechando o vão de cima (a lua e o sol somem atrás), como as do shader: (cor, opacidade)
NUVEM = {"dia": ((140, 150, 170), 0.80), "tarde": ((112, 92, 116), 0.80), "noite": ((26, 29, 50), 0.82)}
NUVEM_ATE = (400, 560)  # y QHD: cheias até o primeiro, somem até o segundo (no vão de baixo há cidade)
UMIDO_COR, UMIDO_ALFA = (8, 12, 28), 0.24  # o piso molhado escurece
PISO_MACIO = 9  # px QHD: as beiradas de cima e de baixo do piso molhado se desfazem
REFLEXO_TOM = (0.78, 0.84, 0.98)  # a água quase não pega a cor do quarto
CLARAO_COR, CLARAO_FORCA = (205, 225, 255), 0.55
POCA_DE, POCA_ATE = 0.30, 0.95  # o ``piso`` da rampa em que as poças começam e enchem


def _suave(a: float, b: float, v: float) -> float:
    t = min(1.0, max(0.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ruido(a: np.ndarray, b) -> np.ndarray:
    """0 a 1, um por par de inteiros (sempre o mesmo)."""
    h = (np.asarray(a, np.int64) * 374761393 + np.asarray(b, np.int64) * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def _vnoise(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Ruído de valor (grade de ``ruido``), suave, nas coordenadas ``xs`` (colunas) × ``ys`` (linhas)."""
    x0, y0 = np.floor(xs).astype(np.int64), np.floor(ys).astype(np.int64)
    fx, fy = xs - x0, ys - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    X, Y = x0[None, :], y0[:, None]

    def v(dx, dy):
        return ruido(X + dx, (Y + dy) * 7919 + 13)

    a = v(0, 0) + (v(1, 0) - v(0, 0)) * fx[None, :]
    b = v(0, 1) + (v(1, 1) - v(0, 1)) * fx[None, :]
    return a + (b - a) * fy[:, None]


def _rgba(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return a[:, : 4 * img.width()].reshape(img.height(), img.width(), 4).copy()


def _img(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a)
    h, w = a.shape[:2]
    return QImage(a.data, w, h, w * 4, QImage.Format.Format_RGBA8888_Premultiplied).convertToFormat(
        QImage.Format.Format_ARGB32_Premultiplied)


@dataclass
class Mascaras:
    """Tudo o que a chuva precisa de um tema num tamanho, em px do dispositivo e no plano do ambiente
    (sem o deslocamento da câmera). ``ceu``: o vão (alfa) no ``ceu_rect``; ``faixas``: os retângulos dos
    vãos (o que as gotas repintam); ``umido``/``pocas``: as camadas do piso molhado, ``piso_rect``."""

    k: float
    ceu: QImage | None
    clarao: QImage | None
    ceu_rect: QRect
    faixas: list[QRect]
    umido: QImage | None
    pocas: QImage | None
    piso_rect: QRect
    nuvem: QImage | None = None  # o vão de cima (alfa, branco), no ``ceu_rect``


def _faixas(vao: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Os vãos em faixas de linhas seguidas: (x0, y0, x1, y1) px QHD, ``x1``/``y1`` exclusivos."""
    linhas = vao.sum(axis=1) >= FAIXA_MIN
    out, y = [], 0
    h = len(linhas)
    while y < h:
        if not linhas[y]:
            y += 1
            continue
        y0 = y
        while y < h and (linhas[y] or (y + 4 < h and linhas[y: y + 5].any())):
            y += 1
        cols = np.where(vao[y0:y].any(axis=0))[0]
        if len(cols) and (y - y0) * (cols[-1] + 1 - cols[0]) >= FAIXA_AREA:
            out.append((int(cols[0]), y0, int(cols[-1]) + 1, y))
    return out


def _escalar(img: QImage, k: float) -> QImage:
    if k == 1.0:
        return img
    w, h = max(1, round(img.width() * k)), max(1, round(img.height() * k))
    return img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _rect(x0: int, y0: int, x1: int, y1: int, k: float) -> QRect:
    a, b = math.floor(x0 * k), math.floor(y0 * k)
    return QRect(a, b, math.ceil(x1 * k) - a, math.ceil(y1 * k) - b)


def _camadas_qhd() -> tuple[QImage | None, QImage | None]:
    """(o ambiente, o céu) da montagem de agora em px QHD, como o ``santuario.no_dispositivo`` os monta (numa
    tela QHD, os mesmos que ele já guarda para a pintura)."""
    m, h = santuario.montagem(), santuario._hora
    ref = QSize(*santuario.REF)
    out = []
    for nome in ("ambiente", "ceu"):
        pm = santuario._NO_DISP.get((nome, ref.width(), ref.height(), None, santuario.chave_tema(nome, m, h)))
        if pm is not None:
            out.append(pm.toImage())
        elif santuario.chave_tema(nome, m, h) is None:
            out.append(santuario._original(santuario.caminhos()[nome]))
        else:
            out.append(santuario._compor(nome, m, h))
    return out[0], out[1]


def chave() -> tuple:
    """O que as máscaras dependem (fora o tamanho)."""
    m, h = santuario.montagem(), santuario._hora
    return (santuario.chave_tema("ambiente", m, h), santuario.chave_tema("ceu", m, h),
            tuple(santuario.caminhos().values()), m.inteiro, m.geometria)


def piso_qhd(alfa: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """(o quanto cada px QHD do piso molha, 0 a 1; as linhas onde as poças espelham, y QHD). O quarto: o
    material piso do ``mapa-profundidade`` (o mesmo da GPU), todo molhável, espelhando no pé do guarda-corpo.
    Um cenário inteiro: a faixa de cada piso da ``[geometria]`` com o ``exposto`` dele."""
    h, w = alfa.shape
    out = np.zeros((h, w), np.float32)
    m = santuario.montagem()
    x, y, tw, th = gpu.TEX
    if m.inteiro and m.pilha and m.geometria is not None:
        pisos = gi.pisos_qhd(m.geometria)
        ys = np.arange(h)[:, None]
        chao = np.zeros((h, 1), bool)
        for py in pisos:
            chao |= (ys >= py - gi.PISO_ACIMA) & (ys <= py + gi.PISO_ABAIXO)
        dentro = np.zeros((h, w), bool)
        dentro[y: y + th, x: x + tw] = True
        piso = (alfa > gi.OPACO) & chao & dentro
        out[piso] = (gi.molhavel(alfa, 0, pisos) / 255.0)[piso]
        return out, sorted(py - gi.PISO_ACIMA for py in pisos)
    mapa = QImage(str(santuario.SANTUARIO_DIR / "mapa-profundidade.png"))
    if mapa.isNull() or (mapa.width(), mapa.height()) != (tw, th):
        return out, []
    b = _rgba(mapa)[..., 2]
    out[y: y + th, x: x + tw] = (b > 229).astype(np.float32)
    return out, [gpu.ESPELHO_QUARTO[0] + gpu.REC[1]]


def mascaras(tam: QSize) -> Mascaras | None:
    """As ``Mascaras`` do tema de agora no tamanho ``tam`` (``None`` sem as camadas)."""
    amb, ceu = _camadas_qhd()
    if amb is None or amb.size() != QSize(*santuario.REF):
        return None
    k = tam.width() / santuario.REF[0]
    ra = _rgba(amb)
    alfa = ra[..., 3]
    vao = alfa < CEU_ALFA
    faixas = _faixas(vao)
    vazio = QRect()
    if faixas:
        x0, y0 = min(f[0] for f in faixas), min(f[1] for f in faixas)
        x1, y1 = max(f[2] for f in faixas), max(f[3] for f in faixas)
        corte = vao[y0:y1, x0:x1]
        a = np.zeros(corte.shape + (4,), np.uint8)
        a[corte] = 255
        ceu_img = _escalar(_img(a), k)
        c = np.zeros_like(a)
        c[corte] = (*CLARAO_COR, 255)
        clarao_img = _escalar(_img(c), k)
        ys = np.arange(y0, y1, dtype=np.float32)[:, None]
        alto = np.clip((NUVEM_ATE[1] - ys) / (NUVEM_ATE[1] - NUVEM_ATE[0]), 0, 1)
        n = np.zeros_like(a)
        # só no céu: atrás dos planos, das torres e dos prédios (o ar das nuvens do ``santuario_nuvens``)
        ar = 1.0
        if ceu is not None and ceu.size() == amb.size():
            ar = nuvens.ar_do_ceu(santuario.montagem(), ceu)[y0:y1, x0:x1]
        n[..., :] = np.round(255 * corte * ar * (alto * alto * (3 - 2 * alto)))[..., None].astype(np.uint8)
        nuvem_img = _escalar(_img(n), k) if n[..., 3].any() else None
        ceu_rect = QRect(QPoint(round(x0 * k), round(y0 * k)), ceu_img.size())
    else:
        ceu_img = clarao_img = nuvem_img = None
        ceu_rect = vazio
    molha, linhas = piso_qhd(alfa)
    umido = pocas = None
    piso_rect = vazio
    if linhas and (molha > 0.01).any():
        ys, xs = np.where(molha > 0.01)
        x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1
        f = _macio(molha[y0:y1, x0:x1])
        u = np.zeros(f.shape + (4,), np.float32)
        u[..., 3] = f * UMIDO_ALFA
        for i, v in enumerate(UMIDO_COR):
            u[..., i] = v * u[..., 3]
        umido = _escalar(_img(_premul(u)), k)
        # o reflexo: o fundo parado (céu + ambiente) espelhado na linha do piso de cada linha
        lin = np.arange(y0, y1)
        sobe = np.array([max([v for v in linhas if v <= y + 0.5], default=linhas[0]) for y in lin])
        # espelha no pé do que está logo acima (o PC, um vaso), não na linha do piso (o ``pe_acima`` da GPU)
        pe = _pe_acima(molha[y0:y1, x0:x1] > 0.01, sobe - y0) + y0
        src = np.clip(np.round(2 * pe - lin[:, None] - 2).astype(np.int64), 0, alfa.shape[0] - 1)
        s0, s1 = int(src.min()), int(src.max()) + 1  # só as linhas que a poça espelha
        fundo = ra[s0:s1, x0:x1, :3].astype(np.float32)
        if ceu is not None and ceu.size() == amb.size():
            rc = _rgba(ceu.copy(x0, s0, x1 - x0, s1 - s0)).astype(np.float32)
            fundo += rc[..., :3] * (1 - ra[s0:s1, x0:x1, 3:4] / 255.0)
        r = fundo[src - s0, np.arange(x1 - x0)[None, :]] * np.array(REFLEXO_TOM, np.float32) * 0.9
        poca = _vnoise(np.arange(x0, x1) / 85.0 + 3.0, lin / 20.0 + 3.0)
        poca = np.clip((poca - 0.40) / 0.16, 0, 1)
        poca = poca * poca * (3 - 2 * poca)
        longe = np.clip((lin[:, None] - pe - 8.0) / 48.0, 0, 1)  # forte no pé, esmaece longe dele
        pa = f * (poca * 0.72 + 0.10) * (1 - 0.55 * longe * longe * (3 - 2 * longe))
        p4 = np.zeros(f.shape + (4,), np.float32)
        p4[..., :3] = r * pa[..., None]
        p4[..., 3] = pa * 255
        pocas = _escalar(_img(np.clip(p4 + 0.5, 0, 255).astype(np.uint8)), k)
        piso_rect = QRect(QPoint(round(x0 * k), round(y0 * k)), umido.size())
    return Mascaras(k, ceu_img, clarao_img, ceu_rect, [_rect(*f, k) for f in faixas], umido, pocas, piso_rect,
                    nuvem_img)


def _macio(f: np.ndarray) -> np.ndarray:
    """``f`` com as beiradas de cima e de baixo desfeitas (média de ``PISO_MACIO`` linhas), sem crescer."""
    k = PISO_MACIO
    pad = np.pad(f, ((k // 2, k // 2), (0, 0)))
    soma = np.concatenate((np.zeros((1, f.shape[1]), np.float32), np.cumsum(pad, axis=0)))
    return np.minimum(f, (soma[k:] - soma[:-k]) / k).astype(np.float32)


def _pe_acima(chao: np.ndarray, linha: np.ndarray) -> np.ndarray:
    """Em cada px do piso ``chao`` (bool, linhas × colunas), a linha onde a poça espelha: o topo do trecho de
    piso dele na coluna (o pé de quem está em pé logo acima), nunca acima de ``linha`` (a do piso, por linha)."""
    pe = np.empty(chao.shape, np.float32)
    topo = np.zeros(chao.shape[1], np.float32)
    for y in range(chao.shape[0]):
        segue = chao[y] & chao[y - 1] if y else np.zeros(chao.shape[1], bool)
        topo = np.where(segue, topo, float(y))
        pe[y] = np.maximum(topo, linha[y])
    return pe


def _premul(u: np.ndarray) -> np.ndarray:
    """RGBA float (cor já vezes o alfa 0–1, alfa 0–1) → bytes premultiplicados."""
    out = np.empty(u.shape, np.uint8)
    out[..., :3] = np.clip(u[..., :3] + 0.5, 0, 255)
    out[..., 3] = np.clip(u[..., 3] * 255 + 0.5, 0, 255)
    return out


TELHA_CELULAS = 8  # a altura da telha das gotas, em células da camada (passa da altura dos vãos)


def telha(camada: tuple[float, float, float, float, float], forca: float, largura: float, k: float,
          alfa: float) -> QImage:
    """As gotas de uma camada (``CAMADAS_GOTAS``) numa telha que se repete nos dois sentidos, em px do
    dispositivo (``k`` por px QHD), com ``largura`` px QHD no mínimo: colunas inclinadas como as do shader;
    mais forte, mais riscos e mais compridos. Um quadro só a desliza (``ChuvaCpu._quadro_gotas``)."""
    larg, alt, _, _, grossura = camada
    wt, ht = math.ceil(largura / larg) * larg, TELHA_CELULAS * alt
    corte = 0.95 + (0.68 - 0.95) * forca + 0.02
    risco = 0.16 + (0.42 - 0.16) * forca
    cs = np.arange(round(wt / larg))
    off = ruido(cs, 1)
    ns = np.arange(TELHA_CELULAS)
    acesa = ruido(cs[:, None], ns[None, :] * 131 + 5) > corte
    ya = (ns[None, :] + off[:, None]) * alt % ht
    yb = ya + risco * alt
    x = cs[:, None] * larg + larg * 0.25 + 0 * ns[None, :]
    sel = np.where(acesa)
    linhas = [QLineF(float(a - 0.1 * b), float(b), float(a - 0.1 * c), float(c))
              for a, b, c in zip(x[sel], ya[sel], yb[sel], strict=True)]
    img = QImage(max(1, round(wt * k)), max(1, round(ht * k)), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    q = QPainter(img)
    q.scale(img.width() / wt, img.height() / ht)
    pen = QPen(QColor(*GOTA_COR, min(255, round(255 * alfa))))
    pen.setWidthF(grossura)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    q.setPen(pen)
    for dx in (-wt, 0.0, wt):  # o que passa da beirada volta do outro lado
        for dy in (-ht, 0.0):
            q.save()
            q.translate(dx, dy)
            q.drawLines(linhas)
            q.restore()
    q.end()
    return img


class ChuvaCpu:
    """A chuva do quarto na CPU. ``tick`` anda a rampa e diz o que repintar; ``pintar_atras`` (o piso, as
    nuvens, as gotas e o clarão, antes dela) e ``pintar_frente`` (o véu, depois dela) pintam."""

    def __init__(self) -> None:
        self.rampa, self.clarao = horas.RampaChuva(), horas.Clarao()
        self.tempo = horas.SEM_CHUVA  # o da rampa (contínuo)
        self.mostra = horas.SEM_CHUVA  # o que está na tela (em degraus)
        self.flash = 0.0
        self.ativa = False
        self.quieto = False
        self._quadro = 0
        self._masc: tuple[tuple, Mascaras | None] | None = None
        self._gotas: tuple[tuple, QImage] | None = None
        self._nuvem: tuple[tuple, QImage] | None = None
        self._telhas: tuple[tuple, list[QImage]] | None = None
        self._pesos: tuple[float, float, float] = (0.0, 0.0, 1.0)  # os da hora (dia, tarde, noite)

    # ------------------------------------------------------------ relógio

    def tick(self, chuva, mono: float, ativa: bool, quieto: bool, chove: bool = True,
             clarao: bool = True) -> tuple[str | None, float]:
        """``chuva``: a do clima (``santuario_clima.Chuva``) ou ``None``; ``ativa``: a pintura da CPU aparece
        (sem a GPU mandando, fora de uma troca); ``chove``: o tema deixa chover; ``clarao``: o
        ``[hud] clima_clarao``. Devolve (``"tudo"``, ``"gotas"`` ou ``None``; o próximo prazo)."""
        t = self.rampa.andar(chuva, mono) if chuva is not None else horas.SEM_CHUVA
        if not chove:
            t = horas.SEM_CHUVA
        self.tempo = t
        n = PASSOS_QUIETO if quieto else PASSOS

        def q(v: float) -> float:
            return round(v * n) / n if v > 0.004 else 0.0

        mostra = horas.Tempo(q(t.ceu), q(t.gotas), q(t.piso), q(t.escuro), 1.0 if t.raio > 0.5 else 0.0)
        sujo = None
        algo = mostra != horas.SEM_CHUVA or self.mostra != horas.SEM_CHUVA  # há (ou havia) chuva na tela
        if algo and ativa != self.ativa:  # a CPU assumiu (o disjuntor) ou largou: a tela inteira
            sujo = "tudo"
        self.ativa, self.quieto = ativa, quieto
        if mostra != self.mostra:
            self.mostra = mostra
            sujo = "tudo" if ativa else sujo
        andando = t != mostra or (chuva is not None and _longe(t, chuva))
        prazo = mono + (0.5 if andando else OCIOSO_S)
        if not ativa:
            self.flash = 0.0
            return sujo, prazo
        if mostra.gotas > 0 and not quieto:
            quadro = int(mono * GOTAS_QPS)
            if quadro != self._quadro:
                self._quadro = quadro
                sujo = sujo or "gotas"
            prazo = min(prazo, (quadro + 1) / GOTAS_QPS)
        flash = 0.0
        if mostra.raio > 0 and clarao and not quieto:
            flash = round(self.clarao.agora(t.raio, mono) * CLARAO_PASSOS) / CLARAO_PASSOS
            em = self.clarao.proximo
            if em is not None and mono < em:
                prazo = min(prazo, em)
            else:
                prazo = min(prazo, mono + 1 / CLARAO_QPS)
        if flash != self.flash:
            self.flash = flash
            sujo = sujo or "gotas"
        return sujo, prazo

    @property
    def molhando(self) -> bool:
        """Há chuva na tela (algo a pintar)."""
        m = self.mostra
        return self.ativa and (m.ceu > 0 or m.gotas > 0 or m.piso > 0)

    # ------------------------------------------------------------ máscaras

    def mascaras(self, tam: QSize) -> Mascaras | None:
        ch = (chave(), tam.width(), tam.height())
        if self._masc is None or self._masc[0] != ch:
            self._masc = (ch, mascaras(tam))
            self._gotas = None
        return self._masc[1]

    def faixas(self, tam: QSize) -> list[QRect]:
        """Os retângulos dos vãos na tela (com a câmera): o que um quadro de gotas ou do clarão repinta."""
        m = self.mascaras(tam) if self.molhando else None
        if m is None:
            return []
        dx, dy = santuario.deslocamento()
        return [r.translated(dx, dy) for r in m.faixas]

    # ------------------------------------------------------------ pintura

    def pintar_atras(self, p: QPainter, dev: QRect, tam: QSize,
                     pesos: tuple[float, float, float] = (0.0, 0.0, 1.0)) -> None:
        """O piso molhado, as nuvens, as gotas e o clarão, com ``p`` em px do dispositivo (antes dela e dos
        pets).
        ``pesos``: os da hora (dia, tarde, noite)."""
        if not self.molhando:
            return
        self._pesos = pesos
        m = self.mascaras(tam)
        if m is None:
            return
        d = QPoint(*santuario.deslocamento())
        t = self.mostra
        if m.umido is not None and t.piso > 0 and dev.intersects(m.piso_rect.translated(d)):
            p.save()
            p.setOpacity(min(1.0, t.piso * 3.0))  # a garoa já umedece
            p.drawImage(m.piso_rect.topLeft() + d, m.umido)
            poca = _suave(POCA_DE, POCA_ATE, t.piso)  # a forte enche as poças
            if poca > 0 and m.pocas is not None:
                p.setOpacity(poca)
                p.drawImage(m.piso_rect.topLeft() + d, m.pocas)
            p.restore()
        if t.ceu > 0 and m.nuvem is not None and dev.intersects(m.ceu_rect.translated(d)):
            cor, alfa = self.nuvem(self._pesos)
            p.save()
            p.setOpacity(alfa * min(1.0, 0.6 * t.ceu + 0.4 * t.escuro))  # o céu fecha com a rampa
            p.drawImage(m.ceu_rect.topLeft() + d, self._nuvem_de(m, cor))
            p.restore()
        if t.gotas > 0 and m.ceu is not None and dev.intersects(m.ceu_rect.translated(d)):
            # por cima, sem somar: com o alfa baixo das gotas dá quase o mesmo e o Qt cola bem mais rápido
            p.drawImage(m.ceu_rect.topLeft() + d, self._quadro_gotas(m, t.gotas))
        if self.flash > 0 and m.clarao is not None and dev.intersects(m.ceu_rect.translated(d)):
            p.save()  # o clarão é do céu: atrás dela (o véu, por cima, come um pouco: compensado)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.setOpacity(min(1.0, self.flash * CLARAO_FORCA / (1 - self._veu_alfa_max())))
            p.drawImage(m.ceu_rect.topLeft() + d, m.clarao)
            p.restore()

    def _quadro_gotas(self, m: Mascaras, forca: float) -> QImage:
        """As gotas do quadro de agora, já recortadas nos vãos: as telhas de cada camada deslizam (para baixo
        e um pouco para a esquerda, como os riscos), cada uma no seu ritmo."""
        ch = (self._quadro, forca, id(m))
        if self._gotas is not None and self._gotas[0] == ch:
            return self._gotas[1]
        kk = min(forca * 1.6, 0.25 + 0.88 * forca) / (1 - self._veu_alfa_max())
        tch = (forca, id(m), round(kk, 3))
        if self._telhas is None or self._telhas[0] != tch:
            largura = m.ceu_rect.width() / m.k
            self._telhas = (tch, [telha(c, forca, largura, m.k, c[3] * kk) for c in CAMADAS_GOTAS])
        img = QImage(m.ceu_rect.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        q = QPainter(img)
        t = self._quadro / GOTAS_QPS
        for c, tl in zip(CAMADAS_GOTAS, self._telhas[1], strict=True):
            w, h = tl.width(), tl.height()
            dy = t * c[2] * c[1] * m.k  # px do dispositivo que a camada já caiu
            oy = round(dy) % h
            ox = round(-0.1 * dy + m.ceu_rect.x()) % w  # a coluna fica presa à tela, não ao vão
            for x in range(-ox, img.width(), w):
                for y in range(oy - h, img.height(), h):
                    q.drawImage(x, y, tl)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        q.drawImage(0, 0, m.ceu)
        q.end()
        self._gotas = (ch, img)
        return img

    @staticmethod
    def nuvem(pesos: tuple[float, float, float]) -> tuple[tuple[int, int, int], float]:
        """A cor e a opacidade das nuvens no vão de cima para os ``pesos`` da hora."""
        cor, a = [0.0, 0.0, 0.0], 0.0
        for w, nome in zip(pesos, horas.NOMES, strict=True):
            c, al = NUVEM[nome]
            a += w * al
            for i in range(3):
                cor[i] += w * c[i]
        return (round(cor[0]), round(cor[1]), round(cor[2])), a

    def _nuvem_de(self, m: Mascaras, cor: tuple[int, int, int]) -> QImage:
        """As nuvens do vão na ``cor`` (guardadas: a cor muda devagar, com a hora)."""
        ch = (cor, id(m))
        if self._nuvem is None or self._nuvem[0] != ch:
            img = m.nuvem.copy()
            q = QPainter(img)
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            q.fillRect(img.rect(), QColor(*cor))
            q.end()
            self._nuvem = (ch, img)
        return self._nuvem[1]

    def _veu_alfa_max(self) -> float:
        return min(0.6, self._veu_forca() * max(a for _, a in VEU.values()))

    def _veu_forca(self) -> float:
        t = self.mostra
        return min(1.0, 0.55 * t.ceu + 0.45 * t.escuro)

    def veu(self, pesos: tuple[float, float, float]) -> QColor | None:
        """A cor do véu (com o alfa) para os ``pesos`` (dia, tarde, noite) da hora; ``None`` sem chuva."""
        f = self._veu_forca()
        if f <= 0:
            return None
        cor, a = [0.0, 0.0, 0.0], 0.0
        for w, nome in zip(pesos, horas.NOMES, strict=True):
            c, al = VEU[nome]
            a += w * al
            for i in range(3):
                cor[i] += w * c[i]
        return QColor(round(cor[0]), round(cor[1]), round(cor[2]), round(255 * a * f))

    def pintar_frente(self, p: QPainter, dev: QRect, tam: QSize, pesos: tuple[float, float, float]) -> None:
        """O véu, com ``p`` em px do dispositivo (depois dela e dos pets)."""
        if not self.molhando:
            return
        cor = self.veu(pesos)
        if cor is not None:
            p.fillRect(dev, cor)


def _longe(t: horas.Tempo, chuva) -> bool:
    """A rampa ainda não chegou na chuva pedida (anda de meio em meio segundo até chegar)."""
    alvo_ceu = 1.0 if chuva.fechado or t.gotas > 0.05 else 0.0
    gotas = chuva.forca if chuva.fechado else 0.0
    return max(abs(t.ceu - alvo_ceu), abs(t.gotas - gotas), abs(t.piso - horas.molhado(t.gotas))) > 0.001


__all__ = ["CAMADAS_GOTAS", "ChuvaCpu", "GOTAS_QPS", "Mascaras", "PASSOS", "mascaras", "ruido", "telha"]

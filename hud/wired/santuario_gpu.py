"""O motor da luz do santuário na GPU: OpenGL 3.3 **fora da tela** (SDD ``santuario-luz``, T2 e S6).

``Motor`` tem o contexto, as texturas e os cinco passes (``santuario_gpu_shaders``). Quem o usa é o
``santuario_gpu_luz`` (a ``TelaSantuario`` não fala com ele). Um quadro é::

    motor.enviar("ela", imagem, retangulo)     # só o pedaço que mudou sobe para a placa
    motor.desenhar(receita, t, cam, atores, fogo, lanternas, ...)
    motor.pedir()                              # leitura por PBO, sem esperar
    ...no quadro seguinte...
    motor.receber(imagem)                      # o anterior; ``False`` = a placa não acabou: não espera

Ler direto (``ler``) faz a thread da interface esperar a placa; pelo PBO a imagem chega um quadro
depois e ninguém espera (a medida das duas está no LEIA da entrega e no ``design.md`` §3). Qualquer
problema vira ``Falhou``; quem chama fecha o motor e volta para a CPU. ``fechar()`` pode ser chamado
a qualquer hora e mais de uma vez.

Sem PyOpenGL: as funções que o Qt não expõe bem em Python (PBO, cerca, envio de um retângulo) vêm
por ``ctypes``, pelo endereço que o próprio contexto dá.
"""

from __future__ import annotations

import ctypes
import logging
import warnings
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (
    QImage,
    QOffscreenSurface,
    QOpenGLContext,
    QSurfaceFormat,
    QVector2D,
    QVector3D,
    QVector4D,
)
from PySide6.QtOpenGL import (
    QOpenGLFramebufferObject,
    QOpenGLFramebufferObjectFormat,
    QOpenGLShader,
    QOpenGLShaderProgram,
    QOpenGLTexture,
    QOpenGLVertexArrayObject,
)

from . import santuario_gpu_shaders as glsl
from . import santuario_pontos as sp

log = logging.getLogger(__name__)

REC = (690, 150, 1420, 870)  # o quarto visível (px QHD): o que a GPU pinta
MARGEM = 48  # as texturas têm isto a mais de cada lado (igual ao ``santuario_profundidade``)
#: a linha de cada piso onde a poça espelha (y do recorte, até 4; -1e4 = nenhuma): o quarto tem uma só, a do
#: pé do guarda-corpo de baixo (o topo do piso no ``mapa-profundidade``). Um cenário inteiro manda as dele na
#: receita (``santuario_gpu_inteiro.espelhos``)
ESPELHO_QUARTO = (775.0, -1.0e4, -1.0e4, -1.0e4)
TEX = (REC[0] - MARGEM, REC[1] - MARGEM, REC[2] + 2 * MARGEM, REC[3] + 2 * MARGEM)
W, H = REC[2], REC[3]
CAM = (34.0, 10.0)  # S2: px entre o céu e a frente, nos extremos da câmera
PIVO = 23 / 32  # a profundidade que não anda com a câmera (o ``PIVO`` dos shaders): o quarto, a estrutura


def desl_da_camera(cam: tuple[float, float], pixel: bool = False) -> tuple[float, float]:
    """O ``cam`` dos shaders (px QHD) para a câmera em ``cam`` (−1 a 1 por eixo). O céu anda para o lado de
    ``cam``; a frente, para o outro. No estilo pixel, de 2 em 2 px."""
    desl = (round(-cam[0] * CAM[0], 2), round(-cam[1] * CAM[1], 2))
    if pixel:
        desl = (round(desl[0] / 2) * 2.0, round(desl[1] / 2) * 2.0)
    return desl


def no_plano(desl: tuple[float, float], profundidade: float) -> tuple[int, int]:
    """Onde a câmera põe o que está na ``profundidade`` (0 = o céu, ``PIVO`` = parado), px QHD inteiros: o
    shader lê o ponto ``p + desl·(PIVO − d)``, então o que está lá aparece deslocado do contrário."""
    k = PIVO - profundidade
    return round(-desl[0] * k), round(-desl[1] * k)
N_LANTERNAS, N_ATORES = 7, 6
CAMADAS = ("ela", "vivo")
CEUS_TEMA = ("dia", "tarde", "noite")  # a ordem dos pesos da hora
HORIZONTE, FUNDO_ATE, FAIXA = 740, 914, 0.35  # y QHD: o horizonte e o fim da abertura de baixo
#: §10: os passes parados da profundidade (refeitos só quando a hora, a chuva ou o tema mudam)
PASSES_PROFUNDIDADE = ("fundo", "quarto")
#: os planos do céu de hoje (o B do ``mapa-quarto.png``): onde cada um começa, névoa e foco (px)
PLANOS_HOJE = ((0.0, 0.30, 1.1, 0.0), (0.17, 0.42, 2.2, 0.0), (0.5, 0.20, 1.0, 0.0), (0.83, 0.0, 0.0, 0.0))
#: as poças das lanternas (na ordem de ``santuario_pontos.LANTERNAS``): raio (px) e força
POCAS = ((130.0, 0.25), (130.0, 0.25), (170.0, 0.42), (190.0, 0.50), (130.0, 0.35), (130.0, 0.30))
#: o centro de cada poça (px do recorte): um pouco acima da chama
LAMPADAS = tuple((x - REC[0], y - 20.0 - REC[1]) for x, y in (v["chama"] for v in sp.LANTERNAS.values()))
FORCA_CHEIA = 2.1  # a força de uma lanterna acesa inteira à noite (``santuario_gpu_horas``)
#: (sol e lua) os objetos parados do quarto que fazem sombra (os do ``santuario_assar_luz``): caixa QHD, pé,
#: faixa de profundidade e a inclinação da sombra das lanternas (px de lado por px de piso; + = para a
#: direita): a ``santuario_gpu_luz.inclinacao`` no meio da caixa, a mesma da dela ali. O quiosque e o vaso
#: da direita ficam quase embaixo do poste da direita (a sombra vem quase reta); o vaso da esquerda fica à
#: direita do poste dele (antes ela caía para o lado da lanterna)
OBJETOS = (
    ((1630, 815, 1750, 986), 984, (0.72, 0.80), -0.5),
    ((1755, 815, 1845, 962), 960, (0.58, 0.68), -0.61),
    ((855, 800, 975, 934), 932, (0.42, 0.60), 2.0),
    ((1840, 600, 2045, 986), 984, (0.74, 0.84), 2.0),
)
SOMBRA_LANTERNA = (0.0, 4.6, 0.0, 1.0)  # ``sombra_sol`` sem astros
SEM_NUVENS = (0.70, 0.0)  # ``nuvem_k`` sem as nuvens do céu de verdade (a presença 0 pula a conta)
#: as chaves da receita que a profundidade lê (``santuario_gpu_horas.PROFUNDIDADE``)
Q_QUARTO = ("q_fundo", "q_teto", "q_canto", "q_viga", "q_jan", "q_lamp", "q_somb")
Q_FUNDO = ("q_nevoa", "q_bruma", "q_meio", "q_perto")
#: (2026-12-09) o que a receita de um tema ``nitido`` manda para o céu (``santuario_gpu_horas.NITIDO``)
NITIDO_CHAVES = ("nit_planos", "nit_cel", "nit_nevoa")
RGBA = QImage.Format.Format_RGBA8888

_V, _I, _U, _P, _S = None, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p, ctypes.c_ssize_t
_FUNCOES = {
    "glReadPixels": (_V, _I, _I, _I, _I, _U, _U, _P),
    "glTexSubImage2D": (_V, _U, _I, _I, _I, _I, _I, _U, _U, _P),
    "glPixelStorei": (_V, _U, _I),
    "glGenBuffers": (_V, _I, _P),
    "glDeleteBuffers": (_V, _I, _P),
    "glBindBuffer": (_V, _U, _U),
    "glBufferData": (_V, _U, _S, _P, _U),
    "glMapBufferRange": (_P, _U, _S, _S, _U),
    "glUnmapBuffer": (ctypes.c_ubyte, _U),
    "glFenceSync": (_P, _U, _U),
    "glClientWaitSync": (_U, _P, _U, ctypes.c_uint64),
    "glDeleteSync": (_V, _P),
    "glGetError": (_U,),
}
BGRA, BYTES, TEX2D, PBO = 0x80E1, 0x1401, 0x0DE1, 0x88EB


class Falhou(RuntimeError):
    """A GPU não serve: feche o motor e pinte na CPU."""


def _np(img: QImage) -> np.ndarray:
    """(h, bytes por linha) da imagem, sem cópia."""
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())


def _rgba(img: QImage) -> np.ndarray:
    return _np(img)[:, : 4 * img.width()].reshape(img.height(), img.width(), 4).copy()


def ceu_relativo(ceu: QImage) -> QImage:
    """O céu (já no recorte ``TEX``) com o brilho relativo no alfa (0,25 = o céu liso daquela linha):
    prédio, nuvem e lua se separam, e o shader refaz as cores da hora sem arte nova."""
    a = _rgba(ceu.convertToFormat(RGBA))
    lum = a[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    # o céu liso: a mediana da linha no alto; embaixo os prédios tomam a linha, então o percentil alto
    ys = np.arange(len(lum)) + TEX[1]
    liso = np.where(ys < 600, np.median(lum, axis=1), np.percentile(lum, 88, axis=1))
    liso = np.convolve(np.pad(liso, 20, mode="edge"), np.ones(41) / 41, mode="valid")
    r = np.clip(lum / np.maximum(liso, 8)[:, None], 0, 4)
    fino = r.copy()  # as estrelas (menos de 11 px) saem: de dia e na chuva não há estrela
    for op in (np.minimum, np.maximum):
        for k in (1, 2, 4, -1, -2, -4):
            fino = op(fino, np.roll(fino, k, 1))
    alto = ys < 620
    r[alto] = np.minimum(r, fino + 0.02)[alto]
    a[..., 3] = np.clip(r * 63.75, 1, 255)
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, RGBA).copy()


def ceu_de_tema(ceu: QImage, prof: QImage | None) -> QImage:
    """Um céu de tema (px QHD) no recorte ``TEX``, com a profundidade do fundo no alfa (0 = longe). Sem mapa
    vale uma faixa: longe até o horizonte e, daí para baixo, só um pouco mais perto (no máximo uns 3 px de
    diferença com a câmera no extremo): nada entorta."""
    a = _rgba(ceu.copy(*TEX).convertToFormat(RGBA))
    if prof is not None:
        a[..., 3] = _rgba(prof.copy(*TEX).convertToFormat(RGBA))[..., 0]
    else:
        k = np.clip((np.arange(TEX[3]) + TEX[1] - HORIZONTE) / (FUNDO_ATE - HORIZONTE), 0, 1)
        a[..., 3] = (k * 255 * FAIXA).astype(np.uint8)[:, None]
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, RGBA).copy()


#: (sol e lua) a lua da arte (px QHD do ``ceu.webp``), o raio dela e o quanto em volta é refeito sem ela
LUA_QHD, LUA_R, LUA_LIMPA = (1505, 223), 113, 205
LUA_TEX = 240  # a textura da lua: o disco 1:1, o centro em 120


def tirar_lua(ceu: QImage) -> tuple[QImage, QImage]:
    """(o céu sem a lua, a lua): o disco sai com o alfa pelo brilho (``LUA_TEX``², o centro no meio) e, no
    lugar dele e do halo pintado, cada linha é refeita entre as bordas de fora (o céu da arte é um degradê por
    linha)."""
    a = _rgba(ceu.convertToFormat(RGBA)).astype(np.float32)
    cx, cy = LUA_QHD
    m = LUA_TEX // 2
    lum = a[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
    yy, xx = np.mgrid[cy - m : cy + m, cx - m : cx + m]
    dentro = (np.hypot(xx - cx, yy - cy) <= LUA_R + 2) & (lum[cy - m : cy + m, cx - m : cx + m] > 165)
    lua = a[cy - m : cy + m, cx - m : cx + m].copy()
    lua[..., 3] = np.where(dentro, 255, 0)
    lua[~dentro, :3] = 0
    limpo = a.copy()
    for y in range(max(0, cy - LUA_LIMPA), min(a.shape[0], cy + LUA_LIMPA)):
        meia = int(np.sqrt(max(0, LUA_LIMPA**2 - (y - cy) ** 2)))
        if meia <= 0:
            continue
        x0, x1 = cx - meia, cx + meia
        e, d = a[y, x0 - 6 : x0 - 1, :3].mean(0), a[y, x1 + 1 : x1 + 6, :3].mean(0)
        t = np.linspace(0, 1, x1 - x0)[:, None]
        limpo[y, x0:x1, :3] = e * (1 - t) + d * t
    out = []
    for arr in (limpo, lua):
        b = np.ascontiguousarray(np.clip(arr, 0, 255).astype(np.uint8))
        out.append(QImage(b.data, b.shape[1], b.shape[0], b.shape[1] * 4, RGBA).copy())
    return out[0], out[1]


#: (sol e lua, T6) o que a arte pintou no próprio céu de um tema (a torre do Lumiose): mais que ``TORRE_DIF``
#: de diferença da cor da linha é objeto; o que não cabe um quadrado de ``2 * TORRE_R + 1`` px é estrela, e a
#: linha em que mais de ``TORRE_LINHA`` do céu difere é um degradê (o clarão do horizonte), não objeto
TORRE_DIF, TORRE_R, TORRE_LINHA = 28.0, 6, 0.30


def _abre(m: np.ndarray, r: int) -> np.ndarray:
    """Abertura com um quadrado de ``2r + 1`` px (o que não cabe nele sai)."""
    e = m.copy()
    for op in (np.logical_and, np.logical_or):
        for eixo in (0, 1):
            o = e.copy()
            for k in range(-r, r + 1):
                o = op(o, np.roll(e, k, eixo))
            e = o
    return e & m


def _cresce(n: np.ndarray, m: np.ndarray, voltas: int = 400) -> np.ndarray:
    """``n`` crescido dentro de ``m`` até parar: volta o que de ``m`` toca ``n`` (a ponta fina da torre)."""
    for _ in range(voltas):
        g = n.copy()
        for eixo in (0, 1):
            g |= np.roll(n, 1, eixo) | np.roll(n, -1, eixo)
        g &= m
        if np.array_equal(g, n):
            break
        n = g
    return n


def torres_no_ceu(ceus: dict[str, QImage], profundidade: float) -> dict[str, QImage]:
    """(sol e lua, T6) Os céus de um tema (``ceu_de_tema``: o alfa é a profundidade) com o que a arte pintou
    no céu (uma torre) na ``profundidade`` do plano de longe: o disco passa atrás dela e só o clarão passa.
    O céu liso, as estrelas e o degradê do horizonte ficam como estão. Só com os astros ligados."""
    arrs = {n: _rgba(img.convertToFormat(RGBA)) for n, img in ceus.items()}
    if not arrs:
        return ceus
    ar = next(iter(arrs.values()))[..., 3] < 18  # os três céus têm o mesmo mapa: céu = bem longe
    obj = np.zeros(ar.shape, bool)
    for a in arrs.values():
        c = a[..., :3].astype(np.float32)
        with warnings.catch_warnings():  # linha sem céu: a mediana fica NaN e nada ali é objeto
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(np.where(ar[..., None], c, np.nan), axis=1)
        obj |= (np.abs(c - med[:, None, :]).max(2) > TORRE_DIF) & ar
    obj[obj.sum(1) > TORRE_LINHA * np.maximum(ar.sum(1), 1)] = False
    marca = _cresce(_abre(obj, TORRE_R), obj)
    if not marca.any():
        return ceus
    for eixo in (0, 1):  # um px de folga: a borda da torre não deixa um fio do disco
        marca = marca | np.roll(marca, 1, eixo) | np.roll(marca, -1, eixo)
    marca &= ar
    v = round(min(1.0, profundidade / 0.28) * 255)
    out = {}
    for n, a in arrs.items():
        a = np.ascontiguousarray(a.copy())
        a[..., 3][marca] = v
        out[n] = QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, RGBA).copy()
    return out


#: (2026-12-09) as luzes do plano longe: onde a noite é mais clara que o dia em mais que ``LUZ_DE`` (num
#: canal) começa a luz, inteira a partir de ``LUZ_ATE``
LUZ_DE, LUZ_ATE = 12.0, 40.0
#: (2026-12-09) e os frisos: o que, na própria noite, é mais claro (ou mais colorido) que o corpo em volta (o
#: menor valor num quadrado de ``2 * FRISO_R + 1`` px do que muda entre a noite e o dia) em ``FRISO_DE`` a
#: ``FRISO_ATE``, se for claro (o brilho de ``FRISO_CLARO`` em diante). Pela diferença com o dia, o friso que
#: passa no lado da torre que o sol clareia (o direito, no Lumiose) quase não acendia
FRISO_R, FRISO_DE, FRISO_ATE, FRISO_MUDA = 3, 24.0, 56.0, 8.0
FRISO_CLARO = (120.0, 160.0)
_L3 = np.array([0.299, 0.587, 0.114], np.float32)


def _minimo(v: np.ndarray, onde: np.ndarray, r: int) -> np.ndarray:
    """O menor ``v`` num quadrado de ``2r + 1`` px, só entre os pontos ``onde`` (fora deles, o próprio
    ``v``)."""
    m = np.pad(np.where(onde, v, np.inf), r, constant_values=np.inf)
    h, w = v.shape
    lin = m[:, r:r + w].copy()
    for dx in range(-r, r + 1):
        lin = np.minimum(lin, m[:, r + dx:r + dx + w])
    out = lin[r:r + h].copy()
    for dy in range(-r, r + 1):
        out = np.minimum(out, lin[r + dy:r + dy + h])
    return np.where(np.isinf(out), v, out)


def luzes_do_longe(noite: QImage, dia: QImage, perto: QImage | None = None) -> QImage | None:
    """(2026-12-09) As luzes do plano longe (px QHD) no recorte ``TEX``, em RGBA pré-multiplicado: a cor é a
    da noite e o alfa, o quanto ela acende sobre o dia (a torre do Lumiose) ou sobre o corpo em volta dela na
    própria noite (os frisos, dos dois lados por igual), recortado pelo alfa do longe e pelo ``perto`` na
    frente. ``None`` se nada acende. A arte é a do tema: aqui é só a diferença."""
    n = _rgba(noite.copy(*TEX).convertToFormat(RGBA)).astype(np.float32)
    d = _rgba(dia.copy(*TEX).convertToFormat(RGBA)).astype(np.float32)
    sobe = (n[..., :3] - d[..., :3]).max(2)
    a = np.clip((sobe - LUZ_DE) / (LUZ_ATE - LUZ_DE), 0.0, 1.0)
    muda = (np.abs(n[..., :3] - d[..., :3]).max(2) > FRISO_MUDA) & (n[..., 3] > 127)
    if muda.any():
        lum, cor = n[..., :3] @ _L3, n[..., :3].max(2) - n[..., :3].min(2)
        friso = np.maximum(lum - _minimo(lum, muda, FRISO_R), cor - _minimo(cor, muda, FRISO_R))
        claro = np.clip((lum - FRISO_CLARO[0]) / (FRISO_CLARO[1] - FRISO_CLARO[0]), 0.0, 1.0)
        friso = np.clip((friso - FRISO_DE) / (FRISO_ATE - FRISO_DE), 0.0, 1.0) * claro * muda
        a = np.maximum(a, friso)
    a *= n[..., 3] / 255.0
    if perto is not None:
        a *= 1.0 - _rgba(perto.copy(*TEX).convertToFormat(RGBA))[..., 3] / 255.0
    if not (a > 0.004).any():
        return None
    out = np.zeros(n.shape, np.uint8)
    out[..., :3] = np.clip(n[..., :3] * a[..., None] + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    out = np.ascontiguousarray(out)
    return QImage(out.data, out.shape[1], out.shape[0], out.shape[1] * 4, RGBA).copy()


#: (2026-12-09, ``[fundo] nitido``) o céu de uma linha: o que tem alfa abaixo disto (a profundidade 0) é ar;
#: uma linha com menos de ``AR_MIN`` px de ar fica com a cor da linha de cima (abaixo do horizonte, o dele)
AR_ALFA, AR_MIN = 18, 24


def ar_por_linha(ceus: dict[str, QImage]) -> QImage:
    """(2026-12-09) A cor do céu atrás de cada linha do recorte ``TEX``, em cada hora: a mediana do ar da
    linha (sem a lua e as estrelas). Uma QImage ``len(CEUS_TEMA)`` × altura (x = a hora, na ordem de
    ``CEUS_TEMA``; falta uma, vale a da noite). É a cor da névoa dos planos no modo ``nitido``: o longe some
    no céu."""
    cols = []
    for n in CEUS_TEMA:
        a = _rgba(ceus.get(n, ceus["noite"]).convertToFormat(RGBA)).astype(np.float32)
        ar = a[..., 3] < AR_ALFA
        with warnings.catch_warnings():  # linha sem ar: NaN, preenchida abaixo
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(np.where(ar[..., None], a[..., :3], np.nan), axis=1)
        med[ar.sum(1) < AR_MIN] = np.nan
        ok = np.flatnonzero(~np.isnan(med[:, 0]))
        if not len(ok):
            med[:] = 0.0
        else:
            idx = np.maximum.accumulate(np.where(~np.isnan(med[:, 0]), np.arange(len(med)), 0))
            idx[: ok[0]] = ok[0]
            med = med[idx]
        cols.append(med)
    out = np.zeros((cols[0].shape[0], len(cols), 4), np.uint8)
    for i, c in enumerate(cols):
        out[:, i, :3] = np.clip(c + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = 255
    out = np.ascontiguousarray(out)
    return QImage(out.data, out.shape[1], out.shape[0], out.shape[1] * 4, RGBA).copy()


def mapa_dos_planos(longe: QImage | None, perto: QImage | None, fundo, mapa: QImage | None) -> QImage:
    """§10: a profundidade de um fundo em planos (px QHD, em cinza como o ``ceu-profundidade``): onde o
    perto é opaco vale o dele, onde o longe é, o do longe, e no resto o mapa do tema (ou o céu, 0)."""
    base = _rgba(mapa.convertToFormat(RGBA))[..., 0].copy() if mapa is not None else None
    for img, plano in ((longe, fundo.longe), (perto, fundo.perto)):
        if img is None:
            continue
        a = _rgba(img.convertToFormat(RGBA))[..., 3] > 127
        if base is None:
            base = np.zeros(a.shape, np.uint8)
        base[a] = round(min(1.0, plano.profundidade / 0.28) * 255)
    if base is None:
        raise ValueError("sem planos")
    g = np.ascontiguousarray(np.repeat(base[..., None], 4, axis=2))
    g[..., 3] = 255
    return QImage(g.data, g.shape[1], g.shape[0], g.shape[1] * 4, RGBA).copy()


class Motor:
    """``ceu`` e ``ambiente``: as camadas inteiras, em px QHD. ``mapas``: a pasta com os PNG, ou já as duas
    imagens (``mapa-profundidade``, ``mapa-atras``) no recorte ``TEX`` (um cenário inteiro, I8). Com
    ``profundidade`` (§10) há mais um mapa (``mapa-quarto.png``) e os dois passes parados. Com ``astros`` (sol
    e lua) a lua sai do céu da arte e anda; sem, tudo como antes. Com ``vento`` (só no quarto de sempre) o
    estandarte, as lanternas e as folhas dos vasos balançam (``santuario_vento``): o passe ``vento`` refaz o
    ambiente e o mapa de profundidade deslocados, e a cena, a luz e o fim leem esses."""

    def __init__(self, ceu: QImage, ambiente: QImage, mapas: Path | tuple[QImage, QImage],
                 profundidade: bool = False, astros: bool = False, vento: bool = False) -> None:
        self.profundidade = profundidade
        self.astros = astros
        self.vento = vento
        self._vento_objs: tuple = ()
        self._vento_fixos: dict = {}
        self._vento_chave: tuple | None = None  # o estado do vento do último passe (None: nenhum ainda)
        self.refeitos = {"fundo": 0, "quarto": 0}  # quantas vezes cada passe parado foi refeito
        self._parados: dict[str, tuple] = {}  # passe parado → a chave com que foi feito
        self._fundo_n = 0
        self.ctx: QOpenGLContext | None = None
        self.surf: QOffscreenSurface | None = None
        self.placa = "?"
        self.tex: dict[str, QOpenGLTexture] = {}
        self.fbo: dict[str, QOpenGLFramebufferObject] = {}
        self.progs: dict[str, QOpenGLShaderProgram] = {}
        self.vao: QOpenGLVertexArrayObject | None = None
        self._locs: dict[tuple[str, str], int] = {}
        self._vals: dict[tuple[str, str], object] = {}
        self._pbos = (ctypes.c_uint * 2)()
        self._cerca: int | None = None  # a leitura pedida e ainda não recebida
        self._vez = 0
        self._cena: tuple | None = None
        self._versao = 0
        self._n = 0
        try:
            self._abrir(ceu, ambiente, mapas)
        except Falhou:
            self.fechar()
            raise
        except Exception as e:  # noqa: BLE001 - qualquer surpresa do GL é "não serve"
            self.fechar()
            raise Falhou(str(e)) from e

    # ------------------------------------------------------------------ abrir e fechar

    def _abrir(self, ceu: QImage, ambiente: QImage, mapas: Path | tuple[QImage, QImage]) -> None:
        if isinstance(mapas, tuple):   # (I8) os mapas feitos na hora de um cenário inteiro: sem o do quarto
            prof, atras = (m.convertToFormat(RGBA) for m in mapas)
            self.profundidade = False
            self.vento = False  # as medidas do vento são as do quarto
            quarto = prof
        else:
            prof = QImage(str(mapas / "mapa-profundidade.png")).convertToFormat(RGBA)
            atras = QImage(str(mapas / "mapa-atras.png")).convertToFormat(RGBA)
            quarto = prof
            if self.profundidade:
                quarto = QImage(str(mapas / "mapa-quarto.png")).convertToFormat(RGBA)
        for img in (prof, atras, quarto):
            if (img.width(), img.height()) != TEX[2:]:
                raise Falhou(f"mapas do santuário ausentes ou de outro tamanho em {mapas}")
        f = QSurfaceFormat()
        f.setVersion(3, 3)
        f.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        f.setOption(QSurfaceFormat.FormatOption.ResetNotification)  # placa reiniciada: o makeCurrent avisa
        self.ctx = QOpenGLContext()
        self.ctx.setFormat(f)
        if not self.ctx.create():
            raise Falhou("sem contexto OpenGL")
        self.surf = QOffscreenSurface()
        self.surf.setFormat(self.ctx.format())
        self.surf.create()
        self._corrente()
        try:
            self.gl = self.ctx.functions()
            self.placa = str(self.gl.glGetString(0x1F01))
            self.f = {}
            for nome, (volta, *args) in _FUNCOES.items():
                end = self.ctx.getProcAddress(nome.encode())
                if not end:
                    raise Falhou(f"sem {nome}")
                self.f[nome] = ctypes.CFUNCTYPE(volta, *args)(int(end))
            self.vao = QOpenGLVertexArrayObject()
            self.vao.create()
            self.vao.bind()
            self.progs = {
                n: self._prog(fs, glsl.VS_FIM if n == "fim" else glsl.VS)
                for n, fs in glsl.PASSES.items()
                if (self.profundidade or n not in PASSES_PROFUNDIDADE) and (self.vento or n != "vento")
            }
            amb = ambiente.copy(*TEX).convertToFormat(QImage.Format.Format_RGBA8888_Premultiplied)
            # a luz pintada na arte: ela mesma em 1/24, bem borrada
            peq = amb.convertToFormat(QImage.Format.Format_RGB888).convertToFormat(RGBA)
            peq = peq.scaled(TEX[2] // 24, TEX[3] // 24, mode=Qt.TransformationMode.SmoothTransformation)
            a = _rgba(amb)
            self.base = tuple(float(v) for v in np.median(a[a[..., 3] > 200][:, :3], axis=0) / 255 * 1.25)
            vazia = QImage(TEX[2], TEX[3], RGBA)
            vazia.fill(0)
            lua = QImage(LUA_TEX, LUA_TEX, RGBA)
            lua.fill(0)
            if self.astros:
                ceu, lua = tirar_lua(ceu)
            self.tex = {
                "ceu": self._tex(ceu_relativo(ceu.copy(*TEX)), suave=True),
                "amb": self._tex(amb),
                "prof": self._tex(prof),
                "atras": self._tex(atras),
                "pintada": self._tex(peq, suave=True),
                **{n: self._tex(vazia) for n in CAMADAS},
                "lua_tex": self._tex(lua),
            }
            self.fbo = {
                "cena": self._fbo(W, H, 0x8058, 0x2600),
                "luz": self._fbo(W, H, 0x881A),  # RGBA16F: a luz passa de 1 antes do brilho
                "b1": self._fbo(W // 4, H // 4, 0x881A),
                "b2": self._fbo(W // 4, H // 4, 0x881A),
                "fim": self._fbo(W, H, 0x8058),
            }
            if self.profundidade:  # §10: uns 18 MB a mais na placa
                self.tex["mapa"] = self._tex(quarto, suave=True)
                self.fbo["fundo"] = self._fbo(*TEX[2:], 0x8058)
                for n in ("quarto_m", "quarto_a"):
                    self.fbo[n] = self._fbo(TEX[2] // 2, TEX[3] // 2, 0x881A)
            if self.vento:  # uns 18 MB a mais na placa
                self._abrir_vento(mapas)
            self.f["glGenBuffers"](2, ctypes.byref(self._pbos))
            for b in self._pbos:
                self.f["glBindBuffer"](PBO, b)
                self.f["glBufferData"](PBO, W * H * 4, None, 0x88E1)  # STREAM_READ
            self.f["glBindBuffer"](PBO, 0)
            self._conferir()
        finally:
            self.ctx.doneCurrent()

    def _abrir_vento(self, mapas: Path) -> None:
        from . import santuario_vento as sv

        dono = sv.ler_mascara(mapas / sv.MAPA)
        if dono is None:  # sem a máscara o quarto só não balança: a luz continua
            log.warning("luz na GPU: sem %s em %s, sem vento", sv.MAPA, mapas)
            self.vento = False
            return
        self._vento_objs = sv.objetos()
        m = np.zeros((*dono.shape, 4), np.uint8)
        m[..., 0], m[..., 3] = dono, 255
        img = QImage(m.data, m.shape[1], m.shape[0], 4 * m.shape[1], RGBA).copy()
        self.tex["vento_m"] = self._tex(img)
        for n in ("amb_v", "prof_v"):
            self.fbo[n] = self._fbo(*TEX[2:], 0x8058, 0x2600)
        self._vento_fixos = sv.uniformes(self._vento_objs)

    def _ventar(self, estado: tuple) -> None:
        """Refaz o ambiente e a profundidade deslocados quando o estado do vento muda de degrau."""
        if estado == self._vento_chave:
            return
        self._vento_chave = estado
        vals = dict(self._vento_fixos)
        for k, v in enumerate(estado):
            vals[f"vmov[{k}]"] = v
        for src, alvo in (("amb", "amb_v"), ("prof", "prof_v")):
            self._passe("vento", alvo, {"src": src, "masc": "vento_m"}, vals)

    def _corrente(self) -> None:
        if self.ctx is None or not self.ctx.isValid() or not self.ctx.makeCurrent(self.surf):
            raise Falhou("contexto OpenGL perdido")

    def _conferir(self) -> None:
        e = self.f["glGetError"]()
        if e:
            raise Falhou(f"erro do OpenGL: 0x{e:04x}")

    def fechar(self) -> None:
        """Solta tudo com o contexto ligado (sem isto o Qt avisa de textura destruída sem contexto)."""
        ctx, self.ctx = self.ctx, None
        if ctx is None:
            return
        try:
            if ctx.isValid() and self.surf is not None and ctx.makeCurrent(self.surf):
                if self._cerca:
                    self.f["glDeleteSync"](self._cerca)
                if self._pbos[0]:
                    self.f["glDeleteBuffers"](2, ctypes.byref(self._pbos))
                for t in self.tex.values():
                    t.destroy()
                if self.vao is not None:
                    self.vao.release()
                    self.vao.destroy()
        except Exception:  # noqa: BLE001 - fechando: com a placa perdida não há o que soltar
            log.exception("luz na GPU: fechar")
        self._cerca, self._pbos = None, (ctypes.c_uint * 2)()
        self.tex, self.fbo, self.progs, self.vao = {}, {}, {}, None
        ctx.doneCurrent()
        if self.surf is not None:
            self.surf.destroy()
            self.surf = None

    @staticmethod
    def _prog(fs: str, vs: str) -> QOpenGLShaderProgram:
        p = QOpenGLShaderProgram()
        if not (
            p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, vs)
            and p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fs)
            and p.link()
        ):
            raise Falhou(p.log())
        return p

    @staticmethod
    def _tex(img: QImage, suave: bool = False) -> QOpenGLTexture:
        t = QOpenGLTexture(QOpenGLTexture.Target.Target2D)  # os bytes como estão: sem conversão e sem mipmaps
        t.setFormat(QOpenGLTexture.TextureFormat.RGBA8_UNorm)
        t.setSize(img.width(), img.height())
        t.setMipLevels(1)
        t.allocateStorage()
        t.setData(QOpenGLTexture.PixelFormat.RGBA, QOpenGLTexture.PixelType.UInt8, img.constBits())
        f = QOpenGLTexture.Filter.Linear if suave else QOpenGLTexture.Filter.Nearest
        t.setMinMagFilters(f, f)
        t.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
        return t

    def _fbo(self, w: int, h: int, formato: int, filtro: int = 0x2601) -> QOpenGLFramebufferObject:
        ff = QOpenGLFramebufferObjectFormat()
        ff.setAttachment(QOpenGLFramebufferObject.Attachment.NoAttachment)
        ff.setInternalTextureFormat(formato)
        fb = QOpenGLFramebufferObject(QSize(w, h), ff)
        if not fb.isValid():
            raise Falhou(f"FBO {w}x{h} inválido")
        self.gl.glBindTexture(TEX2D, fb.texture())
        for par, v in ((0x2801, filtro), (0x2800, filtro), (0x2802, 0x812F), (0x2803, 0x812F)):
            self.gl.glTexParameteri(TEX2D, par, v)
        return fb

    # ------------------------------------------------------------------ um quadro

    def enviar(self, camada: str, img: QImage, r: QRect) -> None:
        """Sobe o retângulo ``r`` de ``img`` (``ARGB32_Premultiplied``, tamanho ``TEX``) para a camada."""
        r = r.intersected(QRect(0, 0, TEX[2], TEX[3]))
        if r.isEmpty():
            return
        self._corrente()
        f, linha = self.f, img.bytesPerLine()
        self.gl.glActiveTexture(0x84C0)
        self.tex[camada].bind()
        f["glPixelStorei"](0x0CF2, linha // 4)  # UNPACK_ROW_LENGTH
        inicio = _np(img).ctypes.data + r.y() * linha + 4 * r.x()
        f["glTexSubImage2D"](TEX2D, 0, r.x(), r.y(), r.width(), r.height(), BGRA, BYTES, inicio)
        f["glPixelStorei"](0x0CF2, 0)
        if camada == "ela":
            self._versao += 1

    def por_ceus(self, imgs: dict[str, QImage] | None) -> None:
        """Os céus de um tema (``ceu_de_tema``; só a ``noite`` é obrigatória; ``luz``: as luzes do longe,
        ``luzes_do_longe``) ou ``None``, o céu de sempre. As texturas do tema de antes saem da placa
        primeiro."""
        self._corrente()
        for n in [n for n in self.tex if n.startswith("tema_")]:
            self.tex.pop(n).destroy()
        for n, img in (imgs or {}).items():
            self.tex[f"tema_{n}"] = self._tex(img, suave=True)
        self._cena = None
        self._parados.pop("fundo", None)
        self._conferir()

    def _uniforme(self, nome: str, u: str, v) -> None:
        chave = (nome, u)
        if self._vals.get(chave) == v:  # o programa guarda o valor: só sobe o que mudou
            return
        self._vals[chave] = v
        p = self.progs[nome]
        loc = self._locs.get(chave)
        if loc is None:
            loc = self._locs[chave] = p.uniformLocation(u)
        if isinstance(v, (int, float)):
            p.setUniformValue1f(loc, float(v))
        else:
            p.setUniformValue(loc, {2: QVector2D, 3: QVector3D, 4: QVector4D}[len(v)](*v))

    def _passe(self, nome: str, alvo: str, texs: dict, vals: dict) -> None:
        fb, p = self.fbo[alvo], self.progs[nome]
        fb.bind()
        self.gl.glViewport(0, 0, fb.width(), fb.height())
        p.bind()
        for n, (u, t) in enumerate(texs.items()):
            self.gl.glActiveTexture(0x84C0 + n)
            self.gl.glBindTexture(TEX2D, self.tex[t].textureId() if t in self.tex else self.fbo[t].texture())
            if self._vals.get((nome, u)) != ("t", n):
                self._vals[nome, u] = ("t", n)
                p.setUniformValue1i(p.uniformLocation(u), n)
        self._uniforme(nome, "tam", (W, H))
        for u, v in vals.items():
            self._uniforme(nome, u, v)
        self.gl.glDrawArrays(0x0004, 0, 3)

    def desenhar(
        self,
        receita: dict,
        t: float,
        cam: tuple[float, float],
        atores: list[tuple[tuple[float, ...], tuple[float, ...]]],
        fogo: tuple[float, float, float, float],
        lanternas: list[tuple[float, float, float, float]],
        pixel: bool = False,
        raios: float = 1.0,
        relevo: float = 1.0,
        tem_vivo: bool = False,
        vento: tuple | None = None,
    ) -> None:
        """Um quadro. ``cam``: −1 a 1 por eixo. ``atores``: pares (``ator``, ``pes``) dos shaders, px
        do recorte. ``raios`` e ``relevo``: a força dos efeitos que a escada de proteção tira. ``vento``: o
        ``santuario_vento.estado`` do quadro (só com o motor aberto com ``vento``)."""
        self._corrente()
        h, px = receita, 1.0 if pixel else 0.0
        # o mesmo sinal do HUD de hoje: o céu anda para o lado de ``cam``; a frente, para o outro
        desl = desl_da_camera(cam, pixel)
        if pixel:
            t = round(t * 12) / 12  # a luz anda em 12 degraus por segundo
        self.vao.bind()
        self.gl.glDisable(0x0BE2)
        if self.vento and vento is not None:
            self._ventar(vento)
        ventou = self._vento_chave is not None
        amb_t, prof_t = ("amb_v", "prof_v") if ventou else ("amb", "prof")
        ceu = {
            k: h[k]
            for k in ("mistura", "topo", "horizonte", "predio", "disco", "janela", "raio_sol", "sol_k")
        }
        com_tema = "pesos" in h  # a receita passou por ``horas.do_tema``
        ceu["tema"] = float(com_tema)
        if com_tema:
            ceu |= {k: h[k] for k in ("pesos", "tem_sol", "tem_lua", "fecha", "escuro", "ncor")}
        temas = {}
        for n in CEUS_TEMA:  # sem tema o shader não as lê, mas cada uma precisa de uma textura válida
            temas[f"tema_{n}"] = next((x for x in (f"tema_{n}", "tema_noite") if x in self.tex), "ceu")
        tem_luz = com_tema and "tema_luz" in self.tex
        temas["tema_luz"] = "tema_luz" if tem_luz else "ceu"  # (2026-12-09) só é lida com ``luz_tempo`` > 0
        nitido = com_tema and "tema_ar" in self.tex and h.get("nitido", 0.0) > 0.5
        temas["tema_ar"] = "tema_ar" if nitido else "ceu"  # (2026-12-09) só é lida com ``nitido``
        ceu["nitido"] = 1.0 if nitido else 0.0
        if nitido:
            ceu |= {k: h[k] for k in NITIDO_CHAVES}
        ceu["luz_tempo"] = float(h.get("luz_tempo", 0.0)) if tem_luz else 0.0
        ceu["neon"] = float(h.get("neon", 0.0)) if com_tema else 0.0  # (2026-12-10) a cidade de neon
        astro = self.astros and "lua_em" in h  # a receita passou pelos astros (``LuzGpu._com_astros``)
        ceu["astro_on"] = float(astro)
        if astro:
            ceu |= {k: h[k] for k in ("lua_em", "lua_k", "fase", "hemi", "acesa", "lua_brilho")}
        do_ceu = {"foco": 3.0 if pixel else 2.4, "pixel": px, "sol": h.get("sol_disco", (786.0, 67.0)), **ceu}
        if self.profundidade:
            self._parar(h, do_ceu, temas)
        ar_ate = float(h.get("planos", PLANOS_HOJE)[1][0])  # as nuvens: abaixo do plano de longe é ar
        chave = (px, desl, self._versao, self._fundo_n, ar_ate, self._vento_chave, *ceu.values())
        if chave != self._cena:  # com a câmera parada e ela no mesmo quadro, a cena é a do quadro anterior
            self._cena = chave
            texs = {k: k for k in ("ceu", "amb", "prof", "atras", "ela", "lua_tex")}
            texs |= {"amb": amb_t, "prof": prof_t}
            texs |= temas
            texs["fundo"] = "fundo" if self.profundidade else "ceu"
            vals = {"cam": desl, "prof3d": float(self.profundidade), "ar_ate": ar_ate, **do_ceu}
            self._passe("cena", "cena", texs, vals)
        vals = {
            "amb_cor": h["amb"],
            "amb_ela": h["ela"],
            "amb_piso": h["piso"],
            "sol_cor": h["sol"],
            "lamp_cor": h["lamp"],
            "nevoa_cor": h["ncor"],
            "nevoa_ceu": h.get("nevoa_ceu", 1.0),
            "base": self.base,
            "sol": h["sol_em"],
            "t": t,
            "pixel": px,
            "relevo": relevo,
            "tem_vivo": 1.0 if tem_vivo else 0.0,
            "espelho": h.get("espelho", ESPELHO_QUARTO),
            "nuvem_k": h.get("nuvem_k", SEM_NUVENS),  # as nuvens do céu (``santuario_nuvens.forma``)
            "cam": desl,  # elas andam com o céu
            "nitido": ceu["nitido"],  # (2026-12-09) a névoa do céu na grade, mais rala
            "neon": ceu["neon"],
        }
        vals |= {
            k: h[k]
            for k in (
                "molhado",
                "nuvens",
                "clarao",
                "teto",
                "nevoa",
                "deslav",
                "frestas",
                "contorno",
                "min_ela",
                "vidro",
                "ceu_k",
            )
        }
        for n, v in enumerate([*lanternas, fogo]):
            vals[f"lamp[{n}]"] = v
        nada = ((0.0,) * 4, (0.0,) * 4, (0.0,) * 4)
        for n in range(N_ATORES):
            a = atores[n] if n < len(atores) else nada
            vals[f"ator[{n}]"], vals[f"pes[{n}]"] = a[0], a[1]
            if self.profundidade:
                vals[f"modo[{n}]"] = a[2] if len(a) > 2 else nada[2]
        texs = {"cena": "cena", "ela": "ela", "pintada": "pintada", "prof": prof_t, "vivo": "vivo"}
        texs |= {n: n if self.profundidade else "prof" for n in ("quarto_m", "quarto_a")}
        if self.profundidade:
            vals |= {"prof3d": 1.0, "cam": desl, "q_somb": h["q_somb"], "q_jan": h["q_jan"], "frestas": 0.0}
        if ceu["astro_on"]:
            vals |= {
                "astro_on": 1.0,
                "sombra_sol": h["sombra_sol"],
                "k_lamp": h["k_lamp"],
                "sol_ela": h["sol_ela"],
            }
        self._passe("luz", "luz", texs, vals)
        self._n += 1
        if raios > 0 and (
            self._n % 2 or self._n == 1
        ):  # o brilho e os raios mudam devagar: quadro sim, quadro não
            self._passe(
                "brilho",
                "b1",
                {"cena": "luz"},
                {
                    "sol": h["sol_em"],
                    "raios": h["raios"],
                    "t": t,
                    "raio_cor": h["sol"],
                    "limiar": h["limiar"],
                    "neon": ceu["neon"],
                },
            )
            for larg in (1.0, 2.0):
                self._passe("borra", "b2", {"src": "b1"}, {"dir": (larg * 4 / W, 0.0)})
                self._passe("borra", "b1", {"src": "b2"}, {"dir": (0.0, larg * 4 / H)})
        self._passe(
            "fim",
            "fim",
            {"cena": "luz", "brilho": "b1", "amb": amb_t},
            {
                "pixel": px,
                "forca": h["brilho"] * raios,
                "t": t,
                "tom": h["tom"],
                "chuva": h["chuva"],
                "poeira": h["poeira"] * raios,
                "cam": desl,
                "nitido": ceu["nitido"],  # (2026-12-09) a chuva em riscos na grade
                "nit_gota": float(h.get("nit_gota", 1.0)),
                "vmolhado": float(h.get("vmolhado", 0.0)) if com_tema else 0.0,  # (2026-12-10) o vidro
            },
        )

    def _parar(self, h: dict, do_ceu: dict, temas: dict) -> None:
        """§10: refaz o fundo em planos e a luz parada do quarto só quando a hora, a chuva ou o tema mudam
        (os números arredondados: na passagem de uma hora para outra, umas dezenas de vezes em 40 s)."""

        def chave(vals: dict) -> tuple:
            return tuple(
                (k, tuple(round(x, 2) for x in v) if isinstance(v, tuple) else round(float(v), 2))
                for k, v in vals.items()
            )

        planos = h.get("planos", PLANOS_HOJE)
        vals = {"cam": (0.0, 0.0), **do_ceu, "nv_cor": h["ncor"], "nevoa_ceu": h.get("nevoa_ceu", 1.0)}
        vals |= {k: h[k] for k in Q_FUNDO} | {f"pl[{n}]": v for n, v in enumerate(planos)}
        k = chave(vals)
        if self._parados.get("fundo") != k:
            self._parados["fundo"] = k
            self._fundo_n += 1
            texs = {"ceu": "ceu", "planos": "mapa", "lua_tex": "lua_tex", **temas}
            self._passe("fundo", "fundo", texs, vals)
            self.refeitos["fundo"] += 1
        vals = {"sol_cor": h["sol"], "lamp_cor": h["lamp"], **{k: h[k] for k in Q_QUARTO}}
        texs = {"prof": "prof", "mapa": "mapa"}
        if do_ceu["astro_on"]:  # a sombra dos objetos com o sol de agora
            texs["amb"] = "amb"
            vals |= {"astro_on": 1.0, "sombra_sol": h["sombra_sol"], "k_lamp": h["k_lamp"]}
            for n, ((x0, y0, x1, y1), pe, (a0, a1), incl) in enumerate(OBJETOS):
                vals[f"obj[{n}]"] = (float(x0), float(y0), float(x1), float(y1))
                vals[f"obj_i[{n}]"] = (float(pe), a0, a1, incl)
        for n, ((x, y), (raio, forca), aceso) in enumerate(zip(LAMPADAS, POCAS, h["lanternas"], strict=True)):
            vals[f"lamp[{n}]"] = (x, y, raio, forca * min(1.0, aceso / FORCA_CHEIA))
        k = chave(vals)
        if self._parados.get("quarto") != k:
            self._parados["quarto"] = k
            for qual, alvo in enumerate(("quarto_m", "quarto_a")):
                self._passe("quarto", alvo, texs, {**vals, "qual": float(qual)})
            self.refeitos["quarto"] += 1

    # ------------------------------------------------------------------ ler de volta

    def ler(self, img: QImage) -> None:
        """O quadro que acabou de ser desenhado, esperando a placa (``img``: RGB32 de ``W``×``H``)."""
        self._corrente()
        self.fbo["fim"].bind()
        self.f["glReadPixels"](0, 0, W, H, BGRA, BYTES, _np(img).ctypes.data)
        self._conferir()

    def pedir(self) -> None:
        """Pede a leitura do quadro que acabou de ser desenhado, sem esperar."""
        self._corrente()
        self.descartar()
        f = self.f
        self.fbo["fim"].bind()
        f["glBindBuffer"](PBO, self._pbos[self._vez])
        f["glReadPixels"](0, 0, W, H, BGRA, BYTES, None)
        f["glBindBuffer"](PBO, 0)
        self._cerca = f["glFenceSync"](0x9117, 0)
        self.gl.glFlush()
        self._conferir()

    @property
    def pendente(self) -> bool:
        return self._cerca is not None

    def descartar(self) -> None:
        """Esquece a leitura pedida (a tela ficou fora da vista: a imagem é velha)."""
        if self._cerca is not None:
            self._corrente()
            self.f["glDeleteSync"](self._cerca)
            self._cerca = None

    def receber(self, img: QImage, espera_ms: float = 0.0) -> bool:
        """Copia a leitura pedida para ``img``; ``False`` se a placa ainda não acabou (continua pedida)."""
        if self._cerca is None:
            return False
        self._corrente()
        f = self.f
        r = f["glClientWaitSync"](self._cerca, 1, int(espera_ms * 1e6))
        if r == 0x911B:  # TIMEOUT_EXPIRED
            return False
        if r not in (0x911A, 0x911C):
            raise Falhou("a espera pela placa falhou")
        self.descartar()
        f["glBindBuffer"](PBO, self._pbos[self._vez])
        fim = f["glMapBufferRange"](PBO, 0, W * H * 4, 1)
        if not fim:
            f["glBindBuffer"](PBO, 0)
            raise Falhou("não consegui ler o quadro de volta")
        ctypes.memmove(_np(img).ctypes.data, fim, W * H * 4)
        inteiro = f["glUnmapBuffer"](PBO)
        f["glBindBuffer"](PBO, 0)
        self._vez ^= 1
        self._conferir()
        return bool(inteiro)

    def soltar(self) -> None:
        """No fim de cada quadro: o contexto não fica ligado na thread da interface (o retrato tem o dele)."""
        if self.ctx is not None:
            self.ctx.doneCurrent()

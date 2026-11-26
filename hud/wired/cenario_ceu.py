"""Céu vivo do palco (``palco.CENARIO``): a hora do dia na arte, a lua que respira, nuvens finas e
as janelas da cidade. Só reage à hora (``sky.Sky``), não ao estado do MAGI nem à música.

**Hora do dia** (``graduar``): a arte é noturna; para outra hora ela é repintada por região e por
material, com as máscaras medidas na arte por ``hud/tools/cenario_ceu_mascaras.py``
(``images/palco/ceu/``): céu, lua + halo + estrelas ("astros"), sakuras, janelas acesas e o resto
(prédios, morros). O ``sky`` vira pesos de cinco "looks" (``pesos``): noite, hora azul, amanhecer,
dia e pôr do sol. ``sky.py`` só tem quatro chaves (NIGHT, DAWN, DAY, DUSK); a hora azul é o meio
das passagens noite → amanhecer (5h–6h, a madrugada clareando) e pôr do sol → noite (18h15–19h15).

- céu: ``T(linha) + textura × (arte − perfil(linha))``: o perfil médio do céu da arte, linha de
  célula a linha de célula, é trocado pelo degradê do look (topo → horizonte) e o desenho da arte
  (nuvens, o brilho do horizonte) fica por cima; constante dentro de cada célula, então nada de
  degradê novo dentro de um pixel da arte;
- astros: a lua, o halo e as estrelas vão para o céu limpo (sem eles) conforme ``1 − sky.moon``;
- prédios e morros: ganho e soma por canal e névoa do horizonte (mais nos prédios do fundo, menos
  no chão da frente), para os prédios clarearem de dia sem perder a silhueta;
- sakuras: um pouco mais claras e rosadas de dia;
- janelas: acesas pela ordem fixa de cada janela até a fração ``sky.lights / 0,8`` (à noite, 0,8 =
  todas as da arte);
- a frente (ponte, já com o véu): ganho e soma leves (mais clara de dia, mais fria na hora azul,
  quente no amanhecer/pôr do sol), proporcionais (o contraste fica).

À noite (``sky`` = ``NIGHT``) ``graduar`` devolve a camada como veio (pixel a pixel).

**Elementos** (``criar``), todos na camada "fundo" (cores pelo ``palco.veu_fundo``), desenhados em
blocos da célula da arte (480 células na largura: 4 px em 1920, 5,33 em 2560, 8 em 4K; as bordas de
cada bloco caem nas bordas das células da arte, arredondadas ao pixel do dispositivo), sem suavizar:

- ``Halo``: o brilho da lua respira em 3 degraus (0, 1, 2: dois anéis em escada em volta do disco),
  ciclo de ``HALO_CICLO`` s, proporcional a ``sky.moon`` (de dia, nada);
- ``Nuvem`` (3): faixas finas desenhadas aqui (``NUVENS``) que atravessam a lua devagar, 1 célula
  por passo (``NUVEM_PASSO`` s), entrando e saindo em 3 degraus de opacidade; de dia mais claras;
- ``Janelas`` (uma por bloco de ``BLOCO`` células): as janelas visíveis no HUD; uma troca a cada
  poucos segundos (``JANELA_INTERVALO``), com fade em 2 degraus (1/3, 2/3) entre apagada e acesa,
  rumo à fração do ``sky.lights``. Acesa e apagada são a própria arte (variantes ``aceso`` e
  ``apagado``, graduadas como o fundo e passadas pelo mesmo caminho do cache do palco), copiadas 1:1.

Custo: cada elemento só pede repintura quando algo visível muda (um degrau, um passo, um fade) e
só do seu retângulo; os prazos ficam no próximo evento.
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

from . import palco
from . import sky as _sky

DIR = palco.PALCO_DIR / "ceu"

# ---------------------------------------------------------------- looks (cores da arte, antes do véu)


@dataclass(frozen=True)
class Look:
    topo: tuple[float, float, float]  # céu na linha de cima
    horiz: tuple[float, float, float]  # céu na linha do horizonte (última linha de céu da arte)
    gama: float  # forma do degradê (> 1: a cor do horizonte fica mais baixa)
    textura: float  # quanto do desenho do céu da arte fica (nuvens, brilho do horizonte)
    ganho: tuple[float, float, float]  # prédios e morros
    soma: tuple[float, float, float]
    nevoa: tuple[float, float, float]  # cor da névoa sobre os prédios
    k_nevoa: float  # névoa nos prédios do horizonte (o chão da frente leva 30 %)
    sak_ganho: tuple[float, float, float]
    sak_soma: tuple[float, float, float]
    fr_ganho: tuple[float, float, float]  # frente (ponte), sobre a cor já com o véu
    fr_soma: tuple[float, float, float]
    nuvem: tuple[float, float, float]  # miolo das nuvens que passam
    nuvem_luz: tuple[float, float, float]  # borda de cima (a luz)
    nuvem_alfa: float


_UM = (1.0, 1.0, 1.0)
_ZERO = (0.0, 0.0, 0.0)

LOOKS: dict[str, Look | None] = {
    "noite": None,  # a arte como está
    "azul": Look(  # hora azul: madrugada clareando / logo depois do pôr do sol, fria
        topo=(30, 36, 96), horiz=(96, 112, 200), gama=1.0, textura=0.92,
        ganho=(0.92, 0.97, 1.06), soma=(-2, 2, 8), nevoa=(66, 78, 156), k_nevoa=0.14,
        sak_ganho=(0.9, 0.94, 1.04), sak_soma=(0, 2, 8),
        fr_ganho=(0.93, 0.98, 1.07), fr_soma=(-2, 1, 6),
        nuvem=(92, 96, 168), nuvem_luz=(150, 160, 225), nuvem_alfa=0.55),
    "amanhecer": Look(  # horizonte rosado/alaranjado, céu de cima ainda azul-violeta
        topo=(66, 70, 158), horiz=(250, 162, 168), gama=1.15, textura=0.85,
        ganho=(1.08, 1.03, 1.02), soma=(10, 5, 6), nevoa=(196, 140, 176), k_nevoa=0.24,
        sak_ganho=(1.06, 1.04, 1.0), sak_soma=(10, 6, 4),
        fr_ganho=(1.06, 1.03, 1.0), fr_soma=(7, 3, 0),
        nuvem=(170, 128, 170), nuvem_luz=(250, 190, 190), nuvem_alfa=0.6),
    "dia": Look(  # claro, azul-lavanda, apagado (o véu ainda escurece metade)
        topo=(92, 126, 218), horiz=(196, 192, 240), gama=0.9, textura=0.85,
        ganho=(1.22, 1.25, 1.16), soma=(14, 18, 24), nevoa=(158, 166, 222), k_nevoa=0.28,
        sak_ganho=(1.12, 1.12, 1.02), sak_soma=(14, 18, 10),
        fr_ganho=(1.16, 1.17, 1.12), fr_soma=(6, 7, 6),
        nuvem=(206, 210, 246), nuvem_luz=(240, 242, 255), nuvem_alfa=0.7),
    "entardecer": Look(  # pôr do sol: horizonte laranja-rosado, mais quente que o amanhecer
        topo=(78, 58, 142), horiz=(255, 146, 116), gama=1.2, textura=0.85,
        ganho=(1.07, 0.99, 0.95), soma=(14, 4, 2), nevoa=(214, 124, 140), k_nevoa=0.26,
        sak_ganho=(1.06, 1.0, 0.96), sak_soma=(12, 4, 2),
        fr_ganho=(1.05, 1.0, 0.96), fr_soma=(9, 2, -2),
        nuvem=(176, 112, 150), nuvem_luz=(255, 176, 150), nuvem_alfa=0.6),
}
# nuvem à noite (miolo lilás escuro, borda de cima clara da lua)
NUVEM_NOITE = ((84, 72, 138), (196, 180, 240), 0.72)

_CHAVES = {"noite": _sky.NIGHT, "amanhecer": _sky.DAWN, "dia": _sky.DAY, "entardecer": _sky.DUSK}
_SEGMENTOS = (("noite", "amanhecer"), ("amanhecer", "dia"), ("dia", "entardecer"), ("entardecer", "noite"))


def _vetor(s) -> np.ndarray:
    def rgb(h: str) -> list[float]:
        c = QColor(h)
        return [c.redF(), c.greenF(), c.blueF()]
    numeros = [s.buildings, s.lights, s.moon, s.sun, s.fog * 4]
    return np.array(rgb(s.top) + rgb(s.horizon) + numeros, np.float64)


def pesos(sky) -> dict[str, float]:
    """Pesos dos looks para o ``sky`` (somam 1): o segmento de ``sky.KEYS`` mais perto e o ponto nele.
    Nas passagens noite → amanhecer e pôr do sol → noite o meio é a hora azul (Bézier quadrática)."""
    if sky is None or sky == _sky.NIGHT:
        return {"noite": 1.0}
    v = _vetor(sky)
    melhor = None
    for a, b in _SEGMENTOS:
        va, vb = _vetor(_CHAVES[a]), _vetor(_CHAVES[b])
        d = vb - va
        t = float(np.clip(np.dot(v - va, d) / np.dot(d, d), 0.0, 1.0))
        err = float(np.linalg.norm(v - (va + t * d)))
        if melhor is None or err < melhor[0] - 1e-12:
            melhor = (err, a, b, t)
    _, a, b, t = melhor
    if (a, b) in (("noite", "amanhecer"), ("entardecer", "noite")):
        w = {a: (1 - t) ** 2, "azul": 2 * t * (1 - t), b: t * t}
    else:
        w = {a: 1 - t, b: t}
    return {k: v for k, v in w.items() if v > 1e-9}


def e_noite(sky) -> bool:
    return pesos(sky).get("noite", 0.0) >= 1.0 - 1e-9


def _mistura(w: dict[str, float], campo: str, noite) -> np.ndarray:
    out = np.zeros(3, np.float32)
    for k, p in w.items():
        lk = LOOKS[k]
        out += p * np.asarray(noite if lk is None else getattr(lk, campo), np.float32)
    return out


def _escalar(w: dict[str, float], campo: str, noite: float) -> float:
    return sum(p * (noite if LOOKS[k] is None else getattr(LOOKS[k], campo)) for k, p in w.items())


# ---------------------------------------------------------------- ativos (máscaras da arte)


def _np_cinza(path: Path) -> np.ndarray:
    img = QImage(str(path)).convertToFormat(QImage.Format.Format_Grayscale8)
    h, w, bpl = img.height(), img.width(), img.bytesPerLine()
    return np.frombuffer(img.constBits(), np.uint8, bpl * h).reshape(h, bpl)[:, :w].astype(np.float32) / 255


def _np_rgb(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    h, w, bpl = img.height(), img.width(), img.bytesPerLine()
    a = np.frombuffer(img.constBits(), np.uint8, bpl * h).reshape(h, bpl)[:, :w * 3]
    return a.reshape(h, w, 3).copy()


def _qimg_rgb(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a, np.uint8)
    h, w, _ = a.shape
    return QImage(a.tobytes(), w, h, w * 3, QImage.Format.Format_RGB888).copy()


@dataclass
class Ativos:
    meta: dict
    ceu: np.ndarray
    sakura: np.ndarray
    janelas: np.ndarray
    astros: np.ndarray
    limpo: np.ndarray  # float32 (H, W, 3)
    linha: np.ndarray  # linha de célula de cada linha do arquivo
    perfil: np.ndarray  # (linhas de célula, 3): o céu médio da arte
    prof: np.ndarray  # névoa por linha de célula (1 no horizonte, 0,3 no chão da frente)
    cel: float  # pixels da arte por célula
    caixas: list[tuple[int, int, int, int]]  # janelas no arquivo (x0, y0, x1, y1), com folga
    jan_px: np.ndarray  # pixels (índice plano) das janelas no arquivo
    jan_id: np.ndarray  # a janela de cada um
    jan_peso: np.ndarray  # o peso da máscara (borda macia)
    bb_astros: tuple[int, int, int, int] | None  # (y0, y1, x0, x1) da máscara dos astros
    ceu_px: tuple[np.ndarray, np.ndarray]  # (pixels, pesos) onde a máscara do céu não é zero
    sak_px: tuple[np.ndarray, np.ndarray]


@lru_cache(maxsize=1)
def ativos() -> Ativos | None:
    try:
        meta = json.loads((DIR / "ceu.json").read_text())
        mas = {n: _np_cinza(DIR / f"{n}.png") for n in ("ceu", "sakura", "janelas", "astros")}
        lim = QImage(str(DIR / "limpo.webp"))
        if lim.isNull() or any(m.size == 0 for m in mas.values()):
            return None
    except (OSError, ValueError):
        return None
    limpo = _np_rgb(lim).astype(np.float32)
    h, w = mas["ceu"].shape
    cel = float(meta["cel_src"])
    k = palco.STORE_SCALE
    v = np.arange(h)
    linha = ((palco.CROP_SRC[1] + (v + 0.5) / k) / cel).astype(np.int32)
    perfil = np.asarray(meta["perfil_ceu"], np.float32)
    linha = np.minimum(linha, len(perfil) - 1)
    lc = float(meta["linha_ceu"])
    jj = np.arange(len(perfil), dtype=np.float32)
    prof = np.clip(1.0 - (jj - lc) / 110.0, 0.3, 1.0)
    caixas = []
    for jan in meta["janelas"]:
        i, j, cw, ch = jan["cel"]
        x0 = math.floor((i * cel - palco.CROP_SRC[0]) * k) - 2
        y0 = math.floor((j * cel - palco.CROP_SRC[1]) * k) - 2
        x1 = math.ceil(((i + cw) * cel - palco.CROP_SRC[0]) * k) + 2
        y1 = math.ceil(((j + ch) * cel - palco.CROP_SRC[1]) * k) + 2
        x0, y0 = min(max(0, x0), w), min(max(0, y0), h)  # fora do recorte: caixa vazia
        caixas.append((x0, y0, max(x0, min(w, x1)), max(y0, min(h, y1))))
    ident = np.full((h, w), -1, np.int32)
    for n, (x0, y0, x1, y1) in enumerate(caixas):
        sub = ident[y0:y1, x0:x1]
        sub[(sub < 0) & (mas["janelas"][y0:y1, x0:x1] > 0)] = n
    jan_px = np.flatnonzero(ident >= 0)
    jan_id = ident.reshape(-1)[jan_px]

    def pixels(m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        px = np.flatnonzero(m > 0)
        return px, m.reshape(-1)[px]

    ys = np.flatnonzero(mas["astros"].max(axis=1) > 0)
    xs = np.flatnonzero(mas["astros"].max(axis=0) > 0)
    bb = (int(ys[0]), int(ys[-1]) + 1, int(xs[0]), int(xs[-1]) + 1) if len(ys) else None
    return Ativos(meta, mas["ceu"], mas["sakura"], mas["janelas"], mas["astros"], limpo, linha, perfil,
                  prof, cel, caixas, jan_px, jan_id, mas["janelas"].reshape(-1)[jan_px], bb,
                  pixels(mas["ceu"]), pixels(mas["sakura"]))


def fracao_acesa(sky) -> float:
    """Fração das janelas da arte acesas: ``sky.lights`` / 0,8 (a noite da arte = todas)."""
    luz = _sky.NIGHT.lights if sky is None else sky.lights
    return float(min(1.0, max(0.0, luz / _sky.NIGHT.lights)))


def _acesa_base(ordem: int, n: int, frac: float) -> bool:
    return ordem < frac * n - 1e-9


# ---------------------------------------------------------------- gradação (numpy, no arquivo do palco)


def _coeficientes(at: Ativos, sky) -> dict:
    """O look da hora como transformação afim por linha de célula: resto (prédios/morros)
    ``a × Ar + Br``, sakura ``a × Gs + Os``, céu ``a × g + Bc``."""
    w = pesos(sky)
    perfil = at.perfil
    lc = float(at.meta["linha_ceu"])
    f = np.clip(np.arange(len(perfil), dtype=np.float32) / lc, 0.0, 1.0)
    T = np.zeros_like(perfil)
    for k, p in w.items():
        lk = LOOKS[k]
        if lk is None:
            T += p * perfil
        else:
            topo, horiz = np.asarray(lk.topo, np.float32), np.asarray(lk.horiz, np.float32)
            T += p * (topo + (horiz - topo) * (f ** lk.gama)[:, None])
    g = np.float32(_escalar(w, "textura", 1.0))
    G, O = _mistura(w, "ganho", _UM), _mistura(w, "soma", _ZERO)  # noqa: E741
    kn = sum(p * (0.0 if LOOKS[k] is None else LOOKS[k].k_nevoa) for k, p in w.items())
    nv = np.zeros(3, np.float32)
    if kn > 0:
        nv = sum(p * LOOKS[k].k_nevoa * np.asarray(LOOKS[k].nevoa, np.float32)
                 for k, p in w.items() if LOOKS[k] is not None) / kn
    kp = (kn * at.prof)[:, None].astype(np.float32)  # (linhas, 1)
    return {"Ar": (G * (1 - kp)).astype(np.float32), "Br": (O * (1 - kp) + nv * kp).astype(np.float32),
            "Gs": _mistura(w, "sak_ganho", _UM), "Os": _mistura(w, "sak_soma", _ZERO),
            "g": g, "Bc": (T - g * perfil).astype(np.float32)}


def _transforma(a: np.ndarray, linha: np.ndarray, cf: dict, sak: tuple[np.ndarray, np.ndarray],
                ceu: tuple[np.ndarray, np.ndarray]) -> np.ndarray:
    """Aplica os coeficientes em ``a`` (float32 (h, w, 3) com ``linha`` (h,), ou (n, 3) com
    ``linha`` (n,)): o resto em tudo, depois a sakura e o céu só nos pixels das máscaras
    (``(índices planos, pesos)``)."""
    ex = (slice(None), None) if a.ndim == 3 else (slice(None),)
    out = a * cf["Ar"][linha][ex]
    out += cf["Br"][linha][ex]
    o, ap = out.reshape(-1, 3), a.reshape(-1, 3)
    lin = linha if a.ndim == 2 else None
    for (px, peso), nome in ((sak, "sak"), (ceu, "ceu")):
        if len(px) == 0:
            continue
        x = ap[px]
        if nome == "sak":
            alvo = x * cf["Gs"] + cf["Os"]
        else:
            ln = lin[px] if lin is not None else linha[px // a.shape[1]]
            alvo = x * cf["g"] + cf["Bc"][ln]
        atual = o[px]
        o[px] = atual + (alvo - atual) * peso[:, None]
    return out


def _u8(a: np.ndarray) -> np.ndarray:
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


@lru_cache(maxsize=2)
def _graduado(chave: tuple, sky) -> tuple[np.ndarray, np.ndarray] | None:
    """A arte graduada para ``sky`` com todas as janelas acesas (uint8 (h, w, 3)) e, só nos pixels
    das janelas (``Ativos.jan_px``), com elas apagadas (uint8 (n, 3)). Memorizado pela chave."""
    at = ativos()
    arte = _fundo_np()
    if at is None or arte is None or arte.shape[:2] != at.ceu.shape:
        return None
    a = arte.astype(np.float32)
    lua = sky.moon
    if lua < 1.0 and at.bb_astros is not None:  # lua, halo e estrelas somem com a lua
        y0, y1, x0, x1 = at.bb_astros
        sub = a[y0:y1, x0:x1]
        sub += (at.limpo[y0:y1, x0:x1] - sub) * (at.astros[y0:y1, x0:x1] * (1.0 - lua))[..., None]
    idx = at.jan_px
    plano = a.reshape(-1, 3)
    apag = plano[idx] + (at.limpo.reshape(-1, 3)[idx] - plano[idx]) * at.jan_peso[:, None]
    if e_noite(sky):
        return _u8(a), _u8(apag)
    cf = _coeficientes(at, sky)
    acesa = _transforma(a, at.linha, cf, at.sak_px, at.ceu_px)
    lin = at.linha[idx // a.shape[1]]
    msk = [(np.arange(len(idx))[m.reshape(-1)[idx] > 0], m.reshape(-1)[idx][m.reshape(-1)[idx] > 0])
           for m in (at.sakura, at.ceu)]
    apag = _transforma(apag, lin, cf, msk[0], msk[1])
    return _u8(acesa), _u8(apag)


def _com_janelas(sky, quais: str) -> np.ndarray | None:
    """A arte graduada com as janelas "base" (pela ordem até a fração da hora), "acesas" ou "apagadas"."""
    g = _graduado(sky.key, sky)
    if g is None:
        return None
    acesa, apag = g
    if quais == "acesas":
        return acesa
    at = ativos()
    out = acesa.copy()
    sel = np.ones(len(at.jan_px), bool)
    if quais == "base":
        frac = fracao_acesa(sky)
        n = len(at.meta["janelas"])
        apagada = np.array([not _acesa_base(j["ordem"], n, frac) for j in at.meta["janelas"]], bool)
        sel = apagada[at.jan_id]
    out.reshape(-1, 3)[at.jan_px[sel]] = apag[sel]
    return out


def _gradua_frente(pm: QPixmap, sky) -> QPixmap:
    """Ganho e soma por canal na frente (pré-multiplicada): tabela nos pixels opacos, conta nos
    da borda (alfa parcial); o vazio fica vazio."""
    w = pesos(sky)
    G, O = _mistura(w, "fr_ganho", _UM), _mistura(w, "fr_soma", _ZERO)  # noqa: E741
    img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    h, wd, bpl = img.height(), img.width(), img.bytesPerLine()
    a = np.frombuffer(img.constBits(), np.uint8, bpl * h).reshape(h, bpl)[:, :wd * 4].reshape(h, wd, 4).copy()
    alfa = a[..., 3]
    opaco = alfa == 255
    borda = (alfa > 0) & ~opaco
    v = np.arange(256, dtype=np.float32)
    for c in range(3):  # memória BGRA (little endian)
        ch = 2 - c
        lut = _u8(v * G[c] + O[c])
        canal = a[..., ch]
        canal[opaco] = lut[canal[opaco]]
        al = alfa[borda].astype(np.float32)
        canal[borda] = np.minimum(_u8(canal[borda] * G[c] + O[c] * al / 255.0), alfa[borda])
    q = QImage(a.tobytes(), wd, h, wd * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
    return QPixmap.fromImage(q)


def graduar(nome: str, pixmap: QPixmap, sky) -> QPixmap:
    """A camada ``nome`` ("fundo" sem véu, "frente" com véu) repintada para a hora ``sky``.
    À noite devolve a própria ``pixmap``; sem as máscaras, também."""
    if sky is None or e_noite(sky) or pixmap is None or pixmap.isNull():
        return pixmap
    if nome == "frente":
        return _gradua_frente(pixmap, sky)
    if nome != "fundo":
        return pixmap
    out = _com_janelas(sky, "base") if ativos() is not None else None
    if out is None or pixmap.size() != palco._camada(str(palco.FUNDO_PATH)).size():
        return pixmap
    return QPixmap.fromImage(_qimg_rgb(out))


# ---------------------------------------------------------------- grade das células (base 1920 e dispositivo)


def _cel() -> float:
    at = ativos()
    return at.cel if at is not None else palco.SRC_SIZE[0] / 480


def cel_x(i: float) -> float:
    """Borda esquerda da coluna de células ``i`` na base 1920."""
    return i * _cel() * palco.LAYER_K


def cel_y(j: float) -> float:
    return palco.LAYER_TOP + j * _cel() * palco.LAYER_K


def cel_rect(i0: float, j0: float, i1: float, j1: float) -> QRectF:
    """Células [i0, i1) × [j0, j1) na base 1920."""
    return QRectF(cel_x(i0), cel_y(j0), cel_x(i1) - cel_x(i0), cel_y(j1) - cel_y(j0))


class _Grade:
    """Bordas das células em pixels do dispositivo (painter escalado ``s`` e transladado ``d``)."""

    def __init__(self, p: QPainter):
        t = p.worldTransform()
        self.s, self.dx, self.dy = t.m11() or 1.0, t.dx(), t.dy()

    def x(self, i: float) -> int:
        return round(cel_x(i) * self.s + self.dx)

    def y(self, j: float) -> int:
        return round(cel_y(j) * self.s + self.dy)

    def bloco(self, i: int, j: int, w: int = 1, h: int = 1) -> QRect:
        x0, y0 = self.x(i), self.y(j)
        return QRect(x0, y0, self.x(i + w) - x0, self.y(j + h) - y0)


def _cor(rgb, a: float = 1.0) -> QColor:
    c = palco.veu_fundo(QColor(*(max(0, min(255, round(v))) for v in rgb)))
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _ou_noite(sky):
    return _sky.NIGHT if sky is None else sky


def _corte_balao() -> float:
    """Linha (base 1920) onde o balão começa: o céu não pinta embaixo dele (é opaco)."""
    return palco.BALAO.top() - 4


# ---------------------------------------------------------------- lua: o halo que respira

HALO_CICLO = 48.0  # s: 0 → 1 → 2 → 1 → (0)
HALO_ANEIS = ((0.5, 2.0, 0.10, 0.16), (2.0, 4.5, 0.0, 0.07))  # (de, até) além do raio; alfa no degrau 1 e 2
HALO_COR = (236, 226, 255)
HALO_DISCO = 0.05  # o disco também clareia um pouco no degrau 2


class Halo:
    camada = "fundo"

    def __init__(self) -> None:
        at = ativos()
        lua = at.meta["lua"]
        self.cx, self.cy, self.r = lua["cx"], lua["cy"], lua["raio"]
        alcance = self.r + HALO_ANEIS[-1][1]
        corte = _corte_balao()
        self.celulas: list[tuple[int, int, int]] = []  # (i, j, anel: 0 = disco, 1, 2)
        for j in range(math.floor(self.cy - alcance), math.ceil(self.cy + alcance) + 1):
            if cel_y(j + 1) > corte:
                continue
            for i in range(math.floor(self.cx - alcance), math.ceil(self.cx + alcance) + 1):
                d = math.hypot(i + 0.5 - self.cx, j + 0.5 - self.cy)
                if d <= self.r + 0.5:
                    self.celulas.append((i, j, 0))
                    continue
                for n, (a, b, _, _) in enumerate(HALO_ANEIS, start=1):
                    if self.r + a < d <= self.r + b:
                        self.celulas.append((i, j, n))
        i0 = min(c[0] for c in self.celulas)
        j0 = min(c[1] for c in self.celulas)
        i1 = max(c[0] for c in self.celulas) + 1
        j1 = max(c[1] for c in self.celulas) + 1
        self._rects = [cel_rect(i0, j0, i1, j1)]
        self._nivel: int | None = None
        self._lua: float | None = None
        self._chave = None

    @staticmethod
    def nivel_em(mono: float) -> tuple[int, float]:
        """Degrau do halo em ``mono`` e quando ele muda."""
        q = HALO_CICLO / 4
        fase = int(mono // q)
        return (0, 1, 2, 1)[fase % 4], (fase + 1) * q

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        sky = _ou_noite(sky)
        nivel, prox = self.nivel_em(mono)
        lua = round(sky.moon, 2)
        if lua <= 0.0:
            nivel = 0
        chave = (nivel, lua, sky.key if nivel else None)
        mudou = self._chave is not None and chave != self._chave
        self._chave, self._nivel, self._lua = chave, nivel, lua
        return mudou, prox

    def rects(self) -> list[QRectF]:
        return self._rects

    def paint(self, p: QPainter, mono: float, sky) -> None:
        sky = _ou_noite(sky)
        nivel, _ = self.nivel_em(mono)
        if nivel == 0 or sky.moon <= 0.0:
            return
        g = _Grade(p)
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        cores = [_cor(HALO_COR, HALO_DISCO * sky.moon if nivel == 2 else 0.0)]
        for _, _, a1, a2 in HALO_ANEIS:
            cores.append(_cor(HALO_COR, (a1 if nivel == 1 else a2) * sky.moon))
        for i, j, anel in self.celulas:
            c = cores[anel]
            if c.alpha():
                p.fillRect(g.bloco(i, j), c)
        p.restore()


# ---------------------------------------------------------------- nuvens finas na frente da lua

# '#' miolo, '+' borda de cima (luz), '-' fiapo (meia opacidade)
NUVENS = (
    ["     +++++++         ",
     " ++++#######+++      ",
     "----###########+++---",
     "       ------####----"],
    ["  ++++++         ",
     "++######++++     ",
     "---#########----",
     "     ------      "],
    ["        ++++++++    ",
     "  +++++++######++   ",
     "------#########-----"],
)
NUVEM_PASSO = (2.6, 3.4, 4.2)  # s por célula (cada nuvem anda num ritmo: atravessa em 4–6 min)
NUVEM_PAUSA = (25.0, 110.0)  # s entre uma passagem e a próxima da mesma nuvem
NUVEM_FAIXA = 44  # células para cada lado do centro da lua
NUVEM_FADE = 6  # células na entrada e na saída: 1/3, 2/3 da opacidade


def _cores_nuvem(sky) -> tuple[tuple, tuple, float]:
    w = pesos(sky)
    miolo = np.zeros(3)
    luz = np.zeros(3)
    alfa = 0.0
    for k, p in w.items():
        lk = LOOKS[k]
        m, l_, a = NUVEM_NOITE if lk is None else (lk.nuvem, lk.nuvem_luz, lk.nuvem_alfa)
        miolo += p * np.asarray(m)
        luz += p * np.asarray(l_)
        alfa += p * a
    return tuple(miolo), tuple(luz), alfa


class Nuvem:
    camada = "fundo"

    def __init__(self, n: int, semente: int = 7) -> None:
        at = ativos()
        lua = at.meta["lua"]
        self.cx, self.cy, self.r = lua["cx"], lua["cy"], lua["raio"]
        self.n = n
        self.rng = random.Random(semente * 31 + n)
        self.forma = NUVENS[n % len(NUVENS)]
        self.w, self.h = max(len(s) for s in self.forma), len(self.forma)
        self.passo = NUVEM_PASSO[n % len(NUVEM_PASSO)]
        self.i_ini = math.floor(self.cx - NUVEM_FAIXA) - self.w
        self.i_fim = math.ceil(self.cx + NUVEM_FAIXA)
        # a linha mais baixa possível: acima do balão
        corte = _corte_balao()
        self.j_max = math.floor(self.cy + 4)
        while self.j_max > 0 and cel_y(self.j_max + self.h) > corte:
            self.j_max -= 1
        self.t0: float | None = None  # início da passagem atual
        self.j = 0
        self._estado = None  # (coluna, degrau de opacidade, chave do céu) pintado
        self._rects: list[QRectF] = []
        self._antes: QRectF | None = None

    def _nova(self, t0: float) -> None:
        self.t0 = t0
        self.j = self.rng.randint(math.floor(self.cy - 9), self.j_max)

    def posicao(self, mono: float) -> tuple[int | None, int]:
        """(coluna da esquerda, degrau 1..3) ou (None, 0) fora da faixa."""
        if self.t0 is None or mono < self.t0:
            return None, 0
        i = self.i_ini + int((mono - self.t0) // self.passo)
        if i > self.i_fim:
            return None, 0
        borda = min(i - self.i_ini, self.i_fim - i)
        return i, min(3, 1 + borda * 3 // NUVEM_FADE)

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        sky = _ou_noite(sky)
        if self.t0 is None:  # primeira vez: a 1ª nuvem já começa no meio do caminho
            meio = (self.i_fim - self.i_ini) * self.passo
            self._nova(mono - (meio * 0.35 if self.n == 0 else -self.rng.uniform(8, 60) * (self.n + 1)))
        i, deg = self.posicao(mono)
        if i is None and mono >= self.t0:  # passou: a próxima
            fim = self.t0 + (self.i_fim - self.i_ini + 1) * self.passo
            self._nova(max(fim, mono) + self.rng.uniform(*NUVEM_PAUSA))
            i, deg = None, 0
        estado = None if i is None else (i, deg, sky.key)
        mudou = estado != self._estado
        if mudou:
            antes = self._rects[0] if self._rects else None
            self._rects = [] if i is None else [cel_rect(i, self.j, i + self.w, self.j + self.h)]
            if antes is not None:  # repinta onde ela estava (o passo é de 1 célula: a união é pequena)
                self._rects = [antes.united(self._rects[0])] if self._rects else [antes]
            self._estado = estado
        elif self._rects and estado is not None:
            self._rects = [cel_rect(i, self.j, i + self.w, self.j + self.h)]
        if i is None:
            if not mudou:
                self._rects = []
            prox = self.t0
        else:
            prox = self.t0 + (i - self.i_ini + 1) * self.passo
        return mudou, prox

    def rects(self) -> list[QRectF]:
        return self._rects

    def paint(self, p: QPainter, mono: float, sky) -> None:
        sky = _ou_noite(sky)
        i, deg = self.posicao(mono)
        if i is None:
            return
        miolo, luz, alfa = _cores_nuvem(sky)
        f = deg / 3
        cores = {"#": _cor(miolo, alfa * f), "+": _cor(luz, alfa * 0.8 * f), "-": _cor(miolo, alfa * 0.5 * f)}
        g = _Grade(p)
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for dj, linha in enumerate(self.forma):
            di = 0
            while di < len(linha):  # junta as células iguais da linha num bloco só
                ch = linha[di]
                fim = di
                while fim < len(linha) and linha[fim] == ch:
                    fim += 1
                if ch in cores:
                    p.fillRect(g.bloco(i + di, self.j + dj, fim - di, 1), cores[ch])
                di = fim
        p.restore()


# ---------------------------------------------------------------- janelas da cidade

BLOCO = (24, 24)  # células por bloco de janelas (um elemento por bloco: retângulos pequenos)
JANELA_INTERVALO = (2.5, 6.0)  # s entre uma troca e a próxima
JANELA_FADE = 0.45  # s por degrau (apagada 0 → 1/3 → 2/3 → acesa 3)
JANELA_NOITE_APAGADAS = 3  # à noite, quantas das visíveis ficam apagadas (rodando)


class _Cidade:
    """Estado das janelas visíveis (compartilhado pelos blocos): nível 0..3 de cada uma."""

    def __init__(self, semente: int = 11) -> None:
        at = ativos()
        self.at = at
        self.n_total = len(at.meta["janelas"])
        self.jan = [(k, jan) for k, jan in enumerate(at.meta["janelas"]) if jan["visivel"]]
        self.rng = random.Random(semente)
        self.nivel: list[int] | None = None
        self.alvo: list[bool] = []
        self.fades: dict[int, float] = {}
        self.prox: float = 0.0
        self.versao: dict[int, int] = {}
        # grupos: janelas do mesmo bloco de ``BLOCO`` células cuja caixa comum não pega card nem balão
        # (um elemento por grupo; poucos retângulos, cada um pequeno)
        self.bloco_de: list[int] = [0] * len(self.jan)
        self.blocos: dict[int, list[int]] = {}
        self.caixas: dict[int, QRectF] = {}
        tapam = [palco.BALAO.adjusted(-8, -8, 8, 8)]
        try:  # os cards (com a sombra de fora): uma caixa que os pega repintaria o card junto
            from .main_screen import CARDS
            tapam += [r.adjusted(-8, -8, 8, 8) for r in CARDS.values()]
        except ImportError:  # pragma: no cover
            pass
        por_bloco: dict[int, list[int]] = {}
        for n, (_, jan) in enumerate(self.jan):
            i, j, _, _ = jan["cel"]
            por_bloco.setdefault((i // BLOCO[0]) * 1000 + j // BLOCO[1], []).append(n)
        for b0 in sorted(por_bloco):
            grupos: list[tuple[QRectF, list[int]]] = []
            for n in por_bloco[b0]:
                r = self.rect(n).adjusted(-2, -2, 2, 2)
                for k, (cx, idx) in enumerate(grupos):
                    u = cx.united(r)
                    if not any(u.intersects(t) for t in tapam):
                        grupos[k] = (u, idx + [n])
                        break
                else:
                    grupos.append((r, [n]))
            for k, (cx, idx) in enumerate(grupos):
                b = b0 * 100 + k
                self.blocos[b], self.caixas[b] = idx, cx
                for n in idx:
                    self.bloco_de[n] = b
        self.versao = {b: 0 for b in self.blocos}
        self._mono: float | None = None
        self._chave = None
        self.prazo = 0.0

    def rect(self, n: int) -> QRectF:
        i, j, w, h = self.jan[n][1]["cel"]
        return cel_rect(i, j, i + w, j + h)

    def _alvo_n(self, sky) -> int:
        n = len(self.jan)
        if e_noite(sky):
            return max(0, n - JANELA_NOITE_APAGADAS)
        return round(fracao_acesa(sky) * n)

    def tick(self, mono: float, sky) -> None:
        if self._mono == mono:
            return
        self._mono = mono
        sky = _ou_noite(sky)
        if self.nivel is None:  # começa igual ao cache do palco (a base da hora)
            frac = fracao_acesa(sky)
            self.alvo = [_acesa_base(jan["ordem"], self.n_total, frac) for _, jan in self.jan]
            self.nivel = [3 if a else 0 for a in self.alvo]
            self.prox = mono + self.rng.uniform(*JANELA_INTERVALO)
            self._chave = sky.key
        if sky.key != self._chave:  # cores da hora nova: todos os blocos repintam
            self._chave = sky.key
            for b in self.versao:
                self.versao[b] += 1
        for n, t in list(self.fades.items()):
            if mono < t:
                continue
            alvo = 3 if self.alvo[n] else 0
            self.nivel[n] += 1 if alvo > self.nivel[n] else -1
            self.versao[self.bloco_de[n]] += 1
            if self.nivel[n] == alvo:
                del self.fades[n]
            else:
                self.fades[n] = max(t + JANELA_FADE, mono)
        if mono >= self.prox and self.jan:
            self._troca(mono, sky)
            self.prox = mono + self.rng.uniform(*JANELA_INTERVALO)
        self.prazo = min([self.prox, *self.fades.values()])

    def _troca(self, mono: float, sky) -> None:
        acesas = [n for n, a in enumerate(self.alvo) if a and n not in self.fades]
        apagadas = [n for n, a in enumerate(self.alvo) if not a and n not in self.fades]
        alvo_n = self._alvo_n(sky)
        n_acesas = sum(self.alvo)
        if n_acesas < alvo_n and apagadas:
            n = self.rng.choice(apagadas)
        elif n_acesas > alvo_n and acesas:
            n = self.rng.choice(acesas)
        elif acesas and (n_acesas == alvo_n):  # no alvo: apaga uma (a próxima troca acende outra)
            n = self.rng.choice(acesas)
        else:
            return
        self.alvo[n] = not self.alvo[n]
        alvo = 3 if self.alvo[n] else 0
        self.nivel[n] += 1 if alvo > self.nivel[n] else -1
        self.versao[self.bloco_de[n]] += 1
        if self.nivel[n] != alvo:
            self.fades[n] = mono + JANELA_FADE


@lru_cache(maxsize=1)
def _fundo_np() -> np.ndarray | None:
    pm = palco._camada(str(palco.FUNDO_PATH))
    return None if pm is None else _np_rgb(pm.toImage())


_DEV: dict[tuple, dict[int, tuple[QRect, QPixmap, QPixmap]]] = {}


def _dev_rect(r: QRectF, s: float, dx: float, dy: float, folga: int = 2) -> QRect:
    d = QRectF(r.left() * s + dx, r.top() * s + dy, r.width() * s, r.height() * s).toAlignedRect()
    return d.adjusted(-folga, -folga, folga, folga)


def camada_no_dispositivo(camada: QPixmap, s: float) -> QPixmap:
    """Uma variante do fundo (arquivo do palco, sem véu) no dispositivo, do jeito que
    ``palco._no_dispositivo(s, sky, "fundo")`` faz a do cache (suavizada para o tamanho do palco,
    com o ``VEU_FUNDO``): o palco só aceita a camada da hora, então os passos são os mesmos aqui
    (``test_variante_igual_a_camada_do_palco`` confere que saem os mesmos pixels)."""
    PAL = palco.PALCO
    pm = QPixmap(round(PAL.width() * s), round(PAL.height() * s))
    pm.fill(Qt.GlobalColor.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    q.scale(s, s)
    q.translate(-PAL.left(), -PAL.top())
    q.drawPixmap(palco.camada_rect(), camada, QRectF(camada.rect()))
    q.fillRect(PAL, palco._veu(*palco.VEU_FUNDO))
    q.end()
    return pm


def _variantes_blocos(cidade: _Cidade, sky, s: float, dx: float,
                      dy: float) -> dict[int, tuple[QRect, QPixmap, QPixmap]]:
    """Janelas acesas e apagadas em pixels do dispositivo, por bloco: a variante inteira no
    dispositivo (``camada_no_dispositivo``), recortada onde o palco a colaria 1:1
    (``palco.origem_dispositivo``). Sai o que o cache teria, pixel a pixel. Refeito quando a hora
    ou a escala mudam."""
    chave = (sky.key, round(s, 6), dx, dy)
    v = _DEV.get(chave)
    if v is not None:
        return v
    v = {}
    variantes = [_com_janelas(sky, "acesas"), _com_janelas(sky, "apagadas")]
    if variantes[0] is None:
        return v
    o = palco.origem_dispositivo(s)
    ox, oy = o.x() + round(dx), o.y() + round(dy)
    caixas = {b: _dev_rect(r, s, dx, dy) for b, r in cidade.caixas.items()}
    telas: dict[int, list[QPixmap]] = {b: [] for b in caixas}
    for arr in variantes:
        pm = camada_no_dispositivo(QPixmap.fromImage(_qimg_rgb(arr)), s)
        for b, d in caixas.items():
            telas[b].append(pm.copy(d.translated(-ox, -oy)))
        del pm
    for b, d in caixas.items():
        v[b] = (d, telas[b][0], telas[b][1])
    _DEV.clear()  # uma hora/escala por vez (a anterior não volta)
    _DEV[chave] = v
    return v


class Janelas:
    """Um bloco de janelas da cidade (o estado é da ``_Cidade``, compartilhado)."""

    camada = "fundo"

    def __init__(self, cidade: _Cidade, bloco: int) -> None:
        self.cidade, self.bloco = cidade, bloco
        self.idx = cidade.blocos[bloco]
        self._rects = [cidade.caixas[bloco]]
        self._visto = 0

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.cidade.tick(mono, sky)
        v = self.cidade.versao[self.bloco]
        mudou = v != self._visto
        self._visto = v
        return mudou, self.cidade.prazo

    def rects(self) -> list[QRectF]:
        return self._rects

    def paint(self, p: QPainter, mono: float, sky) -> None:
        cid = self.cidade
        if cid.nivel is None:
            return
        sky = _ou_noite(sky)
        t = p.worldTransform()
        s, dx, dy = t.m11() or 1.0, t.dx(), t.dy()
        v = _variantes_blocos(cid, sky, s, dx, dy).get(self.bloco)
        if v is None:
            return
        caixa, aceso, apagado = v
        janela = p.clipBoundingRect()
        p.save()
        p.resetTransform()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        for n in self.idx:
            r = cid.rect(n)
            if not janela.isEmpty() and not r.adjusted(-2, -2, 2, 2).intersects(janela):
                continue
            d = _dev_rect(r, s, dx, dy).intersected(caixa)
            if d.isEmpty():
                continue
            src = d.translated(-caixa.left(), -caixa.top())
            nivel = cid.nivel[n]
            p.setOpacity(1.0)
            p.drawPixmap(d.topLeft(), aceso if nivel == 3 else apagado, src)
            if 0 < nivel < 3:
                p.setOpacity(nivel / 3)
                p.drawPixmap(d.topLeft(), aceso, src)
        p.restore()


# ---------------------------------------------------------------- criar


def criar() -> list:
    """Os elementos do céu: halo, nuvens e os blocos de janelas (vazio sem as máscaras)."""
    if ativos() is None:
        return []
    out: list = [Halo()]
    out += [Nuvem(n) for n in range(len(NUVENS))]
    cidade = _Cidade()
    out += [Janelas(cidade, b) for b in sorted(cidade.blocos)]
    return out


__all__ = ["Halo", "Janelas", "LOOKS", "Nuvem", "criar", "e_noite", "fracao_acesa", "graduar", "pesos"]

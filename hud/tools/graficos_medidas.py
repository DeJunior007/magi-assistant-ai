"""As medidas dos gráficos do santuário (SDD specs/hud-graficos, T1): contraste, cor, folga e ocupação.

Usado pelo ``tests/hud/test_graficos_medidas.py`` e pelas prévias. Mede sempre o que foi **pintado** por
``santuario_textos.desenhar`` sobre o fundo de verdade (as camadas do repo), em px de tela.

- **Contraste:** WCAG, a cor do texto contra cada pixel de baixo dele; "pior" é o percentil 5.
- **Cor:** distância em OKLab × 100, também com daltonismo simulado.
- **Folga:** do retângulo de tinta até o miolo pintado da moldura acabar.
- **Ocupação:** retângulos de tinta ÷ caixa.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from PySide6.QtCore import QRect, QSize  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from scipy import ndimage  # noqa: E402
from wired import santuario  # noqa: E402
from wired import santuario_layout as L  # noqa: E402
from wired import santuario_textos as ST  # noqa: E402

QHD = QSize(2560, 1440)

# ------------------------------------------------------------------ cor (OKLab, WCAG, daltonismo)

_M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                [.0883024619, .2817188376, .6299787005]])
_M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
                [.0259040371, .7827717662, -.8086757660]])
#: Machado et al. 2009, severidade 1,0 (sobre RGB linear)
CVD = {
    "protanopia": np.array([[.152286, 1.052583, -.204868], [.114503, .786281, .099216],
                            [-.003882, -.048116, 1.051998]]),
    "deuteranopia": np.array([[.367322, .860646, -.227968], [.280085, .672501, .047413],
                              [-.011820, .042940, .968881]]),
    "tritanopia": np.array([[1.255528, -.076749, -.178779], [-.078411, .930809, .147602],
                            [.004733, .691367, .303900]]),
}


def hexa(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def linear(rgb: np.ndarray) -> np.ndarray:
    c = np.asarray(rgb, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(lin: np.ndarray) -> np.ndarray:
    lin = np.clip(lin, 0, 1)
    return np.round(255 * np.where(lin <= .0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - .055))


def oklab(rgb: np.ndarray) -> np.ndarray:
    return np.cbrt(linear(rgb) @ _M1.T) @ _M2.T


def de_oklab(lab: np.ndarray) -> np.ndarray:
    return srgb((lab @ np.linalg.inv(_M2).T) ** 3 @ np.linalg.inv(_M1).T)


def lum(rgb: np.ndarray) -> np.ndarray:
    return linear(rgb) @ np.array([.2126, .7152, .0722])


def contraste(a, b):
    la, lb = lum(a), lum(b)
    return (np.maximum(la, lb) + .05) / (np.minimum(la, lb) + .05)


def dist(a: str, b: str, cvd: str | None = None) -> float:
    """Distância OKLab × 100 entre dois hex, com daltonismo simulado se ``cvd``."""
    pa, pb = hexa(a), hexa(b)
    if cvd:
        pa, pb = (srgb(linear(v) @ CVD[cvd].T) for v in (pa, pb))
    return float(100 * np.linalg.norm(oklab(pa) - oklab(pb)))


def array(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, :img.width() * 3].reshape(img.height(), img.width(), 3).copy()


def imagem(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(np.clip(a, 0, 255).astype(np.uint8))
    return QImage(a.data, a.shape[1], a.shape[0], 3 * a.shape[1], QImage.Format.Format_RGB888).copy()


# ------------------------------------------------------------------ o que foi pintado


def fundo(tam: QSize = QHD) -> QImage:
    """As camadas do santuário, sem texto, barra, gráfico nem gente."""
    img = QImage(tam, QImage.Format.Format_RGB32)
    p = QPainter(img)
    s = tam.width() / 1920
    p.scale(s, s)
    santuario.paint_fundo(p, s)
    santuario.paint_molduras(p, s)
    p.end()
    return img


def dados_comuns() -> dict:
    """Uma tarde comum com tudo preenchido. **Inventados**: servem às prévias e aos testes."""
    d = ST.dados_exemplo()
    d.update(
        fps=58, fps_min=41, fps_avg=57, fps_max=60,
        net_ip="10.0.0.24", net_gateway="10.0.0.1", net_dns="10.0.0.1",
        net_mac=None, net_ping=None, net_series_up=None,  # o HUD ainda não preenche
        specs=[("CPU", "Ryzen 5 5500 · 6C/12T"), ("GPU", "Radeon RX 6600 · 8 GB"),
               ("M/B", "Placa Exemplo B550"), ("RAM", "32 GB"), ("OS", "Linux Exemplo 12 · 6.1")],
        pilots=[{"name": "Controle Um", "battery": 82, "conn": "BT"}],
        track={"title": "Cidade de Vidro", "artist": "Lua de Papel", "album": "Noite 1", "position": 83,
               "length": 225, "playing": True},
        news=[("16:41", "Kernel 7.3 sai com escalonador novo para jogos"), ("15:02", "Chuva forte à noite")],
        events=["[16:41:07] magui ativada", "[16:52:10] jogo detectado: Torre de Cristal"])
    d["net_series"] = [v * 220 for v in (*d["net_series"][:20], *d["net_series"])]
    return d


@dataclass
class Medida:
    caixa: str
    texto: str
    rect: QRect
    pontos: int
    cor: str
    cortado: bool
    pedido: str
    tipo: str = "texto"
    extra: dict = field(default_factory=dict)


def desenhar_medindo(img: QImage, dados: dict) -> list[Medida]:
    """Pinta os textos em ``img`` e devolve o que saiu, com a cor, o tamanho e o corte de cada um."""
    p = QPainter(img)
    s = img.width() / 1920
    p.scale(s, s)
    regs = ST.desenhar(p, s, dados)
    p.end()
    return [Medida(r.caixa, r.texto, r.rect, r.px // L.PX_PONTO, r.cor, r.texto.endswith("…"), r.pedido,
                   r.tipo) for r in regs]


def miolo(fundo: np.ndarray, nome: str, volta: int = 72) -> np.ndarray:
    """A máscara do miolo pintado da moldura onde está a caixa: o liso perto da cor do meio dela (procurado
    até ``volta`` px em volta da caixa)."""
    alt, larg = fundo.shape[:2]
    x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[nome], larg, alt)
    cx, cy = max(0, x0 - volta), max(0, y0 - volta)
    rec = fundo[cy:y1 + volta, cx:x1 + volta]
    dentro = np.s_[y0 - cy:y1 - cy, x0 - cx:x1 - cx]
    lab = oklab(ndimage.uniform_filter(rec.astype(float), (3, 3, 1)))
    med = np.median(lab[dentro].reshape(-1, 3), axis=0)
    m = np.linalg.norm(lab - med, axis=2) < .075
    m = ndimage.binary_opening(m, iterations=2)
    rot, _ = ndimage.label(m)
    cont = np.bincount(rot[dentro].ravel())
    cont[0] = 0
    out = np.zeros((alt, larg), bool)
    out[cy:y1 + volta, cx:x1 + volta] = ndimage.binary_closing(rot == int(cont.argmax()), iterations=2)
    return out


def folgas(m: np.ndarray, r: QRect) -> dict[str, int]:
    """Distância (px) da tinta até o miolo acabar em cada lado (≥ 25% da faixa fora do miolo)."""
    x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
    h, w = m.shape
    out = {}
    for lado in ("esq", "dir", "cima", "baixo"):
        n = 0
        while True:
            if lado == "esq":
                pos, f = x0 - n, m[y0:y1 + 1, max(0, x0 - n)]
            elif lado == "dir":
                pos, f = x1 + n, m[y0:y1 + 1, min(w - 1, x1 + n)]
            elif lado == "cima":
                pos, f = y0 - n, m[max(0, y0 - n), x0:x1 + 1]
            else:
                pos, f = y1 + n, m[min(h - 1, y1 + n), x0:x1 + 1]
            lim = w if lado in ("esq", "dir") else h
            if pos <= 0 or pos >= lim - 1 or (f.size and f.mean() < .75):
                break
            n += 1
        out[lado] = n
    return out


def media_moldura(a: np.ndarray, rect: tuple[int, int, int, int]) -> np.ndarray:
    """A cor média (OKLab) da pedra da moldura em ``rect`` (px QHD): o que é mais claro que o miolo."""
    x0, y0, x1, y1 = rect
    lab = oklab(a[y0:y1, x0:x1].astype(float)).reshape(-1, 3)
    return lab[lab[:, 0] > .3].mean(axis=0)


def ocupacao(caixa: str, ms_: list[Medida], larg: int = 2560, alt: int = 1440) -> float:
    """Área coberta pelos retângulos de tinta / área da caixa."""
    x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[caixa], larg, alt)
    m = np.zeros((alt, larg), bool)
    for r in (x.rect for x in ms_ if x.caixa == caixa):
        m[max(0, r.top()):r.bottom() + 1, max(0, r.left()):r.right() + 1] = True
    return float(m[y0:y1, x0:x1].mean())


def medir(dados: dict, fundo: QImage) -> tuple[list[Medida], dict]:
    img = QImage(fundo)
    ms_ = desenhar_medindo(img, dados)
    base, com = array(fundo), array(img)
    tinta = (base != com).any(axis=2)
    miolos: dict[str, np.ndarray] = {}
    caixas: dict[str, dict] = {}
    for m in ms_:
        if m.caixa not in miolos:
            miolos[m.caixa] = miolo(base, m.caixa)
        m.extra["folga"] = folgas(miolos[m.caixa], m.rect)
        if m.tipo != "texto":
            continue
        r = m.rect.adjusted(-1, -1, 1, 1)
        viz = base[r.top():r.bottom() + 1, r.left():r.right() + 1].reshape(-1, 3)
        c = contraste(hexa(m.cor), viz)
        m.extra["med"], m.extra["pior"] = float(np.median(c)), float(np.percentile(c, 5))
    for n in L.CAIXAS:
        x0, y0, x1, y1 = L.caixa_tela(L.CAIXAS[n], 2560, 1440)
        caixas[n] = {"px": (x1 - x0, y1 - y0), "tinta": float(tinta[y0:y1, x0:x1].mean()),
                     "ocupa": ocupacao(n, ms_)}
    return ms_, caixas

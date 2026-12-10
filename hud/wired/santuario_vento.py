"""O vento no quarto de sempre, na GPU (I8 do SDD ``santuario-vivo``; pedido do Pedro em 2026-12-09: "o
estandarte do gato, as folhagens e os lampiões não se mexem com o vento"). Sem Qt.

Quem balança: o **estandarte** do gato (um pano preso na barra de cima: a onda desce até a ponta), as **6
lanternas** (pêndulos presos no gancho), as folhas dos **5 vasos** (presas na boca do vaso; o vaso fica), a
copa da **sakura** e os **3 fios** que pendem da viga do piso de cima (W2).
Nada de arte nova: o passe ``vento`` da GPU (``santuario_gpu_shaders.VENTO``) desloca, linha a linha e em px
inteiros, só os px da peça (o ``mapa-vento.png``, ``MAPA``, feito uma vez da própria arte por
``hud/tools/santuario_vento_mascara.py``), e o buraco que ela deixa ao andar é tapado com o fundo do lado de
onde ela saiu (1 a 4 px). O resto do quarto não se mexe. O ``ambiente`` e o ``mapa-profundidade`` deslocados
vão para a cena e para a luz, então o vidro aceso, a sombra e a profundidade andam junto com a peça.

O vento é o da tela (``vivo_tecnica.Vento``, V6: o mesmo das pétalas e das bandeiras): em calma, um balanço
macio (cerca de 1 px na ponta); numa rajada, a peça se inclina para a direita (o vento vem da esquerda) e
balança mais, e a rajada chega antes às peças da esquerda. A chuva forte sopra mais (``forca_chuva``).

Tudo anda em ``PASSOS_S`` degraus por segundo: entre dois degraus o estado é o mesmo e a GPU não refaz nada.
Só no quarto de sempre (um cenário inteiro tem outra arte e a GPU é desligada nos temas de peças com luz).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import santuario_pecas_medidas as md
from . import santuario_pontos as sp

#: o recorte das texturas da GPU (``santuario_gpu.TEX``; repetido para este módulo não carregar o Qt)
TEX = (690 - 48, 150 - 48, 1420 + 2 * 48, 870 + 2 * 48)
PASSOS_S = 12.0  # degraus por segundo (os da luz no estilo pixel)
FOLGA = 10  # px: quanto a caixa de cada peça cresce dos lados (o máximo que a ponta anda)
TIPOS = {"pendulo": 0.0, "pano": 1.0, "planta": 2.0, "galho": 3.0}
N_MAX = 16  # o tamanho dos vetores no shader
MAPA = "mapa-vento.png"  # na pasta dos mapas do quarto
#: (2026-12-10) as flores do canto de baixo à direita, fora do recorte da GPU: a tela as pinta na CPU
#: (``santuario_vento_canto``), com a máscara própria, deste tamanho e neste lugar (px QHD)
CANTO = (2360, 990, 200, 410)
MAPA_CANTO = "mapa-vento-canto.png"


@dataclass(frozen=True)
class Balanco:
    nome: str
    #: ``pendulo`` (preso em cima), ``pano`` (preso em cima, com onda), ``planta`` (preso embaixo) ou
    #: ``galho`` (a copa da sakura: anda mais quanto mais longe do pivô, para qualquer lado)
    tipo: str
    pivo: tuple[int, int]  # px QHD: o gancho, a barra ou a boca do vaso
    caixa: tuple[int, int, int, int]  # px QHD (x, y, w, h): onde estão os px que se mexem
    comp: float  # px: do pivô até a ponta
    amp: float  # px na ponta com o vento cheio de uma rajada (em calma, ``CALMA`` disto)
    periodo: float  # s
    fase: float  # rad


#: (W2, I13) os fios que pendem da viga do piso de cima contra a abertura de baixo: a trepadeira perto da
#: mão-francesa da esquerda (a caixa começa depois da ponta dela), a trepadeira fina e o cacho de glicínia.
#: Presos na viga (y 655), balançam como o pano (a onda desce até a ponta); o buraco é o céu, como nas
#: lanternas de cima. Medidos pelo alfa do ``ambiente``
FIOS = (
    Balanco("fio-esquerda", "pano", (931, 659), (922, 660, 24, 46), 46.0, 1.8, 3.4, 0.5),
    Balanco("fio-trepadeira", "pano", (1061, 655), (1050, 656, 20, 52), 52.0, 2.0, 3.0, 1.7),
    Balanco("fio-glicinia", "pano", (1121, 655), (1108, 656, 27, 47), 46.0, 1.8, 3.7, 2.6),
)

CALMA = 0.4  # o balanço em calma, em fração da ``amp``
INCLINA = 0.7  # com a rajada cheia, o quanto a peça fica deitada (em fração da ``amp``)


def _lanterna(nome: str, i: int) -> Balanco:
    """Um pêndulo: a haste entorta do gancho até o chapéu, e do chapéu para baixo a lanterna anda inteira (em
    pixel art, inclinar o corpo em degraus quebra as barras do vidro)."""
    gx, gy = md.LANTERNA_GANCHO[nome]
    vx, vy, vw, vh = sp.LANTERNAS[nome]["vidro"]
    y1 = vy + vh + (28 if nome.startswith("cima") else 20)  # o pingente de baixo (não o poste embaixo dele)
    x0, x1 = min(vx, gx) - 14, max(vx + vw, gx) + 14
    chapeu = vy - 30  # onde a haste encontra o chapéu
    return Balanco(f"lanterna-{nome}", "pendulo", (gx, gy), (x0, gy, x1 - x0, y1 - gy), float(chapeu - gy),
                   2.2, 3.6 + 0.35 * (i % 3), 1.3 * i)


def _vaso(nome: str, i: int) -> Balanco:
    v = sp.VASOS[nome]
    fx, fy, fw, fh = v["folhas"]
    px, py = v["pe"]
    return Balanco(f"vaso-{nome}", "planta", (px, py), (fx, fy, fw, py - fy), float(py - fy),
                   3.2, 2.4 + 0.3 * (i % 3), 0.9 + 2.1 * i)


@lru_cache(maxsize=1)
def objetos() -> tuple[Balanco, ...]:
    """As peças que o vento mexe, na ordem dos vetores do shader (o id da máscara é o índice + 1)."""
    ex, ey, ew, eh = sp.ESTANDARTE_CAIXA
    # a ponta do pano passa uns px da caixa medida: sem eles, ela ficaria para trás numa linha
    pano = Balanco("estandarte", "pano", (ex + ew // 2, ey), (ex, ey, ew, eh + 16), float(eh), 6.0, 2.9, 0.4)
    # a sakura: os galhos saem do canto de cima à esquerda (sob a moldura) e a copa rosa balança
    cx, cy, cw, ch = sp.SAKURA_COPA
    caixa = (cx - 2, cy - 4, cw + 8, ch + 10)
    sakura = Balanco("sakura", "galho", (cx + 4, cy + 4), caixa, 235.0, 3.0, 3.3, 2.0)
    out = (pano, *(_lanterna(n, i) for i, n in enumerate(sp.LANTERNAS)),
           *(_vaso(n, i) for i, n in enumerate(sp.VASOS)), sakura, *FIOS)
    assert len(out) <= N_MAX
    return out


@lru_cache(maxsize=1)
def canto() -> tuple[Balanco, ...]:
    """As flores do canto de baixo à direita (fora da GPU): a planta florida com o cacho roxo, presa na
    beirada, e as flores rosa grandes de baixo. Mesmo vento, mesma conta, sem o ``x`` na fase (a CPU
    guarda o quadro de cada estado)."""
    return (
        Balanco("canto-planta", "planta", (2515, 1186), (2452, 995, 108, 191), 190.0, 2.6, 2.7, 0.7),
        Balanco("canto-flores", "planta", (2470, 1398), (2372, 1262, 188, 136), 136.0, 2.4, 3.1, 2.6),
    )


#: (W2, I13) os tufos de musgo pendurados nas molduras (fora do parallax, fora da GPU): (nome, caixa px QHD).
#: Cada um preso na linha de cima, a ponta dos fiapos anda 1–2 px. Só tufos com moldura opaca em volta (a
#: ``FOLGA`` dos lados também): o buraco é tapado com a própria moldura. A máscara é o
#: ``mapa-vento-musgo.png`` (a tela inteira, 0 = parado)
MUSGO_CAIXAS = (
    ("musgo-esq-topo", (2, 154, 109, 26)),
    ("musgo-topo-a", (637, 2, 37, 16)),
    ("musgo-topo-b", (696, 2, 144, 31)),
    ("musgo-topo-dir", (2031, 2, 75, 20)),
    ("musgo-esq-meio", (347, 235, 51, 26)),  # depois do brilho da borda da moldura de baixo (x < 347)
    ("musgo-esq-baixo", (513, 756, 27, 17)),
    ("musgo-baixo-a", (54, 986, 86, 17)),
    ("musgo-baixo-b", (49, 1295, 46, 18)),
    ("musgo-baixo-c", (279, 1303, 40, 20)),
)
MAPA_MUSGO = "mapa-vento-musgo.png"
REF = (2560, 1440)  # a tela QHD (``santuario.REF``; repetido para não carregar o Qt)


@lru_cache(maxsize=1)
def musgo() -> tuple[Balanco, ...]:
    """Os tufos de musgo das molduras: pendurados (o tipo ``pano``, a onda desce até a ponta), de leve."""
    return tuple(Balanco(nome, "pano", (x + w // 2, y), (x, y, w, h), float(h), 1.2, 2.8 + 0.25 * (i % 4),
                         0.7 * i) for i, (nome, (x, y, w, h)) in enumerate(MUSGO_CAIXAS))


# ---------------------------------------------------------------- a máscara


def ler_mascara(caminho: Path, tamanho: tuple[int, int] = TEX[2:]) -> np.ndarray | None:
    """O ``mapa-vento.png`` (cinza, no recorte ``TEX``: o índice + 1 da peça dona de cada px, 0 = parado),
    feito por ``hud/tools/santuario_vento_mascara.py``. ``None`` se faltar ou não for do tamanho."""
    try:
        from PySide6.QtGui import QImage
    except ImportError:  # pragma: no cover - o HUD sempre tem o Qt
        return None
    img = QImage(str(caminho)).convertToFormat(QImage.Format.Format_Grayscale8)
    if img.isNull() or (img.width(), img.height()) != tuple(tamanho):
        return None
    linhas = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return linhas[:, : img.width()].copy()


# ---------------------------------------------------------------- o estado de um quadro


def degrau(t: float) -> float:
    """O tempo no degrau do vento (``PASSOS_S`` por segundo)."""
    return math.floor(t * PASSOS_S) / PASSOS_S


def uniformes(objs: tuple[Balanco, ...]) -> dict[str, tuple[float, float, float, float] | float]:
    """O que não muda entre quadros: a caixa (com a folga) e o pivô, em px do recorte ``TEX``."""
    vals: dict = {"n": float(len(objs))}
    for k, o in enumerate(objs):
        x, y, w, h = o.caixa
        x, y = x - TEX[0], y - TEX[1]
        vals[f"vbox[{k}]"] = (float(x - FOLGA), float(y), float(x + w + FOLGA), float(y + h))
        vals[f"vpiv[{k}]"] = (float(o.pivo[0] - TEX[0]), float(o.pivo[1] - TEX[1]), TIPOS[o.tipo], o.comp)
    return vals


def estado(objs: tuple[Balanco, ...], vento, mono: float, forca_chuva: float = 0.0) -> tuple:
    """Um ``vmov`` por peça (inclinação, balanço, fase, 0), em px na ponta e rad, já no degrau. ``vento``: o
    ``vivo_tecnica.Vento`` da tela (ou ``None``: só a calma)."""
    t = degrau(mono)
    extra = 1.0 + 0.6 * min(1.0, max(0.0, forca_chuva))
    if vento is not None:
        garantir = getattr(vento, "_garantir", None)
        if garantir is not None:
            garantir(t)
    out = []
    for o in objs:
        atraso = max(0.0, (o.pivo[0] - 800) / 1400.0)  # o vento vem da esquerda
        raj = 0.0 if vento is None else max(0.0, vento.forca(t - atraso) - 1.0)
        inclina = o.amp * INCLINA * min(1.0, raj * extra)
        balanca = o.amp * min(1.0, (CALMA + (1 - CALMA) * raj) * extra)
        fase = (2 * math.pi * (t % o.periodo) / o.periodo + o.fase) % (2 * math.pi)
        out.append((round(inclina, 2), round(balanca, 2), round(fase, 3), 0.0))
    return tuple(out)


def deslocamento(o: Balanco, mov: tuple[float, float, float, float], x: float, y: float) -> int:
    """O mesmo cálculo do shader (para testes e prévias): px que o ponto (x, y) QHD anda para a direita."""
    inclina, balanca, fase, _ = mov
    px, py = o.pivo
    if o.tipo == "galho":
        s = min(1.0, max(0.0, math.hypot(x - px, y - py) / o.comp))
        v = s ** 1.5 * (inclina + balanca * math.sin(fase + (x - TEX[0]) * 0.03 - 1.2 * s))
    elif o.tipo == "planta":
        s = min(1.0, max(0.0, (py - y) / o.comp))
        v = s ** 1.6 * (inclina + balanca * math.sin(fase + (x - TEX[0]) * 0.045 - 1.5 * s))
    elif o.tipo == "pano":
        s = min(1.0, max(0.0, (y - py) / o.comp))
        v = s ** 1.3 * (inclina + balanca * math.sin(fase - 3.0 * s))
    else:
        s = min(1.0, max(0.0, (y - py) / o.comp))
        v = s * (inclina + balanca * math.sin(fase))
    return math.floor(v + 0.5)

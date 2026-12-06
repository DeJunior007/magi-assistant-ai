"""O rastro SANDEVISTAN da Condessa (2026-12-06): cópias dela pelo caminho, cada uma chapada numa cor só.

Só vale com a roupa do Cyberpunk ativa (``ativo``: o acessório ``cyberpunk`` e um visual vestido), como o
teletransporte por areia: itens e efeitos de um jogo só valem com ele ativo. Decisões do Pedro (2026-12-06):

- **Estilo B** (a cor gira): verde, ciano, roxo, magenta, vermelho; cada cópia fica com o matiz da hora
  em que nasceu (``matiz``).
- **Sorteado** nas idas comuns: ``sortear`` dá ``CHANCE`` (1 em 4) às idas de pelo menos ``MIN_CICLOS``
  ciclo do andar; quando sai, ela anda ``ACELERA``× mais rápido, com o rastro e o tcham na partida. Nas
  outras idas, nada.
- **Rajada** nas idas longas do mesmo piso em Night City: sempre (sem sorteio), no lugar da areia, com as
  mesmas cores. A areia fica só na troca de piso. (A troca é do ator; aqui só o rastro.)
- O neon do netrunner usa o mesmo ``Rastro`` (``ESTILO_NEON``: ciano fixo, poucas cópias).

Pixel art, sem borrão:

- cada cópia é o quadro que ela mostrou, reduzido a 4 TONS (``indices``): linha (o contorno de fora e os
  traços escuros de dentro viram o tom MAIS CLARO), luz, base e sombra; mais o transparente;
- desbotar = pontilhado ordenado (Bayer 4×4, 16 níveis), embutido no índice: ``tom + 5 × nível Bayer``.
  A cor e o desbote de uma cópia são só a tabela de cores (``tabela``, 80 entradas) de uma QImage Indexed8;
- as cópias ficam paradas onde nasceram, atrás dela; a mais nova por cima das mais velhas;
- ao desligar, somem da mais velha para a mais nova (``SOME_MS`` entre elas, ``SOME_DUR`` cada).

Memória: um mapa Indexed8 por quadro distinto (``Mapas``, LRU de ``MAX_MAPAS``; 158×260 ≈ 41,6 KB),
calculado uma vez; a cópia viva é só (chave, x, y, espelho, nascimento, matiz). Custo medido (offscreen,
k=2): ~0,9 ms para o mapa de um quadro (1× por quadro) e ~2,3 ms por repintura com 12 cópias.
"""
from __future__ import annotations

import colorsys
import random
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter

TRANSP, LINHA, LUZ, BASE, SOMBRA = 0, 1, 2, 3, 4
N_TONS = 5
N_NIVEIS = 16
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.uint8)

#: o sorteio nas idas comuns: 1 em cada 4 idas válidas (de pelo menos MIN_CICLOS ciclo do andar)
CHANCE = 0.25
MIN_CICLOS = 1.0
#: quando o Sandevistan está ligado (sorteado ou na rajada), ela anda ACELERA× mais rápido
ACELERA = 2.0
#: ao desligar: o intervalo entre uma cópia e a seguinte começar a sumir, e quanto cada uma leva
SOME_MS, SOME_DUR = 45.0, 160.0
#: o cache de mapas (Indexed8): 64 × 41,6 KB ≈ 2,7 MB no máximo
MAX_MAPAS = 64
#: limiares do mapa de tons (brilho 0..1): traço escuro de dentro, sombra, base
TRACO_MAX, TRACO_CONTRASTE, SOMBRA_MAX, BASE_MAX = 0.24, 0.10, 0.30, 0.58

ACESSORIOS = frozenset({"cyberpunk"})


def ativo(acessorio: str | None, visual) -> bool:
    """Só com a roupa do Cyberpunk vestida (o acessório do jogo e um visual ativo)."""
    return acessorio in ACESSORIOS and visual is not None


@dataclass(frozen=True)
class Estilo:
    nome: str
    vida: int                      # quantas cópias ficam
    some: int                      # as ``some`` mais velhas desbotando (pontilhado)
    matizes: tuple                 # um matiz (fixo) ou a volta que ele dá
    volta_ms: float = 1900.0       # o tempo de uma volta dos matizes
    tcham: bool = True             # o clarão do contorno ao ligar


#: o Sandevistan (sorteado e rajada): o estilo B aprovado; 12 cópias (entre 10 e 14: ~2,3 ms/repintura, k=2)
ESTILO = Estilo("sandevistan", vida=12, some=3, matizes=(160.0, 200.0, 270.0, 320.0, 352.0), volta_ms=1900.0)
#: o neon do netrunner (deitar/levantar): ciano fixo, 2 cópias, sem tcham
ESTILO_NEON = Estilo("neon", vida=2, some=1, matizes=(186.0,), tcham=False)


def sortear(distancia_px: float, ciclo_px: float, rng: random.Random | None = None,
            chance: float = CHANCE) -> bool:
    """Liga o Sandevistan nesta ida? Só nas de pelo menos ``MIN_CICLOS`` ciclo (``ciclo_px`` na mesma
    unidade da distância), com a chance ``chance``."""
    if ciclo_px <= 0 or abs(distancia_px) < MIN_CICLOS * ciclo_px:
        return False
    return (rng or random).random() < chance


# ------------------------------------------------------------------ cores


def matiz(est: Estilo, t_ms: float) -> float:
    """O matiz (graus) de uma cópia nascida em ``t_ms``: gira pela lista ``matizes`` numa volta de
    ``volta_ms``."""
    m = est.matizes
    if len(m) == 1:
        return float(m[0])
    u = (t_ms % est.volta_ms) / est.volta_ms * (len(m) - 1)
    i = int(u)
    f = u - i
    a, b = m[i], m[min(i + 1, len(m) - 1)]
    d = ((b - a + 180) % 360) - 180
    return (a + d * f) % 360


def paleta(h: float) -> tuple[tuple[int, int, int], ...]:
    """A rampa de um matiz ``h``: (linha, luz, base, sombra). A linha é quase branca puxada para o matiz."""
    def hsv(s, v):
        r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
        return round(r * 255), round(g * 255), round(b * 255)
    return hsv(0.22, 1.0), hsv(0.55, 0.98), hsv(0.85, 0.80), hsv(0.92, 0.46)


@lru_cache(maxsize=2048)
def tabela(h_graus: int, nivel: int) -> tuple[int, ...]:
    """A tabela de cores (QRgb ARGB, 80 entradas) de uma cópia de matiz ``h_graus`` e desbote ``nivel``
    (0 = inteira, 16 = sumiu): a entrada ``tom + 5·b`` é transparente quando o nível Bayer ``b`` <
    ``nivel``."""
    p = paleta(h_graus)
    out = [0] * (N_TONS * N_NIVEIS)
    for b in range(max(0, nivel), N_NIVEIS):
        for tom in (LINHA, LUZ, BASE, SOMBRA):
            r, g, bl = p[tom - 1]
            out[tom + N_TONS * b] = 0xFF000000 | r << 16 | g << 8 | bl
    return tuple(out)


# ------------------------------------------------------------------ o mapa de tons


def _luma(a: np.ndarray) -> np.ndarray:
    return (0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]) / 255.0


def _soma3(m: np.ndarray) -> np.ndarray:
    p = np.pad(m, 1)
    h, w = m.shape
    return sum(p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] for dy in (-1, 0, 1) for dx in (-1, 0, 1))


def indices(a: np.ndarray) -> np.ndarray:
    """O mapa (uint8, 0..79) de um quadro RGBA (não premultiplicado): ``tom + 5 × nível Bayer``; 0 =
    transparente."""
    al = a[..., 3] > 0
    L = _luma(a.astype(np.float32))
    media = _soma3(np.where(al, L, 0.0)) / np.maximum(_soma3(al.astype(np.float32)), 1.0)
    vizinhos = np.pad(al, 1)
    h, w = al.shape
    dentro = (vizinhos[:-2, 1:-1] & vizinhos[2:, 1:-1] & vizinhos[1:-1, :-2] & vizinhos[1:-1, 2:])
    borda = al & ~dentro
    traco = al & (L < TRACO_MAX) & (L < media - TRACO_CONTRASTE)
    t = np.where(L < SOMBRA_MAX, SOMBRA, np.where(L < BASE_MAX, BASE, LUZ)).astype(np.uint8)
    t[traco | borda] = LINHA
    b = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    return np.where(al, t + N_TONS * b, 0).astype(np.uint8)


def rgba(img: QImage) -> np.ndarray:
    """A QImage como RGBA uint8 (não premultiplicado), cópia."""
    im = img.convertToFormat(QImage.Format.Format_RGBA8888)
    n = im.sizeInBytes()
    a = np.frombuffer(im.constBits(), np.uint8, count=n).reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def indexada(m: np.ndarray) -> QImage:
    """O mapa como QImage Indexed8 (dona dos próprios bytes); a tabela entra na hora de pintar."""
    h, w = m.shape
    im = QImage(np.ascontiguousarray(m).tobytes(), w, h, w, QImage.Format.Format_Indexed8).copy()
    im.setColorTable(list(tabela(0, 0)))
    return im


class Mapas:
    """O cache dos mapas Indexed8, por chave do quadro (o índice na folha montada + o visual). LRU de
    ``limite``."""

    def __init__(self, limite: int = MAX_MAPAS) -> None:
        self.limite = limite
        self._d: OrderedDict[object, QImage] = OrderedDict()
        self.calculados = 0

    def pegar(self, chave, fonte: Callable[[], QImage | np.ndarray], espelho: bool = False) -> QImage:
        """O mapa de ``chave`` (espelhado na horizontal com ``espelho``: guardado à parte, sem espelhar a cada
        pintura); ``fonte()`` só é chamada na primeira vez."""
        k = (chave, espelho)
        im = self._d.get(k)
        if im is not None:
            self._d.move_to_end(k)
            return im
        src = fonte()
        a = rgba(src) if isinstance(src, QImage) else src
        m = indices(a)
        im = indexada(m[:, ::-1] if espelho else m)
        self.calculados += 1
        self._d[k] = im
        while len(self._d) > self.limite:
            self._d.popitem(last=False)
        return im

    def ja(self, chave, espelho: bool = False) -> QImage | None:
        return self._d.get((chave, espelho))

    def limpar(self) -> None:
        self._d.clear()

    def __len__(self) -> int:
        return len(self._d)

    @property
    def bytes(self) -> int:
        return sum(im.sizeInBytes() for im in self._d.values())


# ------------------------------------------------------------------ o rastro


@dataclass
class Copia:
    chave: object
    x: float           # canto do quadro, nas coordenadas de quem chama (base ou dispositivo; o ator decide)
    y: float
    espelho: bool
    nasceu: float      # ms
    h: int             # matiz, graus inteiros


@dataclass
class Rastro:
    """As cópias vivas de uma ida. ``semear`` a cada quadro novo dela (andando); ``desligar`` ao parar."""

    est: Estilo = ESTILO
    mapas: Mapas = field(default_factory=Mapas)
    copias: list[Copia] = field(default_factory=list)
    ligou: float | None = None
    desligou: float | None = None

    def semear(self, t_ms: float, chave, fonte: Callable[[], QImage | np.ndarray], x: float, y: float,
               espelho: bool = False) -> None:
        if self.desligou is not None:
            return
        if self.ligou is None:
            self.ligou = t_ms
        self.mapas.pegar(chave, fonte, espelho)
        self.copias.append(Copia(chave, x, y, espelho, t_ms, round(matiz(self.est, t_ms)) % 360))
        excesso = len(self.copias) - self.est.vida
        if excesso > 0:
            del self.copias[:excesso]

    def desligar(self, t_ms: float) -> None:
        if self.desligou is None:
            self.desligou = t_ms

    def nivel(self, j: int, t_ms: float) -> int:
        """O desbote (0..16) da cópia ``j`` (0 = a mais velha) em ``t_ms``."""
        n = len(self.copias)
        idade = n - 1 - j                                  # 0 = a mais nova
        resto = self.est.vida - 1 - idade
        nv = 0
        if resto < self.est.some:
            nv = int(N_NIVEIS * (self.est.some - resto) / (self.est.some + 1))
        if self.desligou is not None:
            dt = t_ms - self.desligou - j * SOME_MS
            nv = max(nv, int(min(N_NIVEIS, max(0.0, dt / SOME_DUR * N_NIVEIS))))
        return nv

    def visiveis(self, t_ms: float) -> list[tuple[Copia, int]]:
        """[(cópia, nível)] da mais velha para a mais nova, sem as que já sumiram."""
        out = []
        for j, c in enumerate(self.copias):
            nv = self.nivel(j, t_ms)
            if nv < N_NIVEIS:
                out.append((c, nv))
        return out

    def acabou(self, t_ms: float) -> bool:
        """Desligado e sem cópia visível (o ator pode jogar o rastro fora)."""
        return self.desligou is not None and not self.visiveis(t_ms)

    def tcham(self, t_ms: float, passo_ms: float = 40.0) -> int:
        """A fase do clarão ao ligar: 1 = ela inteira no tom de linha, 2 e 3 = o anel de 1 e 2 px, 0 =
        nada."""
        if not self.est.tcham or self.ligou is None:
            return 0
        k = int((t_ms - self.ligou) // passo_ms)
        return k + 1 if 0 <= k < 3 else 0

    def pintar(self, p: QPainter, t_ms: float, rect: Callable[[Copia, QImage], QRect]) -> None:
        """Pinta as cópias com ``p`` (antes do corpo dela). ``rect(cópia, imagem)`` dá o retângulo de
        destino (já na escala inteira k). Uma cópia cujo mapa saiu do cache (LRU) não é pintada."""
        for c, nv in self.visiveis(t_ms):
            im = self.mapas.ja(c.chave, c.espelho)
            if im is None:
                continue
            im.setColorTable(list(tabela(c.h, nv)))
            p.drawImage(rect(c, im), im)


def clarao(a: np.ndarray, h: float, fase: int) -> np.ndarray:
    """O tcham em RGBA: fase 1 = a silhueta inteira no tom de linha; 2/3 = o anel de 1/2 px em volta."""
    al = a[..., 3] > 0
    out = np.zeros_like(a)
    cor = (*paleta(h)[0], 255)
    if fase == 1:
        out[al] = cor
        return out
    d = al.copy()
    for _ in range(1 if fase == 2 else 2):
        p = np.pad(d, 1)
        d = d | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    out[d & ~al] = cor
    return out


__all__ = ["ACELERA", "CHANCE", "ESTILO", "ESTILO_NEON", "MIN_CICLOS", "Mapas", "Rastro", "ativo", "clarao",
           "indices", "matiz", "paleta", "sortear", "tabela"]

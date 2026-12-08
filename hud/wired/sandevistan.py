"""O rastro SANDEVISTAN da Condessa (2026-12-06): cópias dela pelo caminho, cada uma chapada numa cor só.

Só vale com a roupa do Cyberpunk ativa (``ativo``: o acessório ``cyberpunk`` e um visual vestido), como o
teletransporte por areia: itens e efeitos de um jogo só valem com ele ativo. Decisões do Pedro (2026-12-06):

- **F2a** (2026-12-06 noite, ``ESTILO``): 20 cópias quase coladas (uma a cada ``passo_px`` = 7 px de caminho),
  em **degradê** pela idade: da mais velha à mais nova o matiz vai do ciano ao rosa-choque (``gradiente``) e o
  brilho de 0,70 a 1,0, sem degrau; contorno de luz (a linha quase branca, ``linha_forte``) e o anel de 1 px
  por fora da silhueta (``anel``: no tom de linha; nas ``n_novas`` mais novas, aceso no tom de luz); o clarão
  forte ao ligar (``clarao_forte``). As cores de cada (idade, desbote) ficam em cache (``tabela_copia``): por
  repintura com 20 cópias, ~1,3 ms em 2560×1440 (k=1) e ~5 ms em 4K (k=2; Qt offscreen, load ~4). O estilo
  B de antes (a cor gira com o relógio, ``matiz``) continua para quem não tem ``gradiente``.
- **Sorteado** nas idas comuns: ``sortear`` dá ``CHANCE`` (1 em 4) às idas de pelo menos ``MIN_CICLOS``
  ciclo do andar; quando sai, ela anda ``Estilo.acelera``× mais rápido (3× na F2a), com o rastro e o tcham
  na partida. Nas outras idas, nada.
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
k=2): ~0,9 ms para o mapa de um quadro (1× por quadro) e ~2,3 ms por repintura com 12 cópias; na F2a (20
cópias, mapa de 6 tons, tabelas em cache) ~5 ms com k=2 e ~1,3 ms com k=1.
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
#: (F2a) o 6.º tom, o anel de 1 px por fora da silhueta; com ele o mapa tem 6 tons (96 entradas na tabela)
ANEL = 5
N_TONS_ANEL = 6
N_NIVEIS = 16
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.uint8)

#: o sorteio nas idas comuns: 1 em cada 4 idas válidas (de pelo menos MIN_CICLOS ciclo do andar)
CHANCE = 0.25
MIN_CICLOS = 1.0
#: quando o Sandevistan está ligado (sorteado ou na rajada), ela anda ACELERA× mais rápido (o da F2a)
ACELERA = 3.0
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
    acelera: float = ACELERA       # quanto mais rápido ela anda com ele ligado
    passo_px: int = 0              # cópias do meio do passo a cada ``passo_px`` px do sprite (0 = sem)
    gradiente: tuple | None = None  # matizes da mais velha à mais nova: a cor sai da IDADE da cópia, contínua
    brilho: tuple = (1.0, 1.0)     # o brilho (luz, base, sombra) da mais velha e da mais nova
    linha_forte: bool = False      # a linha quase branca (saturação 0,10)
    anel: bool = False             # o anel de 1 px por fora (mapa de 6 tons)
    n_novas: int = 0               # as mais novas com o anel aceso (tom de luz)
    clarao_forte: bool = False     # o clarão ao ligar: branca, no tom de linha com anel, só o anel pontilhado


#: o estilo B (2026-12-06 tarde): a cor gira com o relógio; 12 cópias, uma por quadro, 2×
ESTILO_B = Estilo("sandevistan-b", vida=12, some=3, matizes=(160.0, 200.0, 270.0, 320.0, 352.0),
                  volta_ms=1900.0, acelera=2.0)
#: o Sandevistan (sorteado e rajada): a F2a do Pedro (2026-12-06 noite)
ESTILO = Estilo("sandevistan", vida=20, some=5, matizes=(186.0, 215.0, 290.0, 318.0, 330.0), volta_ms=1600.0,
                acelera=3.0, passo_px=7, gradiente=(186.0, 215.0, 290.0, 318.0, 330.0), brilho=(0.70, 1.0),
                linha_forte=True, anel=True, n_novas=3, clarao_forte=True)
#: o neon do netrunner (deitar/levantar): ciano fixo, 2 cópias, sem tcham
ESTILO_NEON = Estilo("neon", vida=2, some=1, matizes=(186.0,), tcham=False, acelera=1.0)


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


def paleta(h: float, linha_forte: bool = False, brilho: float = 1.0) -> tuple[tuple[int, int, int], ...]:
    """A rampa de um matiz ``h``: (linha, luz, base, sombra). A linha é quase branca puxada para o matiz
    (``linha_forte``: mais branca ainda); ``brilho`` < 1 escurece luz, base e sombra (a linha fica)."""
    def hsv(s, v):
        r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s, v)
        return round(r * 255), round(g * 255), round(b * 255)
    out = [hsv(0.10 if linha_forte else 0.22, 1.0), hsv(0.55, 0.98), hsv(0.85, 0.80), hsv(0.92, 0.46)]
    if brilho != 1.0:
        out[1:] = [tuple(min(255, int(c * brilho)) for c in cor) for cor in out[1:]]
    return tuple(out)


def interp_matiz(paradas: tuple, f: float) -> float:
    """O matiz contínuo ao longo de ``paradas`` (graus), ``f`` de 0 a 1, pelo caminho curto entre vizinhas."""
    if len(paradas) == 1:
        return float(paradas[0]) % 360
    u = min(max(f, 0.0), 1.0) * (len(paradas) - 1)
    i = min(int(u), len(paradas) - 2)
    a, b = paradas[i], paradas[i + 1]
    d = ((b - a + 180) % 360) - 180
    return (a + d * (u - i)) % 360


def cor_da_idade(est: Estilo, idade: int) -> tuple[float, float]:
    """(matiz, brilho) da cópia de ``idade`` (0 = a mais nova) num estilo com ``gradiente``."""
    f = 1.0 - min(idade, est.vida - 1) / max(1, est.vida - 1)
    b0, b1 = est.brilho
    return interp_matiz(est.gradiente, f), b0 + (b1 - b0) * f


@lru_cache(maxsize=1024)
def tabela_copia(est: Estilo, idade: int, nivel: int) -> tuple[int, ...]:
    """(F2a) A tabela de cores (QRgb ARGB) da cópia de ``idade`` com o desbote ``nivel``, em cache: a cor sai
    da idade (``cor_da_idade``), o anel (mapa de 6 tons) no tom de linha ou, nas ``n_novas``, no de luz."""
    h, br = cor_da_idade(est, idade) if est.gradiente else (est.matizes[0], 1.0)
    p = paleta(h, est.linha_forte, br)
    nt = N_TONS_ANEL if est.anel else N_TONS
    cores = {LINHA: p[0], LUZ: p[1], BASE: p[2], SOMBRA: p[3]}
    if est.anel:
        cores[ANEL] = p[1] if idade < est.n_novas else p[0]
    out = [0] * (nt * N_NIVEIS)
    for b in range(max(0, nivel), N_NIVEIS):
        for tom, (r, g, bl) in cores.items():
            out[tom + nt * b] = 0xFF000000 | r << 16 | g << 8 | bl
    return tuple(out)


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


def _cresce(m: np.ndarray, n: int = 1) -> np.ndarray:
    """A máscara crescida ``n`` px em cruz (sem dar a volta na borda)."""
    for _ in range(n):
        p = np.pad(m, 1)
        m = m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return m


def indices(a: np.ndarray, anel: bool = False) -> np.ndarray:
    """O mapa (uint8) de um quadro RGBA (não premultiplicado): ``tom + 5 × nível Bayer`` (0..79); 0 =
    transparente. Com ``anel``, 6 tons (``tom + 6 × nível``, 0..95) e o ``ANEL`` de 1 px por fora."""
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
    if not anel:
        return np.where(al, t + N_TONS * b, 0).astype(np.uint8)
    anel_m = _cresce(al) & ~al
    t[anel_m] = ANEL
    return np.where(al | anel_m, t + N_TONS_ANEL * b, 0).astype(np.uint8)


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

    def pegar(self, chave, fonte: Callable[[], QImage | np.ndarray], espelho: bool = False,
              anel: bool = False) -> QImage:
        """O mapa de ``chave`` (espelhado na horizontal com ``espelho``: guardado à parte, sem espelhar a cada
        pintura; com ``anel``, o de 6 tons); ``fonte()`` só é chamada na primeira vez."""
        k = (chave, espelho) if not anel else (chave, espelho, True)
        im = self._d.get(k)
        if im is not None:
            self._d.move_to_end(k)
            return im
        src = fonte()
        a = rgba(src) if isinstance(src, QImage) else src
        m = indices(a, anel)
        im = indexada(m[:, ::-1] if espelho else m)
        self.calculados += 1
        self._d[k] = im
        while len(self._d) > self.limite:
            self._d.popitem(last=False)
        return im

    def ja(self, chave, espelho: bool = False, anel: bool = False) -> QImage | None:
        return self._d.get((chave, espelho) if not anel else (chave, espelho, True))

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
        self.mapas.pegar(chave, fonte, espelho, self.est.anel)
        self.copias.append(Copia(chave, x, y, espelho, t_ms, round(matiz(self.est, t_ms)) % 360))
        excesso = len(self.copias) - self.est.vida
        if excesso > 0:
            del self.copias[:excesso]

    def semear_caminho(self, t_ms: float, antes: tuple, agora: tuple, dist_px: float,
                       espelho: bool = False) -> None:
        """Um quadro novo dela andando: semeia o quadro que saiu (``antes`` = (chave, fonte, x, y)) onde ele
        estava e, com ``passo_px``, as cópias do meio do passo (o quadro de ``agora``, entre o lugar velho e o
        novo) a cada ~``passo_px`` dos ``dist_px`` (px do sprite) andados: 13 px dão 2 cópias a 6,5 px."""
        ch0, f0, x0, y0 = antes
        ch1, f1, x1, y1 = agora
        self.semear(t_ms, ch0, f0, x0, y0, espelho)
        n = round(abs(dist_px) / self.est.passo_px) if self.est.passo_px else 0
        for j in range(1, n):
            u = j / n
            self.semear(t_ms, ch1, f1, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, espelho)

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

    def cor(self, t_ms: float) -> float:
        """O matiz do clarão e da cópia mais nova (no degradê, a ponta dele)."""
        if self.est.gradiente:
            return float(self.est.gradiente[-1])
        return matiz(self.est, self.ligou if self.ligou is not None else t_ms)

    def pintar(self, p: QPainter, t_ms: float, rect: Callable[[Copia, QImage], QRect]) -> None:
        """Pinta as cópias com ``p`` (antes do corpo dela). ``rect(cópia, imagem)`` dá o retângulo de
        destino (já na escala inteira k). Uma cópia cujo mapa saiu do cache (LRU) não é pintada."""
        e = self.est
        n = len(self.copias)
        for j, c in enumerate(self.copias):
            nv = self.nivel(j, t_ms)
            if nv >= N_NIVEIS:
                continue
            im = self.mapas.ja(c.chave, c.espelho, e.anel)
            if im is None:
                continue
            cores = tabela_copia(e, n - 1 - j, nv) if (e.gradiente or e.anel) else tabela(c.h, nv)
            im.setColorTable(list(cores))
            p.drawImage(rect(c, im), im)


def clarao(a: np.ndarray, h: float, fase: int, forte: bool = False) -> np.ndarray:
    """O tcham em RGBA: fase 1 = a silhueta inteira no tom de linha; 2/3 = o anel de 1/2 px em volta.
    ``forte`` (F2a): 1 = ela inteira branca + o anel de 1 px; 2 = no tom de linha + o anel de 2 px; 3 = só o
    anel de 3 px, pontilhado (o corpo dela aparece por baixo)."""
    al = a[..., 3] > 0
    out = np.zeros_like(a)
    cor = (*paleta(h, forte)[0], 255)
    if forte:
        if fase in (1, 2):
            out[al] = (255, 255, 255, 255) if fase == 1 else cor
            out[_cresce(al, fase) & ~al] = cor
        elif fase == 3:
            m = _cresce(al, 3) & ~al
            yy, xx = np.indices(m.shape)
            out[m & ((yy + xx) % 2 == 0)] = cor
        return out
    if fase == 1:
        out[al] = cor
        return out
    d = al.copy()
    for _ in range(1 if fase == 2 else 2):
        p = np.pad(d, 1)
        d = d | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    out[d & ~al] = cor
    return out


__all__ = ["ACELERA", "ANEL", "CHANCE", "ESTILO", "ESTILO_B", "ESTILO_NEON", "MIN_CICLOS", "Mapas", "Rastro",
           "ativo", "clarao", "cor_da_idade", "indices", "interp_matiz", "matiz", "paleta", "sortear",
           "tabela", "tabela_copia"]

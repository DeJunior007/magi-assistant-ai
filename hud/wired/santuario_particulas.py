"""Pétalas da sakura e vagalumes no santuário (P1 e P2 do SDD ``specs/santuario-vivo``: I9, I10, design §7
e §8).

Vagalumes (P2, I10): até 4, cada um na sua zona (``ZONAS_VAGALUME``: os vasos de baixo, o guarda-corpo de
baixo sobre a cidade e a varanda de cima perto da sakura), o ``cenario_particulas.Vagalume`` do palco antigo
em px QHD: núcleo de 1 "pixel" (``PX_VAGALUME`` = 3 px QHD) e halo em losango de 2 degraus somado à luz,
flutuando devagar e acendendo e apagando em degraus. Só à noite e de madrugada (``noite(sky)`` pelo
``sky.lights``, cada um com o seu limiar: ao amanhecer apagam um a um); no máximo 3 à vista juntos. Têm
simulação própria (``Vagalumes``, com um ``rng`` tirado do das pétalas sem consumi-lo) e as mesmas máscaras;
de dia não repintam e o prazo é ``ESPERA_DIA``.

Nascem na copa rosa do canto de cima à esquerda (``santuario_pontos.SAKURA_COPA``, só onde a arte é rosa e
não há moldura por cima) e caem com zigue-zague e giro, levadas para a direita pelo vento da tela
(``vivo_tecnica.Vento``: um só por tela, V6); numa rajada caem mais. Algumas pousam deitadas no corrimão de
cima (y ≈ 440, na frente da abertura do céu) ou no chão de baixo (y 925–1005, x da abertura de baixo, fora
das vagas ocupadas: os itens do piso, ela e os pets parados, lidos da geometria e do ator em tempo de
execução, ``specs/santuario/VAGAS.md``), ficam um pouco e somem em 3 degraus. As outras passam na frente
dela e somem atrás das molduras ou do balão.

Sem grade de célula: a pétala anda em px QHD inteiros (o canto do desenho preso ao "pixel" dela, 3 px QHD
na grande e 2 na pequena), com os 4 desenhos do giro do palco antigo (``cenario_particulas.PETALA``) e as
cores amostradas da copa na arte (``CORES``). À noite levam um véu leve (``tom`` pelo ``sky.lights``).

Plano do ambiente (V0): as posições e os ``rects()`` estão no plano do ambiente; a tela translada pelo
deslocamento. Só as molduras ficam paradas, por isso a máscara delas (``molduras.webp``, α ≥ 230,
calculada uma vez) é consultada com o deslocamento de agora: um "pixel" de pétala que caia sobre a moldura,
fora do ``QUARTO`` ou sob o balão não é desenhado nem entra no retângulo, e a pétala inteira escondida some.

Custo: passos fixos de 0,1 s (``vivo_tecnica.faixa_passos``; igual para o mesmo ``rng``). Cada pétala
possível é um elemento do palco (``Vaga``): só a que mudou de lugar, desenho ou degrau repinta, num
retângulo que cobre o antes e o depois. Sem pétala viva (e fora de rajada) o prazo é o próximo nascimento
e nada repinta.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from . import cache_disco, santuario, vivo_tecnica
from . import cenario_particulas as _cp
from . import santuario_pontos as SP
from .cenario_particulas import DEITADA, PETALA, PETALA_PEQ, tom

FPS = vivo_tecnica.FPS
PASSO = vivo_tecnica.PASSO
MAX_ATRASO = vivo_tecnica.MAX_ATRASO
AQUECER_S = 18.0  # na 1ª vez simula esse tanto: a tela já começa com pétalas no ar
K = SP.BASE_K  # base 1920 por px QHD

PX = {False: 3, True: 2}  # o "pixel" da pétala em px QHD: grande, pequena
# (F0, 2026-12-10) metade das pétalas (o Pedro escolheu, prévia aprovacao/custo/02): eram até 6 (9 na
# rajada), a cada 2,5–5 s; 55 → 37 repinturas parciais/s
MAX_PETALAS = 5
CALMO = (3, 4.0, 8.0)  # (máximo vivas, intervalo mínimo e máximo entre nascimentos em s)
RAJADA = (5, 1.0, 2.0)
LIMIAR_RAJADA = 0.25  # ``Vento.forca − 1`` acima disso é rajada (e ao entrar nela nascem 2)

# H brilho, L claro, M médio, D escuro: medianas dos rosas da copa (``ambiente.webp`` em SAKURA_COPA,
# faixas de luminância 97–100, 85–95, 65–80 e 45–60 %)
CORES = {"H": "#f869bb", "L": "#eb54b1", "M": "#be2e9b", "D": "#991b8b"}
VEU = "#15114f"
VEU_TOM = (0.0, 0.08, 0.16, 0.24)  # dia … noite (leve: o ambiente ainda não é graduado por hora)
ALFA = {1: 90, 2: 175, 3: 255}  # nascer e sumir em degraus

ALFA_MOLDURA = 230  # pixel da moldura com α ≥ isso esconde a pétala
FOLGA_BALAO = 4  # px QHD em volta do balão (a sombra)
CORRIMAO = (SP.ABERTURA_CIMA[0], SP.ABERTURA_CIMA[0] + SP.ABERTURA_CIMA[2], 440)  # x0, x1, y
CHAO_X = (SP.ABERTURA_BAIXO[0], SP.ABERTURA_BAIXO[0] + SP.ABERTURA_BAIXO[2])
CHAO_Y = (932.0, 1000.0)  # onde ela pousa no chão de baixo (visível de 925 a 1005; a "profundidade")
SORTE_CORRIMAO = 0.3  # sorte < isso: pousa no corrimão de cima
SORTE_CHAO = 0.7  # senão, sorte < isso: pousa no chão (se a vaga estiver livre)
QUARTO = (700, 170, 2100, 1030)  # o recorte da cena (``tela_santuario.QUARTO``) em px QHD


# ---------------------------------------------------------------- máscaras (uma vez)


def _alfa(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    # cópia enquanto ``img`` vive: a vista sobre ``constBits`` não segura a imagem, e lida depois do return
    # trazia lixo do alocador nos primeiros pixels (a máscara mudava de uma abertura para outra)
    return a[:, :img.width()].copy()


@lru_cache(maxsize=1)
def mascara_molduras() -> np.ndarray | None:
    """``True`` onde a moldura é opaca (α ≥ ``ALFA_MOLDURA``), em px QHD; ``None`` sem a camada (no
    ``cache_disco``, em bits: ler a camada QHD custava ~50 ms na abertura)."""
    k = cache_disco.chave("mascara_molduras", SP.QHD, ALFA_MOLDURA, str(santuario.MOLDURAS_PATH))
    assin = cache_disco.assinatura((santuario.MOLDURAS_PATH,))
    salvo = cache_disco.ler("particulas", k, assin)
    if salvo is not None:
        if salvo == ():
            return None
        h, w, bits = salvo
        return np.unpackbits(cache_disco.np_de_simples(bits), count=h * w).reshape(h, w).astype(bool)
    m = _mascara_molduras()
    gravar = () if m is None else (*m.shape, cache_disco.np_para_simples(np.packbits(m)))
    cache_disco.gravar("particulas", k, assin, gravar)
    return m


def _mascara_molduras() -> np.ndarray | None:
    img = QImage(str(santuario.MOLDURAS_PATH))
    if img.isNull():
        return None
    if (img.width(), img.height()) != SP.QHD:
        img = img.scaled(*SP.QHD)
    return _alfa(img)[..., 3] >= ALFA_MOLDURA


@lru_cache(maxsize=1)
def pontos_copa() -> np.ndarray:
    """(x, y) px QHD dos pixels rosa da copa fora das molduras (onde nascem); sem a arte, a caixa toda.

    Ler as duas imagens QHD levava ~0,25 s na abertura do HUD: o resultado fica no ``cache_disco``,
    refeito quando a arte muda."""
    artes = (santuario.AMBIENTE_PATH, santuario.MOLDURAS_PATH)
    k = cache_disco.chave("pontos_copa", SP.SAKURA_COPA, SP.QHD, ALFA_MOLDURA, tuple(map(str, artes)))
    assin = cache_disco.assinatura(artes)
    salvo = cache_disco.ler("particulas", k, assin)
    if salvo is not None:
        return cache_disco.np_de_simples(salvo)
    out = _pontos_copa()
    cache_disco.gravar("particulas", k, assin, cache_disco.np_para_simples(out))
    return out


def _pontos_copa() -> np.ndarray:
    x0, y0, w, h = SP.SAKURA_COPA
    img = QImage(str(santuario.AMBIENTE_PATH))
    ys, xs = np.mgrid[y0:y0 + h, x0:x0 + w]
    ok = np.ones((h, w), bool)
    if not img.isNull() and (img.width(), img.height()) == SP.QHD:
        a = _alfa(img.copy(x0, y0, w, h)).astype(int)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        ok = (r > g + 40) & (b > g + 10) & (r + g + b > 300)  # os rosas claros (não a sombra)
    m = mascara_molduras()
    if m is not None:
        ok &= ~m[y0:y0 + h, x0:x0 + w]
    if not ok.any():
        ok[:] = True
    return np.stack([xs[ok], ys[ok]], axis=1)


def _celulas(grade: tuple[str, ...], espelho: bool) -> tuple[tuple[int, int, str], ...]:
    w = max(len(r) for r in grade)
    out = []
    for j, row in enumerate(grade):
        row = row.ljust(w, ".")
        for i, ch in enumerate(row[::-1] if espelho else row):
            if ch != ".":
                out.append((i, j, ch))
    return tuple(out)


_FORMAS = {(peq, i, esp): _celulas((PETALA_PEQ if peq else PETALA)[i], esp)
           for peq in (False, True) for i in range(4) for esp in (False, True)}
_LINHAS = {k: 1 + max(c[1] for c in f) for k, f in _FORMAS.items()}


def _mix(c: str, a: float, alfa: int) -> QColor:
    q, v = QColor(c), QColor(VEU)
    return QColor(round(q.red() + (v.red() - q.red()) * a), round(q.green() + (v.green() - q.green()) * a),
                  round(q.blue() + (v.blue() - q.blue()) * a), alfa)


_CORES = {(ch, t, n): _mix(c, VEU_TOM[t], ALFA[n]) for ch, c in CORES.items() for t in range(4) for n in ALFA}


# ---------------------------------------------------------------- pétala


@dataclass
class Petala:
    xb: float  # x sem o zigue-zague (px QHD, plano do ambiente; canto esquerdo do desenho)
    y: float  # topo do desenho
    vy: float  # px QHD/s
    amp: float
    per: float
    fase: float
    giro: float  # s por desenho
    g0: int
    espelho: bool
    peq: bool
    sens: float  # quanto o vento a leva
    sorte: float
    chao: float  # o y onde pousaria no chão de baixo
    t: float = 0.0
    nivel: int = 1
    estado: str = "caindo"  # "caindo" | "pousada" | "sumindo"
    espera: float = 0.0
    desenho: int = 0
    x: float = 0.0

    @property
    def px(self) -> int:
        return PX[self.peq]

    def chave(self) -> tuple:
        return self.peq, self.desenho, self.espelho

    def pe(self) -> float:
        return self.y + _LINHAS[self.chave()] * self.px

    def celulas(self) -> list[tuple[int, int, int, str]]:
        """(x, y, lado, letra) de cada "pixel" em px QHD, preso ao passo ``px`` (plano do ambiente)."""
        d = self.px
        ox, oy = math.floor(self.x / d) * d, math.floor(self.y / d) * d
        return [(ox + i * d, oy + j * d, d, ch) for i, j, ch in _FORMAS[self.chave()]]


@dataclass
class Visto:
    chave: tuple | None = None
    cels: list = field(default_factory=list)
    caixa: QRectF | None = None
    sujo: list = field(default_factory=list)
    mudou: bool = False


def _unir(a: QRectF | None, b: QRectF | None) -> QRectF | None:
    if a is None or b is None:
        return a or b
    return a.united(b)


class Sistema:
    """A simulação das pétalas (as ``Vaga`` de ``criar`` a compartilham)."""

    def __init__(self, ator=None, geo=None, rng: random.Random | None = None,
                 vento: vivo_tecnica.Vento | None = None,
                 balao: Callable[[], QRectF | None] | None = None) -> None:
        self.rng = rng or random.Random()
        self._ator, self._geo, self._balao = ator, geo, balao
        self.vento = vento or vivo_tecnica.Vento(random.Random(self.rng.getrandbits(32)))
        self.passo: int | None = None
        self.t = 0.0
        self.petalas: list[Petala | None] = [None] * MAX_PETALAS
        self.vistos = [Visto() for _ in range(MAX_PETALAS)]
        self.prox_nascer: float | None = None
        self.rj = 0.0  # força da rajada agora (0 … 1)
        self.em_rajada = False
        self.tom = 0
        self.k_disp: float | None = None  # px QHD por px do dispositivo (da última pintura; None = QHD)
        self.ocupadas: list[tuple[float, float]] = []  # faixas x (px QHD) do chão de baixo

    # -- o que vem de fora

    @property
    def ator(self):
        return self._ator() if callable(self._ator) else self._ator

    @property
    def geo(self):
        if self._geo is not None:
            return self._geo
        g = getattr(self.ator, "geo", None)
        if g is not None:
            return g
        from . import geometria
        return geometria.SANTUARIO

    def _ler_ocupadas(self) -> list[tuple[float, float]]:
        """As faixas do chão de baixo (px QHD) onde não pousa: os itens, ela e os pets parados ali."""
        geo, ator = self.geo, self.ator
        f = getattr(geo, "folga", 0.0)
        out = [(lo, hi) for _, lo, hi in geo.faixas_ocupadas("baixo")]
        if ator is not None and hasattr(ator, "posicao"):
            x, piso = ator.posicao
            if piso == "baixo":
                out.append(geo.faixa("ela", x, getattr(ator, "lugar", None)))
            els = getattr(ator, "elementos", None)
            for e in (els() if callable(els) else []):
                nome = type(e).__name__.lower()
                if (nome in geo.larguras and getattr(e, "piso", None) == "baixo"
                        and getattr(e, "visivel", True) and hasattr(e, "x")):
                    out.append(geo.faixa(nome, e.x))
        return [((lo - f) / K, (hi + f) / K) for lo, hi in out]

    def _deslocamento(self) -> tuple[int, int]:
        dx, dy = santuario.deslocamento()
        k = self.k_disp or 1.0
        return round(dx * k), round(dy * k)

    def _balao_qhd(self) -> tuple[float, float, float, float] | None:
        r = None
        if self._balao is not None:
            r = self._balao()
        else:
            b = getattr(self.ator, "balao_rect", None)
            if b is not None:
                r = QRectF(*b)
        if r is None or r.isEmpty():
            return None
        m = FOLGA_BALAO
        return r.left() / K - m, r.top() / K - m, r.right() / K + m, r.bottom() / K + m

    # -- nascer e andar

    def vivas(self) -> int:
        return sum(1 for p in self.petalas if p is not None)

    def _nascer(self) -> None:
        if None not in self.petalas or santuario.montagem().inteiro:  # (cenário inteiro) sem a sakura
            return
        r = self.rng
        pts = pontos_copa()
        x, y = pts[r.randrange(len(pts))]
        p = Petala(xb=float(x), y=float(y), vy=r.uniform(22.0, 34.0), amp=r.uniform(5.0, 13.0),
                   per=r.uniform(3.4, 5.4), fase=r.uniform(0, 6.283), giro=r.uniform(0.45, 0.9),
                   g0=r.randrange(4), espelho=r.random() < 0.5, peq=r.random() < 0.4,
                   sens=r.uniform(0.8, 1.2),
                   sorte=r.random(), chao=r.uniform(*CHAO_Y))
        self._mexer(p, 0.0)
        self.petalas[self.petalas.index(None)] = p

    def _vento_px(self) -> float:
        """px QHD/s para a direita: brisa que varia devagar + a rajada."""
        return 11.0 + 4.0 * math.sin(self.t * 2 * math.pi / 23.0) + 58.0 * self.rj

    def _mexer(self, p: Petala, dt: float) -> None:
        ph = p.fase + 2 * math.pi * p.t / p.per
        if dt:  # cai mais rápido no meio do balanço e quase para nas pontas (como folha)
            p.y += p.vy * (0.5 + 0.5 * abs(math.cos(ph))) * (1 - 0.3 * self.rj) * dt
            p.xb += self._vento_px() * p.sens * dt
        p.x = p.xb + p.amp * math.sin(ph)
        p.desenho = (p.g0 + int(p.t / p.giro)) % 4

    def _livre(self, x: float) -> bool:
        return not any(lo <= x <= hi for lo, hi in self.ocupadas)

    def _pousar(self, p: Petala, y: float) -> None:
        p.estado, p.desenho = "pousada", DEITADA[p.peq]
        p.y = y - _LINHAS[p.chave()] * p.px
        p.espera = self.rng.uniform(1.5, 4.5)

    def _passo_petala(self, i: int, p: Petala) -> None:
        p.t += PASSO
        if p.estado == "caindo":
            if p.nivel < 3 and round(p.t / PASSO) % 2 == 0:
                p.nivel += 1
            pe0 = p.pe()
            self._mexer(p, PASSO)
            pe1 = p.pe()
            meio = p.x + 2 * p.px
            x0, x1, yc = CORRIMAO
            if pe0 < yc <= pe1 and x0 <= meio <= x1 and p.sorte < SORTE_CORRIMAO:
                self._pousar(p, yc)
            elif (pe0 < p.chao <= pe1 and CHAO_X[0] <= meio <= CHAO_X[1] and p.sorte < SORTE_CHAO
                  and self._livre(meio)):
                self._pousar(p, p.chao)
            if p.y > QUARTO[3] or p.x > QUARTO[2]:
                self.petalas[i] = None
        elif p.estado == "pousada":
            p.espera -= PASSO
            if p.espera <= 1e-9:
                p.estado, p.espera = "sumindo", 0.0
        else:  # sumindo: 3 degraus de 0,3 s
            p.espera += PASSO
            if p.espera >= 0.3 - 1e-9:
                p.espera = 0.0
                p.nivel -= 1
                if p.nivel <= 0:
                    self.petalas[i] = None

    def _passo(self) -> None:
        r, t = self.rng, self.t
        self.vento._garantir(t)
        self.rj = max(0.0, self.vento.forca(t) - 1.0)
        rajada = self.rj > LIMIAR_RAJADA
        if self.prox_nascer is None:
            self.prox_nascer = t + 0.5
        if rajada and not self.em_rajada:
            for _ in range(2):  # a rajada arranca umas pétalas da copa
                self._nascer()
        self.em_rajada = rajada
        lim, a, b = RAJADA if rajada else CALMO
        if t >= self.prox_nascer - 1e-9:
            if self.vivas() < lim:
                self._nascer()
            self.prox_nascer = t + r.uniform(a, b)
        for i, p in enumerate(self.petalas):
            if p is not None:
                self._passo_petala(i, p)

    # -- o que aparece

    def visiveis(self, p: Petala, desl: tuple[int, int] = (0, 0),
                 balao: tuple[float, float, float, float] | None = None) -> list[tuple[int, int, int, str]]:
        """Os "pixels" da pétala que aparecem: fora das molduras (α ≥ 230), do ``QUARTO``, do balão e dos
        painéis (x < ``BORDA_ESQ``), com o deslocamento ``desl`` (px QHD) do ambiente."""
        m = mascara_molduras()
        dx, dy = desl
        out = []
        for x, y, d, ch in p.celulas():
            if x < SP.BORDA_ESQ:
                continue
            sx, sy = x + dx, y + dy
            if sx < QUARTO[0] or sy < QUARTO[1] or sx + d > QUARTO[2] or sy + d > QUARTO[3]:
                continue
            if m is not None and m[sy:sy + d, sx:sx + d].any():
                continue
            b = balao
            if b is not None and sx < b[2] and sx + d > b[0] and sy < b[3] and sy + d > b[1]:
                continue
            out.append((x, y, d, ch))
        return out

    def avancar(self, mono: float, sky) -> bool:
        """Simula até o passo de ``mono`` e marca as vagas que mudaram."""
        faixa = vivo_tecnica.faixa_passos(self.passo, mono, FPS, AQUECER_S, MAX_ATRASO)
        if faixa is None:
            return False
        self.passo, alvo = faixa
        self.tom = tom(sky) if sky is not None else 0
        try:
            self.ocupadas = self._ler_ocupadas()
        except Exception:  # noqa: BLE001 - sem vagas: pousa no chão todo
            self.ocupadas = []
        while self.passo < alvo:
            self.passo += 1
            self.t = self.passo * PASSO
            self._passo()
        desl, balao = self._deslocamento(), self._balao_qhd()
        for i, vs in enumerate(self.vistos):
            p = self.petalas[i]
            cels = self.visiveis(p, desl, balao) if p is not None and p.nivel > 0 else []
            if p is not None and not cels:
                self.petalas[i] = None  # escondida inteira (moldura, balão, painéis): não volta
            chave = (tuple(cels), p.nivel, self.tom) if cels else None
            nova = None
            if cels:
                x0 = min(c[0] for c in cels)
                y0 = min(c[1] for c in cels)
                x1 = max(c[0] + c[2] for c in cels)
                y1 = max(c[1] + c[2] for c in cels)
                nova = QRectF(x0 * K, y0 * K, (x1 - x0) * K, (y1 - y0) * K)
            if chave != vs.chave:
                u = _unir(vs.caixa, nova)
                vs.mudou, vs.sujo = True, [] if u is None else [u]
            else:
                vs.mudou, vs.sujo = False, [] if nova is None else [nova]
            vs.chave, vs.cels, vs.caixa = chave, cels, nova
        return True

    def vivo(self) -> bool:
        return any(p is not None for p in self.petalas)

    def prazo(self, mono: float) -> float:
        """Próximo passo se há pétala viva ou rajada por perto; senão o próximo nascimento."""
        if self.passo is None:
            return mono
        prox = vivo_tecnica.prox_passo(self.passo, FPS)
        if self.vivo():
            return max(prox, mono + 0.001)
        t = self.t
        prox_raj = math.inf
        for rj in self.vento.rajadas:
            if rj.inicio - 0.2 <= t <= rj.fim:
                return max(prox, mono + 0.001)  # dentro de uma rajada: a entrada nela faz nascer
            if rj.inicio > t:
                prox_raj = min(prox_raj, rj.inicio)
        nasce = self.prox_nascer if self.prox_nascer is not None else t
        return max(prox, mono + max(0.0, min(nasce, prox_raj - 0.2) - t))

    def consumir(self, i: int) -> bool:
        """Se a vaga ``i`` mudou desde a última vez (aí ``sujo`` cobre o antes e o depois; senão o agora)."""
        vs = self.vistos[i]
        m, vs.mudou = vs.mudou, False
        if not m:
            vs.sujo = [] if vs.caixa is None else [vs.caixa]
        return m

    # -- pintura

    def pintar(self, p: QPainter, i: int) -> None:
        vs = self.vistos[i]
        if not vs.cels:
            return
        t = p.worldTransform()
        s, ox, oy = t.m11() or 1.0, t.dx(), t.dy()
        self.k_disp = 1.0 / (s * K)
        n, tm = vs.chave[1], vs.chave[2]
        e = K * s  # px do dispositivo por px QHD
        p.save()
        p.resetTransform()  # o recorte da cena continua valendo
        for x, y, d, ch in vs.cels:
            x0, y0 = round(ox + x * e), round(oy + y * e)
            p.fillRect(QRect(x0, y0, round(ox + (x + d) * e) - x0, round(oy + (y + d) * e) - y0),
                       _CORES[(ch, tm, n)])
        p.restore()


# ---------------------------------------------------------------- vagalumes (P2, I10)

#: as zonas (x, y, w, h, px QHD, plano do ambiente), na ordem em que acendem (``LIMIAR_NOITE``): o vaso de
#: baixo à esquerda, o guarda-corpo de baixo (sobre a cidade), o vaso de baixo à direita e a varanda de cima
#: entre a sakura e o vaso. Nenhuma toca as molduras (α ≥ 230) nem os halos das lanternas do poste.
ZONAS_VAGALUME = (
    (874, 712, 120, 128),
    (1150, 752, 220, 100),
    (1746, 758, 112, 104),
    (806, 282, 140, 126),
)
LIMIAR_NOITE = _cp.LIMIAR_NOITE  # o vagalume i acende com ``noite(sky)`` acima disso
MAX_ACESOS = _cp.MAX_ACESOS  # no máximo tantos à vista juntos (acesos ou ainda apagando)
PX_VAGALUME = 3  # o "pixel" do vagalume em px QHD (núcleo de 1, halo em losango de 2 degraus)
AQUECER_VAGALUME_S = 5.0
ESPERA_DIA = 2.0  # s: de dia (e todos apagados) só olha o ``sky`` de novo daqui a isso
_FORMA_VAGALUME = tuple((i - 2, j - 2, ch) for i, j, ch in _celulas(_cp.VAGALUME, False))


def _rng_irmao(rng: random.Random) -> random.Random:
    """Um ``Random`` tirado do estado de ``rng`` sem consumi-lo (as pétalas seguem iguais)."""
    r = random.Random()
    r.setstate(rng.getstate())
    return random.Random(r.getrandbits(64) ^ 0x5A6A1E)


class Vagalumes:
    """A simulação dos vagalumes (``cenario_particulas.Vagalume`` em px QHD), ao lado da das pétalas: lê o
    balão, o deslocamento e a escala de ``sis``."""

    def __init__(self, sis: Sistema, rng: random.Random | None = None) -> None:
        self.sis = sis
        self.rng = r = rng or _rng_irmao(sis.rng)
        self.vagalumes = [_cp.Vagalume(z, tuple(r.uniform(0, 6.283) for _ in range(4)),
                                       (r.uniform(15.0, 21.0), r.uniform(8.0, 11.0), r.uniform(13.0, 19.0),
                                        r.uniform(7.0, 10.0)))
                          for z in ZONAS_VAGALUME]
        for v in self.vagalumes:
            v.troca = r.uniform(0.0, 3.0)
        self.vistos = [Visto() for _ in ZONAS_VAGALUME]
        self.passo: int | None = None
        self.t = 0.0
        self.noite = 0.0

    def _passo_vagalume(self, i: int, v) -> None:
        v.mover(self.t)
        ligado = self.noite > LIMIAR_NOITE[i]
        if self.t >= v.troca - 1e-9:
            outros = sum(1 for o in self.vagalumes if o is not v and (o.aceso or o.nivel > 0))
            v.aceso = (not v.aceso) and ligado and outros < MAX_ACESOS
            v.troca = self.t + (self.rng.uniform(1.8, 4.5) if v.aceso else self.rng.uniform(1.0, 4.0))
        if not ligado:
            v.aceso = False
        alvo = 3 if v.aceso else 0
        v.sub += 1
        # acende um degrau a cada 0,2 s e apaga um a cada 0,3 s
        if v.nivel != alvo and v.sub >= (2 if alvo > v.nivel else 3):
            v.sub = 0
            v.nivel += 1 if alvo > v.nivel else -1

    def celulas(self, v) -> list[tuple[int, int, int, str]]:
        d = PX_VAGALUME
        cx, cy = math.floor(v.x / d) * d, math.floor(v.y / d) * d
        return [(cx + i * d, cy + j * d, d, ch) for i, j, ch in _FORMA_VAGALUME]

    def visiveis(self, v, desl: tuple[int, int] = (0, 0),
                 balao: tuple[float, float, float, float] | None = None) -> list[tuple[int, int, int, str]]:
        """Os "pixels" do vagalume fora das molduras, do ``QUARTO``, do balão e dos painéis (como as pétalas,
        mas escondido não morre: volta quando sai de trás)."""
        m = mascara_molduras()
        dx, dy = desl
        out = []
        for x, y, d, ch in self.celulas(v):
            if x < SP.BORDA_ESQ:
                continue
            sx, sy = x + dx, y + dy
            if sx < QUARTO[0] or sy < QUARTO[1] or sx + d > QUARTO[2] or sy + d > QUARTO[3]:
                continue
            if m is not None and m[sy:sy + d, sx:sx + d].any():
                continue
            b = balao
            if b is not None and sx < b[2] and sx + d > b[0] and sy < b[3] and sy + d > b[1]:
                continue
            out.append((x, y, d, ch))
        return out

    def acesos(self) -> int:
        return sum(1 for v in self.vagalumes if v.nivel > 0)

    def avancar(self, mono: float, sky) -> bool:
        faixa = vivo_tecnica.faixa_passos(self.passo, mono, FPS, AQUECER_VAGALUME_S, MAX_ATRASO)
        if faixa is None:
            return False
        self.passo, alvo = faixa
        # (cenário inteiro) as zonas são as do quarto: num cenário inteiro eles apagam, um a um, como de manhã
        self.noite = 0.0 if santuario.montagem().inteiro else _cp.noite(sky)
        while self.passo < alvo:
            self.passo += 1
            self.t = self.passo * PASSO
            for i, v in enumerate(self.vagalumes):
                self._passo_vagalume(i, v)
        if all(v.nivel <= 0 for v in self.vagalumes) and all(vs.chave is None for vs in self.vistos):
            for vs in self.vistos:
                vs.mudou, vs.sujo = False, []
            return True  # de dia: nem olha o balão e a máscara
        desl, balao = self.sis._deslocamento(), self.sis._balao_qhd()
        for v, vs in zip(self.vagalumes, self.vistos, strict=True):
            cels = self.visiveis(v, desl, balao) if v.nivel > 0 else []
            chave = (tuple(cels), v.nivel) if cels else None
            nova = None
            if cels:
                x0 = min(c[0] for c in cels)
                y0 = min(c[1] for c in cels)
                x1 = max(c[0] + c[2] for c in cels)
                y1 = max(c[1] + c[2] for c in cels)
                nova = QRectF(x0 * K, y0 * K, (x1 - x0) * K, (y1 - y0) * K)
            if chave != vs.chave:
                u = _unir(vs.caixa, nova)
                vs.mudou, vs.sujo = True, [] if u is None else [u]
            else:
                vs.mudou, vs.sujo = False, [] if nova is None else [nova]
            vs.chave, vs.cels, vs.caixa = chave, cels, nova
        return True

    def prazo(self, mono: float) -> float:
        """Próximo passo à noite ou com algum ainda aceso; de dia, olhar o ``sky`` daqui a ``ESPERA_DIA``."""
        if self.passo is None:
            return mono
        prox = vivo_tecnica.prox_passo(self.passo, FPS)
        if self.noite > LIMIAR_NOITE[0] or any(v.aceso or v.nivel > 0 for v in self.vagalumes):
            return max(prox, mono + 0.001)
        return max(prox, mono + ESPERA_DIA)

    def consumir(self, i: int) -> bool:
        vs = self.vistos[i]
        m, vs.mudou = vs.mudou, False
        if not m:
            vs.sujo = [] if vs.caixa is None else [vs.caixa]
        return m

    def pintar(self, p: QPainter, i: int) -> None:
        vs = self.vistos[i]
        if not vs.cels:
            return
        t = p.worldTransform()
        s, ox, oy = t.m11() or 1.0, t.dx(), t.dy()
        self.sis.k_disp = 1.0 / (s * K)
        nivel = vs.chave[1]
        e = K * s
        p.save()
        p.resetTransform()  # o recorte da cena continua valendo
        soma = []
        for x, y, d, ch in vs.cels:
            c = _cp.cor_vagalume(ch, nivel)
            if c is None:
                continue
            x0, y0 = round(ox + x * e), round(oy + y * e)
            r = QRect(x0, y0, round(ox + (x + d) * e) - x0, round(oy + (y + d) * e) - y0)
            if ch == "N":
                p.fillRect(r, c)
            else:
                soma.append((r, c))
        if soma:  # o halo soma luz ao que está embaixo (sem cinza de alfa)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            for r, c in soma:
                p.fillRect(r, c)
        p.restore()


class VagaVagalume:
    """Um vagalume (``palco.Elemento``, plano do ambiente): só ele repinta quando muda."""

    camada = "cima"
    plano = "ambiente"

    def __init__(self, vg: Vagalumes, i: int) -> None:
        self.vg, self.i = vg, i

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.vg.avancar(mono, sky)
        return self.vg.consumir(self.i), self.vg.prazo(mono)

    def rects(self) -> list[QRectF]:
        return list(self.vg.vistos[self.i].sujo)

    def paint(self, p: QPainter, mono: float, sky) -> None:
        self.vg.pintar(p, self.i)

    def __repr__(self) -> str:
        return f"Vagalume[{self.i}]"


class Vaga:
    """Uma pétala possível (``palco.Elemento``, plano do ambiente): só ela repinta quando muda."""

    camada = "cima"
    plano = "ambiente"

    def __init__(self, sis: Sistema, i: int) -> None:
        self.sis, self.i = sis, i

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.sis.avancar(mono, sky)
        return self.sis.consumir(self.i), self.sis.prazo(mono)

    def rects(self) -> list[QRectF]:
        return list(self.sis.vistos[self.i].sujo)

    def paint(self, p: QPainter, mono: float, sky) -> None:
        self.sis.pintar(p, self.i)

    def __repr__(self) -> str:
        return f"Petala[{self.i}]"


def criar(ator, geo=None, rng: random.Random | None = None, vento: vivo_tecnica.Vento | None = None,
          balao: Callable[[], QRectF | None] | None = None,
          vagalumes: bool = True) -> list[Vaga | VagaVagalume]:
    """As vagas das pétalas, todas na mesma simulação, e depois as dos vagalumes (P2; ``vagalumes=False``
    só as pétalas).

    ``ator``: a Condessa (ou uma função que a devolve, quando ela chega depois); ``geo``: a geometria
    (padrão a do ator, senão ``geometria.SANTUARIO``); ``vento``: o da tela (V6); ``balao``: o retângulo do
    balão visível na base 1920 (ou ``None``); sem ele, ``ator.balao_rect``."""
    sis = Sistema(ator, geo, rng, vento, balao)
    els: list[Vaga | VagaVagalume] = [Vaga(sis, i) for i in range(MAX_PETALAS)]
    if vagalumes:
        vg = Vagalumes(sis)
        els += [VagaVagalume(vg, i) for i in range(len(ZONAS_VAGALUME))]
    return els


__all__ = ["CORES", "MAX_PETALAS", "Petala", "Sistema", "Vaga", "VagaVagalume", "Vagalumes", "ZONAS_VAGALUME",
           "criar", "mascara_molduras", "pontos_copa"]

"""Partículas do palco (camada "cima"): pétalas de sakura caindo e vagalumes à noite.

Tudo em células da arte: as duas artes do Pedro têm 480 colunas de pixel em 2752 px (célula de
5,733 px no original, 5,333 no monitor 2 e **4,0 na base 1920**), com a grade alinhada à origem da
base (medido pela periodicidade das bordas nas duas artes: a borda cai em x ≈ 0 e y ≈ 0 mód. 4). As
partículas andam de célula em célula dessa grade e cada célula é um retângulo cheio com as bordas
arredondadas ao pixel do dispositivo (5 ou 6 px no monitor 2, como as da arte; sem suavização, sem
antialias).

- **Pétalas**: nascem na copa da cerejeira do canto de cima à esquerda (a única que aparece; a da
  direita fica atrás do NOW PLAYING) ou entram pela borda de cima, e caem devagar com zigue-zague e
  giro (4 desenhos, grande e pequena, nas cores das sakuras da arte), levadas por um vento leve para
  a direita; de vez em quando vem uma rajada (o vento aperta e caem mais pétalas por alguns
  segundos). Metade pousa no primeiro piso que cruzar (balcão da lanterna, ponte, mirante), fica
  deitada um pouco e some em 3 degraus; as outras passam na frente da ponte e da Condessa e somem ao
  sair do palco ou atrás de um card.
- **Vagalumes**: até 4 (cada um na sua zona: lanterna, planta da ponte, mirante, canto das flores),
  núcleo de 1 célula e halo em losango em 2 degraus (somado à luz do fundo, sem gradiente),
  flutuando devagar e acendendo e apagando em degraus. Só à noite e de madrugada (pelo
  ``sky.lights``); ao amanhecer apagam um a um, e voltam um a um ao anoitecer.
- **Hora do dia**: as pétalas levam o tom do cenário (de dia mais claras, à noite mais apagadas,
  em 4 degraus pelo ``sky.lights``).

Custo: a simulação anda em passos fixos de ``1/FPS`` s (10 quadros/s; igual para o mesmo ``rng``).
Cada partícula é um ``palco.Elemento`` próprio (``criar`` devolve uma vaga por partícula possível),
então o palco só repinta a que mudou de célula, de desenho ou de degrau, num retângulo que cobre só
as células visíveis antes e depois; vagas que mudam perto uma da outra no mesmo passo repintam um
retângulo só (o ``QRegion`` do widget engole os de dentro). Células atrás de um card ou do balão
(com a sombra) não são desenhadas nem entram no retângulo, então a repintura quase nunca redesenha
um card ou o balão (só quando o retângulo pega o canto do balão: aí ele vai inteiro, para a sombra
não sumir). Sem partícula viva não há repintura e o prazo vai para o próximo nascimento.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from PySide6.QtCore import QRect, QRectF
from PySide6.QtGui import QColor, QPainter

from . import palco as _palco
from . import vivo_tecnica

# o passo fixo mora no ``vivo_tecnica`` (D5); os nomes ficam aqui por compatibilidade
FPS = vivo_tecnica.FPS
PASSO = vivo_tecnica.PASSO
CEL = 4.0  # célula da arte na base 1920 (grade alinhada a 0, 0)

AQUECER_S = 18.0  # na 1ª vez simula esse tanto: o palco já começa com pétalas no ar
MAX_ATRASO = vivo_tecnica.MAX_ATRASO  # passos: um salto maior (HUD parado) não é simulado passo a passo
JUNTAR_CEL2 = 4000  # vagas que mudam juntas viram 1 retângulo se isso acrescentar até tantas células²

# ---------------------------------------------------------------- lugares (base 1920, medidos na arte)

# copa da cerejeira de cima à esquerda (x, y, w, h, peso); o resto dela fica sob o card MAGI SYSTEM
COPAS = ((560.0, 128.0, 180.0, 86.0, 3), (600.0, 258.0, 80.0, 52.0, 1))
# e algumas entram pela borda de cima (galhos fora do quadro), um pouco mais à direita
TOPO = (590.0, 110.0, 380.0, 4.0, 1)
# onde uma pétala pode pousar: (x0, x1, y do piso): balcão da lanterna, ponte, mirante
POUSOS = ((556.0, 817.0, 628.0), (821.0, 1478.0, 636.0), (1250.0, 1555.0, 404.0))
# zonas dos vagalumes (x, y, w, h): lanterna, planta da ponte, mirante (planta e computador), flores
ZONAS = ((572.0, 470.0, 132.0, 140.0), (1150.0, 496.0, 150.0, 124.0),
         (1398.0, 298.0, 144.0, 124.0), (1640.0, 760.0, 256.0, 226.0))
LIMIAR_NOITE = (0.1, 0.3, 0.55, 0.8)  # o vagalume i acende com ``noite`` acima disso
MAX_ACESOS = 3  # no máximo tantos acesos juntos (2–3 pontinhos à vista)

MAX_PETALAS = 8
CALMO = (4, 3.6, 6.8)  # (máximo vivas, intervalo mínimo e máximo entre nascimentos em s)
RAJADA = (8, 0.6, 1.2)
RAJADA_INTERVALO = (35.0, 80.0)
RAJADA_DURACAO = (3.0, 5.0)

# ---------------------------------------------------------------- desenhos (grades de células)

# H brilho, L claro, M médio, D escuro (as cores das sakuras da arte, sem véu)
CORES_PETALA = {"H": "#fcb0f0", "L": "#fc84cc", "M": "#e454b4", "D": "#b43c9c"}
VEU = "#15114f"  # o véu da frente (``palco.VEU_FRENTE``): as pétalas estão no plano da ponte
VEU_TOM = (0.10, 0.17, 0.24, 0.31)  # opacidade do véu por tom: dia … noite
ALFA_PETALA = {1: 90, 2: 175, 3: 255}  # nascer e sumir em degraus

# o giro de uma pétala: deitada → inclinada → de lado (fina) → virada (o avesso, mais escuro)
PETALA = (
    ("HLL..",
     ".LMMD"),
    ("..HL",
     ".LLM",
     "LMD."),
    ("LLMD",),
    (".MLH",
     "DMM."),
)
PETALA_PEQ = (
    ("HL.",
     ".MD"),
    (".H",
     "LM",
     "D."),
    ("LMD",),
    (".ML",
     "DM."),
)
DEITADA = {False: 0, True: 2}  # o desenho de quando pousa (grande, pequena)

# vagalume: núcleo (N) e halo em losango, 2 degraus (1 perto, 2 longe)
VAGALUME = ("..2..",
            ".212.",
            "21N12",
            ".212.",
            "..2..")
# por nível (1..3): cor do núcleo e quanto o halo soma à luz do fundo (perto, longe); None = sem
NUCLEO = {1: "#aac860", 2: "#e2f59c", 3: "#f8ffd4"}
HALO = {1: (None, None), 2: ((26, 50, 0), None), 3: ((44, 80, 4), (16, 30, 0))}


def _clamp(v: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if v < a else b if v > b else v


def noite(sky) -> float:
    """0 de dia … 1 à noite e de madrugada (pelas janelas acesas: NIGHT 0,8, amanhecer 0,45)."""
    return 1.0 if sky is None else _clamp((sky.lights - 0.45) / 0.35)


def tom(sky) -> int:
    """Degrau do tom das pétalas: 0 dia … 3 noite."""
    return 3 if sky is None else round(_clamp((sky.lights - 0.12) / 0.68) * 3)


def _mix(c: str, v: str, a: float) -> tuple[int, int, int]:
    x, y = QColor(c), QColor(v)
    return (round(x.red() * (1 - a) + y.red() * a), round(x.green() * (1 - a) + y.green() * a),
            round(x.blue() * (1 - a) + y.blue() * a))


_CORES: dict[tuple, QColor | None] = {}


def cor_petala(letra: str, t: int, nivel: int) -> QColor:
    k = ("p", letra, t, nivel)
    c = _CORES.get(k)
    if c is None:
        c = _CORES[k] = QColor(*_mix(CORES_PETALA[letra], VEU, VEU_TOM[t]), ALFA_PETALA[nivel])
    return c


def cor_vagalume(letra: str, nivel: int) -> QColor | None:
    """Núcleo: cor cheia. Halo: o quanto ele soma (``CompositionMode_Plus``), ou None."""
    k = ("v", letra, nivel)
    if k not in _CORES:
        if letra == "N":
            _CORES[k] = QColor(NUCLEO[nivel])
        else:
            soma = HALO[nivel][0 if letra == "1" else 1]
            _CORES[k] = None if soma is None else QColor(*soma)
    return _CORES[k]


def _celulas(grade: tuple[str, ...], espelho: bool = False) -> tuple[tuple[int, int, str], ...]:
    """(dx, dy, letra) das células cheias, com o centro da grade em (0, 0)."""
    h, w = len(grade), max(len(r) for r in grade)
    out = []
    for y, row in enumerate(grade):
        row = row.ljust(w, ".")
        if espelho:
            row = row[::-1]
        for x, ch in enumerate(row):
            if ch != ".":
                out.append((x - w // 2, y - h // 2, ch))
    return tuple(out)


_FORMAS = {(peq, i, esp): _celulas((PETALA_PEQ if peq else PETALA)[i], esp)
           for peq in (False, True) for i in range(4) for esp in (False, True)}
_BAIXO = {k: max(c[1] for c in f) for k, f in _FORMAS.items()}  # do centro à última linha
_FORMA_VAGALUME = _celulas(VAGALUME)

# ---------------------------------------------------------------- o que esconde (cards e balão)

FOLGA = 3.0  # a sombra/contorno de 2 px por fora dos cards e do balão
_OCULTOS: list[tuple[float, float, float, float]] | None = None
_CARDS: list[tuple[float, float, float, float]] = []


def _ret(r: QRectF, m: float) -> tuple[float, float, float, float]:
    return (r.left() - m, r.top() - m, r.right() + m, r.bottom() + m)


def ocultos() -> list[tuple[float, float, float, float]]:
    """Cards e balão (base 1920, com a ``FOLGA``): uma célula que encosta neles não é desenhada (a
    partícula passa por trás)."""
    global _OCULTOS, _CARDS
    if _OCULTOS is None:
        try:
            from .main_screen import CARDS
            cards = list(CARDS.values())
        except Exception:  # noqa: BLE001 - sem a tela: só o balão
            cards = []
        _CARDS = [_ret(r, FOLGA) for r in cards]
        _OCULTOS = _CARDS + [_ret(_palco.BALAO, FOLGA)]
    return _OCULTOS


_P = _palco.PALCO
PALCO_LIM = (_P.left(), _P.top(), _P.right(), _P.bottom())
_VIS: dict[tuple, list] = {}


def visiveis(cx: int, cy: int, forma) -> list[tuple[int, int, str]]:
    """Células (gx, gy, letra) da forma em (cx, cy) que aparecem: dentro do palco e fora dos cards
    e do balão (memorizado: a mesma célula e forma dão sempre o mesmo)."""
    k = (cx, cy, id(forma))
    out = _VIS.get(k)
    if out is not None:
        return out
    occ = ocultos()
    px0, py0, px1, py1 = PALCO_LIM
    out = []
    for dx, dy, ch in forma:
        gx, gy = cx + dx, cy + dy
        x0, y0 = gx * CEL, gy * CEL
        x1, y1 = x0 + CEL, y0 + CEL
        if x0 < px0 or y0 < py0 or x1 > px1 or y1 > py1:
            continue
        if any(x0 < ox1 and x1 > ox0 and y0 < oy1 and y1 > oy0 for ox0, oy0, ox1, oy1 in occ):
            continue
        out.append((gx, gy, ch))
    if len(_VIS) > 20000:
        _VIS.clear()
    _VIS[k] = out
    return out


def caixa(cels) -> tuple[int, int, int, int] | None:
    """Caixa das células (gx0, gy0, gx1, gy1), em células, fim exclusivo."""
    if not cels:
        return None
    xs = [c[0] for c in cels]
    ys = [c[1] for c in cels]
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1)


def _unir(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _area(c) -> int:
    return (c[2] - c[0]) * (c[3] - c[1])


_CAROS: list[tuple[float, float, float, float]] | None = None


def _caros() -> list[tuple[float, float, float, float]]:
    """O que custa redesenhar (em células): o balão com a sombra e os cards."""
    global _CAROS
    if _CAROS is None:
        _CAROS = [(x0 / CEL, y0 / CEL, x1 / CEL, y1 / CEL) for x0, y0, x1, y1 in ocultos()]
    return _CAROS


def _toca_caro(c) -> bool:
    return any(c[0] < x1 and c[2] > x0 and c[1] < y1 and c[3] > y0 for x0, y0, x1, y1 in _caros())


def juntar(caixas: list[tuple]) -> list[list[int]]:
    """Grupos (índices) de caixas cuja união custa até ``JUNTAR_CEL2`` células² a mais e não passa
    a pegar o balão ou um card (que nenhuma das duas pegava): cada retângulo a menos poupa o custo
    fixo de uma repintura; a área quase não pesa."""
    grupos = [([i], c, _toca_caro(c)) for i, c in enumerate(caixas)]
    juntou = True
    while juntou and len(grupos) > 1:
        juntou = False
        for a in range(len(grupos)):
            for b in range(a + 1, len(grupos)):
                ia, ca, ta = grupos[a]
                ib, cb, tb = grupos[b]
                u = _unir(ca, cb)
                tu = _toca_caro(u)
                if tu and not (ta or tb):
                    continue
                if _area(u) - _area(ca) - _area(cb) <= JUNTAR_CEL2:
                    grupos[a] = (ia + ib, u, tu)
                    del grupos[b]
                    juntou = True
                    break
            if juntou:
                break
    return [g[0] for g in grupos]


def _rectf(c) -> QRectF:
    """Caixa em células → retângulo da base 1920. Se ele pega a sombra do balão sem entrar no
    balão, entra 1 px nele: o grupo do balão redesenha junto e a sombra não some."""
    r = QRectF(c[0] * CEL, c[1] * CEL, (c[2] - c[0]) * CEL, (c[3] - c[1]) * CEL)
    b = _palco.BALAO
    if r.intersects(b.adjusted(-FOLGA - 1, -FOLGA - 1, FOLGA + 1, FOLGA + 1)):
        d = b.adjusted(2, 2, -2, -2)
        if not r.intersects(d):
            x = min(max(r.center().x(), d.left()), d.right() - 1)
            y = min(max(r.center().y(), d.top()), d.bottom() - 1)
            r = r.united(QRectF(x, y, 1, 1))
    return r


# ---------------------------------------------------------------- partículas


@dataclass
class Petala:
    xb: float  # x sem o zigue-zague (base)
    y: float
    vy: float  # px/s
    amp: float  # zigue-zague (px)
    per: float  # período do zigue-zague (s)
    fase: float
    giro: float  # s por desenho
    g0: int
    espelho: bool
    peq: bool
    sens: float  # quanto o vento a leva
    sorte: float  # < 0,5: pousa no primeiro piso que cruzar
    t: float = 0.0
    nivel: int = 1  # alfa em degraus (1..3); da copa nasce em 1 e chega a 3
    estado: str = "caindo"  # "caindo" | "pousada" | "sumindo"
    espera: float = 0.0  # pousada: quanto falta deitada
    desenho: int = 0
    x: float = 0.0

    def celula(self) -> tuple[int, int]:
        return math.floor(self.x / CEL), math.floor(self.y / CEL)

    def forma(self):
        return _FORMAS[(self.peq, self.desenho, self.espelho)]

    def baixo(self) -> int:
        return _BAIXO[(self.peq, self.desenho, self.espelho)]


@dataclass
class Vagalume:
    zona: tuple[float, float, float, float]
    fases: tuple[float, ...]
    pers: tuple[float, ...]
    aceso: bool = False
    troca: float = 0.0  # quando o aceso/apagado vira (tempo da simulação)
    nivel: int = 0  # 0 apagado … 3 cheio
    sub: int = 0  # passos desde o último degrau
    x: float = 0.0
    y: float = 0.0

    def mover(self, t: float) -> None:
        """Flutua dentro da zona: soma de dois senos por eixo (devagar, ~2–4 px/s)."""
        zx, zy, zw, zh = self.zona
        f, p = self.fases, self.pers
        ax, ay = zw / 2 - 2 * CEL, zh / 2 - 2 * CEL
        self.x = zx + zw / 2 + ax * (0.62 * math.sin(t / p[0] + f[0]) + 0.38 * math.sin(t / p[1] + f[1]))
        self.y = zy + zh / 2 + ay * (0.6 * math.sin(t / p[2] + f[2]) + 0.4 * math.sin(t / p[3] + f[3]))


@dataclass
class Visto:
    """O que uma vaga mostrou por último: chave do desenho, células visíveis e a caixa delas."""
    chave: tuple | None = None
    cels: list = field(default_factory=list)
    caixa: tuple | None = None
    sujo: list = field(default_factory=list)  # ``rects()`` agora
    mudou: bool = False


class Sistema:
    """A simulação de todas as partículas (as vagas de ``criar`` a compartilham)."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        r = self.rng
        self.passo: int | None = None
        self.t = 0.0  # tempo da simulação (s)
        self.petalas: list[Petala | None] = [None] * MAX_PETALAS
        self.vagalumes = [Vagalume(z, tuple(r.uniform(0, 6.283) for _ in range(4)),
                                   (r.uniform(15.0, 21.0), r.uniform(8.0, 11.0), r.uniform(13.0, 19.0),
                                    r.uniform(7.0, 10.0)))
                          for z in ZONAS]
        for v in self.vagalumes:
            v.troca = r.uniform(0.0, 3.0)
        self.prox_nascer = 0.5
        self.prox_rajada = r.uniform(*RAJADA_INTERVALO) * 0.5
        self.rajada: tuple[float, float] | None = None  # (início, duração)
        self.noite = 1.0
        self.tom = 3
        self.vivo = False  # há partícula viva (o prazo é o próximo passo)
        self.vistos = {("p", i): Visto() for i in range(MAX_PETALAS)}
        self.vistos.update({("v", i): Visto() for i in range(len(ZONAS))})

    # -- vento

    def forca_rajada(self) -> float:
        """0 … 1: o envelope da rajada (sobe em 0,8 s, segura, desce em 1,5 s)."""
        if self.rajada is None:
            return 0.0
        t0, d = self.rajada
        u = self.t - t0
        if u < 0 or u > d:
            return 0.0
        e = min(_clamp(u / 0.8), _clamp((d - u) / 1.5))
        return e * e * (3 - 2 * e)

    def vento(self) -> float:
        """px/s para a direita: brisa leve que varia devagar + a rajada."""
        return 8.0 + 3.0 * math.sin(self.t * 2 * math.pi / 23.0) + 44.0 * self.forca_rajada()

    # -- nascer

    def vivas(self) -> int:
        return sum(1 for p in self.petalas if p is not None)

    def _nascer(self) -> None:
        if None not in self.petalas:
            return
        r = self.rng
        lugares = COPAS + (TOPO,)
        k = r.uniform(0, sum(lg[4] for lg in lugares))
        for lg in lugares:
            k -= lg[4]
            if k <= 0:
                break
        x, y = lg[0] + r.uniform(0, lg[2]), lg[1] + r.uniform(0, lg[3])
        p = Petala(xb=x, y=y, vy=r.uniform(18.0, 28.0), amp=r.uniform(4.0, 10.0), per=r.uniform(3.4, 5.4),
                   fase=r.uniform(0, 6.283), giro=r.uniform(0.45, 0.9), g0=r.randrange(4),
                   espelho=r.random() < 0.5, peq=r.random() < 0.4, sens=r.uniform(0.8, 1.2),
                   sorte=r.random())
        p.nivel = 3 if lg is TOPO else 1  # da copa ela se solta aos poucos; do topo já vem inteira
        self._mexer(p, 0.0)
        self.petalas[self.petalas.index(None)] = p

    # -- passo

    def _mexer(self, p: Petala, dt: float) -> None:
        ph = p.fase + 2 * math.pi * p.t / p.per
        if dt:
            # cai mais rápido no meio do balanço e quase para nas pontas (como folha)
            rj = self.forca_rajada()
            p.y += p.vy * (0.5 + 0.5 * abs(math.cos(ph))) * (1 - 0.3 * rj) * dt
            p.xb += self.vento() * p.sens * dt
        p.x = p.xb + p.amp * math.sin(ph)
        p.desenho = (p.g0 + int(p.t / p.giro)) % 4

    def _passo_petala(self, i: int, p: Petala) -> None:
        dt = PASSO
        p.t += dt
        if p.estado == "caindo":
            if p.nivel < 3 and round(p.t / dt) % 2 == 0:
                p.nivel += 1
            pe0 = p.y + CEL * (1 + p.baixo())  # o pé da pétala antes e depois
            self._mexer(p, dt)
            pe1 = p.y + CEL * (1 + p.baixo())
            for x0, x1, yp in POUSOS:
                if pe0 < yp <= pe1 and x0 <= p.x <= x1:
                    if p.sorte < 0.5:  # deitada, com a última linha logo acima do piso
                        p.estado, p.desenho = "pousada", DEITADA[p.peq]
                        p.y = (yp / CEL - 1 - p.baixo()) * CEL + 0.5
                        p.espera = 1.2 + p.sorte * 5.0  # 1,2 … 3,7 s deitada
                    break
            x, y = p.celula()
            if (p.y > PALCO_LIM[3] + 2 * CEL or p.x > PALCO_LIM[2] + 3 * CEL
                    or p.x < PALCO_LIM[0] - 3 * CEL):
                self.petalas[i] = None
            elif not visiveis(x, y, p.forma()) and self._sob_card(p):
                self.petalas[i] = None  # atrás de um card: não volta a aparecer
        elif p.estado == "pousada":
            p.espera -= dt
            if p.espera <= 1e-9:
                p.estado, p.espera = "sumindo", 0.0
        else:  # sumindo: 3 degraus de 0,3 s
            p.espera += dt
            if p.espera >= 0.3 - 1e-9:
                p.espera = 0.0
                p.nivel -= 1
                if p.nivel <= 0:
                    self.petalas[i] = None

    @staticmethod
    def _sob_card(p: Petala) -> bool:
        ocultos()
        return any(x0 <= p.x <= x1 and y0 <= p.y <= y1 for x0, y0, x1, y1 in _CARDS)

    def _passo_vagalume(self, i: int, v: Vagalume) -> None:
        v.mover(self.t)
        ligado = self.noite > LIMIAR_NOITE[i]
        if self.t >= v.troca:
            acesos = sum(1 for o in self.vagalumes if o.aceso)
            v.aceso = (not v.aceso) and ligado and acesos < MAX_ACESOS
            v.troca = self.t + (self.rng.uniform(1.8, 4.5) if v.aceso else self.rng.uniform(1.0, 4.0))
        if not ligado:
            v.aceso = False
        alvo = 3 if v.aceso else 0
        v.sub += 1
        # acende um degrau a cada 0,2 s e apaga um a cada 0,3 s
        if v.nivel != alvo and v.sub >= (2 if alvo > v.nivel else 3):
            v.sub = 0
            v.nivel += 1 if alvo > v.nivel else -1

    def _passo(self) -> None:
        r = self.rng
        self.t += PASSO
        if self.rajada is None and self.t >= self.prox_rajada:
            self.rajada = (self.t, r.uniform(*RAJADA_DURACAO))
            for _ in range(2):  # a rajada arranca umas pétalas da copa
                self._nascer()
        elif self.rajada is not None and self.t > sum(self.rajada):
            self.rajada = None
            self.prox_rajada = self.t + r.uniform(*RAJADA_INTERVALO)
        lim, a, b = RAJADA if self.rajada is not None else CALMO
        if self.t >= self.prox_nascer:
            if self.vivas() < lim:
                self._nascer()
            self.prox_nascer = self.t + r.uniform(a, b)
        for i, p in enumerate(self.petalas):
            if p is not None:
                self._passo_petala(i, p)
        for i, v in enumerate(self.vagalumes):
            self._passo_vagalume(i, v)

    # -- o que aparece

    def _ver(self, k: tuple) -> tuple[tuple | None, list]:
        tipo, i = k
        if tipo == "p":
            p = self.petalas[i]
            if p is None or p.nivel <= 0:
                return None, []
            cx, cy = p.celula()
            return (cx, cy, p.peq, p.desenho, p.espelho, p.nivel, self.tom), visiveis(cx, cy, p.forma())
        v = self.vagalumes[i]
        if v.nivel <= 0:
            return None, []
        cx, cy = math.floor(v.x / CEL), math.floor(v.y / CEL)
        return (cx, cy, v.nivel), visiveis(cx, cy, _FORMA_VAGALUME)

    def avancar(self, mono: float, sky) -> bool:
        """Simula até o passo de ``mono`` (uma vez por passo) e marca as vagas que mudaram."""
        faixa = vivo_tecnica.faixa_passos(self.passo, mono, FPS, AQUECER_S, MAX_ATRASO)
        if faixa is None:
            return False
        self.passo, alvo = faixa
        self.noite, self.tom = noite(sky), tom(sky)
        while self.passo < alvo:
            self.passo += 1
            self._passo()
        mudas: list[tuple] = []
        for k, vs in self.vistos.items():
            chave, cels = self._ver(k)
            if not cels:
                chave = None
            nova = caixa(cels)
            if chave != vs.chave:
                u = _unir(vs.caixa, nova)
                vs.mudou = True
                if u is not None:
                    mudas.append((k, u))
                vs.sujo = []
            else:
                vs.mudou = False
                vs.sujo = [] if nova is None else [_rectf(nova)]
            vs.chave, vs.cels, vs.caixa = chave, cels, nova
        if mudas:  # as que mudaram perto uma da outra: 1 retângulo (no 1º do grupo)
            cxs = [c for _, c in mudas]
            for g in juntar(cxs):
                u = cxs[g[0]]
                for j in g[1:]:
                    u = _unir(u, cxs[j])
                self.vistos[mudas[g[0]][0]].sujo = [_rectf(u)]
                for j in g[1:]:  # os outros dizem só o seu (dentro do do grupo)
                    self.vistos[mudas[j][0]].sujo = [_rectf(cxs[j])]
        self.vivo = any(p is not None for p in self.petalas) or any(
            v.nivel > 0 or v.aceso or self.noite > LIMIAR_NOITE[i] for i, v in enumerate(self.vagalumes))
        return True

    def prazo(self, mono: float) -> float:
        """Próximo passo se há algo vivo; senão o próximo nascimento (nada a repintar até lá)."""
        prox = vivo_tecnica.prox_passo(self.passo, FPS)
        if self.vivo:
            return max(prox, mono + 0.001)
        return max(prox, mono + max(0.0, self.prox_nascer - self.t))

    def consumir(self, k: tuple) -> bool:
        vs = self.vistos[k]
        m, vs.mudou = vs.mudou, False
        return m

    # -- pintura

    def pintar(self, p: QPainter, k: tuple) -> None:
        vs = self.vistos[k]
        if not vs.cels:
            return
        t = p.worldTransform()
        s, ox, oy = t.m11() or 1.0, t.dx(), t.dy()
        petala = k[0] == "p"
        nivel = vs.chave[5] if petala else vs.chave[2]
        p.save()
        p.resetTransform()  # o recorte do palco continua valendo
        soma = []
        for gx, gy, ch in vs.cels:
            c = cor_petala(ch, vs.chave[6], nivel) if petala else cor_vagalume(ch, nivel)
            if c is None:
                continue
            x0, y0 = round(ox + gx * CEL * s), round(oy + gy * CEL * s)
            r = QRect(x0, y0, round(ox + (gx + 1) * CEL * s) - x0, round(oy + (gy + 1) * CEL * s) - y0)
            if petala or ch == "N":
                p.fillRect(r, c)
            else:
                soma.append((r, c))
        if soma:  # o halo soma luz ao que está embaixo (sem cinza de alfa sobre o roxo)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            for r, c in soma:
                p.fillRect(r, c)
        p.restore()


class Vaga:
    """Uma partícula possível (``palco.Elemento``): só ela repinta quando muda."""

    camada = "cima"

    def __init__(self, sis: Sistema, k: tuple) -> None:
        self.sis, self.k = sis, k

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        self.sis.avancar(mono, sky)
        return self.sis.consumir(self.k), self.sis.prazo(mono)

    def rects(self) -> list[QRectF]:
        return list(self.sis.vistos[self.k].sujo)

    def paint(self, p: QPainter, mono: float, sky) -> None:
        self.sis.pintar(p, self.k)

    def __repr__(self) -> str:
        return f"Vaga{self.k}"


def criar(rng: random.Random | None = None) -> list[Vaga]:
    """As vagas (8 pétalas, depois 4 vagalumes), todas na mesma simulação."""
    sis = Sistema(rng)
    return [Vaga(sis, k) for k in sis.vistos]


__all__ = ["CEL", "FPS", "POUSOS", "Petala", "Sistema", "Vaga", "Vagalume", "ZONAS", "criar", "juntar",
           "noite", "tom", "visiveis"]

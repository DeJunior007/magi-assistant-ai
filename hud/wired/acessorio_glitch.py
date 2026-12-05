"""A3 do SDD condessa-acessorios: o GLITCH da Capri como magia do Cyberpunk 2077 (P/67, aprovado), com o corpo
inteiro glitchando (pedido de 2026-12-04: "o glitch deveria afetar o boneco todo, não só levantar os bagulhos
pontiagudos").

``MagiaGlitch`` é a ``acessorio_magia.Magia`` com a mesma linha do tempo (entrar 3,0 s, sair 2,0 s,
30 quadros/s, clarão, estouro e estrelinhas no fim); no lugar do pontilhado Bayer e das faíscas em espiral,
o corpo inteiro passa pelo ``compor``:

| fase | t (entrar) | o que se vê |
|---|---|---|
| aviso | 0–0,6 s | o corpo começa a falhar: fatias finas, um tranco de canal, linhas rosa |
| troca | 0,6–1,7 s | o visual novo entra por **faixas horizontais** sorteadas; o corpo todo no glitch forte |
| acalma | 1,7–2,25 s | o glitch rareia |
| tcham | 2,25–3,0 s | clarão, um eco curto, estouro e estrelinhas |

O glitch do corpo, a cada passo (2 quadros, 15/s, aos trancos), tudo sorteado de (semente, passo):

- **pulo**: o corpo inteiro sobe ou desce uns px;
- **colunas**: faixas verticais do corpo deslizam para cima ou para baixo;
- **canais**: o vermelho do corpo vai para um lado e o azul para o outro (no corpo todo ou numa faixa);
- **fatias** e **rasgos**: faixas horizontais finas (e umas grossas) andam para o lado, com a sombra de cor;
- **blocos corrompidos**: pedaço copiado de outro lugar, mosaico, cor estourada, ruído ou buraco;
- **buracos de linha** e **borrão**: linhas inteiras somem e a borda escorre para o lado (silhueta quebrada);
- **trava**: às vezes o passo repete o anterior (o quadro "congela" e depois pula).

As lascas pontudas de antes viraram **lasquinhas** de 1–2 px que pulam da borda (detalhe pequeno).
``NIVEIS`` tem as duas intensidades da prévia; ``NIVEL`` vale para a magia e ``PULSO_NIVEL`` para o glitch
curto.

A faixa que acabou de trocar pula para o lado, pisca entre os dois visuais e ganha a sombra vermelha/verde.

Sair é o caminho contrário de 2,25 s a 0, sem o tcham. ``Pulso`` é o glitch curto com o visual já vestido
(0,3–0,5 s, a cada 40–120 s), no molde do ``acessorio_vivo.Vibra``.

Tudo sai de (semente, quadro): o mesmo instante repinta igual. O desenho cabe sempre no canvas do quadro
com a margem ``MARGEM`` (a caixa suja do ator).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np
from PySide6.QtGui import QColor, QImage

from . import acessorio_magia as magia

IDS = frozenset({"cyberpunk"})      # os acessórios cuja magia é o glitch
VERM, VERDE, ROSA, ESCURO, CIANO = "#ec141e", "#10b048", "#ff4f97", "#14101c", "#5ef6ff"
CORES = (VERM, VERDE, ROSA)         # o estouro e as estrelinhas do tcham
MARGEM = (40, 24, 40, 14)           # px do quadro: esquerda, cima, direita, baixo
PASSO_Q = 2                         # o glitch muda a cada 2 quadros (15/s): é aos trancos
FRENTE = 0.12                       # a fração da troca em que a faixa nova ainda falha
SAIDA_T = magia.SURGIR[1]           # a saída começa aqui na linha do tempo da entrada (sem o tcham)
ECO = (2.38, 2.62)
LASCAS_TCHAM = (2.25, 2.35, 2.8)    # abre, cheio, recolhido


@dataclass(frozen=True)
class Intensidade:
    """Quanto de cada falha por passo com força 1 (contagens) e até onde vai (px do quadro)."""
    fatias: int         # faixas finas deslocadas
    desloc: int         # px do deslocamento das fatias
    rasgos: int         # faixas grossas deslocadas
    rasgo: int          # px do deslocamento dos rasgos
    canal: int          # px da separação de canais
    canal_todo: float   # chance, por passo, de o corpo todo separar os canais
    blocos: int         # blocos corrompidos
    bloco: int          # lado máximo do bloco
    buracos: int        # linhas que somem
    borrao: int         # bordas que escorrem
    colunas: int        # faixas verticais que deslizam
    pulo: int           # px do pulo do corpo inteiro
    trava: float        # chance de o passo repetir o anterior
    linhas: int         # linhas finas de 1 px
    lascas: int         # lasquinhas de 1–2 px na borda


#: 1 = forte (o dobro de antes, o corpo inteiro falha); 2 = máximo (o corpo quase se desmancha no pico)
NIVEIS = {
    1: Intensidade(fatias=12, desloc=10, rasgos=1, rasgo=16, canal=2, canal_todo=0.35, blocos=8, bloco=16,
                   buracos=2, borrao=1, colunas=1, pulo=2, trava=0.18, linhas=10, lascas=10),
    2: Intensidade(fatias=18, desloc=16, rasgos=3, rasgo=28, canal=4, canal_todo=0.6, blocos=16, bloco=24,
                   buracos=5, borrao=3, colunas=3, pulo=4, trava=0.25, linhas=14, lascas=16),
}
NIVEL = 2                           # a magia de vestir
PULSO_NIVEL = 1                     # o glitch curto (mais curto e um nível abaixo)

PULSO_S = (0.3, 0.5)
PULSO_INTERVALO_S = (40.0, 120.0)
PULSO_FORCA = 0.8


@dataclass(frozen=True)
class Estado:
    quadro: int
    forca: float = 0.0      # 0…1: quanto o corpo falha
    cacos: float = 0.0      # 0…~1,1: quantas lasquinhas pulam da borda
    troca: float = 1.0      # 0 = o visual de antes, 1 = o novo
    clarao: bool = False
    nivel: int = 0          # ``NIVEIS``; 0 = ``NIVEL``

    @property
    def parado(self) -> bool:
        return self.troca >= 1.0 and self.forca <= 0 and self.cacos <= 0 and not self.clarao


def _rampa(t: float, pontos: tuple[tuple[float, float], ...]) -> float:
    return float(np.interp(t, [p[0] for p in pontos], [p[1] for p in pontos]))


def _forca(t: float) -> float:
    return _rampa(t, ((0.0, 0.0), (0.1, 0.3), (0.6, 0.6), (0.85, 1.0), (1.7, 1.0), (SAIDA_T, 0.0)))


def _cacos(t: float) -> float:
    return _rampa(t, ((0.25, 0.0), (0.5, 1.08), (0.6, 0.95), (0.8, 1.0), (1.75, 1.0), (SAIDA_T, 0.0)))


class MagiaGlitch(magia.Magia):
    def __post_init__(self):
        super().__post_init__()
        self.limiar = limiares(self.semente)

    def t(self, mono: float) -> float:
        d = min(max(mono - self.t0, 0.0), self.duracao)
        return d if self.entrando else SAIDA_T * (1.0 - d / magia.SAIR_S)

    def estrela(self, mono: float):
        return None

    def particulas(self, mono: float, centro, raio):
        return []

    def estado(self, mono: float) -> Estado:
        q = self.quadro(mono)
        t = self.t(self.t0 + (q + 1e-6) * magia.QUADROS_S)
        forca, cacos = _forca(t), _cacos(t)
        if self.entrando and t >= SAIDA_T:
            a, b, c = LASCAS_TCHAM
            cacos = _rampa(t, ((a, 0.0), (b, 1.1), (c, 0.0)))
            forca = 0.5 if ECO[0] <= t < ECO[1] else 0.0
        a, b = magia.ROUPA
        return Estado(q, forca, cacos, min(1.0, max(0.0, (t - a) / (b - a))), self.clarao(mono))


class Pulso:
    """O glitch curto de vez em quando, com o visual vestido (relógio injetado)."""

    def __init__(self, mono: float, semente: int = 0) -> None:
        self._rnd = random.Random(semente)
        self.semente = semente
        self.inicio: float | None = None
        self.dura = 0.0
        self.proximo = mono + self._rnd.uniform(*PULSO_INTERVALO_S)

    def disparar(self, mono: float) -> None:
        self.inicio, self.dura = mono, self._rnd.uniform(*PULSO_S)
        self.semente = self._rnd.randrange(1 << 16)

    def tick(self, mono: float) -> None:
        if self.inicio is not None and mono - self.inicio >= self.dura:
            self.inicio = None
            self.proximo = mono + self._rnd.uniform(*PULSO_INTERVALO_S)
        if self.inicio is None and mono >= self.proximo:
            self.disparar(mono)

    def ativo(self, mono: float) -> bool:
        return self.inicio is not None and 0.0 <= mono - self.inicio < self.dura

    def prazo(self, mono: float) -> float:
        return mono + magia.QUADROS_S if self.ativo(mono) else self.proximo

    def estado(self, mono: float) -> Estado | None:
        if not self.ativo(mono):
            return None
        q = int((mono - self.inicio) / magia.QUADROS_S)
        u = q * magia.QUADROS_S / self.dura
        f = PULSO_FORCA * (0.5 + 0.5 * math.sin(math.pi * min(1.0, u)))
        return Estado(q, f, 0.6 * f, nivel=PULSO_NIVEL)


# ---------------------------------------------------------------- o desenho


def _rng(semente: int, *chave: int) -> np.random.Generator:
    return np.random.default_rng((semente & 0xffffffff, *chave))


def limiares(semente: int, linhas: int = 512) -> np.ndarray:
    """Por linha do quadro, o ponto da troca (0…1) em que ela passa ao visual novo, em faixas de 3–9 px."""
    rng, out, y = _rng(semente, 1), np.empty(linhas), 0
    while y < linhas:
        h = int(rng.integers(3, 10))
        out[y:y + h] = rng.uniform(0.02, 1.0 - FRENTE)
        y += h
    return out


def passo(quadro: int, semente: int, trava: float) -> int:
    """O passo do sorteio no ``quadro``: anda a cada ``PASSO_Q`` quadros e, às vezes, repete o anterior (o
    glitch "congela" uns quadros e depois pula)."""
    p = quadro // PASSO_Q
    k = 0
    while k < 3 and p - k > 0 and _rng(semente, 6, p - k).random() < trava:
        k += 1
    return p - k


def _cor(hexa: str) -> tuple[int, int, int, int]:
    c = QColor(hexa)
    return c.red(), c.green(), c.blue(), 255


_VERM, _VERDE, _ROSA, _ESCURO, _CIANO = map(_cor, (VERM, VERDE, ROSA, ESCURO, CIANO))
_BRANCO = (255, 255, 255, 255)
_PALETA = np.array([_ESCURO, _VERM, _ROSA, _VERDE, _CIANO, _BRANCO], np.uint8)


def _deslocar(a: np.ndarray, dx: int) -> np.ndarray:
    """As linhas de ``a`` andam ``dx`` px; o que entra pelo lado é vazio."""
    out = np.zeros_like(a)
    if dx > 0:
        out[:, dx:] = a[:, :-dx]
    elif dx < 0:
        out[:, :dx] = a[:, -dx:]
    else:
        out[:] = a
    return out


def _deslocar_v(a: np.ndarray, dy: int) -> np.ndarray:
    """As colunas de ``a`` andam ``dy`` px (para baixo se positivo); o que entra é vazio."""
    out = np.zeros_like(a)
    if dy > 0:
        out[dy:] = a[:-dy]
    elif dy < 0:
        out[:dy] = a[-dy:]
    else:
        out[:] = a
    return out


def _canais(a: np.ndarray, ys: slice, d: int = 3) -> None:
    """A sombra do canal fora do lugar: vermelha para a esquerda, verde para a direita da silhueta."""
    f = a[ys]
    op = f[..., 3] > 0
    f[_deslocar(op, -d) & ~op] = _VERM
    f[_deslocar(op, d) & ~op] = _VERDE


def separar(a: np.ndarray, d: int) -> np.ndarray:
    """Separação RGB: o vermelho anda ``d`` px para a esquerda, o azul ``d`` para a direita, o verde fica.
    Onde só um canal chega, o pixel é daquele canal (as franjas coloridas); sem misturar com o fundo."""
    if d <= 0:
        return a
    r, b = _deslocar(a, -d), _deslocar(a, d)
    ar, ag, ab = r[..., 3] > 0, a[..., 3] > 0, b[..., 3] > 0
    out = np.zeros_like(a)
    out[..., 0] = np.where(ar, r[..., 0], 0)
    out[..., 1] = np.where(ag, a[..., 1], 0)
    out[..., 2] = np.where(ab, b[..., 2], 0)
    out[..., 3] = np.maximum(np.maximum(np.where(ar, r[..., 3], 0), np.where(ag, a[..., 3], 0)),
                             np.where(ab, b[..., 3], 0))
    return out


def _faixas(m: np.ndarray) -> list[slice]:
    """Os trechos seguidos de True."""
    b = np.flatnonzero(np.diff(np.concatenate(([0], m.astype(np.int8), [0]))))
    return [slice(int(i), int(j)) for i, j in zip(b[::2], b[1::2], strict=True)]


def lascas(caixa: tuple[int, int, int, int], abre: float, semente: int, p: int, n: int, w: int, h: int
           ) -> list[tuple[tuple[int, int, int, int], int, int, int]]:
    """As lasquinhas (cor, x, y, lado 1–2 px) que pulam da borda da figura (``caixa`` = x0, y0, x1, y1 no
    canvas w×h): ``n × abre`` delas, cada uma num ângulo fixo, saindo 2–14 px e tremendo a cada passo."""
    x0, y0, x1, y1 = caixa
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    fixo, treme = _rng(semente, 2), _rng(semente, 3, p)
    out = []
    for k in range(round(n * min(abre, 1.2))):
        ang = fixo.uniform(0, 2 * math.pi)
        fora = fixo.uniform(2, 14) * min(1.0, abre) + treme.uniform(-1.5, 1.5)
        x = cx + (rx + fora) * math.cos(ang)
        y = cy + (ry * 0.9 + fora) * math.sin(ang)
        lado = 2 if fixo.random() < 0.4 else 1
        x, y = min(w - 2, max(0, round(x))), min(h - 2, max(0, round(y)))
        cor = (_VERM, _VERDE, _CIANO)[k % 3]
        out.append((cor, x, y, lado))
    return out


def compor(antes: QImage, depois: QImage, e: Estado, semente: int, limiar: np.ndarray | None = None
           ) -> QImage:
    """O corpo no meio do glitch, no canvas do quadro com ``MARGEM``: o corpo (as faixas já trocadas mostram
    ``depois``) e, por cima, o glitch do corpo inteiro (ver o topo do módulo)."""
    if e.clarao:
        depois = magia.pontilhar_visual(antes, depois, magia.NIVEIS, None, True)
    corpo = magia._np(depois)
    h0, w0 = corpo.shape[:2]
    me, mc, md, mb = MARGEM
    w, h = w0 + me + md, h0 + mc + mb
    iv = NIVEIS[e.nivel or NIVEL]
    ps = passo(e.quadro, semente, iv.trava if e.forca > 0 else 0.0)
    frente = np.zeros(h0, bool)
    if e.troca < 1.0 and antes is not depois:
        a = magia._np(antes)
        lim = (limiares(semente) if limiar is None else limiar)[:h0]
        if a.shape == corpo.shape and len(lim) == h0:
            novo = lim <= e.troca if e.troca > 0 else np.zeros(h0, bool)
            frente = novo & (lim > e.troca - FRENTE)
            if ps % 2:                      # a faixa que acabou de trocar ainda falha
                novo = novo & ~frente
            corpo = np.where(novo[:, None, None], corpo, a)
    out = np.zeros((h, w, 4), np.uint8)
    out[mc:mc + h0, me:me + w0] = corpo
    linhas = np.flatnonzero((corpo[..., 3] > 0).any(1))
    if not len(linhas):
        return magia._qimage(out)
    cols = np.flatnonzero((corpo[..., 3] > 0).any(0))
    y0, y1, x0, x1 = (int(v) for v in (linhas[0] + mc, linhas[-1] + mc, cols[0] + me, cols[-1] + me))
    if e.forca <= 0 and e.cacos <= 0:
        return magia._qimage(out)

    rng, f = _rng(semente, 4, ps), max(0.0, e.forca)
    alto, largo = y1 - y0 + 1, x1 - x0 + 1

    def n(maximo: float) -> int:
        return int(maximo * f + rng.random()) if f > 0 else 0

    def sinal() -> int:
        return 1 if rng.random() < 0.5 else -1

    if f > 0 and rng.random() < 0.45 * f:   # o pulo do corpo inteiro
        out = _deslocar_v(out, sinal() * int(rng.integers(1, iv.pulo + 1)))
    for _ in range(n(iv.colunas)):          # faixas verticais deslizando
        cw = int(rng.integers(3, 6 + round(10 * f)))
        cx = x0 + int(rng.integers(0, max(1, largo - cw)))
        out[:, cx:cx + cw] = _deslocar_v(out[:, cx:cx + cw], sinal() * int(rng.integers(2, 4 + round(6 * f))))
    if f > 0 and rng.random() < iv.canal_todo * f:   # o corpo todo com os canais fora do lugar
        out = separar(out, max(1, round(iv.canal * f * rng.uniform(0.6, 1.0))))
    else:
        for _ in range(n(3)):
            y = y0 + int(rng.integers(0, alto))
            ys = slice(y, min(y1 + 1, y + int(rng.integers(4, 12 + round(20 * f)))))
            out[ys] = separar(out[ys], max(1, round(iv.canal * f)))
    for s in _faixas(frente):               # as faixas da troca pulam
        ys = slice(s.start + mc, s.stop + mc)
        out[ys] = _deslocar(out[ys], sinal() * int(rng.integers(3, 9)))
        _canais(out, ys)
    for _ in range(n(iv.fatias)):           # fatias finas deslocadas
        y = y0 + int(rng.integers(0, alto))
        ys = slice(y, min(y1 + 1, y + int(rng.integers(1, 4 + round(5 * f)))))
        out[ys] = _deslocar(out[ys], sinal() * int(rng.integers(2, 3 + round(iv.desloc * f))))
    for _ in range(n(iv.rasgos)):           # rasgos: faixas grossas que vão longe, com a sombra de cor
        y = y0 + int(rng.integers(0, alto))
        ys = slice(y, min(y1 + 1, y + int(rng.integers(6, 12 + round(14 * f)))))
        lo = iv.desloc // 2 + 2
        out[ys] = _deslocar(out[ys], sinal() * int(rng.integers(lo, max(lo + 1, 3 + round(iv.rasgo * f)))))
        _canais(out, ys, 2)
    for _ in range(n(iv.blocos)):           # blocos corrompidos
        bw = int(rng.integers(4, 6 + round((iv.bloco - 4) * f)))
        bh = int(rng.integers(3, 4 + round(iv.bloco * 0.5 * f)))
        y = y0 + int(rng.integers(0, max(1, alto - bh)))
        x = x0 + int(rng.integers(0, max(1, largo - bw)))
        b = out[y:y + bh, x:x + bw]
        r = rng.random()
        if r < 0.3:                         # pedaço do corpo de outro lugar (ao lado ou em cima)
            x2 = min(w - bw, max(0, x + sinal() * int(rng.integers(6, 20))))
            y2 = min(h - bh, max(0, y + int(rng.integers(-12, 13))))
            fonte = out[y2:y2 + bh, x2:x2 + bw].copy()
            v = fonte[..., 3] > 0
            b[v] = fonte[v]
        elif r < 0.5:                       # mosaico: células de 3–4 px com a cor do canto
            c = int(rng.integers(3, 5))
            hh, ww = b.shape[:2]
            cel = b[::c, ::c]
            b[:] = np.repeat(np.repeat(cel, c, 0), c, 1)[:hh, :ww]
        elif r < 0.68:                      # a cor estoura: só os tons da paleta do glitch, pela luz
            op = b[..., 3] > 0
            luz = (b[..., :3].astype(np.uint16).sum(-1) * len(_PALETA) // 766).clip(0, len(_PALETA) - 1)
            b[op] = _PALETA[luz[op]]
        elif r < 0.84:                      # ruído de cor cheia (passa da silhueta)
            pal = _PALETA[1:5]
            b[:] = pal[rng.integers(0, len(pal), b.shape[:2])]
            b[rng.random(b.shape[:2]) < 0.35] = 0
        else:                               # buraco
            b[:] = 0
    for _ in range(n(iv.buracos)):          # linhas inteiras que somem
        y = y0 + int(rng.integers(0, alto))
        out[y:y + int(rng.integers(1, 3))] = 0
    for _ in range(n(iv.borrao)):           # a borda escorre para o lado
        y = y0 + int(rng.integers(0, alto))
        ys = range(y, min(y1 + 1, y + int(rng.integers(1, 5))))
        lado, comp = sinal(), int(rng.integers(6, 10 + round(18 * f)))
        for yy in ys:
            xs = np.flatnonzero(out[yy, :, 3] > 0)
            if not len(xs):
                continue
            xb = int(xs[-1] if lado > 0 else xs[0])
            a0, a1 = (xb + 1, min(w, xb + 1 + comp)) if lado > 0 else (max(0, xb - comp), xb)
            out[yy, a0:a1] = out[yy, xb]
    for _ in range(n(iv.linhas)):           # linhas finas de 1 px, quase todas rosa
        y = y0 + int(rng.integers(0, alto))
        x = int(rng.integers(max(x0 - 28, 0), max(x0 - 27, min(x1 + 12, w - 20))))
        r = rng.random()
        cor = (_ROSA if r < 0.55 else _VERM if r < 0.72 else _CIANO if r < 0.86 else _VERDE if r < 0.95
               else _ESCURO)
        out[y, x:x + int(rng.integers(6, 24))] = cor
    if e.cacos > 0:                         # as lasquinhas, só onde não há corpo (pulam da borda para fora)
        for cor, x, y, lado in lascas((x0, y0, x1, y1), e.cacos, semente, ps, iv.lascas, w, h):
            b = out[y:y + lado, x:x + lado]
            b[b[..., 3] == 0] = cor
    return magia._qimage(out)


def itens(depois: QImage) -> list[tuple[int, int]]:
    """Onde piscam estrelinhas do tcham: os olhos e o emblema mais alto (a caveira) no quadro recolorido."""
    from .visual_recolor import VISUAIS
    v, a = VISUAIS["rebecca"], magia._np(depois)
    val = (a[..., 0].astype(np.uint32) << 16) | (a[..., 1].astype(np.uint32) << 8) | a[..., 2]
    out = []

    def meio(m: np.ndarray) -> None:
        ys, xs = np.nonzero(m)
        if len(ys) >= 4:
            out.append((int(np.median(xs)), int(np.median(ys))))

    op = a[..., 3] > 0
    olho = op & np.isin(val, [int(c, 16) for c in v["olho"][3:5]])
    xs = np.flatnonzero(olho.any(0))
    if len(xs) and xs[-1] - xs[0] > 14:     # os dois olhos à vista
        c = int(xs[0] + xs[-1]) // 2
        esq = olho.copy()
        esq[:, c:] = False
        meio(esq)
        meio(olho & ~esq)
    else:
        meio(olho)
    emb = op & np.isin(val, [int(c, 16) for c in v["emblema"][1:4]])
    ys, xs = np.nonzero(emb)
    if len(ys):                             # só o emblema mais alto, não a mediana de todos
        y, x = int(ys[0]), int(xs[0])
        alto = np.zeros_like(emb)
        alto[y:y + 14, max(0, x - 8):x + 9] = True
        meio(emb & alto)
    return out


__all__ = ["CORES", "Estado", "IDS", "Intensidade", "MARGEM", "MagiaGlitch", "NIVEIS", "Pulso", "compor",
           "itens", "lascas", "limiares", "passo", "separar"]

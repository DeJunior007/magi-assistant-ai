"""O teletransporte por **areia de glitch** (proposta de 2026-12-04; nada instalado sem o ok do Pedro).

Ela buga, os pixels se soltam e escorrem como areia, num fluxo, até outro ponto da tela, e se remontam lá
com o "tcham". A ideia vem da troca de cenário do santuário (``santuario_troca``: muda pixel a pixel, em
pontilhado): aqui o pontilhado Bayer decide a ordem em que os grãos se soltam.

| fase | t | o que se vê |
|---|---|---|
| buga (antecipação) | 0–0,40 s | o glitch forte (``acessorio_glitch``) no corpo parado |
| solta | 0,30–1,05 s | os grãos se soltam da cabeça para os pés, em pontilhado; o resto segue glitchando |
| fluxo | ~0,3–1,8 s | cada grão entra no fio de areia (um arco por cima das cabeças) e voa até lá |
| remonta | ~0,9–1,8 s | os grãos assentam dos pés para a cabeça; o que acabou de assentar brilha em ciano |
| tcham | fim + 0,55 s | clarão branco (2 quadros), um tranco de canais (1), estrelinhas e lasquinhas |

Tudo em **px do quadro** (a grade do sprite; o ator multiplica pela escala inteira ``k``), num canvas que
cobre a origem, o destino e o arco. Cada grão é 1 px do sprite (a cor de antes no voo; a de depois ao
assentar). As tabelas (posições, cores, tempos) saem uma vez, na partida; cada quadro só calcula onde os
grãos em voo estão (numpy, sem laço por grão) e espalha no canvas.

Por que em tempo real e não em cache: a origem e o destino mudam (qualquer par de pontos, qualquer tela) e
60 quadros do canvas (~600×700 px RGBA) dariam ~100 MB, o dobro do teto de quadros (48 MB). Em tempo real
são ~1 MB de tabelas e alguns ms por quadro, só durante os ~2 s.

**Qualquer desenho, duas cores** (SDD ``santuario-cenario-inteiro``, D1 e D2): ``cores`` diz a areia.
``GLITCH`` é a de sempre (o corpo buga, os grãos tingidos de vermelho, verde e ciano, o tranco de canais e
as lasquinhas): só com a roupa do Cyberpunk ativa. ``LILAS`` é a da magia da troca de cenário
(``santuario_troca``): nada buga, o pedaço que vai soltar acende em lilás, os grãos tingidos e as
estrelinhas nas cores da magia. Os pets usam o mesmo efeito com o desenho deles; ``depois=None`` é só sumir
(o grão sobe e some no ar, sem chegar a lugar nenhum: o pet que não existe no cenário novo).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from PySide6.QtGui import QImage

from . import acessorio_glitch as glitch
from . import acessorio_magia as magia

QUADROS_S = 1 / 30
BUGA = (0.0, 0.40)
SOLTA = (0.30, 1.05)
VOO_S = (0.60, 0.90)        # o voo de cada grão: perto → longe
GRAO = 2                    # o grão é um bloco de 2×2 px do sprite (lido a 1:1; 1 px some no fundo)
CLAREIA = 0.3               # no voo, o grão clareia esta fração para o branco (a areia "acesa")
TCHAM_S = 0.55
CLARAO_Q = 2                # quadros do clarão branco
ACESO_S = 0.08              # o grão que acabou de assentar brilha
ESCORRE = 4                 # com que pressa o grão deixa o lugar dele e entra no fio (maior = fio mais fino)
FIO = 2.5                   # px de meia-largura do fio de areia
ONDA = 2.0                  # px da ondulação do fio
SUAVE = 0.35                # quanto do voo é com entrada e saída suaves (o resto é reto: o fio fica cheio)
MARGEM = 24                 # px do canvas em volta de tudo
TINGE = 5                   # 1 em cada TINGE grãos voa na cor do glitch (vermelho, verde, ciano)
ESTRELA = (1, 2, 3, 2, 1)   # braço da estrelinha do tcham, por passo de 2 quadros
N_ESTRELAS = 7


SOME_SOBE = (40.0, 110.0)   # px do quadro que o grão sobe ao sumir (``depois=None``)
ACENDE_S = 0.12             # (lilás) o pedaço que vai soltar acende antes


def _rgba(cor: str) -> tuple[int, int, int, int]:
    c = cor.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255


@dataclass(frozen=True)
class Cores:
    """A cor da areia: os grãos tingidos (1 em ``TINGE``), o que acabou de assentar (aceso), as estrelinhas do
    tcham e se o corpo buga (o glitch, o tranco de canais e as lasquinhas)."""

    tinge: tuple[tuple[int, int, int, int], ...]
    aceso: tuple[int, int, int, int]
    tcham: tuple[tuple[int, int, int, int], ...]
    glitch: bool = False
    nome: str = field(default="", compare=False)


GLITCH = Cores((glitch._VERM, glitch._VERDE, glitch._CIANO), glitch._CIANO,
               (glitch._BRANCO, glitch._CIANO, glitch._ROSA, glitch._VERDE), True, "glitch")
#: a cor da magia da troca de cenário (``santuario_troca.COR_BRILHO`` e ``CORES_ESTRELA``)
LILAS = Cores(tuple(map(_rgba, ("#e9b8ff", "#c9a8ff", "#ffd6f4"))), _rgba("#e9b8ff"),
              tuple(map(_rgba, ("#ffffff", "#ffd6f4", "#c9a8ff"))), False, "lilas")


def _bayer(h: int, w: int) -> np.ndarray:
    return np.tile(magia.BAYER, (h // magia.LADO + 1, w // magia.LADO + 1))[:h, :w] / magia.NIVEIS


def _suave(u: np.ndarray) -> np.ndarray:
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(u, 0.0, 1.0))


@dataclass(frozen=True)
class Quadro:
    imagem: QImage
    x: int          # canto do canvas em px do quadro (multiplicar por k e somar a origem do ator)
    y: int
    caixa: tuple[int, int, int, int]   # x0, y0, x1, y1 do que tem desenho, em px da imagem (a caixa suja)


class Teleporte:
    """Um teletransporte em curso. ``antes``/``depois``: o quadro dela (com o visual) na origem e o que ela
    mostra ao chegar; ``a``/``b``: o canto do quadro (px do sprite, na grade da tela ÷ k) na origem e no
    destino. Relógio injetado (``t0``). ``cores``: ``GLITCH`` (o de sempre) ou ``LILAS`` (a magia da troca);
    ``depois=None``: só some (``b`` é ignorado). Um desenho vazio dá ``ValueError``."""

    def __init__(self, antes: QImage, a: tuple[int, int], depois: QImage | None, b: tuple[int, int] | None,
                 t0: float, semente: int = 0, cores: Cores = GLITCH) -> None:
        self.t0, self.semente, self.cores = t0, semente, cores
        self.some = depois is None
        self._antes = magia._np(antes)
        if self.some:
            depois, b = antes, a
        self._depois = magia._np(depois)
        if not (self._antes[..., 3] > 0).any() or not (self._depois[..., 3] > 0).any():
            raise ValueError("teletransporte de um desenho vazio")
        ha, wa = self._antes.shape[:2]
        hb, wb = self._depois.shape[:2]
        opa, opb = self._antes[..., 3] > 0, self._depois[..., 3] > 0
        # o canvas: origem, destino e o arco, com margem
        pe_a = np.array([a[0] + wa / 2, a[1] + self._pe(opa)], float)
        pe_b = np.array([b[0] + wb / 2, b[1] + self._pe(opb)], float)
        if self.some:   # o fio sobe dos pés até acima da cabeça, e acaba no ar
            pe_b = np.array([pe_a[0], a[1] + self._topo(opa) - SOME_SOBE[1]], float)
        dist = float(np.hypot(*(pe_b - pe_a)))
        arco = max(40.0, 0.22 * dist)
        dx = pe_b[0] - pe_a[0]
        # o fio: sai dos pés de lá, sobe num arco por cima das duas cabeças e chove nos pés de cá (a areia
        # assenta de baixo para cima)
        alto = min(a[1] + self._topo(opa), b[1] + self._topo(opb)) - 0.35 * arco - 20
        c1 = np.array([pe_a[0] + 0.3 * dx, alto])
        c2 = np.array([pe_b[0] - 0.3 * dx, alto])
        self._fio = (pe_a, c1, c2, pe_b)
        topo_arco = min(pe_a[1], pe_b[1], c1[1], c2[1]) - FIO - ONDA
        x0 = math.floor(min(a[0], b[0], c1[0], c2[0])) - MARGEM - glitch.MARGEM[0]
        y0 = math.floor(min(a[1], b[1], topo_arco)) - MARGEM - glitch.MARGEM[1]
        x1 = math.ceil(max(a[0] + wa, b[0] + wb, c1[0], c2[0])) + MARGEM + glitch.MARGEM[2]
        y1 = math.ceil(max(a[1] + ha, b[1] + hb)) + MARGEM + glitch.MARGEM[3]
        self.x, self.y, self.w, self.h = x0, y0, x1 - x0, y1 - y0
        canto = np.array([x0, y0], float)
        self._fio = tuple(v - canto for v in self._fio)   # tudo em px do canvas daqui em diante
        self._a = (a[0] - x0, a[1] - y0)
        self._b = (b[0] - x0, b[1] - y0)
        rng = np.random.default_rng((semente & 0xffffffff, 77))
        # os grãos: um por célula GRAO×GRAO com algo opaco, na cor de um pixel opaco dela
        ya, xa, cel_a = self._celulas(opa)
        yb, xb, cel_b = self._celulas(opb)
        # a ordem em que soltam: da cabeça para os pés, em pontilhado (como a troca do santuário)
        ca_, cb_ = ha // GRAO + 1, wa // GRAO + 1
        ka = 0.72 * (ya - ya.min()) / max(1, np.ptp(ya)) + 0.28 * _bayer(ca_, cb_)[ya // GRAO, xa // GRAO]
        ka += rng.uniform(0, 0.04, len(ka))
        oa = np.argsort(ka, kind="stable")
        # a ordem em que assentam: dos pés para a cabeça, em pontilhado
        ca_, cb_ = hb // GRAO + 1, wb // GRAO + 1
        kb = 0.72 * (yb.max() - yb) / max(1, np.ptp(yb)) + 0.28 * _bayer(ca_, cb_)[yb // GRAO, xb // GRAO]
        kb += rng.uniform(0, 0.04, len(kb))
        ob = np.argsort(kb, kind="stable")
        n = max(len(oa), len(ob))                # todo pixel de lá sai e todo pixel de cá chega
        ia = oa[(np.arange(n) * len(oa)) // n]
        ib = ob[(np.arange(n) * len(ob)) // n]
        self.n = n
        self._src = np.stack([xa[ia] + self._a[0], ya[ia] + self._a[1]], 1).astype(np.float32)
        self._dst = np.stack([xb[ib] + self._b[0], yb[ib] + self._b[1]], 1).astype(np.float32)
        if self.some:   # cada grão sobe um pouco, de lado, e some no ar antes de chegar
            self._dst = (self._fio[3] + np.stack([rng.uniform(-40, 40, n), rng.uniform(-30, 30, n)], 1)
                         ).astype(np.float32)
            self._some = rng.uniform(0.35, 0.95, n).astype(np.float32)
        cor = self._antes[ya[ia], xa[ia]].astype(np.uint16)
        cor[:, :3] += ((255 - cor[:, :3]) * CLAREIA).astype(np.uint16)
        self._cor_a = cor.astype(np.uint8)
        self._cor_a[:, 3] = 255
        self._cor_b = self._depois[yb[ib], xb[ib]].copy()
        self._cor_b[:, 3] = 255
        tinge = np.arange(n) % TINGE == 0
        cores_t = np.array(cores.tinge, np.uint8)
        self._cor_a[tinge] = cores_t[rng.integers(0, len(cores_t), int(tinge.sum()))]
        u = np.arange(n) / max(1, n - 1)
        self._solta = (SOLTA[0] + (SOLTA[1] - SOLTA[0]) * u).astype(np.float32)
        voo = VOO_S[0] + (VOO_S[1] - VOO_S[0]) * min(1.0, dist / 900.0)
        self._voo = (voo * rng.uniform(0.88, 1.12, n)).astype(np.float32)
        self._assenta = self._solta + self._voo
        self._faixa = rng.uniform(-1, 1, n).astype(np.float32)      # a raia de cada grão no fio
        self._fase = rng.uniform(0, 2 * math.pi, n).astype(np.float32)
        # por pixel: quando solta de lá (o mais cedo) e quando assenta cá (o mais tarde, sem buraco)
        sai = np.full(cel_a.shape, np.inf, np.float32)
        np.minimum.at(sai, (ya[ia] // GRAO, xa[ia] // GRAO), self._solta)
        self._quando_sai = np.repeat(np.repeat(sai, GRAO, 0), GRAO, 1)[:ha, :wa]
        chega = np.full(cel_b.shape, np.inf, np.float32)
        chega[yb[ib] // GRAO, xb[ib] // GRAO] = 0
        np.maximum.at(chega, (yb[ib] // GRAO, xb[ib] // GRAO), self._assenta)
        self._quando_chega = np.repeat(np.repeat(chega, GRAO, 0), GRAO, 1)[:hb, :wb]
        self.chegou = float(self._assenta.max())
        self._ultimo_solta = float(self._solta.max())
        self._primeiro_assenta = float(self._assenta.min())
        ys, xs = np.flatnonzero(opb.any(1)), np.flatnonzero(opb.any(0))
        self._caixa_b = ((b[0] - x0 + int(xs[0]), b[1] - y0 + int(ys[0]), b[0] - x0 + int(xs[-1]),
                          b[1] - y0 + int(ys[-1])) if len(ys) else None)
        self.duracao = self.chegou + TCHAM_S
        if self.some:
            self._primeiro_assenta = self.chegou = float("inf")
            self._caixa_b = None
            self.duracao = float((self._solta + self._voo * self._some).max())
        self._cache: tuple[int, Quadro] | None = None

    @staticmethod
    def _celulas(op: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """(y, x) de um pixel opaco por célula GRAO×GRAO (o canto, ou o primeiro opaco dela) e a grade
        das células com algo opaco."""
        h, w = op.shape
        ph, pw = -h % GRAO, -w % GRAO
        g = np.pad(op, ((0, ph), (0, pw))).reshape((h + ph) // GRAO, GRAO, (w + pw) // GRAO, GRAO)
        g = g.transpose(0, 2, 1, 3).reshape((h + ph) // GRAO, (w + pw) // GRAO, GRAO * GRAO)
        tem = g.any(-1)
        cy, cx = np.nonzero(tem)
        k = g[cy, cx].argmax(-1)            # o primeiro opaco da célula
        return cy * GRAO + k // GRAO, cx * GRAO + k % GRAO, tem

    def caixas(self) -> list[tuple[int, int, int, int]]:
        """O quadro dela lá e cá (x, y, w, h em px do canvas), com a margem do glitch: onde a frente do
        piso vai por cima (a areia no ar passa na frente de tudo)."""
        me, mc, md, mb = glitch.MARGEM
        ha, wa = self._antes.shape[:2]
        hb, wb = self._depois.shape[:2]
        return [(self._a[0] - me, self._a[1] - mc, wa + me + md, ha + mc + mb),
                (self._b[0], self._b[1], wb, hb)]

    @staticmethod
    def _topo(op: np.ndarray) -> float:
        ys = np.flatnonzero(op.any(1))
        return float(ys[0]) if len(ys) else 0.0

    @staticmethod
    def _pe(op: np.ndarray) -> float:
        ys = np.flatnonzero(op.any(1))
        return float(ys[-1]) if len(ys) else op.shape[0] - 1.0

    # -------------------------------------------------------- a linha do tempo

    def quadro_n(self, mono: float) -> int:
        return int(max(0.0, mono - self.t0) / QUADROS_S + 1e-6)

    def acabou(self, mono: float) -> bool:
        return mono - self.t0 >= self.duracao

    def chegando(self, mono: float) -> bool:
        """O primeiro grão já assentou cá (o lugar dela de verdade é o de cá)."""
        return mono - self.t0 >= self._primeiro_assenta

    def prazo(self, mono: float) -> float:
        return mono + QUADROS_S

    # -------------------------------------------------------- o desenho

    def _bezier(self, u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        p0, p1, p2, p3 = self._fio
        v = 1 - u
        b = (v ** 3)[:, None] * p0 + (3 * v * v * u)[:, None] * p1 + (3 * v * u * u)[:, None] * p2 \
            + (u ** 3)[:, None] * p3
        d = (3 * v * v)[:, None] * (p1 - p0) + (6 * v * u)[:, None] * (p2 - p1) \
            + (3 * u * u)[:, None] * (p3 - p2)
        return b, d

    def _posicoes(self, t: float, sel: np.ndarray) -> np.ndarray:
        s = np.clip((t - self._solta[sel]) / self._voo[sel], 0.0, 1.0)
        u = (1 - SUAVE) * s + SUAVE * _suave(s)      # sai e chega devagar, sem esvaziar o meio do fio
        espinha, d = self._bezier(u)
        pe_a, pe_b = self._fio[0], self._fio[3]
        # cada grão deixa o lugar dele (escorre para os pés) e, no fim, sai do fio para o lugar de cá
        sai, entra = (1 - u) ** ESCORRE, u ** ESCORRE
        pos = espinha + sai[:, None] * (self._src[sel] - pe_a) + entra[:, None] * (self._dst[sel] - pe_b)
        nrm = np.stack([-d[:, 1], d[:, 0]], 1)
        nrm /= np.maximum(np.hypot(nrm[:, 0], nrm[:, 1]), 1e-6)[:, None]
        meio = np.sin(np.pi * u)
        lado = FIO * self._faixa[sel] + ONDA * np.sin(2 * np.pi * (2.5 * u) + self._fase[sel])
        pos += (meio * lado)[:, None] * nrm
        # a areia cai um pouco antes de entrar no fio (a gravidade no começo)
        pos[:, 1] += 10.0 * np.sin(np.pi * np.clip(s * 2.0, 0, 1)) * (1 - u)
        return pos

    def quadro(self, mono: float) -> Quadro:
        q = self.quadro_n(mono)
        if self._cache is not None and self._cache[0] == q:
            return self._cache[1]
        r = self._desenhar(q * QUADROS_S)
        self._cache = (q, r)
        return r

    def _desenhar(self, t: float) -> Quadro:
        out = np.zeros((self.h, self.w, 4), np.uint8)
        q = int(t / QUADROS_S + 1e-6)
        me, mc = glitch.MARGEM[0], glitch.MARGEM[1]
        caixas = []                                         # o que foi desenhado (x0, y0, x1, y1)
        # 1) o que ainda está lá, glitchando (buga, e segue falhando enquanto se desfaz)
        if t < self._ultimo_solta:
            resto = self._antes.copy()
            resto[self._quando_sai <= t] = 0
            if self.cores.glitch:
                f = float(np.interp(t, (0.0, 0.08, BUGA[1], SOLTA[1]), (0.35, 0.8, 1.0, 0.6)))
                qi = magia._qimage(resto)
                img = magia._np(glitch.compor(qi, qi, glitch.Estado(q, f, 0.5 * f, nivel=2), self.semente))
                x, y = self._a[0] - me, self._a[1] - mc
            else:   # nada buga: o pedaço que vai soltar acende na cor da magia
                acende = (self._quando_sai > t) & (self._quando_sai <= t + ACENDE_S) & (resto[..., 3] > 0)
                resto[acende, :3] = ((resto[acende, :3].astype(np.uint16) + self.cores.aceso[:3]) // 2
                                     ).astype(np.uint8)
                img, (x, y) = resto, self._a
            self._colar(out, img, x, y)
            caixas.append((x, y, x + img.shape[1], y + img.shape[0]))
        # 2) o que já assentou cá (o recém-chegado aceso em ciano)
        if t >= self._primeiro_assenta:
            if t >= self.chegou + TCHAM_S:
                pronto = self._depois
            else:
                pronto = self._depois.copy()
                pronto[~(self._quando_chega <= t)] = 0
                if t < self.chegou + QUADROS_S:
                    aceso = (self._quando_chega <= t) & (self._quando_chega > t - ACESO_S)
                    pronto[aceso, :3] = ((pronto[aceso, :3].astype(np.uint16) + self.cores.aceso[:3]) // 2
                                         ).astype(np.uint8)
                k = int((t - self.chegou) / QUADROS_S + 1e-6)
                if 0 <= k < CLARAO_Q:                          # o tcham: clarão branco (o traço escuro fica)
                    op = (pronto[..., 3] > 0) & (pronto[..., :3].max(-1) >= magia.ESCURO)
                    pronto[op, :3] = 255
                elif k == CLARAO_Q and self.cores.glitch:      # um tranco de canais
                    pronto = glitch.separar(pronto, 3)
            bx, by = self._b
            hb, wb = pronto.shape[:2]
            alvo = out[by:by + hb, bx:bx + wb]
            v = pronto[..., 3] > 0
            alvo[v] = pronto[v]
            caixas.append((bx, by, bx + wb, by + hb))
        # 3) os grãos em voo
        voando = (self._solta <= t) & (self._assenta > t)
        if self.some:   # o grão some no ar
            voando &= (t - self._solta) < self._voo * self._some
        if voando.any():
            pos = np.rint(self._posicoes(t, voando)).astype(np.int32)
            ok = (pos[:, 0] >= 0) & (pos[:, 0] <= self.w - GRAO) \
                & (pos[:, 1] >= 0) & (pos[:, 1] <= self.h - GRAO)
            # perto de chegar, o grão já tem a cor de cá
            perto = ((t - self._solta[voando]) / self._voo[voando]) > 0.85
            cor = np.where(perto[:, None], self._cor_b[voando], self._cor_a[voando])[ok]
            px, py = pos[ok, 0], pos[ok, 1]
            for dy in range(GRAO):
                for dx in range(GRAO):
                    out[py + dy, px + dx] = cor
            if len(px):
                caixas.append((int(px.min()), int(py.min()), int(px.max()) + GRAO, int(py.max()) + GRAO))
        # 4) o tcham: estrelinhas e lasquinhas em volta de quem chegou
        if t >= self.chegou:   # (sem destino, ``chegou`` é infinito: nunca)
            caixas.append(self._tcham(out, int((t - self.chegou) / QUADROS_S + 1e-6)))
        if not caixas:
            return Quadro(QImage(), self.x, self.y, (0, 0, 0, 0))
        x0 = max(0, min(c[0] for c in caixas))
        y0 = max(0, min(c[1] for c in caixas))
        x1 = min(self.w, max(c[2] for c in caixas))
        y1 = min(self.h, max(c[3] for c in caixas))
        # só o retângulo com desenho vira imagem (menos cópia e menos tela para repintar)
        return Quadro(magia._qimage(out[y0:y1, x0:x1]), self.x + x0, self.y + y0, (0, 0, x1 - x0, y1 - y0))

    @staticmethod
    def _colar(out: np.ndarray, img: np.ndarray, x: int, y: int) -> None:
        h, w = img.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(out.shape[1], x + w), min(out.shape[0], y + h)
        if x1 <= x0 or y1 <= y0:
            return
        src = img[y0 - y:y1 - y, x0 - x:x1 - x]
        v = src[..., 3] > 0
        out[y0:y1, x0:x1][v] = src[v]

    def _tcham(self, out: np.ndarray, k: int) -> tuple[int, int, int, int]:
        """Desenha as estrelinhas e as lasquinhas do passo ``k`` do tcham; devolve a caixa delas."""
        if self._caixa_b is None:
            return (0, 0, 0, 0)
        x0, y0, x1, y1 = self._caixa_b
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rng = np.random.default_rng((self.semente & 0xffffffff, 78))
        cores = self.cores.tcham
        for i in range(N_ESTRELAS):
            ang = 2 * math.pi * i / N_ESTRELAS + rng.uniform(-0.3, 0.3)
            r = rng.uniform(0.75, 1.05)
            x = round(cx + (x1 - x0) / 2 * r * math.cos(ang) * 1.15)
            y = round(cy + (y1 - y0) / 2 * r * math.sin(ang) * 0.95)
            j = k // 2 - i % 3
            if 0 <= j < len(ESTRELA):
                a = ESTRELA[j]
                cor = cores[i % len(cores)]
                out[max(0, y):y + 1, max(0, x - a):x + a + 1] = cor
                out[max(0, y - a):y + a + 1, max(0, x):x + 1] = cor
        if k < 8 and self.cores.glitch:   # as lasquinhas pulam para fora e somem
            for cor, x, y, lado in glitch.lascas((int(x0), int(y0), int(x1), int(y1)), 1.0 - k / 8,
                                                 self.semente, k // 2, 12, self.w, self.h):
                out[y:y + lado, x:x + lado] = cor
        m = round(0.3 * (x1 - x0)) + 16
        return (x0 - m, y0 - m, x1 + m, y1 + m)


__all__ = ["GLITCH", "LILAS", "Cores", "Quadro", "Teleporte"]

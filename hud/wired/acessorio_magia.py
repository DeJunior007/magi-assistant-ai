"""M1 do SDD condessa-acessorios: a magia na troca de acessório (design §5).

``Magia(entrando, cores, as_vezes, t0)`` é só a linha do tempo (relógio injetado, nada de Qt fora do
``pontilhar``): o ator pergunta, a cada pintura, o que se vê no instante ``mono``. **Entrar** dura
``ENTRAR_S`` (1,0 s); **sair** dura ``SAIR_S`` (0,8 s) e é a entrada ao contrário, menos as faíscas, que
sobem e somem nos dois sentidos.

| fase | t (entrar) | o que se vê |
|---|---|---|
| brilho | 0–0,25 s | estrela de 4 pontas no alto da cabeça, de 1 a 9 px, gira 45° (``+`` → ``×``), cor 1 → branco |
| faíscas | 0,1–0,7 s | 14 partículas de 1–2 px (2 em 3 com 2 px) em espiral em volta da cabeça, subindo, nas cores, piscando |
| surgir | 0,3–0,9 s | a peça aparece por pontilhado (Bayer 4×4, 16 passos) + alfa; contorno de 1 px na cor 1 |
| fecho | 0,9–1,0 s | um brilho de 1 px (uma cruzinha de 3) no ponto mais alto da peça |

Coordenadas: tudo em **px do quadro** (o canvas do quadro da Condessa); o ator multiplica pela escala
inteira ``k``. As faíscas são sorteadas uma vez por magia (``semente``), para a mesma magia repintar
igual. ``as_vezes`` (o "Igni" do Witcher, o amarelo de choque do Pokémon) é a cor de 1 faísca em 4.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np
from PySide6.QtGui import QColor, QImage

ENTRAR_S = 1.0
SAIR_S = 0.8
QUADROS_S = 1 / 24          # a magia repinta a 24 quadros/s
N_FAISCAS = 14
BRANCO = "#ffffff"

# fases na linha do tempo da entrada (s)
BRILHO = (0.0, 0.25)
FAISCAS = (0.1, 0.7)
SURGIR = (0.3, 0.9)
FECHO = (0.9, 1.0)

# Bayer 4×4 (0…15): o pixel aparece quando BAYER[y % 4][x % 4] < nível (0 = nada, 16 = tudo)
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.uint8)

# cores "às vezes" que não estão na regra (Pokémon: o amarelo de choque do Pikachu, aprovado 2026-11-30)
AS_VEZES_EXTRA = {"pokemon": "#ffd400"}


def cores_de(id_: str | None) -> tuple[tuple[str, ...], str | None]:
    """(cores, às vezes) do acessório pela regra (``acessorio_regra.ACESSORIOS``); padrão dourado/branco.
    A cor ``humor`` (narrativa) vira dourado aqui: a do humor entra quando a narrativa tiver arte."""
    from .acessorio_regra import ACESSORIOS, HUMOR
    a = ACESSORIOS.get(id_ or "")
    if a is None:
        return ("#ffd36b", "#fff8e0"), None
    cores = tuple("#ffd36b" if c == HUMOR else c for c in a.cores)
    return cores, a.as_vezes or AS_VEZES_EXTRA.get(a.id)


def _fase(t: float, ab: tuple[float, float]) -> float | None:
    """0…1 dentro da fase ``ab``, ou None fora dela."""
    a, b = ab
    if t < a or t > b:
        return None
    return (t - a) / (b - a)


def _mistura(c1: str, c2: str, f: float) -> QColor:
    a, b = QColor(c1), QColor(c2)
    f = min(1.0, max(0.0, f))
    return QColor(round(a.red() + (b.red() - a.red()) * f), round(a.green() + (b.green() - a.green()) * f),
                  round(a.blue() + (b.blue() - a.blue()) * f))


@dataclass(frozen=True)
class Faisca:
    angulo: float      # posição inicial na espiral (rad)
    voltas: float      # quanto gira até sumir
    raio: float        # fração do raio da cabeça
    atraso: float      # fração da fase em que nasce
    tam: int           # 1 ou 2 px
    cor: str
    pisca: float       # fase da piscada


@dataclass
class Magia:
    entrando: bool
    cores: tuple[str, ...]
    t0: float
    as_vezes: str | None = None
    semente: int = 0
    faiscas: list[Faisca] = field(init=False)

    def __post_init__(self):
        if not self.cores:
            self.cores = ("#ffd36b", "#fff8e0")
        rnd = random.Random(self.semente)
        self.faiscas = []
        for i in range(N_FAISCAS):
            cor = self.cores[i % len(self.cores)]
            if self.as_vezes and i % 4 == 3:
                cor = self.as_vezes
            self.faiscas.append(Faisca(
                angulo=2 * math.pi * i / N_FAISCAS + rnd.uniform(-0.25, 0.25),
                voltas=rnd.uniform(0.6, 1.0), raio=rnd.uniform(0.75, 1.15), atraso=rnd.uniform(0.0, 0.35),
                tam=1 if i % 3 == 0 else 2, cor=cor, pisca=rnd.uniform(0, 1)))

    # ------------------------------------------------------------ tempo

    @property
    def duracao(self) -> float:
        return ENTRAR_S if self.entrando else SAIR_S

    def acabou(self, mono: float) -> bool:
        return mono - self.t0 >= self.duracao

    def t(self, mono: float) -> float:
        """O instante na linha do tempo da **entrada** (0…1 s); sair percorre ao contrário."""
        d = min(max(mono - self.t0, 0.0), self.duracao)
        return d if self.entrando else ENTRAR_S * (1.0 - d / SAIR_S)

    def quadro(self, mono: float) -> int:
        """Índice do quadro da magia (o ator compara para repintar)."""
        return int(max(mono - self.t0, 0.0) / QUADROS_S)

    # ------------------------------------------------------------ o que se vê

    def nivel(self, mono: float) -> int:
        """Pontilhado da peça: 0 (nada) … 16 (inteira)."""
        t = self.t(mono)
        if t <= SURGIR[0]:
            return 0
        if t >= SURGIR[1]:
            return 16
        return max(0, min(16, math.ceil(16 * (t - SURGIR[0]) / (SURGIR[1] - SURGIR[0]))))

    def contorno(self, mono: float) -> QColor | None:
        """O contorno de 1 px da peça na cor 1, durante o surgir (some no fim)."""
        f = _fase(self.t(mono), (SURGIR[0], SURGIR[1] - 0.05))
        return None if f is None else QColor(self.cores[0])

    def estrela(self, mono: float) -> tuple[int, bool, QColor] | None:
        """(braço em px, em ×?, cor) da estrela do brilho, ou None."""
        f = _fase(self.t(mono), BRILHO)
        if f is None:
            return None
        braco = round(f * 4)                      # 1 px no começo, 9 px (braço 4) no fim
        return braco, f >= 0.5, _mistura(self.cores[0], BRANCO, f)

    def fecho(self, mono: float) -> bool:
        return self.entrando and _fase(self.t(mono), FECHO) is not None

    def particulas(self, mono: float, centro: tuple[float, float], raio: float
                   ) -> list[tuple[int, int, int, QColor]]:
        """[(x, y, tam, cor)] das faíscas à vista: espiral em volta de ``centro`` (px do quadro), subindo
        ``1,2 × raio`` ao longo da vida. Sobem e somem também ao sair (o tempo delas anda para a frente)."""
        d = mono - self.t0
        if self.entrando:
            u = _fase(d, FAISCAS)
        else:   # sair: as faíscas ocupam a mesma janela relativa, tempo para a frente
            u = _fase(d / SAIR_S * ENTRAR_S, (ENTRAR_S - FAISCAS[1], ENTRAR_S - FAISCAS[0]))
        if u is None:
            return []
        cx, cy = centro
        out = []
        for f in self.faiscas:
            v = (u - f.atraso) / (1.0 - f.atraso)
            if v < 0 or v > 1:
                continue
            if math.sin((v * 6 + f.pisca) * 2 * math.pi) < -0.55:   # pisca
                continue
            a = f.angulo + v * f.voltas * 2 * math.pi
            r = raio * f.raio * (1.0 - 0.35 * v)
            x = cx + r * math.cos(a)
            y = cy + 0.55 * r * math.sin(a) - 1.2 * raio * v
            out.append((round(x), round(y), f.tam, QColor(f.cor)))
        return out

    def caixa(self, centro: tuple[float, float], raio: float) -> tuple[int, int, int, int]:
        """(x0, y0, x1, y1) em px do quadro que contém todas as faíscas e a estrela (a caixa suja)."""
        cx, cy = centro
        m = raio * 1.2 + 3
        return (math.floor(cx - m), math.floor(cy - 0.55 * m - 1.2 * raio - 3), math.ceil(cx + m),
                math.ceil(cy + 0.55 * m + 3))


# ---------------------------------------------------------------- a peça em pontilhado


def _np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def pontilhar(img: QImage, nivel: int, contorno: QColor | None = None, origem: tuple[int, int] = (0, 0)
              ) -> QImage:
    """A peça com só os pixels em que ``BAYER < nivel`` (na grade do **quadro**: ``origem`` = onde a peça
    cai no quadro, para o pontilhado não andar com ela), o alfa em ``0,5 + 0,5 × nivel/16``, e, com
    ``contorno``, um contorno de 1 px (4 vizinhos) em volta da silhueta inteira, com borda de 1 px."""
    a = _np(img)
    h, w = a.shape[:2]
    pad = 1 if contorno is not None else 0
    out = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.uint8)
    opaco = a[..., 3] > 0
    if nivel > 0:
        ox, oy = origem
        yy, xx = np.mgrid[0:h, 0:w]
        mostra = opaco & (BAYER[(yy + oy) % 4, (xx + ox) % 4] < nivel)
        al = 0.5 + 0.5 * min(nivel, 16) / 16
        pedaco = a.copy()
        pedaco[..., 3] = np.where(mostra, np.rint(a[..., 3] * al), 0).astype(np.uint8)
        out[pad:pad + h, pad:pad + w] = pedaco
    if contorno is not None:
        p = np.pad(opaco, 1)
        viz = np.pad(p, 1)
        borda = (viz[:-2, 1:-1] | viz[2:, 1:-1] | viz[1:-1, :-2] | viz[1:-1, 2:]) & ~p
        vazio = out[..., 3] == 0
        out[borda & vazio] = (contorno.red(), contorno.green(), contorno.blue(), 255)
    return QImage(np.ascontiguousarray(out).tobytes(), w + 2 * pad, h + 2 * pad, (w + 2 * pad) * 4,
                  QImage.Format.Format_RGBA8888).copy()


def estrela_px(braco: int, x_: bool) -> list[tuple[int, int]]:
    """Os pixels (dx, dy) da estrela de 4 pontas com braço ``braco`` (``+``) ou girada 45° (``×``)."""
    pts = {(0, 0)}
    for i in range(1, braco + 1):
        if x_:
            pts |= {(i, i), (-i, i), (i, -i), (-i, -i)}
        else:
            pts |= {(i, 0), (-i, 0), (0, i), (0, -i)}
    if braco >= 2:   # o miolo encorpa um pouco quando ela cresce
        pts |= {(1, 0), (-1, 0), (0, 1), (0, -1)} if x_ else {(1, 1), (-1, 1), (1, -1), (-1, -1)}
    return sorted(pts)


__all__ = ["BAYER", "ENTRAR_S", "Magia", "QUADROS_S", "SAIR_S", "cores_de", "estrela_px", "pontilhar"]

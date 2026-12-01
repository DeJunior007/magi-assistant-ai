"""M1/M2 do SDD condessa-acessorios: a magia na troca de acessório (design §5 e §5.1).

``Magia(entrando, cores, as_vezes, t0)`` é só a linha do tempo (relógio injetado, nada de Qt fora do
``pontilhar``): o ator pergunta, a cada pintura, o que se vê no instante ``mono``. **Entrar** dura
``ENTRAR_S`` (3,0 s, o Pedro pediu "uns 3 segundos"); **sair** dura ``SAIR_S`` (2,0 s) e é a entrada ao
contrário, sem o tcham; as faíscas sobem e somem nos dois sentidos.

| fase | t (entrar) | o que se vê |
|---|---|---|
| brilho | 0–0,6 s | estrela de 4 pontas no alto da cabeça, de 1 a 9 px, gira 45° (``+`` → ``×``), cor 1 → branco |
| faíscas | 0,25–2,0 s | 14 partículas de 1–2 px (2 em 3 com 2 px) em espiral em volta da cabeça, subindo, piscando |
| roupa | 0,6–1,7 s | (M2, R8.1) o visual novo (recolor, Pokébola) surge por pontilhado sobre o de antes, só nos pixels que mudam; a frente do pontilhado brilha na cor 1 |
| peça | 1,0–2,25 s | a peça aparece por pontilhado (Bayer 8×8, 64 passos) + alfa; contorno de 1 px na cor 1 |
| tcham | 2,25–3,0 s | (M2, R8.2) clarão branco no que é novo (3 quadros), estouro de 8 faíscas do alto da cabeça e uma estrelinha piscando em cada item novo, um depois do outro |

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

ENTRAR_S = 3.0
SAIR_S = 2.0
QUADROS_S = 1 / 30          # a magia repinta a 30 quadros/s
N_FAISCAS = 14
N_ESTOURO = 8
BRANCO = "#ffffff"

# fases na linha do tempo da entrada (s)
BRILHO = (0.0, 0.6)
FAISCAS = (0.25, 2.0)
ROUPA = (0.6, 1.7)
SURGIR = (1.0, 2.25)
TCHAM = (2.25, 3.0)
CLARAO = (2.25, 2.25 + 3 * QUADROS_S)   # 3 quadros
ESTOURO = (2.3, 2.75)
PISCADA_T0, PISCADA_S, PISCADA_INTERVALO = 2.4, 0.3, 0.1
ESTOURO_PX = 10

def _bayer(n: int) -> np.ndarray:
    m = np.zeros((1, 1), np.int32)
    while m.shape[0] < n:
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return m.astype(np.uint8)


# Bayer 8×8 (0…63): o pixel aparece quando BAYER[y % 8][x % 8] < nível (0 = nada, NIVEIS = tudo)
BAYER = _bayer(8)
LADO = BAYER.shape[0]
NIVEIS = LADO * LADO
TOLERANCIA = 2              # diferença de cor que não é troca (pré-multiplicado nas bordas)
ESCURO = 64                 # o traço (contorno) quase preto que o recolor tinge: fora do clarão
FRENTE = 8                  # os últimos FRENTE passos do pontilhado da roupa brilham na cor 1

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
        """O instante na linha do tempo da **entrada** (0…``ENTRAR_S``); sair percorre ao contrário."""
        d = min(max(mono - self.t0, 0.0), self.duracao)
        return d if self.entrando else ENTRAR_S * (1.0 - d / SAIR_S)

    def quadro(self, mono: float) -> int:
        """Índice do quadro da magia (o ator compara para repintar)."""
        return int(max(mono - self.t0, 0.0) / QUADROS_S)

    # ------------------------------------------------------------ o que se vê

    def _nivel(self, mono: float, fase: tuple[float, float]) -> int:
        t = self.t(mono)
        if t <= fase[0]:
            return 0
        if t >= fase[1]:
            return NIVEIS
        return max(0, min(NIVEIS, math.ceil(NIVEIS * (t - fase[0]) / (fase[1] - fase[0]))))

    def nivel(self, mono: float) -> int:
        """Pontilhado da peça: 0 (nada) … ``NIVEIS`` (inteira)."""
        return self._nivel(mono, SURGIR)

    def nivel_roupa(self, mono: float) -> int:
        """(M2) Pontilhado do visual: 0 (o de antes) … ``NIVEIS`` (o novo)."""
        return self._nivel(mono, ROUPA)

    def contorno(self, mono: float) -> QColor | None:
        """O contorno de 1 px da peça na cor 1, durante o surgir (some no fim)."""
        f = _fase(self.t(mono), (SURGIR[0], SURGIR[1] - 0.1))
        return None if f is None else QColor(self.cores[0])

    def estrela(self, mono: float) -> tuple[int, bool, QColor] | None:
        """(braço em px, em ×?, cor) da estrela do brilho, ou None."""
        f = _fase(self.t(mono), BRILHO)
        if f is None:
            return None
        braco = round(f * 4)                      # 1 px no começo, 9 px (braço 4) no fim
        return braco, f >= 0.5, _mistura(self.cores[0], BRANCO, f)

    # ------------------------------------------------------------ o tcham (só na entrada)

    def clarao(self, mono: float) -> bool:
        """O que é novo (a peça, os pixels da roupa que mudaram) pisca branco."""
        return self.entrando and CLARAO[0] <= self.t(mono) < CLARAO[1]

    def estouro(self, mono: float, origem: tuple[int, int]) -> list[tuple[int, int, QColor]]:
        """[(x, y, cor)]: 8 faíscas do alto da cabeça em raio (retas e diagonais), rápidas, até ~10 px,
        perdendo o brilho; cada uma com 1 px de rastro."""
        if not self.entrando:
            return []
        u = _fase(self.t(mono), ESTOURO)
        if u is None:
            return []
        ox, oy = origem
        dist = 2 + ESTOURO_PX * (1 - (1 - u) ** 2)       # sai rápido e freia
        alfa = round(255 * (1 - u * u))
        out = []
        for i in range(N_ESTOURO):
            a = i * math.pi / 4
            dx, dy = math.cos(a), -math.sin(a)
            cor = QColor(self.cores[i % len(self.cores)] if i % 2 == 0 else BRANCO)
            if self.as_vezes and i == 3:
                cor = QColor(self.as_vezes)
            cor.setAlpha(alfa)
            for d in (dist, dist - 1.5):
                if d >= 2:
                    out.append((ox + round(dx * d), oy + round(dy * d), cor))
        return out

    def piscadas(self, mono: float, pontos: list[tuple[int, int]]) -> list[tuple[int, int, int, QColor]]:
        """[(x, y, braço, cor)]: uma estrelinha de 4 pontas (braço até 2) piscando em cada item novo, um
        depois do outro (``PISCADA_INTERVALO``)."""
        if not self.entrando:
            return []
        t, out = self.t(mono), []
        for j, (x, y) in enumerate(pontos):
            u = _fase(t, (PISCADA_T0 + j * PISCADA_INTERVALO, PISCADA_T0 + j * PISCADA_INTERVALO + PISCADA_S))
            if u is None:
                continue
            braco = round(2 * math.sin(math.pi * u))
            out.append((x, y, braco, _mistura(BRANCO, self.cores[0], abs(2 * u - 1))))
        return out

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
        e = ESTOURO_PX + 4
        return (math.floor(min(cx - m, cx - e)), math.floor(min(cy - 0.55 * m - 1.2 * raio - 3, cy - raio - e - 4)),
                math.ceil(max(cx + m, cx + e)), math.ceil(cy + 0.55 * m + 3))


# ---------------------------------------------------------------- a peça em pontilhado


def _np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def pontilhar(img: QImage, nivel: int, contorno: QColor | None = None, origem: tuple[int, int] = (0, 0)
              ) -> QImage:
    """A peça com só os pixels em que ``BAYER < nivel`` (na grade do **quadro**: ``origem`` = onde a peça
    cai no quadro, para o pontilhado não andar com ela), o alfa em ``0,5 + 0,5 × nivel/NIVEIS``, e, com
    ``contorno``, um contorno de 1 px (4 vizinhos) em volta da silhueta inteira, com borda de 1 px."""
    a = _np(img)
    h, w = a.shape[:2]
    pad = 1 if contorno is not None else 0
    out = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.uint8)
    opaco = a[..., 3] > 0
    if nivel > 0:
        ox, oy = origem
        yy, xx = np.mgrid[0:h, 0:w]
        mostra = opaco & (BAYER[(yy + oy) % LADO, (xx + ox) % LADO] < nivel)
        al = 0.5 + 0.5 * min(nivel, NIVEIS) / NIVEIS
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


def _qimage(a: np.ndarray) -> QImage:
    h, w = a.shape[:2]
    return QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def branco(img: QImage) -> QImage:
    """(Clarão) a silhueta da peça toda branca."""
    a = _np(img)
    a[..., :3] = np.where(a[..., 3:] > 0, 255, a[..., :3])
    return _qimage(a)


def pontilhar_visual(antes: QImage, depois: QImage, nivel: int, frente: QColor | None = None,
                     clarao: bool = False) -> QImage:
    """(M2) O quadro no meio da troca de visual: nos pixels que diferem entre ``antes`` e ``depois`` (o
    mesmo quadro sem e com o recolor/Pokébola), o de ``depois`` aparece onde ``BAYER < nivel`` (grade do
    quadro); os que acabaram de aparecer (os últimos ``FRENTE`` passos) brilham meio a meio com ``frente``.
    ``clarao``: o ``depois`` inteiro, com os pixels que mudaram em branco (menos o traço quase preto)."""
    a, d = _np(antes), _np(depois)
    if a.shape != d.shape:
        return depois
    muda = (np.abs(a.astype(np.int16) - d) > TOLERANCIA).any(-1)   # o arredondamento da borda não conta
    h, w = muda.shape
    limiar = np.tile(BAYER, (h // LADO + 1, w // LADO + 1))[:h, :w]
    out = a.copy()
    if clarao:
        out = d.copy()
        traco = (a[..., :3].max(-1) < ESCURO) & (d[..., :3].max(-1) < ESCURO)   # o contorno não pisca
        m = muda & (d[..., 3] > 0) & ~traco
        out[m, :3] = 255
        return _qimage(out)
    mostra = muda & (limiar < nivel)
    out[mostra] = d[mostra]
    if frente is not None:
        novo = mostra & (limiar >= nivel - FRENTE) & (d[..., 3] > 0)
        f = np.array([frente.red(), frente.green(), frente.blue()], np.uint16)
        out[novo, :3] = ((d[novo, :3].astype(np.uint16) + f) // 2).astype(np.uint8)
    return _qimage(out)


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


__all__ = ["BAYER", "ENTRAR_S", "NIVEIS", "Magia", "QUADROS_S", "SAIR_S", "branco", "cores_de", "estrela_px",
           "pontilhar", "pontilhar_visual"]

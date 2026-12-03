"""O timbre da voz sintetizada: série harmônica pesada pelas formantes da vogal (specs/condessa-voz, D1).

``VOCAL_75`` é o timbre ``32`` das amostras: 75% do caminho entre o murmúrio aveludado (``20``) e uma voz pop
aguda. São só números; nenhuma amostra, voicebank ou gravação. Os pesos dos harmônicos são calculados a cada
``PASSO`` amostras e ligados em linha reta, e cada harmônico sai girando o anterior, sem ``sin`` por amostra.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from magi.core.sintese.altura import Nota

TAXA = 24_000  # Hz, a do resto da voz do núcleo
PASSO = 48  # amostras entre dois cálculos dos pesos (2 ms)
TETO_HZ = 9800.0  # nenhum harmônico acima disto: sem serrilhado
PICO = 10 ** (-6 / 20)  # R9, antes do volume
NIVEL = 10 ** (-21.5 / 20)  # RMS da parte com som
CAUDA_S = 0.30  # depois da última sílaba, se a frase não acaba em pausa
MAIOR = (0, 2, 4, 5, 7, 9, 11)


@dataclass(frozen=True, slots=True)
class Timbre:
    base: float  # Hz
    trato: float  # multiplica as formantes (trato curto = voz mais jovem)
    inclina: float  # queda dos harmônicos
    corte: float  # Hz
    ar: float  # sopro
    eco: float
    liga: float  # s que uma sílaba entra na outra
    ataque: float  # s
    desliza: float  # s de portamento
    afina: float  # 0 = altura livre; 1 = encaixada na escala
    brilho: float  # o anel entre 3 e 5 kHz
    nasal: float
    atitude: float  # a sílaba forte chega de baixo e sobe mais
    vibrato: float  # semitons, só no fim do trecho


VOCAL_75 = Timbre(base=332.699, trato=1.2625, inclina=0.74, corte=6040.332, ar=0.045, eco=0.075, liga=0.01175,
                  ataque=0.011953, desliza=0.028084, afina=0.75, brilho=0.75, nasal=0.375, atitude=0.75,
                  vibrato=0.50)

FORMANTES = {  # F1, F2, F3 de uma voz adulta, aproximados; o ``trato`` as sobe
    "a": (850, 1400, 2700), "é": (650, 2100, 2850), "e": (450, 2350, 2950), "i": (310, 2650, 3250),
    "ó": (650, 1050, 2700), "o": (450, 880, 2700), "u": (330, 780, 2600), "ã": (600, 1300, 2500),
}
LARGURAS, GANHOS = (130, 190, 300), (1.0, 0.85, 0.5)
_VOGAL = "aeiouáàâãéêíóôõúü"
_QUAL = {"á": "a", "à": "a", "â": "ã", "ê": "e", "í": "i", "ô": "o", "õ": "o", "ú": "u", "ü": "u", "y": "i"}
_RUIDOS = {"f": (2000, 6500), "v": (1200, 4000), "j": (2200, 5000), "x": (2400, 5500), "t": (3000, 6500),
           "d": (2400, 5000), "p": (600, 1800), "b": (500, 1400)}
_SILABA = re.compile(f"([^{_VOGAL}y]*)([{_VOGAL}y]*)(.*)", re.S)


def vogais(silaba: str) -> tuple[str, list[str]]:
    """(consoante do começo, as vogais que soam) de uma sílaba já separada."""
    ini, vs, fim = _SILABA.match(re.sub("^([qg])u(?=[eéêi])", r"\1", silaba.lower())).groups()
    v = [w for c in vs if (w := _QUAL.get(c, c)) in FORMANTES] or ["ã"]
    if fim[:1] in ("m", "n"):
        v = ["ã" if v[0] == "a" else v[0]]
    return ini, v


def _ruido(n: int, semente: int) -> np.ndarray:
    return np.random.default_rng(semente).standard_normal(n)


def _faixa(lo: float, hi: float, ordem: int = 4):
    def r(f: np.ndarray) -> np.ndarray:
        f = np.maximum(f, 1.0)
        return 1 / np.sqrt((1 + (lo / f) ** (2 * ordem)) * (1 + (f / hi) ** (2 * ordem)))

    return r


def _filtro(x: np.ndarray, resposta, folga: int = 0) -> np.ndarray:
    """``x`` filtrado; ``folga`` amostras de silêncio evitam que o fim volte no começo."""
    n = _tam(len(x) + folga)
    return np.fft.irfft(np.fft.rfft(x, n) * resposta(np.fft.rfftfreq(n, 1 / TAXA)), n)[: len(x)]


def _tam(n: int) -> int:
    """O próximo tamanho bom para a FFT (2^a, ou 3·2^a)."""
    p = 1 << max(1, (n - 1).bit_length())
    return p * 3 // 4 if n <= p * 3 // 4 else p


def _env(n: int, ataque: float, solta: float) -> np.ndarray:
    a, r = min(n // 2, int(ataque * TAXA)), min(n // 2, int(solta * TAXA))
    e = np.ones(n)
    e[:a] = 0.5 - 0.5 * np.cos(np.pi * np.arange(a) / max(1, a))
    e[n - r:] *= (0.5 - 0.5 * np.cos(np.pi * np.arange(r) / max(1, r)))[::-1]
    return e


def _soma(buf: np.ndarray, x: np.ndarray, t: float) -> None:
    i = max(0, int(t * TAXA))
    m = min(len(x), len(buf) - i)
    if m > 0:
        buf[i: i + m] += x[:m]


def _na_escala(tom: float) -> float:
    return min((o * 12 + s for o in range(-2, 3) for s in MAIOR), key=lambda c: abs(c - tom))


@lru_cache(maxsize=1)
def _resposta_da_sala() -> np.ndarray:
    n = int(0.45 * 2.5 * TAXA)
    ir = _ruido(n, 7) * np.exp(-np.arange(n) / TAXA / 0.15) * _env(n, 0.008, 0.02)
    return _filtro(ir, _faixa(150, 2600, 2), TAXA // 10)


def cantar(v: Timbre, ns: Sequence[Nota], total: float) -> np.ndarray:
    """As notas em som (float, ``total`` segundos, RMS da parte com som em ``NIVEL``, pico até -6 dBFS)."""
    n = int(round(total * TAXA))
    if not ns or n <= 0:
        return np.zeros(max(0, n))
    amp, sopro, vib = np.zeros(n), np.zeros(n), np.zeros(n)
    tx: list[float] = []
    f0x: list[float] = []
    fx: list[tuple[float, float, float]] = []
    for k, e in enumerate(ns):
        ini, vs = vogais(e.silaba)
        a = e.t + (min(0.03, e.dur * 0.26) if ini else 0.006)
        b = e.t + e.dur + (0.06 if e.fim else 0.0)
        tom = e.tom + (0.8 * v.atitude if e.forte else 0.0)
        tom += v.afina * (_na_escala(tom) - tom)
        f = v.base * 2 ** (tom / 12)
        desce = -0.3 * (1 - v.afina) if e.fim else 0.0
        for u, d in ((0.0, -1.6 * v.atitude if e.forte else 0.0), (0.38, 0.0), (0.9, desce)):
            tx.append(a + (b - a) * u)
            f0x.append(f * 2 ** (d / 12))
            fx.append(FORMANTES[vs[0] if u < 0.5 or len(vs) == 1 else vs[1]])
        m = int((b - a + (0.09 if e.fim else v.liga)) * TAXA)
        _soma(amp, _env(m, v.ataque, 0.09 if e.fim else 0.032) * (1.0 if e.forte else 0.78), a)
        if e.fim:
            i, j = int((a + 0.03) * TAXA), min(n, int((b + 0.12) * TAXA))
            vib[i:j] = np.clip(np.arange(j - i) / TAXA / 0.06, 0, 1)
        c = ini[:1]
        if c and c in "mnlrh":
            _soma(amp, _env(int(0.055 * TAXA), 0.015, 0.03) * 0.28, e.t)
        elif c:
            nn = int((0.05 if c in "szçcxjfv" else 0.018) * TAXA)
            lo, hi = _RUIDOS.get(c, (4500, 8000) if c in "szçc" else (1400, 3400))
            z = _filtro(_ruido(nn, 50 + k), _faixa(lo, hi))
            _soma(sopro, z * _env(nn, 0.005, 0.012) * (0.35 + 0.15 * v.brilho), e.t)
    ts = np.arange(n) / TAXA
    vida = _filtro(_ruido(n, 5), _faixa(1, 9, 2))
    vida /= np.abs(vida).max()
    f0 = np.interp(ts, tx, f0x)
    jan = np.hanning(int(v.desliza * TAXA))
    f0 = np.convolve(np.pad(f0, len(jan), "edge"), jan / jan.sum(), "same")[len(jan): -len(jan)]
    balanco = v.vibrato * vib * np.sin(2 * np.pi * 6.0 * ts) + (0.12 - 0.05 * v.afina) * vida
    f0 = f0 * 2 ** (balanco / 12)  # nunca reta: não é robô
    y = _harmonicos(v, f0, ts, np.array(tx), np.array(fx) * v.trato)
    amp = np.clip(amp, 0, 1.1)
    y *= amp * (1 + 0.05 * vida)
    y /= max(1e-9, np.abs(y).max())
    z = _filtro(_ruido(n, 3), _faixa(1500, 6000, 8))
    y += v.ar * z / np.abs(z).max() * amp + 0.10 * _filtro(sopro, _faixa(300, 9000, 10), TAXA // 50)
    y = _sala(_filtro(y, lambda f: f**2 / (f**2 + 170.0**2), TAXA // 20), v.eco)  # sem peso abaixo de 200 Hz
    y *= _env(n, 0.002, min(0.06, total / 4))
    som = amp > 0.05
    y *= NIVEL / max(1e-9, float(np.sqrt(np.mean(y[som] ** 2))) if som.any() else 1.0)
    return y * min(1.0, PICO / max(1e-9, np.abs(y).max()))


def _harmonicos(v: Timbre, f0: np.ndarray, ts: np.ndarray, tx: np.ndarray, fx: np.ndarray) -> np.ndarray:
    n = len(f0)
    q = np.append(np.arange(0, n, PASSO), n - 1)  # onde os pesos são calculados
    fq = f0[q]
    formas = [np.interp(ts[q], tx, fx[:, j]) for j in range(3)]
    roda = np.exp(2j * np.pi * np.cumsum(f0) / TAXA)
    anda = np.ones(n, dtype=complex)
    idx = np.arange(n)
    y = np.zeros(n)
    for k in range(1, int(TETO_HZ / f0.min()) + 1):
        anda *= roda
        fk = k * fq
        p = sum(g / (1 + ((fk - f) / w) ** 2) ** 0.85
                for f, w, g in zip(formas, LARGURAS, GANHOS, strict=True))
        p = p + 0.5 * v.brilho * np.exp(-(((fk - 3900) / 800) ** 2))  # o anel
        p = p + 0.35 * v.nasal * np.exp(-(((fk - 1150) / 160) ** 2))  # nasal: um pico e, ao lado, um vale
        p = p * (1 - 0.6 * v.nasal * np.exp(-(((fk - 750) / 120) ** 2)))
        p = (p + 0.012) / k**v.inclina * (1.5 - 0.4 * v.brilho if k == 1 else 1.0)
        p = p / np.sqrt(1 + (fk / v.corte) ** 4) * np.clip((TETO_HZ - fk) / 1500, 0, 1)
        giro = complex(np.exp(0.7j * k * k))  # fases espalhadas: menos pico
        y += np.interp(idx, q, p) * (anda.imag * giro.real + anda.real * giro.imag)
    return y


def _sala(x: np.ndarray, quanto: float) -> np.ndarray:
    """Um pouco de pedra em volta, escura; o que passa do fim da frase é cortado."""
    ir = _resposta_da_sala()
    n = _tam(len(x) + len(ir))
    y = np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[: len(x)]
    return x + y * quanto * np.abs(x).max() / max(1e-9, np.abs(y).max())


def frase_pcm(v: Timbre, ns: Sequence[Nota], total: float, volume: float = 1.0) -> bytes:
    """``cantar`` em PCM mono de 16 bits, com as pontas em zero."""
    y = cantar(v, ns, total) * min(1.0, max(0.0, volume))
    if len(y):
        y[0] = y[-1] = 0.0
    return (y * 32767).round().astype("<i2").tobytes()

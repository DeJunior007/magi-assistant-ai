"""A luz do Cartão Noturno do overlay (``tela_cartao``), em numpy puro e em degraus.

Nenhum objeto é pintado: a arte entra como cor própria (albedo) e daqui sai a mesma arte iluminada. Três
fontes somam em cada célula do quarto (e em cada pixel da Condessa e da gata):

- o **ambiente** da hora (``tom``): madrugada, noite, manhã, dia, pôr do sol, com a mesma mistura de looks
  do céu;
- a **lanterna** (``campo_lanterna``): quente, cai com a distância em anéis (``DEGRAUS``) e muda com o nível
  da chama (``NIVEIS``) e com o balanço dela (−1, 0, 1);
- o **céu** pela janela: a lua ou o dia, que desenha as folhas da janela no chão (``campo_janela``).

A **sombra** (``sombra``) é a conta de novo sem a lanterna: a silhueta dela vista da chama, projetada na
parede e esticada no chão, mais o escuro de contato embaixo do corpo. Por isso ela anda quando a chama anda.

O quarto é calculado na célula do cartão (288×115) e o ator no pixel do sprite (k = 1): a escala da janela não
entra na conta, e o cartão grande sai com as mesmas cores do pequeno.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

CEL = (2.0, 2.5)            # px do sprite por célula do cartão
DEGRAUS = 6                 # anéis da luz: sem degradê liso
NIVEIS = {0: 0.0, 1: 0.68, 2: 0.88, 3: 1.0}  # a chama: apagada, fraca, respirando, cheia
CHAO = 91                   # 1ª linha do piso (células do cartão)
FUNDO_CHAO = 104
VIDROS = ((81, 133), (142, 163))  # colunas das duas folhas da janela
QUENTE = np.array([1.70, 1.20, 0.22], np.float32)       # a lanterna sobre a cor da arte
LAVA_QUENTE = np.array([64, 32, 4], np.float32)          # e o que ela soma no escuro
RIM_QUENTE = np.array([255, 150, 78], np.float32)


@dataclass(frozen=True)
class Tom:
    """A hora em cor. ``quarto``/``ator``: o ambiente; ``ceu``: a cor que entra pela janela (0..255);
    ``janela``: a força dela no chão; ``feixe``: a do raio no ar."""

    quarto: tuple[float, float, float]
    ator: tuple[float, float, float]
    ceu: tuple[float, float, float]
    janela: float
    feixe: float
    inclina: float = 1.7  # quanto a luz da janela anda para a direita por linha de piso (o sol muda de lado)


TONS = {
    "madrugada": Tom((0.62, 0.68, 0.92), (0.40, 0.42, 0.74), (120, 110, 235), 0.30, 0.05),
    "noite": Tom((0.80, 0.78, 0.98), (0.44, 0.40, 0.72), (190, 100, 250), 0.42, 0.07),
    "azul": Tom((0.95, 0.95, 1.12), (0.62, 0.60, 0.88), (130, 130, 240), 0.36, 0.07),
    "amanhecer": Tom((1.30, 1.18, 1.16), (0.86, 0.74, 0.80), (255, 178, 150), 0.62, 0.13),
    "manha": Tom((1.66, 1.78, 1.72), (0.94, 0.96, 1.00), (214, 226, 240), 0.72, 0.14, 1.7),
    "dia": Tom((1.78, 1.82, 1.66), (1.00, 0.98, 0.98), (240, 234, 220), 0.66, 0.12, 0.7),
    "tarde": Tom((1.76, 1.68, 1.46), (1.00, 0.93, 0.88), (255, 218, 160), 0.74, 0.15, -0.6),
    "entardecer": Tom((1.32, 1.02, 1.02), (0.86, 0.66, 0.70), (255, 132, 84), 0.74, 0.16, -1.2),
}


def parte_do_dia(hora: int) -> str:
    """O degrau da hora dentro de um mesmo look: a madrugada é mais funda que a noite, a tarde mais
    dourada."""
    if hora < 6:
        return "madrugada"
    return "manha" if hora < 11 else "dia" if hora < 14 else "tarde" if hora < 20 else "noite"


def tom(looks: tuple[tuple[str, float], ...], parte: str = "") -> Tom:
    """O tom da mistura de looks da hora (``tela_base.Fase.looks``) no degrau ``parte_do_dia``."""
    troca = {"madrugada": {"noite": parte}, "manha": {"dia": parte}, "tarde": {"dia": parte}}.get(parte, {})
    soma = {k: np.zeros(np.shape(getattr(TONS["noite"], k))) for k in Tom.__dataclass_fields__}
    total = 0.0
    for nome, w in looks:
        t = TONS.get(troca.get(nome, nome), TONS["noite"])
        for k in soma:
            soma[k] = soma[k] + w * np.asarray(getattr(t, k))
        total += w
    total = total or 1.0
    return Tom(**{k: tuple((v / total).tolist()) if v.ndim else float(v / total) for k, v in soma.items()})


def degraus(a: np.ndarray, n: int = DEGRAUS) -> np.ndarray:
    return np.floor(np.clip(a, 0, 1) * n + 0.5) / n


def campo_lanterna(w: int, h: int, centro: tuple[int, int], balanco: int = 0) -> np.ndarray:
    """Quanto da lanterna chega em cada célula (0..1, em anéis); o chão pega mais que a parede."""
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xs - centro[0] - balanco) * CEL[0]
    dy = (ys - centro[1]) * CEL[1]
    d = np.hypot(dx, dy * np.where(dy > 0, 1.0, 1.35))
    f = 1.0 / (1.0 + (d / 92.0) ** 2) * 1.12
    f = np.where(ys >= CHAO, f * 1.3 + 0.10 * np.clip(1 - (xs - centro[0]) / 215, 0, 1), f)
    return degraus(np.clip(f - 0.05, 0, 1))


def campo_janela(w: int, h: int, inclina: float = 1.7) -> np.ndarray:
    """As duas folhas da janela no piso (0, meio, 1): a borda de cima e a de baixo num degrau mais fraco."""
    out = np.zeros((h, w), np.float32)
    for y in range(CHAO, min(FUNDO_CHAO, h)):
        k = y - CHAO
        if k == 5:          # a travessa da janela
            continue
        for x0, x1 in VIDROS:
            a, b = round(x0 + 3.5 * inclina + k * inclina), round(x1 + 3.5 * inclina + k * (inclina + 0.35))
            out[y, max(0, a):min(w, b)] = 1.0 if 0 < k < 11 else 0.5
            out[y, max(0, a):min(w, a + 2)] = 0.5
    return out


def campo_feixe(w: int, h: int, inclina: float = 1.7) -> np.ndarray:
    """O raio no ar, da janela até o desenho dela no chão (0, meio, 1)."""
    out = np.zeros((h, w), np.float32)
    topo = 24
    for y in range(topo, min(FUNDO_CHAO - 2, h)):
        t = (y - topo) / (FUNDO_CHAO - topo)
        for x0, x1 in VIDROS:
            a, b = x0 + 4 + t * t * 15 * inclina, x1 - 2 + t * t * 18 * inclina
            out[y, round(a):min(w, round(b))] = 0.5
            out[y, round(a + 5):min(w, round(b - 6))] = 1.0
    return out


def quarto(alb: np.ndarray, t: Tom, lamp: np.ndarray, janela: np.ndarray, nivel: int) -> np.ndarray:
    """A arte do quarto (h, w, 4 RGBA) na luz: ambiente + lanterna no ``nivel`` + janela no chão."""
    f = (lamp * NIVEIS[nivel])[..., None]
    rgb = alb[..., :3].astype(np.float32)
    ceu = np.asarray(t.ceu, np.float32)
    j = (janela * t.janela)[..., None]
    luz = np.asarray(t.quarto, np.float32) + QUENTE * f + ceu / 255 * j * 1.5
    out = alb.copy()
    soma = LAVA_QUENTE * f * f + ceu * (0.16 * j + 0.05 * t.feixe)
    out[..., :3] = np.clip(np.rint(rgb * luz + soma), 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------- a sombra


def silhueta(alfa: np.ndarray, canto: tuple[int, int], w: int, h: int) -> np.ndarray:
    """A máscara do ator (pixel do sprite, com o ``canto`` no cartão em px de k = 1) nas células do cartão."""
    cx = np.floor((np.arange(w) + 0.5) * CEL[0]).astype(int) - canto[0]
    cy = np.floor((np.arange(h) + 0.5) * CEL[1]).astype(int) - canto[1]
    y, x = (cy >= 0) & (cy < alfa.shape[0]), (cx >= 0) & (cx < alfa.shape[1])
    out = np.zeros((h, w), bool)
    out[np.ix_(y, x)] = alfa[np.ix_(cy[y], cx[x])] > 0
    cheia = np.nonzero(out.any(axis=1))[0]
    vaos = np.nonzero(np.diff(cheia) > 1)[0]
    if len(vaos):  # o "z" do sono, solto acima do corpo, não faz sombra
        out[:cheia[vaos[-1]] + 1] = False
    return out


def _projetada(sil: np.ndarray, centro: tuple[int, int], f: float) -> np.ndarray:
    h, w = sil.shape
    xs = np.rint(centro[0] + (np.arange(w) - centro[0]) / f).astype(int)
    ys = np.rint(centro[1] + (np.arange(h) - centro[1]) / f).astype(int)
    return sil[np.clip(ys, 0, h - 1)][:, np.clip(xs, 0, w - 1)]


def mascara_sombra(sil: np.ndarray, centro: tuple[int, int], balanco: int, longe: float) -> np.ndarray:
    """Quanto da lanterna o corpo tapa em cada célula (0, meio, 1): na parede, a silhueta vista da chama
    (``longe`` = quanto ela cresce até lá); no piso, o pé dela esticado para longe da luz."""
    h, w = sil.shape
    c = (centro[0] + balanco * 5, centro[1] + balanco * 2)
    f = 1.0 + longe
    a = _projetada(sil, c, f - 0.012).astype(np.float32)
    b = _projetada(sil, c, f + 0.012)
    out = (a + b) / 2
    out[CHAO:] = 0
    pe = np.nonzero(sil[CHAO - 6:].any(axis=0))[0]
    if len(pe):
        estica = 26 + 4 * balanco
        for y in range(CHAO, min(FUNDO_CHAO - 2, h)):
            k = abs(y - (CHAO + 5))
            fim = min(w, pe[-1] + max(0, estica - k * 3))
            out[y, pe[0] + 3 + k // 2:fim] = 1.0
            out[y, max(0, fim - 6):fim] = 0.5
    return out


def contato(sil: np.ndarray) -> np.ndarray:
    """O escuro embaixo do corpo (0, .3, .55), que não depende de luz nenhuma."""
    h, w = sil.shape
    out = np.zeros((h, w), np.float32)
    ys = np.nonzero(sil.any(axis=1))[0]
    if not len(ys):
        return out
    base = min(h - 1, int(ys[-1]))
    xs = np.nonzero(sil[max(0, base - 3):base + 1].any(axis=0))[0]
    x0, x1 = int(xs[0]), int(xs[-1])
    for y, folga, v in ((base - 2, 1, 0.3), (base - 1, 3, 0.55), (base, 3, 0.55), (base + 1, 2, 0.55),
                        (base + 2, -3, 0.3)):
        if y < h:
            out[y, max(0, x0 - folga):x1 + 1 + folga] = v
    return out


def sombra(alb: np.ndarray, t: Tom, lamp: np.ndarray, janela: np.ndarray, nivel: int, tapa: np.ndarray,
           toca: np.ndarray) -> np.ndarray:
    """O quarto só onde há sombra (o resto transparente): sem a parte tapada da lanterna e da janela."""
    onde = (tapa > 0) & (nivel > 0) | (toca > 0)
    out = np.zeros_like(alb)
    ys, xs = np.nonzero(onde & (alb[..., 3] > 0))
    if not len(ys):
        return out
    c = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    a = quarto(alb[c], t, lamp[c] * (1 - tapa[c]), janela[c] * (1 - 0.6 * (toca[c] > 0)), nivel)
    # a parede lisa quase não pega a lanterna daquela distância: a sombra também escurece um degrau
    esc = 1 - np.maximum(toca[c], tapa[c] * 0.42 * NIVEIS[nivel])
    a[..., :3] = np.rint(a[..., :3] * esc[..., None]).astype(np.uint8)
    a[~(onde[c] & (alb[c][..., 3] > 0))] = 0
    out[c] = a
    return out


# ---------------------------------------------------------------- a Condessa e a gata


N_ALTO, N_LADO = 4, 5      # degraus da luz de cima (o céu) e da do lado (a lanterna)
FUNDO_ALTO, FUNDO_LADO = 44, 46  # px de corpo até a luz acabar


def _conta(rgb: np.ndarray, alto: np.ndarray, lado: np.ndarray, fio_cima: np.ndarray, fio_lado: np.ndarray,
           t: Tom, nivel: int, forca: float, ceu: float) -> np.ndarray:
    """A luz de cada pixel, pela cor e pelos degraus dele."""
    lam = NIVEIS[nivel] * forca
    rgb = rgb.astype(np.float32)
    cor_ceu = np.asarray(t.ceu, np.float32)
    luz = np.broadcast_to(np.asarray(t.ator, np.float32), rgb.shape).copy()
    luz += (cor_ceu / 255 * 0.42) * (alto * t.janela * ceu)[..., None]
    soma = np.zeros_like(rgb)
    soma += (cor_ceu * 0.42 * min(1.0, t.janela * 1.6) * ceu) * fio_cima[..., None]
    if lam > 0:
        k = (lam * (0.16 + 0.84 * lado))[..., None]
        luz += np.array([1.00, 0.66, 0.26], np.float32) * k
        soma += np.array([20, 8, 0], np.float32) * k
        soma += RIM_QUENTE * 0.52 * lam * fio_lado[..., None]
    return np.clip(np.rint(rgb * luz + soma), 0, 255).astype(np.uint8)


@lru_cache(maxsize=32)
def _tabela(t: Tom, nivel: int, forca: float, ceu: float) -> tuple[np.ndarray, ...]:
    """``_conta`` pronta para toda combinação de degraus, fios e valor de cor: um array por canal, no índice
    ``classe * 256 + valor`` (classe = alto, lado, fio de cima, fio do lado)."""
    n = (N_ALTO + 1) * (N_LADO + 1) * 4
    c = np.repeat(np.arange(n)[:, None], 256, axis=1)
    v = np.repeat(np.broadcast_to(np.arange(256), (n, 256))[..., None], 3, axis=2)
    alto = (c // 4 // (N_LADO + 1)).astype(np.float32) / N_ALTO
    lado = (c // 4 % (N_LADO + 1)).astype(np.float32) / N_LADO
    out = _conta(v, alto, lado, c // 2 % 2, c % 2, t, nivel, forca, ceu)
    return tuple(out[..., k].ravel() for k in range(3))


def _degrau_do_corpo(m: np.ndarray, fundo: int, eixo: int, n: int) -> np.ndarray:
    """O degrau (0..``n``) de cada pixel: cheio na borda, zero com ``fundo`` px de corpo antes dele."""
    s = np.cumsum(m, axis=eixo, dtype=np.int32)
    if eixo == 1:
        s[:, fundo:] -= s[:, :-fundo].copy()
    else:
        s[fundo:] -= s[:-fundo].copy()
    tab = np.rint(degraus(1 - np.arange(fundo + 1, dtype=np.float32) / fundo, n) * n).astype(np.int32)
    return tab[s]


@lru_cache(maxsize=48)
def _corpo(alfa: bytes, w: int) -> tuple[np.ndarray, np.ndarray]:
    """Do contorno do corpo (``px[..., 3] > 0``): onde ele está e o começo de cada pixel na ``_tabela``. A
    boca e a chama não mexem no contorno, então na fala isto quase sempre já está pronto."""
    m = np.frombuffer(alfa, bool).reshape(-1, w)
    classe = _degrau_do_corpo(m, FUNDO_ALTO, 0, N_ALTO) * (N_LADO + 1) + _degrau_do_corpo(
        m, FUNDO_LADO, 1, N_LADO)
    fio = m.copy()
    fio[1:] &= ~m[:-1]
    classe = classe * 2 + fio
    fio = m.copy()
    fio[:, 1:] &= ~m[:, :-1]
    onde = np.flatnonzero(m).astype(np.int32)
    return onde, ((classe * 2 + fio).ravel()[onde] * 256).astype(np.int32)


def ator(px: np.ndarray, t: Tom, nivel: int, forca: float, ceu: float = 1.0) -> np.ndarray:
    """O quadro (h, w, 4 RGBA) na luz do quarto. ``forca``: quanto da lanterna chega nele; o lado virado para
    ela (o esquerdo) pega mais e ganha o fio quente; em cima, o fio do céu.

    Roda a cada sílaba, mecha e piscada da chama: como a luz é em degraus, a cor sai de ``_tabela``."""
    onde, base = _corpo((px[..., 3] > 0).tobytes(), px.shape[1])
    de = px.reshape(-1, 4)[onde]
    para = de.copy()
    for k, tab in enumerate(_tabela(t, nivel, forca, ceu)):
        para[:, k] = tab[base + de[:, k]]
    out = np.zeros_like(px)
    out.reshape(-1, 4)[onde] = para
    return out


__all__ = ["CHAO", "DEGRAUS", "NIVEIS", "TONS", "Tom", "ator", "campo_feixe", "campo_janela",
           "campo_lanterna", "contato", "degraus", "mascara_sombra", "parte_do_dia", "quarto", "silhueta",
           "sombra", "tom"]

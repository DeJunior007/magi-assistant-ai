"""Tira as manchas de cor do visual ``rebecca`` depois do ``visual_recolor.recolorir`` (P/140, aprovada).

O recolor decide por cor, e o sprite usa os mesmos tons de pele, dourado e cabelo em coisas diferentes.
``limpar`` corrige, por posição e vizinhança, o que saiu com o material errado:

| regra | o que faz |
|---|---|
| pétala | a pétala de sakura não é olho: cores originais |
| chá | o pires (tom de cabelo) e o chá (dourado) junto da xícara: cores originais |
| broche | a gema do broche fica vinho em toda pose |
| barra | o bordado fino da saia em tom de pele: a rampa rosa do dourado, não azul-lilás |
| bota | fivela, cadarço e barra da meia em tom de pele ou dourado: cores originais |
| rosto | a sombra do cabelo na pele e as pintinhas: tom de pele, não o rosa da bochecha |
| brinco | o brinco não é emblema: creme original |
| braço | a pele grossa tomada por emblema ou friso volta à pele |

Só roda no visual com a chave ``limpeza`` (a Rebecca); os outros nem entram aqui.
"""
from __future__ import annotations

import numpy as np

from . import visual_recolor as vr

CREME = ("e8e8cc", "fbf7ee")
MEDIO = ("460f21", "7c1637", "c02d81", "b3262e", "b43c53", "d2566f")   # tons médios: mecha, gema, pires
ENGASTE = ("806164", "ac946f", "ae624c", "c08877", "747174", "a98968", "b8a575")
PETALA = ("f29aa8", "d2566f", "fbf7ee", "b43c53")
SAIA_MIN = 200                        # px: pano claro menor que isto não é a saia
MECHA_MIN = 80                        # px: tom médio maior que isto é mecha (o pires fica longe dela)


def _aberta(m: np.ndarray, k: int) -> np.ndarray:
    """Abertura por caixa k×k: só o que tem ao menos k px nos dois sentidos."""
    H, W = m.shape
    e = np.pad(m, ((0, k - 1), (0, k - 1)))
    for _ in range(k - 1):
        e = e[:, :-1] & e[:, 1:]
    for _ in range(k - 1):
        e = e[:-1] & e[1:]
    out = np.pad(e, ((k - 1, 0), (k - 1, 0)))
    for _ in range(k - 1):
        out = out[:, :-1] | out[:, 1:]
    for _ in range(k - 1):
        out = out[:-1] | out[1:]
    return out[:H, :W]


class _Quadro:
    """O quadro em famílias e cores, com máscaras guardadas, e a vizinhança de um pedaço só na janela dele."""

    def __init__(self, idx: np.ndarray, cores: list[tuple[int, int, int]]):
        self.idx, self.cores = idx, cores
        self._fam = [vr.familia(c) for c in cores]
        self._hex = [f"{r:02x}{g:02x}{b:02x}" for r, g, b in cores]

    def fam(self, *fs: str) -> np.ndarray:
        return vr._onde(self.idx, [f in fs for f in self._fam])

    def cor(self, *cs: str) -> np.ndarray:
        return vr._onde(self.idx, [h in cs for h in self._hex])

    def janela(self, y: np.ndarray, x: np.ndarray, r: int) -> tuple[tuple[slice, slice], np.ndarray]:
        """(janela, pedaço dilatado de ``r`` dentro dela)."""
        H, W = self.idx.shape
        y0, y1 = max(0, int(y.min()) - r), min(H, int(y.max()) + r + 1)
        x0, x1 = max(0, int(x.min()) - r), min(W, int(x.max()) + r + 1)
        j = np.zeros((y1 - y0, x1 - x0), bool)
        j[y - y0, x - x0] = True
        return (slice(y0, y1), slice(x0, x1)), vr._dilatar(j, r)

    def anel(self, y: np.ndarray, x: np.ndarray, r: int = 1) -> tuple[tuple[slice, slice], np.ndarray]:
        """(janela, o contorno de ``r`` px do pedaço dentro dela)."""
        jan, d = self.janela(y, x, r)
        d[y - jan[0].start, x - jan[1].start] = False
        return jan, d


def limpar(a: np.ndarray, out: np.ndarray, idx: np.ndarray, cores: list, m: dict[str, np.ndarray],
           v: dict) -> np.ndarray:
    """``a`` = original RGBA, ``out`` = o recolorido (alterado aqui mesmo e devolvido), ``idx``/``cores`` =
    ``vr._indice_cores(a)``, ``m`` = ``vr.mascaras(a)``, ``v`` = as rampas do visual."""
    if not cores:
        return out
    q = _Quadro(idx, cores)
    op = idx >= 0
    ys, xs = np.flatnonzero(op.any(1)), np.flatnonzero(op.any(0))
    topo, alto = int(ys[0]), int(ys[-1] - ys[0] + 1)
    em_pe = alto > xs[-1] - xs[0] + 1

    def altura(y: np.ndarray) -> float:
        return (y.mean() - topo) / alto

    def original(z: np.ndarray) -> None:
        out[z] = a[z]

    def rampa(z: np.ndarray, alvo: str, fonte: str | None = None) -> None:
        """Os tons de ``z`` na rampa nova ``alvo``: pela rampa de origem ``fonte`` ou por claridade."""
        zi = idx[z]
        for i in np.unique(zi):
            c = cores[i]
            novo = (v[alvo][vr.na_rampa(c, vr.FONTE[fonte])] if fonte
                    else vr._por_claridade(c, v[alvo], (0.5, 0.8)))
            out[z & (idx == i), :3] = vr._h(novo)

    pele, so_pele, rubor = q.fam("pele", "rubor"), q.fam("pele"), q.fam("rubor")
    branco = q.fam("branco")
    creme, medio = q.cor(*CREME), q.cor(*MEDIO)
    tom = q.fam("cabelo") | q.cor("b3262e", "b43c53")
    zonas = m["acabamento"] | m["emblema"]

    # pétala: pedaço pequeno só com as cores dela, solto ou na ponta dos dedos
    miolo = q.cor("f29aa8")
    if miolo.any():
        for y, x in vr._componentes(q.cor(*PETALA)):
            if len(y) > 40 or miolo[y, x].sum() < 0.3 * len(y):
                continue
            jan, anel = q.anel(y, x)
            if (anel & ~op[jan]).sum() >= 0.5 * anel.sum():
                out[y, x] = a[y, x]

    # xícara: creme, larga, na altura das mãos, com pele por perto
    meds = vr._componentes(medio)
    mechas = None
    for y, x in vr._componentes(creme):
        x0, x1, y0, y1 = int(x.min()), int(x.max()), int(y.min()), int(y.max())
        w, h = x1 - x0 + 1, y1 - y0 + 1
        if len(y) < 30 or w < 1.2 * h or w < 10 or not 0.3 < altura(y) < 0.75:
            continue
        jan, perto = q.janela(y, x, 4)
        if not (perto & pele[jan]).any() or m["verde"][y0:y1 + 4, x0:x1 + 1].sum() >= 8:   # a alga do onigiri
            continue
        jan, perto = q.janela(y, x, 2)
        cha = np.zeros_like(op)
        cha[jan] = perto
        cha[:max(y0 - 2, 0)] = cha[y1 + 1:] = False
        cha[:, :x0] = cha[:, x1 + 1:] = False
        original(cha & q.fam("dourado", "pele") & ~m["verde"])
        # o pires: o tom de cabelo em volta e embaixo da xícara, longe das mechas
        if mechas is None:
            mechas = np.zeros_like(op)
            for my, mx in meds:
                if len(my) > MECHA_MIN:
                    mechas[my, mx] = True
            mechas = vr._dilatar(mechas, 2)
        zona = np.zeros_like(op)
        zona[max(y0 - 2, 0):y1 + 25, max(x0 - 14, 0):x1 + 15] = True
        original(zona & tom & m["cabelo"] & ~mechas)

    # broche: redondo, de tom médio, com o engaste em volta
    engaste = q.cor(*ENGASTE)
    for y, x in meds:
        if not 18 <= len(y) <= 60 or not 0.3 < altura(y) < 0.62 or not vr._compacto(y, x):
            continue
        jan, anel = q.anel(y, x, 2)
        if (anel & engaste[jan]).sum() >= 4 and not (anel & ~op[jan]).any():
            z = np.zeros_like(op)
            z[y, x] = True
            perto = vr._dilatar(z, 2) & tom & ~vr._dilatar(medio & ~z, 1)
            original((z | perto) & (m["cabelo"] | m["gema"]))

    # barra da saia: fino, em tom de pele, encostado no pano claro (a coxa na sombra é pele)
    quente = pele | q.fam("dourado")
    pano = (branco | q.fam("cinza")) & ~creme
    saia = np.zeros_like(op)
    for y, x in vr._componentes(pano | (q.fam("dourado") & vr._dilatar(pano, 1))):
        if len(y) >= SAIA_MIN and altura(y) > 0.4:
            saia[y, x] = True
    grosso = _aberta(quente, 4)
    for y, x in vr._componentes(grosso):    # faixa baixa e larga com pano claro em volta é bordado
        if y.max() - y.min() < 6:
            jan, anel = q.anel(y, x)
            if (anel & branco[jan]).sum() >= 0.3 * anel.sum():
                grosso[y, x] = False
    carne = vr._dilatar(grosso, 2) & quente
    barra = quente & ~carne & ~zonas & vr._dilatar(saia, 2) & vr._dilatar(saia & branco, 3)
    for y, x in vr._componentes(q.cor("87504f") & barra):
        if len(y) > 12 and altura(y) > 0.8 and len(y) >= 2 * (y.max() - y.min() + 1):
            jan, anel = q.anel(y, x)
            if (anel & branco[jan]).sum() < 0.15 * anel.sum():
                barra[y, x] = False
    rampa(barra & pele, "dourado")

    # bota e barra da meia: miúdo sobre escuro, no pé da figura em pé
    if em_pe:
        escuro = q.fam("escuro", "neutro_escuro", "verde", "cabelo")
        for y, x in vr._componentes(quente & ~barra & ~grosso):
            if len(y) > 40 or altura(y) < 0.74:
                continue
            jan, anel = q.anel(y, x)
            if (anel & escuro[jan]).sum() >= 0.6 * anel.sum():
                out[y, x] = a[y, x]

    # rosto: rubor que não é bochecha (sem o tom claro) encostado no cabelo, ou pintinha da figura deitada
    claro, sombra = q.cor("c08877"), q.cor("ae624c", "c08877")
    dorme = not em_pe and not m["olho"].any()
    for y, x in vr._componentes(rubor & ~barra):
        if claro[y, x].mean() >= 0.5 or altura(y) > 0.8:
            continue
        jan, anel = q.anel(y, x)
        n = anel.sum()
        if (anel & so_pele[jan]).sum() < 0.2 * n:
            continue
        if (anel & m["cabelo"][jan]).sum() >= 0.2 * n or (dorme and len(y) <= 10):
            z = np.zeros_like(op)
            z[y, x] = sombra[y, x]
            rampa(z, "pele", "pele")

    # brinco: a moldura creme com o vermelho dentro (o cabelo pode encostar); no onigiri, a tampa vinho dele
    verm, vinho = q.cor("b3262e"), q.cor("7c1637")
    if verm.any():
        for y, x in vr._componentes(creme | verm | vinho):
            if len(y) <= 110 and verm[y, x].sum() >= 3 and creme[y, x].sum() >= 15:
                z = zonas[y, x]
                out[y[z], x[z]] = a[y[z], x[z]]
    for y, x in vr._componentes(creme):
        x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
        if 25 <= len(y) <= 45 and x1 - x0 < 11 and y1 - y0 < 17 and verm[y0:y1 + 1, x0:x1 + 1].sum() >= 3:
            jan, perto = q.janela(y, x, 2)
            z = perto & (zonas & (creme | branco))[jan]
            out[jan][z] = a[jan][z]
    for y, x in vr._componentes(creme | vinho):
        n = creme[y, x].sum()
        cabe = len(y) <= 45 and 15 <= n <= 30 and len(y) - n >= 8 and x.max() - x.min() < 9
        if cabe and 0.2 < altura(y) < 0.5:
            z = vinho[y, x] & m["cabelo"][y, x]
            out[y[z], x[z]] = a[y[z], x[z]]

    # pele grossa tomada por emblema ou friso
    z = grosso & pele & zonas
    if z.any():
        rampa(vr._dilatar(z, 1) & zonas & pele, "pele", "pele")
    return out


__all__ = ["limpar"]

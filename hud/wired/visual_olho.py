"""O olho do visual ``rebecca`` (opção D da P/142, aprovada em 2026-12-02): íris vermelha, disco dourado
sombreado e pupila escura, a partir dos pixels da íris oficial.

Cada pixel guarda o tom oficial (escuro em cima, luz embaixo) e só troca de rampa conforme a zona. A zona vem
de um gabarito por vista (``perto`` e ``longe`` de frente, ``virada``), preso à **luz de baixo** da íris
(``LUZ``), que aparece em todo olho aberto ou meio aberto: a pálpebra corta o mesmo desenho sem mover o disco.
Cílio, branco e brilho não mudam. No quadro espelhado (andar para a direita) o gabarito espelha junto.

Também acerta o que a máscara do olho perde: a faixa escura sob a pálpebra e o canto de fora (saíam verdes,
como cabelo) e o olho de ``fogueira:acordar`` em que ela não acha íris nenhuma. A íris sem a luz de baixo
(``deitar``) fica com um disco curto no meio. Roda depois do recolor, só no visual com a chave ``olho_disco``.
"""
from __future__ import annotations

import numpy as np

from . import visual_recolor as vr

LUZ = "f29aa8"
CILIO = ("140e1b",)
ESCUROS = ("140e1b", "0f0106", "26000b", "1d0006", "000101")    # o cílio nos desenhos de deitar e acordar
BRANCO = ("e8e8cc", "fbf7ee", "c6b6ab", "dce3ec")
FAIXA = ("3d0116", "460f21", "7c1637", "b43c53", "d2566f")      # tons da íris na sombra da pálpebra
CANTO = ("3d0116", "460f21")
OLHO_MIN = 18                         # px: pedaço menor da máscara é canto solto, não íris
SOLTO = (12, 45)                      # px do olho que a máscara não achou
ROSTO_VIRADO = 34                     # px: rosto mais estreito que isto está de lado
PAR = (24, 1)                         # do olho de longe ao de perto: 24 px para o lado e 1 para cima
# linha relativa à luz de baixo → (x0, x1) relativos a ela (de frente são 2 px e o da esquerda é o 0)
DISCO = {"perto": {-5: (0, 1), -4: (-1, 2), -3: (-1, 2), -2: (-1, 2), -1: (0, 1)},
         "longe": {-5: (-1, 0), -4: (-1, 1), -3: (-1, 1), -2: (-1, 1), -1: (0, 0)},
         "virada": {-5: (-1, 0), -4: (-2, 1), -3: (-2, 1), -2: (-2, 1), -1: (-1, 0)}}
PUPILA = {"perto": {-4: (0, 1), -3: (0, 1)}, "longe": {-4: (0, 0), -3: (0, 0)},
          "virada": {-4: (-1, -1), -3: (-1, -1)}}


def _tem(g: dict, dy: int, dx: int) -> bool:
    f = g.get(dy)
    return f is not None and f[0] <= dx <= f[1]


def _ancora(luz: np.ndarray, ys: np.ndarray, xs: np.ndarray) -> tuple[int, int, int] | None:
    """(px da luz de baixo, x do começo dela, y), na linha mais baixa da íris que a tem."""
    z = luz[ys, xs]
    if not z.any():
        return None
    y = int(ys[z].max())
    v = np.sort(xs[z & (ys == y)])
    v = max(np.split(v, np.flatnonzero(np.diff(v) > 1) + 1), key=len)
    return len(v), int(v[0]), y


def _iris(a_olho: np.ndarray, cilio: np.ndarray, pele: np.ndarray, faixa: np.ndarray
          ) -> list[tuple[np.ndarray, np.ndarray]]:
    """As íris da máscara: pedaço com o cílio em cima e a bochecha embaixo (a veia de raiva, a pétala e a
    gema do broche não têm), com a faixa escura logo abaixo da pálpebra."""
    out = []
    for ys, xs in vr._componentes(a_olho):
        if len(ys) < OLHO_MIN or ys.min() < 3 or ys.min() + 4 > len(a_olho):
            continue
        y0, x0, x1 = int(ys.min()), int(xs.min()), int(xs.max()) + 1
        em_cima = cilio[max(0, y0 - 3):y0 + 3, x0:x1].any(0).mean()
        if em_cima < 0.4 or pele[ys.max() + 1:ys.max() + 4, x0:x1].mean() < 0.4:
            continue
        z = np.zeros(a_olho.shape, bool)
        z[ys, xs] = True
        for _ in range(3):
            z[y0 - 3:y0 + 3, x0:x1] |= z[y0 - 2:y0 + 4, x0:x1] & faixa[y0 - 3:y0 + 3, x0:x1]
        out.append(np.nonzero(z))
    return out


def _solto(cor, pele: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """O olho que a máscara não achou: poucos px de tons da íris, com cílio em cima, branco ao lado e bochecha
    embaixo."""
    tom, branco, escuro = cor(*vr.FONTE["olho"], "c02d81"), cor(*BRANCO), cor(*ESCUROS)
    bochecha = cor("c08877", "ae624c", "c9927a")
    for ys, xs in vr._componentes(tom):
        y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
        if not SOLTO[0] <= len(ys) <= SOLTO[1] or x1 - x0 > 10 or y1 - y0 > 10 or y0 < 4:
            continue
        if (branco[y0 - 1:y1 + 1, x0 - 1:x1 + 1].sum() >= 3
                and escuro[y0 - 3:y0 + 2, x0:x1].any(0).mean() >= 0.6
                and bochecha[y1 - 1:y1 + 3, x0:x1 + 2].mean() >= 0.3
                and pele[y1:y1 + 4, x0 - 3:x1].mean() >= 0.6):
            return [(ys, xs)]
    return []


def _completa(olho: np.ndarray, faixa: np.ndarray, canto: np.ndarray, branco: np.ndarray,
              cilio: np.ndarray, ys: np.ndarray, xs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A íris mais os px soltos da máscara junto dela, a faixa ao lado e o escuro do canto de fora."""
    H, W = olho.shape
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = max(1, int(xs.min()) - 4), min(W - 1, int(xs.max()) + 5)
    z = np.zeros((H, W), bool)
    z[ys, xs] = True
    z[y0:y1, x0:x1] |= olho[y0:y1, x0:x1]
    for _ in range(3):
        lados = z[y0:y0 + 2, x0 - 1:x1 - 1] | z[y0:y0 + 2, x0 + 1:x1 + 1]
        z[y0:y0 + 2, x0:x1] |= lados & faixa[y0:y0 + 2, x0:x1]
    for y, x in zip(*np.nonzero(canto[y0 - 2:y1, x0:x1] & ~z[y0 - 2:y1, x0:x1]), strict=True):
        y, x = y + y0 - 2, x + x0
        jan = np.s_[y - 1:y + 2, x - 1:x + 2]
        if branco[jan].sum() >= 2 and (branco[jan] | cilio[jan] | z[jan]).sum() >= 4:
            z[y, x] = True
    return np.nonzero(z)


def pintar(a: np.ndarray, out: np.ndarray, idx: np.ndarray, cores: list[tuple[int, int, int]],
           m: dict[str, np.ndarray], v: dict) -> None:
    """Pinta em ``out`` (já recolorido, íris na rampa ``olho``) o disco, a pupila e os cantos do olho."""
    hexes = [f"{r:02x}{g:02x}{b:02x}" for r, g, b in cores]

    def cor(*cs: str) -> np.ndarray:
        return vr._onde(idx, [h in cs for h in hexes])

    pele = cor(*vr.FONTE["pele"], *vr.FONTE["rubor"])
    if not m["olho"].any():
        olhos = _solto(cor, pele)
        if not olhos:
            return
    else:
        cilio, faixa = cor(*CILIO), cor(*FAIXA)
        olhos = _iris(m["olho"], cilio, pele, faixa)
        if not olhos:
            return
    luz, branco, virado = cor(LUZ), cor(*BRANCO), False
    anc = [_ancora(luz, *e) for e in olhos]
    tem = [k for k in anc if k]
    espelho = False
    if len(olhos) == 2 and tem:
        if len(tem) == 1:   # a lágrima cobre a luz de um olho: vale a do outro, na distância fixa
            _, x, y = tem[0]
            anc = [k or (2, *((x - PAR[0], y + PAR[1]) if e[1].mean() < x else (x + PAR[0], y - PAR[1])))
                   for k, e in zip(anc, olhos, strict=True)]
        esq, dir_ = sorted(anc, key=lambda k: k[1])
        espelho = dir_[2] > esq[2]        # o olho de longe é o mais baixo; no quadro normal, o da esquerda
        longe = dir_ if espelho else esq
    elif len(olhos) == 1 and anc[0]:
        c = max(vr._componentes(pele), key=lambda k: len(k[0]), default=None)
        virado = c is not None and np.ptp(c[1]) + 1 < ROSTO_VIRADO
        longe = anc[0] if np.ptp(olhos[0][1]) < 9 else None
    else:
        longe = None
    for (ys, xs), k in zip(olhos, anc, strict=True):
        vista = None
        if k:
            n, ax, ay = k
            vista = "longe" if k == longe else "perto"
            if n >= 3 or virado:
                vista = "virada"
                ax += n == 3
                y0, y1 = max(0, ay - 4), ay
                antes = branco[y0:y1, max(0, int(xs.min()) - 3):int(xs.min())].sum()
                espelho = antes > branco[y0:y1, int(xs.max()) + 1:int(xs.max()) + 4].sum()
        if m["olho"].any():
            ys, xs = _completa(m["olho"], faixa, cor(*CANTO), branco, cilio, ys, xs)
        meio, topo, base = round(float(xs.mean())), int(ys.min()), int(ys.max())
        for y, x in zip(ys.tolist(), xs.tolist(), strict=True):
            c = cores[idx[y, x]]
            tom = vr.na_rampa(c, vr.FONTE["olho"])
            zona = "olho"
            if vista:
                dx = x - ax
                if espelho:
                    dx = (0 if vista == "virada" else 1) - dx
                if _tem(PUPILA[vista], y - ay, dx):
                    zona = "olho_pupila"
                elif _tem(DISCO[vista], y - ay, dx):
                    zona = "olho_disco"
            elif abs(x - meio) <= 1 and topo < y < base:
                zona = "olho_disco"
            out[y, x, :3] = vr._h(v[zona][tom])

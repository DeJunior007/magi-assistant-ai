"""Recolor do corpo da Condessa por material (rampas), para o ``CondessaAtor.definir_visual``.

Só a lógica genérica de cor do recolor aprovado em 2026-11-29 (SDD condessa-acessorios; o script de
referência fica fora do repo, em ``condessa-pet/pixel-art/visual_recolor.py``):

- ``familia(rgb)``: a família de material de uma cor (a regra HSV da paleta do sprite).
- ``FONTE``: as rampas de origem (cores exatas da folha oficial dela), do escuro ao claro.
- ``na_rampa``: o tom de uma cor na rampa de origem (exato, senão o mais próximo em OKLab).
- ``mascara_casaco``: o verde saturado do casaco, sem os pedaços < ``VERDE_MIN`` px (o contorno verde do
  cabelo não é casaco).
- ``recolorir(a, visual)``: troca cada material pela rampa nova do ``visual`` (mesmo número de tons, mesma
  ordem). Como no script de referência, a decisão é **por cor**: uma cor da família verde muda quando
  algum pixel dela está na máscara do casaco; o contorno ``011213`` muda sempre.
- ``criar(nome)`` → ``fn(QImage) -> QImage``.

``VISUAIS``: ``pokemon`` (casaco azul do Ash), ``witcher`` (W1, prioridade SSS: roupa marrom de couro,
cabelo branco/prata, olhos de bruxo com pupila vertical) e ``rebecca``. Para os dois últimos vieram do
script de referência as **máscaras por posição** (``mascaras``): olho (caixa em volta das sementes da íris),
casaco (verde e o que ele envolve: acabamento, emblema), gema do broche e o cabelo (componentes grandes de
tom de cabelo e o que encosta neles; botas, contorno do Pochita e brinco não são cabelo). O resultado é o
mesmo do script de referência, pixel a pixel (conferido nas 4 vistas). O medalhão do Witcher é arte e fica
fora do repo (W2). A ``rebecca`` passa ainda pelo ``visual_olho`` e pelo ``visual_limpeza``.
"""
from __future__ import annotations

import colorsys
from functools import lru_cache

import numpy as np
from PySide6.QtGui import QImage

# rampas de origem (cores exatas da folha oficial), do escuro ao claro (claridade OKLab)
FONTE = {
    "cabelo": ["1d0006", "26000b", "3d0116", "460f21", "7c1637", "c02d81"],
    "pele": ["a98968", "c9927a", "c89c76", "cba079", "d6b18d"],
    "rubor": ["87504f", "ae624c", "c08877"],
    "casaco": ["03200f", "052717", "072c1e", "123824"],
    "dourado": ["ac946f", "b8a575", "b8b383", "d6c78f"],
    "contorno": ["011213"],   # quase-preto azul-petróleo das sombras do casaco
    "rubi": ["b3262e", "b43c53"],                                              # brinco e brilho do broche
    "olho": ["2a2e70", "3d0116", "460f21", "7c1637", "b43c53", "d2566f", "f29aa8"],
}
# a folha ``pcsentada`` (arte própria, sentada de costas) tem quase-pretos que só existem nela; para o recolor valem como
# o tom da folha oficial: a sombra do casaco e o traço do cabelo. Sem visual de jogo, nada muda nela
IGUAIS = {"071319": "011213", "091a1f": "011213", "12020c": "1d0006", "160711": "1d0006", "19020f": "1d0006"}
FAMILIA_DA_RAMPA = {"cabelo": "cabelo", "pele": "pele", "rubor": "rubor", "casaco": "verde",
                    "dourado": "dourado"}
VERDE_MIN = 30                       # px: verde em pedaço menor que isto é contorno do cabelo, não casaco
OLHO_SEMENTES = ("2a2e70", "f29aa8")  # só aparecem na íris
OLHO_FOLGA = (4, 2)                   # caixa do olho = sementes ± (x, y)
OLHO_EMENDA = 2                       # linhas, no máximo, entre duas caixas da mesma íris (uma sobre a outra)
CABELO_MIN = 300                      # px: componente de tom de cabelo maior que isto é o cabelo
GEMA_MAX = 120                        # px: pedaço pequeno de tom de cabelo cercado de casaco é a gema do broche
EMBLEMA_MAX = 90                      # px: mancha clara cercada de casaco (borboleta, caveira)
# RC1 (2026-11-30, cores coerentes em todas as animações)
MECHA_CLARA = "c02d81"                # o rosa mais claro: só existe no cabelo (mecha solta é cabelo)
MECHA_MEDIA = "7c1637"                # o tom médio, quase só no cabelo: traço que encosta nele é mecha
TRACO = ("1d0006", "26000b", "3d0116", "460f21")   # os tons escuros, que também riscam a pele
TRACO_PELE = 2                        # px: traço cercado de pele (fechamento de raio 2) e longe do
                                      # cabelo claro é da pele (dedos, cílio), não do cabelo
SOMBRA_MIN = 40                       # px: pedaço solto cheio de tom de cabelo, a partir disto…
SOMBRA_MIOLO = 0.25                   # …com ≥ 25 % de miolo (8 vizinhos do mesmo tom: não é traço)…
SOMBRA_ALTURA = 0.7                   # …e o centro nos 70 % de cima da figura (as botas ficam) é cabelo
LINGUA, LINGUA_MIN = "d2566f", 20     # px: a língua; em volta dela (5 px, 6 acima) tom de cabelo é boca
IRIS_VERMELHA = ("b3262e", "b43c53", "d2566f")   # a íris entreaberta (sem as sementes) usa estes
OLHO_BRANCO = ("e8e8cc", "fbf7ee")    # o branco do olho
ARREGALADO = 4                        # px: de pé e com este tanto do branco mais claro em volta: bem aberto
DE_PE_MIN = 215                       # px: a altura da figura em pé
OLHO_MAX = 60                         # px: o olho entreaberto é pequeno
ZONAS = ("gema", "emblema", "acabamento")
RAMPAS = (*FONTE, *ZONAS, "olho_detalhe", "olho_disco", "olho_pupila", "luvas", "limpeza")
PUPILA = {"witcher": "1a0c00"}

# rampas novas (mesmo número de tons e mesma ordem); ausente = fica como está
VISUAIS: dict[str, dict[str, list[str]]] = {
    # Ash (Kanto), aprovado 2026-11-29 (prévias 76–80): só o verde do casaco vira azul-royal
    "pokemon": {
        "casaco": ["0d1d5c", "142a7a", "1d3a9a", "2f55c0"],
        "contorno": ["06102e"],
        # luvas sem dedos cinza-escuras (protótipo 74, aprovado 2026-11-29; esquecidas até 2026-12-01)
        "luvas": ["17161c", "222129", "2e2d37", "3c3b47", "4d4c5a"],
    },
    # bruxo (aprovado 2026-11-29, prévias 62–66): couro marrom escuro, cabelo branco/prata (o contorno
    # fica escuro para não sumir no fundo claro), íris dourada de bruxo com pupila vertical
    "witcher": {
        "cabelo": ["24242c", "34353f", "565a66", "7f838f", "c4c8d1", "f3f5f9"],
        "casaco": ["1c110a", "26170d", "321f12", "4a321e"],
        "contorno": ["120b06"],
        "olho": ["5a2e00", "7a3f00", "9a5600", "e09a10", "f7bf2a", "ffd84a", "fff2a6"],
        "olho_detalhe": "pupila",
    },
    # Rebecca (Edgerunners, aprovada 2026-11-29, prévias 57–61); o glitch fica para o A3
    "rebecca": {
        "cabelo": ["0c2420", "15362f", "235448", "3e7f6c", "8fd5bb", "cbffe9"],
        "pele": ["8a90b6", "a6aed0", "b8c1df", "c6cfea", "dde4f6"],
        "rubor": ["6c6390", "c96a98", "dda3c6"],
        "casaco": ["0a0f30", "0f1640", "17205a", "2a3878"],
        "dourado": ["b8336f", "d24f8a", "e86ea6", "ff9cc6"],
        "rubi": ["e0206f", "ff4f97"],
        "contorno": ["060a1c"],
        # olho D da P/142 (2026-12-02): íris vermelha, disco dourado e pupila (``visual_olho``)
        "olho": ["52202c", "360a12", "4a0e16", "8c2224", "c2423a", "dc6850", "ffc09c"],
        "olho_disco": ["74381e", "4e1a10", "5e2212", "a8581e", "d8923a", "eebc62", "ffe4ac"],
        "olho_pupila": ["2c060c", "26040a", "2c060c", "4a1010", "6c2412", "a85424", "ffc09c"],
        "acabamento": ["4f8a1c", "7cc22e", "a6ec44", "d2ff7a"],
        "emblema": ["a8285e", "d8407e", "f06fa4", "ffb2d2"],
        "gema": ["1a0010", "2a0018", "7a0a3a", "a50f4c", "ff3d8b", "ffa0c8"],
        "limpeza": True,               # as manchas (barra, broche, xícara…): ``visual_limpeza``
    },
}
_FMT = QImage.Format.Format_RGBA8888


def _h(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


@lru_cache(maxsize=4096)
def familia(rgb: tuple[int, int, int]) -> str:
    """A família de material de uma cor (regra da paleta do sprite da Condessa)."""
    h, s, v = colorsys.rgb_to_hsv(*(np.asarray(rgb, float) / 255))
    h *= 360
    if v < 0.10:
        return "escuro"
    if 120 <= h <= 175:
        return "verde"
    if (h >= 315 or h <= 2) and s >= 0.6:
        return "cabelo"
    if 5 <= h <= 22 and s >= 0.62:
        return "laranja"
    if (h <= 15 or h >= 350) and 0.35 <= s < 0.62 and v >= 0.45:
        return "rubor"
    if 36 <= h <= 60 and s >= 0.25 and v >= 0.6:
        return "dourado"
    if 15 < h < 40 and 0.3 <= s < 0.5 and v >= 0.6:
        return "pele"
    if s < 0.25 and v >= 0.6:
        return "branco"
    if s < 0.45 and 0.25 <= v < 0.6:
        return "cinza"
    if v < 0.25:
        return "neutro_escuro"
    return "outros"


def oklab(rgb) -> np.ndarray:
    c = np.atleast_2d(np.asarray(rgb, float)) / 255
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(lin @ m1.T)
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return lms @ m2.T


def na_rampa(rgb, fonte: list[str], limite: float | None = None) -> int | None:
    """Índice do tom na rampa de origem: exato, senão o mais próximo em OKLab (até ``limite``)."""
    hx = "".join(f"{int(v):02x}" for v in rgb)
    if hx in fonte:
        return fonte.index(hx)
    d = np.linalg.norm(oklab([_h(f) for f in fonte]) - oklab(rgb), axis=1)
    i = int(np.argmin(d))
    return i if limite is None or d[i] <= limite else None


def _por_claridade(rgb, alvo: list[str], faixa=(0.35, 0.95)) -> str:
    t = (float(oklab(rgb)[0, 0]) - faixa[0]) / (faixa[1] - faixa[0])
    return alvo[int(np.clip(t * len(alvo), 0, len(alvo) - 1))]


for _k in FONTE:   # escuro → claro na origem (como o script de referência)
    FONTE[_k] = sorted(FONTE[_k], key=lambda h: float(oklab(_h(h))[0, 0]))


def _trechos(m: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Os trechos horizontais de ``m`` na ordem de leitura: (y, x inicial, x final exclusivo, rótulo), com o
    rótulo = índice do primeiro trecho do pedaço 8-conexo. Liga os trechos de linhas vizinhas que se tocam e
    propaga o menor índice com salto de ponteiros (numpy puro: o HUD roda no python do sistema, sem scipy)."""
    H, W = m.shape
    p = np.zeros((H, W + 2), np.int8)
    p[:, 1:-1] = m
    d = np.diff(p, axis=1)
    y, x0 = np.nonzero(d == 1)
    x1 = np.nonzero(d == -1)[1]
    n = len(y)
    lab = np.arange(n)
    if n < 2:
        return y, x0, x1, lab
    K = W + 2
    lo = np.searchsorted(y * K + x1, (y + 1) * K + x0, "left")   # os de baixo que tocam (8 vizinhos)
    hi = np.searchsorted(y * K + x0, (y + 1) * K + x1, "right")
    q = np.maximum(hi - lo, 0)
    a = np.repeat(np.arange(n), q)
    b = np.arange(len(a)) - np.repeat(np.cumsum(q) - q, q) + np.repeat(lo, q)
    while True:
        la, lb = lab[a], lab[b]
        dif = la != lb
        if not dif.any():
            return y, x0, x1, lab
        a, b, la, lb = a[dif], b[dif], la[dif], lb[dif]
        np.minimum.at(lab, np.maximum(la, lb), np.minimum(la, lb))
        while True:   # salto de ponteiros: o rótulo do trecho do rótulo
            pulo = lab[lab]
            if (pulo == lab).all():
                break
            lab = pulo


def _pixels(y: np.ndarray, x0: np.ndarray, x1: np.ndarray, lab: np.ndarray
            ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(ys, xs, rótulo) de cada pixel dos trechos, na ordem de leitura."""
    t = x1 - x0
    ids = np.repeat(lab, t)
    xs = np.arange(len(ids)) - np.repeat(np.cumsum(t) - t, t) + np.repeat(x0, t)
    return np.repeat(y, t), xs, ids


def _rotulos(m: np.ndarray) -> np.ndarray:
    """Rótulo de componente 8-conexo por pixel (−1 fora): o menor índice do pedaço na caixa de ``m``."""
    out = np.full(m.shape, -1, np.int64)
    y, x0, x1, lab = _trechos(m)
    if len(y):
        ini = (y - y[0]) * (x1.max() - x0.min()) + x0 - x0.min()
        ys, xs, ids = _pixels(y, x0, x1, lab)
        out[ys, xs] = ini[ids]
    return out


def _indice_cores(a: np.ndarray) -> tuple[np.ndarray, list[tuple[int, int, int]]]:
    """(mapa (H, W) com o índice da cor de cada pixel opaco ou −1, lista das cores)."""
    opaco = a[..., 3] > 0
    chave = (a[..., 0].astype(np.int32) << 16) | (a[..., 1].astype(np.int32) << 8) | a[..., 2]
    unicas, inv = np.unique(chave[opaco], return_inverse=True)
    idx = np.full(a.shape[:2], -1, np.int32)
    idx[opaco] = inv
    cores = [(int(k >> 16), int((k >> 8) & 255), int(k & 255)) for k in unicas]
    return idx, cores


def _onde(idx: np.ndarray, escolha: list[bool]) -> np.ndarray:
    """Máscara dos pixels cuja cor (índice em ``idx``) está escolhida."""
    return np.append(np.asarray(escolha, bool), False)[idx]


def _dilatar(m: np.ndarray, r: int) -> np.ndarray:
    """Disco de raio ``r`` (dx² + dy² ≤ r² + r), como no script de referência."""
    out = m.copy()
    H, W = m.shape
    p = np.pad(m, r)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r + r:
                out |= p[r + dy:r + dy + H, r + dx:r + dx + W]
    return out


def _erodir(m: np.ndarray, r: int) -> np.ndarray:
    return ~_dilatar(~m, r)


def _componentes(m: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Pedaços 8-conexos de ``m``: [(ys, xs)]."""
    if not m.any():
        return []
    ys, xs, ids = _pixels(*_trechos(m))
    ordem = np.argsort(ids, kind="stable")
    ys, xs, ids = ys[ordem], xs[ordem], ids[ordem]
    cortes = np.nonzero(np.diff(ids))[0] + 1
    return list(zip(np.split(ys, cortes), np.split(xs, cortes), strict=True))


def _forma_emblema(ys: np.ndarray, xs: np.ndarray) -> bool:
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    return min(h, w) >= 3 and len(ys) / (h * w) >= 0.4 and len(ys) >= 6


def _compacto(ys: np.ndarray, xs: np.ndarray) -> bool:
    """Redondo e cheio (o broche), não comprido (a mecha): ≥ 60 % da caixa e lados até 1:2."""
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    return len(ys) / (h * w) >= 0.6 and max(h, w) <= 2 * min(h, w)


def _sombra_de_cabelo(ys: np.ndarray, xs: np.ndarray, tom: np.ndarray, topo: int, alto: int) -> bool:
    """RC1: pedaço solto **cheio** de tom de cabelo (a sombra do cabelo atrás do pescoço, o cabelo por trás
    do corpo) no alto da figura é cabelo; traço (contorno da mão, cílio), broche (compacto) e botas não."""
    if len(ys) < SOMBRA_MIN or _compacto(ys, xs):
        return False
    if (ys.mean() - topo) / alto > SOMBRA_ALTURA:
        return False
    H, W = tom.shape
    p = np.pad(tom, 1)
    viz = sum(p[1 + dy + ys, 1 + dx + xs].astype(int) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
              if dy or dx)
    return float((viz == 8).mean()) >= SOMBRA_MIOLO


def _olho_entreaberto(onde, fam, hexes, olho: np.ndarray, tom_olho: np.ndarray) -> np.ndarray:
    """RC1: o olho sem as sementes da íris (entreaberto, de lado): pedaço dos vermelhos da íris com a
    bochecha logo abaixo, encostado na pele e com o branco do olho a até 3 px; o brinco (vermelho no corpo
    branco) e o broche (pele em cima, casaco embaixo) não."""
    H, W = olho.shape
    pele = onde(lambda c: fam[c] in ("pele", "rubor"))
    branco = _dilatar(onde(lambda c: hexes[c] in OLHO_BRANCO), 3)
    iris = onde(lambda c: hexes[c] in IRIS_VERMELHA) & ~olho
    out = np.zeros((H, W), bool)
    de_pe = np.ptp(np.nonzero(onde(lambda c: True).any(1))[0]) >= DE_PE_MIN
    for ys, xs in _componentes(_dilatar(iris, 1) & (tom_olho | iris)):
        so = np.zeros((H, W), bool)
        so[ys, xs] = True
        anel = _dilatar(so, 1) & ~so
        if not branco[ys, xs].any() or (anel & pele).sum() < 0.2 * anel.sum() or not _bochecha(pele, ys, xs):
            continue
        if not iris[ys, xs].any() or len(ys) > OLHO_MAX:
            continue
        out[ys, xs] = True
        # bem aberto: a íris de cima também
        if de_pe and (anel & onde(lambda c: hexes[c] == OLHO_BRANCO[1])).sum() >= ARREGALADO:
            cx = np.s_[max(0, ys.min() - 7):ys.min() + 2, max(0, xs.min() - 1):xs.max() + 1]
            out[cx] |= onde(lambda c: hexes[c] in (*TRACO, MECHA_MEDIA))[cx]
    return out


def _bochecha(pele: np.ndarray, ys: np.ndarray, xs: np.ndarray) -> bool:
    """Pele nas 3 linhas logo abaixo do pedaço em ≥ metade das colunas dele."""
    H = pele.shape[0]
    fundo = {}
    for y, x in zip(ys, xs):
        fundo[x] = max(fundo.get(x, -1), y)
    com = sum(pele[min(y + 1, H - 1):min(y + 4, H), x].any() for x, y in fundo.items())
    return com >= 0.5 * len(fundo)


def mascaras(a: np.ndarray) -> dict[str, np.ndarray]:
    """Zonas por posição (script de referência): olho, verde (casaco), acabamento, emblema, gema, cabelo."""
    H, W = a.shape[:2]
    opaco = a[..., 3] > 0
    idx, cores = _indice_cores(a)
    fam = {c: familia(c) for c in cores}
    hexes = {c: "%02x%02x%02x" % c for c in cores}

    def onde(pred):
        return _onde(idx, [pred(c) for c in cores])

    # olho: o tom de olho dentro da caixa em volta das sementes da íris
    sem = onde(lambda c: hexes[c] in OLHO_SEMENTES)
    tom_olho = onde(lambda c: fam[c] != "escuro" and na_rampa(c, FONTE["olho"], 0.03) is not None)
    olho = np.zeros((H, W), bool)
    caixas = []
    for ys, xs in _componentes(_dilatar(sem, 3)):
        y0, y1 = ys.min() + 3 - OLHO_FOLGA[1], ys.max() - 3 + OLHO_FOLGA[1]
        x0, x1 = xs.min() + 3 - OLHO_FOLGA[0], xs.max() - 3 + OLHO_FOLGA[0]
        caixas.append((max(y0, 0), y1, max(x0, 0), x1))
    # (g8) a íris alta do andar da IA: o brilho em cima e a luz embaixo ficam em duas caixas, uma sobre a
    # outra, com até ``OLHO_EMENDA`` linhas entre elas; as linhas do meio (na faixa de x das duas) são do olho
    for a in list(caixas):
        for b in list(caixas):
            if 0 < b[0] - a[1] - 1 <= OLHO_EMENDA and max(a[2], b[2]) <= min(a[3], b[3]):
                caixas.append((a[1] + 1, b[0] - 1, max(a[2], b[2]), min(a[3], b[3])))
    for y0, y1, x0, x1 in caixas:
        caixa = np.zeros((H, W), bool)
        caixa[y0:y1 + 1, x0:x1 + 1] = True
        olho |= caixa & tom_olho
    olho |= _olho_entreaberto(onde, fam, hexes, olho, tom_olho)
    olho |= _dilatar(olho, 1) & onde(lambda c: hexes[c] == MECHA_CLARA)   # o brilho rosa colado na íris

    # casaco: verde saturado em pedaços ≥ VERDE_MIN; acabamento e emblema: o claro que ele envolve
    verde = mascara_casaco(a, idx, cores)
    escuros = onde(lambda c: fam[c] in ("escuro", "neutro_escuro", "verde", "cabelo"))
    claro = onde(lambda c: fam[c] in ("branco", "dourado", "pele", "cinza", "rubor", "outros")) & ~olho
    envolto = _erodir(_dilatar(verde, 4), 4) & ~verde & opaco
    borda = claro & _dilatar(verde, 1) & ~onde(lambda c: fam[c] == "pele")
    acab = np.zeros((H, W), bool)
    emb = np.zeros((H, W), bool)
    transp = ~opaco
    perto3 = _dilatar(verde, 3)
    for ys, xs in _componentes(claro):
        if len(ys) > EMBLEMA_MAX:
            continue
        so = np.zeros((H, W), bool)
        so[ys, xs] = True
        anel = _dilatar(so, 1) & ~so
        if (anel & transp).any() or not perto3[ys, xs].any() or (anel & escuros).sum() < 0.6 * anel.sum():
            continue
        (emb if _forma_emblema(ys, xs) else acab)[ys, xs] = True
    resto = ((claro & envolto) | borda) & ~emb & ~acab
    for ys, xs in _componentes(resto):
        (emb if _forma_emblema(ys, xs) else acab)[ys, xs] = True

    # tom de cabelo: o cabelo (pedaço grande, o que encosta nele e as mechas soltas) e a gema do broche.
    # RC1 (2026-11-30): os tons escuros do cabelo também são o traço da pele (dedos, boca); traço
    # cercado de pele não é cabelo, senão a mão ganha listras prata
    tom_cabelo = onde(lambda c: fam[c] == "cabelo") & ~olho
    for ys, xs in _componentes(onde(lambda c: hexes[c] == LINGUA) & ~olho):   # a boca aberta não é cabelo
        if len(ys) >= LINGUA_MIN:
            tom_cabelo[max(0, ys.min() - 6):ys.max() + 3, max(0, xs.min() - 5):xs.max() + 4] = False
    pele = onde(lambda c: fam[c] in ("pele", "rubor"))
    traco_pele = _erodir(_dilatar(pele, TRACO_PELE), TRACO_PELE) & ~pele & onde(lambda c: hexes[c] in TRACO)
    claro_cab = onde(lambda c: hexes[c] == MECHA_CLARA)
    perto_claro = _dilatar(onde(lambda c: hexes[c] in (MECHA_CLARA, MECHA_MEDIA)), 1)
    for ys, xs in _componentes(traco_pele):   # encostado no cabelo claro é mecha junto do rosto: fica
        if not perto_claro[ys, xs].any():
            tom_cabelo[ys, xs] = False
    comps = _componentes(tom_cabelo)
    oys = np.nonzero(opaco.any(axis=1))[0]
    topo, alto = int(oys.min()), int(oys.max() - oys.min() + 1)
    cabelo = np.zeros((H, W), bool)
    for ys, xs in comps:
        if len(ys) >= CABELO_MIN:
            cabelo[ys, xs] = True
    junto = _dilatar(cabelo, 2)
    gema = np.zeros((H, W), bool)
    for ys, xs in comps:
        if len(ys) >= CABELO_MIN:
            continue
        mecha = bool(claro_cab[ys, xs].any()) and not _compacto(ys, xs)   # o broche brilha no mesmo tom
        if len(ys) <= GEMA_MAX and perto3[ys, xs].mean() > 0.6 and not mecha:
            gema[ys, xs] = True
        elif junto[ys, xs].any() or mecha or _sombra_de_cabelo(ys, xs, tom_cabelo, topo, alto):
            cabelo[ys, xs] = True
    return {"olho": olho, "verde": verde, "acabamento": acab, "emblema": emb, "gema": gema, "cabelo": cabelo}


def _detalhe_olho(out: np.ndarray, olho: np.ndarray, modo: str, nome: str) -> None:
    """A pupila vertical do bruxo, no meio da íris."""
    pup = (*_h(PUPILA[nome]), 255)
    for ys, xs in _componentes(olho):
        if len(ys) < 6:
            continue
        cx = int(round((xs.min() + xs.max()) / 2))
        cy = int(round((ys.min() + ys.max()) / 2))
        if modo == "pupila":
            for y in range(cy - 2, cy + 2):
                if olho[y, cx]:
                    out[y, cx] = pup


def mascara_casaco(a: np.ndarray, idx: np.ndarray | None = None, cores=None) -> np.ndarray:
    """Verde saturado (s > 0,3) em pedaços de ≥ ``VERDE_MIN`` px: o casaco."""
    if idx is None:
        idx, cores = _indice_cores(a)
    m = _onde(idx, [familia(c) == "verde" and colorsys.rgb_to_hsv(*(np.array(c) / 255))[1] > 0.3
                    for c in cores])
    if not m.any():
        return m
    lab = _rotulos(m)
    tam = np.bincount(lab[m])
    return m & (tam[np.maximum(lab, 0)] >= VERDE_MIN)


# luvas (Pokémon): as mãos são a pele longe do rosto, sem ser o joelho
MAO_MIN, MAO_MAX = 12, 260            # px de um pedaço de pele que é mão
DEDOS = 0.34                          # a fração da mão do lado de fora (os dedos) fica pele: sem dedos
JOELHO_MEIA, JOELHO_SAIA = 16, 8      # joelho: a meia até 16 linhas abaixo (em ≥ 40 % das colunas; entre
                                      # eles a sombra e o traço) e a saia até 8 acima
ROSTO_LONGE = 10                      # px: pele a menos disto do rosto é orelha/pescoço, não mão
MAOS_ALTURA = (0.05, 0.8)             # as mãos ficam entre 5 % (acenando) e 80 % da altura da figura
MEIA_MIN = 150                        # px: escuro neutro na metade de baixo, em pedaço grande, é a meia-calça
BORDADO_MAX = 40                      # px: pele pequena que não toca o fundo é bordado/broche, não mão
MAO_BAIXA_MIN = 30                    # px: abaixo de 65 % da figura, pele menor que isto é a barra da saia
MAO_CLARA = (0.72, 0.51)              # mão: > 50 % da pele com valor ≥ 0,72 (o traço rosado e a sombra bege
                                      # sozinhos são a barra da saia, o cabelo de costas, a orelha na sombra)


MAO_CHAO_MIN = 90                     # px: abaixo da faixa das mãos, pele clara deste tamanho é a mão no chão
MAO_BOCA_MIN = 60                     # px: perto do rosto, pele deste tamanho é a mão inteira, não a orelha
MAO_FRENTE_MIN = 60                   # px: de pé, pele solta deste tamanho…
MAO_FRENTE = (0.33, 0.56)             # …nesta faixa da altura é a mão na frente do peito ou da barriga
                                      # (não é joelho nem orelha: segurando o onigiri ou levando-o à boca)


def _na_frente(ys: np.ndarray, figura: np.ndarray) -> bool:
    alt = figura.max() - figura.min()
    return alt >= DE_PE_MIN and len(ys) >= MAO_FRENTE_MIN \
        and MAO_FRENTE[0] <= (ys.mean() - figura.min()) / alt <= MAO_FRENTE[1]


MAO_TRAS, MAO_TRAS_MAX = 0.1, 60      # sentada no PC: a mão de trás, na sombra (``_mao_de_tras``)
MAOS_PC = (20, 300, 0.62)             # sentada de costas: px da mão (o punho bordado tem menos; a mão erguida, mais) e
                                      # até onde da figura (abaixo é a coxa)


def _de_familia(a: np.ndarray, *quais: str) -> tuple[np.ndarray, list[bool]]:
    idx, cores = _indice_cores(a)
    return idx, [familia(c) in quais for c in cores]


def _pele(a: np.ndarray) -> np.ndarray:
    return _onde(*_de_familia(a, "pele", "rubor"))


def _meia(a: np.ndarray) -> np.ndarray:
    rgb = a[..., :3].astype(int)
    al = a[..., 3] > 0
    ys = np.nonzero(al)[0]
    mx, mn = rgb.max(-1), rgb.min(-1)
    m = al & (mx < 120) & (mx - mn < 45) & (mx > 25)
    m[:(ys.min() + ys.max()) // 2] = False
    if not m.any():
        return m
    lab = _rotulos(m)
    tam = np.bincount(lab[m])
    return m & (tam[np.maximum(lab, 0)] >= MEIA_MIN)


def mascara_maos(a: np.ndarray, pc: bool = False) -> list[np.ndarray]:
    """As mãos: pedaços de pele (``MAO_MIN``…``MAO_MAX`` px) que não são o rosto (o maior), não encostam
    nele (orelha, pescoço) e não são o joelho (pele com a meia logo abaixo e a saia logo acima).
    ``pc``: ela está sentada no PC, de costas (``IGUAIS``): não há rosto, e vale ``MAOS_PC``."""
    return [m for m, _ in _maos(a, pc)]


def _maos(a: np.ndarray, pc: bool = False) -> list[tuple[np.ndarray, bool]]:
    """(mão, nova): as regras de 2026-12-04 (luvas que piscavam) acham a mão que a regra antiga perdia: na
    frente do corpo (tomada por joelho), encostada no queixo (``_maos_no_rosto``), inteira no rosto (tomada
    por orelha), apoiada no chão (abaixo da faixa) e, no PC, a de trás na sombra e o pulso. ``nova``: a regra
    antiga não a achava; só nela os dedos seguem o lado oposto ao da manga, então as mãos antigas ficam
    iguais, pixel a pixel."""
    pm = _pele(a)
    if not pm.any():
        return []
    meia = _meia(a)
    saia = (a[..., 3] > 0) & (a[..., :3].min(-1) > 150)
    lab = _rotulos(pm)
    tam = np.bincount(lab[pm])
    menor, maior, baixo = MAOS_PC if pc else (MAO_MIN, MAO_MAX, MAOS_ALTURA[1])
    rosto = -2 if pc else int(np.argmax(tam))
    perto_rosto = _dilatar(lab == rosto, ROSTO_LONGE)             # orelha, bochecha, pescoço
    fy = np.nonzero(a[..., 3] > 0)[0]
    alt = fy.max() - fy.min()
    base_fig = fy.min() + 0.65 * alt
    faixa_maos = (fy.min() + MAOS_ALTURA[0] * alt, fy.min() + baixo * alt)
    clara = a[..., :3].max(-1) >= MAO_CLARA[0] * 255
    vazio = a[..., 3] == 0
    out = []
    verde = _dilatar(_onde(*_de_familia(a, "verde")), 2) if pc else None
    for k in np.flatnonzero((tam >= menor) & (tam <= maior)):
        if k == rosto:
            continue
        m = lab == k
        if (m & clara).sum() < MAO_CLARA[1] * tam[k] and not (pc and _mao_de_tras(m, verde, tam[k])):
            continue
        if pc:      # a folha sentada pinta o pulso num bege acinzentado fora da família pele: é mão também
            m = _com_meio_tom(a, m)
        ys, xs = np.nonzero(m)
        perto = bool((m & perto_rosto).any())
        boca = not pc and perto and tam[k] >= MAO_BOCA_MIN   # a mão inteira no rosto (rir, bocejar, beber)
        chao = not pc and ys.mean() > faixa_maos[1] and tam[k] >= MAO_CHAO_MIN   # a mão apoiada no chão
        if not faixa_maos[0] <= ys.mean() <= faixa_maos[1] and not (boca or chao):   # orelha/pescoço em cima,
            continue                                                                   # pernas embaixo
        x0, x1 = xs.min(), xs.max() + 1
        fundo = np.array([ys[xs == x].max() for x in range(x0, x1) if (xs == x).any()])
        cols = [x for x in range(x0, x1) if (xs == x).any()]
        abaixo = np.mean([meia[f + 1:f + 1 + JOELHO_MEIA, x].any() for f, x in zip(fundo, cols)])
        acima = saia[max(0, ys.min() - JOELHO_SAIA):ys.min(), x0:x1].sum()
        h, w = ys.max() - ys.min() + 1, x1 - x0
        tira = h <= 6 and w >= 2.2 * h and ys.mean() > base_fig     # a pele entre a saia e a meia
        tira |= ys.mean() > base_fig and tam[k] < MAO_BAIXA_MIN          # pontinho na barra da saia
        anel = _dilatar(m, 2) & ~m & (a[..., 3] > 0)
        no_vestido = (anel & saia).sum() / max(1, anel.sum()) > 0.5        # mancha da barra da saia
        bordado = tam[k] < BORDADO_MAX and not (_dilatar(m, 2) & vazio).any()   # pequena e dentro da roupa
        antiga = (abaixo >= 0.4 and acima >= 2) or perto   # a regra antiga tirava: joelho, orelha, pescoço
        if tira or no_vestido or bordado or antiga and (pc or not (_na_frente(ys, fy) or boca)):
            continue
        out.append((m, bool(antiga or chao)))
    if not pc and alt >= DE_PE_MIN:
        out += [(m, True) for m in _maos_no_rosto(lab == rosto, fy, clara)]
    return out


def _com_meio_tom(a: np.ndarray, m: np.ndarray) -> np.ndarray:
    """A mão e os meios-tons que encostam nela (bege acinzentado, fora da família ``pele``: o pulso, a mão de
    trás na sombra)."""
    rgb = a[..., :3].astype(float) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    h = np.degrees(np.arctan2(np.sqrt(3) * (rgb[..., 1] - rgb[..., 2]),
                              2 * rgb[..., 0] - rgb[..., 1] - rgb[..., 2])) % 360
    meio = (a[..., 3] > 0) & (h >= 12) & (h <= 40) & (s >= 0.15) & (s < 0.5) & (mx >= 0.55)
    lab = _rotulos(meio | m)
    return np.isin(lab, np.unique(lab[m])) & (meio | m)


def _mao_de_tras(m: np.ndarray, manga: np.ndarray, n: int) -> bool:
    """Sentada no PC: a outra mão, atrás do teclado, fica na sombra (pele escura, por isso falha a
    ``MAO_CLARA``); ela sai da manga: encosta no verde em ``MAO_TRAS`` da borda e tem até ``MAO_TRAS_MAX``
    px."""
    borda = _dilatar(m, 1) & ~m
    return n <= MAO_TRAS_MAX and (borda & manga).sum() >= MAO_TRAS * borda.sum()


def _maos_no_rosto(rosto: np.ndarray, figura: np.ndarray, clara: np.ndarray) -> list[np.ndarray]:
    """A mão levando a comida à boca encosta no queixo e vira um pedaço só com o rosto: o que se solta do
    rosto ao afinar 1 px e fica na altura das mãos da frente (``_na_frente``) é mão."""
    pedacos = sorted(_componentes(_erodir(rosto, 1)), key=lambda c: len(c[0]), reverse=True)
    out = []
    for ys, xs in pedacos[1:]:
        so = np.zeros(rosto.shape, bool)
        so[ys, xs] = True
        m = _dilatar(so, 1) & rosto
        py, _ = np.nonzero(m)
        clara_o_bastante = (m & clara).sum() >= MAO_CLARA[1] * len(py)
        if MAO_MIN <= len(py) <= MAO_MAX and _na_frente(py, figura) and clara_o_bastante:
            out.append(m)
    return out


def luvas(a: np.ndarray, out: np.ndarray, rampa: list[str], pc: bool = False) -> np.ndarray:
    """Pinta as luvas sem dedos em ``out`` (a partir das mãos de ``a``): da manga até ``1 − DEDOS`` da mão;
    os dedos (o lado que dá para fora: fundo transparente ou saia clara) ficam pele."""
    fora = (a[..., 3] == 0) | (a[..., :3].min(-1) > 150)
    pm = _pele(a)
    manga = _onde(*_de_familia(a, "verde")) if pc else pm
    casaco = mascara_casaco(a)
    from .visual_pokebola import achar_palido   # o Pochita desbotado (comer, chá) é pele no vestido, não mão
    palido = achar_palido(a)
    for m, nova in _maos(a, pc):
        if palido is not None and (m & palido[0]).any():
            continue
        ys, xs = np.nonzero(m)
        borda = _dilatar(m, 2) & ~m
        fy, fx = np.nonzero(borda & fora)
        my, mx = np.nonzero(borda & ~fora & ~pm)
        d = np.array([fy.mean() - my.mean(), fx.mean() - mx.mean()]) if len(fy) and len(my) else np.zeros(2)
        if pc:      # a mão erguida só tem traço e fundo em volta: quem diz onde é o pulso é a manga
            vy, vx = np.nonzero(_dilatar(m, ROSTO_LONGE) & manga)
            d = np.array([ys.mean() - vy.mean(), xs.mean() - vx.mean()]) if len(vy) else d
        elif nova:     # na frente do corpo: os dedos são o lado oposto ao da manga
            vy, vx = np.nonzero(_dilatar(m, 5) & casaco)
            d = np.array([ys.mean() - vy.mean(), xs.mean() - vx.mean()]) if len(vy) else d
        n = float(np.hypot(*d))
        d = d / n if n >= 0.3 else np.array([1.0, 0.0])
        proj = (ys - ys.mean()) * d[0] + (xs - xs.mean()) * d[1]
        luva = proj <= proj.min() + (1 - DEDOS) * (proj.max() - proj.min())
        for y, x in zip(ys[luva], xs[luva]):
            out[y, x, :3] = _h(_por_claridade(tuple(int(v) for v in a[y, x, :3]), rampa))
    return out


def _iguais(a: np.ndarray) -> tuple[np.ndarray, bool]:
    """``a`` com as cores de ``IGUAIS`` trocadas, e se havia alguma (é a folha ``pcsentada``, sentada)."""
    c = (a[..., 0].astype(np.int32) << 16) | (a[..., 1].astype(np.int32) << 8) | a[..., 2]
    onde = np.isin(c, [int(h, 16) for h in IGUAIS]) & (a[..., 3] > 0)
    if not onde.any():
        return a, False
    a = a.copy()
    for de, para in IGUAIS.items():
        a[onde & (c == int(de, 16)), :3] = _h(para)
    return a, True


def recolorir(a: np.ndarray, visual: dict, nome: str | None = None) -> np.ndarray:
    """``a`` RGBA (H, W, 4) → cópia com as rampas do ``visual`` aplicadas por material e por zona (mesma
    ordem do script de referência: zonas do casaco, olho, rampas por família; ausente = fica como está).
    ``nome`` (``witcher``) escolhe a cor da pupila do ``olho_detalhe``."""
    ruins = [k for k in visual if k not in RAMPAS]
    if ruins:
        raise ValueError(f"rampas desconhecidas: {ruins}")
    # só a caixa opaca, com margem: o fechamento do casaco (dilatar 4, erodir 4) olha até 8 px além do opaco
    ys, xs = np.nonzero(a[..., 3] > 0)
    if not len(ys):
        return a.copy()
    M = 10
    # o canto do corte em coordenada par: a pupila usa round() (meio para o par) e não pode andar 1 px
    y0, y1 = max(0, int(ys.min()) - M) & ~1, min(a.shape[0], int(ys.max()) + M + 1)
    x0, x1 = max(0, int(xs.min()) - M) & ~1, min(a.shape[1], int(xs.max()) + M + 1)
    if (y0, x0, y1, x1) != (0, 0, *a.shape[:2]):
        out = a.copy()
        out[y0:y1, x0:x1] = recolorir(a[y0:y1, x0:x1].copy(), visual, nome)
        return out
    v = visual
    a, pc = _iguais(a)
    precisa = any(k in v for k in ("cabelo", "olho", *ZONAS, "olho_detalhe"))
    idx, cores = _indice_cores(a)
    m = mascaras(a) if precisa else {"verde": mascara_casaco(a, idx, cores) if "casaco" in v else None}
    out = a.copy()
    for ci, c in enumerate(cores):
        sel = idx == ci
        f = familia(c)
        hx = "%02x%02x%02x" % c
        for zona in ZONAS:
            if zona not in v:
                continue
            z = sel & m[zona]
            if z.any():
                novo = v["gema"][na_rampa(c, FONTE["cabelo"])] if zona == "gema" else _por_claridade(c, v[zona])
                out[z, :3] = _h(novo)
                sel = sel & ~z
        if "olho" in v:
            z = sel & m["olho"]
            if z.any():
                out[z, :3] = _h(v["olho"][na_rampa(c, FONTE["olho"])])
                sel = sel & ~z
        if not sel.any():
            continue
        rampa = "contorno" if hx in FONTE["contorno"] else None
        for r, fa in FAMILIA_DA_RAMPA.items():
            if f == fa:
                rampa = r
        if rampa == "cabelo":
            if "cabelo" not in m:   # visual sem máscaras (pokemon): o tom de cabelo fica
                continue
            fora = sel & ~m["cabelo"]        # botas, contorno do Pochita, brinco: não é cabelo
            if fora.any() and hx in FONTE["rubi"] and "rubi" in v:
                out[fora, :3] = _h(v["rubi"][FONTE["rubi"].index(hx)])
            sel = sel & m["cabelo"]
            if not sel.any():
                continue
        if rampa == "casaco" and not m["verde"][sel].any():
            rampa = None
        if rampa is None or rampa not in v:
            continue
        if hx in ("2a2e70", "d2566f", "f29aa8") and rampa != "rubi":
            continue
        out[sel, :3] = _h(v[rampa][na_rampa(c, FONTE[rampa])])
    if v.get("olho_detalhe") and nome in PUPILA:
        _detalhe_olho(out, m["olho"], v["olho_detalhe"], nome)
    if "olho_disco" in v:
        from . import visual_olho
        visual_olho.pintar(a, out, idx, cores, m, v)
    if "luvas" in v:
        luvas(a, out, v["luvas"], pc)
    if v.get("limpeza"):
        from . import visual_limpeza
        visual_limpeza.limpar(a, out, idx, cores, m, v)
    return out


def _np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(_FMT)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes())
    a = a.reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def _qimage(a: np.ndarray, fmt: QImage.Format) -> QImage:
    h, w = a.shape[:2]
    return QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, _FMT).copy().convertToFormat(fmt)


def criar(nome: str):
    """A ``fn(QImage) -> QImage`` do visual ``nome`` (``VISUAIS``)."""
    visual = VISUAIS[nome]

    def recolor(img: QImage) -> QImage:
        if img.isNull():
            return img
        return _qimage(recolorir(_np(img), visual, nome), img.format())

    recolor.visual = nome
    return recolor


def compor(*fns):
    """``compor(f, g)(img) == g(f(img))``: o recolor primeiro, depois a troca de peças (Pokébola)."""
    def composta(img: QImage) -> QImage:
        for fn in fns:
            img = fn(img)
        return img

    def pontos(img: QImage) -> list[tuple[int, int]]:
        """(M2) Os pontos dos itens novos de cada fn (``fn.pontos``), no quadro sem visual."""
        return [pt for fn in fns if hasattr(fn, "pontos") for pt in fn.pontos(img)]

    composta.pontos = pontos
    return composta


__all__ = ["FONTE", "VISUAIS", "compor", "criar", "familia", "mascara_casaco", "mascaras", "na_rampa", "oklab",
           "recolorir"]

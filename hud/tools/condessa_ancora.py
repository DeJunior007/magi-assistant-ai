"""Âncora da cabeça em cada quadro das folhas da Condessa (acessórios, K1 do SDD condessa-acessorios).

Uso::

    .venv/bin/python hud/tools/condessa_ancora.py            # grava hud/images/condessa/condessa-ancora.json
    .venv/bin/python hud/tools/condessa_ancora.py --so-chave # só os quadros-chave, sobre o json gravado (segundos)
    .venv/bin/python hud/tools/condessa_ancora.py --so-tema comer2   # mede só esse tema, sobre o json gravado
    .venv/bin/python hud/tools/condessa_ancora.py --previa   # + folha de contato em scratch/condessa-acessorios/k1/

Para cada quadro da folha oficial (``condessa-sheet.json``) e dos temas (``comer``, ``costas2``,
``escada``, ``expr2``, ``fogueira``, ``terreno``, ``comer2``,
``andar3``; as que existirem) grava ``vista``, ``cabeca``
(alto da cabeça, de onde a franja nasce), ``pescoco`` (meio da base do pescoço), ``inclina`` (passos de 15°,
só ``deitada``) e ``frente_da_cabeca`` — ou ``null`` quando a cabeça não está lá para um acessório
(transição, rosto escondido, pose torta).

Como mede (plano B do design §4.1, os scripts de composição ficam fora do repo e são um por tema):

- **Moldes:** a cabeça de alguns quadros de referência (frente e virada do idle oficial, costas, a de
  frente maior do ``comer``, a dormindo sentada e a deitada da fogueira), cada um com os seus dois pontos
  marcados à mão. As cabeças coladas pelos scripts (a virada aprovada na fogueira, no chá e no terreno;
  a do idle nas expressões) são o mesmo recorte transladado, então casam exatamente.
- **Casamento:** cada quadro é comparado com cada molde (e o espelho dele) em todas as translações
  inteiras (SSD em RGBA pré-multiplicado, por FFT, só nos pixels do molde). Fica o molde de menor resíduo
  entre os permitidos para a tag; a âncora é o ponto do molde + a translação.
- **Roteiro onde existe:** na folha oficial, os quadros que a ``condessa-cabeca.json`` (o export da boca
  pelo ``bocas_camada.py``, que sabe a cabeça e o ``dy`` de cada quadro pelo roteiro) marca como
  ``frente``/``virada`` usam o ponto do molde + ``dy`` (``fonte: "roteiro"``); a medida nesses quadros dá o
  erro do método, impresso no fim e gravado em ``meta.erro_px``. O tema que traz ``meta.magi.roteiro``
  (comer2) é igual, e o pescoço dele segue o ``dy_tronco``: a cabeça inclina para morder e o tronco não.
- Resíduo acima do limite → ``null`` (``motivo``). A ``vista`` vem do molde, ajustada pela tag (cabeça
  virada numa pose sentada é ``sentada``).
- **Completar os null (RQ1, 2026-12-01):** sem isso o acessório some no topo da escada, no deitar e no
  onigiri. (1) **Escala:** o quadro null casa com os moldes reescalados (``ESCALAS``; as cabeças da escada
  foram desenhadas maiores/menores) → ``escala`` no json (``fonte: "escala"``). (2) **Rastreio:** o que
  sobra casa com a cabeça do vizinho já ancorado (o quadro antes ou depois, na mesma folha), girada em
  passos de 15° (``ROTACOES``) — a âncora anda e gira junto (``inclina`` acumula; ``fonte: "rastreada"``),
  repetindo até nada mudar. A camada gira a peça pela ``inclina``.
  (3) **Topo da escada** (``chegar-topo``/``descer-escada``: 5 desenhos novos, nenhum molde casa):
  ``ESCADA_TOPO`` diz a vista e a inclinação de cada desenho; o ponto sai dos marcos do rosto (o queixo e a
  área da pele), calibrados no molde ``virada`` (``fonte: "marcos"``); os quadros repetidos copiam.
  (4) **Interpolação:** buraco de até ``INTERP_MAX`` quadros entre dois ancorados da mesma tag (o deitar,
  o acordar, o onigiri): o ponto anda com o rosto (o centro da pele maior) e a inclinação vai em linha
  reta de um lado ao outro (``fonte: "interpolada"``).
  (5) **Quadros-chave:** as transições em que o resto erra vão medidas à mão em ``QUADROS_CHAVE`` e
  gravam por cima (``fonte: "chave"``); o teste confere todas pelas presilhas pretas do cabelo.
- **Cabeça torta sobre o corpo reto (2026-12-04):** ``inclina_cabeca`` (graus, + = horário) gira só a peça da
  cabeça (o boné); o lenço e o medalhão seguem a ``inclina`` do corpo. Vem de ``CABECA_TORTA``, medida com
  ``medir_inclinacao`` (o molde da vista girado de 1 em 1° casado no quadro; ``--inclinacoes`` lista todas):
  na folha toda, só a cabeça da Condessa sentada no PC é torta (−6°, a coroa 3 px à esquerda e 1 abaixo).

Não mexe nas folhas nem nos json existentes (só leitura). Precisa de numpy, scipy e Pillow.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import fft

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "hud" / "images" / "condessa"
SAIDA = PASTA / "condessa-ancora.json"
PREVIA = RAIZ / "scratch" / "condessa-acessorios" / "k1"

TEMAS = {
    "comer": "comer/comer-sheet.json",
    "costas2": "costas2/costas2-sheet.json",
    "escada": "escada/escada-sheet.json",
    "expr2": "expr2/expr2-sheet.json",
    "fogueira": "fogueira/fogueira-sheet.json",
    "terreno": "terreno/terreno-sheet.json",
    "comer2": "comer2/comer2-sheet.json",
    "andar3": "andar3/andar3-sheet.json",
}
TEMAS = {n: r for n, r in TEMAS.items() if (PASTA / r).exists()}
VISTAS = ("frente", "virada", "costas", "sentada", "deitada")
LIMITE = 0.060          # resíduo médio por pixel do molde (RGBA 0..1, ao quadrado) acima do qual vira null


@dataclass(frozen=True)
class Molde:
    nome: str
    folha: str          # "main" ou o tema
    quadro: int
    vista: str
    caixa: tuple[int, int, int, int]      # x0, y0, x1, y1 no quadro de referência
    cabeca: tuple[int, int]
    pescoco: tuple[int, int]
    inclina: int = 0
    frente_da_cabeca: bool = True
    de: str | None = None     # molde derivado: os pontos vêm do casamento deste outro molde no quadro


# pontos marcados à mão nos quadros de referência (px do quadro); a caixa vai do alto da cabeça ao queixo
MOLDES = (
    Molde("frente", "main", 1, "frente", (28, 26, 121, 93), (74, 26), (65, 100)),
    Molde("virada", "main", 27, "virada", (28, 26, 121, 93), (74, 26), (70, 100)),
    Molde("costas", "costas2", 11, "costas", (27, 25, 120, 92), (73, 25), (74, 99), 0, False),
    Molde("frente-comer", "comer", 0, "frente", (20, 10, 125, 92), (72, 10), (68, 106)),
    Molde("sentada-dormindo", "fogueira", 49, "sentada", (69, 122, 165, 190), (110, 124), (108, 196)),
    # deitada (RQ1, 2026-12-01): a cabeça deita ~45° para a esquerda; cabeca = o cocuruto (em cima à esquerda),
    # pescoco embaixo à direita, a 73 px como no molde virada (era (67, 166)/(86, 205) com -75: o topo do
    # cabelo e não o cocuruto, e o boné girado saía em pé sobre o rosto)
    Molde("deitada", "fogueira", 100, "deitada", (21, 165, 120, 240), (50, 185), (102, 237), -45),
    # derivados (a cabeça desenhada de novo ou em outra escala; os pontos vêm do molde ``de`` casado ali)
    Molde("frente-dormindo", "main", 140, "frente", (0, 0, 0, 0), (0, 0), (0, 0), de="frente"),
    Molde("frente-mastigar", "comer", 46, "frente", (0, 0, 0, 0), (0, 0), (0, 0), de="frente-comer"),
)

# tag → vistas permitidas (a ordem não importa; o resíduo escolhe) e a vista gravada quando a cabeça é a
# virada/frente colada numa pose sentada/deitada. Tags fora da tabela: frente e virada.
SENTADA = {"sentar", "sentada", "cochilar", "adormecer-sentada", "dormindo-sentada", "acordar", "levantar",
           "tomar-cha", "cha-segurar"}
DEITADA = {"deitar", "dormindo-deitada", "virar-dormindo"}
PERMITIDAS = {
    "costas": {"costas"}, "comecar-digitar": {"costas"}, "digitando": {"costas"}, "parar-digitar": {"costas"},
    "virar-costas": {"frente", "virada", "costas"}, "desvirar-costas": {"frente", "virada", "costas"},
    "subir-escada": {"costas", "virada", "frente"}, "subir-escada-ciclo": {"costas"},
    "chegar-topo": {"costas", "virada", "frente"}, "descer-escada": {"costas", "virada", "frente"},
    "descer-escada-ciclo": {"costas"}, "sair-escada": {"costas", "virada", "frente"},
    "comer-onigiri": {"frente"}, "comer-mastigar": {"frente"},
}
for _t in SENTADA:
    PERMITIDAS[_t] = {"frente", "virada", "sentada"}
for _t in DEITADA:
    PERMITIDAS[_t] = {"frente", "virada", "sentada", "deitada"}
PERMITIDAS["sentar"] = PERMITIDAS["levantar"] = {"frente", "virada", "sentada"}


def vista_da_tag(tag: str, vista_molde: str) -> str:
    """A vista gravada: a do molde, mas a cabeça de pé colada numa pose sentada/deitada é dessa pose."""
    if vista_molde in ("frente", "virada"):
        if tag in DEITADA:
            return "deitada"
        if tag in SENTADA - {"sentar", "levantar"}:
            return "sentada"
    return vista_molde


def ler_folha(rel: str) -> tuple[list[np.ndarray], list[str], dict]:
    """(quadros RGBA float 0..1, tag de cada quadro, json) de uma folha json-array do Aseprite."""
    dados = json.loads((PASTA / rel).read_text())
    img = np.asarray(Image.open((PASTA / rel).parent / dados["meta"]["image"]).convert("RGBA"))
    quadros = []
    for f in dados["frames"]:
        r = f["frame"]
        quadros.append(img[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]])
    tags = [""] * len(quadros)
    for t in dados["meta"].get("frameTags", []):
        for i in range(t["from"], t["to"] + 1):
            tags[i] = t["name"]
    return quadros, tags, dados


def _premult(q: np.ndarray) -> np.ndarray:
    a = q[..., 3:4].astype(np.float64) / 255.0
    return np.concatenate([q[..., :3] / 255.0 * a, a], axis=2)


_NUCLEOS: dict = {}


class Casador:
    """SSD de um molde em todas as translações de um quadro (FFT), com o quadro preparado uma vez."""

    def __init__(self, quadro: np.ndarray, pad: int = 120):
        p = _premult(quadro)
        self.pad = pad
        self.f = np.pad(p, ((pad, pad), (pad, pad), (0, 0)))
        self.shape = self.f.shape[:2]
        self.F = [fft.rfft2(self.f[..., c]) for c in range(4)]
        self.F2 = fft.rfft2((self.f ** 2).sum(axis=2))

    def ssd(self, t: np.ndarray, m: np.ndarray) -> tuple[float, int, int]:
        """(resíduo médio, dx, dy): o canto do molde vai para (dx, dy) no quadro (sem o pad)."""
        h, w = m.shape
        H, W = self.shape
        chave = (id(t), H, W)
        if chave not in _NUCLEOS:          # o molde em frequência, uma vez por tamanho de quadro
            _NUCLEOS[chave] = [fft.rfft2(k[::-1, ::-1], s=(H, W))
                               for k in [m.astype(np.float64)] + [m * t[..., c] for c in range(4)]]
        K = _NUCLEOS[chave]
        def corr(F, Kc):
            return fft.irfft2(F * Kc, s=(H, W))[h - 1:, w - 1:]
        termo_i2 = corr(self.F2, K[0])
        cruz = sum(corr(self.F[c], K[c + 1]) for c in range(4))
        t2 = float((m[..., None] * t ** 2).sum())
        s = termo_i2 - 2 * cruz + t2
        y, x = np.unravel_index(int(np.argmin(s)), s.shape)
        return max(0.0, float(s[y, x])) / float(m.sum()), int(x) - self.pad, int(y) - self.pad


MOLDES_EFETIVOS: dict = {}


def _derivar(mo: Molde, q: np.ndarray, base) -> Molde:
    """O molde ``mo`` com caixa e pontos do casamento do molde base (sem espelho) no quadro dele."""
    b, _, t, m = base[0]
    r, dx, dy = Casador(q).ssd(t, m)
    x0, y0, x1, y1 = b.caixa
    ox, oy = dx - x0, dy - y0
    return Molde(mo.nome, mo.folha, mo.quadro, mo.vista, (x0 + ox, y0 + oy, x1 + ox, y1 + oy),
                 (b.cabeca[0] + ox, b.cabeca[1] + oy), (b.pescoco[0] + ox, b.pescoco[1] + oy),
                 b.inclina, b.frente_da_cabeca)


def preparar_moldes(folhas: dict) -> list[tuple[Molde, bool, np.ndarray, np.ndarray]]:
    """[(molde, espelhado, recorte RGBA premult, máscara)] — o espelho para as poses viradas ao contrário."""
    out = []
    for mo in MOLDES:
        q = folhas[mo.folha][0][mo.quadro]
        if mo.de:
            mo = _derivar(mo, q, [o for o in out if o[0].nome == mo.de])
            MOLDES_EFETIVOS[mo.nome] = mo
        x0, y0, x1, y1 = mo.caixa
        t = _premult(q[y0:y1, x0:x1])
        m = (t[..., 3] > 0).astype(np.float64)
        out.append((mo, False, t, m))
        out.append((mo, True, t[:, ::-1].copy(), m[:, ::-1].copy()))
    return out


def _ponto(mo: Molde, esp: bool, dx: int, dy: int, p: tuple[int, int]) -> list[int]:
    x0, y0, x1, _ = mo.caixa
    rx = p[0] - x0
    if esp:
        rx = (x1 - x0 - 1) - rx
    return [dx + rx, dy + p[1] - y0]


def medir(quadro: np.ndarray, tag: str, moldes, tema: bool = True) -> dict:
    """O melhor molde permitido para a tag e a âncora dele neste quadro (``tema=False``: folha oficial,
    onde só frente e virada valem — o ``acordar`` de lá não é o da fogueira)."""
    cas = Casador(quadro)
    perm = PERMITIDAS.get(tag, {"frente", "virada"}) if tema else {"frente", "virada"}
    melhor = None
    for mo, esp, t, m in moldes:
        if mo.vista not in perm:
            continue
        r, dx, dy = cas.ssd(t, m)
        if melhor is None or r < melhor[0]:
            melhor = (r, mo, esp, dx, dy)
    r, mo, esp, dx, dy = melhor
    inclina = -mo.inclina if esp else mo.inclina
    return {"tag": tag, "vista": vista_da_tag(tag, mo.vista) if tema else mo.vista, "cabeca": _ponto(mo, esp, dx, dy, mo.cabeca),
            "pescoco": _ponto(mo, esp, dx, dy, mo.pescoco), "inclina": inclina,
            "frente_da_cabeca": mo.frente_da_cabeca, "molde": mo.nome + ("~" if esp else ""),
            "residuo": round(r, 4), "fonte": "medida"}


ESCALAS = (0.8, 0.85, 0.9, 0.95, 1.05, 1.1, 1.15, 1.2, 1.25)
ROTACOES = (-30, -15, 0, 15, 30)
LIMITE_RASTRO = 0.030    # rastreio de vizinho: mais exigente (a cabeça do vizinho é quase a mesma)
CABECA_LARG = 0.65       # meia largura da caixa da cabeça, em alturas (alto da cabeça → pescoço)


def _escalar(t: np.ndarray, m: np.ndarray, s: float) -> tuple[np.ndarray, np.ndarray]:
    h, w = m.shape
    H, W = max(2, round(h * s)), max(2, round(w * s))
    iy = np.minimum((np.arange(H) / s).astype(int), h - 1)
    ix = np.minimum((np.arange(W) / s).astype(int), w - 1)
    return t[iy][:, ix].copy(), m[iy][:, ix].copy()


def moldes_escalados(moldes) -> list:
    """[(molde, espelho, escala, t, m)] — guardados vivos (o cache de FFT usa o id do molde)."""
    return [(mo, esp, s, *_escalar(t, m, s)) for mo, esp, t, m in moldes for s in ESCALAS]


def medir_escalas(quadro: np.ndarray, tag: str, escalados) -> dict | None:
    cas = Casador(quadro)
    perm = PERMITIDAS.get(tag, {"frente", "virada"})
    melhor = None
    for mo, esp, sc, t, m in escalados:
        if mo.vista not in perm:
            continue
        r, dx, dy = cas.ssd(t, m)
        if melhor is None or r < melhor[0]:
            melhor = (r, mo, esp, sc, dx, dy)
    if melhor is None or melhor[0] > LIMITE:
        return None
    r, mo, esp, sc, dx, dy = melhor

    def pt(p):
        x0, y0, x1, _ = mo.caixa
        rx, ry = p[0] - x0, p[1] - y0
        if esp:
            rx = (x1 - x0 - 1) - rx
        return [dx + round(rx * sc), dy + round(ry * sc)]
    return {"tag": tag, "vista": vista_da_tag(tag, mo.vista), "cabeca": pt(mo.cabeca), "pescoco": pt(mo.pescoco),
            "inclina": -mo.inclina if esp else mo.inclina, "frente_da_cabeca": mo.frente_da_cabeca,
            "molde": mo.nome + ("~" if esp else ""), "escala": sc, "residuo": round(r, 4), "fonte": "escala"}


def _girar(p: tuple[float, float], c: tuple[float, float], graus: float) -> tuple[float, float]:
    a = np.radians(graus)
    dx, dy = p[0] - c[0], p[1] - c[1]
    return c[0] + dx * np.cos(a) - dy * np.sin(a), c[1] + dx * np.sin(a) + dy * np.cos(a)


def recorte_cabeca(quadro: np.ndarray, a: dict) -> tuple[np.ndarray, np.ndarray, tuple[int, int]]:
    """(RGBA premult, máscara, canto) da cabeça do quadro ancorado ``a``: o retângulo do alto da cabeça ao
    pescoço, ``CABECA_LARG`` de cada lado, girado com ela; só os pixels opacos."""
    (hx, hy), (nx, ny) = a["cabeca"], a["pescoco"]
    L = max(8.0, float(np.hypot(nx - hx, ny - hy)))
    uy, ux = (ny - hy) / L, (nx - hx) / L          # para baixo da cabeça
    vx, vy = -uy, ux                                 # de lado
    H, W = quadro.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    ao = (xx - hx) * ux + (yy - hy) * uy             # ao longo da cabeça
    la = (xx - hx) * vx + (yy - hy) * vy
    dentro = (ao >= -2) & (ao <= 0.9 * L) & (np.abs(la) <= CABECA_LARG * L) & (quadro[..., 3] > 0)
    ys, xs = np.nonzero(dentro)
    if len(ys) < 50:
        return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    t = _premult(quadro[y0:y1, x0:x1])
    m = dentro[y0:y1, x0:x1].astype(np.float64)
    return t * m[..., None], m, (int(x0), int(y0))


def _rodar_recorte(t: np.ndarray, m: np.ndarray, c: tuple[float, float], graus: float):
    """O recorte girado ``graus`` em volta de ``c`` (coord. do recorte), vizinho mais próximo; devolve
    (t, m, deslocamento do canto novo em relação ao antigo)."""
    if graus == 0:
        return t, m, (0, 0)
    h, w = m.shape
    cantos = [_girar(p, c, graus) for p in ((0, 0), (w, 0), (0, h), (w, h))]
    xs, ys = [p[0] for p in cantos], [p[1] for p in cantos]
    ox, oy = int(np.floor(min(xs))), int(np.floor(min(ys)))
    W, H = int(np.ceil(max(xs))) - ox, int(np.ceil(max(ys))) - oy
    yy, xx = np.mgrid[0:H, 0:W]
    sx, sy = _girar((xx + ox + 0.5, yy + oy + 0.5), c, -graus)
    sx, sy = np.floor(sx).astype(int), np.floor(sy).astype(int)
    ok = (sx >= 0) & (sx < w) & (sy >= 0) & (sy < h)
    t2 = np.zeros((H, W, 4))
    m2 = np.zeros((H, W))
    t2[ok] = t[sy[ok], sx[ok]]
    m2[ok] = m[sy[ok], sx[ok]]
    return t2, m2, (ox, oy)


def rastrear(alvo: np.ndarray, fonte: np.ndarray, a: dict, tag: str) -> dict | None:
    """A âncora de ``alvo`` pela cabeça do quadro vizinho ``fonte`` (âncora ``a``), girada em ``ROTACOES``."""
    rec = recorte_cabeca(fonte, a)
    if rec is None:
        return None
    t, m, (x0, y0) = rec
    c = (a["cabeca"][0] - x0, a["cabeca"][1] - y0)
    cas = Casador(alvo)
    melhor = None
    vivos = []
    for g in ROTACOES:
        t2, m2, (ox, oy) = _rodar_recorte(t, m, c, g)
        vivos.append((t2, m2))
        r, dx, dy = cas.ssd(t2, m2)
        if melhor is None or r < melhor[0]:
            melhor = (r, g, dx - ox, dy - oy)
    _NUCLEOS.clear()
    r, g, dx, dy = melhor
    if r > LIMITE_RASTRO:
        return None
    # o canto do recorte sem giro foi para (x0 + dx, y0 + dy) depois de girar em volta de c
    cab = (a["cabeca"][0] - x0 + x0 + dx, a["cabeca"][1] - y0 + y0 + dy)
    pes = _girar((a["pescoco"][0] - x0, a["pescoco"][1] - y0), c, g)
    pes = (pes[0] + x0 + dx, pes[1] + y0 + dy)
    out = {"tag": tag, "vista": a["vista"], "cabeca": [round(cab[0]), round(cab[1])],
           "pescoco": [round(pes[0]), round(pes[1])], "inclina": int(a.get("inclina", 0) + g),
           "frente_da_cabeca": a.get("frente_da_cabeca", True), "molde": a.get("molde"),
           "residuo": round(r, 4), "fonte": "rastreada"}
    if a.get("escala"):
        out["escala"] = a["escala"]
    if tag in DEITADA and out["vista"] in ("frente", "virada", "sentada"):
        out["vista"] = "deitada" if abs(out["inclina"]) >= 45 else out["vista"]
    return out


# topo da escada: o desenho (o primeiro quadro dele) → (vista, inclina em graus); os outros quadros iguais copiam
ESCADA_TOPO = {13: ("costas", 0), 14: ("costas", 0), 17: ("virada", 0), 20: ("virada", -20),
               23: ("virada", -25), 26: ("virada", 0), 42: ("costas", 0)}
# o molde virada medido no quadro 27 da folha oficial: o queixo e os dois pontos relativos a ele
VIRADA_QUEIXO = (57, 98)
VIRADA_AREA = 436            # px de pele do rosto
INTERP_MAX = 12


def _pele_rosto(q: np.ndarray):
    from scipy import ndimage
    rgb = q[..., :3].astype(float) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    pele = (q[..., 3] > 0) & (r > g) & (g > b) & (sat > 0.2) & (sat < 0.55) & (mx > 0.55)
    lab, n = ndimage.label(pele)
    if n == 0:
        return None
    tam = ndimage.sum(pele, lab, range(1, n + 1))
    k = int(np.argmax(tam)) + 1
    if tam[k - 1] < 40:
        return None
    return lab == k


def ancora_por_marcos(q: np.ndarray, tag: str, vista: str, inclina: int) -> dict | None:
    """Perfil: o queixo (o pixel mais baixo do rosto) + o molde virada escalado pela área da pele e girado."""
    if vista == "costas":
        return {**_estimar_costas(q, tag, 0.0), "fonte": "marcos"}
    rosto = _pele_rosto(q)
    if rosto is None:
        return None
    ys, xs = np.nonzero(rosto)
    qy = int(ys.max())
    qx = float(xs[ys == qy].mean())
    sc = round(float(np.sqrt(len(ys) / VIRADA_AREA)) / 0.05) * 0.05
    mo = next(m for m in MOLDES if m.nome == "virada")
    def pt(p):
        rx, ry = (p[0] - VIRADA_QUEIXO[0]) * sc, (p[1] - VIRADA_QUEIXO[1]) * sc
        x, y = _girar((qx + rx, qy + ry), (qx, qy), inclina)
        return [round(x), round(y)]
    return {"tag": tag, "vista": vista, "cabeca": pt(mo.cabeca), "pescoco": pt(mo.pescoco), "inclina": inclina,
            "frente_da_cabeca": True, "molde": "virada", "escala": round(sc, 2), "residuo": 0.0,
            "fonte": "marcos"}


def escada_topo(quadros: list, tags: list, out: list) -> int:
    n = 0
    feitas = {}
    for i0, (vista, g) in ESCADA_TOPO.items():
        a = ancora_por_marcos(quadros[i0], tags[i0], vista, g)
        if a is not None:
            feitas[i0] = a
    for i, q in enumerate(quadros):
        if tags[i] not in ("chegar-topo", "descer-escada"):
            continue
        for i0, a in feitas.items():
            if np.array_equal(q, quadros[i0]) or (i == i0):
                out[i], n = {**a, "tag": tags[i]}, n + 1
                break
        else:
            # o mesmo desenho que o anterior (os desenhos se repetem em 2–3 quadros seguidos)
            for j in range(i - 1, max(-1, i - 4), -1):
                if np.array_equal(q, quadros[j]) and out[j].get("vista"):
                    out[i], n = {**out[j], "tag": tags[i]}, n + 1
                    break
    return n


def interpolar(quadros: list, tags: list, out: list) -> int:
    """Buracos curtos entre dois quadros ancorados da mesma tag: o ponto acompanha o centro do rosto."""
    n = 0
    i = 0
    while i < len(out):
        if out[i].get("vista"):
            i += 1
            continue
        j = i
        while j < len(out) and not out[j].get("vista") and tags[j] == tags[i]:
            j += 1
        p, q = i - 1, j
        if p < 0 or q >= len(out) or tags[p] != tags[i] or tags[q] != tags[i] or j - i > INTERP_MAX \
                or not out[q].get("vista"):
            i = j
            continue
        A, B = out[p], out[q]
        rp, rq = _pele_rosto(quadros[p]), _pele_rosto(quadros[q])
        cp = np.argwhere(rp).mean(0)[::-1] if rp is not None else None
        cq = np.argwhere(rq).mean(0)[::-1] if rq is not None else None
        for k in range(i, j):
            f = (k - p) / (q - p)
            g = (1 - f) * A.get("inclina", 0) + f * B.get("inclina", 0)
            cab = [(1 - f) * A["cabeca"][e] + f * B["cabeca"][e] for e in (0, 1)]
            pes = [(1 - f) * A["pescoco"][e] + f * B["pescoco"][e] for e in (0, 1)]
            rk = _pele_rosto(quadros[k])
            if cp is not None and cq is not None and rk is not None:
                ck = np.argwhere(rk).mean(0)[::-1]
                esperado = (1 - f) * cp + f * cq
                d = ck - esperado
                if np.hypot(*d) < 25:       # o rosto andou: a âncora anda junto
                    cab = [cab[0] + d[0], cab[1] + d[1]]
                    pes = [pes[0] + d[0], pes[1] + d[1]]
            perto, outro = (A, B) if f < 0.5 else (B, A)
            if perto["vista"] == "costas" and outro["vista"] != "costas" and rk is not None and rk.sum() >= 150:
                perto = outro   # o rosto ainda (ou já) aparece: não é de costas
            vista = perto["vista"]
            g = int(round(g / 15) * 15)
            if tags[k] in DEITADA:
                vista = "deitada" if abs(g) >= 45 else ("sentada" if vista == "deitada" else vista)
            out[k] = {"tag": tags[k], "vista": vista, "cabeca": [round(cab[0]), round(cab[1])],
                      "pescoco": [round(pes[0]), round(pes[1])], "inclina": g,
                      "frente_da_cabeca": perto.get("frente_da_cabeca", True), "molde": perto.get("molde"),
                      "residuo": 0.0, "fonte": "interpolada"}
            if perto.get("escala"):
                out[k]["escala"] = perto["escala"]
            n += 1
        i = j
    return n


# quadros-chave medidos à mão (RQ1, 2026-12-02): transições em que nenhum molde casa e a interpolação erra
# (a cabeça anda em arco e gira num quadro só). Marcos, nesta ordem: o contorno do alto do cabelo (a linha do
# topo e o meio dele 3 e 12 linhas abaixo), as duas presilhas pretas (detector no teste) e os olhos; onde os dois
# primeiros não concordam (a cabeça do desenho não é a do molde girada) o ponto fica entre eles.
# tema → [(quadros iguais ou de mesma cabeça, vista, molde, cabeca, inclina, escala[, pescoco])]; sem o
# pescoço, vale o do molde (no chão o corpo dobra e ele não acompanha a cabeça: vai medido)
QUADROS_CHAVE = {
    "fogueira": [
        ((90,), "sentada", "virada", (125, 106), 0, 1.0),            # deitar 0–1: ainda sentada, abraçada às pernas
        ((91,), "sentada", "virada", (125, 107), 0, 1.0),
        ((92, 93), "frente", "frente", (148, 117), 0, 1.0, (132, 187)),          # 2–3: a mesma cabeça, de três quartos
        ((94,), "sentada", "virada", (80, 132), -8, 1.0),            # 4–5: de gatinhas, a cabeça baixa
        ((95,), "sentada", "virada", (77, 136), -8, 1.0),
        ((96,), "deitada", "deitada", (50, 161), -37, 1.0, (94, 211)),          # 6: baixando (os olhos a uns -28°)
        ((97,), "deitada", "deitada", (45, 187), -45, 1.0, (97, 226)),          # 7: já deitada
        ((143, 147), "deitada", "deitada", (48, 199), -45, 1.0, (91, 235)),     # virar-dormindo 2 e 6
        ((144, 146), "sentada", "virada", (65, 173), -15, 1.0, (80, 240)),      # 3–5: de bruços, quase reta
        ((145,), "sentada", "virada", (65, 174), -15, 1.0, (80, 241)),
        ((152,), "sentada", "sentada-dormindo", (105, 128), 0, 1.0),  # acordar 2
    ],
    "escada": [
        ((17, 18, 19, 36, 37, 38), "virada", "virada", (108, 78), 0, 1.05),     # chegar-topo 4–6, descer-escada 8–10
        ((23, 24, 25, 30, 31, 32), "virada", "virada", (66, 107), -25, 1.15),   # chegar-topo 10–12, descer-escada 2–4
        ((26, 27, 28, 29), "virada", "virada", (95, 59), 0, 1.1),               # chegar-topo 13–14, descer-escada 0–1
    ],
    "costas2": [
        ((6, 49), "virada", "virada", (74, 32), 0, 1.0),             # virar-costas 6, desvirar-costas 2
        ((7, 48), "costas", "costas", (74, 26), 0, 1.1),             # virar-costas 7, desvirar-costas 1 (cabeça maior)
    ],
}

# já sentada no chão, abraçada aos joelhos, com a tag ainda de transição (2026-12-02): a mesma pose da ``sentada``
VISTA_CHAVE = {"fogueira": {"sentada": (8, 9, 10, 11, 12, 13, 166, 167)}}


# folha → [(quadros, inclina_cabeca, (dx, dy) da coroa)]: a cabeça desenhada torta, medida por
# ``medir_inclinacao`` (o molde ``costas`` girado −6° e a 0,90–0,95 casa melhor que reto em todos esses
# quadros; os outros quadros de todas as folhas medem 0 ± 2°). Só nos quadros ainda com a âncora da coroa
# (``fonte``): reaplicar não desloca de novo.
CABECA_TORTA = {
    # sentar 10–16, sentada, levantar 0–2, teclar e espreguiçar
    "pcsentada": [(tuple(range(28, 45)) + tuple(range(67, 136)), -6, (-3, 1))],
}
FONTE_TORTA = "molde da coroa"


def cabeca_torta(tema: str, out: list) -> int:
    """Grava ``CABECA_TORTA[tema]``: ``inclina_cabeca`` e a coroa deslocada (``fonte`` ganha ", torta")."""
    n = 0
    for quadros, graus, (dx, dy) in CABECA_TORTA.get(tema, ()):
        for i in quadros:
            a = out[i]
            if a.get("fonte") != FONTE_TORTA:
                continue
            a["cabeca"] = [a["cabeca"][0] + dx, a["cabeca"][1] + dy]
            a["inclina_cabeca"] = graus
            a["fonte"] = FONTE_TORTA + ", torta"
            n += 1
    return n


REF_INCLINA = {"frente": "frente", "virada": "virada", "costas": "costas", "sentada": "sentada-dormindo"}


def medir_inclinacao(quadro: np.ndarray, a: dict, moldes, graus=range(-12, 13), escalas=(0.9, 0.95, 1.0),
                     margem: int = 26) -> tuple[int, float, float]:
    """(graus, resíduo, resíduo a 0°) do molde da vista do quadro ``a`` girado (vizinho mais próximo, em
    volta do alto da cabeça) e escalado, casado num recorte em volta da âncora: quanto a cabeça está torta."""
    nome = (a.get("molde") or "").rstrip("~")
    esp = (a.get("molde") or "").endswith("~")
    if nome not in {m.nome for m in MOLDES if not m.de}:
        nome, esp = REF_INCLINA[a["vista"]], False
    mo, _e, t, m = next(o for o in moldes if o[0].nome == nome and o[1] == esp)
    c = (mo.cabeca[0] - mo.caixa[0], mo.cabeca[1] - mo.caixa[1])
    if esp:
        c = (m.shape[1] - 1 - c[0], c[1])
    (hx, hy), (px, py) = a["cabeca"], a["pescoco"]
    L = float(np.hypot(px - hx, py - hy))
    H, W = quadro.shape[:2]
    x0, y0 = max(0, int(hx - 0.8 * L - margem)), max(0, int(hy - margem))
    cas = Casador(quadro[y0:int(hy + 1.05 * L + margem), x0:int(hx + 0.8 * L + margem)], pad=40)
    melhor, zero = None, None
    for s in escalas:
        ts, ms = _escalar(t, m, s)
        for g in graus:
            t2, m2, _o = _rodar_recorte(ts, ms, (c[0] * s, c[1] * s), g)
            r, _dx, _dy = cas.ssd(t2, m2)
            _NUCLEOS.clear()
            if melhor is None or r < melhor[1]:
                melhor = (int(g), r)
            if g == 0 and (zero is None or r < zero):
                zero = r
    return melhor[0], melhor[1], zero


def inclinacoes(dados: dict, minimo: int = 3) -> list[tuple[str, int, str, int, int, float, float]]:
    """[(folha, quadro, tag, graus medidos, ``inclina_cabeca`` gravada, resíduo, resíduo reto)] dos quadros em
    que a cabeça mede torta (``minimo``° ou mais, casando 5 % melhor que reta), fora os de molde colado
    (resíduo ~0) e os deitados. Medida e gravada a ``minimo``° ou mais uma da outra = o boné não acompanha."""
    folhas = {"main": ler_folha("condessa-sheet.json"),
              **{n: ler_folha(t["folha"]) for n, t in dados["temas"].items()}}
    moldes = preparar_moldes(folhas)
    out = []
    for nome, qs in [("main", dados["quadros"])] + [(n, t["quadros"]) for n, t in dados["temas"].items()]:
        for i, a in enumerate(qs):
            if a.get("vista") not in REF_INCLINA or a.get("inclina") or a.get("fonte") == "roteiro":
                continue
            colado = a.get("residuo") is not None and a["residuo"] < 0.004
            if colado and "coroa" not in (a.get("fonte") or ""):
                continue
            g, r, r0 = medir_inclinacao(folhas[nome][0][i], a, moldes)
            if abs(g) >= minimo and r <= LIMITE and r < 0.95 * r0:
                out.append((nome, i, a["tag"], g, a.get("inclina_cabeca", 0), round(r, 4), round(r0, 4)))
    return out


def quadros_chave(tema: str, tags: list, out: list) -> int:
    """Grava ``QUADROS_CHAVE[tema]`` por cima da medida; sem o pescoço medido, é o do molde, escalado
    e girado."""
    n = 0
    for quadros, vista, molde, cab, inclina, escala, *pes in QUADROS_CHAVE.get(tema, ()):
        mo = next(m for m in MOLDES if m.nome == molde)
        d = [(mo.pescoco[e] - mo.cabeca[e]) * escala for e in (0, 1)]
        x, y = _girar((cab[0] + d[0], cab[1] + d[1]), cab, inclina - mo.inclina)
        if pes:
            x, y = pes[0]
        for i in quadros:
            out[i] = {"tag": tags[i], "vista": vista, "cabeca": list(cab), "pescoco": [round(x), round(y)],
                      "inclina": inclina, "frente_da_cabeca": mo.frente_da_cabeca, "molde": molde,
                      "escala": escala, "residuo": 0.0, "fonte": "chave"}
            n += 1
    for vista, quadros in VISTA_CHAVE.get(tema, {}).items():
        for i in quadros:
            out[i]["vista"] = vista
    return n


def completar(quadros: list, tags: list, out: list, escalados, tema: bool) -> int:
    """Preenche os null de uma folha: primeiro pelos moldes escalados, depois rastreando o vizinho."""
    n = 0
    if tema:
        for i, a in enumerate(out):
            if not a.get("vista"):
                b = medir_escalas(quadros[i], tags[i], escalados)
                if b is not None:
                    out[i], n = b, n + 1
    if tema and "chegar-topo" in tags:
        n += escada_topo(quadros, tags, out)
    n += interpolar(quadros, tags, out)
    mudou = True
    while mudou:   # o que sobrar: a cabeça do vizinho, girada (só casamento bom)
        mudou = False
        for i, a in enumerate(out):
            if a.get("vista"):
                continue
            for j in (i - 1, i + 1):
                if 0 <= j < len(out) and out[j].get("vista") and tags[j] == tags[i]:
                    b = rastrear(quadros[i], quadros[j], out[j], tags[i])
                    if b is not None:
                        out[i], n, mudou = b, n + 1, True
                        break
    for i, a in enumerate(out):   # o molde escalado pode passar uns px do topo: a coroa encosta no cabelo
        if a.get("vista") in (None, "deitada") or a.get("fonte") == "roteiro":
            continue
        x, y = a["cabeca"]
        col = (quadros[i][:, max(0, x - 3):x + 4, 3] > 0).any(axis=1)
        if col.any() and y < int(np.flatnonzero(col)[0]) - 2:
            d = int(np.flatnonzero(col)[0]) - 2 - y
            a["cabeca"], a["pescoco"] = [x, y + d], [a["pescoco"][0], a["pescoco"][1] + d]
    return n


def ancoras_da_folha(nome: str, rel: str, folhas: dict, moldes, roteiro: list | None) -> tuple[list, list]:
    """(quadros da âncora, erros px nos quadros com roteiro)."""
    quadros, tags, _ = folhas[nome]
    out, erros = [], []
    for i, q in enumerate(quadros):
        a = medir(q, tags[i], moldes, nome != "main")
        rot = roteiro[i] if roteiro else None
        if rot and rot.get("cabeca") in ("frente", "virada"):
            mo = next(m for m in MOLDES if m.nome == rot["cabeca"])
            dy = rot.get("dy") or 0
            certo = [mo.cabeca[0], mo.cabeca[1] + dy]
            erros.append(max(abs(a["cabeca"][0] - certo[0]), abs(a["cabeca"][1] - certo[1])))
            pes = [mo.pescoco[0], mo.pescoco[1] + rot.get("dy_tronco", dy)]
            a.update(vista=rot["cabeca"], cabeca=certo, pescoco=pes,
                     inclina=0, frente_da_cabeca=True, molde=mo.nome, fonte="roteiro")
        elif nome == "escada" and tags[i] in ESCADA_COSTAS and a["residuo"] > 0.002:
            a = _estimar_costas(q, tags[i], a["residuo"])
        elif a["residuo"] > LIMITE:
            a = {"tag": tags[i], "vista": None, "motivo": "cabeça não casa com nenhum molde (transição, rosto "
                 "escondido ou pose torta)", "residuo": a["residuo"]}
        out.append(a)
    return out, erros


# na escada as cabeças de costas foram reescaladas (escada_desenho.ESCALA): nenhum molde casa; usa a marca
# do próprio script (escada_desenho.marcas: topo do cabelo e o meio do cabelo 20 linhas abaixo)
ESCADA_COSTAS = {"subir-escada", "subir-escada-ciclo", "descer-escada-ciclo", "sair-escada"}
COSTAS_PESCOCO = 74         # alto da cabeça → base do pescoço no molde de costas


def _cabelo(q: np.ndarray) -> np.ndarray:
    r, g, b, a = (q[..., c].astype(int) for c in range(4))
    return (a > 0) & (r > g + 50) & (b > g)


def _estimar_costas(q: np.ndarray, tag: str, residuo: float) -> dict:
    cab = _cabelo(q)
    linhas = np.flatnonzero(cab.sum(axis=1) >= 3)
    topo = int(linhas[0])
    xs = np.flatnonzero(cab[topo + 20])
    x = (int(xs.min()) + int(xs.max())) // 2
    return {"tag": tag, "vista": "costas", "cabeca": [x, topo], "pescoco": [x, topo + COSTAS_PESCOCO],
            "inclina": 0, "frente_da_cabeca": False, "molde": "cabelo", "residuo": residuo, "fonte": "estimada"}


EXPLICACAO = ("quadros[i] = âncora do quadro i (px do quadro): cabeca = alto da cabeça (de onde a "
              "franja nasce), pescoco = meio da base do pescoço, inclina em graus (passos de 15°, "
              "+ = horário); vista null = sem acessório neste quadro (motivo). fonte 'roteiro' = "
              "molde + dy da condessa-cabeca.json; 'medida' = casamento do molde nos pixels; "
              "'estimada' = topo do cabelo (escada de costas); 'escala' = molde reescalado; "
              "'rastreada' = cabeça do quadro vizinho, girada (inclina acumula); 'chave' = medida à mão. "
              "inclina_cabeca (opcional) = graus a mais só na peça da cabeça (a cabeça torta). "
              "Gerado por hud/tools/condessa_ancora.py.")


def gerar() -> dict:
    folhas = {"main": ler_folha("condessa-sheet.json")}
    for nome, rel in TEMAS.items():
        folhas[nome] = ler_folha(rel)
    moldes = preparar_moldes(folhas)
    roteiro = json.loads((PASTA / "condessa-cabeca.json").read_text())["quadros"]
    principal, erros = ancoras_da_folha("main", "condessa-sheet.json", folhas, moldes, roteiro)
    escalados = moldes_escalados(moldes)
    print("completados main:", completar(folhas["main"][0], folhas["main"][1], principal, escalados, False))
    temas = {nome: _tema(nome, folhas, moldes, escalados) for nome in TEMAS}
    if SAIDA.exists():   # as folhas que trazem a própria âncora (``pcsentada``, medida com a arte dela) ficam como estão
        temas |= {n: v for n, v in json.loads(SAIDA.read_text())["temas"].items() if n not in TEMAS}
    for nome, t in temas.items():
        cabeca_torta(nome, t["quadros"])
    erros = np.array(erros)
    meta = {"erro_px": {"quadros": int(len(erros)), "medio": round(float(erros.mean()), 3),
                        "max": int(erros.max()), "acima_de_1": int((erros > 1).sum())},
            "limite_residuo": LIMITE,
            "moldes": {m.nome: {"folha": m.folha, "quadro": m.quadro, "vista": m.vista, "caixa": list(m.caixa),
                                "cabeca": list(m.cabeca), "pescoco": list(m.pescoco), "inclina": m.inclina}
                       for m in (MOLDES_EFETIVOS.get(m.nome, m) for m in MOLDES)}}
    return {"folha": "condessa-sheet.json", "total": len(principal),
            "explicacao": EXPLICACAO,
            "quadros": [_limpo(a) for a in principal], "temas": temas, "meta": meta}


def _tema(nome: str, folhas: dict, moldes, escalados) -> dict:
    roteiro = folhas[nome][2]["meta"].get("magi", {}).get("roteiro")
    qs, erros = ancoras_da_folha(nome, TEMAS[nome], folhas, moldes, roteiro)
    print(f"completados {nome}:", completar(folhas[nome][0], folhas[nome][1], qs, escalados, True),
          "null restantes:", sum(1 for a in qs if not a.get("vista")),
          "quadros-chave:", quadros_chave(nome, folhas[nome][1], qs),
          *(("erro contra o roteiro:", max(erros), "px") if erros else ()))
    return {"folha": TEMAS[nome], "total": len(qs), "quadros": [_limpo(a) for a in qs]}


def _limpo(a: dict) -> dict:
    return a if a.get("vista") else {"tag": a["tag"], "vista": None, "motivo": a["motivo"],
                                      "residuo": a["residuo"]}


def gravar(dados: dict) -> None:
    linhas = [json.dumps({k: v for k, v in dados.items() if k not in ("quadros", "temas", "meta")},
                         ensure_ascii=False)[:-1]]
    def lista(qs):
        return "[\n" + ",\n".join("    " + json.dumps(q, ensure_ascii=False) for q in qs) + "\n  ]"
    txt = linhas[0] + ',\n  "quadros": ' + lista(dados["quadros"]) + ',\n  "temas": {\n'
    partes = []
    for nome, t in dados["temas"].items():
        cab = json.dumps({"folha": t["folha"], "total": t["total"]}, ensure_ascii=False)[:-1]
        partes.append(f'  "{nome}": {cab}, "quadros": ' + lista(t["quadros"]) + "}")
    txt += ",\n".join(partes) + '\n  },\n  "meta": ' + json.dumps(dados["meta"], ensure_ascii=False) + "\n}\n"
    json.loads(txt)
    SAIDA.write_text(txt)


# ---------------------------------------------------------------- prévia
FUNDO = (143, 166, 188, 255)


def _chapeu(d: ImageDraw.ImageDraw, x: int, y: int, k: int, inclina: int, cor) -> None:
    """Um 'chapéu' sintético: aba de 30 px e copa de 14 px acima do ponto (escala k), sem girar."""
    d.rectangle([(x - 15) * k, (y - 2) * k, (x + 15) * k, (y + 1) * k - 1], fill=cor)
    d.rectangle([(x - 7) * k, (y - 12) * k, (x + 7) * k, (y - 2) * k - 1], fill=cor)


def previa(dados: dict, escolha: dict[str, list[int]], destino: Path, k: int = 2) -> Path:
    """Folha de contato: cada linha um tema; quadro + cruz na âncora (vermelha) e no pescoço (amarela)
    + chapéu sintético; null = quadro escurecido com um X."""
    folhas = {"main": ler_folha("condessa-sheet.json")}
    for nome, rel in TEMAS.items():
        folhas[nome] = ler_folha(rel)
    linhas = []
    for nome, idx in escolha.items():
        quadros = folhas[nome][0]
        anc = dados["quadros"] if nome == "main" else dados["temas"][nome]["quadros"]
        h, w = quadros[0].shape[:2]
        tira = Image.new("RGBA", (w * k * len(idx), h * k + 14), FUNDO)
        d = ImageDraw.Draw(tira)
        for j, i in enumerate(idx):
            im = Image.fromarray(quadros[i]).resize((w * k, h * k), Image.NEAREST)
            tira.alpha_composite(im, (j * w * k, 14))
            a = anc[i]
            d.text((j * w * k + 2, 1), f"{nome}{i} {a['tag']} {a.get('vista') or 'null'}", fill=(0, 0, 0, 255))
            ox = j * w * k
            if not a.get("vista"):
                d.line([(ox, 14), (ox + w * k, 14 + h * k)], fill=(0, 0, 0, 255), width=2)
                continue
            sub = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sub)
            cx, cy = a["cabeca"]
            _chapeu(sd, cx, cy, k, a["inclina"], (40, 200, 255, 200))
            px, py = a["pescoco"]
            for (x, y), cor in (((cx, cy), (255, 0, 0, 255)), ((px, py), (255, 230, 0, 255))):
                sd.line([((x - 3) * k, y * k), ((x + 3) * k, y * k)], fill=cor, width=1)
                sd.line([(x * k, (y - 3) * k), (x * k, (y + 3) * k)], fill=cor, width=1)
            tira.alpha_composite(sub, (ox, 14))
        linhas.append(tira)
    W = max(t.width for t in linhas)
    out = Image.new("RGBA", (W, sum(t.height for t in linhas)), FUNDO)
    y = 0
    for t in linhas:
        out.alpha_composite(t, (0, y))
        y += t.height
    destino.parent.mkdir(parents=True, exist_ok=True)
    out.save(destino)
    return destino


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--previa", action="store_true")
    ap.add_argument("--so-previa", action="store_true", help="não regera; usa o json gravado")
    ap.add_argument("--so-chave", action="store_true", help="não mede: reaplica QUADROS_CHAVE sobre o json gravado")
    ap.add_argument("--so-tema", choices=list(TEMAS), help="mede só este tema, sobre o json gravado")
    ap.add_argument("--so-torta", action="store_true",
                    help="não mede: reaplica CABECA_TORTA sobre o json gravado")
    ap.add_argument("--inclinacoes", action="store_true",
                    help="não grava: lista os quadros em que a cabeça mede torta (minutos)")
    args = ap.parse_args()
    if args.inclinacoes:
        linhas = inclinacoes(json.loads(SAIDA.read_text()))
        for linha in linhas:
            print(*linha, "FALTA" if abs(linha[3] - linha[4]) >= 3 else "ok")
        print(len(linhas), "quadros com a cabeça torta;", sum(abs(x[3] - x[4]) >= 3 for x in linhas), "sem o giro")
        return
    if args.so_torta:
        dados = json.loads(SAIDA.read_text())
        for nome, t in dados["temas"].items():
            print(nome, cabeca_torta(nome, t["quadros"]))
        dados["explicacao"] = EXPLICACAO
        gravar(dados)
    elif args.so_tema:
        dados = json.loads(SAIDA.read_text())
        folhas = {"main": ler_folha("condessa-sheet.json"), **{n: ler_folha(r) for n, r in TEMAS.items()}}
        moldes = preparar_moldes(folhas)
        dados["temas"][args.so_tema] = _tema(args.so_tema, folhas, moldes, moldes_escalados(moldes))
        gravar(dados)
    elif args.so_chave:
        dados = json.loads(SAIDA.read_text())
        for nome, t in dados["temas"].items():
            print(nome, quadros_chave(nome, [a["tag"] for a in t["quadros"]], t["quadros"]))
        gravar(dados)
    elif args.so_previa:
        dados = json.loads(SAIDA.read_text())
    else:
        dados = gerar()
        gravar(dados)
        e = dados["meta"]["erro_px"]
        print(f"{SAIDA.relative_to(RAIZ)}: {dados['total']} + "
              f"{sum(t['total'] for t in dados['temas'].values())} quadros; erro contra o roteiro em "
              f"{e['quadros']} quadros: médio {e['medio']} px, máx {e['max']} px")
    if args.previa or args.so_previa:
        tiras = {
            "main": [1, 20, 30, 100, 140, 180, 200, 250, 320, 392],
            "costas2": [0, 5, 11, 30, 50],
            "comer": [0, 20, 40, 62, 90],
            "expr2": [5, 40, 70, 100, 130, 220],
            "fogueira": [0, 14, 30, 49, 95, 100, 145, 170],
            "escada": [0, 8, 15, 20, 30, 45, 52],
            "terreno": [0, 4, 10, 18, 25, 45],
            "comer2": [0, 7, 19, 33, 42, 62, 75, 86, 100],
        }
        for nome in ({"main", *TEMAS} & set(tiras)):
            idx = tiras[nome]
            print(previa(dados, {nome: idx}, PREVIA / f"contato-{nome}.png"))


if __name__ == "__main__":
    main()

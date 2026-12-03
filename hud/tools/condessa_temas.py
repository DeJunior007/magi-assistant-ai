"""Copia as folhas novas da Condessa (onda 2, a escada do santuário) e da gata Ayanami para
``hud/images/condessa/<tema>/``.

Uso::

    .venv/bin/python hud/tools/condessa_temas.py [--origem ~/Documentos/condessa-pet/pixel-art/aseprite]
    .venv/bin/python hud/tools/condessa_temas.py --so-comer2   # só o comer novo; as outras folhas não mudam
    .venv/bin/python hud/tools/condessa_temas.py --so-gato     # só a gata

Lê cada tema exportado do Aseprite (formatos diferentes: json-array do Aseprite na fogueira; ``quadro``/
``tags``/``quadros`` com tira horizontal nos outros; folha em grade na gata) e grava, para cada um, um
par ``<tema>-sheet.png`` + ``<tema>-sheet.json`` **no formato json-array do Aseprite** (o mesmo da folha
oficial; ``sprites.Folha.carregar`` lê direto), com:

- ``frames[i].frame`` (recorte na PNG; quadros idênticos pixel a pixel dividem o mesmo recorte),
  ``frames[i].duration`` (ms) e ``meta.frameTags`` (nomes originais, sem namespace: o ator põe
  ``tema:`` na frente);
- ``frames[i].ref`` = **ponto de encaixe** do quadro no canvas dele: o ponto que o ator cola na posição
  dela no palco (x do corpo, linha do chão). Na folha oficial é (79, 255) (centro dos pixels opacos do
  idle 7 e a linha logo abaixo das botas; ``condessa_ator._ancora``). Aqui ele é **calibrado pixel a
  pixel** contra a folha oficial (o ``apoio`` dos JSON de origem não usa a mesma convenção em todos os
  temas: 73, 90 ou 107 para o mesmo still):

  - fogueira: ``sentar[0]`` é o idle-virada 7 da oficial (só muda o RGB de pixels transparentes);
  - costas2: ``virar-costas[0]`` é a ``piscada[0]`` oficial; expr2: o fim de cada tag é o idle 6;
  - comer2 (o onigiri novo): começa e acaba no idle 7. Traz ainda a máscara do que passa na frente do peito
    (``comer2-sheet-frente.png``, lida pela ``condessa_frente``) e o roteiro da cabeça (``meta.magi.roteiro``,
    lido pela ``condessa_ancora``);
  - terreno e comer não têm quadro em comum com a oficial (as poses de entrada são outras: o diretor
    passa por um dissolve pontilhado, ver ``condessa_ator``): o encaixe alinha a cabeça (centro dos
    pixels opacos nas 40 linhas de cima) com a do idle-virada 7 (ou, no chá, com a da ``sentada`` da
    fogueira) e o chão com a linha abaixo dos pés. Dentro de cada grupo de tags encadeadas o canvas não
    se mexe (o parapeito troca o apoio dos pés no meio do ``chegar``, mas a cabeça fica: o ref é um só);
- ``meta.magi``: o que mais o HUD usa (fogo e luz da fogueira e parapeito, relativos ao ref; repousos;
  de onde veio; SHA-256 das origens).

Nada é reamostrado: os quadros são copiados pixel a pixel (o ator cola 1:1 em pixel inteiro).
Não mexe na origem (só leitura).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "hud" / "images" / "condessa"
ORIGEM = Path.home() / "Documentos" / "condessa-pet" / "pixel-art" / "aseprite"
OFICIAL = DESTINO / "condessa-sheet.json"
REF_OFICIAL = (79, 255)
LARGURA_MAX = 4096  # largura máxima da grade da PNG
# RC1 (Pedro, 2026-12-01): na escada a meia-calça veio pintada com o marrom da bota. Acima de BOTA_PX da sola
# (a altura da bota na vista de costas do costas2) o marrom vira o tom da meia.
BOTA_MARROM = (0x3C, 0x26, 0x27)
MEIA_TOM = (0x1C, 0x19, 0x23)
BOTA_PX = 27
MEIA_TAGS = ("subir-escada", "subir-escada-ciclo", "descer-escada-ciclo", "sair-escada")


def _h(s: str) -> tuple[int, int, int]:
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


# RC1 (Pedro, 2026-12-02, prévia A/112): o bordado da barra do vestido com as cores do idle. A linha que veio
# salmão vira dourada; os pontinhos pêssego da pétala viram o tom discreto. Só troca cor.
BORDADO_LINHA = _h("ac946f")
BORDADO_PONTO = _h("ab9488")
BORDADO_OURO = ("ac946f", "b8a575", "a98968", "b8b383", "d6c78f")
BORDADO_SALMAO = ("c9927a", "c89c76")
BORDADO_PESSEGO = ("c9927a", "c89c76", "cba079", "d6b18d")
BORDADO_TECIDO = ("d3c4bd", "cac2ba", "c6b6ab", "968985", "747174", "ab9488", "806164", "65575f")
BORDADO_CLARO = ("d3c4bd", "cac2ba", "c6b6ab", "968985")
BARRA_PX = 16  # altura da barra, a partir do fim da saia em cada coluna
LINHA_TAGS = {"costas2": ("virar-costas", "costas", "comecar-digitar", "digitando", "parar-digitar",
                          "desvirar-costas"),
              "escada": ("subir-escada", "sair-escada"),
              "comer": ("comer-onigiri", "comer-mastigar")}
PONTO_TAGS = {"terreno": ("petala",)}


# ---------------------------------------------------------------- leitura


def _rgba(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGBA"))


def _oficial() -> tuple[list[np.ndarray], dict[str, tuple[int, int]]]:
    d = json.loads(OFICIAL.read_text(encoding="utf-8"))
    im = _rgba(OFICIAL.parent / d["meta"]["image"])
    frs = []
    for f in d["frames"]:
        r = f["frame"]
        frs.append(im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]])
    return frs, {t["name"]: (t["from"], t["to"]) for t in d["meta"]["frameTags"]}


def _tira(png: Path, w: int, n: int) -> list[np.ndarray]:
    im = _rgba(png)
    return [im[:, i * w:(i + 1) * w].copy() for i in range(n)]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _limpo(a: np.ndarray) -> np.ndarray:
    """RGB zerado onde é transparente (o Aseprite guarda lixo de cor em alfa 0)."""
    a = a.copy()
    a[a[..., 3] == 0] = 0
    return a


def _bbox(a: np.ndarray) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(a[..., 3])
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _desloc_identico(ref: np.ndarray, q: np.ndarray) -> tuple[int, int]:
    """(dx, dy) tal que ``q`` = ``ref`` colado em (dx, dy) do canvas de ``q`` (pixels opacos iguais)."""
    br, bq = _bbox(ref), _bbox(q)
    dx, dy = bq[0] - br[0], bq[1] - br[1]
    a = _limpo(ref)[br[1]:br[3], br[0]:br[2]]
    b = _limpo(q)[bq[1]:bq[3], bq[0]:bq[2]]
    if a.shape != b.shape or not np.array_equal(a, b):
        raise ValueError("os quadros de calibração não são idênticos")
    return dx, dy


def _cabeca_x(a: np.ndarray, linhas: int = 40) -> float:
    x0, y0, _, _ = _bbox(a)
    ys, xs = np.nonzero(a[y0:y0 + linhas, :, 3])
    return float(xs.mean())


def _ref_pela_cabeca(q: np.ndarray, base: np.ndarray, ref_base: tuple[int, int]) -> tuple[int, int]:
    """Ref de ``q`` alinhando a cabeça com a de ``base`` (que tem ``ref_base``) e o chão com os pés."""
    dx = _cabeca_x(q) - _cabeca_x(base)
    return int(round(ref_base[0] + dx)), _bbox(q)[3]


# ---------------------------------------------------------------- gravação


def _gravar(tema: str, quadros: list[np.ndarray], durs: list[int], refs: list[tuple[int, int]],
            tags: dict[str, tuple[int, int]], extra: dict, frentes: list[np.ndarray] | None = None) -> Path:
    """``frentes``: a máscara da frente de cada quadro (``<tema>-sheet-frente.png``, os mesmos recortes)."""
    pasta = DESTINO / tema
    pasta.mkdir(parents=True, exist_ok=True)
    w = max(q.shape[1] for q in quadros)
    h = max(q.shape[0] for q in quadros)
    unicos: dict[bytes, int] = {}
    idx = []
    for i, q in enumerate(quadros):
        k = _limpo(q).tobytes() + bytes(str(q.shape), "ascii")
        k += b"" if frentes is None else frentes[i].tobytes()
        if k not in unicos:
            unicos[k] = len(unicos)
        idx.append(unicos[k])
    n = len(unicos)
    cols = max(1, min(n, LARGURA_MAX // w))
    rows = math.ceil(n / cols)
    folha = np.zeros((rows * h, cols * w, 4), np.uint8)
    pos = {}
    for q, u in zip(quadros, idx, strict=True):
        if u in pos:
            continue
        x, y = (u % cols) * w, (u // cols) * h
        folha[y:y + q.shape[0], x:x + q.shape[1]] = _limpo(q)
        pos[u] = (x, y)
    png = pasta / f"{tema}-sheet.png"
    Image.fromarray(folha).save(png, optimize=True)
    if frentes is not None:
        m = np.zeros_like(folha)
        for f, u in zip(frentes, idx, strict=True):
            x, y = pos[u]
            m[y:y + f.shape[0], x:x + f.shape[1]] = f
        Image.fromarray(m).save(png.with_name(f"{png.stem}-frente.png"), optimize=True)
    frames = []
    for q, u, d, r in zip(quadros, idx, durs, refs, strict=True):
        x, y = pos[u]
        hh, ww = q.shape[:2]
        frames.append({"frame": {"x": x, "y": y, "w": ww, "h": hh}, "sourceSize": {"w": ww, "h": hh},
                       "trimmed": False, "duration": int(d), "ref": [int(r[0]), int(r[1])]})
    js = {"frames": frames,
          "meta": {"app": "hud/tools/condessa_temas.py", "image": png.name, "format": "RGBA8888",
                   "size": {"w": int(folha.shape[1]), "h": int(folha.shape[0])},
                   "frameTags": [{"name": k, "from": a, "to": b, "direction": "forward"}
                                 for k, (a, b) in tags.items()],
                   "magi": extra}}
    out = pasta / f"{tema}-sheet.json"
    out.write_text(json.dumps(js, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def meia_da_escada(q: np.ndarray) -> np.ndarray:
    """RC1: em cada perna (pedaço escuro grande: meia + bota), o ``BOTA_MARROM`` a mais de ``BOTA_PX`` da
    sola (o pé mais baixo daquela coluna da perna) vira ``MEIA_TOM``. Idempotente."""
    from scipy import ndimage
    out = q.copy()
    op = q[..., 3] > 0
    perna = op & (q[..., :3].max(-1) < 70)
    marrom = (q[..., :3] == BOTA_MARROM).all(-1) & op
    lab, n = ndimage.label(perna)
    for k in range(1, n + 1):
        c = lab == k
        ys, xs = np.nonzero(c)
        if len(ys) < 60:
            continue
        for x in np.unique(xs):
            sola = ys[xs == x].max()
            col = marrom[:, x] & c[:, x]
            col[sola - (BOTA_PX - 1):] = False
            out[np.nonzero(col)[0], x, :3] = MEIA_TOM
    return out


def _cor(q: np.ndarray, cores: tuple[str, ...]) -> np.ndarray:
    rgb = q[..., 0].astype(np.int32) << 16 | q[..., 1].astype(np.int32) << 8 | q[..., 2]
    return np.isin(rgb, [int(c, 16) for c in cores]) & (q[..., 3] > 0)


def _barra(q: np.ndarray) -> np.ndarray:
    """A barra da saia: os últimos ``BARRA_PX`` de cada coluna do maior pedaço de tecido claro."""
    from scipy import ndimage
    r = q[..., :3].astype(int)
    t = (q[..., 3] > 0) & (r.max(-1) >= 140) & (r.max(-1) - r.min(-1) <= 34) & (r[..., 0] >= r[..., 2])
    s = ndimage.binary_closing(t, np.ones((5, 5)))
    lab, n = ndimage.label(s)
    if n:
        s = lab == int(np.argmax(ndimage.sum(t, lab, range(1, n + 1)))) + 1
    s = ndimage.binary_dilation(s)
    b = np.zeros_like(s)
    for x in np.nonzero(s.any(0))[0]:
        y = np.nonzero(s[:, x])[0].max()
        b[max(0, y - BARRA_PX):y + 1, x] = s[max(0, y - BARRA_PX):y + 1, x]
    return b


def linha_dourada(q: np.ndarray) -> np.ndarray:
    """RC1: em cada coluna da barra, o 1º traço salmão fino (até 3 px) com tecido em cima e embaixo é a linha
    do bordado na cor errada: vira ``BORDADO_LINHA``. Não mexe no debrum (o traço de baixo), na pele nem na
    coluna que já tem dourado. Idempotente."""
    out = q.copy()
    b, sal = _barra(q), _cor(q, BORDADO_SALMAO)
    tec, ouro = _cor(q, BORDADO_TECIDO), _cor(q, BORDADO_OURO)
    for x in np.nonzero((b & sal).any(0))[0]:
        ys = np.nonzero(b[:, x])[0]
        y, fim = ys.min(), ys.max()
        while y <= fim:
            if not (sal[y, x] or ouro[y, x]):
                y += 1
                continue
            y1 = y
            while y1 + 1 < q.shape[0] and (sal[y1 + 1, x] or ouro[y1 + 1, x]):
                y1 += 1
            if y1 - y < 3 and y > 0 and y1 + 1 < q.shape[0] and tec[y - 1, x] and tec[y1 + 1, x]:
                if not ouro[y:y1 + 1, x].any():
                    out[y:y1 + 1, x, :3] = BORDADO_LINHA
                break
            y = y1 + 1
    return out


def pontinhos(q: np.ndarray) -> np.ndarray:
    """RC1: ponto pêssego pequeno e solto no tecido claro da barra vira ``BORDADO_PONTO``. Idempotente."""
    from scipy import ndimage
    out = q.copy()
    claro = _cor(q, BORDADO_CLARO)
    lab, _n = ndimage.label(_cor(q, BORDADO_PESSEGO) & _barra(q), np.ones((3, 3)))
    for k, fat in enumerate(ndimage.find_objects(lab), 1):
        c = lab == k
        if c.sum() > 9 or fat[1].stop - fat[1].start > 3:
            continue
        if claro[ndimage.binary_dilation(c) & ~c].all():
            out[c, :3] = BORDADO_PONTO
    return out


def bordado(tema: str, qs: list[np.ndarray], tags: dict[str, tuple[int, int]]) -> None:
    """Aplica (no lugar) ``linha_dourada`` e ``pontinhos`` nas tags do tema."""
    for por_tema, f in ((LINHA_TAGS, linha_dourada), (PONTO_TAGS, pontinhos)):
        for t in por_tema.get(tema, ()):
            for i in range(tags[t][0], tags[t][1] + 1):
                qs[i] = f(qs[i])


# ---------------------------------------------------------------- RC1: cores coerentes com o idle
# (Pedro, 2026-12-02, prévias A/114–116b) Só troca cor: nenhum pixel nasce, some ou muda de alfa, e tudo é
# idempotente. Cada função recebe (``tema:tag``, índice na tag, quadro). As caixas são (x0, x1, y0, y1)
# inclusive, no canvas do tema. A ordem e a lista estão em ``CORES``; quem aplica é ``cores``.

OITO = np.ones((3, 3), bool)
FIAPO_PX = 36
RECUO = {74: (60, 107, 72, 119), 76: (60, 107, 72, 119)}   # quadro do comer2: a caixa (x0, y0, x1, y1) do vão
RECUO_TRACO = (0x14, 0x0E, 0x1B)
BOTA_HEX = "3c2627"
SAIA_TECIDO = ("d3c4bd", "cac2ba", "c6b6ab", "968985", "747174", "ab9488", "806164", "65575f",
               "ac946f", "b8a575", "a98968")


def _canon(nome: str, k: int) -> int:
    """O 1º quadro da tag com as mesmas pernas (a volta repete os desenhos da ida)."""
    if nome == "fogueira:virar-dormindo":
        return min(k, 8 - k)
    return {9: 7, 10: 6, 12: 5}.get(k, k) if nome == "fogueira:acordar" else k


def _caixas(q: np.ndarray, cxs: list[tuple[int, int, int, int]]) -> np.ndarray:
    m = np.zeros(q.shape[:2], bool)
    for x0, x1, y0, y1 in cxs:
        m[y0:y1 + 1, x0:x1 + 1] = True
    return m


def saia_azul(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """A sombra azulada do vestido (fogueira) vira a do idle; a lâmina da serra do Pochita fica."""
    from scipy import ndimage as nd
    if not nome.startswith("fogueira:"):
        return q
    out, az = q.copy(), _cor(q, ("8e99aa",))
    lar, prata, tec = _cor(q, POCHITA_LARANJA), _cor(q, ("dce3ec",)), _cor(q, SAIA_TECIDO)
    perto = nd.binary_dilation(lar, OITO, 2) if lar.any() else lar
    pp = nd.binary_dilation(prata, OITO, 2) if prata.any() else prata
    lab, n = nd.label(az, OITO)
    for j in range(1, n + 1):
        c = lab == j
        if (c & pp).any() or (c.sum() <= 8 and (c & perto).any()):      # a lâmina da serra
            continue
        if (nd.binary_dilation(c, OITO) & tec).any():
            out[c, :3] = _h("968985")
    return out


CAD_CLARO = ("d6b18d", "cba079", "c89c76", "a98968", "ac946f", "b8a575", "b8b383", "d6c78f")
CAD_MEDIO = ("ae624c", "c08877", "c9927a", "87504f", "a23e30", "bf5235")
CAD_NOVO = ("e8e8cc", "d3c4bd", "968985")       # claro, médio, e o médio em bloco cheio (2x2): sombra
SENTAR_D = {8: (-12, -7), 9: (-4, -2)}         # o corpo ainda chegando ao lugar da sentada
DORME, DEITADA = (73, 108, 228, 258), (156, 178, 236, 259)


def _botas(nome: str, k: int, q: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Onde estão as botas (a escada fica de fora: o cadarço dela é bloco grosso, Pedro 2026-12-02)."""
    k = _canon(nome, k)
    ch = int(np.nonzero(q[..., 3])[0].max())
    tudo = [(0, q.shape[1], ch - 30, ch)]
    t = nome.split(":")[-1]
    if nome == "terreno:petala":
        return [(140, 184, 214, 250)] if 4 <= k <= 7 else tudo
    if nome.startswith(("terreno:parapeito", "comer:comer")):
        return tudo
    if nome.startswith("fogueira:"):
        if t in ("sentada", "cochilar") or (t == "adormecer-sentada" and k <= 8) \
                or (t == "deitar" and k <= 2) or (t == "levantar" and k <= 1) or (t == "acordar" and k >= 13):
            return [(73, 113, 226, 258)]
        if t == "sentar" and k >= 8:
            dx, dy = SENTAR_D.get(k, (0, 0))
            return [(73 + dx, 113 + dx, 226 + dy, 258 + dy)]
        if t == "dormindo-sentada" or (t == "adormecer-sentada" and k >= 9) or (t == "acordar" and k <= 1):
            return [DORME]
        if t == "dormindo-deitada" or (t == "deitar" and k >= 8) or (t == "virar-dormindo" and k <= 1):
            return [DEITADA]
        if t == "deitar" and k in (4, 5):
            return [(176, 200, 238, 258)]
        if t == "levantar" and k == 2:
            return [(60, 84, 240, 262)]
        cx = {("sentar", 6): (84, 128, 233, 262), ("deitar", 3): (55, 103, 230, 262),
              ("deitar", 6): (160, 192, 232, 262), ("deitar", 7): (158, 190, 234, 262),
              ("virar-dormindo", 2): (160, 182, 234, 256), ("acordar", 2): (66, 112, 230, 260),
              ("acordar", 3): (58, 100, 226, 250), ("acordar", 4): (58, 100, 226, 250),
              ("acordar", 5): (68, 104, 230, 252)}.get((t, k))
        if (t, k) == ("sentar", 7):                 # sem a mão, que encosta no chão ao lado da bota
            return [(72, 97, 238, 262), (97, 106, 228, 262)]
        if (t, k) in (("sentar", 5), ("levantar", 3)):
            return tudo
        if t == "virar-dormindo" and k >= 3:
            cx = (154, 182, 222, 244)
        if t == "acordar" and k == 8:
            cx = (148, 172, 243, 262)
        if t == "acordar" and k in (6, 7, 11):
            cx = (68, 102, 236, 260)
        return [cx] if cx else []
    if (nome, k) in (("costas2:virar-costas", 6), ("costas2:virar-costas", 7), ("costas2:desvirar-costas", 1),
                     ("costas2:desvirar-costas", 2)):
        return tudo
    return []


def cadarco(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """Cadarço avermelhado, laranja ou bronze vira claro como o do idle: pedaço pequeno cercado de escuro,
    dentro da caixa das botas."""
    from scipy import ndimage as nd
    out, cxs = q.copy(), _botas(nome, k, q)
    if not cxs:
        return out
    z = _caixas(q, cxs)
    claro, medio = _cor(q, CAD_CLARO), _cor(q, CAD_MEDIO)
    fam = _cor(q, CAD_CLARO + CAD_MEDIO + CAD_NOVO + ("806164",))
    esc = (q[..., 3] > 0) & (q[..., :3].max(-1) < 118) | (q[..., 3] == 0)
    lab, n = nd.label(fam, OITO)
    for j in range(1, n + 1):
        c = lab == j
        if c.sum() > 75 or (c & ~z).any():
            continue
        anel = nd.binary_dilation(c) & ~c
        if (anel & esc).sum() < .85 * anel.sum():
            continue
        out[c & claro, :3] = _h(CAD_NOVO[0])
        med = c & medio
        out[med, :3] = _h(CAD_NOVO[1])
        out[med & nd.binary_opening(c, np.ones((2, 2))), :3] = _h(CAD_NOVO[2])
    return out


def _ate(a: int, z: int) -> range:
    return range(a, z + 1)


CALV = [(84, 110, 218, 237)]
DEIT = [(129, 155, 234, 246)]
MEIA_CX = {("fogueira:sentar", 6): [(79, 99, 222, 232)], ("fogueira:sentar", 7): [(81, 105, 214, 230)],
           ("fogueira:deitar", 3): [(93, 102, 228, 241), (79, 81, 223, 227)],
           ("fogueira:acordar", 2): [(86, 103, 216, 227)], ("fogueira:levantar", 2): [(69, 81, 217, 241)],
           ("fogueira:virar-dormindo", 2): [(142, 157, 236, 246)]}
for _t, _ks, _c in (("sentada", _ate(0, 7), CALV), ("cochilar", _ate(0, 14), CALV),
                    ("adormecer-sentada", _ate(0, 8), CALV), ("deitar", _ate(0, 2), CALV),
                    ("levantar", _ate(0, 1), CALV), ("acordar", (13,), [(86, 109, 220, 236)]),
                    ("acordar", (14, 15), CALV),
                    ("deitar", (4, 5), [(161, 173, 240, 248), (150, 156, 247, 252)]),
                    ("deitar", (8, 9), DEIT),
                    ("dormindo-deitada", _ate(0, 40), DEIT), ("virar-dormindo", (0, 1), DEIT),
                    ("virar-dormindo", (3, 4), [(149, 157, 228, 235)]),
                    ("acordar", (3, 4), [(83, 96, 216, 229)]),
                    ("acordar", (8,), [(93, 104, 245, 253), (114, 148, 247, 257)])):
    for _k in _ks:
        MEIA_CX["fogueira:" + _t, _k] = _c
for _k in _ate(4, 7):
    MEIA_CX["terreno:petala", _k] = [(130, 155, 190, 201)]
for _t, _n in (("tomar-cha", 18), ("cha-segurar", 23)):
    for _k in range(_n):
        MEIA_CX["comer:" + _t, _k] = [(14, 47, 218, 235)]


def meia_marrom(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """A meia-calça pintada com o marrom da bota (sentada, deitada, agachada) vira o tom da meia."""
    k = _canon(nome, k)
    out, cx = q.copy(), MEIA_CX.get((nome, k))
    if nome == "fogueira:sentar" and k >= 8:
        dx, dy = SENTAR_D.get(k, (0, 0))
        cx = [(84 + dx, 110 + dx, 218 + dy, 237 + dy)]
    if cx:
        out[_cor(q, (BOTA_HEX,)) & _caixas(q, cx), :3] = MEIA_TOM
    return out


def manchas_casaco(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """O marrom e o quase-preto na capa da deitada viram verdes do casaco (a moldura da caveira fica)."""
    from scipy import ndimage as nd
    k = _canon(nome, k)
    t = nome.split(":")[-1]
    if not (nome.startswith("fogueira:") and (t == "dormindo-deitada" or (t == "deitar" and k >= 8)
                                              or (t == "virar-dormindo" and k <= 1))):
        return q
    out = q.copy()
    capa, manga = _caixas(q, [(105, 128, 205, 223)]), _caixas(q, [(98, 118, 223, 235)])
    cav = _cor(q, ("e8e8cc", "fbf7ee", "d6c78f", "a23e30")) & _caixas(q, [(106, 118, 198, 211)])
    anel = nd.binary_dilation(cav, OITO) if cav.any() else cav        # a moldura da caveira fica
    out[(capa | manga) & _cor(q, (BOTA_HEX,)) & ~anel, :3] = _h("072c1e")
    # quase-preto neutro da capa (acima da barra dourada): sombra do casaco
    barra = _cor(q, ("b8b383", "b8a575", "7d6a45"))
    ac = np.zeros_like(capa)
    for x in range(106, 122):
        ys = np.nonzero(barra[214:224, x])[0]
        if len(ys):
            ac[205:214 + ys.max(), x] = True
    out[ac & _cor(q, ("1c1923",)) & ~anel, :3] = _h("052717")
    return out


VERDES = ("123824", "072c1e", "052717", "03200f")
VERDE_TEMAS = ("fogueira:", "comer:", "terreno:")


def verde_casaco(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """Onde o verde mais claro domina o casaco, os dois tons de cima descem um."""
    from scipy import ndimage as nd
    if not nome.startswith(VERDE_TEMAS):
        return q
    ms = [_cor(q, (v,)) for v in VERDES]
    tot = sum(int(m.sum()) for m in ms)
    if not tot or ms[0].sum() <= .25 * tot:                         # o idle tem 12 %
        return q
    lab, n = nd.label(ms[0] | ms[1] | ms[2] | ms[3], OITO)
    tam = np.bincount(lab.ravel())
    g = (lab > 0) & (tam[lab] >= 12)
    out = q.copy()
    for m, novo in zip(ms[:2], VERDES[1:3], strict=True):
        out[m & g, :3] = _h(novo)
    return out


def coxa_dourada(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """Ciclos da escada: o debrum esticado (4 linhas ou mais) fica com 2; o resto vira a sombra do casaco."""
    if not nome.endswith("-ciclo") and (nome, k) not in (("escada:chegar-topo", 0),
                                                         ("escada:descer-escada", 14)):
        return q
    out = q.copy()
    ou = _cor(q, ("ac946f", "b8a575", "c9927a"))
    tec, esc = _cor(q, ("d3c4bd", "cac2ba", "c6b6ab", "65575f", "a98968")), q[..., :3].max(-1) < 60
    meio = int(np.nonzero(q[..., 3])[0].min() + .68 * np.ptp(np.nonzero(q[..., 3])[0]))
    for x in np.nonzero(ou.any(0))[0]:
        y = meio
        while y < q.shape[0] - 1:
            if not ou[y, x]:
                y += 1
                continue
            y1 = y
            while ou[y1 + 1, x]:
                y1 += 1
            if y1 - y >= 3 and tec[y - 1, x] and esc[y1 + 1, x]:
                out[y + 2:y1 + 1, x, :3] = _h("011213")
            y = y1 + 1
    return out


# o Pochita, por tag: a caixa em que ele vem desbotado; nas outras tags é o laranja da folha
POCHITA_LARANJA = ("d95f25", "bf5235", "a23e30")
POCHITA_PALIDO = ("87504f", "ae624c", "a98968", "c9927a", "c89c76", "c08877", *POCHITA_LARANJA)
POCHITA_CX = {"comer:comer-onigiri": (70, 86, 158, 173), "comer:comer-mastigar": (70, 86, 158, 173),
              "comer:tomar-cha": (68, 83, 200, 211), "comer:cha-segurar": (68, 83, 200, 211),
              "terreno:petala": (136, 156, 157, 173)}
POCHITA_PARAPEITO = [(98, 115, 162, 176), (126, 134, 156, 168)]  # de 3/4 e de lado (cortado pela grade)


def _pochita(nome: str, k: int, q: np.ndarray) -> np.ndarray | None:
    """O corpo do Pochita no quadro, ou ``None``."""
    from scipy import ndimage as nd
    if nome == "terreno:petala" and 4 <= k <= 7:     # agachada: não está à vista
        return None
    cxs = [POCHITA_CX[nome]] if nome in POCHITA_CX else None
    if nome.startswith("terreno:parapeito"):
        cxs = POCHITA_PARAPEITO
    m = _cor(q, POCHITA_PALIDO) & _caixas(q, cxs) if cxs else _cor(q, POCHITA_LARANJA)
    lab, n = nd.label(m, None if nome in ("comer:comer-onigiri", "comer:comer-mastigar") else OITO)
    if not n:
        return None
    maior = int(np.argmax(np.bincount(lab.ravel())[1:])) + 1
    out = lab == maior
    if not cxs:                                      # a perna solta, a até 2 px da caixa do maior
        ys, xs = np.nonzero(out)
        for j, (fy, fx) in enumerate(nd.find_objects(lab), 1):
            if fx.stop > xs.min() - 2 and fx.start <= xs.max() + 2 and fy.stop > ys.min() - 2 \
                    and fy.start <= ys.max() + 2:
                out |= lab == j
    return out


def pochita_laranja(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """O chaveiro com o laranja do idle: claro em cima, mais escuro nas duas últimas linhas."""
    from scipy import ndimage as nd
    m = _pochita(nome, k, q)
    if m is None or m.sum() < 20 or _cor(q, ("d95f25",))[m].mean() >= .5:
        return q
    out = q.copy()
    if m.sum() > 120:                # chegar-topo 7-9: o desenho já tem o volume certo, só clareia
        out[m & _cor(q, ("bf5235",)), :3] = _h("d95f25")
        return out
    if nome.startswith("comer:"):                  # no chá, o fio de pele embaixo não é ele
        m = nd.binary_opening(m, np.ones((2, 2)))
    baixo = m & ~np.roll(m, -1, 0)
    sub = m & ~baixo & np.roll(baixo, -1, 0)
    out[m, :3] = _h("d95f25")
    out[sub, :3] = _h("bf5235")
    out[baixo, :3] = _h("a23e30")
    out[nd.binary_dilation(m, OITO) & ~m & _cor(q, ("7c1637",)), :3] = _h("460f21")
    return out


def meia_costas(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    """``meia_da_escada`` nos quadros de costas do costas2 (os outros encaixam na folha oficial)."""
    t = nome.split(":")[-1]
    if not nome.startswith("costas2:") or (t == "virar-costas" and k < 7) \
            or (t == "desvirar-costas" and k > 1):
        return q
    return meia_da_escada(q)


CORES = (saia_azul, cadarco, meia_marrom, manchas_casaco, verde_casaco, coxa_dourada,
         pochita_laranja, meia_costas)


def corrigir_cores(nome: str, k: int, q: np.ndarray) -> np.ndarray:
    for f in CORES:
        q = f(nome, k, q)
    return q


def cores(tema: str, qs: list[np.ndarray], tags: dict[str, tuple[int, int]]) -> None:
    """Aplica (no lugar) ``CORES`` em todas as tags do tema. Desenho igual em duas tags tem de sair igual."""
    visto: dict[bytes, tuple[str, int, np.ndarray]] = {}
    for t, (a, b) in tags.items():
        for i in range(a, b + 1):
            cru = qs[i]
            qs[i] = corrigir_cores(f"{tema}:{t}", i - a, cru)
            t0, k0, q0 = visto.setdefault(cru.tobytes(), (t, i - a, qs[i]))
            if (q0 != qs[i]).any():
                raise ValueError(f"{tema}: {t0}@{k0} e {t}@{i - a} são o mesmo desenho e saíram diferentes")


# ---------------------------------------------------------------- temas


def fogueira(org: Path, of, oft) -> dict:
    src = org / "fogueira"
    d = json.loads((src / "fogueira-sheet.json").read_text(encoding="utf-8"))
    w = d["frames"][0]["frame"]["w"]
    qs = _tira(src / "fogueira-sheet.png", w, len(d["frames"]))
    tags = {t["name"]: (t["from"], t["to"]) for t in d["meta"]["frameTags"]}
    vir7 = of[oft["idle-virada"][0] + 7]
    dx, dy = _desloc_identico(vir7, qs[tags["sentar"][0]])
    ref = (REF_OFICIAL[0] + dx, REF_OFICIAL[1] + dy)
    cores("fogueira", qs, tags)
    c = d["condessa"]
    ap = c["apoio"]
    fg = c["fogueira"]
    rel = (ap["x"] - ref[0], ap["y"] - ref[1])  # apoio de origem → ref
    fogo = {"sprite": "fogo-sheet.png", "json": "fogo-sheet.json",
            "canto_rel_ref": [fg["canto_sup_esq_rel_apoio"]["x"] + rel[0],
                              fg["canto_sup_esq_rel_apoio"]["y"] + rel[1]],
            "luz": "fogo-luz-sheet.png", "luz_json": "fogo-luz-sheet.json",
            "luz_canto_rel_ref": [fg["luz_canto_sup_esq_rel_apoio"]["x"] + rel[0],
                                  fg["luz_canto_sup_esq_rel_apoio"]["y"] + rel[1]],
            "luz_modo": "screen"}
    pasta = DESTINO / "fogueira"
    pasta.mkdir(parents=True, exist_ok=True)
    for nome in ("fogo-sheet.png", "fogo-sheet.json", "fogo-luz-sheet.png", "fogo-luz-sheet.json"):
        shutil.copyfile(src / nome, pasta / nome)
    extra = {"origem": "fogueira/fogueira-sheet.{png,json}", "loops": c["loops"], "repousos": c["repouso"],
             "fogo": fogo,
             "sha256": {n: _sha(src / n) for n in ("fogueira-sheet.png", "fogueira-sheet.json")}}
    _gravar("fogueira", qs, [f["duration"] for f in d["frames"]], [ref] * len(qs), tags, extra)
    return {"ref": ref}


def _simples(org: Path, tema: str, js: str, png: str):
    d = json.loads((org / tema / js).read_text(encoding="utf-8"))
    w, _h = d["quadro"]
    qs = _tira(org / tema / png, w, len(d["quadros"]))
    tags = {k: (v["de"], v["ate"]) for k, v in d["tags"].items()}
    return d, qs, tags


def costas2(org: Path, of, oft) -> dict:
    d, qs, tags = _simples(org, "costas2", "costas2.json", "costas2-sheet.png")
    dx, dy = _desloc_identico(of[oft["piscada"][0]], qs[tags["virar-costas"][0]])
    ref = (REF_OFICIAL[0] + dx, REF_OFICIAL[1] + dy)
    extra = {"origem": "costas2/costas2-sheet.png + costas2.json",
             "loops": ["costas", "digitando"],
             "repousos": {"idle7": "virar-costas entra no lugar do idle 7; desvirar-costas devolve ao idle 7",
                          "costas": "1º de costas (o loop)", "digitando": "1º de digitando (o loop)"},
             "sha256": {n: _sha(org / "costas2" / n) for n in ("costas2.json", "costas2-sheet.png")}}
    bordado("costas2", qs, tags)
    cores("costas2", qs, tags)
    _gravar("costas2", qs, [q["ms"] for q in d["quadros"]], [ref] * len(qs), tags, extra)
    return {"ref": ref}


def expr2(org: Path, of, oft) -> dict:
    d, qs, tags = _simples(org, "expr2", "expr2-sheet.json", "expr2-sheet.png")
    dx, dy = _desloc_identico(of[oft["idle"][0] + 6], qs[tags["rindo"][1]])
    ref = (REF_OFICIAL[0] + dx, REF_OFICIAL[1] + dy)
    extra = {"origem": "expr2/expr2-sheet.{png,json}",
             "repousos": {"idle7": "cada tag entra no lugar do idle 7 e devolve ao idle 7 "
                                   "(o último quadro é o idle 6)"},
             "sha256": {n: _sha(org / "expr2" / n) for n in ("expr2-sheet.json", "expr2-sheet.png")}}
    _gravar("expr2", qs, [q["ms"] for q in d["quadros"]], [ref] * len(qs), tags, extra)
    return {"ref": ref}


def terreno(org: Path, of, oft) -> dict:
    d, qs, tags = _simples(org, "terreno", "terreno-sheet.json", "terreno-sheet.png")
    vir7 = of[oft["idle-virada"][0] + 7]
    ref_par = _ref_pela_cabeca(qs[tags["parapeito-chegar"][0]], vir7, REF_OFICIAL)
    ref_pet = _ref_pela_cabeca(qs[tags["petala"][0]], vir7, REF_OFICIAL)
    refs = []
    for q in d["quadros"]:
        refs.append(ref_pet if q["tag"] == "petala" else ref_par)
    cen = d["cenario"]
    pasta = DESTINO / "terreno"
    pasta.mkdir(parents=True, exist_ok=True)
    par = {}
    for nome, c in cen.items():
        shutil.copyfile(org / "terreno" / c["arquivo"], pasta / c["arquivo"])
        par[nome] = {"arquivo": c["arquivo"], "canto_rel_ref": [c["x"] - ref_par[0], c["y"] - ref_par[1]],
                     "atras_dela": c["atras_dela"]}
    extra = {"origem": "terreno/terreno-sheet.{png,json}", "loops": ["parapeito"],
             "repousos": {"chegando": "1º de parapeito-chegar = último de parapeito-sair "
                                      "(sem par na folha oficial)",
                          "parapeito": "1º de parapeito (o loop)",
                          "petala": "1º e último de petala (sem par na folha oficial)"},
             "parapeito": par,
             "sha256": {n: _sha(org / "terreno" / n) for n in ("terreno-sheet.json", "terreno-sheet.png")}}
    bordado("terreno", qs, tags)
    cores("terreno", qs, tags)
    _gravar("terreno", qs, [q["ms"] for q in d["quadros"]], refs, tags, extra)
    return {"ref_parapeito": ref_par, "ref_petala": ref_pet}


def comer(org: Path, of, oft, fog: dict) -> dict:
    d, qs, tags = _simples(org, "comer", "comer-sheet.json", "comer-sheet.png")
    vir7 = of[oft["idle-virada"][0] + 7]
    ref_oni = _ref_pela_cabeca(qs[tags["comer-onigiri"][0]], vir7, REF_OFICIAL)
    fd = json.loads((DESTINO / "fogueira" / "fogueira-sheet.json").read_text(encoding="utf-8"))
    fim = _rgba(DESTINO / "fogueira" / "fogueira-sheet.png")
    sentada = next(t for t in fd["meta"]["frameTags"] if t["name"] == "sentada")
    fr = fd["frames"][sentada["from"]]["frame"]
    q_sent = fim[fr["y"]:fr["y"] + fr["h"], fr["x"]:fr["x"] + fr["w"]]
    ref_cha = _ref_pela_cabeca(qs[tags["tomar-cha"][0]], q_sent, tuple(fog["ref"]))
    refs = [ref_cha if q["tag"] in ("tomar-cha", "cha-segurar") else ref_oni for q in d["quadros"]]
    extra = {"origem": "comer/comer-sheet.{png,json}", "loops": ["comer-mastigar", "cha-segurar"],
             "repousos": {"onigiri": "1º e último de comer-onigiri (em pé, 3/4; sem par na folha oficial)",
                          "cha": "1º de tomar-cha e cha-segurar (sentada; sem par na folha oficial)"},
             "sha256": {n: _sha(org / "comer" / n) for n in ("comer-sheet.json", "comer-sheet.png")}}
    bordado("comer", qs, tags)
    cores("comer", qs, tags)
    _gravar("comer", qs, [q["ms"] for q in d["quadros"]], refs, tags, extra)
    return {"ref_onigiri": ref_oni, "ref_cha": ref_cha}


def _sem_fiapo(m: np.ndarray) -> np.ndarray:
    """A máscara exportada sem os pedacinhos brancos soltos (a ponta da manga entre duas mechas)."""
    from scipy import ndimage as nd
    lab, _ = nd.label((m[..., 3] > 0) & (m[..., 2] > 0), OITO)
    tam = np.bincount(lab.ravel())
    m[(lab > 0) & (tam[lab] < FIAPO_PX)] = 0
    return m


def _recuo(q: np.ndarray, m: np.ndarray, caixa: tuple[int, int, int, int]) -> np.ndarray:
    """A máscara sem o traço de 1 px da borda das mãos que dá para o vão entre elas: o pedaço do cachecol ali
    fica do tamanho que tem nos quadros vizinhos e não pisca (o acessório repinta a borda de escuro)."""
    x0, y0, x1, y1 = caixa
    fora = np.pad(m[..., 3] == 0, 1)
    vizinho = fora[:-2, 1:-1] | fora[2:, 1:-1] | fora[1:-1, :-2] | fora[1:-1, 2:]
    tira = vizinho & (q[..., :3] == RECUO_TRACO).all(-1)
    m = m.copy()
    m[y0:y1, x0:x1][tira[y0:y1, x0:x1]] = 0
    return m


def comer2(org: Path, of, oft) -> dict:
    d, qs, tags = _simples(org, "comer2", "comer2-sheet.json", "comer2-sheet.png")
    frentes = _tira(org / "comer2" / "comer2-sheet-frente.png", d["quadro"][0], len(qs))
    frentes = [_sem_fiapo(m) for m in frentes]
    frentes = [_recuo(qs[i], m, RECUO[i]) if i in RECUO else m for i, m in enumerate(frentes)]
    idle7 = of[oft["idle"][0] + 7]
    dx, dy = _desloc_identico(idle7, qs[0])
    if _desloc_identico(idle7, qs[-1]) != (dx, dy):
        raise ValueError("comer2: o 1º e o último quadro não caem no mesmo lugar")
    ref = (REF_OFICIAL[0] + dx, REF_OFICIAL[1] + dy)
    nomes = ("comer2-sheet.json", "comer2-sheet.png", "comer2-sheet-frente.png")
    extra = {"origem": "comer2/comer2-sheet.{png,json} + comer2-sheet-frente.png",
             "repousos": {"idle7": "entra no lugar do idle 7 e devolve ao idle 7 (o 1º e o último quadro)"},
             "roteiro": [{k: q[k] for k in ("cabeca", "dy", "dy_tronco")} for q in d["quadros"]],
             "sha256": {n: _sha(org / "comer2" / n) for n in nomes}}
    _gravar("comer2", qs, [q["ms"] for q in d["quadros"]], [ref] * len(qs), tags, extra, frentes)
    return {"ref": ref}


def gato(org: Path) -> dict:
    """A gata. A folha de 8 fases com giro (``gato8.json``, condessa-pets) vale mais que a primeira
    (``gato.json``); ela traz o ``magi`` que o passeio usa (``avanco`` e ``eixo``)."""
    nome = "gato8.json" if (org / "gato" / "gato8.json").exists() else "gato.json"
    d = json.loads((org / "gato" / nome).read_text(encoding="utf-8"))
    im = _rgba(org / "gato" / d["imagem"])
    qs = [im[q["y"]:q["y"] + q["h"], q["x"]:q["x"] + q["w"]].copy() for q in d["quadros"]]
    tags = {k: (v["de"], v["ate"]) for k, v in d["tags"].items()}
    refs = [tuple(q["apoio"]) for q in d["quadros"]]
    extra = {"origem": f"gato/{d['imagem']} + {nome} (a gata Ayanami)", "repousos": d["repousos"],
             **d.get("magi", {}), "sha256": {n: _sha(org / "gato" / n) for n in (nome, d["imagem"])}}
    _gravar("gato", qs, [q["ms"] for q in d["quadros"]], refs, tags, extra)
    return {"ref": refs[0]}


def escada(org: Path, of, oft, cos: dict) -> dict:
    """A escada (D9, santuário C4). A origem traz, por quadro, o ``ref`` do **mundo** (o pé da escada no
    chão, o degrau do começo da volta nos ciclos ou o topo da beirada no ``chegar-topo``/``descer-escada``:
    o canto do quadro = ponto do mundo − ref) e o ``apoio`` (y da superfície que segura o peso). Aqui:

    - grupo ``chao`` (``subir-escada``, ``sair-escada``): ref = ref de origem + ``dc``, com ``dc`` tirado
      do ``subir-escada[0]``, que é um quadro do loop ``costas`` do costas2 (já calibrado contra a ``piscada``
      oficial): em pé, de costas, no chão, igual ao idle 7 (x do corpo, linha abaixo das botas). O último do
      ``sair-escada`` é outro quadro do mesmo loop;
    - grupo ``topo`` (``chegar-topo``, ``descer-escada``): ref = ref de origem + ``dt``, com ``dt`` tirado do
      último do ``chegar-topo`` (em pé na beirada, virada para a esquerda) alinhando a cabeça e o chão com o
      idle-virada 7 (não há quadro idêntico: o ator passa por um dissolve curto);
    - grupo ``degrau`` (os ciclos e o quadro de escalar no começo do ``chegar-topo``/fim do
      ``descer-escada``):
      ref = (x de origem + ``dc``x, **linha do apoio** + ``dc``y) e ``degrau`` = quantos degraus da origem o
      apoio está acima do começo da volta (0, 1, 2; negativo descendo). O ator cola cada quadro com o apoio
      no degrau ``j`` da escada do quarto: o pé não escorrega, e o passo segue os degraus do quarto.

    ``meta.magi.quadros``: [grupo, degrau, apoio x, apoio y] por quadro (apoio no canvas)."""
    src = org / "escada"
    d = json.loads((src / "escada.json").read_text(encoding="utf-8"))
    w, _h = d["quadro"]
    qs = _tira(src / "escada-sheet.png", w, len(d["quadros"]))
    tags = {k: (v["de"], v["ate"]) for k, v in d["tags"].items()}
    crus = list(qs)  # a calibração compara com o costas2 gravado
    for t in MEIA_TAGS:
        for i in range(tags[t][0], tags[t][1] + 1):
            qs[i] = meia_da_escada(qs[i])
    bordado("escada", qs, tags)
    # o mesmo desenho em outra tag (o escalar do chegar-topo/descer-escada) leva a mesma correção
    certo = {c.tobytes(): q for c, q in zip(crus, qs, strict=True) if (c != q).any()}
    qs = [certo.get(c.tobytes(), q) for c, q in zip(crus, qs, strict=True)]
    cores("escada", qs, tags)
    mundo = d["mundo"]
    r = int(mundo["degrau_px"])
    beirada = int(mundo["beirada_acima_do_pe_de_baixo_do_escalar1_no_chegar_topo"])
    qd = d["quadros"]
    # dc: o 1º quadro do subir-escada é um quadro do loop costas (costas2), deslocado
    cf, cref = cos["quadros"], cos["ref"]
    a0 = tags["subir-escada"][0]
    dxy = None
    for q in cf:
        try:
            # o costas2 gravado já tem a linha dourada e a meia
            dxy = _desloc_identico(q, meia_da_escada(linha_dourada(crus[a0])))
            break
        except ValueError:
            continue
    if dxy is None:
        raise ValueError("escada: o 1º do subir-escada não é um quadro do costas2")
    ref0 = (cref[0] + dxy[0], cref[1] + dxy[1])
    dc = (ref0[0] - qd[a0]["ref"][0], ref0[1] - qd[a0]["ref"][1])
    # dt: o fim do chegar-topo (em pé lá em cima) pela cabeça e pelo chão do idle-virada 7
    t7 = tags["chegar-topo"][1]
    vir7 = of[oft["idle-virada"][0] + 7]
    ref_t7 = _ref_pela_cabeca(qs[t7], vir7, REF_OFICIAL)
    dt = (ref_t7[0] - qd[t7]["ref"][0], ref_t7[1] - qd[t7]["ref"][1])
    refs, info = [], []
    for i, q in enumerate(qd):
        (rx, ry), (ax, ay), tag = q["ref"], q["apoio"], q["tag"]
        if tag.endswith("-ciclo") or (tag in ("chegar-topo", "descer-escada") and ay - ry == beirada):
            sobe = 0 if not tag.endswith("-ciclo") else ry - ay
            if sobe % r:
                raise ValueError(f"escada {i}: ref − apoio = {sobe}, não é múltiplo do degrau {r}")
            refs.append((rx + dc[0], ay + dc[1]))
            info.append(["degrau", sobe // r, ax, ay])
        elif tag in ("chegar-topo", "descer-escada"):
            refs.append((rx + dt[0], ry + dt[1]))
            info.append(["topo", 0, ax, ay])
        else:
            refs.append((rx + dc[0], ry + dc[1]))
            info.append(["chao", 0, ax, ay])
    extra = {"origem": "escada/escada-sheet.png + escada.json",
             "rc1": f"meia: {list(MEIA_TAGS)}, marrom da bota a mais de {BOTA_PX} px da sola vira meia",
             "dc": list(dc), "dt": list(dt), "degrau_px": r, "beirada_px": beirada, "quadros": info,
             "repousos": {"costas": "1º do subir-escada e último do sair-escada = quadros do loop costas "
                                    "(costas2)",
                          "topo": "último do chegar-topo = em pé na beirada, virada (sem par na oficial: "
                                  "dissolve até o idle-virada 7)"},
             "sha256": {n: _sha(src / n) for n in ("escada.json", "escada-sheet.png")}}
    _gravar("escada", qs, [q["ms"] for q in qd], refs, tags, extra)
    return {"dc": dc, "dt": dt}


def _costas2_gravado() -> dict:
    """Os quadros e o ref do costas2 já gravado aqui (a escada se calibra por ele)."""
    d = json.loads((DESTINO / "costas2" / "costas2-sheet.json").read_text(encoding="utf-8"))
    im = _rgba(DESTINO / "costas2" / "costas2-sheet.png")
    qs = []
    for f in d["frames"]:
        r = f["frame"]
        qs.append(im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]])
    return {"quadros": qs, "ref": tuple(d["frames"][0]["ref"])}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--origem", type=Path, default=ORIGEM)
    ap.add_argument("--so-comer2", action="store_true", help="só o comer novo; as outras folhas não mudam")
    ap.add_argument("--so-gato", action="store_true", help="só a gata; as outras folhas não mudam")
    a = ap.parse_args()
    if a.so_gato:
        print(f"gato      {gato(a.origem)}")
        return
    of, oft = _oficial()
    if a.so_comer2:
        print(f"comer2    {comer2(a.origem, of, oft)}")
        return
    out = {"fogueira": fogueira(a.origem, of, oft)}
    out["costas2"] = costas2(a.origem, of, oft)
    out["expr2"] = expr2(a.origem, of, oft)
    out["terreno"] = terreno(a.origem, of, oft)
    out["comer"] = comer(a.origem, of, oft, out["fogueira"])
    out["gato"] = gato(a.origem)
    out["escada"] = escada(a.origem, of, oft, _costas2_gravado())
    out["comer2"] = comer2(a.origem, of, oft)
    for k, v in out.items():
        print(f"{k:9s} {v}")


if __name__ == "__main__":
    main()

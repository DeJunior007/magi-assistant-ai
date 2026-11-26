"""Refaz os itens de cenário da Condessa (fogueira, chama, faíscas, luz, pilar e tampo do parapeito) no
padrão do palco: na **grade da arte** (a célula de ``cenario_ceu``: 480 na largura da tela, 4 px em 1920,
5,33 em 2560, 10,67 em 4K) e com a **paleta tirada do próprio cenário**.

Uso::

    .venv/bin/python hud/tools/condessa_cenario_estilo.py

Lê as folhas copiadas por ``condessa_temas.py`` (``images/condessa/fogueira/fogo*-sheet.*`` e
``terreno/parapeito-*.png``) e as camadas do palco (``images/palco/fundo.webp`` + ``frente.webp``) e grava
em ``images/condessa/cenario/``:

- ``itens.png`` + ``itens.json``: cada item em **resolução de célula** (1 pixel = 1 célula da arte), com
  o canto em células relativo ao ponto dela (x do ponto, linha do chão), as durações e a ordem;
- ``base`` e ``frente`` da fogueira: desenhadas na grade (``BASE_TRAS``/``BASE_FRENTE``, vista 3/4): as
  2 pedras de trás (mais altas) atrás da chama; na frente dela, duas toras cruzadas em V (ponta clara,
  ponta queimada) e as 4 pedras da frente (mais baixas) com brasas de 1 célula entre elas. Cada pedra com
  luz em cima, sombra embaixo e a face de dentro quente; pedras com os tons das pedras do piso da ponte
  (a borda clara do caminho), lenha com a madeira da cerca e da escada, contorno = o contorno escuro do
  cenário e um pé de sombra de 1 célula no chão (como a cerca e os vasos do cenário). A redução direta
  da folha vira um borrão de contorno (as pedras dela têm 2 células);
- ``chama`` (8 quadros, ``CHAMA``): desenhada na grade em 3 camadas (vermelho-escuro, laranja, amarelo-
  claro, os tons da lanterna do cenário), 5 células na base afinando para 1, a ponta mudando de lado e às
  vezes soltando 1 célula; faíscas de 1 célula nas 4 linhas de cima;
- ``luz`` (8 quadros): a luz do fogo amostrada no centro de cada célula (os 4 degraus de alfa ficam);
- ``tampo`` (atrás dela) e ``pilar`` (friso, fuste com painel e plinto, na frente dela) do parapeito: um
  pedestal desenhado na grade (``TAMPO``, ``PILAR``) no lugar do pilar da folha, mesmo tamanho e posição,
  com luz, sombra, contorno e pé de sombra, nos tons das pedras do piso da ponte.

O HUD (``condessa_pontos``) cola cada célula nas bordas da grade da arte (as mesmas do fundo), passa o
item pelo véu da frente e pela mesma graduação da hora da camada da frente (``cenario_ceu.graduar``);
os ``emissivo`` (a chama e a luz: brilham, como a chama viva da lanterna) não passam por eles.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
IMG = RAIZ / "hud" / "images"
COND = IMG / "condessa"
SAIDA = COND / "cenario"
SRC_W, CROP_X, CROP_Y = 2752, 759, 165
STORE = 2560 / SRC_W
CEL_SRC = 2752 / 480  # pixels da arte original por célula
CEL_DISP_2560 = CEL_SRC * 2560 / SRC_W  # 5,333: pixels do arquivo guardado (= da tela em 2560) por célula
SPRITE_PX_2560 = 1.0  # o sprite dela em 2560 é k=1: 1 px do sprite = 1 px da tela


# ---------------------------------------------------------------- paleta do cenário


def _palco() -> np.ndarray:
    fu = Image.open(IMG / "palco" / "fundo.webp").convert("RGBA")
    fr = Image.open(IMG / "palco" / "frente.webp").convert("RGBA")
    fu.alpha_composite(fr)
    return np.array(fu)


def _regiao(a: np.ndarray, u0, v0, u1, v1) -> np.ndarray:
    r = a[v0:v1, u0:u1]
    r = r[r[..., 3] == 255][:, :3]
    return r


def _sat(c) -> np.ndarray:
    c = np.asarray(c, np.float32)
    mx, mn = c.max(axis=-1), c.min(axis=-1)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)


def _lum(c) -> np.ndarray:
    c = np.asarray(c, np.float32)
    return c[..., 0] * 0.299 + c[..., 1] * 0.587 + c[..., 2] * 0.114


def _paleta(px: np.ndarray, n: int, lum_min: float = 0.0) -> np.ndarray:
    """As ``n`` cores mais comuns (median cut) dos pixels, do escuro para o claro."""
    px = px[_lum(px) >= lum_min]
    im = Image.fromarray(px.reshape(1, -1, 3).astype(np.uint8), "RGB")
    q = im.quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    pal = np.array(q.getpalette()[: 3 * n], np.uint8).reshape(-1, 3)
    usados = np.bincount(np.array(q).ravel(), minlength=n)
    pal = pal[usados > 0]
    return pal[np.argsort(_lum(pal))]


def paletas() -> dict[str, np.ndarray]:
    a = _palco()
    # as pedras do piso da ponte (a borda clara do caminho): cinza-quente, sem o verde da grama
    topo = _regiao(a, 480, 690, 1250, 712)
    pedra = topo[(_sat(topo) < 0.25) & (_lum(topo) > 45)]
    # a madeira da cerca (o corrimão de cima, iluminado) e da escada: os tons avermelhados do cenário
    madeira = np.concatenate([_regiao(a, 140, 600, 380, 628), _regiao(a, 1065, 460, 1170, 690)])
    lanterna = _regiao(a, 95, 515, 175, 600)  # o vidro aceso da lanterna
    escuros = np.concatenate([_regiao(a, 400, 712, 1200, 800), _regiao(a, 40, 605, 380, 700)])
    contorno = _paleta(escuros[_lum(escuros) < 40], 2)[0]
    return {"pedra": _paleta(pedra, 5), "madeira": _paleta(madeira, 4, 60),
            "fogo": _paleta(lanterna[_lum(lanterna) > 120], 4), "contorno": contorno}


# ---------------------------------------------------------------- folhas de origem


def _tira(json_path: Path) -> list[np.ndarray]:
    d = json.loads(json_path.read_text())
    im = np.array(Image.open(json_path.parent / d["meta"]["image"]).convert("RGBA"))
    rs = [f["frame"] for f in d["frames"]]
    quadros = [im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]] for r in rs]
    return quadros, [int(f["duration"]) for f in d["frames"]]


# ---------------------------------------------------------------- a chama (desenhada na grade)

#: os 8 quadros da chama, célula a célula (de cima para baixo; a última linha fica na linha das brasas):
#: R = vermelho-escuro por fora, O = laranja no meio, Y = amarelo-claro no núcleo. 5 células na base,
#: afinando para 1 na ponta, a ponta mudando de lado e às vezes soltando 1 célula
CHAMA = (
    ("...R...", "...R...", "..RO...", "..ROR..", ".ROYOR.", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    ("....R..", "...RR..", "...OR..", "..ROR..", ".ROYOR.", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    ("..R....", ".......", "..RR...", "..ROR..", ".ROYR..", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    (".......", ".......", "...R...", "..ROR..", "..RYOR.", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    ("....R..", ".......", "...R...", "..ROR..", ".ROYOR.", ".RYYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    (".......", "..R....", "..RR...", "..ROR..", ".ROYOR.", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    (".......", "...R...", "..ROR..", ".ROOR..", ".ROYOR.", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
    (".......", "....R..", "...RR..", "..ROR..", ".ROYOR.", ".ROYOR.", ".RYYYR.", ".RYYYR.", ".ROYOR."),
)
#: faíscas (coluna, linha) nas 4 linhas acima da chama (0 = a de cima), por quadro
FAISCAS = (((5, 1),), ((5, 0), (1, 3)), ((1, 1),), ((4, 2), (2, 0)), ((2, 3),), ((5, 2),), ((1, 0), (4, 3)),
           ((3, 1),))
CHAMA_W, CHAMA_H = 7, 4 + 9  # 4 linhas de faíscas em cima


def desenhar_chama(q: int, pal: dict) -> np.ndarray:
    """Quadro ``q`` da chama em células (``CHAMA``) com as faíscas (amarelo-claro, 1 célula)."""
    fogo = pal["fogo"]  # escuro → claro
    cores = {"R": fogo[0], "O": fogo[1], "Y": fogo[3]}
    out = np.zeros((CHAMA_H, CHAMA_W, 4), np.uint8)
    for y, linha in enumerate(CHAMA[q]):
        for x, ch in enumerate(linha):
            if ch in cores:
                out[4 + y, x, :3] = cores[ch]
                out[4 + y, x, 3] = 255
    for x, y in FAISCAS[q]:
        out[y, x, :3] = fogo[3]
        out[y, x, 3] = 255
    return out


#: a base da fogueira, célula a célula (vista 3/4), em duas camadas para a chama sair do meio:
#: ``BASE_TRAS`` (as 2 pedras de trás, mais altas) vai atrás da chama; ``BASE_FRENTE`` (duas toras em V,
#: 2 células de grossura, W o lado de cima, w o de baixo, v a ponta queimada, sem contorno dentro do V
#: onde a chama aparece; e as 4 pedras da frente, mais baixas, com brasas de 1 célula entre elas: r/E)
#: vai na frente. Cada pedra: luz em cima (S), sombra embaixo (d), a face de dentro quente
#: (Q: a luz do fogo) e o contorno escuro do cenário (o) separando; a última linha é o pé de sombra
BASE_TRAS = (
    "..................",
    "..................",
    "..................",
    "oooo..........oooo",
    "oSSso........osSSo",
    "osdo..........odso",
    "..................",
    "..................",
    "..................",
)
BASE_FRENTE = (
    "..oo..........oo..",
    ".ovW..........Wvo.",
    ".ovwWW......WWwvo.",
    "..oowwWW..WWwwoo..",
    "....ooww.Wwwoo....",
    "......rEEwEr......",
    ".oQSSrSSQESQSrSSQo",
    "..odsosdsosdsosdo.",
    "..oooooooooooooo..",
)
BRASA = 5  # a última linha da chama (atrás do cruzamento das toras)

#: o pedestal do parapeito: o tampo (atrás dela: os braços dela ficam por cima) e o fuste com o
#: plinto (na frente dela); mesmas letras da base, ``i`` = o painel rebaixado do fuste
TAMPO = (  # a face de cima do tampo (atrás dela: os braços dela ficam por cima)
    "ooooooooooo",
    "oSSSSSSSSSo",
    "oSSSSSSSSSo",
    "ossssssssso",
    "ossssssssso",
)
PILAR = (  # o friso do tampo, o fuste com o painel rebaixado e o plinto (na frente dela)
    "ooooooooooo",
    "oSSSSSSSSSo",
    "ooooooooooo",
    ".odddddddo.",
    ".oSoooosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoiiosdo.",
    ".oSoooosdo.",
    ".oSsssssdo.",
    ".oSsssssdo.",
    "ooooooooooo",
    "oSSSSSSSSSo",
    "odddddddddo",
)


def desenhar(linhas, pal: dict, sombra: bool) -> np.ndarray:
    """Desenho em letras → células (``BASE``, ``TAMPO``, ``PILAR``); com ``sombra``, o pé de sombra de 1
    célula no chão embaixo (um pouco mais estreito que a última linha)."""
    pe, ma, fo = pal["pedra"], pal["madeira"], pal["fogo"]
    quente = np.round((np.asarray(pe[3], np.float32) + fo[1]) / 2).astype(np.uint8)  # pedra com a luz do fogo
    cores = {"o": pal["contorno"], "S": pe[3], "s": pe[2], "i": pe[0], "d": pe[1], "Q": quente, "W": ma[-1],
             "w": ma[2], "v": ma[0], "E": fo[3], "e": fo[1], "r": fo[0]}
    h, w = len(linhas), max(len(x) for x in linhas)
    out = np.zeros((h + (1 if sombra else 0), w, 4), np.uint8)
    for y, linha in enumerate(linhas):
        for x, ch in enumerate(linha):
            if ch in cores:
                out[y, x, :3] = cores[ch]
                out[y, x, 3] = 255
    if sombra:
        out[-1, 1:w - 1, :3] = pal["contorno"]
        out[-1, 1:w - 1, 3] = 255
    return out


def desenhar_base(pal: dict, linhas=None) -> np.ndarray:
    return desenhar(linhas or BASE_FRENTE, pal, sombra=False)  # a última linha já é o pé de sombra



# ---------------------------------------------------------------- montagem


def _px_rel_ref(meta_rel: list[int]) -> tuple[float, float]:
    """Canto relativo ao ponto dela em px da tela em 2560 (sprite k=1)."""
    return meta_rel[0] * SPRITE_PX_2560, meta_rel[1] * SPRITE_PX_2560


def main() -> None:
    pal = paletas()
    fog_meta = json.loads((COND / "fogueira" / "fogueira-sheet.json").read_text())["meta"]["magi"]["fogo"]
    par_meta = json.loads((COND / "terreno" / "terreno-sheet.json").read_text())["meta"]["magi"]["parapeito"]
    fogo, fogo_ms = _tira(COND / "fogueira" / "fogo-sheet.json")
    luz, luz_ms = _tira(COND / "fogueira" / "fogo-luz-sheet.json")
    c = CEL_DISP_2560
    itens: dict[str, dict] = {}
    folhas: dict[str, list[np.ndarray]] = {}

    # base da fogueira: desenhada na grade (a redução da folha vira um borrão de contorno: as pedras de
    # 10 px da folha têm 2 células). O centro dela fica no centro da fogueira da folha; a base no chão.
    cx, cy = _px_rel_ref(fog_meta["canto_rel_ref"])
    centro = int(round((cx + fogo[0].shape[1] / 2) / c))
    base = desenhar_base(pal, BASE_TRAS)
    frente = desenhar_base(pal, BASE_FRENTE)
    nh = base.shape[0] - 1  # a última linha é a do pé de sombra, no chão (linha 0)
    i0 = centro - base.shape[1] // 2
    for nome, img in (("fogueira_base", base), ("fogueira_frente", frente)):
        itens[nome] = {"canto_cel": [i0, -nh], "w": int(img.shape[1]), "h": int(img.shape[0]),
                       "quadros": 1, "ms": [1000], "camada": "frente"}
        folhas[nome] = [img]
    # a chama: a última linha dela na linha das brasas, 5 células centradas nas colunas 7..11 da base
    pe_i, pe_j = i0 + 6, -nh + BRASA - CHAMA_H + 1
    chamas = [desenhar_chama(q, pal) for q in range(len(fogo))]
    itens["fogueira_chama"] = {"canto_cel": [pe_i, pe_j], "w": CHAMA_W,
                               "h": CHAMA_H, "quadros": len(chamas), "ms": fogo_ms, "camada": "frente",
                               "emissivo": True}
    folhas["fogueira_chama"] = chamas
    # a luz: amostrada no centro de cada célula
    lx, ly = _px_rel_ref(fog_meta["luz_canto_rel_ref"])
    li0, lj0 = int(np.floor(lx / c)), int(np.floor(ly / c))
    lw = int(np.ceil((lx + luz[0].shape[1]) / c)) - li0
    lh = int(np.ceil((ly + luz[0].shape[0]) / c)) - lj0
    luzes = []
    for f in luz:
        out = np.zeros((lh, lw, 4), np.uint8)
        for j in range(lh):
            for i in range(lw):
                px = int((li0 + i + 0.5) * c - lx)
                py = int((lj0 + j + 0.5) * c - ly)
                if 0 <= px < f.shape[1] and 0 <= py < f.shape[0]:
                    out[j, i] = f[py, px]
        luzes.append(out)
    itens["fogueira_luz"] = {"canto_cel": [li0, lj0], "w": lw, "h": lh, "quadros": len(luzes), "ms": luz_ms,
                             "camada": "luz", "emissivo": True}
    folhas["fogueira_luz"] = luzes

    # o parapeito: tampo (atrás dela) em cima do fuste (na frente dela), no lugar do pilar da folha
    m = par_meta["parapeito-tampo"]
    px, py = _px_rel_ref(m["canto_rel_ref"])
    i0, j_tampo = int(round(px / c)), int(round(py / c))
    for nome, linhas, j0, sombra, camada in (("tampo", TAMPO, j_tampo, False, "frente"),
                                             ("pilar", PILAR, j_tampo + len(TAMPO), True, "cima")):
        cel = desenhar(linhas, pal, sombra)
        itens[f"parapeito_{nome}"] = {"canto_cel": [i0, j0], "w": int(cel.shape[1]), "h": int(cel.shape[0]),
                                      "quadros": 1, "ms": [1000], "camada": camada}
        folhas[f"parapeito_{nome}"] = [cel]
    # o pedestal termina no chão: a sombra do pilar cai na linha 0
    it = itens["parapeito_pilar"]
    assert it["canto_cel"][1] + it["h"] - 1 == 0, it

    # uma PNG: cada item numa linha, os quadros lado a lado
    larg = max(it["w"] * it["quadros"] for it in itens.values())
    alt = sum(it["h"] for it in itens.values())
    png = np.zeros((alt, larg, 4), np.uint8)
    y = 0
    for nome, it in itens.items():
        for q, f in enumerate(folhas[nome]):
            png[y:y + it["h"], q * it["w"]:(q + 1) * it["w"]] = f
        it["y"] = y
        y += it["h"]
    SAIDA.mkdir(parents=True, exist_ok=True)
    Image.fromarray(png).save(SAIDA / "itens.png", optimize=True)
    meta = {"o_que_e": "itens do cenário da Condessa na grade da arte (1 px = 1 célula); canto_cel = canto "
                       "do item em células relativo ao ponto dela (x do ponto arredondado à célula, chão = "
                       "linha 0)",
            "imagem": "itens.png", "cel_src": CEL_SRC, "itens": itens,
            "paleta": {k: np.asarray(v).tolist() for k, v in pal.items()},
            "feito_por": "hud/tools/condessa_cenario_estilo.py"}
    (SAIDA / "itens.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for nome, it in itens.items():
        print(f"{nome:16s} {it['w']}×{it['h']} células × {it['quadros']}  canto {it['canto_cel']}  "
              f"{it['camada']}")
    print("paleta:", {k: np.asarray(v).tolist() for k, v in pal.items()})


if __name__ == "__main__":
    main()

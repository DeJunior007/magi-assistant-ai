"""Um cenário INTEIRO sintético (SDD ``santuario-cenario-inteiro``), só para testes e prévias: um loft
inventado de dois andares, em cinza azulado listrado, com janelas para um céu chapado.

    .venv/bin/python hud/tools/santuario_inteiro_sintetico.py PASTA

Grava ``PASTA/{fundo,cenario}/*.png`` e ``PASTA/tema.toml`` no formato de entrada da T1
(``santuario_pecas_tema.py``): o céu, a ``estrutura`` (vira a ``estrutura-inteira``), o ``por-cima-cima`` (o
guarda-corpo do jirau, recortado da estrutura) e o ``tema.toml`` com o ``[cenario]`` e a ``[geometria]``.
Não é arte e não vai para o HUD. Os números são inventados, mas casam com o desenho: o térreo com os pés em
``PISO_BAIXO``, o jirau em ``PISO_CIMA``, as janelas onde o céu aparece.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))

from wired import geometria_tema as gt  # noqa: E402
from wired import santuario_pecas as pc  # noqa: E402

NOME = "inteiro-sintetico"
W, H = pc.TELA
PISO_BAIXO, PISO_CIMA = 990, 560
#: (x0, y0, x1, y1) px QHD: as janelas (o céu aparece) e a laje do jirau
JANELAS = ((880, 160, 1800, 470), (880, 630, 1840, 960))
LAJE = (780, PISO_CIMA - 8, 1800, PISO_CIMA + 44)
#: o guarda-corpo do jirau: na frente de quem está lá em cima (o ``por-cima`` do piso ``cima``)
POR_CIMA = (780, 470, 1020, 134)   # x, y, w, h
LAREIRA = (1640, 860, 120, 130)   # x, y, w, h: o lugar do chá e da noite (só um bloco escuro)
#: (I7) a lareira como elemento (acende com a noite), a luz dela e uma lâmpada solta no jirau
ELEMENTO = {"nome": "lareira", "plano": "atras", "folha": "elementos/lareira.png", "caixa": list(LAREIRA),
            "quando": "noite"}
LUZES = ({"nome": "lareira", "x": 1700, "y": 900, "raio": 160, "cor": "#ffb060", "elemento": "lareira"},
         {"nome": "spot", "x": 1300, "y": 600, "raio": 120, "cor": "#9fe8ff"})
#: as tags da folha: apagada 0, acender 1–4, acesa 5–12 (laço), apagar 13–15
TAGS = (("apagada", 0, 0), ("acender", 1, 4), ("acesa", 5, 12), ("apagar", 13, 15))

GEOMETRIA = {
    "pisos": {"baixo": PISO_BAIXO, "cima": PISO_CIMA},
    "limites": {"baixo": [900, 1830], "cima": [880, 1760]},
    "troca": "teletransporte",
    "borda_pets_x": 690,
    "pontos": {"casa": [1450, "baixo"], "lareira": [1600, "baixo"], "varanda": [1300, "cima"]},
    "rotinas": {"cha": "lareira", "noite": "lareira", "onigiri": "casa", "pc": "", "parapeito": "",
                "petala": ""},
    "ocupados": {"lareira": [1640, 1760, ["baixo"]]},
    "sobreposicoes_ok": [["lareira", "ela", "lareira"]],
    "pets": {"gata": {"casa": [1570, "baixo"], "lareira": [1480, "baixo"], "varanda": [1450, "cima"]}},
}


def _ceu() -> np.ndarray:
    ys, xs = np.mgrid[:H, :W]
    t = np.clip(ys / 1000, 0, 1)[..., None]
    img = np.array((24, 18, 58)) * (1 - t) + np.array((120, 50, 110)) * t
    predio = ys > 520 + 160 * ((xs // 90 * 53) % 7) / 7
    img[predio] *= 0.45
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = img.astype(np.uint8)
    out[..., 3] = 255
    return out


def _estrutura() -> np.ndarray:
    ys, xs = np.mgrid[:H, :W]
    lum = 70 + 30 * (((xs + ys) // 36) % 6 == 0)
    out = np.zeros((H, W, 4), np.uint8)
    out[..., 0] = lum * 0.78
    out[..., 1] = lum * 0.86
    out[..., 2] = lum
    out[..., 3] = 255
    for x0, y0, x1, y1 in JANELAS:
        out[y0:y1, x0:x1] = 0
    x0, y0, x1, y1 = LAJE
    out[y0:y1, x0:x1, :3] = (52, 56, 70)
    out[y0:y1, x0:x1, 3] = 255
    x, y, w, h = POR_CIMA            # o guarda-corpo: vidro escuro com a moldura clara (opaco: 0/255)
    out[y:y + h - 52, x:x + w, :3] = (70, 110, 130)
    out[y:y + 6, x:x + w, :3] = (180, 200, 210)
    out[y:y + h - 52, x:x + w, 3] = 255
    x, y, w, h = LAREIRA
    out[y:y + h, x:x + w, :3] = (40, 30, 30)
    out[y:y + h, x:x + w, 3] = 255
    return out


def folha_lareira() -> tuple[np.ndarray, dict]:
    """A folha da lareira (16 quadros na horizontal, 120×130) e o json no formato do Aseprite: um bloco escuro
    com uma chama de blocos que cresce no acender, tremula acesa e encolhe no apagar."""
    w, h = LAREIRA[2:]
    n = 16
    img = np.zeros((h, w * n, 4), np.uint8)
    altura = [0, 10, 25, 40, 55] + [55 + (i % 3) * 6 for i in range(8)] + [40, 20, 6]
    for i in range(n):
        q = img[:, i * w:(i + 1) * w]
        q[...] = (40, 30, 30, 255)
        a = altura[i]
        if a:
            q[h - 20 - a:h - 20, 40:80, :3] = (255, 150 + (i % 3) * 20, 40)
    meta = {"image": "lareira.png", "size": {"w": w * n, "h": h},
            "frameTags": [{"name": t, "from": a, "to": b, "direction": "forward"} for t, a, b in TAGS]}
    frames = [{"frame": {"x": i * w, "y": 0, "w": w, "h": h}, "duration": 90} for i in range(n)]
    return img, {"frames": frames, "meta": meta}


def tema_toml(nome: str = NOME, fundo: str | None = None) -> str:
    """O ``tema.toml`` do destino (as tabelas que a T1 guarda), em TOML simples."""
    x, y, w, h = POR_CIMA

    def v(x):
        return json.dumps(x, ensure_ascii=False) if not isinstance(x, dict) else (
            "{" + ", ".join(f"{k} = {v(i)}" for k, i in x.items()) + "}")

    linhas = [f'nome = "{nome}"', 'herda = "base"', 'descricao = "SINTÉTICO, só para testes"', "",
              "[cenario]", "inteiro = true", f'fundo = "{fundo or nome}"', "",
              "[cenario.por_cima]", f'cima = {{ arquivo = "por-cima-cima.png", x = {x}, y = {y} }}', "",
              "[[cenario.elemento]]", *(f"{k} = {v(i)}" for k, i in ELEMENTO.items()), ""]
    for luz in LUZES:
        linhas += ["[[cenario.luz]]", *(f"{k} = {v(i)}" for k, i in luz.items()), ""]
    linhas += ["[geometria]"]
    simples = {k: i for k, i in GEOMETRIA.items() if not isinstance(i, dict)}
    linhas += [f"{k} = {v(i)}" for k, i in simples.items()]
    for k, i in GEOMETRIA.items():
        if isinstance(i, dict) and k != "pets":
            linhas += ["", f"[geometria.{k}]"] + [f'{n} = {v(c)}' for n, c in i.items()]
    for pet, tab in GEOMETRIA["pets"].items():
        linhas += ["", f"[geometria.pets.{pet}]"] + [f"{n} = {v(c)}" for n, c in tab.items()]
    return "\n".join(linhas) + "\n"


def gravar(pasta: Path, nome: str = NOME) -> Path:
    """A arte no formato de entrada da T1 e o ``tema.toml`` com as tabelas, em ``pasta``."""
    (pasta / "fundo").mkdir(parents=True, exist_ok=True)
    (pasta / "cenario").mkdir(parents=True, exist_ok=True)
    Image.fromarray(_ceu()).save(pasta / "fundo" / "ceu.png")
    est = _estrutura()
    Image.fromarray(est).save(pasta / "cenario" / "estrutura.png")
    x, y, w, h = POR_CIMA
    Image.fromarray(est[y:y + h, x:x + w]).save(pasta / "cenario" / "por-cima-cima.png")
    (pasta / "cenario" / "elementos").mkdir(exist_ok=True)
    img, js = folha_lareira()
    Image.fromarray(img).save(pasta / "cenario" / "elementos" / "lareira.png")
    (pasta / "cenario" / "elementos" / "lareira.json").write_text(json.dumps(js), encoding="utf-8")
    (pasta / "tema.toml").write_text(tema_toml(nome), encoding="utf-8")
    return pasta


def instalar_a_mao(raiz: Path, nome: str = NOME, fundo: str | None = None) -> Path:
    """O tema já no formato do destino (``raiz/nome``), com o ``conferencia.json`` escrito aqui, sem a T1
    (os testes da montagem; ``instalar`` passa pela T1). Devolve a pasta."""
    import tempfile
    import tomllib

    pasta = raiz / nome
    pasta.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        g = gravar(Path(tmp), nome)
        (pasta / "elementos").mkdir(exist_ok=True)
        for de, para in (("fundo/ceu.png", "ceu.png"), ("cenario/estrutura.png", "estrutura-inteira.png"),
                         ("cenario/por-cima-cima.png", "por-cima-cima.png"),
                         ("cenario/elementos/lareira.png", "elementos/lareira.png"),
                         ("cenario/elementos/lareira.json", "elementos/lareira.json")):
            (pasta / para).write_bytes((g / de).read_bytes())
    (pasta / "tema.toml").write_text(tema_toml(nome, fundo), encoding="utf-8")
    bruto = tomllib.loads((pasta / "tema.toml").read_text(encoding="utf-8"))
    x, y, w, h = POR_CIMA
    conf = {
        "tema": nome,
        "pecas": {p: {"resultado": "ok", "sha256": pc._sha256(pasta / f"{p}.png"), "caixa": [0, 0, W, H]}
                  for p in (pc.CEU, pc.ESTRUTURA)},
        "cenario": {"resultado": "ok", "geometria": gt.hash_normalizado(bruto["geometria"], ()),
                    "por_cima": {"cima": {"sha256": pc._sha256(pasta / "por-cima-cima.png"),
                                          "caixa": [x, y, w, h]}},
                    "elementos": {"lareira": {"sha256": pc._sha256(pasta / "elementos" / "lareira.png")}}},
    }
    (pasta / "conferencia.json").write_text(json.dumps(conf, indent=1) + "\n", encoding="utf-8")
    return pasta


def instalar(raiz: Path, nome: str = NOME, previa: Path | None = None) -> int:
    """Pela T1 de verdade (``santuario_pecas_tema``): grava a origem num temporário e instala em
    ``raiz/nome``.
    Devolve o código de saída da T1."""
    import tempfile

    sys.path.insert(0, str(RAIZ / "hud" / "tools"))
    import santuario_pecas_tema as t1

    with tempfile.TemporaryDirectory() as tmp:
        gravar(Path(tmp), nome)
        extra = ["--previa", str(previa)] if previa is not None else []
        return t1.main([tmp, "--nome", nome, "--destino", str(raiz), "--instalar", *extra])


if __name__ == "__main__":
    print(gravar(Path(sys.argv[1])))

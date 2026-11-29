"""Âncora da cabeça em cada quadro das folhas da Condessa (acessórios, K1 do SDD condessa-acessorios).

Uso::

    .venv/bin/python hud/tools/condessa_ancora.py            # grava hud/images/condessa/condessa-ancora.json
    .venv/bin/python hud/tools/condessa_ancora.py --previa   # + folha de contato em scratch/condessa-acessorios/k1/

Para cada quadro da folha oficial (``condessa-sheet.json``) e dos temas (``comer``, ``costas2``,
``escada``, ``expr2``, ``fogueira``, ``terreno``) grava ``vista``, ``cabeca`` (alto da cabeça, de onde a
franja nasce), ``pescoco`` (meio da base do pescoço), ``inclina`` (passos de 15°, só ``deitada``) e
``frente_da_cabeca`` — ou ``null`` quando a cabeça não está lá para um acessório (transição, rosto
escondido, pose torta).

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
  erro do método, impresso no fim e gravado em ``meta.erro_px``.
- Resíduo acima do limite → ``null`` (``motivo``). A ``vista`` vem do molde, ajustada pela tag (cabeça
  virada numa pose sentada é ``sentada``).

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
}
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
    Molde("deitada", "fogueira", 100, "deitada", (21, 165, 120, 240), (67, 166), (86, 205), -75),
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
            a.update(vista=rot["cabeca"], cabeca=certo, pescoco=[mo.pescoco[0], mo.pescoco[1] + dy],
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


def gerar() -> dict:
    folhas = {"main": ler_folha("condessa-sheet.json")}
    for nome, rel in TEMAS.items():
        folhas[nome] = ler_folha(rel)
    moldes = preparar_moldes(folhas)
    roteiro = json.loads((PASTA / "condessa-cabeca.json").read_text())["quadros"]
    principal, erros = ancoras_da_folha("main", "condessa-sheet.json", folhas, moldes, roteiro)
    temas = {}
    for nome, rel in TEMAS.items():
        qs, _ = ancoras_da_folha(nome, rel, folhas, moldes, None)
        temas[nome] = {"folha": rel, "total": len(qs), "quadros": [_limpo(a) for a in qs]}
    erros = np.array(erros)
    meta = {"erro_px": {"quadros": int(len(erros)), "medio": round(float(erros.mean()), 3),
                        "max": int(erros.max()), "acima_de_1": int((erros > 1).sum())},
            "limite_residuo": LIMITE,
            "moldes": {m.nome: {"folha": m.folha, "quadro": m.quadro, "vista": m.vista, "caixa": list(m.caixa),
                                "cabeca": list(m.cabeca), "pescoco": list(m.pescoco), "inclina": m.inclina}
                       for m in (MOLDES_EFETIVOS.get(m.nome, m) for m in MOLDES)}}
    return {"folha": "condessa-sheet.json", "total": len(principal),
            "explicacao": "quadros[i] = âncora do quadro i (px do quadro): cabeca = alto da cabeça (de onde a "
                          "franja nasce), pescoco = meio da base do pescoço, inclina em graus (passos de 15°, "
                          "+ = horário); vista null = sem acessório neste quadro (motivo). fonte 'roteiro' = "
                          "molde + dy da condessa-cabeca.json; 'medida' = casamento do molde nos pixels; "
                          "'estimada' = topo do cabelo (escada de costas). "
                          "Gerado por hud/tools/condessa_ancora.py.",
            "quadros": [_limpo(a) for a in principal], "temas": temas, "meta": meta}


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
    args = ap.parse_args()
    if args.so_previa:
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
        }
        for nome, idx in tiras.items():
            print(previa(dados, {nome: idx}, PREVIA / f"contato-{nome}.png"))


if __name__ == "__main__":
    main()

"""O andar da IA da Condessa (g8: 18 quadros do vídeo a 15 fps; antes o g7) como a folha ``andar3/``.

Uso (``--perfil`` padrão: ``g8``; a pasta é ``FONTE`` / a do perfil: ``.../g8/quadros-g8``)::

    .venv/bin/python hud/tools/condessa_andar3.py [--perfil g8|g7] [--origem PASTA]
    .venv/bin/python hud/tools/condessa_ancora.py --so-tema andar3
    .venv/bin/python hud/tools/condessa_frente.py

Os quadros de origem (``ciclo-0.png`` … ``ciclo-<N-1>.png`` + o json do perfil) já vêm alinhados, recortados e
na paleta do 387 (``PERFIS``):

- **g8** (aprovado pelo Pedro em 2026-12-08, o caminho A): os próprios quadros do vídeo de IA dela andando
  (``montar_g8.py`` de lá: o trecho 21→49 a 15 fps, escala ½, paleta do g7, a sola na linha 255, sem nada
  pintado). O avanço é o pé de apoio medido no vídeo (``medida-pe.json`` → ``avanco_px_por_quadro_15fps``,
  ~7,5 px): ``_avanco`` o reparte em px inteiros (8, 7, 8, 7…) com um acumulador, na fase que menos escorrega
  contra o Δx da sola de cada troca;
- **g7** (o anterior): os 8 do g5-b e os 8 intermediários da IA (``montar_g7.py``), 6 px por quadro
  (``g7.json`` → ``avanco_constante_px``).

Aqui nada é reamostrado nem pintado: cada quadro é copiado pixel a pixel para uma tira ``andar3-sheet.png``
(canvas 158×260, o mesmo da folha oficial) e o ``andar3-sheet.json`` sai no formato json-array do Aseprite,
com:

- a tag ``andar`` (N quadros, ``MS`` ms cada), começando na **passagem** (``entrada`` do perfil: as botas
  juntas embaixo do corpo, a pose mais perto do em pé): é por ela que o andar entra e sai;
- ``frames[i].ref`` = o ponto de encaixe: o x da folha oficial (79) e a linha logo abaixo da sola dos
  quadros (``CHAO`` + 1: a sola deles fica 1 px abaixo da do idle);
- ``meta.magi.avanco``: px do sprite que o corpo anda em cada quadro de ``comecar``, ``andar`` e ``parar``,
  lido pelo ``condessa_ator`` no lugar de ``PASSO_ANDAR``/``PESOS``;
- ``meta.magi.emenda``: como o ``condessa_ator`` monta o ``comecar`` e o ``parar`` (os da folha oficial, só
  os quadros de pés parados, mais um dissolve pontilhado de ``ponte`` quadros até a passagem e dela de
  volta);
- ``meta.magi.boca``: onde vai a boca da fala em cada quadro (``boca_virada``): a cabeça (``virada``: o
  rosto 3/4 da IA é o da ``idle-virada``) e o (dx, dy) do rosto do quadro contra o do ``idle-virada`` 1, que o
  ``condessa_ator`` soma à posição das bocas da ``condessa-bocas.json`` (a cabeça do g8 sobe e desce ~8 px);
- ``meta.magi.origem``: o perfil, os nomes e o SHA-256 dos quadros de origem.

Só cor (como as RC1 do ``condessa_temas``): o rosa claro da íris (``f29aa8``, a semente do olho no
``visual_recolor``) que a IA pôs no selo do brinco vira o vermelho do brinco (``b43c53``, a rampa ``rubi``);
sem isso a caixa do olho cai no brinco e o olho do Witcher fica rosa nesses quadros (``SELO``). E o olho
(``olho_oficial``), tom a tom e só no retângulo da íris (no g8 ele já vem aplicado: refazer não muda nada).

Não mexe na origem (só leitura).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "hud" / "images" / "condessa" / "andar3"
FONTE = Path.home() / "Documentos" / "condessa-pet" / "pixel-art" / "fonte" / "sandevistan-andar"
W, H = 158, 260               # o canvas da folha oficial
MS = 67                       # 15 fps
CHAO = 255                    # a linha da sola nos quadros de origem (``montar_g5.CHAO``); o idle pisa em 254
REF = (79, CHAO + 1)          # x: o da folha oficial (o tronco da IA está no x do idle-virada)


@dataclass(frozen=True)
class Perfil:
    """Uma geração do andar da IA: a pasta (relativa a ``FONTE``), o json dela, quantos quadros, a passagem
    (``entrada``) e de onde sai o avanço."""

    pasta: str
    json: str
    n: int
    entrada: int
    medida: str | None = None       # o json do pé de apoio (g8); sem ele, ``avanco_constante_px`` do json
    ponte: tuple[int, ...] = (2, 3, 5)  # o avanço nos quadros do dissolve (subindo até o do andar)


PERFIS = {
    # ciclo-3 = o meio do 1→2 do g5-b: a passagem (botas juntas, x 69/84)
    "g7": Perfil("quadros-g7", "g7.json", 16, 3),
    # ciclo-3 = o v26 do vídeo: a passagem (a caixa das botas mais estreita fora do giro, 38 px), a mais
    # parecida com o 388/398 oficiais (onde o dissolve emenda); fora dos de tronco girado (0, 1, 13–17).
    # A rampa do dissolve é a do g7 × 1,25 (7,5 px por quadro no andar, contra 6)
    "g8": Perfil("g8/quadros-g8", "g8.json", 18, 3, "medida-pe.json", (3, 4, 6)),
}
PERFIL = "g8"
#: o comecar e o parar: os quadros [de, até) das tags oficiais que ficam (de pés parados: o 389, o passo
#: antigo, sai) e o dissolve até a passagem (``ponte`` quadros de ``ponte_ms``), com o avanço subindo/descendo
COMECAR, PARAR = (0, 6), (0, 9)
PONTE, PONTE_MS = 3, MS
#: (de, para, x mínimo): a íris fica em x 60–70 (a virada olha para a esquerda); o brinco, em x 84–95
SELO = ((0xF2, 0x9A, 0xA8), (0xB4, 0x3C, 0x53), 80)


def _h(s: str) -> tuple[int, int, int]:
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


#: o olho da IA nas cores do olho oficial (Pedro, 2026-12-08: "corrigir o olho antes"), tom a tom e só
#: dentro do retângulo da íris: o cinza escuro do brilho (ou, sem ele, o tom mais escuro do branco do brilho,
#: ``ab9488``) → o azul-marinho do brilho oficial (``2a2e70``, semente do olho no ``visual_recolor``), o vinho
#: escuro de cima → o da íris oficial, os vermelhos → ``b43c53`` e o tom mais claro da íris (o magenta
#: ``c02d81``, tom de cabelo, ou o rosa ``d2566f`` quando não há magenta) → a luz de baixo (``f29aa8``, a
#: outra semente e a âncora do olho D da Rebecca)
OLHO_ZONA = (45, 90, 70, 100)                                 # x0, x1, y0, y1 em que o olho pode estar
OLHO_BRANCO = tuple(_h(c) for c in ("e8e8cc", "fbf7ee", "dce3ec", "d3c4bd"))
OLHO_VERMELHO = tuple(_h(c) for c in ("b43c53", "b3262e", "a23e30", "c02d81", "d2566f"))
OLHO_CILIO = tuple(_h(c) for c in ("140e1b", "0f0106", "1c1923", "1d0006", "26000b"))
OLHO_ACIMA = 8                                                # linhas, no máximo, da íris acima do vermelho
OLHO_TROCA = {**{_h(c): _h("2a2e70") for c in ("483c3f", "65575f", "747174", "ab9488")},
              _h("460f21"): _h("3d0116"), _h("b3262e"): _h("b43c53"), _h("a23e30"): _h("b43c53")}
OLHO_LUZ = (_h("c02d81"), _h("d2566f"))                         # o mais claro presente vira ``f29aa8``
#: o cílio logo acima da íris (``CILIO_LINHAS`` linhas, a íris ± 1 px): os escuros da IA (tons de cabelo,
#: que o recolor pintava de cabelo) → o do cílio oficial (``140e1b``, que o olho D procura em cima da íris)
CILIO_LINHAS = 2
CILIO_TROCA = {c: _h("140e1b") for c in OLHO_CILIO}


def _cores(q: np.ndarray, cores) -> np.ndarray:
    m = np.zeros(q.shape[:2], bool)
    for c in cores:
        m |= (q[..., :3] == c).all(-1)
    return m & (q[..., 3] > 0)


def olho_oficial(q: np.ndarray) -> tuple[int, int, int, int] | None:
    """Troca as cores do olho da IA pelas do olho oficial (``OLHO_TROCA``/``OLHO_LUZ``), só no retângulo da
    íris: o maior pedaço de vermelho da íris encostado (a até 2 px) no branco do olho, em x, e da linha logo
    abaixo do cílio até o fim dele, em y. Devolve o retângulo (x0, y0, x1, y1), ou ``None`` se não achou o
    olho."""
    from scipy import ndimage as nd

    x0, x1, y0, y1 = OLHO_ZONA
    zona = np.zeros(q.shape[:2], bool)
    zona[y0:y1, x0:x1] = True
    verm = _cores(q, OLHO_VERMELHO) & zona
    perto = nd.binary_dilation(_cores(q, OLHO_BRANCO) & zona, iterations=2)
    lab, n = nd.label(verm, np.ones((3, 3)))
    pedacos = [k for k in range(1, n + 1) if (perto & (lab == k)).any()]
    if not pedacos:
        return None
    k = max(pedacos, key=lambda k: int((lab == k).sum()))
    ys, xs = np.nonzero(lab == k)
    rx0, rx1, ry1 = int(xs.min()), int(xs.max()) + 1, int(ys.max()) + 1
    cilio = _cores(q, OLHO_CILIO)
    ry0 = int(ys.min())
    while ry0 > max(y0, int(ys.min()) - OLHO_ACIMA) and cilio[ry0 - 1, rx0:rx1].sum() * 2 < rx1 - rx0:
        ry0 -= 1
    r = q[ry0:ry1, rx0:rx1]
    luz = next((c for c in OLHO_LUZ if _cores(r, (c,)).any()), None)
    troca = {**OLHO_TROCA, **({luz: _h("f29aa8")} if luz else {})}
    novo = r.copy()
    for de, para in troca.items():
        novo[_cores(r, (de,)), :3] = para
    q[ry0:ry1, rx0:rx1] = novo
    cy0, cx0, cx1 = max(0, ry0 - CILIO_LINHAS), max(0, rx0 - 1), rx1 + 1
    c = q[cy0:ry0, cx0:cx1]
    c[_cores(c, tuple(CILIO_TROCA)), :3] = _h("140e1b")
    return rx0, ry0, rx1, ry1


#: a boca da fala (Pedro, 2026-12-08: "a boca andando"): o rosto de cada quadro casado com o do quadro
#: ``BOCA_REF`` da folha oficial (o ``idle-virada`` 1, com ``dy`` 0 na ``condessa-cabeca.json``) pela pele
#: (``BOCA_PELE`` ± ``BOCA_TOL`` na soma RGB), na caixa ``BOCA_CAIXA`` (o rosto, do olho ao queixo), com o
#: deslocamento em ``BOCA_DX`` × ``BOCA_DY``: o (dx, dy) que menos difere. A boca fechada da IA cai a ≤ 1 px
#: da oficial depois dele (medido nos 18 quadros), e a cabeça do g8 sobe e desce ~8 px no ciclo
OFICIAL = RAIZ / "hud" / "images" / "condessa" / "condessa-sheet.json"
BOCA_REF, BOCA_CABECA = 27, "virada"
BOCA_PELE, BOCA_TOL = _h("c89c76"), 60
BOCA_CAIXA = (36, 80, 60, 110)                                # x0, x1, y0, y1
BOCA_DX, BOCA_DY = range(-5, 6), range(-3, 14)


def _pele(q: np.ndarray) -> np.ndarray:
    return (np.abs(q[..., :3].astype(int) - BOCA_PELE).sum(-1) < BOCA_TOL) & (q[..., 3] > 0)


def boca_virada(q: np.ndarray, ref: np.ndarray) -> tuple[int, int, float]:
    """(dx, dy, diferença) do rosto do quadro ``q`` contra o do ``ref`` (o ``idle-virada`` 1): a fração dos
    pixels da caixa em que a pele de um não é a do outro, no deslocamento que menos difere (o menor |d| no
    empate)."""
    x0, x1, y0, y1 = BOCA_CAIXA
    alvo, pele = _pele(ref)[y0:y1, x0:x1], _pele(q)
    return min(((dx, dy, float((pele[y0 + dy:y1 + dy, x0 + dx:x1 + dx] != alvo).mean()))
                for dy in BOCA_DY for dx in BOCA_DX), key=lambda t: (round(t[2], 9), abs(t[0]) + abs(t[1])))


def _quadro_oficial(i: int) -> np.ndarray:
    d = json.loads(OFICIAL.read_text(encoding="utf-8"))
    fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
    r = fr[i]["frame"]
    img = Image.open(OFICIAL.parent / d["meta"]["image"]).convert("RGBA")
    return np.asarray(img.crop((r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])))


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _avanco(media: float, n: int, dx: list[float] | None = None) -> list[int]:
    """``media`` px por quadro em px inteiros para os ``n`` quadros do ciclo: um acumulador (o total do ciclo
    arredondado, repartido sem resto: 8, 7, 8, 7… para 7,5) na rotação que menos difere do ``dx`` (o Δx da
    sola que chega em cada quadro, na ordem da tag), se dado."""
    total = round(media * n)
    base = [int((j + 1) * total / n + 0.5) - int(j * total / n + 0.5) for j in range(n)]
    if not dx:
        return base
    rot = [base[r:] + base[:r] for r in range(n)]
    return min(rot, key=lambda a: sum(abs(v - d) for v, d in zip(a, dx, strict=True)))


def gerar(origem: Path | None = None, destino: Path = DESTINO, perfil: str = PERFIL) -> dict:
    pf = PERFIS[perfil]
    origem = FONTE / pf.pasta if origem is None else origem
    N = pf.n  # noqa: N806 - o N da folha
    ger = json.loads((origem / pf.json).read_text(encoding="utf-8"))
    ordem = [(pf.entrada + j) % N for j in range(N)]
    nomes = [f"ciclo-{j}.png" for j in ordem]
    extras = [pf.json]
    if pf.medida:
        med = json.loads((origem / pf.medida).read_text(encoding="utf-8"))
        troca = {int(t["troca"].split("->")[1]): float(t["dx_sola"]) for t in med["sprites"]}
        passos = _avanco(float(med["resumo"]["avanco_px_por_quadro_15fps"]), N, [troca[j] for j in ordem])
        extras.append(pf.medida)
    else:
        passos = [int(ger["resumo"]["avanco_constante_px"])] * N
    if len(list(origem.glob("ciclo-*.png"))) != N:
        raise ValueError(f"{origem}: esperados {N} quadros ciclo-*.png")
    tira = np.zeros((H, W * N, 4), np.uint8)
    ref_boca, bocas = _quadro_oficial(BOCA_REF), []
    for i, nome in enumerate(nomes):
        q = np.asarray(Image.open(origem / nome).convert("RGBA"))
        if q.shape != (H, W, 4):
            raise ValueError(f"{nome}: {q.shape[1]}×{q.shape[0]}, esperado {W}×{H}")
        q = q.copy()
        q[q[..., 3] == 0] = 0
        de, para, x0 = SELO
        selo = (q[..., :3] == de).all(-1)
        selo[:, :x0] = False
        q[selo, :3] = para
        if olho_oficial(q) is None:
            raise ValueError(f"{nome}: o olho não foi achado")
        if not ((q[..., 3] == 0) | (q[..., 3] == 255)).all():
            raise ValueError(f"{nome}: alfa parcial (o ator cola pixel inteiro)")
        tira[:, i * W:(i + 1) * W] = q
        dx, dy, _dif = boca_virada(q, ref_boca)
        bocas.append({"cabeca": BOCA_CABECA, "dx": dx, "dy": dy})
    destino.mkdir(parents=True, exist_ok=True)
    png = destino / "andar3-sheet.png"
    Image.fromarray(tira).save(png, optimize=True)
    n_c, n_p = COMECAR[1] - COMECAR[0], PARAR[1] - PARAR[0]
    dados = {
        "frames": [{"filename": f"andar3 {i}", "frame": {"x": i * W, "y": 0, "w": W, "h": H},
                    "duration": MS, "ref": list(REF)} for i in range(N)],
        "meta": {
            "app": "hud/tools/condessa_andar3.py", "image": png.name, "format": "RGBA8888",
            "size": {"w": W * N, "h": H}, "scale": "1",
            "frameTags": [{"name": "andar", "from": 0, "to": N - 1, "direction": "forward"}],
            "magi": {
                "avanco": {"comecar": [0] * n_c + list(pf.ponte), "andar": passos,
                           "parar": list(reversed(pf.ponte)) + [0] * n_p},
                "emenda": {"comecar": list(COMECAR), "parar": list(PARAR), "ponte": PONTE,
                           "ponte_ms": PONTE_MS},
                "boca": bocas,
                "origem": {"perfil": perfil,
                           "pasta": f"condessa-pet/pixel-art/fonte/sandevistan-andar/{pf.pasta}",
                           "quadros": nomes, "sha256": {n: _sha(origem / n) for n in [*nomes, *extras]}},
            },
        },
    }
    (destino / "andar3-sheet.json").write_text(json.dumps(dados, indent=1, ensure_ascii=False) + "\n",
                                               encoding="utf-8")
    return dados


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--perfil", choices=list(PERFIS), default=PERFIL)
    ap.add_argument("--origem", type=Path, help="a pasta dos quadros (padrão: a do perfil)")
    a = ap.parse_args()
    d = gerar(a.origem.expanduser() if a.origem else None, perfil=a.perfil)
    av = d["meta"]["magi"]["avanco"]["andar"]
    print(f"{DESTINO.relative_to(RAIZ)}: {a.perfil}, {len(d['frames'])} quadros, avanço {av} px/quadro "
          f"({sum(av)} px/ciclo), ref {REF}")


if __name__ == "__main__":
    main()

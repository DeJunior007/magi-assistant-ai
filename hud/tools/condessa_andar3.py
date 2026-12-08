"""O andar g7 da Condessa (16 quadros a 15 fps, pernas e braços da IA) como a folha ``andar3/``.

Uso (``--origem`` padrão: ``~/Documentos/condessa-pet/pixel-art/fonte/sandevistan-andar/quadros-g7``)::

    .venv/bin/python hud/tools/condessa_andar3.py [--origem PASTA]
    .venv/bin/python hud/tools/condessa_ancora.py --so-tema andar3
    .venv/bin/python hud/tools/condessa_frente.py

Os quadros de origem (``ciclo-0.png`` … ``ciclo-15.png`` + ``g7.json``) já vêm alinhados, recortados e na
paleta do 387 (``montar_g7.py`` de lá: os 8 do g5-b e os 8 intermediários da IA, registrados pela pelve).
Aqui nada é reamostrado nem pintado: cada quadro é copiado pixel a pixel para uma tira ``andar3-sheet.png``
(canvas 158×260, o mesmo da folha oficial) e o ``andar3-sheet.json`` sai no formato json-array do Aseprite,
com:

- a tag ``andar`` (16 quadros, ``MS`` ms cada), começando na **passagem** (``ENTRADA``: as botas juntas
  embaixo do corpo, a pose mais perto do em pé): é por ela que o andar entra e sai;
- ``frames[i].ref`` = o ponto de encaixe: o x da folha oficial (79) e a linha logo abaixo da sola dos
  quadros g7 (``CHAO`` + 1: a sola deles fica 1 px abaixo da do idle);
- ``meta.magi.avanco``: px do sprite que o corpo anda em cada quadro de ``comecar``, ``andar`` e ``parar``
  (o pé preso medido no g7: ``g7.json`` → ``avanco_constante_px``), lido pelo ``condessa_ator`` no lugar
  de ``PASSO_ANDAR``/``PESOS``;
- ``meta.magi.emenda``: como o ``condessa_ator`` monta o ``comecar`` e o ``parar`` (os da folha oficial, só
  os quadros de pés parados, mais um dissolve pontilhado de ``ponte`` quadros até a passagem e dela de
  volta);
- ``meta.magi.origem``: os nomes e o SHA-256 dos quadros de origem.

Só cor (como as RC1 do ``condessa_temas``): o rosa claro da íris (``f29aa8``, a semente do olho no
``visual_recolor``) que a IA pôs no selo do brinco vira o vermelho do brinco (``b43c53``, a rampa ``rubi``);
sem isso a caixa do olho cai no brinco e o olho do Witcher fica rosa nesses quadros (``SELO``).

Não mexe na origem (só leitura).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "hud" / "images" / "condessa" / "andar3"
ORIGEM = (Path.home() / "Documentos" / "condessa-pet" / "pixel-art" / "fonte" / "sandevistan-andar"
          / "quadros-g7")
W, H = 158, 260               # o canvas da folha oficial
N = 16
MS = 67                       # 15 fps
ENTRADA = 3                   # ciclo-3 = o meio do 1→2 do g5-b: a passagem (botas juntas, x 69/84)
CHAO = 255                    # a linha da sola nos quadros g7 (``montar_g5.CHAO``); o idle pisa em 254
REF = (79, CHAO + 1)          # x: o da folha oficial (o tronco do g7 está no x do idle-virada)
#: o comecar e o parar: os quadros [de, até) das tags oficiais que ficam (de pés parados: o 389, o passo
#: antigo, sai) e o dissolve até a passagem (``ponte`` quadros de ``ponte_ms``), com o avanço subindo/descendo
COMECAR, PARAR = (0, 6), (0, 9)
PONTE, PONTE_MS = 3, MS
AVANCO_PONTE = (2, 3, 5)
#: (de, para, x mínimo): a íris fica em x 60–70 (a virada olha para a esquerda); o brinco, em x 84–95
SELO = ((0xF2, 0x9A, 0xA8), (0xB4, 0x3C, 0x53), 80)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def gerar(origem: Path, destino: Path = DESTINO) -> dict:
    g7 = json.loads((origem / "g7.json").read_text(encoding="utf-8"))
    passo = int(g7["resumo"]["avanco_constante_px"])
    ordem = [(ENTRADA + j) % N for j in range(N)]
    nomes = [f"ciclo-{j}.png" for j in ordem]
    tira = np.zeros((H, W * N, 4), np.uint8)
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
        if not ((q[..., 3] == 0) | (q[..., 3] == 255)).all():
            raise ValueError(f"{nome}: alfa parcial (o ator cola pixel inteiro)")
        tira[:, i * W:(i + 1) * W] = q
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
                "avanco": {"comecar": [0] * n_c + list(AVANCO_PONTE), "andar": [passo] * N,
                           "parar": list(reversed(AVANCO_PONTE)) + [0] * n_p},
                "emenda": {"comecar": list(COMECAR), "parar": list(PARAR), "ponte": PONTE,
                           "ponte_ms": PONTE_MS},
                "origem": {"pasta": "condessa-pet/pixel-art/fonte/sandevistan-andar/quadros-g7",
                           "quadros": nomes, "sha256": {n: _sha(origem / n) for n in [*nomes, "g7.json"]}},
            },
        },
    }
    (destino / "andar3-sheet.json").write_text(json.dumps(dados, indent=1, ensure_ascii=False) + "\n",
                                               encoding="utf-8")
    return dados


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--origem", type=Path, default=ORIGEM)
    a = ap.parse_args()
    d = gerar(a.origem.expanduser())
    av = d["meta"]["magi"]["avanco"]["andar"][0]
    print(f"{DESTINO.relative_to(RAIZ)}: {len(d['frames'])} quadros, avanço {av} px/quadro, ref {REF}")


if __name__ == "__main__":
    main()

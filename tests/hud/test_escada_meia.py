"""RC1 (Pedro, 2026-12-01): na escada a meia-calça não tem o marrom da bota acima da bota.

``condessa_temas.meia_da_escada`` corrige na importação; aqui, a folha gravada já está corrigida (aplicar
de novo não muda nada) e a função faz o que diz num quadro sintético."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("condessa_temas_t", RAIZ / "hud/tools/condessa_temas.py")
ct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ct)


def test_meia_acima_da_bota_vira_tom_de_meia():
    q = np.zeros((60, 10, 4), np.uint8)
    q[10:60, 2:8] = (*ct.BOTA_MARROM, 255)        # perna inteira com o marrom da bota
    out = ct.meia_da_escada(q)
    assert (out[10:60 - ct.BOTA_PX, 2:8, :3] == ct.MEIA_TOM).all()
    assert (out[60 - ct.BOTA_PX:, 2:8, :3] == ct.BOTA_MARROM).all()
    assert (ct.meia_da_escada(out) == out).all()


def test_folha_da_escada_ja_corrigida():
    pasta = RAIZ / "hud/images/condessa/escada"
    d = json.loads((pasta / "escada-sheet.json").read_text())
    im = np.array(Image.open(pasta / "escada-sheet.png").convert("RGBA"))
    tags = {t["name"]: (t["from"], t["to"]) for t in d["meta"]["frameTags"]}
    for t in ct.MEIA_TAGS:
        for i in range(tags[t][0], tags[t][1] + 1):
            f = d["frames"][i]["frame"]
            q = im[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]]
            assert (ct.meia_da_escada(q) == q).all(), (t, i)


def test_escalar_do_topo_tem_a_mesma_meia():
    """O 1º do chegar-topo e o último do descer-escada são desenhos do ciclo: regravar a folha não pode
    devolver a meia marrom a eles."""
    pasta = RAIZ / "hud/images/condessa/escada"
    d = json.loads((pasta / "escada-sheet.json").read_text())
    im = np.array(Image.open(pasta / "escada-sheet.png").convert("RGBA"))
    tags = {t["name"]: (t["from"], t["to"]) for t in d["meta"]["frameTags"]}
    for i in (tags["chegar-topo"][0], tags["descer-escada"][1]):
        f = d["frames"][i]["frame"]
        q = im[f["y"]:f["y"] + f["h"], f["x"]:f["x"] + f["w"]]
        assert (ct.meia_da_escada(q) == q).all(), i

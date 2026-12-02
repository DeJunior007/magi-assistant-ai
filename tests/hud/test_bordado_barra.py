"""RC1 (Pedro, 2026-12-02): o bordado da barra do vestido tem as cores do idle em todas as folhas.

``condessa_temas.linha_dourada``/``pontinhos`` corrigem na importação; aqui, as folhas gravadas já estão
corrigidas (aplicar de novo não muda nada) e as funções fazem o que dizem num quadro sintético."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("condessa_temas_b", RAIZ / "hud/tools/condessa_temas.py")
ct = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ct)

TECIDO = ct._h("d3c4bd")
SALMAO = ct._h("c9927a")


def _saia() -> np.ndarray:
    q = np.zeros((50, 40, 4), np.uint8)
    q[5:45, 5:35] = (*TECIDO, 255)
    return q


def test_linha_salmao_vira_dourada_e_o_debrum_fica():
    q = _saia()
    q[36, 5:35, :3] = SALMAO          # a linha do bordado
    q[41:43, 5:35, :3] = SALMAO       # o debrum, mais embaixo
    out = ct.linha_dourada(q)
    assert (out[36, 6:34, :3] == ct.BORDADO_LINHA).all()
    assert (out[41:43, 5:35, :3] == SALMAO).all()
    assert (out[..., 3] == q[..., 3]).all()
    assert (ct.linha_dourada(out) == out).all()


def test_coluna_que_ja_tem_dourado_nao_muda():
    q = _saia()
    q[36, 5:35, :3] = ct.BORDADO_LINHA
    q[41, 5:35, :3] = SALMAO
    assert (ct.linha_dourada(q) == q).all()


def test_pontinho_solto_muda_e_traco_comprido_fica():
    q = _saia()
    q[36, 12, :3] = SALMAO
    q[40, 18:30, :3] = SALMAO
    out = ct.pontinhos(q)
    assert (out[36, 12, :3] == ct.BORDADO_PONTO).all()
    assert (out[40, 18:30, :3] == SALMAO).all()
    assert (ct.pontinhos(out) == out).all()


@pytest.mark.parametrize("tema", sorted({*ct.LINHA_TAGS, *ct.PONTO_TAGS}))
def test_folhas_gravadas_ja_corrigidas(tema):
    pasta = RAIZ / "hud/images/condessa" / tema
    d = json.loads((pasta / f"{tema}-sheet.json").read_text())
    im = np.array(Image.open(pasta / f"{tema}-sheet.png").convert("RGBA"))
    tags = {t["name"]: (t["from"], t["to"]) for t in d["meta"]["frameTags"]}
    qs = []
    for f in d["frames"]:
        r = f["frame"]
        qs.append(im[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]])
    de_novo = list(qs)
    ct.bordado(tema, de_novo, tags)
    assert [i for i, (a, b) in enumerate(zip(qs, de_novo, strict=True)) if (a != b).any()] == []

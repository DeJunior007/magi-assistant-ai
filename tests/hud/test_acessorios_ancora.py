"""K1 (condessa-acessorios): a âncora da cabeça em cada quadro das folhas da Condessa.

Confere o ``hud/images/condessa/condessa-ancora.json`` (gerado por ``hud/tools/condessa_ancora.py``)
contra as folhas: todo quadro tem âncora ou ``null`` com motivo; o ponto cai na faixa de cima da
silhueta; vizinhos do mesmo loop não pulam; a vista combina com a tag.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

PASTA = Path(__file__).resolve().parents[2] / "hud" / "images" / "condessa"
VISTAS = {"frente", "virada", "costas", "sentada", "deitada"}
CABECA_FRACAO = 0.24        # o mesmo de condessa_ator (a faixa de cima da silhueta)
PULO_MAX = 3                # px entre quadros vizinhos de um loop
PULO_TAG = {"cochilar": 5}  # o cabeceio do cochilo: a cabeça cai 4 px de um quadro para o outro (roteiro)
LOOPS = {
    "main": ["idle", "idle-virada", "andar", "dormindo"],
    "costas2": ["costas", "digitando"],
    "comer": ["comer-mastigar", "cha-segurar"],
    "fogueira": ["sentada", "cochilar", "dormindo-sentada", "dormindo-deitada"],
    "terreno": ["parapeito"],
}
# vistas aceitas por tag (tags fora daqui, na folha oficial e nas expressões: frente ou virada)
VISTA_DA_TAG = {
    "costas": {"costas"}, "digitando": {"costas"}, "subir-escada-ciclo": {"costas"},
    "descer-escada-ciclo": {"costas"},
    "sentada": {"sentada"}, "cochilar": {"sentada"}, "dormindo-sentada": {"sentada"}, "tomar-cha": {"sentada"},
    "cha-segurar": {"sentada"}, "dormindo-deitada": {"deitada"},
    "idle": {"frente"}, "idle-virada": {"virada"}, "dormindo": {"frente"},
}


@pytest.fixture(scope="module")
def ancora() -> dict:
    return json.loads((PASTA / "condessa-ancora.json").read_text())


def _folha(rel: str):
    dados = json.loads((PASTA / rel).read_text())
    img = np.asarray(Image.open((PASTA / rel).parent / dados["meta"]["image"]).convert("RGBA"))
    quadros = [img[f["frame"]["y"]:f["frame"]["y"] + f["frame"]["h"], f["frame"]["x"]:f["frame"]["x"] + f["frame"]["w"]]
               for f in dados["frames"]]
    return quadros, dados["meta"]["frameTags"]


def _todas(ancora):
    yield "main", "condessa-sheet.json", ancora["quadros"]
    for nome, t in ancora["temas"].items():
        yield nome, t["folha"], t["quadros"]


def test_todo_quadro_tem_ancora_ou_null_justificado(ancora):
    assert set(ancora["temas"]) == {"comer", "costas2", "escada", "expr2", "fogueira", "terreno"}
    for nome, rel, qs in _todas(ancora):
        quadros, tags = _folha(rel)
        assert len(qs) == len(quadros), nome
        for t in tags:
            for i in range(t["from"], t["to"] + 1):
                assert qs[i]["tag"] == t["name"], (nome, i)
        for i, a in enumerate(qs):
            if a["vista"] is None:
                assert a["motivo"], (nome, i)
                continue
            assert a["vista"] in VISTAS, (nome, i)
            h, w = quadros[i].shape[:2]
            for p in ("cabeca", "pescoco"):
                x, y = a[p]
                assert 0 <= x < w and 0 <= y < h, (nome, i, p)
            # a cabeça inclinada (escada, deitar) gira a peça; de 45° para lá é a vista deitada
            assert isinstance(a["inclina"], int) and -90 <= a["inclina"] <= 90, (nome, i)
            assert abs(a["inclina"]) < 45 or a["vista"] == "deitada", (nome, i, a)


def test_nenhum_quadro_fica_sem_ancora(ancora):
    """RQ1: o boné não some em quadro nenhum — o completar (escalas, escada, interpolação, giro) não
    deixa ``null``."""
    for nome, _, qs in _todas(ancora):
        assert [i for i, a in enumerate(qs) if a["vista"] is None] == [], nome


def test_loops_tem_ancora_em_todo_quadro(ancora):
    por_nome = {n: qs for n, _, qs in _todas(ancora)}
    for nome, tags in LOOPS.items():
        for a in por_nome[nome]:
            if a["tag"] in tags:
                assert a["vista"] is not None, (nome, a)


def test_cabeca_na_faixa_de_cima_da_silhueta(ancora):
    idle = _folha("condessa-sheet.json")[0][0]
    linhas = np.flatnonzero((idle[..., 3] > 0).any(axis=1))
    banda = round((linhas[-1] - linhas[0] + 1) * CABECA_FRACAO)
    for nome, rel, qs in _todas(ancora):
        quadros, _ = _folha(rel)
        for i, a in enumerate(qs):
            if a["vista"] in (None, "deitada"):
                continue
            op = quadros[i][..., 3] > 0
            x, y = a["cabeca"]
            # o topo opaco da coluna da âncora (± 3 px): um braço erguido não conta como topo da cabeça
            cols = op[:, max(0, x - 3):x + 4].any(axis=1)
            topo = int(np.flatnonzero(cols)[0])
            assert topo - 2 <= y <= topo + banda, (nome, i, a["tag"], y, topo)
            assert op[y:y + banda, max(0, x - 3):x + 4].any(), (nome, i)


def test_vizinhos_do_loop_nao_pulam(ancora):
    por_nome = {n: qs for n, _, qs in _todas(ancora)}
    for nome, tags in LOOPS.items():
        qs = por_nome[nome]
        for a, b in zip(qs, qs[1:]):
            if a["tag"] != b["tag"] or a["tag"] not in tags or None in (a["vista"], b["vista"]):
                continue
            if a["vista"] != b["vista"]:
                continue
            d = max(abs(a["cabeca"][0] - b["cabeca"][0]), abs(a["cabeca"][1] - b["cabeca"][1]))
            assert d <= PULO_TAG.get(a["tag"], PULO_MAX), (nome, a, b)


def test_vista_coerente_com_a_tag(ancora):
    for nome, _, qs in _todas(ancora):
        for a in qs:
            if a["vista"] is None:
                continue
            aceitas = VISTA_DA_TAG.get(a["tag"])
            if aceitas is None:
                aceitas = {"frente", "virada"} if nome in ("main", "expr2", "terreno") else VISTAS
            assert a["vista"] in aceitas, (nome, a)


def test_roteiro_bate_com_a_condessa_cabeca(ancora):
    cab = json.loads((PASTA / "condessa-cabeca.json").read_text())["quadros"]
    for a, c in zip(ancora["quadros"], cab):
        if c["cabeca"] in ("frente", "virada"):
            assert a["vista"] == c["cabeca"] and a["fonte"] == "roteiro"
    e = ancora["meta"]["erro_px"]
    assert e["quadros"] > 100 and e["max"] <= 2

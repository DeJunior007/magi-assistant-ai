"""O cabelo ao vento no sono sentada (``wired/cabelo_dormindo.py``): a folha nova casa com o loop original
(o corpo, a respiração e os Zz iguais, só o cabelo muda, nas cores da rampa), as pontes curtas nas bordas do
loop, as âncoras dos acessórios vindas do quadro de origem, as roupas e o teto de memória."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import cabelo_dormindo as cd
from wired import condessa_ator as ca
from wired import visual_recolor
from wired.acessorio_camada import Ancoras
from wired.folhas import Montador

FOG = Path(ca.FOLHA_DIR) / "fogueira"
RAMPA = {"1d0006", "26000b", "3d0116", "460f21", "7c1637", "c02d81"}  # a rampa ``cabelo`` do visual_recolor


@pytest.fixture(scope="module")
def mt():
    return ca._carregar(str(ca.FOLHA_JSON), ca.TEMAS)


def _montador() -> Montador:
    m = Montador()
    m.add_folha(FOG / "fogueira-sheet.json", "fogueira:")
    return m


def _recorte(png: np.ndarray, q) -> np.ndarray:
    return png[q.y:q.y + q.h, q.x:q.x + q.w]


def _hex(a: np.ndarray) -> np.ndarray:
    return np.array([f"{r:02x}{g:02x}{b:02x}" for r, g, b in a.reshape(-1, 4)[:, :3]]).reshape(a.shape[:2])


def test_loop_novo_no_lugar_do_original():
    m = _montador()
    velho, entra, sai = m.tag(cd.LOOP), m.tag(cd.ENTRA), m.tag(cd.SAI)
    assert cd.instalar(m)
    novo = m.tag(cd.LOOP)
    assert len(novo) == 49 and sum(q.dur for q in novo) == sum(q.dur for q in velho) == 5600
    assert all(q.origem in velho and q.ref == q.origem.ref and (q.w, q.h) == (q.origem.w, q.origem.h)
               for q in novo)
    # a origem anda junto com o tempo do loop original (respiração e Zz no lugar)
    ini_velho = np.cumsum([0] + [q.dur for q in velho])
    t = 0
    for q in novo:
        k = velho.index(q.origem)
        assert ini_velho[k] <= t < ini_velho[k + 1]
        t += q.dur
    # as pontes: só nas bordas, curtas, entre quadros que existem
    e, s = m.tag(cd.ENTRA), m.tag(cd.SAI)
    assert e[:len(entra)] == entra and s[cd.PONTE_PASSOS:] == sai
    pe, ps = e[len(entra):], s[:cd.PONTE_PASSOS]
    assert len(pe) == len(ps) == cd.PONTE_PASSOS and sum(q.dur for q in pe) <= 300
    assert all(q.mistura[:2] == (entra[-1], novo[0]) for q in pe)
    assert all(q.mistura[:2] == (novo[0], sai[0]) for q in ps)
    assert [q.mistura[2] for q in pe] == sorted(q.mistura[2] for q in pe)


def test_so_o_cabelo_muda_e_nas_cores_da_rampa():
    m = _montador()
    velho = m.tag(cd.LOOP)
    assert cd.instalar(m)
    nova = np.asarray(Image.open(FOG / "cabelo-dormindo-sheet.png").convert("RGBA"))
    fog = np.asarray(Image.open(FOG / "fogueira-sheet.png").convert("RGBA"))
    paleta = {c for q in velho for c in np.unique(_hex(_recorte(fog, q))[_recorte(fog, q)[..., 3] > 0])}
    cabelo_mexeu = 0
    for q in m.tag(cd.LOOP):
        a, b = _recorte(fog, q.origem), _recorte(nova, q)
        ha, hb = _hex(a), _hex(b)
        cab_a = (a[..., 3] > 0) & np.isin(ha, list(RAMPA))
        cab_b = (b[..., 3] > 0) & np.isin(hb, list(RAMPA))
        difere = (a != b).any(-1)
        # o que muda é cabelo (antes, pela máscara do recolor, ou depois) ou o fundo que virou cabelo (ou o
        # contrário)
        cab_a |= visual_recolor.mascaras(a)["cabelo"]
        assert not (difere & ~(cab_a | cab_b | (a[..., 3] == 0) | (b[..., 3] == 0))).any()
        assert set(b[..., 3].ravel()) <= {0, 255}
        assert set(np.unique(hb[b[..., 3] > 0])) <= paleta  # nenhuma cor nova
        assert (difere[:150]).sum() == 0  # o alto da cabeça é o original (o boné e o chapéu se apoiam nele)
        cabelo_mexeu = max(cabelo_mexeu, int(difere.sum()))
    assert cabelo_mexeu > 500


def test_ancora_dos_acessorios_vem_da_origem(mt):
    an = Ancoras(ca.ANCORA_JSON, mt.folha.quadros)
    seq = mt.folha.tags[cd.LOOP].sequencia()
    assert len(seq) == 49
    for i in seq:
        q = mt.folha.quadros[i]
        a, o = an.do_indice(i), an.ancora(q.origem)
        assert a is not None and a == o and a.sono


def test_sem_a_folha_fica_o_loop_original(tmp_path):
    shutil.copy(FOG / "fogueira-sheet.json", tmp_path / "fogueira-sheet.json")
    m = Montador()
    m.add_folha(tmp_path / "fogueira-sheet.json", "fogueira:")
    antes = {n: m.tag(n) for n in (cd.LOOP, cd.ENTRA, cd.SAI)}
    assert not cd.instalar(m)
    assert {n: m.tag(n) for n in antes} == antes
    # folha que não casa (um quadro de outro tamanho): avisa e fica o original
    d = json.loads((FOG / cd.ARQUIVO).read_text(encoding="utf-8"))
    d["frames"][0]["frame"]["w"] = 10
    (tmp_path / cd.ARQUIVO).write_text(json.dumps(d), encoding="utf-8")
    assert not cd.instalar(m)
    assert {n: m.tag(n) for n in antes} == antes


def test_memoria_e_regras(mt):
    assert mt.quadros.bytes_comprimidos() < 48 * 1024 * 1024
    novos = {mt.quadros.chaves[i] for i in mt.folha.tags[cd.LOOP].sequencia()}
    assert len(novos) == 48
    # a saída do loop continua no quadro 0 (o acordar entra no lugar dele) e a entrada cai no 0
    assert mt.regras[cd.ENTRA].quadro_saida == 0 and mt.regras[cd.SAI].quadro_entrada == 0


@pytest.mark.parametrize("roupa", ["rebecca", "witcher"])
def test_roupas_trocam_o_cabelo_novo_inteiro(roupa):
    """O recolor da roupa acha o cabelo da IA: não sobra mais tom da rampa do que no quadro original."""
    m = _montador()
    assert cd.instalar(m)
    nova = np.asarray(Image.open(FOG / "cabelo-dormindo-sheet.png").convert("RGBA"))
    fog = np.asarray(Image.open(FOG / "fogueira-sheet.png").convert("RGBA"))
    vistos = set()
    for q in m.tag(cd.LOOP):
        if (q.x, q.y) in vistos:
            continue
        vistos.add((q.x, q.y))
        sobra = []
        for img, r in ((fog, q.origem), (nova, q)):
            x = visual_recolor.recolorir(_recorte(img, r), visual_recolor.VISUAIS[roupa], roupa)
            sobra.append(int(((x[..., 3] > 0) & np.isin(_hex(x), list(RAMPA))).sum()))
        assert sobra[1] <= sobra[0], (q.x, q.y, sobra)

"""A luz do quarto padrão por gênero (``santuario_luz_genero``) e o encaixe dela na ``LuzGpu``."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from wired import acessorio_regra as ar
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_luz as gl
from wired import santuario_luz_genero as lg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_santuario_gpu import _app, _ate, _limpo, _tela  # noqa: E402, F401 - as fixtures valem aqui

CORES = ("lamp", "amb", "piso", "ela")


def _noite() -> dict:
    return horas.misturar(horas.Alvo())


def _pronta(id_: str) -> lg.LuzGenero:
    g = lg.LuzGenero()
    g.para(id_, 0.0)
    return g


def _dist(a: dict, b: dict) -> float:
    return max(abs(x - y) for c in CORES for x, y in zip(a[c], b[c], strict=True))


def test_a_tabela_cobre_todo_genero_e_nenhum_tema_de_jogo():
    ids = {g.id for g in ar.GENEROS} | {"witcher", "rdr2", "sonserina", "lego"}
    assert set(lg.LUZES) == ids
    assert not {"cyberpunk", "pokemon"} & set(lg.LUZES)


@pytest.mark.parametrize("id_", list(lg.LUZES))
@pytest.mark.parametrize("pesos", [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)])
def test_a_hora_manda_so_a_cor_muda(id_, pesos):
    r = horas.misturar(horas.Alvo(pesos))
    n = _pronta(id_).aplicar(r, 10.0)
    assert 0.05 < _dist(r, n) < 1.0  # com 0,02 passava uma mudança que ninguém via (2026-12-31)
    for c in CORES:
        assert lg.lum(n[c]) == pytest.approx(lg.lum(r[c]))
        assert min(n[c]) >= 0
    assert {k for k in r if r[k] != n[k]} <= set(CORES)             # nem força, nem céu, nem névoa
    assert n["lanternas"] == r["lanternas"]


def test_terror_esfria_e_fazenda_doura():
    r = _noite()
    frio, ouro = (_pronta(i).aplicar(r, 10.0)["lamp"] for i in ("sobrevivencia", "fazenda"))
    assert frio[2] > r["lamp"][2] and frio[0] < r["lamp"][0]
    assert ouro[1] / ouro[0] > r["lamp"][1] / r["lamp"][0] and ouro[2] < frio[2]


def test_entra_e_sai_aos_poucos():
    g, r = lg.LuzGenero(), _noite()
    assert g.aplicar(r, 0.0) is r
    g.para("fazenda", 1.0)
    assert g.aplicar(r, 1.0) is r
    passos = [_dist(g.aplicar(r, 1.0 + i * 0.1), g.aplicar(r, 1.1 + i * 0.1)) for i in range(26)]
    cheio = _dist(g.aplicar(r, 10.0), r)
    assert max(passos) < cheio * 0.1
    assert 0.4 * cheio < _dist(g.aplicar(r, 1.0 + lg.TRANSICAO_S / 2), r) < 0.6 * cheio
    g.para(None, 20.0)
    assert _dist(g.aplicar(r, 20.0), r) == pytest.approx(cheio)
    assert 0 < _dist(g.aplicar(r, 21.2), r) < cheio
    assert g.aplicar(r, 20.0 + lg.TRANSICAO_S) is r


def test_trocar_no_meio_parte_da_cor_de_agora():
    g = lg.LuzGenero()
    g.para("fazenda", 0.0)
    antes = g.agora(1.2)
    g.para("sobrevivencia", 1.2)
    assert g.agora(1.2) == pytest.approx(antes)


def test_id_desconhecido_ou_de_tema_e_a_luz_de_sempre():
    r = _noite()
    for id_ in ("cyberpunk", "pokemon", "nada", None):
        assert _pronta(id_).aplicar(r, 10.0) is r


# ---------------------------------------------------------------- na LuzGpu


def _receita(t) -> dict:
    return t.falso.desenhos[-1][0]


def test_o_jogo_aberto_tinge_o_quarto_sem_enfeites_e_a_saida_devolve():
    t = _tela()
    mono = _ate(t, 0.0, 1.0)
    neutra = _receita(t)
    assert neutra["lamp"] == _noite()["lamp"]
    t.pedir_enfeites(None)                                          # a pasta de enfeites vazia
    t.pedir_telas("1", "sobrevivencia")
    mono = _ate(t, mono, mono + 1.2)
    meio = _receita(t)
    mono = _ate(t, mono, mono + 3.0)
    cheia = _receita(t)
    assert 0 < _dist(meio, neutra) < _dist(cheia, neutra)
    assert t.luz.genero.id == "sobrevivencia"
    t.pedir_telas(None, None)
    _ate(t, mono, mono + 3.5)
    assert _dist(_receita(t), neutra) == 0


def test_tema_de_jogo_nao_recebe_o_tom():
    t = _tela()
    t._jogo = {"fundo": "night-city"}
    t.pedir_telas("1", "fazenda")
    assert lg.genero_da_tela(t) is None
    _ate(t, 0.0, 4.0)
    assert _receita(t)["lamp"] == _noite()["lamp"]


@pytest.mark.parametrize("attr", ["_com_tema", "_cenario"])
def test_com_um_tema_na_placa_nada_entra(attr, monkeypatch):
    t = _tela()
    _ate(t, 0.0, 1.0)
    chamadas = []
    monkeypatch.setattr(t.luz.genero, "aplicar", lambda r, _m: chamadas.append(1) or r)
    t.luz._desenhar(1.0)
    assert chamadas == [1]
    monkeypatch.setattr(gl.gi, "receita", lambda r: r)
    monkeypatch.setattr(gl.gi, "espelhos", lambda _g: ())
    monkeypatch.setattr(gl.gi, "lampadas", lambda *_a: [])
    monkeypatch.setattr(t.luz, "atores", lambda _r: [])
    monkeypatch.setattr(t.luz, attr, True if attr == "_com_tema" else ("x",))
    t.luz._desenhar(1.1)
    assert chamadas == [1]


def test_tela_sem_jogo_ou_de_mentira():
    assert lg.genero_da_tela(SimpleNamespace()) is None
    assert lg.genero_da_tela(SimpleNamespace(telas=SimpleNamespace(jogo=("9", None)))) is None

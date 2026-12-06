"""I3 do SDD ``santuario-cenario-inteiro``: a montagem de um cenário inteiro (``santuario_pecas.resolver``), o
``por-cima`` próprio (D10), o fundo travado (D7) e a geometria na ``Montagem``. Só o tema SINTÉTICO
(``santuario_inteiro_sintetico``), num ``tmp_path``."""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QSize
from wired import geometria, santuario
from wired import geometria_tema as gt
from wired import santuario_pecas as pc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_sintetico as sint  # noqa: E402

NOME = sint.NOME


@pytest.fixture
def raiz(tmp_path) -> Path:
    sint.instalar_a_mao(tmp_path)
    return tmp_path


def _m(raiz, **cfg):
    return pc.resolver(pc.ConfigPecas(**({"tema": NOME} | cfg)), [raiz])


def test_o_inteiro_toma_o_lugar_da_pilha(raiz):
    m = _m(raiz)
    assert m.inteiro and [a.peca for a in m.pilha] == [pc.ESTRUTURA]
    assert m.braseiro is None and m.acesas == () and m.luz == ""
    assert [a.peca for a in m.por_cima] == ["por-cima-cima"] and m.por_cima[0].caixa == (*sint.POR_CIMA[:2],
                                                                                        *sint.POR_CIMA[2:])
    g = m.geometria
    assert g is not None and g.tema == NOME and g.nome == "santuario"
    assert g.pisos["baixo"] == geometria.sp.base(sint.PISO_BAIXO)
    assert isinstance(g.troca, geometria.Teletransporte)
    fr = g.frentes["cima"]
    assert Path(fr.imagem).is_absolute() and Path(fr.imagem).name == "por-cima-cima.png"
    assert (fr.x, fr.y) == (geometria.sp.base(sint.POR_CIMA[0]), geometria.sp.base(sint.POR_CIMA[1]))
    assert m.ceu is not None and m.pasta_cenario == raiz / NOME


def test_o_padrao_intacto():
    assert pc.resolver(pc.ConfigPecas()) is pc.PADRAO
    assert not pc.PADRAO.inteiro and pc.PADRAO.geometria is None and pc.PADRAO.por_cima == ()


def test_fundo_errado_e_o_quarto(raiz, caplog):
    with caplog.at_level(logging.WARNING):
        m = _m(raiz, fundo=pc.BASE)
    assert not m.inteiro and m.geometria is None and m.pilha is None
    assert any("só monta com o fundo" in r.getMessage() for r in caplog.records)


def test_fundo_declarado_de_outro_tema(tmp_path):
    sint.instalar_a_mao(tmp_path, fundo="outro-ceu")
    assert not _m(tmp_path).inteiro


def test_a_geometria_mudou_depois_da_conferencia(raiz):
    t = raiz / NOME / "tema.toml"
    novo = t.read_text(encoding="utf-8").replace("lareira = [1600", "lareira = [1595")
    t.write_text(novo, encoding="utf-8")
    assert not _m(raiz).inteiro
    assert _m(raiz).geometria is None
    m = pc.resolver(pc.ConfigPecas(NOME), [raiz], conferir_hash=False)   # o menu não confere hash
    assert m.inteiro


def test_o_por_cima_mudou_depois_da_conferencia(raiz):
    (raiz / NOME / "por-cima-cima.png").write_bytes((raiz / NOME / "por-cima-cima.png").read_bytes() + b"\0")
    assert not _m(raiz).inteiro


def test_sem_conferencia_do_cenario_nao_entra(raiz):
    c = raiz / NOME / "conferencia.json"
    d = json.loads(c.read_text(encoding="utf-8"))
    d["cenario"]["resultado"] = "falha"
    c.write_text(json.dumps(d), encoding="utf-8")
    assert not _m(raiz).inteiro


def test_geometria_invalida_e_o_quarto(raiz, caplog):
    t = raiz / NOME / "tema.toml"
    t.write_text(t.read_text(encoding="utf-8").replace('noite = "lareira"', 'noite = "cozinha"'),
                 encoding="utf-8")
    import tomllib

    bruto = tomllib.loads(t.read_text(encoding="utf-8"))
    c = raiz / NOME / "conferencia.json"
    d = json.loads(c.read_text(encoding="utf-8"))
    d["cenario"]["geometria"] = gt.hash_normalizado(bruto["geometria"])
    c.write_text(json.dumps(d), encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert not _m(raiz).inteiro
    assert any("geometria recusada" in r.getMessage() for r in caplog.records)


def test_a_camada_do_cenario_muda_com_a_geometria(raiz):
    a, b = _m(raiz), pc.PADRAO
    assert a.da_camada("cenario") != b.da_camada("cenario")
    assert a.da_camada("cenario") == _m(raiz).da_camada("cenario")


def test_o_menu_nao_lista_o_inteiro_sozinho(raiz):
    """(D7) Escolhido só no cenário, com outro fundo, ele não monta: o menu não o oferece ali (o tema inteiro
    vem pelo atalho das três camadas, ou pelo jogo)."""
    assert NOME not in pc.temas_da_camada("cenario", [raiz])
    assert NOME in pc.temas_da_camada("fundo", [raiz])


def test_sem_frente_cima_recortada_no_inteiro(raiz):
    santuario.limpar_cache()
    m = _m(raiz)
    assert "frente-cima.png" not in santuario.frentes(m, QSize(2560, 1440))


def test_a_camada_ambiente_e_a_estrutura(raiz):
    santuario.limpar_cache()
    m = _m(raiz)
    img = santuario.imagens(("ambiente",), m, QSize(2560, 1440))["ambiente"]
    b = santuario.borda_ambiente(2560)
    x0, y0 = sint.JANELAS[0][:2]
    assert img.pixelColor(x0 + 10 + b, y0 + 10).alpha() == 0    # a janela do loft: o céu aparece
    assert img.pixelColor(400 + b, 1200).alpha() == 255


def test_a_carga_do_tema(raiz):
    """A carga (o que a thread da troca faz) fica bem abaixo da meta de 0,4 s, mesmo com a suíte rodando."""
    santuario.limpar_cache()
    t = time.perf_counter()
    m = _m(raiz)
    santuario.imagens(("ceu", "ambiente"), m, QSize(2560, 1440))
    assert time.perf_counter() - t < 2.0


def test_a_tela_da_a_geometria_do_cenario(raiz):
    from wired import tela_santuario as ts

    t = ts.TelaSantuario(None)
    t.definir_montagem(pc.PADRAO)
    assert t.geometria() is geometria.SANTUARIO
    m = _m(raiz)
    t.definir_montagem(m)
    assert t.geometria() is m.geometria
    t.definir_montagem(pc.PADRAO)


def test_o_jogo_pede_as_tres_camadas_do_inteiro(raiz):
    from wired import santuario_jogo as sj

    pedido = {c: NOME for c in pc.CAMADAS}
    assert sj.montavel(pedido, [raiz]) == {"fundo": NOME, "cenario": NOME}   # sem molduras no sintético
    m = pc.resolver(pc.ConfigPecas(**sj.montavel(pedido, [raiz])), [raiz])
    assert m.inteiro


def test_sem_petalas_nem_vagalumes_no_inteiro(raiz):
    from wired import santuario_particulas as sp_

    m = _m(raiz)
    sis = sp_.Sistema(None, geometria.SANTUARIO)
    santuario.definir_montagem(m)
    try:
        sis._nascer()
        assert sis.vivas() == 0
    finally:
        santuario.definir_montagem(pc.PADRAO)
    sis._nascer()
    assert sis.vivas() == 1

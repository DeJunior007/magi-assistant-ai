"""I1 do SDD ``santuario-cenario-inteiro``: a geometria de um tema (``wired.geometria_tema``). Temas e números
inventados (os de verdade ficam no ``tema.toml``, fora do repositório)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from wired import geometria as G
from wired import geometria_tema as gt

b = G.sp.base

#: um lugar inventado de dois andares: o térreo em 1000, o jirau em 600
DO_ZERO = {
    "pisos": {"baixo": 1000, "cima": 600},
    "limites": {"baixo": [900, 1800], "cima": [920, 1700]},
    "troca": "teletransporte",
    "borda_pets_x": 700,
    "pontos": {"casa": [1400, "baixo"], "mesa": [1100, "baixo"], "sofa": [1700, "baixo"],
               "jirau": [1300, "cima"]},
    "rotinas": {"pc": "mesa", "cha": "sofa", "noite": "sofa", "onigiri": "casa", "parapeito": "",
                "petala": ""},
    "itens": {"lareira": "sofa"},
    "ocupados": {"mesa": [1000, 1180, ["baixo"]]},
    "sobreposicoes_ok": [["mesa", "ela", "mesa"]],
    "pets": {"gata": {"casa": [1520, "baixo"], "mesa": [1250, "baixo"], "sofa": [1560, "baixo"],
                      "jirau": [1450, "cima"]}},
}


def _ler(bruto, **kw):
    geo, erros = gt.ler(bruto, "lugar-teste", **kw)
    return geo, erros


def test_o_quarto_nao_muda():
    s = G.SANTUARIO
    assert s.tema == "" and not s.do_tema and s.poleiros is None and dict(s.vagas) == {}
    assert s.validar() == []
    assert s.pisos["baixo"] == b(975) and s.casa == "casa" and isinstance(s.troca, G.TrocaEscada)
    assert dict(s.rotinas) == dict(G.ROTINAS_SANTUARIO)


def test_herdar_o_quarto_sem_mudar_nada_e_o_proprio_quarto():
    geo, erros = _ler({"herda": "santuario"})
    assert erros == []
    assert geo == G.SANTUARIO          # os campos todos (nome e tema não entram na comparação)
    assert geo.tema == "lugar-teste" and geo.nome == "santuario" and geo.do_tema


def test_herdado_tira_o_fogo_e_muda_um_ponto():
    geo, erros = _ler({"herda": "santuario", "itens": {}, "pontos": {"parapeito": [990, "baixo"]}})
    assert erros == []
    assert dict(geo.itens) == {}
    assert geo.pontos["parapeito"] == (b(990), "baixo")
    assert geo.pontos["casa"] == G.SANTUARIO.pontos["casa"]
    assert isinstance(geo.troca, G.TrocaEscada)


def test_do_zero_na_base_1920():
    geo, erros = _ler(DO_ZERO)
    assert erros == []
    assert geo.pisos == {"baixo": b(1000), "cima": b(600)}
    assert geo.pontos["jirau"] == (b(1300), "cima")
    assert geo.larguras == G.SANTUARIO.larguras      # as larguras são das folhas, não do lugar
    assert isinstance(geo.troca, G.Teletransporte) and geo.troca.alternativa.x == b(700)
    assert not geo.troca.alternativa.coberta
    assert geo.bordas["gata"].x == b(700) and geo.bordas["lobo"].pisos == ("baixo",)
    assert geo.bordas["corvo"].pisos == ("baixo", "cima")
    assert geo.poleiros == ()                          # do zero: sem poleiro


def test_rotina_vazia_sai_e_a_ausente_tambem():
    geo, _ = _ler(DO_ZERO)
    assert "parapeito" not in geo.rotinas and "petala" not in geo.rotinas
    assert geo.rotinas["noite"] == "sofa" and geo.rotinas["pc"] == "mesa"
    sem = copy.deepcopy(DO_ZERO)
    del sem["rotinas"]["cha"]
    geo, erros = _ler(sem)
    assert erros == [] and "cha" not in geo.rotinas


def test_pets_sem_tabela_nao_entram():
    geo, _ = _ler(DO_ZERO)
    assert gt.pets_do_tema(geo) == {"gata"}
    assert gt.pets_do_tema(G.SANTUARIO) == set(gt.PETS)


def test_a_rota_do_teletransporte_e_a_da_borda():
    geo, _ = _ler(DO_ZERO)
    alvo = geo.pontos["jirau"]
    assert geo.rota("baixo", alvo) == [(b(700), "baixo"), (b(700), "cima"), alvo]


def test_troca_pela_borda():
    bruto = {**DO_ZERO, "troca": "borda"}
    geo, erros = _ler(bruto)
    assert erros == [] and isinstance(geo.troca, G.TrocaBastidor)


@pytest.mark.parametrize("mexe,acha", [
    (lambda d: d.pop("pisos"), "faltam pisos"),
    (lambda d: d.pop("troca"), "faltam troca"),
    (lambda d: d["pontos"].pop("casa"), "pontos.casa"),
    (lambda d: d.update(troca="voar"), "troca: 'voar'"),
    (lambda d: d.update(troca="escada"), "a escada só vale herdando"),
    (lambda d: d.pop("borda_pets_x"), "falta borda_pets_x"),
    (lambda d: d["pontos"].update(mesa=[300, "baixo"]), "pontos[mesa]: x"),
    (lambda d: d["pontos"].update(mesa=[1100, "porao"]), "pontos[mesa]: piso 'porao'"),
    (lambda d: d["rotinas"].update(cha="cozinha"), "rotina cha: ponto 'cozinha'"),
    (lambda d: d["itens"].update(forno="cozinha"), "item forno: ponto 'cozinha'"),
    (lambda d: d["pets"]["gata"].pop("casa"), "falta o ponto da casa"),
    (lambda d: d["pets"]["gata"].update(cozinha=[1200, "baixo"]), "'cozinha' não é ponto dela"),
    (lambda d: d["pets"].update(dragao={"casa": [1200, "baixo"]}), "pet desconhecido"),
    (lambda d: d.update(cor="azul"), "chave desconhecida: cor"),
    (lambda d: d["pisos"].update(baixo="mil"), "não é número"),
    (lambda d: d.update(borda_pets_x=950), "teletransporte: a borda"),
    (lambda d: d["limites"].pop("cima"), "limites"),
    (lambda d: d.update(gata_fica="sofa-velho"), "gata_fica"),
    (lambda d: d["pets"]["gata"].update(casa=[1420, "baixo"]), "vaga casa: ela × gata"),
    (lambda d: d.update(herda="outro"), "herda: 'outro'"),
])
def test_cada_erro_de_validacao(mexe, acha):
    bruto = copy.deepcopy(DO_ZERO)
    mexe(bruto)
    geo, erros = _ler(bruto)
    assert geo is None
    assert any(acha in e for e in erros), erros


def test_sem_tabela_nao_le():
    assert gt.ler(None, "x") == (None, ["sem [geometria]"])


def test_vagas_e_poleiros():
    poleiro = {"nome": "luminaria", "grupo": "corrimao", "x": 1200, "y": 580}
    bruto = {**copy.deepcopy(DO_ZERO), "poleiro": [poleiro]}
    geo, erros = _ler(bruto, vagas=[{"nome": "varal", "caixa": [1000, 500, 400, 60]}])
    assert erros == []
    assert geo.vagas["varal"] == (b(1000), b(500), b(400), b(60))
    assert geo.poleiros == (("luminaria", "corrimao", 1200.0, 580.0),)
    geo, erros = _ler(DO_ZERO, vagas=[{"nome": "varal", "caixa": [1000, 500, 0, 60]}])
    assert geo is None and any("caixa vazia" in e for e in erros)


def test_frente_do_tema():
    fr = gt.frente_do_arquivo(Path("/tmp/x/por-cima-cima.png"), 800, 440)
    geo, erros = _ler(DO_ZERO, frentes={"cima": fr})
    assert erros == []
    assert geo.frentes["cima"] == G.Frente("/tmp/x/por-cima-cima.png", b(800), b(440), G.sp.BASE_K)
    geo, erros = _ler(DO_ZERO, frentes={"sotao": fr})
    assert geo is None and any("frente: piso 'sotao'" in e for e in erros)


def test_hash_normalizado():
    a = gt.hash_normalizado(DO_ZERO)
    reordenado = dict(reversed(list(copy.deepcopy(DO_ZERO).items())))
    assert gt.hash_normalizado(reordenado) == a
    outro = copy.deepcopy(DO_ZERO)
    outro["pontos"]["mesa"] = [1101, "baixo"]
    assert gt.hash_normalizado(outro) != a
    assert gt.hash_normalizado(DO_ZERO, [{"nome": "varal", "caixa": [1, 2, 3, 4]}]) != a
    assert len(a) == 64

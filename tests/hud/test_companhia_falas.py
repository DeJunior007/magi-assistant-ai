"""A3: ``conferir`` e ``estoque``, e as falas do repositório."""

from __future__ import annotations

import json
import math
import random

import pytest

from hud.wired import gravador
from hud.wired.companhia import falas
from hud.wired.companhia.baralho import Baralho


@pytest.fixture
def conferir(tmp_path):
    def _(toml: str, lote=None, **outros):
        (tmp_path / "a.toml").write_text(toml, encoding="utf-8")
        for nome, texto in outros.items():
            (tmp_path / f"{nome}.toml").write_text(texto, encoding="utf-8")
        return falas.conferir(tmp_path, lote)
    return _


def test_as_do_repositorio_passam():
    erros, _ = falas.conferir()
    assert erros == []
    assert falas.main(["conferir"]) == 0


def test_nada_que_cobre_ele_por_sair():
    texto = " ".join(p.read_text(encoding="utf-8") for p in falas.PASTA.glob("*.toml"))
    for fora in ("como um sim", "quatro vezes", "quase não fala comigo", "demorou, eu notei"):
        assert fora not in texto


@pytest.mark.parametrize("fala, erro", [
    ("Esta fala é comprida demais para o balão dela e ainda passa da borda dele.", "longa"),
    ("Isso é bom — ou quase.", "travessão"),
    ("Como posso ajudar você hoje?", "clichê"),
    ("Claro! Já vou.", "clichê"),
    ("Faltam {trecos} para o fim.", "campo desconhecido"),
    ("Quebrou há 4 minutos.", "número escrito"),
    ("Quinta vez no mesmo muro.", "número escrito"),
    ("Chave {solta por aqui.", "ilegível"),
])
def test_acusa(conferir, fala, erro):
    erros, _ = conferir(f"[x]\npadrao = [{json.dumps(fala)}]")
    assert len(erros) == 1 and erro in erros[0]


def test_longa_conta_o_campo_preenchido(conferir):
    fala = "Ontem ficou faltando {pendencia}, e eu não esqueço de nada do que falta."
    assert len(fala.replace("{pendencia}", "")) < falas.LONGA
    assert "longa" in conferir(f'[x]\npadrao = ["{fala}"]')[0][0]


def test_numeros_libera_a_variante(conferir):
    assert conferir('[x]\nnumeros = ["tres"]\ntres = ["Três. Eu contei."]')[0] == []


def test_repetida_e_quase_igual(conferir):
    erros, _ = conferir('[x]\npadrao = ["Abriu a janela do quarto.", "abriu a janela do quarto!"]')
    assert len(erros) == 1 and "repetida" in erros[0]
    erros, _ = conferir('[x]\npadrao = ["Abriu a janela do quarto.", "Abriu a janela do quarto hoje."]')
    assert len(erros) == 1 and "quase igual" in erros[0]


def test_parecidas_bate_com_a_conta_bruta():
    rng = random.Random(3)
    palavras = "gato corvo janela lua abriu dormiu hoje ontem sempre quieta".split()
    textos = [" ".join(rng.sample(palavras, rng.randint(2, 6))) for _ in range(150)]
    fs = [falas.Fala("a", "x", "p", str(i), t, [], False, False) for i, t in enumerate(textos)]
    sacos = [set(f.texto.split()) for f in fs]
    bruta = {(str(i), str(j)) for j in range(150) for i in range(j)
             if len(sacos[i] & sacos[j]) / len(sacos[i] | sacos[j]) >= falas.PARECIDA}
    assert {(a.marca, b.marca) for a, b, _ in falas.parecidas(fs)} == bruta and bruta


def test_ritmo_e_comeco_sao_aviso(conferir):
    erros, avisos = conferir('[x]\npadrao = ["Tá bom. Fica perto da janela.", "Tá bom. O corvo saiu daqui."]')
    assert erros == [] and "100% do lote" in avisos[0] and "começo repetido" in avisos[1]
    _, avisos = conferir('[x]\npadrao = ["Ficou do lado da janela.", "Bonita."]')
    assert avisos == []


def test_lote_so_mostra_o_que_e_dele(conferir):
    velho = '[x]\npadrao = ["Isso — não.", "Abriu a janela do quarto."]'
    erros, _ = conferir(velho, {"b.toml"}, b='[x]\npadrao = ["Abriu a janela do quarto."]')
    assert len(erros) == 1 and "repetida" in erros[0]


def test_estoque(tmp_path, capsys):
    pasta = tmp_path / "falas"
    pasta.mkdir()
    (pasta / "a.toml").write_text('[x]\npadrao = ["Um.", "Dois.", "Meio."]\n[y]\npadrao = ["Sol."]\n'
                                  '[z]\npadrao = ["Lua."]', encoding="utf-8")
    b = Baralho(pasta, tmp_path / "e.json", lambda: 1000.0)
    b.tirar("x")
    linhas = [{"t": d * 86400.0, "id": "x.a", "saiu": True} for d in range(5)] + [
        {"t": 86400.0, "id": "x", "saiu": False}, {"t": 80 * 86400.0, "id": "y.a", "saiu": True}]
    assert [(e[0], e[2], e[3], e[5]) for e in falas.estoque(b, linhas[:6])] == [
        ("x", 3, 2, pytest.approx(1.6)), ("y", 1, 1, None), ("z", 1, 1, None)]
    assert dict((e[0], e[5]) for e in falas.estoque(b, linhas))["y"] == math.inf
    gravador.esperar()
    reg = tmp_path / "r.jsonl"
    reg.write_text("\n".join(map(json.dumps, linhas)) + "\nlixo", encoding="utf-8")
    assert falas.main(["--pasta", str(pasta), "estoque", "--estado", str(tmp_path / "e.json"),
                       "--registro", str(reg)]) == 0
    assert "sem uso" in capsys.readouterr().out

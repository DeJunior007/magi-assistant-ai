"""SDD hud-graficos, T1: os limites do ``requirements.md`` medidos no que a tela pinta (letra, contraste,
ocupação e cor), sobre as camadas do repo.

Uma caixa que espera uma decisão (``ABERTAS``) sai como ``xfail``: é o que falta. As outras cumprem tudo."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from wired import santuario
from wired import santuario_layout as L
from wired import santuario_textos as T

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import graficos_medidas as gm  # noqa: E402
import santuario_check  # noqa: E402

pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")

DADOS = {"comuns": gm.dados_comuns, "extremos": T.dados_extremos}
#: R8, com os dados comuns: a ocupação mínima de cada caixa
OCUPA = {n: .24 for n in ("melchior", "balthasar", "casper", "atividade", "rede", "spec")}
OCUPA |= {n: .18 for n in ("melchior-nome", "balthasar-nome", "casper-nome", "radio", "cabecalho",
                           "learning")}
OCUPA |= {"centro": .17, "player": .15, "rodape-meio": .10}  # o centro mede 17,7% na prévia aprovada
#: R3, o que fica no limite de 4,5:1: os nomes coloridos (e as marcas da legenda e do LED)
COLORIDOS = ("MELCHIOR", "BALTHASAR", "CASPER", "■", "●")


@pytest.fixture(autouse=True)
def _sem_papel(monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", "/nonexistent/santuario")  # sem arte de terceiros


def refeita(nome: str) -> bool:
    return all(it.pontos >= 2 for it in L.TEXTOS if it.caixa == nome)


#: as caixas que esperam uma decisão do Pedro (D2, o relógio); o resto já cumpre
ABERTAS = ("relogio",)


def exige(nome: str) -> None:
    if not refeita(nome) and nome in ABERTAS:
        pytest.xfail(f"{nome}: caixa ainda com letra de 13 px")


@lru_cache
def _medidas(dados: str):
    return gm.medir(DADOS[dados](), gm.fundo())


@pytest.mark.parametrize("nome", list(L.CAIXAS))
def test_r1_letra_de_26(nome):
    exige(nome)
    assert [m.texto for m in _medidas("comuns")[0] if m.caixa == nome and m.tipo == "texto"
            and (m.pontos < 2 or m.cortado)] == []


@pytest.mark.parametrize("dados", list(DADOS))
@pytest.mark.parametrize("nome", list(L.CAIXAS))
def test_r3_contraste(nome, dados):
    exige(nome)
    ruins = []
    for m in _medidas(dados)[0]:
        if m.caixa != nome or m.tipo != "texto":
            continue
        med, pior = m.extra["med"], m.extra["pior"]
        if pior < (7 if m.pontos == 1 else 4.5) or (med < 7 and m.texto not in COLORIDOS):
            ruins.append((m.texto, m.pontos, round(med, 1), round(pior, 1)))
    assert ruins == []


@pytest.mark.parametrize("tam", [(1920, 1080), (2560, 1440), (3840, 2160)])
@pytest.mark.parametrize("nome", list(L.CAIXAS))
def test_r6_dentro_da_caixa(nome, tam):
    exige(nome)
    for d in (gm.dados_comuns(), T.dados_extremos(), {"agora": T.dados_exemplo()["agora"]}):
        erros = [e for e in santuario_check.conferir(*tam, d) if f"({nome})" in e or f"fora de {nome}:" in e]
        assert erros == []


@pytest.mark.parametrize("nome", list(OCUPA))
def test_r8_ocupacao(nome):
    exige(nome)
    assert OCUPA[nome] <= _medidas("comuns")[1][nome]["ocupa"] <= .65


def test_r12_tres_unidades():
    """As cores das unidades: longe entre si (também com daltonismo) e longe da cor dos rótulos."""
    vi, gr, bl, mu = (L.PALETA[k] for k in ("vi", "gr", "bl", "mu"))
    pares = ((vi, gr), (gr, bl), (vi, bl))
    menor = min(gm.dist(*p) for p in pares)
    daltonico = min(gm.dist(*p, c) for p in pares for c in gm.CVD)
    rotulo = min(gm.dist(c, mu) for c in (vi, gr, bl))
    if menor < 12:  # a paleta antiga: 11,2
        pytest.xfail(f"T2: {menor:.1f} entre elas, {daltonico:.1f} com daltonismo, {rotulo:.1f} do rótulo")
    assert menor >= 15 and daltonico >= 10 and rotulo >= 9


def test_r13_uma_cor_um_sentido():
    """As três cores das unidades só aparecem nelas, no LOAD HISTORY e na linha do download."""
    caixa = {"vi": "melchior", "gr": "balthasar", "bl": "casper"}
    usos = [(it.caixa, it.cor) for it in (*L.TEXTOS, *L.BARRAS)]
    usos += [(g.caixa, cor) for g in L.GRAFICOS for _k, cor in g.series]
    pode = {("rede", "bl")} | {(c, k) for k, u in caixa.items() for c in (u, u + "-nome", "historico")}
    assert [u for u in usos if u[1] in caixa and u not in pode] == []
    series = {k: cor for g in L.GRAFICOS for k, cor in g.series}
    assert [series[f"history.{k}"] for k in ("cpu", "gpu", "ram")] == ["vi", "gr", "bl"]


def test_contraste_conhecido():
    assert gm.contraste(gm.hexa("#ffffff"), gm.hexa("#000000")) == pytest.approx(21)
    assert np.allclose(gm.de_oklab(gm.oklab(gm.hexa("#68be83"))), gm.hexa("#68be83"), atol=1)

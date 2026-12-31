"""(quarto-vivo, T10) O enfeite que cresce no palco: o nível à vista, o encaixe e a volta."""

from __future__ import annotations

import json

import pytest
from PySide6.QtGui import QColor, QImage
from wired import enfeites_niveis as en
from wired import santuario_enfeites as se
from wired import santuario_generos as sg


class Palco:
    def __init__(self):
        self.elementos = []


TAGS = (("parada", 1), ("nivel-1", 1), ("nivel-2", 1), ("sobe-1", 3), ("encaixa", 1), ("encaixa-2", 1))


@pytest.fixture
def raiz(tmp_path):
    r = tmp_path / "generos"
    (r / "lego").mkdir(parents=True)
    n = sum(k for _, k in TAGS)
    img = QImage(20 * n, 30, QImage.Format.Format_ARGB32)
    img.fill(QColor("#cc4433"))
    img.save(str(r / "lego" / "torre.png"))
    ft, i = [], 0
    for nome, k in TAGS:
        ft.append({"name": nome, "from": i, "to": i + k - 1})
        i += k
    quadros = [{"frame": {"x": 20 * j, "y": 0, "w": 20, "h": 30}, "duration": 100} for j in range(n)]
    (r / "lego" / "torre.json").write_text(json.dumps({"frames": quadros, "meta": {"frameTags": ft}}))
    (r / "lego" / sg.ARQUIVO).write_text(
        '[[enfeite]]\nnome = "torre"\nvaga = "chao-esq"\nfolha = "torre.png"\n'
        'niveis = [0, 1]\nalturas = [10, 30]\n'
        '[[enfeite.vez]]\ntag = "encaixa"\nintervalo = [100, 100]\n')
    return r


def _torre(raiz, tempo, mono=0.0):
    g = se.Gerente(raiz, sincrono=True)
    g.tempo = tempo
    g.pedir("lego")
    g.passo(Palco(), True, mono, surgir=False)
    return g.elementos[0]


def _quadro(e, mono):
    e.tick(mono, None)
    return e._estado(mono)[0]


def test_sobe_com_o_encaixe_e_fica_no_nivel_novo(raiz, tmp_path):
    tempo = en.TempoDeJogo(tmp_path / "n.json")
    e = _torre(raiz, tempo)
    t = e.p.folha.tags
    tempo.passo("lego", 0.0)
    vistos = []
    for d in range(0, 700):                       # 70 s, de 0,1 em 0,1
        m = d / 10
        if d % 10 == 0:
            tempo.passo("lego", m)
        q = _quadro(e, m)
        if not vistos or vistos[-1] != q:
            vistos.append(q)
    assert vistos == [t["nivel-1"][0], *t["sobe-1"], t["nivel-2"][0]]   # nunca troca seco
    assert e.nivel == 2 and tempo.visto("lego") == 2
    assert _torre(raiz, en.TempoDeJogo(tmp_path / "n.json")).nivel == 2  # na volta já entra no nível 2


def test_a_vez_toca_a_versao_do_nivel_e_e_sorteada_de_novo(raiz, tmp_path):
    tempo = en.TempoDeJogo(tmp_path / "n.json")
    tempo.passo("lego", 0.0)
    for m in range(1, 61):
        tempo.passo("lego", float(m))
    tempo.marcar("lego", 2)
    e = _torre(raiz, tempo)
    t = e.p.folha.tags
    assert _quadro(e, 99.0) == t["nivel-2"][0]
    assert _quadro(e, 100.0) == t["encaixa-2"][0]
    assert _quadro(e, 101.0) == t["nivel-2"][0]
    assert e._prox["encaixa"] > 199


def test_sem_a_conta_fica_na_parada(raiz):
    e = _torre(raiz, None)
    assert e.nivel is None and _quadro(e, 1.0) == e.p.folha.tags["parada"][0]


def test_quem_pede_encaixa_recebe_a_do_nivel_e_o_sorteio_recomeca(raiz, tmp_path):
    """Ela e os pets pedem ``encaixa``; no nível 2 toca ``encaixa-2``."""
    tempo = en.TempoDeJogo(tmp_path / "n.json")
    tempo.passo("lego", 0.0)
    for m in range(1, 61):
        tempo.passo("lego", float(m))
    tempo.marcar("lego", 2)
    e = _torre(raiz, tempo)
    t = e.p.folha.tags
    assert e.tocar("encaixa", 5.0) and _quadro(e, 5.0) == t["encaixa-2"][0]
    assert _quadro(e, 6.0) == t["nivel-2"][0] and e._prox["encaixa"] >= 105


def test_na_chegada_pela_mao_dela_a_torre_tambem_cresce(raiz, tmp_path):
    g = se.Gerente(raiz, sincrono=True)
    g.tempo = en.TempoDeJogo(tmp_path / "n.json")
    g.mostrando = "lego"
    peca = _torre(raiz, None).p
    assert g._enfeite(peca, 0.0, 0.0, lambda: 0.0).nivel == 1

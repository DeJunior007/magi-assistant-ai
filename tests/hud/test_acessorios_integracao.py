"""I1 (condessa-acessorios): o jogo aberto → acessório e visual da Condessa (``wired.acessorio_hud``).

Ator falso nos testes de regra; um teste com o ``CondessaAtor`` de verdade e uma Pokébola **sintética**
(quadrado de uma cor no ``tmp_path``): nada de arte de terceiros no repo.
"""
from __future__ import annotations

import types

import pytest
from PySide6.QtGui import QColor, QImage
from wired import acessorio_camada as ac
from wired import acessorio_hud as ah
from wired import condessa_ator as ca
from wired import integration
from wired import visual_pokebola as vp
from wired.emulador import Emulacao

POKE = Emulacao("retroarch:mgba", True)
OUTRO = Emulacao("dolphin", False)


class AtorFalso:
    def __init__(self, arte=()):
        self.arte = set(arte)
        self.acessorio = None
        self.visual = None
        self.trocas = []

    def tem_arte(self, id_):
        return id_ in self.arte

    def definir_acessorio(self, id_):
        self.acessorio = id_
        self.trocas.append(id_)

    def definir_visual(self, fn=None):
        self.visual = fn


def _fn(img):
    return img


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    monkeypatch.delenv("MAGI_NO_ACESSORIOS", raising=False)
    monkeypatch.delenv("MAGI_ACESSORIO", raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


def _acc(ator, disponivel=True):
    return ah.Acessorios(ator, loja=None, visuais={"pokemon": (lambda: disponivel, lambda: _fn)})


def test_pokemon_entra_em_5s_com_a_pokebola_e_sai_em_15s():
    ator = AtorFalso()
    acc = _acc(ator)
    assert acc.atualizar(None, POKE, 0.0) is None
    e = acc.atualizar(None, POKE, 5.0)
    assert e.acessorio == "pokemon" and e.pets == ("pikachu",)
    assert ator.acessorio == "pokemon" and ator.visual is _fn
    acc.atualizar(None, None, 10.0)
    assert ator.acessorio == "pokemon"            # ainda no debounce de saída
    assert acc.atualizar(None, None, 25.0) is None
    assert ator.acessorio is None and ator.visual is None
    assert ator.trocas == ["pokemon", None]       # uma troca por mudança, não por ciclo


def test_sem_pokebola_cai_no_jrpg_sem_visual():
    ator = AtorFalso(arte={"jrpg"})
    acc = _acc(ator, disponivel=False)
    acc.atualizar(None, POKE, 0.0)
    assert acc.atualizar(None, POKE, 5.0).acessorio == "jrpg"
    assert ator.acessorio == "jrpg" and ator.visual is None


def test_outro_emulador_e_steam_pelo_seletor():
    ator = AtorFalso(arte={"aventura", "pokemon"})
    acc = _acc(ator)
    acc.atualizar(None, OUTRO, 0.0)
    assert acc.atualizar(None, OUTRO, 5.0).acessorio == "aventura"
    assert ator.visual is None


def test_magi_no_acessorios_nada(monkeypatch):
    monkeypatch.setenv("MAGI_NO_ACESSORIOS", "1")
    monkeypatch.setenv("MAGI_ACESSORIO", "pokemon")
    ator = AtorFalso()
    acc = _acc(ator)
    for t in (0.0, 5.0, 30.0):
        assert acc.atualizar(None, POKE, t) is None
    assert ator.trocas == [] and ator.visual is None


def test_magi_acessorio_fixa_desde_ja(monkeypatch):
    monkeypatch.setenv("MAGI_ACESSORIO", "pokemon")
    ator = AtorFalso()
    acc = _acc(ator)
    assert ator.acessorio == "pokemon" and ator.visual is _fn   # sem jogo aberto
    acc.atualizar(None, OUTRO, 0.0)
    acc.atualizar(None, OUTRO, 30.0)
    assert ator.acessorio == "pokemon" and ator.visual is _fn


def test_tem_arte_do_pokemon_pela_pokebola(tmp_path):
    ator = AtorFalso()
    acc = ah.Acessorios(ator)                    # VISUAIS de verdade, MAGI_ACESSORIOS_DIR vazio
    assert not acc.tem_arte("pokemon")
    p = vp.caminho()
    p.parent.mkdir(parents=True)
    im = QImage(12, 12, QImage.Format.Format_RGBA8888)
    im.fill(QColor("#e3350d"))
    im.save(str(p))
    assert acc.tem_arte("pokemon") and not acc.tem_arte("witcher")


def test_set_jogo_do_wired_ui():
    ator = AtorFalso()
    w = types.SimpleNamespace(acessorios=_acc(ator))
    integration.WiredUI.set_jogo(w, None, POKE, mono=0.0)
    assert integration.WiredUI.set_jogo(w, None, POKE, mono=5.0).acessorio == "pokemon"
    assert integration.WiredUI.set_jogo(types.SimpleNamespace(acessorios=None), None, POKE) is None


def test_ator_de_verdade_troca_o_pochita(tmp_path):
    p = vp.caminho()
    p.parent.mkdir(parents=True)
    im = QImage(12, 12, QImage.Format.Format_RGBA8888)
    im.fill(QColor("#e3350d"))
    im.save(str(p))
    ator = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([tmp_path / "fora"]))
    antes = ator.imagem_atual()
    acc = ah.Acessorios(ator)
    assert acc.tem_arte("pokemon") and not ator.tem_arte("pokemon")   # só a Pokébola, sem desenhos
    acc.atualizar(None, POKE, 0.0)
    acc.atualizar(None, POKE, 5.0)
    assert ator.acessorio == "pokemon" and ator.pecas_visiveis() == []
    depois = ator.imagem_atual()
    assert depois.size() == antes.size() and depois != antes

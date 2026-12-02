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
from wired import acessorio_regra, integration
from wired import condessa_ator as ca
from wired import visual_pokebola as vp
from wired import visual_recolor as vr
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


def test_pokemon_tem_arte_pelo_casaco_azul_mesmo_sem_pokebola():
    acc = ah.Acessorios(AtorFalso())             # VISUAIS de verdade, MAGI_ACESSORIOS_DIR vazio
    assert not vp.disponivel()
    assert acc.tem_arte("pokemon") and not acc.tem_arte("rdr2")
    assert acc.tem_arte("cyberpunk")             # A3: as cores da Rebecca, só código
    assert acc.tem_arte("witcher")               # W1: o visual do bruxo é só código (o medalhão é de fora)


def test_set_jogo_do_wired_ui():
    ator = AtorFalso()
    w = types.SimpleNamespace(acessorios=_acc(ator), _jogo_debounce=acessorio_regra.Debounce())
    integration.WiredUI.set_jogo(w, None, POKE, mono=0.0)
    assert integration.WiredUI.set_jogo(w, None, POKE, mono=5.0).acessorio == "pokemon"
    w.acessorios = None
    assert integration.WiredUI.set_jogo(w, None, POKE) is None


def _quadro(ator):
    return vp._np(ator.imagem_atual())


def test_ator_de_verdade_casaco_azul_e_pochita(tmp_path):
    ator = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([tmp_path / "fora"]))
    antes = _quadro(ator)
    acc = ah.Acessorios(ator)
    assert not ator.tem_arte("pokemon")          # sem desenhos: só o visual
    acc.atualizar(None, POKE, 0.0)
    acc.atualizar(None, POKE, 5.0)
    assert ator.acessorio == "pokemon" and ator.pecas_visiveis() == []
    sem_bola = _quadro(ator)
    verde = (antes[..., :3] == vr._h("123824")).all(-1)
    assert verde.any() and (sem_bola[verde][:, :3] == vr._h("2f55c0")).all()   # casaco azul
    assert vp.achar_pochita(sem_bola) is not None                              # sem o sprite: Pochita fica
    # com a Pokébola (sintética) o visual novo troca também o Pochita
    p = vp.caminho()
    p.parent.mkdir(parents=True)
    im = QImage(12, 12, QImage.Format.Format_RGBA8888)
    im.fill(QColor("#e3350d"))
    im.save(str(p))
    acc2 = ah.Acessorios(ator)
    acc2.atualizar(None, POKE, 0.0)
    acc2.atualizar(None, POKE, 5.0)
    com_bola = _quadro(ator)
    # o 12×12 ampliado para o lado mínimo: o apagado do idle tem 16 px de largura → 16 + 2
    assert ((com_bola[..., :3] == (0xE3, 0x35, 0x0D)).all(-1)).sum() == 18 * 18

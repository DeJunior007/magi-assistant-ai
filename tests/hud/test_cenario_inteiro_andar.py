"""I6 do SDD ``santuario-cenario-inteiro`` (D3): a troca de andar pela geometria. Com ``troca =
"teletransporte"``, ela vai em areia de glitch com a roupa do Cyberpunk; sem ela, pela borda (escondida
atrás das molduras). Os pets sempre pela borda. O loft SINTÉTICO, relógio injetado."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from wired import condessa_ator as ca
from wired import geometria
from wired import geometria_tema as gt

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_sintetico as sint  # noqa: E402

K = 2560 / 1920
BORDA = geometria.sp.base(sint.GEOMETRIA["borda_pets_x"])


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_TELEPORTE"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


@pytest.fixture
def geo():
    g, erros = gt.ler(sint.GEOMETRIA, "loft-teste")
    assert erros == []
    return g


def _ator(geo, roupa: bool, outra: bool = False) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo)
    a._escala, a._origem = K, (0.0, 0.0)
    a._x, a._piso = geo.pontos["casa"]
    a.player.iniciar(0.0)
    if roupa or outra:
        a.definir_acessorio("pokemon" if outra else "cyberpunk")
        a.definir_visual(lambda im: im.rgbSwapped().convertToFormat(im.format()))
    return a


def test_com_a_roupa_do_cyberpunk_muda_de_andar_em_areia(geo):
    a = _ator(geo, roupa=True)
    assert "varanda" in a.alcanca()
    assert a.ir("varanda") and a.teleportando and not a.em_night_city()   # a geometria diz, não o nome
    mono = 0.0
    while a.teleportando and mono < 5:
        a.tick(mono)
        mono += 1 / 30
    assert a.lugar == "varanda" and not a.na_escada


@pytest.mark.parametrize("outra", [False, True])
def test_sem_a_roupa_vai_pela_borda(geo, outra):
    a = _ator(geo, roupa=False, outra=outra)
    assert "varanda" in a.alcanca()
    assert a.ir("varanda") and not a.teleportando and a._plano
    assert a._plano[0] == (BORDA, (BORDA, "cima"))          # anda até a borda e troca de piso ali
    mono, trocou_em = 0.0, None
    piso = a.posicao[1]
    while (a.andando or a.ocupado) and mono < 120:
        a.tick(mono)
        if a.posicao[1] != piso:
            trocou_em, piso = (trocou_em or a.posicao[0]), a.posicao[1]
        mono += 1 / 30
        assert not a.na_escada and not a.teleportando
    assert trocou_em == BORDA and a.lugar == "varanda"


def test_os_pets_saem_pela_borda_do_tema(geo):
    assert {b.x for b in geo.bordas.values()} == {BORDA}
    assert geo.bordas["lobo"].pisos == ("baixo",)


def test_no_quarto_continua_a_escada():
    a = _ator(geometria.SANTUARIO, roupa=True)
    a.cenario_temas = lambda: ("base",)
    assert a.ir("varanda") and not a.teleportando and a._plano

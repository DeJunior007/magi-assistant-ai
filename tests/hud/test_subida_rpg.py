"""RPG (``wired/subidas/rpg.py``): o d20 que arremessa ou coroa, com a arte de mentira."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ajuda_subidas_magia as aj  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.subidas import rpg  # noqa: E402

T0 = 50.0


@pytest.fixture
def arte(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "rpg", "dado-de-vinte", [aj.cheia(116, 201, (120, 50, 200))] * 19)
    return tmp_path


@pytest.mark.parametrize("sobe", [True, False])
@pytest.mark.parametrize("lado", [-1, 1])
def test_vai_de_um_piso_ao_outro(arte, sobe, lado):
    aj.conferir(rpg.criar(aj.ctx(sobe, lado), T0), T0)


@pytest.mark.parametrize("sobe", [True, False])
def test_interrompida(arte, sobe):
    aj.conferir_interrupcao(lambda: rpg.criar(aj.ctx(sobe), T0), T0)


def test_sem_a_arte_ela_vai_pela_escada(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "vazia")
    assert rpg.criar(aj.ctx(True), T0) is None and rpg.criar(aj.ctx(False), T0) is None


def test_arte_de_outra_medida_nao_vale(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "rpg", "dado-de-vinte", [aj.cheia(40, 40, (90, 200, 220))] * 20)
    assert rpg.criar(aj.ctx(True), T0) is None


@pytest.mark.parametrize("sobe", [True, False])
def test_sem_os_quadros_do_gesto_ainda_vai(arte, sobe):
    aj.conferir(rpg.criar(aj.ctx(sobe, sem_folha=True), T0), T0)


@pytest.mark.parametrize("chance,cena", [(1.0, rpg.Vinte), (0.0, rpg.Arremesso)])
def test_o_dado_decide(arte, monkeypatch, chance, cena):
    monkeypatch.setattr(rpg, "CHANCE_20", chance)
    c = rpg.criar(aj.ctx(True), T0)
    assert type(c) is cena
    aj.conferir(c, T0)


def test_o_20_sai_as_vezes(arte):
    n = sum(type(rpg.criar(aj.ctx(True, semente=s), T0)) is rpg.Vinte for s in range(200))
    assert 25 <= n <= 75

"""JRPG (``wired/subidas/jrpg.py``): o cristal de save que leva ela, com a arte de mentira."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ajuda_subidas_magia as aj  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.subidas import jrpg  # noqa: E402

T0 = 50.0


def _cristal() -> np.ndarray:
    px = np.zeros((223, 125, 4), np.uint8)
    yy, xx = np.mgrid[0:223, 0:125]
    dentro = np.abs(xx - 57) / 28 + np.abs(yy - 76) / 73 < 1
    px[dentro] = aj.cheia(125, 223, (140, 220, 250))[dentro]
    px[180:215, 10:110] = (120, 80, 90, 255)  # o pedestal, que não pode ir junto
    return px


@pytest.fixture
def arte(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "jrpg", "cristal-de-save", [_cristal()])
    aj.gravar(tmp_path, "jrpg", "pintinho-e-cachecol", [aj.cheia(164, 143, (250, 190, 60))] * 12)
    return tmp_path


@pytest.mark.parametrize("sobe", [True, False])
@pytest.mark.parametrize("lado", [-1, 1])
def test_vai_de_um_piso_ao_outro(arte, sobe, lado):
    aj.conferir(jrpg.criar(aj.ctx(sobe, lado), T0), T0)


@pytest.mark.parametrize("sobe", [True, False])
def test_interrompida(arte, sobe):
    aj.conferir_interrupcao(lambda: jrpg.criar(aj.ctx(sobe), T0), T0)


def test_sem_a_arte_ela_vai_pela_escada(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "vazia")
    assert jrpg.criar(aj.ctx(True), T0) is None and jrpg.criar(aj.ctx(False), T0) is None


def test_arte_de_outra_medida_nao_vale(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "jrpg", "cristal-de-save", [aj.cheia(40, 40, (90, 200, 220))] * 20)
    assert jrpg.criar(aj.ctx(True), T0) is None


@pytest.mark.parametrize("sobe", [True, False])
def test_sem_os_quadros_do_gesto_ainda_vai(arte, sobe):
    aj.conferir(jrpg.criar(aj.ctx(sobe, sem_folha=True), T0), T0)


def test_o_pedestal_fica_e_o_pintinho_e_opcional(arte):
    cena = jrpg.criar(aj.ctx(False), T0)
    assert cena.pequeno.h < jrpg.PEDESTAL and not (cena.pequeno.px[..., :3] == (120, 80, 90)).all(-1).any()
    assert cena._ave(cena.AVE + 0.05) and not cena._ave(cena.CHEIO - 0.05)
    (arte / "jrpg" / "pintinho-e-cachecol.png").unlink()
    aj.conferir(jrpg.criar(aj.ctx(False), T0), T0)

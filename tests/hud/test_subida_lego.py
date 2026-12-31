"""Lego (``wired/subidas/lego.py``): o mosaico dela e a torre que some por baixo, com a arte de mentira."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ajuda_subidas_magia as aj  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.subidas import lego  # noqa: E402

T0 = 50.0


@pytest.fixture
def arte(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    px = aj.cheia(107, 299, (250, 180, 60))
    px[:30] = 0
    aj.gravar(tmp_path, "lego", "torre", [px] * 5)
    return tmp_path


@pytest.mark.parametrize("sobe", [True, False])
@pytest.mark.parametrize("lado", [-1, 1])
def test_vai_de_um_piso_ao_outro(arte, sobe, lado):
    aj.conferir(lego.criar(aj.ctx(sobe, lado), T0), T0)


@pytest.mark.parametrize("sobe", [True, False])
def test_interrompida(arte, sobe):
    aj.conferir_interrupcao(lambda: lego.criar(aj.ctx(sobe), T0), T0)


def test_sem_a_arte_ela_vai_pela_escada(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "vazia")
    assert lego.criar(aj.ctx(True), T0) is None and lego.criar(aj.ctx(False), T0) is None


def test_arte_de_outra_medida_nao_vale(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "lego", "torre", [aj.cheia(40, 40, (90, 200, 220))] * 20)
    assert lego.criar(aj.ctx(True), T0) is None


@pytest.mark.parametrize("sobe", [True, False])
def test_sem_os_quadros_do_gesto_ainda_vai(arte, sobe):
    aj.conferir(lego.criar(aj.ctx(sobe, sem_folha=True), T0), T0)


def test_o_mosaico_cobre_ela_e_toda_peca_volta(arte):
    cena = lego.criar(aj.ctx(True), T0)
    blocos = cena.m.blocos
    assert len(blocos) == len(cena.vagas[: len(blocos)]) == len(cena.sai)
    assert len(blocos) * lego.LADO**2 == pytest.approx((aj.corpo().px[..., 3] > 0).sum(), rel=0.12)
    assert max(cena.sai) + cena.VOO <= cena.CLIC  # todas chegaram antes do clique
    # a dela de verdade dá uns 300 blocos (a de mentira é um retângulo cheio): o monte fica mais baixo que ela
    assert cena.vagas[299][1] > -160


def test_a_torre_acelera_e_leva_ela_ate_o_chao(arte):
    cena = lego.criar(aj.ctx(False), T0)
    passos = np.diff(cena.saidas)
    assert (np.diff(passos) <= 1e-9).all() and cena._foram(cena.chao) == pytest.approx(cena.n)
    assert cena._x(cena.n) == cena.ctx.b[0]

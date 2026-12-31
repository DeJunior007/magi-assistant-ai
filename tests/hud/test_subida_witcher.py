"""Witcher (``wired/subidas/witcher.py``): a pedra, as runas e os portais, com a arte de mentira."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ajuda_subidas_magia as aj  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.subidas import witcher  # noqa: E402

T0 = 50.0


@pytest.fixture
def arte(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    px = aj.cheia(101, 165, (130, 110, 140))
    for x0, y0, x1, y1 in witcher.RUNAS:
        px[y0 + 4 : y1 - 4, x0 + 4 : x1 - 6] = (150, 250, 240, 255)
    aj.gravar(tmp_path, "witcher", "lugar-de-poder", [px] * 2)
    return tmp_path


@pytest.mark.parametrize("sobe", [True, False])
@pytest.mark.parametrize("lado", [-1, 1])
def test_vai_de_um_piso_ao_outro(arte, sobe, lado):
    aj.conferir(witcher.criar(aj.ctx(sobe, lado), T0), T0)


@pytest.mark.parametrize("sobe", [True, False])
def test_interrompida(arte, sobe):
    aj.conferir_interrupcao(lambda: witcher.criar(aj.ctx(sobe), T0), T0)


def test_sem_a_arte_ela_vai_pela_escada(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "vazia")
    assert witcher.criar(aj.ctx(True), T0) is None and witcher.criar(aj.ctx(False), T0) is None


def test_arte_de_outra_medida_nao_vale(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "witcher", "lugar-de-poder", [aj.cheia(40, 40, (90, 200, 220))] * 20)
    assert witcher.criar(aj.ctx(True), T0) is None


@pytest.mark.parametrize("sobe", [True, False])
def test_sem_os_quadros_do_gesto_ainda_vai(arte, sobe):
    aj.conferir(witcher.criar(aj.ctx(sobe, sem_folha=True), T0), T0)


def test_sem_runa_na_pedra_nao_tem_portal(arte):
    aj.gravar(arte, "witcher", "lugar-de-poder", [aj.cheia(101, 165, (130, 110, 140))])
    assert witcher.criar(aj.ctx(True), T0) is None


def test_no_portal_so_aparece_o_que_ja_saiu(arte):
    cena = witcher.criar(aj.ctx(True), T0)
    t = cena.CAI + 0.12
    ela = [p for p in cena.pecas(t) if p.px.size and (p.px[..., :3] == aj.ELA).all(-1).any()]
    assert len(ela) == 1 and ela[0].y >= aj.B[1] - witcher.ALTO

"""Sonserina (``wired/subidas/sonserina.py``): o pó de flu, a fuligem e o demiguise, com a arte de mentira."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ajuda_subidas_magia as aj  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.subidas import sonserina  # noqa: E402

T0 = 50.0


@pytest.fixture
def arte(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    px = aj.cheia(218, 138, (60, 50, 80))
    px[60:108, 84:140] = (60, 240, 140, 255)
    aj.gravar(tmp_path, "sonserina", "lareira-de-flu", [px] * 20)
    aj.gravar(tmp_path, "sonserina", "demiguise", [aj.cheia(135, 139, (210, 200, 220))] * 29)
    return tmp_path


@pytest.mark.parametrize("sobe", [True, False])
@pytest.mark.parametrize("lado", [-1, 1])
def test_vai_de_um_piso_ao_outro(arte, sobe, lado):
    aj.conferir(sonserina.criar(aj.ctx(sobe, lado), T0), T0)


@pytest.mark.parametrize("sobe", [True, False])
def test_interrompida(arte, sobe):
    aj.conferir_interrupcao(lambda: sonserina.criar(aj.ctx(sobe), T0), T0)


def test_sem_a_arte_ela_vai_pela_escada(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "vazia")
    assert sonserina.criar(aj.ctx(True), T0) is None and sonserina.criar(aj.ctx(False), T0) is None


def test_arte_de_outra_medida_nao_vale(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    aj.gravar(tmp_path, "sonserina", "lareira-de-flu", [aj.cheia(40, 40, (90, 200, 220))] * 20)
    assert sonserina.criar(aj.ctx(True), T0) is None


@pytest.mark.parametrize("sobe", [True, False])
def test_sem_os_quadros_do_gesto_ainda_vai(arte, sobe):
    aj.conferir(sonserina.criar(aj.ctx(sobe, sem_folha=True), T0), T0)


def test_o_espirro_leva_a_fuligem(arte):
    cena = sonserina.criar(aj.ctx(True), T0)

    def suja(t):
        px = aj.magia._np(cena.quadro(T0 + t).imagem)
        return ((px[..., 3] == 255) & (px[..., :3] == cena.pedra[0]).all(-1)).sum()

    assert suja(cena.PUXA) > 500 and suja(cena.ATCHIM + 0.2) == 0


def test_sem_o_demiguise_so_sobe(arte):
    (arte / "sonserina" / "demiguise.png").unlink()
    assert sonserina.criar(aj.ctx(True), T0) is not None and sonserina.criar(aj.ctx(False), T0) is None

"""Fazenda: as galinhas, a planada e a troca com o espantalho (``wired/subidas/fazenda.py``)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _subida_roca import confere, ctx, dela, interrompe, por_arte  # noqa: E402
from wired.subidas import fazenda as f  # noqa: E402

TROCA, VOO = 3, 1  # sementes: o sorteio do espantalho sai e não sai


@pytest.fixture
def arte(tmp_path, monkeypatch):
    por_arte(tmp_path, monkeypatch, "fazenda", galinha=(2, *f.GALINHA), espantalho=(2, *f.ESPANTALHO))
    return tmp_path / "fazenda"


@pytest.mark.parametrize("sobe,semente,tipo", [
    (True, VOO, f.Voo), (True, TROCA, f.Troca), (False, 0, f.Planar)])
def test_as_tres(arte, sobe, semente, tipo):
    c = ctx(sobe, semente)
    cena = f.criar(c, 0.0)
    assert type(cena) is tipo
    confere(cena, c)
    interrompe(f.criar, ctx(sobe, semente))


def test_sem_arte_ou_outra_arte(arte, tmp_path, monkeypatch):
    (arte / "espantalho.png").unlink()
    assert type(f.criar(ctx(True, TROCA), 0.0)) is f.Voo  # sem o espantalho, as galinhas
    (arte / "galinha.png").unlink()
    assert f.criar(ctx(True), 0.0) is None and f.criar(ctx(False), 0.0) is None
    por_arte(tmp_path / "x", monkeypatch, "fazenda", galinha=(2, 50, 50))
    assert f.criar(ctx(True), 0.0) is None


def test_folha_dela_sem_os_quadros(arte):
    """Uma roupa sem as animações novas: ela vai na pose em que está."""
    def nada(tag, _i):
        raise KeyError(tag)
    c = ctx(True, VOO, nada)
    cena = f.criar(c, 0.0)
    assert dela(cena, f.SOBE + 0.5).any()


def test_na_troca_ela_some_e_o_chapeu_vai(arte):
    c = ctx(True, TROCA)
    cena = f.criar(c, 0.0)
    assert not dela(cena, f.K_BATE).any() and cena.sumida(f.K_BATE)
    assert dela(cena, f.K_VESTE + 0.5).any()

"""Aventura: o elevador do templo e a armadilha (``wired/subidas/aventura.py``)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _subida_roca import confere, ctx, dela, interrompe, por_arte  # noqa: E402
from wired.subidas import aventura as a  # noqa: E402


@pytest.fixture
def arte(tmp_path, monkeypatch):
    por_arte(tmp_path, monkeypatch, "aventura", idolo=(2, *a.QUADRO))
    return tmp_path / "aventura"


@pytest.mark.parametrize("sobe,tipo", [(True, a.Elevador), (False, a.Armadilha)])
def test_sobe_e_desce(arte, sobe, tipo):
    c = ctx(sobe)
    cena = a.criar(c, 0.0)
    assert type(cena) is tipo
    confere(cena, c)
    interrompe(a.criar, ctx(sobe))


def test_sem_arte(arte):
    (arte / "idolo.png").unlink()
    assert a.criar(ctx(True), 0.0) is None and a.criar(ctx(False), 0.0) is None


def test_o_pedestal_nasce_e_some_no_chao(arte):
    """No começo e no fim, nem coluna nem ídolo; no alto, a coluna passa do piso de cima."""
    for sobe in (True, False):
        cena = a.criar(ctx(sobe), 0.0)
        assert cena._altura(0.0) <= -a.FRENTE and cena._altura(cena.duracao) <= -a.FRENTE
        assert cena._coluna(0, 970, cena._altura(cena.duracao)) == []
        assert cena.alto > 970 - 543 + 50
    assert cena._idolo(0, 970 + a.FUNDO).px.size == 0


def test_ela_fica_no_ar_quando_a_coluna_cai(arte):
    cena = a.criar(ctx(False), 0.0)
    assert cena._altura(a.D_FUNDO + 0.2) == pytest.approx(a.BAIXINHO)
    no_ar = dela(cena, a.D_FUNDO + 0.1)
    assert no_ar[:543].any() and not no_ar[543:].any()

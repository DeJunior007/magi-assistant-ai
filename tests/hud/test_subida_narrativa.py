"""Narrativa: o livro, a frase e o "FIM" (``wired/subidas/narrativa.py``)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _subida_roca import confere, ctx, dela, interrompe, por_arte  # noqa: E402
from wired.subidas import narrativa as n  # noqa: E402


@pytest.fixture
def arte(tmp_path, monkeypatch):
    por_arte(tmp_path, monkeypatch, "narrativa", livros=(4, *n.LIVRO), diario_e_pena=(2, *n.DIARIO))
    return tmp_path / "narrativa"


@pytest.mark.parametrize("sobe,tipo", [(True, n.Mergulho), (False, n.Engolida)])
def test_sobe_e_desce(arte, sobe, tipo):
    c = ctx(sobe)
    cena = n.criar(c, 0.0)
    assert type(cena) is tipo
    confere(cena, c)
    interrompe(n.criar, ctx(sobe))


def test_sem_arte(arte):
    (arte / "diario-e-pena.png").unlink()
    assert n.criar(ctx(True), 0.0) is not None and n.criar(ctx(False), 0.0) is None
    (arte / "livros.png").unlink()
    assert n.criar(ctx(True), 0.0) is None


def test_a_frase_se_le_nos_dois_sentidos_e_chega_antes_dela(arte):
    assert set(n.FRASE) - {" "} <= set(n.LETRAS) and all(len(b) == 35 for b in n.LETRAS.values())
    assert n.VOA + len(n.FRASE) * n.PASSO_LETRA + n.VOO <= n.SAI + 0.1
    c = ctx(True)
    assert n.criar(c, 0.0).frase == n.FRASE
    c.lado = 1
    assert n.criar(c, 0.0).frase == n.FRASE[::-1]


def test_some_na_linha_da_pagina(arte):
    """Mergulhando, nada dela passa da tinta; depois, só texto."""
    cena = n.criar(ctx(True), 0.0)
    ela = dela(cena, (n.CAI + n.SUMIU) / 2 + 0.05)
    assert ela.any() and not ela[970:].any()
    assert not dela(cena, n.VOA + 0.5).any() and cena.sumida(n.VOA + 0.5)

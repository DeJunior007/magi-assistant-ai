"""Sobrevivência: o lampião, o escuro e os olhos (``wired/subidas/sobrevivencia.py``)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _subida_roca import confere, ctx, dela, interrompe, por_arte  # noqa: E402
from wired.subidas import sobrevivencia as s  # noqa: E402


@pytest.fixture
def arte(tmp_path, monkeypatch):
    por_arte(tmp_path, monkeypatch, "sobrevivencia", lampiao=(4, *s.LAMPIAO))
    return tmp_path / "sobrevivencia"


@pytest.mark.parametrize("sobe,tipo", [(True, s.Subir), (False, s.Descer)])
def test_sobe_e_desce(arte, sobe, tipo):
    c = ctx(sobe)
    cena = s.criar(c, 0.0)
    assert type(cena) is tipo
    confere(cena, c)
    interrompe(s.criar, ctx(sobe))


def test_sem_arte(arte):
    (arte / "lampiao.png").unlink()
    assert s.criar(ctx(True), 0.0) is None and s.criar(ctx(False), 0.0) is None


@pytest.mark.parametrize("apagoes", [
    ((s.A1, s.L1), (s.A2, s.L2), (s.A3, s.L3)), ((s.D_A1, s.D_L1), (s.D_A2, s.D_L2))])
def test_nunca_pisca_mais_de_tres_vezes_por_segundo(apagoes):
    for (a0, l0), (a1, _l1) in zip(apagoes, apagoes[1:], strict=False):
        assert a1 - a0 > 0.4 and l0 - a0 > 0.2 and a1 - l0 > 0.2


def test_no_ultimo_apagao_so_os_olhos(arte):
    """No breu, nada dela além de uns poucos px; quando acende, ela está lá em cima."""
    cena = s.criar(ctx(True), 0.0)
    assert dela(cena, (s.A3 + s.L3) / 2).sum() < 600 and cena.sumida(s.A3 + 0.3)
    acesa = dela(cena, s.L3 + 0.2)
    assert acesa[:560].sum() > 5000 and not acesa[560:].any()

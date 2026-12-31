"""O motor comum das subidas por tema (``subidas.base``): tempo, interrupção, camadas e a volta à escada."""
from __future__ import annotations

import numpy as np
import pytest
from wired import santuario_generos as sg
from wired import subidas
from wired.subida_carta import ALFA, Corpo
from wired.subidas import base


def _px(w: int, h: int, cor=(200, 10, 10, 255)) -> np.ndarray:
    a = np.zeros((h, w, 4), np.uint8)
    a[:] = cor
    return a


def _ctx() -> base.Ctx:
    parada = Corpo(_px(10, 20), (5, 20))
    return base.Ctx((50, 200), (30, 80), parada, lambda tag, i: parada, np.random.default_rng(1), -1, True)


class _Elevador(base.Cena):
    def __init__(self, ctx, t0=100.0):
        super().__init__(ctx, t0, duracao=3.0, entra=2.0, some=1.0, volta_ate=0.5)

    def pecas(self, t):
        if t < 1.0:
            return [self.ela(self.ctx.parada, self.ctx.a)]
        if t < 2.0:
            return [self.ela(self.ctx.parada, (40, 140), frente=True), base.Peca(_px(4, 4), 38, 150, 0.5)]
        return [self.ela(self.ctx.parada, self.ctx.b)]


def test_o_tempo_e_as_camadas():
    c = _Elevador(_ctx())
    assert c.por_tema and not c.sumida(100.5) and c.sumida(101.5) and c.chegando(102.0) and c.acabou(103.0)
    q = c.quadro(100.0)
    assert (q.x, q.y) == (45, 180) and not base.magia._np(c.cartas(100.0))[..., 3].any()
    c.quadro(101.5)
    frente = base.magia._np(c.cartas(101.5))
    assert set(np.unique(frente[..., 3])) == {0, ALFA}
    assert not base.magia._np(c.quadro(101.5).imagem)[..., 3].any()  # no ar ela é da camada da frente


def test_interrompida_cedo_volta_e_tarde_corre():
    c = _Elevador(_ctx())
    c.interromper(100.3)
    assert c.voltou and c.acabou(100.6)
    c = _Elevador(_ctx())
    c.interromper(101.0)
    assert not c.voltou and c.acabou(101.0 + 2.0 / base.PRESSA + 0.01)


def test_tempos_fora_de_ordem_e_arte_ausente(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        base.Cena(_ctx(), 0.0, duracao=1.0, entra=2.0, some=0.5, volta_ate=0.1)
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path / "generos")
    assert base.arte("jrpg", "cristal-de-save") is None


def test_a_tabela_so_tem_genero_com_modulo():
    for g in subidas.SUBIDAS:
        assert g == "cartas" or callable(__import__(f"wired.subidas.{g}", fromlist=["criar"]).criar)

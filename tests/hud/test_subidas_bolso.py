"""O objeto da subida é o do quarto: vai para o bolso em areia e volta (``subidas.bolso``)."""

from __future__ import annotations

import numpy as np
import pytest
from wired import santuario_enfeites as se
from wired import santuario_generos as sg
from wired import subidas
from wired.subida_carta import Corpo
from wired.subidas import bolso
from wired.subidas.base import Cena, Ctx

A, B = (300, 500), (200, 200)
FIM = 2.0


def _corpo(cor=200) -> Corpo:
    px = np.zeros((60, 40, 4), np.uint8)
    px[5:, 5:35] = (cor, 40, 60, 255)
    return Corpo(px, (20, 60))


class _Sobe(Cena):
    usa, leva = ("dado",), ("ave",)

    def __init__(self, ctx, t0):
        super().__init__(ctx, t0, duracao=FIM, entra=1.2, some=0.8, volta_ate=0.5)

    def pecas(self, t):
        return [self.ela(self.ctx.parada, self.ctx.b if t >= self.entra else self.ctx.a)]


def _monta(objetos=("dado",), bichos=("ave",), gesto=lambda lado: [_corpo(90)]):
    ctx = Ctx(A, B, _corpo(), lambda tag, i: _corpo(), np.random.default_rng(3), -1, True)
    px = np.zeros((30, 30, 4), np.uint8)
    px[:] = (10, 200, 30, 255)
    return bolso.NoBolso(_Sobe(ctx, 10.0), ctx, 10.0, [bolso.Objeto(n, px, 60, 460) for n in objetos],
                         list(bichos), gesto)


def _anda(tp, ate, de=10.0, passo=1 / 30):
    """O relógio como no HUD: sem pular a hora em que a cena acaba."""
    for k in range(round((ate - de) / passo) + 1):
        tp.acabou(de + k * passo)
    return ate


T1 = 10.0 + bolso.PUXA_S


def test_puxa_antes_da_cena_e_devolve_depois():
    tp = _monta()
    assert tp.nivel("dado", 10.0) == 1 and not tp.chegando(10.0)
    niveis = [tp.nivel("dado", 10.0 + k / 30) for k in range(round(bolso.PUXA_S * 30))]
    assert niveis == sorted(niveis, reverse=True) and niveis[-1] == 0
    assert tp.nivel("dado", _anda(tp, T1 + 1.0)) == 0        # no bolso a cena toda
    fim = _anda(tp, T1 + FIM + 0.05)
    assert not tp.acabou(fim) and tp.chegando(fim) and tp.nivel("dado", fim) == 0
    fim = _anda(tp, fim + bolso.PUXA_S, fim)
    assert tp.acabou(fim) and tp.nivel("dado", fim) == 1 and not tp.voltou


def test_a_cena_so_conta_com_o_bolso_fechado():
    tp = _monta()
    assert tp.cena.tempo(T1) == pytest.approx(0) and tp.cena.tempo(T1 + 0.7) == pytest.approx(0.7)


def test_o_bicho_some_quando_a_cena_comeca():
    tp = _monta()
    assert tp.nivel("ave", T1 - 0.01) == 1 and tp.nivel("ave", _anda(tp, T1 + bolso.BICHO_S + 0.01)) == 0
    assert tp.nivel("outro", T1 + 1) == 1


def test_so_bicho_nao_puxa_nada():
    tp = _monta(objetos=())
    assert tp.t1 == 10.0 and tp.nivel("ave", 10.5) == 0
    assert tp.acabou(_anda(tp, 10.0 + FIM + 0.05)) and tp.nivel("ave", 10.0 + FIM + 0.05) == 1


def test_interrompida_puxando_desfaz_e_ela_fica():
    tp = _monta()
    tp.interromper(10.8)
    assert tp.voltou and not tp.acabou(10.85) and not tp.chegando(10.85)
    assert tp.acabou(11.3) and tp.nivel("dado", 11.3) == 1


@pytest.mark.parametrize(("quando", "voltou"), [(0.3, True), (0.9, False)])
def test_interrompida_na_cena_ainda_devolve(quando, voltou):
    tp = _monta()
    tp.interromper(_anda(tp, T1 + quando))
    fim = _anda(tp, T1 + FIM + bolso.PUXA_S, T1 + quando)
    assert tp.voltou is voltou and tp.acabou(fim) and tp.nivel("dado", fim) == 1


def test_a_areia_vai_do_objeto_ao_bolso_na_cor_dele():
    tp = _monta()
    longe = []
    for t in (0.45, 0.8, 1.1):
        im, qd = tp.cartas(10.0 + t), tp.quadro(10.0 + t)
        a = np.frombuffer(im.convertToFormat(im.Format.Format_RGBA8888).constBits(), np.uint8).reshape(
            im.height(), -1, 4)
        ys, xs = np.nonzero(a[..., 3])
        assert len(xs) and (a[ys, xs, 1] > 150).all()
        longe.append(xs.mean() + qd.x)
    assert longe == sorted(longe) and longe[0] < A[0]


def test_sem_o_gesto_na_folha_ela_fica_parada():
    tp = _monta(gesto=lambda lado: [])
    assert not tp.quadro(10.6).imagem.isNull()


# ---------------------------------------------------------------- o enfeite


class _Folha:
    tags = {"laco": [0]}
    duracoes = [0.2]

    def __init__(self):
        from PySide6.QtGui import QImage
        im = QImage(20, 20, QImage.Format.Format_ARGB32_Premultiplied)
        im.fill(0xFF00FF00)
        self.quadros = [im]

    def tamanho(self):
        return 20, 20


@pytest.fixture
def enfeite():
    d = sg.DefEnfeite.__new__(sg.DefEnfeite)
    for k, v in {"nome": "dado", "vaga": next(v for v in sg.VAGAS if v != "ceu-alto"), "plano": "atras",
                 "vezes": (), "niveis": (), "luz": None, "brilho": None, "caixa": None}.items():
        object.__setattr__(d, k, v)
    return se.Enfeite(se.Peca(d, _Folha(), (0, 0, 20, 20)), 0.0, surgir=False)


def test_o_enfeite_some_no_bolso_e_volta(enfeite):
    e, nivel = enfeite, [1.0]
    assert e.no_lugar(1.0)
    e.guardar(lambda mono: nivel[0])
    assert e.ocupado_por == "ela" and not e.no_lugar(1.0) and e._estado(1.0)[2] is None
    nivel[0] = 0.0
    assert e._estado(1.1)[2] == 0.0 and e.tick(1.1, None)[0]
    nivel[0] = None
    assert e._estado(1.2)[2] is None and e.no_lugar(1.2) and e.ocupado_por is None


def test_bolso_com_erro_devolve_o_enfeite(enfeite):
    enfeite.guardar(lambda mono: 1 / 0)
    assert enfeite._estado(1.0)[2] is None and enfeite.no_lugar(1.0)


def test_todos_os_generos_e_a_noite():
    assert len(subidas.SUBIDAS) == 15 and set(subidas.SUBIDAS.values()) == {0.75}
    assert {"sobrevivencia"} == subidas.SO_DE_NOITE

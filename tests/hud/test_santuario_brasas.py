"""L3 do santuário: as fagulhas e a fumaça do braseiro aceso (``santuario_brasas``)."""

from __future__ import annotations

import random
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria as geo_mod
from wired import santuario_brasas as sb
from wired import santuario_pontos as sp
from wired import tela_santuario as ts

QHD = 2560 / 1920


@pytest.fixture
def ator() -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo_mod.SANTUARIO)
    a._escala, a._origem = QHD, (0.0, 0.0)
    return a


def _brasas(a):
    els = a.elementos()
    br = next(e for e in els if isinstance(e, cp.Braseiro))
    return els, br, [e for e in els if isinstance(e, sb.Fumaca | sb.Fagulhas)]


def test_vem_logo_depois_do_braseiro_e_so_as_fagulhas_brilham(ator):
    els, br, (fum, fag) = _brasas(ator)
    i = els.index(br)
    assert els[i + 1] is fum and els[i + 2] is fag
    assert fum.camada == fag.camada == br.camada == "cima"
    assert ts.TelaSantuario._tem_luz_propria(fag) and not ts.TelaSantuario._tem_luz_propria(fum)


def test_aceso_solta_fagulhas_que_sobem_e_fumaca_e_apagado_nada(ator):
    ator.diretor = SimpleNamespace(fogo_aceso=False)
    _els, br, (fum, fag) = _brasas(ator)
    fag.br.rng = random.Random(4)
    for i in range(60):
        br.tick(i * 0.1, None)
        assert fum.tick(i * 0.1, None)[0] is False and fag.tick(i * 0.1, None)[0] is False
    assert fag.br.prazo(6.0) >= 6.0 + sb.ESPERA - 1e-6
    ator.diretor = SimpleNamespace(fogo_aceso=True)
    alturas, fumaca = [], 0
    for i in range(60, 160):
        br.tick(i * 0.1, None)
        fum.tick(i * 0.1, None)
        fag.tick(i * 0.1, None)
        alturas += [y for _x, y, _d, _c in fag.br.celulas_fagulhas()]
        fumaca = max(fumaca, len(fag.br.celulas_fumaca()))
    assert br.nivel == cp.FOGO_PASSOS
    assert alturas and min(alturas) < sb.CARVAO[1] - 30  # sobem
    assert all(y <= sb.CARVAO[1] + 4 for y in alturas)
    assert fumaca >= 6 and all(y < sp.BRASEIRO_CHAMA[1] for _x, y, _d, _g in fag.br.celulas_fumaca())
    assert len(fag.br.fagulhas) <= sb.MAX_FAGULHAS


def test_o_vento_da_tela_deita_a_fumaca(ator):
    class Rajada:
        def forca(self, _t):
            return 2.0

    def media_x(vento) -> float:
        a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo_mod.SANTUARIO)
        a.diretor = SimpleNamespace(fogo_aceso=True)
        _els, br, (fum, _fag) = _brasas(a)
        br.nivel = cp.FOGO_PASSOS
        fum.br.rng, fum.vento = random.Random(1), vento
        assert fum.quer_vento is (vento is None)
        for i in range(80):
            fum.tick(i * 0.1, None)
        xs = [x for x, _y, _d, _g in fum.br.celulas_fumaca()]
        return sum(xs) / len(xs)

    assert media_x(Rajada()) > media_x(None) + 8


def test_pinta_so_os_pixels_e_repinta_o_antes_e_o_depois(ator):
    ator.diretor = SimpleNamespace(fogo_aceso=True)
    _els, br, (fum, fag) = _brasas(ator)
    fag.br.rng = random.Random(7)
    br.nivel = cp.FOGO_PASSOS
    antes = None
    for i in range(40):
        fag.tick(i * 0.1, None)
        mudou, _ = fum.tick(i * 0.1, None)
        if mudou and antes is not None:
            (r,) = fum.rects()
            assert r.contains(antes)
        antes = sb._caixa(fum._cels)
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    p.scale(QHD, QHD)
    fum.paint(p, 4.0, None)
    fag.paint(p, 4.0, None)
    p.end()
    pintados = {(x, y) for x, y, *_ in fum._cels + fag._cels}
    assert pintados
    x, y = next(iter(pintados))
    assert img.pixelColor(x, y) != QColor("#000000")
    assert img.pixelColor(10, 10) == QColor("#000000")

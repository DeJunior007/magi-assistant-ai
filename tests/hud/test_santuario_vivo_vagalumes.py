"""P2 do santuário vivo: os vagalumes (I10; design §7).

De dia nenhum acende e nada repinta (o prazo é longe); à noite no máximo 3 à vista juntos, cada um na sua
zona; nenhum "pixel" sobre as molduras (nem com deslocamento) nem sob o balão; o mesmo ``rng`` dá a mesma
simulação e as pétalas não mudam por causa deles; ao amanhecer apagam um a um; ligados na ``TelaSantuario``
no plano do ambiente."""

from __future__ import annotations

import random
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QGuiApplication
from wired import geometria, santuario, santuario_pontos
from wired import santuario_particulas as sp
from wired import tela_santuario as ts

DIA = SimpleNamespace(lights=0.0)
NOITE = SimpleNamespace(lights=0.8)
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture(autouse=True)
def _desl():
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_deslocamento(0, 0)


def _vagalumes(seed: int, **kw) -> list[sp.VagaVagalume]:
    return [e for e in sp.criar(None, geometria.SANTUARIO, rng=random.Random(seed), **kw)
            if isinstance(e, sp.VagaVagalume)]


def _rodar(els, de: float, ate: float, sky) -> tuple[int, list]:
    """Ticks no prazo (como o palco): (ticks que repintam, retângulos sujos)."""
    mono, mud, sujos = de, 0, []
    while mono < ate:
        m, prazo = False, float("inf")
        for e in els:
            a, b = e.tick(mono, sky)
            prazo = min(prazo, b)
            if a:
                m = True
                sujos += e.rects()
        mud += m
        mono = max(prazo, mono + 1e-3)
    return mud, sujos


def test_de_dia_nenhum_aceso_e_nada_repinta():
    els = _vagalumes(1)
    vg = els[0].vg
    assert len(els) == len(sp.ZONAS_VAGALUME) == 4
    mono, ticks = 10.0, 0
    while mono < 610.0:
        prazo = float("inf")
        for e in els:
            mudou, b = e.tick(mono, DIA)
            assert not mudou and not e.rects()
            prazo = min(prazo, b)
        assert vg.acesos() == 0
        assert prazo >= mono + sp.ESPERA_DIA - 1e-6
        mono, ticks = prazo, ticks + 1
    assert ticks <= 600 / sp.ESPERA_DIA + 2


def test_a_noite_no_maximo_3_acesos_cada_um_na_sua_zona():
    els = _vagalumes(2)
    vg = els[0].vg
    mono, max_juntos, ja = 10.0, 0, set()
    while mono < 610.0:
        for e in els:
            e.tick(mono, NOITE)
        n = vg.acesos()
        assert n <= 3
        max_juntos = max(max_juntos, n)
        for i, vs in enumerate(vg.vistos):
            if vs.cels:
                ja.add(i)
                zx, zy, zw, zh = sp.ZONAS_VAGALUME[i]
                for x, y, d, _ in vs.cels:
                    assert zx <= x and x + d <= zx + zw and zy <= y and y + d <= zy + zh, (i, x, y)
        mono += sp.PASSO
    assert max_juntos >= 2 and ja == {0, 1, 2, 3}


def test_nada_sobre_as_molduras_nem_sob_o_balao():
    m = sp.mascara_molduras()
    assert m is not None
    for zx, zy, zw, zh in sp.ZONAS_VAGALUME:
        assert zx >= santuario_pontos.BORDA_ESQ and not m[zy:zy + zh, zx:zx + zw].any()
    els = _vagalumes(3)
    vg, vistas = els[0].vg, 0
    for k, desl in enumerate(((0, 0), (3, 2), (-1, -49), (1, 80), (-20, 300))):
        santuario.definir_deslocamento(*desl)
        mono = 50.0 + 200 * k
        while mono < 50.0 + 200 * k + 90.0:
            for e in els:
                e.tick(mono, NOITE)
            for vs in vg.vistos:
                for x, y, d, _ in vs.cels:
                    sx, sy = x + desl[0], y + desl[1]
                    assert not m[sy:sy + d, sx:sx + d].any(), (desl, x, y)
                    vistas += 1
            mono += sp.PASSO
    assert vistas > 1000
    santuario.definir_deslocamento(0, 0)
    balao = QRectF(sp.K * 700, sp.K * 600, sp.K * 1400, sp.K * 300)  # cobre as 3 zonas de baixo
    els = [e for e in sp.criar(None, geometria.SANTUARIO, rng=random.Random(4), balao=lambda: balao)
           if isinstance(e, sp.VagaVagalume)]
    vg, cima = els[0].vg, 0
    mono = 10.0
    while mono < 200.0:
        for e in els:
            e.tick(mono, NOITE)
        for vs in vg.vistos:
            assert all(y < 590 for _, y, _, _ in vs.cels)
            cima += len(vs.cels)
        mono += sp.PASSO
    assert cima


def test_deterministico_e_nao_muda_as_petalas():
    def estado(seed):
        els = sp.criar(None, geometria.SANTUARIO, rng=random.Random(seed))
        _rodar(els, 10.0, 130.0, NOITE)
        vg = next(e.vg for e in els if isinstance(e, sp.VagaVagalume))
        s = els[0].sis
        return ([vs.chave for vs in vg.vistos], [(v.x, v.y, v.nivel) for v in vg.vagalumes],
                [None if p is None else (p.x, p.y, p.estado) for p in s.petalas])

    def petalas(seed):
        els = sp.criar(None, geometria.SANTUARIO, rng=random.Random(seed), vagalumes=False)
        _rodar(els, 10.0, 130.0, NOITE)
        return [None if p is None else (p.x, p.y, p.estado) for p in els[0].sis.petalas]

    a, b, c = estado(11), estado(11), estado(12)
    assert a == b and a[:2] != c[:2]
    assert a[2] == petalas(11)


def test_ao_amanhecer_apagam_um_a_um():
    els = _vagalumes(5)
    vg = els[0].vg
    mono = 10.0
    while mono < 70.0:
        for e in els:
            e.tick(mono, NOITE)
        mono += sp.PASSO
    ligados = []
    for lights in (0.75, 0.68, 0.6, 0.53, 0.47, 0.4, 0.0):  # noite 0,86 … 0
        sky = SimpleNamespace(lights=lights)
        fim = mono + 20.0
        while mono < fim:
            for e in els:
                e.tick(mono, sky)
            mono += sp.PASSO
        n = sp._cp.noite(sky)
        acesos = [i for i, v in enumerate(vg.vagalumes) if v.nivel > 0 or v.aceso]
        assert all(n > sp.LIMIAR_NOITE[i] for i in acesos)
        ligados.append(sum(1 for t in sp.LIMIAR_NOITE if n > t))
    assert ligados == sorted(ligados, reverse=True) and ligados[-1] == 0 and vg.acesos() == 0
    mud, _ = _rodar(els, mono, mono + 60.0, DIA)
    assert mud == 0


def test_repinturas_a_noite():
    els = _vagalumes(6)
    mud, sujos = _rodar(els, 100.0, 400.0, NOITE)
    por_s = mud / 300.0
    area = sum(r.width() * r.height() for r in sujos) / max(len(sujos), 1)
    print(f"vagalumes: {por_s:.1f} repinturas/s, {area:.0f} px² (base 1920) por retângulo")
    assert 0 < por_s <= 10.0 + 1e-6
    assert area < 300


def test_ligados_na_tela():
    t = ts.TelaSantuario()
    vgs = [e for e in t.palco.elementos if isinstance(e, sp.VagaVagalume)]
    assert len(vgs) == 4 and all(ts.plano(e) == "ambiente" for e in vgs)
    assert sum(isinstance(e, sp.Vaga) for e in t.palco.elementos) == sp.MAX_PETALAS

"""P1 do santuário vivo: as pétalas da sakura (I9; design §7 e §8).

Nenhuma pétala sobre as molduras (nem com deslocamento), nem sob o balão; o mesmo ``rng`` dá a mesma
simulação; sem pétala viva o prazo é o próximo nascimento e nada repinta; os retângulos e a pintura andam
com o plano do ambiente; os pousos no chão ficam fora das vagas ocupadas; ≤ 10 repinturas/s."""

from __future__ import annotations

import random

import numpy as np
import pytest
from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import geometria, santuario, santuario_pontos, vivo_tecnica
from wired import santuario_particulas as sp
from wired import tela_santuario as ts

QHD = QSize(2560, 1440)
S = QHD.width() / 1920
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture(autouse=True)
def _desl():
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_deslocamento(0, 0)


def _rodar(els, de: float, ate: float) -> tuple[int, int, list]:
    """Ticks no prazo (como o palco): (ticks, ticks que repintam, retângulos sujos)."""
    mono, ticks, mud, sujos = de, 0, 0, []
    while mono < ate:
        m, prazo = False, float("inf")
        for e in els:
            a, b = e.tick(mono, None)
            prazo = min(prazo, b)
            if a:
                m = True
                sujos += e.rects()
        ticks += 1
        mud += m
        mono = max(prazo, mono + 1e-3)
    return ticks, mud, sujos


def test_nada_sobre_as_molduras():
    m = sp.mascara_molduras()
    assert m is not None and m.shape == (1440, 2560) and m[:, :700].mean() > 0.5
    els = sp.criar(None, geometria.SANTUARIO, rng=random.Random(3), vagalumes=False)
    sis = els[0].sis
    vistas = 0
    for k, desl in enumerate(((0, 0), (3, 2), (-1, -49), (1, 80))):
        santuario.definir_deslocamento(*desl)
        mono = 50.0 + 200 * k
        ate = mono + 120.0
        while mono < ate:
            for e in els:
                e.tick(mono, None)
            for vs in sis.vistos:
                for x, y, d, _ in vs.cels:
                    sx, sy = x + desl[0], y + desl[1]
                    assert not m[sy:sy + d, sx:sx + d].any(), (desl, x, y)
                    assert x >= santuario_pontos.BORDA_ESQ
                    vistas += 1
            mono += sp.PASSO
    assert vistas > 1000
    # na tela: os pixels pintados das pétalas não caem em pixel opaco das molduras
    santuario.definir_deslocamento(0, 2)
    img = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.translate(0, 2)
    p.scale(S, S)
    for e in els:
        e.tick(1000.0, None)
        e.paint(p, 1000.0, None)
    p.end()
    a = np.frombuffer(img.constBits(), np.uint8).reshape(1440, 2560, 4)[..., 3] > 0
    assert a.sum() > 20
    assert not (a & m).any()


def test_some_atras_do_balao():
    balao = QRectF(sp.K * 700, sp.K * 170, sp.K * 1400, sp.K * 300)  # cobre a copa e o corrimão
    els = sp.criar(None, geometria.SANTUARIO, rng=random.Random(4), vagalumes=False, balao=lambda: balao)
    sis = els[0].sis
    mono = 30.0
    while mono < 90.0:
        for e in els:
            e.tick(mono, None)
        for vs in sis.vistos:
            assert all(y >= 470 for _, y, _, _ in vs.cels)
        mono += sp.PASSO


def test_deterministico_com_o_mesmo_rng():
    def estado(seed):
        els = sp.criar(None, geometria.SANTUARIO, rng=random.Random(seed))
        _rodar(els, 10.0, 70.0)
        s = els[0].sis
        return [vs.chave for vs in s.vistos], [None if p is None else (p.x, p.y, p.estado) for p in s.petalas]

    a, b, c = estado(11), estado(11), estado(12)
    assert a == b and any(k is not None for k in a[0])
    assert a != c


def test_sem_petala_viva_prazo_no_proximo_nascimento_e_nada_repinta():
    vento = vivo_tecnica.Vento(random.Random(0), primeira=(900.0, 900.0))  # sem rajada por perto
    els = sp.criar(None, geometria.SANTUARIO, rng=random.Random(5), vagalumes=False, vento=vento)
    sis = els[0].sis
    _rodar(els, 100.0, 101.0)
    sis.petalas = [None] * sp.MAX_PETALAS
    sis.prox_nascer = sis.t + 3.0
    mono = 101.1
    for e in els:
        e.tick(mono, None)  # some o que estava à vista (repinta uma vez)
    nasce = sis.prox_nascer
    for e in els:
        mudou, prazo = e.tick(mono + 0.05, None)
        assert not mudou and not e.rects()
        assert prazo == pytest.approx(nasce, abs=0.11)
    m = mono + 0.2
    while m < nasce - 0.15:
        assert not any(e.tick(m, None)[0] for e in els)
        m += 0.3
    _, mud, _ = _rodar(els, nasce + 0.05, nasce + 0.5)
    assert mud >= 1 and sis.vivas() == 1


def test_andam_com_o_ambiente():
    t = ts.TelaSantuario()
    vagas = [e for e in t.palco.elementos if isinstance(e, sp.Vaga)]
    assert len(vagas) == sp.MAX_PETALAS and all(ts.plano(e) == "ambiente" for e in vagas)
    t.palco.tick(40.0)
    vivas = [e for e in vagas if e.rects()]
    assert vivas

    def cena():
        img = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        p.setClipRect(img.rect())
        p.scale(S, S)
        t.paint_scene(p, None, 40.0, S)
        p.end()
        return np.frombuffer(img.constBits(), np.uint8).reshape(1440, 2560, 4).copy()

    c0 = cena()
    santuario.definir_deslocamento(3, 0)
    c3 = cena()
    assert c0[..., 3].any()
    x0, y0 = round(ts.QUARTO.left() * S) + 3, round(ts.QUARTO.top() * S)
    x1, y1 = round(ts.QUARTO.right() * S) - 3, round(ts.QUARTO.bottom() * S)
    assert np.array_equal(c3[y0:y1, x0 + 3:x1 + 3], c0[y0:y1, x0:x1])
    for e in vivas:
        assert all(t.no_plano(r) == r.translated(3 / S, 0) for r in e.rects())


def test_pousos_fora_das_vagas_e_repinturas_por_segundo():
    geo = geometria.SANTUARIO
    itens = [(lo / sp.K, hi / sp.K) for _, lo, hi in geo.faixas_ocupadas("baixo")]
    els = sp.criar(None, geo, rng=random.Random(8), vagalumes=False)
    sis = els[0].sis
    mono, pousos, corrimao = 20.0, 0, 0
    while mono < 620.0:
        for e in els:
            e.tick(mono, None)
        for p in sis.petalas:
            if p is not None and p.estado == "pousada" and p.t and p.espera > 1.0:
                meio = p.x + 2 * p.px
                if p.pe() > 900:
                    assert not any(lo - 1 <= meio <= hi + 1 for lo, hi in itens), meio
                    pousos += 1
                else:
                    assert p.pe() == pytest.approx(sp.CORRIMAO[2])
                    corrimao += 1
        mono += sp.PASSO
    assert pousos and corrimao
    ticks, mud, sujos = _rodar(sp.criar(None, geo, rng=random.Random(9), vagalumes=False), 100.0, 400.0)
    por_s = mud / 300.0
    area = sum(r.width() * r.height() for r in sujos) * S * S / max(mud, 1)
    print(f"pétalas: {por_s:.1f} repinturas/s, {area:.0f} px² do dispositivo por repintura")
    assert por_s <= 10.0 + 1e-6
    assert area < 4000

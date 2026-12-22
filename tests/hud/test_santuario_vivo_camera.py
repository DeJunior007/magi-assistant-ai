"""V1 do santuário vivo: a câmera (SDD specs/santuario-vivo, §4, D2 e D3).

Parada, nenhum passo (e nenhum prazo); numa travessia dela pelo andar, ≤ 7 passos de 1 px; com o mouse, a
câmera segue e volta 2 s depois que ele sai; nunca passa da folga; ≤ 10 passos por segundo."""

from __future__ import annotations

import itertools
import math
import random

import pytest
from PySide6.QtCore import QPointF, QSize
from PySide6.QtGui import QGuiApplication
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import santuario_camera as sc
from wired import santuario_pontos as SP
from wired import tela_santuario as ts

QHD = QSize(2560, 1440)
FPS = 30.0


def _sim(cam: sc.Camera, t0: float, t1: float, dela=None, passo: float = 1 / FPS) -> list[tuple]:
    """Roda a câmera de ``t0`` a ``t1`` em quadros de ``passo`` s; ``dela(t) -> (u, v)``. Devolve os
    passos (t, dx, dy)."""
    out = []
    t = t0
    while t <= t1 + 1e-9:
        if dela is not None:
            cam.condessa(*dela(t), t)
        if cam.tick(t):
            out.append((t, *cam.desl))
        t += passo
    return out


def _passos_ok(passos: list[tuple], anterior: tuple[int, int]) -> None:
    """Cada passo é de 1 px por eixo, e há ≤ 10 por segundo."""
    for _t, dx, dy in passos:
        assert abs(dx - anterior[0]) <= 1 and abs(dy - anterior[1]) <= 1
        anterior = (dx, dy)
    ts_ = [p[0] for p in passos]
    for a, b in itertools.pairwise(ts_):
        assert b - a >= 1 / sc.PASSOS_POR_S - 1e-9


def test_amplitude_dentro_da_folga():
    for w in (1920, 2560, 3840):
        b = santuario.borda_ambiente(w)
        ax, ay = sc.amplitude(w, b)
        k = w / 2560
        assert 1 <= ax <= b + math.floor(SP.FOLGA_PARALLAX["+x"] * k)
        assert 1 <= ay <= math.floor(SP.FOLGA_PARALLAX["-y"] * k)
    assert sc.amplitude(2560, santuario.borda_ambiente(2560)) == (3, 2)


def test_parada_nenhum_passo():
    cam = sc.Camera(3, 2)
    cam.condessa(0.3, 1.0, 0.0)
    assert cam.desl == (-1, -2)  # o primeiro alvo: já começa lá
    assert _sim(cam, 0.0, 60.0, lambda t: (0.3, 1.0)) == []
    assert cam.prazo(60.0) == math.inf  # parada: nenhum timer


def test_travessia_poucos_passos():
    cam = sc.Camera(3, 2)
    dur = 6.0  # ≈ a caminhada de um lado ao outro do andar

    def dela(t):
        return (-1.0 + 2.0 * min(1.0, max(0.0, t / dur)), 1.0)

    cam.condessa(*dela(0.0), 0.0)
    assert cam.desl == (3, -2)
    passos = _sim(cam, 0.0, dur + 6.0, dela)
    assert 1 <= len(passos) <= 7
    assert cam.desl == (-3, -2)
    _passos_ok(passos, (3, -2))
    assert [p[1] for p in passos] == sorted((p[1] for p in passos), reverse=True)  # sem vaivém
    assert cam.prazo(dur + 6.0) == math.inf


def test_prazo_acerta_o_proximo_passo():
    """Só com os prazos (sem quadros fixos), a câmera dá os mesmos passos: o prazo não perde nenhum."""
    cam = sc.Camera(3, 2)
    cam.condessa(-1.0, 0.0, 0.0)
    cam.condessa(1.0, 0.0, 0.0)  # ela pulou para o outro lado
    t, passos = 0.0, []
    while True:
        if cam.tick(t):
            passos.append(t)
        p = cam.prazo(t)
        if p == math.inf:
            break
        assert p > t or not passos or p >= passos[-1]
        t = max(p, t + 1e-6)
    assert cam.desl == (-3, 0)
    assert len(passos) == 6


def test_mouse_segue_e_devolve_em_2s():
    cam = sc.Camera(3, 2)
    dela = lambda t: (0.0, 0.0)  # noqa: E731
    cam.condessa(0.0, 0.0, 0.0)
    assert cam.desl == (0, 0)
    cam.mouse(1.0, -1.0, 1.0)  # canto de cima à direita
    passos = _sim(cam, 1.0, 5.0, dela)
    assert cam.desl == (-3, 2)
    _passos_ok(passos, (0, 0))
    cam.mouse(None, None, 5.0)  # saiu
    antes = _sim(cam, 5.0, 6.99, dela)
    assert antes == [] and cam.desl == (-3, 2)  # segura 2 s
    assert cam.prazo(5.5) <= 7.0  # o timer acorda na devolução
    depois = _sim(cam, 7.0, 12.0, dela)
    assert depois and depois[0][0] >= 7.0
    assert cam.desl == (0, 0)
    _passos_ok(depois, (-3, 2))
    assert cam.prazo(12.0) == math.inf


def test_mouse_volta_antes_dos_2s_continua_mandando():
    cam = sc.Camera(3, 2)
    cam.condessa(0.0, 0.0, 0.0)
    cam.mouse(-1.0, 0.0, 0.0)
    _sim(cam, 0.0, 4.0)
    cam.mouse(None, None, 4.0)
    cam.mouse(-1.0, 0.0, 5.5)  # voltou
    assert _sim(cam, 5.5, 12.0) == [] and cam.desl == (3, 0)


def test_nunca_passa_da_folga_nem_de_10_por_s():
    rng = random.Random(7)
    cam = sc.Camera(3, 2)
    cam.condessa(0.0, 0.0, 0.0)
    t, ult, anterior = 0.0, None, cam.desl
    while t < 120.0:
        r = rng.random()
        if r < 0.05:
            cam.mouse(rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), t)
        elif r < 0.07:
            cam.mouse(None, None, t)
        elif r < 0.12:
            cam.condessa(rng.uniform(-2, 2), rng.choice((-1.0, 1.0)), t)
        if cam.tick(t):
            assert abs(cam.desl[0]) <= 3 and abs(cam.desl[1]) <= 2
            assert abs(cam.desl[0] - anterior[0]) <= 1 and abs(cam.desl[1] - anterior[1]) <= 1
            if ult is not None:
                assert t - ult >= 0.1 - 1e-9
            ult, anterior = t, cam.desl
        t += rng.uniform(0.005, 0.06)
    assert cam.passos > 10


# ---------------------------------------------------------------- ligada na TelaSantuario


@pytest.fixture(scope="module")
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def _desl():
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_deslocamento(0, 0)


def test_tela_liga_a_camera(_app, _desl):
    t = ts.TelaSantuario()
    t.camera_k = 1.0  # a câmera religada (o padrão, desde 2026-12-03, é parada)
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t.palco.ator = a
    t.scene_tick(0.0, QHD)
    x, piso = a.posicao
    lo, hi = a.geo.limites[piso]
    u = 2 * (x - lo) / (hi - lo) - 1
    assert santuario.deslocamento() == t.camera.desl
    assert t.camera.desl[0] == round(-3 * u)
    # o mouse assume: a tela inteira repinta a cada passo, e o prazo vem pelo scene_tick
    prazo = t.ponteiro(QPointF(0, 0), QHD, 0.0)
    assert prazo < math.inf
    mono, cheios = 0.0, 0
    while mono < 5.0:
        rects, nxt = t.scene_tick(mono, QHD)
        if rects and rects[0].width() == QHD.width() and rects[0].height() == QHD.height():
            cheios += 1
        mono = min(max(nxt, mono + 0.001), mono + 0.5)
    assert santuario.deslocamento() == (3, 2)
    assert cheios >= 1
    # saiu: 2 s depois volta para ela
    t.ponteiro(None, QHD, mono)
    rects, nxt = t.scene_tick(mono + 1.0, QHD)
    assert santuario.deslocamento() == (3, 2) and nxt <= mono + 2.0 + 1e-6
    m = mono + 2.0
    while m < mono + 8.0:
        _, nxt = t.scene_tick(m, QHD)
        m = min(max(nxt, m + 0.001), m + 0.5)
    assert santuario.deslocamento() == t.camera.desl
    assert abs(t.camera.desl[0] - (-3 * u)) <= 0.5 + sc.HISTERESE
    assert t.camera.prazo(m) == math.inf

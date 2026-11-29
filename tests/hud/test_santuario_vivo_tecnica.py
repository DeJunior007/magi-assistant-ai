"""K1 do santuário vivo: a técnica comum (``hud/wired/vivo_tecnica.py``) — fase da lua, arco dos astros,
os pesos dos looks iguais aos do palco antigo e os ``cenario_*`` usando a mesma técnica."""

from __future__ import annotations

import math
import random
from datetime import UTC, date, datetime

import numpy as np
import pytest
from PySide6.QtGui import QColor

from hud.wired import cenario_ceu, cenario_particulas, cenario_vento
from hud.wired import sky as S
from hud.wired import vivo_tecnica as vt

P = vt.MES_SINODICO

# Luas novas (0) e cheias (0,5) de 2026 e 2027, em UTC.
REFERENCIAS = (
    (datetime(2026, 1, 3, 10, 3, tzinfo=UTC), 0.5),
    (datetime(2026, 1, 18, 19, 52, tzinfo=UTC), 0.0),
    (datetime(2026, 2, 1, 22, 9, tzinfo=UTC), 0.5),
    (datetime(2026, 2, 17, 12, 1, tzinfo=UTC), 0.0),
    (datetime(2027, 1, 7, 20, 24, tzinfo=UTC), 0.0),
    (datetime(2027, 1, 22, 12, 17, tzinfo=UTC), 0.5),
)


def _dias_de(fase: float, alvo: float) -> float:
    """Distância (em dias, com sinal) da ``fase`` até a fase ``alvo``, no ciclo."""
    return ((fase - alvo + 0.5) % 1.0 - 0.5) * P


def test_referencias_sao_coerentes():
    # entre uma nova e a cheia seguinte (ou o contrário) vai ~meio mês sinódico (14,77 dias ± 1)
    seguidas = sorted(REFERENCIAS)
    for (d0, f0), (d1, f1) in zip(seguidas, seguidas[1:], strict=False):
        if (d1 - d0).days < 20:
            assert f0 != f1
            assert abs((d1 - d0).total_seconds() / 86400 - P / 2) <= 1.0


@pytest.mark.parametrize(("quando", "alvo"), REFERENCIAS)
def test_fase_da_lua_nas_datas_de_referencia(quando, alvo):
    assert abs(_dias_de(vt.fase_lua(quando), alvo)) <= 1.0
    assert abs(_dias_de(vt.fase_lua(quando.date()), alvo)) <= 1.0  # só a data: meio-dia UTC
    assert vt.degrau_fase(vt.fase_lua(quando)) == (4 if alvo else 0)


def test_fase_da_lua_anda_um_mes_sinodico():
    f0 = vt.fase_lua(date(2026, 3, 1))
    assert 0.0 <= f0 < 1.0
    um_dia = (vt.fase_lua(date(2026, 3, 2)) - f0) % 1.0
    assert um_dia == pytest.approx(1 / P, abs=1e-9)
    naive = datetime(2026, 11, 29, 21, 0)  # sem fuso: hora local
    assert vt.fase_lua(naive) == pytest.approx(vt.fase_lua(naive.astimezone(UTC)))


def test_degrau_fase():
    assert [vt.degrau_fase(i / 8) for i in range(8)] == list(range(8))
    assert vt.degrau_fase(0.97) == 0  # perto da próxima nova volta ao 0
    assert vt.degrau_fase(0.5, n=4) == 2
    assert vt.fracao_iluminada(0.0) == pytest.approx(0.0)
    assert vt.fracao_iluminada(0.5) == pytest.approx(1.0)


def test_arco_nas_pontas_e_no_meio():
    assert vt.arco(6.0, 6.0, 18.5) == pytest.approx((0.0, 0.0))
    assert vt.arco(18.5, 6.0, 18.5) == pytest.approx((1.0, 0.0), abs=1e-12)
    u, v = vt.arco(12.25, 6.0, 18.5)
    assert u == pytest.approx(0.5) and v == pytest.approx(1.0)
    assert vt.arco(5.0, 6.0, 18.5) is None and vt.arco(19.0, 6.0, 18.5) is None
    # a lua passa pela meia-noite: 18h30 → 6h00, o meio em 0h15
    u, v = vt.arco(0.25, 18.5, 6.0)
    assert u == pytest.approx(0.5) and v == pytest.approx(1.0)
    assert vt.arco(12.0, 18.5, 6.0) is None
    # suave: a altura sobe devagar perto das pontas e nunca passa de 1
    alturas = [vt.arco(6.0 + i * 0.125, 6.0, 18.5)[1] for i in range(101)]
    assert max(alturas) <= 1.0 and all(b >= a for a, b in zip(alturas[:50], alturas[1:51], strict=True))


# ---------------------------------------------------------------- pesos iguais aos do palco antigo


def _pesos_antigo(sky) -> dict[str, float]:
    """Cópia do ``cenario_ceu.pesos`` de antes da K1 (com o ``QColor``)."""
    chaves = {"noite": S.NIGHT, "amanhecer": S.DAWN, "dia": S.DAY, "entardecer": S.DUSK}

    def vetor(s):
        def rgb(h):
            c = QColor(h)
            return [c.redF(), c.greenF(), c.blueF()]
        return np.array(rgb(s.top) + rgb(s.horizon) + [s.buildings, s.lights, s.moon, s.sun, s.fog * 4],
                        np.float64)

    if sky is None or sky == S.NIGHT:
        return {"noite": 1.0}
    v = vetor(sky)
    melhor = None
    for a, b in vt._SEGMENTOS:
        va, vb = vetor(chaves[a]), vetor(chaves[b])
        d = vb - va
        t = float(np.clip(np.dot(v - va, d) / np.dot(d, d), 0.0, 1.0))
        err = float(np.linalg.norm(v - (va + t * d)))
        if melhor is None or err < melhor[0] - 1e-12:
            melhor = (err, a, b, t)
    _, a, b, t = melhor
    if (a, b) in (("noite", "amanhecer"), ("entardecer", "noite")):
        w = {a: (1 - t) ** 2, "azul": 2 * t * (1 - t), b: t * t}
    else:
        w = {a: 1 - t, b: t}
    return {k: v for k, v in w.items() if v > 1e-9}


def test_pesos_iguais_ao_antigo():
    assert cenario_ceu.pesos is vt.pesos
    skies = [None, S.NIGHT, S.DAWN, S.DAY, S.DUSK, S.mix(S.NIGHT, S.DAWN, 0.4), S.mix(S.DUSK, S.NIGHT, 0.7)]
    skies += [S.sky_at(datetime(2026, 11, 29, m // 60, m % 60)) for m in range(0, 24 * 60, 10)]
    for sk in skies:
        novo, antigo = vt.pesos(sk), _pesos_antigo(sk)
        assert novo.keys() == antigo.keys()
        for k in novo:
            assert novo[k] == pytest.approx(antigo[k], abs=1e-12)


def test_rgb_hex_igual_ao_qcolor():
    for h in ("#0f0d16", "#2a2132", "#ffffff", "#000000", "#29253a"):
        c = QColor(h)
        assert vt._rgb_hex(h) == pytest.approx([c.redF(), c.greenF(), c.blueF()], abs=0)


# ---------------------------------------------------------------- os cenario_* usam a técnica daqui


def test_nomes_antigos_continuam_acessiveis():
    assert cenario_vento.Vento is vt.Vento and cenario_vento.Rajada is vt.Rajada
    assert cenario_vento._suave is vt._suave and cenario_vento.HISTERESE == vt.HISTERESE
    assert cenario_vento._niveis_brutos is vt._niveis_brutos and cenario_vento._cadeia is vt._cadeia
    assert cenario_particulas.FPS == vt.FPS and cenario_particulas.PASSO == vt.PASSO
    assert cenario_particulas.MAX_ATRASO == vt.MAX_ATRASO


def test_vento_e_niveis_com_histerese():
    vento = vt.Vento(random.Random(3))
    vento._garantir(0.0)
    assert vento.forca(0.0) == pytest.approx(1.0)
    r = vento.rajadas[0]
    assert vento.forca(r.inicio + r.sobe + r.segura / 2) == pytest.approx(1.0 + r.forca)
    obj = cenario_vento.OBJETOS[1]
    antes = [0] * len(obj.pecas)
    for i in range(200):
        b = vt._niveis_brutos(obj, vento, i * 0.05, antes)
        c = vt._cadeia(b)
        assert all(0 <= n <= pc.maximo for n, pc in zip(b, obj.pecas, strict=True))
        assert abs(c[0]) <= 1 and all(abs(x - y) <= 1 for x, y in zip(c, c[1:], strict=False))
        antes = b


def test_passo_fixo():
    assert vt.faixa_passos(None, 1.0, aquecer_s=2.0) == (-10, 10)
    assert vt.faixa_passos(10, 1.05) is None
    assert vt.faixa_passos(10, 1.1) == (10, 11)
    assert vt.faixa_passos(10, 100.0) == (1000 - vt.MAX_ATRASO, 1000)
    contagem = []
    assert vt.simular(10, 1.35, lambda: contagem.append(1)) == 13 and len(contagem) == 3
    assert vt.simular(13, 1.39, lambda: contagem.append(1)) is None and len(contagem) == 3
    assert vt.prox_passo(13) == pytest.approx(1.4)
    assert math.isclose(vt.PASSO, 1 / vt.FPS)

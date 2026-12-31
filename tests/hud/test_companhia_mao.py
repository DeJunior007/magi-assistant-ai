"""Levar a Condessa pela mão (``companhia.mao``): ela anda atrás do mouse, vira, para no lugar e reage."""

from __future__ import annotations

import math
import time

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from wired.companhia import mao as M

from .test_companhia_hud import ESQ, SEM, SIZE, hud, na_tela  # noqa: F401


class Mundo:
    """O ator e o diretor de verdade, com o relógio na mão."""

    def __init__(self, w):
        self.a, self.d = w.wired.condessa, w.wired.condessa_diretor
        self.t = time.monotonic() + 5
        self.d.atividade, self.d.hora = lambda: "acordada", lambda: 15 * 60
        self.andar(1.0)
        self.d.segurar(3600)
        self.andar(8.0)

    def andar(self, s, passeio=None, x=None, y=None):
        falas = []
        for _ in range(round(s * 20)):
            self.t += 0.05
            if passeio is not None:
                falas.append(passeio.passo(x, y, self.t))
            self.a.tick(self.t)
        return [f for f in falas if f]


@pytest.fixture
def mundo(hud, monkeypatch):  # noqa: F811
    from wired import condessa_ator as ca

    a = ca.criar(diretor=hud.wired.condessa_diretor, geo=hud.wired.main.palco.ator.geo)
    hud.wired.condessa = hud.wired.main.palco.ator = a
    return Mundo(hud)


def _chao(m):
    x, piso = m.a.posicao
    return x, m.a.geo.pisos[piso] - 60


def test_ela_anda_atras_do_mouse_vira_e_para(mundo):
    x0, y = _chao(mundo)
    assert M.Passeio.pode(mundo.a, mundo.d)
    p = M.Passeio(mundo.a, mundo.d)
    assert p.comecar(x0, y) == "leva"
    for _ in range(80):  # se piscava na hora, sai logo depois
        mundo.andar(0.05, p, x0 - 150, y)
        if mundo.a.posicao[0] < x0 - 5:
            break
    meio = mundo.a.posicao[0]
    assert mundo.a.andando and meio < x0
    mundo.andar(6.0, p, x0 - 230, y)  # o alvo mudou no meio do caminho
    fim = mundo.a.posicao[0]
    assert not mundo.a.andando and abs(fim - (x0 - 230)) < 70 and fim < meio
    mundo.andar(8.0, p, x0 + 60, y)  # agora para o outro lado
    assert abs(mundo.a.posicao[0] - (x0 + 60)) < 70


def test_andando_nunca_salta(mundo):
    x0, y = _chao(mundo)
    p, antes, maior = M.Passeio(mundo.a, mundo.d), x0, 0.0
    for i in range(400):
        mundo.andar(0.05, p, x0 + 240 * math.sin(i / 30), y)
        x = mundo.a.posicao[0]
        maior, antes = max(maior, abs(x - antes)), x
    assert 0 < maior < 25  # um passo do andar por quadro, nunca um pulo


def test_na_parede_ela_para_e_reclama(mundo):
    x0, y = _chao(mundo)
    lo, hi = mundo.a.geo.limites[mundo.a.posicao[1]]
    p = M.Passeio(mundo.a, mundo.d)
    falas = mundo.andar(30.0, p, lo - 200, y)
    assert "leva-parede" in falas and len(falas) == len(set(falas))
    assert lo - 1 <= mundo.a.posicao[0] <= lo + 70


def test_solta_perto_do_lugar_ela_faz_o_que_se_faz_ali(mundo):
    d, a = mundo.d, mundo.a
    ponto = d.pontos_rotina["cha"]
    x, piso = a.geo.pontos[ponto]
    if piso != a.posicao[1]:
        pytest.skip("o braseiro é de outro piso neste tema")
    p = M.Passeio(a, d)
    mundo.andar(25.0, p, x, a.geo.pisos[piso] - 60)
    assert p.soltar() in {f for _, f in M.LUGARES} and d.rotina is not None


def test_solta_no_meio_do_nada_ela_volta_depois(mundo):
    p = M.Passeio(mundo.a, mundo.d)
    assert p.soltar() is None  # não saiu do lugar: foi só um clique
    p.andou = True
    mundo.d.pontos_rotina.clear()
    assert p.soltar() == "leva-solta" and mundo.d._voltar


def test_o_mouse_no_outro_piso_ela_muda_de_piso(mundo):
    g, (x, piso) = mundo.a.geo, mundo.a.posicao
    outro = next(n for n in g.pisos if n != piso)
    p = M.Passeio(mundo.a, mundo.d)
    y = g.pisos[outro] - 40
    if p._piso_do_mouse.__func__ and not any(pt[1] == outro for pt in g.pontos.values()):
        pytest.skip("um piso só")
    mundo.andar(0.3, p, x, y)
    assert mundo.a.posicao[1] == piso  # passou por lá de relance: não vai
    mundo.andar(40.0, p, x, y)
    assert mundo.a.posicao[1] == outro


def test_segurar_a_mao_no_hud(hud, monkeypatch):  # noqa: F811
    monkeypatch.setattr(hud, "jogando", lambda: False)
    monkeypatch.setattr(M.Passeio, "pode", classmethod(lambda *a: True))
    passos, ditas = [], []
    monkeypatch.setattr(M.Passeio, "passo", lambda self, x, y, t: passos.append(x))
    monkeypatch.setattr(M.Passeio, "soltar", lambda self: "leva-solta")
    monkeypatch.setattr(hud, "falar_ja", ditas.append)
    pos = na_tela(hud, 114, 170)
    assert hud.parte_dela(pos) == "mao"
    QTest.mousePress(hud, ESQ, SEM, pos.toPoint())
    assert hud.mao_em is not None and not hud.long_timer.isActive()
    hud.face_move(QPointF(pos.x() + 80, pos.y()))
    assert hud.passeio is not None and hud.cursor().shape() == Qt.CursorShape.ClosedHandCursor
    hud.mao_tick()
    QTest.mouseRelease(hud, ESQ, SEM, pos.toPoint())
    assert hud.passeio is None and hud.mao_em is None and len(passos) == 1 and len(ditas) == 2
    # sem puxar, é um clique na mão
    QTest.mousePress(hud, ESQ, SEM, pos.toPoint())
    QTest.mouseRelease(hud, ESQ, SEM, pos.toPoint())
    assert len(ditas) == 3 and hud.gestos[-1] == "acenar"
    assert SIZE == hud.size()

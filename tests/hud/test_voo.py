"""Pegar e jogar para cima (``wired.voo``, ``companhia.jogar``): a gata gira e sempre cai de pé; a Condessa
sobe em pé, e quem passa do andar de cima cai nele."""

from __future__ import annotations

import math
import random
import time

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from wired import voo as V
from wired.companhia import jogar as J
from wired.geometria import SANTUARIO

from .test_companhia_hud import ESQ, SEM, SIZE, hud, na_tela  # noqa: F401

BAIXO, CIMA = SANTUARIO.pisos["baixo"], SANTUARIO.pisos["cima"]


def lancar(vx, vy, *, x=1000.0, y=BAIXO, gira=True, fps=60, alto=60.0):
    """(o voo, o piso, os estados quadro a quadro)."""
    v = V.Voo(SANTUARIO, x, y, alto, 0.0, gira=gira)
    v.lancar(vx, vy, 0.0)
    t, estados = 0.0, []
    while t < 6:
        t += 1 / fps
        piso = v.passo(t)
        estados.append((t, v.x, v.y, v.angulo))
        if piso:
            return v, piso, estados
    raise AssertionError("nunca pousou")


@pytest.mark.parametrize("fps", [20, 30, 60])
def test_a_gata_sempre_cai_de_pe(fps):
    rng = random.Random(7)
    giraram = 0
    for _ in range(300):
        v, piso, es = lancar(rng.uniform(-2500, 2500), rng.uniform(-2500, 600), x=rng.uniform(650, 1410),
                             y=rng.uniform(150, BAIXO), fps=fps)
        fim = es[-1][0]
        assert v.angulo == 0 and v.y == SANTUARIO.pisos[piso]
        assert all(min(q, 360 - q) < 3 for t, *_, q in es if fim - t < 0.1), "chegou ao chão ainda girando"
        giraram += any(90 < q < 270 for *_, q in es)
    assert giraram > 100


def test_e_macio_do_comeco_ao_fim():
    """Sai acelerando aos poucos, flutua no alto, cai com limite e freia antes do chão."""
    v, piso, es = lancar(0, -800, gira=False)
    ys = [y for _, _, y, _ in es]
    vel = [(b - a) * 60 for a, b in zip([BAIXO, *ys], ys, strict=False)]
    assert piso == "baixo" and 200 < BAIXO - min(ys) < SANTUARIO.pisos["baixo"] - CIMA
    assert 1.4 < es[-1][0] < 2.6
    assert max(abs(b - a) for a, b in zip(vel, vel[1:-1], strict=False)) < 160, "a velocidade muda aos poucos"
    assert sum(abs(x) < 120 for x in vel) / 60 > 0.25, "flutua no alto"
    assert max(vel) <= V.QUEDA and vel[-2] < 0.95 * max(vel), "chega ao chão já freando"


def test_o_voo_e_o_mesmo_em_qualquer_taxa_de_quadros():
    a, b = lancar(400, -900, fps=20)[0], lancar(400, -900, fps=60)[0]
    assert a.x == pytest.approx(b.x, abs=1) and a.maior == pytest.approx(b.maior, abs=1)


def test_na_mao_vai_atras_do_mouse_sem_tranco_e_sem_passar_dele():
    v = V.Voo(SANTUARIO, 1000, 700, 60, 0.0)
    v.seguir(1200, 500, 0.0)
    xs = [v.x]
    for i in range(1, 61):
        v.passo(i / 60)
        xs.append(v.x)
    passos = [b - a for a, b in zip(xs, xs[1:], strict=False)]
    assert passos[0] < max(passos) / 2 and min(passos) >= 0
    assert max(xs) <= 1200.01 and xs[-1] == pytest.approx(1200, abs=1)


def test_forte_passa_do_andar_de_cima_e_cai_nele():
    assert lancar(0, -600)[1] == "baixo"
    assert lancar(0, -1600)[1] == "cima"


def test_no_canto_o_andar_de_cima_tambem_segura():
    v, piso, _ = lancar(0, -1600, x=SANTUARIO.limites["baixo"][1])
    assert piso == "cima" and v.x == SANTUARIO.limites["cima"][1]


def test_paredes_e_teto_seguram():
    lo, hi = SANTUARIO.limites["baixo"]
    for vx in (-2100, 2100):
        v, _p, es = lancar(vx, -1200)
        assert all(lo <= x <= hi for _, x, *_ in es)
        lado = lo if vx < 0 else hi
        assert min(abs(x - lado) for _, x, *_ in es) < 12 and abs(es[-1][1] - lado) > 15, "a parede devolve"
    assert min(y for _, _, y, _ in lancar(0, -2100)[2]) >= V.TETO + 60


def test_soltar_parado_so_deixa_cair():
    v = V.Voo(SANTUARIO, 1000, 600, 60, 0.0)
    for i in range(10):
        v.seguir(1000 + 30 * i, 600 - 30 * i, i / 100)
    v.soltar(0.1)
    assert v._falta_impulso[1] < -500 and v._falta_impulso[0] > 500
    v = V.Voo(SANTUARIO, 1000, 600, 60, 0.0)
    v.seguir(1000, 300, 0.0)
    v.seguir(1000, 200, 0.05)
    v.soltar(0.5)
    assert v._falta_impulso == (0, 0)


def test_o_que_conta_como_puxar_para_cima():
    assert J.para_cima(5, -30)
    assert not any(J.para_cima(*d) for d in ((30, -20), (0, 30), (0, -5)))
    r = J.Rastro()
    assert not any(r.subiu(100, 500 - 5 * i, i / 10) for i in range(10)), "devagar é passeio"
    r = J.Rastro()
    assert any(r.subiu(100, 500 - 20 * i, i / 60) for i in range(10))


def test_ela_comenta_pouco():
    c = J.Comentarios()
    assert c.gata(50, 0) is None
    assert c.gata(300, 1) == "gata" and c.gata(300, 5) is None
    assert c.gata(300, 30) == "gata-2"
    assert c.ela(300, False, 31) == "voa" and c.ela(0, True, 32) == "andar" and c.ela(10, False, 33) is None


# ---------------------------------------------------------------- no quarto, com o mouse


class Mesa:
    """O HUD de verdade com o relógio e o mouse na mão."""

    def __init__(self, w, monkeypatch):
        self.w, self.P = w, w.wired.main.palco
        self.a, self.d = w.wired.condessa, w.wired.condessa_diretor
        self.t = time.monotonic() + 5
        self.d.atividade, self.d.hora = lambda: "acordada", lambda: 15 * 60
        monkeypatch.setattr(w, "mono", lambda: self.t)
        monkeypatch.setattr(w, "face_tick", lambda: None)
        self.falas = []
        monkeypatch.setattr(w, "falar_ja", self.falas.append)
        self.andar(1)
        self.d.segurar(3600)
        self.andar(8)

    @property
    def gata(self):
        return self.w.gata()

    def andar(self, s, fps=20):
        for _ in range(round(s * fps)):
            self.t += 1 / fps
            self.P.tick(self.t)

    def tela(self, x, y):
        s = self.a.escala_atual[0]
        return QPointF(x * s, y * s)

    def mover(self, pos):
        self.w.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, pos, Qt.MouseButton.NoButton, ESQ, SEM))

    def arrastar(self, de, dx, dy, s=0.1, n=10, solta=True):
        QTest.mousePress(self.w, ESQ, SEM, de.toPoint())
        for i in range(1, n + 1):
            self.t += s / n
            self.P.tick(self.t)
            self.mover(de + QPointF(dx * i / n, dy * i / n))
        if solta:
            QTest.mouseRelease(self.w, ESQ, SEM, (de + QPointF(dx, dy)).toPoint())


@pytest.fixture
def mesa(hud, monkeypatch):  # noqa: F811
    from wired import condessa_ator as ca

    a = ca.criar(diretor=hud.wired.condessa_diretor, geo=hud.wired.main.palco.ator.geo)
    hud.wired.condessa = hud.wired.main.palco.ator = a
    return Mesa(hud, monkeypatch)


def _na_gata(m):
    r = m.gata.disp(*m.a.escala_atual)
    q = m.gata.folha.quadros[m.gata.player.indice]
    return QPointF(r.x() + q.ref[0], r.y() + q.ref[1] - 20)


def test_jogar_a_gata_com_o_mouse(mesa):
    g, x0 = mesa.gata, mesa.gata.x
    mesa.arrastar(_na_gata(mesa), 40, -130)
    assert g.voo is not None and not g.voo.na_mao and g.camada == "cima" and g.parada() is None
    voltas, alto = set(), math.inf
    for _ in range(400):
        mesa.andar(1 / 60, fps=60)
        if g.voo is None:
            break
        voltas.add(g._giro)
        alto = min(alto, g.voo.y)
    assert g.voo is None and len(voltas) > 12 and alto < g.geo.pisos["baixo"] - 150
    assert g.player.tag.startswith("gato:pousar") and g.x != x0
    QTest.qWait(1)
    assert mesa.w.gestos == ["surpresa"] and len(mesa.falas) == 1
    mesa.andar(60)
    assert g.estado in ("gato:sentado", "gato:deitado") and g.voo is None
    assert g._livre((g.x, g.piso))[0] == pytest.approx(g.x, abs=1), "não fica em cima de ninguém"


def test_a_gata_volta_a_viver_de_onde_quer_que_seja_pega(mesa):
    """Andando, deitada ou dormindo: nada do que ela fazia fica pela metade."""
    g = mesa.gata
    for estado in ("gato:deitado", "gato:dormindo", "andando"):
        if estado == "andando":
            g._andar_ate = g.x + 120
            g._ir("gato:em-pe-l")
        else:
            g._ir(estado)
        g._prox = mesa.t + 100
        mesa.andar(4)
        assert g.pegar(mesa.t), estado
        g.voo.lancar(-300, -1500, mesa.t)
        mesa.andar(5, fps=60)
        assert g.voo is None
        mesa.andar(80)
        assert g.aqui() is not None and not g.andando and g.estado != "gato:pendurada", estado


def test_caindo_em_cima_da_condessa_a_gata_pula_para_o_lado(mesa):
    g = mesa.gata
    assert g.pegar(mesa.t)
    g.voo.x, g.voo.y = mesa.a.posicao[0], 600
    g.voo.lancar(0, 0, mesa.t)
    mesa.andar(5, fps=60)
    lo, hi = g.geo.faixa("gata", g.x)
    a, b = g.geo.faixa("ela", mesa.a.posicao[0], mesa.a.lugar)
    assert g.voo is None and (hi <= a or lo >= b)


def test_so_um_toque_na_gata_nao_a_tira_do_lugar(mesa):
    g, x0 = mesa.gata, mesa.gata.x
    QTest.mouseClick(mesa.w, ESQ, SEM, _na_gata(mesa).toPoint())
    assert g.voo is None and g.x == x0 and mesa.w.gata_em is None and not mesa.w.face_ptt_timer.isActive()


def test_puxar_a_condessa_para_cima_pelo_corpo_joga_ela(mesa):
    a = mesa.a
    x0 = a.posicao[0]
    mesa.arrastar(na_tela(mesa.w, 60, 190), 30, -110)
    assert a.voo is not None and not a.voo.na_mao and a.ocupado and a.lugar is None
    alto = math.inf
    for _ in range(400):
        mesa.andar(1 / 60, fps=60)
        if a.voo is None:
            break
        assert a.voo.angulo == 0, "o corpo dela não gira"
        assert a.player.tag == "pulinho"
        alto = min(alto, a._y_pes())
    assert a.voo is None and alto < BAIXO - 60 and a.posicao[1] == "baixo" and a.posicao[0] != x0
    QTest.qWait(1)
    mesa.andar(3)
    assert a.player.loop_final == "idle" and not a.andando and a.player.tag != "pulinho" and mesa.falas


def test_jogada_forte_a_condessa_vai_para_o_andar_de_cima_e_depois_volta(mesa):
    a = mesa.a
    mesa.arrastar(na_tela(mesa.w, 60, 190), 0, -260)
    mesa.andar(5, fps=60)
    assert a.voo is None and a.posicao[1] == "cima"
    QTest.qWait(1)
    assert mesa.falas[-1] in _falas("andar")
    mesa.d._prox_rotina = mesa.t
    mesa.andar(90)
    assert a.posicao[1] == "baixo", "volta para casa sozinha"


def _falas(chave):
    import tomllib
    from pathlib import Path

    d = tomllib.loads((Path(__file__).parents[2] / "persona/falas/clique-4.toml").read_text(encoding="utf-8"))
    return [f for k, fs in d["c14"].items() if k.partition("@")[0] == chave for f in fs]


def test_segurar_no_alto_ela_reclama_e_acompanha_o_mouse(mesa):
    a = mesa.a
    de = na_tela(mesa.w, 60, 190)
    mesa.arrastar(de, 60, -300, s=1.5, n=40, solta=False)
    assert a.voo is not None and a.voo.na_mao and a.player.tag == "expr2:surpresa"
    mesa.andar(0.5)
    s = a.escala_atual[0]
    assert a._y_pes() == pytest.approx(BAIXO - 300 / s, abs=3)
    mesa.w.mao_tick()
    assert mesa.falas and mesa.falas[-1] in _falas("pega")
    QTest.mouseRelease(mesa.w, ESQ, SEM, (de + QPointF(60, -300)).toPoint())
    mesa.andar(4, fps=60)
    assert a.voo is None and mesa.w.pega is None and not mesa.w.mao_timer.isActive()


def test_carinho_no_cabelo_continua_carinho(mesa):
    mesa.arrastar(na_tela(mesa.w, 75, 40), 0, -60, solta=False)
    assert mesa.a.voo is None


def test_dormindo_ninguem_a_tira_do_chao(mesa, monkeypatch):
    monkeypatch.setattr(type(mesa.d), "livre", property(lambda s: False))
    mesa.arrastar(na_tela(mesa.w, 60, 190), 0, -110)
    assert mesa.a.voo is None

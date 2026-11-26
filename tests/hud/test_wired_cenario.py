"""Encaixe do cenário vivo no palco (``palco.Elemento``, ``Palco`` com elementos): ordem das camadas,
retângulos sujos só do que mudou, elemento quebrado não derruba o palco."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication

from hud.wired import palco


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QApplication.instance() or QApplication([])


class Fake:
    def __init__(self, camada, rect, log, muda=True, falha=False):
        self.camada, self.rect, self.log, self.muda, self.falha = camada, rect, log, muda, falha

    def tick(self, mono, sky):
        if self.falha:
            raise RuntimeError("quebrado")
        return self.muda, mono + 0.5

    def rects(self):
        return [self.rect]

    def paint(self, p, mono, sky):
        self.log.append(self.camada)


class FakeAtor:
    def __init__(self, log):
        self.log = log

    def tick(self, mono):
        return False, mono + 2.0

    def rects(self):
        return [QRectF(600, 300, 50, 50)]

    def paint(self, p, mono):
        self.log.append("ator")


def _clip():
    path = QPainterPath()
    path.addRect(palco.PALCO)
    return path


def test_ordem_das_camadas_e_ator_entre_frente_e_cima():
    log: list[str] = []
    r = QRectF(600, 300, 40, 40)
    pc = palco.Palco([Fake("cima", r, log), Fake("frente", r, log), Fake("fundo", r, log)])
    pc.ator = FakeAtor(log)
    img = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    pc.paint(p, 0.0, _clip())
    p.end()
    assert log == ["fundo", "frente", "ator", "cima"]


def test_sujos_so_do_que_mudou_e_prazo_minimo():
    log: list[str] = []
    a, b = QRectF(500, 200, 10, 10), QRectF(900, 400, 10, 10)
    pc = palco.Palco([Fake("cima", a, log, muda=True), Fake("fundo", b, log, muda=False)])
    pc.ator = FakeAtor(log)
    mudou, prazo = pc.tick(10.0)
    assert mudou and prazo == pytest.approx(10.5)
    assert pc.sujos() == [a]
    assert set(map(tuple, (r.getRect() for r in pc.rects()))) >= {a.getRect(), b.getRect()}


def test_elemento_quebrado_sai_sem_derrubar():
    log: list[str] = []
    ok = Fake("cima", QRectF(500, 200, 10, 10), log)
    pc = palco.Palco([Fake("fundo", QRectF(0, 0, 1, 1), log, falha=True), ok])
    mudou, _ = pc.tick(1.0)
    assert mudou and pc.elementos == [ok]


def test_veu_fundo_mistura_com_o_veu():
    c = palco.veu_fundo(QColor(255, 255, 255))
    v, a = QColor(palco.VEU_FUNDO[0]), palco.VEU_FUNDO[1]
    assert c.red() == round(255 * (1 - a) + v.red() * a)


def test_modulo_de_cenario_ausente_e_ignorado():
    assert palco.cenario_mod("cenario_que_nao_existe") is None


def test_repor_frente_e_identico_ao_cache():
    """Repor fundo + frente por cima do composto não muda nenhum pixel (o caminho dos elementos da
    camada "fundo" chega no mesmo que o cache)."""
    if not palco.camadas_ok():
        pytest.skip("sem as artes do palco")
    s = 2560 / palco.BASE_W
    w, h = 2560, 1440
    a = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    a.fill(0)
    p = QPainter(a)
    p.scale(s, s)
    palco.paint_camadas(p, s)
    p.end()
    b = a.copy()
    p = QPainter(b)
    p.scale(s, s)
    palco.repor_fundo(p, palco.PALCO)
    palco.repor_frente(p, palco.PALCO)
    p.end()
    assert a == b

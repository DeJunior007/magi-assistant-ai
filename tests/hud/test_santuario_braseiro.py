"""C3 do santuário: o braseiro (A3) com o fogo da fogueira, pintado depois dela."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria as geo_mod
from wired import santuario_pontos as sp

SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920


@pytest.fixture
def ator() -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = QHD, (0.0, 0.0)  # como depois da 1ª pintura
    return a


def _braseiro(a: ca.CondessaAtor) -> cp.Braseiro:
    br = [e for e in a.elementos() if isinstance(e, cp.Braseiro)]
    assert len(br) == 1
    return br[0]


def test_braseiro_entra_no_santuario_sem_luz_nela(ator):
    els = ator.elementos()
    br = _braseiro(ator)
    assert br.camada == "cima" and br.ponto == "braseiro"
    # a luz dele já cai nela (é pintada depois dela): sem a LuzNela; e depois dos pets
    assert not any(isinstance(e, cp.LuzNela) for e in els)
    pets = [i for i, e in enumerate(els) if isinstance(e, cp.Gata) or type(e).__name__ == "Pikachu"]
    assert all(i < els.index(br) for i in pets)


def test_chama_no_carvao_e_base_atras_da_borda(ator):
    br = _braseiro(ator)
    r = br.itens.rect("fogueira_chama", "braseiro", QHD, (0.0, 0.0))
    cx, _ = sp.BRASEIRO_CHAMA
    assert abs(r.center().x() - cx) <= 4
    assert sp.BRASEIRO_BORDA_Y < r.bottom() + 1 <= sp.BRASEIRO_BORDA_Y + 8
    # a luz centrada na chama, como na fogueira do palco
    luz = br.luz_disp(QHD, (0.0, 0.0))
    assert abs(luz.center().x() - r.center().x()) <= 8


def test_apagado_so_a_bacia_aceso_repinta_a_luz(ator):
    br = _braseiro(ator)
    ator.diretor = SimpleNamespace(fogo_aceso=False)
    br.tick(0.0, None)
    (apagado,) = br.rects()
    x, y = sp.BRASEIRO_XY
    w, h = sp.BRASEIRO_TAM
    assert (apagado.x(), apagado.y()) == pytest.approx((sp.base(x), sp.base(y)), abs=1)
    assert (apagado.width(), apagado.height()) == pytest.approx((sp.base(w), sp.base(h)), abs=1)
    ator.diretor = SimpleNamespace(fogo_aceso=True)
    for t in range(1, 10):
        br.tick(t * 0.5, None)
    assert br.nivel == cp.FOGO_PASSOS
    (aceso,) = br.rects()
    assert aceso.contains(apagado) and aceso.width() > apagado.width()


def test_pinta_a_bacia_de_dia_e_a_chama_de_noite(ator):
    br = _braseiro(ator)

    def pintar(nivel: int) -> QImage:
        img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor("#000000"))
        p = QPainter(img)
        p.scale(QHD, QHD)
        br.nivel = nivel
        br.paint(p, 0.0, None)
        p.end()
        return img

    dia, noite = pintar(0), pintar(cp.FOGO_PASSOS)
    cx, cy = sp.BRASEIRO_XY[0] + 63, sp.BRASEIRO_XY[1] + 40  # a cinta do meio da bacia
    assert dia.pixelColor(cx, cy) != QColor("#000000")
    chama = br.itens.rect("fogueira_chama", "braseiro", QHD, (0.0, 0.0))
    meio = chama.center()
    assert dia.pixelColor(meio) != noite.pixelColor(meio)
    assert dia.pixelColor(10, 10) == noite.pixelColor(10, 10) == QColor("#000000")

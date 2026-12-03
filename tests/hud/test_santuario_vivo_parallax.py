"""V0 do santuário vivo: os planos e a translação (SDD specs/santuario-vivo, §4, D1).

Com ``definir_deslocamento(3, 0)``, a cena (ela, os pets e o braseiro) é pixel a pixel a de ``(0, 0)``
transladada; as molduras ficam iguais; o clique na silhueta acerta; e com ±3 nenhuma faixa fica
descoberta na borda (a borda estendida do ambiente)."""

from __future__ import annotations

import json
import random

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria, pikachu, santuario
from wired import santuario_textos as st
from wired import tela_santuario as ts
from wired.emulador import Emulacao
from wired.integration import WiredUI

QHD = QSize(2560, 1440)
S = QHD.width() / 1920
SANT = geometria.SANTUARIO
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture(autouse=True)
def _desl():
    santuario.definir_deslocamento(0, 0)
    yield
    santuario.definir_deslocamento(0, 0)
    santuario.limpar_cache()


@pytest.fixture
def folha_pk(tmp_path):
    """Folha sintética do Pikachu (a arte dele é de terceiros, fora do repo)."""
    tags_pk = {"pk-em-pe": 1, "pk-sentado": 1, "pk-deitado": 1, "pk-dormindo": 4, "pk-andar": 4,
               "pk-pulo": 4, "pk-faisca": 3}
    frames, tags, i = [], [], 0
    for nome, n in tags_pk.items():
        tags.append({"name": nome, "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * 12, "y": 0, "w": 12, "h": 10}, "duration": 100, "ref": [4, 10]})
            i += 1
    a = np.zeros((10, i * 12, 4), np.uint8)
    for k in range(i):
        a[2:10, k * 12 + 1:k * 12 + 9] = (200, 180 + k % 50, 20, 255)
    Image.fromarray(a).save(tmp_path / "pk.png")
    j = tmp_path / "pk.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": "pk.png", "frameTags": tags}}))
    return j


def _snap(**kw):
    d = st.dados_exemplo()
    agora = d.pop("agora")
    s = st.snapshot(d)
    for k, v in kw.items():
        setattr(s, k, v)
    return s, agora


def _tela(folha_pk=None):
    t = ts.TelaSantuario()
    t.camera_k = 1.0  # a câmera religada (o padrão, desde 2026-12-03, é parada)
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    t.palco.ator = a
    a._escala, a._origem = S, (0.0, 0.0)  # como depois da 1ª pintura
    br = next(e for e in t.palco.elementos if isinstance(e, cp.Braseiro))
    br.nivel = cp.FOGO_PASSOS  # aceso: a chama e a luz
    if folha_pk is not None:  # o Pikachu em pé no chão de baixo, perto dela
        gata = next((e for e in t.palco.elementos if isinstance(e, cp.Gata)), None)
        pk = pikachu.Pikachu(a, gata, json_path=folha_pk, rng=random.Random(0), geo=SANT)
        a.emulacao = Emulacao("ryujinx", True)
        pk.tick(0.0, None)
        assert pk.visivel
        pk.x, pk.piso = SANT.limites["baixo"][0] + 120, "baixo"
        pk._rota = None
        pk.tick(0.0, None)  # os rects no lugar novo (dt = 0: não anda)
        t.palco.elementos.insert(0, pk)
    return t, a


def _pintar(t, snap, agora, region=None, img=None):
    img = img or QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, snap, agora, mono=0.0, region=region)
    p.end()
    return img


def _cena(t, snap) -> np.ndarray:
    """Só a cena (painter na base 1920 escalado, fundo transparente), em RGBA."""
    img = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setClipRect(img.rect())  # como na pintura da tela (a cena olha o recorte)
    p.scale(S, S)
    t.paint_scene(p, snap, 0.0, S)
    p.end()
    return _np(img)


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4).copy()


def _dev(r) -> tuple[int, int, int, int]:
    return round(r.left() * S), round(r.top() * S), round(r.right() * S), round(r.bottom() * S)


# ---------------------------------------------------------------- a cena anda junto com o chão


def test_cena_transladada_pixel_a_pixel(folha_pk):
    t, a = _tela(folha_pk)
    snap, _ = _snap()
    c0 = _cena(t, snap)
    santuario.definir_deslocamento(3, 0)
    c3 = _cena(t, snap)
    # dentro do QUARTO (o recorte da cena fica parado), menos 3 px de cada lado
    x0, y0, x1, y1 = _dev(ts.QUARTO)
    x0, x1 = x0 + 3, x1 - 3
    assert np.array_equal(c3[y0:y1, x0 + 3:x1 + 3], c0[y0:y1, x0:x1])
    assert not np.array_equal(c3, c0)
    # ela, os pets e o braseiro estão na cena (pixels opacos nos retângulos deles)
    tem = {type(e).__name__ for e in t.palco.elementos}
    assert {"Gata", "Pikachu", "Braseiro"} <= tem
    for el in [a, *(e for e in t.palco.elementos if type(e).__name__ in ("Gata", "Pikachu", "Braseiro"))]:
        ex0, ey0, ex1, ey1 = _dev(el.rects()[-1])  # o lugar de agora (antes dele, o anterior)
        assert c0[max(ey0, 0):ey1, max(ex0, 0):ex1, 3].any(), type(el).__name__
        # e os retângulos de repintura andam junto
        assert all(t.no_plano(r) == r.translated(3 / S, 0) for r in el.rects())
    assert ts.plano(a) == "ambiente" and all(ts.plano(e) in ts.PLANOS for e in t.palco.elementos)


def test_molduras_e_textos_parados_e_repinta_inteira_uma_vez():
    t, _ = _tela()
    snap, agora = _snap()
    m0 = _np(_pintar(t, snap, agora))
    assert t.dirty_regions(snap, agora, QHD) == []
    santuario.definir_deslocamento(3, 0)
    assert t.dirty_regions(snap, agora, QHD) == [QRect(0, 0, QHD.width(), QHD.height())]
    m3 = _np(_pintar(t, snap, agora))
    assert t.dirty_regions(snap, agora, QHD) == []
    mold = _np(santuario.no_dispositivo("molduras", QHD).toImage())
    cheia = mold[..., 3] == 255
    assert cheia.sum() > 100_000
    assert np.array_equal(m3[cheia], m0[cheia])  # as molduras e o que está por cima delas
    assert not np.array_equal(m3, m0)
    # uma região pintada depois sai igual à tela inteira (a cena transladada no lugar certo)
    reg = ts.dev_rect(t.scene_rects()[0], S)
    sujo = QImage(QHD, QImage.Format.Format_RGB32)
    sujo.fill(QColor("#ff00ff"))
    parcial = _np(_pintar(t, snap, agora, region=reg, img=sujo))
    r = reg.intersected(QRect(0, 0, QHD.width(), QHD.height()))
    assert np.array_equal(parcial[r.top():r.bottom() + 1, r.left():r.right() + 1],
                          m3[r.top():r.bottom() + 1, r.left():r.right() + 1])


def test_clique_na_silhueta_e_balao_com_deslocamento():
    ui = WiredUI(tela="santuario", condessa=ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT))
    t = ui.main
    snap, agora = _snap(caption="Oi, Pedro!", chip="speaking", magui_state="speaking")
    _pintar(t, snap, agora)
    r0, b0 = t.MASCOT_RECT, t.balao_rect()
    santuario.definir_deslocamento(3, 0)
    _pintar(t, snap, agora)
    r3, b3 = t.MASCOT_RECT, t.balao_rect()
    assert r3 == r0.translated(3 / S, 0)
    c = QPoint(round(r3.center().x() * S), round(r3.center().y() * S))
    assert ui.hit(c, QHD, "full") == "face"
    # o balão acompanha (dentro da área livre, parada)
    assert b3.x() == pytest.approx(b0.x() + 3 / S) and b3.y() == b0.y()
    assert t.caption_hit(QPoint(round(b3.center().x() * S), round(b3.center().y() * S)), QHD)


# ---------------------------------------------------------------- a folga nas bordas


def _descoberto(dx: int) -> int:
    """Pixels na cor de reserva (magenta) com o fundo em ``dx`` e as molduras por cima."""
    santuario.definir_deslocamento(dx, 0)
    img = QImage(QHD, QImage.Format.Format_RGB32)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    p.scale(S, S)
    santuario.paint_fundo(p, S, fallback="#ff00ff")
    santuario.paint_molduras(p, S)
    p.end()
    a = _np(img)
    return int(((a[..., 2] == 255) & (a[..., 1] == 0) & (a[..., 0] == 255)).sum())


def test_sem_faixa_descoberta_com_mais_ou_menos_3(monkeypatch):
    assert santuario.FRACAO_CEU == 3.6
    assert santuario.borda_ambiente(2560) == 2 and santuario.borda_ambiente(3840) == 3
    amb, b = santuario.ambiente_estendido(QHD)
    assert b == 2 and amb.width() == QHD.width() + 4
    for dx in (-3, 3):
        assert _descoberto(dx) == 0, dx
    # sem a borda estendida, a janela das molduras na beira mostra a faixa
    monkeypatch.setattr(santuario, "FOLGA_AMBIENTE_BORDA", 0)
    santuario.limpar_cache()
    assert _descoberto(3) > 0 and _descoberto(-3) > 0

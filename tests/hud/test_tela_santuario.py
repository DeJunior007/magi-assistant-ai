"""T3 do santuário: a tela principal nova (``tela_santuario``), a chave ``[hud] tela`` e os cliques."""

from __future__ import annotations

from datetime import timedelta

import pytest
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import santuario_textos as st
from wired import tela_santuario as ts
from wired.integration import WiredUI
from wired.main_screen import MainScreen

QHD = QSize(2560, 1440)
pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _tela():
    t = ts.TelaSantuario()
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    t.palco.ator = a
    return t, a


def _snap(**kw):
    d = st.dados_exemplo()
    agora = d.pop("agora")
    s = st.snapshot(d)
    for k, v in kw.items():
        setattr(s, k, v)
    return s, agora


def _pintar(t, snap, agora, tam=QHD, region=None, img=None):
    img = img or QImage(tam, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, tam, snap, agora, mono=0.0, region=region)
    p.end()
    return img


def _centro(r, s):
    return QPoint(round(r.center().x() * s), round(r.center().y() * s))


# ---------------------------------------------------------------- monta e pinta


def test_monta_com_a_geometria_do_santuario_e_pinta():
    t, a = _tela()
    assert isinstance(t, MainScreen) and t.palco.ator is a and a.geo is geometria.SANTUARIO
    assert t.palco.elementos  # a gata (e o que mais o ator traz), sem o cenário antigo
    assert not any(type(e).__module__.startswith("wired.cenario_") for e in t.palco.elementos)
    snap, agora = _snap()
    img = _pintar(t, snap, agora)
    assert len({img.pixel(x, y) for x in range(0, 2560, 160) for y in range(0, 1440, 160)}) > 20
    # ela aparece no quarto: o retângulo dela difere da tela sem ela
    t2 = ts.TelaSantuario()
    sem = _pintar(t2, snap, agora)
    r = a.rect_dispositivo(QHD.width() / 1920)
    assert any(img.pixel(x, y) != sem.pixel(x, y) for x in range(r.left(), r.right(), 3)
               for y in range(r.top(), r.bottom(), 3))


def test_parada_so_o_relogio_suja():
    t, _ = _tela()
    snap, agora = _snap()
    _pintar(t, snap, agora)
    assert t.dirty_regions(snap, agora, QHD) == []
    sujos = t.dirty_regions(snap, agora + timedelta(seconds=1), QHD)
    rel = ts.dev_rect(ts.CAIXAS_RECT["relogio"], QHD.width() / 1920)
    assert sujos and all(rel.contains(r) for r in sujos)


def test_balao_so_com_fala_e_segue_ela():
    t, a = _tela()
    snap, agora = _snap()
    assert not t.balao_visivel(snap)
    falando, _ = _snap(caption="Oi, Pedro!", chip="speaking", magui_state="speaking")
    assert t.balao_visivel(falando)
    _pintar(t, falando, agora)
    b = t.balao_rect()
    cab = a.cabeca_rect()
    assert b.bottom() <= cab[1]  # em casa, acima da cabeça
    assert t.caption_hit(_centro(b, QHD.width() / 1920), QHD)
    # sem a fala, o lugar do balão volta a ser repintado
    sujos = t.dirty_regions(snap, agora, QHD)
    area = ts.dev_rect(t.balao_area(), QHD.width() / 1920)
    assert any(r.intersects(area) for r in sujos)


# ---------------------------------------------------------------- cliques


def test_hit_test_player_led_unidades_e_o_clima_nao_e_botao():
    t, _ = _tela()
    snap, agora = _snap()
    _pintar(t, snap, agora)
    s = QHD.width() / 1920
    for nome, r in ts.BTNS.items():
        assert t.hit_test(_centro(r, s), QHD) == nome
    assert t.hit_test(_centro(ts.LED_BTN, s), QHD) == "led"
    # o clima do topo não é botão
    assert t.hit_test(_centro(ts.CAIXAS_RECT["clima"], s), QHD) is None
    assert t.hit_test(_centro(ts.CLIMA_ICONE, s), QHD) is None
    assert t.hit_test(_centro(ts.CAIXAS_RECT["balthasar"], s), QHD) == "card:gpu"
    assert t.hit_test(QPoint(1300, 1100), QHD) is None  # o meio do LOAD HISTORY não é clicável


def test_face_na_silhueta_dela_onde_ela_estiver():
    ui = WiredUI(tela="santuario", condessa=ca.CondessaAtor(relogio=lambda: 0.0, diretor=False,
                                                              geo=geometria.SANTUARIO))
    t = ui.main
    snap, agora = _snap()
    _pintar(t, snap, agora)
    s = QHD.width() / 1920
    r = t.MASCOT_RECT
    assert ui.hit(_centro(r, s), QHD, "full") == "face"
    a = ui.condessa
    a._x, a._piso = geometria.SANTUARIO.pontos["terminal"]
    _pintar(t, snap, agora)
    r2 = t.MASCOT_RECT
    assert r2.center().x() > r.center().x() + 100
    assert ui.hit(_centro(r2, s), QHD, "full") == "face"
    assert ui.hit(_centro(r, s), QHD, "full") != "face"


# ---------------------------------------------------------------- a chave [hud] tela


def test_chave_tela(tmp_path, monkeypatch):
    monkeypatch.delenv(ts.ENV_TELA, raising=False)
    cfg = tmp_path / "config.toml"
    assert ts.tela_config(cfg) == "santuario"  # sem arquivo: o padrão (D1)
    cfg.write_text('[hud]\ntela = "pixel"\n', encoding="utf-8")
    assert ts.tela_config(cfg) == "pixel"
    cfg.write_text('[hud]\ntela = "outra"\n', encoding="utf-8")
    assert ts.tela_config(cfg) == "santuario"
    cfg.write_text("[hud\n", encoding="utf-8")
    assert ts.tela_config(cfg) == "santuario"
    monkeypatch.setenv("MAGI_CONFIG", str(cfg))
    cfg.write_text('[hud]\ntela = "pixel"\n', encoding="utf-8")
    assert ts.escolher_tela() == "pixel"
    monkeypatch.setenv(ts.ENV_TELA, "santuario")
    assert ts.escolher_tela() == "santuario"


def test_sem_camadas_cai_na_pixel(monkeypatch, caplog):
    monkeypatch.setenv(ts.ENV_TELA, "santuario")
    monkeypatch.setattr(santuario, "camadas_ok", lambda: False)
    assert ts.escolher_tela() == "pixel"
    assert "pixel" in caplog.text
    ui = WiredUI(condessa=False)
    assert type(ui.main) is MainScreen and ui.tela == "pixel"


def test_wired_ui_escolhe_a_tela(monkeypatch):
    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    assert type(WiredUI().main) is MainScreen  # os testes antigos rodam na "pixel" (conftest)
    ui = WiredUI(tela="santuario")
    assert isinstance(ui.main, ts.TelaSantuario)
    monkeypatch.delenv("MAGI_NO_CONDESSA")
    ui = WiredUI(tela="santuario")
    assert ui.condessa is not None and ui.condessa.geo is geometria.SANTUARIO
    assert ui.main.palco.ator is ui.condessa


def test_regiao_pinta_igual_a_tela_inteira():
    t, _ = _tela()
    snap, agora = _snap()
    inteira = _pintar(t, snap, agora)
    t2, _ = _tela()
    img = QImage(QHD, QImage.Format.Format_RGB32)
    for y in range(0, 1440, 480):
        for x in range(0, 2560, 640):
            _pintar(t2, snap, agora, region=QRect(x, y, 640, 480), img=img)
    assert img == inteira


# ---------------------------------------------------------------- (F0) as caixas de texto em camada


def _arr(img):
    import numpy as np

    img = img.convertToFormat(QImage.Format.Format_RGB32)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine()).copy()


def test_as_caixas_em_camada_pintam_igual_ao_texto_direto(monkeypatch):
    t, _ = _tela()
    snap, agora = _snap()
    t._camada_caixa.clear()
    refeita = _arr(_pintar(t, snap, agora))
    assert t._camada_caixa  # as caixas ficaram guardadas
    guardada = _arr(_pintar(t, snap, agora))
    monkeypatch.setattr(ts.TelaSantuario, "_desenhar_caixas",
                        lambda self, p, s, dados, caixas, sn, now: st.desenhar(p, s, dados, caixas))
    direto = _arr(_pintar(t, snap, agora))
    assert (refeita == direto).all() and (guardada == direto).all()


def test_a_camada_da_caixa_refaz_quando_o_valor_muda():
    t, _ = _tela()
    snap, agora = _snap(cpu=12.0)
    _pintar(t, snap, agora)
    antes = {n: c[1] for n, c in t._camada_caixa.items()}
    snap2, _ = _snap(cpu=97.0)
    _pintar(t, snap2, agora)
    mudaram = {n for n, c in t._camada_caixa.items() if c[1] is not antes[n]}
    assert "melchior" in mudaram  # a unidade da CPU
    assert "rede" not in mudaram and "spec" not in mudaram  # as outras ficam as mesmas


# ---------------------------------------------------------------- (2026-12-30) um quadro em vários pedaços


def _pedacos():
    """Retângulos que pegam ela, a gata, as caixas de texto e o balão (como os de um quadro do HUD)."""
    caixas = ((0, 0, 900, 700), (900, 0, 1660, 700), (0, 700, 1400, 740), (1400, 700, 1160, 740))
    return [QRect(*c) for c in caixas]


def test_os_pedacos_de_um_quadro_medem_os_vivos_e_as_caixas_uma_vez_so(monkeypatch):
    t, _ = _tela()
    snap, agora = _snap()
    _pintar(t, snap, agora)
    vivos, caixas, dados = [], [], []
    v, c, d = t._vivos, t._chave_caixa, t.dados
    monkeypatch.setattr(t, "_vivos", lambda *a: vivos.append(1) or v(*a))
    monkeypatch.setattr(t, "_chave_caixa", lambda nome, *a: caixas.append(nome) or c(nome, *a))
    monkeypatch.setattr(t, "dados", lambda *a: dados.append(1) or d(*a))
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    for r in _pedacos():
        t.paint(p, QHD, snap, agora, mono=0.0, region=r)
    p.end()
    assert len(vivos) == 1 and len(dados) == 1
    assert caixas and len(caixas) == len(set(caixas))
    t.scene_tick(1.0, QHD)  # o palco andou: o quadro seguinte mede de novo
    _pintar(t, snap, agora, region=QRect(0, 0, 900, 700))
    assert len(vivos) == 2


def test_os_pedacos_de_um_quadro_dao_a_mesma_imagem_que_a_tela_inteira():
    t, _ = _tela()
    snap, agora = _snap(caption="Oi! Fala no meio do quadro.", chip="speaking", magui_state="speaking")
    t.clock = lambda: 5.0
    _pintar(t, snap, agora)
    t.balao.pronto()
    inteira = _pintar(t, snap, agora)
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    for r in _pedacos():
        t.paint(p, QHD, snap, agora, mono=0.0, region=r)
    p.end()
    assert t.balao.vivo and img == inteira


def test_o_mesmo_painter_depois_de_um_tick_mede_de_novo():
    """Quem guarda o ``QPainter`` entre dois quadros não vê o quadro velho."""
    t, a = _tela()
    snap, agora = _snap()
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, snap, agora, mono=0.0)
    antes = t._quadro
    a._x += 60
    t.scene_tick(1.0, QHD)
    t.paint(p, QHD, snap, agora, mono=1.0)
    p.end()
    assert t._quadro is not antes and t._quadro.dev["scene"] != antes.dev["scene"]

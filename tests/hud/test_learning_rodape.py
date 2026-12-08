"""O LEARNING do rodapé (2026-12-06): o clique do Learning Mode depois que o botão do topo do santuário deu
lugar ao clima, nas três telas com o rodapé do HUD, e o "Learning Mode" da bandeja."""

from __future__ import annotations

import json
import math

import alternar as al
import pytest
from PySide6.QtCore import QPointF, QSize
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria, santuario
from wired import learning_rodape as LR
from wired import main_screen as ms
from wired import santuario_layout as L
from wired import santuario_textos as st
from wired import tela_santuario as ts

QHD = QSize(2560, 1440)


# ---------------------------------------------------------------- o realce (sem Qt)


def _andar(r: LR.Realce, mono: float, fim: float, quieto=False) -> tuple[float, int]:
    n = 0
    while mono < fim:
        sujo, prazo = r.tick(mono, quieto)
        n += sujo
        mono = min(prazo, mono + 0.5) if prazo != math.inf else mono + 0.5
    return mono, n


def test_o_hover_acende_aos_poucos_e_apaga_igual():
    r = LR.Realce()
    r.tick(0.0)
    assert r.hover(True) and not r.hover(True)
    mono, n = _andar(r, 0.0, 1.0)
    assert r.mostra() == 1.0 and 2 <= n <= LR.PASSOS + 1  # em degraus, não num salto
    assert r.tick(mono)[1] == math.inf  # parado: nada a fazer
    r.hover(False)
    _, n = _andar(r, mono, mono + 1.0)
    assert r.mostra() == 0.0 and n >= 2


def test_com_jogo_aberto_o_hover_acende_direto():
    r = LR.Realce()
    r.hover(True)
    sujo, prazo = r.tick(0.0, quieto=True)
    assert sujo and r.mostra() == 1.0 and prazo == math.inf


def test_o_clique_da_o_tcham_que_se_desfaz():
    r = LR.Realce()
    r.tick(0.0)
    r.apertar(1.0)
    assert r.tcham(1.0) == 1.0 and 0 < r.tcham(1.0 + LR.TCHAM_S / 2) < 1
    assert r.tcham(1.0 + LR.TCHAM_S + 0.01) == 0
    base, acesa, rosa = "#000000", "#ffffff", "#ff0000"
    assert r.cor(base, acesa, rosa, 1.0) == rosa and r.cor(base, acesa, rosa, 5.0) == base
    _, n = _andar(r, 1.0, 2.0)
    assert n >= 3  # o tcham em vários quadros


def test_misturar():
    assert LR.misturar("#000000", "#ffffff", 0.5) == "#808080"
    assert LR.misturar("#102030", "#ffffff", -1) == "#102030"


# ---------------------------------------------------------------- o santuário


def _tela():
    t = ts.TelaSantuario()
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    return t


def _pintar(t, mono, img=None):
    d = st.dados_exemplo() | {"gaming": False}
    agora = d.pop("agora")
    img = img or QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    t.paint(p, QHD, st.snapshot(d), agora, mono=mono)
    p.end()
    return img


def test_o_rodape_do_santuario_diz_learning_antes_do_meta_m():
    img = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    regs = st.desenhar(p, QHD.width() / 1920, st.dados_exemplo(), ["rodape"])
    p.end()
    palavra = next(r for r in regs if r.texto == LR.ROTULO)
    resto = next(r for r in regs if r.texto.endswith(L.RODAPE_DIREITA))
    assert palavra.rect.right() < resto.rect.left() and resto.texto.lstrip().startswith("·")
    assert palavra.cor == resto.cor == L.cor("mu", L.CAIXAS["rodape"])  # a mesma fonte e a mesma cor
    assert palavra.px == resto.px >= 26  # nunca menor que 26 px em QHD
    caixa = st.learning_rodape(QHD.width(), QHD.height())[0]
    ponto = resto.rect.left() + QFontMetrics(st.fonts.font("pixel", resto.px)).horizontalAdvance(" ")
    assert caixa.contains(palavra.rect) and caixa.right() < ponto  # o clique não pega o "·" nem o META+M


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_no_santuario_o_hover_acende_e_o_clique_e_do_learning():
    t = _tela()
    _pintar(t, 0.0)
    c = t.learning_rect().center()
    pos = QPointF(c.x() * QHD.width() / 1920, c.y() * QHD.width() / 1920)
    assert t.hit_test(pos, QHD) == LR.ALVO and t.hover_test(pos, QHD) == LR.ALVO
    caixa = st.learning_rodape(QHD.width(), QHD.height())[0]
    antes = _pintar(t, 0.0).copy(caixa)
    assert t.set_hover(LR.ALVO)
    mono, sujos = 0.0, 0
    while mono < 1.0:
        rects, prazo = t.scene_tick(mono, QHD)
        sujos += any(r.intersects(caixa) for r in rects)
        mono = max(mono + 0.01, min(prazo, mono + 0.1))
    assert sujos >= 2 and t.learning.mostra() == 1.0  # acendeu em degraus, cada um repintado
    depois = _pintar(t, mono).copy(caixa)
    assert antes != depois
    acesa = QColor(L.cor("tx", L.CAIXAS["rodape"]))
    pontos = ((x, y) for x in range(depois.width()) for y in range(depois.height()))
    assert any(QColor(depois.pixel(x, y)) == acesa for x, y in pontos)


# ---------------------------------------------------------------- a tela pixel e o Modo Discreto


def test_na_tela_pixel_o_learning_fica_antes_do_meta_m_sem_encostar():
    s = ms.MainScreen()
    xr, caixa = ms.learning_rodape_caixa(ms.FOOT_RIGHT, ms.FOOT_Y)
    assert caixa.right() < xr and caixa.left() > 1000  # à esquerda do META+M, longe do log do meio
    assert s.hit_rects()[LR.ALVO] == s.learning_rect() and "learning" in s.hit_rects()  # o do topo continua
    assert LR.ALVO in s.groups() and LR.ALVO in s.hover_rects()


def test_no_modo_discreto_tambem():
    from wired import tela_discreta as td

    t = td.criar()
    if t is None:
        pytest.skip("sem a arte do Modo Discreto")
    assert LR.ALVO in t.hit_rects() and LR.ALVO in t.groups() and LR.ALVO in t.hover_rects()


# ---------------------------------------------------------------- o HUD e a bandeja


@pytest.fixture
def hud(tmp_path, monkeypatch):
    import gamerhud
    import hud_bridge
    from wired import reactions

    for name in ("GENRES_FILE", "CLEANUP_FILE", "TASTE_FILE", "SEEN_FILE", "FAVORITES_FILE", "SPEECH_FILE"):
        monkeypatch.setattr(reactions, name, tmp_path / "reacoes" / name.lower())
    cfg = {"view": "full", "transition": False, "ui": "wired", "rgb_sync": False}
    monkeypatch.setattr(gamerhud, "load_settings", lambda: dict(cfg))
    monkeypatch.setattr(gamerhud, "save_settings", lambda d: None)
    monkeypatch.setattr(gamerhud.orgb, "board_color", lambda: None)
    bridge = hud_bridge.HudBridge(tmp_path / "hud.sock")
    w = gamerhud.HUD({"seg": "Hack"}, bridge=bridge)
    w.resize(1920, 1080)
    w.test_cfg = cfg
    yield w
    for name in ("face_timer", "anim_timer", "data_timer", "rgb_timer", "wired_timer", "caption_timer"):
        t = getattr(w, name, None)
        if t is not None:
            t.stop()
    bridge.stop()
    w.hide()
    w.deleteLater()


def test_o_clique_no_rodape_pede_o_mesmo_que_o_botao(hud, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QMouseEvent

    sent = []
    monkeypatch.setattr(hud.bridge, "send_lm", lambda t, f=None: sent.append((t, f)) or True)
    scr = hud.wired.screen(hud.view)
    c = scr.learning_rect().center()
    ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, c, c, Qt.MouseButton.LeftButton,
                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    hud.mousePressEvent(ev)
    assert sent == [("lm_mode", {"on": True})]
    assert scr.learning._tcham_em is not None  # o tcham do clique


def test_a_bandeja_pede_o_learning_mode(hud, monkeypatch):
    import gamerhud

    sent = []
    monkeypatch.setattr(hud.bridge, "send_lm", lambda t, f=None: sent.append((t, f)) or True)
    hud.test_cfg["learning_pedido"] = 123.0
    monkeypatch.setattr(gamerhud, "settings_mtime", lambda: hud.settings_mtime + 1.0)
    hud.poll_rgb()
    assert sent == [("lm_mode", {"on": True})]
    hud.poll_rgb()  # o mesmo pedido não vale duas vezes
    assert len(sent) == 1
    hud.view = "learning"
    hud.test_cfg["learning_pedido"] = 124.0
    hud.poll_rgb()
    assert sent[-1] == ("lm_mode", {"on": False})  # de novo: desliga


def test_pedir_learning_grava_um_pedido_novo(tmp_path):
    s = tmp_path / "settings.json"
    s.write_text(json.dumps({"view": "idle", "rgb_sync": False}))
    a = al.pedir_learning(s, agora=10.0)
    b = al.pedir_learning(s, agora=10.0)
    cfg = json.loads(s.read_text())
    assert a != b and cfg["learning_pedido"] == b and cfg["view"] == "idle" and cfg["rgb_sync"] is False
    s.write_text("quebrado")
    assert al.pedir_learning(s, agora=5.0) == 5.0

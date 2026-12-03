"""Modo Discreto (view idle): Modo Discreto, escolha pela hora, encaixe no ``WiredUI``, repintura parcial
pixel-idêntica à tela refeita e retângulos sujos que cobrem tudo o que mudou."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QImage, QPainter, QRegion
from wired import tela_base as tb
from wired import tela_discreta
from wired.main_screen import Snapshot

SIZE = QSize(2560, 1440)
TARDE = datetime(2026, 11, 9, 15, 3, 4)
ANOITECER = datetime(2026, 11, 9, 19, 0, 0)
MADRUGADA = datetime(2026, 11, 10, 5, 30, 0)
MEIA_NOITE = datetime(2026, 11, 10, 0, 5, 0)

pytestmark = pytest.mark.skipif(not tb.ok("ocioso"), reason="sem a arte das telas")


class _Relogio(datetime):
    """O relógio do estado dela: a última hora pintada. A cena daqui não tem ``fonte_estado`` e usaria a hora
    do computador: o resultado mudaria conforme o horário em que o teste roda."""

    hora = TARDE

    @classmethod
    def now(cls, tz=None):
        return cls.hora


@pytest.fixture(autouse=True)
def _relogio_parado(monkeypatch):
    monkeypatch.setattr(_Relogio, "hora", TARDE)
    monkeypatch.setattr(tb, "datetime", _Relogio)


def criar(clk):
    t = tela_discreta.criar(rng=random.Random(3), relogio=lambda: clk[0])
    assert t is not None
    return t


def pintar(t, when, estado="sleeping", mono=1000.0, size=SIZE):
    _Relogio.hora = when
    img = QImage(size, QImage.Format.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    t.paint(p, size, Snapshot(magui_state=estado), when, mono=mono)
    p.end()
    return img


def test_ampliar_e_vizinho_mais_proximo_em_blocos_inteiros():
    a = np.random.default_rng(1).integers(0, 255, (7, 5, 4), dtype=np.uint8)
    a[..., 3] = 255
    img, pos = tb.ampliar(a, tb.Grade(9, 9, -2, 0))
    assert pos == QPoint(-2, 0) and (img.width(), img.height()) == (45, 63)
    big = np.repeat(np.repeat(a, 9, 0), 9, 1)
    got = img.convertToFormat(QImage.Format.Format_RGBA8888)
    buf = np.frombuffer(got.constBits(), np.uint8).reshape(63, got.bytesPerLine())
    arr = buf[:, :45 * 4].reshape(63, 45, 4)
    assert np.array_equal(arr, big)


def test_hora_escolhe_a_tela_e_o_estado_dela():
    assert tb.fase_em(TARDE).modo == "ocioso" and tb.fase_em(TARDE).dia
    assert tb.fase_em(MEIA_NOITE).modo == "ocioso"  # a qualquer hora (o Cartão é o overlay)
    f = tb.fase_em(MADRUGADA)
    assert f.modo == "ocioso" and f.cochilo and f.lua
    assert not tb.fase_em(TARDE).lua and not tb.fase_em(TARDE).noite  # some de dia
    assert tb.fase_em(MEIA_NOITE).luzes < tb.fase_em(ANOITECER).luzes + 1e-9
    assert tb.estado_texto("sleeping") == "DORMINDO" and tb.estado_texto("sleeping", True) == "COCHILANDO"
    assert tb.estado_texto("listening") == "OUVINDO" and tb.estado_texto("happy") == "ACORDADA"


def test_modo_ocioso_atores_em_k2_no_apoio_do_json():
    clk = [1000.0]
    t = criar(clk)
    pintar(t, TARDE)
    c = t.cena
    assert c.condessa.tag == "sentada" and c.gata.tag == "gato-sentado"
    assert c.condessa.kx == 2.0
    ap = c.cam.meta["apoio"]["condessa"]["tela"]
    f = c.condessa.folha
    r = c.condessa.rect()
    assert (r.x() + f.apoio[0] * 2, r.y() + f.apoio[1] * 2) == tuple(ap)
    assert t.estado_texto() == tela_discreta.SUBTITULOS["parada"] == "A Condessa está de olho, quietinha."
    t2 = criar([1000.0])
    pintar(t2, MADRUGADA)
    assert t2.cena.condessa.tag == "dormindo-sentada" and t2.estado_texto() == "A Condessa pegou no sono..."
    t3 = criar([1000.0])
    pintar(t3, MEIA_NOITE)  # à noite também é o Modo Discreto (o Cartão Noturno é o overlay)
    assert t3.cena.condessa.tag == "dormindo-sentada" and t3.cena.fase.lua and t3.cena.fase.noite


def test_estado_dela_troca_atores_e_subtitulo_so_no_que_mudou():
    clk = [1000.0]
    t = criar(clk)
    pintar(t, MADRUGADA)
    assert t.dirty_regions(Snapshot(magui_state="sleeping"), MADRUGADA, SIZE) == []
    rs = t.dirty_regions(Snapshot(magui_state="listening"), MADRUGADA, SIZE)
    assert rs and all(r.width() < SIZE.width() for r in rs)  # nunca a tela inteira
    assert t.cena.condessa.tag == "sentada" and t.estado_texto() == "A Condessa está ouvindo."
    cond = QRegion(t.cena.condessa.rect())
    assert any(not QRegion(r).intersected(cond).isEmpty() for r in rs)


@pytest.mark.parametrize("when", [TARDE, ANOITECER, MADRUGADA])
def test_remendo_e_identico_a_tela_refeita_e_cobre_o_que_mudou(when):
    """Simula 90 s do laço (scene_tick no prazo pedido): a camada estática remendada só nos retângulos
    devolvidos é idêntica, pixel a pixel, à refeita inteira, e nada muda fora deles."""
    clk = [1000.0]
    t = criar(clk)
    pintar(t, when)
    v = t.cena.vento
    v.rajadas = [tb.Rajada(1003.0, 1.0, 1.2, 3.0, 2.2)]
    prazo, mudancas = clk[0], 0
    while clk[0] < 1090.0:
        clk[0] = prazo
        antes = t.imagem().copy()
        rects, prazo = t.scene_tick(clk[0], SIZE)
        assert prazo > clk[0]
        a = antes.copy()
        p = QPainter(a)
        for r in rects:
            p.drawImage(r, t.imagem(), r)
        p.end()
        assert a == t.imagem()  # nada mudou fora dos retângulos
        mudancas += bool(rects)
    assert mudancas > 10
    remendada = t.imagem().copy()
    t._compor([remendada.rect()], SIZE)
    assert remendada == t.imagem()


def test_paint_por_regiao_e_igual_ao_paint_inteiro():
    clk = [1000.0]
    t = criar(clk)
    a = pintar(t, ANOITECER, mono=clk[0])
    b = QImage(SIZE, QImage.Format.Format_RGB32)
    b.fill(0)
    p = QPainter(b)
    for x in range(0, 2560, 640):
        for y in range(0, 1440, 480):
            t.paint(p, SIZE, Snapshot(), ANOITECER, mono=clk[0], region=QRect(x, y, 640, 480))
    p.end()
    assert a == b


def test_cliques_face_e_sem_botao_learning():
    from wired.integration import WiredUI
    ui = WiredUI()
    scr = ui.screen("idle")
    assert isinstance(scr, tela_discreta.TelaDiscreta)
    pintar(scr, TARDE)
    c = scr.cena.condessa.rect().center()
    assert ui.hit(c, SIZE, "idle") == "face"
    s = SIZE.width() / 1920
    from wired.main_screen import LEARN_BTN
    lb = LEARN_BTN.center()  # o topo do Modo Discreto não tem o botão LEARNING
    assert ui.hit(QPoint(round(lb.x() * s), round(lb.y() * s)), SIZE, "idle") is None
    assert ui.hit(QPoint(600, 1000), SIZE, "idle") is None


def test_sem_arte_cai_na_tela_de_espera(monkeypatch, tmp_path):
    from wired.integration import WiredUI
    from wired.standby_screen import StandbyScreen
    monkeypatch.setattr(tb, "TELAS_DIR", tmp_path)
    monkeypatch.setattr(tb, "ATORES_DIR", tmp_path / "atores")
    assert tela_discreta.criar() is None
    assert isinstance(WiredUI().screen("idle"), StandbyScreen)
    monkeypatch.undo()
    monkeypatch.setenv("MAGI_NO_TELAS", "1")
    assert tela_discreta.criar() is None


def test_outro_tamanho_nao_quebra():
    t = criar([1000.0])
    img = pintar(t, TARDE, size=QSize(1920, 1080))
    assert img.size() == QSize(1920, 1080)
    rs, prazo = t.scene_tick(1001.0, QSize(1920, 1080))
    assert prazo > 1001.0


SUMARIO = {
    "t": "lm_summary", "session_id": "LS-20261007-01", "n": 1,
    "started_at": "2026-10-07T17:00:00", "ended_at": "2026-10-07T17:24:00", "duration_s": 1440,
    "end_reason": "button", "n_msgs": 38, "n_you": 19, "obs_count": 6,
    "practiced": ["Prepositions", "Past tense"], "new_words": ["repository", "deploy", "assistant"],
    "saved": ["assistant"], "more_practiced": 0, "more_words": 2, "topics": ["free"],
}


@pytest.mark.parametrize("when", [TARDE, MEIA_NOITE])
def test_cartao_last_session_aparece_sem_cobrir_ela_nem_o_texto(when, monkeypatch):
    from wired.integration import WiredUI
    ui = WiredUI()
    scr = ui.screen("idle")
    antes = pintar(scr, when)
    r = scr.SUMMARY_RECT
    assert not r.intersects(scr.MASCOT_RECT)
    assert all(not r.intersects(g) for n, gs in scr.groups().items() if n in ("clock", "estado", "talk")
               for g in gs)
    assert r.bottom() * SIZE.width() / 1920 < 1316 - 8  # acima da regra do rodapé
    monkeypatch.setattr(ui, "summary_now", lambda now=None: SUMARIO)
    scr.summary = ui.summary_now
    depois = pintar(scr, when)
    box = r.toAlignedRect()
    s = SIZE.width() / 1920
    dev = QRect(round(box.x() * s), round(box.y() * s), round(box.width() * s), round(box.height() * s))
    assert depois.copy(dev) != antes.copy(dev)
    c = r.center()
    assert ui.hit(QPoint(round(c.x() * s), round(c.y() * s)), SIZE, "idle") == "lm_summary"


def test_textos_do_modo_discreto():
    from wired import tela_texto as tt
    assert (tt.ROTULO, tt.ROTULO_JP) == ("MODO DISCRETO", "控えめ")
    assert tt.TITULO == "Tudo em ordem, sem barulho."
    assert tt.AVISO == "Meta+M volta ao painel completo."
    assert tt.FOOT_RIGHT == "META+M · CONDESSA · LOW PROFILE"
    assert set(tela_discreta.SUBTITULOS.values()) == {
        "A Condessa está de olho, quietinha.", "A Condessa cochilou um pouquinho...",
        "A Condessa pegou no sono...", "A Condessa está ouvindo.", "A Condessa está pensando...",
        "A Condessa está falando."}


def test_parada_a_tarde_cochila_de_vez_em_quando():
    """O cochilo vem da rotina (``condessa_estado.cochilo_da_faixa``): neste dia há um às 15:26:14, 98 s."""
    clk = [1000.0]
    t = criar(clk)
    antes = datetime(2026, 11, 9, 15, 26, 5)
    pintar(t, antes)
    c = t.cena
    assert c.condessa.tag == "sentada"
    vistos = []
    for k in range(600):
        clk[0] += 0.25
        _Relogio.hora = antes + timedelta(seconds=(k + 1) / 4)
        t.scene_tick(clk[0], SIZE)
        vistos.append((c.condessa.tag, t.estado_texto()))
    assert ("cochilar", "A Condessa cochilou um pouquinho...") in vistos
    assert vistos[-1] == ("sentada", "A Condessa está de olho, quietinha.")

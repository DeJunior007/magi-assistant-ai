"""O mouse nela, no HUD com o santuário (condessa-companhia, A2): alvo, resposta na hora, cursor, h10."""
import math
import time
from types import SimpleNamespace as NS

import gamerhud
import hud_bridge
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QImage, QMouseEvent, QPainter
from PySide6.QtTest import QTest
from wired import condessa_ator as ca
from wired import condessa_estado, santuario
from wired.companhia import alvos
from wired.companhia import cliques as wc
from wired.data import NetRate
from wired.integration import WiredUI

SIZE = QSize(2560, 1440)
ESQ, SEM = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

#: (tag, quadro, {parte: ponto do quadro olhado na arte}): em pé, virada, dormindo, sentada, deitada, PC…
POSES = [
    ("idle", 4, {"rosto": (68, 88), "cabelo": (75, 40), "botas": (55, 245), "chaveiro": (69, 163),
                 "corpo": (60, 190), None: (5, 5)}),
    ("idle-virada", 4, {"rosto": (55, 80), "cabelo": (90, 45), "botas": (55, 245), "chaveiro": (69, 163)}),
    ("andar~", 5, {"rosto": (98, 78), "cabelo": (75, 50), "chaveiro": (87, 168)}),
    ("dormindo", 20, {"rosto": (68, 88), "cabelo": (75, 40), "botas": (55, 245)}),
    ("fogueira:sentada", 3, {"rosto": (108, 160), "cabelo": (130, 120), "botas": (85, 250),
                             "chaveiro": (135, 238), None: (60, 120)}),
    ("fogueira:dormindo-deitada", 15, {"rosto": (75, 225), "cabelo": (50, 190), "botas": (150, 250),
                                       None: (150, 160)}),
    ("costas2:digitando", 5, {"cabelo": (74, 80), "botas": (60, 245)}),
    ("pcsentada:teclar", 10, {"cabelo": (90, 60), "botas": (125, 228)}),
    ("comer2:comer-onigiri", 60, {"rosto": (60, 88), "cabelo": (75, 40), "chaveiro": (69, 163)}),
]


class Fake(NetRate):
    def __init__(self):
        self.active, self.title, self.artist, self.poll = False, None, None, lambda *a, **k: None
        super().__init__(path="/nonexistent")

    def tick(self, *_):
        pass


@pytest.fixture
def hud(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_TELA", "santuario")
    cfg = {"view": "full", "transition": False, "ui": "wired"}
    monkeypatch.setattr(gamerhud, "load_settings", lambda: cfg)
    monkeypatch.setattr(gamerhud, "save_settings", lambda d: None)
    monkeypatch.setattr(gamerhud.orgb, "board_color", lambda: None)
    monkeypatch.setattr(gamerhud, "WiredUI", lambda: WiredUI(net=Fake()))
    # sem isto, na hora de um cochilo sorteado (ou à noite) ela nascia dormindo e os testes falhavam
    monkeypatch.setattr(condessa_estado, "rotina", lambda *a, **k: "acordada")
    w = gamerhud.HUD({"seg": "Hack"}, bridge=hud_bridge.HudBridge(tmp_path / "hud.sock"))
    w.resize(SIZE)
    w.gestos = []
    w.wired.gesto = lambda nome, causa, *, prio=1: w.gestos.append(nome) or True
    w.cliques.rng.random = lambda: 0.999
    quadro(w, "idle", 4)
    yield w
    for t in vars(w).values():
        if hasattr(t, "stop") and hasattr(t, "isActive"):
            t.stop()
    w.bridge.stop()
    w.hide()
    w.deleteLater()


def quadro(w, tag, n):
    """Para ela no quadro ``n`` da tag."""
    a = w.wired.main.palco.ator
    i = a.folha.tags[tag].de + n
    a.player = NS(indice=i, tag=tag, loop_atual=tag, quadro=n)
    a.tick = lambda mono: (False, math.inf)
    a._cabelo_passo = lambda: (-1, math.inf)
    return a, i


def na_tela(w, x, y):
    _i, img, r = w.wired.main._quadro_dela()
    k = r.width() / img.width()
    return QPointF(r.x() + (x + .5) * k, r.y() + (y + .5) * k)


def clicar(w, pos, botao=ESQ):
    QTest.mouseClick(w, botao, SEM, pos.toPoint() if isinstance(pos, QPointF) else pos)


def mover(w, pos):
    w.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, pos, Qt.MouseButton.NoButton,
                                 Qt.MouseButton.NoButton, SEM))


@pytest.mark.parametrize(("tag", "n", "pontos"), POSES, ids=[p[0] for p in POSES])
def test_c2_varre_o_corpo_nas_poses(hud, tag, n, pontos):
    a, i = quadro(hud, tag, n)
    achado = {p: hud.wired.main.alvo_dela(na_tela(hud, *xy), SIZE) for p, xy in pontos.items()}
    assert achado == {p: p for p in pontos}
    im = a.quadros.imagem(i)
    mapa = hud.wired.main._mapa_dela(i)
    for y in range(0, im.height(), 7):  # o transparente nunca é ela
        for x in range(0, im.width(), 7):
            assert im.pixel(x, y) >> 24 or mapa[y, x] == 0


def test_c2_espelhada_e_a_mesma_virada():
    a = ca.criar()
    anc = ca._ancoras(str(ca.ANCORA_JSON), str(ca.FOLHA_JSON), ca.TEMAS)
    from wired.tela_santuario import _rgba

    d, e = (a.folha.tags[t].de + 5 for t in ("andar", "andar~"))
    md, me = (alvos.classificar(_rgba(a.quadros.imagem(i)), anc.do_indice(i)) for i in (d, e))
    assert (md[:, ::-1] == me).mean() > 0.995


def test_transparente_ao_lado_dela_nao_conta(hud):
    pos = na_tela(hud, 5, 5)
    x0, y0, *_ = hud.wired.main.palco.ator.quadros.caixa_opaca(4)
    canto = na_tela(hud, x0 + 1, y0 + 1)
    assert hud.clickable(canto) != "face" and hud.clickable(pos) != "face"
    clicar(hud, canto)
    assert hud.wired.snap.caption is None


def test_clique_responde_na_hora_sem_o_tique(hud):
    pos = na_tela(hud, 60, 190)
    t0 = time.perf_counter()
    clicar(hud, pos)
    gasto = time.perf_counter() - t0
    print(f"clique → fala: {gasto * 1000:.0f} ms")
    assert hud.wired.snap.caption and len(hud.gestos) == 1
    hud.wired.main._balao_tick(hud.wired.snap)
    assert hud.wired.main.balao.vivo and gasto < 0.15
    assert hud.wired.main._pulso_ate > time.monotonic() - 1


@pytest.mark.parametrize("modo", ["acordada", "dormindo", "pc", "comendo", "brava"])
def test_pronto_1_responde_em_qualquer_estado(hud, monkeypatch, modo):
    if modo == "brava":
        hud.cliques.brava_ate = time.time() + 60
    sit = wc.Situacao("acordada" if modo == "brava" else modo, hud.wired.snap)
    monkeypatch.setattr(hud, "situacao", lambda: sit)
    clicar(hud, na_tela(hud, 60, 190))
    assert hud.wired.snap.caption


def test_a_mesma_fala_de_novo_abre_o_balao(hud):
    main = hud.wired.main
    main._lida = "Oi. Pois não?"
    clicar(hud, na_tela(hud, 60, 190))
    assert main._balao_quer(hud.wired.snap) == "texto"


def test_situacao_pela_pose_e_pelo_diretor(hud):
    assert hud.situacao().modo == "acordada"
    for tag, modo in (("pcsentada:teclar", "pc"), ("comer2:comer-onigiri", "comendo")):
        quadro(hud, tag, 3)
        assert hud.situacao().modo == modo
    hud.wired.condessa_diretor.loop = "dormindo"
    assert hud.situacao().modo == "dormindo"


def test_duplo_abre_a_conversa_ou_ela_so_fala(hud):
    pos = na_tela(hud, 60, 190)
    clicar(hud, pos)
    clicar(hud, pos)
    assert hud.duplo_timer.isActive()
    hud.duplo_timer.stop()
    hud.face_duplo()
    assert hud.wired.snap.caption == wc.FALAS["menu"][0]
    abertas = []
    hud.conversa.abrir_menu = lambda: abertas.append(1) or True
    hud.wired.snap.caption = None
    hud.face_duplo()
    assert abertas == [1] and hud.wired.snap.caption is None


def test_c1_dez_cliques_rapidos_nao_abrem_a_conversa(hud):
    hud.conversa.abrir_menu = lambda: pytest.fail("abriu no meio da rajada")
    hud.cliques.relogio = lambda: time.mktime((2026, 12, 8, 15, 0, 0, 0, 0, -1))
    pos = na_tela(hud, 60, 190)
    for _ in range(10):
        clicar(hud, pos)
    assert hud.cliques.brava and hud.gestos[-1] == "brava" and not hud.duplo_timer.isActive()


def test_c4_segurar_responde_com_o_botao_apertado(hud):
    hud.wired.snap.disk_pct = 93.0
    QTest.mousePress(hud, ESQ, SEM, na_tela(hud, 60, 190).toPoint())
    assert hud.long_timer.isActive() and hud.long_timer.interval() == 800
    hud.long_timer.stop()
    hud.face_segurou()
    assert hud.wired.snap.caption.startswith("Disco em 93%.")
    QTest.mouseRelease(hud, ESQ, SEM, na_tela(hud, 60, 190).toPoint())
    assert not hud.face_ptt_timer.isActive()  # soltar depois não é outro clique


def test_c3_arrastar_no_cabelo(hud):
    a, b = na_tela(hud, 75, 40), na_tela(hud, 75, 40) + QPointF(70, 0)
    QTest.mousePress(hud, ESQ, SEM, a.toPoint())
    mover(hud, b)
    assert hud.gestos == ["envergonhar"] and hud.wired.snap.caption


def test_c10_mouse_parado(hud):
    mover(hud, na_tela(hud, 60, 190))
    assert hud.parado_timer.isActive() and hud.parado_timer.interval() == 3000
    hud.face_parado()
    assert hud.gestos == ["envergonhar"]
    mover(hud, QPointF(5, 1400))
    assert not hud.parado_timer.isActive()


def test_c13_maozinha_e_brilho_so_no_que_mudou(hud, monkeypatch):
    main, pedidos = hud.wired.main, []
    monkeypatch.setattr(hud, "update", lambda *a: pedidos.append(a[0] if a else "tudo"))
    monkeypatch.setattr(hud, "face_tick", lambda: None)
    mover(hud, na_tela(hud, 60, 190))
    assert hud.cursor().shape() == Qt.CursorShape.PointingHandCursor and main.brilho == "face"
    assert pedidos and all(r != "tudo" and r.width() * r.height() < 100_000 for r in pedidos)
    n = len(pedidos)
    mover(hud, na_tela(hud, 62, 190))
    assert len(pedidos) == n  # o alvo é o mesmo: nada repinta
    mover(hud, QPointF(1280, 30))
    assert hud.cursor().shape() == Qt.CursorShape.ArrowCursor and main.brilho is None


def test_c13_o_brilho_pinta_o_contorno_e_some(hud):
    main = hud.wired.main

    def pintar():
        img = QImage(SIZE, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        main._pintar_brilho(p, main.scale(SIZE), img.rect(), time.monotonic())
        p.end()
        return np.frombuffer(img.constBits(), np.uint8).any()

    assert not pintar()
    main.realcar("face", na_tela(hud, 60, 190), SIZE)
    assert pintar()
    main.realcar(None, None, SIZE)
    assert not pintar()


def _balao(hud, monkeypatch):
    monkeypatch.setattr(hud.wired.main, "caption_hit", lambda pos, size: True)


def test_h10_direito_no_balao_corta_a_fala_do_clique(hud, monkeypatch):
    _balao(hud, monkeypatch)
    clicar(hud, na_tela(hud, 60, 190))
    monkeypatch.setattr(hud.wired, "sem_sentido", lambda *a: pytest.fail("culpou outra reação"))
    fala = hud.wired.snap.caption
    clicar(hud, QPoint(900, 500), Qt.MouseButton.RightButton)
    assert fala in hud.cliques.cortadas and hud.wired.memoria.baralho._cortadas
    assert hud.wired.snap.caption == "Hm... anotado."


def test_h10_direito_na_fala_de_uma_reacao_marca_a_reacao(hud, monkeypatch):
    _balao(hud, monkeypatch)
    marcas = []
    monkeypatch.setattr(hud.wired, "sem_sentido", lambda *a: marcas.append(a[:2]))
    hud.wired.snap.caption = "Que calor."
    clicar(hud, QPoint(900, 500), Qt.MouseButton.RightButton)
    assert marcas == [(None, "balao")]


def test_h10_direito_fora_do_balao_nao_faz_nada(hud):
    clicar(hud, QPoint(5, 1400), Qt.MouseButton.RightButton)
    assert hud.wired.snap.caption is None


def test_com_o_nucleo_falando_o_clique_nao_atropela(hud):
    hud.wired.magui_state = "speaking"
    hud.wired.caption = hud.wired.snap.caption = "resposta"
    clicar(hud, na_tela(hud, 60, 190))
    assert hud.wired.snap.caption == "resposta" and hud.gestos == []


def test_toque_nela_falando_pede_para_calar(hud, monkeypatch):
    enviados = []
    monkeypatch.setattr(hud.bridge, "send_cmd", lambda nome, args=None: enviados.append(nome) or True)
    hud.wired.magui_state = "speaking"
    clicar(hud, na_tela(hud, 60, 190))
    assert enviados == ["stop"] and hud.gestos == [] and not hud.face_ptt_timer.isActive()
    hud.wired.magui_state = "sleeping"
    clicar(hud, na_tela(hud, 60, 190))
    assert enviados == ["stop"]


def test_clicar_nao_liga_a_escuta(hud, monkeypatch):
    enviados = []
    monkeypatch.setattr(hud.bridge, "send_cmd", lambda nome, args=None: enviados.append(nome) or True)
    clicar(hud, na_tela(hud, 68, 88))
    hud.face_ptt_timer.stop()
    hud.face_ptt()
    assert enviados == []


def test_segurar_o_gato_do_canto_continua_igual(hud, monkeypatch):
    monkeypatch.setattr(hud.wired.main, "luz", NS(alternar=lambda: True), raising=False)
    pos = santuario.REF[0] / SIZE.width() * QPointF(santuario_gato_centro())
    QTest.mousePress(hud, ESQ, SEM, pos.toPoint())
    assert hud.gato_timer.isActive() and hud.gato_timer.interval() == 2000 and hud.face_press is None
    hud.wired.main.luz = None


def santuario_gato_centro():
    from wired import santuario_gato

    return santuario_gato.AREA.center()


def test_gamerhud_sem_as_portas_do_a1(hud):
    del hud.wired.gesto
    clicar(hud, na_tela(hud, 60, 190))
    assert hud.wired.snap.caption

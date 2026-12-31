"""A conversa com escolhas no HUD do quarto (condessa-companhia, A6), com a tela, a caixa e as cenas reais."""
import math
import time

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from wired import conversa_quarto as cq
from wired import santuario_dialogo as sd

from .test_companhia_hud import ESQ, SEM, SIZE, clicar, hud, mover, na_tela, quadro  # noqa: F401


@pytest.fixture
def conv(hud, monkeypatch):  # noqa: F811
    base = time.monotonic
    hud.adiante = 0.0  # o relógio dos testes: o de verdade mais isto
    monkeypatch.setattr(time, "monotonic", lambda: base() + hud.adiante)
    monkeypatch.setattr(hud, "jogando", lambda: False)
    monkeypatch.setattr(hud, "a_vista", lambda: True)
    hud.wired.memoria.clock = lambda: 1_790_000_000.0
    hud.wired.memoria.vinculo.agora = hud.wired.memoria.clock
    hud.conversa.rng.random = lambda: 0.5
    return hud.conversa


def andar(w, s=3.0):
    """Anda a caixa até ficar parada, como o ``face_tick`` faria."""
    c = w.wired.main.caixa
    for _ in range(round(s * 15)):
        if not c.viva or c.fase == "aberta" and c.prazo(time.monotonic()) == math.inf:
            break
        w.adiante += 1 / 15
        w.wired.main.scene_tick(time.monotonic(), SIZE)


def opcao(w, i):
    """Clica na opção ``i`` com o mouse de verdade."""
    andar(w, 9.0)
    c = w.wired.main.caixa
    q = c._planta.teclas[i].translated(c._r.topLeft())
    clicar(w, QPointF(q.center()))


def test_duplo_clique_abre_o_menu_perto_dela(hud, conv):  # noqa: F811
    pos = na_tela(hud, 60, 190)
    clicar(hud, pos)
    clicar(hud, pos)
    hud.duplo_timer.stop()
    hud.face_duplo()
    c = hud.wired.main.caixa
    assert conv.aberta and conv.conversa is None and len(c._planta.teclas) == len(sd.MENU)
    dela = hud.wired.main._corpo_dela()
    assert dela and dela[2] > 50
    assert not c.corpo().contains(QPointF(dela[0] + dela[2] / 2, dela[1] + 5).toPoint())


def test_botao_direito_nela_abre_o_menu_e_de_novo_fecha(hud, conv):  # noqa: F811
    pos = na_tela(hud, 60, 190)
    clicar(hud, pos, Qt.MouseButton.RightButton)
    assert conv.aberta and conv.conversa is None
    clicar(hud, pos, Qt.MouseButton.RightButton)
    assert not conv.aberta


@pytest.mark.parametrize(("sono", "abre"), [("cochilando", True), ("dormindo", False)])
def test_chamar_no_cochilo_acorda_e_a_noite_nao(hud, conv, sono, abre):  # noqa: F811
    d = hud.wired.condessa_diretor
    d.atividade, d.loop, d._agora = lambda: sono, "dormindo", time.monotonic()
    clicar(hud, na_tela(hud, 60, 190), Qt.MouseButton.RightButton)
    assert conv.aberta is abre
    if abre:  # e não volta a cochilar com a caixa aberta
        conv.tick(time.monotonic())
        assert conv.aberta and not d._quer_dormir(d._agora + cq.SEGURA_S - 1)
        assert d._quer_dormir(d._agora + cq.SEGURA_S + 1)


def test_botao_direito_enquanto_ela_fala_cala(hud, conv, monkeypatch):  # noqa: F811
    cmds = []
    monkeypatch.setattr(hud.bridge, "send_cmd", lambda nome, *a: cmds.append(nome) or True)
    hud.on_face_state("speaking")
    clicar(hud, na_tela(hud, 60, 190), Qt.MouseButton.RightButton)
    assert cmds == ["stop"] and not conv.aberta


def test_duplo_abre_o_menu_depois_de_uma_resposta_por_voz(hud, conv):  # noqa: F811
    """31/12: ela disse "Não peguei, repete?" e a legenda, já lida, calava o clique e o menu."""
    hud.on_face_state("thinking")
    hud.on_face_subtitle("Não peguei, repete?", "")
    hud.on_face_state("speaking")
    hud.on_face_speech("Não peguei, repete?", 1.0)
    clicar(hud, na_tela(hud, 60, 190))
    assert hud.wired.caption is not None and hud.wired.magui_state == "speaking"  # falando, ela não solta
    hud.face_ptt_timer.stop()
    hud.on_face_state("sleeping")
    assert hud.wired.caption == "Não peguei, repete?"  # o núcleo não manda uma legenda vazia no fim
    hud.turn_phase = type(hud.turn_phase)()
    hud.face_duplo()
    assert conv.aberta and hud.wired.caption is None


def test_legenda_lida_solta_os_comentarios_dela(hud, conv):  # noqa: F811
    hud.on_face_state("thinking")
    hud.on_face_subtitle("Não peguei, repete?", "")
    hud.on_face_state("speaking")
    hud.on_face_state("sleeping")
    hud.turn_phase = type(hud.turn_phase)()
    tela = hud.wired.main
    tela._snap = hud.wired.snap
    tela._lida = hud.wired.snap.caption
    assert tela.fala_lida()
    hud.soltar_legenda()
    assert hud.wired.caption is None and hud.wired.snap.caption is None


def test_conversar_ate_o_fim_so_com_o_mouse(hud, conv):  # noqa: F811
    v = hud.wired.memoria.vinculo
    assert conv.abrir_menu()
    opcao(hud, 0)
    assert conv.conversa is not None and conv.conversa.cena.id == "linha-cortada"
    textos = set()
    for _ in range(12):
        if not conv.aberta:
            break
        tela = conv.conversa.tela
        textos.add(tela.texto)
        opcao(hud, 0)
    assert not conv.aberta and len(textos) >= 5
    assert v.cenas["linha-cortada"].vista and v.marcas
    assert hud.wired.snap.caption  # a despedida saiu no balão
    andar(hud)
    assert hud.wired.main._balao_quer(hud.wired.snap) == "texto"


def test_o_balao_espera_a_caixa_fechar(hud, conv):  # noqa: F811
    hud.wired.snap.caption = "Oi."
    assert hud.wired.main._balao_quer(hud.wired.snap) == "texto"
    conv.abrir_menu()
    assert hud.wired.main._balao_quer(hud.wired.snap) is None


def comecar(w, conv):
    conv.abrir_menu()
    andar(w)
    conv.responder(0)
    andar(w)
    assert conv.conversa is not None


@pytest.mark.parametrize("como", ["fora", "esc", "jogo", "voz"])
def test_sair_sem_despedida_e_sem_custo(hud, conv, monkeypatch, como):  # noqa: F811
    comecar(hud, conv)
    conv.responder(0)
    v = hud.wired.memoria.vinculo
    antes = (v.confianca, v.pesos(), dict(v.marcas))
    hud.wired.snap.caption = None
    if como == "fora":
        andar(hud)
        clicar(hud, QPointF(20, 20))
    elif como == "esc":
        QTest.keyClick(hud, Qt.Key.Key_Escape)
    elif como == "jogo":
        monkeypatch.setattr(hud, "jogando", lambda: True)
        conv.tick(time.monotonic())
    else:
        hud.wired.magui_state = "listening"
        conv.tick(time.monotonic())
    assert not conv.aberta and hud.wired.snap.caption is None
    assert (v.confianca, v.pesos(), dict(v.marcas)) == antes
    assert hud.wired.memoria.condicoes()["pos_saida"]


def test_tchau_tem_despedida(hud, conv):  # noqa: F811
    comecar(hud, conv)
    hud.wired.snap.caption = None
    opcao(hud, len(conv.conversa.tela.opcoes) - 1)
    assert not conv.aberta and hud.wired.snap.caption


def test_noventa_segundos_sem_resposta(hud, conv):  # noqa: F811
    comecar(hud, conv)
    hud.wired.snap.caption = None
    t = hud.wired.memoria.clock() + 91
    conv.conversa._clock = lambda: t
    conv.tick(time.monotonic())
    assert not conv.aberta and hud.wired.snap.caption is None


@pytest.mark.parametrize("porque", ["jogo", "dormindo", "voz", "escondido"])
def test_nao_abre_quando_nao_da(hud, conv, monkeypatch, porque):  # noqa: F811
    if porque == "jogo":
        monkeypatch.setattr(hud, "jogando", lambda: True)
    elif porque == "dormindo":
        hud.wired.condessa_diretor.loop = "dormindo"
    elif porque == "voz":
        hud.wired.magui_state = "speaking"
    else:
        monkeypatch.setattr(hud, "a_vista", lambda: False)
    assert not conv.abrir_menu() and not conv.aberta


def livre(w, monkeypatch, hora=15 * 60):
    d = w.wired.condessa_diretor
    d.hora = lambda: hora
    d.atividade = lambda: "acordada"
    monkeypatch.setattr(type(d), "livre", property(lambda self: True))
    w.wired.snap.caption = None
    w.wired.reactor.ctx.update(jogo=False, claude=False, madrugada=False)


def test_convite_uma_vez_por_dia_e_clicar_nela_aceita(hud, conv, monkeypatch):  # noqa: F811
    livre(hud, monkeypatch)
    m = time.monotonic()
    conv.tick(m)
    assert conv._convite is None  # o HUD acabou de abrir
    conv.tick(m + cq.CONVITE_ESPERA_S + 1)
    assert conv._convite is not None and hud.wired.snap.caption
    conv._convite_ate = math.inf
    clicar(hud, na_tela(hud, 60, 190))
    assert conv.conversa is not None and conv.conversa.cena.id == "linha-cortada"
    conv.sair("fechou")
    andar(hud)
    hud.wired.snap.caption = None
    conv.tick(m + 2 * cq.CONVITE_ESPERA_S)
    assert conv._convite is None


@pytest.mark.parametrize("porque", ["noite", "jogo", "foco"])
def test_sem_convite_quando_ele_esta_ocupado(hud, conv, monkeypatch, porque):  # noqa: F811
    livre(hud, monkeypatch, hora=23 * 60 if porque == "noite" else 15 * 60)
    if porque == "jogo":
        hud.wired.reactor.ctx["jogo"] = True
    elif porque == "foco":
        from wired.reacoes.vida import Momento
        hud.wired.reactor.ctx["momento"] = Momento.NO_FLOW
    conv.tick(time.monotonic() + cq.CONVITE_ESPERA_S + 1)
    assert conv._convite is None and hud.wired.snap.caption is None


def test_a_caixa_pinta_e_some_da_tela(hud, conv):  # noqa: F811
    main = hud.wired.main

    def foto():
        im = QImage(SIZE, QImage.Format.Format_RGB32)
        p = QPainter(im)
        main.paint(p, SIZE, hud.wired.snap)
        p.end()
        return im

    foto()
    conv.abrir_menu()
    r = main.caixa.corpo()
    main.scene_tick(time.monotonic() + 1, SIZE)
    com = foto().copy(r)
    conv.sair("fechou")
    for k in range(1, 9):
        main.scene_tick(time.monotonic() + 1 + k / 10, SIZE)
    assert not main.caixa.viva and foto().copy(r) != com


def test_maozinha_na_opcao(hud, conv):  # noqa: F811
    conv.abrir_menu()
    andar(hud)
    hud.adiante += 1.0  # as teclas novas ficam mudas um instante (o clique que abriu não escolhe nada)
    hud.wired.main.scene_tick(time.monotonic(), SIZE)
    c = hud.wired.main.caixa
    mover(hud, QPointF(c._planta.teclas[0].translated(c._r.topLeft()).center()))
    assert hud.cursor().shape() == Qt.CursorShape.PointingHandCursor
    mover(hud, QPointF(20, 20))
    assert hud.cursor().shape() == Qt.CursorShape.ArrowCursor


def test_gestos_da_cena_existem_no_corpo():
    from wired.companhia import corpo
    from wired.companhia.dialogo import cena

    assert set(cq.GESTO.values()) <= set(corpo.GESTOS)
    fora = cena.GESTOS - set(cq.GESTO) - set(cq.ROTINA)
    assert fora == {"desvirar", "fogueira", "casa", "sentar", "cochilar", "deitar"}  # ainda sem gesto no HUD


def test_reacao_nova_no_clique_vai_no_lugar_da_resposta(hud, conv, monkeypatch):  # noqa: F811
    monkeypatch.setattr(hud.wired, "reacao_na_hora", lambda nome, **d: ("rir", f"{nome}!"))
    clicar(hud, na_tela(hud, 60, 190))
    assert hud.wired.snap.caption == "clique!" and hud.gestos == ["rir"]


def test_o_jeito_novo_so_e_comentado_acordada(hud, monkeypatch):  # noqa: F811
    w, jeito = hud.wired, ["normal"]
    monkeypatch.setattr(w.memoria.vinculo, "jeito", lambda: None if jeito[0] == "normal" else jeito[0])
    d = w.condessa_diretor
    d.atividade = lambda: "acordada"
    w._jeito_dito = "normal"
    jeito[0], d.loop = "trilha", "dormindo"
    w._jeito_tick()
    assert "eventos_novos" not in w.reactor.ctx
    d.loop = "idle"
    w._jeito_tick()
    w._jeito_tick()
    assert w.reactor.ctx["eventos_novos"] == [("jeito", {"para": "trilha"})]


def test_toda_reacao_nova_tem_fala_e_gesto(hud):  # noqa: F811
    from wired.companhia import corpo
    from wired.reacoes import catalogo

    tem = hud.wired.memoria.baralho.estoque()
    for d in (*catalogo.NOVAS, *catalogo.CODE):
        assert d.fala == d.chave and corpo.gesto_da(d.chave)[0] in corpo.GESTOS, d.chave
        assert d.chave == "v20" or tem[d.chave][1] >= 3, d.chave  # a v20 é ela calada


def test_n38_quatro_cliques_no_compasso_falam_na_hora(hud, monkeypatch):  # noqa: F811
    w = hud.wired
    w.reactor.ctx["agora"] = time.time()
    from wired.reacoes import det_novas_base, det_novas_eventos

    monkeypatch.setattr(det_novas_eventos, "soltar", lambda ctx, c, m: [det_novas_base.Disparo(c, m)])
    out = [w.reacao_na_hora("clique", t=float(t)) for t in range(4)]
    assert out[:3] == [None] * 3 and out[3][0] == "rir" and out[3][1]


def test_a_fala_do_codigo_so_sai_se_o_detector_quer(hud):  # noqa: F811
    from wired.reacoes import catalogo
    from wired.reacoes.contratos import Disparo

    r = hud.wired.reactor
    r.tocar(catalogo.DEFS["v4"], Disparo("v4", "limite", fmt={"fala": False}), 1000.0)
    assert r.line is None
    r.tocar(catalogo.DEFS["v4"], Disparo("v4", "limite", fmt={"fala": True}), 1010.0)
    assert r.line

"""T13 (quarto-vivo): a caixa com o que ela diz, ao lado do cartão do overlay."""

import condessa_overlay as co
import fala_texto
import pytest
from PySide6.QtCore import QObject, QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QRegion
from wired import overlay, overlay_magia, tela_base
from wired import overlay_fala as of
from wired.overlay import ANCORAS, Config
from wired.santuario_balao import leitura_s

CURTA = "Achei a chave: estava no bolso da outra jaqueta."
LONGA = ("Olha, eu contei as estrelas da janela três vezes e nenhuma conta bateu com a anterior. "
         "Ou o céu mudou de ideia, ou eu cochilei no meio. De qualquer jeito, a gata diz que foram "
         "quarenta e duas, e ela nunca erra quando está de barriga cheia. Se quiser conferir, eu faço "
         "um chá e a gente começa de novo.")
FULLHD = QRect(0, 0, 1920, 1080)


class Ponte(QObject):
    stateChanged = Signal(str)
    subtitle = Signal(str, str)
    speech = Signal(str, float, int, float)
    mouth = Signal(float)
    mood = Signal(int)
    turnTag = Signal(str)
    connectedChanged = Signal(bool)

    def start(self):
        pass

    stop = start


class Reactor:
    until = 0.0

    def observe(self, *_):
        pass

    cancel = on_click = on_hover = observe

    def active(self, _now):
        return None


@pytest.fixture
def fazer(monkeypatch):
    if not tela_base.ok("cartao"):
        pytest.skip("sem a arte das telas")
    monkeypatch.setattr(co, "atraso_da_voz", lambda: 0.0)
    feitas = []

    def _fazer(L=576, ancora="sup_dir", magia=False, area=FULLHD, fala=True):
        rel = [1000.0]
        cfg = Config(tamanho=L, fala=fala)
        w = co.OverlayWindow(cfg, co.RetratoNulo(), Ponte(), Reactor(), None, clock=lambda: rel[0],
                             jogo=lambda: False, hud=lambda: False, xcb=True, magia=magia)
        w.rel = rel
        # um monitor de mentira (o offscreen só tem um, pequeno)
        monkeypatch.setattr(w, "posicao_ancora", lambda _t, n: overlay.ponto_ancora(
            n, area, overlay.tamanho_quadro(w.cfg), 24))
        if w.caixa is not None:
            w.caixa.contexto = lambda: (*w.contexto_da_fala()[:2], area, w.contexto_da_fala()[3])
        w.iniciar(ancora=(None, ancora))
        feitas.append(w)
        return w

    yield _fazer
    for w in feitas:
        w.fechar_ja()


def anda(w, s, passo=1 / 30):
    for _ in range(max(1, round(s / passo))):
        w.rel[0] += passo
        if w.passagem() is not None:
            w._passo_magia()
        if w.caixa is not None:
            w.caixa.tick()


def fala(w, texto, ritmo=1.0, legenda=None):
    w.bridge.subtitle.emit(texto if legenda is None else legenda, "")
    w.bridge.stateChanged.emit("speaking")
    w.bridge.speech.emit(texto, -1.0, 0, ritmo)


def escrito(c):
    return c.folha.texto[:c.ditos]


def a_vista(c):
    """As linhas na tela agora."""
    fo, n = c.folha, c.lugar.linhas
    return [fo.texto[a:min(b, c.ditos)] for a, b in fo.linhas[c.topo:c.topo + n] if a < c.ditos]


def pintada(c, now):
    img = QImage(c.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    c.pintar(p, now)
    p.end()
    return img


# ---------------------------------------------------------------- abre, escreve, fecha


def test_abre_escreve_no_ritmo_da_voz_e_fecha(fazer):
    w = fazer()
    c, onde = w.caixa, w.geometry()
    assert not c.isVisible() and c.fase is None
    fala(w, CURTA)
    t0 = w.rel[0]
    assert c.isVisible() and c.fase == "abrindo"
    larguras = []
    while c.fase == "abrindo":
        larguras.append(c.corpo(w.rel[0]).width())
        anda(w, 1 / 60, 1 / 60)
    assert larguras == sorted(larguras) and larguras[0] < 80 and len(set(larguras)) >= 5  # cresce, não pula
    assert c.corpo(w.rel[0]).width() == c.m.w
    for _ in range(40):  # letra a letra, na hora da lista que a boca e o som seguem
        anda(w, .1)
        assert escrito(c) == CURTA[:fala_texto.letras(CURTA, w.rel[0] - t0)].rstrip()
    assert escrito(c) == CURTA
    w.bridge.stateChanged.emit("sleeping")
    anda(w, leitura_s(CURTA) - .1)
    assert c.fase == "aberta"  # o tempo de ler
    anda(w, .15)
    assert c.fase == "fechando" and c.isVisible()
    anda(w, of.FECHAR_S + .1)
    assert c.fase is None and not c.isVisible() and not c._t.isActive()  # parada: nenhum quadro
    assert w.geometry() == onde


def test_ritmo_mais_lento_escreve_mais_devagar(fazer):
    w = fazer()
    fala(w, CURTA, ritmo=2.0)
    anda(w, 2.0)
    assert escrito(w.caixa) == CURTA[:fala_texto.letras(CURTA, 1.0)].rstrip()


def test_o_atraso_do_fone_vale_no_texto(fazer, monkeypatch):
    w = fazer()
    w.caixa.atraso = lambda: .4
    fala(w, CURTA)
    anda(w, .3)
    assert w.caixa.fase is None  # o som ainda não chegou no ouvido
    anda(w, .5)
    assert escrito(w.caixa).startswith("Ac")


def test_sem_voz_e_sem_ritmo_tambem_aparece(fazer):
    w = fazer()
    w.bridge.subtitle.emit(CURTA, "")  # resposta só em texto (o núcleo não entra em speaking)
    anda(w, 1.5)
    assert w.caixa.fase == "aberta" and 0 < len(escrito(w.caixa)) < len(CURTA)
    anda(w, 6)
    assert escrito(w.caixa) == CURTA
    w = fazer()
    fala(w, CURTA, ritmo=-1.0)  # voz por streaming, sem duração: palavra a palavra
    vistos = set()
    for _ in range(40):
        anda(w, .1)
        if w.caixa.folha is not None:
            vistos.add(escrito(w.caixa))
    assert CURTA in vistos and all(CURTA.startswith(v) and CURTA[len(v):][:1] in ("", " ") for v in vistos)


# ---------------------------------------------------------------- páginas e texto difícil


@pytest.mark.parametrize("L", [288, 576, 1152])
def test_pagina_sem_cortar_palavra(fazer, L):
    w = fazer(L)
    c = w.caixa
    fala(w, LONGA)
    palavras, topos = set(LONGA.split()), []
    while escrito(c) != LONGA:
        anda(w, .1)
        if c.topo not in topos:
            topos.append(c.topo)
        linhas = a_vista(c)
        assert 1 <= len(linhas) <= of.LINHAS and linhas[-1].strip()  # a palavra de agora está sempre à mostra
        for a, b in c.folha.linhas:
            assert set(c.folha.texto[a:b].split()) <= palavras
    assert topos == sorted(topos) and len(topos) >= 2
    assert len(a_vista(c)) == of.LINHAS  # a última página vem cheia
    fim = c.folha
    assert "".join(fim.texto[a:b] for a, b in fim.linhas) == LONGA


def test_a_pagina_rola_em_vez_de_pular(fazer):
    w = fazer()
    c = w.caixa
    fala(w, LONGA)
    while c.topo == 0:
        anda(w, 1 / 60, 1 / 60)

    def claros():
        img = pintada(c, w.rel[0])
        return sum(img.pixelColor(x, y).lightness() > 200 for x in range(0, img.width(), 2)
                   for y in range(0, img.height(), 2))

    rolas, cheia = [], claros()
    for _ in range(16):
        rolas.append(c._estado(w.rel[0])[1][1])
        if rolas[-1] > c.m.lh:
            assert claros() > cheia * .3  # rolando, as linhas velhas saem por cima; não somem
        anda(w, 1 / 60, 1 / 60)
    assert rolas[0] > 40 and rolas[-1] == 0 and rolas == sorted(rolas, reverse=True) and len(set(rolas)) > 5


def test_emoji_palavra_gigante_e_texto_enorme(fazer):
    familia = "👨‍👩‍👧‍👦"
    texto = f"Oi {familia} " + "a" * 300 + " " + "🍵🌙" * 60 + " fim. " + LONGA * 8
    fo = of.Folha(texto, of.Medidas(288))
    assert "".join(texto[a:b] for a, b in fo.linhas) == texto
    ini = texto.index(familia)
    for n in range(ini + 1, ini + len(familia)):
        assert fo.corte(n) == ini  # nunca meia família
    for a, _ in fo.linhas:
        assert fo.corte(a) == a
    w = fazer(288)
    fala(w, texto)
    for _ in range(80):
        anda(w, 1.0, .5)
        assert not pintada(w.caixa, w.rel[0]).isNull()
        assert len(a_vista(w.caixa)) <= of.LINHAS


def test_a_caixa_cresce_quando_a_fala_vem_frase_a_frase(fazer):
    """Sem a legenda toda (streaming): a caixa começa com uma linha e cresce, sem palavra trocar de linha."""
    w = fazer(288)
    c = w.caixa
    w.bridge.stateChanged.emit("speaking")
    w.bridge.speech.emit("Primeira frase.", -1.0, 0, 1.0)
    anda(w, 2.0)
    assert c._linhas == 1
    w.bridge.speech.emit("A segunda já é bem maior e passa para a outra linha da caixa.", -1.0, 1, 1.0)
    anda(w, .7)
    assert c._linhas == of.LINHAS and escrito(c).startswith("Primeira frase. A se")


# ---------------------------------------------------------------- uma fala atrás da outra


def test_fala_nova_no_meio_de_outra(fazer):
    w = fazer()
    c = w.caixa
    fala(w, LONGA)
    anda(w, 3.0)
    w.bridge.subtitle.emit(CURTA, "")  # sem passar por outro estado
    anda(w, .1)
    assert LONGA.startswith(escrito(c))  # a voz ainda é a de antes
    w.bridge.speech.emit(CURTA, -1.0, 0, 1.0)
    anda(w, 1.5)
    assert c.fase == "aberta" and CURTA.startswith(escrito(c)) and len(escrito(c)) > 5
    anda(w, 5)
    assert escrito(c) == CURTA and c.topo == 0


def test_interrompida_por_ele_fecha_e_a_proxima_abre_limpa(fazer):
    w = fazer()
    c = w.caixa
    fala(w, LONGA)
    anda(w, 3.0)
    w.bridge.stateChanged.emit("listening")
    assert c.fase == "fechando"
    anda(w, .5)
    assert c.fase is None
    w.bridge.stateChanged.emit("thinking")
    anda(w, 1.0)
    assert c.fase is None
    fala(w, CURTA)
    anda(w, .5)
    assert c.fase == "aberta" and CURTA.startswith(escrito(c))


def test_expressao_no_lugar_do_speaking_e_nucleo_fora(fazer):
    w = fazer()
    w.bridge.stateChanged.emit("thinking")
    w.bridge.subtitle.emit(CURTA, "")
    w.bridge.stateChanged.emit("happy")  # a resposta com expressão não manda "speaking"
    w.bridge.speech.emit(CURTA, -1.0, 0, 1.0)
    anda(w, 1.0)
    assert w.caixa.fase == "aberta"
    w.bridge.connectedChanged.emit(False)
    anda(w, .5)
    assert w.caixa.fase is None and not w.caixa.isVisible()


# ---------------------------------------------------------------- o lugar


@pytest.mark.parametrize("L", [288, 576, 1152])
@pytest.mark.parametrize("nome", ANCORAS)
@pytest.mark.parametrize("area", [FULLHD, QRect(1920, 40, 2560, 1400)])
def test_cada_ancora_dentro_da_tela_e_o_cartao_parado(fazer, L, nome, area):
    w = fazer(L, nome, area=area)
    c, antes = w.caixa, w.geometry()
    fala(w, LONGA)
    rosto = QRect(antes.x(), antes.y(), antes.width(), round(antes.height() * of.ROSTO_FIM))
    for _ in range(12):
        anda(w, .4, .1)
        assert w.geometry() == antes and w.pos() == w.posicao_ancora(None, nome)
        assert area.contains(c.geometry()) and area.contains(c.lugar.corpo)
        assert not c.lugar.corpo.intersects(rosto)
        assert not c.lugar.corpo.intersects(antes)  # nestas telas sempre cabe fora do cartão
    assert c.lugar.lado == ("cima" if nome.startswith("inf") else "baixo")
    assert c.lugar.linhas == of.LINHAS
    assert not w.conferir_posicao()  # e a conferência do login não vê nada fora do lugar


def test_tela_apertada_menos_linhas_e_nunca_o_rosto():
    m = of.Medidas(1152)
    cartao = QRect(100, 0, 1152, 574)
    lu = of.lugar(cartao, QRect(0, 0, 1366, 574 + 130), m)
    assert lu.lado == "baixo" and 1 <= lu.linhas < of.LINHAS and lu.corpo.bottom() < 704
    lu = of.lugar(cartao, QRect(0, 0, 1366, 590), m)  # não cabe fora: sobre os pés
    assert lu.corpo.top() >= 574 * of.ROSTO_FIM and lu.corpo.bottom() < 590


def test_arrastando_ela_segue_e_troca_de_lado_reabrindo(fazer):
    w = fazer()
    c = w.caixa
    fala(w, LONGA)
    anda(w, 1.0)
    d = c.pos() - w.pos()
    w.move(300, 100)
    assert c.pos() - w.pos() == d
    w.move(300, 760)
    assert c.lugar.lado == "cima" and c.fase == "abrindo" and c.geometry().bottom() < w.y() + 20
    w.mudar_largura(400, gravar=False)
    assert c.m.larg == 400 and c.lugar.corpo.bottom() < w.y()


def test_o_clique_atravessa_a_caixa_e_a_mascara_do_cartao_e_a_de_antes(fazer):
    w = fazer()
    fala(w, CURTA)
    anda(w, .5)
    assert w.mask() == QRegion(w.rect()) and (w.width(), w.height()) == overlay.tamanho_quadro(w.cfg)
    c = w.caixa
    f = c.windowFlags()
    assert f & Qt.WindowType.WindowTransparentForInput and f & Qt.WindowType.WindowDoesNotAcceptFocus
    assert c.windowType() == Qt.WindowType.ToolTip and f & Qt.WindowType.WindowStaysOnTopHint
    img = pintada(c, w.rel[0])
    assert img.pixelColor(0, 0).alpha() == 0
    assert img.pixelColor(img.width() - 1, img.height() - 1).alpha() == 0


@pytest.mark.parametrize("L", [288, 576, 1152])
def test_letra_legivel(L):
    m = of.Medidas(L)
    assert m.px >= 13 and m.px >= 14 * L / 576  # a da placa do estado

    def lum(c):
        q = QColor(c)
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4
             for x in (q.redF(), q.greenF(), q.blueF())]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]

    for cor in (of.TEXTO, of.AGORA):
        assert (lum(cor) + .05) / (lum(of.FUNDO) + .05) > 10


# ---------------------------------------------------------------- a magia e a chave


def test_fala_no_meio_da_entrada_nao_perde_o_texto(fazer):
    w = fazer(magia=True)
    c = w.caixa
    assert w.passagem() is not None and w.passagem().entrando
    fala(w, CURTA)
    t0 = w.rel[0]
    assert c.fase is None  # o cartão ainda está apagado
    while c.fase is None:
        anda(w, 1 / 60, 1 / 60)
    assert w.passagem() is not None  # abriu ainda na entrada, com o que ela já disse
    assert w.passagem().cartao(w.rel[0]) >= co.CARTAO_ACESO and w.rel[0] - t0 < overlay_magia.ENTRADA_S
    assert escrito(c) == CURTA[:fala_texto.letras(CURTA, w.rel[0] - t0)].rstrip() != ""


def test_saida_recolhe_a_caixa_antes_do_cartao_sumir(fazer):
    w = fazer(magia=True)
    anda(w, 6)
    fala(w, LONGA)
    anda(w, 1)
    assert w.caixa.fase == "aberta"
    w.sair()
    assert w.caixa.fase == "fechando"
    anda(w, .3)
    assert w.caixa.fase is None and w.isVisible()
    anda(w, overlay_magia.SAIDA_S)
    assert not w.isVisible() and not w.caixa.isVisible() and not w.caixa._t.isActive()


def test_hud_aberto_esconde_a_caixa_e_na_volta_ela_continua(fazer):
    w = fazer()
    fala(w, LONGA)
    anda(w, 2)
    w.sumir()
    assert not w.caixa.isVisible() and w.caixa.fase is None
    anda(w, 2)
    assert not w.caixa.isVisible()
    w.aparecer()
    anda(w, .5)
    assert w.caixa.isVisible() and len(escrito(w.caixa)) > 40


def test_chave_desligada_e_igual_a_antes(fazer, tmp_path):
    f = tmp_path / "o.toml"
    f.write_text("[overlay]\nfala = false\n", encoding="utf-8")
    assert Config.ler(f).fala is False and Config().fala is True
    f.write_text('[overlay]\nfala = "nao"\n', encoding="utf-8")
    assert Config.ler(f).fala is True
    w = fazer(fala=False)
    assert w.caixa is None
    antes = w.geometry()
    fala(w, CURTA)
    anda(w, 1)
    assert w.geometry() == antes and w.findChildren(of.CaixaFala) == []


def test_so_o_que_mudou_e_repintado(fazer, monkeypatch):
    w = fazer()
    c = w.caixa
    fala(w, CURTA)
    anda(w, .5)
    pedidos = []
    monkeypatch.setattr(c, "update", lambda *a: pedidos.append(a))
    anda(w, 1.0)
    assert pedidos and all(len(a) == 1 and a[0].height() <= 2 * c.m.lh for a in pedidos)  # só a linha
    w.bridge.stateChanged.emit("sleeping")
    anda(w, 2.0)
    pedidos.clear()
    anda(w, 1.0)
    assert pedidos == []  # parada, lendo: nada
    assert c.pos() != QPoint(0, 0)

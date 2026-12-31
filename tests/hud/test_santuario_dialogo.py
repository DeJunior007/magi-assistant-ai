"""A caixa da conversa (``santuario_dialogo``): alvos, fala, tempo, lugar e o que ela repinta."""

from __future__ import annotations

import math

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect
from PySide6.QtGui import QFontMetrics, QGuiApplication, QImage, QPainter
from wired import fonts
from wired import santuario_dialogo as sd
from wired import santuario_textos as st

LARGURAS = (1920, 2560, 3840)
AREA = tuple(float(v) for v in sd.AREA)
OPS = ("Conta mais", "Você primeiro", "Não sei, e você?", "Agora não")
FALA = ("Você sumiu o dia inteiro e reapareceu agora, com essa cara. "
        "Explica… ou inventa uma versão boa, eu não conto.")
CASA, VARANDA, PARAPEITO = (1384, 747), (1184, 337), (934, 747)


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def tela(n: int = 4, texto: str = FALA, **kw) -> sd.Menu:
    return sd.Menu((*OPS[:n - 1], OPS[-1]) if n else (), texto=texto, **kw)


def nova(t, larg: int = 2560, onde=CASA, mono: float = 0.0) -> sd.CaixaDialogo:
    k = larg / 2560
    c = sd.CaixaDialogo()
    c.situar(larg, (onde[0] * k, onde[1] * k, 132 * k, 90 * k), (onde[0] * k, onde[1] * k, 132 * k, 228 * k))
    c.mostrar(t, mono)
    c.avancar(mono)
    return c


def rodar(c, de: float, ate: float) -> float:
    t = de
    while t < ate:
        t = min(ate, t + 1 / 30)
        c.avancar(t)
    return t


def centro(c, i: int) -> QPoint:
    return c._planta.teclas[i].translated(c.corpo().topLeft()).center()


def clicar(c, pos, mono: float):
    c.apertar(pos, mono)
    return c.soltar(pos, mono)


# ---------------------------------------------------------------- os alvos


@pytest.mark.parametrize("larg", LARGURAS)
@pytest.mark.parametrize("n", (1, 2, 3, 4))
@pytest.mark.parametrize("texto", ("", "Oi.", FALA))
def test_cada_opcao_responde_no_lugar_dela(larg, n, texto):
    c = nova(tela(n, texto), larg)
    rodar(c, 0.0, 8.0)
    for i in range(n):
        q = c._planta.teclas[i].translated(c.corpo().topLeft())
        assert q.height() >= 36 * larg / 2560
        assert c.corpo().contains(q)
        for pt in (q.topLeft(), q.bottomRight(), q.center()):
            assert c.acerto(pt) == i and c.acerto(QPointF(pt)) == i
        assert clicar(c, q.center(), 8.0) == i
        assert c.tecla(str(i + 1)) == i
    assert c.acerto(c._x().center()) == "fechar" == c.tecla("Esc")
    assert min(c._x().width(), c._x().height()) >= 36 * larg / 2560
    assert c.acerto(QPoint(5, 5)) == "fechar" == clicar(c, QPoint(5, 5), 8.0)
    assert c.acerto(c.corpo().topLeft() + QPoint(c.cel, 6 * c.cel)) is None
    assert c.tecla(str(n + 1)) is None and c.tecla("a") is None


def test_soltar_em_outro_lugar_nao_escolhe():
    c = nova(tela())
    rodar(c, 0.0, 8.0)
    c.apertar(centro(c, 0), 8.0)
    assert c.soltar(centro(c, 1), 8.1) is None
    assert c.soltar(centro(c, 1), 8.1) is None


def test_mais_de_quatro_opcoes_nao_perde_a_saida():
    c = nova(sd.Menu(("a", "b", "c", "d", "e", "tchau"), texto="Oi."))
    assert len(c._planta.rotulos) == 4 and c._planta.rotulos[-1] == "tchau"


def test_a_saida_fica_no_mesmo_lugar_em_toda_tela():
    for onde in (CASA, VARANDA, PARAPEITO):
        c, mono, vistos = nova(tela(4), onde=onde), 0.0, set()
        for n, texto in ((4, FALA), (2, "Oi."), (1, "Então tá."), (3, FALA), (4, "Certo.")):
            c.mostrar(tela(n, texto), mono)
            mono = rodar(c, mono, mono + .5)
            vistos.add(c._planta.teclas[-1].translated(c.corpo().topLeft()).getRect())
            assert QRect(*sd.AREA).contains(c.corpo())
        assert len(vistos) == 1


def test_o_duplo_clique_que_abre_ou_completa_nao_escolhe():
    c = nova(sd.menu())
    c.avancar(.2)
    assert clicar(c, centro(c, 2), .2) is None and clicar(c, QPoint(5, 5), .2) is None
    assert c.viva
    c = nova(tela())
    c.avancar(.6)
    assert c.falando
    assert clicar(c, centro(c, 0), .6) is None  # completa
    assert not c.falando
    c.avancar(.65)
    assert clicar(c, centro(c, 0), .65) is None
    c.avancar(.85)
    assert clicar(c, centro(c, 0), .85) == 0


# ---------------------------------------------------------------- a fala


def test_as_opcoes_esperam_a_fala_e_a_saida_nao():
    c = nova(tela())
    rodar(c, 0.0, 1.0)
    assert c.falando and c.pronto_em is None
    assert [c.acerto(centro(c, i)) for i in range(4)] == [None, None, None, 3]
    assert c.tecla("1") is None and c.tecla("4") == 3 and c.tecla("esc") == "fechar"
    rodar(c, 1.0, 5.0)
    assert 2.0 < c.pronto_em < 3.6
    assert [c.acerto(centro(c, i)) for i in range(4)] == [0, 1, 2, 3]


def test_completar_vale_uma_vez_e_diz_o_instante():
    c = nova(tela())
    rodar(c, 0.0, 1.0)
    assert c.completar(1.0) and c.pronto_em == 1.0
    assert not c.completar(1.1)


def test_as_letras_saem_uma_vez_cada_e_o_engasgo_nao_vira_rajada():
    c, letras = nova(tela(2, "Olá, coração… é você?")), []
    c.ao_letra(letras.append)
    rodar(c, 0.0, 4.0)
    assert "".join(letras) == "Olá,coração…évocê?"
    c, letras = nova(tela()), []
    c.ao_letra(letras.append)
    c.avancar(.18)
    letras.clear()
    c.avancar(9.0)
    assert len(letras) <= 3 and c.pronto_em is not None


def test_acentos_e_pontuacao_do_portugues_estao_na_fonte():
    todas = "áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ…—–“”‘’?!;:ºª"
    assert st.sem_glifo(todas) == ""
    c = nova(sd.Menu((todas[:20], "Não, coração"), texto=f"{todas[:20]} {todas[20:]}"))
    assert c._planta.letras.replace(" ", "") == todas and c._planta.rotulos == (todas[:20], "Não, coração")


@pytest.mark.parametrize("larg", LARGURAS)
def test_a_fala_cabe_na_caixa(larg):
    c = nova(tela(), larg)
    fm = QFontMetrics(fonts.font("pixel", c.pf))
    maximo = sd.LARG * c.cel - 2 * sd.PAD * c.cel
    for texto in (FALA, "M" * 110, "sim " * 27, "palavra " * 200):
        linhas = sd.quebrar_fala(texto.strip(), fm, maximo)
        assert len(linhas) <= sd.LINHAS_MAX
        assert all(fm.horizontalAdvance(x) <= maximo for x in linhas)
    assert linhas[-1].endswith("…")
    assert " ".join(sd.quebrar_fala(FALA, fm, maximo)) == FALA
    c.mostrar(sd.Menu(("M" * 40, "ç" * 90), texto=FALA), 1.0)
    for r, q in zip(c._planta.rotulos, c._planta.teclas, strict=True):
        assert fm.horizontalAdvance(r) <= q.width() - 9 * c.cel
    assert c._planta.rotulos[0] == "M" * 40 and c._planta.rotulos[1].endswith("…")


def test_a_ultima_linha_nao_fica_com_uma_palavrinha():
    fm = QFontMetrics(fonts.font("pixel", 26))
    larg = fm.horizontalAdvance("uma frase comprida")
    assert sd.quebrar_fala("uma frase comprida só", fm, larg) == ("uma frase", "comprida só")
    assert sd.quebrar_fala("uma frase comprida — e só", fm, larg) == ("uma frase", "comprida — e só")


# ---------------------------------------------------------------- o tempo


def test_parada_nao_pede_quadro_nem_repinta():
    for t in (tela(), sd.menu()):
        c = nova(t)
        assert c.prazo(0.0) < math.inf
        mono, passos = 0.0, 0
        while (p := c.prazo(mono)) < math.inf:  # só andando nos prazos ela chega ao fim
            assert p > mono
            mono, passos = p, passos + 1
            c.avancar(mono)
            assert passos < 300
        assert c.pronto_em is not None and c.acerto(centro(c, 0)) == 0
        for d in (1, 60, 3600):
            assert not c.avancar(mono + d) and c.area().isEmpty() and c.prazo(mono + d) == math.inf
        c.sobre(centro(c, 0))
        assert c.avancar(mono + 3601)
        assert c.area() == c._planta.teclas[0].translated(c.corpo().topLeft())
        assert c.prazo(mono + 3601) == math.inf
    vazia = sd.CaixaDialogo()
    assert vazia.prazo(0.0) == math.inf and not vazia.avancar(0.0) and vazia.acerto(QPoint(1, 1)) is None


def test_fecha_em_qualquer_instante_em_menos_de_300_ms():
    for i in range(60):
        c = nova(tela())
        mono = rodar(c, 0.0, i * .03)
        if i % 3 == 0:
            c.mostrar(tela(2, "Oi."), mono)
            mono = rodar(c, mono, mono + .05)
        assert c.tecla("Esc") == "fechar" == c.acerto(c._x().center())
        c.fechar(mono)
        assert c.acerto(c._x().center()) is None and c.tecla("Esc") is None
        fim = mono + .29
        while c.viva:
            mono = c.prazo(mono)
            assert mono < fim
            c.avancar(mono)
        assert c.prazo(mono) == math.inf
        c.mostrar(tela(), mono)  # e abre de novo
        assert c.viva


def test_o_fim_sem_opcoes_so_fecha():
    c = nova(tela())
    mono = rodar(c, 0.0, 1.0)
    c.mostrar(tela(0, "", fim=True), mono)
    assert c.fase == "fechando"
    assert not nova(tela(0, "", fim=True)).viva


def test_por_onde_o_mouse_passou_zera_na_tela_seguinte():
    c = nova(tela())
    mono = rodar(c, 0.0, 5.0)
    for i in (0, 1, 1, 0, 3):
        assert c.sobre(centro(c, i))
    assert not c.sobre(c.corpo().topLeft() + QPoint(c.cel, 30)) and not c.sobre(None)
    assert c.passou == (0, 1, 0, 3)
    c.mostrar(tela(), mono)
    assert c.passou == () and c.pronto_em is None


# ---------------------------------------------------------------- o lugar


def _cruza(r: QRect, c) -> bool:
    return r.intersects(QRect(*(round(v) for v in c.corpo_dela)))


def test_nunca_cobre_ela_nem_sai_do_quarto():
    for y in (337, 747):
        for x in range(800, 1840, 20):
            for t in (tela(), sd.menu()):
                c = nova(t, onde=(x, y))
                assert not _cruza(c.corpo(), c), (x, y, c.lado)
                assert QRect(*sd.AREA).contains(c.corpo()), (x, y, c.lado, c.corpo())


def test_fica_parada_e_so_muda_se_ela_entrar_embaixo():
    c = nova(tela(), onde=CASA)
    mono, r = rodar(c, 0.0, 5.0), c.corpo()
    c.situar(2560, (1000.0, 747.0, 132.0, 90.0), (1000.0, 747.0, 132.0, 228.0))
    mono = rodar(c, mono, mono + 2)
    assert c.corpo() == r and c.fase == "aberta"
    pronta = c.pronto_em
    c.situar(2560, (1250.0, 400.0, 132.0, 90.0), (1250.0, 400.0, 132.0, 180.0))
    mono = rodar(c, mono, mono + 2)
    assert c.fase == "aberta" and c.corpo() != r and not _cruza(c.corpo(), c)
    assert c.pronto_em == pronta and c.prazo(mono) == math.inf  # sem repetir a fala


# ---------------------------------------------------------------- pintura


@pytest.mark.parametrize("larg", LARGURAS)
@pytest.mark.parametrize("onde", (CASA, VARANDA, (1370, 337)))
def test_repintar_so_a_area_da_o_mesmo_que_pintar_tudo(larg, onde):
    """Abrir, falar, passar o mouse, apertar, trocar e fechar: o que ``area`` diz basta."""
    c = nova(tela(jeito="trilha"), larg, onde)
    tam = (larg, larg * 9 // 16)
    aos_poucos = QImage(*tam, QImage.Format.Format_RGB32)
    aos_poucos.fill(0x203040)

    def conferir(mono: float) -> None:
        mudou = c.avancar(mono)
        assert mudou == (not c.area().isEmpty())
        p = QPainter(aos_poucos)
        p.setClipRect(c.area())
        p.fillRect(c.area(), 0x203040)
        c.pintar(p)
        p.end()

    def inteira() -> QImage:
        img = QImage(*tam, QImage.Format.Format_RGB32)
        img.fill(0x203040)
        p = QPainter(img)
        c.pintar(p)
        p.end()
        return img

    mono = 0.0
    roteiro = {14: lambda: c.sobre(centro(c, 3)), 20: lambda: c.completar(mono),
               30: lambda: c.sobre(centro(c, 1)),
               32: lambda: c.apertar(centro(c, 1), mono), 34: lambda: c.soltar(centro(c, 1), mono),
               35: lambda: (c.marcar(1), c.mostrar(tela(2, "Então tá."), mono)),
               60: lambda: c.sobre(c._x().center()), 65: lambda: c.fechar(mono)}
    c._partes = {}
    for i in range(75):
        if i in roteiro:
            roteiro[i]()
        conferir(mono)
        assert aos_poucos == inteira(), (i, c.fase)
        mono += 1 / 30
    assert not c.viva
    limpa = QImage(*tam, QImage.Format.Format_RGB32)
    limpa.fill(0x203040)
    assert aos_poucos == limpa


def test_falando_repinta_so_a_palavra():
    c = nova(tela())
    mono = rodar(c, 0.0, 1.0)
    for _ in range(10):
        mono += 1 / 30
        if c.avancar(mono) and c._ditas:
            assert c.area().height() <= 2 * 34 and c.area().width() < c.corpo().width()


def test_cada_jeito_tem_a_sua_borda_do_balao():
    cores = [nova(tela(jeito=j))._planta.borda for j in (None, "rainha", "experimento", "trilha", "outro")]
    assert len(set(cores[:4])) == 4 and cores[4] == cores[0]
    assert set(cores) <= {b for b, _ in sd.CORES.values()}


def test_menu_com_o_exemplo():
    c = nova(sd.menu())
    rodar(c, 0.0, 1.0)
    assert c._planta.rotulos == ("Conversar", "Só passei pra dar oi", "Nada, esquece")
    assert c.corpo().width() < sd.LARG * c.cel and c.acerto(centro(c, 2)) == 2

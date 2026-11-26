"""Palco da tela principal (nova UI pixel, docs/design/nova-ui/PIXEL.md): as duas camadas da cena,
os gatos em pixel art, o ponto de encaixe do sprite da Condessa e o balão de fala."""

from datetime import datetime

import pytest
from PySide6.QtCore import QPoint, QRectF, QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import main_screen as ms
from wired import palco
from wired.integration import WiredUI
from wired.main_screen import MainScreen, Snapshot

SIZE = QSize(2560, 1440)
NOW = datetime(2026, 11, 9, 15, 3, 4)


def render(sc, snap=None, size=SIZE, region=None):
    img = QImage(size, QImage.Format.Format_RGB32)
    img.fill(0)
    p = QPainter(img)
    sc.paint(p, size, snap or Snapshot(), NOW, mono=0.0, region=region)
    p.end()
    return img


def dev(r: QRectF, size: QSize = SIZE) -> QPoint:
    s = size.width() / ms.W
    return QPoint(round(r.center().x() * s), round(r.center().y() * s))


# ------------------------------------------------------------------ imagens


def test_camadas_e_gatos_existem_no_tamanho_certo():
    assert palco.camadas_ok()
    fundo = QImage(str(palco.FUNDO_PATH))
    frente = QImage(str(palco.FRENTE_PATH))
    x, y, w, h = palco.CROP_SRC
    esperado = (round(w * palco.STORE_SCALE), round(h * palco.STORE_SCALE))
    assert (fundo.width(), fundo.height()) == esperado == (frente.width(), frente.height())
    # o recorte cobre o palco inteiro (a camada ocupa a largura da tela, centrada na vertical)
    assert palco.camada_rect().contains(palco.PALCO)
    logo, rodape = QImage(str(ms.LOGO_PATH)), QImage(str(ms.GATO_RODAPE_PATH))
    assert (logo.width(), logo.height()) == (22, 21) and (rodape.width(), rodape.height()) == (14, 13)


def test_frente_tem_o_fundo_escuro_removido():
    """Chroma key: o céu da frente é transparente, a ponte e a torre opacas (amostras na arte)."""
    img = QImage(str(palco.FRENTE_PATH))
    k = palco.STORE_SCALE
    x0, y0 = palco.CROP_SRC[:2]

    def a(sx, sy):  # pixel da arte original → pixel do arquivo
        return QColor.fromRgba(img.pixel(round((sx - x0) * k), round((sy - y0) * k))).alpha()

    assert a(963, 321) == 0  # céu acima da ponte
    assert a(1391, 1230) == 0  # vão embaixo da ponte
    assert a(1391, 1027) == 255  # pedra da ponte
    assert a(1765, 406) == 255  # estandarte do gato
    vazio = sum(QColor.fromRgba(img.pixel(x, y)).alpha() == 0
                for y in range(0, img.height(), 16) for x in range(0, img.width(), 16))
    total = len(range(0, img.height(), 16)) * len(range(0, img.width(), 16))
    assert 0.3 < vazio / total < 0.8


def test_palco_aparece_no_painel_e_os_cards_por_cima():
    img = render(MainScreen())
    s = SIZE.width() / ms.W
    # a lua do fundo (mockup ≈ 845,165) aparece no palco, mais clara que o fundo do painel
    lua = img.pixelColor(round(845 * ms.F * s), round(165 * ms.F * s))
    assert lua.lightness() > QColor(ms.PX_BG).lightness() + 25
    # o miolo de um card que cobre o palco continua da cor do painel
    c = img.pixelColor(round(1500 * ms.F * s), round(470 * ms.F * s))
    assert abs(c.red() - QColor(ms.PX_PANEL).red()) <= 12 and abs(c.blue() - QColor(ms.PX_PANEL).blue()) <= 12


# ------------------------------------------------------------------ o sprite (encaixe)


class AtorFalso:
    """Faz o papel do player de hud/pet2d: um quadrado rosa que anda 1 px por quadro."""

    def __init__(self):
        self.x = ms.MASCOT_MAIN.left() + 100
        self.pintou = 0
        self.clip_ok = None

    def rect(self):
        return QRectF(self.x, ms.MASCOT_MAIN.bottom() - 120, 80, 120)

    def rects(self):
        return [self.rect().adjusted(-2, 0, 2, 0)]

    def tick(self, mono):
        self.x += 1
        return True, mono + 1 / 12

    def paint(self, p, mono):
        self.pintou += 1
        self.clip_ok = p.hasClipping()
        p.fillRect(self.rect(), QColor("#ff00ff"))


def test_sem_ator_o_palco_fica_parado():
    sc = MainScreen()
    sc.palco.elementos = []  # sem o cenário vivo (cenario_*.py, testes próprios)
    render(sc)
    rects, nxt = sc.scene_tick(100.0, SIZE)
    assert rects == [] and nxt > 100.0
    assert sc.groups()["scene"] == []


def test_ator_entra_pelo_palco_e_repinta_so_a_area_dele():
    sc = MainScreen()
    sc.palco.elementos = []  # só o ator (o cenário vivo tem testes próprios)
    ator = AtorFalso()
    sc.palco.ator = ator
    render(sc)
    assert ator.pintou == 1 and ator.clip_ok  # recortado ao palco sem os cards
    rects, nxt = sc.scene_tick(100.0, SIZE)
    assert len(rects) == 1 and nxt == pytest.approx(100.0 + 1 / 12)
    assert rects[0].width() * rects[0].height() < SIZE.width() * SIZE.height() * 0.02
    img = render(sc, region=rects[0])
    assert ator.pintou == 2
    c = img.pixelColor(dev(ator.rect()))
    assert (c.red(), c.green(), c.blue()) == (255, 0, 255)


def test_o_sprite_nunca_passa_por_cima_de_um_card():
    sc = MainScreen()
    ator = AtorFalso()
    ator.rect = lambda: QRectF(ms.HIST.left() + 20, ms.HIST.top() - 40, 80, 120)  # entra no LOAD HISTORY
    sc.palco.ator = ator
    img = render(sc)
    c = img.pixelColor(dev(QRectF(ms.HIST.left() + 20, ms.HIST.top() + 40, 80, 20)))
    assert (c.red(), c.green(), c.blue()) != (255, 0, 255)  # dentro do card: o painel por cima
    c = img.pixelColor(dev(QRectF(ms.HIST.left() + 20, ms.HIST.top() - 30, 80, 10)))
    assert (c.red(), c.green(), c.blue()) == (255, 0, 255)  # no palco: o sprite


def test_clique_nela_e_push_to_talk_e_o_balao_nao_e_alvo():
    w = WiredUI()
    assert w.hit(dev(ms.MASCOT_MAIN), SIZE, "full") == "face"
    assert w.hit(dev(ms.BALAO), SIZE, "full") is None
    assert w.main.caption_hit(dev(ms.BALAO), SIZE)  # a roda do mouse rola a fala no balão


# ------------------------------------------------------------------ balão


def test_balao_parado_mostra_a_fala_do_estado():
    assert ms.talk_lines(Snapshot())[1] == "Aqui é o MAGI. Tudo certo por enquanto."
    sc = MainScreen()
    render(sc)
    assert sc.dirty_regions(Snapshot(), NOW, SIZE) == []
    # mudou o estado (ouvindo): só o balão (e o medidor dentro dele) redesenha
    regs = sc.dirty_regions(Snapshot(magui_state="listening"), NOW, SIZE)
    assert regs and all(ms.dev_rect(ms.BALAO, SIZE.width() / ms.W).contains(r) for r in regs)


def test_balao_acende_com_o_chip():
    """Ouvindo/pensando: a moldura e o chip na cor de foco; parada: a moldura lilás apagada."""
    foco = QColor(ms.FOCUS)

    def n_foco(img):
        r = ms.dev_rect(ms.BALAO, SIZE.width() / ms.W)
        n = 0
        for y in range(r.top(), r.bottom(), 2):
            for x in range(r.left(), r.right(), 2):
                c = img.pixelColor(x, y)
                n += abs(c.red() - foco.red()) < 30 and abs(c.green() - foco.green()) < 30 and \
                    abs(c.blue() - foco.blue()) < 30
        return n

    assert n_foco(render(MainScreen(), Snapshot(magui_state="listening"))) > \
        n_foco(render(MainScreen(), Snapshot())) + 100


def test_fala_longa_acompanha_mesmo_com_salto_da_digitacao():
    """O 1º trecho digitado de uma fala nova pode passar das 2 linhas; mesmo assim a janela
    acompanha o fim (antes ficava presa no topo e o resto da fala sumia embaixo)."""
    sc = MainScreen()
    longa = "Sinal estável, Melchior e Balthasar dentro do normal e a rede tranquila. " * 3
    for i in range(0, 400):
        sc.caption_feed(longa, i / 30)
    assert sc.tw.shown == longa and sc.cap.follow
    assert sc.cap.offset(400 / 30 + 1) == sc.cap.max_off > 0
    assert sc.caption_wheel(2, 400 / 30 + 1) and not sc.cap.follow  # a roda volta para ler


def test_desempenho_quadro_do_relogio():
    import time
    sc = MainScreen()
    render(sc)
    img = QImage(SIZE, QImage.Format.Format_RGB32)
    t0 = time.perf_counter()
    for i in range(10):
        now = NOW.replace(second=(5 + i) % 60)
        p = QPainter(img)
        for r in sc.dirty_regions(Snapshot(), now, SIZE):
            sc.paint(p, SIZE, Snapshot(), now, mono=0.0, region=r)
        p.end()
    assert (time.perf_counter() - t0) / 10 < 0.010


def test_pontos_do_mockup_em_cor():
    """Cores-chave do mockup no render (2560×1440): regra do rodapé rosa, moldura lilás, gato."""
    img = render(MainScreen())
    s = SIZE.width() / ms.W * ms.F

    def at(x, y):
        return img.pixelColor(round(x * s), round(y * s))

    rodape = at(800, ms.FOOT_RULE_Y + 1.5)
    assert rodape.red() > 200 and rodape.green() < 140 and rodape.blue() > 140
    borda = at(17, 300)
    assert borda.blue() > borda.green() + 40 and borda.red() > 60
    olho = at(ms.B_LOGO[0] + 15.5 * 3.35, ms.B_LOGO[1] + 12.5 * 3.35)  # olho direito do gato (célula clara)
    assert olho.lightness() > 150

"""Nova UI do painel (docs/design/nova-ui/PIXEL.md): geometria do mockup "pixel edition", textos que
cabem com as fontes reais e a fala digitada 1 caractere por vez no balão da Condessa (no palco)."""

from datetime import datetime
from itertools import combinations

import pytest
from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QImage, QPainter
from wired import main_screen as ms
from wired.data import ClaudeView
from wired.integration import WiredUI
from wired.main_screen import MainScreen, Snapshot
from wired.typewriter import MIN_CPS, Typewriter

SIZE = QSize(2560, 1440)
NOW = datetime(2026, 10, 7, 11, 37, 5)

# tabela do PIXEL.md: caixas externas medidas no mockup (1672×941) → base 1920 (≈)
TABLE = {
    "magi": (18.4, 151.6, 538.6, 399.6),  # 16,132 469×348
    "activity": (18.4, 568.4, 530.5, 227.4),  # 16,495 462×198
    "network": (18.4, 807.3, 530.5, 187.2),  # 16,703 462×163
    "history": (563.8, 740.7, 627.0, 258.4),  # 491,645 546×225
    "spec": (1208.0, 741.8, 403.1, 283.6),  # 1052,646 351×247
    "player": (1561.7, 151.6, 339.9, 283.6),  # 1360,132 296×247
    "radio": (1561.7, 447.8, 339.9, 246.9),  # 1360,390 296×215
}


def render(sc, snap, now=NOW):
    img = QImage(SIZE, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, SIZE, snap, now, mono=0.0)
    p.end()
    return img


# ------------------------------------------------------------------ geometria


@pytest.mark.parametrize("name", list(TABLE))
def test_cards_nas_caixas_da_tabela(name):
    r = ms.CARDS[name]
    x, y, w, h = TABLE[name]
    assert (r.x(), r.y(), r.width(), r.height()) == pytest.approx((x, y, w, h), abs=0.6)


def test_cards_nao_se_sobrepoem_e_ficam_entre_topo_e_rodape():
    for (a, ra), (b, rb) in combinations(ms.CARDS.items(), 2):
        assert not ra.intersects(rb), (a, b)
    top, foot = ms.TOP_RULE_Y * ms.F, ms.FOOT_RULE_Y * ms.F
    for name, r in ms.CARDS.items():
        assert r.top() > top and r.bottom() < foot, name
        assert r.left() >= 0 and r.right() <= ms.W
    frase = ms.mq(*ms.B_FRASE)
    assert frase.bottom() < top and ms.HEADER_CLOCK.bottom() < top
    assert not frase.intersects(ms.HEADER_CLOCK)


def test_pecas_dentro_dos_cards():
    card = ms.CARDS
    assert all(card["magi"].contains(u) for u in ms.UNITS)
    assert card["magi"].contains(ms.LED_BTN)
    assert not any(ms.LED_BTN.intersects(u) for u in ms.UNITS)
    for a, b in combinations(ms.UNITS, 2):
        assert not a.intersects(b)
    assert all(card["player"].contains(b) for b in ms.BTNS.values())
    assert card["player"].contains(ms.COVER)
    assert card["radio"].contains(ms.mq(*ms.B_REI))


def test_palco_balao_e_o_espaco_da_condessa():
    """O palco ocupa o centro e o canto de baixo à direita; o balão (o que era o card CONDESSA) e o
    espaço dela ficam no palco, fora dos cards; o espaço dela tem o tamanho do antigo retrato."""
    palco = ms.PALCO
    assert (palco.left(), palco.top()) == pytest.approx((465 * ms.F, 108 * ms.F), abs=0.6)
    assert palco.right() == ms.W and palco.bottom() == pytest.approx(ms.FOOT_RULE_Y * ms.F, abs=1.1)
    for r in (ms.BALAO, ms.MASCOT_MAIN, ms.SCENE):
        assert palco.contains(r), r
    for r in (ms.BALAO, ms.MASCOT_MAIN):
        assert not any(r.intersects(c) for c in ms.CARDS.values()), r
    assert not ms.BALAO.intersects(ms.MASCOT_MAIN)
    for r in (ms.CHIP_RECT, ms.MOOD_MAIN, ms.CAPTION_RECT):
        assert ms.TALK.contains(r), r
    assert not ms.CHIP_RECT.intersects(ms.CAPTION_RECT) and not ms.MOOD_MAIN.intersects(ms.CAPTION_RECT)
    assert ms.MASCOT_MAIN.width() == ms.MASCOT_MAIN.height() == pytest.approx(272 * ms.F, abs=0.6)
    assert ms.SCENE.contains(ms.MASCOT_MAIN) and ms.SCENE.contains(ms.BALAO)  # o detalhe cobre os dois


def test_grupos_dentro_da_tela_e_dos_seus_cards():
    sc = MainScreen()
    sc.palco.elementos = []  # sem o cenário vivo (cenario_*.py, testes próprios)
    g = sc.groups()
    inside = {"magi": "magi", "activity": "activity", "network": "network", "history": "history",
              "spec": "spec", "player": "player", "radio": "radio"}
    for name, card in inside.items():
        for r in g[name]:
            assert ms.CARDS[card].adjusted(-1, -1, 1, 1).contains(r), (name, r)
    for name in ("talk", "mood"):
        assert all(ms.PALCO.contains(r) for r in g[name]), name
    assert "mascot" not in g  # o retrato saiu do painel: a Condessa é o sprite do palco
    assert g["scene"] == []  # sem o player do sprite, o palco não tem parte viva


# ------------------------------------------------------------------ textos com as fontes reais


def test_textos_fixos_cabem():
    # MAGI SYSTEM: nome até os rótulos (x 54 → 173), rótulo até as barras (173 → 253), valor em 62,
    # botão LED com o texto mais largo
    for name, sub in ms.UNIT_NAMES:
        assert 54 + ms.tw(name, "cond", 22, 600) <= 170 and ms.tw(sub, "mono", 12) <= 110
    for k in ("負荷 load", "温度 temp", "周波 clock", "映像 vram", "主記 ram", "交換 swap", "記憶 disk"):
        kj, _, ke = k.partition(" ")
        assert 173 + ms.tw(kj, "jp", 12.5) + 4 + ms.tw(ke, "mono", 12) <= ms.SEG_X - 2, k
    for v in ("11.4/32G", "15.9/16G", "4.2GHz", "100°C", "0.2/8G", "31.9/32G"):
        assert ms.tw(v, "mono", 12) <= 62, v
    assert ms.SEG_X + ms.BAR_AREA <= 384 - 62
    led = 33 + ms.tw("消灯", "jp", 12) + 8 + ms.tw("LED OFF", "mono", 12, None, 0.08)
    assert led + 8 <= ms.LED_W
    # títulos dos cards na largura do conteúdo
    act = ms.tw("SYSTEM ACTIVITY", "cond", ms.TITLE_PX, 600) + 2 * 8 + 9 + ms.tw("システム動作状況", "jp", 10)
    assert 35 + act <= 460
    self_hdr = ms.tw("MAGI", "cond", 15, 600) + 4 + ms.tw("自己", "jp", 11) + 4 + \
        ms.tw("· USO PRÓPRIO", "mono", 12)
    assert ms.ACT_SELF_X + self_hdr <= 460
    assert 36 + ms.tw("NO SIGNAL", "cond", 18, 600) + 13 + ms.tw("ゲーム未検出", "jp", 12) <= 268
    assert 136 + ms.tw("↑  999.9 KB/s", "mono", 12) <= 268
    assert 357 + ms.tw("↑  999.9 KB/s", "mono", 12) <= 462
    # rádio: título + LIVE na mesma linha
    radio = 1379 + ms.tw("RÁDIO AYANAMI", "cond", 22, 600) + 10 + ms.tw("//", "mono", 13) + 8 + 6
    assert radio + 8 <= 1636 - ms.tw("LIVE 00:00", "mono", 12, None, 0.08)
    # chip: o rótulo mais largo cabe à direita do nome no cabeçalho do balão
    for st in ("listening", "thinking", "speaking", "sleeping"):
        en, jp, _, _ = ms.main_chip(Snapshot(magui_state=st))
        cw = 10 + ms.tw(en, "cond", 12, 600, 0.04) + 4 + ms.tw(jp, "jp", 11)
        assert cw <= ms.B_CHIP[2]
        assert 656 + ms.tw("Condessa", "mono", 15) + 8 <= ms.B_CHIP[0] + ms.B_CHIP[2] - cw
    # fala parada: cabe nas 2 linhas do balão (a quente, uma a mais com o ▼)
    for gaming, hot in ((False, None), (True, None), (True, 90.0)):
        fala = ms.talk_lines(Snapshot(gaming=gaming, cpu_temp=hot))[1]
        lines = ms.wrap_lines(fala, ms.TALK_TEXT[2], key="mono", px=ms.TALK_PX)
        assert len(lines) <= ms.CAPTION_VISIBLE + 1
    # rodapé: esquerda + direita deixam espaço para o log no meio
    left = 179 + ms.tw(ms.FOOT_LEFT, "mono", 12.5, None, 0.02)
    right = 1640 - ms.tw(ms.FOOT_RIGHT, "mono", 12, None, 0.02)
    assert left <= ms.FOOTER.left() / ms.F and ms.FOOTER.right() / ms.F <= right


def test_valores_longos_sao_cortados_na_caixa():
    long = "X" * 80
    for px, box in ((10.5, 232), (11, 54), (10, 72)):
        assert ms.tw(ms.elide(long, box, "mono", px), "mono", px) <= box + 0.01


def test_pinta_com_dados_extremos_sem_quebrar():
    snap = Snapshot(cpu=100.0, cpu_temp=99.0, cpu_mhz=9999.0, ram=100.0, ram_txt="127.9/128G",
                    swap_used_gb=64.0,
                    swap_total_gb=64.0, disk_pct=100.0, net_ip="255.255.255.255",
                    net_gateway="255.255.255.255",
                    net_dns="2001:4860:4860::8888",
                    project="/home/x/" + "pasta/" * 20, git_branch="feature/" * 8,
                    git_added=123456, git_removed=99999, claude=ClaudeView(tokens=12_345_678_901),
                    specs=[("CPU", "Y" * 90)] * 6, events=["[00:00:00] " + "e" * 300], claude_online=True,
                    caption="palavra " * 200, magui_state="speaking", chip="speaking", fps=999.0,
                    fps_series=[1.0, 999.0])
    img = render(MainScreen(), snap)
    assert not img.isNull()


def test_card_do_claude_code_saiu_e_o_radio_ocupa_o_lugar():
    """O card saiu do painel; o ``ClaudeStats`` segue vivo porque alimenta as reações (``det_claude``)."""
    assert "claude" not in ms.CARDS
    assert "claude_status" not in MainScreen().groups()
    assert ms.RADIO.top() > ms.NP.bottom()

    class _Stats:
        view = ClaudeView(running=1)

    w = WiredUI(claude=_Stats(), sys_extra={}, git={})
    assert w.build({}).claude_online is True
    _Stats.view = ClaudeView(running=0)
    assert w.build({}).claude_online is False


def test_radio_mostra_as_2_manchetes_e_so_redesenha_quando_muda():
    longa = "Manchete bem comprida que não cabe numa linha do card da rádio " * 3
    news = [(f"10:0{i}", longa) for i in range(ms.RADIO_LINES)]
    sc = MainScreen()
    snap = Snapshot(news=news)
    render(sc, snap)
    assert sc.dirty_regions(snap, NOW, SIZE) == []
    assert all(ms.RADIO.contains(r) for r in sc.groups()["radio"])
    outra = Snapshot(**{**snap.__dict__, "news": [("10:09", "Nova"), *news[:ms.RADIO_LINES - 1]]})
    assert sc.dirty_regions(outra, NOW, SIZE) == sc.group_rects("radio", SIZE)
    nona = Snapshot(**{**snap.__dict__, "news": [*news, ("09:00", "Fora da lista")]})
    assert sc.dirty_regions(nona, NOW, SIZE) == []


# ------------------------------------------------------------------ fala digitada


def test_typewriter_um_caractere_por_vez_acompanhando():
    tw = Typewriter()
    assert tw.feed("Uma", 0.0) is False and tw.shown == ""
    shown = []
    t = 0.0
    target = ""
    words = "Uma aranha tem oito patas.".split()
    for i in range(1, 400):  # a legenda cresce palavra a palavra (~15 caracteres/s), a 30 Hz
        t = i / 30
        target = " ".join(words[:min(len(words), 1 + int(t * 15 / 5))])
        tw.feed(target, t)
        shown.append(tw.shown)
    assert tw.shown == target == "Uma aranha tem oito patas."
    for a, b in zip(shown, shown[1:], strict=False):  # só cresce, como prefixo, sem saltar palavra inteira
        assert b.startswith(a)
        assert len(b) - len(a) <= 2
    assert tw.deadline(t) is None  # tudo digitado: parado, nada a redesenhar


def test_typewriter_texto_novo_recomeca_e_alcanca():
    tw = Typewriter()
    tw.feed("abc def", 0.0)
    tw.feed("abc def", 5.0)
    assert tw.shown == "abc def"
    tw.feed("outra fala", 5.0)  # outra fala: recomeça
    assert tw.shown == ""
    assert tw.deadline(5.0) == pytest.approx(5.0 + 1 / 30)
    tw.feed("outra fala", 5.0 + len("outra fala") / MIN_CPS + 0.01)
    assert tw.shown == "outra fala"
    tw.feed("outra fala, longa", 6.0)  # continuação: mantém o que já foi digitado
    assert tw.shown == "outra fala"


def test_card_digita_a_fala_e_cursor_so_falando():
    sc = MainScreen()
    clock = [100.0]
    sc.clock = lambda: clock[0]
    frase = "Sinal estável. Melchior e Balthasar dentro do normal."
    falando = Snapshot(magui_state="speaking", chip="speaking", caption=frase)
    render(sc, falando)
    assert sc.tw.shown == ""
    k0 = sc.group_key("talk", falando, NOW)
    clock[0] = 100.5
    assert sc.caption_feed(frase) and 0 < len(sc.tw.shown) < len(frase)
    assert sc.group_key("talk", falando, NOW) != k0
    assert sc.caption_deadline() is not None
    clock[0] = 110.0
    sc.caption_feed(frase)
    assert sc.tw.shown == frase
    clock[0] = 111.0  # a frase passa das 2 linhas do balão: a subida da última linha termina
    sc.caption_feed(frase)
    assert sc.caption_deadline() is None and sc.cap.follow
    # cursor lilás e barra lilás só falando; parada não há prazo (nada pisca)
    lilac = ms.color(ms.M_LILAC)

    def lilac_px(img):
        r = ms.dev_rect(ms.TALK, SIZE.width() / ms.W)
        n = 0
        for y in range(r.top(), r.bottom(), 2):
            for x in range(r.left(), r.right(), 2):
                c = img.pixelColor(x, y)
                n += abs(c.red() - lilac.red()) < 12 and abs(c.green() - lilac.green()) < 12 and \
                    abs(c.blue() - lilac.blue()) < 12
        return n

    parada = Snapshot(magui_state="sleeping", caption=frase)
    a, b = lilac_px(render(sc, falando)), lilac_px(render(sc, parada))
    assert a > b + 20
    assert sc.caption_deadline() is None


def test_chip_falando_em_lilas():
    en, jp, fg, lit = ms.main_chip(Snapshot(magui_state="happy", chip="speaking"))
    assert (en, jp, fg, lit) == ("SPEAKING ·", "発話中", ms.M_LILAC, True)
    en, jp, fg, lit = ms.main_chip(Snapshot())
    assert (en, jp, lit) == ("STANDBY ·", "待機中", False)


def test_terminal_rola_com_fala_longa():
    sc = MainScreen()
    sc.clock = lambda: 0.0
    longa = "palavra " * 60
    for i in range(0, 1201):  # digitação a 20 Hz: a janela acompanha a última linha
        sc.caption_feed(longa, i / 20)
    assert sc.tw.shown == longa and sc.cap.max_off > 0 and sc.cap.follow
    assert sc.cap.offset(1201 / 20 + 1) == sc.cap.max_off  # a janela está na última linha
    assert len(sc.caption_lines(sc.tw.shown)) > ms.CAPTION_VISIBLE
    for ln in sc.caption_lines(sc.tw.shown):
        assert ms.tw(ln, "mono", ms.TALK_PX) <= ms.TALK_TEXT[2] + 0.01


def test_rei_carrega():
    pm = ms.rei_pixmap()
    assert pm is not None and not pm.isNull()
    assert QRectF(*ms.B_REI).width() == 126
    tinta = ms.rei_tingida()  # o traço vai para o lilás do mockup
    assert tinta is not None and tinta.size() == pm.size()

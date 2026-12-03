"""O balão dela no santuário (``santuario_balao``): lugar, animação, páginas e o fim da fala."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QFontMetrics, QGuiApplication, QImage, QPainter
from wired import fonts, santuario
from wired import santuario_balao as sb

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))

QHD = QSize(2560, 1440)
AREA = tuple(float(v) for v in sb.AREA)
LONGO = " ".join(f"Frase de teste número {i} do balão dela, com algumas palavras a mais." for i in range(8))
camadas = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _cruza(r, c) -> bool:
    return r[0] < c[0] + c[2] and c[0] < r[0] + r[2] and r[1] < c[1] + c[3] and c[1] < r[1] + r[3]


# ---------------------------------------------------------------- o lugar (puro)


def test_lugar_nunca_cobre_a_cabeca_e_fica_no_quarto():
    for tam in ((500.0, 120.0), (540.0, 200.0), (150.0, 60.0)):
        for x in range(900, 1880, 35):
            for y in range(230, 900, 35):
                cab = (float(x), float(y), 110.0, 100.0)
                for de in (None, "cima", "dir", "esq"):
                    bx, by, lado = sb.lugar(cab, tam, AREA, 5, de)
                    assert AREA[0] <= bx <= AREA[0] + AREA[2] - tam[0]
                    assert by >= AREA[1]
                    r = (*sb.afastar((bx, by, *tam), cab, lado, 5), *tam)
                    assert not _cruza(r, cab), (cab, tam, de, lado)


def test_lugar_em_cima_com_espaco_e_do_lado_livre_sem():
    assert sb.lugar((1400, 700, 100, 100), (500, 120), AREA, 5)[2] == "cima"
    assert sb.lugar((1000, 230, 100, 100), (500, 120), AREA, 5)[2] == "dir"
    assert sb.lugar((1800, 230, 100, 100), (500, 120), AREA, 5)[2] == "esq"


def test_lugar_nao_fica_trocando_de_lado():
    """Com os dois lados livres, fica no que está; voltar para cima pede folga."""
    cab = (1350.0, 230.0, 100.0, 100.0)
    assert sb.lugar(cab, (400, 120), AREA, 5, "esq")[2] == "esq"
    assert sb.lugar(cab, (400, 120), AREA, 5, "dir")[2] == "dir"
    justo = AREA[1] + sb.ABA * 5 + 8 * 5 + 120
    assert sb.lugar((1350.0, justo, 100.0, 100.0), (400, 120), AREA, 5, "cima")[2] == "cima"
    assert sb.lugar((1350.0, justo, 100.0, 100.0), (400, 120), AREA, 5, "dir")[2] == "dir"


@pytest.mark.parametrize("animo, nome", [(None, "neutra"), (.9, "radiante"), (.3, "contente"), (0, "neutra"),
                                         (-.9, "emburrada")])
def test_humor(animo, nome):
    assert sb.humor_de(animo) == nome


def test_tempo_de_leitura():
    assert sb.leitura_s("oi") == sb.LEITURA_S[0]
    assert sb.leitura_s("x" * 120) == pytest.approx(6.0)
    assert sb.leitura_s("x" * 900) == sb.LEITURA_S[2]


# ---------------------------------------------------------------- o balão sozinho


CAB = (1400.0, 700.0, 100.0, 100.0)


def _aberto(texto="Uma fala curta.", larg=2560, **kw) -> tuple[sb.Balao, float]:
    b, t = sb.Balao(), 100.0
    b.larg = larg
    k = larg / 2560
    d = {"tipo": "texto", "texto": texto, "inteira": texto, "animo": None, "momento": ""} | kw
    for _ in range(90):
        b.alimentar(*d.values(), t)
        b.avancar(tuple(v * k for v in CAB), t)
        t += 1 / 30
    return b, t


def test_calada_nao_tem_balao_nem_quadro():
    b = sb.Balao()
    b.alimentar(None, "", "", None, "jogando", 1.0)
    assert not b.avancar(CAB, 1.0) and not b.vivo and b.prazo(1.0) == math.inf


def test_abre_em_passos_para_e_fecha_encolhendo():
    b, t = sb.Balao(), 5.0
    escalas = []
    for i in range(12):
        b.alimentar("texto", "Oi.", "Oi.", None, "", t + i / 30)
        b.avancar(CAB, t + i / 30)
        escalas.append(b._escala(t + i / 30))
    assert escalas[0] < .5 and max(escalas) > 1 and escalas[-1] == 1.0
    b, t = _aberto()
    assert b.fase == "aberto" and b.prazo(t) == math.inf  # parado: zero quadro
    assert not b.avancar(CAB, t + 10)
    b.alimentar(None, "", "", None, "", t + 10)
    fim = []
    for i in range(8):
        b.avancar(CAB, t + 10 + i / 30)
        fim.append(b._escala(t + 10 + i / 30) if b.vivo else 0.0)
    assert fim == sorted(fim, reverse=True) and fim[0] < 1 and fim[-1] == 0.0


def test_letra_de_26_e_abinha_so_com_momento():
    b, _ = _aberto()
    assert b.pf == 26 and b.cel == 5 and b.rotulo == ""
    b, _ = _aberto(momento="trabalhando junto")
    assert b.rotulo.endswith("TRABALHANDO JUNTO")
    fm = QFontMetrics(fonts.font("pixel", 26))
    assert b.corpo().width() >= fm.horizontalAdvance(b.rotulo) + 10 * b.cel


def test_o_tamanho_nao_muda_enquanto_ela_fala():
    """Sabendo a fala toda, o corpo já nasce do tamanho dela e a palavra não pula de linha."""
    inteira = "Vou andando e te contando: a fila da loja zerou, e a música nova já chegou."
    tams = set()
    for n in range(1, len(inteira.split()) + 1):
        b, _ = _aberto(" ".join(inteira.split()[:n]), inteira=inteira)
        tams.add((b.corpo().width(), b.corpo().height()))
        assert b.ditas == n
    assert len(tams) == 1


def test_paginas_seguem_a_fala_e_a_roda_volta():
    b, t = _aberto(LONGO)
    ultima = b._folha.paginas - 1
    assert ultima >= 2 and b.pagina(t) == ultima
    assert b.corpo().height() <= sb.LINHAS * b.lh + 10 * b.cel
    assert b.roda(1, t) and b.pagina(t) == ultima - 1 and b.lendo(t)
    assert b.prazo(t) < math.inf and b.pagina(t + sb.RODA_S + .1) == ultima  # volta sozinha
    assert b.roda(-1, t) and b.pagina(t) == ultima and not b.roda(-1, t)
    curto, t = _aberto()
    assert not curto.roda(1, t)


def test_letra_a_letra_a_palavra_ja_nasce_no_lugar():
    """Com a fala toda conhecida, a letra nova muda o quadro e nada do que já está escrito anda."""
    inteira = "Cheguei agora, e trouxe novidade de três lugares diferentes."
    b = sb.Balao()
    antes = None
    for i in range(1, len(inteira) + 1):
        t = 100 + i / 10  # devagar: a letra já assentou
        b.alimentar("texto", inteira[:i].rstrip(), inteira, None, "", t - .09)
        b.avancar(CAB, t - .09)
        b.avancar(CAB, t)
        img = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        b.pintar(p)
        p.end()
        a = np.frombuffer(img.constBits(), np.uint8).reshape(1440, 2560, 4)[..., :3].max(2) > 150
        r = b.corpo()
        dentro = a[r.y() + 10:r.y() + r.height() - 10, r.x() + 10:r.x() + r.width() - 10].copy()
        if i > 6:
            assert (dentro | ~antes).all() and dentro.sum() >= antes.sum(), i
        antes = dentro
    assert b.ditas == len(inteira.split())


@pytest.mark.parametrize("larg", [2560, 1920])
@pytest.mark.parametrize("cab", [CAB, (1000.0, 230.0, 100.0, 100.0), (1800.0, 230.0, 100.0, 100.0)])
@pytest.mark.parametrize("tipo, animo", [("texto", None), ("texto", .3), ("texto", .8), ("texto", -.8),
                                         ("pensando", None), ("ouvindo", None)])
def test_nada_fora_da_area_que_o_grupo_repinta(larg, cab, tipo, animo):
    """Todo quadro, do abrir ao fechar, cabe em ``toda()``; e o corpo aberto não toca a cabeça."""
    b, k = sb.Balao(), larg / 2560
    b.larg = larg
    c = tuple(v * k for v in cab)
    tam = QSize(larg, larg * 9 // 16)
    for i in range(30):
        t = 50 + i / 15
        quer = tipo if i < 26 else None
        fala = "uma fala que tem bem mais de uma linha e a palavra nova entra".split()
        b.alimentar(quer, " ".join(fala[:1 + i // 3]), "", animo, "jogando", t)
        b.avancar(c, t)
        if not b.vivo:
            break
        img = QImage(tam, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        b.pintar(p)
        p.end()
        a = np.frombuffer(img.constBits(), np.uint8).reshape(tam.height(), tam.width(), 4)[..., 3]
        ys, xs = np.nonzero(a)
        pintado = QRect(int(xs.min()), int(ys.min()), int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1)
        assert b.toda().contains(pintado), (i, b.toda(), pintado)
        r = b.corpo()
        assert not _cruza((r.x(), r.y(), r.width(), r.height()), c)


# ---------------------------------------------------------------- na tela de verdade


@pytest.fixture
def cena(monkeypatch, tmp_path):
    """A tela com o ator, num relógio que só anda quando mandam."""
    import santuario_tela_check as ck

    for k in ("MAGI_SANTUARIO_DIR", "MAGI_ACESSORIOS_DIR", "MAGI_PIKACHU_DIR"):
        monkeypatch.setenv(k, str(tmp_path / "nada"))

    class Cena:
        mono = 100.0

        def __init__(self):
            self.t, self.a = ck.montar()
            self.t.palco.ator.diretor = None
            self.t._camera_tick = lambda *x: False
            self.t.clock = lambda: self.mono
            self.sn, self.agora = ck.snap()
            self.sn.magui_state = self.sn.chip = "idle"
            self.sn.caption = None
            self.img = QImage(QHD, QImage.Format.Format_RGB32)

        def por(self, ponto):
            ck.por(self.t, self.a, ponto)
            self.pintar()

        def pintar(self):
            p = QPainter(self.img)
            self.t.paint(p, QHD, self.sn, self.agora, mono=self.mono)
            p.end()

        def andar(self, seg, cada=lambda: None, passo=1 / 30):
            fim = self.mono + seg
            while self.mono < fim:
                self.mono += passo
                self.t.por_fala(self.sn, self.sn.caption or "")
                self.t.scene_tick(self.mono, QHD)
                self.t.caption_feed(self.sn.caption, self.mono)
                cada()

    return Cena()


def _livre(c):
    """O corpo do balão não cruza a cabeça dela (a do quadro de agora)."""
    cab = c.t._cabeca()
    if cab is None or not c.t.balao.vivo:
        return
    r = c.t.balao.corpo().translated(-c.t.balao.desl[0], -c.t.balao.desl[1])
    assert not _cruza((r.x(), r.y(), r.width(), r.height()), cab), (c.mono, r, cab)


@camadas
def test_andando_e_subindo_a_escada_o_balao_nunca_cobre_o_rosto(cena):
    cena.por("casa")
    cena.sn.magui_state = cena.sn.chip = "speaking"
    cena.sn.caption = "Espera, vou subir. O balão vem comigo até lá em cima, sem tapar o meu rosto."
    lados = []
    cena.a.ir("varanda")

    def ver():
        _livre(cena)
        if not lados or lados[-1] != cena.t.balao.lado:
            lados.append(cena.t.balao.lado)

    cena.andar(25, ver)
    assert cena.a.lugar == "varanda"
    assert lados[0] == "cima" and lados[-1] in ("dir", "esq") and len(lados) <= 3  # sem vaivém


@camadas
def test_o_balao_desliza_sem_pulo_enquanto_ela_anda(cena):
    cena.por("parapeito")
    cena.sn.magui_state = cena.sn.chip = "speaking"
    cena.sn.caption = "Vou andando e te contando."
    cena.andar(1.0)
    cena.a.ir("casa")
    xs = []
    cena.andar(6, lambda: xs.append(cena.t.balao.corpo().x()))
    passos = [abs(b - a) for a, b in zip(xs, xs[1:], strict=False)]
    assert xs[-1] > xs[0] + 200 and max(passos) <= 30
    cena.andar(1.0)
    assert cena.t.balao.prazo(cena.mono) == math.inf  # ela parou: ele também


@camadas
def test_depois_da_fala_espera_a_leitura_e_fecha_de_vez(cena):
    cena.por("casa")
    cena.sn.magui_state = cena.sn.chip = "speaking"
    cena.sn.caption = "Pronto."
    cena.andar(2)
    cena.sn.magui_state = cena.sn.chip = "idle"
    cena.andar(sb.LEITURA_S[0] - .5)
    assert cena.t.balao.fase == "aberto"
    cena.andar(1.2)
    assert not cena.t.balao.vivo and cena.t.balao_visivel(cena.sn) is False  # a legenda ainda está no núcleo
    cena.pintar()
    assert cena.t.caption_deadline(cena.mono) is None
    cena.sn.caption = "Outra."  # uma fala nova abre de novo
    cena.andar(.5)
    assert cena.t.balao.vivo


@camadas
def test_ouvindo_e_pensando_nao_mostram_a_fala_de_antes(cena):
    cena.por("casa")
    cena.sn.caption = "Pronto."
    cena.andar(.5)
    assert cena.t.balao.desenho == "texto"
    for fase, desenho in (("listening", "ouvindo"), ("thinking", "pensando")):
        cena.sn.magui_state = cena.sn.chip = fase
        cena.andar(.5)
        assert cena.t.balao.desenho == desenho and cena.t.balao.prazo(cena.mono) - cena.mono <= .13
    cena.sn.magui_state = cena.sn.chip = "idle"
    cena.andar(.5)
    assert not cena.t.balao.vivo


@camadas
def test_repintar_so_o_que_mudou_deixa_a_tela_igual_a_inteira(cena):
    """Os pedaços sujos de cada passo dão a mesma imagem que pintar tudo: nenhum rastro do balão."""
    cena.por("casa")
    cena.sn.magui_state = cena.sn.chip = "speaking"
    for i in range(45):
        cena.mono += 1 / 15
        cena.sn.caption = " ".join("Uma fala que vai crescendo por palavras até fechar".split()[:1 + i // 4])
        if i > 35:
            cena.sn.caption = None
            cena.sn.magui_state = cena.sn.chip = "idle"
        cena.t.por_fala(cena.sn, cena.sn.caption or "")
        rs = list(cena.t.scene_tick(cena.mono, QHD)[0])
        if cena.t.caption_feed(cena.sn.caption, cena.mono):
            rs += cena.t.group_rects("talk", QHD)
        rs += cena.t.dirty_regions(cena.sn, cena.agora, QHD)
        for r in rs:
            p = QPainter(cena.img)
            cena.t.paint(p, QHD, cena.sn, cena.agora, mono=cena.mono, region=r)
            p.end()
    assert not cena.t.balao.vivo
    parcial = cena.img.copy()
    cena.pintar()
    r = QRect(*sb.AREA)
    a, b = (np.frombuffer(i.copy(r).constBits(), np.uint8).astype(int) for i in (parcial, cena.img))
    assert (a != b).sum() == 0


@camadas
def test_um_quadro_em_pedacos_tem_o_mesmo_balao(cena):
    """O relógio anda entre um pedaço e outro da mesma repintura; o balão não."""
    cena.por("parapeito")
    cena.sn.magui_state = cena.sn.chip = "speaking"
    cena.sn.caption = "Vou andando e te contando."
    cena.andar(1.0)
    cena.a.ir("casa")
    cena.andar(1.5)
    antes = cena.t.balao.corpo()
    for _ in range(3):
        cena.mono += .02
        p = QPainter(cena.img)
        cena.t.paint(p, QHD, cena.sn, cena.agora, mono=cena.mono, region=QRect(900, 500, 400, 200))
        p.end()
        assert cena.t.balao.corpo() == antes
    cena.andar(.1)
    assert cena.t.balao.corpo() != antes

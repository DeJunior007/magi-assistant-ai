"""Pétalas e vagalumes do palco (``hud/wired/cenario_particulas.py``): determinismo, limites,
retângulos dentro do palco, vagalume só à noite, nada a repintar sem partícula, pixel na grade."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import random

import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication

from hud.wired import cenario_particulas as cp
from hud.wired import palco, sky


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QApplication.instance() or QApplication([])


def _rodar(vagas, segundos, ceu, t0=100.0, passo=0.1):
    """Chama o tick de todas as vagas como o palco faz; devolve, por passo, [(vaga, mudou, rects)]."""
    out = []
    n = round(segundos / passo)
    for i in range(n + 1):
        mono = t0 + i * passo
        out.append([(v, *v.tick(mono, ceu)[:1], v.rects()) for v in vagas])
    return out


def _chaves(vagas):
    return [v.sis.vistos[v.k].chave for v in vagas]


def test_criar_da_vagas_na_camada_de_cima():
    vagas = cp.criar(random.Random(1))
    assert len(vagas) == cp.MAX_PETALAS + len(cp.ZONAS)
    assert {v.camada for v in vagas} == {"cima"}
    assert len({id(v.sis) for v in vagas}) == 1


def test_deterministico_com_a_mesma_semente():
    a, b = cp.criar(random.Random(42)), cp.criar(random.Random(42))
    for i in range(300):
        mono = 50.0 + i * 0.1
        for va, vb in zip(a, b, strict=True):
            assert va.tick(mono, sky.NIGHT) == vb.tick(mono, sky.NIGHT)
        assert _chaves(a) == _chaves(b)
    c = cp.criar(random.Random(43))
    for i in range(300):
        for v in c:
            v.tick(50.0 + i * 0.1, sky.NIGHT)
    assert _chaves(c) != _chaves(a)


def test_limite_de_petalas_e_rajada_traz_mais():
    vagas = cp.criar(random.Random(7))
    sis = vagas[0].sis
    vis_max = vivas_max = 0
    rajada = False
    for i in range(3000):  # 5 min
        for v in vagas:
            v.tick(10.0 + i * 0.1, sky.NIGHT)
        vivas = sis.vivas()
        assert vivas <= cp.MAX_PETALAS
        if sis.rajada is None and not rajada:
            assert vivas <= cp.CALMO[0] + 2  # +2: as que a rajada anterior arrancou ainda caindo
        rajada = rajada or sis.rajada is not None
        vis = sum(1 for k, vs in sis.vistos.items() if k[0] == "p" and vs.cels)
        vis_max, vivas_max = max(vis_max, vis), max(vivas_max, vivas)
    assert rajada, "em 5 min tem de vir ao menos uma rajada"
    assert 3 <= vis_max <= 8


def test_rects_dentro_do_palco_e_fora_dos_cards():
    from hud.wired.main_screen import CARDS

    vagas = cp.criar(random.Random(3))
    p = palco.PALCO
    for passo in _rodar(vagas, 120.0, sky.NIGHT):
        for v, _mudou, rects in passo:
            for r in rects:
                assert p.contains(r), (v, r)
            for gx, gy, _ in v.sis.vistos[v.k].cels:
                cel = QRectF(gx * cp.CEL, gy * cp.CEL, cp.CEL, cp.CEL)
                assert p.contains(cel)
                assert not any(cel.intersects(c) for c in CARDS.values())
                assert not cel.intersects(palco.BALAO)


def test_rects_que_pegam_a_sombra_do_balao_entram_nele():
    b = palco.BALAO
    gx0, gy = int(b.left() // cp.CEL) + 2, int((b.bottom() + 0.5) // cp.CEL)  # na faixa da sombra
    r = cp._rectf((gx0, gy, gx0 + 2, gy + 2))
    assert r.intersects(b.adjusted(2, 2, -2, -2))
    longe = cp._rectf((10, 10, 12, 12))
    assert longe == QRectF(40, 40, 8, 8)


def test_vagalume_nenhum_de_dia_e_alguns_a_noite():
    dia = cp.criar(random.Random(5))
    for passo in _rodar(dia, 60.0, sky.DAY):
        for v, _m, rects in passo:
            if v.k[0] == "v":
                assert not rects and not v.sis.vistos[v.k].cels
    noite = cp.criar(random.Random(5))
    acesos = set()
    for passo in _rodar(noite, 60.0, sky.NIGHT):
        acesos |= {v.k for v, _m, _r in passo if v.k[0] == "v" and v.sis.vistos[v.k].cels}
    assert len(acesos) >= 2


def test_vagalumes_apagam_aos_poucos_ao_amanhecer():
    vagas = cp.criar(random.Random(9))
    _rodar(vagas, 20.0, sky.NIGHT)
    sis = vagas[0].sis
    _rodar(vagas, 3.0, sky.DAY, t0=120.0)
    assert all(v.nivel == 0 for v in sis.vagalumes)
    assert not any(v.aceso for v in sis.vagalumes)


def test_tom_e_noite_pela_hora():
    assert cp.noite(sky.NIGHT) == 1.0 and cp.noite(sky.DAY) == 0.0 and cp.noite(sky.DAWN) == 0.0
    assert cp.tom(sky.NIGHT) == 3 and cp.tom(sky.DAY) == 0
    claro, escuro = cp.cor_petala("L", 0, 3), cp.cor_petala("L", 3, 3)
    assert claro.lightness() > escuro.lightness()


def test_nada_a_repintar_sem_particula():
    vagas = cp.criar(random.Random(11))
    sis = vagas[0].sis
    sis.prox_nascer = sis.prox_rajada = 1e9  # ninguém nasce
    for i in range(50):
        for v in vagas:
            mudou, prazo = v.tick(10.0 + i * 0.1, sky.DAY)
            assert not mudou and v.rects() == []
    assert sis.vivas() == 0 and not sis.vivo
    # o prazo vai para o próximo nascimento, não para o próximo quadro
    sis.prox_nascer = sis.t + 30.0
    _m, prazo = vagas[0].tick(15.05, sky.DAY)
    assert prazo > 15.05 + 25.0


def test_so_a_vaga_que_mudou_vai_para_os_sujos_do_palco():
    vagas = cp.criar(random.Random(13))
    log: dict = {}

    class Espia:  # registra o "mudou" de cada vaga como o palco o recebe
        camada = "cima"

        def __init__(self, v):
            self.v = v

        def tick(self, mono, ceu):
            m, prazo = self.v.tick(mono, ceu)
            log[self.v.k] = m
            return m, prazo

        def rects(self):
            return self.v.rects()

        def paint(self, p, mono, ceu):
            self.v.paint(p, mono, ceu)

    pc = palco.Palco([Espia(v) for v in vagas])
    pc.sky = sky.NIGHT
    quietas_visiveis = 0
    for i in range(100):
        pc.tick(10.0 + i * 0.1)
        esperado = [r for v in vagas if log[v.k] for r in v.rects()]
        assert pc.sujos() == esperado
        quietas_visiveis += sum(1 for v in vagas if not log[v.k] and v.rects())
    assert quietas_visiveis > 0  # houve partícula parada à vista que não foi repintada


def test_juntar_une_vizinhas_e_nao_puxa_o_balao():
    assert cp.juntar([(200, 60, 205, 63), (207, 61, 212, 64)]) == [[0, 1]]
    b = palco.BALAO
    gx0, gx1 = int(b.left() // cp.CEL) - 8, int(b.right() // cp.CEL) + 4
    gy = int(b.center().y() // cp.CEL)
    # uma de cada lado do balão: juntar faria o balão inteiro ser redesenhado
    grupos = cp.juntar([(gx0, gy, gx0 + 3, gy + 2), (gx1, gy, gx1 + 3, gy + 2)])
    assert sorted(map(sorted, grupos)) == [[0], [1]]


def test_pixel_nitido_na_grade_da_arte():
    vagas = cp.criar(random.Random(17))
    _rodar(vagas, 20.0, sky.NIGHT)
    s = 4 / 3
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    fundo = QColor("#202020")
    img.fill(fundo)
    p = QPainter(img)
    p.scale(s, s)
    clip = QPainterPath()
    clip.addRect(palco.PALCO)
    p.setClipPath(clip)
    pintadas = [v for v in vagas
                if v.k[0] == "p" and v.sis.vistos[v.k].cels and v.sis.vistos[v.k].chave[5] == 3]
    assert pintadas
    for v in pintadas:
        v.paint(p, 0.0, sky.NIGHT)
    p.end()
    esperado = {}
    for v in pintadas:
        vs = v.sis.vistos[v.k]
        for gx, gy, ch in vs.cels:
            x0, x1 = round(gx * cp.CEL * s), round((gx + 1) * cp.CEL * s)
            y0, y1 = round(gy * cp.CEL * s), round((gy + 1) * cp.CEL * s)
            assert x1 - x0 in (5, 6) and y1 - y0 in (5, 6)
            for y in range(y0, y1):
                for x in range(x0, x1):
                    esperado[(x, y)] = cp.cor_petala(ch, vs.chave[6], 3).rgb() & 0xFFFFFF
    # cada pixel de célula tem a cor exata dela e nada fora das células foi tocado (sem antialias)
    xs = [x for x, _ in esperado]
    ys = [y for _, y in esperado]
    for y in range(min(ys) - 3, max(ys) + 4):
        for x in range(min(xs) - 3, max(xs) + 4):
            c = img.pixel(x, y) & 0xFFFFFF
            assert c == esperado.get((x, y), fundo.rgb() & 0xFFFFFF), (x, y)


def test_petala_pousa_no_piso_e_some_em_degraus():
    sis = cp.Sistema(random.Random(0))
    sis.prox_nascer = sis.prox_rajada = 1e9
    sis.passo = 0
    p = cp.Petala(xb=1000.0, y=600.0, vy=24.0, amp=0.0, per=4.0, fase=0.0, giro=10.0, g0=0, espelho=False,
                  peq=False, sens=0.0, sorte=0.1)
    p.nivel = 3
    sis.petalas[0] = p
    niveis = []
    for _ in range(200):
        sis._passo()
        if sis.petalas[0] is None:
            break
        niveis.append((sis.petalas[0].estado, sis.petalas[0].nivel))
    assert ("pousada", 3) in niveis
    sumindo = [n for e, n in niveis if e == "sumindo"]
    assert sorted(set(sumindo), reverse=True) == [3, 2, 1]  # some em 3 degraus
    assert sis.petalas[0] is None
    q = cp.Petala(xb=1000.0, y=600.0, vy=24.0, amp=0.0, per=4.0, fase=0.0, giro=10.0, g0=0, espelho=False,
                  peq=False, sens=0.0, sorte=0.1)
    q.nivel = 3
    sis.petalas[1] = q
    while sis.petalas[1] is not None and sis.petalas[1].estado == "caindo":
        sis._passo()
    _cx, cy = q.celula()
    assert (cy + q.baixo() + 1) * cp.CEL == 636.0

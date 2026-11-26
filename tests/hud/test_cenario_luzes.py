"""Luzes do palco (``wired/cenario_luzes.py``): lanterna e tela do computador pela hora do dia,
repintura só quando muda, retângulos dentro do palco, sorteio determinístico e pixel nítido."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime  # noqa: E402

import pytest  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hud.wired import cenario_luzes as cl  # noqa: E402
from hud.wired import palco, sky  # noqa: E402

S = 2560 / 1920


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QApplication.instance() or QApplication([])


def _elementos(semente: int = 3):
    els = cl.criar(semente)
    assert els, "imagens de hud/images/palco/luzes/ faltando (rode hud/tools/cenario_luzes_preparar.py)"
    return els


def _pintar(els, ceu, mono: float = 0.0) -> QImage:
    pc = palco.Palco(els)
    pc.sky = ceu
    pc.tick(mono)
    img = QImage(2560, 1440, QImage.Format.Format_RGB32)
    img.fill(QColor("#302838"))
    p = QPainter(img)
    p.scale(S, S)
    path = QPainterPath()
    path.addRect(palco.PALCO)
    pc.paint(p, mono, path)
    p.end()
    return img


def _dev(caixa) -> QRect:
    r = cl.base_rect(*caixa)
    return QRect(round(r.x() * S), round(r.y() * S), caixa[2], caixa[3])


def _diferentes(a: QImage, b: QImage, area: QRect, fora: QRect | None = None) -> int:
    n = 0
    for y in range(area.top(), area.bottom() + 1):
        for x in range(area.left(), area.right() + 1):
            if fora is not None and fora.contains(x, y):
                continue
            n += a.pixel(x, y) != b.pixel(x, y)
    return n


def test_modo_pela_hora_do_dia():
    assert cl.modo(sky.NIGHT) == "forte" and cl.modo(None) == "forte"
    assert cl.modo(sky.DAWN) == cl.modo(sky.DUSK) == "fraca"
    assert cl.modo(sky.DAY) == "apagada"
    assert cl.modo(sky.sky_at(datetime(2026, 11, 10, 3, 0))) == "forte"
    assert cl.modo(sky.sky_at(datetime(2026, 11, 10, 12, 0))) == "apagada"


def test_de_dia_a_lanterna_fica_so_com_o_vidro_sem_halo():
    vazio = _pintar([], sky.DAY)
    dia = _pintar(_elementos(), sky.DAY)
    noite = _pintar(_elementos(), sky.NIGHT)
    halo, vidro = _dev(cl.HALO), _dev(cl.VIDRO)
    assert _diferentes(vazio, dia, halo, fora=vidro) == 0  # de dia: nada em volta do vidro
    assert _diferentes(vazio, dia, vidro) > 0  # o vidro apagado cobre o aceso da arte
    assert _diferentes(vazio, noite, halo, fora=vidro) > 2000  # à noite: o halo


def test_de_dia_a_lanterna_nunca_pede_repintura():
    luz, chama = _elementos()[:2]
    assert luz.tick(0.0, sky.DAY)[0]  # a 1ª vez desenha o vidro apagado
    chama.tick(0.0, sky.DAY)
    t = 0.0
    while t < 120.0:
        m1, p1 = luz.tick(t, sky.DAY)
        m2, p2 = chama.tick(t, sky.DAY)
        assert not m1 and not m2
        assert min(p1, p2) >= t + 29
        t += 0.7


def test_so_pede_repintura_quando_muda():
    els = _elementos()
    t, trocas_chama = 0.0, 0
    for e in els:
        e.tick(t, sky.NIGHT)
    while t < 30.0:
        prazos = []
        for i, e in enumerate(els):
            mudou, prazo = e.tick(t, sky.NIGHT)
            trocas_chama += i == 1 and mudou
            assert prazo > t
            prazos.append(prazo)
        meio = (t + min(prazos)) / 2  # entre um prazo e outro nada muda
        if meio > t:
            assert not any(e.tick(meio, sky.NIGHT)[0] for e in els)
        assert not any(e.tick(meio, sky.NIGHT)[0] for e in els)  # mesmo instante de novo: nada
        t = max(meio, min(prazos))
    assert 5.0 <= trocas_chama / 30.0 <= 8.0  # a chama troca ~6–7 vezes por segundo


def test_rects_dentro_do_palco_e_fora_dos_cards():
    from hud.wired.main_screen import CARDS

    els = _elementos()
    t = 0.0
    while t < 40.0:
        for e in els:
            e.tick(t, sky.NIGHT)
            for r in e.rects():
                assert palco.PALCO.contains(r), (e, r)
                assert not any(r.intersects(c) for c in CARDS.values()), (e, r)
        t += 0.05


def test_mesma_semente_mesmo_sorteio():
    def roteiro(semente):
        els, out, t = _elementos(semente), [], 0.0
        while t < 25.0:
            r = [e.tick(t, sky.NIGHT) for e in els]
            out.append(tuple(m for m, _ in r))
            t = min(p for _, p in r)
            out.append(round(t, 9))
        return out

    assert roteiro(11) == roteiro(11)
    assert roteiro(11) != roteiro(12)


def test_chama_em_celulas_inteiras_sem_suavizar():
    els = _elementos()
    img = _pintar(els, sky.NIGHT)
    painel = _dev(cl.PAINEL)
    cores = set()
    for cy in range(painel.top(), painel.bottom() + 1, cl.CEL):
        for cx in range(painel.left(), painel.right() + 1, cl.CEL):
            bloco = {img.pixel(cx + dx, cy + dy) for dx in range(cl.CEL) for dy in range(cl.CEL)}
            assert len(bloco) == 1, (cx, cy)  # cada célula 4×4 de uma cor só
            cores |= bloco
    chama = {QColor(*c).rgb() for c in cl.CHAMA_CORES.values()}
    assert chama & cores  # a chama está lá


def test_piscada_fecha_os_olhos_do_gato():
    els = _elementos()
    olhos = els[4]
    aberto = _pintar(els, sky.NIGHT)
    olhos.mon.olhos = "fechado"
    fechado = _pintar(els, sky.NIGHT)
    for x, y in cl.OLHOS:
        assert _diferentes(aberto, fechado, _dev((x, y, *cl.OLHO_TAM))) > 30


def test_sem_imagens_nao_cria_nada(monkeypatch, tmp_path):
    monkeypatch.setattr(cl, "LUZES_DIR", tmp_path)
    assert cl.criar() == []

"""Vento do palco (``hud/wired/cenario_vento.py``): estandarte e plantas balançando em peças rígidas.

Em repouso a tela é a arte (nada é desenhado); em qualquer nível nenhum pedaço da peça fica para
trás (onde ela sai entra o plate) e nada fora da peça muda; só pede repintura quando um nível muda;
os retângulos ficam no palco, fora dos cards."""

from __future__ import annotations

import itertools
import math
import os
import random

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from hud.wired import cenario_vento as cv
from hud.wired import palco
from hud.wired import sky as ceu

S = 2560 / 1920  # o monitor 2


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QApplication.instance() or QApplication([])


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGB32)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    return np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)[:, :w * 4].copy()


def _cru(img: QImage) -> np.ndarray:
    """Bytes de uma imagem ARGB pré-multiplicada (alfa 0 = nada desenhado)."""
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    return np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)[:, :w * 4].reshape(h, w, 4)


def _tela(elementos, size: QSize | None = None) -> np.ndarray:
    from datetime import datetime

    from hud.wired.main_screen import MainScreen, Snapshot

    size = size or QSize(2560, 1440)
    sc = MainScreen()
    sc.palco.elementos = list(elementos)
    img = QImage(size, QImage.Format.Format_RGB32)
    p = QPainter(img)
    sc.paint(p, size, Snapshot(), datetime(2026, 11, 10, 22, 0), mono=0.0)
    p.end()
    return _np(img)


def _elementos(seed: int = 3, rajada_em: float = 3.0):
    vento = cv.Vento(random.Random(seed), primeira=(rajada_em, rajada_em))
    return [cv.Balanco(o, vento) for o in cv.OBJETOS]


def _niveis_validos(o: cv.Objeto):
    for niv in itertools.product(*[range(pc.maximo + 1) for pc in o.pecas]):
        if all(abs(a - b) <= 1 for a, b in zip((0,) + niv, niv, strict=False)):
            yield niv


def test_dados_preparados_existem_e_batem_com_os_objetos():
    for o in cv.OBJETOS:
        d = cv.dados(o.nome)
        assert d is not None, o.nome
        assert sorted(pc.nome for pc in o.pecas) == sorted(d.nomes)
        assert d.fundo.width() == d.caixa[2] - d.caixa[0] and d.fundo.height() == d.caixa[3] - d.caixa[1]
        for i in range(1, len(d.nomes) + 1):
            assert (d.rotulos == i).sum() > 500, (o.nome, i)  # cada peça é uma peça de verdade


def test_repouso_e_identico_a_arte():
    els = _elementos()
    assert all(not any(e.niveis) for e in els)
    assert np.array_equal(_tela(els), _tela([]))


def test_paint_em_repouso_nao_desenha():
    e = _elementos()[1]
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(S, S)
    e.paint(p, 0.0, None)
    p.end()
    assert not _cru(img).any()


@pytest.mark.parametrize("hora", [None, ceu.NIGHT, ceu.DAY], ids=["sem-ceu", "noite", "dia"])
def test_nenhum_buraco_em_nenhum_nivel(hora):
    for o in cv.OBJETOS:
        r = cv.render(o, S, hora)
        assert r is not None and r.passo == max(1, round(cv.dados(o.nome).celula))
        # o que difere do plate é sempre peça (nada ficaria solto parado)
        assert not (np.any(r.repouso != r.plate, axis=-1) & (r.rotulos == 0)).any(), o.nome
        ordem = [cv.dados(o.nome).nomes.index(pc.nome) for pc in o.pecas]
        for niv in _niveis_validos(o):
            js = [0] * len(niv)
            for i, n in zip(ordem, niv, strict=True):
                js[i] = n
            q = r.quadro(tuple(js))
            if not any(js):
                assert not q[..., 3].any()  # repouso: nada a desenhar
                continue
            final = np.where((q[..., 3] > 0)[..., None], q, r.repouso)
            assert (final[..., 3] == 255).all()  # opaco: nada vaza
            coberto = np.zeros(r.rotulos.shape, bool)
            onde = np.zeros(r.rotulos.shape, np.int8)  # qual peça ficou por cima em cada pixel
            for i, n in enumerate(js, start=1):
                ys, xs = np.nonzero(r.rotulos == i)
                assert (xs + n * r.passo < coberto.shape[1]).all()  # a área cobre o deslocamento
                coberto[ys, xs + n * r.passo] = True
                onde[ys, xs + n * r.passo] = i
            for i, n in enumerate(js, start=1):
                ys, xs = np.nonzero(r.rotulos == i)
                ok = onde[ys, xs + n * r.passo] == i
                assert ok.mean() > 0.995  # (vizinhas só se tocam na franja do corte)
                # a peça chega inteira, pixel a pixel (sem reamostrar)
                assert np.array_equal(final[ys[ok], xs[ok] + n * r.passo], r.repouso[ys[ok], xs[ok]])
            vazio = (r.rotulos > 0) & ~coberto
            assert np.array_equal(final[vazio], r.plate[vazio]), (o.nome, js)
            fora = (r.rotulos == 0) & ~coberto
            assert np.array_equal(final[fora], r.repouso[fora]), (o.nome, js)


def test_plates_sem_buraco():
    """O plate não abre buraco onde a arte em volta é opaca (barra do parapeito, estante)."""
    for o in cv.OBJETOS:
        d = cv.dados(o.nome)
        w, h = d.fundo.width(), d.fundo.height()
        fundo = d.fundo.convertToFormat(QImage.Format.Format_ARGB32)
        a = np.frombuffer(fundo.constBits(), np.uint8, count=fundo.bytesPerLine() * h).reshape(
            h, fundo.bytesPerLine())[:, :w * 4].reshape(h, w, 4)[..., 3]
        m = d.rotulos > 0
        for y in range(h):
            xs = np.nonzero(m[y])[0]
            if len(xs) == 0:
                continue
            # trechos escondidos com vizinhos opacos dos dois lados ficam opacos no plate
            ini = xs[0]
            for x0, x1 in zip(xs, np.append(xs[1:], -1), strict=True):
                if x1 != x0 + 1:
                    if ini > 0 and x0 + 1 < w and a[y, ini - 1] >= 250 and a[y, x0 + 1] >= 250:
                        assert (a[y, ini:x0 + 1] >= 250).all(), (o.nome, y, ini, x0)
                    ini = x1


def test_so_pede_repintura_quando_muda_e_sem_tremer():
    els = _elementos()
    t, ultimo, menor, mudancas = 0.0, {}, math.inf, 0
    antes = {e.obj.nome: e.niveis for e in els}
    while t < 180.0:
        for e in els:
            mudou, prazo = e.tick(t, None)
            assert prazo > t
            assert mudou == (e.niveis != antes[e.obj.nome])
            antes[e.obj.nome] = e.niveis
            mudancas += mudou
            for pc, n in zip(e.obj.pecas, e.niveis, strict=True):
                k = (e.obj.nome, pc.nome)
                if k in ultimo and ultimo[k][1] != n:
                    if t > 1.0:
                        menor = min(menor, t - ultimo[k][0])
                    ultimo[k] = (t, n)
                ultimo.setdefault(k, (t, n))
            ant = 0
            for n in e.niveis:  # vizinhas a no máximo 1 célula
                assert abs(n - ant) <= 1
                ant = n
        t += 1 / 30  # o palco é chamado a 30 Hz por outros elementos
    assert menor >= 0.3  # nada de tremer na borda de um nível
    assert 0.5 * 180 < mudancas < 6 * 180  # vivo, mas calmo


def test_entre_passos_nao_ha_trabalho():
    e = _elementos()[0]
    mudou, prazo = e.tick(10.0, None)
    for t in np.linspace(10.0, prazo - 0.002, 20):
        assert e.tick(float(t), None) == (False, prazo)


def test_rajada_chega_e_passa():
    v = cv.Vento(random.Random(1), primeira=(3.0, 3.0))
    v._garantir(0.0)
    assert v.forca(1.0) == 1.0
    r = v.rajadas[0]
    assert v.forca(r.inicio + r.sobe + 0.1) > 1.6
    assert v.forca(r.fim + 0.01) == pytest.approx(1.0)
    v._garantir(200.0)
    gaps = [b.inicio - a.inicio for a, b in zip(v.rajadas, v.rajadas[1:], strict=False)]
    assert all(20.0 <= g <= 60.0 for g in gaps)


def test_rajada_mexe_mais():
    els = _elementos(rajada_em=5.0)
    r = els[0].vento
    r._garantir(0.0)
    raj = r.rajadas[0]
    calmo, forte = 0, 0
    for i in range(400):
        t = i * 0.05
        for e in els:
            e.tick(t, None)
        soma = sum(sum(e.niveis) for e in els)
        if t < raj.inicio:
            calmo = max(calmo, soma)
        elif t < raj.fim:
            forte = max(forte, soma)
    assert forte > calmo


def test_rects_dentro_do_palco_e_fora_dos_cards():
    from hud.wired.main_screen import BALAO, CARDS

    for e in _elementos():
        for r in e.rects():
            assert palco.PALCO.contains(r), e.obj.nome
            for c in list(CARDS.values()) + [BALAO]:
                assert not c.intersects(r), (e.obj.nome, c)


def test_movido_desenha_so_dentro_dos_rects():
    e = _elementos()[1]
    e.niveis = (1, 2, 2)
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(S, S)
    e.paint(p, 0.0, None)
    p.end()
    ys, xs = np.nonzero(_cru(img)[..., 3])
    assert len(ys) > 0
    r = e.rects()[0]
    assert xs.min() >= r.left() * S - 1 and xs.max() <= r.right() * S + 1
    assert ys.min() >= r.top() * S - 1 and ys.max() <= r.bottom() * S + 1


def test_outras_escalas_nao_quebram():
    for s in (1.0, 2.0):
        for o in cv.OBJETOS:
            r = cv.render(o, s, None)
            assert r is not None and r.passo >= 3


def test_sem_os_dados_o_vento_sai_quieto(tmp_path, monkeypatch):
    monkeypatch.setattr(cv, "VENTO_DIR", tmp_path)
    monkeypatch.setattr(cv, "_DADOS", {})
    assert cv.criar() == []

"""Céu vivo do palco (``hud/wired/cenario_ceu.py``): hora do dia na arte (noite = a arte, pixel a
pixel), pesos dos looks, e os elementos (halo, nuvens, janelas) só pedindo repintura quando algo muda,
dentro do palco e sem pintar fora dos seus retângulos."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime

import numpy as np
import pytest
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from hud.wired import cenario_ceu as cc
from hud.wired import palco
from hud.wired import sky as S

S2560 = 2560 / 1920


@pytest.fixture(scope="module", autouse=True)
def _app():
    app = QApplication.instance() or QApplication([])
    if cc.ativos() is None or not palco.camadas_ok():
        pytest.skip("sem as artes do palco ou as máscaras do céu")
    return app


def _arr(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    return np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width()].copy()


def _fundo():
    return palco._camada(str(palco.FUNDO_PATH))


def _frente():
    return palco._com_veu(str(palco.FRENTE_PATH))


HORAS = {"madrugada": (5, 30), "amanhecer": (6, 15), "dia": (13, 0), "por_do_sol": (18, 15), "noite": (22, 0)}


def _sky(nome: str):
    h, m = HORAS[nome]
    return S.sky_at(datetime(2026, 11, 10, h, m))


# ---------------------------------------------------------------- hora do dia


def test_noite_e_a_arte_pixel_a_pixel():
    for nome, pm in (("fundo", _fundo()), ("frente", _frente())):
        out = cc.graduar(nome, pm, S.NIGHT)
        assert np.array_equal(_arr(out.toImage()), _arr(pm.toImage()))
    # 0h–5h e 19h15–24h são NIGHT
    assert cc.e_noite(S.sky_at(datetime(2026, 11, 10, 3, 0)))
    assert cc.e_noite(S.sky_at(datetime(2026, 11, 10, 22, 0)))
    assert cc.graduar("fundo", _fundo(), None) is _fundo()


def test_graduar_e_deterministica():
    for nome in ("madrugada", "dia", "por_do_sol"):
        sk = _sky(nome)
        a = _arr(cc.graduar("fundo", _fundo(), sk).toImage())
        cc._graduado.cache_clear()
        b = _arr(cc.graduar("fundo", _fundo(), sk).toImage())
        assert np.array_equal(a, b)
        fa = _arr(cc.graduar("frente", _frente(), sk).toImage())
        fb = _arr(cc.graduar("frente", _frente(), sk).toImage())
        assert np.array_equal(fa, fb)


def test_dia_clareia_o_ceu_tira_a_lua_e_apaga_janelas():
    at = cc.ativos()
    noite = _arr(_fundo().toImage()).astype(float)[..., :3]
    dia = _arr(cc.graduar("fundo", _fundo(), S.DAY).toImage()).astype(float)[..., :3]
    ceu = at.ceu > 0.99
    assert dia[ceu].mean() > noite[ceu].mean() + 25  # céu mais claro
    assert dia[ceu][:, 0].mean() > dia[ceu][:, 2].mean()  # e azulado (memória BGRA: 0 = azul)
    # a lua vira céu: o disco fica perto do céu em volta (não mais o branco da lua)
    lua = at.meta["lua"]
    cx = int((lua["cx"] * at.cel - palco.CROP_SRC[0]) * palco.STORE_SCALE)
    cy = int((lua["cy"] * at.cel - palco.CROP_SRC[1]) * palco.STORE_SCALE)
    assert noite[cy - 10:cy + 10, cx - 10:cx + 10].mean() - dia[cy - 10:cy + 10, cx - 10:cx + 10].mean() > 20
    # janelas: de dia a maioria apaga (mais escura que a mesma janela acesa, na mesma hora)
    apagadas = [k for k, j in enumerate(at.meta["janelas"])
                if not cc._acesa_base(j["ordem"], len(at.meta["janelas"]), cc.fracao_acesa(S.DAY))]
    assert len(apagadas) > 0.8 * len(at.meta["janelas"])
    px = at.jan_px[np.isin(at.jan_id, apagadas) & (at.jan_peso > 0.99)]
    acesas = cc._com_janelas(S.DAY, "acesas").astype(float).reshape(-1, 3)[px].mean(1)
    lum_dia = dia[..., ::-1].reshape(-1, 3)[px].mean(1)
    assert (lum_dia < acesas - 5).mean() > 0.7


def test_frente_mais_clara_de_dia_e_o_vazio_continua_vazio():
    fr = _arr(_frente().toImage()).astype(int)
    dia = _arr(cc.graduar("frente", _frente(), S.DAY).toImage()).astype(int)
    assert np.array_equal(fr[..., 3], dia[..., 3])
    opaco = fr[..., 3] == 255
    assert dia[opaco][:, :3].mean() > fr[opaco][:, :3].mean() + 5
    azul = _arr(cc.graduar("frente", _frente(), _sky("madrugada")).toImage()).astype(int)
    # mais fria: o azul (BGRA: canal 0) sobe em relação ao vermelho (canal 2)
    assert (azul[opaco][:, 0] - azul[opaco][:, 2]).mean() > (fr[opaco][:, 0] - fr[opaco][:, 2]).mean()


def test_pesos_somam_um_e_andam_devagar():
    ant = None
    for minuto in range(0, 24 * 60, 5):
        w = cc.pesos(S.sky_at(datetime(2026, 11, 10, minuto // 60, minuto % 60)))
        assert sum(w.values()) == pytest.approx(1.0)
        if ant is not None:
            chaves = set(w) | set(ant)
            assert max(abs(w.get(k, 0) - ant.get(k, 0)) for k in chaves) < 0.2
        ant = w
    assert cc.pesos(S.DAY) == {"dia": pytest.approx(1.0)}
    assert cc.pesos(_sky("madrugada"))["azul"] > 0.4
    assert cc.pesos(_sky("por_do_sol")).get("entardecer", 0) > 0.9


# ---------------------------------------------------------------- elementos


def _simula(els, sky, ate: float, de: float = 0.0):
    """Roda os ``tick`` como o palco: cada um no seu prazo; devolve [(t, elemento, rects)] das mudanças."""
    out, t = [], de
    prazos = {id(e): de for e in els}
    while t < ate:
        for e in els:
            if t >= prazos[id(e)]:
                m, p = e.tick(t, sky)
                prazos[id(e)] = p
                if m:
                    out.append((t, e, list(e.rects())))
        t = max(t + 0.001, min(prazos.values()))
    return out


def test_so_pede_repintura_quando_algo_muda():
    for sky in (S.NIGHT, S.DAY):
        els = cc.criar()
        assert els
        mudancas = _simula(els, sky, 600.0)
        # repinta pouco: menos de 3 por segundo no total
        assert 0 < len(mudancas) < 600 * 3
        # entre prazos nada muda: chamar de novo no mesmo instante ou antes do prazo não pede nada
        for e in els:
            m, p = e.tick(700.0, sky)
            assert e.tick(700.0, sky)[0] is False
            if p > 700.01:
                assert e.tick((700.0 + p) / 2, sky)[0] is False


def test_halo_de_dia_nao_pinta_nem_muda():
    halo = next(e for e in cc.criar() if isinstance(e, cc.Halo))
    assert _simula([halo], S.DAY, 300.0) == []
    img = QImage(QSize(2560, 1440), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.scale(S2560, S2560)
    for t in (0.0, 15.0, 30.0):
        halo.paint(p, t, S.DAY)
    p.end()
    assert _arr(img)[..., 3].max() == 0


def test_variante_igual_a_camada_do_palco():
    """A variante das janelas no dispositivo sai pelos mesmos passos da camada do cache."""
    for sky in (S.NIGHT, S.DAY):
        base = cc.graduar("fundo", _fundo(), sky)
        mine = cc.camada_no_dispositivo(base, S2560)
        dele = palco._no_dispositivo(S2560, sky, "fundo")
        assert np.array_equal(_arr(mine.toImage()), _arr(dele.toImage()))


def test_rects_dentro_do_palco_e_longe_do_balao():
    els = cc.criar()
    for sky in (S.NIGHT, S.DAY):
        for _, e, rects in _simula(els, sky, 400.0):
            for r in rects:
                assert palco.PALCO.contains(r), (e, r)
                assert not r.intersects(palco.BALAO), (e, r)


def test_nada_pintado_fora_dos_rects():
    from hud.wired.main_screen import dev_rect

    els = cc.criar()
    for sky in (S.NIGHT, _sky("amanhecer")):
        img = QImage(QSize(2560, 1440), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        dentro = np.zeros((1440, 2560), bool)
        p = QPainter(img)
        p.scale(S2560, S2560)
        for t, e, rects in _simula(els, sky, 240.0):
            for r in rects:
                d = dev_rect(r, S2560)
                dentro[max(0, d.top()):d.bottom() + 1, max(0, d.left()):d.right() + 1] = True
            e.paint(p, t, sky)
        for e in els:  # e o estado final de todos
            for r in e.rects():
                d = dev_rect(r, S2560)
                dentro[max(0, d.top()):d.bottom() + 1, max(0, d.left()):d.right() + 1] = True
            e.paint(p, 240.0, sky)
        p.end()
        pintado = _arr(img)[..., 3] > 0
        assert pintado.any()
        assert not (pintado & ~dentro).any()


def test_janelas_fade_em_degraus_e_fracao_da_hora():
    cid = cc._Cidade()
    n = len(cid.jan)
    assert n > 50
    cid.tick(0.0, S.DAY)
    alvo = round(cc.fracao_acesa(S.DAY) * n)
    # começa como o cache (a ordem fixa de todas as janelas da arte): perto da fração da hora
    assert abs(sum(cid.alvo) - alvo) <= max(3, n // 20)
    antes = list(cid.nivel)
    t = 0.0
    for _ in range(4000):
        t = max(t + 0.001, cid.prazo)
        cid.tick(t, S.DAY)
        for a, b in zip(antes, cid.nivel, strict=True):
            assert abs(a - b) <= 1  # nunca pula de apagada para acesa: 0 → 1 → 2 → 3
        antes = list(cid.nivel)
    assert abs(sum(cid.alvo) - alvo) <= 1  # a troca mantém a fração
    # a hora muda: a fração vai até o alvo novo, uma janela por troca
    for _ in range(3000):
        t = max(t + 0.001, cid.prazo)
        cid.tick(t, S.NIGHT)
    assert sum(cid.alvo) >= n - cc.JANELA_NOITE_APAGADAS - 1


def test_janelas_no_comeco_saem_iguais_ao_cache():
    """O estado inicial das janelas é o do cache: pintar por cima não muda nenhum pixel."""
    from hud.wired.main_screen import MainScreen

    now = datetime(2026, 11, 10, 13, 0)
    imgs = []
    for els in ([e for e in cc.criar() if isinstance(e, cc.Janelas)], []):
        sc = MainScreen()
        sc.palco.elementos = els
        sc.set_time(now)
        sc.scene_tick(0.0, QSize(2560, 1440))
        img = QImage(QSize(2560, 1440), QImage.Format.Format_RGB32)
        p = QPainter(img)
        from hud.tools.nova_ui_pixel_check import snapshot_do_mockup  # noqa: PLC0415

        sc.paint(p, QSize(2560, 1440), snapshot_do_mockup(), now, mono=0.0)
        p.end()
        imgs.append(_arr(img))
    assert np.array_equal(imgs[0], imgs[1])


def test_cor_pelo_veu_do_fundo():
    c = cc._cor((255, 255, 255), 0.5)
    v = palco.veu_fundo(QColor(255, 255, 255))
    assert (c.red(), c.green(), c.blue()) == (v.red(), v.green(), v.blue())
    assert c.alphaF() == pytest.approx(0.5, abs=0.01)


def test_celulas_da_arte_na_grade_do_monitor():
    # 480 células na largura: 4 px em 1920, 5,33 em 2560, 8 em 4K; a grade começa na borda da tela
    assert cc.cel_x(480) == pytest.approx(1920.0)
    assert cc.cel_x(3) * S2560 == pytest.approx(16.0)
    r = cc.cel_rect(10, 20, 12, 21)
    assert isinstance(r, QRectF) and r.width() * 2 == pytest.approx(16.0)

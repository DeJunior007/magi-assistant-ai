"""O teletransporte por areia de glitch (``wired.glitch_areia``, 2026-12-04) e o uso no ator: só em Night City
(o tema ``night-city`` no cenário da tela) e só com a roupa do Cyberpunk ativa (regra do Pedro de 2026-12-05:
os itens de um jogo só valem com ele ativo; nunca na roupa padrão nem na de outro jogo).

Desenho sintético, a folha do repo e temas de mentira num ``tmp_path``; nada de arte de jogo.
"""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_magia as mg
from wired import condessa_ator as ca
from wired import geometria as geo_mod
from wired import glitch_areia as ga

SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA", "MAGI_NO_TELEPORTE"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


def _boneco(cor: str, w: int = 40, h: int = 80) -> QImage:
    im = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    im.fill(0)
    p = QPainter(im)
    p.fillRect(8, 6, w - 16, h - 10, QColor(cor))
    p.end()
    return im


def _np(q: ga.Quadro, w: int, h: int) -> np.ndarray:
    """O quadro colado num canvas do tamanho inteiro do teletransporte (px do canvas)."""
    out = np.zeros((h, w, 4), np.uint8)
    if not q.imagem.isNull():
        a = mg._np(q.imagem)
        out[q.y:q.y + a.shape[0], q.x:q.x + a.shape[1]] = a
    return out


# ---------------------------------------------------------------- o teletransporte sozinho


def _tp(t0: float = 5.0) -> ga.Teleporte:
    return ga.Teleporte(_boneco("#c03070"), (100, 300), _boneco("#30c070"), (400, 120), t0, semente=3)


def test_linha_do_tempo_e_todo_pixel_chega():
    tp = _tp()
    assert 1.6 < tp.duracao < 2.6 and not tp.acabou(5.0 + tp.duracao - 0.01) and tp.acabou(5.0 + tp.duracao)
    op = mg._np(_boneco("#30c070"))[..., 3] > 0
    assert np.isfinite(tp._quando_chega[op]).all()        # nenhum buraco: todo pixel de cá recebe grão
    assert (tp._quando_chega[op] <= tp.chegou).all()
    assert tp.prazo(5.0) == pytest.approx(5.0 + ga.QUADROS_S)


def test_comeca_la_termina_cá_e_repinta_igual():
    tp = _tp()
    ox, oy = tp.x, tp.y
    w, h = tp.w, tp.h

    def quadro(t):
        q = tp.quadro(5.0 + t)
        return _np(ga.Quadro(q.imagem, q.x - ox, q.y - oy, q.caixa), w, h)

    a0 = quadro(0.0)
    ax, ay = tp._a
    assert a0[ay:ay + 80, ax - 20:ax + 60, 3].sum() > 0 and a0[:, 300:, 3].sum() == 0   # só lá, glitchando
    meio = quadro(1.0)
    assert (meio == quadro(1.0)).all()                                                  # determinístico
    fim = quadro(tp.duracao + 0.05)
    bx, by = tp._b
    alvo = mg._np(_boneco("#30c070"))
    assert (fim[by:by + 80, bx:bx + 40] == alvo).all()                                 # cá, inteira e limpa
    fora = fim.copy()
    fora[by:by + 80, bx:bx + 40] = 0
    assert fora[..., 3].sum() == 0                                                      # e nada mais


def test_os_graos_voam_num_fio_dentro_do_canvas():
    tp = _tp()
    vistos = 0
    for i in range(0, 80):
        t = i / 30
        voando = (tp._solta <= t) & (tp._assenta > t)
        if not voando.any():
            continue
        pos = tp._posicoes(t, voando)
        vistos = max(vistos, int(voando.sum()))
        assert (pos[:, 0] >= -1).all() and (pos[:, 0] <= tp.w).all()
        assert (pos[:, 1] >= -1).all() and (pos[:, 1] <= tp.h).all()
    assert vistos > tp.n // 3                                 # um fio cheio, não uns pontos soltos


# ---------------------------------------------------------------- no ator


def _troca_rb(im: QImage) -> QImage:
    return im.rgbSwapped().convertToFormat(im.format())


NC = ("night-city", "base")


def _ator(roupa: bool = True, ponto: str = "casa", temas: tuple[str, ...] = NC) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = QHD, (0.0, 0.0)
    a._x, a._piso = SANT.pontos[ponto]
    a.cenario_temas = lambda: temas
    if roupa:
        a.definir_acessorio("cyberpunk")
        a.definir_visual(_troca_rb)
    return a


def _pintar(a: ca.CondessaAtor, mono: float) -> np.ndarray:
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(QHD, QHD)
    a.paint(p, mono)
    p.end()
    return mg._np(img)


def test_em_night_city_muda_de_piso_por_teletransporte_sem_escada():
    a = _ator(roupa=True)
    assert a.ir("varanda") and a.teleportando
    assert a.ocupado and a.andando and a.lugar is None
    mono, viu_escada = 0.0, False
    while a.teleportando and mono < 5:
        a.tick(mono)
        viu_escada |= a.na_escada
        if a.teleportando:
            tela = _pintar(a, mono)
            ys, xs = np.nonzero(tela[..., 3])
            r = a.rects()[-1]                                  # a caixa suja cobre o que foi pintado
            if len(xs):
                assert r.left() * QHD <= xs.min() + 0.5 and xs.max() + 1 <= r.right() * QHD + 0.5
                assert r.top() * QHD <= ys.min() + 0.5 and ys.max() + 1 <= r.bottom() * QHD + 0.5
        mono += 1 / 30
    assert not viu_escada and not a.teleportando
    assert a.lugar == "varanda" and a.posicao == SANT.pontos["varanda"] and not a.ocupado


def test_fora_de_night_city_ela_anda_mesmo_com_a_roupa():
    for temas in [("base",), ("outro", "base")]:
        a = _ator(roupa=True, temas=temas)
        assert a.ir("varanda") and not a.teleportando and a._plano
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)   # sem tela (sem tema): anda
    a._x, a._piso = SANT.pontos["casa"]
    a.definir_acessorio("cyberpunk")
    assert a.ir("varanda") and not a.teleportando and a._plano


def test_em_night_city_sem_a_roupa_do_cyberpunk_ela_anda():
    a = _ator(roupa=False)                                    # roupa padrão
    assert a.ir("varanda") and not a.teleportando and a._plano
    b = _ator(roupa=False)                                    # a roupa de outro jogo
    b.definir_acessorio("pokemon")
    b.definir_visual(_troca_rb)
    assert b.ir("varanda") and not b.teleportando and b._plano
    c = _ator(roupa=False)                                    # o acessório sem o visual ainda: anda
    c.definir_acessorio("cyberpunk")
    assert c.ir("varanda") and not c.teleportando


def test_tema_que_herda_de_night_city_tambem_vale():
    a = _ator(roupa=True, temas=("nc-chuva", "night-city", "base"))
    assert a.ir("varanda") and a.teleportando


def test_tema_que_falha_ela_anda():
    a = _ator()

    def quebra():
        raise OSError("disco")

    a.cenario_temas = quebra
    assert a.ir("varanda") and not a.teleportando and a._plano


def test_desligado_ela_anda():
    a = _ator()
    import os
    os.environ["MAGI_NO_TELEPORTE"] = "1"
    try:
        assert a.ir("varanda") and not a.teleportando
    finally:
        del os.environ["MAGI_NO_TELEPORTE"]


def test_no_mesmo_piso_nunca_e_areia_a_longa_vai_na_rajada():
    """(Sandevistan, 2026-12-06) a areia fica só na troca de piso; a ida longa do mesmo piso é a rajada."""
    a = _ator(ponto="casa")
    assert a.ir("braseiro") and not a.teleportando           # 142 px na base: anda
    b = _ator(ponto="parapeito")
    assert b.ir("terminal") and not b.teleportando and b.sandevistan   # 517 px na base: a rajada
    assert abs(SANT.pontos["terminal"][0] - SANT.pontos["parapeito"][0]) >= ca.TELEPORTE_LONGE


def test_sem_glitch_curto_no_meio_do_teletransporte():
    a = _ator()
    a.tick(0.0)
    a._pulso.proximo = 0.5
    assert a.ir("varanda")
    for i in range(30):
        a.tick(i / 30)
    assert not a._pulso.ativo(0.9)


# ---------------------------------------------------------------- a tela diz onde ela está


def _temas(raiz, monkeypatch):
    for nome, herda in [("night-city", "base"), ("nc-chuva", "night-city"), ("outro", "base")]:
        (raiz / "temas" / nome).mkdir(parents=True)
        (raiz / "temas" / nome / "tema.toml").write_text(f'nome = "{nome}"\nherda = "{herda}"\n')
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(raiz))


def test_a_tela_da_o_tema_do_cenario_e_a_cadeia(tmp_path, monkeypatch):
    from wired import santuario_pecas as pc
    from wired import tela_santuario as ts

    _temas(tmp_path, monkeypatch)
    t = ts.TelaSantuario()
    assert t.cenario_temas() == ("base",)
    t._cfg_temas = pc.ConfigPecas(cenario="night-city")
    assert t.cenario_temas() == ("night-city", "base")
    t._cfg_temas = pc.ConfigPecas(tema="nc-chuva")
    assert t.cenario_temas() == ("nc-chuva", "night-city", "base")
    t._cfg_temas = pc.ConfigPecas(fundo="night-city", graficos="night-city")   # só o céu e as molduras
    assert "night-city" not in t.cenario_temas()
    t._cfg_temas = pc.ConfigPecas(cenario="sumiu")   # sem a pasta: a base
    assert t.cenario_temas() == ("base",)


def test_no_hud_ela_pergunta_a_tela(tmp_path, monkeypatch):
    from wired import geometria
    from wired import santuario_pecas as pc
    from wired.integration import WiredUI

    _temas(tmp_path, monkeypatch)
    monkeypatch.delenv("MAGI_SANTUARIO_TEMA", raising=False)
    ui = WiredUI(tela="santuario", condessa=ca.CondessaAtor(relogio=lambda: 0.0, diretor=False,
                                                              geo=geometria.SANTUARIO))
    a = ui.condessa
    a._escala, a._origem = QHD, (0.0, 0.0)
    a._x, a._piso = SANT.pontos["casa"]
    assert a.cenario_temas == ui.main.cenario_temas
    ui.main._cfg_temas = pc.ConfigPecas()
    assert not a.em_night_city()
    ui.main._cfg_temas = pc.ConfigPecas(cenario="night-city")
    assert a.em_night_city() and a.ir("varanda") and not a.teleportando   # sem a roupa do Cyberpunk: anda
    b = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geometria.SANTUARIO)
    b._escala, b._origem = QHD, (0.0, 0.0)
    b._x, b._piso = SANT.pontos["casa"]
    b.cenario_temas = ui.main.cenario_temas
    b.definir_acessorio("cyberpunk")
    b.definir_visual(_troca_rb)
    assert b.ir("varanda") and b.teleportando                          # com ela: teletransporte

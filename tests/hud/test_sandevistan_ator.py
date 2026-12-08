"""O Sandevistan F2a no ator (``condessa_ator``, 2026-12-06 noite): só com a roupa do Cyberpunk e fora do modo
quieto; a rajada nas idas longas do mesmo piso em Night City e o sorteio nas outras; 3× mais rápido; as cópias
pelo caminho (uma a cada 7 px) somem no fim; a caixa suja cobre o rastro. A folha do repo e temas de mentira;
nada de arte de jogo.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtGui import QImage, QPainter
from wired import acessorio_magia as mg
from wired import condessa_ator as ca
from wired import geometria as geo_mod
from wired import sandevistan as sv
from wired.integration import WiredUI

SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920
NC = ("night-city", "base")


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA", "MAGI_NO_TELEPORTE",
              "MAGI_NO_SANDEVISTAN"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


def _troca_rb(im: QImage) -> QImage:
    return im.rgbSwapped().convertToFormat(im.format())


def _ator(roupa="cyberpunk", ponto="parapeito", temas=NC, sorte: float | None = None) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = QHD, (0.0, 0.0)
    a._x, a._piso = SANT.pontos[ponto]
    a.cenario_temas = lambda: temas
    if roupa:
        a.definir_acessorio(roupa)
        a.definir_visual(_troca_rb)
    if sorte is not None:
        a._sv_rng = SimpleNamespace(random=lambda: sorte)
    return a


def _pintar(a: ca.CondessaAtor, mono: float) -> np.ndarray:
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(QHD, QHD)
    a.paint(p, mono)
    p.end()
    return mg._np(img)


def _ate_o_rastro(a: ca.CondessaAtor) -> float:
    """Anda o relógio até haver cópias (o idle corre até o quadro de entrada antes do começar)."""
    mono = 0.0
    while mono < 5 and (a._sv is None or not a._sv.copias):
        a.tick(mono)
        mono += 1 / 60
    assert a._sv is not None and a._sv.copias
    return mono


def _ida(a: ca.CondessaAtor, ponto: str, pintar_a_cada: int = 0, limite: float = 30.0) -> dict:
    """Anda até ``ponto`` a 60 Hz e mais 3 s (o rastro some); o que se viu pelo caminho."""
    assert a.ir(ponto)
    mono, n, viu = 0.0, 0, {"max_copias": 0, "chegou": None, "xs": [], "fora_da_caixa": 0}
    while mono < limite:
        a.tick(mono)
        r = a._sv
        if r is not None:
            viu["max_copias"] = max(viu["max_copias"], len(r.copias))
            viu["xs"] = [c.x for c in r.copias]
        if viu["chegou"] is None and not a.andando:
            viu["chegou"] = mono
        if pintar_a_cada and n % pintar_a_cada == 0 and r is not None:
            tela = _pintar(a, mono)
            ys, xs = np.nonzero(tela[..., 3])
            cx = a.rects()[-1]
            if len(xs) and not (cx.left() * QHD <= xs.min() + 0.5 and xs.max() + 1 <= cx.right() * QHD + 0.5):
                viu["fora_da_caixa"] += 1
        if viu["chegou"] is not None and mono > viu["chegou"] + 3:
            break
        mono += 1 / 60
        n += 1
    return viu


def test_rajada_na_ida_longa_do_mesmo_piso_em_night_city():
    a = _ator()
    assert abs(SANT.pontos["terminal"][0] - SANT.pontos["parapeito"][0]) >= ca.TELEPORTE_LONGE
    assert a.ir("terminal") and a.sandevistan and not a.teleportando
    assert a.player.ritmo["andar"] == sv.ESTILO.acelera == 3.0
    a2 = _ator()
    viu = _ida(a2, "terminal", pintar_a_cada=6)
    assert a2.lugar == "terminal" and not a2.sandevistan and a2.player.ritmo == {}
    assert viu["max_copias"] == sv.ESTILO.vida  # 20 cópias pelo caminho
    assert viu["fora_da_caixa"] == 0  # a caixa suja cobre o rastro
    assert a2._sv is None  # sumiu depois de chegar
    # as cópias ficam a ~7 px (do sprite) uma da outra
    k = a2.escala_inteira(QHD)
    passos = [abs(b - c) * QHD / k for b, c in zip(viu["xs"], viu["xs"][1:], strict=False)]
    assert passos and np.median(passos) == pytest.approx(7, abs=1.5)


def test_tres_vezes_mais_rapido():
    com = _ida(_ator(), "terminal")["chegou"]
    sem = _ida(_ator(roupa=None), "terminal")["chegou"]
    assert com < 0.55 * sem


@pytest.mark.parametrize("roupa", [None, "pokemon"])
def test_so_com_a_roupa_do_cyberpunk(roupa):
    a = _ator(roupa=roupa, sorte=0.0)
    assert a.ir("terminal") and not a.sandevistan and a.player.ritmo == {}
    b = _ator(roupa=None, sorte=0.0)
    b.definir_acessorio("cyberpunk")  # o acessório sem o visual ainda: nada
    assert b.ir("terminal") and not b.sandevistan


def test_quieto_sem_graficos_animados():
    a = _ator(sorte=0.0)
    a.quieto = lambda: True
    assert a.ir("terminal") and not a.sandevistan
    b = _ator()
    assert b.ir("terminal") and b.sandevistan
    t = _ate_o_rastro(b)  # já com rastro...
    b.quieto = lambda: True  # ...desligou os gráficos animados: some já, passo normal
    b.tick(t + 1 / 60)
    assert b._sv is None and not b.sandevistan and b.player.ritmo == {}
    c = _ator()

    def quebra():
        raise OSError("config")

    c.quieto = quebra  # na dúvida, quieta
    assert c.ir("terminal") and not c.sandevistan


def test_desligado_pelo_ambiente(monkeypatch):
    monkeypatch.setenv("MAGI_NO_SANDEVISTAN", "1")
    a = _ator(sorte=0.0)
    assert a.ir("terminal") and not a.sandevistan and not a.teleportando


def test_sorteio_fora_de_night_city_e_nas_curtas():
    a = _ator(temas=("base",), sorte=0.0)
    assert a.ir("terminal") and a.sandevistan  # saiu no sorteio
    b = _ator(temas=("base",), sorte=0.99)
    assert b.ir("terminal") and not b.sandevistan  # não saiu
    c = _ator(ponto="casa", sorte=0.0)  # curta em Night City: sorteio, não rajada
    assert c.ir("braseiro") and c.sandevistan
    d = _ator(ponto="casa", sorte=0.99)
    assert d.ir("braseiro") and not d.sandevistan


def test_troca_de_piso_nunca():
    a = _ator(ponto="casa", temas=("base",), sorte=0.0)  # fora de Night City: anda pela escada
    assert a.ir("varanda") and not a.teleportando and not a.sandevistan
    b = _ator(ponto="casa", sorte=0.0)  # em Night City: a areia
    assert b.ir("varanda") and b.teleportando and not b.sandevistan


def test_clarao_na_partida():
    a = _ator()
    assert a.ir("terminal")
    mono, fases = 0.0, set()
    while mono < 3 and a.andando:
        a.tick(mono)
        if a._sv is not None:
            f = a._sv.tcham(mono * 1000.0)
            fases.add(f)
            if f == 1:  # ela inteira branca por cima
                tela = _pintar(a, mono)
                assert ((tela[..., :3] == 255).all(-1) & (tela[..., 3] == 255)).sum() > 1000
        mono += 1 / 120
    assert {1, 2, 3} <= fases


def test_troca_de_cenario_corta_o_rastro():
    a = _ator()
    assert a.ir("terminal")
    _ate_o_rastro(a)
    a._sv_cortar()
    assert a._sv is None and not a.sandevistan and a.player.ritmo == {}


def test_player_ritmo_divide_a_duracao():
    a = _ator(roupa=None)
    p = a.player
    p.tocar("andar", 0.0)
    d1 = p.proximo_ms()
    p.ritmo = {"andar": 3.0}
    assert p.proximo_ms() == pytest.approx(d1 / 3)


def test_wiredui_quieta():
    def ui_de(animado):
        return SimpleNamespace(main=SimpleNamespace(player=SimpleNamespace(animado=animado)),
                               jogo_aberto=lambda: False)

    ui = ui_de(True)
    assert not WiredUI._condessa_quieta(ui)
    ui.jogo_aberto = lambda: True  # com jogo aberto o Sandevistan vale (Pedro, 2026-12-06)
    assert not WiredUI._condessa_quieta(ui)
    ui = ui_de(False)  # ``graficos_animados = false``: desligado
    assert WiredUI._condessa_quieta(ui)
    ui = SimpleNamespace(main=SimpleNamespace(), jogo_aberto=lambda: True)  # a tela antiga: nunca quieta
    assert not WiredUI._condessa_quieta(ui)

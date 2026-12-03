"""UNIT SPEC, PILOTS e NETWORK no padrão dos gráficos: as chaves novas e as linhas da grade."""

from __future__ import annotations

from datetime import datetime

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QPainter
from wired import main_screen as ms
from wired import santuario
from wired import santuario_layout as L
from wired import santuario_textos as ST
from wired import tela_santuario as ts
from wired.integration import build_snapshot

AGORA = datetime(2026, 1, 5, 12, 0, 0)


def v(chave, snap, **dados):
    return ST.valor(chave, snap, dados, AGORA)


def test_rede_total_pico_e_velocidade():
    s = ms.Snapshot(net_down=1400, net_up=None, net_total=(12_340_000_000, 980_000_000),
                    net_series=[1.0, 2000.0], net_series_up=[5000.0])
    assert v("net_down", s) == ("1.4 KB/s", None)
    assert v("net_up", s) == (ST.NA, L.NA_COR)
    assert v("net_total", s)[0] == "↓ 12.3 GB ↑ 980 MB"
    assert v("pico_rede", s)[0] == "PICO 5.0 KB/s"
    assert v("net_total", ms.Snapshot()) == (ST.NA, L.NA_COR)
    assert v("pico_rede", ms.Snapshot())[0] == ""


@pytest.mark.parametrize("b,txt", [(0, "0 B"), (999_600, "1 MB"), (99.96e9, "100 GB"), (1e9, "1.0 GB"),
                                   (999.6e9, "1.0 TB"), (9e18, "999 TB")])
def test_total(b, txt):
    assert ST.total(b) == txt


def test_steam():
    assert v("steam", ms.Snapshot()) == (ST.NA, L.NA_COR)
    assert v("steam", ms.Snapshot(steam="fechada")) == ("FECHADA ○", "mu")
    assert v("steam", ms.Snapshot(steam="online"), steam_troca=("offline", .5, False))[0] == "OFFL"
    assert v("steam", ms.Snapshot(steam="online"), steam_troca=("online", 1.0, True)) == ("ONLINE ◆", "ti")


def test_curto():
    assert ST.curto("CPU", "INTEL CORE I9-X · 6C/12T") == "I9-X · 6C/12T"
    assert ST.curto("GPU", "AMD Radeon RX 1 · 8 GB") == "RX 1 · 8 GB"
    assert ST.curto("GPU", "AMD") == "AMD"
    assert ST.curto("M/B", "MARCA X1 PRO") == "X1 PRO" and ST.curto("M/B", "MARCA") == "MARCA"
    assert ST.curto("OS", "AMD OS") == "AMD OS"


def test_bateria():
    s = ms.Snapshot(pilots=[ms.Pilot("A", "20", "BT"), ms.Pilot("B", None, "USB", True)])
    assert ST.fracao("piloto.0.barra", s) == pytest.approx(.2)
    assert ST.cor_barra("piloto.0.barra", s) == "alerta"
    assert ST.fracao("piloto.1.barra", s) is None and ST.cor_barra("piloto.1.barra", s) is None
    assert v("piloto.0.conn", s)[0] == "BT"
    assert v("piloto.0.nome", ms.Snapshot())[0] == "VAZIO" and v("piloto.0.bateria", ms.Snapshot())[0] == ""
    assert ST.fracao("piloto.0.barra", ms.Snapshot()) is None


def test_snapshot_leva_o_upload_e_o_total():
    class Net:
        down, up, down_series, up_series, total = 1.0, 2.0, [1.0], [2.0], (3, 4)

    s = build_snapshot({}, net=Net())
    assert (s.net_series, s.net_series_up, s.net_total) == ([1.0], [2.0], (3, 4))


@pytest.mark.parametrize("larg,folga", [(1920, 1), (2560, 0), (3840, 1)])
def test_unit_spec_nas_linhas_do_load_history(larg, folga):
    img = QImage(larg, larg * 9 // 16, QImage.Format.Format_RGB32)
    p = QPainter(img)
    regs = ST.desenhar(p, larg / 1920, ST.dados_exemplo(), {"historico", "spec"})
    p.end()
    g = next(r.rect for r in regs if r.caixa == "historico" and r.tipo == "grafico")
    dele = [g.y() + round(i * (g.height() - 2) / 4) for i in range(5)]
    linhas = [r.rect for r in regs if r.tipo == "linha"]
    assert len(linhas) == 6 and len({(r.left(), r.right()) for r in linhas}) == 1  # de ponta a ponta
    assert all(abs(a - r.y()) <= folga for a, r in zip(dele, linhas, strict=False))
    minis = [r.rect for r in regs if r.caixa == "spec" and r.tipo == "grafico"]
    assert len(minis) == 3
    for m, de, ate in zip(minis, linhas, linhas[1:], strict=False):  # cada um no vão da linha dele
        assert de.bottom() < m.top() and m.bottom() < ate.top() and m.right() <= de.right()
    assert all(r.px >= L.px_fonte(2, larg) for r in regs if r.tipo == "texto")


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
def test_tela_troca_o_estado_da_steam_so_no_pedaco_dele():
    t, tam = ts.TelaSantuario(), QSize(2560, 1440)
    img = QImage(tam, QImage.Format.Format_RGB32)

    def pintar(sn, mono, r=None):
        p = QPainter(img)
        t.paint(p, tam, sn, AGORA, mono, r)
        p.end()

    pintar(ms.Snapshot(steam="online"), 0.0)
    alvo = ts.dev_rect(ts.STEAM_RECT, 2560 / 1920)
    assert alvo not in t.scene_tick(0.1, tam)[0]
    sn = ms.Snapshot(steam="offline")
    pintar(sn, 1.0, alvo)
    assert alvo in t.scene_tick(1.1, tam)[0]
    assert t.dados(sn, AGORA)["steam_troca"][0] == "online"
    mono = 1.1
    while mono < 3:
        mono += .05
        for r in t.scene_tick(mono, tam)[0]:
            pintar(sn, mono, r)
    assert t.dados(sn, AGORA)["steam_troca"] == ("offline", 1.0, False)
    assert alvo not in t.scene_tick(4.0, tam)[0]

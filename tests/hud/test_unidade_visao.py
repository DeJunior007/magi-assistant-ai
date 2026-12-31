"""O painel do MELCHIOR, BALTHASAR e CASPER no desenho da visão geral da academia (``unidade_visao``)."""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QImage, QPainter
from wired import tela_santuario as TS
from wired import unidade_visao as U
from wired.main_screen import Snapshot, W, dev_rect

from .test_companhia_hud import hud  # noqa: F401

CHEIO = [("UM NOME DE PROGRAMA COMPRIDO DEMAIS PARA A COLUNA", 100.0 - i, "VRAM 16384 MB") for i in range(8)]
SNAP = Snapshot(cpu=100.0, cpu_temp=100.0, cpu_mhz=4400.0, gpu=100.0, gpu_temp=100.0, gpu_w=300.0, ram=100.0,
                ram_txt="31.9/32G", vram=100.0, vram_txt="15.9/16G", swap_used_gb=31.9, swap_total_gb=32.0,
                cpu_label="Um processador com um nome comprido demais para o título do painel inteiro",
                history={k: [None] * 10 + [100.0] * 110 for k in ("cpu", "gpu", "ram")},
                history_axis=[(0.0, "13:52"), (1.0, "14:52")])


def _lista(rows) -> U.Lista:
    x = U.Lista()
    x.ler(rows)
    return x


def test_a_ordem_nao_treme_e_muda_quando_passa_de_verdade():
    x = _lista([("A", 10.0, ""), ("B", 9.5, "")])
    for _ in range(5):
        x.ler([("B", 10.2, ""), ("A", 9.8, "")])
    assert [u.nome for u in x.linhas] == ["A", "B"]  # empatados: ninguém pula
    for _ in range(5):
        x.ler([("B", 30.0, ""), ("A", 9.8, "")])
    assert [u.nome for u in x.linhas] == ["B", "A"]


def test_o_numero_anda_suave_e_quem_sai_some():
    x = _lista([("A", 10.0, ""), ("B", 5.0, "")])
    x.ler([("A", 20.0, "")])
    assert 10.0 < x.linhas[0].valor < 20.0 and x.linhas[1].valor < 5.0
    for _ in range(20):
        x.ler([("A", 20.0, "")])
    assert [u.nome for u in x.linhas] == ["A"]


def test_sem_leitura_continua_medindo():
    x = U.Lista()
    x.ler(None)
    assert x.linhas is None


@pytest.mark.parametrize("kind", U.NOMES)
def test_leituras_sem_dado_nao_inventam(kind):
    assert all("– –" in txt for _, txt, _ in U.leituras(kind, Snapshot()))


@pytest.mark.parametrize("largura", [1920, 2560])
@pytest.mark.parametrize("kind", U.NOMES)
@pytest.mark.parametrize("rows", [None, [], CHEIO])
@pytest.mark.parametrize("t", [0.0, 0.09, 0.3, U.ANIM_FIM + 1])
def test_pintura_fica_dentro_do_painel(largura, kind, rows, t):
    alt = largura * 9 // 16
    img = QImage(largura, alt, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    r = dev_rect(TS.VISAO_RECT, largura / W)
    p = QPainter(img)
    U.pintar(p, r, kind, _lista(rows).linhas, SNAP if rows else Snapshot(), t, largura)
    p.end()
    px = np.frombuffer(img.constBits(), np.uint8).reshape(alt, img.bytesPerLine() // 4, 4)
    a = px[:, :largura, 3].copy()
    dentro = np.zeros_like(a, bool)
    dentro[r.top():r.bottom() + 1, r.left():r.right() + 1] = True
    assert not a[~dentro].any()
    if t > 0.2:
        assert a[dentro].mean() > 200


def test_abre_pelo_hud_e_a_lista_enche(hud, monkeypatch):  # noqa: F811
    leituras = iter([None, [("FIREFOX", 12.0, "")]])
    monkeypatch.setattr(hud.procs, "poll", lambda kind: next(leituras))
    hud.wired_click("card:cpu")
    assert hud.detail == "cpu" and hud.wired.unidade.linhas is None
    hud.detail_ler()
    assert hud.wired.unidade.linhas[0].nome == "FIREFOX"
    img = QImage(hud.size(), QImage.Format.Format_ARGB32)
    p = QPainter(img)
    hud.wired.paint_detail(p, hud.size(), QRect(0, 0, hud.width(), hud.height()), "cpu", None)
    p.end()
    hud.wired_click("card:cpu")  # de novo = fecha
    assert hud.detail is None


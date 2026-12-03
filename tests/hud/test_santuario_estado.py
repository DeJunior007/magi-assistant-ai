"""O estado das unidades MAGI (hud-graficos, D6): limites, histerese, dado ausente e a troca na tela."""

from __future__ import annotations

from datetime import datetime

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QImage, QPainter
from wired import main_screen as ms
from wired import santuario
from wired import santuario_estado as SE
from wired import santuario_layout as L
from wired import santuario_textos as ST
from wired import tela_santuario as ts

AGORA = datetime(2026, 1, 5, 12, 0, 0)
CPU, GPU, CASPER = range(3)


def anda(un, v, de, ate, passo=1.0):
    """Lê ``v`` de ``de`` a ``ate`` segundos; devolve os níveis por que passou."""
    out = []
    while de <= ate:
        out.append(un.tick(v, de))
        de += passo
    return out


def palavra(u, **kw):
    return ST.valor(f"estado.{u}.v", ms.Snapshot(**kw), {}, AGORA)


@pytest.mark.parametrize("u,v,n", [
    (CPU, 79.9, 0), (CPU, 80, 1), (CPU, 89.9, 1), (CPU, 90, 2), (GPU, 79.9, 0), (GPU, 80, 1), (GPU, 90, 2),
    (CASPER, 87.9, 0), (CASPER, 88, 1), (CASPER, 94.9, 1), (CASPER, 95, 2)])
def test_limites(u, v, n):
    assert SE.nivel(u, v) == n
    un = SE.Unidade(u)
    assert un.tick(v, 0) == n  # a primeira leitura vale na hora
    un = SE.Unidade(u)
    assert un.tick(40, 0) == 0
    assert anda(un, v, 1, 1 + SE.SOBE_S)[-1] == n


def test_gpu_so_pela_temperatura():
    kw = {"gpu": 100, "vram": 100, "gpu_w": 400, "cpu": 100, "swap_used_gb": 9, "swap_total_gb": 9,
          "disk_pct": 100}
    s = ms.Snapshot(gpu_temp=79, cpu_temp=60, ram=50, **kw)
    assert [SE.nivel(u, SE.leitura(s, u)) for u in range(3)] == [0, 0, 0]
    assert palavra(GPU, gpu_temp=79, **kw)[0] == "NORMAL"
    assert palavra(GPU, gpu_temp=80)[0] == "80°+" and palavra(GPU, gpu_temp=90)[0] == "90°+"


def test_pico_curto_nao_troca():
    un = SE.Unidade(CPU)
    un.tick(60, 0)
    assert anda(un, 95, 1, SE.SOBE_S)[-1] == 0  # ainda não durou
    assert un.tick(60, SE.SOBE_S + .5) == 0 and un.prazo() == float("inf")
    assert anda(un, 95, 10, 14.5)[-1] == 0


def test_sobe_ao_nivel_que_se_manteve():
    un = SE.Unidade(CPU)
    un.tick(60, 0)
    anda(un, 82, 1, 4)
    assert anda(un, 95, 5, 6)[-1] == 1  # os 5 s foram de 80 para cima, não de 90
    assert anda(un, 95, 7, 12)[-1] == 2


def test_no_limite_nao_pisca():
    for u, sobe in ((CPU, (79, 80)), (CPU, (88, 91)), (CASPER, (87, 89))):
        un = SE.Unidade(u)
        anda(un, sobe[1], 0, 20)
        n = un.nivel
        for t in range(21, 300):
            assert un.tick(sobe[t // 7 % 2], t) == n  # 7 s em cada: passa do tempo de subir
        assert n > 0


def test_desce_com_folga_e_com_calma():
    un = SE.Unidade(GPU)
    un.tick(92, 0)
    assert anda(un, 87, 1, 60)[-1] == 2
    assert anda(un, 86.9, 61, 61 + SE.DESCE_S - 1)[-1] == 2
    assert un.tick(86.9, 61 + SE.DESCE_S) == 1
    assert anda(un, 77, 80, 140)[-1] == 1
    assert anda(un, 70, 141, 160)[-1] == 0


@pytest.mark.parametrize("u", range(3))
def test_dado_ausente_nunca_sobe(u):
    un = SE.Unidade(u)
    assert anda(un, None, 0, 100) == [None] * 101
    un.tick(50, 101)
    assert anda(un, None, 102, 101 + SE.SEM_DADO_S - 1)[-1] == 0  # fica como estava
    assert un.tick(None, 101 + SE.SEM_DADO_S) is None
    assert palavra(u) == (ST.NA, L.NA_COR)
    assert ST.valor(f"estado.{u}.k", ms.Snapshot(), {}, AGORA)[0] == ""


def test_falta_no_meio_zera_a_contagem():
    un = SE.Unidade(CPU)
    un.tick(60, 0)
    anda(un, 85, 1, 5)
    un.tick(None, 5.5)
    assert anda(un, 85, 6, 10)[-1] == 0
    assert un.tick(85, 11) == 1
    assert anda(un, None, 12, 39)[-1] == 1  # o estado alto também só fica, depois some


@pytest.mark.parametrize("v", [None, float("nan"), float("inf"), -5, 0])
def test_leitura_sem_sentido(v):
    assert SE.leitura(ms.Snapshot(cpu_temp=v), CPU) is None
    assert SE.leitura(ms.Snapshot(ram=0), CASPER) == 0


def test_a_palavra_e_o_limite():
    for u, niveis in enumerate(ST.ESTADOS):
        un = "%" if u == CASPER else "°"
        assert [v for _k, v, _c in niveis[1:]] == [f"{x:.0f}{un}+" for x in SE.UNIDADES[u][1][0]]


def test_cores_calmas_e_uma_palavra_por_nivel():
    for niveis in ST.ESTADOS:
        assert "perigo" not in {c for _k, _v, c in niveis}
        assert len({v for _k, v, _c in niveis}) == len({c for _k, _v, c in niveis}) == 3
        assert not ST.sem_glifo("".join(k + v for k, v, _c in niveis))


def test_troca_letra_por_letra_e_cor_aos_poucos():
    s = ms.Snapshot()

    def q(f, tcham=False):
        d = {"estados": [(0, 2, f, tcham)] * 3}
        return [ST.valor(f"estado.0.{c}", s, d, AGORA) for c in "kv"]

    assert [x[0] for x in q(0)] == ["正常", "NORMAL"] and q(0)[1][1] == L.PALETA["ok"]
    assert [x[0] for x in q(.25)] == ["正", "NOR"]
    assert [x[0] for x in q(.75)] == ["◆", "90"]
    assert [x[0] for x in q(1.0, True)] == ["温◆", "90°+"]
    assert q(1.0) == [("温度", "alerta"), ("90°+", "alerta")]
    assert len({q(i / 10)[1][1] for i in range(11)}) == 11


@pytest.mark.parametrize("larg", [1920, 2560, 3840])
def test_a_coluna_cobre_o_texto(larg):
    img = QImage(larg, larg * 9 // 16, QImage.Format.Format_RGB32)
    colunas = [ts.dev_rect(r, larg / 1920) for r in ts.ESTADO_RECTS]
    for n in (None, 0, 1, 2):
        p = QPainter(img)
        regs = ST.desenhar(p, larg / 1920, {"agora": AGORA, "estados": [(n, n, 1.0, False)] * 3},
                           {"melchior", "balthasar", "casper"})
        p.end()
        palavras = {x for niveis in ST.ESTADOS for k, v, _c in niveis for x in (k, v)}
        tintas = [r for r in regs if r.texto in palavras or (n is None and r.texto == ST.NA and
                                                             r.rect.left() > colunas[0].left())]
        assert len(tintas) == (3 if n is None else 6)
        assert all(any(c.contains(r.rect) for c in colunas) for r in tintas)


@pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")
@pytest.mark.parametrize("gaming", [False, True])
def test_tela_troca_so_a_coluna_e_para(gaming):
    t, tam = ts.TelaSantuario(), QSize(2560, 1440)
    img = QImage(tam, QImage.Format.Format_RGB32)
    colunas = [ts.dev_rect(r, 2560 / 1920) for r in ts.ESTADO_RECTS]

    def pintar(sn, mono, r=None):
        p = QPainter(img)
        t.paint(p, tam, sn, AGORA, mono, r)
        p.end()

    def corre(sn, de, ate):
        pintar(sn, de, colunas[0])
        out = []
        for i in range(round((ate - de) * 20)):
            mono = de + i / 20
            out += [(mono, r) for r in t.scene_tick(mono, tam)[0] if r in colunas]
        return out

    calmo = ms.Snapshot(cpu_temp=50, gpu_temp=60, ram=40, gaming=gaming)
    pintar(calmo, 0.0)
    assert corre(calmo, 0.1, 3) == []
    quente = ms.Snapshot(cpu_temp=50, gpu_temp=85, gpu=100, ram=40, gaming=gaming)
    v = corre(quente, 3, 20)
    assert {r.getRect() for _m, r in v} == {colunas[1].getRect()}
    if gaming:
        assert len(v) == 1  # direto ao estado final
    else:
        assert 8 <= len(v) <= 16 and v[-1][0] - v[0][0] < 1.5  # até 10 quadros/s, e para
        assert 8 - .1 <= v[0][0] <= 8.2
    assert t.dados(quente, AGORA)["estados"][1][1:] == (1, 1.0, False)
    assert corre(quente, 20, 60) == []

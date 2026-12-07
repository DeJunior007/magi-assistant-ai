"""O sol e a lua (``santuario_astros``): o arco, a grade, a lua, a fase, o hemisfério e a sombra. Sem Qt."""

from datetime import datetime, timedelta

import numpy as np
import pytest
from wired import santuario_astros as a


def _em(h: float, **kw) -> a.Astros:
    return a.em(datetime(2026, 12, 3, int(h), round(h % 1 * 60)), a.Opcoes(**kw))


def test_padrao_e_o_aprovado():
    op = a.Opcoes()
    assert (op.arco, op.lua, op.sombra_ela, op.chuva) == ("janela", "noite", True, "intensidade")
    assert op.penumbra == a.PENUMBRA["suave"]


def test_sol_nasce_a_esquerda_sobe_e_se_poe_a_direita():
    manha, meio, tarde = _em(7), _em(12.25), _em(17.5)
    assert manha.sol[0] < meio.sol[0] < tarde.sol[0]
    assert meio.sol[1] < manha.sol[1] and meio.sol[1] < tarde.sol[1]  # y para baixo: o meio-dia é o mais alto
    assert meio.sol[1] == pytest.approx(a.ARCOS["janela"].alto_sol, abs=a.GRADE)
    assert _em(3).sol_k == 0 and meio.sol_k == 1


def test_o_sol_anda_na_grade_da_arte_e_a_sombra_so_muda_no_degrau():
    dia = datetime(2026, 12, 6, 9)
    vistos = [a.em(dia + timedelta(seconds=20 * n)) for n in range(90)]  # meia hora
    for s in vistos:
        assert s.sol[0] % a.GRADE == 0 and s.sol[1] % a.GRADE == 0
    degraus = {s.sol[0] for s in vistos}
    assert 2 <= len(degraus) <= 12  # ~1 degrau a cada 4 min
    for x in degraus:  # no mesmo degrau, a mesma sombra
        assert len({(s.inclina, s.achata) for s in vistos if s.sol[0] == x}) == 1


def test_lua_so_de_noite_no_modo_noite_e_quem_manda_na_luz():
    assert _em(12).lua_k == 0
    noite = _em(23)
    assert noite.lua_k == 1 and noite.luz == noite.lua
    assert _em(12).luz == _em(12).sol


def test_lua_real_aparece_de_dia_perto_da_minguante():
    # 2026-12-03 é minguante (fase ~0,8): a lua passa no alto de manhã
    assert _em(9, lua="real").lua_k > 0
    assert _em(23, lua="real").lua_k == 0


def test_a_fase_e_uma_por_dia_e_vira_a_meia_noite():
    d = datetime(2026, 12, 6)
    assert a.em(d.replace(hour=1)).fase == a.em(d.replace(hour=23, minute=59)).fase
    assert a.em(d + timedelta(days=1)).fase != a.em(d).fase


def test_sombra_cai_para_o_lado_oposto_e_encurta_ao_meio_dia():
    manha, meio, tarde = _em(7), _em(12.25), _em(17.5)
    assert manha.inclina > 0 > tarde.inclina  # o sol à esquerda empurra a sombra para a direita
    assert abs(meio.inclina) < 0.5
    assert meio.achata > manha.achata and meio.achata > tarde.achata  # achata maior = sombra mais curta


def test_forca_da_sombra_da_lua_segue_a_fase():
    cheia = a.em(datetime(2026, 12, 3, 23), a.Opcoes(), fase=0.5)
    nova = a.em(datetime(2026, 12, 3, 23), a.Opcoes(), fase=0.0)
    assert cheia.luz_k > 0.3 and nova.luz_k == 0


def test_hemisferio_pela_latitude_e_arco_so_luz():
    assert a.hemisferio(-10.0) == "sul" and a.hemisferio(10.0) == "norte" and a.hemisferio(None) == "sul"
    assert _em(23).hemi == -1 and _em(23, hemisferio="norte").hemi == 1
    assert not _em(12, arco="luz").desenha
    assert _em(12, arco="alto").sol[1] < 0  # no arco aberto o sol do meio-dia sai por cima do quadro


def test_arco_dos_vaos_de_um_cenario():
    ar = np.zeros((870, 1420), bool)
    ar[25:400, 200:1200] = True  # o vão de cima
    ar[500:765, 200:1200] = True  # o de baixo
    arco = a.arco_dos_vaos(ar)
    assert arco == a.Arco(230.0, 1170.0, 650.0, 105.0, 150.0)  # as folgas do quarto: o "janela"
    mais_baixo = np.zeros_like(ar)
    mais_baixo[125:765, 300:1300] = True
    outro = a.arco_dos_vaos(mais_baixo)
    assert outro.alto_sol == arco.alto_sol + 100 and outro.x0 == arco.x0 + 100
    assert a.arco_dos_vaos(np.zeros_like(ar)) == a.ARCOS["janela"]  # sem vão, o do quarto
    s = a.em(datetime(2026, 12, 3, 12, 15), arco=outro)
    assert s.sol[1] == pytest.approx(outro.alto_sol, abs=a.GRADE)


def test_deslize_anda_sem_salto_e_acorda_em_dois_segundos():
    d = a.Deslize()
    dia = datetime(2026, 12, 6, 9)
    primeiro = d.agora(a.em(dia), 0.0)
    assert primeiro == a.em(dia)  # o primeiro entra pronto
    tarde = a.em(dia.replace(hour=15))
    meio = d.agora(tarde, 10.0)
    assert meio.sol == primeiro.sol  # começa de onde está
    passos = [d.agora(tarde, 10.0 + t / 10).sol[0] for t in range(21)]
    assert passos[-1] == tarde.sol[0] and passos == sorted(passos)  # chega em SALTO_S, sem voltar
    assert all(abs(x - y) < 120 for x, y in zip(passos, passos[1:], strict=False))


def test_brilho_da_primeira_lua_cheia_do_mes_uma_vez():
    d = a.Deslize()
    noite = a.em(datetime(2026, 12, 6, 23), fase=0.5)
    hoje = datetime(2026, 12, 6).date()
    vistos = [d.agora(noite, t / 10, hoje).brilho for t in range(20)]
    assert max(vistos) == 1.0 and vistos[-1] == 0.0
    assert all(v * a.BRILHO_DEGRAUS == int(v * a.BRILHO_DEGRAUS) for v in vistos)  # em degraus
    assert d.agora(noite, 5.0, hoje).brilho == 0.0  # uma vez por mês

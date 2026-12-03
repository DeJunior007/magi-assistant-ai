"""Os consertos de 2026-12-03 na camada das molduras (os números da auditoria do cenário)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import santuario

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))

import santuario_molduras_consertos as co  # noqa: E402

pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module")
def mol():
    return np.asarray(Image.open(santuario.MOLDURAS_PATH).convert("RGBA")).astype(int)


def test_card_inteiro_com_os_quatro_parafusos(mol):
    s = co.silhueta_card()
    x0, y0, x1, y1 = co.CARD
    assert (mol[y0:y1, x0:x1, 3][s[y0:y1, x0:x1]] == 255).all()
    fora = mol[y0:co.CARD_FORA[3], co.CARD_FORA[0]:co.CARD_FORA[2], 3]
    assert not fora[~s[y0:co.CARD_FORA[3], co.CARD_FORA[0]:co.CARD_FORA[2]]].any()  # sem sobra em volta
    for x, y in ((2096, 611), (2524, 611), (2096, 895), (2524, 895)):
        assert mol[y - 6:y + 7, x - 6:x + 7, :3].mean(-1).max() > 150
    # o montante da direita tem a largura do da esquerda: madeira clara dos dois lados
    for a, b in ((2085, 2101), (2519, 2536)):
        assert (mol[680:740, a:b, :3].mean(-1) > 45).mean() > .7


def test_correntes_chegam_ao_card_sem_risco_lilas(mol):
    for cx in co.CORRENTES:
        c = mol[co.CORRENTE_Y[0]:co.CORRENTE_Y[1], cx - 18:cx + 18]
        assert (c[..., 3] == 255).any(axis=1).all()  # nenhuma linha vazia entre o painel e o card
        assert not ((c[..., 2] > 170) & (c[..., 3] > 0)).any()


def test_linha_do_rodape_ate_a_borda_e_a_flor_solta(mol):
    linha = mol[1386:1389, 1000:2560]
    assert (linha[..., 3] >= 240).all() and (linha[..., 0] > 150).mean() > .98
    assert (linha[:, -64:, 0] > 190).all()
    assert not mol[1256:1384, 2550:2560 - co.BEIRA, 3].any()
    assert (mol[1256:1392, 2560 - co.BEIRA:, 3] == 255).all()  # a câmera não descobre a beira


def test_placa_do_network_sem_os_restos(mol):
    for x0, y0, x1, y1 in ((56, 1056, 200, 1094), (211, 1056, 322, 1082), (640, 1058, 700, 1080)):
        rec = mol[y0:y1, x0:x1, :3]
        assert (rec.max(-1) - np.median(rec.max(-1), axis=1)[:, None]).max() <= 14


def test_balthasar_segue_verde(mol):
    """A moldura verde foi escolhida pelo Pedro: nenhum conserto chega perto dela."""
    x0, y0, x1, y1 = 16, 428, 748, 580
    for _n, _f, regioes in co.CONSERTOS:
        assert all(a1 <= x0 or a0 >= x1 or b1 <= y0 or b0 >= y1 for a0, b0, a1, b1 in regioes)
    viga = mol[436:446, 300:700, :3]
    assert (viga[..., 1] > viga[..., 0]).mean() > .7


def test_moldura_do_relogio_fechada_e_longe_da_borda(mol):
    x0, y0, x1, y1 = co.RELOGIO
    assert x1 <= 2540
    roxo = (mol[..., 2] > 110) & (mol[..., 2] > 1.4 * mol[..., 1])
    for linha in (y0 + 7, y1 - 9):
        assert roxo[linha, x0 + 34:x1 - 34].mean() > .95
    for a, b in ((x0 + 6, x0 + 15), (x1 - 15, x1 - 6)):
        assert roxo[y0 + 34:y1 - 34, a:b].mean() > .9


def test_cobrir_espelha_a_beira_mais_perto():
    rec = np.arange(12, dtype=np.uint8)[None, :, None].repeat(3, 0).repeat(3, 2)
    m = np.zeros((3, 12), bool)
    m[:, 4:8] = True
    co.cobrir(rec, m)
    assert rec[1, :, 0].tolist() == [0, 1, 2, 3, 3, 2, 9, 8, 8, 9, 10, 11]


def test_o_que_muda_fora_da_regiao_e_contado():
    a = np.zeros((1440, 2560, 4), np.uint8)
    b = a.copy()
    b[10, 10] = b[500, 500] = 1
    assert co.fora(a, b, ((0, 0, 20, 20),)) == (1, 1)

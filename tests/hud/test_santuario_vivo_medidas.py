"""Medidas do santuário vivo (M0, SDD specs/santuario-vivo): as caixas cabem na tela QHD e fazem sentido."""

from wired import santuario_pontos as sp

W, H = sp.QHD


def _dentro(caixa, folga=0):
    x, y, w, h = caixa
    assert w > 0 and h > 0, caixa
    assert -folga <= x and x + w <= W + folga and -folga <= y and y + h <= H + folga, caixa


def _contem(fora, ponto):
    x, y, w, h = fora
    px, py = ponto
    return x <= px < x + w and y <= py < y + h


def test_seis_lanternas_com_chama_no_vidro_e_halo_em_volta():
    assert len(sp.LANTERNAS) == 6
    for nome, lt in sp.LANTERNAS.items():
        _dentro(lt["vidro"])
        _dentro(lt["halo"])
        assert _contem(lt["vidro"], lt["chama"]), nome
        vx, vy, vw, vh = lt["vidro"]
        hx, hy, hw, hh = lt["halo"]
        assert hx < vx and hy < vy and hx + hw > vx + vw and hy + hh > vy + vh, nome


def test_caixas_dentro_da_tela():
    caixas = (sp.QUIOSQUE_TELA, sp.ESTANDARTE_CAIXA, sp.SAKURA_COPA, sp.PLANTA_FLORIDA, *sp.FLORES, *sp.MUSGO)
    for c in caixas:
        _dentro(c)
    assert len(sp.VASOS) == 5
    for v in sp.VASOS.values():
        _dentro(v["folhas"])
        assert 0 <= v["pe"][0] < W and 0 <= v["pe"][1] < H


def test_tela_do_quiosque_no_alto_do_terminal():
    qx, _, qw, _ = sp.QUIOSQUE
    x, y, w, h = sp.QUIOSQUE_TELA
    assert qx <= x and x + w <= qx + qw
    assert y + h <= sp.PISO_BAIXO


def test_lua_no_ceu_de_cima():
    (cx, cy), r = sp.LUA["centro"], sp.LUA["raio"]
    assert 0 < r < sp.LUA["brilho"]
    ax, ay, aw, ah = sp.ABERTURA_CIMA
    assert ax <= cx < ax + aw and cy - r < ay + ah


def test_folga_do_parallax():
    assert all(v > 0 for v in sp.FOLGA_PARALLAX.values())
    # com a borda estendida, o ambiente anda ±3 (D: ±0,125% da largura em QHD)
    assert min(sp.FOLGA_PARALLAX["+x"], sp.FOLGA_PARALLAX["-x"]) + sp.FOLGA_AMBIENTE_BORDA >= 3
    # o céu (3,6×) cabe na margem até a beira da camada
    passo_ceu = round(3 * 3.6)
    assert all(m + sp.FOLGA_CEU[k] >= passo_ceu for k, m in sp.CEU_MARGEM.items())
    assert sp.CUSTO_TELA_MS["parado"] > 0

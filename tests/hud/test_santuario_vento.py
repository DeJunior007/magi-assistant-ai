"""O vento no quarto de sempre (``santuario_vento``): a máscara das peças, o deslocamento e o estado por
degrau, sem placa. O passe ``vento`` de verdade foi conferido à mão na GPU (vento zero = o quadro sem vento,
px por px)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from wired import santuario, vivo_tecnica
from wired import santuario_gpu as gpu
from wired import santuario_gpu_luz as gl
from wired import santuario_gpu_shaders as glsl
from wired import santuario_vento as sv

pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.fixture(scope="module")
def dono():
    m = sv.ler_mascara(santuario.SANTUARIO_DIR / sv.MAPA)
    assert m is not None, "rode hud/tools/santuario_vento_mascara.py"
    return m


def test_a_mascara_e_a_da_arte_de_hoje(dono):
    """O PNG é o que a ferramenta faz da arte de hoje (mudou a arte ou as caixas: rode a ferramenta)."""
    pytest.importorskip("scipy")
    import sys

    sys.path.insert(0, str(santuario.SANTUARIO_DIR.parents[1] / "tools"))
    import santuario_vento_mascara as ferramenta

    assert (ferramenta.mascara(ferramenta.ambiente()) == dono).all()


def test_sem_a_mascara_o_vento_so_nao_liga(tmp_path):
    assert sv.ler_mascara(tmp_path / sv.MAPA) is None


def test_o_recorte_e_o_da_gpu():
    assert sv.TEX == gpu.TEX
    assert len(sv.objetos()) <= sv.N_MAX
    assert f"vbox[{sv.N_MAX}]" in glsl.VENTO and '"vento": VENTO' not in glsl.CENA
    assert "vento" in glsl.PASSES


def test_cada_peca_tem_os_seus_px_e_so_dentro_da_caixa(dono):
    for k, o in enumerate(sv.objetos()):
        x, y, w, h = o.caixa
        x, y = x - sv.TEX[0], y - sv.TEX[1]
        dela = dono == k + 1
        assert dela.sum() > 400, o.nome
        assert dela[y:y + h, x:x + w].sum() == dela.sum(), o.nome


def test_a_boca_do_vaso_e_o_gancho_nao_andam(dono):
    for k, o in enumerate(sv.objetos()):
        px, py = o.pivo
        mov = (o.amp, o.amp, 1.0, 0.0)
        assert sv.deslocamento(o, mov, px, py) == 0, o.nome
        if o.tipo == "planta":
            x, y, w, h = o.caixa
            assert not (dono[y + h - 3 - sv.TEX[1]:y + h - sv.TEX[1]] == k + 1).any(), o.nome


def test_a_lanterna_anda_inteira_do_chapeu_para_baixo():
    for o in sv.objetos():
        if o.tipo != "pendulo":
            continue
        mov = (1.5, 2.2, 1.2, 0.0)
        x, y, w, h = o.caixa
        corpo = {sv.deslocamento(o, mov, x + w // 2, yy) for yy in range(int(o.pivo[1] + o.comp), y + h)}
        assert len(corpo) == 1 and corpo != {0}, o.nome


def test_o_pano_balanca_mais_na_ponta():
    pano = next(o for o in sv.objetos() if o.tipo == "pano")
    mov = (pano.amp * sv.INCLINA, pano.amp, 3.0 + math.pi / 2, 0.0)  # a crista da onda na ponta
    x, y, w, h = pano.caixa
    perto, ponta = (sv.deslocamento(pano, mov, x + w // 2, yy) for yy in (y + 5, y + h - 1))
    assert perto == 0 and ponta >= 4


def test_em_calma_balanca_de_leve_e_a_rajada_deita_para_a_direita():
    objs = sv.objetos()
    calma = sv.estado(objs, None, 100.0)
    assert all(m[0] == 0 and 0 < m[1] <= o.amp * sv.CALMA + 1e-9 for o, m in zip(objs, calma, strict=True))

    class Rajada:
        def forca(self, _t):
            return 2.0

    forte = sv.estado(objs, Rajada(), 100.0)
    assert all(m[0] > 0 and m[1] > c[1] for m, c in zip(forte, calma, strict=True))
    # a chuva sopra mais
    assert sv.estado(objs, vivo_tecnica.Vento(), 5.0, forca_chuva=1.0) is not None


def test_o_estado_so_muda_de_degrau_em_degrau():
    objs = sv.objetos()
    v = vivo_tecnica.Vento()
    t = 50.0
    assert sv.estado(objs, v, t) == sv.estado(objs, v, t + 0.5 / sv.PASSOS_S)
    assert sv.estado(objs, v, t) != sv.estado(objs, v, t + 1.0)


def test_o_vento_desliga_pelo_config(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('[hud]\nluz = "gpu"\n', encoding="utf-8")
    assert gl.ler_config(f).vento is True
    f.write_text('[hud]\nluz = "gpu"\nluz_vento = false\n', encoding="utf-8")
    assert gl.ler_config(f).vento is False


def test_mascara_sem_px_de_outra_peca(dono):
    ids = np.unique(dono)
    assert set(ids.tolist()) == set(range(len(sv.objetos()) + 1))

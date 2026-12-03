"""A placa de madeira do momento dela saiu do quarto (2026-12-03): a arte, os textos e os temas."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import santuario, santuario_finais, santuario_pontos, tela_santuario
from wired import santuario_layout as L
from wired import santuario_pecas as pc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))

import santuario_sem_placa as sem  # noqa: E402

QUEM = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@QUEM
def test_nada_da_placa_nas_molduras_e_a_tira_da_viga_inteira():
    a = np.asarray(Image.open(santuario.MOLDURAS_PATH).convert("RGBA"))
    x0, y0, x1, y1 = sem.REGIAO
    assert not a[sem.VIGA_FIM : y1, x0:x1].any()
    tira = a[y0 : sem.VIGA_FIM, x0:x1, 3]
    assert (np.ptp(tira.astype(int), axis=1) <= 6).all()  # nenhum degrau onde as correntes desciam
    assert (sem.tirar(a) == a).all()  # de novo não muda nada


def test_a_ferramenta_so_muda_a_regiao():
    a = np.random.default_rng(7).integers(0, 256, (1440, 2560, 4), np.uint8)
    b = sem.tirar(a)
    n, vis, fora = sem.contar(a, b)
    assert fora == 0 and 0 < vis <= n


def test_nenhum_texto_nem_medida_da_placa():
    assert "placa" not in L.CAIXAS and not {"momento", "chip"} & {t.chave for t in L.TEXTOS}
    assert not hasattr(santuario_pontos, "PLACA")
    assert not hasattr(santuario_finais.Final, "placa_dy")
    assert not hasattr(tela_santuario.TelaSantuario, "_placa_dy")
    assert all(c in L.CAIXAS for c in {t.caixa for t in L.TEXTOS})


@pytest.mark.parametrize("trocas", [{"placa": "velho"}, {"correntes": "velho"}, {"molduras": "velho"},
                                    {"decoracao": "velho"}])
def test_config_que_cita_a_placa_ou_as_correntes_nao_quebra(trocas, tmp_path):
    m = pc.resolver(pc.ConfigPecas(trocas=trocas), [tmp_path])
    assert m.enfeites == () and m.pilha is None
    assert set(pc.montar(pc.ConfigPecas(trocas=trocas), [tmp_path])) >= {"placa", "correntes"}

"""I8 do SDD ``santuario-cenario-inteiro`` (D6): a luz na GPU **básica** num cenário inteiro, sem placa (o
``MotorFalso`` da santuário-luz). Os mapas feitos do alfa da estrutura, as lâmpadas do tema no lugar das 6
lanternas (a ligada à lareira segue o nível dela), a sombra no piso da geometria do tema e a troca que solta
as texturas com a luz já fora da tela. Tema SINTÉTICO, números inventados."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage
from wired import condessa_ator as ca
from wired import santuario
from wired import santuario_elementos as se
from wired import santuario_gpu as gpu
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_inteiro as gi
from wired import santuario_gpu_luz as gl
from wired import santuario_gpu_vigia as vg
from wired import santuario_luz as luz
from wired import santuario_pecas as pc
from wired import tela_santuario as ts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import santuario_inteiro_sintetico as sint  # noqa: E402
from test_santuario_gpu import QHD, MotorFalso, _ate, _hora  # noqa: E402


@pytest.fixture(autouse=True)
def _limpo(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_LUZ_MARCA", str(tmp_path / "luz.marca"))   # nunca a marca de verdade
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()


@pytest.fixture
def m(tmp_path):
    sint.instalar_a_mao(tmp_path)
    return pc.resolver(pc.ConfigPecas(sint.NOME), [tmp_path])


def _tela(m):
    """A tela com o cenário inteiro e a GPU falsa; ``t.criados``: os argumentos de cada motor aberto."""
    t = ts.TelaSantuario()
    t.definir_montagem(m)
    t.palco.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=m.geometria)
    t.criados = []

    def criar(*a, **k):
        t.criados.append((a, k))
        t.falso = MotorFalso()
        return t.falso

    t.luz = gl.LuzGpu(t, gl.Config("gpu"), motor=criar, vigia=vg.Vigia(lambda: (0.0, 80.0)))
    t.luz.hora = lambda: _hora(22)
    t.luz.sincrona = True
    return t


# ---------------------------------------------------------------- sem placa


def test_os_mapas_saem_do_alfa_da_estrutura(m):
    est = QImage(str(m.pilha[0].caminho))
    prof, atras = gi.mapas(est, gi.pisos_qhd(m.geometria))
    assert (prof.width(), prof.height()) == gpu.TEX[2:] == (atras.width(), atras.height())
    a = gi._rgba(prof)
    tx, ty = gpu.TEX[:2]

    def em(x, y):
        return a[y - ty, x - tx]

    assert em(1300, 300)[0] == 0                    # a janela de cima: céu
    assert em(800, 300)[0] == gi.PIVO               # a parede: o cenário, no degrau do pivô
    assert em(800, sint.PISO_BAIXO - 10)[2] == 255  # o tampo do chão de baixo é piso
    assert em(800, sint.PISO_BAIXO + 30)[2] == 0    # a face da frente, não
    assert em(800, 300)[2] == 0                     # a parede não é
    assert em(800, sint.PISO_CIMA - 2)[2] == 255    # a laje do jirau é piso
    assert not gi._rgba(atras)[..., :3].any()       # nada atrás das silhuetas


def test_as_lampadas_do_tema_no_lugar_das_lanternas(m):
    niveis = {"lareira": 0.5}
    out = gi.lampadas(m.luzes, 2.0, 0.0, niveis.get)
    assert len(out) == gi.N
    (x, y, raio, f), (x2, y2, _, f2) = out[:2]
    assert (x, y) == (1700 - gpu.REC[0], 900 - gpu.REC[1]) and raio == 160 * gi.RAIO_K
    assert f == pytest.approx(1.0) and f2 == pytest.approx(2.0, rel=0.12)   # a ligada segue a lareira
    assert out[2:] == [gi.DESLIGADA] * (gi.N - 2)
    assert gi.lampadas(m.luzes, 2.0, 0.0, {}.get)[0][3] == 0         # sem a lareira no palco: apagada
    muitas = [pc.LuzTema(str(i), i, i) for i in range(9)]
    assert len(gi.lampadas(muitas, 1.0, 0.0, {}.get)) == gi.N        # o shader tem 6


def test_a_receita_do_cenario_inteiro_deixa_a_arte_como_e():
    r = horas.misturar(horas.alvo(luz.Hora(), "noite"))
    q = gi.receita(r)
    assert q["amb"] == q["ela"] == q["piso"] == (gi.NEUTRO,) * 3 and q["frestas"] == 0 and q["deslav"] == 0
    assert q["lanternas"] == r["lanternas"] and r["amb"] != q["amb"]    # a original não muda


def test_inclinacao_pelas_lampadas_do_tema():
    assert gl.inclinacao(100.0, 900.0, 1.0, postes=[]) == -2.0          # sem lâmpada: longe do sol
    assert gl.inclinacao(150.0, 900.0, 1.0, postes=[100.0]) > 0         # à direita da lâmpada: cai para lá


# ---------------------------------------------------------------- na tela


def test_a_gpu_liga_no_cenario_inteiro_com_os_mapas_e_as_lampadas_dele(m):
    t = _tela(m)
    assert t.luz.pode(QHD)
    _ate(t, 0.0, 1.0)
    (ceu, amb, mapas), _k = t.criados[0]
    assert isinstance(mapas, tuple) and _k == {}                     # sem a profundidade do quarto
    assert amb.pixelColor(1300, 300).alpha() == 0 and amb.pixelColor(800, 300).alpha() == 255   # a estrutura
    assert t.falso.ceus and t.falso.ceus[-1] is not None             # o céu do tema na placa
    lanternas = t.falso.desenhos[-1][5]
    assert len(lanternas) == gi.N and lanternas[1][:2] == (1300 - gpu.REC[0], 600 - gpu.REC[1])
    assert lanternas[1][3] > 0 and t.luz.k > 0


def test_a_lareira_vai_para_a_camada_dela_sem_o_brilho(m):
    t = _tela(m)
    els = [e for e in t.palco.elementos if isinstance(e, se.Elemento)]
    assert els
    vistos = []
    els[0].paint = lambda p, mono, sky, com_luz=True: vistos.append(com_luz)
    _ate(t, 0.0, 0.5)
    assert vistos and not any(vistos)


def test_a_sombra_deita_no_piso_do_tema_em_que_ela_esta(m):
    t = _tela(m)
    _ate(t, 0.0, 0.5)
    a = t.palco.ator
    r = horas.misturar(horas.Alvo())
    (_, y, _, _), _ = t.luz.atores(r)[0]
    assert abs(y - (sint.PISO_BAIXO - gpu.REC[1])) <= 4
    a._x, a._piso = m.geometria.pontos["varanda"]
    (_, y, _, _), _ = t.luz.atores(r)[0]
    assert abs(y - (sint.PISO_CIMA - gpu.REC[1])) <= 4             # lá em cima: no chão do jirau


def test_a_troca_solta_as_texturas_com_a_luz_fora_da_tela(m):
    t = _tela(m)
    mono = _ate(t, 0.0, 1.5)
    assert t.luz.k == 1.0 and len(t.criados) == 1
    primeiro = t.falso
    santuario.definir_montagem(pc.PADRAO)        # de volta ao quarto (a magia já passou)
    t.luz.tick(mono, QHD, [])
    assert primeiro.fechado == 0 and t.luz.k < 1  # a luz sai antes: nada de quadro com a placa velha
    mono = _ate(t, mono, mono + 2.0)
    assert primeiro.fechado == 1 and len(t.criados) == 2
    (_, _, mapas), _ = t.criados[1]
    assert mapas == santuario.SANTUARIO_DIR and t.luz.k == 1.0       # o quarto com os mapas dele
    assert len(t.falso.desenhos[-1][5]) == 6 and t.luz._cenario is None
    santuario.definir_montagem(m)
    _ate(t, mono, mono + 2.0)
    assert len(t.criados) == 3 and isinstance(t.criados[2][0][2], tuple)


def test_o_tema_de_pecas_com_luz_continua_na_cpu(m):
    t = _tela(m)
    santuario.definir_montagem(pc.Montagem(luz="#ffaa55"))
    assert not t.luz.pode(QHD)
    assert np  # (numpy só nos mapas)

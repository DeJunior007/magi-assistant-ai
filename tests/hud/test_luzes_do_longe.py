"""As luzes do plano longe acesas pelo tempo (2026-12-09): com o céu fechado, mesmo de dia, o que a noite
do tema acende sobre o dia (a torre) acende sozinho, sem virar o céu para a noite. Sem placa."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QGuiApplication, QImage
from wired import santuario_gpu as gpu
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_shaders as glsl


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _plano(cor: tuple[int, int, int], caixa: tuple[int, int, int, int], fundo=None) -> QImage:
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0) if fundo is None else QColor(*fundo))
    x, y, w, h = caixa
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            img.setPixelColor(xx, yy, QColor(*cor))
    return img


TORRE = (1500, 300, 20, 40)  # px QHD, dentro do recorte


def test_so_o_que_acende_entra_na_luz():
    dia = _plano((60, 70, 90), TORRE)
    noite = _plano((60, 70, 90), TORRE)
    for yy in range(310, 320):  # a faixa acesa: mais clara à noite
        for xx in range(1505, 1515):
            noite.setPixelColor(xx, yy, QColor(200, 240, 255))
    noite.setPixelColor(1500, 330, QColor(30, 30, 40))  # mais escuro à noite: não é luz
    luz = gpu.luzes_do_longe(noite, dia)
    assert luz is not None and (luz.width(), luz.height()) == gpu.TEX[2:]
    a = gpu._rgba(luz)
    ox, oy = gpu.TEX[0], gpu.TEX[1]
    assert a[315 - oy, 1510 - ox, 3] == 255 and tuple(a[315 - oy, 1510 - ox, :3]) == (200, 240, 255)
    assert a[330 - oy, 1500 - ox, 3] == 0 and a[305 - oy, 1502 - ox, 3] == 0
    assert (a[..., 3] > 0).sum() == 100


def test_o_perto_na_frente_tapa_a_luz_e_sem_diferenca_nao_ha_luz():
    dia = _plano((60, 70, 90), TORRE)
    noite = _plano((220, 230, 250), TORRE)
    perto = _plano((10, 10, 10), (1500, 300, 20, 20))
    a = gpu._rgba(gpu.luzes_do_longe(noite, dia, perto))
    ox, oy = gpu.TEX[0], gpu.TEX[1]
    assert a[310 - oy, 1510 - ox, 3] == 0 and a[330 - oy, 1510 - ox, 3] == 255
    assert gpu.luzes_do_longe(dia, dia) is None


def _tempo(ceu: float, escuro: float) -> horas.Tempo:
    return horas.Tempo(ceu, 0.0, 0.0, escuro, 0.0)


def _andar(a: horas.Acende, tempo: horas.Tempo, t0: float, t1: float, passo: float = 0.1) -> list[float]:
    out, t = [], t0
    while t <= t1 + 1e-9:
        out.append(a.andar(tempo, t))
        t += passo
    return out


def test_acende_com_o_ceu_fechado_devagar_e_sem_salto():
    a = horas.Acende()
    assert _andar(a, horas.SEM_CHUVA, 0.0, 2.0)[-1] == 0.0
    vs = _andar(a, _tempo(1.0, 0.6), 2.1, 12.0)
    assert vs[-1] == 1.0
    assert max(b - x for x, b in zip(vs, vs[1:], strict=False)) < 0.05  # sobe em alguns segundos
    assert vs[10] < 0.5  # 1 s depois ainda está acendendo


def test_a_forca_cresce_com_o_escuro_e_a_folga_segura_a_luz():
    a = horas.Acende()
    assert a.alvo(_tempo(0.4, 0.08)) == 0.0  # o céu ainda não fechou
    nublado = a.alvo(_tempo(1.0, 0.08))
    chuva = a.alvo(_tempo(1.0, 0.6))
    assert 0.7 < nublado < chuva == 1.0
    assert a.alvo(_tempo(0.4, 0.08)) > 0  # já acesa: só apaga abaixo de ``LUZES_DESLIGA``
    assert a.alvo(_tempo(0.2, 0.0)) == 0.0


def test_apaga_devagar_quando_o_ceu_abre():
    a = horas.Acende()
    _andar(a, _tempo(1.0, 1.0), 0.0, 10.0)
    vs = _andar(a, horas.SEM_CHUVA, 10.1, 25.0)
    assert vs[0] > 0.9 and vs[-1] == 0.0
    assert max(x - b for x, b in zip(vs, vs[1:], strict=False)) < 0.05


def test_o_shader_le_as_luzes_so_com_o_tempo():
    for prog in (glsl.CENA, glsl.FUNDO):
        assert "uniform sampler2D tema_luz" in prog and "luz_tempo > 0.0" in prog


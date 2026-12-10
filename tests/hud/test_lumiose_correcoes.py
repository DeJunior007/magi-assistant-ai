"""As correções do cenário inteiro vistas na tela de verdade (2026-12-09): o vidro aceso das lanternas com luz
própria, os frisos da torre acesos dos dois lados e o fundo ``nitido`` (pixel art, sem borrão). Sem placa."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtGui import QColor, QGuiApplication, QImage
from wired import santuario_gpu as gpu
from wired import santuario_gpu_horas as horas
from wired import santuario_gpu_inteiro as gi
from wired import santuario_gpu_shaders as glsl
from wired import santuario_pecas as pc


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QGuiApplication.instance() or QGuiApplication([])


def _elemento(nome: str, caixa: tuple[int, int, int, int]):
    return SimpleNamespace(nome=nome, d=SimpleNamespace(caixa=caixa))


def test_o_vidro_e_o_elemento_que_tem_a_lampada_dentro_ou_ligada():
    luzes = (pc.LuzTema("a", 828, 713), pc.LuzTema("b", 10, 10, elemento="lareira"))
    assert gi.e_vidro(_elemento("lanterna", (813, 692, 31, 42)), luzes)
    assert gi.e_vidro(_elemento("lareira", (500, 500, 20, 20)), luzes)
    assert not gi.e_vidro(_elemento("cha", (1096, 879, 160, 111)), luzes)
    assert not gi.e_vidro(_elemento("", (0, 0, 5, 5)), (pc.LuzTema("c", 50, 50),))


def _plano(cor, caixa, fundo=None) -> QImage:
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0) if fundo is None else QColor(*fundo))
    x, y, w, h = caixa
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            img.setPixelColor(xx, yy, QColor(*cor))
    return img


def test_o_friso_do_lado_que_o_sol_clareia_tambem_acende():
    """De dia o corpo da torre é quase branco; à noite ele escurece e o friso fica ciano-claro, menos claro
    que o corpo de dia: pela diferença com o dia ele não acendia."""
    torre = (1500, 300, 30, 40)
    dia = _plano((240, 242, 246), torre)
    noite = _plano((150, 156, 160), torre)
    for yy in range(300, 340):
        for xx in range(1514, 1516):
            dia.setPixelColor(xx, yy, QColor(226, 230, 235))
            noite.setPixelColor(xx, yy, QColor(194, 240, 229))
    a = gpu._rgba(gpu.luzes_do_longe(noite, dia))
    ox, oy = gpu.TEX[0], gpu.TEX[1]
    assert a[320 - oy, 1514 - ox, 3] == 255 and a[320 - oy, 1515 - ox, 3] == 255
    assert a[320 - oy, 1505 - ox, 3] == 0 and a[320 - oy, 1525 - ox, 3] == 0  # o corpo não acende


def test_a_cor_do_ceu_atras_de_cada_linha():
    tex_w, tex_h = gpu.TEX[2], gpu.TEX[3]
    a = np.zeros((tex_h, tex_w, 4), np.uint8)
    a[..., :3] = (20, 30, 90)
    a[: tex_h // 2, :, 3] = 0           # em cima, ar
    a[tex_h // 2:, :, 3] = 120          # embaixo, só cidade
    a[tex_h // 2:, :, :3] = (200, 10, 10)
    a[10, :40, :3] = (255, 255, 255)    # uma estrela não muda a mediana
    img = QImage(a.data, tex_w, tex_h, tex_w * 4, QImage.Format.Format_RGBA8888).copy()
    ar = gpu._rgba(gpu.ar_por_linha({"noite": img}))
    assert ar.shape[:2] == (tex_h, len(gpu.CEUS_TEMA))
    assert tuple(ar[10, 2, :3]) == (20, 30, 90)
    assert tuple(ar[tex_h - 1, 0, :3]) == (20, 30, 90)  # sem ar: a do horizonte


def test_o_nitido_e_do_tema_e_vai_na_receita():
    assert pc.ler_fundo({"nitido": True}).nitido and not pc.Fundo().nitido
    r = horas.do_tema(dict(horas.RECEITAS["noite"], nuvens=0.0), pc.Fundo(nitido=True), (0.0, 0.0, 1.0),
                      horas.SEM_CHUVA)
    assert r["nitido"] == 1.0 and len(r["nit_nevoa"]) == 4 and r["nit_planos"][0] < r["nit_planos"][1]
    sem = horas.do_tema(dict(horas.RECEITAS["noite"], nuvens=0.0), pc.Fundo(), (0.0, 0.0, 1.0),
                        horas.SEM_CHUVA)
    assert "nitido" not in sem


def test_os_shaders_tem_o_nitido():
    assert "tema_nitido(q, d)" in glsl.CENA and "uniform sampler2D tema_ar" in glsl.CENA
    assert "riscos(" in glsl.FIM and "uniform float nitido" in glsl.LUZ
    assert "nitido < 0.5" in glsl.FUNDO

"""Santuário (SDD specs/santuario, T2): a tabela de textos (``santuario_layout``) e a pintura deles
(``santuario_textos``): tudo dentro da tela e das caixas, em múltiplos de 13 px, com corte "…".
Só a camada dos textos (sem as molduras): nada de arte de terceiros aqui."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtGui import QFontMetrics, QImage, QPainter
from wired import fonts
from wired import santuario_layout as L
from wired import santuario_textos as T

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_check  # noqa: E402


def test_caixas_dentro_da_tela():
    for c in L.CAIXAS.values():
        assert 0 <= c.x0 < c.x1 <= L.MOCK_W, c
        assert 0 <= c.y0 < c.y1 <= L.MOCK_H, c
    for it in (*L.TEXTOS, *L.RADIO_VAZIO, *L.BARRAS, *L.GRAFICOS):
        assert it.caixa in L.CAIXAS


def test_itens_ancorados_na_caixa():
    for it in L.TEXTOS:
        c = L.CAIXAS[it.caixa]
        assert c.y0 <= it.y <= c.y1, it
        if it.chave is None or not it.chave.startswith("eixo."):
            assert c.x0 <= it.x <= c.x1, it


def test_tamanhos_multiplos_de_13_em_qhd():
    for it in L.TEXTOS:
        assert L.px_fonte(it.pontos, 2560) == 13 * it.pontos
    for w in (1920, 3840):
        for p in {it.pontos for it in L.TEXTOS}:
            assert L.px_fonte(p, w) % 13 == 0
            assert L.px_fonte(p, w) >= 13


def test_cores_da_paleta():
    for it in L.TEXTOS:
        assert it.cor in L.PALETA
    for b in L.BARRAS:
        assert b.cor in L.PALETA
    assert L.cor("tx", L.CAIXAS["radio"]) == L.PALETA["cr"]


@pytest.mark.parametrize("tam", [(1920, 1080), (2560, 1440)])
@pytest.mark.parametrize("nome", ["dados_exemplo", "dados_extremos"])
def test_nada_sai_da_caixa(tam, nome):
    assert santuario_check.conferir(*tam, getattr(T, nome)()) == []


def test_pinta_em_px_de_tela_com_fonte_nitida():
    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(4 / 3, 4 / 3)
    regs = T.desenhar(p, 4 / 3, T.dados_extremos())
    p.end()
    textos = [r.texto for r in regs if r.tipo == "texto"]
    assert "23:59" in textos and "土曜日" in textos and "SÁB 26 DEZ 2026" in textos
    assert any(t.endswith("…") for t in textos)  # as manchetes, a música, os eventos
    assert {r.tipo for r in regs} == {"texto", "barra", "grafico", "linha", "ponteiro"}  # o ponteiro do dial


def test_caixas_limita_a_pintura():
    img = QImage(1920, 1080, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    regs = T.desenhar(p, 1.0, T.dados_exemplo(), caixas=["relogio"])
    p.end()
    assert regs and {r.caixa for r in regs} == {"relogio"}


def test_corte_com_reticencias():
    fm = QFontMetrics(fonts.font("pixel", 13))
    s = "NOTÍCIA EXTRAORDINARIAMENTE COMPRIDA"
    assert T._cortar(s, fm, 1000) == s
    c = T._cortar(s, fm, 60)
    assert c.endswith("…") and fm.horizontalAdvance(c) <= 60
    linhas = T._quebrar(s + " DE NOVO E DE NOVO", fm, 100, 2)
    assert len(linhas) == 2 and linhas[-1].endswith("…")
    assert all(fm.horizontalAdvance(x) <= 100 for x in linhas)


def test_sem_glifo_vira_letra_base():
    T.trocas.clear()
    assert T.limpar("PEÑA ¿") == "PENA ?"
    assert T.trocas == ["Ñ", "¿"]
    assert T.sem_glifo("⚡" + T.VS15 + "100%") == ""

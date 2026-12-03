"""O recorte do ambiente e da frente de cima (``hud/tools/santuario_recortes.py``).

Sem a arte inteira, que fica fora do repo: confere o ``ambiente.webp`` gravado e a conta com uma arte
sintética."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("scipy")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud" / "tools"))

import santuario_recortes as sr  # noqa: E402

ESCURO, ALCANCE = 75.0, 45  # luz média (0–255) do contorno; px do meio do vidro até a beira, com folga

#: nome → (x do meio do vidro, y0, y1, lados que dão para o céu)
VIDROS = {
    "atras-dela": (1515, 712, 730, (-1, 1)),
    "escada-esquerda": (1826, 712, 734, (-1,)),
    "alto-esquerda": (993, 300, 340, (-1, 1)),
    "alto-direita": (1543, 300, 340, (-1, 1)),
}


@pytest.fixture(scope="module")
def ambiente() -> np.ndarray:
    return np.asarray(Image.open(sr.AMBIENTE).convert("RGBA"))


@pytest.mark.parametrize("nome", VIDROS)
def test_o_lampiao_acaba_no_contorno_escuro(ambiente, nome):
    """Do meio do vidro para fora, o último trecho opaco é o contorno, não vidro cortado nem céu antigo."""
    x0, y0, y1, lados = VIDROS[nome]
    for y in range(y0, y1):
        for lado in lados:
            faixa = ambiente[y, x0 : x0 + lado * ALCANCE : lado].astype(float)
            transp = np.flatnonzero(faixa[:, 3] < 128)
            assert len(transp), f"y {y}, lado {lado}: não chega ao céu (sobrou fundo antigo?)"
            fim = int(transp[0])
            luz = faixa[fim - 2 : fim, :3].mean(-1)
            assert luz.min() < ESCURO, f"y {y}, lado {lado}: sem contorno em x {x0 + lado * fim} ({luz})"


#: meios de vãos que mostram o céu de verdade (x, y): a grade de cima, a de baixo, as escoras e a treliça
VAOS = ((950, 505), (1277, 505), (1812, 505), (980, 898), (1308, 898), (1627, 898), (1482, 665), (1535, 665),
        (1893, 190), (1900, 225))
#: o que tinha sido comido (x, y): balaústres, planta de cima, planta de baixo, escora, poste e terminal
PECAS = ((924, 505), (1247, 505), (1789, 505), (1875, 345), (1885, 378), (1790, 800), (1792, 668),
         (1500, 845), (1650, 898))


def test_vaos_abertos_e_pecas_inteiras(ambiente):
    assert [p for p in VAOS if ambiente[p[1], p[0], 3] >= 8] == []
    assert [p for p in PECAS if ambiente[p[1], p[0], 3] < 255] == []


def test_as_correntes_da_placa_sairam(ambiente):
    for x0, y0, x1, y1 in sr.TIRAR:  # o anel da redução passa de leve na beira da caixa
        assert ambiente[y0 + 1 : y1, x0:x1, 3].max() < 8
    assert (ambiente[170:174, 1040:1480, 3] == 255).all()  # a viga continua inteira


def test_a_frente_de_cima_e_o_ambiente(ambiente):
    """Pixel a pixel, e sem corte reto: acima do corrimão só entram as plantas."""
    f = np.asarray(Image.open(sr.FRENTE).convert("RGBA"))
    assert np.array_equal(f, sr.frente(ambiente))
    y = sr.CORRIMAO_Y - sr.sp.FRENTE_PADRAO_XY[1]
    assert f[y + 5 :, :, 3].any(0).all() and not f[:y, 420:760, 3][:150].any()
    assert f[430 - 250 - 1, 1900 - 790, 3] == 255  # o vaso grande passa do antigo corte em y 430


def _cena() -> tuple[np.ndarray, np.ndarray]:
    """Céu azul, uma peça de contorno escuro no alto, e a camada com a máscara torta."""
    w, h = sr.QHD
    arte = np.full((h, w, 3), (45, 52, 150), np.uint8)
    arte[280:360, 1200:1240] = (10, 2, 50)
    arte[284:356, 1204:1236] = (250, 200, 160)
    alfa = np.full((h, w), 255, np.uint8)
    alfa[178:540, 840:1960] = 0
    alfa[280:360, 1208:1248] = 255  # 8 px para a direita: come um lado e deixa céu no outro
    return arte, np.dstack([arte, alfa])


def test_conserta_so_dentro_das_aberturas_e_rodar_de_novo_nao_muda():
    arte, torta = _cena()
    torta[700:720, 100:120] = 99  # longe das aberturas: fica como está
    out = sr.consertar(torta, arte)
    peca = np.zeros(sr.QHD[::-1], bool)
    peca[280:360, 1200:1240] = True
    meio = (slice(200, 540), slice(840, 1960))
    assert np.array_equal(out[..., 3][meio] == 255, peca[meio])
    assert np.array_equal(out[peca][:, :3], arte[peca])
    fora = np.ones(sr.QHD[::-1], bool)
    for x0, y0, x1, y1 in sr.ABERTURAS:
        fora[y0 - 4 : y1 + 4, x0 - 4 : x1 + 4] = False
    assert np.array_equal(out[fora], torta[fora])
    assert np.array_equal(sr.consertar(out, arte), out)


def test_tira_a_janela_solta_e_guarda_a_folha():
    arte, torta = _cena()
    arte[400:408, 1300:1308] = (200, 40, 190)  # janela da cidade antiga
    arte[400:408, 1400:1408] = (90, 140, 60)  # folha
    a = sr.consertar(torta, arte)[..., 3]
    assert a[404, 1304] == 0 and a[404, 1404] == 255

"""Refaz o recorte do ``ambiente.webp`` e do ``frente-cima.png`` a partir da arte inteira.

    .venv/bin/python hud/tools/santuario_recortes.py [--fonte DIR] [--gravar]

De onde veio o erro: o alfa do ambiente saiu de uma segunda versão da arte, com o céu em verde, que não cai
em cima da primeira (2 px de desvio na esquerda do quarto, até 13 na direita) e foi realinhada em blocos de
192 px. De um lado de cada peça o recorte come o contorno, do outro sobra uma faixa do céu antigo. Além disso,
os vãos de até 1.500 px do mestre (a grade de baixo, as escoras, a treliça) foram tapados com a cidade antiga.

O conserto não usa a versão verde. O céu é achado na própria arte (``DIR/02-ambiente.jpg``, fora do repo):

- só dentro das duas ``ABERTURAS`` o alfa pode ser transparente;
- é céu o azul **claro** (o contorno das peças é escuro) ligado a uma área grande, ou dentro de um dos
  ``VAOS``. Em ``BRILHOS`` vale também o clarão rosa dos lampiões;
- pedaço solto no meio do céu é janela da cidade antiga e sai, menos o que tem cor de folha ou de madeira;
- ``TIRAR``: a placa "CONDESSA" saiu do HUD, então as correntes que só seguravam a placa viram céu.

As cores são as da arte, reduzidas do mesmo jeito que as camadas (LANCZOS, uma vez, do quadro-mestre): nada é
desenhado. Fora das aberturas (e de ``MARGEM`` px em volta) nenhum pixel muda. Rodar de novo não muda nada.

``frente-cima.png`` (o que passa na frente de quem está no andar de cima) sai do ambiente novo: o guarda-corpo
e a viga inteiros e, acima deles, as ``PLANTAS`` encostadas na grade, que antes eram cortadas em linha reta.

Sem ``--gravar`` só mede. ``santuario_camadas.py`` chama ``consertar`` quando gera o ambiente.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hud"))

from wired import santuario_pontos as sp  # noqa: E402

AMBIENTE = ROOT / "hud" / "images" / "santuario" / "ambiente.webp"
FRENTE = AMBIENTE.with_name("frente-cima.png")
FONTE = Path.home() / "Documentos" / "condessa-pet" / "pixel-art" / "fonte" / "santuario"
ARTE = "02-ambiente.jpg"
QHD = sp.QHD

CEU_G, CEU_B, CEU_AZUL = 24, 95, 45  # o céu e a cidade antigos: G e B acima disto, e B − R também
SOMBRA_G, SOMBRA_B = 19, 88  # nos prédios mais escuros (``PREDIOS``)
FOLHA_B = 122  # nas ``FOLHAS`` o céu é mais claro que isto em B
BRILHO_AZUL = -20  # B − R mínimo no clarão dos lampiões
GRANDE = 9000  # px do mestre: azul claro desta área para cima é céu
VAO = 12  # px do mestre: dentro de ``VAOS`` basta isto
SOLTO = 700  # px do mestre: pedaço solto menor que isto, sem cor de folha ou de madeira, é da cidade antiga
MARGEM = 2  # px QHD: a redução mistura a beira das aberturas

#: (x0, y0, x1, y1) em QHD
ABERTURAS = ((828, 174, 1975, 547), (868, 648, 1848, 922))
BRILHOS = (
    (930, 225, 1060, 385), (1478, 250, 1582, 385),  # os dois do alto
    (1470, 655, 1560, 760), (1770, 690, 1846, 775),  # atrás dela e à esquerda da escada
)
PREDIOS = (
    (900, 466, 1650, 546), (1690, 466, 1862, 546), (920, 874, 1790, 920),  # as grades, fora a planta do meio
    (1460, 830, 1494, 866), (920, 838, 950, 866),  # ao lado da cinta do poste e da planta da esquerda
    (1850, 285, 1905, 449),  # a planta grande da direita
)
#: folha ou raminho escuro, quase da cor do céu
FOLHAS = ((1018, 174, 1046, 204), (1820, 174, 1850, 222))
VAOS: tuple[tuple[int, int, int, int], ...] = (
    (880, 174, 993, 238),  # cerejeira
    (1495, 174, 1537, 222), (1546, 174, 1584, 222),  # o ferro do lampião da direita, fora a haste
    (826, 255, 852, 292),  # entre a parede e o galho da cerejeira
    (1718, 174, 1830, 225),  # galho à direita do estandarte
    (1858, 174, 1975, 285),  # treliça
    (886, 466, 1862, 546),  # grade de cima
    (920, 874, 1642, 920), (1720, 874, 1790, 920),  # grade de baixo, fora o terminal
    (888, 650, 930, 690),  # escora da esquerda
    (1462, 648, 1494, 680), (1528, 648, 1552, 680), (1792, 650, 1822, 675),  # escoras do meio e da direita
    (1722, 840, 1790, 866),  # entre o terminal e a planta
)
TIRAR = ((1060, 176, 1112, 278), (1218, 176, 1322, 278), (1404, 176, 1466, 278))
#: a sombra das correntes na beira de baixo da viga: (x0, x1, de onde copiar), nas linhas ``VIGA``
VIGA = (170, 177)
SOMBRAS = ((1060, 1100, 1100), (1240, 1292, 1188), (1424, 1452, 1452))
#: pedaços pequenos e sem cor de folha que são da cena mesmo: o raminho da viga e a trepadeira da direita
GUARDAR = ((1020, 174, 1046, 202), (1742, 650, 1808, 686))
#: resto da cidade antiga encostado em peça, que a cor sozinha não separa
CIDADE: tuple[tuple[int, int, int, int], ...] = (
    (1070, 440, 1110, 448), (1855, 366, 1866, 376),
    (1751, 654, 1766, 661), (1787, 682, 1797, 691),
)
#: o que se apoia no guarda-corpo de cima e fica na frente de quem passa: contornos folgados (o alfa faz o
#: resto; só na treliça, à direita, e nas paredes é o contorno que separa; a pilastra da direita também
#: tampa)
PLANTAS: tuple[tuple[tuple[int, int], ...], ...] = (
    ((800, 354), (828, 354), (838, 359), (848, 335), (850, 319), (862, 319), (865, 350), (868, 360),
     (885, 349), (912, 349), (912, 362), (884, 385), (900, 385), (926, 405), (926, 418), (914, 425),
     (888, 425), (898, 440), (898, 449), (808, 449), (808, 428), (797, 415), (797, 395), (806, 370)),
    ((1138, 430), (1196, 430), (1196, 449), (1138, 449)),  # o tampo de pedra
    ((1570, 390), (1700, 390), (1700, 449), (1565, 449)),
    ((1835, 278), (1880, 278), (1905, 284), (1912, 290), (1914, 262), (1926, 256), (1930, 262), (1930, 290),
     (1940, 280), (1955, 276), (1965, 285), (1972, 302), (1985, 310), (1985, 240),
     (2006, 240), (2006, 449), (1830, 449), (1830, 425), (1864, 400), (1864, 330), (1878, 306),
     (1878, 297), (1835, 300)),
)
CORRIMAO_Y = 447  # daqui para baixo a frente é a faixa inteira: guarda-corpo, vasos e viga


def _dentro(forma: tuple[int, int], caixas) -> np.ndarray:
    m = np.zeros(forma, bool)
    ky, kx = forma[0] / QHD[1], forma[1] / QHD[0]  # o mestre não é 16:9: as duas escalas são diferentes
    for x0, y0, x1, y1 in caixas:
        m[round(y0 * ky) : round(y1 * ky), round(x0 * kx) : round(x1 * kx)] = True
    return m


def ceu(arte: np.ndarray) -> np.ndarray:
    """O céu da ``arte`` (quadro-mestre, RGB): True = transparente."""
    r, g, b = (arte[..., c].astype(np.int16) for c in range(3))
    forma = arte.shape[:2]
    aberto = _dentro(forma, ABERTURAS)
    azul = np.where(_dentro(forma, BRILHOS), b - r > BRILHO_AZUL, b - r > CEU_AZUL)
    predio = _dentro(forma, PREDIOS)
    claro = (g > np.where(predio, SOMBRA_G, CEU_G)) & (b > np.where(predio, SOMBRA_B, CEU_B)) & azul & aberto
    claro &= (b > FOLHA_B) | ~_dentro(forma, FOLHAS)
    rot, n = ndimage.label(claro)
    fora = (np.bincount(rot.ravel(), minlength=n + 1) >= GRANDE)[rot] & claro
    rot, n = ndimage.label(claro & _dentro(forma, VAOS))
    fora |= (np.bincount(rot.ravel(), minlength=n + 1) >= VAO)[rot] & (rot > 0)
    fora |= _dentro(forma, (*TIRAR, *CIDADE))
    # os pedaços soltos: janela e antena da cidade saem; folha e madeira (verde ou laranja) ficam
    rot, n = ndimage.label(~fora)
    quente = ((g > b * 0.8) | (r > b * 1.25)) & (g + r > 110) & ~fora
    area = np.bincount(rot.ravel(), minlength=n + 1)
    peca = np.bincount(rot.ravel(), weights=quente.ravel(), minlength=n + 1) >= np.maximum(6, area * 0.08)
    guarda = np.unique(rot[_dentro(forma, GUARDAR)])
    peca[guarda] = True
    sai = (area < SOLTO) & ~peca
    sai[0] = False
    return fora | sai[rot]


def consertar(rgba: np.ndarray, arte: np.ndarray) -> np.ndarray:
    """``rgba`` (a camada em QHD) com as ``ABERTURAS`` recortadas de novo a partir da ``arte``."""
    alfa = np.where(ceu(arte), 0, 255).astype(np.uint8)
    nova = np.asarray(Image.fromarray(np.dstack([arte, alfa])).resize(QHD, Image.Resampling.LANCZOS))
    out = rgba.copy()
    for x0, y0, x1, y1 in ABERTURAS:
        f = (slice(y0 - MARGEM, y1 + MARGEM), slice(x0 - MARGEM, x1 + MARGEM))
        out[f] = nova[f]
    y0, y1 = VIGA
    for x0, x1, de in SOMBRAS:
        out[y0:y1, x0:x1] = out[y0:y1, de : de + x1 - x0].copy()
    return out


def plantas(forma: tuple[int, int], canto: tuple[int, int]) -> np.ndarray:
    """Onde estão as ``PLANTAS`` num recorte de tamanho ``forma`` (altura, largura) com o ``canto`` em QHD."""
    m = Image.new("1", forma[::-1])
    for p in PLANTAS:
        ImageDraw.Draw(m).polygon([(x - canto[0], y - canto[1]) for x, y in p], fill=1)
    return np.array(m)


def frente(rgba: np.ndarray) -> np.ndarray:
    """``frente-cima.png``, tirada do ambiente ``rgba``."""
    (x, y), (w, h) = sp.FRENTE_PADRAO_XY, sp.FRENTE_PADRAO_TAM
    out = rgba[y : y + h, x : x + w].copy()
    fica = plantas((h, w), (x, y))
    fica[CORRIMAO_Y - y :] = True
    out[~fica] = 0
    return out


def abrir_arte(pasta: Path) -> np.ndarray:
    caminho = pasta / ARTE
    if not caminho.exists():
        raise SystemExit(f"falta a arte inteira do ambiente: {caminho}")
    return np.asarray(Image.open(caminho).convert("RGB"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fonte", type=Path, default=FONTE)
    ap.add_argument("--gravar", action="store_true")
    a = ap.parse_args()
    antes = np.asarray(Image.open(AMBIENTE).convert("RGBA"))
    nova = consertar(antes, abrir_arte(a.fonte))
    visivel = (antes[..., 3] > 0) | (nova[..., 3] > 0)
    muda = (antes != nova).any(-1) & visivel
    ys, xs = np.nonzero(muda)
    onde = f", x {xs.min()}..{xs.max()}, y {ys.min()}..{ys.max()}" if len(xs) else ""
    print(f"ambiente: {muda.sum()} px mudam{onde}")
    print("  viram céu:", int(((antes[..., 3] >= 128) & (nova[..., 3] < 128)).sum()))
    print("  voltam da arte:", int(((antes[..., 3] < 128) & (nova[..., 3] >= 128)).sum()))
    if a.gravar:
        Image.fromarray(nova).save(AMBIENTE, "WEBP", lossless=True, quality=100, method=6, exact=True)
        Image.fromarray(frente(nova)).save(FRENTE, optimize=True)
        print("gravados", AMBIENTE.name, "e", FRENTE.name, "(refaça os mapas: santuario_profundidade.py)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

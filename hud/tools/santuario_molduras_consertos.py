"""Conserta os defeitos de recorte da camada das molduras e põe a moldura do relógio (2026-12-03).

    .venv/bin/python hud/tools/santuario_molduras_consertos.py SAIDA.webp [--entrada molduras.webp]
        [--fonte DIR] [--papel ANTIGO.png NOVO.png]

Grava uma **cópia** 1:1 e confere, no arquivo gravado, que nada mudou fora das regiões de ``CONSERTOS``.
Um conserto por defeito (os números são os da auditoria do cenário):

- ``card`` (10, 23, 28, 29, 30): o card da rádio vem de novo da arte-fonte, alinhado com ela; o papel liso
  fica onde estava (o desenho preso nele é de terceiros e nunca entra no repo);
- ``correntes`` (24): as quatro correntes entre o UNIT SPEC e o card, com elos da corrente da placa antiga;
- ``gato`` (12): as orelhas inteiras no logo;
- ``rodape`` (25): a linha rosa até o fim e a faixa dura sobre a flor;
- ``rede`` (26): os restos do título apagado na placa do NETWORK;
- ``relogio`` (D2 de ``specs/hud-graficos/DECISOES.md``): a moldura do LEARNING alargada, em volta do relógio.

``--papel`` recorta pela folha o papel original que o Pedro guarda fora do repo (RGBA); nunca aponte para
dentro do repositório.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HUD = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HUD), str(HUD / "tools")]

import santuario_camadas as camadas  # noqa: E402
from wired import santuario  # noqa: E402

FONTE = camadas.FONTE.parent
QHD = camadas.QHD
Regiao = tuple[int, int, int, int]  # x0, y0, x1, y1 (x1 e y1 de fora)


def _fonte(pasta: Path, nome: str) -> np.ndarray:
    return np.asarray(Image.open(pasta / nome).convert("RGB").resize(QHD, Image.Resampling.LANCZOS))


# ------------------------------------------------------------------ o card da rádio

CARD = (2081, 597, 2540, 914)  # o contorno escuro por fora da madeira
CARD_FORA = (2070, 586, 2545, 937)  # o que sobrou de outra versão da arte em volta some
CHANFRO = (6, 5, 4, 3, 2, 1)  # px de fora da silhueta em cada linha a partir do canto
MONTANTES = ((624, 753), (780, 881))  # linhas em que o montante é 2 px mais fino que as cantoneiras
CONTORNO_COR = (20, 6, 42)
PAPEL = (*camadas.papel_qhd()[:2], camadas.papel_qhd()[0] + camadas.papel_qhd()[2],
         camadas.papel_qhd()[1] + camadas.papel_qhd()[3])


def silhueta_card() -> np.ndarray:
    """Máscara do card (com o contorno) no quadro inteiro."""
    x0, y0, x1, y1 = CARD
    s = np.zeros((QHD[1], QHD[0]), bool)
    s[y0:y1, x0:x1] = True
    for i, c in enumerate(CHANFRO):
        for y in (y0 + i, y1 - 1 - i):
            s[y, x0:x0 + c] = s[y, x1 - c:x1] = False
    for a, b in MONTANTES:
        s[a:b, x0:x0 + 2] = False
    return s


def silhueta_papel(rgb: np.ndarray, pregos: bool = True) -> np.ndarray:
    """A folha, os pregos (se ``pregos``) e o contorno escuro dela no recorte ``rgb`` do papel."""
    folha, _ = camadas.mascara_papel(rgb.astype(np.float64))
    claro = ndimage.binary_opening(rgb.mean(-1) > camadas.CLARO, iterations=1)
    rot, n = ndimage.label(claro)
    maior = rot == 1 + int(np.argmax(ndimage.sum(claro, rot, range(1, n + 1))))
    tudo = ndimage.binary_fill_holes(ndimage.binary_closing(maior | folha, iterations=2) | maior | folha)
    perto = ndimage.binary_dilation(tudo, iterations=3)
    if not pregos:
        return perto
    # os pregos passam do claro da folha: vão também o contorno escuro e o rosado deles (a madeira é parda)
    ys, xs = np.nonzero(folha)
    yy, xx = np.mgrid[:folha.shape[0], :folha.shape[1]]
    prego = np.zeros_like(folha)
    for cy in (ys.min(), ys.max()):
        for cx in (xs.min(), xs.max()):
            prego |= (yy - cy) ** 2 + (xx - cx) ** 2 <= 20**2
    lum = rgb.mean(-1)
    escuro = prego & ((lum < 40) | ((lum > 55) & (rgb[..., 2] > .8 * rgb[..., 0])))
    rot, _ = ndimage.label(perto | escuro)
    return rot == rot[rgb.shape[0] // 2, rgb.shape[1] // 2]


def cobrir(rec: np.ndarray, m: np.ndarray) -> None:
    """Cada pixel de ``m`` vira o espelho dele na beira mais próxima de ``m`` (na linha ou na coluna)."""
    h, w = m.shape
    ys, xs = np.nonzero(m)
    melhor = np.full(len(ys), 10**6)
    fy, fx = ys.copy(), xs.copy()
    for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        d, y, x = np.ones(len(ys), int), ys + dy, xs + dx
        andando = np.ones(len(ys), bool)
        while andando.any():
            dentro = (y >= 0) & (y < h) & (x >= 0) & (x < w)
            andando &= dentro & m[np.clip(y, 0, h - 1), np.clip(x, 0, w - 1)]
            d[andando] += 1
            y, x = ys + dy * d, xs + dx * d
        y, x = ys + dy * (2 * d - 1), xs + dx * (2 * d - 1)
        ok = (y >= 0) & (y < h) & (x >= 0) & (x < w) & (d < melhor)
        ok[ok] &= ~m[y[ok], x[ok]]
        melhor[ok], fy[ok], fx[ok] = d[ok], y[ok], x[ok]
    falta = melhor == 10**6  # o meio, longe das quatro beiras: uma cor só, escondida pelo papel liso
    rec[ys, xs] = rec[fy, fx]
    rec[ys[falta], xs[falta]] = np.median(rec[~m], axis=0).astype(np.uint8)


def card(a: np.ndarray, pasta: Path) -> None:
    c = _fonte(pasta, "07-card-limpo.jpg")
    x0, y0, x1, y1 = CARD_FORA
    xs = np.arange(x0, x1)
    # a arte foi redesenhada com a tábua uns px mais estreita: 3 colunas de dentro caem fora
    desvio = 19 + (xs >= 2215) + (xs >= 2262) + (xs >= 2275)
    ys = np.arange(y0, y1)
    novo = c[(ys + 2)[:, None], np.clip(xs + desvio, 0, QHD[0] - 1)[None]].copy()
    # o papel da arte-fonte (desenho de terceiros) sai inteiro
    px0, py0, px1, py1 = PAPEL
    fx0, fy0 = px0 - 20 - x0, py0 - 20 - y0
    rec = novo[fy0:py1 + 20 - y0, fx0:px1 + 20 - x0]
    cobrir(rec, ndimage.binary_dilation(silhueta_papel(rec.copy(), pregos=False), iterations=8))
    antes = a[py0:py1, px0:px1].copy()
    s = silhueta_card()
    dentro = ndimage.binary_erosion(s, structure=np.ones((3, 3)), iterations=2)
    sub = s[y0:y1, x0:x1]
    anel = sub & ~dentro[y0:y1, x0:x1]
    novo[anel] = np.minimum(novo[anel], np.array(CONTORNO_COR, np.uint8))
    vale = np.ones_like(sub)
    vale[:CARD[1] - y0] = False  # a faixa das correntes é de outro conserto
    bloco = a[y0:y1, x0:x1]
    bloco[vale] = 0
    bloco[sub, :3] = novo[sub]
    bloco[sub, 3] = 255
    m = silhueta_papel(antes[..., :3])
    a[py0:py1, px0:px1][m] = antes[m]


# ------------------------------------------------------------------ as correntes do card

CORRENTES = (2105, 2181, 2441, 2515)  # o centro de cada uma
CORRENTE_Y = (566, 598)  # do contorno de baixo do UNIT SPEC ao do card
ELO = (1064, 201, 1098)  # x0, y0, x1 do pedaço copiado da corrente da placa antiga (a arte-fonte das camadas)


def correntes(a: np.ndarray, pasta: Path) -> None:
    f = np.asarray(Image.open(pasta / "camadas" / "3-molduras.png").convert("RGBA"))
    (y0, y1), (ex, ey, ex1) = CORRENTE_Y, ELO
    elo = f[ey:ey + y1 - y0, ex:ex1].copy()
    r, g, b = (elo[..., i].astype(int) for i in range(3))
    elo[(b > 85) & (b - r > 45)] = 0  # o céu preso nos vãos do elo
    elo[elo[..., 3] < 128] = 0
    for cx in CORRENTES:
        x0 = cx - (ex1 - ex) // 2
        faixa = a[y0 + 1:CARD[1], cx - 22:cx + 22]
        faixa[:] = 0
        alvo = a[y0:y1, x0:x0 + ex1 - ex]
        m = (elo[..., 3] > 0) & (alvo[..., 3] < 255)
        alvo[m] = elo[m]


# ------------------------------------------------------------------ o logo do gato

GATO = (48, 18, 144, 47)


def gato(a: np.ndarray, pasta: Path) -> None:
    """O miolo acima da emenda (y 47), por dentro do traço rosa, vem do original (5 px mais baixo)."""
    o = _fonte(pasta, "00-original.png")
    x0, y0, x1, y1 = GATO
    alvo = a[y0:y1, x0:x1]
    r, g = alvo[..., 0].astype(int), alvo[..., 1].astype(int)
    rot, _ = ndimage.label(~((r > 110) & (r > 1.6 * g)))
    dentro = rot == rot[42 - y0, 64 - x0]
    alvo[dentro, :3] = o[y0 + 5:y1 + 5, x0:x1][dentro]


# ------------------------------------------------------------------ o rodapé

RODAPE = (2496, 1256, 2560, 1394)
LINHA = (1384, 1392)
BEIRA = 2


def rodape(a: np.ndarray, pasta: Path) -> None:
    """A linha rosa segue até a borda da tela (a coluna 2490 dela, repetida) e a faixa dura sobre a flor sai:
    só as ``BEIRA`` colunas da beira ficam, com os pixels do ambiente, para o paralaxe não descobrir nada."""
    del pasta
    amb = np.asarray(Image.open(santuario.AMBIENTE_PATH).convert("RGBA"))
    a[RODAPE[1]:LINHA[0], 2550:QHD[0]] = 0
    a[LINHA[0]:LINHA[1], 2496:QHD[0]] = a[LINHA[0]:LINHA[1], 2490][:, None]
    beira = np.s_[RODAPE[1]:LINHA[1], QHD[0] - BEIRA:QHD[0]]
    cima = Image.alpha_composite(Image.fromarray(amb[beira].copy()), Image.fromarray(a[beira].copy()))
    a[beira] = np.asarray(cima)


# ------------------------------------------------------------------ a placa do NETWORK

REDE = (54, 1054, 702, 1095)
# (x0, y0, x1, y1) do que é repintado e as colunas de onde vem o tom de cada linha (a mediana)
REDE_PARTES = (((54, 1054, 202, 1095), (56, 200)), ((204, 1054, 325, 1078), (325, 333)))
REDE_SOMBRA = (206, 1078, 325, 1083)  # a sombra em cima da linha rosa do rebaixo
REDE_PONTOS = (636, 1056, 702, 1081)  # aqui só os traços soltos saem; o fundo e a hera ficam


def rede(a: np.ndarray, pasta: Path) -> None:
    del pasta
    for (x0, y0, x1, y1), (c0, c1) in REDE_PARTES:
        a[y0:y1, x0:x1, :3] = np.median(a[y0:y1, c0:c1, :3], axis=1).astype(np.uint8)[:, None]
    x0, y0, x1, y1 = REDE_SOMBRA
    a[y0:y1, x0:x1, :3] = a[y0 - 1, x0, :3]
    x0, y0, x1, y1 = REDE_PONTOS
    rec = a[y0:y1, x0:x1, :3]
    fundo = np.median(rec, axis=1)[:, None]
    solto = ndimage.binary_dilation(rec.max(-1) > fundo.max(-1) + 12, structure=np.ones((3, 3)))
    rec[solto] = np.broadcast_to(fundo, rec.shape)[solto]


# ------------------------------------------------------------------ a moldura do relógio

RELOGIO = (2046, 15, 2540, 143)
LEARNING = (1633, 15, 2033, 143)
ESQ, DIR = 32, 30  # px das pontas do LEARNING copiadas como estão
# o meio liso dele (sem o livro e sem a mancha da parede): vai, volta espelhado e segue, sem emenda
MEIO = ((1740, 1935, 1), (1828, 1935, -1), (1828, 1958, 1))


def relogio(a: np.ndarray, pasta: Path) -> None:
    del pasta
    x0, y0, x1, y1 = LEARNING
    f = a[y0:y1].copy()
    esq, dir_ = f[:, x0:x0 + ESQ].copy(), f[:, x1 - DIR:x1].copy()
    # os losangos da emenda com o cabeçalho saem: o montante liso ao lado deles
    esq[52 - y0:125 - y0, :13] = np.median(esq[44 - y0:52 - y0, :13], axis=0).astype(np.uint8)
    meio = np.concatenate([f[:, p:q][:, ::d] for p, q, d in MEIO], axis=1)
    # a parede de dentro clareia em degraus até o tom do meio
    for k in range(8):
        t = (k + 1) / 9
        c = esq[37 - y0:123 - y0, ESQ - 8 + k]
        c[:] = np.rint(c * (1 - t) + meio[37 - y0:123 - y0, 0] * t)
    r, b = dir_[..., 0].astype(int), dir_[..., 2].astype(int)
    viga = r > b  # a ponta da viga marrom atrás do canto do LEARNING
    viga[20:] = False
    dir_[viga, :3] = CONTORNO_COR
    nova = np.concatenate([esq, meio, dir_], axis=1)
    rx0, ry0, rx1, ry1 = RELOGIO
    alvo = a[ry0:ry1, rx0:rx1]
    s = np.ones(alvo.shape[:2], bool)
    for i, c in enumerate(CHANFRO):
        for y in (i, -1 - i):
            s[y, :c] = s[y, -c:] = False
    anel = s & ~ndimage.binary_erosion(s, structure=np.ones((3, 3)), iterations=2)
    nova[anel, :3] = np.minimum(nova[anel, :3], np.array(CONTORNO_COR, np.uint8))
    r, g, b = (alvo[..., i].astype(int) for i in range(3))
    planta = ((g > .8 * b) & (g > 35)) | ((r > 200) & (b > 120) & (g < 130))
    planta[:128 - ry0] = False  # a hera e o enfeite do rodapé ficam por cima da moldura
    alvo[s & ~planta] = nova[s & ~planta]


CONSERTOS: tuple[tuple[str, Callable[[np.ndarray, Path], None], tuple[Regiao, ...]], ...] = (
    ("card", card, (CARD_FORA,)),
    ("correntes", correntes, tuple((c - 22, CORRENTE_Y[0], c + 22, CORRENTE_Y[1]) for c in CORRENTES)),
    ("gato", gato, (GATO,)),
    ("rodape", rodape, (RODAPE,)),
    ("rede", rede, (REDE,)),
    ("relogio", relogio, (RELOGIO,)),
)


def fora(a: np.ndarray, b: np.ndarray, regioes: tuple[Regiao, ...]) -> tuple[int, int]:
    """(pixels mudados dentro das regiões, mudados fora delas)."""
    d = (a != b).any(axis=2)
    total = int(d.sum())
    for x0, y0, x1, y1 in regioes:
        d[y0:y1, x0:x1] = False
    return total - int(d.sum()), int(d.sum())


def consertar(a: np.ndarray, pasta: Path) -> tuple[np.ndarray, dict[str, int]]:
    out, conta = a.copy(), {}
    for nome, f, regioes in CONSERTOS:
        antes = out.copy()
        f(out, pasta)
        conta[nome], sobra = fora(antes, out, regioes)
        if sobra:
            raise SystemExit(f"{nome}: {sobra} px mudados fora da região")
    return out, conta


def recortar_papel(origem: Path, destino: Path) -> None:
    img = np.asarray(Image.open(origem).convert("RGBA")).copy()
    img[~silhueta_papel(img[..., :3])] = 0
    Image.fromarray(img).save(destino)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("saida", type=Path)
    ap.add_argument("--entrada", type=Path, default=santuario.MOLDURAS_PATH)
    ap.add_argument("--fonte", type=Path, default=FONTE, help="pasta das artes-fonte (fora do repo)")
    ap.add_argument("--papel", type=Path, nargs=2, metavar=("ANTIGO", "NOVO"))
    op = ap.parse_args(argv)
    if op.saida.resolve() == op.entrada.resolve():
        raise SystemExit("grave numa cópia: a saída é a própria entrada")
    a = np.asarray(Image.open(op.entrada).convert("RGBA"))
    b, conta = consertar(a, op.fonte)
    Image.fromarray(b).save(op.saida, "WEBP", lossless=True, quality=100, method=6, exact=True)
    if not (np.asarray(Image.open(op.saida).convert("RGBA")) == b).all():
        raise SystemExit("a cópia gravada não confere")
    print(" ".join(f"{n}={v}" for n, v in conta.items()), "fora=0")
    if op.papel:
        recortar_papel(*op.papel)
    return 0


if __name__ == "__main__":
    sys.exit(main())

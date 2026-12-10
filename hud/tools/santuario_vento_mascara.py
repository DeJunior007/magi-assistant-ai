"""A máscara do vento (``mapa-vento.png``, ``wired.santuario_vento``): qual peça é dona de cada px do recorte
das texturas da GPU, tirada da própria arte do ``ambiente``. Roda uma vez (o HUD só lê o PNG: o python do
sistema não tem o scipy)::

    nice -n 19 .venv/bin/python -I hud/tools/santuario_vento_mascara.py [--previa PASTA]

- **estandarte**: contra o céu, tudo o que é opaco, ligado ao meio do pano;
- **lanternas**: as de cima, contra o céu, pelo alfa (a haste numa faixa estreita); as de baixo, contra a
  coluna roxa, pela silhueta simétrica (em cada linha, do meio para os lados até a cor da coluna; vale o
  lado mais curto, alisado na vertical);
- **fios** (W2): os da viga do piso de cima, tudo o que é opaco na caixa;
- **vasos**: o verde das folhas dá a copa, fechada (o que aparece entre as folhas anda junto, para a folha não
  rasgar); a boca do vaso fica.

Também o ``mapa-vento-musgo.png`` (W2): o musgo pendurado nas molduras, tufo a tufo.

Com ``--previa`` grava, por peça, o recorte e a máscara por cima em verde.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HUD = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HUD)]

from wired import santuario  # noqa: E402
from wired import santuario_vento as sv  # noqa: E402


def _lum(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def _componente(m: np.ndarray, semente: tuple[int, int]) -> np.ndarray:
    """O pedaço de ``m`` ligado à ``semente`` (y, x); sem ela em ``m``, o maior pedaço."""
    rot, n = ndimage.label(m, structure=np.ones((3, 3), bool))
    if n == 0:
        return m
    k = rot[semente]
    if k == 0:
        k = int(np.argmax(np.bincount(rot.ravel())[1:])) + 1
    return rot == k


def _peca(o: sv.Balanco, rgba: np.ndarray) -> np.ndarray:
    """A máscara de uma peça dentro da caixa dela (``rgba``: o recorte da caixa, alfa pré-multiplicado)."""
    a = rgba[..., 3].astype(np.float32)
    rgb = rgba[..., :3].astype(np.float32) * (255.0 / np.maximum(a, 1.0))[..., None]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    opaco = a > 40
    h, w = a.shape
    if o.nome.startswith("fio-"):
        # os fios da viga, contra a abertura: tudo o que é opaco na caixa (as pontinhas soltas também; a caixa
        # já fica abaixo da viga e longe da mão-francesa)
        return opaco
    if o.tipo == "pano":
        # o pano e a barra estão contra o céu: tudo o que é opaco, ligado ao meio do pano
        return _componente(opaco, (h // 2, w // 2))
    if o.tipo == "pendulo":
        return _lanterna_mascara(o, rgb, opaco)
    if o.tipo == "galho":  # a copa rosa da sakura, fechada (o céu e a parede entre os cachos ficam)
        rosa = opaco & (r > g + 45) & (b > g + 25) & (_lum(rgb) > 55)
        rosa = ndimage.binary_opening(rosa, np.ones((2, 2), bool))
        disco = np.hypot(*np.mgrid[-3:4, -3:4]) <= 3.2
        m = ndimage.binary_closing(np.pad(rosa, 4), disco)[4:-4, 4:-4]
        return (ndimage.binary_fill_holes(m) | ndimage.binary_dilation(rosa)) & opaco
    if o.nome.startswith("canto-"):  # as flores (rosa, roxas) e as folhas vivas contra a parede apagada
        mx, mn = rgb.max(-1), rgb.min(-1)
        viva = opaco & (mx - mn > 85) & (mx > 125)
        folha = opaco & (((g > b + 5) & (g > r * 0.72)) | ((g > r + 8) & (_lum(rgb) > 30)))
        m0 = ndimage.binary_opening(viva | folha, np.ones((2, 2), bool))
        rot, n = ndimage.label(m0, structure=np.ones((3, 3), bool))  # sem os pingos de musgo na parede
        if n:
            tam = np.bincount(rot.ravel())
            m0 &= (tam >= 40)[rot]
        disco = np.hypot(*np.mgrid[-3:4, -3:4]) <= 3.2
        m = ndimage.binary_closing(np.pad(m0, 4), disco)[4:-4, 4:-4]
        m = (ndimage.binary_fill_holes(m) | ndimage.binary_dilation(m0)) & opaco
        m[-3:] = False
        return m
    # planta: o verde das folhas (oliva, amarelado, e o lado da sombra, verde-azulado) dá a copa; a copa
    # inteira anda junta (o que aparece entre as folhas também), para a folha não rasgar em pedaços
    folha = opaco & (((g > b + 5) & (g > r * 0.72)) | ((g > r + 8) & (_lum(rgb) > 30)))
    folha = ndimage.binary_opening(folha, np.ones((2, 2), bool))
    roxo = (b > g + 18) & (b > r * 0.85)  # a parede e a coluna de trás
    quente = (r > b + 15) & (r > g)  # os talos e as pontas avermelhadas
    m0 = (folha | (ndimage.binary_dilation(folha, iterations=3) & opaco & ~roxo)
          | (ndimage.binary_dilation(folha, iterations=6) & quente))
    disco = np.hypot(*np.mgrid[-4:5, -4:5]) <= 4.2
    copa = ndimage.binary_closing(np.pad(m0, 5), disco)[5:-5, 5:-5]
    copa = ndimage.binary_fill_holes(copa) | ndimage.binary_dilation(folha, iterations=1)
    m = copa & opaco
    m[-3:] = False  # a boca do vaso não anda
    return m


def _lanterna_mascara(o: sv.Balanco, rgb: np.ndarray, opaco: np.ndarray) -> np.ndarray:
    """A lanterna. Contra o céu (as de cima), o que é opaco, ligado ao corpo. Contra a coluna, a silhueta
    simétrica: em cada linha, do meio para os lados até o primeiro par de px da cor da coluna (roxo), e
    vale o lado mais curto (a coluna escura vaza de um lado só), alisado na vertical."""
    h, w = opaco.shape
    gx = o.pivo[0] - o.caixa[0]
    corpo = max(4, int(o.comp) - 6)  # acima disto é só a haste: no máximo 4 px para cada lado
    if (~opaco).mean() > 0.4:
        m = opaco.copy()
        m[:corpo, : max(0, gx - 5)] = False
        m[:corpo, gx + 6:] = False
        return _componente(m, (int(h * 0.75), gx))
    r, b = rgb[..., 0], rgb[..., 2]
    lum = _lum(rgb)
    coluna = (b > r + 8) & (lum > 24) | ~opaco
    meia = np.zeros(h, np.float32)
    for y in range(h):
        lados = []
        for passo in (-1, 1):
            x, falhas, ate = gx, 0, 0
            while 0 <= x < w and abs(x - gx) <= (4 if y < corpo else w):
                if coluna[y, x]:
                    falhas += 1
                    if falhas >= 2:
                        break
                else:
                    falhas, ate = 0, abs(x - gx)
                x += passo
            lados.append(ate)
        meia[y] = min(lados)
    meia = ndimage.median_filter(meia, size=7, mode="nearest")
    meia[: corpo] = np.minimum(meia[: corpo], 3)
    # o fim: a última linha com corpo (o pingente afina e some)
    xs = np.abs(np.arange(w) - gx)[None, :]
    m = (xs <= meia[:, None]) & opaco
    m[:, gx] |= opaco[:, gx]
    return m


def mascara(amb: np.ndarray, objs: tuple[sv.Balanco, ...] | None = None) -> np.ndarray:
    """``amb``: o ambiente no recorte ``TEX`` (h, w, 4, RGBA pré-multiplicado). Devolve (h, w) uint8: o
    índice + 1 da peça dona de cada px (0 = parado). Uma peça nunca toma px de outra que veio antes."""
    objs = sv.objetos() if objs is None else objs
    out = np.zeros(amb.shape[:2], np.uint8)
    for k, o in enumerate(objs):
        x, y, w, h = o.caixa
        x, y = x - sv.TEX[0], y - sv.TEX[1]
        m = _peca(o, amb[y: y + h, x: x + w])
        alvo = out[y: y + h, x: x + w]
        alvo[m & (alvo == 0)] = k + 1
    return out


def mascara_canto(amb: np.ndarray) -> np.ndarray:
    """``amb``: o ambiente no recorte ``CANTO``. O mesmo que ``mascara``, para as flores do canto."""
    out = np.zeros(amb.shape[:2], np.uint8)
    for k, o in enumerate(sv.canto()):
        x, y, w, h = o.caixa
        x, y = x - sv.CANTO[0], y - sv.CANTO[1]
        m = _peca(o, amb[y: y + h, x: x + w])
        alvo = out[y: y + h, x: x + w]
        alvo[m & (alvo == 0)] = k + 1
    return out


def mascara_musgo(mold: np.ndarray) -> np.ndarray:
    """``mold``: as molduras inteiras (h, w, 4, RGBA reto). O musgo de cada tufo de ``musgo()``: o verde (o
    claro e o escuro dos fiapos) sobre a moldura opaca, sem a linha de cima (presa) e só onde a moldura em
    volta é opaca (o buraco vira a moldura)."""
    out = np.zeros(mold.shape[:2], np.uint8)
    for k, o in enumerate(sv.musgo()):
        x, y, w, h = o.caixa
        c = mold[y: y + h, x: x + w].astype(np.float32)
        r, g, b, a = c[..., 0], c[..., 1], c[..., 2], c[..., 3]
        opaco = a > 250
        verde = opaco & (g > r + 4) & (g > b - 6) & (_lum(c[..., :3]) > 22)
        verde = ndimage.binary_opening(verde, np.ones((2, 2), bool))
        m = ndimage.binary_closing(np.pad(verde, 2), np.ones((3, 3), bool))[2:-2, 2:-2] & opaco
        m[:2] = False
        # a moldura em volta (a folga dos lados) precisa ser opaca para tapar o buraco
        x0, x1 = max(0, x - sv.FOLGA), min(mold.shape[1], x + w + sv.FOLGA)
        if (mold[y: y + h, x0:x1, 3] <= 250).any():
            m &= ndimage.binary_erosion(mold[y: y + h, x: x + w, 3] > 250, iterations=sv.FOLGA)
        alvo = out[y: y + h, x: x + w]
        alvo[m & (alvo == 0)] = k + 1
    return out


def ambiente(recorte: tuple[int, int, int, int] = sv.TEX) -> np.ndarray:
    """O ambiente no ``recorte`` (padrão o ``TEX``), RGBA com o alfa pré-multiplicado (como a GPU o
    recebe)."""
    x, y, w, h = recorte
    a = np.asarray(Image.open(santuario.SANTUARIO_DIR / "ambiente.webp").convert("RGBA"), np.float32)
    a = a[y: y + h, x: x + w]
    a[..., :3] *= a[..., 3:4] / 255.0
    return np.round(a).astype(np.uint8)


def previa(amb: np.ndarray, dono: np.ndarray, pasta: Path, objs=None, recorte=sv.TEX) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    for k, o in enumerate(sv.objetos() if objs is None else objs):
        x, y, w, h = o.caixa
        x, y = x - recorte[0], y - recorte[1]
        c = amb[y: y + h, x: x + w].astype(np.float32)
        al = c[..., 3:4] / 255.0
        rgb = c[..., :3] + np.array([0, 90, 140], np.float32) * (1 - al)
        ov = rgb.copy()
        m = dono[y: y + h, x: x + w] == k + 1
        ov[m] = ov[m] * 0.45 + np.array([0, 255, 0]) * 0.55
        im = Image.fromarray(np.concatenate([rgb, ov], 1).clip(0, 255).astype(np.uint8))
        im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(pasta / f"{k:02d}-{o.nome}.png")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--previa", type=Path)
    args = ap.parse_args()
    amb = ambiente()
    dono = mascara(amb)
    destino = santuario.SANTUARIO_DIR / sv.MAPA
    Image.fromarray(dono, "L").save(destino, optimize=True)
    print(destino, {o.nome: int((dono == k + 1).sum()) for k, o in enumerate(sv.objetos())})
    amb_c = ambiente(sv.CANTO)
    dono_c = mascara_canto(amb_c)
    destino = santuario.SANTUARIO_DIR / sv.MAPA_CANTO
    Image.fromarray(dono_c, "L").save(destino, optimize=True)
    print(destino, {o.nome: int((dono_c == k + 1).sum()) for k, o in enumerate(sv.canto())})
    mold = np.asarray(Image.open(santuario.SANTUARIO_DIR / "molduras.webp").convert("RGBA"))
    dono_m = mascara_musgo(mold)
    destino = santuario.SANTUARIO_DIR / sv.MAPA_MUSGO
    Image.fromarray(dono_m, "L").save(destino, optimize=True)
    print(destino, {o.nome: int((dono_m == k + 1).sum()) for k, o in enumerate(sv.musgo())})
    if args.previa:
        pre = mold.astype(np.float32)
        pre[..., :3] *= pre[..., 3:4] / 255.0
        previa(np.round(pre).astype(np.uint8), dono_m, args.previa / "musgo", sv.musgo(), (0, 0, *sv.REF))
        previa(amb, dono, args.previa)
        previa(amb_c, dono_c, args.previa / "canto", sv.canto(), sv.CANTO)
    return 0


if __name__ == "__main__":
    sys.exit(main())

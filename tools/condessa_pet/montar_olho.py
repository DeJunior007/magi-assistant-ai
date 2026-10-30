"""Atlas do rosto 2D da Condessa (pet B3a).

O rosto 3D é liso; olhos, sobrancelhas e boca são camadas 2D trocáveis (estilo K-Pop Demon
Hunters). Este script recorta as camadas das fichas `concepts/condessa-pet/08,10,12..16`, tira o
fundo cinza (alfa com borda suave), alinha tudo pelo centro da íris, recolore para a paleta e
desenha por código a esclera, as sobrancelhas e a boca M/B/P. Saída: PNGs 512² com alfa (olho
direito; o esquerdo é espelho em runtime), `atlas.png` + `atlas.json` e uma folha de prévia.

    uv run python tools/condessa_pet/montar_olho.py [--fonte concepts/condessa-pet] [--saida DIR]

Só Pillow + numpy (sem scipy). A arte gerada fica fora do repo (padrão
`~/.local/share/magi/condessa-pet/rosto/`).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LADO = 512
ESCALA_OLHO = 0.2  # fichas 2048² → quadro 512² (o olho ocupa ~380 px de largura)
ESCALA_BOCA = 0.75  # a boca da 08 é grande demais para um chibi

PELE = "#F2DDD3"
ESCLERA = "#F4EBDD"
SOMBRA_ESCLERA = "#C9B8B4"
CILIO = "#1E1A2E"
CILIO_CLARO = "#4C4360"
PALPEBRA = "#8E6A66"
SOBRANCELHA = "#3B2A24"
# rampa da íris pela luminância: topo escuro → âmbar embaixo → brilhos
RAMPA_IRIS = [
    (0.00, "#0A0916"),
    (0.10, "#14122A"),
    (0.30, "#5A3A1E"),
    (0.50, "#C98A2E"),
    (0.70, "#E6B25A"),
    (0.90, "#FFF0C8"),
    (1.00, "#FFFFFF"),
]
AZUL_IRIS = "#4A7BD0"
# rampa da boca: traço → interior → língua → dente
RAMPA_BOCA = [
    (0.00, "#3A1C22"),
    (0.25, "#5C2630"),
    (0.42, "#8E3442"),
    (0.62, "#D9707C"),
    (0.78, "#EE9FA4"),
    (0.90, "#FFFAF6"),
    (1.00, "#FFFFFF"),
]
# grade 4x4 da 08 → nome (linha, coluna)
BOCAS = {
    "fechada": (0, 0),
    "a": (0, 1),
    "i": (0, 2),
    "u": (0, 3),
    "e": (1, 0),
    "o": (1, 1),
    "sorriso": (2, 0),
    "sorriso_dente": (2, 1),
    "emburrada": (2, 2),
    "surpresa": (2, 3),
}


# ----------------------------------------------------------------------------- utilidades


def rgb(hexa: str) -> np.ndarray:
    h = hexa.lstrip("#")
    return np.array([int(h[i : i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)


def carregar(caminho: Path) -> np.ndarray:
    return np.asarray(Image.open(caminho).convert("RGB"), dtype=np.float32)


def cor_de_fundo(img: np.ndarray) -> np.ndarray:
    """Mediana da borda de 8 px (o fundo cinza-claro ~#E1E1E1 das fichas)."""
    b = np.concatenate(
        [
            img[:8].reshape(-1, 3),
            img[-8:].reshape(-1, 3),
            img[:, :8].reshape(-1, 3),
            img[:, -8:].reshape(-1, 3),
        ]
    )
    return np.median(b, axis=0)


def matte(img: np.ndarray, fundo: np.ndarray, t0: float = 10.0, t1: float = 48.0) -> np.ndarray:
    """Alfa 0..1 pela distância ao fundo, com rampa suave entre t0 e t1."""
    d = np.abs(img - fundo).max(axis=2)
    return np.clip((d - t0) / (t1 - t0), 0.0, 1.0)


def desmisturar(img: np.ndarray, fundo: np.ndarray, alfa: np.ndarray) -> np.ndarray:
    """Cor do traço sem o fundo misturado na borda: c = a·f + (1-a)·bg."""
    a = np.maximum(alfa, 0.05)[..., None]
    return np.clip((img - (1 - a) * fundo) / a, 0, 255)


def luminancia(img: np.ndarray) -> np.ndarray:
    return (0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]) / 255.0


def rampa(t: np.ndarray, paradas: list[tuple[float, str]]) -> np.ndarray:
    pos = np.array([p for p, _ in paradas], dtype=np.float32)
    cores = np.stack([rgb(c) for _, c in paradas])
    return np.stack([np.interp(t, pos, cores[:, k]) for k in range(3)], axis=-1)


def rgba(cor: np.ndarray, alfa: np.ndarray) -> Image.Image:
    a = np.clip(alfa * 255 + 0.5, 0, 255).astype(np.uint8)
    c = np.clip(cor + 0.5, 0, 255).astype(np.uint8)
    if c.ndim == 1:
        c = np.broadcast_to(c, (*a.shape, 3))
    return Image.fromarray(np.dstack([c, a]), "RGBA")


def _ids_de_trecho(mask: np.ndarray) -> np.ndarray:
    """Índice do trecho horizontal contínuo de cada pixel da máscara (-1 fora)."""
    inicio = mask & ~np.pad(mask, ((0, 0), (1, 0)))[:, :-1]
    ids = np.cumsum(inicio.ravel()).reshape(mask.shape) - 1
    return np.where(mask, ids, -1)


def rotular(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """Rótulos 4-conexos (0 = fundo, 1..n) sem scipy: propaga o maior rótulo pelos trechos
    horizontais e verticais alternadamente até estabilizar."""
    mask = np.asarray(mask, dtype=bool)
    if not mask.any():
        return np.zeros(mask.shape, np.int32), 0
    h_ids = _ids_de_trecho(mask)[mask]
    v_ids = _ids_de_trecho(mask.T).T[mask]
    lab = np.arange(1, int(mask.sum()) + 1, dtype=np.int64)
    while True:
        antes = lab
        for ids in (h_ids, v_ids):
            topo = np.zeros(int(ids.max()) + 1, np.int64)
            np.maximum.at(topo, ids, lab)
            lab = topo[ids]
        if np.array_equal(lab, antes):
            break
    _, lab = np.unique(lab, return_inverse=True)
    out = np.zeros(mask.shape, np.int32)
    out[mask] = lab.ravel() + 1
    return out, int(lab.max()) + 1


def maior_componente(mask: np.ndarray) -> np.ndarray:
    lab, n = rotular(mask)
    if n == 0:
        return np.zeros(mask.shape, dtype=bool)
    tam = np.bincount(lab.ravel(), minlength=n + 1)
    tam[0] = 0
    return lab == int(tam.argmax())


def preencher_buracos(mask: np.ndarray) -> np.ndarray:
    """Preenche o que do fundo não encosta na borda."""
    mask = np.asarray(mask, dtype=bool)
    lab, _ = rotular(~np.pad(mask, 1))
    fora = lab == lab[0, 0]
    return ~fora[1:-1, 1:-1]


def reduzir(mask: np.ndarray, fator: int) -> np.ndarray:
    h, w = mask.shape
    m = mask[: h // fator * fator, : w // fator * fator]
    return m.reshape(h // fator, fator, w // fator, fator).mean(axis=(1, 3)) > 0.5


# ----------------------------------------------------------------------------- íris e alinhamento


def detectar_iris(img: np.ndarray, fator: int = 4) -> tuple[float, float, float]:
    """Centro (x, y) e raio da íris: maior mancha fora do fundo, buracos preenchidos."""
    mask = matte(img, cor_de_fundo(img)) > 0.5
    peq = preencher_buracos(maior_componente(reduzir(mask, fator)))
    ys, xs = np.nonzero(peq)
    r = math.sqrt(peq.sum() / math.pi)
    return (float(xs.mean() + 0.5) * fator, float(ys.mean() + 0.5) * fator, r * fator)


def localizar_iris(
    img: np.ndarray, iris: np.ndarray, centro: tuple[float, float, float], busca: int = 160
) -> tuple[float, float]:
    """Acha no olho completo (10) a mesma íris da ficha 12, por SSD da metade de baixo da íris
    (a de cima fica sob o cílio). Devolve o centro da íris no enquadramento do olho."""
    f = 8
    cx, cy, r = centro
    a = np.asarray(Image.fromarray(img.astype(np.uint8)).reduce(f), dtype=np.float32)
    b = np.asarray(Image.fromarray(iris.astype(np.uint8)).reduce(f), dtype=np.float32)
    h, w = b.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    sel = ((xx - cx / f) ** 2 + (yy - cy / f) ** 2 < (0.8 * r / f) ** 2) & (yy > cy / f)
    ys, xs = np.nonzero(sel)
    s = busca // f
    melhor, dxy = None, (0, 0)
    for dy in range(-s, s + 1):
        for dx in range(-s, s + 1):
            y2, x2 = ys + dy, xs + dx
            ok = (y2 >= 0) & (y2 < h) & (x2 >= 0) & (x2 < w)
            if ok.mean() < 0.9:
                continue
            e = float(((a[y2[ok], x2[ok]] - b[ys[ok], xs[ok]]) ** 2).mean())
            if melhor is None or e < melhor:
                melhor, dxy = e, (dx, dy)
    return cx + dxy[0] * f, cy + dxy[1] * f


def enquadrar(
    img: Image.Image, cx: float, cy: float, escala: float = ESCALA_OLHO, lado: int = LADO
) -> Image.Image:
    """Leva (cx, cy) da fonte para o centro do quadro `lado`², escalando por `escala`."""
    img = img.convert("RGBA")
    # pré-multiplica para a borda suave não puxar a cor do fundo transparente
    arr = np.asarray(img, dtype=np.float32)
    a = arr[..., 3:] / 255.0
    pm = Image.fromarray(np.dstack([arr[..., :3] * a, arr[..., 3:]]).astype(np.uint8), "RGBA")
    if escala < 1:
        red = max(1, int(1 / escala / 2))
        if red > 1:
            pm = pm.reduce(red)
            cx, cy, escala = cx / red, cy / red, escala * red
    inv = 1.0 / escala
    m = (inv, 0, cx - lado / 2 * inv, 0, inv, cy - lado / 2 * inv)
    out = np.asarray(
        pm.transform((lado, lado), Image.Transform.AFFINE, m, Image.Resampling.BICUBIC), dtype=np.float32
    )
    a = out[..., 3:] / 255.0
    cor = np.where(a > 0.004, out[..., :3] / np.maximum(a, 0.004), 0)
    return Image.fromarray(np.dstack([np.clip(cor, 0, 255), out[..., 3:]]).astype(np.uint8), "RGBA")


def apagar_fora_do_circulo(
    alfa: np.ndarray, cx: float, cy: float, r: float, limiar: float = 0.25
) -> np.ndarray:
    """Zera todo componente do alfa que tenha qualquer pixel fora do círculo (cx, cy, r)."""
    h, w = alfa.shape
    yy, xx = np.mgrid[0:h, 0:w]
    fora = (xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2 > r * r
    # componentes num alfa um pouco dilatado, para a borda suave ir junto
    base = (
        np.asarray(Image.fromarray((alfa > limiar).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5)))
        > 0
    )
    lab, n = rotular(base)
    ruins = np.bincount(lab[fora & (alfa > limiar)], minlength=n + 1) > 0
    ruins[0] = False
    saida = np.where(ruins[lab], 0.0, alfa)
    saida[fora] = 0
    return saida


# ----------------------------------------------------------------------------- camadas


def camada_tinta(
    img: np.ndarray, cor_escura: str, cor_clara: str, cor_quente: str | None = None
) -> Image.Image:
    """Traço escuro sobre o fundo cinza → alfa suave + gradiente da paleta pela luminância."""
    fundo = cor_de_fundo(img)
    a = matte(img, fundo)
    f = desmisturar(img, fundo, a)
    t = np.clip(luminancia(f) / 0.6, 0, 1)
    cor = rampa(t, [(0.0, cor_escura), (1.0, cor_clara)])
    if cor_quente:
        quente = np.clip((f[..., 0] - f[..., 2] - 12) / 30.0, 0, 1)[..., None]
        cor = cor * (1 - quente) + rgb(cor_quente) * quente
    return rgba(cor, a)


def camada_iris(img: np.ndarray) -> Image.Image:
    fundo = cor_de_fundo(img)
    a = matte(img, fundo)
    cheio = preencher_buracos(maior_componente(a > 0.5))
    cheio = np.asarray(Image.fromarray(cheio.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(3))) > 0
    a = np.where(cheio, 1.0, a) * (preencher_buracos(a > 0.05) | cheio)
    f = desmisturar(img, fundo, a)
    lum = luminancia(f)
    cor = rampa(lum, RAMPA_IRIS)
    azul = np.clip((f[..., 2] - np.maximum(f[..., 0], f[..., 1]) - 25) / 40.0, 0, 1)[..., None]
    tom_azul = rgb(AZUL_IRIS) * np.clip(0.55 + lum[..., None], 0.6, 1.25)
    cor = cor * (1 - azul) + tom_azul * azul
    return rgba(cor, a)


def camada_brilho(img: np.ndarray) -> Image.Image:
    lum = luminancia(img)
    a = np.clip((lum - 0.12) / 0.5, 0, 1)
    return rgba(rgb("#FFFFFF"), a)


def camada_esclera(olho: np.ndarray, cx: float, cy: float, r: float) -> np.ndarray:
    """Forma do branco do olho 10 (pixels claros + disco da íris, buracos preenchidos)."""
    fundo = cor_de_fundo(olho)
    claro = (luminancia(olho) > luminancia(fundo[None, None])[0, 0] + 0.04) & (olho.min(axis=2) > 200)
    h, w = claro.shape
    yy, xx = np.mgrid[0:h, 0:w]
    disco = (xx - cx) ** 2 + (yy - cy) ** 2 < (0.97 * r) ** 2
    base = maior_componente(reduzir(claro | disco, 4))
    base = preencher_buracos(base)
    # fecha (dilata e erode) e alisa a borda
    m = Image.fromarray(base.astype(np.uint8) * 255)
    m = (
        m.filter(ImageFilter.MaxFilter(9))
        .filter(ImageFilter.MinFilter(7))
        .filter(ImageFilter.GaussianBlur(3))
    )
    m = m.resize((w, h), Image.Resampling.BILINEAR)
    return np.clip((np.asarray(m, dtype=np.float32) / 255 - 0.35) / 0.3, 0, 1)


def pintar_esclera(alfa: np.ndarray, topo_frac: float = 0.42) -> Image.Image:
    """Creme com sombra suave descendo do topo (a pálpebra faz sombra no branco)."""
    ys = np.nonzero(alfa.max(axis=1) > 0.5)[0]
    y0, y1 = (ys.min(), ys.max()) if ys.size else (0, alfa.shape[0])
    t = np.clip((np.arange(alfa.shape[0]) - y0) / max(1.0, (y1 - y0) * topo_frac), 0, 1)
    t = (t * t * (3 - 2 * t))[:, None, None]
    cor = rgb(SOMBRA_ESCLERA) * (1 - t) + rgb(ESCLERA) * t
    cor = np.broadcast_to(cor, (*alfa.shape, 3))
    # um véu de sombra na borda de fora também
    borda = (
        np.asarray(
            Image.fromarray((alfa * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6)),
            dtype=np.float32,
        )
        / 255
    )
    k = np.clip((1 - borda) * 1.6, 0, 0.5)[..., None]
    cor = cor * (1 - k) + rgb(SOMBRA_ESCLERA) * k
    return rgba(cor, alfa)


def so_faixa_de_baixo(img: Image.Image) -> Image.Image:
    """Olho fechado (16): fica só a faixa do cílio, as linhas soltas de cima saem."""
    arr = np.array(img)
    a = arr[..., 3].astype(np.float32) / 255
    base = np.asarray(Image.fromarray((a > 0.2).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    lab, n = rotular(base)
    if n == 0:
        return img
    tam = np.bincount(lab.ravel(), minlength=n + 1)
    tam[0] = 0
    faixa = lab == int(tam.argmax())
    ys = np.nonzero(faixa)[0]
    topo = ys.min() + 0.25 * (ys.max() - ys.min())
    yy = np.broadcast_to(np.arange(lab.shape[0])[:, None], lab.shape)
    media_y = np.bincount(lab.ravel(), weights=yy.ravel(), minlength=n + 1) / np.maximum(tam, 1)
    manter = (media_y >= topo)[lab] & (lab > 0)
    arr[..., 3] = (a * manter * 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def virar_faixa(img: Image.Image) -> Image.Image:
    """Feliz (^): a faixa do fechado virada de cabeça para baixo em torno da própria altura."""
    bbox = img.getbbox()
    if not bbox:
        return img
    rec = img.crop(bbox).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.paste(rec, bbox[:2])
    return out


def piscada(feliz: Image.Image, graus: float = 12.0) -> Image.Image:
    return feliz.rotate(graus, resample=Image.Resampling.BICUBIC, center=(LADO / 2, LADO / 2))


# ----------------------------------------------------------------------------- desenho por código


def _traco(
    pontos: list[tuple[float, float]], larguras: list[float], cor: str, lado: int = LADO, ss: int = 4
) -> Image.Image:
    """Traço afilado: polígono com a espessura interpolada ao longo da curva (supersampling)."""
    p = np.array(pontos, dtype=np.float64) * ss
    w = np.array(larguras, dtype=np.float64) * ss / 2
    tang = np.gradient(p, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True) + 1e-9
    nor = np.stack([-tang[:, 1], tang[:, 0]], axis=1)
    poly = np.concatenate([p + nor * w[:, None], (p - nor * w[:, None])[::-1]])
    m = Image.new("L", (lado * ss, lado * ss), 0)
    d = ImageDraw.Draw(m)
    d.polygon([tuple(q) for q in poly], fill=255)
    for (x, y), r in zip(p, w, strict=True):
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    m = m.resize((lado, lado), Image.Resampling.LANCZOS)
    return rgba(rgb(cor), np.asarray(m, dtype=np.float32) / 255)


def _curva(p0, p1, p2, p3, n: int = 64) -> list[tuple[float, float]]:
    t = np.linspace(0, 1, n)[:, None]
    p = (
        (1 - t) ** 3 * np.array(p0)
        + 3 * (1 - t) ** 2 * t * np.array(p1)
        + 3 * (1 - t) * t**2 * np.array(p2)
        + t**3 * np.array(p3)
    )
    return [tuple(q) for q in p]


def _afilar(n: int, grossa: float, ponta_fora: float, ponta_dentro: float) -> list[float]:
    """Espessura ao longo da sobrancelha: o lado de fora (esquerda) afina mais."""
    t = np.linspace(0, 1, n)
    perfil = np.minimum(1, np.minimum(t / 0.55, (1 - t) / 0.18))
    base = ponta_fora + (ponta_dentro - ponta_fora) * t
    return list(base + (grossa - base) * np.clip(perfil, 0, 1) ** 0.7)


def sobrancelha(tipo: str) -> Image.Image:
    """Sobrancelha fina castanha, olho direito (canto de fora à esquerda, de dentro à direita)."""
    if tipo == "neutra":
        pts = _curva((138, 100), (190, 62), (290, 54), (360, 72))
    elif tipo == "brava":
        pts = _curva((142, 52), (205, 54), (295, 88), (352, 118))
    elif tipo == "triste":
        return sobrancelha("brava").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    elif tipo == "surpresa":
        pts = _curva((138, 82), (180, 26), (290, 18), (362, 50))
    else:
        raise ValueError(tipo)
    return _traco(pts, _afilar(len(pts), 9.0, 1.5, 4.0), SOBRANCELHA)


def boca_mbp() -> Image.Image:
    """M/B/P: lábios fechados apertados (linha reta curtinha com os cantos e o lábio de baixo)."""
    c = LADO / 2
    linha = _traco(
        _curva((c - 34, c + 2), (c - 12, c - 3), (c + 12, c - 3), (c + 34, c + 2), 48), [3.2] * 48, "#5C2630"
    )
    baixo = _traco(
        _curva((c - 12, c + 13), (c - 4, c + 16), (c + 4, c + 16), (c + 12, c + 13), 24),
        [1.6] * 24,
        "#B9707A",
    )
    out = Image.alpha_composite(Image.new("RGBA", (LADO, LADO), (0, 0, 0, 0)), linha)
    return Image.alpha_composite(out, baixo)


def recortar_boca(img: np.ndarray, linha: int, coluna: int, afinar: int = 5) -> Image.Image:
    """Célula (linha, coluna) da grade 4x4 da 08 → camada 512² com a boca no centro."""
    n = img.shape[0] // 4
    m = 18
    cel = img[linha * n + m : (linha + 1) * n - m, coluna * n + m : (coluna + 1) * n - m]
    fundo = cor_de_fundo(cel)
    a = matte(cel, fundo, 8, 40)
    cheio = preencher_buracos(a > 0.5)
    a = np.maximum(a, cheio.astype(np.float32))
    if afinar:  # traço mais fino: corrói a borda de fora do contorno
        a = (
            np.asarray(
                Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(afinar)),
                dtype=np.float32,
            )
            / 255
        )
    f = desmisturar(cel, fundo, np.maximum(a, cheio))
    cor = rampa(np.clip(luminancia(f) * 1.02, 0, 1), RAMPA_BOCA)
    camada = rgba(cor, a)
    bbox = camada.getbbox() or (0, 0, cel.shape[1], cel.shape[0])
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    return enquadrar(camada, cx, cy, ESCALA_BOCA)


# ----------------------------------------------------------------------------- atlas


def montar_atlas(
    camadas: dict[str, Image.Image],
    centros: dict[str, tuple[float, float]],
    lado: int = 2048,
    margem: int = 4,
) -> tuple[Image.Image, dict]:
    """Empacota cada camada recortada no próprio alfa (prateleiras). O json guarda, por nome, o
    retângulo no atlas, o deslocamento dele dentro do quadro 512² e o centro da íris no quadro."""
    itens = []
    for nome, img in camadas.items():
        bbox = img.getbbox() or (0, 0, 1, 1)
        bbox = (
            max(0, bbox[0] - 2),
            max(0, bbox[1] - 2),
            min(img.width, bbox[2] + 2),
            min(img.height, bbox[3] + 2),
        )
        itens.append((nome, img.crop(bbox), bbox))
    itens.sort(key=lambda t: -t[1].height)
    atlas = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    meta: dict = {"lado": lado, "quadro": LADO, "camadas": {}}
    x = y = alt = 0
    for nome, rec, bbox in itens:
        if x + rec.width + margem > lado:
            x, y, alt = 0, y + alt + margem, 0
        if y + rec.height > lado:
            raise ValueError(f"atlas {lado}² cheio em {nome}")
        atlas.paste(rec, (x, y))
        cx, cy = centros.get(nome, (LADO / 2, LADO / 2))
        meta["camadas"][nome] = {
            "x": x,
            "y": y,
            "w": rec.width,
            "h": rec.height,
            "origem": [bbox[0], bbox[1]],
            "centro_iris": [cx, cy],
        }
        x += rec.width + margem
        alt = max(alt, rec.height)
    return atlas, meta


# ----------------------------------------------------------------------------- folha de prévia


EXPRESSOES = {
    "neutra": ("aberto", "aberto", "neutra", "fechada"),
    "feliz": ("olho_feliz", "olho_feliz", "neutra", "sorriso_dente"),
    "piscada": ("aberto", "olho_piscada", "neutra", "sorriso"),
    "brava": ("aberto", "aberto", "brava", "emburrada"),
    "triste": ("aberto", "aberto", "triste", "emburrada"),
    "surpresa": ("aberto", "aberto", "surpresa", "surpresa"),
}


def olho_aberto(c: dict[str, Image.Image]) -> Image.Image:
    esc = c["olho_esclera"]
    out = Image.new("RGBA", esc.size, (0, 0, 0, 0))
    out = Image.alpha_composite(out, esc)
    # íris e brilhos recortados pela esclera (no 3D quem recorta é a malha da pálpebra)
    for nome in ("olho_iris", "olho_brilho"):
        cam = c[nome].copy()
        a = (
            np.asarray(cam.getchannel("A"), dtype=np.float32)
            * np.asarray(esc.getchannel("A"), dtype=np.float32)
            / 255
        )
        cam.putalpha(Image.fromarray(a.astype(np.uint8)))
        out = Image.alpha_composite(out, cam)
    out = Image.alpha_composite(out, c["olho_cilio_baixo"])
    return Image.alpha_composite(out, c["olho_cilio_cima"])


def rosto(c: dict[str, Image.Image], expr: str, lado: int = 512) -> Image.Image:
    od, oe, sob, boca = EXPRESSOES[expr]
    tela = Image.new("RGBA", (lado, lado), "#2A2A30")
    d = ImageDraw.Draw(tela)
    r = lado * 0.44
    d.ellipse((lado / 2 - r, lado / 2 - r, lado / 2 + r, lado / 2 + r), fill=PELE)
    k = 0.42  # quadro do olho no rosto
    t = int(LADO * k)
    for lado_olho, nome in ((-1, od), (1, oe)):
        olho = olho_aberto(c) if nome == "aberto" else c[nome]
        olho = Image.alpha_composite(olho, c[f"sobrancelha_{sob}"])
        if lado_olho == 1:  # esquerdo = espelho do direito
            olho = olho.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        olho = olho.resize((t, t), Image.Resampling.LANCZOS)
        cx = lado / 2 + lado_olho * lado * 0.19
        tela.alpha_composite(olho, (int(cx - t / 2), int(lado * 0.50 - t / 2)))
    b = c[f"boca_{boca}"].resize((int(LADO * 0.5), int(LADO * 0.5)), Image.Resampling.LANCZOS)
    tela.alpha_composite(b, (int(lado / 2 - b.width / 2), int(lado * 0.74 - b.height / 2)))
    ImageDraw.Draw(tela).text((12, 10), expr, fill="#DDDDE6")
    return tela


def folha(c: dict[str, Image.Image]) -> Image.Image:
    out = Image.new("RGBA", (512 * 3, 512 * 2), "#2A2A30")
    for i, expr in enumerate(EXPRESSOES):
        out.alpha_composite(rosto(c, expr), ((i % 3) * 512, (i // 3) * 512))
    return out


# ----------------------------------------------------------------------------- principal


def montar(fonte: Path, saida: Path) -> dict:
    saida.mkdir(parents=True, exist_ok=True)
    iris_src = carregar(fonte / "12-iris-completa.jpg")
    olho10 = carregar(fonte / "10-olho-kana-v2.jpg")
    cx, cy, r = detectar_iris(iris_src)
    ox, oy = localizar_iris(olho10, iris_src, (cx, cy, r))
    r_q = r * ESCALA_OLHO
    c = LADO / 2

    camadas: dict[str, Image.Image] = {}
    camadas["olho_iris"] = enquadrar(camada_iris(iris_src), cx, cy)
    brilho = enquadrar(camada_brilho(carregar(fonte / "13-brilhos-v1.jpg")), ox, oy)
    a = np.asarray(brilho.getchannel("A"), dtype=np.float32) / 255
    brilho.putalpha(Image.fromarray((apagar_fora_do_circulo(a, c, c, r_q) * 255).astype(np.uint8)))
    camadas["olho_brilho"] = brilho
    camadas["olho_cilio_cima"] = enquadrar(
        camada_tinta(carregar(fonte / "14-cilio-cima.jpg"), CILIO, CILIO_CLARO, PALPEBRA), ox, oy
    )
    camadas["olho_cilio_baixo"] = enquadrar(
        camada_tinta(carregar(fonte / "15-cilio-baixo.jpg"), CILIO, CILIO_CLARO), ox, oy
    )
    esc = camada_esclera(olho10, ox, oy, r)
    camadas["olho_esclera"] = enquadrar(pintar_esclera(esc), ox, oy)
    fechado = so_faixa_de_baixo(
        enquadrar(camada_tinta(carregar(fonte / "16-olho-fechado.jpg"), CILIO, CILIO_CLARO, PALPEBRA), ox, oy)
    )
    camadas["olho_fechado"] = fechado
    camadas["olho_feliz"] = virar_faixa(fechado)
    camadas["olho_piscada"] = piscada(camadas["olho_feliz"])
    for tipo in ("neutra", "brava", "triste", "surpresa"):
        camadas[f"sobrancelha_{tipo}"] = sobrancelha(tipo)
    bocas = carregar(fonte / "08-boca-v1.jpg")
    for nome, (lin, col) in BOCAS.items():
        camadas[f"boca_{nome}"] = recortar_boca(bocas, lin, col)
    camadas["boca_mbp"] = boca_mbp()

    for nome, img in camadas.items():
        img.save(saida / f"{nome}.png")
    centros = {n: (c, c) for n in camadas if n.startswith("olho_")}
    atlas, meta = montar_atlas(camadas, centros)
    meta["iris"] = {"centro": [c, c], "raio": round(r_q, 2), "fonte_12": [cx, cy, r], "fonte_10": [ox, oy]}
    atlas.save(saida / "atlas.png")
    (saida / "atlas.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    folha(camadas).convert("RGB").save(saida / "folha.png")
    return meta


def main() -> None:
    raiz = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fonte", type=Path, default=raiz / "concepts" / "condessa-pet")
    ap.add_argument("--saida", type=Path, default=Path.home() / ".local/share/magi/condessa-pet/rosto")
    args = ap.parse_args()
    meta = montar(args.fonte, args.saida)
    print(json.dumps(meta["iris"]), f"{len(meta['camadas'])} camadas → {args.saida}")


if __name__ == "__main__":
    main()

"""Recolor do corpo da Condessa por material (rampas), para o ``CondessaAtor.definir_visual``.

Só a lógica genérica de cor do recolor aprovado em 2026-11-29 (SDD condessa-acessorios; o script de
referência fica fora do repo, em ``condessa-pet/pixel-art/visual_recolor.py``):

- ``familia(rgb)``: a família de material de uma cor (a regra HSV da paleta do sprite).
- ``FONTE``: as rampas de origem (cores exatas da folha oficial dela), do escuro ao claro.
- ``na_rampa``: o tom de uma cor na rampa de origem (exato, senão o mais próximo em OKLab).
- ``mascara_casaco``: o verde saturado do casaco, sem os pedaços < ``VERDE_MIN`` px (o contorno verde do
  cabelo não é casaco).
- ``recolorir(a, visual)``: troca cada material pela rampa nova do ``visual`` (mesmo número de tons, mesma
  ordem). Como no script de referência, a decisão é **por cor**: uma cor da família verde muda quando
  algum pixel dela está na máscara do casaco; o contorno ``011213`` muda sempre.
- ``criar(nome)`` → ``fn(QImage) -> QImage``.

``VISUAIS`` tem hoje o ``pokemon`` (casaco azul do Ash). A Rebecca e o Witcher entram pelo mesmo caminho,
mas pedem mais máscaras do script de referência (cabelo, olho, acabamento/emblema/gema do casaco):
``recolorir`` recusa as rampas que ainda não sabe aplicar (``NAO_SUPORTADAS``).
"""
from __future__ import annotations

import colorsys

import numpy as np
from PySide6.QtGui import QImage

# rampas de origem (cores exatas da folha oficial), do escuro ao claro (claridade OKLab)
FONTE = {
    "cabelo": ["1d0006", "26000b", "3d0116", "460f21", "7c1637", "c02d81"],
    "pele": ["a98968", "c9927a", "c89c76", "cba079", "d6b18d"],
    "rubor": ["87504f", "ae624c", "c08877"],
    "casaco": ["03200f", "052717", "072c1e", "123824"],
    "dourado": ["ac946f", "b8a575", "b8b383", "d6c78f"],
    "contorno": ["011213"],   # quase-preto azul-petróleo das sombras do casaco
}
FAMILIA_DA_RAMPA = {"pele": "pele", "rubor": "rubor", "casaco": "verde", "dourado": "dourado"}
VERDE_MIN = 30                       # px: verde em pedaço menor que isto é contorno do cabelo, não casaco
NAO_SUPORTADAS = ("cabelo", "olho", "acabamento", "emblema", "gema", "rubi")

# rampas novas (mesmo número de tons e mesma ordem); ausente = fica como está
VISUAIS: dict[str, dict[str, list[str]]] = {
    # Ash (Kanto), aprovado 2026-11-29 (prévias 76–80): só o verde do casaco vira azul-royal
    "pokemon": {
        "casaco": ["0d1d5c", "142a7a", "1d3a9a", "2f55c0"],
        "contorno": ["06102e"],
    },
}
_FMT = QImage.Format.Format_RGBA8888


def _h(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def familia(rgb) -> str:
    """A família de material de uma cor (regra da paleta do sprite da Condessa)."""
    h, s, v = colorsys.rgb_to_hsv(*(np.asarray(rgb, float) / 255))
    h *= 360
    if v < 0.10:
        return "escuro"
    if 120 <= h <= 175:
        return "verde"
    if (h >= 315 or h <= 2) and s >= 0.6:
        return "cabelo"
    if 5 <= h <= 22 and s >= 0.62:
        return "laranja"
    if (h <= 15 or h >= 350) and 0.35 <= s < 0.62 and v >= 0.45:
        return "rubor"
    if 36 <= h <= 60 and s >= 0.25 and v >= 0.6:
        return "dourado"
    if 15 < h < 40 and 0.3 <= s < 0.5 and v >= 0.6:
        return "pele"
    if s < 0.25 and v >= 0.6:
        return "branco"
    if s < 0.45 and 0.25 <= v < 0.6:
        return "cinza"
    if v < 0.25:
        return "neutro_escuro"
    return "outros"


def oklab(rgb) -> np.ndarray:
    c = np.atleast_2d(np.asarray(rgb, float)) / 255
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(lin @ m1.T)
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return lms @ m2.T


def na_rampa(rgb, fonte: list[str]) -> int:
    """Índice do tom na rampa de origem: exato, senão o mais próximo em OKLab."""
    hx = "".join(f"{int(v):02x}" for v in rgb)
    if hx in fonte:
        return fonte.index(hx)
    d = np.linalg.norm(oklab([_h(f) for f in fonte]) - oklab(rgb), axis=1)
    return int(np.argmin(d))


def _rotulos(m: np.ndarray) -> np.ndarray:
    """Rótulo de componente 8-conexo por pixel (−1 fora de ``m``): propagação do menor índice, em numpy."""
    H, W = m.shape
    grande = H * W
    lab = np.where(m, np.arange(grande).reshape(H, W), grande)
    while True:
        p = np.pad(lab, 1, constant_values=grande)
        viz = np.min([p[dy:dy + H, dx:dx + W] for dy in (0, 1, 2) for dx in (0, 1, 2)], axis=0)
        novo = np.where(m, viz, grande)
        if (novo == lab).all():
            return np.where(m, lab, -1)
        lab = novo


def mascara_casaco(a: np.ndarray) -> np.ndarray:
    """Verde saturado (s > 0,3) em pedaços de ≥ ``VERDE_MIN`` px: o casaco."""
    opaco = a[..., 3] > 0
    m = np.zeros(a.shape[:2], bool)
    for c in {tuple(int(v) for v in c) for c in a[opaco][:, :3]}:
        if familia(c) == "verde" and colorsys.rgb_to_hsv(*(np.array(c) / 255))[1] > 0.3:
            m |= (a[..., :3] == c).all(-1) & opaco
    if not m.any():
        return m
    lab = _rotulos(m)
    tam = np.bincount(lab[m])
    return m & (tam[np.maximum(lab, 0)] >= VERDE_MIN)


def recolorir(a: np.ndarray, visual: dict[str, list[str]]) -> np.ndarray:
    """``a`` RGBA (H, W, 4) → cópia com as rampas do ``visual`` aplicadas por material."""
    ruins = [k for k in visual if k in NAO_SUPORTADAS or k not in FONTE]
    if ruins:
        raise ValueError(f"rampas ainda sem máscara no repo: {ruins}")
    out = a.copy()
    opaco = a[..., 3] > 0
    casaco = mascara_casaco(a) if "casaco" in visual else None
    for c in {tuple(int(v) for v in c) for c in a[opaco][:, :3]}:
        hx = "".join(f"{v:02x}" for v in c)
        f = familia(c)
        rampa = "contorno" if hx in FONTE["contorno"] else None
        for nome, fa in FAMILIA_DA_RAMPA.items():
            if f == fa:
                rampa = nome
        if rampa is None or rampa not in visual:
            continue
        sel = (a[..., :3] == c).all(-1) & opaco
        if rampa == "casaco" and not casaco[sel].any():
            continue
        out[sel, :3] = _h(visual[rampa][na_rampa(c, FONTE[rampa])])
    return out


def _np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(_FMT)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes())
    a = a.reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def _qimage(a: np.ndarray, fmt: QImage.Format) -> QImage:
    h, w = a.shape[:2]
    return QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, _FMT).copy().convertToFormat(fmt)


def criar(nome: str):
    """A ``fn(QImage) -> QImage`` do visual ``nome`` (``VISUAIS``)."""
    visual = VISUAIS[nome]

    def recolor(img: QImage) -> QImage:
        if img.isNull():
            return img
        return _qimage(recolorir(_np(img), visual), img.format())

    recolor.visual = nome
    return recolor


def compor(*fns):
    """``compor(f, g)(img) == g(f(img))``: o recolor primeiro, depois a troca de peças (Pokébola)."""
    def composta(img: QImage) -> QImage:
        for fn in fns:
            img = fn(img)
        return img
    return composta


__all__ = ["FONTE", "VISUAIS", "compor", "criar", "familia", "mascara_casaco", "na_rampa", "oklab",
           "recolorir"]

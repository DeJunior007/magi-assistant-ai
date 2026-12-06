"""A luz na GPU **básica** de um cenário inteiro (SDD ``santuario-cenario-inteiro``, §4, I8 e D6).

Sem os mapas do quarto (``mapa-profundidade``, ``mapa-atras``, ``mapa-quarto``: os do tema ficam para a I9),
a placa recebe mapas feitos na hora a partir do alfa da estrutura (``mapas``):

- **duas profundidades**: o cenário (o opaco da estrutura, no degrau do pivô: não anda com a câmera) e o céu
  (o vão, que anda com a câmera e mostra os planos do fundo do tema, como a santuário-luz já previa sem mapa);
- **o piso**: o material ``piso`` (o B do mapa) numa faixa em volta de cada piso da geometria do tema, onde
  a estrutura é opaca. É onde a sombra dela e dos pets deita;
- nada atrás das silhuetas (o G e o ``mapa-atras`` vazios): o cenário não anda, então não abre buraco.

As lâmpadas do tema (``[[cenario.luz]]``) tomam o lugar das 6 lanternas do quarto (``lampadas``): a força é a
das lanternas da hora; a de uma luz ligada a um elemento segue o nível dele (a lareira acendendo). Só as
``N`` primeiras valem: o shader tem 6.

Tudo aqui é numpy e Qt sem GL: os testes rodam sem placa.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtGui import QImage

from . import santuario_gpu as gpu
from . import santuario_pontos as sp

N = 6                     # as lâmpadas que o shader lê (a 7ª é o fogo dela)
PIVO = 184                # 23/32 × 255: o degrau do pivô (``PIVO`` dos shaders): o cenário fica parado
OPACO = 216               # o mesmo corte de alfa dos shaders (0,85)
PISO_ACIMA, PISO_ABAIXO = 40, 4    # px QHD em volta da linha dos pés: o tampo do chão, não a face
RAIO_K = 2.0              # o raio da poça na GPU, em vezes o ``raio`` do tema (a queda do shader é forte)
DESLIGADA = (0.0, 0.0, 1.0, 0.0)
NEUTRO = 0.86             # o ambiente de um cenário inteiro: com o céu de fora (``SOL_K``), a arte fica
SOL_K = 0.45


def _rgba(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return a[:, : 4 * img.width()].reshape(img.height(), img.width(), 4)


def _img(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a)
    h, w = a.shape[:2]
    return QImage(a.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def mapas(estrutura: QImage, pisos_qhd) -> tuple[QImage, QImage]:
    """(``mapa-profundidade``, ``mapa-atras``) no recorte ``gpu.TEX``, a partir do alfa da ``estrutura``
    (px QHD, a tela inteira) e dos ``pisos_qhd`` (y QHD de cada piso da geometria)."""
    x, y, w, h = gpu.TEX
    a = _rgba(estrutura.copy(x, y, w, h))[..., 3]
    opaco = a > OPACO
    prof = np.zeros((h, w, 4), np.uint8)
    prof[..., 3] = 255
    prof[..., 0] = np.where(opaco, PIVO, 0)
    ys = np.arange(h)[:, None] + y
    chao = np.zeros((h, 1), bool)
    for py in pisos_qhd:
        chao |= (ys >= py - PISO_ACIMA) & (ys <= py + PISO_ABAIXO)
    prof[..., 2] = np.where(opaco & chao, 255, 0)
    atras = np.zeros((h, w, 4), np.uint8)
    atras[..., 3] = 255
    return _img(prof), _img(atras)


def pisos_qhd(geo) -> list[float]:
    """Os y (px QHD) dos pisos de uma ``Geometria`` (que guarda na base 1920)."""
    return [v / sp.BASE_K for v in getattr(geo, "pisos", {}).values()]


def lampadas(luzes, forca: float, t: float, nivel_de) -> list[tuple[float, float, float, float]]:
    """As ``N`` lâmpadas do shader (x, y px do recorte; raio; força) das ``luzes`` do tema. ``forca``: a das
    lanternas da hora; ``nivel_de(nome)``: o nível (0…1) do elemento a que a luz está ligada (``None`` = o
    elemento não está no palco: a luz fica apagada). Faltando, completa com lâmpadas apagadas."""
    out = []
    for n, v in enumerate(luzes[:N]):
        k = 1.0
        if v.elemento:
            k = nivel_de(v.elemento)
            k = 0.0 if k is None else k
        treme = 1 + 0.06 * math.sin(t * 7.3 + n * 2.1) + 0.04 * math.sin(t * 12.7 + n)
        out.append((v.x - gpu.REC[0], v.y - gpu.REC[1], v.raio * RAIO_K, forca * k * treme))
    return out + [DESLIGADA] * (N - len(out))


def receita(r: dict) -> dict:
    """A receita da hora para um cenário inteiro: a arte dele já vem pintada na luz certa (a CPU não põe véu
    sem ``luz``), então o ambiente fica perto do neutro (``NEUTRO``, com o céu de fora somando um pouco), sem
    as frestas do guarda-corpo do quarto e sem tirar a luz pintada. As lâmpadas, a sombra e o céu seguem a
    hora. Os números finos ficam para a I9 (com os mapas do tema)."""
    out = dict(r)
    for k in ("amb", "ela", "piso"):
        out[k] = (NEUTRO,) * 3
    out["sol"] = tuple(v * SOL_K for v in r["sol"])
    out["frestas"] = 0.0
    out["deslav"] = 0.0
    return out


def postes(luzes) -> list[float]:
    """Os x (px do recorte) das lâmpadas que puxam a sombra (a ``inclinacao``): as do tema."""
    return [v.x - gpu.REC[0] for v in luzes[:N]]


__all__ = ["DESLIGADA", "N", "lampadas", "mapas", "pisos_qhd", "postes", "receita"]

"""A luz na GPU **básica** de um cenário inteiro (SDD ``santuario-cenario-inteiro``, §4, I8 e D6).

Sem os mapas do quarto (``mapa-profundidade``, ``mapa-atras``, ``mapa-quarto``: os do tema ficam para a I9),
a placa recebe mapas feitos na hora a partir do alfa da estrutura (``mapas``):

- **duas profundidades**: o cenário (o opaco da estrutura, no degrau do pivô: não anda com a câmera) e o céu
  (o vão, que anda com a câmera e mostra os planos do fundo do tema, como a santuário-luz já previa sem mapa);
- **o piso**: o material ``piso`` (o B do mapa) numa faixa em volta de cada piso da geometria do tema, onde
  a estrutura é opaca. É onde a sombra dela e dos pets deita. O alfa do mapa diz o quanto ele molha na chuva
  (``exposto``: só o que fica ao ar livre ou embaixo de uma janela); a poça espelha na linha de cada piso
  (``espelhos``), não na do quarto;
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
CEU_ALFA = 51             # abaixo deste alfa a estrutura é vão (o céu, uma janela): o mesmo corte das gotas
ALCANCE = 320             # px QHD acima do tampo do piso onde um vão deixa a chuva chegar nele
ESPALHA = 81              # px QHD: a beirada do molhado se desfaz (a água escorre um pouco para os lados)
RAIO_K = 2.0              # o raio da poça na GPU, em vezes o ``raio`` do tema (a queda do shader é forte)
DESLIGADA = (0.0, 0.0, 1.0, 0.0)
NEUTRO = 0.86             # o ambiente de um cenário inteiro: com o céu de fora (``SOL_K``), a arte fica
SOL_K = 0.45


def _rgba(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    # cópia: a QImage convertida morre aqui
    return a[:, : 4 * img.width()].reshape(img.height(), img.width(), 4).copy()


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
    prof[..., 3] = np.where(opaco & chao, molhavel(a, y, pisos_qhd), 255)
    atras = np.zeros((h, w, 4), np.uint8)
    atras[..., 3] = 255
    return _img(prof), _img(atras)


def exposto(alfa: np.ndarray, topo: float) -> np.ndarray:
    """O quanto (0 a 1, por coluna) o piso cujo tampo começa em ``topo`` (y no ``alfa``) pega chuva: há vão
    (``CEU_ALFA``) nos ``ALCANCE`` px acima dele naquela coluna (ao ar livre, ou embaixo de uma janela). A
    beirada se desfaz em ``ESPALHA`` px."""
    y1 = int(round(topo))
    y0 = max(0, y1 - ALCANCE)
    if y1 <= 0:
        return np.zeros(alfa.shape[1], np.float32)
    v = (alfa[y0:y1] < CEU_ALFA).any(axis=0).astype(np.float32)
    k = ESPALHA
    soma = np.concatenate(([0.0], np.cumsum(np.pad(v, k // 2, mode="edge"))))
    return np.clip((soma[k:] - soma[:-k]) / k * 1.6, 0.0, 1.0).astype(np.float32)


def molhavel(alfa: np.ndarray, y0: int, pisos_qhd) -> np.ndarray:
    """O alfa do mapa (0 a 255) nas linhas do recorte que começa em ``y0`` (QHD): o ``exposto`` de cada piso
    na faixa dele (o maior, se duas se cruzam)."""
    h, w = alfa.shape
    out = np.zeros((h, w), np.uint8)
    ys = np.arange(h) + y0
    for py in pisos_qhd:
        faixa = (ys >= py - PISO_ACIMA) & (ys <= py + PISO_ABAIXO)
        e = np.round(exposto(alfa, py - PISO_ACIMA - y0) * 255).astype(np.uint8)
        out[faixa] = np.maximum(out[faixa], e[None, :])
    return out


def espelhos(geo) -> tuple[float, float, float, float]:
    """(uniforme ``espelho``) A linha de cada piso da geometria onde a poça espelha (o tampo dele: o y dos pés
    menos ``PISO_ACIMA``), em y do recorte ``gpu.REC``; até 4, o resto -1e4."""
    ls = sorted(py - PISO_ACIMA - gpu.REC[1] for py in pisos_qhd(geo))[:4]
    return tuple(float(v) for v in ls) + (-1.0e4,) * (4 - len(ls))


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


def e_vidro(elemento, luzes) -> bool:
    """(2026-12-09) O ``elemento`` do tema é o vidro de uma das ``luzes`` (``[[cenario.luz]]``): ela aponta
    para ele (``elemento``) ou o ponto dela cai dentro da caixa dele (px QHD). Na GPU ele vai na camada que
    brilha, sem a luz do quarto: aceso, ele é a lâmpada."""
    nome = getattr(elemento, "nome", "")
    x, y, w, h = elemento.d.caixa
    return any((nome and v.elemento == nome) or (x <= v.x < x + w and y <= v.y < y + h) for v in luzes)


def postes(luzes) -> list[float]:
    """Os x (px do recorte) das lâmpadas que puxam a sombra (a ``inclinacao``): as do tema."""
    return [v.x - gpu.REC[0] for v in luzes[:N]]


__all__ = [
    "DESLIGADA", "N", "e_vidro", "espelhos", "exposto", "lampadas", "mapas", "molhavel", "pisos_qhd",
    "postes", "receita",
]

"""Recolor por material (``wired.visual_recolor``): o casaco azul do visual ``pokemon``."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtGui import QImage
from wired import visual_recolor as vr

H = vr._h


def _quadro() -> np.ndarray:
    a = np.zeros((20, 20, 4), np.uint8)
    a[2:12, 2:12] = (*H("123824"), 255)      # casaco: 100 px
    a[3, 3:6] = (*H("03200f"), 255)          # sombra do casaco (dentro dele)
    a[5, 5] = (*H("011213"), 255)            # contorno azul-petróleo
    a[15:17, 15:17] = (*H("0a3a1a"), 255)    # verde solto de 4 px (contorno do cabelo): fica
    a[14, 2:6] = (*H("d6b18d"), 255)         # pele: fica
    return a


def test_familia_e_rampa():
    assert vr.familia(H("123824")) == "verde"
    assert vr.familia(H("d95f25")) == "laranja"
    assert vr.na_rampa(H("072c1e"), vr.FONTE["casaco"]) == 2
    assert vr.na_rampa((19, 57, 37), vr.FONTE["casaco"]) == 3   # vizinho do 123824 em OKLab


def test_casaco_azul_e_contorno():
    a = _quadro()
    out = vr.recolorir(a, vr.VISUAIS["pokemon"])
    assert (out[2, 2, :3] == H("2f55c0")).all()
    assert (out[3, 3, :3] == H("0d1d5c")).all()
    assert (out[5, 5, :3] == H("06102e")).all()
    assert (out[15:17, 15:17] == a[15:17, 15:17]).all()      # pedaço < VERDE_MIN não é casaco
    assert (out[14, 2:6] == a[14, 2:6]).all()
    assert (out[..., 3] == a[..., 3]).all()


def test_rampas_sem_mascara_no_repo_recusam():
    with pytest.raises(ValueError):
        vr.recolorir(_quadro(), {"cabelo": ["000000"] * 6})


def test_criar_e_compor_na_ordem():
    a = _quadro()
    img = QImage(a.tobytes(), 20, 20, 80, QImage.Format.Format_RGBA8888).copy()
    vistos = []

    def depois(im):
        vistos.append(vr._np(im)[2, 2, :3].tolist())
        return im

    out = vr.compor(vr.criar("pokemon"), depois)(img)
    assert vistos == [list(H("2f55c0"))]                     # o recolor vem antes
    assert out.format() == img.format()

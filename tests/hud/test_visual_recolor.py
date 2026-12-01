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


def test_rampa_desconhecida_recusa():
    with pytest.raises(ValueError):
        vr.recolorir(_quadro(), {"chapeu": ["000000"]})


def _folha_idle() -> np.ndarray:
    import json
    from wired import condessa_ator as ca
    base = ca.ANCORA_JSON.parent
    d = json.loads((base / "condessa-sheet.json").read_text())
    fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
    f = fr[0]["frame"]
    return vr._np(QImage(str(base / "condessa-sheet.png")).copy(f["x"], f["y"], f["w"], f["h"]))


def test_witcher_no_quadro_real():
    """W1: o verde do casaco vira couro marrom, o cabelo vira prata, a íris vira dourado de bruxo com a
    pupila vertical; pele e silhueta ficam."""
    a = _folha_idle()
    out = vr.recolorir(a, vr.VISUAIS["witcher"], "witcher")
    assert (out[..., 3] == a[..., 3]).all()
    m = vr.mascaras(a)
    assert m["verde"].sum() > 500 and m["cabelo"].sum() > 1500 and 20 < m["olho"].sum() < 200
    v = vr.VISUAIS["witcher"]
    assert {"%02x%02x%02x" % tuple(c) for c in out[m["verde"]][:, :3]} <= set(v["casaco"])
    cab = {"%02x%02x%02x" % tuple(c) for c in out[m["cabelo"]][:, :3]}
    assert cab <= set(v["cabelo"]) and len(cab) >= 3
    olho = {"%02x%02x%02x" % tuple(c) for c in out[m["olho"]][:, :3]}
    assert olho <= set(v["olho"]) | {vr.PUPILA["witcher"]} and vr.PUPILA["witcher"] in olho
    pele = (a[..., :3] == vr._h("d6b18d")).all(-1) & (a[..., 3] > 0)
    assert pele.any() and (out[pele] == a[pele]).all()


def test_corte_da_caixa_nao_muda_nada():
    """O recolor só da caixa opaca (com a origem par) dá o mesmo que no canvas inteiro com margem larga."""
    a = _folha_idle()
    largo = np.zeros((a.shape[0] + 40, a.shape[1] + 36, 4), np.uint8)   # deslocamento par (a pupila)
    largo[20:20 + a.shape[0], 18:18 + a.shape[1]] = a
    for nome in ("witcher", "rebecca", "pokemon"):
        o1 = vr.recolorir(a, vr.VISUAIS[nome], nome)
        o2 = vr.recolorir(largo, vr.VISUAIS[nome], nome)[20:20 + a.shape[0], 18:18 + a.shape[1]]
        assert (o1 == o2).all(), nome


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

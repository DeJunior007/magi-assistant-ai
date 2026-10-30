"""CA-PET23: montar_olho.py com imagens sintéticas (alinhamento pela íris, brilhos fora do
círculo apagados, atlas com alfa)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("montar_olho", RAIZ / "tools/condessa_pet/montar_olho.py")
mo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mo)

FUNDO = (226, 226, 226)
N = 1024


def _tela(cor=FUNDO) -> Image.Image:
    return Image.new("RGB", (N, N), cor)


def _iris(cx: int, cy: int, r: int) -> Image.Image:
    im = _tela()
    d = ImageDraw.Draw(im)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(201, 138, 46), outline=(20, 18, 42), width=6)
    d.ellipse((cx - r + 20, cy - r + 10, cx + r - 20, cy), fill=(30, 20, 40))  # topo escuro
    d.ellipse((cx - 20, cy + r // 2, cx + 20, cy + r // 2 + 15), fill=(250, 230, 160))  # pílula clara
    return im


def _olho(cx: int, cy: int, r: int) -> Image.Image:
    """'Olho 10' sintético: esclera clara, a mesma íris e um cílio cobrindo o topo."""
    im = _tela()
    d = ImageDraw.Draw(im)
    d.ellipse((cx - 2 * r, cy - int(1.2 * r), cx + 2 * r, cy + int(1.2 * r)), fill=(254, 245, 236))
    im.paste(
        _iris(cx, cy, r).crop((cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4)), (cx - r - 4, cy - r - 4)
    )
    d.rectangle((cx - 2 * r, cy - int(1.3 * r), cx + 2 * r, cy - int(0.6 * r)), fill=(30, 26, 46))
    return im


def test_rotular_e_buracos():
    m = np.zeros((40, 40), bool)
    m[2:10, 2:10] = True
    m[20:30, 20:30] = True
    m[24:26, 24:26] = False  # buraco
    lab, n = mo.rotular(m)
    assert n == 2
    assert mo.maior_componente(m).sum() == 96
    assert mo.preencher_buracos(m)[25, 25]
    assert not mo.preencher_buracos(m)[15, 15]


def test_detecta_iris_e_alinha_pelo_centro():
    cx, cy, r = 470, 530, 200
    det = mo.detectar_iris(np.asarray(_iris(cx, cy, r), dtype=np.float32))
    assert det[0] == pytest.approx(cx, abs=6) and det[1] == pytest.approx(cy, abs=6)
    assert det[2] == pytest.approx(r, rel=0.05)
    # o olho 10 está deslocado em relação à ficha da íris: acha o mesmo enquadramento
    olho = np.asarray(_olho(cx + 40, cy - 24, r), dtype=np.float32)
    ox, oy = mo.localizar_iris(olho, np.asarray(_iris(cx, cy, r), dtype=np.float32), det)
    assert ox == pytest.approx(cx + 40, abs=8) and oy == pytest.approx(cy - 24, abs=8)
    # camadas de fontes diferentes, enquadradas pelos seus centros, ficam com a íris no meio
    for img, (x, y) in ((_iris(cx, cy, r), det[:2]), (_olho(cx + 40, cy - 24, r), (ox, oy))):
        q = mo.enquadrar(img.convert("RGBA"), x, y, escala=0.4)
        arr = np.asarray(q, dtype=np.float32)
        laranja = (arr[..., 0] > 170) & (arr[..., 2] < 90)
        ys, xs = np.nonzero(laranja)
        assert xs.min() + xs.max() == pytest.approx(mo.LADO, abs=10)


def test_apaga_brilho_fora_do_circulo():
    a = np.zeros((512, 512), np.float32)
    a[250:262, 240:270] = 1.0  # traço dentro da íris
    a[300:304, 100:230] = 1.0  # barra longa que sai do círculo
    a[30:40, 30:40] = 1.0  # ponto solto bem fora
    out = mo.apagar_fora_do_circulo(a, 256, 256, 100)
    assert out[255, 255] == 1.0
    assert out[302, 200] == 0.0  # a parte de dentro da barra também sai
    assert out[35, 35] == 0.0
    assert out.sum() == pytest.approx(12 * 30)


def test_matte_fundo_transparente_borda_suave():
    im = np.full((64, 64, 3), 226, np.float32)
    im[20:40, 20:40] = (30, 26, 46)
    im[20:40, 19] = 140  # pixel de borda antisserrilhado
    a = mo.matte(im, mo.cor_de_fundo(im))
    assert a[0, 0] == 0 and a[30, 30] == 1
    assert 0 < a[30, 19] <= 1


def test_atlas_com_alfa(tmp_path):
    camadas = {}
    for i, nome in enumerate(("olho_iris", "boca_a", "sobrancelha_neutra")):
        im = Image.new("RGBA", (mo.LADO, mo.LADO), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((100 + i * 20, 150, 300, 260 + i * 30), fill=(200, 100, 50, 255))
        camadas[nome] = im
    atlas, meta = mo.montar_atlas(camadas, {"olho_iris": (256.0, 256.0)}, lado=1024)
    assert atlas.mode == "RGBA" and atlas.size == (1024, 1024)
    a = np.asarray(atlas.getchannel("A"))
    assert a.min() == 0 and a.max() == 255
    for nome, r in meta["camadas"].items():
        rec = atlas.crop((r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]))
        orig = camadas[nome].crop((*r["origem"], r["origem"][0] + r["w"], r["origem"][1] + r["h"]))
        assert np.array_equal(np.asarray(rec), np.asarray(orig))
    assert meta["camadas"]["olho_iris"]["centro_iris"] == [256.0, 256.0]
    json.dumps(meta)


def test_desenhos_por_codigo():
    neutra = mo.sobrancelha("neutra")
    assert neutra.getbbox() is not None
    brava = np.asarray(mo.sobrancelha("brava"))
    triste = np.asarray(mo.sobrancelha("triste"))
    assert np.array_equal(triste, brava[:, ::-1])
    assert mo.boca_mbp().getbbox() is not None

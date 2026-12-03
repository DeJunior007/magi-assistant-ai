"""SDD hud-graficos, A1: as molduras das unidades recoloridas sem mexer em mais nada."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from wired import santuario

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_molduras_cor as mc  # noqa: E402
from PIL import Image  # noqa: E402

pytestmark = pytest.mark.skipif(not santuario.camadas_ok(), reason="sem as camadas do santuário")


@pytest.mark.parametrize("verde,menor", [(1.0, 8), (mc.VERDE_APAGADO, 6.5)])
def test_so_as_tres_caixas_mudam(verde, menor):
    a = np.asarray(Image.open(santuario.MOLDURAS_PATH).convert("RGBA"))
    b = mc.recolorir(a, verde)
    dentro = np.zeros(a.shape[:2], bool)
    for (x0, y0, x1, y1), _ in mc.UNIDADES:
        dentro[y0:y1, x0:x1] = True
    assert (a[~dentro] == b[~dentro]).all()
    assert (a[..., 3] == b[..., 3]).all()
    assert min(mc.distancias(b)) >= menor


def test_nao_grava_por_cima():
    with pytest.raises(SystemExit):
        mc.main([str(santuario.MOLDURAS_PATH)])

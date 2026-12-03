"""O ``import fala_texto`` do HUD: é o mesmo módulo do núcleo (``magi/common/fala_texto.py``, só biblioteca
padrão). A boca, o balão e o som seguem uma lista só (specs/condessa-voz, R2)."""

import sys
from pathlib import Path

_RAIZ = str(Path(__file__).resolve().parents[1])
if _RAIZ not in sys.path:
    sys.path.append(_RAIZ)

import magi.common.fala_texto as _comum  # noqa: E402

sys.modules[__name__] = _comum

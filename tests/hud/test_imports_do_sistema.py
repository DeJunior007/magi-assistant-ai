"""O HUD roda com o python do **sistema** (``/usr/bin/python3``), que não tem o que o ``.venv`` tem: um
``import scipy`` em ``hud/wired`` passa em todos os testes e o HUD não abre (2026-12-02). Aqui só se leem os
imports (``ast``), a partir dos programas do HUD e de todos os módulos de ``hud/wired``; o python do sistema
não precisa estar na máquina.

Vale: a biblioteca padrão, ``SISTEMA`` e os módulos do próprio HUD. ``hud/tools`` pode usar o que quiser, mas
o HUD não importa de lá. Import opcional (dentro de ``try`` que pega o ``ImportError``) ou só de tipos
(``TYPE_CHECKING``) não conta.
"""

import ast
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
HUD = RAIZ / "hud"
SISTEMA = {"PySide6", "numpy"}  # instalados no sistema; não acrescente sem conferir com o /usr/bin/python3
PROGRAMAS = ("gamerhud.py", "condessa_overlay.py", "magi_tray.py", "gamerhud-watch.py", "magi-view.py")
PEGA = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def _pega(h: ast.ExceptHandler) -> bool:
    if h.type is None:
        return True
    return any(isinstance(n, ast.Name) and n.id in PEGA for n in ast.walk(h.type))


def _imports(no: ast.AST):
    """(linha, módulo) dos imports que derrubam quem importa ou chama, em qualquer função."""
    if isinstance(no, ast.Import):
        yield from ((no.lineno, a.name) for a in no.names)
    elif isinstance(no, ast.ImportFrom):
        if no.level:       # relativo: módulo do próprio pacote (``..tools`` sai de ``wired``)
            if no.level > 1 and "tools" in ((no.module or "").split(".")[0], *(a.name for a in no.names)):
                yield no.lineno, "hud.tools"
            return
        yield no.lineno, no.module
        if no.module in ("hud", "wired"):      # ``from hud import tools``
            yield from ((no.lineno, f"{no.module}.{a.name}") for a in no.names)
    elif isinstance(no, ast.If) and "TYPE_CHECKING" in ast.unparse(no.test):
        for f in no.orelse:
            yield from _imports(f)
    elif isinstance(no, ast.Try) and any(map(_pega, no.handlers)):
        for f in [*(x for h in no.handlers for x in h.body), *no.orelse, *no.finalbody]:
            yield from _imports(f)
    else:
        for f in ast.iter_child_nodes(no):
            yield from _imports(f)


def fora_do_sistema(fonte: str) -> list[tuple[int, str]]:
    """Os imports que o python do sistema não acha (ou que vêm de ``hud/tools``)."""
    locais = {p.stem for p in HUD.glob("*.py")} | {"wired", "hud"}
    pode = set(sys.stdlib_module_names) | SISTEMA | locais
    return [(n, m) for n, m in _imports(ast.parse(fonte)) if "tools" in m.split(".")[:2]
            or (m.split(".")[0] not in pode and not (m.startswith("magi.") and _magi_puro(m)))]


_VENDO: dict[str, bool] = {}


def _magi_puro(m: str) -> bool:
    """O módulo do MAGI (e os pacotes acima dele) também só importa o que o sistema tem (``claude_usage``)."""
    if m in _VENDO:        # já visto, ou dois módulos que se importam
        return _VENDO[m]
    _VENDO[m] = True
    partes = m.split(".")
    arquivos = [RAIZ.joinpath(*partes[:k], "__init__.py") for k in range(1, len(partes))]
    arquivos.append(RAIZ.joinpath(*partes).with_suffix(".py"))
    _VENDO[m] = arquivos[-1].exists() and not any(fora_do_sistema(a.read_text(encoding="utf-8"))
                                                  for a in arquivos if a.exists())
    return _VENDO[m]


def _arquivos() -> list[Path]:
    """Todos os de ``hud/wired``, os programas e os módulos soltos de ``hud/`` que eles alcançam."""
    fila = [*(HUD / p for p in PROGRAMAS), *HUD.glob("wired/**/*.py")]
    vistos: list[Path] = []
    while fila:
        p = fila.pop()
        if p in vistos or not p.exists():
            continue
        vistos.append(p)
        for no in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            nomes = [a.name for a in no.names] if isinstance(no, ast.Import) else (
                [no.module or ""] if isinstance(no, ast.ImportFrom) and not no.level else [])
            fila += [HUD / f"{n.removeprefix('hud.').split('.')[0]}.py" for n in nomes]
    return sorted(vistos)


@pytest.mark.parametrize("p", _arquivos(), ids=lambda p: str(p.relative_to(HUD)))
def test_so_importa_o_que_o_python_do_sistema_tem(p):
    ruins = fora_do_sistema(p.read_text(encoding="utf-8"))
    assert not ruins, f"{p.name}: o HUD roda no /usr/bin/python3, que não tem {ruins}"


def test_os_programas_do_hud_entram_na_conta():
    nomes = {str(p.relative_to(HUD)) for p in _arquivos()}
    assert {"gamerhud.py", "condessa_overlay.py", "magi_tray.py", "wired/acessorio_camada.py",
            "hud_bridge.py"} <= nomes
    assert not any(n.startswith("tools/") for n in nomes)


def test_a_analise_pega_os_casos():
    assert fora_do_sistema("from scipy import ndimage as nd") == [(1, "scipy")]
    assert fora_do_sistema("def f():\n    import scipy.ndimage") == [(2, "scipy.ndimage")]
    assert fora_do_sistema("import tools.condessa_temas") and fora_do_sistema("from hud.tools import x")
    assert fora_do_sistema("from hud import tools") and fora_do_sistema("from ..tools import x")
    assert fora_do_sistema("from magi.core.service import main")
    assert fora_do_sistema("try:\n    import scipy\nexcept ValueError:\n    pass")
    assert not fora_do_sistema("try:\n    import scipy\nexcept ImportError:\n    scipy = None")
    assert fora_do_sistema("try:\n    import json\nexcept ImportError:\n    import scipy")
    assert not fora_do_sistema("import os, numpy as np\nfrom PySide6.QtGui import QImage\n"
                               "from . import palco")
    assert not fora_do_sistema("if TYPE_CHECKING:\n    from scipy import ndimage")

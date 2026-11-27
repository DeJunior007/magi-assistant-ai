"""Lista fechada dos caracteres que a tela principal do HUD pode mostrar (SDD specs/santuario, F0).

A MAGI Pixel (``hud/fonts/MAGIPixel.ttf``) precisa de um glifo para cada um deles (D7: tudo em MAGI
Pixel, relógio e japonês inclusive). A lista vem de duas partes:

- **código**: os caracteres de todo literal de texto (sem docstrings) dos módulos que desenham a tela
  principal e o balão (``FONTES``) e das strings do ``specs/santuario/layout.js``;
- **dinâmicos** (``DINAMICOS``): o ASCII imprimível inteiro, as letras do português com acento
  (maiúsculas e minúsculas: a fala da Condessa no balão é texto livre), os dias e meses em pt-BR e
  a pontuação comum.

Só biblioteca padrão: roda tanto no ``.venv`` do repo (teste) quanto no venv da fonte (gerador).

Uso: ``.venv/bin/python hud/tools/glifos_hud.py`` regrava ``hud/fonts/glifos-hud.txt``.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
LISTA = RAIZ / "hud" / "fonts" / "glifos-hud.txt"

# módulos cujos textos aparecem na tela principal / no balão da Condessa
FONTES = (
    "hud/wired/main_screen.py",
    "hud/wired/kit.py",
    "hud/wired/data.py",
    "hud/wired/theme.py",
    "hud/wired/palco.py",
    "hud/wired/integration.py",
    "hud/wired/reactions.py",
    "hud/wired/reacoes/*.py",
)
LAYOUT_JS = ("specs/santuario/layout.js",)

DINAMICOS = "".join((
    "".join(chr(c) for c in range(0x21, 0x7F)),  # ASCII imprimível
    "ÁÀÂÃÉÊÍÓÔÕÚÜÇáàâãéêíóôõúüç",  # português (Latin-1)
    "segunda terça quarta quinta sexta sábado domingo",
    "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro",
    "月火水木金土日曜",  # dias da semana em japonês (JP_DAYS)
    "·…—–‘’“”«»°ºª%/:→←↑↓",
))


def _docstrings(arvore: ast.AST) -> set[int]:
    """ids dos nós Constant que são docstring (ou string solta como instrução)."""
    ids = set()
    for no in ast.walk(arvore):
        valor = getattr(no, "value", None)
        if isinstance(no, ast.Expr) and isinstance(valor, ast.Constant) and isinstance(valor.value, str):
            ids.add(id(valor))
    return ids


def literais_py(caminho: Path) -> set[str]:
    """Caracteres dos literais de texto de um módulo Python (f-strings inclusive, sem docstrings)."""
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    fora = _docstrings(arvore)
    chars: set[str] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Constant) and isinstance(no.value, str) and id(no) not in fora:
            chars.update(no.value)
    return chars


_JS_COMENTARIO = re.compile(r"/\*.*?\*/|(?<![:'\"])//[^\n]*", re.S)
_JS_STRING = re.compile(r"'((?:\\.|[^'\\\n])*)'|\"((?:\\.|[^\"\\\n])*)\"|`((?:\\.|[^`\\])*)`")


def literais_js(caminho: Path) -> set[str]:
    """Caracteres das strings de um .js (sem os comentários)."""
    src = _JS_COMENTARIO.sub("", caminho.read_text(encoding="utf-8"))
    chars: set[str] = set()
    for m in _JS_STRING.finditer(src):
        chars.update(next(g for g in m.groups() if g is not None))
    return chars


def _visivel(ch: str) -> bool:
    return not ch.isspace() and ord(ch) >= 0x21 and not (0x7F <= ord(ch) < 0xA0) and ch != "️"


def caracteres(raiz: Path = RAIZ) -> set[str]:
    """Todo caractere visível que a tela principal pode mostrar (sem espaços nem controle)."""
    chars = set(DINAMICOS)
    for padrao in FONTES:
        for caminho in sorted(raiz.glob(padrao)):
            chars |= literais_py(caminho)
    for rel in LAYOUT_JS:
        caminho = raiz / rel
        if caminho.exists():
            chars |= literais_js(caminho)
    return {ch for ch in chars if _visivel(ch)}


def japoneses(chars: set[str]) -> set[str]:
    """Os que vêm da DotGothic16: kana, kanji e a pontuação japonesa (U+3000 em diante)."""
    return {ch for ch in chars if ord(ch) >= 0x3000}


def texto(chars: set[str]) -> str:
    return "".join(sorted(chars))


def ler_lista(caminho: Path = LISTA) -> set[str]:
    """A lista gravada em ``glifos-hud.txt`` (uma linha com os caracteres, ordenados)."""
    return {ch for ch in caminho.read_text(encoding="utf-8") if _visivel(ch)}


def main() -> int:
    chars = caracteres()
    LISTA.write_text(texto(chars) + "\n", encoding="utf-8")
    jp = japoneses(chars)
    print(f"{LISTA.relative_to(RAIZ)}: {len(chars)} caracteres ({len(chars) - len(jp)} latinos e símbolos, "
          f"{len(jp)} japoneses)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

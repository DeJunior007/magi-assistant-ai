"""MAGI Pixel (SDD santuario, F0): todo caractere que a tela principal mostra tem glifo, e a fonte
carrega pelo ``fonts.py`` com a chave "pixel"."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtGui import QFont, QRawFont, QTextLayout
from wired import fonts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import glifos_hud  # noqa: E402

TTF = fonts.FONT_DIR / "MAGIPixel.ttf"


@pytest.fixture(scope="module")
def raw() -> QRawFont:
    r = QRawFont(str(TTF), 13, QFont.HintingPreference.PreferFullHinting)
    assert r.isValid()
    return r


def _sem_glifo(raw: QRawFont, chars: set[str]) -> str:
    return "".join(sorted(ch for ch in chars if not raw.supportsCharacter(ord(ch))))


def _desenhado_com(texto: str, f: QFont) -> set[str]:
    """As famílias que o Qt usa de verdade para desenhar o texto (com os fallbacks)."""
    lay = QTextLayout(texto, f)
    lay.beginLayout()
    lay.createLine()
    lay.endLayout()
    return {g.rawFont().familyName() for g in lay.glyphRuns()}


def test_lista_gravada_tem_glifo(raw):
    lista = glifos_hud.ler_lista()
    assert len(lista) > 200
    assert _sem_glifo(raw, lista) == ""


def test_textos_atuais_do_codigo_tem_glifo(raw):
    """Varre o código agora: um texto novo com caractere sem glifo quebra aqui (regere a fonte)."""
    chars = glifos_hud.caracteres()
    assert _sem_glifo(raw, chars) == ""
    assert len(glifos_hud.japoneses(chars)) >= 100


def test_lista_gravada_cobre_os_dinamicos():
    lista = glifos_hud.ler_lista()
    assert set("月火水木金土日曜発話中°%·…—/:") <= lista
    assert set("áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ") <= lista


def test_carrega_pelo_fonts_py():
    assert fonts.load()["pixel"]
    f = fonts.font("pixel", 26)
    assert f.families()[0] == "MAGI Pixel"
    assert f.pixelSize() == 26
    assert f.hintingPreference() == QFont.HintingPreference.PreferFullHinting
    # não o ``QFontMetrics.inFont``: ele responde pelas fontes do sistema (falso num PC sem Noto CJK)
    assert _desenhado_com("曜", f) == _desenhado_com("ç", f) == {"MAGI Pixel"}


def test_grade_casa_com_13px(raw):
    """Em 13 px um ponto da grade é 1 px: avanços inteiros (A = 6, kanji = 14), com o hinting do fonts.py."""
    gi = raw.glyphIndexesForString("A曜")
    adv = raw.advancesForGlyphIndexes(gi)
    assert [round(a.x(), 3) for a in adv] == [6.0, 14.0]


def test_outras_fontes_sem_mudanca():
    assert fonts.FAMILIES["jp"] == "Zen Kaku Gothic New"
    assert fonts.font("jp", 20).hintingPreference() == QFont.HintingPreference.PreferNoHinting

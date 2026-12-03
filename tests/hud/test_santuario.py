"""Santuário (SDD specs/santuario, T1): camadas do repo, cache por tamanho, deslocamento do plano do
ambiente, papel de fora (sintético; o papel real é arte de terceiros e nunca entra no repo)."""

import json

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage, QPainter
from wired import santuario as st

W, H = 64, 36  # camadas sintéticas (REF trocado para isto)
AZUL, VERMELHO, VERDE, MAGENTA = QColor("#1020c0"), QColor("#e01010"), QColor("#10d010"), QColor("#ff00ff")


@pytest.fixture(autouse=True)
def _isolado(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(tmp_path / "papel"))
    st.limpar_cache()
    st.definir_deslocamento(0, 0)
    yield
    st.limpar_cache()
    st.definir_deslocamento(0, 0)


def _img(cor: QColor | None, coluna: int | None = None, cor_col: QColor | None = None) -> QImage:
    img = QImage(W, H, QImage.Format.Format_ARGB32)
    img.fill(cor if cor is not None else QColor(0, 0, 0, 0))
    if coluna is not None:
        for y in range(H):
            img.setPixelColor(coluna, y, cor_col)
    return img


@pytest.fixture
def sinteticas(tmp_path, monkeypatch):
    """céu azul; ambiente transparente com uma coluna vermelha em x=10; molduras com uma verde em x=20."""
    d = tmp_path / "camadas"
    d.mkdir()
    _img(AZUL).save(str(d / "ceu.png"))
    _img(None, 10, VERMELHO).save(str(d / "ambiente.png"))
    _img(None, 20, VERDE).save(str(d / "molduras.png"))
    monkeypatch.setattr(st, "CEU_PATH", d / "ceu.png")
    monkeypatch.setattr(st, "AMBIENTE_PATH", d / "ambiente.png")
    monkeypatch.setattr(st, "MOLDURAS_PATH", d / "molduras.png")
    monkeypatch.setattr(st, "REF", (W, H))
    monkeypatch.setattr(st, "BASE_W", W)
    monkeypatch.setattr(st, "BASE_H", H)
    return d


def _pintar(fn, s: float = 1.0, **kw) -> QImage:
    tam = st.tamanho_dispositivo(s)
    img = QImage(tam, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.scale(s, s)
    fn(p, s, **kw)
    p.end()
    return img


def _cor(img: QImage, x: int, y: int = 5) -> str:
    return img.pixelColor(x, y).name()


# ------------------------------------------------------------------ camadas do repo


def test_camadas_do_repo_no_tamanho_do_monitor():
    assert st.camadas_ok()
    for nome, path in st.caminhos().items():
        img = QImage(str(path))
        assert (img.width(), img.height()) == st.REF, nome
    assert not QImage(str(st.AMBIENTE_PATH)).allGray()  # carregou de verdade
    assert QImage(str(st.MOLDURAS_PATH)).hasAlphaChannel()
    assert QImage(str(st.AMBIENTE_PATH)).hasAlphaChannel()


# ------------------------------------------------------------------ cache e reamostragem


def test_cache_por_tamanho(sinteticas):
    a = st.no_dispositivo("ambiente", QSize(W, H))
    assert a is st.no_dispositivo("ambiente", QSize(W, H))
    b = st.no_dispositivo("ambiente", QSize(W * 3 // 2, H * 3 // 2))
    assert (b.width(), b.height()) == (W * 3 // 2, H * 3 // 2)
    assert b is not a
    assert st.no_dispositivo("ambiente", QSize(W * 3 // 2, H * 3 // 2)) is b


def test_escala_inteira_sem_suavizar_e_fracionaria_suave(sinteticas):
    x2 = st.no_dispositivo("ambiente", QSize(W * 2, H * 2)).toImage()
    assert {x2.pixelColor(20, 3).name(), x2.pixelColor(21, 3).name()} == {VERMELHO.name()}
    assert x2.pixelColor(19, 3).alpha() == 0 and x2.pixelColor(22, 3).alpha() == 0
    frac = st.no_dispositivo("ambiente", QSize(W * 3 // 2, H * 3 // 2)).toImage()
    alfas = {frac.pixelColor(x, 3).alpha() for x in range(12, 18)}
    assert any(0 < a < 255 for a in alfas)  # suave: borda com meio-tom


# ------------------------------------------------------------------ deslocamento


def test_sem_deslocamento_camadas_no_lugar(sinteticas):
    fundo = _pintar(st.paint_fundo)
    assert _cor(fundo, 10) == VERMELHO.name()
    assert _cor(fundo, 0) == AZUL.name()
    mold = _pintar(st.paint_molduras)
    assert _cor(mold, 20) == VERDE.name()


def test_deslocamento_move_ambiente_e_fracao_do_ceu_mas_nao_molduras(sinteticas):
    st.definir_deslocamento(6, 0)
    assert st.deslocamento() == (6, 0)
    fundo = _pintar(st.paint_fundo, fracao_ceu=0.5)
    assert _cor(fundo, 16) == VERMELHO.name()
    assert _cor(fundo, 10) == AZUL.name()
    # o céu andou 3 px: a faixa da esquerda fica na cor de reserva
    assert _cor(fundo, 1) == QColor(st.FALLBACK).name()
    assert _cor(fundo, 3) == AZUL.name()
    mold = _pintar(st.paint_molduras)
    assert _cor(mold, 20) == VERDE.name()
    assert mold.pixelColor(26, 5).alpha() == 0


def test_deslocamento_respeita_a_escala_do_dispositivo(sinteticas):
    st.definir_deslocamento(4, 2)  # em px do dispositivo, não da base
    fundo = _pintar(st.paint_fundo, s=2.0)
    assert _cor(fundo, 24, 10) == VERMELHO.name()
    assert _cor(fundo, 25, 10) == VERMELHO.name()


# ------------------------------------------------------------------ papel de fora


def test_papel_de_fora_so_se_existir(sinteticas, tmp_path):
    antes = _pintar(st.paint_molduras)
    assert antes.pixelColor(40, 10).alpha() == 0  # sem o papel de fora: a moldura como está
    pasta = tmp_path / "papel"
    pasta.mkdir()
    papel = QImage(8, 6, QImage.Format.Format_ARGB32)
    papel.fill(MAGENTA)
    papel.save(str(pasta / "papel.png"))
    (pasta / "papel.json").write_text(json.dumps({"x": 36, "y": 8, "w": 8, "h": 6}))
    depois = _pintar(st.paint_molduras)
    assert _cor(depois, 40, 10) == MAGENTA.name()
    assert depois.pixelColor(35, 10).alpha() == 0 and depois.pixelColor(44, 10).alpha() == 0
    assert _cor(depois, 20) == VERDE.name()
    # no dobro do tamanho o papel cai no dobro do lugar
    x2 = _pintar(st.paint_molduras, s=2.0)
    assert _cor(x2, 80, 20) == MAGENTA.name() and x2.pixelColor(70, 20).alpha() == 0


def test_papel_recortado_deixa_ver_a_madeira(sinteticas, tmp_path):
    """O papel de fora pode vir recortado pela folha: no transparente dele fica a moldura de baixo."""
    pasta = tmp_path / "papel"
    pasta.mkdir()
    papel = QImage(8, 6, QImage.Format.Format_ARGB32)
    papel.fill(MAGENTA)
    papel.setPixelColor(0, 0, QColor(0, 0, 0, 0))
    papel.save(str(pasta / "papel.png"))
    (pasta / "papel.json").write_text(json.dumps({"x": 20, "y": 8, "w": 8, "h": 6}))
    img = _pintar(st.paint_molduras)
    assert _cor(img, 20, 8) == VERDE.name() and _cor(img, 21, 8) == MAGENTA.name()


def test_papel_so_png_sem_json_e_ignorado(sinteticas, tmp_path):
    pasta = tmp_path / "papel"
    pasta.mkdir()
    papel = QImage(8, 6, QImage.Format.Format_ARGB32)
    papel.fill(MAGENTA)
    papel.save(str(pasta / "papel.png"))
    assert _pintar(st.paint_molduras).pixelColor(40, 10).alpha() == 0


def test_papel_padrao_fica_no_local_share(monkeypatch, tmp_path):
    monkeypatch.delenv("MAGI_SANTUARIO_DIR")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert st.papel_dir() == tmp_path / ".local" / "share" / "magi" / "santuario"


# ------------------------------------------------------------------ reserva


def test_sem_camadas_pinta_a_reserva(sinteticas, monkeypatch, tmp_path):
    monkeypatch.setattr(st, "CEU_PATH", tmp_path / "nao-existe.webp")
    monkeypatch.setattr(st, "MOLDURAS_PATH", tmp_path / "nao-existe-2.webp")
    assert not st.camadas_ok()
    fundo = _pintar(st.paint_fundo)
    assert _cor(fundo, 0) == QColor(st.FALLBACK).name()
    assert _cor(fundo, 10) == VERMELHO.name()  # o ambiente que existe ainda entra
    mold = _pintar(st.paint_molduras)
    assert all(mold.pixelColor(x, 5).alpha() == 0 for x in range(W))

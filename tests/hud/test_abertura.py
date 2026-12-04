"""A abertura "Boot MAGI" e o fechamento do HUD (2026-12-04)."""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from wired import abertura as ab

QHD = QSize(2560, 1440)


def _foto(cor="#ff8800") -> QPixmap:
    pm = QPixmap(QHD)
    pm.fill(QColor(cor))
    return pm


def _mascara() -> QImage:
    m = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
    m.fill(Qt.GlobalColor.transparent)
    p = QPainter(m)
    p.fillRect(QRect(1200, 700, 60, 180), QColor("#ffffff"))
    p.end()
    return m


def _quadro(a: ab.Abertura, t: float) -> QImage:
    img = QImage(QHD, QImage.Format.Format_RGB32)
    p = QPainter(img)
    a.pintar(p, t)
    p.end()
    return img


def test_silhueta_da_mascara_com_folga():
    caixa, sombra, brilho = ab.silhueta(_mascara())
    assert caixa.contains(QRect(1200, 700, 60, 180))
    assert caixa.width() == 60 + 2 * ab.FOLGA_SIL
    assert sombra.size() == brilho.size() == caixa.size()
    # o brilho é esfumado: passa da borda da silhueta, mais fraco
    assert QColor.fromRgba(brilho.pixel(ab.FOLGA_SIL - 6, caixa.height() // 2)).alpha() > 0


def test_mascara_vazia_sem_silhueta():
    m = QImage(QHD, QImage.Format.Format_ARGB32_Premultiplied)
    m.fill(Qt.GlobalColor.transparent)
    assert ab.silhueta(m) is None
    assert ab.silhueta(None) is None


def test_capa_escura_antes_de_comecar():
    a = ab.Abertura(QHD)
    img = _quadro(a, 0.0)
    assert QColor(img.pixel(10, 10)) == ab.FUNDO
    assert not a.acabou(100.0)  # sem foto, a capa fica


def test_abertura_chega_na_foto_e_acaba():
    a = ab.Abertura(QHD)
    a.comecar(0.0, _foto(), _mascara())
    assert QColor(_quadro(a, 0.0).pixel(1280, 400)) == ab.FUNDO
    fim = _quadro(a, ab.DURACAO + 0.01)
    assert QColor(fim.pixel(1280, 400)).name() == "#ff8800"
    assert QColor(fim.pixel(1230, 800)).name() == "#ff8800"  # ela já sem casulo
    assert a.acabou(ab.DURACAO + 0.01)


def test_cascata_acende_o_cabecalho_antes_do_rodape():
    a = ab.Abertura(QHD)
    a.comecar(0.0, _foto(), None)
    t = ab.PAINEL_0 + ab.PAINEL_S + 0.01  # o cabeçalho já aceso, o rodapé (o último) ainda não
    img = _quadro(a, t)
    assert QColor(img.pixel(1280, 20)).name() == "#ff8800"  # cabeçalho aceso
    assert QColor(img.pixel(1280, 1420)) == ab.FUNDO  # rodapé ainda escuro


def test_fechamento_termina_escuro():
    a = ab.Abertura(QHD, inverso=True)
    a.comecar(0.0, _foto(), _mascara())
    assert QColor(_quadro(a, 0.0).pixel(1280, 400)).name() == "#ff8800"
    fim = ab.FECHAR_DE / ab.VEL_FECHAR + 0.01
    assert a.acabou(fim)
    assert QColor(_quadro(a, fim).pixel(1280, 400)) == ab.FUNDO

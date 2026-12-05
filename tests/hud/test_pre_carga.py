"""Pré-carga das imagens da abertura (``wired.pre_carga``): devolve o mesmo que a leitura direta."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QImage, QPixmap
from wired import cache_disco, pre_carga


@pytest.fixture
def pc(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_HUD_CACHE_DIR", str(tmp_path / "cache"))
    pre_carga.encerrar()
    yield pre_carga
    pre_carga.encerrar()


def _png(path, n):
    img = QImage(6, 5, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    for i in range(n):
        img.setPixelColor(i % 6, i % 5, QColor(40 * i % 256, 90, 200, 60 + 30 * i % 196))
    assert img.save(str(path))
    return path


def _bits(img):
    if isinstance(img, QPixmap):
        img = img.toImage()
    return img.format(), img.size(), bytes(img.constBits())


def _lista():
    return cache_disco.ler(pre_carga._NOME, pre_carga._CHAVE, ())


def test_sem_iniciar_so_le_o_arquivo(pc, tmp_path):
    a = _png(tmp_path / "a.png", 3)
    assert _bits(pc.imagem(a)) == _bits(QImage(str(a)))
    assert _bits(pc.pixmap(a)) == _bits(QPixmap(str(a)))
    pc.encerrar()
    assert _lista() is None  # fora do main() do HUD nada é anotado


def test_anota_e_na_proxima_entrega_igual(pc, tmp_path):
    a, b, c = (_png(tmp_path / f"{n}.png", i + 2) for i, n in enumerate("abc"))
    falta = tmp_path / "nao-existe.png"
    assert pc.iniciar() == 0  # 1ª abertura: nada anotado ainda
    pc.imagem(a)
    pc.pixmap(b)
    pc.imagem(falta)
    pc.imagem(a)
    pc.encerrar()
    assert _lista() == (str(a), str(b), str(falta))  # na ordem do 1º pedido, sem repetir

    assert pc.iniciar() == 3  # 2ª abertura: as três já começam a ser lidas
    assert _bits(pc.imagem(a)) == _bits(QImage(str(a)))
    assert _bits(pc.pixmap(b)) == _bits(QPixmap(str(b)))
    assert pc.imagem(falta).isNull() and QPixmap(str(falta)).isNull()
    assert _bits(pc.imagem(a)) == _bits(QImage(str(a)))  # 2º pedido do mesmo: lê de novo
    pc.imagem(c)
    pc.encerrar()
    assert _lista() == (str(a), str(b), str(falta), str(c))


def test_o_que_nao_foi_pedido_e_solto(pc, tmp_path):
    a, b = _png(tmp_path / "a.png", 2), _png(tmp_path / "b.png", 4)
    pc.iniciar()
    pc.imagem(a)
    pc.imagem(b)
    pc.encerrar()
    assert pc.iniciar() == 2
    pc.imagem(a)
    pc.encerrar()  # b ficou sem pedido: sai da memória e da lista
    assert pc._futuros == {} and pc._pool is None
    assert _lista() == (str(a),)


def test_arquivo_trocado_depois_da_lista(pc, tmp_path):
    a = _png(tmp_path / "a.png", 2)
    pc.iniciar()
    pc.imagem(a)
    pc.encerrar()
    _png(a, 5)  # a arte muda entre uma abertura e outra: a pré-carga lê o arquivo de agora
    pc.iniciar()
    assert _bits(pc.imagem(a)) == _bits(QImage(str(a)))


@pytest.mark.parametrize("rel", ["parts/head.png", "mouth/C2.png"])
def test_pixmap_igual_ao_qpixmap_do_arquivo(pc, tmp_path, rel):
    p = tmp_path / rel
    p.parent.mkdir(parents=True)
    _png(p, 7)
    pc.iniciar()
    pc.pixmap(p)
    pc.encerrar()
    pc.iniciar()
    pm = pc.pixmap(p)
    assert _bits(pm) == _bits(QPixmap(str(p))) and pm.hasAlphaChannel() == QPixmap(str(p)).hasAlphaChannel()

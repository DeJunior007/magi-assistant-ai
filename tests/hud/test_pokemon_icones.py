"""Os ícones das bandeiras baixam sozinhos e a bandeira troca com animação (2026-12-04). Sem rede: o ``get`` é
falso e os números são inventados."""

import json

import pytest
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage
from wired import pokemon_icones as pi
from wired import santuario_bandeiras as sb


def _png(w: int, h: int, cor: str = "#3f72c4") -> bytes:
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(0)
    for y in range(2, h - 2):
        for x in range(2, w - 2):
            img.setPixelColor(x, y, QColor(cor))
    buf = QByteArray()
    b = QBuffer(buf)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(b, "PNG")
    return bytes(buf)


@pytest.fixture(autouse=True)
def _limpo():
    pi.esquecer()
    yield
    pi.esquecer()


def test_icone_pequeno_ate_a_7a_geracao(tmp_path):
    pedidos = []

    def get(url):
        pedidos.append(url)
        return _png(40, 30)

    arq = pi.baixar(25, 0, tmp_path, get)
    assert arq.name == "25.png" and QImage(str(arq)).size().width() == 40
    assert pedidos == [pi.RAW + "versions/generation-vii/icons/25.png"]


def test_sem_icone_pequeno_reduz_o_desenho_grande(tmp_path):
    arq = pi.baixar(900, 0, tmp_path, lambda url: _png(96, 96))
    img = QImage(str(arq))
    assert img.height() <= pi.ALTURA and img.width() == img.height()  # recortado e reduzido por inteiro


def test_forma_pelo_id_da_api(tmp_path):
    def get(url):
        if url.startswith(pi.API):
            return json.dumps({"varieties": [{"pokemon": {"url": "https://x/pokemon/10/"}},
                                             {"pokemon": {"url": "https://x/pokemon/10123/"}}]}).encode()
        assert url.endswith("/10123.png")
        return _png(40, 30)

    assert pi.baixar(10, 1, tmp_path, get).name == "10-1.png"


def test_nao_png_falha_e_espera(tmp_path):
    pi.pedir(7, 0, tmp_path, lambda url: b"<html>", sincrono=True)
    assert not pi.chegou(7, 0)
    chamou = []
    pi.pedir(7, 0, tmp_path, lambda url: chamou.append(url) or _png(40, 30), sincrono=True)
    assert chamou == []  # dentro da espera da falha: nem tenta


def test_pedir_uma_vez_e_chegou(tmp_path):
    n = []
    pi.pedir(8, 0, tmp_path, lambda url: n.append(url) or _png(40, 30), sincrono=True)
    pi.pedir(8, 0, tmp_path, lambda url: n.append(url) or _png(40, 30), sincrono=True)
    assert len(n) == 1 and pi.chegou(8, 0) and (tmp_path / "8.png").exists()


class _P:
    nacional, forma, brilhante, ovo = 8, 0, False, False
    apelido, bola, nivel, desmaiado = None, "poke", 30, False
    tipos = ("agua",)


def test_bandeira_sem_desenho_pede_e_troca_com_animacao(tmp_path, monkeypatch):
    monkeypatch.setattr(sb, "pasta_desenhos", lambda: tmp_path)
    pedidos = []
    monkeypatch.setattr(pi, "pedir", lambda n, f, pasta: pedidos.append((n, f)))
    b = sb.Bandeira(0)
    p = _P()
    b.alvo = p
    t = 0.0
    for _ in range(40):
        b._quadro(t)
        t += 0.1
    assert b.passo == sb.ABERTA and b._desenho is None and pedidos == [(8, 0)]
    # o desenho chega
    (tmp_path / "8.png").write_bytes(_png(30, 24))
    monkeypatch.setattr(pi, "chegou", lambda n, f: True)
    passos = []
    for _ in range(40):
        b._quadro(t)
        passos.append(b.passo)
        t += 0.1
    assert min(passos) <= sb.VARA  # enrolou
    assert b.passo == sb.ABERTA and b._desenho is not None  # e desceu com o desenho


def test_paleta_tira_a_cor_do_desenho():
    img = QImage(20, 20, QImage.Format.Format_ARGB32)
    img.fill(0)
    for y in range(20):
        for x in range(20):
            if x in (0, 19) or y in (0, 19):
                img.setPixelColor(x, y, QColor("#101010"))  # contorno: fora
            elif y > 15:
                img.setPixelColor(x, y, QColor("#d03020"))  # um detalhe vermelho
            else:
                img.setPixelColor(x, y, QColor("#3f72c4"))  # o corpo azul
    pano, barra = sb.paleta(img)
    assert pano.blue() > pano.red()
    assert barra.red() > barra.blue()


def test_paleta_sem_desenho_fica_o_tipo():
    assert sb.paleta(None) is None
    vazio = QImage(4, 4, QImage.Format.Format_ARGB32)
    vazio.fill(0)
    assert sb.paleta(vazio) is None

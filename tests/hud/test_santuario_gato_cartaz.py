"""O gato do canto (o interruptor escondido da luz) e o cartaz da Ayanami por jogo (2026-12-29)."""

import json
import os

import numpy as np
import pytest
from PySide6.QtCore import QPointF, QRect, QSize
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from wired import santuario
from wired import santuario_cartaz as sc
from wired import santuario_gato as sg
from wired import tela_santuario as ts

QHD = QSize(2560, 1440)


@pytest.fixture(scope="module", autouse=True)
def app():
    return QGuiApplication.instance() or QGuiApplication([])


def _molduras() -> QImage:
    return QImage(str(santuario.caminhos()["molduras"])).convertToFormat(QImage.Format.Format_ARGB32)


def _pintar(gato: sg.Gato, base: QImage) -> QImage:
    img = base.copy(0, 0, 200, 140)
    p = QPainter(img)
    gato.pintar(p, 1.0)
    p.end()
    return img


def test_acha_os_olhos_na_arte_do_quarto():
    o = sg.olhos_de(_molduras())
    assert o is not None and o.caixas == sg.OLHOS[0][1] and o.traco.lightness() > 200 > o.rosto.lightness()


def test_sem_gato_na_arte_nao_ha_olhos():
    liso = QImage(200, 140, QImage.Format.Format_ARGB32)
    liso.fill(QColor("#0c121c"))
    assert sg.olhos_de(liso) is None


@pytest.mark.parametrize("ligou", [True, False])
def test_a_piscada_fecha_os_olhos_e_acaba_como_comecou(ligou):
    base, g = _molduras(), sg.Gato()
    g.piscar(ligou, sg.olhos_de(base), 10.0)
    limpo, mono, fechou = _pintar(g, base), 10.0, 0
    while g.vivo and mono < 20:
        _, prazo = g.tick(mono)
        fechou += g.vivo and _pintar(g, base) != limpo
        mono = min(prazo, mono + 0.05) + 1e-4
    assert fechou >= 4 and mono < 11.5
    assert _pintar(g, base) == limpo


def test_tema_sem_gato_mostra_o_logo_so_na_piscada():
    liso = QImage(200, 140, QImage.Format.Format_ARGB32)
    liso.fill(QColor("#0c121c"))
    g = sg.Gato()
    g.piscar(False, None, 0.0)
    g.tick(0.0)
    assert _pintar(g, liso) != liso
    g.tick(5.0)
    assert not g.vivo and _pintar(g, liso) == liso


def test_as_palpebras_do_logo_cobrem_os_olhos_dele():
    logo, c, liso = QImage(str(sg.LOGO)), sg.LOGO_CEL, QImage(200, 140, QImage.Format.Format_ARGB32)
    p = QPainter(liso)
    olhos = sg.Gato()._emprestado(p)
    p.end()
    cores = ("#ecc8f7", "#e296d6")
    pintados = {(x, y) for x in range(22) for y in range(21) if logo.pixelColor(x, y).name() in cores}
    caixas = [QRect((r.x() - 48) // c, (r.y() - 26) // c, 4, 4) for r in olhos.caixas]
    assert len(pintados) == 24 and all(any(r.contains(x, y) for r in caixas) for x, y in pintados)


def test_o_gato_so_e_botao_com_a_luz_na_gpu():
    t = ts.TelaSantuario()
    assert not t.no_gato(QPointF(96, 84), QHD) and t.gato_segurado(0.0) is None
    t.luz = object()
    assert t.no_gato(QPointF(96, 84), QHD) and not t.no_gato(QPointF(400, 84), QHD)
    assert t.no_gato(QPointF(72, 63), QSize(1920, 1080))


# ---------------------------------------------------------------- o cartaz


@pytest.fixture
def papeis(tmp_path, monkeypatch):
    monkeypatch.setattr(santuario, "papel_dir", lambda: tmp_path)
    santuario._PAPEL_VISTO[:] = [None, -1e9, None]
    (tmp_path / "papeis").mkdir()
    for nome, cor in (("papel", "#808080"), ("papeis/rpg", "#ff0000"), ("papeis/luta", "#0000ff")):
        img = QImage(212, 191, QImage.Format.Format_ARGB32)
        img.fill(QColor(cor))
        img.save(str(tmp_path / f"{nome}.png"))
    (tmp_path / "papel.json").write_text(json.dumps({"x": 10, "y": 20, "w": 212, "h": 191}), encoding="utf-8")
    yield tmp_path
    santuario._PAPEL_VISTO[:] = [None, -1e9, None]


def _cartaz(c: sc.Cartaz) -> np.ndarray:
    img = QImage(240, 220, QImage.Format.Format_RGB32)
    img.fill(QColor("#808080"))
    p = QPainter(img)
    c.pintar(p, 1.0)
    p.end()
    return np.frombuffer(img.constBits(), np.uint8).reshape(220, 240, 4)[20:211, 10:222, 2::-1].copy()


def _andar(c, mono, fim):
    while mono < fim:
        _, prazo = c.tick(mono)
        mono = min(prazo, mono + 0.5) + 1e-4
    return mono


def test_o_cartaz_troca_aos_poucos_e_volta(papeis):
    c = sc.Cartaz()
    assert c.caixa() == QRect(10, 20, 212, 191)
    assert (_cartaz(c) == 128).all() and c.tick(0.0) == (False, float("inf"))
    c.pedir("rpg")
    c.tick(1.0)
    vermelho = (_cartaz(c) == (255, 0, 0)).all(-1).mean()
    assert 0.05 < vermelho < 0.3  # começou pontilhado
    mono = _andar(c, 1.0, 4.0)
    assert (_cartaz(c) == (255, 0, 0)).all()
    c.pedir("luta")
    mono = _andar(c, mono, mono + 3)
    assert (_cartaz(c) == (0, 0, 255)).all()
    c.pedir(None)
    _andar(c, mono, mono + 3)
    assert (_cartaz(c) == 128).all()


def test_jogo_sem_cartaz_fica_no_de_sempre(papeis):
    c = sc.Cartaz()
    c.pedir("fazenda")
    assert c.tick(0.0) == (False, float("inf")) and (_cartaz(c) == 128).all()
    c.pedir("../papel")
    assert c.tick(1.0) == (False, float("inf"))


def test_quieto_troca_direto(papeis):
    c = sc.Cartaz()
    c.pedir("rpg")
    c.tick(0.0, quieto=True)
    assert (_cartaz(c) == (255, 0, 0)).all()


def test_a_tela_pede_o_cartaz_do_jogo(papeis):
    t = ts.TelaSantuario()
    t.pedir_telas("292030", "rpg")
    mono = 0.0
    while mono < 4:
        _, prazo = t.scene_tick(mono, QHD)
        mono = max(mono + 0.02, min(prazo, mono + 0.2))
    assert t.cartaz.id == "rpg" and (_cartaz(t.cartaz) == (255, 0, 0)).all()


def test_perguntar_o_lugar_do_cartaz_nao_abre_a_imagem_de_novo(papeis, monkeypatch):
    """A cada pintura e a cada tick o cartaz pergunta onde o papel está: abrir o PNG ali era 44% do trabalho
    do HUD (2026-12-30)."""
    lidas, ler = [], santuario._papel
    monkeypatch.setattr(santuario, "_papel", lambda chave: lidas.append(chave) or ler(chave))
    c = sc.Cartaz()
    tela = QImage(300, 300, QImage.Format.Format_ARGB32_Premultiplied)
    p = QPainter(tela)
    for k in range(40):
        c.tick(k / 10)
        c.pintar(p, 1.0)
    p.end()
    assert c.caixa() == QRect(10, 20, 212, 191) and len(lidas) == 1
    c.caixa().translate(5, 5)  # quem mexe na resposta não estraga a guardada
    assert c.caixa() == QRect(10, 20, 212, 191)
    js = papeis / "papel.json"
    js.write_text(json.dumps({"x": 30, "y": 20, "w": 212, "h": 191}), encoding="utf-8")
    os.utime(js, ns=(1, 1))
    santuario._PAPEL_VISTO[0] = None  # passou o 1 s do ``stat``
    assert c.caixa() == QRect(30, 20, 212, 191) and len(lidas) == 2


def test_perguntar_do_papel_nao_monta_a_pasta_de_novo(papeis, monkeypatch):
    """O cartaz e as molduras perguntam a cada pintura: dentro do 1 s, nem ``Path`` nem ``stat``."""
    vezes = []
    monkeypatch.setattr(santuario, "papel_dir", lambda: vezes.append(1) or papeis)
    chaves = {santuario._papel_chave() for _ in range(50)}
    assert len(chaves) == 1 and None not in chaves and len(vezes) == 1
    monkeypatch.setenv("MAGI_SANTUARIO_DIR", str(papeis / "outra"))  # outra pasta: olha na hora
    santuario._papel_chave()
    assert len(vezes) == 2

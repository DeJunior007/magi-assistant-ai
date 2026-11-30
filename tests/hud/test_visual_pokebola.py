"""Pokébola no lugar do Pochita (``wired.visual_pokebola``, acessório ``pokemon``).

Quadros e bola **sintéticos** (nada de arte de terceiros no repo); um teste usa as folhas da Condessa do
repo só para conferir que o Pochita real é achado e que de costas nada muda.
"""
from __future__ import annotations

import json

import numpy as np
from PySide6.QtGui import QColor, QImage
from wired import condessa_ator as ca
from wired import visual_pokebola as vp

VESTIDO, PREGA = (202, 194, 186), (101, 87, 95)
LARANJA, CONTORNO, OLHO, SERRA = (217, 95, 37), (61, 1, 22), (251, 247, 238), (142, 153, 170)
BOLA = (227, 53, 13)


def _quadro() -> np.ndarray:
    """40×30: vestido com uma prega vertical na coluna 30, Pochita 12×7 em (14..25, 12..18) com contorno,
    olho e a serra à direita."""
    a = np.zeros((30, 40, 4), np.uint8)
    a[2:28, 2:38] = (*VESTIDO, 255)
    a[2:28, 30] = (*PREGA, 255)
    a[11:20, 13:27] = (*CONTORNO, 255)
    a[12:19, 14:26] = (*LARANJA, 255)
    a[13, 16] = (*OLHO, 255)
    a[15, 27:29] = (*SERRA, 255)
    return a


def _qimg(a: np.ndarray) -> QImage:
    h, w = a.shape[:2]
    return QImage(np.ascontiguousarray(a).tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def _bola(tmp_path, lado=4):
    im = QImage(lado, lado, QImage.Format.Format_RGBA8888)
    im.fill(QColor(*BOLA))
    p = tmp_path / "pokemon" / vp.ARQUIVO
    p.parent.mkdir(parents=True)
    im.save(str(p))
    return p


def test_acha_o_pochita_pela_familia_laranja():
    m, caixa = vp.achar_pochita(_quadro())
    assert caixa == (14, 12, 25, 18)
    assert m.sum() == 12 * 7 - 1   # o olho não é laranja (entra pelo fechamento dos buracos ao apagar)
    sem = _quadro()
    sem[12:19, 14:26] = (*VESTIDO, 255)
    assert vp.achar_pochita(sem) is None


def test_pedacinho_laranja_nao_e_o_pochita():
    a = np.zeros((30, 40, 4), np.uint8)
    a[5:7, 5:8] = (*LARANJA, 255)   # 6 px: deitada, só um pedaço à vista
    assert vp.achar_pochita(a) is None


def test_troca_apaga_contorno_olho_serra_e_cola_a_bola(tmp_path):
    fn = vp.criar(_bola(tmp_path, lado=4))
    out = vp._np(fn(_qimg(_quadro())))
    # nada do Pochita sobra (laranja, contorno, olho, serra)
    for cor in (LARANJA, CONTORNO, OLHO, SERRA):
        assert not (out[..., :3] == cor).all(-1).any(), cor
    # a bola (12 px = o maior lado da caixa) centrada na caixa: x 14..25, y 9..20
    assert (out[9:21, 14:26, :3] == BOLA).all()
    assert not (out[8, 14:26, :3] == BOLA).any() and not (out[9:21, 13, :3] == BOLA).any()
    # em volta, a cor vizinha do corpo (vestido) e a prega continua inteira
    assert (out[11, 13, :3] == VESTIDO).all() and (out[15, 27, :3] == VESTIDO).all()
    assert (out[2:28, 30, :3] == PREGA).all()
    assert (out[..., 3] == _quadro()[..., 3]).all()   # silhueta igual: nada vira buraco


def test_na_borda_da_silhueta_vira_transparente():
    a = np.zeros((10, 10, 4), np.uint8)
    a[4, 4] = (*CONTORNO, 255)   # pixel solto: só vizinhos transparentes
    m = np.zeros((10, 10), bool)
    m[4, 4] = True
    assert vp.apagar(a, m)[4, 4, 3] == 0


def test_sem_o_sprite_nada_muda(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path))
    assert vp.caminho() == tmp_path / "pokemon" / "pokebola.png"
    assert not vp.disponivel()
    img = _qimg(_quadro())
    assert vp.criar()(img) is img
    _bola(tmp_path)
    assert vp.disponivel()


def test_quadros_reais_frente_troca_costas_nao(tmp_path):
    fn = vp.criar(_bola(tmp_path, lado=12))
    base = ca.ANCORA_JSON.parent
    for folha, tag, muda in (("condessa-sheet", "idle", True), ("costas2/costas2-sheet", "costas", False)):
        d = json.loads((base / f"{folha}.json").read_text())
        fr = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
        t = next(t for t in d["meta"]["frameTags"] if t["name"] == tag)
        f = fr[t["from"]]["frame"]
        img = QImage(str(base / f"{folha}.png")).copy(f["x"], f["y"], f["w"], f["h"])
        out = fn(img)
        assert (out is not img) == muda, tag
        if muda:
            a = vp._np(out)
            bola = (a[..., :3] == BOLA).all(-1)
            assert bola.sum() == 12 * 12
            assert not (vp.mascara_laranja(a) & ~bola).any()   # o vermelho da bola é da família laranja

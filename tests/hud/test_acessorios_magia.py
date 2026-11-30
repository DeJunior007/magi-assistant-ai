"""M1: a magia na troca de acessório (``wired.acessorio_magia`` e ``CondessaAtor.trocar_acessorio``).

Peças sintéticas (retângulos), nada de arte de jogo; a Condessa é a folha do repo.
"""
from __future__ import annotations

import json

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_camada as ac
from wired import acessorio_magia as mg
from wired import condessa_ator as ca

COR = (255, 0, 255)


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA"):
        monkeypatch.delenv(v, raising=False)


def _np(im: QImage) -> np.ndarray:
    return mg._np(im)


def _peca(base, id_="teste", w=12, h=8):
    pasta = base / id_
    pasta.mkdir(parents=True, exist_ok=True)
    meta = {}
    for v in ("frente", "virada", "costas", "sentada", "deitada"):
        im = QImage(w, h, QImage.Format.Format_ARGB32)
        im.fill(QColor(*COR))
        im.save(str(pasta / f"{v}.png"))
        meta[v] = {"pivo": [w // 2, h], "z": "frente"}
    (pasta / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": "cabeca", "vistas": meta}))
    return base


def _ator(base) -> ca.CondessaAtor:
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([base]))


def _pintar(at: ca.CondessaAtor, mono: float) -> np.ndarray:
    d = at.rect_dispositivo(1.0)
    img = QImage(d.width() + 80, d.height() + 80, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.translate(40 - d.x(), 40 - d.y())
    at.paint(p, mono)
    p.end()
    return _np(img)


def _magenta(a: np.ndarray) -> int:
    return int(((a[..., 0] > 200) & (a[..., 1] < 60) & (a[..., 2] > 200) & (a[..., 3] > 0)).sum())


# ---------------------------------------------------------------- a linha do tempo


def test_entrar_pontilhado_e_fases():
    m = mg.Magia(True, ("#e3350d", "#fff8e0"), 10.0)
    assert m.nivel(10.0) == 0 and m.nivel(10.29) == 0
    assert 0 < m.nivel(10.6) < 16
    assert m.nivel(10.9) == 16 and m.nivel(11.0) == 16
    assert m.estrela(10.1) is not None and m.estrela(10.3) is None
    assert m.estrela(10.0)[0] == 0 and m.estrela(10.25)[0] == 4    # 1 px → 9 px (braço 4)
    assert not m.estrela(10.05)[1] and m.estrela(10.2)[1]           # + e depois × (girou 45°)
    assert m.contorno(10.5) is not None and m.contorno(10.95) is None
    assert m.fecho(10.95) and not m.fecho(10.5)
    assert not m.acabou(10.99) and m.acabou(11.0)
    niveis = [m.nivel(10.3 + i * 0.01) for i in range(61)]
    assert niveis == sorted(niveis)                                  # só cresce


def test_sair_e_o_contrario_e_mais_curto():
    m = mg.Magia(False, ("#e3350d", "#fff8e0"), 0.0)
    assert m.nivel(0.0) == 16 and m.nivel(mg.SAIR_S) == 0
    assert m.fecho(0.01) is False                                    # o fecho é só da entrada
    assert m.acabou(mg.SAIR_S) and not m.acabou(mg.SAIR_S - 0.01)
    niveis = [m.nivel(i * 0.01) for i in range(81)]
    assert niveis == sorted(niveis, reverse=True)


def test_faiscas_sobem_nas_cores_e_cabem_na_caixa():
    centro, raio = (60.0, 60.0), 30.0
    m = mg.Magia(True, ("#e3350d", "#fff8e0"), 0.0, as_vezes="#ffd400", semente=7)
    cores = {QColor(c).rgb() for c in ("#e3350d", "#fff8e0", "#ffd400")}
    assert {QColor(f.cor).rgb() for f in m.faiscas} == cores
    assert sum(f.cor == "#ffd400" for f in m.faiscas) == mg.N_FAISCAS // 4
    assert m.particulas(0.05, centro, raio) == [] and m.particulas(0.75, centro, raio) == []
    x0, y0, x1, y1 = m.caixa(centro, raio)
    alturas = []
    for i in range(1, 60):
        t = 0.1 + i * 0.01
        ps = m.particulas(t, centro, raio)
        assert len(ps) <= mg.N_FAISCAS
        for x, y, tam, cor in ps:
            assert x0 <= x and x + tam - 1 <= x1 and y0 <= y and y + tam - 1 <= y1
            assert cor.rgb() in cores
        if ps:
            alturas.append(np.mean([y for _, y, _, _ in ps]))
    assert alturas[-1] < alturas[0] - raio * 0.5                    # sobem
    # a mesma semente repinta igual; outra, diferente
    m2 = mg.Magia(True, ("#e3350d", "#fff8e0"), 0.0, as_vezes="#ffd400", semente=7)
    assert m2.particulas(0.4, centro, raio) == m.particulas(0.4, centro, raio)
    # ao sair, também sobem
    s = mg.Magia(False, ("#e3350d", "#fff8e0"), 0.0, semente=3)
    ys = [np.mean([y for _, y, _, _ in ps]) for t in np.arange(0.1, 0.7, 0.05)
          if (ps := s.particulas(float(t), centro, raio))]
    assert len(ys) >= 3 and ys[-1] < ys[0]


def test_cores_do_pokemon_e_do_witcher():
    assert mg.cores_de("pokemon") == (("#e3350d", "#fff8e0"), "#ffd400")
    assert mg.cores_de("witcher")[1] == "#e0402a"
    assert mg.cores_de("narrativa")[0][1] == "#ffd36b"               # humor vira dourado por ora
    assert mg.cores_de("nao-existe") == (("#ffd36b", "#fff8e0"), None)


def test_estrela_px():
    assert mg.estrela_px(0, False) == [(0, 0)]
    mais = mg.estrela_px(4, False)
    assert (4, 0) in mais and (0, -4) in mais and (4, 4) not in mais
    x = mg.estrela_px(4, True)
    assert (4, 4) in x and (-4, -4) in x and (4, 0) not in x


# ---------------------------------------------------------------- o pontilhado


def test_pontilhar_niveis_e_contorno():
    im = QImage(8, 8, QImage.Format.Format_ARGB32)
    im.fill(QColor(*COR))
    assert (_np(mg.pontilhar(im, 0))[..., 3] == 0).all()
    cheio = _np(mg.pontilhar(im, 16))
    assert (cheio[..., 3] == 255).all()
    meio = _np(mg.pontilhar(im, 8))
    assert (meio[..., 3] > 0).sum() == 32                            # Bayer: metade dos 64
    assert set(np.unique(meio[..., 3])) == {0, round(255 * 0.75)}
    # a grade é a do quadro: deslocar a origem em 4 dá o mesmo desenho; em 1, outro
    assert (_np(mg.pontilhar(im, 5, origem=(4, 8)))[..., 3] == _np(mg.pontilhar(im, 5))[..., 3]).all()
    assert not (_np(mg.pontilhar(im, 5, origem=(1, 0)))[..., 3] == _np(mg.pontilhar(im, 5))[..., 3]).all()
    c = _np(mg.pontilhar(im, 0, QColor("#e3350d")))
    assert c.shape[:2] == (10, 10)
    anel = c[..., 3] > 0
    assert anel[0, 1:9].all() and anel[9, 1:9].all() and anel[1:9, 0].all() and anel[1:9, 9].all()
    assert not anel[1:9, 1:9].any() and not anel[0, 0]               # só a borda, 4 vizinhos


# ---------------------------------------------------------------- no ator


def test_ator_entrada_pontilha_e_termina(tmp_path):
    at = _ator(_peca(tmp_path))
    vazio = _magenta(_pintar(at, 0.0))
    at.trocar_acessorio("teste", None, 0.0)
    assert at.acessorio == "teste" and at.magia is not None and at.magia.entrando
    at.tick(0.1)
    assert _magenta(_pintar(at, 0.1)) == vazio                      # brilho: a peça ainda não
    at.tick(0.6)
    meio = _magenta(_pintar(at, 0.6))
    at.tick(1.05)
    assert at.magia is None
    cheia = _magenta(_pintar(at, 1.05))
    assert vazio < meio < cheia and cheia - vazio == 12 * 8


def test_ator_prazo_e_desenho_mudam_durante_a_magia(tmp_path):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", None, 0.0)
    _, prazo = at.tick(0.2)
    assert prazo <= 0.2 + mg.QUADROS_S + 1e-9
    mudou, _ = at.tick(0.2 + mg.QUADROS_S)
    assert mudou
    at.tick(2.0)
    assert at.magia is None


def test_ator_saida_espera_e_troca(tmp_path):
    base = _peca(_peca(tmp_path), "outro")
    at = _ator(base)
    at.trocar_acessorio("teste", None, 0.0)
    at.tick(1.5)
    vis = object()
    fn = lambda im: im  # noqa: E731
    at.trocar_acessorio("outro", fn, 2.0)
    assert at.acessorio == "teste" and not at.magia.entrando         # o velho se desfaz primeiro
    at.tick(2.0 + mg.SAIR_S / 2)
    assert at.acessorio == "teste"
    at.tick(2.0 + mg.SAIR_S + 0.01)
    assert at.acessorio == "outro" and at.magia.entrando and at._visual is fn
    at.tick(5.0)
    assert at.magia is None
    del vis


def test_ator_sair_para_nada(tmp_path):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", None, 0.0)
    at.tick(1.5)
    at.trocar_acessorio(None, None, 2.0)
    assert at.acessorio == "teste"
    at.tick(3.0)
    assert at.acessorio is None and at.magia is None


def test_ator_sem_magia_e_seca(tmp_path, monkeypatch):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("teste", None, None)
    assert at.acessorio == "teste" and at.magia is None
    monkeypatch.setenv("MAGI_NO_MAGIA", "1")
    at.trocar_acessorio(None, None, 5.0)
    assert at.acessorio is None and at.magia is None


def test_ator_caixa_suja_inclui_as_faiscas(tmp_path):
    at = _ator(_peca(tmp_path))
    _pintar(at, 0.0)
    sem = at.rects()[0]
    at.trocar_acessorio("teste", None, 0.0)
    at.tick(0.3)
    _pintar(at, 0.3)
    at.tick(0.3 + mg.QUADROS_S)
    com = at.rects()[-1]
    assert com.contains(sem) and com.height() > sem.height() - 1
    pint = _pintar(at, 0.4)
    assert (pint[..., 3] > 0).any()

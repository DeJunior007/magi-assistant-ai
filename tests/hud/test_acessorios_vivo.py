"""W2: o ``vibra`` do medalhão (``wired.acessorio_vivo`` e o ator). Peças sintéticas, nada de arte de jogo."""
from __future__ import annotations

import json

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPainter
from wired import acessorio_camada as ac
from wired import acessorio_magia as mg
from wired import acessorio_vivo as vv
from wired import condessa_ator as ca

COR = (90, 90, 100)


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_MAGIA"):
        monkeypatch.delenv(v, raising=False)


def _peca(base, id_="lobo", vivo="vibra", w=6, h=8):
    pasta = base / id_
    pasta.mkdir(parents=True, exist_ok=True)
    meta = {}
    for v in ("frente", "virada", "costas", "sentada", "deitada"):
        im = QImage(w, h, QImage.Format.Format_ARGB32)
        im.fill(QColor(*COR))
        im.save(str(pasta / f"{v}.png"))
        meta[v] = {"pivo": [w // 2, 0], "z": "frente"}
    d = {"id": id_, "ponto": "pescoco", "vistas": meta}
    if vivo:
        d["vivo"] = vivo
    (pasta / "acessorio.json").write_text(json.dumps(d))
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
    return mg._np(img)


def _cinza(a: np.ndarray) -> np.ndarray:
    """Onde está a peça (a cor exata dela)."""
    return (a[..., 0] == COR[0]) & (a[..., 1] == COR[1]) & (a[..., 2] == COR[2]) & (a[..., 3] == 255)


# ---------------------------------------------------------------- a linha do tempo


def test_vibra_agenda_treme_e_reagenda():
    v = vv.Vibra(0.0, semente=1)
    assert vv.INTERVALO_S[0] <= v.proximo <= vv.INTERVALO_S[1]
    assert v.estado(1.0) is None and v.prazo(1.0) == v.proximo
    t = v.proximo
    v.tick(t)
    assert v.ativo(t) and v.prazo(t) == pytest.approx(t + vv.QUADROS_S)
    est = [v.estado(t + i * 0.025) for i in range(24)]
    assert all(e is not None for e in est)
    assert {e[0] for e in est} == {-1, 0, 1}                         # treme 1 px para os dois lados
    niveis = [e[1] for e in est]
    assert max(niveis) == vv.NIVEIS and niveis[0] == 0              # o brilho sobe e desce
    v.tick(t + vv.DURACAO_S)
    assert v.estado(t + vv.DURACAO_S) is None
    assert t + vv.DURACAO_S + vv.INTERVALO_S[0] <= v.proximo <= t + vv.DURACAO_S + vv.INTERVALO_S[1]


def test_disparar_comeca_ja():
    v = vv.Vibra(0.0)
    v.disparar(3.0)
    assert v.ativo(3.0) and v.estado(3.3) is not None and not v.ativo(3.6)


def test_brilhar_clareia_so_o_opaco():
    im = QImage(4, 4, QImage.Format.Format_ARGB32)
    im.fill(QColor(0, 0, 0, 0))
    im.setPixelColor(1, 1, QColor(*COR))
    assert vv.brilhar(im, 0) is im
    a = mg._np(vv.brilhar(im, vv.NIVEIS))
    assert a[0, 0, 3] == 0 and a[1, 1, 3] == 255
    assert (a[1, 1, :3].astype(int) > np.array(COR)).all()


def test_vivo_desconhecido_recusa(tmp_path):
    _peca(tmp_path, vivo="pisca")
    with pytest.raises(ValueError):
        ac.carregar_desenho(tmp_path / "lobo")
    _peca(tmp_path, "outro", vivo=None)
    assert ac.carregar_desenho(tmp_path / "outro").vivo is None


# ---------------------------------------------------------------- no ator


def test_ator_medalhao_treme_e_volta(tmp_path):
    at = _ator(_peca(tmp_path))
    at.definir_acessorio("lobo")
    at.tick(0.0)
    parado = _cinza(_pintar(at, 0.0))
    assert parado.sum() == 6 * 8
    d = at.rect_dispositivo(1.0)
    x_parado = at._pecas_dispositivo(d, 1, 0.0)[0][1].x()
    assert at.vibrar(0.0)
    xs, mudancas, clareou = set(), 0, False
    for i in range(1, 14):
        t = i * 0.045
        mudou, prazo = at.tick(t)
        mudancas += mudou
        assert prazo <= t + vv.QUADROS_S + 1e-9
        im, r, _z = at._pecas_dispositivo(d, 1, t)[0]
        xs.add(r.x() - x_parado)
        clareou |= QColor(im.pixelColor(2, 2)).red() > COR[0]
    assert xs <= {-1, 0, 1} and {-1, 1} <= xs                        # 1 px para os dois lados
    assert clareou and mudancas >= 5                                 # brilha e repinta
    at.tick(1.0)
    assert at._pecas_dispositivo(d, 1, 1.0)[0][1].x() == x_parado
    assert _cinza(_pintar(at, 1.0)).sum() == parado.sum()            # parou, sem brilho


def test_ator_sem_vivo_nao_acorda(tmp_path):
    at = _ator(_peca(tmp_path, vivo=None))
    at.definir_acessorio("lobo")
    at.tick(0.0)
    assert not at.vibrar(0.0)
    _, prazo = at.tick(1.0)
    cabelo = at._cabelo_passo()[1] / 1000.0       # o cabelo solto acorda no passo dele, a peça não
    assert prazo == cabelo or prazo > 1.0 + vv.QUADROS_S


def test_ator_vibra_espera_a_magia(tmp_path):
    at = _ator(_peca(tmp_path))
    at.trocar_acessorio("lobo", None, 0.0)
    at.tick(0.1)
    v = at._vibra()
    assert v is not None
    v.proximo = 0.2                                                  # chegaria a hora no meio da magia
    at.tick(0.5)
    assert not v.ativo(0.5)
    t = mg.ENTRAR_S + 0.1
    at.tick(t)                                                       # a magia acabou: agora sim
    assert at.magia is None and v.ativo(t)

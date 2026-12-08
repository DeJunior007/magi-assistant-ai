"""I10c: o salto pelo glitch da Capri (``wired.glitch_salto``) no lugar da areia, quando ela escolhe o glitch
(só com a roupa do Cyberpunk). A areia fica só para a troca de cenário. Desenhos e números inventados;
relógio injetado."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage
from wired import acessorio_glitch as glitch
from wired import acessorio_magia as magia
from wired import condessa_ator as ca
from wired import geometria_tema as gt
from wired import glitch_areia as areia
from wired import glitch_salto as gs

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_sintetico as sint  # noqa: E402

K = 2560 / 1920
Q = magia.QUADROS_S


def _boneco(w=60, h=90) -> QImage:
    im = QImage(w, h, QImage.Format.Format_RGBA8888)
    im.fill(0)
    for y in range(10, h - 2):
        for x in range(18, w - 18):
            im.setPixelColor(x, y, QColor(40, 200, 190))
    return im


def _np(qd) -> np.ndarray:
    return magia._np(qd.imagem)


def _cor(a: np.ndarray, hexa: str) -> int:
    c = QColor(hexa)
    return int(((a[..., 0] == c.red()) & (a[..., 1] == c.green()) & (a[..., 2] == c.blue())
                & (a[..., 3] > 0)).sum())


def test_sai_de_la_some_e_volta_ca():
    s = gs.Salto(_boneco(), (100, 50), (300, 10), 10.0, semente=3)
    me, mc = glitch.MARGEM[0], glitch.MARGEM[1]
    la, ca_ = s.quadro(10.0 + 0.3), s.quadro(10.0 + 1.5)
    assert (la.x, la.y) == (100 - me, 50 - mc) and (ca_.x, ca_.y) == (300 - me, 10 - mc)
    vazio = s.quadro(10.0 + gs.PONTO[1] + Q)
    assert vazio.imagem.isNull()                           # o salto: nada na tela
    fim = _np(s.quadro(10.0 + gs.DURACAO - Q))
    assert (fim[..., 3] > 0).sum() > 0
    assert not s.acabou(10.0 + gs.DURACAO - Q) and s.acabou(10.0 + gs.DURACAO)
    assert s.caixas() == [(100 - me, 50 - mc, s.w, s.h), (300 - me, 10 - mc, s.w, s.h)]


def test_as_lascas_vermelhas_e_verdes_saem_de_tras_dela():
    s = gs.Salto(_boneco(), (0, 0), (0, 0), 0.0, semente=5)
    a = _np(s.quadro(0.35))
    assert _cor(a, glitch.VERM) > 40 and _cor(a, glitch.VERDE) > 40
    me, mc = glitch.MARGEM[0], glitch.MARGEM[1]
    fora = a.copy()
    fora[mc + 10:mc + 88, me + 18:me + 42] = 0              # as lascas passam da silhueta dela
    assert (fora[..., 3] > 0).sum() > 200
    # tremem, giram e mudam de forma: dois passos seguidos não são iguais
    assert not np.array_equal(_np(s.quadro(0.5)), _np(s.quadro(0.5 + 2 * Q)))
    # o mesmo instante repinta igual
    s2 = gs.Salto(_boneco(), (0, 0), (0, 0), 0.0, semente=5)
    assert np.array_equal(_np(s2.quadro(0.35)), a)


def test_o_corpo_some_por_faixas_e_entra_por_faixas():
    s = gs.Salto(_boneco(), (0, 0), (0, 0), 0.0, semente=9)
    corpo = magia._np(_boneco())
    me, mc = glitch.MARGEM[0], glitch.MARGEM[1]
    h, w = corpo.shape[:2]

    def dela(t):   # o tanto da cor dela no lugar dela
        a = _np(s.quadro(t))[mc:mc + h, me:me + w]
        return int(((a[..., :3] == corpo[..., :3]).all(-1) & (corpo[..., 3] > 0)).sum())

    inteiro = int((corpo[..., 3] > 0).sum())
    assert dela(0.05) > 0.6 * inteiro
    assert dela(0.7) < dela(0.4)                           # sumindo
    assert dela(0.94) < 0.2 * inteiro
    assert dela(1.3) < dela(1.6) and dela(gs.DURACAO - Q) > 0.9 * inteiro   # entrando e inteira no fim


def test_a_ida_fecha_para_o_centro_sem_vao_no_meio():
    """(2026-12-08) Na ida o corpo some de fora para dentro e o leque encolhe junto até o peito: nenhum quadro
    com as lascas abertas em volta de um vão vazio, e no fim uma estrelinha onde fechou."""
    lim = gs.limiares_ida(3, 10, 100, 120)
    c = round(10 + 0.45 * 90)
    assert lim[c - 3:c + 4].min() > max(lim[10:20].max(), lim[92:101].max())   # o peito vai por último
    assert gs.escala_ida(0.3) == 1.0 and gs.escala_ida(0.7) < 1.0 and gs.escala_ida(gs.SOME[1]) == 0.0
    assert gs.escala_ida(gs.CHEGA[0] + Q) == 1.0                              # a chegada não muda
    # o leque: aberto, as bases ficam num anel em volta do peito; fechando, elas se encontram no meio
    caixa, cx, cy = (40, 24, 100, 112), *gs.centro((40, 24, 100, 112))

    def bases(escala):
        ls = gs.lascas(caixa, 200, 200, 1.0, 3, 0, escala)
        return [math.hypot(x - cx, y - cy) for _c, pts, _p in ls for x, y in (pts[0], pts[2])], ls

    anel, _ = bases(1.0)
    miolo, ls = bases(0.3)
    assert min(anel) > 7 and max(miolo) <= 4.5
    pontas = [math.hypot(x - cx, y - cy) for _c, _pts, (x, y) in ls]
    assert max(pontas) > 3 * max(miolo)                    # as pontas seguem fora
    s = gs.Salto(_boneco(), (0, 0), (0, 0), 0.0, semente=4)
    cx, cy = (round(v) for v in gs.centro(s._caixa))
    ponto = _np(s.quadro(gs.PONTO[0] + Q))
    assert ponto[cy, cx, 3] > 0 and _cor(ponto, "#ffffff") == (ponto[..., 3] > 0).sum()


def test_o_tcham_tem_clarao_e_estrelinhas():
    s = gs.Salto(_boneco(), (0, 0), (0, 0), 0.0, semente=2)
    a = _np(s.quadro(gs.CLARAO[0] + Q))
    assert _cor(a, "#ffffff") > 300                        # o clarão branco no corpo
    depois = _np(s.quadro(gs.CLARAO[1] + 2 * Q + 1e-3))
    assert _cor(depois, glitch.CIANO) + _cor(depois, glitch.ROSA) > 0


def test_desenho_vazio():
    vazio = QImage(10, 10, QImage.Format.Format_RGBA8888)
    vazio.fill(0)
    with pytest.raises(ValueError):
        gs.Salto(vazio, (0, 0), (0, 0), 0.0)


# ---------------------------------------------------------------- no ator


class Sorteio:
    def __init__(self, v: float) -> None:
        self.v = v

    def random(self) -> float:
        return self.v


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_TELEPORTE"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


def _ator(bruto) -> ca.CondessaAtor:
    geo, erros = gt.ler(bruto, "loft-teste")
    assert erros == []
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo)
    a._escala, a._origem = K, (0.0, 0.0)
    a._x, a._piso = geo.pontos["casa"]
    a.player.iniciar(0.0)
    a.rng_troca = Sorteio(0.0)
    a.definir_acessorio("cyberpunk")
    a.definir_visual(lambda im: im.rgbSwapped().convertToFormat(im.format()))
    return a


@pytest.mark.parametrize("troca", ["teletransporte", "degraus"])
def test_o_ator_salta_pelo_glitch_e_nao_pela_areia(troca):
    bruto = dict(sint.GEOMETRIA)
    if troca == "degraus":
        bruto.pop("borda_pets_x")
        bruto |= {"troca": "degraus", "degraus": {"pe": [1910, "baixo"], "topo": [1850, "cima"],
                                                  "passos": [[1900, 900], [1880, 700]], "glitch": 0.3}}
    a = _ator(bruto)
    assert a.ir("varanda") and a.teleportando
    tp = a._teleporte[0]
    assert isinstance(tp, gs.Salto) and not isinstance(tp, areia.Teleporte)
    mono = 0.0
    while a.teleportando and mono < 5:
        a.tick(mono)
        assert a._teleporte_rect(mono) is not None or not a.teleportando
        mono += 1 / 30
    assert a.lugar == "varanda" and mono < gs.DURACAO + 0.2

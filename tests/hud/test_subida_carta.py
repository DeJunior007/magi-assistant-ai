"""A subida por tema (``wired/subida_carta.py``, leva 3 E1) e o corrimão do quarto padrão (E2): quando vale, a
volta para a escada, a interrupção e o que não pode mudar nos temas. A carta é de mentira (a arte é do PC)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter  # noqa: E402
from wired import condessa_ator as ca  # noqa: E402
from wired import geometria as g  # noqa: E402
from wired import geometria_tema as gt  # noqa: E402
from wired import rotinas_vida as rv  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired import subida_carta as sc  # noqa: E402
from wired import subidas  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def app():
    yield QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def arte(tmp_path, monkeypatch):
    """A folha do enfeite, toda branca (só a forma importa)."""
    monkeypatch.setattr(sg, "pasta_generos", lambda: tmp_path)
    arq = tmp_path.joinpath(*sc.FOLHA)
    arq.parent.mkdir()
    im = QImage(sc.TAM_QUADRO[0] * 2, sc.TAM_QUADRO[1], QImage.Format.Format_RGBA8888)
    im.fill(QColor("#ffffff"))
    assert im.save(str(arq))
    return arq


def _ator(ponto="casa", genero="cartas", geo=g.SANTUARIO):
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo)
    a._x, a._piso = geo.pontos[ponto]
    a.genero = lambda: genero
    a.rng_troca.random = lambda: 0.0
    a.tick(0.0)
    return a


def _ate(a, t, fim):
    while t < fim:
        t += 1 / 30
        a.tick(t)
    return t


@pytest.mark.parametrize("de,para", [("casa", "varanda"), ("varanda", "casa")])
def test_joga_a_carta_e_aparece_la(arte, de, para):
    a = _ator(de)
    assert a.ir(para) and a.teleportando and a.ocupado and a.lugar is None and not a.na_escada
    tp = a._teleporte[0]
    # olha para onde a carta vai: a mão fica do lado do destino
    assert (tp._mao[0] < 0) == (g.SANTUARIO.pontos[para][0] < g.SANTUARIO.pontos[de][0])
    t = _ate(a, 0.0, tp.some + sc.SOME + 0.02)
    assert a.sem_sombra and tp.quadro(t).imagem.width() > 0
    t = _ate(a, t, tp.duracao + 0.1)
    assert not a.teleportando and a.lugar == para and not a.ocupado and not a.sem_sombra


def test_a_escada_continua(arte):
    """Outro gênero, sem jogo, o sorteio, o modo quieto, um tema, a chave de ambiente e a arte que faltou."""
    for genero in (None, "fps"):
        a = _ator(genero=genero)
        assert a.ir("varanda") and not a.teleportando and a._plano
    a = _ator()
    a.rng_troca.random = lambda: subidas.SUBIDAS["cartas"]
    assert a.ir("varanda") and not a.teleportando
    a = _ator()
    a.quieto = lambda: True
    assert a.ir("varanda") and not a.teleportando
    a = _ator()
    a.cenario_temas = lambda: ("night-city",)
    assert a.ir("varanda") and not a.teleportando
    a = _ator()
    assert a.ir("terminal") and not a.teleportando   # no mesmo piso, anda
    arte.unlink()
    a = _ator()
    assert a.ir("varanda") and not a.teleportando and a._plano


def test_arte_estranha_vai_pela_escada(arte):
    QImage(50, 50, QImage.Format.Format_RGBA8888).save(str(arte))
    assert sc.ler() is None
    a = _ator()
    assert a.ir("varanda") and not a.teleportando


def test_chamada_com_a_carta_na_mao_ela_fica(arte):
    a = _ator()
    a.ir("varanda")
    tp = a._teleporte[0]
    t = _ate(a, 0.0, tp.solta - 0.2)
    a._agora_ms = t * 1000
    a.interromper()
    a.interromper()   # de novo não muda nada
    a._agora_ms = None
    t = _ate(a, t, t + tp.solta / sc.PRESSA + 0.1)
    assert not a.teleportando and a.lugar == "casa" and not a.ocupado


def test_chamada_com_a_carta_no_ar_ela_corre(arte):
    a = _ator()
    a.ir("varanda")
    tp = a._teleporte[0]
    t = _ate(a, 0.0, tp.solta + 0.1)
    a._agora_ms = t * 1000
    a.interromper()
    a._agora_ms = None
    t = _ate(a, t, t + (tp.duracao - tp.solta) / sc.PRESSA + 0.1)
    assert not a.teleportando and a.lugar == "varanda"


def test_as_cartas_na_frente_de_tudo(arte):
    """O alfa da carta é o "na frente" da luz na GPU, sem nada dela por baixo; a caixa suja cobre tudo."""
    a = _ator()
    a.ir("varanda")
    tp = a._teleporte[0]
    for i in range(int(tp.duracao * 15)):
        qd, frente = tp.quadro(i / 15), tp.cartas(i / 15)
        assert qd.imagem.size() == frente.size() and qd.caixa[2:] == (frente.width(), frente.height())
        fr, co = sc.magia._np(frente)[..., 3], sc.magia._np(qd.imagem)[..., 3]
        assert set(np.unique(fr)) <= {0, sc.ALFA}
        assert not (co[fr > 0] > 0).any()


def test_pinta_dentro_do_retangulo_pedido(arte):
    a = _ator()
    a.ir("varanda")
    s = 2560 / 1920
    for i in range(1, 90, 7):
        a.tick(i / 30)
        img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.scale(s, s)
        a.paint(p, i / 30)
        p.end()
        ys, xs = np.nonzero(sc.magia._np(img)[..., 3])
        r = a.rects()[-1]
        assert len(xs) and r.x() * s - 1 <= xs.min() and xs.max() <= r.right() * s + 1
        assert r.y() * s - 1 <= ys.min() and ys.max() <= r.bottom() * s + 1


# ---------------------------------------------------------------- E2: o corrimão


def test_no_quarto_padrao_ela_olha_a_cidade_de_costas():
    import random

    geo = g.SANTUARIO
    c = rv.Contexto(random.Random(1), geo.rotinas, geo.casa)
    passos = rv.parapeito(c)
    assert passos[0] == ("ir", "corrimao") and passos[-1] == ("ir", "casa")
    assert [p[1] for p in passos if p[0] == "t"] == ["costas2:virar-costas", "costas2:desvirar-costas"]


def test_o_corrimao_fica_livre_dos_enfeites_do_chao():
    x, piso = sp_px(g.SANTUARIO.pontos["corrimao"])
    assert piso == "baixo"
    e, d = g.LARGURAS_SANTUARIO["ela"]["corrimao"]
    for v in sg.VAGAS.values():
        vx, vy, vw, vh = v.caixa
        if v.apoio == "chao" and vy + vh > 900:   # no piso de baixo
            assert x + d <= vx or vx + vw <= x - e, v.nome


def sp_px(p):
    return p[0] / g.sp.BASE_K, p[1]


def test_o_tema_com_parapeito_proprio_nao_muda():
    """Lumiose herda o quarto e põe o seu parapeito: segue debruçada nele."""
    bruto = {"herda": "santuario", "pontos": {"parapeito": [1411, "baixo"]},
             "pets": {"gata": {"parapeito": [1546, "baixo"]}, "pikachu": {"parapeito": [1290, "baixo"]},
                      "lobo": {}, "corvo": {}}}
    geo = gt._montar(bruto, "t", None, None)
    assert geo.validar() == [] and geo.rotinas["parapeito"] == "parapeito"
    assert gt._montar({"herda": "santuario"}, "t", None, None).rotinas["parapeito"] == "corrimao"

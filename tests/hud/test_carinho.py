"""O carinho na gata (``wired/carinho.py``, 2026-12-31), no lugar de ela parada de costas no corrimão: os
quadros sem a pétala e com a mão indo e voltando, a rotina do quarto padrão e a gata que vem até ela."""

from __future__ import annotations

import random
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from PySide6.QtGui import QGuiApplication  # noqa: E402
from wired import carinho  # noqa: E402
from wired import condessa_ator as ca  # noqa: E402
from wired import condessa_pontos as cp  # noqa: E402
from wired import geometria as g  # noqa: E402
from wired import geometria_tema as gt  # noqa: E402
from wired import rotinas_vida as rv  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.diretor import Diretor  # noqa: E402

GEO = g.SANTUARIO


def _px(p):
    return p[0] / g.sp.BASE_K, p[1]


@pytest.fixture(scope="module", autouse=True)
def app():
    yield QGuiApplication.instance() or QGuiApplication([])


@pytest.fixture
def quarto():
    """(ela, a gata) no quarto padrão, 2560 × 1440, com o diretor parado até alguém pedir uma rotina."""
    a = ca.CondessaAtor(relogio=lambda: 0.0, geo=GEO, diretor=Diretor(
        rng=random.Random(2), rotinas=frozenset(), geo=GEO, hora=lambda: 15 * 60, rotina_s=(1e9, 1e9)))
    a.diretor.rotinas = a.rotinas_disponiveis()
    a._escala = 2560 / 1920
    gata = next(e for e in a.elementos() if isinstance(e, cp.Gata))
    return a, gata


def _andar(a, gata, t: float, fim: float, ver=None) -> float:
    while t < fim:
        t += 1 / 20
        a.tick(t)
        gata.tick(t, None)
        if ver is not None and ver():
            break
    return t


# ---------------------------------------------------------------- os quadros


def _quadro(a, tag: str, i: int) -> tuple[np.ndarray, object]:
    n = a.folha.tags[tag].sequencia()[i]
    im = a.quadros.imagem(n)
    return np.frombuffer(im.constBits(), np.uint8).reshape(im.height(), -1, 4), a.folha.quadros[n]


def test_a_petala_some_e_so_o_braco_se_mexe(quarto):
    a, _ = quarto
    vistos = set()
    for i in range(len(a.folha.tags[carinho.CARINHO].sequencia())):
        px, q = _quadro(a, carinho.CARINHO, i)
        baixo = px[carinho.DEDOS - min(0, q.mao[1]):, :carinho.JOELHO]
        assert not baixo[..., 3].any(), i   # nem a pétala no chão nem os riscos
        o = a.quadros._pixels(q.origem)
        assert (px[:, carinho.JOELHO:] == o[:, carinho.JOELHO:]).all()   # ela não muda
        assert (px[:carinho.OMBRO - 5] == o[:carinho.OMBRO - 5]).all()
        xs = np.flatnonzero(px[212:220, :100, 3].any(0))
        vistos.add(int(xs[0]))
        a.quadros._fontes.clear()
    assert max(vistos) - min(vistos) >= 10   # a mão vai e volta de verdade


def test_mexer_nao_cria_cor():
    rng = np.random.default_rng(1)
    px = rng.integers(1, 255, (260, 260, 4), np.uint8)
    px[..., 3] = 255
    cores = {tuple(c) for c in px[:, :carinho.JOELHO].reshape(-1, 4)} | {(0, 0, 0, 0)}
    for dx, sobe in ((-11, -3), (-5, 3), (2, 0)):
        out = carinho.mexer(px, dx, sobe)
        assert {tuple(c) for c in out[:, :carinho.JOELHO].reshape(-1, 4)} <= cores


# ---------------------------------------------------------------- a rotina e o lugar


def test_no_quarto_padrao_a_rotina_e_o_carinho():
    c = rv.Contexto(random.Random(1), GEO.rotinas, GEO.casa)
    passos = rv.parapeito(c)
    assert passos[0] == ("ir", "carinho") and passos[-1] == ("ir", "casa")
    assert [p[1] for p in passos if p[0] == "t"] == ["virar", carinho.AGACHAR, carinho.ERGUER, "desvirar"]


def test_o_lugar_fica_livre_dos_enfeites_do_chao():
    x, piso = _px(GEO.pontos["carinho"])
    assert piso == "baixo" and "corrimao" not in GEO.pontos
    xg, _ = _px(GEO.gata_pontos["carinho"])
    assert x - xg == carinho.DX   # 1 px do sprite = 1 px na tela de 2560
    e, d = g.LARGURAS_SANTUARIO["ela"]["carinho"]
    for v in sg.VAGAS.values():
        vx, vy, vw, vh = v.caixa
        if v.apoio == "chao" and vy + vh > 900:   # no piso de baixo
            assert x + d <= vx or vx + vw <= x - e, v.nome


def test_o_tema_com_parapeito_proprio_nao_muda():
    """Lumiose herda o quarto e põe o seu parapeito: segue debruçada nele, com ou sem gata."""
    bruto = {"herda": "santuario", "pontos": {"parapeito": [1411, "baixo"]},
             "pets": {"gata": {"parapeito": [1546, "baixo"]}, "pikachu": {"parapeito": [1290, "baixo"]},
                      "lobo": {}, "corvo": {}}}
    geo = gt._montar(bruto, "t", None, None)
    assert geo.validar() == [] and geo.rotinas["parapeito"] == "parapeito"
    assert rv.parapeito(rv.Contexto(random.Random(1), geo.rotinas, geo.casa))[0] == ("ir", "parapeito")
    assert gt._montar({"herda": "santuario"}, "t", None, None).rotinas["parapeito"] == "carinho"


def _cabe(a) -> bool:
    c = rv.Contexto(random.Random(1), GEO.rotinas, GEO.casa, a.rotinas_disponiveis(), a.alcanca(),
                    poses=a.poses())
    return next(x for x in rv.ACOES if x.nome == "parapeito").cabe(c)


def test_sem_gata_ou_com_ela_longe_dormindo_fica_fora_do_sorteio(quarto):
    a, gata = quarto
    assert _cabe(a)   # sentada no lugar da casa: vem andando
    gata.player.tocar("gato:dormindo", 0.0, loop=True)
    assert not _cabe(a)
    gata.x = gata._vaga_carinho()[0]
    assert _cabe(a)   # dormindo, mas já ali
    gata.piso = "cima"
    assert not _cabe(a)
    gata.piso = "baixo"
    a._elementos.remove(gata)
    assert not _cabe(a)
    c = rv.Contexto(random.Random(1), GEO.rotinas, GEO.casa, poses=a.poses())
    assert all(p[0] != "ir" for p in rv.parapeito(c))   # pedida pelo nome: só olha a cidade


@pytest.mark.parametrize("x_gata", [1562, 1791])
def test_a_gata_vem_deita_e_fecha_os_olhos_sob_a_mao(quarto, x_gata):
    a, gata = quarto
    gata.x = g.sp.base(x_gata)
    t = _andar(a, gata, 0.0, 1.0)
    d = a.diretor
    assert d.iniciar_rotina("parapeito")
    juntas = []

    def ver():
        if a.player.tag == carinho.CARINHO:
            juntas.append((gata.player.tag, gata.x))
        return bool(juntas) and d._rotina is None and not a.ocupado

    t = _andar(a, gata, t, t + 90.0, ver)
    x = GEO.pontos["carinho"][0] - carinho.DX * 0.75
    assert juntas and all(abs(gx - x) < 1.5 for _, gx in juntas)
    assert sum(tag == "gato:ronrom" for tag, _ in juntas) > len(juntas) * 0.8
    assert a.lugar == "casa" and gata.x != x   # a gata deu licença e ela voltou para casa


def test_a_conversa_a_levanta(quarto):
    a, gata = quarto
    t = _andar(a, gata, 0.0, 1.0)
    a.diretor.iniciar_rotina("parapeito")
    t = _andar(a, gata, t, t + 40.0, lambda: a.player.tag == carinho.CARINHO)
    assert a.player.tag == carinho.CARINHO
    a.diretor._rotina = None
    a.aplicar([("loop", "idle")])
    t = _andar(a, gata, t, t + 4.0, lambda: a.player.tag == "idle")
    assert a.player.tag == "idle"

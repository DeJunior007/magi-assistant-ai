"""I10b do SDD ``santuario-cenario-inteiro``: a troca de andar pela escada de degraus da arte (``troca =
"degraus"``). Ela (e a gata) sobe andando, degrau a degrau; com a roupa do jogo, às vezes ela escolhe a areia
de glitch (``glitch`` = a chance a cada ida). O loft SINTÉTICO, com degraus e números inventados; relógio
injetado."""

from __future__ import annotations

import random
import sys
import tomllib
from pathlib import Path

import pytest
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria as G
from wired import geometria_tema as gt
from wired.diretor import Diretor

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_check as ic  # noqa: E402
import santuario_inteiro_sintetico as sint  # noqa: E402

K = 2560 / 1920
b = G.sp.base
PASSOS = [[1900 - 6 * i, 940 - 48 * i] for i in range(8)]
DEGRAUS = {"pe": [1910, "baixo"], "topo": [1850, "cima"], "passos": PASSOS, "glitch": 0.3}


def _bruto(**degraus) -> dict:
    g = {k: v for k, v in sint.GEOMETRIA.items() if k != "borda_pets_x"}
    return g | {"troca": "degraus", "degraus": DEGRAUS | degraus}


def _geo(**degraus) -> G.Geometria:
    geo, erros = gt.ler(_bruto(**degraus), "loft-teste")
    assert erros == []
    return geo


@pytest.fixture(autouse=True)
def _sem_env(monkeypatch, tmp_path):
    for v in ("MAGI_ACESSORIO", "MAGI_NO_ACESSORIOS", "MAGI_NO_TELEPORTE"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


class Sorteio:
    def __init__(self, v: float) -> None:
        self.v = v

    def random(self) -> float:
        return self.v


def _ator(geo, roupa: bool = False, sorteio: float = 0.99) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo)
    a._escala, a._origem = K, (0.0, 0.0)
    a._x, a._piso = geo.pontos["casa"]
    a.player.iniciar(0.0)
    a.rng_troca = Sorteio(sorteio)
    if roupa:
        a.definir_acessorio("cyberpunk")
        a.definir_visual(lambda im: im.rgbSwapped().convertToFormat(im.format()))
    return a


def _rodar(a, ate=None, limite=120.0):
    """Ticks até parar (ou ``ate()``); devolve os (x, y dos pés, piso) por onde ela passou."""
    mono, pontos = 0.0, []
    while (a.andando or a.ocupado or a.teleportando) and mono < limite:
        a.tick(mono)
        pontos.append((a.posicao[0], a._y_pes(), a.posicao[1]))
        if ate is not None and ate():
            break
        mono += 1 / 30
    return pontos


# ---------------------------------------------------------------- a leitura


def test_le_os_degraus_com_e_sem_glitch():
    geo = _geo()
    t = geo.troca
    assert isinstance(t, G.Teletransporte) and t.chance == 0.3 and isinstance(t.alternativa, G.TrocaDegraus)
    assert geo.degraus is t.alternativa and geo.troca_a_pe is t.alternativa
    assert t.alternativa.pe == (b(1910), "baixo") and t.alternativa.passos[0] == (b(1900), b(940))
    sem = _geo(glitch=0)
    assert isinstance(sem.troca, G.TrocaDegraus)
    # a gata sobe pelos degraus; sem borda_pets_x, os outros pets não têm borda
    assert set(geo.bordas) == {"gata"} and geo.bordas["gata"].tipo == "degraus"
    com_borda, erros = gt.ler(_bruto() | {"borda_pets_x": 690}, "loft-teste")
    assert erros == [] and com_borda.bordas["lobo"].tipo == "esquerda"
    assert com_borda.bordas["gata"].tipo == "degraus"


@pytest.mark.parametrize(("muda", "erro"), [
    ({"degraus": {"pe": [1910, "baixo"]}}, "faltam pe e topo"),
    ({"degraus": DEGRAUS | {"glitch": 2}}, "fora de 0..1"),
    ({"degraus": DEGRAUS | {"corrimao": 1}}, "chave desconhecida"),
    ({"degraus": DEGRAUS | {"passos": [[1, 2, 3]]}}, "não é [[x, y]"),
    ({"degraus": DEGRAUS | {"passos": [[1900, 700], [1890, 800]]}}, "não sobem"),
    ({"degraus": DEGRAUS | {"passos": [[1900, 1200]]}}, "fora dos pisos"),
    ({"degraus": DEGRAUS | {"topo": [1850, "baixo"]}}, "pé 'baixo' e topo 'baixo'"),
    ({"troca": "teletransporte", "borda_pets_x": 690}, "só com troca"),
])
def test_degraus_errados(muda, erro):
    bruto = _bruto() | muda
    if "degraus" not in bruto:
        bruto["degraus"] = DEGRAUS
    geo, erros = gt.ler(bruto, "loft-teste")
    assert geo is None and any(erro in e for e in erros), erros


def test_a_troca_degraus_sem_a_tabela():
    bruto = _bruto()
    del bruto["degraus"]
    geo, erros = gt.ler(bruto, "loft-teste")
    assert geo is None and any("falta [geometria.degraus]" in e for e in erros)


def test_a_rota_passa_pelo_pe_e_pelo_topo():
    geo = _geo()
    alvo = geo.pontos["varanda"]
    assert geo.rota("baixo", alvo) == [(b(1910), "baixo"), (b(1850), "cima"), alvo]
    casa = geo.pontos["casa"]
    assert geo.rota("cima", casa) == [(b(1850), "cima"), (b(1910), "baixo"), casa]
    assert geo.rota_pet("gata", "baixo", alvo)[:2] == [(b(1910), "baixo"), (b(1850), "cima")]


def test_o_pe_assenta_em_cada_degrau():
    tr = ((0.0, 100.0), (10.0, 60.0), (20.0, 20.0))
    assert G.ponto_na_trilha(tr, 0.0) == (0.0, 100.0) and G.ponto_na_trilha(tr, 1.0) == (20.0, 20.0)
    # na segunda metade de cada trecho o pé já está no degrau (só o x anda)
    x, y = G.ponto_na_trilha(tr, 0.4)
    assert y == 60.0 and x == pytest.approx(8.0)
    x, y = G.ponto_na_trilha(tr, 0.1)
    assert 60.0 < y < 100.0 and x == pytest.approx(2.0)


# ---------------------------------------------------------------- ela


def test_sem_a_roupa_sobe_andando_degrau_a_degrau():
    geo = _geo()
    a = _ator(geo)
    assert "varanda" in a.alcanca()
    assert a.ir("varanda") and not a.teleportando
    vistos = _rodar(a)
    assert a.lugar == "varanda" and a.posicao[1] == "cima" and a._y_degrau is None
    ys = [y for _x, y, _p in vistos]
    for _x, y in geo.degraus.passos:      # passou por todos os degraus, parada em cada um
        assert any(abs(v - y) < 1e-6 for v in ys)
    no_meio = [(x, y) for x, y, _p in vistos if geo.pisos["cima"] < y < geo.pisos["baixo"]]
    assert no_meio and all(b(1850) - 1 <= x <= b(1910) + 1 for x, _y in no_meio)
    assert max(ys) == geo.pisos["baixo"] and min(ys) == geo.pisos["cima"]


def test_e_desce_do_mesmo_jeito():
    geo = _geo()
    a = _ator(geo)
    a._x, a._piso = geo.pontos["varanda"]
    assert a.ir("casa")
    vistos = _rodar(a)
    assert a.lugar == "casa"
    ys = [y for _x, y, _p in vistos]
    assert any(abs(v - geo.degraus.passos[3][1]) < 1e-6 for v in ys)


def test_nos_degraus_ela_esta_na_escada_e_o_retangulo_segue_o_pe():
    geo = _geo()
    a = _ator(geo)
    a.ir("varanda")
    _rodar(a, ate=lambda: a.nos_degraus and a._y_degrau < geo.pisos["baixo"] - 100)
    assert a.na_escada and a.nos_degraus
    r = a.rect_dispositivo(K)
    a2 = _ator(geo)
    a2._x = a._x
    assert r.y() < a2.rect_dispositivo(K).y() - 100 * K


def test_com_a_roupa_a_areia_e_uma_escolha():
    geo = _geo()
    a = _ator(geo, roupa=True, sorteio=0.1)        # 0,1 < 0,3: ela escolheu a areia
    assert a.ir("varanda") and a.teleportando
    _rodar(a)
    assert a.lugar == "varanda"
    b2 = _ator(geo, roupa=True, sorteio=0.5)       # desta vez, a escada
    assert b2.ir("varanda") and not b2.teleportando and b2._plano
    sem = _ator(_geo(glitch=0), roupa=True, sorteio=0.0)   # glitch = 0: sempre a escada
    assert sem.ir("varanda") and not sem.teleportando


def test_a_conversa_no_meio_da_escada_termina_a_escada():
    geo = _geo()
    a = _ator(geo)
    a.ir("varanda")
    _rodar(a, ate=lambda: a.nos_degraus)
    a.interromper()
    _rodar(a)
    assert a.posicao == (b(1850), "cima") and not a.andando


def test_a_conversa_antes_da_escada_para_no_pe():
    geo = _geo()
    a = _ator(geo)
    a.ir("varanda")
    a.interromper()
    _rodar(a)
    assert a.posicao == (b(1910), "baixo")


def test_o_diretor_ve_a_escada_nos_degraus():
    d = Diretor(rng=random.Random(1), geo=_geo(), hora=lambda: 12 * 60)
    assert d.escada


# ---------------------------------------------------------------- a gata


def test_a_gata_sobe_os_degraus_atras_dela():
    geo = _geo()
    a = _ator(geo)
    g = cp.Gata(a, geo=geo, rng=random.Random(3))
    assert g._sobe and g._x_da_troca() == b(1910)
    a._x, a._piso = geo.pontos["varanda"]
    mono, ys, pisos = 0.0, set(), []
    while mono < 90 and not (g.piso == "cima" and not g.andando and g._alvo_x is None):
        g.tick(mono, None)
        if g._subida is not None:
            ys.add(round(g._subida["y"], 3))
        pisos.append(g.piso)
        mono += 1 / 30
    assert g.piso == "cima" and "baixo" in pisos
    assert {round(y, 3) for _x, y in geo.degraus.passos} <= ys
    assert g.x == pytest.approx(geo.gata_pontos["varanda"][0])
    assert g.player.loop_final != "gato:fora"           # não sumiu: subiu à vista


# ---------------------------------------------------------------- a conferência


def _tabelas(**degraus) -> dict:
    return tomllib.loads(sint.tema_toml()) | {"geometria": _bruto(**degraus)}


def _conferir(tabelas):
    est = sint._estrutura()
    x, y, w, h = sint.POR_CIMA
    import numpy as np
    cheio = np.pad(est[y:y + h, x:x + w], ((y, 1440 - y - h), (x, 2560 - x - w), (0, 0)))
    return ic.conferir(sint.NOME, tabelas, est, {}, {"cima": ic.recortar(cheio)}, [], None)


def test_a_conferencia_dos_degraus():
    r, geo = _conferir(_tabelas())
    assert r.resultado == "ok", r.motivos
    r, _ = _conferir(_tabelas(passos=[*PASSOS[:3], [1500, 800], *PASSOS[4:]]))   # um degrau na janela
    assert r.resultado == "falha" and any("degraus: os pés em (1500, 800)" in m for m in r.motivos)

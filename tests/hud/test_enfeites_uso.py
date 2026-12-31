"""T9a (quarto-vivo): o enfeite chega pela mão dela e ela usa os enfeites. O ator e o diretor de verdade no
santuário, sem pintar; os enfeites são de mentira ou os sintéticos do ``santuario_enfeites_check``."""

import math
import os
import random
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "hud"))
sys.path.insert(0, str(RAIZ / "hud" / "tools"))

import santuario_enfeites_check as ec  # noqa: E402
from wired import condessa_ator as ca  # noqa: E402
from wired import enfeites_uso as eu  # noqa: E402
from wired import rotinas_vida as rv  # noqa: E402
from wired import santuario_enfeites as se  # noqa: E402
from wired import santuario_generos as sg  # noqa: E402
from wired.diretor import Diretor  # noqa: E402
from wired.geometria import SANTUARIO  # noqa: E402


@pytest.fixture(scope="module")
def raiz(tmp_path_factory):
    r = tmp_path_factory.mktemp("santuario") / "generos"
    ec.sintetico(r)
    return r


class Cena:
    """O quarto sem pintura: ela, o gerente e o palco, na ordem do ``scene_tick`` da tela."""

    def __init__(self, raiz, semente=3, hora=11 * 60, atividade=None):
        self.ator = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANTUARIO)
        self.d = Diretor(rng=random.Random(semente), rotinas=self.ator.rotinas_disponiveis(),
                         hora=lambda: hora, geo=SANTUARIO, rotina_s=(5000.0, 5000.0))
        self.d.atividade = atividade
        self.ator.diretor = self.d
        self.elementos = []
        self.g = se.Gerente(raiz=raiz, ambiente=ec_ambiente, sincrono=True)
        self.t = 0.0
        self.pode = True
        self.entrou: dict[str, tuple[float, str | None, str]] = {}
        self.rodar(1.0)

    def rodar(self, ate, parar=None):
        while self.t < ate:
            self.g.passo(self, self.pode, self.t)
            for e in list(self.elementos):
                e.tick(self.t, None)
            self.ator.tick(self.t)
            for e in self.g.elementos:
                if e.d.nome not in self.entrou and self.t >= e.inicio:
                    self.entrou[e.d.nome] = (self.t, self.ator.lugar, self.ator.player.tag)
            if parar is not None and parar():
                return True
            self.t += 0.05
        return False

    def por(self, nome):
        return next(e for e in self.g.elementos if e.d.nome == nome)


def ec_ambiente():
    from PySide6.QtGui import QImage

    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    return img


def _todos(c):
    return len(c.entrou) == len(ec.PLANO[c.g.pedido])


# ---------------------------------------------------------------- a tabela


def test_a_tabela_so_usa_poses_e_pontos_que_existem():
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANTUARIO)
    tags = a.folha.tags
    for nome, u in eu.USOS.items():
        assert u.jeito in ("olhar", "mao", "sentar"), nome
        assert u.depois is None or u.depois in tags, nome
        assert 1 <= u.vezes[0] <= u.vezes[1], nome
    assert all(g in tags for g in eu.GESTOS_MAO)
    assert set(eu.PONTO_DA_VAGA) <= set(sg.VAGAS)
    livre = {v: SANTUARIO.pontos[p] for v, p in eu.PONTO_DA_VAGA.items() if p in SANTUARIO.pontos}
    assert set(livre) == {"corrimao-esq", "teto", "chao-meio", "chao-esq", "varal"}
    for v, (x, _piso) in livre.items():
        assert not 1850 <= x / 0.75 <= 1990, v   # a escada fica livre
        if v in ("corrimao-esq", "chao-meio", "chao-esq"):   # o que está na altura dela fica à esquerda
            vx, _y, vw, _h = sg.VAGAS[v].caixa
            assert x / 0.75 - 66 >= vx + vw - 1 or v == "corrimao-esq" and x / 0.75 > vx + vw, v


def test_a_ordem_comeca_longe_da_escada_e_so_troca_de_andar_uma_vez():
    p = SANTUARIO.pontos
    itens = [("a", "varanda"), ("b", "teclado"), ("c", "braseiro"), ("d", "varanda")]
    x, piso = p["casa"]
    assert [i for i, _ in eu.ordem(itens, p, x, piso, p["escada-pe"][0])] == ["c", "b", "a", "d"]
    x, piso = p["varanda"]
    assert [i for i, _ in eu.ordem(itens, p, x, piso, p["escada-pe"][0])] == ["a", "d", "b", "c"]
    assert [i for i, _ in eu.ordem(itens[1:3], p, *p["casa"], p["escada-pe"][0])] == ["b", "c"]


# ---------------------------------------------------------------- tocar e ocupado_por


def test_tocar_uma_vez_so_parado_no_lugar(raiz):
    g = se.Gerente(raiz=raiz, sincrono=True)
    g.pedir("narrativa")
    palco = SimpleNamespace(elementos=[])
    g.passo(palco, True, 0.0)
    m = next(e for e in g.elementos if e.d.nome == "maquina-de-escrever")
    assert not m.tocar("datilografa", 0.0)          # ainda nem entrou
    assert not m.tocar("nao-existe", 10.0)
    m._prox = dict.fromkeys(m._prox, math.inf)
    assert m.tocar("datilografa", 10.0)
    assert m._estado(10.0)[0] == m.p.folha.tags["datilografa"][0]
    assert not m.tocar("datilografa", 10.01)        # tocando
    assert m._estado(60.0)[0] in m._laco            # e volta ao laço
    m.sumir(70.0)
    assert not m.tocar("datilografa", 70.0)


def test_tocar_uma_tag_fora_do_as_vezes_nao_quebra(raiz):
    g = se.Gerente(raiz=raiz, sincrono=True)
    g.pedir("narrativa")
    g.passo(SimpleNamespace(elementos=[]), True, 0.0)
    m = next(e for e in g.elementos if e.d.nome == "maquina-de-escrever")
    m._prox = {}
    m.p.folha.tags["so-dela"] = m.p.folha.tags["datilografa"]
    m.d = replace(m.d, vezes=())
    assert m.tocar("so-dela", 10.0)
    assert m._estado(60.0)[0] in m._laco


def test_com_alguem_nele_o_as_vezes_espera_e_o_tick_nao_dispara(raiz):
    g = se.Gerente(raiz=raiz, sincrono=True)
    g.pedir("narrativa")
    g.passo(SimpleNamespace(elementos=[]), True, 0.0)
    m = next(e for e in g.elementos if e.d.nome == "maquina-de-escrever")
    m.ocupado_por = "pet"
    m.tick(5.0, None)
    t, ticks = 5.0, 0
    while t < 605.0:
        _, t = m.tick(t, None)
        assert m._vez is None
        ticks += 1
    assert ticks < 3100   # os 5 quadros/s do laço, e não 60/s por um "às vezes" vencido


# ---------------------------------------------------------------- a chegada


def test_chegam_um_de_cada_vez_pela_mao_dela(raiz):
    c = Cena(raiz)
    c.g.pedir("fazenda")   # chao-meio, corrimao-dir, parede e chao-esq
    c.rodar(60.0, lambda: _todos(c))
    assert _todos(c)
    sozinhos = {"regador-e-caixa", "espantalho"}   # ela não os alcança: já no começo, como sempre
    assert all(c.entrou[n][0] < 2.0 for n in sozinhos)
    for nome, ponto in (("galinha", "braseiro"), ("horta", "teclado")):
        t, lugar, tag = c.entrou[nome]
        assert lugar == ponto and tag in eu.GESTOS_MAO, nome
    assert abs(c.entrou["galinha"][0] - c.entrou["horta"][0]) > 2.0
    c.rodar(c.t + 20.0, lambda: c.d.rotina is None)
    assert c.ator.lugar == "casa"
    assert all(e.no_lugar(c.t) for e in c.g.elementos)


def test_a_volta_com_os_dois_andares_cabe_no_teto(raiz):
    c = Cena(raiz)
    c.g.pedir("aventura")   # pano, corrimao-dir, chao-esq, corrimao-esq
    c.rodar(90.0, lambda: _todos(c))
    assert c.entrou["idolo"][1] == "varanda"
    assert max(t for t, _, _ in c.entrou.values()) - 1.0 < eu.TETO_S


@pytest.mark.parametrize("porque", ["fala", "rotina", "cochilo", "noite"])
def test_ocupada_eles_entram_como_hoje(raiz, porque):
    kw = {"cochilo": {"atividade": lambda: "cochilando"}, "noite": {"hora": 23 * 60}}.get(porque, {})
    c = Cena(raiz, **kw)
    if porque == "fala":
        c.d.fala(True)
    elif porque == "rotina":
        assert c.d.iniciar_rotina("onigiri")
    c.g.pedir("fazenda")
    t0 = c.t
    c.rodar(t0 + 3.0)
    assert _todos(c) and max(t for t, _, _ in c.entrou.values()) - t0 <= 3 * se.PASSO_ENTRE_S + 0.1
    assert not c.d.recebendo


def test_a_fala_no_meio_corta_e_o_que_falta_entra(raiz):
    c = Cena(raiz)
    c.g.pedir("fazenda")
    assert c.rodar(30.0, lambda: "horta" in c.entrou)
    assert "galinha" not in c.entrou
    c.d.fala(True)
    t0 = c.t
    c.rodar(t0 + 0.5)
    assert "galinha" in c.entrou and not c.d.recebendo


def test_o_teto_de_tempo(raiz, monkeypatch):
    monkeypatch.setattr(eu, "TETO_S", 9.0)
    c = Cena(raiz)
    c.g.pedir("aventura")
    c.rodar(40.0, lambda: _todos(c))
    assert max(t for t, _, _ in c.entrou.values()) <= 1.0 + 9.0 + 1.0
    c.rodar(c.t + 40.0, lambda: c.d.rotina is None)
    assert c.d.rotina is None   # ela não faz o gesto para quem já entrou, e volta


def test_nem_o_primeiro_chegou_entram_todos():
    preso = SimpleNamespace(pode_receber=lambda: True, alcanca_ponto=lambda p: True, na_ordem=lambda i: i,
                            receber=lambda f: None, recebendo=True)
    c = eu.Chegada([("a", "chao-meio"), ("b", "varal")], 0.0)
    assert c.comecar(preso)
    assert c.passo(5.0, preso) == [] and not c.acabou
    assert [i for i, _ in c.passo(eu.PRIMEIRO_S, preso)] == ["a", "b"] and c.acabou


def test_o_jogo_fecha_antes_de_todos_chegarem(raiz):
    c = Cena(raiz)
    c.g.pedir("fazenda")
    assert c.rodar(30.0, lambda: "horta" in c.entrou)
    c.g.pedir(None)
    c.rodar(c.t + 25.0)
    assert "galinha" not in c.entrou and c.elementos == [] and c.d.rotina is None
    assert c.ator.lugar == "casa"


# ---------------------------------------------------------------- ela usa


def _com_enfeites(raiz, genero="narrativa", **kw):
    c = Cena(raiz, **kw)
    c.g.pedir(genero)
    c.rodar(90.0, lambda: _todos(c) and c.d.rotina is None)
    return c


def _usar(c, nome):
    cand = {x.nome: x for x in c.g.convivio.candidatos(c.t, c.ator.alcanca())}[nome]
    c.d._rotina_nome = "enfeite"
    c.d._rotina = c.d._preparar(cand.passos(c.d._contexto(c.ator.alcanca())))
    c.d._passo_ini = None
    return c.por(nome)


def test_ela_usa_a_maquina_e_a_maquina_responde(raiz):
    c = _com_enfeites(raiz)
    m = _usar(c, "maquina-de-escrever")
    m._prox = dict.fromkeys(m._prox, math.inf)
    tocou = []

    def ver():
        if m._vez is not None and (not tocou or tocou[-1] != m._vez):
            tocou.append(m._vez)
            assert c.ator.lugar == "teclado" and c.ator.player.tag == "idle-virada"
            assert m.ocupado_por == "ela"
        return c.d.rotina is None

    assert c.rodar(c.t + 90.0, ver)
    assert 2 <= len(tocou) <= 4 and {t for t, _ in tocou} == {"datilografa"}
    assert m.ocupado_por is None and c.ator.lugar == "casa"


def test_o_descanso_do_enfeite_e_entre_dois_usos(raiz):
    c = _com_enfeites(raiz)
    cv, alc = c.g.convivio, c.ator.alcanca()
    nomes = {x.nome for x in cv.candidatos(c.t, alc)}
    assert nomes == {"maquina-de-escrever", "livros"}   # o diário (corrimao-dir) e o gramofone (parede) não
    m = c.por("maquina-de-escrever")
    t = c.t
    assert cv.pegar(m, t) and not cv.pegar(m, t)
    cv.largar()
    assert cv.candidatos(t + eu.ENTRE_USOS_S - 1, alc) == ()
    assert {x.nome for x in cv.candidatos(t + eu.ENTRE_USOS_S + 0.1, alc)} == {"livros"}
    assert {x.nome for x in cv.candidatos(t + eu.USO_DESCANSO_S + 0.1, alc)} == nomes
    m.ocupado_por = "pet"
    assert {x.nome for x in cv.candidatos(t + eu.USO_DESCANSO_S + 0.1, alc)} == {"livros"}


@pytest.mark.parametrize("como", ["jogo", "so-ele"])
def test_o_enfeite_sai_no_meio_do_uso(raiz, como):
    c = _com_enfeites(raiz)
    m = _usar(c, "maquina-de-escrever")
    assert c.rodar(c.t + 40.0, lambda: m._vez is not None)
    if como == "jogo":
        c.g.pedir(None)
    else:
        m.sumir(c.t)
    t0, tags = c.t, set()
    assert c.rodar(t0 + 20.0, lambda: tags.add(c.ator.player.tag) or c.d.rotina is None)
    assert "orgulhosa" not in tags and m.ocupado_por is None   # sem o comentário do fim
    assert c.t - t0 < 12.0 and c.ator.lugar == "casa"


def test_a_fala_no_meio_do_uso_solta_o_enfeite(raiz):
    c = _com_enfeites(raiz)
    m = _usar(c, "maquina-de-escrever")
    assert c.rodar(c.t + 40.0, lambda: m._vez is not None)
    c.d.fala(True)
    c.rodar(c.t + 0.2)
    assert m.ocupado_por is None and c.d.rotina is None
    c.d.fala(False)
    c.d._prox_rotina = c.t + 5.0
    assert c.rodar(c.t + 40.0, lambda: c.ator.lugar == "casa")   # e depois da conversa ela volta


def test_o_sorteio_usa_os_enfeites_so_quando_ha(raiz):
    c = _com_enfeites(raiz)
    enf = next(a for a in rv.ACOES if a.nome == "enfeite")
    assert enf.cabe(c.d._contexto(c.ator.alcanca()))
    c.g.pedir(None)
    c.rodar(c.t + 5.0)
    assert not enf.cabe(c.d._contexto(c.ator.alcanca()))
    c = _com_enfeites(raiz)
    c.d.rotina_s, c.d._prox_rotina = rv.RITMO_S, c.t
    c.rodar(c.t + 40 * 60.0)
    usos = [t for t, n in c.d.log_rotinas if n == "enfeite"]
    assert 2 <= len(usos) <= 8
    assert all(b - a >= eu.ENTRE_USOS_S for a, b in zip(usos, usos[1:], strict=False))


def test_a_pose_nova_entra_sozinha_quando_a_folha_existir(raiz):
    c = _com_enfeites(raiz)
    pose = eu.USOS["maquina-de-escrever"].pose
    cand = next(x for x in c.g.convivio.candidatos(c.t, c.ator.alcanca()) if x.nome == "maquina-de-escrever")
    ctx = c.d._contexto(c.ator.alcanca())
    assert not any(p[0] == "t" and p[1].startswith(pose) for p in cand.passos(ctx))
    ctx = rv.Contexto(ctx.rng, ctx.pontos, ctx.casa, ctx.disponiveis | {pose})
    ts = [p for p in cand.passos(ctx) if p[0] == "t"]
    assert ts[0] == ("t", pose + "-entrar", pose) and ("t", pose + "-sair", "idle") in ts

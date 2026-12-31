"""Os pets reagem aos enfeites do jogo (``wired/enfeites_pets.py``): a regra com dublês e as mãos nos pets de
verdade, com a folha da gata do repositório e as sintéticas dos outros."""
import random
import time
from types import SimpleNamespace as NS

import pytest
from PySide6.QtCore import QRect
from wired import condessa_pontos as cp
from wired import corvo_poleiros as po
from wired import enfeites_pets as ep
from wired import geometria as gm
from wired import pets_witcher as pw
from wired import pikachu as pk

from . import test_corvo_poleiros as tc
from .test_pets_witcher import folhas  # noqa: F401
from .test_santuario_pets import folha_pk  # noqa: F401

GEO = gm.SANTUARIO
K = ep.K


class Enf:
    """O contrato do ``santuario_enfeites.Enfeite`` (T9a)."""

    def __init__(self, nome, vaga="chao-meio", caixa=(1285, 824, 120, 159), contrato=True):
        self.d = NS(nome=nome, vaga=vaga, plano="fundo", luz=None)
        self._r, self._vez, self.tocadas = QRect(*caixa), None, []
        if contrato:
            self.ocupado_por = None
            self.tocar = self._tocar

    def caixa(self, mono):
        return self._r

    def _tocar(self, tag, mono):
        self.tocadas.append((tag, mono))
        self._vez = (tag, mono)
        return True


class MaoFalsa(ep.Mao):
    """Um pet que chega na hora: só a regra."""

    x, piso, corpo, pose = 1562.0, "baixo", (38.0, 35.0), "sentado"

    def __init__(self, pet):
        self.pet, self.nome, self.feito, self.lugar, self.precisa = pet, pet.NOME, [], "varanda", False

    def lugar_dela(self):
        return self.lugar

    def solto(self):
        return self.precisa

    def parado(self):
        return True

    def vaga(self, caixa, outros):
        return ep.vaga(self.x, self.corpo, caixa, (860, 1942), outros, [])

    def pode_ir(self, x, outros):
        return True

    def ir(self, x, mono):
        self.x = x
        self.feito.append(("ir", round(x)))

    def por(self, pose, mono):
        self.pose = pose
        self.feito.append(pose)

    def susto(self, mono):
        self.feito.append("susto")
        return True

    def brincar(self, mono):
        self.feito.append("brinca")

    def casa(self):
        return 1562.0

    segurar = soltar = passo = lambda self, mono: None


def regra(*nomes, semente=3):
    pets = [NS(NOME=n) for n in nomes or ("gata",)]
    r = ep.Reacoes(random.Random(semente), MaoFalsa)
    r._ver_pets(pets)
    return r, pets


def rodar(r, pets, enf, t, s, ver=None, dt=0.5):
    fim = t + s
    while t < fim:
        t += dt
        r.passo(t, enf, pets)
        if ver:
            ver(t)
    return t


def mao(r, i=0):
    return list(r.pets.values())[i].m


def test_reage_uma_vez_ao_que_chega_e_volta():
    r, pets = regra()
    e = Enf("quadro-de-avisos")
    t = rodar(r, pets, [e], 0.0, 500)
    m = mao(r)
    idas = [f for f in m.feito if f[0] == "ir"]
    assert idas == [("ir", 1405 + 6 + 38), ("ir", 1562)]      # à direita dele e a volta
    assert e.ocupado_por is None
    rodar(r, pets, [e], t, 1500)                              # nada de laço: um "olhar" não se repete
    assert [f for f in m.feito if f[0] == "ir"] == idas


def test_descansa_entre_uma_reacao_e_outra():
    r, pets = regra()
    enf = [Enf("quadro-de-avisos"), Enf("espantalho", caixa=(1300, 800, 100, 150))]
    donos, mudou = [], []
    def ver(t):
        agora = next((e.d.nome for e in enf if e.ocupado_por == "pet"), None)
        if not donos or donos[-1] != agora:
            donos.append(agora)
            mudou.append(t)
    rodar(r, pets, enf, 0.0, 600, ver)
    assert sorted(d for d in donos if d) == ["espantalho", "quadro-de-avisos"]
    fim = donos.index(None, 1)
    assert mudou[fim + 1] - mudou[fim] >= ep.DESCANSO_S[0]


def test_o_de_que_gosta_repete_so_muito_depois():
    r, pets = regra()
    e, inicio = Enf("lareira-de-flu"), []
    antes = [None]
    def ver(t):
        if e.ocupado_por == "pet" and antes[0] is None:
            inicio.append(t)
        antes[0] = e.ocupado_por
    rodar(r, pets, [e], 0.0, 6000, ver)
    assert "dormindo" in mao(r).feito
    # (dormindo de verdade o cérebro acorda; a falsa fica dormindo, e quem dorme não nota nada)
    assert len(inicio) == 1
    mao(r).pose = "sentado"
    rodar(r, pets, [e], 6000.0, 3000, ver)
    assert len(inicio) == 2 and inicio[1] - inicio[0] >= ep.DE_NOVO_S[0]


def test_enfeite_que_sai_no_meio_e_jogo_fechado():
    r, pets = regra()
    e = Enf("barraca")
    t = 0.0
    while mao(r).feito[-1:] != ["deitado"]:
        t = rodar(r, pets, [e], t, 1)
        assert t < 60
    r.passo(t + 1, [], pets)
    assert e.ocupado_por is None
    n = len(mao(r).feito)
    m = mao(r)
    rodar(r, pets, [], t + 1, 60)
    assert m.feito[n:] == [("ir", 1562)]      # olha um pouco e volta para o lugar
    assert not r.pets and not r._chegou        # e nada mais custa


def test_dois_pets_nao_dividem_o_mesmo_enfeite():
    r, pets = regra("gata", "lobo")
    e, juntos = Enf("quadro-de-avisos"), []
    rodar(r, pets, [e], 0.0, 900, lambda t: juntos.append(sum(p.r is not None for p in r.pets.values())))
    assert max(juntos) == 1
    assert all(any(f[0] == "ir" for f in p.m.feito) for p in r.pets.values())     # um depois do outro


def test_ocupado_por_ela():
    r, pets = regra()
    e = Enf("quadro-de-avisos")
    e.ocupado_por = "ela"
    t = rodar(r, pets, [e], 0.0, 60)
    assert not mao(r).feito and e.ocupado_por == "ela"
    e.ocupado_por = None
    while e.ocupado_por != "pet":
        t = rodar(r, pets, [e], t, 1)
    e.ocupado_por = "ela"                      # ela veio no meio: ele sai, e o enfeite segue dela
    rodar(r, pets, [e], t, 20)
    assert not e.tocadas
    assert e.ocupado_por == "ela" and all(p.r is None for p in r.pets.values())


def test_toca_leva_o_susto_se_afasta_e_volta_uma_vez():
    r, pets = regra()
    e = Enf("gonk")
    def solta(t):
        if e._vez and t - e._vez[1] > 2:
            e._vez = None
        elif e._vez is None and int(t) % 20 == 0:
            e._vez = ("anda", t)               # e anda sozinho, de vez em quando
    rodar(r, pets, [e], 0.0, 200, solta)
    feito = mao(r).feito
    assert feito.count("susto") == 1
    i = feito.index("susto")
    assert feito[i + 1] == ("ir", 1449 + 90) and feito[i + 2] == ("ir", 1449)


def test_brinca_com_o_do_chao_e_so_olha_o_do_corrimao():
    r, pets = regra("pikachu")
    e = Enf("torre")
    rodar(r, pets, [e], 0.0, 100)
    assert 1 <= len(e.tocadas) <= 2 and {t for t, _ in e.tocadas} == {"encaixa"} and "brinca" in mao(r).feito
    r, pets = regra("pikachu")
    e = Enf("pote-de-pecas", "corrimao-dir", (1300, 364, 135, 100))
    mao(r).piso = "cima"
    rodar(r, pets, [e], 0.0, 100)
    assert ("sentado" in mao(r).feito) and not e.tocadas


def test_sem_o_contrato_nada_quebra():
    r, pets = regra()
    e = Enf("gonk", contrato=False)
    del e._vez
    rodar(r, pets, [e], 0.0, 200)
    assert ("ir", 1449) in mao(r).feito and not hasattr(e, "ocupado_por")


def test_licenca_ou_ela_noutro_lugar_soltam_na_hora():
    for mexe in (lambda m: setattr(m, "precisa", True), lambda m: setattr(m, "lugar", "teclado")):
        r, pets = regra()
        e, t = Enf("quadro-de-avisos"), 0.0
        while e.ocupado_por != "pet":
            t = rodar(r, pets, [e], t, 1)
        n = len(mao(r).feito)
        mexe(mao(r))
        rodar(r, pets, [e], t, 1)
        assert e.ocupado_por is None and mao(r).feito[n:] == []


def test_vaga_nao_passa_pela_barreira_nem_na_escada():
    gata, caixa = (38, 35), (955, 1095)
    fogo = (1096, 1222)
    assert ep.vaga(1562, gata, caixa, (860, 1942), [fogo], [fogo]) == 1222 + 38.5   # do lado de cá
    assert ep.vaga(1562, gata, caixa, (860, 1942), [(1096, 1300)], [(1096, 1300)]) is None
    assert ep.vaga(890, gata, caixa, (860, 1942), [fogo], [fogo]) == 955 - 6 - 35
    assert ep.vaga(1700, gata, (1700, 1840), (860, 1942), [], []) == 1700 - 6 - 35   # à direita é a escada
    ela = (1384, 1516)
    assert ep.vaga(1562, gata, (1263, 1481), (860, 1942), [ela], [ela]) == pytest.approx(1516 + 38.5)


# ------------------------------------------------ a gata, o lobo, o Pikachu e o corvo de verdade


class Ator:
    escala_atual = (1.0, (0.0, 0.0))
    acessorio = emulacao = None
    diretor = None

    def __init__(self, ponto):
        self.lugar, self.posicao = ponto, GEO.pontos[ponto]

    @staticmethod
    def escala_inteira(s):
        return 1


def no_quarto(pet, enf, t, s, r, ver=None):
    fim = t + s
    while t < fim:
        t += 0.05
        r.passo(t, enf, [pet])
        pet.tick(t, None)
        if ver:
            ver(t)
    return t


def test_a_gata_vai_ate_o_gonk_se_arrepia_e_volta():
    g = cp.Gata(Ator("terminal"), rng=random.Random(1), geo=GEO)
    g.x, g.piso = casa = GEO.gata_pontos["terminal"]
    e, tags, xs = Enf("gonk"), [], [g.x]
    def ver(t):
        if e._vez and t - e._vez[1] > 2:
            e._vez = None
        if tags[-1:] != [g.player.tag]:
            tags.append(g.player.tag)
        xs.append(g.x)
        assert g.estado != "gato:fora"
    no_quarto(g, [e], 0.0, 150, ep.Reacoes(random.Random(2)), ver)
    assert min(xs) * K == pytest.approx(1449, abs=2)
    assert max(abs(b - a) for a, b in zip(xs[1:], xs[2:], strict=False)) < 12    # nenhum pulo
    for tag in ("gato:levantar", "gato:andar", "gato:chegar", "gato:sentar", "gato:andar-d"):
        assert tag in tags, (tag, tags)
    assert g.x == pytest.approx(casa[0]) and g.piso == casa[1]
    assert e.tocadas and e.ocupado_por is None
    perto = next(i for i, x in enumerate(xs) if x * K < 1450)
    recuo = next(i for i, x in enumerate(xs) if i > perto and x * K > 1538)
    assert any(x * K < 1450 for x in xs[recuo:])              # se afastou e voltou


def test_a_gata_dorme_perto_do_lampiao():
    g = cp.Gata(Ator("escada-topo"), rng=random.Random(1), geo=GEO)
    g.x, g.piso = GEO.gata_pontos["escada-topo"]
    e, ds = Enf("lampiao", "teto", (1292, 172, 76, 190)), []
    no_quarto(g, [e], 0.0, 120, ep.Reacoes(random.Random(2)), lambda t: ds.append(g.estado))
    assert ds[-1] == "gato:dormindo" and g.x * K == pytest.approx(1368 + 6 + 38, abs=2)


def test_a_licenca_ganha_do_enfeite():
    g = cp.Gata(Ator("terminal"), rng=random.Random(1), geo=GEO)
    g.x, g.piso = GEO.gata_pontos["terminal"]
    e, r = Enf("barraca", caixa=(1231, 814, 242, 168)), ep.Reacoes(random.Random(2))
    t = no_quarto(g, [e], 0.0, 40, r)
    assert e.ocupado_por == "pet"
    g.pedir_licenca("casa")
    no_quarto(g, [e], t, 12, r)
    assert e.ocupado_por is None and g.licenca_livre("casa")


def test_o_pikachu_vai_ate_o_enfeite_e_brinca(folha_pk):  # noqa: F811
    a = Ator("terminal")
    a.emulacao = "x"
    p = pk.Pikachu(a, None, json_path=folha_pk, rng=random.Random(4), geo=GEO)
    t = no_quarto(p, [], 0.0, 40, ep.Reacoes())
    assert p._chegou_cb and not p.andando
    e, poses = Enf("torre", caixa=(1240, 838, 107, 151)), []
    no_quarto(p, [e], t, 60, ep.Reacoes(random.Random(2)), lambda t: poses.append((p.player.tag, p.pose)))
    assert e.tocadas and any(tag.endswith("pulo") for tag, _ in poses)
    assert any(q == "sentado" for _, q in poses)


def test_o_lobo_deita_perto_do_bisao(folhas):  # noqa: F811
    a = Ator("varanda")
    a.acessorio = "witcher"
    lobo = pw.Lobo(a, None, json_path=folhas[0], rng=random.Random(1), geo=GEO)
    lobo._desde, lobo._atraso = 0.0, 0.0
    t = no_quarto(lobo, [], 0.0, 40, ep.Reacoes())
    assert lobo.visivel and not lobo.andando
    e = Enf("bisao-branco", caixa=(1227, 874, 191, 108))
    no_quarto(lobo, [e], t, 45, ep.Reacoes(random.Random(2)))
    assert lobo.pose == "deitado" and lobo.x * K == pytest.approx(1418 + 6 + 30, abs=2)


def test_o_corvo_sai_do_poleiro_em_que_chega_um_enfeite(tmp_path):
    ator, c, t = tc.no_poleiro(tmp_path, "corrimao-1060")
    e = Enf("gwent", "corrimao-esq", (951, 380, 185, 84))
    r = ep.Reacoes(random.Random(2))
    cobertos = {p.nome for p in c._poleiros.values() if po.coberto(p, [(951, 380, 1136, 464)])}
    assert cobertos == {"corrimao-980", "corrimao-1060"}
    onde = set()
    def ver(t):
        if c._voo is None and t > t0 + 8:
            onde.add(c._onde)
    t0 = t
    no_quarto(c, [e], t, 900, r, ver)
    assert len(onde) > 1 and not onde & cobertos
    no_quarto(c, [], t + 900, 1, r)
    assert c.enfeites == ()


def test_custo_por_tick():
    r, pets = regra("gata", "lobo", "pikachu")
    enf = [Enf("quadro-de-avisos"), Enf("gwent", "corrimao-esq"), Enf("torre"), Enf("lampiao", "teto")]
    n, t0 = 20000, time.perf_counter()
    for i in range(n):
        r.passo(i / 30, enf, pets)
    assert (time.perf_counter() - t0) / n < 50e-6

"""M2 do SDD ``condessa-rotinas`` (R12, D8): o ponto ``teclado`` e a regra "dar licença". O pet em cima do
ponto para onde ela vai levanta e anda para a vaga dele antes de ela chegar; a gata fica em 1791 sem vaivém; o
Pikachu e os pets do Witcher não a seguem a cada ação curta; o palco antigo não muda."""

from __future__ import annotations

import dataclasses
import itertools
import json
import math
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import geometria as gm
from wired import pets_witcher as pw
from wired import pikachu
from wired import santuario_pontos as sp
from wired.emulador import Emulacao

SANT = gm.SANTUARIO
QHD = 2560 / 1920
DT = 0.05
VEL_DELA = 45.0  # base 1920/s: de casa ao teclado (110) em ≈ 2,4 s


class Ator:
    """O mínimo da Condessa que os pets leem; ``andar`` a leva em linha reta."""

    def __init__(self, geo=SANT, ponto: str = "casa") -> None:
        self.geo = geo
        self.ir(ponto)
        self.escala_atual = (QHD, (0.0, 0.0))
        self.emulacao = None
        self.diretor = None
        self.acessorio = None

    def ir(self, ponto: str) -> None:
        self.posicao, self.lugar = self.geo.pontos[ponto], ponto

    def andar(self, ponto: str, dt: float) -> None:
        (x, piso), (xa, pa) = self.posicao, self.geo.pontos[ponto]
        passo = VEL_DELA * dt
        if abs(xa - x) <= passo and piso == pa:
            self.ir(ponto)
            return
        self.lugar = None  # (a escada não importa aqui: troca de andar no x do alvo)
        self.posicao = (xa, pa) if abs(xa - x) <= passo else (x + (passo if xa > x else -passo), piso)

    def escala_inteira(self, s):
        return 1


def _folha(pasta, pre: str, poses: dict[str, int]):
    frames, tags, i = [], [], 0
    for nome, n in poses.items():
        tags.append({"name": f"{pre}-{nome}", "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * 12, "y": 0, "w": 12, "h": 10}, "duration": 100, "ref": [4, 10]})
            i += 1
    a = np.zeros((10, i * 12, 4), np.uint8)
    for k in range(i):
        a[2:10, k * 12 + 1:k * 12 + 9] = (200, 180 + k % 50, 20, 255)
    Image.fromarray(a).save(pasta / f"{pre}.png")
    j = pasta / f"{pre}.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": f"{pre}.png", "frameTags": tags}}))
    return j


CHAO = {"em-pe": 1, "sentado": 1, "deitado": 1, "dormindo": 2, "andar": 4}


@pytest.fixture
def folhas(tmp_path):
    return {"pk": _folha(tmp_path, "pk", {**CHAO, "pulo": 3, "faisca": 3}),
            "lb": _folha(tmp_path, "lb", {**CHAO, "uivar": 3}),
            "cv": _folha(tmp_path, "cv", {"em-pe": 1, "andar": 4, "piscar": 2})}


def _pikachu(ator, gata, folhas, geo=SANT, semente=3, ponto="casa"):
    """O Pikachu já no lugar dele com ela no ``ponto``."""
    pk = pikachu.Pikachu(ator, gata, json_path=folhas["pk"], rng=random.Random(semente), geo=geo)
    ator.emulacao = Emulacao("ryujinx", True)
    pk.visivel, pk._chegou_cb = True, True
    pk.x, pk.piso = geo.pikachu_pontos[ponto]
    return pk


def _rodar(pets, t: float, dur: float, cada=None) -> float:
    for _ in range(round(dur / DT)):
        for p in pets:
            p.tick(t, None)
        if cada is not None:
            cada(t)
        t += DT
    return t


def _qhd(x: float) -> float:
    return x / sp.BASE_K


# ---------------------------------------------------------------- o ponto e a geometria


def test_teclado_com_as_vagas_do_design():
    assert SANT.validar() == []
    assert SANT.pontos["teclado"] == (sp.base(1587), "baixo")
    assert SANT.gata_pontos["teclado"] == (sp.base(1791), "baixo")
    assert SANT.pikachu_pontos["teclado"] == (sp.base(1430), "baixo")
    assert SANT.pontos_do_pet("lobo")["teclado"] == (sp.base(1410), "baixo")
    assert SANT.pontos_do_pet("corvo")["teclado"] == (sp.base(1050), "baixo")
    assert SANT.larguras["ela"]["teclado"] == (sp.base(92), sp.base(118))
    # o terminal continua em uso (R14) e nenhum ponto do mesmo piso se confunde com outro (``ator.lugar``)
    assert SANT.pontos["terminal"] == (sp.base(1690), "baixo") and SANT.rotinas["pc"] == "terminal"
    for (_, (x1, p1)), (_, (x2, p2)) in itertools.combinations(SANT.pontos.items(), 2):
        assert p1 != p2 or abs(x1 - x2) > 5


def test_a_gata_de_casa_no_teclado_daria_erro():
    gp = {**SANT.gata_pontos, "teclado": SANT.gata_pontos["casa"]}
    erros = dataclasses.replace(SANT, gata_pontos=gp).validar()
    assert any("teclado: ela × gata" in e for e in erros)


def test_conflita_so_com_sobreposicao_de_verdade_e_fora_das_excecoes():
    casa, terminal = SANT.gata_pontos["casa"], SANT.gata_pontos["terminal"]
    assert SANT.conflita("gata", *casa, "teclado")
    assert not SANT.conflita("gata", *terminal, "casa")  # 6 px de vão: menos que a folga, mas ninguém levanta
    assert not SANT.conflita("gata", casa[0], "cima", "teclado") and not SANT.conflita("gata", *casa, "nada")
    for pet in ("gata", "pikachu", "lobo", "corvo"):  # a tabela não conflita com ela mesma
        tab = SANT.gata_pontos if pet == "gata" else SANT.pontos_do_pet(pet)
        assert not [p for p in SANT.pontos if SANT.conflita(pet, *tab[p], p)]
    carinho = dataclasses.replace(SANT, gata_pontos={**SANT.gata_pontos, "teclado": casa},
                                  sobreposicoes_ok=SANT.sobreposicoes_ok | {("teclado", "ela", "gata")})
    assert carinho.validar() == [] and not carinho.conflita("gata", *casa, "teclado")
    ruim = dataclasses.replace(SANT, sobreposicoes_ok=SANT.sobreposicoes_ok | {("teclado", "ela", "gatos")})
    assert any("gatos" in e for e in ruim.validar())


# ---------------------------------------------------------------- a gata


def _licenca(lic, pets, t, ponto, cada=None):
    """Como o passo do diretor: pede, espera até ``ESPERA_S``. (livre?, segundos, t)."""
    t0, livre = t, lic.pedir(ponto)
    while not livre and t - t0 < lic.ESPERA_S:
        t = _rodar(pets, t, DT, cada)
        livre = lic.livre(ponto)
    return livre, t - t0, t


@pytest.mark.parametrize("loop", ["gato:sentado", "gato:deitado", "gato:dormindo"])
def test_gata_da_licenca_levantando_e_andando_ate_1791(loop):
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    lic = cp.Licenca([g])
    t = _rodar([g], 0.0, 1.0)
    g.player.tocar(loop, t * 1000, loop=True)
    vistos: list[tuple[str, float]] = []
    g_tick = g.tick
    g.tick = lambda m, s: (g_tick(m, s), vistos.append((g.player.tag, g.x)))[0]  # cada tick, com a tag e o x
    livre, s, t = _licenca(lic, [g], t, "teclado")
    assert livre and s <= lic.ESPERA_S
    assert ator.lugar == "casa"  # ela ainda nem partiu
    ator.ir("teclado")
    _rodar([g], t, 10.0)
    assert (g.x, g.piso) == SANT.gata_pontos["teclado"] and g.estado == "gato:sentado"
    tags = [k for k, _ in itertools.groupby(n for n, _ in vistos)]
    espera = ["gato:levantar", "gato:virar-d", "gato:em-pe-d", "gato:partir-d", "gato:andar-d",
              "gato:chegar-d", "gato:em-pe-d", "gato:virar", "gato:em-pe", "gato:sentar", "gato:sentado"]
    i = tags.index("gato:levantar")
    assert [x for x in tags[i:] if x not in ("gato:em-pe-l",)] == espera  # nada de dissolve nem salto
    # o x anda por quadro; num tick de ``DT`` podem caber dois (os de 45 ms do rig)
    pesos = g.marcha.pesos["andar"]
    cabem = math.ceil(DT * 1000 / min(g.folha.quadros[i].dur for i in g.folha.tags["gato:andar"].sequencia()))
    passo = 1.1 * sp.base(max(sum((pesos * 2)[i:i + cabem]) for i in range(len(pesos))))
    assert all(abs(b - a) <= passo for (_, a), (_, b) in itertools.pairwise(vistos))


def test_quem_nao_esta_no_caminho_nao_se_mexe():
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    lic = cp.Licenca([g])
    t = _rodar([g], 0.0, 1.0)
    assert lic.pedir("terminal") and lic.pedir("parapeito") and lic.pedir("ponto que não existe")
    _rodar([g], t, 10.0, cada=lambda _t: pytest.fail("andou") if g.andando else None)
    assert (g.x, g.piso) == SANT.gata_pontos["casa"]


def test_gata_fica_em_1791_e_so_volta_com_5_min_em_casa():
    ator = Ator(ponto="teclado")
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    lic = cp.Licenca([g])
    g.x, g.piso = SANT.gata_pontos["teclado"]
    t = _rodar([g], 0.0, 60.0)
    # três visitas, com até 4 min em casa entre elas: não sai do lugar
    for em_casa in (90.0, 240.0, 280.0):
        ator.ir("casa")
        t = _rodar([g], t, em_casa, cada=lambda _t: pytest.fail("vaivém") if g.andando else None)
        assert lic.pedir("teclado")
        ator.ir("teclado")
        t = _rodar([g], t, 60.0)
        assert (g.x, g.piso) == SANT.gata_pontos["teclado"]
    ator.ir("casa")
    t = _rodar([g], t, cp.GATA_VOLTA_S - 2)
    assert (g.x, g.piso) == SANT.gata_pontos["teclado"] and g.aqui() is not None
    tags: set[str] = set()
    _rodar([g], t, 30.0, cada=lambda _t: tags.add(g.player.tag))
    assert (g.x, g.piso) == SANT.gata_pontos["casa"] and g.estado in g.loops
    assert {"gato:levantar", "gato:partir", "gato:andar", "gato:chegar", "gato:sentar"} <= tags
    assert not tags & {"gato:sair", "gato:entrar", "gato:fora"}


def test_desistir_da_ida_nao_faz_a_gata_voltar_na_hora():
    """Com a Condessa em casa há muito tempo, a licença que não deu em nada também não vira vaivém."""
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    lic = cp.Licenca([g])
    t = _rodar([g], 0.0, cp.GATA_VOLTA_S + 60)
    assert (g.x, g.piso) == SANT.gata_pontos["casa"]
    lic.pedir("teclado")
    t = _rodar([g], t, 5.0)
    lic.cancelar()
    t = _rodar([g], t, 10.0)
    _rodar([g], t, cp.GATA_VOLTA_S - 30, cada=lambda _t: pytest.fail("vaivém") if g.andando else None)
    assert (g.x, g.piso) == SANT.gata_pontos["teclado"]


def test_gata_voltando_para_casa_da_meia_volta():
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    lic = cp.Licenca([g])
    g.x, g.piso = SANT.gata_pontos["teclado"]
    t = 0.0
    while not g.andando or g.x > sp.base(1700):
        t = _rodar([g], t, DT)
        assert t < cp.GATA_VOLTA_S + 60
    assert not lic.pedir("teclado")  # ia parar em 1562
    tags: set[str] = set()
    t = _rodar([g], t, 2.0, cada=lambda _t: tags.add(g.player.tag))  # acaba a volta, para e gira
    assert lic.livre("teclado") == (not SANT.conflita("gata", g.x, g.piso, "teclado"))
    ator.ir("teclado")
    _rodar([g], t, 15.0)
    assert "gato:virar-d" in tags and (g.x, g.piso) == SANT.gata_pontos["teclado"]


def test_sem_licenca_pedida_a_gata_cede_sozinha():
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    t = _rodar([g], 0.0, 1.0)
    ator.ir("teclado")  # a rotina de hoje não chama a licença
    _rodar([g], t, 20.0)
    assert (g.x, g.piso) == SANT.gata_pontos["teclado"]


def test_licenca_cancelada_ou_vencida_volta_a_regra_de_sempre():
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    lic = cp.Licenca([g])
    t = _rodar([g], 0.0, 1.0)
    lic.pedir("teclado")
    t = _rodar([g], t, 1.0)
    lic.cancelar()
    assert g._licenca(t) is None
    t = _rodar([g], t, 15.0)  # termina o caminho e fica lá (D8)
    assert (g.x, g.piso) == SANT.gata_pontos["teclado"]
    lic.pedir("casa")  # já está em casa: acaba na hora
    t = _rodar([g], t, DT)
    assert g._licenca(t) is None
    lic.pedir("parapeito")
    t = _rodar([g], t, DT)
    assert g._licenca(t) == "parapeito" and g._licenca(t + cp.LICENCA_VALE_S) is None


# ---------------------------------------------------------------- o Pikachu e os do Witcher


def test_pikachu_so_segue_acao_longa(folhas):
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    pk = _pikachu(ator, g, folhas)
    t = _rodar([g, pk], 0.0, 5.0)
    ator.ir("teclado")  # a vaga de hoje (1315) não conflita
    t = _rodar([g, pk], t, pikachu.SEGUE_LONGE_S - 1)
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["casa"] and not pk.andando
    t = _rodar([g, pk], t, 10.0)
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["teclado"]
    ator.ir("casa")  # em 1450 ele está embaixo dela: não espera os 20 s
    _rodar([g, pk], t, 10.0)
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["casa"]


@pytest.mark.parametrize("pose", ["em-pe", "sentado", "deitado", "dormindo"])
def test_pikachu_da_licenca_levantando_pose_por_pose(folhas, pose):
    ator = Ator(ponto="teclado")
    pk = _pikachu(ator, None, folhas, ponto="teclado")
    pk._prox = 1e9  # sem trocar de pose por conta própria
    lic = cp.Licenca([pk])
    t = _rodar([pk], 0.0, 0.5)
    pk._para(pose, t * 1000)
    t = _rodar([pk], t, 0.5)
    poses = [pk.pose]
    pk_tick = pk.tick
    pk.tick = lambda m, s: (pk_tick(m, s), poses.append(pk.pose))[0]
    livre, _s, t = _licenca(lic, [pk], t, "casa")
    assert livre
    ator.ir("casa")
    _rodar([pk], t, 10.0)
    assert (pk.x, pk.piso) == SANT.pikachu_pontos["casa"]
    ordem = ["dormindo", "deitado", "sentado", "em-pe"]
    ordem = ordem[ordem.index(pose):]
    assert [k for k, _ in itertools.groupby(poses)] == [*ordem, "andar", "em-pe"]


def test_pikachu_nao_para_onde_ela_ainda_esta(folhas):
    """Do parapeito (1000) para o braseiro (1308): a vaga dele lá é 1000, onde ela ainda está."""
    ator = Ator(ponto="parapeito")
    g = cp.Gata(ator, rng=random.Random(1), geo=SANT)
    g.x, g.piso = SANT.gata_pontos["parapeito"]
    pk = _pikachu(ator, g, folhas, ponto="parapeito")
    lic = cp.Licenca([g, pk])
    livre, _s, t = _licenca(lic, [g, pk], 0.0, "braseiro")
    assert livre
    _rodar([g, pk], t, 10.0)
    assert not pk.andando
    assert not SANT.conflita("pikachu", pk.x, pk.piso, "parapeito")
    assert not SANT.conflita("pikachu", pk.x, pk.piso, "braseiro")


def test_lobo_da_licenca(folhas, monkeypatch):
    monkeypatch.setenv("MAGI_LOBO_ATRASO_S", "0")
    ator = Ator(ponto="teclado")
    ator.acessorio = pw.ACESSORIO
    lobo = pw.Lobo(ator, None, json_path=folhas["lb"], rng=random.Random(1), geo=SANT)
    t = _rodar([lobo], 0.0, 40.0)
    assert (lobo.x, lobo.piso) == SANT.pontos_do_pet("lobo")["teclado"]
    livre, _s, t = _licenca(cp.Licenca([lobo]), [lobo], t, "casa")
    assert livre
    ator.ir("casa")
    _rodar([lobo], t, 10.0)
    assert (lobo.x, lobo.piso) == SANT.pontos_do_pet("lobo")["casa"]


def test_palco_antigo_nao_muda(folhas):
    geo = cp.GEO
    ator = Ator(geo)
    g = cp.Gata(ator, rng=random.Random(1), geo=geo)
    pk = _pikachu(ator, g, folhas, geo=geo)
    lic = cp.Licenca([g, pk])
    t = _rodar([g, pk], 0.0, 1.0)
    assert all(lic.pedir(p) for p in geo.pontos) and g._licenca(t) is None
    ator.ir("fogueira")
    _rodar([g, pk], t, pikachu.SEGUE_S + 0.5)
    assert pk.andando and "teclado" not in geo.pontos  # segue em 4 s, como sempre


# ---------------------------------------------------------------- 2 h simuladas


@pytest.mark.parametrize("quem,semente", [("pikachu", 1), ("pikachu", 2), ("witcher", 3), ("witcher", 4)])
def test_duas_horas_sem_pet_parado_na_faixa_dela(folhas, monkeypatch, quem, semente):
    """Como a M4 vai fazer: uma ação a cada 1–3 min (com as do PC em dobro), licença na ida e na volta."""
    monkeypatch.setenv("MAGI_LOBO_ATRASO_S", "5")
    rng = random.Random(semente)
    ator = Ator()
    g = cp.Gata(ator, rng=random.Random(semente), geo=SANT)
    pets: list = [g]
    if quem == "pikachu":
        pets.append(_pikachu(ator, g, folhas, semente=semente))
    else:
        ator.acessorio = pw.ACESSORIO
        corvo = pw.Corvo(ator, g, json_path=folhas["cv"], rng=random.Random(semente), geo=SANT)
        lobo = pw.Lobo(ator, g, json_path=folhas["lb"], rng=random.Random(semente + 9), geo=SANT)
        corvo.vizinho, lobo.vizinho = lobo, corvo
        pets += [corvo, lobo]
    lic = cp.Licenca(pets)
    ruins: list[tuple] = []

    def vigiar(t):
        if ator.lugar is None:
            return
        for p in pets:
            v = p.aqui()
            if v is not None and not p.andando and SANT.conflita(p.NOME, *v, ator.lugar):
                ruins.append((round(t, 1), p.NOME, round(_qhd(v[0])), ator.lugar))

    def ir(t, ponto):
        livre, _s, t = _licenca(lic, pets, t, ponto, vigiar)
        if not livre:
            lic.cancelar()
            return t, False
        while ator.lugar != ponto:
            ator.andar(ponto, DT)
            t = _rodar(pets, t, DT, vigiar)
        return t, True

    t, idas, desistiu, voltas = 0.0, 0, 0, 0
    t = _rodar(pets, t, 60.0)  # os do Witcher chegam
    while t < 7200.0:
        ponto = rng.choice(["teclado", "teclado", "teclado", "terminal", "parapeito", "braseiro", "varanda"])
        t, foi = ir(t, ponto)
        idas, desistiu = idas + foi, desistiu + (not foi)
        if foi:
            t = _rodar(pets, t, rng.uniform(15, 240), vigiar)
            for _ in range(20):  # para casa ela insiste (a escada já demora mais que isso)
                t, foi = ir(t, "casa")
                if foi:
                    break
                voltas += 1
        t = _rodar(pets, t, rng.uniform(20, 180), vigiar)
    assert ruins == []
    assert idas > 20 and desistiu <= idas * 0.1 and voltas <= 2, (idas, desistiu, voltas)

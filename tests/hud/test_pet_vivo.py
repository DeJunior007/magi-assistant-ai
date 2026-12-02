"""Onda 0 do andar dos pets (condessa-pets, ``ANDAR-2026-12-02``): rampa, passo casado ao quadro (a entrada das
folhas de 8 fases), espelho no meio do corpo, saídas dos loops, tiros depois do dissolve e a vida parada.
Desenhos sintéticos: nada de arte de terceiros."""

from __future__ import annotations

import json
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import geometria as gm
from wired import pet_vivo as pv
from wired import pets_witcher as pw
from wired import pikachu
from wired.folhas import Montador

SANT, QHD, DT = gm.SANTUARIO, 2560 / 1920, 1 / 30
W, H, REF = 40, 24, 14


class Ator:
    def __init__(self, ponto="casa"):
        self.posicao, self.lugar = SANT.pontos[ponto], ponto
        self.escala_atual = (QHD, (0.0, 0.0))
        self.emulacao, self.diretor, self.acessorio = object(), None, "witcher"

    def escala_inteira(self, s):
        return 1


def _folha(pasta, pre, poses, avanco=None, dur=80):
    """Um corpo torto (o meio longe do ``ref``); ``avanco``: os px que o corpo anda em cada quadro."""
    frames, tags, imgs = [], [], []
    for nome, n in poses.items():
        tags.append({"name": f"{pre}-{nome}", "from": len(imgs), "to": len(imgs) + n - 1})
        for _ in range(n):
            a = np.zeros((H, W, 4), np.uint8)
            a[4:22, 6:34] = (200, 160 + len(imgs), 30, 255)
            frames.append({"frame": {"x": len(imgs) * W, "y": 0, "w": W, "h": H}, "duration": dur, "ref": [REF, H]})
            imgs.append(a)
    Image.fromarray(np.concatenate(imgs, 1)).save(pasta / f"{pre}.png")
    meta = {"image": f"{pre}.png", "frameTags": tags}
    if avanco:
        meta["magi"] = {"avanco": {f"{pre}-andar": avanco}}
    (pasta / f"{pre}.json").write_text(json.dumps({"frames": frames, "meta": meta}))
    return pasta / f"{pre}.json"


CHAO = {"em-pe": 1, "sentado": 1, "deitado": 1, "dormindo": 2, "andar": 4, "pulo": 3, "faisca": 3}


def _rodar(pet, s, t=0.0):
    out = []
    while t < s:
        pet.tick(t, None)
        out.append((t, pet.x, pet.player.tag, pet.player.pos_na_tag))
        t += DT
    return out


def test_rampa_acelera_freia_e_nunca_passa():
    r, x, v = pv.Rampa(80.0), 0.0, []
    while x < 100:
        p = r.passo(100 - x, DT)
        x, v = x + p, [*v, p / DT]
        assert len(v) < 200
    assert x == pytest.approx(100) and v[0] < 20 and max(v) == pytest.approx(80) and v[-2] < 50
    assert max(abs(b - a) for a, b in zip(v, v[1:], strict=False)) < 40


def test_pikachu_chega_por_dissolve_e_o_tiro_vem_depois(tmp_path):
    pk = pikachu.Pikachu(Ator(), None, json_path=_folha(tmp_path, "pk", CHAO), rng=random.Random(3), geo=SANT)
    r = _rodar(pk, 12.0)
    tags = [b for (_, _, a, _), (_, _, b, _) in zip(r, r[1:], strict=False) if a != b]
    assert tags[:3] == ["pk:andar-d", "pk:andar-d>pulo", "pk:em-pe"] and pk.x == pikachu.Pikachu._alvo(pk)[0]
    t = 12.0
    pk._para("sentado", t * 1000)
    pk._atirar("pk:faisca", "em-pe", t * 1000)
    assert pk.player.tag == "pk:sentado>em-pe"  # o dissolve não é apagado
    r = _rodar(pk, t + 1.0, t)
    assert "pk:faisca" in [x[2] for x in r]


def test_licenca_pedida_solta_o_tiro_que_esperava(tmp_path):
    pk = pikachu.Pikachu(Ator(), None, json_path=_folha(tmp_path, "pk", CHAO), rng=random.Random(3), geo=SANT)
    _rodar(pk, 12.0)
    pk._para("sentado", 12000.0)
    pk._atirar("pk:faisca", "em-pe", 12000.0)
    pk.x = SANT.pontos["teclado"][0]
    pk.pedir_licenca("teclado")
    assert "pk:faisca" not in [x[2] for x in _rodar(pk, 14.0, 12.0)] and pk.licenca_livre("teclado")


@pytest.mark.parametrize("avanco", [[5] * 8, [3, 4, 5, 5, 3, 4, 5, 5]])
def test_folha_de_8_fases_anda_casada_ao_quadro(tmp_path, avanco):
    """O contrato da arte nova: 8 quadros e ``meta.magi.avanco``. O pé apoiado não escorrega e ela para no alvo."""
    js = _folha(tmp_path, "pk", {**CHAO, "andar": 8}, avanco)
    pk = pikachu.Pikachu(Ator(), None, json_path=js, rng=random.Random(3), geo=SANT)
    r = _rodar(pk, 20.0)
    assert pk.x == pk._alvo()[0] and not pk.andando
    andar = [(x * QHD, pos) for _, x, tag, pos in r if tag == "pk:andar-d"]
    trocas = [(x1 - x0, avanco[p1]) for (x0, p0), (x1, p1) in zip(andar, andar[1:], strict=False) if p0 != p1]
    assert len(trocas) > 30
    assert all(abs(d - a) <= 1 for d, a in trocas[:-1])  # o corpo anda o que o pé recua no desenho
    assert all(x0 == x1 for (x0, p0), (x1, p1) in zip(andar, andar[1:], strict=False) if p0 == p1)


def test_avanco_torto_e_ignorado(tmp_path):
    js = _folha(tmp_path, "pk", CHAO, [5] * 8)  # 8 pesos para 4 quadros
    assert pv.ler_avanco(js, "pk-andar") is None


def test_corvo_so_anda_no_ar_e_para_no_chao(tmp_path):
    js = _folha(tmp_path, "cv", {"em-pe": 1, "andar": 4, "piscar": 2}, dur=90)
    cv = pw.Corvo(Ator(), None, json_path=js, rng=random.Random(1), geo=SANT)
    r = [x for x in _rodar(cv, 12.0) if x[2] == "cv:andar-d"]
    chao = [x1 - x0 for (_, x0, _, p0), (_, x1, _, p1) in zip(r, r[1:], strict=False) if p0 == p1 == 0]
    assert chao and max(map(abs, chao)) < 1e-6 and r[-1][3] == 0
    assert cv.x == pytest.approx(cv._alvo()[0]) and not cv.andando


def test_espelho_gira_no_meio_do_corpo(tmp_path):
    m = Montador()
    m.add_folha(_folha(tmp_path, "pk", CHAO))
    q = m.tag("pk-andar")[0]
    e = pv.espelhar_no_corpo(q, pv.desvio_do_corpo(m.tag("pk-andar")))

    def meio(f):
        return np.nonzero(pv.pixels([f])[0][..., 3])[1].mean() + 0.5 - f.ref[0]

    assert meio(q) == pytest.approx(6) and meio(e) == pytest.approx(meio(q), abs=0.5)


def test_gata_sai_dos_loops_em_mais_quadros_e_para_com_a_pata_na_frente():
    g = cp.Gata(Ator(), rng=random.Random(1), geo=SANT)
    for loop, maximo in (("gato:sentado", 1500), ("gato:deitado", 1700)):
        seq, bons = g.folha.tags[loop].sequencia(), g.player.saidas[loop]
        espera = pior = 0
        for i in [*range(len(seq)), *range(len(seq))]:  # duas voltas: a espera pode passar do fim do loop
            espera = 0 if i in bons else espera + g.folha.quadros[seq[i]].dur
            pior = max(pior, espera)
        assert 0 in bons and pior <= maximo
    assert g._para_em == {1, 3}


def test_parado_respira_e_pisca(tmp_path):
    pk = pikachu.Pikachu(Ator(), None, json_path=_folha(tmp_path, "pk", CHAO), rng=random.Random(3), geo=SANT)
    _rodar(pk, 12.0)
    fases, t = set(), 12.0
    pk._prox = 1e9
    while t < 22.0:
        pk.tick(t, None)
        fases.add(pk._fase)
        t += DT
    assert {f[0] for f in fases} == {True, False} == {f[1] for f in fases}


def test_respirar_mexe_o_tronco_e_deixa_os_pes():
    a = np.zeros((40, 20, 4), np.uint8)
    a[5:38, 4:16] = 200
    b = pv.respirar(a)
    assert not b[5].any() and (b[6:38, 4:16] == 200).all() and (b[30:] == a[30:]).all()


def test_gata_com_avanco_anda_para_e_da_meia_volta(tmp_path):
    d = json.loads(cp.GATO_JSON.read_text(encoding="utf-8"))
    d["meta"]["magi"]["avanco"] = {"gato-andar": [10, 10, 10, 10]}
    d["meta"]["image"] = str(cp.GATO_JSON.parent / d["meta"]["image"])
    js = tmp_path / "gato.json"
    js.write_text(json.dumps(d))
    g = cp.Gata(Ator(), json_path=js, rng=random.Random(1), geo=SANT)
    assert g.passadas is not None
    g._prox = 1e9
    _rodar(g, 1.0)
    g.x, g._chegou_em = SANT.pontos["teclado"][0], 1.0
    g.pedir_licenca("teclado")
    r = _rodar(g, 12.0, 1.0)
    assert g.licenca_livre("teclado") and not g.andando and g.x == g._livre(SANT.gata_pontos["teclado"])[0]
    assert {"gato:partir-d", "gato:andar-d", "gato:chegar-d"} <= {x[2] for x in r}
    g.cancelar_licenca()
    g._andar_ate = g.x - 300  # no meio do caminho, o alvo passa para trás dela
    t = 12.0
    while t < 18.0:
        g.tick(t, None)
        t += DT
    g._alvo_x, alvo = g.x + 100, g.x + 100
    r = _rodar(g, 30.0, t)
    parou = next(x for x in r if x[2] == "gato:chegar-d")  # (depois pode sair dali: é perto da Condessa)
    assert parou[1] == pytest.approx(alvo) and "gato:virar-d" in [x[2] for x in r]

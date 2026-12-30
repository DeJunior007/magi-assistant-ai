"""Onda 0 do andar dos pets (condessa-pets, ``ANDAR-2026-12-02``): rampa, passo casado ao quadro (a entrada
das folhas de 8 fases), espelho no meio do corpo, saídas dos loops, tiros depois do dissolve e a vida parada.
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
            frames.append({"frame": {"x": len(imgs) * W, "y": 0, "w": W, "h": H}, "duration": dur,
                           "ref": [REF, H]})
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
    """O contrato da arte nova: 8 quadros e ``meta.magi.avanco``. O pé apoiado não escorrega e ela para no
    alvo."""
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


def _gata_de_4(tmp_path, avanco=None):
    """A folha da gata como era antes da de 8 fases: o andar de 4 quadros (de mentira), sem partir, parar nem
    giro."""
    d = json.loads(cp.GATO_JSON.read_text(encoding="utf-8"))
    de = {t["name"]: t["from"] for t in d["meta"]["frameTags"]}
    tags = [t for t in d["meta"]["frameTags"]
            if t["name"].split("-")[1] not in ("em", "andar", "partir", "parar", "virar")]
    pe, outro = d["frames"][de["gato-em-pe"]], d["frames"][de["gato-sentado"]]
    for nome, fs in (("comecar", [pe, pe]), ("", [outro, pe, outro, pe]), ("parar", [pe, pe, pe])):
        n = len(d["frames"])
        d["frames"] += [{**f, "duration": 160} for f in fs]
        tags.append({"name": f"gato-andar-{nome}".rstrip("-"), "from": n, "to": n + len(fs) - 1})
    d["meta"]["frameTags"] = tags
    d["meta"]["magi"] = {"avanco": {"gato-andar": avanco}} if avanco else {}
    d["meta"]["image"] = str(cp.GATO_JSON.parent / d["meta"]["image"])
    js = tmp_path / "gato.json"
    js.write_text(json.dumps(d))
    return js


def test_gata_sai_dos_loops_em_mais_quadros_e_para_com_a_pata_na_frente(tmp_path):
    g = cp.Gata(Ator(), json_path=_gata_de_4(tmp_path), rng=random.Random(1), geo=SANT)
    for loop, maximo in (("gato:sentado", 1500), ("gato:deitado", 1700)):
        seq, bons = g.folha.tags[loop].sequencia(), g.player.saidas[loop]
        espera = pior = 0
        for i in [*range(len(seq)), *range(len(seq))]:  # duas voltas: a espera pode passar do fim do loop
            espera = 0 if i in bons else espera + g.folha.quadros[seq[i]].dur
            pior = max(pior, espera)
        assert 0 in bons and pior <= maximo
    assert g.marcha is None and g._para_em == {1, 3}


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
    g = cp.Gata(Ator(), json_path=_gata_de_4(tmp_path, [10, 10, 10, 10]), rng=random.Random(1), geo=SANT)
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


# ---------------------------------------------------------------- a marcha (partir, parar e giro desenhados)

LOBO8 = {"em-pe": 1, "sentado": 1, "deitado": 1, "dormindo": 2, "andar": 8, "uivar": 3, "partir": 3,
         "parar": 4, "virar": 5, "sentar": 2, "deitar": 2}
PESOS = {"lb-andar": [6, 5, 6, 7, 6, 5, 6, 7], "lb-partir": [5, 5, 0], "lb-parar": [0, 5, 5, 4]}


def _folha_marcha(tmp_path):
    js = _folha(tmp_path, "lb", LOBO8)
    d = json.loads(js.read_text())
    d["meta"]["magi"] = {"avanco": PESOS, "eixo": 6}
    js.write_text(json.dumps(d))
    return js


@pytest.fixture
def lobo(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_LOBO_ATRASO_S", "0")
    lb = pw.Lobo(Ator(), None, json_path=_folha_marcha(tmp_path), rng=random.Random(3), geo=SANT)
    assert lb.marcha is not None
    return lb


def _ordem(r):
    return [b[2] for a, b in zip([(0, 0, ""), *r], r, strict=False) if a[2] != b[2]]


def _casado(r, pesos, pre, parar="parar"):
    """Entre dois ticks o x só muda quando o quadro muda, no lado da tag, e os quadros só andam para a
    frente."""
    for (_, x0, t0, p0), (_, x1, t1, p1) in zip(r, r[1:], strict=False):
        nome = t1.split(":")[1].removesuffix("-d")
        peso = pesos.get(f"{pre}-{'parar' if nome == parar else nome}")
        if (t0, p0) == (t1, p1) or peso is None:
            assert x0 == pytest.approx(x1), (t0, p0, t1, p1)
            continue
        assert p1 == ((p0 + 1) % len(peso) if t0 == t1 else 0)  # nunca de trás para a frente, nem pula quadro
        if nome == parar and p1 == 0:  # entrou no parar: é a fase 1 do ciclo
            peso = pesos[f"{pre}-andar"]
        yield (x1 - x0) * QHD, peso[p1] * (1 if t1.endswith("-d") else -1)


def test_marcha_chega_para_e_vira_com_desenhos(lobo):
    r = _rodar(lobo, 14.0)
    assert _ordem(r)[:5] == ["lb:andar-d", "lb:parar-d", "lb:em-pe-d", "lb:virar", "lb:em-pe"]
    assert lobo.x == lobo._alvo()[0] and not lobo.andando and lobo.pose != "andar"
    passos = list(_casado(r[1:], PESOS, "lb"))
    assert len(passos) > 40 and all(abs(d - p) < 1 for d, p in passos)  # da borda: nada estica
    assert r[0][1] <= lobo.borda.x


def test_marcha_da_licenca_levanta_parte_e_some_na_borda(lobo):
    t = _rodar(lobo, 14.0)[-1][0] + DT
    lobo._prox = 1e9
    lobo._para("sentado", t * 1000)
    r = _rodar(lobo, t + 1.0, t)
    assert _ordem(r)[0] == "lb:em-pe>sentado"
    t = r[-1][0] + DT
    lobo.pedir_licenca("braseiro")
    r = _rodar(lobo, t + 14.0, t)
    assert _ordem(r)[:6] == ["lb:sentado>em-pe", "lb:em-pe", "lb:partir", "lb:andar", "lb:parar", "lb:em-pe"]
    assert lobo.x == pytest.approx(SANT.pontos_do_pet("lobo")["braseiro"][0])
    assert lobo.licenca_livre("braseiro")
    assert all(0.6 < d / p < 1.5 for d, p in _casado(r, PESOS, "lb") if p)
    lobo.cancelar_licenca()
    lobo.ator.acessorio, t = None, r[-1][0] + DT
    r = _rodar(lobo, t + 12.0, t)
    assert not lobo.visivel and lobo.x == lobo.borda.x and "lb:parar" not in _ordem(r)


def test_marcha_alvo_que_muda_espera_a_volta_e_o_giro(lobo):
    t = _rodar(lobo, 14.0)[-1][0] + DT
    lobo._prox, x0 = 1e9, lobo.x
    lobo._andar([(x0 - 200, "baixo")], t * 1000)
    r = _rodar(lobo, t + 1.2, t)
    assert r[-1][2] == "lb:andar"
    t = r[-1][0] + DT
    lobo._andar([(x0 + 60, "baixo")], t * 1000)  # ficou para trás: acaba a volta, para, vira e parte
    volta = []
    while lobo.player.tag != "lb:virar-d":
        lobo.tick(t, None)
        volta.append((t, lobo.x, lobo.player.tag, lobo.player.pos_na_tag))
        t += DT
    assert _ordem(volta) == ["lb:andar", "lb:parar", "lb:em-pe", "lb:virar-d"]
    i = [x[2] for x in volta].index("lb:parar")
    assert volta[i - 1][3] == 7 and volta[i][3] == 0  # parou na fase 1
    xg = lobo.x
    lobo._andar([(x0 - 160, "baixo")], t * 1000)  # no meio do giro: acaba de virar, e o x não anda
    r = _rodar(lobo, t + 12.0, t)
    assert all(x == xg for _, x, tag, _ in r if tag == "lb:virar-d")
    assert _ordem(r)[:2] == ["lb:virar-d", "lb:em-pe-d"] and lobo.x == pytest.approx(x0 - 160)


def test_marcha_alvo_perto_nao_faz_virar_so_a_licenca(lobo):
    t = _rodar(lobo, 14.0)[-1][0] + DT
    lobo._prox, x0 = 1e9, lobo.x
    lobo._andar([(x0 + 20, "baixo")], t * 1000)
    r = _rodar(lobo, t + 1.0, t)
    assert lobo.x == x0 and not lobo.andando and _ordem(r) == ["lb:em-pe"]
    t = r[-1][0] + DT
    lobo._andar([(x0 + 20, "baixo")], t * 1000, forcado=True)
    r = _rodar(lobo, t + 4.0, t)
    assert lobo.x == pytest.approx(x0 + 20) and lobo.player.tag == "lb:em-pe"


def test_adormecer_e_uivar_desenhados_so_com_a_folha_nova(tmp_path):
    """Com ``lb-adormecer`` e ``desenhados``, os quadros são os da folha, na ida e na volta; sem eles,
    dissolve."""
    (tmp_path / "velha").mkdir()
    velha = pikachu._folha(_folha(tmp_path / "velha", "lb", LOBO8), "lb", extras=("uivar",))
    js = _folha(tmp_path, "lb", {**LOBO8, "uivar": 7, "adormecer": 2})
    d = json.loads(js.read_text())
    d["meta"]["magi"] = {"desenhados": ["lb-uivar"]}
    js.write_text(json.dumps(d))
    nova = pikachu._folha(js, "lb", extras=("uivar",))

    def quadros(f, tag):
        return [f.quadros[i] for i in f.tags[tag].sequencia()]

    for tag in ("lb:deitado>dormindo", "lb:dormindo>deitado"):
        assert any(q.mistura for q in quadros(velha, tag))
        assert len(quadros(nova, tag)) == 2 and not any(q.mistura for q in quadros(nova, tag))
    ida, volta = ([(q.x, q.y) for q in quadros(nova, t)]
                  for t in ("lb:deitado>dormindo", "lb:dormindo>deitado"))
    assert ida == volta[::-1] and ida[0] != ida[1]
    assert len(quadros(velha, "lb:uivar")) == 3 + 2 * pikachu.PONTE_PASSOS
    assert len(quadros(nova, "lb:uivar")) == 7 and not any(q.mistura for q in quadros(nova, "lb:uivar"))
    for f in (velha, nova):  # andando, o uivo continua esperando sentar
        assert "lb:andar>uivar" not in f.tags


def test_folha_sem_giro_ou_sem_avanco_fica_no_passeio_de_antes(tmp_path):
    js = _folha_marcha(tmp_path)
    d = json.loads(js.read_text())
    del d["meta"]["magi"]["avanco"]["lb-parar"]
    js.write_text(json.dumps(d))
    assert pv.ler_marcha(js, "lb") is None
    d["meta"]["magi"]["avanco"] = PESOS
    d["meta"]["frameTags"] = [x for x in d["meta"]["frameTags"] if x["name"] != "lb-virar"]
    js.write_text(json.dumps(d))
    assert pv.ler_marcha(js, "lb") is None


def test_gata_do_rig_no_repo():
    """A folha da gata (andar de 16 quadros do rig): o giro no meio do corpo, as patas no chão e o caminho de
    uma licença, sem dissolve nenhum."""
    g = cp.Gata(Ator(), rng=random.Random(1), geo=SANT)
    pesos = json.loads(cp.GATO_JSON.read_text(encoding="utf-8"))["meta"]["magi"]["avanco"]
    assert g.marcha is not None and len(pesos["gato-andar"]) == 16
    andar = [g.folha.quadros[i].dur for i in g.folha.tags["gato:andar"].sequencia()]
    assert sum(andar) == 720 and sum(pesos["gato-andar"]) == 40  # a mesma velocidade da folha de 8 quadros
    tags = g.folha.tags
    for t in ("partir", "andar", "chegar", "virar", "em-pe"):
        for d in ("", "-d"):
            qs = [g.folha.quadros[i] for i in tags[f"gato:{t}{d}"].sequencia()]
            assert all(q.mistura is None for q in qs)
            for q, a in zip(qs, pv.pixels(qs), strict=True):
                ys, xs = np.nonzero(a[..., 3])
                assert -3 <= ys.max() - q.ref[1] <= 2  # (no ar só a fase em que as patas se cruzam)
                assert abs((xs.min() + xs.max() + 1) / 2 - q.ref[0] - g.marcha.eixo) <= 4
    g._prox = 1e9
    t = _rodar(g, 1.0)[-1][0] + DT
    g.pedir_licenca("teclado")
    r = _rodar(g, t + 9.0, t)
    assert (g.x, g.piso) == SANT.gata_pontos["teclado"]
    assert all(0.8 < d / p < 1.25 for d, p in _casado(r, pesos, "gato", "chegar") if p)


# ---------------------------------------------------------------- a vida da folha (``meta.magi.vida``)

PECAS = [{"canal": "rabo", "caixa": [34, 0, 40, 24], "linhas": 0, "amp": 3},
         {"canal": "orelha", "caixa": [6, 0, 14, 8], "linhas": 1, "amp": 3, "de": 1},
         {"canal": "cabeca", "caixa": [4, 0, 16, 14], "linhas": 0, "amp": 1},
         {"canal": "respiro", "caixa": [4, 0, 34, 14], "linhas": 0, "amp": 1}]


def _com_vida(js, pecas=PECAS, cada="0 0 0,1 0 0,2 0 0,3 0 0"):
    """O bicho de mentira com um rabo (colunas 34 a 39) e as peças da vida em todos os quadros."""
    d = json.loads(js.read_text())
    png = js.with_suffix(".png")
    a = np.asarray(Image.open(png)).copy()
    for f in d["frames"]:
        a[8:12, f["frame"]["x"] + 34:f["frame"]["x"] + 40] = (90, 90, 200, 255)
    Image.fromarray(a).save(png)
    d["meta"].setdefault("magi", {})["vida"] = {"pecas": pecas, "quadros": [cada] * len(d["frames"])}
    js.write_text(json.dumps(d))
    return js


def _lobo_vivo(tmp_path, monkeypatch, vida=True):
    monkeypatch.setenv("MAGI_LOBO_ATRASO_S", "0")
    js = _folha_marcha(tmp_path)
    lb = pw.Lobo(Ator(), None, json_path=_com_vida(js) if vida else js, rng=random.Random(3), geo=SANT)
    lb._prox = 1e9
    if vida:
        lb.vida.rng = random.Random(5)
    return lb


def test_deslocar_anda_px_inteiros_e_nao_abre_costura():
    a = np.arange(1, 61, dtype=np.uint8).reshape(6, 10, 1).repeat(4, 2)
    b = a.copy()
    pv.deslocar(b, (2, 1, 8, 4), True, [0, 2, -1])
    assert (b[1] == a[1]).all() and (b[[0, 4, 5]] == a[[0, 4, 5]]).all()
    assert b[2, 2:8, 0].tolist() == [a[2, 2, 0]] * 3 + a[2, 3:6, 0].tolist()      # o vão repete a beira
    assert b[3, 2:8, 0].tolist() == a[3, 3:8, 0].tolist() + [a[3, 7, 0]]
    assert (b[:, :2] == a[:, :2]).all() and (b[:, 8:] == a[:, 8:]).all()
    assert set(b[..., 0].ravel()) <= set(a[..., 0].ravel())                       # nenhuma cor nova


def test_rabo_solto_nao_leva_a_pata_que_passa_por_baixo():
    a = np.zeros((20, 6, 4), np.uint8)
    a[4:8], a[14:18] = (10, 20, 30, 255), (200, 0, 0, 255)  # o rabo e, embaixo, a pata
    b = a.copy()
    pv.deslocar_solto(b, (0, 0, 6, 20), False, [0, 1, 2, 3, -2, -4])
    assert (b[14:18] == a[14:18]).all()
    assert [int(np.nonzero(b[:12, x, 3])[0][0]) for x in range(6)] == [4, 5, 6, 7, 2, 0]
    assert ((b[..., 3] > 0).sum(0) == 8).all()  # nada some, nada se repete


def test_vida_anda_com_o_passo_e_nao_muda_o_ritmo_nem_o_x(tmp_path, monkeypatch):
    """O rabo, as orelhas e a cabeça mexem andando; o x, o quadro e as patas são os da folha sem a vida."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    sem, com = _lobo_vivo(tmp_path / "a", monkeypatch, False), _lobo_vivo(tmp_path / "b", monkeypatch)
    assert sem.vida is None
    t, ondas, estados = 0.0, {}, set()
    while t < 14.0:
        sem.tick(t, None)
        com.tick(t, None)
        a, b = ((p.x, p.player.tag, p.player.pos_na_tag) for p in (sem, com))
        assert a == b
        if com.player.tag == "lb:andar-d" and t > 2:
            ondas.setdefault(com.player.pos_na_tag, set()).add(com.vida.e.onda)
            img = pv._qimage_np(com._imagem())
            crua = pv._qimage_np(com.quadros.imagem(com.player.indice))
            assert (img[16:] == crua[16:]).all()  # as patas não mudam
            estados.add(img.tobytes())
        t += DT
    assert ondas == {k: {k} for k in range(8)}  # presa ao passo, sempre no mesmo ponto dele
    assert len(estados) >= 8


def test_vida_pisca_de_3_a_6_s_parado_e_andando(tmp_path, monkeypatch):
    lb = _lobo_vivo(tmp_path, monkeypatch)
    t, piscou, antes = 0.0, [], False
    while t < 120.0:
        lb.tick(t, None)
        if not lb._rota:
            alvo = lb.x + (-200 if lb.x > 700 else 200)
            lb._andar([(alvo, lb.piso)], t * 1000, forcado=int(t / 10) % 2 == 0)
        if lb.vida.e.olhos and not antes:
            piscou.append((t, lb.player.tag))
        antes = lb.vida.e.olhos
        t += 0.02
    vaos = [b - a for (a, _), (b, _) in zip(piscou, piscou[1:], strict=False)]
    assert min(vaos) >= 3.0 and max(vaos) <= 6.0 + pv.PISCA_S + 0.05 and len({round(v, 1) for v in vaos}) > 5
    assert any("andar" in tag for _, tag in piscou)


def test_vida_dormindo_respira_e_o_prazo_e_o_do_desenho(tmp_path, monkeypatch):
    lb = _lobo_vivo(tmp_path, monkeypatch)
    t = _rodar(lb, 14.0)[-1][0] + DT
    lb.pose = "dormindo"
    lb.player.tocar("lb:dormindo", t * 1000, loop=True)
    i0, vistos, mudancas = lb.player.indice, set(), 0
    fim = t + 8.0
    while t < fim:
        mudou, prazo = lb.tick(t, None)
        mudancas += mudou
        if lb.player.indice == i0:
            vistos.add(pv._qimage_np(lb._imagem()).tobytes())
        assert prazo > t
        t = min(prazo, t + 0.5) + 1e-4
    assert len(vistos) >= 4 and mudancas < 8 * 30


def test_vida_guarda_poucas_imagens(tmp_path, monkeypatch):
    lb = _lobo_vivo(tmp_path, monkeypatch)
    t, fim = 0.0, 400.0
    while t < fim:
        lb.tick(t, None)
        lb._imagem()
        if int(t) % 40 == 0 and not lb.player.ocupado() and not lb._rota:
            lb._para(("em-pe", "sentado", "deitado", "dormindo")[int(t) // 40 % 4], t * 1000)
        t += 0.1
    assert len(lb.vida._prontas) == pv.VIVAS_MAX


def test_vida_acende_os_olhos_do_lobo_a_noite(tmp_path, monkeypatch):
    """O brilho da noite entra por baixo da vida: o olho aceso mexe com a cabeça; de olhos fechados, nada."""
    lb = _lobo_vivo(tmp_path, monkeypatch)
    _rodar(lb, 14.0)
    a = np.zeros((H, W, 4), np.uint8)
    a[4:22, 6:34] = (220, 220, 220, 255)
    a[9:13, :9] = 0  # (o halo do olho cai no ar: premultiplicado, a cor nunca passa do alfa)
    a[9:13, 9:13] = (60, 40, 40, 255)
    a[10:12, 10:12] = (60, 230, 250, 255)  # BGRA: o olho amarelo
    lb.brilho = 1.0
    aceso, fechado = lb._olhar(a, False), lb._olhar(a, True)
    assert aceso[10, 10, :3].tolist() == list(pw.OLHO_ACESO[::-1]) and lb._chave_viva() == pw.OLHOS_NIVEIS
    assert (aceso[..., :3].max(-1) <= aceso[..., 3]).all() and ((aceso[..., 3] > 0) & (a[..., 3] == 0)).any()
    assert not pw.olhos(fechado[..., [2, 1, 0, 3]]).any()


def test_folha_da_gata_traz_a_vida_em_todos_os_quadros():
    """A do repositório: piscada em todo quadro de lado de olhos abertos; no andar do rig a cabeça e o rabo
    já se mexem no desenho (nenhuma peça por cima, senão dobra); em pé, partindo e parando, a vida os mexe."""
    g = cp.Gata(Ator(), rng=random.Random(1), geo=SANT)
    v = g.vida
    de = {i: n for n, t in g.folha.tags.items() if n.startswith("gato:") for i in t.sequencia()}
    celula = {(g.folha.quadros[i].x, g.folha.quadros[i].y) for i in g.folha.tags["gato:andar"].sequencia()}
    for tag in ("gato:andar", "gato:andar-d", "gato:partir", "gato:chegar", "gato:em-pe"):
        for i in g.folha.tags[tag].sequencia():
            q = g.folha.quadros[i]
            if (q.x, q.y) in celula:
                assert v.pecas[i] == [], de[i]
            else:
                assert {"rabo", "orelha", "cabeca", "passo"} <= {p["canal"] for p in v.pecas[i]}, de[i]
            assert v.olhos[i] not in ("", "fechado", "auto")
    qs = pv.pixels([g.folha.quadros[i] for i in g.folha.tags["gato:andar"].sequencia()])
    ponta = [np.nonzero(a[10:30, 66:, 3])[1].mean() for a in qs]  # o rabo assado varre
    assert max(ponta) - min(ponta) > 5
    olhos = {v.olhos[i] for i in g.folha.tags["gato:andar"].sequencia()}
    assert len(olhos) >= 5  # e a pálpebra segue a cabeça
    for i in g.folha.tags["gato:sentado"].sequencia():
        assert "rabo" in {p["canal"] for p in v.pecas[i]}
    i = g.folha.tags["gato:em-pe"].sequencia()[0]
    a = pv._qimage_np(g.quadros.imagem(i))
    fechada = v.colar_palpebra(a, i)
    assert 30 < (a != fechada).any(-1).sum() < 120
    for onda in range(8):  # o rabo não perde nem ganha px
        b = pv.animar(a, [p for p in v.pecas[i] if p["canal"] == "rabo"], pv.Estado(onda, True))
        assert (b[..., 3] > 0).sum() == (a[..., 3] > 0).sum()
        assert (pv.animar(a, v.pecas[i], pv.Estado(onda, True))[64:] == a[64:]).all()  # as patas


def test_lobo_com_a_folha_de_4_quadros_segue_no_passeio_e_no_piscar_de_antes(tmp_path, monkeypatch):
    """As tags da folha instalada do lobo, sem marcha nem vida."""
    monkeypatch.setenv("MAGI_LOBO_ATRASO_S", "0")
    velha = {"em-pe": 1, "sentado": 1, "deitado": 1, "dormindo": 4, "andar": 4, "uivar": 3}
    js = _folha(tmp_path, "lb", velha, dur=140)
    lb = pw.Lobo(Ator(), None, json_path=js, rng=random.Random(3), geo=SANT)
    assert lb.marcha is None and lb.vida is None
    r = _rodar(lb, 20.0)
    assert {"lb:andar-d", "lb:andar-d>em-pe"} <= set(_ordem(r)) and lb.x == lb._alvo()[0] and not lb.andando
    assert max(abs(b[1] - a[1]) for a, b in zip(r[1:], r[2:], strict=False)) <= lb.VEL * DT + 1e-6
    assert pv.PISCA_CADA_S == (3.0, 7.0) and gm.LARGURAS_SANTUARIO["lobo"]["*"] == (30, 77)


def test_gata_sem_a_vida_na_folha_fica_como_era(tmp_path):
    d = json.loads(cp.GATO_JSON.read_text(encoding="utf-8"))
    del d["meta"]["magi"]["vida"]
    d["meta"]["image"] = str(cp.GATO_JSON.parent / d["meta"]["image"])
    js = tmp_path / "gato.json"
    js.write_text(json.dumps(d))
    g = cp.Gata(Ator(), json_path=js, rng=random.Random(1), geo=SANT)
    _rodar(g, 2.0)
    assert g.vida is None and g._imagem() is g.quadros.imagem(g.player.indice)

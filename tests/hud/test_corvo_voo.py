"""O corvo que voa (``wired/corvo_voo.py`` e ``pets_witcher.Corvo``; condessa-pets, VOO-E-GIROS seção 4), com
uma folha de mentira: a curva, os trechos, o pouso no ponto, a licença, a borda, e a folha velha como era."""
import dataclasses
import itertools
import json
import math
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import corvo_voo as cv
from wired import geometria as gm
from wired import pets_witcher as pw

from . import test_pets_witcher as tw

#: um quarto sem poleiros, com dois andares e a borda dos painéis: o voo entre lugares no chão (os poleiros do
#: santuário: ``test_corvo_poleiros``)
CHAO = dataclasses.replace(gm.SANTUARIO, nome="sem-poleiros", frentes={})
TEMPOS = {"decolar": 0.19, "bater": 0.36, "planar": 0.52, "pousar": 0.2, "tocar": 0.1, "virar": 0.47}
#: tag → (duração, altura do desenho) de cada quadro; no ar ele fica acima do chão, como na folha de verdade
TAGS = {
    "cv-em-pe": [(1000, 0)], "cv-piscar": [(140, 0), (900, 0)],
    "cv-virar": [(90, 0), (90, 0), (110, 0), (90, 0), (90, 0)],
    "cv-decolar": [(110, 0), (80, 0)], "cv-bater": [(60, 20)] * 6, "cv-planar": [(260, 20)] * 2,
    "cv-planar-pisca": [(110, 20), (130, 20), (20, 20), (260, 20)], "cv-pousar": [(100, 5), (100, 0)],
}
#: o que pode vir depois de cada tag (sem o ``-d``): a asa nunca pula
DEPOIS = {"em-pe": {"virar", "decolar"}, "virar": {"decolar", "em-pe"}, "decolar": {"bater"},
          "bater": {"bater", "planar", "planar-pisca", "pousar"},
          "planar": {"bater"}, "planar-pisca": {"bater"},
          "pousar": {"em-pe", "virar"}}


def folha_que_voa(pasta, sem=()):
    frames, tags, i, w = [], [], 0, 12
    for nome, qs in TAGS.items():
        if nome in sem:
            continue
        tags.append({"name": nome, "from": i, "to": i + len(qs) - 1})
        for ms, alto in qs:
            frames.append({"frame": {"x": i * w, "y": 0, "w": w, "h": 14}, "duration": ms,
                           "ref": [4, 14 + alto]})
            i += 1
    a = np.zeros((14, i * w, 4), np.uint8)
    for k in range(i):
        a[1:14, k * w + 1:k * w + 9] = (40, 20 + k, 60, 255)
    Image.fromarray(a).save(pasta / "voa.png")
    j = pasta / "voa.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": "voa.png", "frameTags": tags,
                                                       "magi": {"eixo": 2}}}))
    return j


def corvo(pasta, geo=CHAO, semente=1, **kw):
    ator = tw.Ator(geo)
    ator.escala_atual, ator.escala_inteira = (4 / 3, (0.0, 0.0)), lambda s: 1
    c = pw.Corvo(ator, None, json_path=folha_que_voa(pasta, **kw), rng=random.Random(semente), geo=geo)
    return ator, c


def pousado(c, x, piso):
    c.visivel, c.x, c.piso, c._cerebro = True, x, piso, lambda mono: None
    c.tick(0.0, None)


def voar(c, t=0.0, dt=1 / 30, ate=15.0, meio=None):
    """Roda até pousar; devolve a lista de (t, x, y, tag, pos, piso) de cada tick."""
    out = []
    while t < ate:
        t += dt
        if meio:
            meio(t)
        c.tick(t, None)
        y = c.geo.pisos[c.piso] if c._y is None else c._y
        out.append((t, c.x, y, c.player.tag.split(":")[1], c.player.pos_na_tag, c.piso))
        if c._voo is None and not c._saindo:
            break
        if not c.visivel:
            break
    return out


def confere_tags(rows):
    for a, b in itertools.pairwise([r[3] for r in rows]):
        a, b = a.removesuffix("-d"), b.removesuffix("-d")
        assert a == b or b in DEPOIS[a], (a, b)


def confere_passos(rows, vel):
    for (t0, x0, y0, *_), (t1, x1, y1, *_) in itertools.pairwise(rows):
        assert math.hypot(x1 - x0, y1 - y0) <= vel * (t1 - t0) + 0.5, (t0, x0, y0, x1, y1)


# ---------------------------------------------------------------- a curva


@pytest.mark.parametrize("de,para", [
    ((100, 700), (400, 700)), ((400, 700), (100, 700)), ((100, 700), (130, 700)),
    ((700, 700), (1100, 400)), ((1100, 400), (700, 700)), ((0, 700), (1200, 700))])
def test_voo_acaba_no_ponto_sem_pular_e_bate_antes_de_pousar(de, para):
    v = cv.Voo(de, para, TEMPOS)
    nomes = [n for n, _, _ in v.trechos]
    assert nomes[:2] == ["decolar", "bater"] and nomes[-2:] == ["bater", "pousar"]
    assert all({a, b} != {"planar"} for a, b in itertools.pairwise(nomes))          # plana entre batidas
    assert "planar" not in nomes[:3]                                               # duas batidas antes
    for (_, _, fim), (_, ini, _) in itertools.pairwise(v.trechos):
        assert fim == ini
    assert v.em(0) == v.em(TEMPOS["decolar"]) == de              # agachado e saltando: no lugar
    tocou = v.dura - TEMPOS["pousar"] + TEMPOS["tocar"]
    assert v.em(v.dura) == pytest.approx(para) and v.em(tocou) == pytest.approx(para)
    ts = [i / 100 for i in range(int(v.dura * 100) + 2)]
    ps = [v.em(t) for t in ts]
    assert max(math.dist(a, b) for a, b in itertools.pairwise(ps)) <= 260 / 100
    if para[0] - de[0]:
        assert all((b[0] - a[0]) * v.lado >= -1e-6 for a, b in itertools.pairwise(ps))   # nunca de costas
    assert 39 <= min(de[1], para[1]) - min(p[1] for p in ps) <= 161


def test_voo_plana_na_descida():
    v = cv.Voo((1100, 400), (700, 700), TEMPOS)
    assert "planar" in [n for n, _, _ in v.trechos]


def test_voo_de_quem_ja_esta_no_ar_segue_na_mesma_velocidade():
    v = cv.Voo((300, 600), (800, 700), TEMPOS, v0=(200.0, 30.0))
    assert v.trechos[0][0] == "bater" and v.sai_do_chao == 0
    vx, vy = v.vel(0.02)
    assert vx == pytest.approx(200, abs=12) and vy == pytest.approx(30, abs=12)


def test_voo_que_some_nao_pousa_nem_freia():
    v = cv.Voo((800, 700), (470, 630), TEMPOS, some=True)
    assert "pousar" not in [n for n, _, _ in v.trechos]
    assert v.em(v.dura) == pytest.approx((470, 630))
    assert math.hypot(*v.vel(v.dura - 0.02)) > 150


# ---------------------------------------------------------------- o corvo no palco


@pytest.mark.parametrize("geo", [CHAO, cp.GEO], ids=["santuario", "palco"])
def test_entre_todos_os_lugares_dele(tmp_path, geo):
    pontos = sorted(set(geo.pontos_do_pet("corvo").values()))
    for a, b in itertools.permutations(pontos, 2):
        _, c = corvo(tmp_path, geo)
        pousado(c, *a)
        c._andar([b], 0.0)
        via = len(c._rota) > 1       # troca de andar por trás da borda (lá ele pula, escondido)
        rows = voar(c)
        assert (c.x, c.piso, c._y, c.pose, c.player.tag) == (*b, None, "em-pe", "cv:em-pe")
        assert not c.andando and rows[-1][0] < 6.0
        pulo = next((i for i, (p, q) in enumerate(itertools.pairwise(rows)) if abs(p[2] - q[2]) > 60),
                    None)
        assert (pulo is not None) == via
        for parte in ([rows[:pulo + 1], rows[pulo + 1:]] if via else [rows]):
            confere_tags(parte)
            confere_passos(parte, 290)
        if via:
            assert all(abs(rows[i][1] - geo.bordas["corvo"].x) < 45 for i in (pulo, pulo + 1))


def test_vira_antes_de_ir_para_a_direita_e_desvira_depois(tmp_path):
    _, c = corvo(tmp_path)
    pousado(c, 682.5, "baixo")
    c._andar([(787.5, "baixo")], 0.0)
    tags = [k for k, _ in itertools.groupby(r[3] for r in voar(c))]
    assert tags[0] == "virar-d" and tags[-2:] == ["virar", "em-pe"] and "decolar-d" in tags
    _, c = corvo(tmp_path)
    pousado(c, 787.5, "baixo")
    c._andar([(682.5, "baixo")], 0.0)
    tags = {r[3] for r in voar(c)}
    assert "virar" not in tags and not any(t.endswith("-d") for t in tags)


def test_entra_pela_borda_no_alto_pisca_parado_e_vai_embora_voando(tmp_path):
    ator, c = corvo(tmp_path)
    geo = c.geo
    c.tick(0.0, None)
    assert not c.visivel
    ator.acessorio = "witcher"
    c.tick(0.1, None)
    assert c.visivel and c.andando and c.x < geo.bordas["corvo"].x
    assert c._y == geo.pisos["baixo"] - pw.ENTRA_ALTO
    assert c.camada == "cima" and c.player.tag == "cv:bater-d"
    rows = voar(c, 0.1)
    confere_tags(rows)
    confere_passos(rows, 260)
    assert (c.x, c.piso) == geo.pontos_do_pet("corvo")["casa"]
    fases, t = set(), rows[-1][0]
    while t < 14.0:
        t += 0.05
        c.tick(t, None)
        fases.add(c._fase)
        assert c.player.tag == "cv:em-pe"
    assert {f[0] for f in fases} == {f[1] for f in fases} == {True, False}     # respira e pisca
    ator.acessorio = None
    rows = voar(c, t, ate=30.0)
    assert not c.visivel and not c.andando
    confere_tags(rows[:-1])
    confere_passos(rows[:-1], 260)


def test_medalhao_some_no_meio_do_voo(tmp_path):
    """Indo para a esquerda, desvia e segue; indo para a direita, pousa, decola e vai. Sem corte nos dois."""
    perto, longe = (742.5, "cima"), (1125.0, "cima")
    for a, b, desvia in ((longe, perto, True), (perto, longe, False)):
        ator, c = corvo(tmp_path)
        pousado(c, *a)
        c._andar([b], 0.0)

        def some(t, c=c, b=b):
            if t > 1.2 and not c._saindo:
                c._saindo = True
                c._andar([(c.borda.x, c.piso)], t * 1000)

        rows = voar(c, ate=20.0, meio=some)
        assert not c.visivel
        confere_tags(rows[:-1])
        confere_passos(rows[:-1], 290)
        assert ("pousar" in {r[3].removesuffix("-d") for r in rows}) != desvia


def test_licenca_no_ar_muda_so_o_pouso(tmp_path):
    _, c = corvo(tmp_path)
    pousado(c, 1125.0, "cima")
    c._andar([(742.5, "cima")], 0.0)

    def muda(t):
        if 1.0 < t < 1.1:
            c._andar([(700.0, "cima")], t * 1000)

    rows = voar(c, meio=muda)
    assert (c.x, c.piso) == (700.0, "cima") and c.parada() == (700.0, "cima")
    assert "virar" not in {r[3] for r in rows}
    confere_tags(rows)
    confere_passos(rows, 290)


def test_no_ar_nao_ocupa_lugar_no_chao(tmp_path):
    _, c = corvo(tmp_path)
    pousado(c, 787.5, "baixo")
    assert c.aqui() == (787.5, "baixo") and c.camada == "frente"
    c._andar([(682.5, "baixo")], 0.0)
    c.tick(0.05, None)
    assert c.aqui() == (787.5, "baixo") and c.camada == "frente"         # agachado, ainda no chão
    c.tick(0.4, None)
    assert c.aqui() is None and c.camada == "cima" and c.parada() == (682.5, "baixo")


def test_perto_demais_nao_decola(tmp_path):
    ator, c = corvo(tmp_path)
    x, piso = c.geo.pontos_do_pet("corvo")["casa"]
    ator.acessorio, c.visivel, c._chegou_cb = "witcher", True, True
    c.x, c.piso = x - 20.0, piso
    t = 0.0
    while t < 60.0:
        t += 0.1
        c.tick(t, None)
        assert not c.andando
    assert c.x == x - 20.0


@pytest.mark.parametrize("parada", [0.9, 40.0])
def test_tela_escondida_no_meio_do_voo_continua_de_onde_estava(tmp_path, parada):
    _, c = corvo(tmp_path)
    pousado(c, 1125.0, "cima")
    c._andar([(742.5, "cima")], 0.0)
    t = 0.0
    while t < 1.0:
        t += 1 / 30
        c.tick(t, None)
    x = c.x
    c.tick(t + parada, None)
    assert 0 <= x - c.x < 0.5 * 260
    rows = voar(c, t + parada, ate=60.0)
    confere_tags(rows)
    confere_passos(rows, 290)
    assert c.x == 742.5


def test_rects_cobrem_o_de_antes_e_o_de_agora(tmp_path):
    _, c = corvo(tmp_path)
    pousado(c, 1125.0, "cima")
    c._andar([(742.5, "cima")], 0.0)
    antes = None
    while c._voo is not None:
        c.tick(c._t + 1 / 30, None)
        s, o = c.ator.escala_atual
        agora = cp.rect_base(c.disp(s, o), s, o)
        assert agora in c.rects() and (antes is None or antes in c.rects())
        antes = agora


# ---------------------------------------------------------------- a folha velha


@pytest.mark.parametrize("falta", ["cv-bater", "cv-planar-pisca", "cv-virar"])
def test_folha_com_o_voo_pela_metade_e_sem_andar_fica_desligada(tmp_path, falta):
    with pytest.raises(KeyError):      # (o ``criar`` pega o erro e segue sem o corvo)
        corvo(tmp_path, sem=(falta,))


def test_folha_velha_continua_nos_pulinhos(tmp_path):
    ator = tw.Ator(gm.SANTUARIO)
    c = pw.Corvo(ator, None, json_path=tw._folha(tmp_path, "cv"), rng=random.Random(1), geo=gm.SANTUARIO)
    assert c._tempos is None and c.CHEGADA == "piscar" and not c.parado.pisca and c.passadas.suave
    ator.acessorio = "witcher"
    t, tags = 0.0, set()
    while t < 30.0:
        t += 0.05
        c.tick(t, None)
        tags.add(c.player.tag)
        assert c._voo is None and c._y is None
    assert {"cv:andar-d", "cv:em-pe"} <= tags and c.piso == "baixo" and not c.andando

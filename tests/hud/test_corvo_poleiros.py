"""Os poleiros do corvo no santuário (``wired/corvo_poleiros.py``): as patas na beira da arte, nenhum pouso no
chão, sair da frente dela, a borda, o que ele faz parado, e quem não tem poleiro como era."""
import importlib.util
import itertools
import math
import random
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from wired import condessa_pontos as cp
from wired import corvo_poleiros as po
from wired import geometria as gm
from wired import pets_witcher as pw
from wired import santuario_pontos as sp

from . import test_corvo_voo as tv
from . import test_pets_witcher as tw

GEO = gm.SANTUARIO
POL = {p.nome: p for p in po.POLEIROS["santuario"]}
HUD = Path(po.__file__).resolve().parents[1]


def corvo(pasta, semente=1, **kw):
    return tv.corvo(pasta, GEO, semente, **kw)


def no_poleiro(pasta, nome, semente=1, **kw):
    """Um corvo pousado em ``nome``, sem nada para fazer por 45 s."""
    ator, c = corvo(pasta, semente, **kw)
    ator.acessorio = "witcher"
    ator.posicao, ator.lugar = GEO.pontos["escada-pe"], "escada-pe"      # (ali ela não ocupa nenhum)
    c.tick(0.0, None)
    t = andar_ate_pousar(c, 0.0)
    if c._onde != nome:
        c._andar([c._alvo_em(POL[nome])], t * 1000)
        t = andar_ate_pousar(c, t)
    assert c._onde == nome
    return ator, c, t


def andar_ate_pousar(c, t, meio=None):
    fim = t + 20.0
    while c._voo is not None and t < fim:
        t += 1 / 30
        c.tick(t, None)
        if meio:
            meio(t)
    assert c._voo is None
    return t


def rodar(c, t, s, dt=0.1, ver=None):
    fim = t + s
    while t < fim:
        t += dt if c._voo is None else 1 / 30
        c.tick(t, None)
        if ver:
            ver(t)
    return t


# ---------------------------------------------------------------- a tabela


def test_patas_na_beira_da_arte():
    spec = importlib.util.spec_from_file_location("poleiros_medir", HUD / "tools/corvo_poleiros_medir.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    alfa = np.asarray(Image.open(m.AMBIENTE).convert("RGBA"))[..., 3]
    linhas = m.medir(alfa)
    assert len(linhas) == len(POL) == 15
    for nome, _, lo, hi, atras in linhas:
        assert m.MIN <= lo and hi <= m.MAX and atras == 0, (nome, lo, hi, atras)


def test_nenhum_no_chao_nem_no_braseiro_nem_na_tela_do_terminal_nem_nos_paineis():
    bx, _ = sp.BRASEIRO_XY
    tx, ty, tw_, _ = sp.QUIOSQUE_TELA
    for p in POL.values():
        e, d, h = po.CORPO
        assert p.y <= sp.PISO_BAIXO - 100 and abs(p.y - sp.PISO_CIMA) > 100
        assert p.y < 600 or p.x + d <= bx or p.x - e >= bx + sp.BRASEIRO_TAM[0]
        assert p.y <= ty or p.x + d <= tx or p.x - e >= tx + tw_
        assert sp.BORDA_ESQ + 60 < p.x - e and p.x + d < sp.ESCADA_TRILHOS[0][0] and p.y - h > 380
        for v in sp.VASOS.values():                      # a folha balança 3 px
            fx, _, fw, _ = v["folhas"]
            perto = v["folhas"][1] < p.y and v["folhas"][1] + v["folhas"][3] > p.y - h
            assert not perto or p.x + d + 3 <= fx or p.x - e - 3 >= fx + fw, (p.nome, v)


def test_sobra_poleiro_com_ela_em_qualquer_ponto_e_indo_para_qualquer_outro():
    for a, b in itertools.product(GEO.pontos, repeat=2):
        livres = [p for p in POL.values() if not po.no_ponto(p, GEO, a) and not po.no_ponto(p, GEO, b)]
        assert len(livres) >= 5, (a, b)


def test_o_que_ela_ocupa():
    preso = {n: {p.nome for p in POL.values() if po.no_ponto(p, GEO, n)} for n in GEO.pontos}
    assert "terminal" in preso["terminal"] and "terminal" not in preso["teclado"]
    assert preso["escada-pe"] == set() and preso["casa"] == {"guarda-corpo-1400"}
    assert preso["varanda"] == preso["escada-topo"] == {
        p.nome for p in POL.values() if p.grupo == "corrimao" and p.x > 1100}


def test_tapado_pelo_balao():
    p = POL["terminal"]
    x0, y0, x1, y1 = p.caixa()
    assert po.tapado(p, (x0 - 100, y0 - 50, 110, 70)) and not po.tapado(p, None)
    assert not po.tapado(p, (x0 - 100, y0 - 50, 110, 52)) and not po.tapado(p, (x1, y0, 50, 50))


# ---------------------------------------------------------------- o corvo


def test_entra_direto_num_poleiro_e_vai_embora_pela_borda(tmp_path):
    for semente in range(8):
        ator, c = corvo(tmp_path, semente)
        ator.acessorio = "witcher"
        c.tick(0.0, None)
        assert c.visivel and c.no_ar and c.x < c.borda.x and c.player.tag == "cv:bater-d"
        t = andar_ate_pousar(c, 0.0)
        p = POL[c._onde]
        assert (c.x, c._y) == p.ponto and c.player.tag == "cv:em-pe" and c.piso == "baixo"
        assert c.aqui() is None and c.parada() is None
        s, o = c.ator.escala_atual
        q = c.folha.quadros[c.player.indice]
        assert c.disp(s, o).y() + q.ref[1] == p.y and c.disp(s, o).x() + q.ref[0] == p.x    # as patas, no px
        ator.acessorio = None
        rows = []

        def ver(t, c=c, rows=rows):
            rows.append((t, c.x, c._y, c.player.tag.split(":")[1], 0, c.piso))
        t = rodar(c, t, 12.0, ver=ver)
        assert not c.visivel and c._y is None
        voando = [r for r in rows if r[2] is not None]
        tv.confere_passos(voando, 290)
        assert voando[-1][1] < c.borda.x


def test_entre_todos_os_poleiros(tmp_path):
    longo = 0.0
    for a, b in itertools.permutations(POL, 2):
        _, c, t = no_poleiro(tmp_path, a)
        c._cerebro = lambda mono: None
        c._andar([c._alvo_em(POL[b])], t * 1000)
        via, rows, t0 = len(c._rota) > 1, [], t

        def ver(t, c=c, rows=rows):
            rows.append((t, c.x, c._y, c.player.tag.split(":")[1], c.player.pos_na_tag, c.piso))
        t = andar_ate_pousar(c, t, ver)
        longo = max(longo, t - t0) if not via else longo
        assert (c.x, c._y, c._onde) == (*POL[b].ponto, b) and {r[5] for r in rows} == {"baixo"}
        tv.confere_tags(rows)
        if not via:
            tv.confere_passos(rows, 290)
    assert longo < 6.0


class Ela:
    """Anda entre os pontos, pedindo licença (ou não), e troca de andar pela escada em 6 s."""

    def __init__(self, ator, rng, licenca=True):
        self.a, self.r, self.lic, self.vai, self.t = ator, rng, licenca, None, rng.uniform(20, 60)

    def tick(self, t, dt, c):
        a, g = self.a, GEO
        if t < self.t:
            return
        if self.vai is None:
            self.vai = self.r.choice([p for p in g.pontos if p != a.lugar])
            if self.lic:
                c.pedir_licenca(self.vai)
            a.lugar = None
        (x, piso), (gx, gp) = a.posicao, g.pontos[self.vai]
        if piso != gp:
            de, para = ("escada-pe", "escada-topo") if piso == "baixo" else ("escada-topo", "escada-pe")
            gx = g.pontos[de][0]
            if abs(x - gx) < 3:
                a.posicao, self.t = g.pontos[para], t + 6.0
                return
        elif abs(x - gx) < 3:
            a.posicao, a.lugar, self.vai, self.t = (gx, gp), self.vai, None, t + self.r.uniform(15, 200)
            return
        a.posicao = (x + math.copysign(min(70 * dt, abs(gx - x)), gx - x), piso)


@pytest.mark.parametrize("licenca", [True, False])
def test_tres_horas_sem_chao_sem_tapar_o_rosto_dela_e_trocando(tmp_path, licenca):
    pousos = []
    for semente in range(3):
        ator, c = corvo(tmp_path, semente)
        ator.acessorio = "witcher"
        ela, t, antes, atras = Ela(ator, random.Random(semente), licenca), 0.0, None, 0.0
        while t < 3600.0:
            dt = 1 / 30 if c._voo is not None or ator.lugar is None else 0.25
            t += dt
            ela.tick(t, dt, c)
            c.tick(t, None)
            assert c.visivel and c.piso == "baixo" and c._y is not None
            x, piso = ator.posicao
            assert c.camada == ("cima" if piso == "cima" else "frente")
            if piso == "cima":          # ele na frente dela: do alto da cabeça ao queixo (229 e 150 px QHD)
                pe = GEO.pisos["cima"]
                assert not (abs(c.x - x) < sp.base(35 + 40) and pe - sp.base(229) < c._y - sp.base(37)
                            < pe - sp.base(150)) or not licenca, (t, c._onde, c._rota)
            if c._voo is None:
                p = POL[c._onde]
                assert (c.x, c._y) == p.ponto
                if c._onde != antes:
                    pousos.append((t, c._onde))
                    antes = c._onde
                # parada onde ele está: sai em poucos segundos
                atras = atras + dt if ator.lugar and po.cruza(p, GEO, x, piso, ator.lugar) else 0.0
                assert atras < pw.FOGE_S + 3.5
            else:
                atras = 0.0
    assert {n for _, n in pousos} >= {n for n in POL if POL[n].grupo != "corrimao"}
    assert len({n for _, n in pousos if POL[n].grupo == "corrimao"}) >= 5
    vaos = [b[0] - a[0] for a, b in itertools.pairwise(pousos) if b[0] > a[0]]
    assert 100 <= len(pousos) <= 220 and max(vaos) < pw.TROCA_S[1] + 180


def test_licenca_tira_do_caminho_e_nao_segura_ela(tmp_path):
    ator, c, t = no_poleiro(tmp_path, "terminal")
    c.pedir_licenca("terminal")
    assert c.licenca_livre("terminal")
    c.tick(t + 0.1, None)
    assert c._voo is not None
    andar_ate_pousar(c, t + 0.1)
    assert not po.no_ponto(POL[c._onde], GEO, "terminal")


def test_fica_no_terminal_com_ela_no_teclado(tmp_path):
    ator, c, t = no_poleiro(tmp_path, "terminal")
    c.pedir_licenca("teclado")
    t = rodar(c, t, 3.0)
    ator.posicao, ator.lugar = GEO.pontos["teclado"], "teclado"
    rodar(c, t, 20.0, ver=lambda t: c._voo is None or pytest.fail("saiu"))


def test_ela_passa_na_frente_do_de_baixo_sem_espantar_e_do_de_cima_espanta(tmp_path):
    ator, c, t = no_poleiro(tmp_path, "guarda-corpo-1290")
    ator.lugar, ator.posicao = None, (sp.base(1290), "baixo")
    t = rodar(c, t, 6.0)
    assert c._voo is None and c._onde == "guarda-corpo-1290" and c.camada == "frente"
    ator, c, t = no_poleiro(tmp_path, "corrimao-1450")
    ator.lugar, ator.posicao = None, (sp.base(1800), "cima")
    c._prox = 1e9
    rodar(c, t, 0.2)
    assert c._voo is not None and c._voo.lado < 0


def test_alvo_tomado_no_meio_do_voo_muda_o_pouso(tmp_path):
    ator, c, t = no_poleiro(tmp_path, "corrimao-980")
    c._andar([c._alvo_em(POL["terminal"])], t * 1000)
    t = rodar(c, t, 1.0)
    c.pedir_licenca("terminal")
    t = andar_ate_pousar(c, t)
    t = rodar(c, t, 0.3)
    if c._voo is not None:
        t = andar_ate_pousar(c, t)
    assert not po.no_ponto(POL[c._onde], GEO, "terminal")


def test_sai_de_tras_do_balao(tmp_path):
    cabeca = {"casa": [sp.base(v) for v in (1404, 747, 82, 55)],
              "braseiro": [sp.base(v) for v in (1240, 900, 82, 55)]}      # deitada junto do fogo
    ator, c, t = no_poleiro(tmp_path, "guarda-corpo-1040")
    ator.cabeca_rect = lambda: cabeca[ator.lugar]
    ator.posicao, ator.lugar = GEO.pontos["casa"], "casa"
    t = rodar(c, t, 8.0)
    assert c._onde == "guarda-corpo-1040" and c._voo is None
    ator.posicao, ator.lugar = GEO.pontos["braseiro"], "braseiro"
    t = andar_ate_pousar(c, rodar(c, t, 12.0))
    assert c._onde != "guarda-corpo-1040"
    assert not po.tapado(POL[c._onde], po.balao(GEO, cabeca["braseiro"]))


def test_o_balao_previsto():
    x, y, w, h = po.balao(GEO, tuple(sp.base(v) for v in (1404, 747, 82, 55)))
    assert (w, h) == (sp.base(540), sp.base(150)) and y + h == sp.base(747 - 40)
    for n in ("casa", "teclado", "escada-pe"):      # com ela em pé, o balão passa por cima do terminal
        cx = GEO.pontos[n][0] - sp.base(46)
        assert not po.tapado(POL["terminal"], po.balao(GEO, (cx, sp.base(747), sp.base(82), sp.base(55))))
    assert po.balao(cp.GEO, (0, 0, 1, 1)) is None


def test_o_lobo_nao_desvia_do_x_de_quem_esta_no_alto(tmp_path):
    _, c, _ = no_poleiro(tmp_path, "guarda-corpo-1290")
    lobo = pw.Lobo(c.ator, None, json_path=tw._folha(tmp_path, "lb"), rng=random.Random(1), geo=GEO)
    lobo.vizinho = c
    assert lobo._outros("baixo") == []


# ---------------------------------------------------------------- parado, e quem não tem poleiro


def test_parado_olha_e_arruma_a_pena_e_volta_ao_em_pe(tmp_path, monkeypatch):
    monkeypatch.setitem(tv.TAGS, "cv-olhar", [(1100, 0)])
    monkeypatch.setitem(tv.TAGS, "cv-arrumar", [(110, 0), (300, 0), (130, 0)])
    _, c, t = no_poleiro(tmp_path, "corrimao-980")
    tags = []
    rodar(c, t, 44.0, dt=0.03, ver=lambda t: tags.append(c.player.tag))
    ordem = [k for k, _ in itertools.groupby(tags)]
    if "cv:decolar-d" in ordem:
        ordem = ordem[:ordem.index("cv:decolar-d")]
    feitos = [x for x in ordem if x in ("cv:olhar", "cv:arrumar")]
    assert feitos and all(a == "cv:em-pe" or b == "cv:em-pe" for a, b in itertools.pairwise(ordem))


def test_folha_que_voa_sem_as_tags_novas_fica_so_respirando_e_piscando(tmp_path):
    _, c, t = no_poleiro(tmp_path, "corrimao-980")
    tags = set()
    rodar(c, t, 40.0, ver=lambda t: tags.add(c.player.tag))
    assert tags == {"cv:em-pe"}


def test_folha_velha_e_palco_antigo_sem_poleiros(tmp_path):
    ator = tw.Ator(GEO)
    velho = pw.Corvo(ator, None, json_path=tw._folha(tmp_path, "cv"), rng=random.Random(1), geo=GEO)
    _, palco = tv.corvo(tmp_path, cp.GEO)
    assert not velho._poleiros and not palco._poleiros
    assert corvo(tmp_path)[1]._poleiros.keys() == POL.keys()

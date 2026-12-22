"""A folha ``pcsentada`` de verdade (não a sintética): contrato, encaixe, visita e interrupção (R6)."""
import importlib.util
import json
import random
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

_s = importlib.util.spec_from_file_location("rotinas_pc_base", Path(__file__).with_name("test_rotinas_pc.py"))
base = importlib.util.module_from_spec(_s)
_s.loader.exec_module(base)
ca, rv, mod, SANT = base.ca, base.rv, base.mod, base.SANTUARIO

PASTA = ca.FOLHA_DIR / "pcsentada"
if not (PASTA / "pcsentada-sheet.json").exists():
    pytest.skip("sem a folha pcsentada", allow_module_level=True)
D = json.loads((PASTA / "pcsentada-sheet.json").read_text())
TAGS = {t["name"]: (t["to"] - t["from"] + 1, sum(f["duration"] for f in D["frames"][t["from"]:t["to"] + 1]))
        for t in D["meta"]["frameTags"]}


@pytest.fixture(autouse=True)
def _tags(monkeypatch, tmp_path):
    monkeypatch.setattr(base, "TAGS", TAGS)
    monkeypatch.setenv("MAGI_ACESSORIOS_DIR", str(tmp_path / "fora"))


_memo: dict = {}
JUNTA_MAX = 900  # px da silhueta que podem mudar na passagem de uma tag para outra (a respiração dá ~600)


def _silhueta(a, i):
    k = a.quadros.chaves[i]
    if k not in _memo:
        q, im = a.folha.quadros[i], a.quadros.imagem(i)
        v = np.frombuffer(im.constBits(), np.uint8, im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())
        m = np.zeros((400, 500), bool)
        al = v[:, 3:4 * im.width():4] > 0
        y, x = 320 - q.ref[1], 250 - q.ref[0]
        m[y:y + al.shape[0], x:x + al.shape[1]] = al
        _memo[k] = m
    return _memo[k]


def _sem_salto(c):
    """Nada seco: dentro da tag, sempre o quadro vizinho; de uma tag para outra, a silhueta muda no máximo
    ``JUNTA_MAX`` px (a pressa pode cortar num quadro idêntico ao de um loop, ou sair do meio da
    respiração)."""
    f, pior = c.a.folha, (0,)
    for (_, ta, pa), (_, tb, pb) in zip(c.quadros, c.quadros[1:], strict=False):
        if not tb.startswith(rv.PS) and not ta.startswith(rv.PS):
            continue
        n = len(f.tags[tb].sequencia())
        if ta == tb:
            assert abs(pb - pa) == 1 or pb == 0 or {pa, pb} == {0, n - 1}, (ta, pa, pb)
            continue
        sa, ib = f.tags[ta].sequencia(), f.tags[tb].sequencia()[pb]
        if pa + 1 < len(sa) and c.a.quadros.chaves[sa[pa + 1]] == c.a.quadros.chaves[ib]:
            continue  # era mesmo o quadro seguinte, agora já no loop
        d = int((_silhueta(c.a, sa[pa]) != _silhueta(c.a, ib)).sum())
        pior = max(pior, (d, ta, pa, tb, pb))
    assert pior[0] <= JUNTA_MAX, pior
    return pior


def test_contrato():
    assert set(rv.PC_BASE) <= set(TAGS) <= set(rv.PC_BASE) | set(rv.PC_ACOES)
    assert all(f["duration"] % 40 == 0 for f in D["frames"])
    img = np.asarray(Image.open(PASTA / "pcsentada-sheet.png"))
    assert set(np.unique(img[..., 3])) <= {0, 255}
    # o assento cai no x escolhido pelo Pedro (1585 px QHD)
    assert round(SANT.pontos["teclado"][0] / base_k()) + D["meta"]["magi"]["assento_dx"] == 1585


def base_k():
    from wired import santuario_pontos as sp
    return sp.BASE_K


def test_encaixe_das_tags():
    """Cada transição começa/acaba exatamente no quadro do loop vizinho (pixels e ref), ou no seguinte
    natural dele; o ponto de encaixe do ``entrar``/``sair`` é o da folha oficial."""
    a = ca.CondessaAtor(ca.FOLHA_JSON, relogio=lambda: 0.0, diretor=False, geo=SANT)
    ch = lambda tag, k: a.quadros.chaves[a.folha.tags[tag].sequencia()[k]]  # noqa: E731
    P = rv.PS
    assert ch(P + "levantar", -1) == ch(rv.EM_PE, 0)
    for t in TAGS:
        if t in rv.PC_ACOES:
            assert ch(P + t, -1) == ch(rv.SENTADA, 0), t
    assert ch(P + "sentar", -1) == ch(rv.SENTADA, 0)
    assert ch(P + "entrar", 0) == ch("costas2:virar-costas", 0)
    assert ch(P + "sair", -1) == ch("costas2:desvirar-costas", -1)


def test_visita_inteira():
    c = base.Cena(ca.FOLHA_JSON)
    assert c.a.assento is not None and c.a.assento.desloc == D["meta"]["magi"]["assento_dx"]
    assert c.d.iniciar_rotina("pc")
    assert c.rodar(420, lambda c: c.d.rotina is None and not c.a.ocupado)
    t = c.tags
    ordem = [t.index(rv.PS + x)
             for x in ("entrar", "em-pe", "sentar", "sentada", "teclar", "levantar", "sair")]
    assert ordem == sorted(ordem) and c.a.lugar == "casa"
    _sem_salto(c)
    print("visita", round(c.t), "s", [x for _, x in c.d.log_rotinas if x.startswith("pc:")])


@pytest.mark.parametrize("tag", list(TAGS))
def test_fala_em_cada_quadro_chega_ao_idle_em_3_s(tag):
    c = base.Cena(ca.FOLHA_JSON)
    pior, junta = 0.0, (0,)
    for pos in range(TAGS[tag][0]):
        base._no_quadro(c, tag, pos)
        t0 = c.t
        c.d.estado("speaking")
        c.d.fala(True)
        assert c.rodar(6, lambda c: c.a.player.tag == "idle", dt=0.01), (tag, pos, c.tags)
        pior = max(pior, c.t - t0)
        junta = max(junta, _sem_salto(c))
        c.d.fala(False)
    print("PIOR", tag, round(pior, 2), junta)
    assert pior <= 3.0


def test_interrupcao_na_visita_de_verdade():
    for semente in range(6):
        c = base.Cena(ca.FOLHA_JSON, semente=semente)
        c.d.iniciar_rotina("pc")
        assert c.rodar(60, lambda c: c.a.player.tag == rv.EM_PE)
        c.rodar(random.Random(semente).uniform(0, 40))
        c.d.estado("speaking")
        c.d.fala(True)
        assert c.rodar(3.0, lambda c: c.a.player.tag == "idle", dt=0.01), semente
        c.d.fala(False)
        c.d.estado("sleeping")
        c.d._prox_rotina = c.t + 5
        assert c.rodar(60, lambda c: c.a.lugar == "casa")
        _sem_salto(c)


# ---------------------------------------------------------------- acessórios e recolor


def _quadros(tag):
    img = np.asarray(Image.open(PASTA / "pcsentada-sheet.png"))
    t = next(t for t in D["meta"]["frameTags"] if t["name"] == tag)
    for f in D["frames"][t["from"]:t["to"] + 1]:
        r = f["frame"]
        yield img[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]]


def test_giro_espelhado_usa_a_ancora_e_o_brinco_da_costas2():
    """O ``entrar`` é o ``virar-costas`` espelhado na própria folha: a âncora e a máscara do brinco são as da
    ``costas2``, viradas."""
    a = ca.CondessaAtor(ca.FOLHA_JSON, relogio=lambda: 0.0, diretor=False, geo=SANT)
    anc, t = a.camada_acessorio.ancoras, a.folha.tags
    masc = anc.frente.recortes
    for k in range(1, 7):      # entrar[k + 1] = virar-costas[k] espelhado
        e, o = (anc.do_indice(t[n].sequencia()[j]) for n, j in (("pcsentada:entrar", k + 1),
                                                               ("costas2:virar-costas", k)))
        assert e.espelho and not o.espelho and e.vista == o.vista
        assert (158 - e.cabeca[0], e.cabeca[1]) == o.cabeca
        assert (158 - e.pescoco[0], e.pescoco[1]) == o.pescoco
        m, x, y = o.ofuda
        assert e.ofuda == (m, 158 - x - masc[m][2], y), k


def test_recolor_da_sentada():
    """Nenhum verde nem quase-preto só dela sobra no casaco do Pokémon, e a mão tem a luva sem dedos em todo
    quadro em que aparece; as cores de ``IGUAIS`` não existem em folha nenhuma além desta."""
    from wired import visual_recolor as vr
    luva = {vr._h(h) for h in vr.VISUAIS["pokemon"]["luvas"]}
    cores = {vr._h(h) for h in vr.IGUAIS}
    com = {}
    for tag in ("sentada", "teclar", "espreguicar"):
        com[tag] = []
        for q in _quadros(tag):
            assert vr._iguais(q)[1]
            r = vr.recolorir(q, vr.VISUAIS["pokemon"], "pokemon")
            px = [tuple(c) for c in r[r[..., 3] > 0][:, :3].tolist()]
            assert not set(px) & cores
            assert sum(vr.familia(c) == "verde" for c in set(px)) == 0
            com[tag].append(sum(c in luva for c in px))
    assert min(com["sentada"] + com["teclar"]) >= 40
    assert sum(n == 0 for n in com["espreguicar"]) <= 4        # a mão passando atrás do cabelo
    for f in ca.FOLHA_DIR.rglob("*-sheet.png"):
        if f.parent != PASTA:
            a = np.asarray(Image.open(f).convert("RGBA"))
            assert not vr._iguais(a)[1], f.name

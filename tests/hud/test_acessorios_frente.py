"""Braços na frente: a ``condessa-frente`` (``hud/tools/condessa_frente.py``) e o recorte na camada.

Peças sintéticas (retângulos); nada de arte de jogo.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtGui import QColor, QImage
from wired import acessorio_camada as ac
from wired import acessorio_magia as magia
from wired import condessa_ator as ca
from wired.folhas import espelhar, misturar

ARQ = ca.ANCORA_JSON.with_name("condessa-frente.json")
DADOS = json.loads(ARQ.read_text())


def peca(base, id_="teste", w=12, h=8, pivo=(6, 8), z="frente", ponto="cabeca"):
    """Um acessório sintético: um retângulo cheio por vista."""
    (base / id_).mkdir(parents=True)
    meta = {}
    for v in ("frente", "virada", "costas", "sentada", "deitada"):
        im = QImage(w, h, QImage.Format.Format_ARGB32)
        im.fill(QColor(255, 0, 255))
        im.save(str(base / id_ / f"{v}.png"))
        meta[v] = {"pivo": list(pivo), "z": z}
    (base / id_ / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": ponto, "vistas": meta}))


def ator(base) -> ca.CondessaAtor:
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([base]))


def tocar(a, tag, pos=0):
    assert a.player.tocar(tag, 0.0, pos=pos)


def _ferramenta():
    p = Path(__file__).resolve().parents[2] / "hud" / "tools" / "condessa_frente.py"
    spec = importlib.util.spec_from_file_location("condessa_frente", p)
    mod = sys.modules["condessa_frente"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def frente():
    return _ferramenta()


def _tags(folha):
    a = json.loads(ca.ANCORA_JSON.read_text())
    return [(q or {}).get("tag") for q in (a if folha == "main" else a["temas"][folha])["quadros"]]


def alfa(im: QImage) -> np.ndarray:
    return magia._np(im)[..., 3]


def mascara(an, ponto, forma) -> np.ndarray:
    """O que fica na frente das peças do ``ponto``, em px do canvas, direto do png."""
    m = np.zeros(forma, bool)
    for k, x, y in an.mascaras(ponto):
        ax, ay, w, h = DADOS["mascaras"][k]
        atlas = np.asarray(Image.open(ARQ.with_suffix(".png")).convert("L"))[ay:ay + h, ax:ax + w] > 0
        m[y:y + h, x:x + w] |= atlas[:, ::-1] if an.espelho else atlas
    return m


def test_gravada_bate_com_as_folhas(frente):
    atlas, d = frente.gerar()
    assert d == DADOS, "rode hud/tools/condessa_frente.py"
    assert np.array_equal(atlas, np.asarray(Image.open(ARQ.with_suffix(".png")).convert("L")))


def test_cobertura_por_tag():
    """Quem cruza o peito tem máscara; idle, fala, costas e o braço erguido ao lado não têm."""
    com, sem = set(), set()
    for f, v in DADOS["folhas"].items():
        for t, q in zip(_tags(f), v["quadros"], strict=True):
            (sem if q is None else com).add(t)
    assert {"happy", "alert", "emburrada", "rindo", "bocejo", "pensando", "comer-onigiri", "comer-mastigar",
            "tomar-cha", "cha-segurar", "sentada", "dormindo-sentada"} <= com
    assert not com & {"idle", "idle-virada", "falar", "bocas", "piscada", "acenar", "pulinho", "orgulhosa",
                      "thinking", "listening", "costas", "digitando", "andar"}
    for f, t in (("comer", "comer-onigiri"), ("comer", "comer-mastigar"), ("comer", "tomar-cha"),
                 ("fogueira", "sentada"), ("fogueira", "dormindo-sentada")):
        assert all(q for tag, q in zip(_tags(f), DADOS["folhas"][f]["quadros"], strict=True) if tag == t)


def test_mascara_inteira_sem_fiapo():
    """Cada máscara é de pedaços grandes (braço, mão, onigiri), sem pixel solto."""
    from scipy import ndimage as nd
    atlas = np.asarray(Image.open(ARQ.with_suffix(".png")).convert("L")) > 0
    for x, y, w, h in DADOS["mascaras"]:
        m = atlas[y:y + h, x:x + w]
        lab, n = nd.label(m, np.ones((3, 3)))
        assert n <= 5, "muitos pedaços"
    for f, v in DADOS["folhas"].items():
        for canal in ("quadros", "maos"):
            for k in {q[0] for q in v[canal] if q}:
                x, y, w, h = DADOS["mascaras"][k]
                if w * h > 12000:      # com o vazio embaixo do parapeito e do chão
                    continue
                m = atlas[y:y + h, x:x + w]
                lab, n = nd.label(m, np.ones((3, 3)))
                assert min(nd.sum(m, lab, range(1, n + 1))) > 35, (f, canal, k)


def test_ajuste_sintetico(frente):
    """Polígono 1 px torto: a borda vai para o desenho (braço claro com traço escuro sobre fundo verde)."""
    q = np.zeros((60, 60, 4), np.uint8)
    q[..., 3] = 255
    q[..., :3] = (60, 120, 90)
    q[15:45, 15:45, :3] = 0
    q[16:44, 16:44, :3] = (220, 180, 150)
    m = frente.ajustar(q, [[(14, 16), (44, 16), (45, 43), (15, 43)]])
    certo = np.zeros((60, 60), bool)
    certo[15:45, 15:45] = True
    anel = np.zeros((60, 60), bool)
    anel[14:46, 14:46] = True                # ±1 px: o braço inteiro com o traço, no máximo um anel a mais
    assert m[certo].all() and not m[~anel].any()
    f, dx, dy = frente.casar(np.roll(q, (3, -2), (0, 1)), q, m)
    assert (round(f, 2), dx, dy) == (1.0, -2, 3)


@pytest.mark.parametrize("tag,pos", [("happy", 9), ("emburrada", 10), ("expr2:rindo", 8),
                                     ("comer:comer-mastigar", 4)])
def test_pescoco_furado_e_espelhado(tmp_path, tag, pos):
    peca(tmp_path, w=70, h=60, pivo=(27, 13), ponto="pescoco")
    a = ator(tmp_path)
    tocar(a, tag, pos)
    c = a.camada_acessorio
    i = a.player.indice
    q = a.folha.quadros[i]
    [(im, x, y, _z)] = c.pecas(i, "teste")
    an = c.ancoras.do_indice(i)
    m = mascara(an, "pescoco", (q.h + 80, q.w + 80))
    al = alfa(im)
    sub = m[y:y + al.shape[0], x:x + al.shape[1]]
    assert sub.any() and not al[sub].any() and al.any()
    assert c.pecas(i, "teste")[0][0].cacheKey() == im.cacheKey()      # cache
    # o espelhado: a mesma peça virada no canvas
    e = c.ancoras.ancora(espelhar(q))
    k, mx, _my = an.frente
    assert e.espelho and e.frente == (k, q.w - mx - DADOS["mascaras"][k][2], an.frente[2])
    base = c.desenhos.get("teste").pecas[("pescoco", an.vista)][0]
    img, (px, py) = c._pronta(base, True, e.escala, -an.inclina)
    ex, ey = e.pescoco[0] - px, e.pescoco[1] - py
    img = c._atras_do_braco(img, ex, ey, e, base, -an.inclina)
    for m in e.mascaras("pescoco"):
        if m != e.frente:
            img = c._furar(img, ex, ey, e, m)
    assert np.array_equal(alfa(img), al[:, ::-1])


def test_mistura_desloca(tmp_path):
    a = ator(tmp_path)
    tocar(a, "happy", 9)
    an = a.camada_acessorio.ancoras
    q = a.folha.quadros[a.player.indice]
    outro = a.folha.quadros[a.folha.tags["comer:comer-onigiri"].de]
    mi = misturar(outro, q, 0.75, 40)
    k, x, y = an.ancora(q).frente
    assert an.ancora(mi).frente == (k, x + mi.ref[0] - q.ref[0], y + mi.ref[1] - q.ref[1])


def test_cabeca_atras_e_sem_mascara_iguais_a_antes(tmp_path, monkeypatch):
    """Chapéu (a Pokémon), peça ``atras`` e quadros sem máscara: a mesma imagem, no mesmo lugar."""
    peca(tmp_path, "bone", w=90, h=80, pivo=(45, 20))
    peca(tmp_path, "atras", w=70, h=60, pivo=(27, 13), z="atras", ponto="pescoco")
    peca(tmp_path, "lenco", w=70, h=60, pivo=(27, 13), ponto="pescoco")
    a = ator(tmp_path)
    nova = a.camada_acessorio
    with monkeypatch.context() as mp:
        mp.setattr(ac.Frente, "ao_lado", classmethod(lambda cls, p: None))
        velha = ac.CamadaAcessorio(ac.Ancoras(ca.ANCORA_JSON, a.folha.quadros), nova.desenhos)
    furados = 0
    for i in range(len(a.folha.quadros)):
        an = nova.ancoras.do_indice(i)
        for id_ in ("bone", "atras", "lenco"):
            n, v = nova.pecas(i, id_), velha.pecas(i, id_)
            assert [p[1:] for p in n] == [p[1:] for p in v]
            if id_ != "atras" and an is not None and an.mascaras("cabeca" if id_ == "bone" else "pescoco"):
                furados += 1
                continue
            assert all(x[0] == y[0] for x, y in zip(n, v, strict=True))
    assert furados > 200


def test_magia_pontilha_a_peca_furada(tmp_path):
    """Entrada/saída: o pontilhado parte da peça já furada, então o braço nunca é coberto por ela."""
    peca(tmp_path, w=70, h=60, pivo=(27, 13), ponto="pescoco")
    a = ator(tmp_path)
    tocar(a, "emburrada", 10)
    a.definir_acessorio("teste")
    [(im, x, y, _z)] = a.pecas_visiveis()
    buraco = alfa(im) == 0
    assert buraco.any()
    for nivel in (1, magia.NIVEIS // 2, magia.NIVEIS):
        assert not alfa(magia.pontilhar(im, nivel, None, (x, y)))[buraco].any()
    assert not alfa(magia.branco(im))[buraco].any()


def test_sem_arquivo_ou_folha_trocada(tmp_path):
    assert ac.Frente.ao_lado(tmp_path / "condessa-ancora.json") is None
    (tmp_path / "condessa-frente.json").write_text("{")
    assert ac.Frente.ao_lado(tmp_path / "condessa-ancora.json") is None
    f = ac.Frente(ARQ)
    assert f.quadros("condessa-sheet.json", 3) == [None] * 3 and f.quadros("outra.json", 2) == [None] * 2


def _canal(folha, canal, tag):
    return [q for t, q in zip(_tags(folha), DADOS["folhas"][folha][canal], strict=True) if t == tag]


def test_transicoes_tem_mascara():
    """As transições da fogueira e o parapeito (2026-12-02): joelho, bruços, braço apoiado, punhos."""
    f = DADOS["folhas"]["fogueira"]
    for i in [*range(3, 14), 92, 93, *range(96, 100), 144, 145, 146, 150, 151, 152, 156,
              166, 167, 168, 169, 170, 171]:
        assert f["quadros"][i] is not None, i
    assert all(DADOS["folhas"]["terreno"]["quadros"][:22])


def test_maos_na_frente_do_chapeu(tmp_path):
    """Os punhos erguidos (pulinho, escada, espreguiçar) furam a peça da cabeça; no idle nada a fura."""
    assert sum(q is not None for q in _canal("main", "maos", "pulinho")) == 12
    assert all(_canal("escada", "maos", "descer-escada-ciclo")) and not any(_canal("main", "maos", "idle"))
    peca(tmp_path, w=150, h=90, pivo=(75, 40))
    a = ator(tmp_path)
    tocar(a, "pulinho", 8)
    an = a.camada_acessorio.ancoras.do_indice(a.player.indice)
    [(im, x, y, _z)] = a.camada_acessorio.pecas(a.player.indice, "teste")
    q = a.folha.quadros[a.player.indice]
    m = np.pad(mascara(an, "cabeca", (q.h, q.w)), 200)[y + 200:y + 290, x + 200:x + 350]
    assert an.maos and m.sum() > 300 and np.array_equal(alfa(im) == 0, m)


def test_simbolos_e_ofuda(frente):
    """O "z" e os pontinhos furam as duas peças; o brinco existe em todo quadro de frente/perfil em pé."""
    assert any(_canal("main", "simbolos", "thinking")) and any(_canal("main", "simbolos", "dormindo"))
    assert any(_canal("fogueira", "simbolos", "dormindo-sentada"))
    assert not any(_canal("main", "simbolos", "idle"))
    for f in ("main", "expr2", "comer", "terreno"):
        assert all(DADOS["folhas"][f]["ofuda"]), f
    an = ac.Ancora("frente", (0, 0), (0, 0), "x", frente=(1, 0, 0), ofuda=(2, 0, 0), maos=(3, 0, 0),
                   simbolos=(4, 0, 0))
    assert [m[0] for m in an.mascaras("pescoco")] == [1, 2, 4]
    assert [m[0] for m in an.mascaras("cabeca")] == [3, 4]
    q = np.zeros((120, 80, 4), np.uint8)
    q[30:110, 20:60] = (90, 20, 40, 255)      # o corpo
    q[10:16, 50:56] = 255                     # um "z"
    q[2:6, 10:14] = (20, 20, 20, 255)         # escuro solto não é símbolo
    m = frente.simbolos(q)
    assert m[10:16, 50:56].all() and m.sum() == 36


def test_sono_por_quadro():
    """As pontas de olhos fechados do adormecer e do acordar já são sono; cochilar e idle não."""
    anc = json.loads(ca.ANCORA_JSON.read_text())
    s = ac._sonos(anc["temas"]["fogueira"]["quadros"])
    assert all(s[46:90]) and not any(s[:46]) and all(s[141:153]) and not any(s[153:])
    m = ac._sonos(anc["quadros"])
    assert m[116:165].count(True) == 49 and not any(m[:116]) and not any(m[165:])


# ---------------------------------------------------------------- o corte do braço (2026-12-02)

GOLA = (12, 8, 58, 34)                       # x0, y0, x1, y1 (px da peça)
PONTAS = [(2, 35, 22, 68), (34, 35, 60, 68)]


def cachecol(base, id_="cachecol"):
    """Um cachecol sintético (gola e duas pontas marcadas em ``pontas``) nas vistas de frente e de perfil."""
    (base / id_).mkdir(parents=True)
    a = np.zeros((70, 70, 4), np.uint8)
    for x0, y0, x1, y1 in (GOLA, *PONTAS):
        a[y0:y1 + 1, x0:x1 + 1] = (40, 200, 90, 255)
    meta = {}
    for v in ("frente", "virada"):
        Image.fromarray(a).save(base / id_ / f"{v}.png")
        meta[v] = {"pivo": [27, 13], "pontas": [{"poligono": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}
                                                for x0, y0, x1, y1 in PONTAS]}
    (base / id_ / "acessorio.json").write_text(json.dumps({"id": id_, "ponto": "pescoco", "vistas": meta}))


def defeitos(c, id_, i) -> list[str]:
    """Os defeitos do corte no quadro ``i``: peça sobre o braço, borda sem contorno, pedaço órfão."""
    from scipy import ndimage as nd
    an, q = c.ancoras.do_indice(i), c.ancoras.quadros[i]
    k, mx, my = an.frente
    m = np.zeros((q.h + 200, q.w + 200), bool)
    ac._colar(m, ac._alfa(c.ancoras.frente.mascara(k, an.espelho)) > 0, mx + 100, my + 100)
    des = c.desenhos.get(id_).pecas[("pescoco", an.vista)]
    peca = ac._do_quadro(*des, an)
    inteira, piv = c._pronta(peca, an.espelho, an.escala, an.inclina - ac.INCLINA_ARTE.get(an.vista, 0))
    x, y = an.pescoco[0] - piv[0], an.pescoco[1] - piv[1]
    img = c._atras_do_braco(inteira, x, y, an, peca, an.inclina - ac.INCLINA_ARTE.get(an.vista, 0))
    px = np.zeros((*m.shape, 4), np.uint8)
    h, w = img.height(), img.width()
    px[y + 100:y + 100 + h, x + 100:x + 100 + w] = magia._np(img)
    al, out = px[..., 3] > 0, []
    if (al & m).any():
        out.append("peça sobre o braço")
    borda = al & nd.binary_dilation(m)
    if (px[borda][:, :3] != ac.CONTORNO).any():
        out.append("borda sem contorno")
    era, n = nd.label(ac._alfa(inteira) > 0, np.ones((3, 3)))
    tam = nd.sum(era > 0, era, range(1, n + 1))
    lab, n = nd.label(ac._alfa(img) > 0, np.ones((3, 3)))
    acima = ~np.logical_or.accumulate(m, 0)[y + 100:y + 100 + h, x + 100:x + 100 + w]
    for j in range(1, n + 1):
        p = lab == j
        dono = int(era[p][0])
        no_pescoco = p.sum() >= ac.ACIMA_MIN and (p & acima).sum() >= 0.8 * p.sum()
        if p.sum() < 0.08 * tam[dono - 1] and not no_pescoco:
            out.append(f"pedaço órfão de {int(p.sum())} px")
    return out


def com_braco(c, id_):
    for i in range(len(c.ancoras.quadros)):
        an = c.ancoras.do_indice(i)
        if an is not None and an.frente and ("pescoco", an.vista) in c.desenhos.get(id_).pecas:
            yield i, an


def test_corte_do_braco_em_todos_os_quadros(tmp_path):
    """Nenhum quadro com braço tem peça sobre ele, borda sem contorno ou pedaço solto."""
    cachecol(tmp_path)
    c = ator(tmp_path).camada_acessorio
    ruins = {(i, an.tag): d for i, an in com_braco(c, "cachecol") if (d := defeitos(c, "cachecol", i))}
    assert not ruins


def test_ponta_some_inteira_e_nao_pisca(tmp_path):
    """Cada ponta, no trecho todo: ou nenhum pixel dela, ou ela atrás do braço (nunca uma tira)."""
    cachecol(tmp_path)
    c = ator(tmp_path).camada_acessorio
    peca = c.desenhos.get("cachecol").pecas[("pescoco", "frente")][0]
    trechos: dict[int, set] = {}
    for i, an in com_braco(c, "cachecol"):
        if an.vista != "frente" or an.espelho or an.escala != 1 or an.inclina:
            continue
        [(img, *_r)] = c.pecas(i, "cachecol")
        a = ac._alfa(img) > 0
        vis = tuple(bool(a[y0 + 1:y1 + 1, x0:x1 + 1].any()) for x0, y0, x1, y1 in PONTAS)
        trechos.setdefault(an.trecho, set()).add((an.tag, vis))
    estados = {t: v for s in trechos.values() for t, v in s}
    assert all(len({v for _t, v in s}) == 1 for s in trechos.values())
    assert estados["emburrada"] == (False, False) and estados["alert"] == (False, True)
    assert len(peca.pontas) == 2 and peca.pontas[0].max == ac.PONTA_MAX


def test_morfologia_igual_ao_scipy():
    """O corte é numpy puro (o python do sistema não tem scipy) e bate com o ``scipy.ndimage``, bordas
    inclusive."""
    nd = pytest.importorskip("scipy.ndimage")
    rnd, oito = np.random.default_rng(127), np.ones((3, 3), bool)
    for k in range(120):
        m = rnd.random(rnd.integers(1, 28, 2)) < (0.08, 0.3, 0.6, 0.9, 1.0, 0.0)[k % 6]
        assert np.array_equal(ac._cruz(m), nd.binary_dilation(m))
        for n in (2, 3):
            assert np.array_equal(ac._dilatar(m, 2 * n + 1, 2 * n + 1), nd.binary_dilation(m, oito, n))
        for bloco in ((2, 2), (5, 5), (1, 5)):
            b = np.ones(bloco)
            assert np.array_equal(ac._dilatar(m, *bloco), nd.binary_dilation(m, b))
            assert np.array_equal(ac._erodir(m, *bloco), nd.binary_erosion(m, b))
            assert np.array_equal(ac._dilatar(ac._erodir(m, *bloco), *bloco), nd.binary_opening(m, b))
            assert np.array_equal(ac._erodir(ac._dilatar(m, *bloco), *bloco), nd.binary_closing(m, b))
        (lab, n), (lab2, n2) = ac._rotulos(m), nd.label(m, oito)
        assert n == n2 and np.array_equal(lab, lab2)


def test_pontas_linha_do_tempo():
    """Guarda em 0,2 s, volta em 0,15 s e balança; interrompida, continua de onde está; nova, já nasce no
    lugar."""
    p = ac.Pontas((False, True))
    assert p.valor(0.0) == ((0.0, 0), (1.0, 0)) and not p.ativo(0.0) and p.prazo(0.0) == math.inf
    p.alvo((True, True), 10.0)
    fs = [p.valor(10.0 + k * ac.PONTA_PASSO_S)[0][0] for k in range(len(ac.GUARDA) + 1)]
    assert fs == sorted(fs) and 0 < fs[0] < fs[1] < fs[2] < 1 and fs[-1] == 1.0
    assert p.valor(10.0)[1] == (1.0, 0) and p.ativo(10.1) and 10.1 < p.prazo(10.1) < 10.2
    meio = p.valor(10.05)[0][0]
    p.alvo((False, True), 10.05)                 # o braço saiu no meio do caminho
    assert 0 < p.valor(10.05)[0][0] < meio
    fim = 10.05 + ac.PONTA_PASSO_S * len(ac.SOLTA)
    dxs = [p.valor(fim + k * ac.PONTA_PASSO_S)[0] for k in range(len(ac.BALANCO) + 1)]
    assert dxs == [(0.0, b) for b in (*ac.BALANCO, 0)]
    assert not p.ativo(fim + ac.PONTA_PASSO_S * len(ac.BALANCO) + 0.01)


def test_mover_ponta():
    """A ponta sobe para trás da volta (que não muda), nunca passa do alto dela, e o balanço não abre furo."""
    px = np.zeros((40, 30, 4), np.uint8)
    px[0:10, :] = (1, 2, 3, 255)
    m = np.zeros((40, 30), bool)
    m[10:34, 8:20] = True
    px[m] = (9, 9, 9, 255)
    px[33, 8:20] = (200, 0, 0, 255)
    r = ac.mover_ponta(px, m, 0.5, 0)
    assert np.array_equal(r[:10], px[:10]) and (r[21, 8:20, 2] == 0).all() and not r[22:].any()
    assert (r[21, 8:20, 0] == 200).all() and r[10:22, 8:20, 3].all()
    assert not ac.mover_ponta(px, m, 1.0, 0)[10:].any()
    b = ac.mover_ponta(px, m, 0.0, 2)
    assert b[33, 21, 3] and not b[33, 8, 3] and b[10, 8, 3]
    assert np.array_equal(ac.mover_ponta(px, m, 0.0, 0), px)


def test_pontas_animadas_no_quadro(tmp_path):
    """No ``emburrada`` as duas pontas se guardam: parada, o desenho é o de sempre; no meio, aparece menos
    delas, a peça continua sem passar por cima do braço, e nem o tamanho nem o lugar mudam (o ``rect`` sujo
    não cresce)."""
    cachecol(tmp_path)
    a = ator(tmp_path)
    c = a.camada_acessorio
    t = a.folha.tags
    parado, braco = t["idle"].de, next(i for i, an in com_braco(c, "cachecol") if an.tag == "emburrada")
    assert c.pontas(parado, "cachecol") == ("frente", (False, False))
    assert c.pontas(braco, "cachecol") == ("frente", (True, True))
    assert c.pontas(braco, None) is None and c.pontas(braco, "nao-existe") is None
    for i, alvo in ((parado, 0.0), (braco, 1.0)):
        [(de_sempre, x, y, z)] = c.pecas(i, "cachecol")
        [(igual, *_r)] = c.pecas(i, "cachecol", None, ((alvo, 0), (alvo, 0)))
        assert igual.cacheKey() == de_sempre.cacheKey()
        [(meio, *r)] = c.pecas(i, "cachecol", None, ((0.5, 0), (0.5, 0)))
        assert meio.size() == de_sempre.size() and tuple(r) == (x, y, z)
        assert meio.cacheKey() == c.pecas(i, "cachecol", None, ((0.5, 0), (0.5, 0)))[0][0].cacheKey()
        n0, n1 = (int((ac._alfa(im) > 0).sum()) for im in (de_sempre, meio))
        assert n1 < n0 if alvo == 0 else n1 >= n0
    k, mx, my = c.ancoras.do_indice(braco).frente
    m = np.zeros((meio.height(), meio.width()), bool)
    ac._colar(m, ac._alfa(c.ancoras.frente.mascara(k, False)) > 0, mx - x, my - y)
    assert not ((ac._alfa(meio) > 0) & m).any()


def test_peca_sem_pontas_nao_anima(tmp_path):
    """As peças de hoje (sem ``pontas`` no json) saem iguais, com ou sem o relógio das pontas."""
    cachecol(tmp_path)
    j = tmp_path / "cachecol" / "acessorio.json"
    d = json.loads(j.read_text())
    for v in d["vistas"].values():
        v.pop("pontas")
    j.write_text(json.dumps(d))
    c = ator(tmp_path).camada_acessorio
    for i, _an in list(com_braco(c, "cachecol"))[::40]:
        assert c.pontas(i, "cachecol") is None
        [(com, *_r)], [(sem, *_s)] = c.pecas(i, "cachecol", None, ((0.5, 0),)), c.pecas(i, "cachecol")
        assert com.cacheKey() == sem.cacheKey()


@pytest.mark.skipif(not hasattr(ca.CondessaAtor, "_pontas_tick"), reason="o ator ainda não anima as pontas")
def test_ator_guarda_e_solta_as_pontas(tmp_path):
    """No ator: o gesto não muda de duração, a ponta passa pelo meio do caminho, e ele acorda a tempo dela."""
    cachecol(tmp_path)
    a = ator(tmp_path)
    a.definir_acessorio("cachecol")
    b = ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, desenhos=ac.Desenhos([tmp_path]))
    visto, mono = [], 0.0
    tocar(a, "idle")
    tocar(b, "idle")
    while mono < 4.0:
        if tag := {0.4: "emburrada", 2.6: "idle"}.get(mono):
            tocar(a, tag)
            tocar(b, tag)
        _m, prazo = a.tick(mono)
        b.tick(mono)
        assert a.player.indice == b.player.indice
        pt = a._pontas and a._pontas[2]
        if pt and pt.ativo(mono):
            assert prazo <= mono + ac.PONTA_PASSO_S
        visto.append(a._pontas and pt.valor(mono)[0])
        mono = round(mono + 0.02, 6)
    fs = [v[0] for v in visto if v]
    assert visto[0] == (0.0, 0) and 1.0 in fs and any(0 < f < 1 for f in fs[:fs.index(1.0)])
    assert any(v and v[1] for v in visto) and visto[-1] == (0.0, 0)


def test_cortar_sintetico():
    """Contorno e sombra em volta do braço; a tira de baixo some, o nó solto quase todo coberto some."""
    px = np.zeros((60, 60, 4), np.uint8)
    px[5:50, 5:40] = (90, 200, 40, 255)
    px[5:15, 48:56] = (90, 200, 40, 255)
    braco = np.zeros((60, 60), bool)
    braco[40:47, :45] = True
    braco[5:12, 48:] = True
    r = ac.cortar(px, braco, np.zeros_like(braco))
    assert not r[40:].any() and not r[:, 45:].any()
    assert (r[39, 5:40, :3] == ac.CONTORNO[::-1]).all() and (r[38, 5:40, 1] == int(200 * ac.SOMBRA)).all()
    assert np.array_equal(r[5:38, 5:40], px[5:38, 5:40])


def test_folha_com_mascara_propria(tmp_path, frente, monkeypatch):
    """``<folha>-frente.png``: a máscara vem dela, recortada como a folha (o comer novo)."""
    monkeypatch.setattr(frente, "PASTA", tmp_path)
    a = np.zeros((10, 20, 4), np.uint8)
    Image.fromarray(a).save(tmp_path / "x.png")
    quadros = [{"frame": {"x": x, "y": 0, "w": 10, "h": 10}} for x in (0, 10)]
    (tmp_path / "x.json").write_text(json.dumps({"frames": quadros, "meta": {"image": "x.png"}}))
    assert frente.mascara_da_folha("x.json") is None
    a[2:5, 12:16] = 255
    a[7, 11] = (255, 255, 0, 255)            # o amarelo é símbolo
    Image.fromarray(a).save(tmp_path / "x-frente.png")
    m = frente.mascara_da_folha("x.json")
    assert not m[0][0].any() and m[1][0][2:5, 2:6].all() and m[1][0].sum() == 12
    assert not m[0][1].any() and m[1][1][7, 1] and m[1][1].sum() == 1

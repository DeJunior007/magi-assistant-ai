"""O cabelo solto da Condessa (``wired/cabelo_solto.py``): as folhas irmãs, as emendas e o ator."""

from __future__ import annotations

import json
import shutil
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from wired import cabelo_solto as cs  # noqa: E402
from wired import condessa_ator as ca  # noqa: E402
from wired import visual_recolor as vr  # noqa: E402
from wired.folhas import QuadroM, _np_qimage, _qimage_np, espelhar  # noqa: E402

FOLHAS = [ca.FOLHA_JSON, *(ca.FOLHA_DIR / t / f"{t}-sheet.json" for t in ca.TEMAS)]
SALTO_MAX = 2          # px do sprite, nas emendas


@pytest.fixture(scope="module", autouse=True)
def app():
    return QGuiApplication.instance() or QGuiApplication([])


@lru_cache(1)
def montagem():
    return ca._carregar(str(ca.FOLHA_JSON))


@pytest.fixture(scope="module")
def sem_cabelo(tmp_path_factory):
    """A mesma montagem numa cópia das folhas sem as irmãs."""
    d = tmp_path_factory.mktemp("folhas") / "condessa"
    shutil.copytree(ca.FOLHA_DIR, d, ignore=shutil.ignore_patterns(f"*{cs.SUFIXO}.*"))
    return ca.Montagem(str(d / ca.FOLHA_JSON.name), ca.TEMAS)


def quadros(tag):
    m = montagem()
    return [m.folha.quadros[i] for i in m.folha.tags[tag].sequencia()]


@lru_cache(None)
def _folha(img):
    return _qimage_np(QImage(img))


def base(q):
    """O quadro de origem (BGRA), sem o cabelo solto."""
    a = _folha(q.img)[q.y:q.y + q.h, q.x:q.x + q.w]
    return a[:, ::-1] if q.espelho else a


@lru_cache(None)
def _cabelo(img, x, y, w, h, esp):
    """Os pixels com cor de cabelo (só pela cor: a máscara inteira custa ~80 ms por quadro)."""
    a = base(QuadroM(x, y, w, h, 1, img=img, espelho=esp))
    cores, inv = np.unique(np.ascontiguousarray(a).view(np.uint32)[..., 0], return_inverse=True)
    rgb = cores.view(np.uint8).reshape(-1, 4)[:, [2, 1, 0]]
    ok = np.array([vr.familia(tuple(int(v) for v in c)) == "cabelo" for c in rgb]) & (cores >> 24 > 0)
    return ok[inv.reshape(a.shape[:2])]


@lru_cache(None)
def _campo(w, h, esp, n):
    """(dx, dy) de cada pixel no passo ``n``, no canvas do quadro."""
    d = np.zeros((h, w, 2), np.int8)
    if n >= 0:
        cx, cy, cw, ch = montagem().quadros.mapas.caixa(n, w)
        d[cy:cy + ch, cx:cx + cw] = cs._DESL[montagem().quadros.mapas.mapa(n)]
        if esp:
            d = d[:, ::-1] * np.int8([-1, 1])
    return d


def salto(a, na, b, nb):
    """O quanto o deslocamento do cabelo muda do passo ``na`` de ``a`` para o ``nb`` de ``b``: px do sprite, o
    percentil 95 do cabelo que existe nos dois, na posição dela no palco."""
    if na == nb and a == b:
        return 0.0
    ox, oy = a.ref[0] - b.ref[0], a.ref[1] - b.ref[1]      # pixel (x, y) de b = (x + ox, y + oy) de a
    x0, y0 = max(0, -ox), max(0, -oy)
    x1, y1 = min(b.w, a.w - ox), min(b.h, a.h - oy)
    fb, fa = np.s_[y0:y1, x0:x1], np.s_[y0 + oy:y1 + oy, x0 + ox:x1 + ox]
    ha, hb = (_cabelo(q.img, q.x, q.y, q.w, q.h, q.espelho) for q in (a, b))
    m = ha[fa] & hb[fb]
    if not m.any():
        return 0.0
    d = _campo(a.w, a.h, a.espelho, na)[fa][m].astype(int) - _campo(b.w, b.h, b.espelho, nb)[fb][m]
    return float(np.percentile(np.abs(d).max(1), 95))


def _n(q, k):
    return q.cabelo[k] if q.cabelo else -1


def emendas():
    """(nome, quadro e passo que saem, quadro e passo que entram) de toda troca de tag das regras."""
    m = montagem()
    for nome, r in m.regras.items():
        t = quadros(nome)
        for o, d in r.de.items():
            lo, ld = quadros(o), quadros(d)
            e, s = r.quadro_entrada % len(lo), r.quadro_saida % len(ld)
            yield f"{o} -> {nome}", lo[e - 1], -1, t[0], 0
            yield f"{nome} -> {d}", t[-1], -1, ld[s], 0


def test_toda_folha_tem_a_irma_e_toda_tag_com_cabelo_se_mexe():
    for p in FOLHAS:
        d, o = json.loads(cs.ao_lado(p).read_text()), json.loads(p.read_text())
        tags = {t["name"]: t["to"] - t["from"] + 1 for t in o["meta"]["frameTags"]}
        falta = set(tags) - set(d["tags"])
        assert falta <= ({"dormindo-sentada"} if p.parent.name == "fogueira" else set())
        for nome, n in tags.items():
            if nome in falta:
                continue
            assert len(d["tags"][nome]) == n
            distintos = {m for q in d["tags"][nome] for m in q}
            assert len(distintos) > (0 if nome == "bocas" else 2), nome


def test_indices_duracoes_e_regras_iguais_sem_a_folha_irma(sem_cabelo):
    a, b = montagem(), sem_cabelo
    assert [(q.x, q.y, q.w, q.h, q.dur, q.ref, q.espelho) for q in a.folha.quadros] == \
        [(q.x, q.y, q.w, q.h, q.dur, q.ref, q.espelho) for q in b.folha.quadros]
    assert a.folha.tags == b.folha.tags
    assert a.regras == b.regras and a.pesos == b.pesos and a.equivalentes == b.equivalentes
    assert not any(q.cabelo for q in b.folha.quadros) and len(b.quadros.mapas) == 0


def test_o_mapa_so_muda_o_cabelo_de_lugar():
    """Nenhuma cor nova, pele e olho no lugar, e nenhum pedaço grande do corpo muda."""
    m = montagem()
    for tag in ("idle", "fogueira:sentada", "costas2:digitando", "andar", "comer2:comer-onigiri",
                "pcsentada:teclar", "escada:subir1", "expr2:brava", "terreno:petala",
                "fogueira:dormindo-deitada"):
        for q in quadros(tag)[::5]:
            if not q.cabelo:
                continue
            a = base(q)
            rgb = a[..., [2, 1, 0, 3]]
            cores = {tuple(c) for c in a.reshape(-1, 4)} | {(0, 0, 0, 0)}
            fixo = vr.mascaras(rgb)["olho"]
            for n in {q.cabelo[0], q.cabelo[-1]}:
                o = m.quadros.mapas.aplicar(a, n, q.espelho)
                assert {tuple(c) for c in o.reshape(-1, 4)} <= cores
                assert (o[fixo] == a[fixo]).all()


def test_parada_a_ponta_nao_chega_no_vizinho():
    """Nas poses paradas o cabelo passa no máximo 4 px do desenho: metade da folga até a gata."""
    m = montagem()
    for tag in ("idle", "costas2:costas", "costas2:digitando", "fogueira:sentada", "terreno:parapeito",
                "fogueira:dormindo-deitada"):
        for q in quadros(tag):
            c = np.nonzero(base(q)[..., 3].any(0))[0]
            for n in set(q.cabelo):
                o = np.nonzero(m.quadros.mapas.aplicar(base(q), n, q.espelho)[..., 3].any(0))[0]
                assert c[0] - o[0] <= 4 and o[-1] - c[-1] <= 4, (tag, n)


def test_o_laco_fecha():
    m = montagem()
    for nome in m.loops:
        qs = quadros(nome)
        if qs[0].cabelo:
            assert salto(qs[-1], _n(qs[-1], -1), qs[0], _n(qs[0], 0)) <= SALTO_MAX, nome


def test_emendas_sem_salto():
    ruins = {n: s for n, a, i, b, j in emendas() if a.mistura is None and b.mistura is None
             and a.cabelo and b.cabelo and (s := salto(a, _n(a, i), b, _n(b, j))) > SALTO_MAX}
    # o espelho do andar vira a cabeça de lado no meio da tag, nunca na emenda
    assert not ruins


def test_dentro_da_tag_tambem_nao_salta():
    ruins = {}
    for nome in [*montagem().regras, *montagem().loops]:
        if nome.startswith("escada:") and not nome.endswith("1"):
            continue                    # as outras voltas repetem os mesmos quadros
        qs = quadros(nome)
        for i, (a, b) in enumerate(zip(qs, qs[1:], strict=False)):
            if a.cabelo and b.cabelo and a.espelho == b.espelho and \
                    (s := salto(a, a.cabelo[-1], b, b.cabelo[0])) > 3:
                ruins[nome, i] = s
    assert not ruins


def test_o_dissolve_parte_do_cabelo_como_ficou():
    m, n = montagem(), 0
    for nome in m.folha.tags:
        qs = quadros(nome)
        for a, b in zip(qs, qs[1:], strict=False):
            if a.mistura is None and a.cabelo and b.mistura is not None and b.mistura[0] == a:
                assert b.mistura[0].cabelo == a.cabelo[-1:]
                n += 1
            if a.mistura is not None and b.mistura is None and b.cabelo and a.mistura[1] == b:
                assert a.mistura[1].cabelo[0] == b.cabelo[0]
                n += 1
    assert n > 10


def test_o_quadro_espelhado_usa_a_variante_espelhada():
    m = montagem()
    q = next(q for q in quadros("andar") if max(q.cabelo) >= 0)
    n = max(q.cabelo)
    e = espelhar(q)
    assert e.cabelo == q.cabelo
    a = m.quadros.mapas.aplicar(base(q), n, False)
    assert (m.quadros.mapas.aplicar(base(e), n, True) == a[:, ::-1]).all()
    im = m.quadros.mapas.aplicar_imagem(_np_qimage(base(e)), n, True)
    assert (_qimage_np(im) == a[:, ::-1]).all()


class Relogio:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def ator(**kw):
    r = Relogio()
    return ca.CondessaAtor(diretor=False, relogio=r, **kw), r


def test_o_ator_troca_o_passo_e_pede_repintura():
    a, r = ator()
    a.tick(r.t)
    vistos, prazos = set(), []
    while r.t < 103.0:
        i, n = a.player.indice, a._cabelo_passo()[0]
        mudou, prazo = a.tick(r.t)
        if (a.player.indice, a._cabelo_passo()[0]) != (i, n):
            assert mudou
        vistos.add(a._cabelo_passo()[0])
        prazos.append(prazo - r.t)
        assert prazo > r.t
        r.t = max(prazo, r.t + 0.001)
    assert len(vistos) > 15
    q = a.folha.quadros[a.player.indice]
    assert a.imagem_atual().size() == a.quadros.imagem(a.player.indice).size() and q.cabelo


def test_o_recolor_vale_na_variante():
    """A variante com roupa é a roupa do quadro com os mesmos pixels fora do lugar, feita uma vez."""
    a, r = ator()
    feitos = []

    def fn(im):
        feitos.append(1)
        out = im.copy()
        v = np.frombuffer(out.bits(), np.uint8).reshape(out.height(), -1, 4)
        v[..., :3] = v[..., [1, 2, 0]]
        return out

    a.definir_visual(fn)
    for _ in range(12):
        r.t += 0.08
        a.tick(r.t)
        nu = a.quadros.mapas.aplicar_imagem(a.quadros.imagem(a.player.indice), a._cabelo_passo()[0])
        assert (_qimage_np(a.imagem_atual()) == _qimage_np(nu)[..., [1, 2, 0, 3]]).all()
    assert len(feitos) <= 6


def test_sem_a_folha_irma_o_ator_fica_como_era(sem_cabelo, monkeypatch):
    monkeypatch.setattr(ca, "_carregar", lambda *_a: sem_cabelo)
    a, r = ator(bocas_json=None)
    a.tick(r.t)
    assert a._cabelo_passo() == (-1, float("inf"))
    assert a.imagem_atual() is a.quadros.imagem(a.player.indice)


def test_a_boca_e_a_peca_ficam_no_lugar():
    """A fala e o chapéu seguem o índice do quadro: não mudam com o passo do cabelo."""
    a, r = ator()
    a.definir_acessorio("witcher")
    a.tick(r.t)
    a.aplicar([("boca", 3)])
    vistos = {}
    for _ in range(30):
        r.t += 0.04
        a.tick(r.t)
        b = a.boca_visivel()
        k = a.player.indice
        lugar = (None if b is None else b[1:], [(x, y) for _im, x, y, _z in a.pecas_visiveis()])
        assert vistos.setdefault(k, lugar) == lugar
        im = QImage(400, 400, QImage.Format.Format_ARGB32_Premultiplied)
        p = QPainter(im)
        a.paint(p, r.t)
        p.end()


def test_os_mapas_sao_leves():
    m = montagem().quadros.mapas
    assert m.bytes_comprimidos() < 3_000_000
    assert sum(f.stat().st_size for p in FOLHAS for f in p.parent.glob(f"*{cs.SUFIXO}.*")) < 2_000_000


def test_folha_irma_que_nao_casa_e_ignorada(tmp_path):
    p = tmp_path / "x-sheet.json"
    cs.ao_lado(p).write_text('{"versao": 1, "imagem": "x.png", "mapas": [], "tags": {"a": [[0]]}}')
    m = cs.Mapas()
    assert m.carregar(p, {"a": 1}) == {} and len(m) == 0

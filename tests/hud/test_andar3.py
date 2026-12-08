"""O andar da IA no HUD (``images/condessa/andar3/``, 2026-12-08; o g8, os quadros do vídeo, no lugar do
g7): a folha, a emenda com o comecar/parar da folha oficial (o dissolve só com os pixels dos dois quadros), o
avanço do ``meta.magi.avanco`` e a ida no santuário (o pé preso: o corpo anda o avanço da folha a cada quadro
do andar e chega exato)."""
from __future__ import annotations

import json

import numpy as np
import pytest
from PIL import Image
from wired import condessa_ator as ca
from wired import geometria as geo_mod
from wired.folhas import QuadroM, espelhar, misturar

PASTA = ca.FOLHA_DIR / "andar3"
SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920


@pytest.fixture(scope="module")
def folha() -> dict:
    return json.loads((PASTA / "andar3-sheet.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def mt() -> ca.Montagem:
    return ca._carregar(str(ca.FOLHA_JSON))


def test_folha_18_quadros_a_15_fps_sem_alfa_parcial(folha):
    assert [t["name"] for t in folha["meta"]["frameTags"]] == ["andar"]
    fr = folha["frames"]
    assert len(fr) == 18 and {f["duration"] for f in fr} == {67}
    assert folha["meta"]["magi"]["origem"]["perfil"] == "g8"
    assert {tuple(f["ref"]) for f in fr} == {(79, 256)}
    px = np.asarray(Image.open(PASTA / folha["meta"]["image"]).convert("RGBA"))
    assert set(np.unique(px[..., 3])) <= {0, 255}
    for f in fr:
        r = f["frame"]
        q = px[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"], 3] > 0
        ys = np.flatnonzero(q.any(axis=1))
        assert (r["w"], r["h"]) == (158, 260) and 252 <= ys[-1] <= 257   # a sola perto da linha do ref


def test_o_andar_e_o_da_folha_nova_com_o_avanco_dela(mt, folha):
    f = mt.folha
    av = folha["meta"]["magi"]["avanco"]
    # (g8) o pé de apoio medido no vídeo, ~7,5 px por quadro: 8 e 7 alternados, 135 px por volta
    assert av["andar"] == [8, 7] * 9 and sum(av["andar"]) == 135
    a = [f.quadros[i] for i in f.tags["andar"].sequencia()]
    assert all(q.img.endswith("andar3-sheet.png") and not q.espelho for q in a)
    for t in ("comecar", "andar", "parar"):
        assert len(f.tags[t].sequencia()) == len(av[t])
        assert [round(p * ca.PASSO_ANDAR, 6) for p in mt.pesos[t]] == av[t]
        assert mt.pesos[t + "~"] and sum(mt.pesos[t + "~"]) == pytest.approx(sum(mt.pesos[t]))


def test_emenda_pelo_dissolve_sem_o_passo_antigo(mt):
    f = mt.folha
    c = [f.quadros[i] for i in f.tags["comecar"].sequencia()]
    a = [f.quadros[i] for i in f.tags["andar"].sequencia()]
    pa = [f.quadros[i] for i in f.tags["parar"].sequencia()]
    giro = [q for q in c if q.mistura is None]
    pontes = [q for q in c if q.mistura is not None]
    assert len(giro) == 6 and len(pontes) == 3 and c[:6] == giro           # o 389 (o passo antigo) saiu
    assert all(q.mistura[0] == giro[-1] and q.mistura[1] == a[0] for q in pontes)
    assert [q.mistura[2] for q in pontes] == sorted(q.mistura[2] for q in pontes)
    assert all(q.mistura is not None and q.mistura[0] == a[0] for q in pa[:3])
    assert pa[3:] and all(q.mistura is None and not q.img.endswith("andar3-sheet.png") for q in pa[3:])
    # o andar antigo não aparece mais em tag nenhuma do andar
    for t in ("comecar", "parar", "comecar~", "andar~", "parar~"):
        for i in f.tags[t].sequencia():
            q = f.quadros[i]
            assert not (q.img and not q.img.endswith("andar3-sheet.png") and 390 <= _indice_oficial(q) <= 397)


def _indice_oficial(q: QuadroM) -> int:
    d = json.loads(ca.FOLHA_JSON.read_text(encoding="utf-8"))
    for i, fr in enumerate(d["frames"]):
        r = fr["frame"]
        if (r["x"], r["y"], r["w"], r["h"]) == (q.x, q.y, q.w, q.h):
            return i
    return -1


def test_parar_espelhado_volta_no_quadro_de_olhos_fechados(mt):
    f = mt.folha
    pa = [f.quadros[i] for i in f.tags["parar"].sequencia()]
    pe = [f.quadros[i] for i in f.tags["parar~"].sequencia()]
    fecha = len(pa) - 2                       # o 405 da folha oficial: de frente, olhos fechados
    assert pa[fecha] == f.quadros[405]          # (o recorte é o mesmo do 384: idênticos dividem o recorte)
    assert pe[fecha] == espelhar(pa[fecha]) and pe[fecha + 1:] == pa[fecha:]
    assert all(q.espelho for q in pe[3:fecha + 1])
    # o dissolve espelhado é o dissolve dos dois espelhados (não uma mistura com a bandeira trocada)
    assert all(q.mistura is not None and q.mistura[0].espelho and q.mistura[1].espelho for q in pe[:3])


def test_espelhar_um_dissolve_espelha_os_pixels(mt):
    a = mt.folha.quadros[mt.folha.tags["comecar"].sequencia()[5]]
    b = mt.folha.quadros[mt.folha.tags["andar"].sequencia()[0]]
    m = misturar(a, b, 0.5, 67)
    e = espelhar(m)
    assert e.mistura[0] == espelhar(a) and e.mistura[1] == espelhar(b)
    assert e.ref == (e.w - m.ref[0], m.ref[1])


def test_ida_anda_o_avanco_por_quadro_e_chega_exato():
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = QHD, (0.0, 0.0)
    a._x, a._piso = SANT.pontos["parapeito"]
    k = a.escala_inteira(QHD)
    alvo = next(p for p, (x, piso) in SANT.pontos.items()
                if piso == a._piso and abs(a._disp_x(x) - a._disp_x(a._x)) > 400)
    assert a.ir(alvo)
    mono, passos, ant = 0.0, {}, None
    while mono < 30 and a.andando:
        a.tick(mono)
        q = (a.player.tag, a.player.indice)
        if q != ant:
            passos.setdefault(a.player.tag, []).append(a._disp_x(a._x))
            ant = q
        mono += 1 / 120
    assert not a.andando and a._disp_x(a._x) == a._disp_x(SANT.pontos[alvo][0])
    andar = next(t for t in ("andar", "andar~") if t in passos)
    d = np.abs(np.diff(passos[andar]))
    assert len(d) >= 17 and np.median(d) == pytest.approx(7.5 * k, abs=1)   # o pé preso: ~7,5 px do sprite


def test_o_olho_da_rebecca_e_o_do_witcher_nos_18_quadros(folha):
    """O olho da IA vai para as cores do olho oficial (Pedro, 2026-12-08: "corrigir o olho antes"): o disco do
    olho D da Rebecca e o olho do Witcher em todo quadro do andar, sem piscar."""
    from wired import visual_recolor as vr

    def zona(o: np.ndarray, v: dict, *nomes: str) -> int:
        m = np.zeros(o.shape[:2], bool)
        for n in nomes:
            for c in set(v[n]) - {"ffc09c"}:
                m |= (o[..., :3] == vr._h(c)).all(-1) & (o[..., 3] > 0)
        return int(m.sum())

    px = np.asarray(Image.open(PASTA / folha["meta"]["image"]).convert("RGBA"))
    for i, f in enumerate(folha["frames"]):
        r = f["frame"]
        q = px[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]].copy()
        reb, wit = vr.VISUAIS["rebecca"], vr.VISUAIS["witcher"]
        assert zona(vr.recolorir(q, reb, "rebecca"), reb, "olho_disco", "olho_pupila") >= 8, i
        assert zona(vr.recolorir(q[:, ::-1].copy(), reb, "rebecca"), reb, "olho_disco", "olho_pupila") >= 8, i
        assert zona(vr.recolorir(q, wit, "witcher"), wit, "olho") >= 40, i

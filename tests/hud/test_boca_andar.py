"""A boca da fala andando (Pedro, 2026-12-08: "a boca andando"): ela fala enquanto anda, nos 18 quadros do
andar da IA (``andar3``, o g8), indo (para a esquerda) e voltando (o espelho), e no ``comecar``/``parar``
emendados. As bocas são as da ``condessa-bocas.json`` (a cabeça ``virada``); a posição de cada quadro do
andar vem do rosto medido (``meta.magi.boca``, ``condessa_andar3.boca_virada``): a boca sobe e desce com a
cabeça."""
from __future__ import annotations

import json
import sys

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from wired import condessa_ator as ca
from wired import geometria as geo_mod

PASTA = ca.FOLHA_DIR / "andar3"
SANT = geo_mod.SANTUARIO
ANDAR = ("comecar", "andar", "parar", "comecar~", "andar~", "parar~")


@pytest.fixture(scope="module")
def folha() -> dict:
    return json.loads((PASTA / "andar3-sheet.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def at() -> ca.CondessaAtor:
    return ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)


def _np(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(img.height(), img.bytesPerLine())
    return a[:, :img.width() * 4].reshape(img.height(), img.width(), 4).copy()


def _composto(a: ca.CondessaAtor, i: int, n: int) -> QImage:
    img = a.quadros.imagem(i).copy()
    b = a.camada_boca.boca(i, n)
    q = QPainter(img)
    q.drawImage(b[1], b[2], b[0])
    q.end()
    return img


def test_a_folha_traz_a_boca_de_cada_quadro_medida_no_rosto(folha):
    """``meta.magi.boca``: a cabeça virada nos 18 e o (dx, dy) do rosto, que é o que a ferramenta mede de novo
    nos pixels da folha; a cabeça do g8 sobe e desce ~8 px no ciclo e anda no máximo 1 px de lado."""
    sys.path.insert(0, str(PASTA.parents[2] / "tools"))
    import condessa_andar3 as fa
    from PIL import Image

    bocas = folha["meta"]["magi"]["boca"]
    assert len(bocas) == len(folha["frames"]) == 18 and {b["cabeca"] for b in bocas} == {"virada"}
    dys, dxs = [b["dy"] for b in bocas], [b["dx"] for b in bocas]
    assert max(dys) - min(dys) >= 6 and set(dxs) <= {-1, 0}
    px = np.asarray(Image.open(PASTA / folha["meta"]["image"]).convert("RGBA"))
    ref = fa._quadro_oficial(fa.BOCA_REF)
    for f, b in zip(folha["frames"], bocas, strict=True):
        r = f["frame"]
        dx, dy, dif = fa.boca_virada(px[r["y"]:r["y"] + r["h"], r["x"]:r["x"] + r["w"]], ref)
        assert (dx, dy) == (b["dx"], b["dy"]) and dif < 0.08


def test_boca_em_todos_os_quadros_do_andar_indo_e_voltando(at):
    cb = at.camada_boca
    for t in ANDAR:
        for i in at.folha.tags[t].sequencia():
            for n in range(1, 5):
                assert cb.boca(i, n) is not None, (t, i, n)
            assert cb.boca(i, 0) is None   # nível 0: a boca fechada do próprio quadro


def test_a_boca_acompanha_a_cabeca_quadro_a_quadro(at, folha):
    """No andar, a boca n vai na posição da folha das bocas + o (dx, dy) do rosto do quadro; e cai na boca
    fechada da IA: o traço da boca fechada (os tons da boca na caixa dela, fora da pele) tem o centro a ≤ 1,5
    px do da boca fechada oficial (o ``idle-virada`` 1) depois do mesmo deslocamento."""
    cb, bocas = at.camada_boca, folha["meta"]["magi"]["boca"]
    pos = {n: (lst[1], lst[2]) for n, lst in enumerate(cb.bocas["virada"]) if lst}
    seq = at.folha.tags["andar"].sequencia()
    ref = _np(at.quadros.imagem(at.folha.tags["idle-virada"].sequencia()[1]))

    def traco(q: np.ndarray, dx: int, dy: int) -> tuple[float, float]:
        cx = slice(49 + dx, 63 + dx)
        cy = slice(86 + dy, 96 + dy)
        z = q[cy, cx].astype(int)
        d = np.abs(z[..., :3] - (200, 156, 118)).sum(-1)
        m = (d > 35) & (d < 250) & (z[..., :3].sum(-1) > 150) & (z[..., 3] > 0)
        ys, xs = np.nonzero(m)
        assert len(xs) >= 5
        return xs.mean(), ys.mean()   # na caixa já deslocada

    oficial = traco(ref, 0, 0)
    for k, i in enumerate(seq):
        b = bocas[k]
        for n, (x, y) in pos.items():
            _, bx, by = cb.boca(i, n)
            assert (bx, by) == (x + b["dx"], y + b["dy"]), (k, n)
        tx, ty = traco(_np(at.quadros.imagem(i)), b["dx"], b["dy"])
        assert abs(tx - oficial[0]) <= 1.5 and abs(ty - oficial[1]) <= 1.5, k


def test_voltando_a_boca_e_o_espelho_da_ida(at):
    """Para a direita, o quadro com a boca = o espelho, pixel a pixel, do quadro com a boca indo para a
    esquerda (a mesma boca virada, no x espelhado), no andar, no começar e no parar. No dissolve (o pontilhado
    não é simétrico), a boca espelhada no x espelhado."""
    f = at.folha
    for t in ("andar", "comecar", "parar"):
        ida, volta = f.tags[t].sequencia(), f.tags[t + "~"].sequencia()
        pares = list(zip(ida, volta, strict=False)) if t == "andar" else []
        if t == "comecar":   # o comecar~ repete o quadro 1 (de frente, olhos fechados) e segue espelhado
            pares = [(ida[k - 1], volta[k]) for k in range(3, len(volta))]
        if t == "parar":     # o parar~ volta ao normal nos 2 últimos (de frente)
            pares = list(zip(ida[:-2], volta[:-3], strict=True))
        assert pares
        for a, b in pares:
            assert f.quadros[b].espelho or f.quadros[b].mistura is not None
            for n in (1, 4):
                if f.quadros[b].mistura is None:
                    virado = _composto(at, a, n).flipped(Qt.Orientation.Horizontal)
                    assert _composto(at, b, n) == virado, (t, a, n)
                ia, xa, ya = at.camada_boca.boca(a, n)
                ib, xb, yb = at.camada_boca.boca(b, n)
                assert ib == ia.flipped(Qt.Orientation.Horizontal) and yb == ya
                assert xb == f.quadros[b].w - xa - ia.width(), (t, a, n)


def test_dissolve_para_um_tema_sem_boca_fica_sem_boca(at):
    """A ponte do idle-virada para o parapeito (o terreno não tem boca) não pisca a boca na metade; a do
    giro oficial para o andar da IA (os dois com boca) leva a do mais forte."""
    f, cb = at.folha, at.camada_boca
    if "terreno:chegar" in f.tags:
        ch = f.tags["terreno:chegar"].sequencia()
        assert all(cb.boca(i, 3) is None for i in ch if f.quadros[i].mistura is not None)
    pontes = [i for i in f.tags["comecar"].sequencia() if f.quadros[i].mistura is not None]
    assert len(pontes) == 3 and all(cb.boca(i, 3) is not None for i in pontes)


def test_falando_enquanto_anda_a_boca_nao_some():
    """Ida e volta no santuário falando o tempo todo: a boca aparece em todo tick, do começar ao parar."""
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = 2560 / 1920, (0.0, 0.0)
    a._x, a._piso = SANT.pontos["parapeito"]
    alvo = next(p for p, (x, piso) in SANT.pontos.items()
                if piso == a._piso and abs(a._disp_x(x) - a._disp_x(a._x)) > 400)
    mono, vistas, sem = 0.0, set(), []
    for destino in (alvo, "parapeito"):
        assert a.ir(destino)
        while mono < 60 and a.andando:
            a.aplicar([("boca", 1 + int(mono * 20) % 4)])
            a.tick(mono)
            if a.player.tag in ANDAR:
                vistas.add(a.player.tag)
                if a.boca_visivel() is None:
                    sem.append((a.player.tag, a.player.pos_na_tag))
            mono += 1 / 120
    assert {"andar", "andar~"} <= vistas and sem == []

"""Elementos de cenário inteiro que aparecem às vezes e moram no plano longe (2026-12-08): ``quando =
"vezes:<fora>/<dentro>"`` (sorteado, no relógio do palco), ``tcham = false`` (sem estrelinhas a cada vez que
acende; ao surgir, sim), o quadro vazio que não ganha o tcham de surgir e ``plano = "longe"`` (recortado pela
estrutura e pelo plano perto, só nos vãos). Tudo sintético: um baú que espia e um cristal ao longe."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtGui import QImage
from wired import santuario
from wired import santuario_elementos as se
from wired import santuario_luz as luz
from wired import santuario_pecas as pc

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_inteiro_check as ic  # noqa: E402
import santuario_inteiro_sintetico as sint  # noqa: E402

TAGS4 = {"apagada": (0, 0), "acender": (1, 2), "acesa": (3, 3), "apagar": (4, 4)}


@pytest.fixture(autouse=True)
def _limpo():
    yield
    santuario.definir_montagem(pc.PADRAO)
    santuario.definir_hora(luz.Hora())
    santuario.limpar_cache()


def _folha(pasta: Path, nome: str, w: int, h: int, vazio0: bool = False, ms: int = 100) -> Path:
    """5 quadros cheios (cor sólida), o 0 vazio se ``vazio0``, com as 4 tags."""
    img = np.zeros((h, w * 5, 4), np.uint8)
    for i in range(5):
        if not (vazio0 and i == 0):
            img[:, i * w:(i + 1) * w] = (40 * i + 50, 120, 200, 255)
    Image.fromarray(img).save(pasta / f"{nome}.png")
    d = {"frames": [{"frame": {"x": i * w, "y": 0, "w": w, "h": h}, "duration": ms} for i in range(5)],
         "meta": {"frameTags": [{"name": n, "from": a, "to": b} for n, (a, b) in TAGS4.items()]}}
    (pasta / f"{nome}.json").write_text(json.dumps(d), encoding="utf-8")
    return pasta / f"{nome}.png"


def _rodar(e: se.Elemento, de: float, ate: float, passo: float = 0.02) -> None:
    t = de
    while t <= ate:
        e.tick(t, None)
        t += passo


# ---------------------------------------------------------------- o tema.toml


def test_ler_vezes():
    assert pc.ler_vezes("vezes:60-180/4-8") == ((60.0, 180.0), (4.0, 8.0))
    assert pc.ler_vezes("vezes:0.5-1/2-2") == ((0.5, 1.0), (2.0, 2.0))
    for ruim in ("vezes:180-60/4-8", "vezes:0-1/1-2", "vezes:1-2", "vezes:a-b/c-d", "vezes:1-2/3-4|noite", 3):
        assert pc.ler_vezes(ruim) is None


def test_os_elementos_novos_sao_lidos(tmp_path):
    base = {"nome": "bau", "folha": "bau.png", "caixa": [10, 10, 8, 6]}
    (e,) = pc.ler_elementos([base | {"quando": "vezes:30-90/3-6", "tcham": False}], tmp_path)
    assert e.quando == "vezes:30-90/3-6" and e.tcham is False and e.plano == "atras"
    cristal = {"nome": "cristal", "plano": "longe", "quando": ["noite", "vezes:1-2/1-2"]}
    (c,) = pc.ler_elementos([base | cristal], tmp_path)
    assert c.plano == "longe" and c.quando == "noite|vezes:1-2/1-2" and c.tcham is True
    assert pc.ler_elementos([base | {"tcham": "nao"}], tmp_path) == ()
    assert pc.ler_elementos([base | {"quando": "vezes:9-1/1-2"}], tmp_path) == ()
    assert pc.ler_elementos([base | {"plano": "muito-longe"}], tmp_path) == ()


# ---------------------------------------------------------------- vezes


def test_vezes_sorteia_no_relogio_do_palco():
    v = se.Vezes((10.0, 20.0), (2.0, 3.0), relogio=lambda: 0.0, rnd=random.Random(7))
    assert v(0.0) is False                       # começa apagado
    trocas, antes, t = [], False, 0.0
    while t < 200:
        agora = v(t)
        if agora != antes:
            trocas.append((t, agora))
            antes = agora
        t += 0.05
    assert len(trocas) >= 10
    for (t0, a), (t1, _b) in zip(trocas, trocas[1:], strict=False):
        dur = t1 - t0
        assert (2.0 - 0.06 <= dur <= 3.0 + 0.06) if a else (10.0 - 0.06 <= dur <= 20.0 + 0.06)


def test_vezes_sem_mono_usa_o_relogio_e_recomeca_depois_de_um_sumico():
    agora = [100.0]
    v = se.Vezes((5.0, 5.0), (1.0, 1.0), relogio=lambda: agora[0], rnd=random.Random(1))
    assert v() is False
    agora[0] = 105.5
    assert v() is True
    agora[0] = 105.5 + 2 * se.Vezes.PERDIDO_S   # o HUD ficou parado: recomeça apagado
    assert v() is False


def test_ligado_por_vezes_e_combinado():
    f = se.ligado_por("vezes:5-5/1-1", lambda: False, None, rnd=random.Random(3))
    assert isinstance(f, se.Vezes)
    g = se.ligado_por("noite|vezes:5-5/1-1", lambda: False, None, rnd=random.Random(3))
    assert g.por_mono and g(0.0) is False and g(5.5) is True and g(6.5) is False
    h = se.ligado_por("noite|vezes:5-5/1-1", lambda: True, None)
    assert h(0.0) is True


# ---------------------------------------------------------------- tcham


def test_tcham_false_acende_sem_estrelinhas(tmp_path):
    png = _folha(tmp_path, "bau", 8, 6)
    d = pc.ElementoTema("bau", png, (10, 10, 8, 6), quando="vezes:1-1/1-1", tcham=False)
    e = se.Elemento(d, se.Folha(png), se.ligado_por(d.quando, lambda: False, None), (), 0.0, surgir=False)
    assert e.estado == "apagada"
    _rodar(e, 0.0, 1.5)                            # acende em 1 s; o acender dura 0,2 s
    assert e.estado == "acesa" and e.tcham is None
    d2 = d._replace(tcham=True)
    e2 = se.Elemento(d2, se.Folha(png), se.ligado_por(d2.quando, lambda: False, None), (), 0.0, surgir=False)
    _rodar(e2, 0.0, 1.21)
    assert e2.estado == "acesa" and e2.tcham is not None


def test_surgir_o_vazio_nao_da_tcham_e_o_cheio_da(tmp_path):
    png = _folha(tmp_path, "cristal", 8, 6, vazio0=True)
    assert se.Folha(png).vazios == frozenset({0})
    d = pc.ElementoTema("cristal", png, (10, 10, 8, 6), quando="vezes:50-50/5-5")
    e = se.Elemento(d, se.Folha(png), se.ligado_por(d.quando, lambda: False, None), (), 0.0, surgir=True)
    _rodar(e, 0.0, se.SURGE_S + 0.1)
    assert e.surge is None and e.tcham is None      # o tema entrou com o cristal ainda escondido
    _rodar(e, 49.9, 50.4)                           # e quando ele aparece, aí sim
    assert e.estado == "acesa" and e.tcham is not None
    cheio = pc.ElementoTema("bau", _folha(tmp_path, "bau", 8, 6), (10, 10, 8, 6))
    e3 = se.Elemento(cheio, se.Folha(cheio.folha), lambda: False, (), 0.0, surgir=True)
    _rodar(e3, 0.0, se.SURGE_S + 0.1)
    assert e3.tcham is not None


# ---------------------------------------------------------------- longe


def _qimg(a: np.ndarray) -> QImage:
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], a.shape[1] * 4, QImage.Format.Format_RGBA8888).copy()


def test_recortar_deixa_so_o_vao(tmp_path):
    png = _folha(tmp_path, "cristal", 8, 6)
    est = np.zeros((40, 40, 4), np.uint8)
    est[10:16, 10:13] = 255                         # a estrutura tampa as 3 colunas da esquerda
    perto = np.zeros((40, 40, 4), np.uint8)
    perto[14:16, 10:18] = 255                       # os telhados de perto tampam as 2 linhas de baixo
    f = se.recortar(se.Folha(png), (10, 10, 8, 6), _qimg(est), _qimg(perto))
    a = se._alfa(f.quadros[3])
    assert not a[:, :3].any() and not a[4:, :].any() and (a[:4, 3:] == 255).all()


def test_recortar_com_a_caixa_saindo_da_imagem(tmp_path):
    png = _folha(tmp_path, "cristal", 8, 6)
    est = np.full((12, 12, 4), 255, np.uint8)       # só 2×2 da caixa caem dentro da imagem, tampados
    f = se.recortar(se.Folha(png), (10, 10, 8, 6), _qimg(est), None)
    a = se._alfa(f.quadros[1])
    assert not a[:2, :2].any() and (a[2:, :] == 255).all() and (a[:, 2:] == 255).all()


def test_criar_recorta_so_os_do_longe(tmp_path):
    png = _folha(tmp_path, "cristal", 8, 6)
    est = np.zeros((40, 40, 4), np.uint8)
    est[10:16, 10:18] = 255                         # tudo tampado

    class M:
        elementos = (pc.ElementoTema("cristal", png, (10, 10, 8, 6), plano="longe"),
                     pc.ElementoTema("bau", png, (10, 10, 8, 6)))
        luzes = ()

    lon, atr = se.criar(M, lambda: False, None, _qimg(est), 0.0, surgir=False)
    assert lon.camada == "fundo" and atr.camada == "fundo"
    assert lon.folha.vazios == frozenset(range(5)) and not atr.folha.vazios


# ---------------------------------------------------------------- a T1


def _conf(tabelas, pasta):
    est = sint._estrutura()
    x, y, w, h = sint.POR_CIMA
    pcs = {"cima": (est[y:y + h, x:x + w], x, y)}
    return ic.conferir(sint.NOME, tabelas, est, {}, pcs, [], elementos=pasta)


def test_a_t1_quer_o_longe_num_vao(tmp_path):
    import tomllib

    pasta = sint.gravar(tmp_path / "o") / "cenario"
    tab = tomllib.loads(sint.tema_toml())
    est = sint._estrutura()
    op = est[..., 3] >= 128
    ys, xs = np.nonzero(~op)
    w, h = sint.LAREIRA[2:]
    vao = None
    for y, x in zip(ys[::997], xs[::997], strict=True):   # uma caixa que pega um vão
        if y + h <= op.shape[0] and x + w <= op.shape[1]:
            vao = [int(x), int(y), w, h]
            break
    cheia = np.argwhere(np.lib.stride_tricks.sliding_window_view(op, (h, w)).all(axis=(2, 3)))
    assert vao is not None and len(cheia)
    longe = json.loads(json.dumps(tab))
    longe["cenario"]["elemento"][0] |= {"plano": "longe", "caixa": vao}
    assert not any("vão" in m for m in _conf(longe, pasta)[0].motivos)
    yy, xx = (int(v) for v in cheia[0])
    longe["cenario"]["elemento"][0]["caixa"] = [xx, yy, w, h]
    assert any("nenhum vão" in m for m in _conf(longe, pasta)[0].motivos)

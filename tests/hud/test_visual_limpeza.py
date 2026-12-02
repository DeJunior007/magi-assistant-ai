"""A limpeza das manchas da Rebecca (``wired.visual_limpeza``) e a rotulagem do ``visual_recolor``.

Quadros sintéticos e a folha do repo; nada de arte de jogo.
"""
from __future__ import annotations

import numpy as np
import pytest
from wired import condessa_ator as ca
from wired import visual_limpeza as vl
from wired import visual_recolor as vr

V = vr.VISUAIS["rebecca"]
LILAS = [vr._h(c) for c in (*V["pele"], *V["rubor"])]


@pytest.fixture(scope="module")
def ator():
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, ancora_json=None)


def _quadro(ator, tag: str, pos: int = 0) -> np.ndarray:
    assert ator.player.tocar(tag, 0.0, pos=pos)
    return vr._np(ator.quadros.imagem(ator.player.indice))


def _rebecca(a: np.ndarray) -> np.ndarray:
    return vr.recolorir(a, V, "rebecca")


def _sem_limpeza(a: np.ndarray) -> np.ndarray:
    return vr.recolorir(a, {k: x for k, x in V.items() if k != "limpeza"}, "rebecca")


def _cor(a: np.ndarray, *cs) -> np.ndarray:
    m = np.zeros(a.shape[:2], bool)
    for c in cs:
        m |= (a[..., :3] == (vr._h(c) if isinstance(c, str) else c)).all(-1) & (a[..., 3] > 0)
    return m


# ---------------------------------------------------------------- rotulagem


def _por_inundacao(m: np.ndarray) -> list[list[tuple[int, int]]]:
    visto, out = set(), []
    for y, x in zip(*np.nonzero(m), strict=True):
        if (y, x) in visto:
            continue
        pilha, pedaco = [(int(y), int(x))], []
        visto.add((y, x))
        while pilha:
            py, px = pilha.pop()
            pedaco.append((py, px))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    v = (py + dy, px + dx)
                    if 0 <= v[0] < m.shape[0] and 0 <= v[1] < m.shape[1] and m[v] and v not in visto:
                        visto.add(v)
                        pilha.append(v)
        out.append(sorted(pedaco))
    return out


@pytest.mark.parametrize("p", [0.0, 0.1, 0.35, 0.5, 0.7, 1.0])
def test_componentes_iguais_a_inundacao(p):
    rng = np.random.default_rng(int(p * 100))
    for forma in ((1, 1), (1, 30), (30, 1), (25, 40)):
        m = rng.random(forma) < p
        comps = vr._componentes(m)
        assert [list(zip(ys.tolist(), xs.tolist(), strict=True)) for ys, xs in comps] == _por_inundacao(m)
        lab = vr._rotulos(m)
        assert ((lab >= 0) == m).all()
        assert len(np.unique(lab[m])) == len(comps)
        assert all(len(np.unique(lab[ys, xs])) == 1 for ys, xs in comps)


def test_aberta_so_o_que_cabe_na_caixa():
    m = np.zeros((12, 20), bool)
    m[2:6, 3:9] = True          # 4 de altura: fica
    m[8:11, 3:15] = True        # 3 de altura: some
    m[4, 9:18] = True           # linha de 1 px: some
    esperado = np.zeros_like(m)
    esperado[2:6, 3:9] = True
    assert (vl._aberta(m, 4) == esperado).all()


# ---------------------------------------------------------------- só a Rebecca


def test_os_outros_visuais_nem_passam_pela_limpeza(ator, monkeypatch):
    assert [n for n, v in vr.VISUAIS.items() if "limpeza" in v] == ["rebecca"]

    def nao(*_a):
        raise AssertionError("limpeza em outro visual")

    monkeypatch.setattr(vl, "limpar", nao)
    a = _quadro(ator, "idle")
    for n in ("pokemon", "witcher"):
        vr.recolorir(a, vr.VISUAIS[n], n)
    with pytest.raises(AssertionError, match="limpeza"):
        _rebecca(a)


def test_quadro_vazio():
    a = np.zeros((20, 20, 4), np.uint8)
    assert (_rebecca(a) == a).all()


# ---------------------------------------------------------------- as manchas


def _lilas_no_pano(a: np.ndarray, o: np.ndarray) -> int:
    """px azul-lilás, em pedaço pequeno da metade de baixo, com ≥ 30 % de pano claro em volta."""
    idx, cores = vr._indice_cores(a)
    branco = vr._onde(idx, [vr.familia(c) == "branco" for c in cores])
    ys = np.flatnonzero((a[..., 3] > 0).any(1))
    n = 0
    for y, x in vr._componentes(_cor(o, *LILAS)):
        z = np.zeros(a.shape[:2], bool)
        z[y, x] = True
        anel = vr._dilatar(z, 1) & ~z
        if len(y) <= 60 and y.mean() > (ys[0] + ys[-1]) / 2 and (anel & branco).sum() >= 0.3 * anel.sum():
            n += len(y)
    return n


@pytest.mark.parametrize("tag", ["idle", "andar", "comer:tomar-cha", "terreno:parapeito", "terreno:petala",
                                 "costas2:costas", "fogueira:sentada"])
def test_barra_da_saia_sem_lilas(ator, tag):
    a = _quadro(ator, tag)
    assert _lilas_no_pano(a, _sem_limpeza(a)) > 0
    assert _lilas_no_pano(a, _rebecca(a)) == 0


def test_rosto_e_maos_continuam_da_rebecca(ator):
    a = _quadro(ator, "idle")
    antes, depois = _sem_limpeza(a), _rebecca(a)
    muda = (antes != depois).any(-1)
    ys = np.flatnonzero((a[..., 3] > 0).any(1))
    cima = muda[:ys[0] + (ys[-1] - ys[0]) // 2]
    assert 0 < muda.sum() < 200 and cima.sum() <= 10
    assert _cor(depois, *LILAS).sum() > 800


def test_xicara_petala_e_brinco_voltam_ao_original(ator):
    menta = V["cabelo"]
    a = _quadro(ator, "comer:tomar-cha")
    o, s = _rebecca(a), _sem_limpeza(a)
    pires = _cor(s, *menta) & (o == a).all(-1) & (s != a).any(-1)
    assert pires.sum() > 150
    a = _quadro(ator, "terreno:petala")
    solta = min(vr._componentes(a[..., 3] > 0), key=lambda c: len(c[0]))
    assert (_sem_limpeza(a)[solta] != a[solta]).any() and (_rebecca(a)[solta] == a[solta]).all()
    a = _quadro(ator, "fogueira:dormindo-sentada", 3)
    creme = _cor(a, "e8e8cc")
    o, s = _rebecca(a), _sem_limpeza(a)
    assert (creme & (s != a).any(-1) & (o == a).all(-1)).sum() >= 33

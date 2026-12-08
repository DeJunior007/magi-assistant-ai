"""O olho D da Rebecca (``wired.visual_olho``) sobre a folha oficial do repo."""
from __future__ import annotations

import numpy as np
import pytest
from wired import condessa_ator as ca
from wired import visual_olho as vo
from wired import visual_recolor as vr

V = vr.VISUAIS["rebecca"]


@pytest.fixture(scope="module")
def ator():
    return ca.CondessaAtor(diretor=False, relogio=lambda: 0.0, ancora_json=None)


def _quadro(ator, tag: str, pos: int = 0) -> np.ndarray:
    """O quadro ``pos`` da tag na folha (sem a ponte em dissolve que o ator põe no começo dela: o acordar)."""
    seq = ator.folha.tags[tag].sequencia()
    ponte = next(k for k, i in enumerate(seq) if ator.folha.quadros[i].mistura is None)
    return vr._np(ator.quadros.imagem(seq[ponte + pos])).copy()


def _zona(o: np.ndarray, *nomes: str) -> np.ndarray:
    """Os px nas cores próprias das zonas (a luz ``ffc09c`` é comum à íris e à pupila)."""
    m = np.zeros(o.shape[:2], bool)
    for n in nomes:
        for c in set(V[n]) - {"ffc09c"}:
            m |= (o[..., :3] == vr._h(c)).all(-1) & (o[..., 3] > 0)
    return m


def _rebecca(a: np.ndarray) -> np.ndarray:
    return vr.recolorir(a, V, "rebecca")


def test_de_frente_o_olho_de_longe_tem_o_disco_mais_estreito(ator):
    o = _rebecca(_quadro(ator, "idle"))
    comps = sorted(vr._componentes(_zona(o, "olho_disco", "olho_pupila")), key=lambda c: c[1].min())
    assert [int(np.ptp(xs)) + 1 for _, xs in comps] == [3, 4]
    for ys, xs in comps:                      # a pupila no meio do disco, e a íris em volta dele
        p = _zona(o, "olho_pupila")[ys, xs]
        assert p.any() and abs(xs[p].mean() - xs.mean()) <= 0.5 and ys[p].mean() < ys.mean()
        assert _zona(o, "olho")[ys.min():ys.max() + 1, xs.max() + 1].any()


def test_a_palpebra_corta_o_mesmo_desenho_sem_mover_o_disco(ator):
    aberto, meio = _quadro(ator, "idle"), _quadro(ator, "piscada")
    a, b = (_zona(_rebecca(x), "olho_disco", "olho_pupila") for x in (aberto, meio))
    a = np.roll(a, -1, 0)                     # na piscada a cabeça inteira está 1 px mais alta (a respiração)
    assert b.any() and not (b & ~a).any()
    fechado = _rebecca(_quadro(ator, "dormindo", 20))
    assert not _zona(fechado, "olho", "olho_disco", "olho_pupila").any()


def test_o_quadro_espelhado_tem_o_olho_espelhado(ator):
    # (g7, 2026-12-08) no andar da IA o olho D só é achado em 3 dos 16 quadros (1, 4 e 9; o olho desenhado
    # pela IA não tem as sementes da íris): o 4 confere o espelho; nos outros fica o olho recolorido comum
    # (pendente)
    for tag, pos in (("idle", 0), ("andar", 4), ("piscada", 0)):
        a = _quadro(ator, tag, pos)
        a = a[:, :a.shape[1] & ~1]
        z = _zona(_rebecca(a), "olho_disco", "olho_pupila")
        e = _zona(_rebecca(a[:, ::-1].copy()), "olho_disco", "olho_pupila")
        assert z.any() and (e[:, ::-1] == z).all(), tag


@pytest.mark.parametrize("tag,pos", [("fogueira:deitar", 2), ("fogueira:deitar", 3), ("fogueira:acordar", 2)])
def test_o_olho_sem_a_luz_de_baixo_tambem_fica_vermelho_e_dourado(ator, tag, pos):
    o = _rebecca(_quadro(ator, tag, pos))
    assert _zona(o, "olho").sum() >= 5 and _zona(o, "olho_disco").sum() >= 3


@pytest.mark.parametrize("tag,pos", [("expr2:brava", 5), ("expr2:triste", 5), ("emburrada", 6)])
def test_sem_verde_do_cabelo_entre_a_palpebra_e_a_iris(ator, tag, pos):
    a = _quadro(ator, tag, pos)
    o = _rebecca(a)
    verde = np.logical_or.reduce([(o[..., :3] == vr._h(c)).all(-1) for c in V["cabelo"]])
    olhos = vr._componentes(_zona(o, "olho", "olho_disco", "olho_pupila"))
    olhos = [(ys, xs) for ys, xs in olhos if _zona(o, "olho_disco")[ys, xs].any()]
    assert len(olhos) == 2
    for ys, xs in olhos:
        # só as colunas do disco: do topo da íris até o cílio não há verde
        x0, x1 = int(xs.min()) + 2, int(xs.max()) - 1
        assert not verde[ys.min() - 1:ys.max(), x0:x1].any()


def test_so_a_rebecca_e_nada_fora_da_cabeca(ator, monkeypatch):
    assert [n for n, v in vr.VISUAIS.items() if "olho_disco" in v] == ["rebecca"]
    a = _quadro(ator, "idle")
    com = _rebecca(a)
    monkeypatch.setattr(vo, "pintar", lambda *_: None)
    muda = np.argwhere((_rebecca(a) != com).any(-1))
    topo = np.flatnonzero((a[..., 3] > 0).any(1))[0]
    assert 0 < len(muda) < 60 and muda[:, 0].max() < topo + 80

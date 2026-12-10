"""(2026-12-10) O neon da arte falhando (``santuario_neon``) e o ``[fundo.falha]`` do tema."""

from __future__ import annotations

import math
import random
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QPainter

from hud.wired import anim_nucleo as an
from hud.wired import santuario_neon as sn
from hud.wired import santuario_pecas as pc


def _img(w: int = 2560, h: int = 1440, cor: int = 0) -> QImage:
    img = QImage(w, h, sn.ARGB)
    img.fill(cor)
    return img


def _pintar(img: QImage, r: tuple, argb: int) -> None:
    q = QPainter(img)
    q.fillRect(*r, argb)
    q.end()


@pytest.fixture
def ceu() -> QImage:
    """Um céu escuro com um letreiro rosa, uma janela cinza (não é neon) e um letreiro atrás da parede."""
    img = _img(cor=0xFF101020)
    _pintar(img, (1000, 500, 12, 4), 0xFFFF3080)   # o letreiro
    _pintar(img, (1100, 500, 6, 6), 0xFF9A9A9A)    # cinza: não brilha com cor
    _pintar(img, (1200, 500, 12, 4), 0xFF30FFE0)   # atrás da parede
    return img


def test_a_cidade_acha_os_letreiros_que_aparecem(ceu):
    livre = np.ones((1440, 2560), bool)
    livre[490:520, 1190:1230] = False   # a parede tampa o terceiro
    tubos = sn.tubos_da_cidade("longe", ceu, livre)
    assert [t.caixa.getRect() for t in tubos] == [(1000, 500, 12, 4)]
    t = tubos[0]
    assert t.plano == "longe" and set(t.imagens) == {sn.MORTO, sn.MEIO, sn.COR}
    morto, cor = sn._np(t.imagens[sn.MORTO]), sn._np(t.imagens[sn.COR])
    assert morto[..., 3].all() and morto[0, 0, 0] < 255 * sn.APAGADO + 2   # escuro na própria cor
    assert int(cor[0, 0, :3].argmax()) != 0   # o rosa pulou de cor (os canais girados)


def test_a_casa_um_circuito_por_caixa_de_uma_cor_so():
    """A fita âmbar apaga junto com o halo dela; o poste ciano que cai na caixa fica aceso."""
    est = _img(cor=0xFF3C4070)
    _pintar(est, (900, 530, 200, 2), 0xFFEAC679)   # a fita âmbar
    _pintar(est, (900, 528, 200, 2), 0xFF8A7050)   # o halo, mais claro que a parede
    _pintar(est, (1000, 515, 2, 30), 0xFF40D0F0)   # o poste de vidro ciano
    tubos = sn.tubos_da_casa(est, [(890, 520, 220, 20)])
    assert len(tubos) == 1
    t = tubos[0]
    m = sn._np(t.imagens[sn.MORTO])
    cx, cy = t.caixa.x(), t.caixa.y()

    def px(x, y):
        return m[y - cy, x - cx] if t.caixa.contains(x, y) else np.zeros(4, np.uint8)

    assert px(950, 530)[3] and px(950, 530)[0] < 0xEA * sn.APAGADO + 2   # a fita, escura
    assert px(950, 528)[3] and abs(int(px(950, 528)[2]) - 0x70) < 8      # o halo vira a parede
    assert not px(1000, 518)[3]   # o poste ficou de fora


def test_as_falhas_andam_na_batida_e_passam_na_conferencia():
    papeis = (
        ("impacto", "segue", "impacto", "segue", "segura", "volta"),
        ("segue", "impacto", "segue", "segura", "volta"),
        ("impacto", "segue", "segura", "segue", "impacto", "volta"),
        ("impacto", "segue", "segura", "segue", "impacto", "volta"),
    )
    for falha, ps in zip(sn.FALHAS, papeis, strict=True):
        durs = [ms for _, ms in falha]
        assert all(d % 40 == 0 for d in durs)
        assert not [a for a in an.conferir(durs, ciclo=False, papeis=list(ps)) if "erro" in str(a).lower()]


class _M:
    def __init__(self, falha, longe=None, perto=None, est=None):
        self.fundo = SimpleNamespace(falha=falha)
        self._p = {"longe": longe, "perto": perto}
        self.inteiro = est is not None
        self.pilha = [SimpleNamespace(caminho=est)] if est else []

    def plano(self, nome, hora):
        c = self._p[nome]
        return SimpleNamespace(caminho=c) if c else None


def _neon(tmp_path, ceu, grupo="cidade", ativo=True, ligada=True):
    longe = tmp_path / "ceu-longe.png"
    ceu.save(str(longe))
    falha = pc.Falha(cidade=(5.0, 5.0), casa=(9.0, 9.0))
    el = sn.Neon(grupo, lambda: _M(falha, longe=longe), lambda: ligada, lambda: ativo, rng=random.Random(3))
    return el


def test_o_tubo_falha_no_tempo_e_volta_aceso(tmp_path, ceu):
    el = _neon(tmp_path, ceu)
    mudou, prazo = el.tick(0.0, None)
    assert not el.tubos and prazo == pytest.approx(sn.ESPERA)   # espera a troca de tema passar
    mudou, prazo = el.tick(sn.ESPERA, None)
    assert len(el.tubos) == 2 and prazo == pytest.approx(sn.ESPERA + 5.0)   # sem a estrutura, os dois
    t0 = prazo
    mudou, prazo = el.tick(t0, None)
    assert mudou and el.rects()   # começou: repinta a caixa do tubo
    _, falha, _ = el._agora
    assert prazo == pytest.approx(t0 + falha[0][1] / 1000)
    mono, estados = t0, []
    while el._agora is not None:
        estados.append(el._estado[1] if el._estado else sn.ACESO)
        mono = prazo
        mudou, prazo = el.tick(mono, None)
    assert estados == [e for e, _ in falha]
    assert el._estado is None and el.rects()   # aceso de novo: a caixa ainda repinta uma vez
    assert prazo == pytest.approx(mono + 5.0)


def test_parado_ou_sem_gpu_nao_falha(tmp_path, ceu):
    el = _neon(tmp_path, ceu, ativo=False)
    el.tick(0.0, None)
    el.tick(sn.ESPERA, None)
    _, prazo = el.tick(100.0, None)
    assert el._agora is None and el._estado is None and prazo == pytest.approx(101.0)
    el = _neon(tmp_path, ceu, ligada=False)
    assert el.tick(100.0, None) == (False, math.inf) and not el.tubos


def test_a_cidade_na_camada_vivo_anda_com_a_camera(tmp_path, ceu):
    el = _neon(tmp_path, ceu)
    el.camera = lambda mono: {"longe": (-6, -2)}
    el.tick(0.0, None)
    el.tick(sn.ESPERA, None)
    el.tubos = [t for t in el.tubos if t.caixa.x() == 1000]
    el.tick(sn.ESPERA + 5.0, None)
    assert el.holograma and el._caixa.topLeft().toTuple() == (994, 498)
    alvo = _img(cor=0)
    p = QPainter(alvo)
    from hud.wired import santuario_pontos as sp

    p.scale(1 / sp.BASE_K, 1 / sp.BASE_K)
    assert el.paint_gpu(p)
    p.end()
    al = sn._np(alvo)[..., 3]
    assert al[498:502, 994:1006].all() and not al[500:504, 1006:1012].any()


def test_falha_do_tema():
    f = pc.ler_fundo({"falha": {"cidade": [4, 9], "casa": [60.0, 90.0], "tubos": [[1, 2, 3, 4]]}})
    assert f.falha == pc.Falha((4.0, 9.0), (60.0, 90.0), ((1, 2, 3, 4),))
    ruim = pc.ler_fundo({"falha": {"cidade": [9, 4], "tubos": [[1, 2, 0, 4]], "outra": 1}})
    assert ruim.falha == pc.Falha()
    assert pc.ler_fundo({}).falha is None


def test_regiao_fora_da_janela_nao_conta():
    img = _img(cor=0xFF101020)
    _pintar(img, (100, 100, 12, 4), 0xFFFF3080)   # fora do que aparece
    assert sn.tubos_da_cidade("perto", img, None) == []
    assert QRect(*sn.JANELA[:2], 1, 1).isValid()

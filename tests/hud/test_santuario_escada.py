"""C4 do santuário: a Condessa troca de andar pela escada (D9), com a folha ``escada``."""

from __future__ import annotations

import random

import pytest
from wired import condessa_ator as ca
from wired import geometria as geo_mod
from wired.diretor import Diretor

SANT = geo_mod.SANTUARIO
QHD = 2560 / 1920


def _ator(escala: float = QHD) -> ca.CondessaAtor:
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    a._escala, a._origem = escala, (0.0, 0.0)  # como depois da 1ª pintura
    return a


def _rodar(a: ca.CondessaAtor, ate_s: float = 60.0, parar=None) -> tuple[list[str], list[tuple]]:
    """Anda o relógio até ela ficar livre; (tags tocadas, apoios (j, y) dos quadros de degrau)."""
    tags, apoios, mono, vistos = [], [], 0.0, set()
    while (a.ocupado or a.andando) and mono < ate_s:
        mono += 0.01
        a.tick(mono)
        c = a.player._clipe
        if not tags or tags[-1] != c.tag:
            tags.append(c.tag)
        e = a._escada
        if e is not None and c.tag == e["tag"] and (c.tag, c.pos) not in vistos:
            vistos.add((c.tag, c.pos))
            grupo, j, ay = a.montagem.escada[c.tag][c.pos]
            k = a.escala_inteira(a._escala)
            apoios.append((grupo, j, a.rect_dispositivo(a._escala).y() + ay * k, a.piso_frente))
        if parar is not None and parar(a):
            parar = None
    return tags, apoios


def _sub(seq: list[str], esperado: list[str]) -> bool:
    it = iter(seq)
    return all(t in it for t in esperado)


@pytest.mark.parametrize(("escala", "voltas"), [(QHD, 2), (1.0, 1)])
def test_sobe_pela_escada_sem_o_pe_escorregar(escala, voltas):
    a = _ator(escala)
    assert a.ir("varanda")
    tags, apoios = _rodar(a)
    assert _sub(tags, ["parar~", "costas2:virar-costas", "costas2:costas", f"escada:subir{voltas}",
                       "desvirar", "comecar", "parar", "idle"])
    assert a.posicao == SANT.pontos["varanda"] and a.lugar == "varanda" and not a.na_escada and not a.ocupado
    degraus: dict[int, set[int]] = {}
    for grupo, j, y, _f in apoios:
        if grupo == "degrau":
            degraus.setdefault(j, set()).add(y)
    # o apoio (pé/mão que segura o peso) fica parado no degrau: ±1 px entre os quadros do mesmo degrau
    assert sorted(degraus) == list(range(2 * voltas + 1))
    assert all(max(ys) - min(ys) <= 1 for ys in degraus.values())
    # o degrau 0 é o chão de baixo; o passo é o mesmo entre degraus (±1) e perto dos 50 px QHD do quarto
    chao = round(SANT.pisos["baixo"] * escala) - a.montagem.escada_dc[1]
    assert abs(min(degraus[0]) - chao) <= 1
    passos = [min(degraus[j]) - min(degraus[j + 1]) for j in range(2 * voltas)]
    assert max(passos) - min(passos) <= 1
    if escala == QHD:
        assert 45 <= sum(passos) / len(passos) <= 56
    # na escada, a frente de cima (a viga) vai por cima dela
    assert {f for *_r, f in apoios} == {"cima"}


def test_desce_pela_escada_e_termina_de_costas_no_chao():
    a = _ator()
    a._x, a._piso = SANT.pontos["varanda"]
    assert a.ir("casa")
    tags, apoios = _rodar(a)
    assert _sub(tags, ["parar~", "virar", "escada:descer2", "costas2:costas", "costas2:desvirar-costas",
                       "comecar", "parar", "idle"])
    assert a.posicao == SANT.pontos["casa"] and a.lugar == "casa"
    js = [j for g, j, _y, _f in apoios if g == "degrau"]
    assert js[0] == 4 and js[-1] == 0 and all(b <= a_ for a_, b in zip(js, js[1:], strict=False))


def test_ida_e_volta_no_qhd_cai_nos_pontos_da_folha():
    """O pé e o topo da geometria vêm do ``dc``/``dt`` da folha: no QHD, o fim do lance é o ponto exato."""
    a = _ator()
    mt = a.montagem
    pe, topo = SANT.pontos["escada-pe"][0] * QHD, SANT.pontos["escada-topo"][0] * QHD
    assert pe - mt.escada_dc[0] == pytest.approx(topo - mt.escada_dt[0])  # o mesmo centro da escada
    assert a.ir("escada-topo")
    _rodar(a)
    assert a.lugar == "escada-topo"


def test_regras_da_escada_sao_manuais():
    a = _ator()
    p = a.player
    assert p.regras["escada:subir2"].manual and p.regras["escada:descer2"].manual
    # o caminho entre os loops não passa pela escada
    assert p.caminho("costas2:costas", "idle-virada") == ["costas2:desvirar-costas", "virar"]
    assert p.caminho("idle-virada", "costas2:costas") == ["desvirar", "costas2:virar-costas"]


def _na_escada(at) -> bool:
    return at.na_escada and at.player._clipe.tag.startswith("escada:") and at.interromper() is None


def test_interrompida_na_escada_termina_o_lance_e_sai_de_tras_do_vaso():
    a = _ator()
    assert a.ir("varanda")
    _rodar(a, parar=_na_escada)
    x, piso = a.posicao
    assert piso == "cima" and not a.na_escada and not a.ocupado
    assert x == pytest.approx(SANT.troca.saida_x) and a.lugar is None


def test_interrompida_antes_da_escada_para_no_pe():
    a = _ator()
    assert a.ir("varanda")
    _rodar(a, parar=lambda at: at.andando and at.interromper() is None)
    assert a.lugar == "escada-pe" and not a.na_escada and not a.ocupado


def test_interrompida_descendo_para_embaixo():
    a = _ator()
    a._x, a._piso = SANT.pontos["varanda"]
    assert a.ir("casa")
    _rodar(a, parar=_na_escada)
    assert a.lugar == "escada-pe" and not a.ocupado


def _diretor_indo(geo, rotina: str):
    d = Diretor(rng=random.Random(3), rotinas={"andar", rotina}, geo=geo)
    assert d.iniciar_rotina(rotina)
    alc = frozenset(geo.pontos)
    out = d.tick(0.0, ocupado=False, lugar=geo.casa, alcanca=alc, loop="idle")
    assert out[0][0] == "ir"
    return d, alc


def test_diretor_rota_com_a_escada_e_interrupcao_espera_o_lance():
    d, alc = _diretor_indo(SANT, "petala")  # a varanda é lá em cima: o ator vai pela escada
    d.fala(True)
    d.boca(0.8)
    out = d.tick(1.0, ocupado=True, lugar=None, alcanca=alc, loop="idle")
    assert out == [("interromper",)] and d.rotina is None
    # enquanto o lance não acaba, a boca espera
    assert all(p[0] != "boca" for p in d.tick(1.5, ocupado=True, lugar=None, alcanca=alc, loop="idle"))
    # livre (no piso em que chegou): a boca sai
    out = d.tick(2.0, ocupado=False, lugar=None, alcanca=alc, loop="idle")
    assert any(p[0] == "boca" for p in out)


def test_diretor_no_palco_antigo_nao_interrompe():
    from wired import geometria as g

    d, alc = _diretor_indo(g.PALCO_PIXEL, "pc")
    d.fala(True)
    out = d.tick(1.0, ocupado=True, lugar=None, alcanca=alc, loop="idle")
    assert ("interromper",) not in out

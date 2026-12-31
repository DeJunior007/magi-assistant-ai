"""A geometria injetável do quarto (``wired/geometria.py``, tarefa C1 do SDD santuário): ``PALCO_PIXEL`` dá
exatamente os números do palco antigo, e uma geometria diferente, injetada na criação, muda onde a
Condessa, a gata, o Pikachu e as rotinas do diretor vão, sem tocar nas constantes globais."""

from __future__ import annotations

import dataclasses
import json
import random

import numpy as np
import pytest
from PIL import Image
from wired import condessa_ator as ca
from wired import condessa_pontos as cp
from wired import geometria as geo_mod
from wired import pikachu
from wired.diretor import Diretor
from wired.emulador import Emulacao
from wired.geometria import Borda, Geometria, TrocaBastidor, TrocaEscada

PIXEL = geo_mod.PALCO_PIXEL

# os números do palco antigo, tirados das constantes de antes da C1 (commit 695d21a)
ANTIGO_PONTOS = {"casa": (1034.641148325359, "ponte"), "fogueira": (1287.0348837209303, "ponte"),
                 "parapeito": (864.7848837209302, "ponte"), "pc": (1384.5348837209303, "deck")}
ANTIGO_PISOS = {"ponte": 638.4688995215311, "deck": 405.8023255813953}
ANTIGO_BASTIDOR = 1669.5348837209303
ANTIGO_GATA = {"casa": (1123.5348837209303, "ponte"), "fogueira": (1392.0348837209303, "ponte"),
               "parapeito": (979.5348837209302, "ponte"), "pc": (1279.5348837209303, "deck")}
ANTIGO_PIKACHU = {"casa": (945.0, "ponte"), "fogueira": (1490.0, "ponte"), "parapeito": (1065.0, "ponte"),
                  "pc": (1480.0, "deck")}
ANTIGO_CELULAS = {"casa": (259, 158), "fogueira": (322, 158), "parapeito": (216, 158), "pc": (346, 100)}


def test_palco_pixel_da_os_numeros_antigos():
    assert dict(PIXEL.pontos) == ANTIGO_PONTOS
    assert dict(PIXEL.pisos) == ANTIGO_PISOS
    assert PIXEL.troca == TrocaBastidor(ANTIGO_BASTIDOR)
    assert dict(PIXEL.gata_pontos) == ANTIGO_GATA
    assert dict(PIXEL.pikachu_pontos) == ANTIGO_PIKACHU
    assert {p: PIXEL.celula_do_ponto(p) for p in PIXEL.pontos} == ANTIGO_CELULAS
    assert PIXEL.grade.cel == 4.0
    assert PIXEL.arte.arte_base(123.5, 77.25) == (622.1598837209302, 177.2398255813953)
    assert PIXEL.arte.base_arte(700.0, 500.0) == (227.28682170542638, 507.5968992248063)
    assert PIXEL.casa == "casa" and PIXEL.piso_casa == "ponte"
    assert dict(PIXEL.rotinas) == {"noite": "fogueira", "cha": "fogueira", "pc": "pc",
                                   "parapeito": "parapeito"}
    assert PIXEL.bordas["pikachu"] == Borda("bastidor", ANTIGO_BASTIDOR, "rádio")
    assert PIXEL.bordas["gata"].tipo == "dissolve"
    assert PIXEL.itens["fogueira"] == "fogueira" and PIXEL.itens["parapeito_pilar"] == "parapeito"
    assert PIXEL.validar() == []


def test_apelidos_antigos_derivados_da_geometria():
    assert cp.GEO is PIXEL
    assert cp.PONTOS == ANTIGO_PONTOS and cp.PISOS == ANTIGO_PISOS and cp.BASTIDOR == ANTIGO_BASTIDOR
    assert cp.GATA_PONTOS == ANTIGO_GATA and pikachu.PIKACHU_PONTOS == ANTIGO_PIKACHU
    assert (cp.X_CASA, cp.PISO_PONTE, cp.PISO_DECK) == (ANTIGO_PONTOS["casa"][0], *ANTIGO_PISOS.values())
    assert cp.B_PES == (901.0, 556.0) and ca.B_PES == cp.B_PES
    assert cp.arte_base(123.5, 77.25) == PIXEL.arte.arte_base(123.5, 77.25)
    assert cp.celula_do_ponto("pc") == ANTIGO_CELULAS["pc"] and cp.cel_y(3) == PIXEL.grade.y(3)


def test_geometria_e_congelada():
    with pytest.raises(dataclasses.FrozenInstanceError):
        PIXEL.casa = "outra"
    with pytest.raises(TypeError):
        PIXEL.pontos["novo"] = (0.0, "ponte")


# ------------------------------------------------------------------ uma geometria diferente

OUTRA = dataclasses.replace(
    PIXEL, nome="teste",
    pisos={"baixo": 700.0, "cima": 450.0},
    limites={"baixo": (600.0, 1600.0), "cima": (600.0, 1600.0)},
    pontos={"casa": (900.0, "baixo"), "mesa": (1100.0, "cima"), "janela": (700.0, "baixo")},
    rotinas={"pc": "mesa", "parapeito": "janela", "noite": "janela", "cha": "janela"},
    gata_pontos={"casa": (980.0, "baixo"), "mesa": (1200.0, "cima"), "janela": (800.0, "baixo")},
    pikachu_pontos={"casa": (820.0, "baixo"), "mesa": (1300.0, "cima"), "janela": (900.0, "baixo")},
    troca=TrocaBastidor(1500.0, coberta=False),
    bordas={"pikachu": Borda("bastidor", 1550.0), "gata": Borda("dissolve")},
    itens={"fogueira": "janela", "parapeito_tampo": "janela", "parapeito_pilar": "janela"},
)


def test_outra_geometria_valida_e_rota_pelo_bastidor():
    assert OUTRA.validar() == []
    assert OUTRA.rota("baixo", (700.0, "baixo")) == [(700.0, "baixo")]
    assert OUTRA.rota("baixo", (1100.0, "cima")) == [(1500.0, "baixo"), (1500.0, "cima"), (1100.0, "cima")]
    escada = dataclasses.replace(OUTRA, troca=TrocaEscada("casa", "mesa"))
    # pela escada (C4): o pé e o topo são pontos, com x diferentes; descendo, o inverso
    assert escada.rota("baixo", (1200.0, "cima")) == [(900.0, "baixo"), (1100.0, "cima"), (1200.0, "cima")]
    assert escada.rota("cima", (700.0, "baixo")) == [(1100.0, "cima"), (900.0, "baixo"), (700.0, "baixo")]
    with pytest.raises(ValueError):
        dataclasses.replace(OUTRA, troca=TrocaEscada("casa", "janela")).rota("baixo", (1100.0, "cima"))


def _rodar_ator(a, t, ate):
    while t < ate and a.andando:
        _, prazo = a.tick(t)
        t = max(t + 0.001, min(prazo, ate))
    return t


def test_ator_anda_na_geometria_injetada_sem_tocar_nas_globais():
    antes = (dict(cp.PONTOS), dict(cp.PISOS), cp.BASTIDOR)
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=OUTRA)
    assert a.posicao == (900.0, "baixo") and a.lugar == "casa"
    assert a.alcanca() == {"casa", "mesa", "janela"}  # coberta=False: a troca não precisa dos cards
    t = _rodar_ator(a, 0.0, 1.0)
    pisos = set()
    assert a.ir("mesa")
    while a.andando and t < 200.0:
        _, prazo = a.tick(t)
        pisos.add(a.posicao[1])
        t = max(t + 0.001, min(prazo, 200.0))
    assert a.lugar == "mesa" and a.posicao == pytest.approx((1100.0, "cima")) and pisos == {"baixo", "cima"}
    assert a.ir("janela")
    _rodar_ator(a, t, t + 200.0)
    assert a.lugar == "janela" and a.posicao[1] == "baixo"
    # a pintura usa o piso da geometria
    r = a.rect_dispositivo(1.0)
    assert r.bottom() < 700 + 50 and r.top() > 700 - 400
    assert (dict(cp.PONTOS), dict(cp.PISOS), cp.BASTIDOR) == antes
    # sem troca possível (a escada sem a folha dela), o outro piso fica fora de alcance
    b = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, temas=("costas2",),
                        geo=dataclasses.replace(OUTRA, troca=TrocaEscada("casa", "mesa")))
    assert b.alcanca() == {"casa", "janela"} and not b.ir("mesa")


def test_ator_passa_a_geometria_ao_diretor_e_aos_elementos():
    a = ca.CondessaAtor(relogio=lambda: 0.0, geo=OUTRA)
    assert a.diretor.casa == "casa" and a.diretor.pontos_rotina["pc"] == "mesa"
    gatas = [e for e in a.elementos() if isinstance(e, cp.Gata)]
    if gatas:
        assert (gatas[0].x, gatas[0].piso) == OUTRA.gata_pontos["casa"]
    for e in a.elementos():
        if isinstance(e, (cp.Fogueira, cp.Peca)):
            assert e.ponto == "janela" and e.itens.geo is OUTRA


def test_diretor_rotinas_vao_aos_pontos_da_geometria():
    d = Diretor(rng=random.Random(1), geo=OUTRA)
    assert d._rotina_pc()[0] == ("ir", "mesa") and d._rotina_pc()[-1] == ("ir", "casa")
    assert d._rotina_parapeito()[0] == ("ir", "janela") and d._rotina_cha()[0] == ("ir", "janela")
    assert d._rotina_noite()[0] == ("ir", "janela")
    padrao = Diretor(rng=random.Random(1))
    assert padrao._rotina_pc()[0] == ("ir", "pc") and padrao._rotina_noite()[0] == ("ir", "fogueira")
    assert padrao._rotina_cha()[0] == ("ir", "fogueira") and padrao.casa == "casa"


# ------------------------------------------------------------------ Pikachu (folha sintética)


@pytest.fixture
def folha(tmp_path):
    tags_n = {"pk-em-pe": 1, "pk-sentado": 1, "pk-deitado": 1, "pk-dormindo": 4, "pk-andar": 4, "pk-pulo": 4,
              "pk-faisca": 3}
    frames, tags, i, w = [], [], 0, 12
    for nome, n in tags_n.items():
        tags.append({"name": nome, "from": i, "to": i + n - 1})
        for _ in range(n):
            frames.append({"frame": {"x": i * w, "y": 0, "w": w, "h": 10}, "duration": 100, "ref": [4, 10]})
            i += 1
    a = np.zeros((10, i * w, 4), np.uint8)
    a[2:10, :, :] = (200, 180, 20, 255)
    Image.fromarray(a).save(tmp_path / "pk.png")
    j = tmp_path / "pk.json"
    j.write_text(json.dumps({"frames": frames, "meta": {"image": "pk.png", "frameTags": tags}}))
    return j


class _Ator:
    def __init__(self, g: Geometria):
        self.posicao, self.lugar = g.pontos["casa"], "casa"
        self.escala_atual = (1.0, (0.0, 0.0))
        self.emulacao = Emulacao("cemu", False)
        self.diretor = None

    def escala_inteira(self, s):
        return 2


def _rodar_pk(pk, t0, t1, dt=0.05):
    t = t0
    while t < t1:
        pk.tick(t, None)
        t += dt
    return t


def test_pikachu_entra_pela_borda_e_segue_na_geometria_injetada(folha):
    ator = _Ator(OUTRA)
    pk = pikachu.Pikachu(ator, None, json_path=folha, rng=random.Random(2), geo=OUTRA)
    pk.tick(0.0, None)
    assert pk.visivel and pk.x == pytest.approx(1550.0, abs=10) and pk.piso == "baixo"
    t = _rodar_pk(pk, 0.0, 30.0)
    assert (pk.x, pk.piso) == OUTRA.pikachu_pontos["casa"]
    ator.posicao, ator.lugar = OUTRA.pontos["mesa"], "mesa"
    t = _rodar_pk(pk, t, t + 60.0)
    assert (pk.x, pk.piso) == OUTRA.pikachu_pontos["mesa"]
    ator.emulacao = None
    _rodar_pk(pk, t, t + 60.0)
    assert not pk.visivel and pk.x == pytest.approx(1550.0) and pk.piso == "cima"


# ------------------------------------------------------------------ o santuário (C2)

SANT = geo_mod.SANTUARIO


def test_santuario_valida_e_tem_os_pontos_da_m1():
    from wired import santuario_pontos as sp

    assert SANT.validar() == []
    assert set(SANT.pisos) == {"baixo", "cima"} and SANT.pisos["baixo"] == sp.base(sp.PISO_BAIXO)
    assert set(SANT.pontos) == {"casa", "terminal", "teclado", "parapeito", "corrimao", "varanda",
                                "braseiro", "escada-pe", "escada-topo"}
    assert SANT.casa == "casa" and SANT.piso_casa == "baixo"
    assert SANT.pontos["casa"] == (sp.base(1450), "baixo") and SANT.pontos["varanda"][1] == "cima"
    assert SANT.troca == TrocaEscada("escada-pe", "escada-topo", frente="cima", degrau=sp.base(50),
                                     saida_x=sp.base(geo_mod.ESCADA_SAIDA_X))
    assert SANT.pontos["escada-pe"][1] == "baixo" and SANT.pontos["escada-topo"][1] == "cima"
    assert set(SANT.gata_pontos) == set(SANT.pontos) == set(SANT.pikachu_pontos)
    for pet in ("gata", "pikachu"):
        b = SANT.bordas[pet]
        # (C5) os pets andam até um pouco além de onde o corpo começa a sumir: o sprite inteiro some
        assert b.tipo == "esquerda" and b.x == sp.base(geo_mod.BORDA_PETS_X) < sp.base(sp.BORDA_ESQ)
        assert set(b.pisos) == {"baixo", "cima"}
    assert SANT.itens == {"braseiro": "braseiro"} and SANT.grade.cel == pytest.approx(4.0)  # C3
    assert SANT.arte.arte_base(2560, 1440) == (1920.0, 1080.0)
    fr = SANT.frentes["cima"]
    assert set(SANT.frentes) == {"cima"} and fr.imagem == "santuario/frente-cima.png"
    assert (fr.x, fr.y) == (sp.base(sp.FRENTE_PADRAO_XY[0]), sp.base(sp.FRENTE_PADRAO_XY[1]))


def test_santuario_rotinas_vao_aos_pontos():
    assert dict(SANT.rotinas) == {"pc": "terminal", "parapeito": "corrimao", "petala": "varanda",
                                  "onigiri": "casa", "cha": "braseiro", "noite": "braseiro"}
    d = Diretor(rng=random.Random(1), geo=SANT)
    assert d._rotina_pc()[0] == ("ir", "terminal") and d._rotina_parapeito()[0] == ("ir", "corrimao")
    assert d._rotina_noite()[0] == ("ir", "braseiro") and d._rotina_cha()[0] == ("ir", "braseiro")
    assert d._rotina_petala()[0] == ("ir", "varanda") and d._rotina_petala()[-1] == ("ir", "casa")
    assert d._rotina_onigiri()[0] == ("ir", "casa")
    # no palco antigo, pétala e onigiri continuam onde ela está
    padrao = Diretor(rng=random.Random(1))
    assert all(p[0] != "ir" for p in padrao._rotina_petala() + padrao._rotina_onigiri())


def test_santuario_braseiro_troca_num_lugar_so(monkeypatch):
    # (vagas) a gata à esquerda dela, com a folga das larguras (ela sentada vai 91 px para a esquerda)
    monkeypatch.setattr(geo_mod, "BRASEIRO_SANTUARIO", ((1500, "baixo"), (1360, "baixo")))
    g = geo_mod._santuario()
    assert g.pontos["braseiro"] == (1125.0, "baixo") and g.gata_pontos["braseiro"] == (1020.0, "baixo")
    assert g.pikachu_pontos["braseiro"][1] == "baixo" and g.validar() == []


def test_santuario_sem_a_folha_da_escada_o_andar_de_cima_fica_fora_de_alcance():
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT, temas=("costas2",))
    assert a.lugar == "casa" and a.alcanca() == {"casa", "terminal", "teclado", "parapeito", "corrimao",
                                                  "braseiro", "escada-pe"}
    assert not a.ir("varanda")
    b = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)  # com a escada (C4): tudo
    assert b.alcanca() == set(SANT.pontos) and b.ir("varanda")
    assert all(not isinstance(e, (cp.Fogueira, cp.Peca)) for e in a.elementos())


def test_palco_pixel_sem_frente():
    assert PIXEL.frentes == {}
    assert dataclasses.replace(PIXEL, frentes={}) == PIXEL


def _pintar_ator(a, s=4 / 3):
    from PySide6.QtGui import QImage, QPainter

    img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.scale(s, s)
    a.paint(p, 0.0)
    p.end()
    return img


def test_frente_desenhada_so_no_piso_dela_e_so_sobre_ela():
    sem = dataclasses.replace(SANT, frentes={})
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    b = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=sem)
    # no andar de baixo (sem frente): igual a sem frente nenhuma
    assert _pintar_ator(a) == _pintar_ator(b)
    for x in (a, b):
        x._x, x._piso = SANT.pontos["varanda"]
    com, ref = _pintar_ator(a), _pintar_ator(b)
    assert com != ref
    r = a.rect_dispositivo(4 / 3)
    fora = com.copy()
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainter

    q = QPainter(fora)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    q.fillRect(r, Qt.GlobalColor.transparent)
    q.end()
    vazio = ref.copy()
    vazio.fill(0)
    assert fora == vazio  # nada pintado fora do retângulo dela


def test_frente_no_dispositivo_casa_com_a_camada():
    from PySide6.QtCore import QRect
    from wired import santuario_pontos as sp

    fr = SANT.frentes["cima"]
    img, r = cp.frente_no_dispositivo(fr, 4 / 3)  # QHD: 1:1
    assert r == QRect(*sp.FRENTE_PADRAO_XY, *sp.FRENTE_PADRAO_TAM)
    assert img.size().toTuple() == sp.FRENTE_PADRAO_TAM
    img2, r2 = cp.frente_no_dispositivo(fr, 1.0)  # 1920: reamostrada na tela inteira, só o pedaço dela
    assert r2.contains(QRect(593, 188, 910, 250)) and r2.width() <= 913


def test_gata_pinta_a_frente_do_piso_dela():
    from PySide6.QtGui import QImage, QPainter

    if not cp.GATO_JSON.exists():
        pytest.skip("sem a folha da gata")
    a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANT)
    g = cp.Gata(a, geo=SANT)
    g2 = cp.Gata(a, geo=dataclasses.replace(SANT, frentes={}))

    def pintar(gata):
        img = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.scale(4 / 3, 4 / 3)
        gata.paint(p, 0.0, None)
        p.end()
        return img

    assert pintar(g) == pintar(g2)  # no andar de baixo
    for x in (g, g2):
        x.x, x.piso = SANT.gata_pontos["varanda"]
    assert pintar(g) != pintar(g2)

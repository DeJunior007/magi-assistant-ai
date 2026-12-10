"""Visão geral da ACADEMIA (2026-12-10): o clique na rádio abre, no lugar do painel do MELCHIOR, a ficha de
hoje e a semana (``GET /ayanami/visao`` do assist-gym). A leitura (``gym_hoje``), a pintura (``radio_visao``)
e o compasso da animação na tela do santuário."""

from __future__ import annotations

import json
import logging
import math
import types
import urllib.error

import numpy as np
import pytest
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from wired import gym_hoje as G
from wired import radio_visao as RV
from wired import tela_santuario as TS
from wired.main_screen import W, dev_rect

TOKEN = "agd_" + "x" * 43  # falso: o de verdade só vive no config local

RESUMO = {"dia": "B", "titulo": "Superior", "feito": False, "semana": {"feitos": 2, "planejados": 4},
          "proximo": "Supino reto com barra", "horaSugerida": None, "sequencia": 3,
          "ultimoPr": {"exercicio": "Supino reto com barra", "quando": "2026-12-08"},
          "articulacao": {"nome": "joelho", "ultimo": "ok"}, "cicloSemana": 3}


def _item(nome, series=3, reps=(8, 12), feitas=None):
    d = {"nome": nome, "series": series, "reps": list(reps), "unilateral": False}
    if feitas is not None:
        d["feitas"] = feitas
    return d


ESTADOS = ["feito", "feito", "hoje", "futuro", "descanso", "futuro", "descanso"]
TREINO = {
    "resumo": RESUMO,
    "itens": [_item("Supino reto com barra", 4, (6, 8), 2), _item("Remada curvada", 3, (8, 12), 0),
              _item("Desenvolvimento com halteres", 3, (10, 12), 0), _item("Rosca direta", 2, (10, 15), 0)],
    "cardio": [{"tipo": "Bicicleta", "minutos": 10, "quando": "pos_treino"}],
    "minutosEstimados": 52,
    "proximoTreino": None,
    "dias": [{"data": f"2026-12-{7 + i:02d}", "diaSemana": (1 + i) % 7, "dia": "ABRCRDR"[i], "estado": e}
             for i, e in enumerate(ESTADOS)],
    "semanas": [{"semana": i + 1, "estado": "cheia" if i < 2 else ("atual" if i == 2 else "futura"),
                 "estrela": i == 0} for i in range(8)],
    "nivel": {"nivel": 4, "xp": 1730, "xpDoNivel": 1500, "xpProximoNivel": 2000},
    "escudos": 1,
    "semDorSeguidos": 5,
}
DESCANSO = {
    **TREINO,
    "resumo": {**RESUMO, "dia": "R", "titulo": "Descanso", "proximo": None},
    "itens": [],
    "cardio": [{"tipo": "Caminhada", "minutos": 30, "quando": "descanso"}],
    "minutosEstimados": 0,
    "proximoTreino": {"dia": "C", "titulo": "Inferior: quadríceps", "data": "2026-12-11",
                      "itens": [_item("Agachamento livre", 4, (6, 8)), _item("Leg press 45", 3, (10, 12))]},
    "semDorSeguidos": None,
}
# o pior caso: nomes enormes, exercícios demais, números grandes
LOTADO = {
    **TREINO,
    "resumo": {**RESUMO, "titulo": "Superior: costas e ombros com pausa", "sequencia": 999, "cicloSemana": 88,
               "ultimoPr": {"exercicio": "Agachamento búlgaro com halteres e pausa", "quando": "x"}},
    "itens": [_item(f"Exercício número {i} com um nome comprido demais para a coluna", 12, (100, 120), 12)
              for i in range(14)],
    "cardio": [{"tipo": "Bicicleta ergométrica com intervalos", "minutos": 120, "quando": "pos_treino"}],
    "minutosEstimados": 999,
    "nivel": {"nivel": 99, "xp": 999999, "xpDoNivel": 990000, "xpProximoNivel": 1000000},
    "escudos": 99,
    "semDorSeguidos": 999,
}


def visao(d=TREINO) -> G.Visao:
    return G.interpretar_visao(json.dumps(d).encode())


# ------------------------------------------------------------------ a leitura


def test_interpretar_visao_do_dia_de_treino():
    v = visao()
    assert v.resumo.dia == "B" and v.resumo.ultimo_pr == ("Supino reto com barra", "2026-12-08")
    assert v.itens[0] == G.Item("Supino reto com barra", 4, (6, 8), 2)
    assert v.cardio == (("Bicicleta", 10, "pos_treino"),) and v.minutos == 52
    assert [d.estado for d in v.dias] == ESTADOS and len(v.semanas) == 8
    assert (v.nivel, v.xp, v.xp_nivel, v.xp_proximo, v.escudos, v.sem_dor) == (4, 1730, 1500, 2000, 1, 5)


def test_interpretar_visao_do_descanso():
    v = visao(DESCANSO)
    assert v.itens == () and v.sem_dor is None
    assert v.proximo.dia == "C" and v.proximo.itens[0] == G.Item("Agachamento livre", 4, (6, 8), 0)


@pytest.mark.parametrize("estraga", [
    lambda d: d.pop("dias"),
    lambda d: d.__setitem__("dias", d["dias"][:6]),
    lambda d: d.__setitem__("semanas", d["semanas"] + d["semanas"]),
    lambda d: d.__setitem__("nivel", None),
    lambda d: d["itens"].__setitem__(0, {**d["itens"][0], "reps": [8]}),
    lambda d: d.__setitem__("escudos", -1),
    lambda d: d.__setitem__("escudos", True),
    lambda d: d.__setitem__("resumo", []),
])
def test_interpretar_visao_recusa_formato_errado(estraga):
    d = json.loads(json.dumps(TREINO))
    estraga(d)
    with pytest.raises(ValueError):
        G.interpretar_visao(json.dumps(d).encode())


def test_visao_que_falha_marca_sem_sinal_e_nao_loga_o_token(caplog):
    def fonte(_cfg):
        raise urllib.error.HTTPError("https://x/ayanami/visao", 401, "sem_sessao", {}, None)

    g = G.Gym(G.Config(TOKEN), fonte_visao=fonte, relogio=lambda: 0.0)
    with caplog.at_level(logging.INFO):
        assert not g.consultar_visao()
    assert g.visao_falhou and g.visao() is None and g.visao_versao == 0
    assert TOKEN not in caplog.text and "401" in caplog.text


def test_visao_boa_vale_tambem_para_a_radio():
    g = G.Gym(G.Config(TOKEN), fonte_visao=lambda _c: visao(), relogio=lambda: 0.0)
    assert g.consultar_visao() and g.visao_versao == 1 and not g.visao_falhou
    assert g.hoje() == g.visao().resumo  # o resumo da visão atualiza a página da rádio


# ------------------------------------------------------------------ a pintura


def _pinta(largura: int, v, t: float, falhou: bool = False) -> tuple[np.ndarray, QRect]:
    alt = largura * 9 // 16
    img = QImage(largura, alt, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    r = dev_rect(TS.VISAO_RECT, largura / W)
    p = QPainter(img)
    RV.pintar(p, r, v, t, largura, falhou)
    p.end()
    px = np.frombuffer(img.constBits(), np.uint8).reshape(alt, img.bytesPerLine() // 4, 4)
    a = px[:, :largura, 3].copy()  # a cópia: a imagem morre aqui
    return a, r


@pytest.mark.parametrize("largura", [1920, 2560])
@pytest.mark.parametrize("dado", [TREINO, DESCANSO, LOTADO, None, "falhou"])
@pytest.mark.parametrize("t", [0.0, 0.09, 0.3, 0.7, RV.ANIM_FIM + 1])
def test_pintura_fica_dentro_do_painel(largura, dado, t):
    v = None if dado in (None, "falhou") else visao(dado)
    a, r = _pinta(largura, v, t, dado == "falhou")
    dentro = np.zeros_like(a, bool)
    dentro[r.top():r.bottom() + 1, r.left():r.right() + 1] = True
    assert not a[~dentro].any()  # nada vaza para fora do retângulo do painel
    if t > RV.ABRIR_S:
        assert a[dentro].mean() > 200  # e o painel aberto cobre o "cam 01" inteiro


def test_a_animacao_acaba():
    assert RV.animando(0.0) and RV.animando(RV.ANIM_FIM - 0.01)
    assert not RV.animando(RV.ANIM_FIM)


# ------------------------------------------------------------------ a tela: abrir, o compasso, fechar


class _GymFalso:
    def __init__(self, v=None):
        self._v, self.visao_versao, self.visao_falhou, self.pedidos = v, 0, False, 0

    def visao(self):
        return self._v

    def pedir_visao(self):
        self.pedidos += 1

    def chega(self, v):
        self._v, self.visao_versao = v, self.visao_versao + 1


def _tela(gym, estacao="academia"):
    t = types.SimpleNamespace(gym=gym, dial=types.SimpleNamespace(atual=estacao), _visao_aberta=False,
                              _visao_tinha=False, _visao_t0=-math.inf, _visao_versao=-1, _visao_passo=-1,
                              visao_suja=False)
    t.radio_clicavel = lambda: TS.TelaSantuario.radio_clicavel(t)
    return t


def test_so_abre_na_estacao_da_academia():
    assert not TS.TelaSantuario.abrir_visao(_tela(_GymFalso(), "noticias"), 0.0)
    assert not TS.TelaSantuario.abrir_visao(_tela(None), 0.0)
    g = _GymFalso()
    t = _tela(g)
    assert TS.TelaSantuario.abrir_visao(t, 0.0) and g.pedidos == 1 and t.visao_suja


def test_anima_quando_os_dados_chegam_e_depois_so_pulsa():
    g = _GymFalso()
    t = _tela(g)
    tick = TS.TelaSantuario._visao_tick
    TS.TelaSantuario.abrir_visao(t, 0.0)
    assert tick(t, 0.1) == pytest.approx(0.1 + 1 / 30)  # "sintonizando…" abrindo
    g.chega(visao())
    t.visao_suja = False
    assert tick(t, 2.0) == pytest.approx(2.0 + 1 / 30) and t.visao_suja  # a animação recomeça com os dados
    assert t._visao_t0 == 2.0
    fim = 2.0 + RV.ANIM_FIM + 0.01
    prazo = tick(t, fim)
    assert fim < prazo <= fim + RV.PULSO_S  # depois, só o degrau do pulso
    t.visao_suja = False
    assert tick(t, fim) == prazo and not t.visao_suja  # sem degrau novo, nada a repintar
    TS.TelaSantuario.fechar_visao(t)
    assert tick(t, fim + 1) == math.inf and not t.visao_suja


def test_reabrir_com_a_ultima_visao_anima_na_hora():
    g = _GymFalso(visao())
    t = _tela(g)
    TS.TelaSantuario.abrir_visao(t, 5.0)
    g.chega(visao(DESCANSO))  # a leitura nova não reinicia a animação: só repinta com os dados novos
    TS.TelaSantuario._visao_tick(t, 5.5)
    assert t._visao_t0 == 5.0 and t.visao_suja


def test_painel_de_detalhe_academia_delega_para_a_tela():
    from wired.integration import WiredUI

    chamadas = []
    ui = types.SimpleNamespace(main=types.SimpleNamespace(pintar_visao=lambda *a: chamadas.append(a)))
    WiredUI.paint_detail(ui, None, QSize(1920, 1080), QRect(0, 0, 1920, 1080), "academia", None)
    assert len(chamadas) == 1

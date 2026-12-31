"""RÁDIO AYANAMI com o dial de sintonia (2026-12-09): o estado do dial (``radio_dial``), a leitura do
``/ayanami/hoje`` do assist-gym (``gym_hoje``) e a pintura com a página da academia dentro da caixa."""

from __future__ import annotations

import json
import logging
import sys
import urllib.error
from pathlib import Path

import pytest
from wired import gym_hoje as G
from wired import radio_dial as RD
from wired import santuario_textos as T

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud" / "tools"))
import santuario_check  # noqa: E402

TOKEN = "agd_" + "x" * 43  # falso: o de verdade só vive no config local

# o formato do design §5.10 do gym (o descanso de 09/12 e um dia de treino)
DESCANSO = {"dia": "R", "titulo": "Descanso", "feito": False, "semana": {"feitos": 0, "planejados": 5},
            "proximo": None, "horaSugerida": None, "sequencia": 0, "ultimoPr": None,
            "articulacao": {"nome": "joelho", "ultimo": "ok"}, "cicloSemana": 1}
TREINO = {**DESCANSO, "dia": "B", "titulo": "Superior", "semana": {"feitos": 2, "planejados": 4},
          "proximo": "Supino reto com barra", "sequencia": 3, "cicloSemana": 3}


def hoje(d=DESCANSO) -> G.Hoje:
    return G.interpretar(json.dumps(d).encode())


# ------------------------------------------------------------------ o dial


def test_sem_estacao_no_ar_nao_mostra_pagina_nem_ponteiro():
    d = RD.Dial()
    sujo, prazo = d.tick((), 0.0)
    v = d.mostra(0.0)
    assert v.atual is None and v.no_ar == () and prazo == float("inf")


def test_a_primeira_estacao_entra_com_tcham_e_depois_para():
    d = RD.Dial()
    d.tick(("academia",), 0.0)
    v = d.mostra(0.01)
    assert v.atual == "academia" and v.clarao == 1.0 and v.faiscas is not None  # o clarão de 40 ms
    _, prazo = d.tick(("academia",), 1.0)
    assert d.mostra(1.0).faiscas is None
    assert prazo == float("inf")  # uma estação só: nada a trocar


def test_troca_sozinha_a_cada_12_s_pulando_a_fora_do_ar():
    d = RD.Dial()
    d.tick(("academia", "noticias"), 0.0)
    d.tick(("academia", "noticias"), 11.0)
    assert d.atual == "academia"
    d.tick(("academia", "noticias"), RD.TROCA_S + 0.01)
    assert d.atual == "noticias" and d.trocando(RD.TROCA_S + 0.1)
    # no meio da troca: o ponteiro entre as duas, a estática no máximo no chiado
    t0 = RD.TROCA_S + 0.01
    meio = d.mostra(t0 + RD.TROCA_DUR * 0.5)
    assert 1.0 < meio.agulha < 2.0 + RD.IMPULSO and meio.estatica == 1.0
    fim = d.mostra(t0 + RD.TROCA_DUR + RD.TCHAM_DUR + 0.01)
    assert fim.agulha == 2.0 and fim.estatica == 0.0 and fim.alfa_entra == 1.0


def test_mouse_em_cima_pausa_e_a_roda_passa_de_pagina():
    d = RD.Dial()
    no_ar = ("academia", "noticias")
    d.tick(no_ar, 0.0)
    d.tick(no_ar, 5.0, pausado=True)
    d.tick(no_ar, 30.0, pausado=True)
    assert d.atual == "academia" and d.mostra(30.0).pausado
    assert d.roda(-1, 30.0)  # para baixo: a próxima
    assert d.atual == "noticias"
    assert not d.roda(-1, 30.1)  # no meio da troca, a roda espera
    d.tick(no_ar, 31.0, pausado=False)
    d.tick(no_ar, 31.0 + RD.RETOMA_S - 0.1)
    assert d.atual == "noticias"  # saiu o mouse: espera um pouco antes de voltar a trocar


def test_a_roda_para_tambem_na_estacao_fora_do_ar():
    """31/12: com a ACADEMIA sozinha no ar, a roda não fazia nada ("fica travado")."""
    d, no_ar = RD.Dial(), ("academia",)
    pags = {e: RD.fora_do_ar(e, e != "estudos") for e in RD.ESTACOES}
    d.tick(no_ar, 0.0, pags=pags)
    assert d.roda(-1, 5.0) and d.atual == "noticias"
    assert not d.roda(-1, 5.0 + RD.TROCA_DUR / 2)  # o ponteiro ainda anda
    assert d.roda(-1, 5.0 + RD.TROCA_DUR + 0.01) and d.atual == "estudos"  # o tcham não segura a roda
    d.tick(no_ar, 30.0, pags=pags)
    assert d.atual == "academia"  # sem o mouse, o tempo dela acabou
    d.roda(1, 40.0)
    for t in range(40, 80):  # com o mouse em cima, ela fica
        _, prazo = d.tick(no_ar, float(t), pausado=True, pags=pags)
    assert d.atual == "estudos" and prazo < float("inf")
    d.tick(no_ar, 79.0 + RD.RETOMA_S + 0.1, pags=pags)
    assert d.atual == "academia"


@pytest.mark.parametrize("est", RD.ESTACOES)
def test_pagina_fora_do_ar_dentro_da_caixa(est):
    d = T.dados_exemplo()
    d["radio_paginas"] = {est: RD.fora_do_ar(est, False)}
    d["radio_vis"] = RD.parado(("academia",))._replace(atual=est, agulha=float(RD.ESTACOES.index(est)))
    assert santuario_check.conferir(2560, 1440, d) == []


def test_quieto_troca_seca():
    d = RD.Dial()
    d.tick(("academia", "noticias"), 0.0, quieto=True)
    d.tick(("academia", "noticias"), RD.TROCA_S + 0.01, quieto=True)
    v = d.mostra(RD.TROCA_S + 0.02)
    assert v.atual == "noticias" and v.estatica == 0.0 and v.faiscas is None and v.agulha == 2.0


def test_estacao_que_sai_do_ar_leva_o_dial_para_a_outra():
    d = RD.Dial()
    d.tick(("academia", "noticias"), 0.0)
    d.tick(("noticias",), 1.0)
    assert d.atual == "noticias"


# ------------------------------------------------------------------ as páginas


def test_pagina_do_descanso():
    pag = RD.pagina_academia(hoje())
    assert pag == (("ACADEMIA", "ay"), ("DESCANSO HOJE", "ay"), ("SEMANA 1 DE 8", "aym"),
                   ("@anilhas", (0, 5)), ("SEQUÊNCIA 0", "aym"))


def test_pagina_do_dia_de_treino_mostra_o_proximo():
    pag = RD.pagina_academia(hoje(TREINO))
    assert pag[1:4] == (("TREINO B HOJE", "ay"), ("Superior", "ay"), ("Supino reto com barra", "ay"))
    feito = RD.pagina_academia(hoje({**TREINO, "feito": True}))
    assert feito[1][0] == "TREINO B FEITO" and feito[3][0] == "SEMANA 3 DE 8"


def test_comida_de_hoje_no_lugar_da_semana_quando_nao_ha_treino_por_fazer():
    comida = {"kcal": 1240, "proteina": 98, "metaKcal": 2200, "metaProteina": 160}
    assert hoje({**DESCANSO, "comida": comida}).comida == G.Comida(1240, 98, 2200, 160)
    assert RD.pagina_academia(hoje({**DESCANSO, "comida": comida}))[2] == ("1240/2200 KCAL", "aym")
    sem_meta = {**comida, "metaKcal": None, "metaProteina": None}
    assert RD.pagina_academia(hoje({**DESCANSO, "comida": sem_meta}))[2] == ("1240 KCAL", "aym")
    # Com treino por fazer, o próximo exercício continua ganhando; feito o treino, volta a comida.
    assert RD.pagina_academia(hoje({**TREINO, "comida": comida}))[3] == ("Supino reto com barra", "ay")
    feito = hoje({**TREINO, "feito": True, "comida": comida})
    assert RD.pagina_academia(feito)[3] == ("1240/2200 KCAL", "aym")
    # null (o diário fora) ou ausente (um gym de antes): a semana, como sempre.
    assert hoje({**DESCANSO, "comida": None}).comida is None
    assert RD.pagina_academia(hoje())[2] == ("SEMANA 1 DE 8", "aym")


def test_comida_em_formato_errado_e_recusada():
    for ruim in ({"kcal": -1, "proteina": 0}, {"kcal": "1", "proteina": 0}, [1, 2]):
        with pytest.raises(ValueError):
            G.interpretar(json.dumps({**DESCANSO, "comida": ruim}).encode())


def test_paginas_so_das_estacoes_no_ar():
    assert RD.paginas(None, []) == {}
    assert set(RD.paginas(hoje(), [("16:41", "Kernel 7.3")])) == {"academia", "noticias"}


# ------------------------------------------------------------------ a leitura do gym


def test_interpretar_recusa_formato_errado():
    for ruim in ({**DESCANSO, "semana": None}, {**DESCANSO, "feito": "nao"}, {**DESCANSO, "sequencia": -1},
                 {**DESCANSO, "cicloSemana": True}, []):
        with pytest.raises(ValueError):
            G.interpretar(json.dumps(ruim).encode())


def test_config_so_com_token_do_formato_certo_e_https(tmp_path):
    c = tmp_path / "config.toml"
    assert G.ler_config(c) is None  # sem arquivo
    c.write_text("[hud]\ntela = 'santuario'\n")
    assert G.ler_config(c) is None  # sem [gym]
    c.write_text(f"[gym]\ntoken = '{TOKEN}'\n")
    cfg = G.ler_config(c)
    assert cfg == G.Config(TOKEN, G.URL_PADRAO, G.APP_PADRAO)
    c.write_text("[gym]\ntoken = 'outra coisa'\n")
    assert G.ler_config(c) is None
    c.write_text(f"[gym]\ntoken = '{TOKEN}'\nurl = 'http://api-gym.dekasis.com.br'\n")
    assert G.ler_config(c) is None  # o token não vai sem https


def test_leitura_que_falha_nao_derruba_nem_loga_o_token(caplog):
    def fonte(_cfg):
        raise urllib.error.HTTPError("https://x/ayanami/hoje", 401, "sem_sessao", {}, None)

    g = G.Gym(G.Config(TOKEN), fonte=fonte, relogio=lambda: 0.0)
    with caplog.at_level(logging.INFO):
        assert not g.consultar()
        assert not g.consultar()
    assert g.hoje() is None
    assert TOKEN not in caplog.text and "401" in caplog.text
    assert caplog.text.count("academia: leitura falhou") == 1  # uma vez só


def test_leitura_vence_depois_da_validade():
    agora = [0.0]
    g = G.Gym(G.Config(TOKEN), fonte=lambda _c: hoje(), relogio=lambda: agora[0])
    assert g.consultar() and g.hoje() is not None
    agora[0] = G.VALIDADE_S + 1
    assert g.hoje() is None


# ------------------------------------------------------------------ a pintura


@pytest.mark.parametrize("tam", [(1920, 1080), (2560, 1440)])
@pytest.mark.parametrize("dado", [DESCANSO, TREINO, {**TREINO, "semana": {"feitos": 7, "planejados": 7},
                                                      "sequencia": 999, "cicloSemana": 88,
                                                      "proximo": "Agachamento búlgaro com halteres e pausa"}])
def test_pagina_da_academia_dentro_da_caixa(tam, dado):
    d = T.dados_exemplo()
    d["gym"] = hoje(dado)
    assert santuario_check.conferir(*tam, d) == []


def test_troca_no_meio_e_pausa_dentro_da_caixa():
    d = T.dados_exemplo()
    d["news"] = [("16:41", "Kernel 7.3 sai com escalonador novo para jogos")]
    d["radio_paginas"] = RD.paginas(hoje(TREINO), d["news"])
    dial = RD.Dial()
    dial.tick(tuple(d["radio_paginas"]), 0.0, pausado=True)
    dial.roda(-1, 1.0)
    for t in (1.05, 1.2, 1.3, 1.5, 1.62, 1.7):
        d["radio_vis"] = dial.mostra(t)
        assert santuario_check.conferir(2560, 1440, d) == [], t

"""Pontuação de favorito, ranking, parados e explicar (IL6.4, spec §17.7, CA-I53)."""

from __future__ import annotations

import math

import pytest

from magi.games.config import GamesConfig
from magi.games.pontuacao import (
    explicar,
    favorito,
    fmt_horas,
    fmt_num,
    fmt_tempo,
    parados,
    ranking,
)
from magi.games.tipos import Jogo, StatusJogo

DIA = 86400.0
AGORA = 1_800_000_000.0
CFG = GamesConfig()


def _jogo(chave="steam:1", nome="Red Dead Redemption 2", **kw) -> Jogo:
    return Jogo(chave, nome, **kw)


def test_conta_exata_com_todas_as_parcelas():
    j = _jogo(minutos=102 * 60, ultima_vez=AGORA - 3 * DIA, conquistas=(64, 100), favorito_steam=True)
    st = StatusJogo(j.chave, j.nome, status="jogando", gosto=2, fonte="fala")
    c = favorito(j, st, CFG, AGORA)
    esperado = math.log1p(102) + 1.0 + 2.0 * 0.64 + 3.0 * 2 + 1.5
    assert c.chave == "steam:1"
    assert c.total == pytest.approx(esperado)
    assert [p.rotulo for p in c.partes] == [
        "102 h", "jogou há 3 dias", "64% das conquistas", "você disse que adora",
        "está nos Favoritos da Steam"]
    assert c.partes[0].valor == pytest.approx(math.log(103))


def test_explicar_como_na_spec():
    j = _jogo(minutos=102 * 60, ultima_vez=AGORA - 3 * DIA, conquistas=(64, 100))
    st = StatusJogo(j.chave, j.nome, gosto=2)
    texto = explicar(favorito(j, st, CFG, AGORA))
    assert texto == (
        "102 h (+4,6), jogou há 3 dias (+1), 64% das conquistas (+1,3), você disse que adora (+6): 12,9")


def test_pesos_da_config():
    cfg = GamesConfig(peso_horas=2.0, bonus_recente=0.5, peso_conquistas=0, peso_gosto=1.0,
                      peso_favorito_steam=0, recente_dias=2)
    j = _jogo(minutos=60, ultima_vez=AGORA - 3 * DIA, conquistas=(1, 2), favorito_steam=True)
    c = favorito(j, StatusJogo(j.chave, j.nome, gosto=1), cfg, AGORA)
    # recente fora da janela de 2 dias; conquistas e favorito com peso 0 não viram parcela
    assert [p.rotulo for p in c.partes] == ["1 h", "você disse que gosta"]
    assert c.total == pytest.approx(2 * math.log(2) + 1)


def test_gosto_nao_curti_e_inferido():
    j = _jogo(minutos=0)
    nao = favorito(j, StatusJogo(j.chave, j.nome, status="nao_curti"), CFG, AGORA)
    assert [(p.rotulo, p.valor) for p in nao.partes] == [("você disse que não curtiu", -6.0)]
    assert explicar(nao) == "você disse que não curtiu (-6): -6"
    inferido = favorito(j, StatusJogo(j.chave, j.nome, gosto=2, fonte="inferido"), CFG, AGORA)
    assert inferido.partes == () and inferido.total == 0
    assert explicar(inferido).endswith(": 0")


def test_sem_nada_e_conquistas_zeradas():
    c = favorito(_jogo(minutos=None, conquistas=(0, 40)), None, CFG, AGORA)
    assert c.partes == () and c.total == 0


def test_ranking_desc_sem_ocultos():
    jogos = [
        _jogo("steam:1", "Pouco", minutos=60),
        _jogo("steam:2", "Muito", minutos=6000),
        _jogo("steam:3", "Escondido", minutos=99999, oculto_steam=True),
        _jogo("steam:4", "Odiado", minutos=6000),
    ]
    st = {"steam:4": StatusJogo("steam:4", "Odiado", status="nao_curti")}
    r = ranking(jogos, st, CFG, AGORA)
    assert [c.chave for c in r] == ["steam:2", "steam:1", "steam:4"]
    assert r[0].total >= r[1].total >= r[2].total


def test_parados_regras_da_config():
    velho = AGORA - 40 * DIA
    jogos = [
        _jogo("steam:1", "Parado grande", minutos=50 * 60, ultima_vez=velho),
        _jogo("steam:2", "Parado pequeno", minutos=4 * 60, ultima_vez=velho),
        _jogo("steam:3", "Pouca hora", minutos=2 * 60, ultima_vez=velho),
        _jogo("steam:4", "Recente", minutos=50 * 60, ultima_vez=AGORA - 10 * DIA),
        _jogo("steam:5", "Oculto", minutos=50 * 60, ultima_vez=velho, oculto_steam=True),
        _jogo("steam:6", "Zerado", minutos=50 * 60, ultima_vez=velho),
        _jogo("steam:7", "Largado", minutos=50 * 60, ultima_vez=velho),
        _jogo("steam:8", "Não curti", minutos=50 * 60, ultima_vez=velho),
        _jogo("steam:9", "Zerado inferido", minutos=5 * 60, ultima_vez=velho),
        _jogo("steam:10", "Sem data", minutos=50 * 60),
    ]
    st = {
        "steam:6": StatusJogo("steam:6", "Zerado", status="zerado"),
        "steam:7": StatusJogo("steam:7", "Largado", status="largado"),
        "steam:8": StatusJogo("steam:8", "Não curti", status="nao_curti"),
        "steam:9": StatusJogo("steam:9", "Zerado inferido", status="zerado", fonte="inferido"),
    }
    r = parados(jogos, st, CFG, AGORA)
    assert [j.chave for j, _ in r] == ["steam:1", "steam:9", "steam:2"]
    assert all(c.chave == j.chave for j, c in r)
    # limites vêm da config
    cfg = GamesConfig(parado_min_horas=10, parado_dias=50)
    assert parados(jogos, st, cfg, AGORA) == []
    cfg = GamesConfig(parado_min_horas=10, parado_dias=5)
    assert [j.chave for j, _ in parados(jogos, st, cfg, AGORA)] == ["steam:1", "steam:4"]


def test_formatos_pt_br():
    assert fmt_num(12.914) == "12,9"
    assert fmt_num(1.0) == "1"
    assert fmt_num(-0.01) == "0"
    assert fmt_horas(16 * 60) == "16 h"
    assert fmt_horas(210) == "3,5 h"
    assert fmt_horas(None) == "0 h"
    assert fmt_tempo(0) == "hoje"
    assert fmt_tempo(DIA) == "1 dia"
    assert fmt_tempo(45 * DIA) == "45 dias"
    assert fmt_tempo(90 * DIA) == "3 meses"
    assert fmt_tempo(30 * 13 * DIA) == "1 ano"

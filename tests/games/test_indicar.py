"""Indicação da biblioteca, motivo, quanto falta e o que cabe (IL6.4, spec §17.7, CA-I54)."""

from __future__ import annotations

import re

from magi.games.config import GamesConfig
from magi.games.indicar import cabe, indicar_biblioteca, motivo, quanto_falta
from magi.games.tipos import Duracao, Indicacao, InfoLoja, Jogo, Pedido, StatusJogo

DIA = 86400.0
AGORA = 1_800_000_000.0
CFG = GamesConfig()
BIB = Pedido("biblioteca")

# favoritos (top)
RDR = Jogo("steam:1", "Red Dead Redemption 2", appid=1, minutos=100 * 60, ultima_vez=AGORA - 2 * DIA,
           desenvolvedores=("Rockstar Games",), franquias=("Red Dead",))
DET = Jogo("steam:2", "Detroit: Become Human", appid=2, minutos=16 * 60,
           desenvolvedores=("Quantic Dream",))


def _novo(appid: int, nome: str, **kw) -> Jogo:
    return Jogo(f"steam:{appid}", nome, appid=appid, minutos=0, **kw)


INFOS = {
    1: InfoLoja(1, tags=("Open World", "Western", "Story Rich")),
    2: InfoLoja(2, tags=("Choices Matter", "Story Rich", "Adventure")),
}


def _indicar(jogos, infos, *, status=None, pedido=BIB, recentes=None, recusas=None,
             duracoes=None, parecido=None, cfg=CFG, pesos_tag=None):
    return indicar_biblioteca(
        [RDR, DET, *jogos], status or {}, {**INFOS, **infos}, duracoes or {}, cfg, AGORA, pedido,
        recentes or set(), recusas or {}, pesos_tag or {}, parecido)


def _frase_unica(texto: str) -> bool:
    return bool(texto) and not re.search(r"[.!?](\s|$)", texto) and "\n" not in texto


def test_so_nunca_abertos_e_quero_jogar_com_filtros():
    jogos = [
        _novo(10, "Heavy Rain", desenvolvedores=("Quantic Dream",)),
        _novo(11, "Oculto", oculto_steam=True),
        _novo(12, "Quebrado"),
        _novo(13, "Indicado ontem"),
        _novo(14, "Detestei"),
        Jogo("steam:15", "Já joguei", appid=15, minutos=30),
        Jogo("steam:16", "Quero muito", appid=16, minutos=None),
        _novo(17, "Zerado sem horas"),
        Jogo("local:sem-horas", "Sem horas"),
    ]
    infos = {i: InfoLoja(i, tags=("Story Rich",)) for i in range(10, 18)}
    infos[12] = InfoLoja(12, tags=("Open World",), proton="borked")
    st = {
        "steam:14": StatusJogo("steam:14", "Detestei", status="nao_curti"),
        "steam:16": StatusJogo("steam:16", "Quero muito", status="quero_jogar"),
        "steam:17": StatusJogo("steam:17", "Zerado sem horas", status="zerado"),
    }
    r = _indicar(jogos, infos, status=st, recentes={"steam:13"})
    nomes = [i.nome for i in r]
    assert set(nomes) == {"Heavy Rain", "Quero muito", "Sem horas"}
    assert all(i.origem == "biblioteca" for i in r)
    # Heavy Rain: tag em comum + estúdio do Detroit; Quero muito: tag + 1 do quero_jogar
    assert nomes[:2] == ["Heavy Rain", "Quero muito"]
    assert r[0].pontos > r[1].pontos > r[2].pontos
    assert r[0].info is infos[10] and r[0].chave == "steam:10" and r[0].appid == 10


def test_recusa_baixa_o_peso():
    jogos = [_novo(10, "A"), _novo(11, "B")]
    infos = {10: InfoLoja(10, tags=("Open World",)), 11: InfoLoja(11, tags=("Open World",))}
    sem = _indicar(jogos, infos)
    assert [i.nome for i in sem] == ["A", "B"]
    com = _indicar(jogos, infos, recusas={"steam:10": 1})
    assert [i.nome for i in com] == ["B", "A"]
    assert com[1].pontos == sem[0].pontos * 0.5


def test_variedade_no_maximo_dois_com_a_mesma_primeira_tag():
    jogos = [_novo(10, "Mundo 1"), _novo(11, "Mundo 2"), _novo(12, "Mundo 3"), _novo(13, "Escolhas")]
    infos = {
        10: InfoLoja(10, tags=("Open World", "Western", "Story Rich")),
        11: InfoLoja(11, tags=("Open World", "Western")),
        12: InfoLoja(12, tags=("Open World", "Story Rich")),
        13: InfoLoja(13, tags=("Choices Matter",)),
    }
    r = _indicar(jogos, infos)
    frente = r[: CFG.fala_max]
    assert sum(1 for i in frente if i.info.tags[0] == "Open World") == 2
    assert "Escolhas" in [i.nome for i in frente]
    assert [i.nome for i in r] == ["Mundo 1", "Mundo 3", "Escolhas", "Mundo 2"]


def test_hoje_poe_um_parado_em_segundo():
    parado = Jogo("steam:30", "Hollow Knight", appid=30, minutos=10 * 60, ultima_vez=AGORA - 90 * DIA)
    jogos = [_novo(10, "A"), _novo(11, "B"), parado]
    infos = {10: InfoLoja(10, tags=("Open World",)), 11: InfoLoja(11, tags=("Adventure",))}
    r = _indicar(jogos, infos, pedido=Pedido("hoje"))
    assert [i.nome for i in r] == ["A", "Hollow Knight", "B"]
    assert r[1].origem == "parado" and r[1].chave == "steam:30"
    assert r[1].motivo == "você tem 10 h e parou há 3 meses"
    # indicado há pouco não volta
    r = _indicar(jogos, infos, pedido=Pedido("hoje"), recentes={"steam:30"})
    assert [i.origem for i in r] == ["biblioteca", "biblioteca"]
    # sem candidato novo, o parado vem sozinho
    assert [i.nome for i in _indicar([parado], {}, pedido=Pedido("hoje"))] == ["Hollow Knight"]


def test_coop_filtra_pelas_categorias():
    jogos = [_novo(10, "Online"), _novo(11, "Sofá"), _novo(12, "Solo"), _novo(13, "Sem info")]
    infos = {
        10: InfoLoja(10, categorias=("Single-player", "Online Co-op")),
        11: InfoLoja(11, categorias=("Shared/Split Screen Co-op",)),
        12: InfoLoja(12, categorias=("Single-player",)),
    }
    dois = _indicar(jogos, infos, pedido=Pedido("coop", jogadores=2))
    assert {i.nome for i in dois} == {"Online", "Sofá"}
    quatro = _indicar(jogos, infos, pedido=Pedido("coop", jogadores=4))
    assert [i.nome for i in quatro] == ["Online"]


def test_horas_filtra_pelo_hltb():
    jogos = [_novo(10, "Curto"), _novo(11, "Longo"), _novo(12, "Sem HLTB"),
             _novo(13, "HLTB da loja")]
    duracoes = {"steam:10": Duracao(principal=8), "steam:11": Duracao(principal=40)}
    infos = {13: InfoLoja(13, hltb=Duracao(principal=9.5))}
    r = _indicar(jogos, infos, duracoes=duracoes, pedido=Pedido("biblioteca", horas=10))
    assert {i.nome for i in r} == {"Curto", "HLTB da loja"}


def test_parecido_usa_so_o_jogo_x():
    jogos = [_novo(10, "Faroeste"), _novo(11, "Escolhas")]
    infos = {10: InfoLoja(10, tags=("Western",)), 11: InfoLoja(11, tags=("Choices Matter",))}
    r = _indicar(jogos, infos, parecido=DET, pedido=Pedido("hoje"))
    assert [i.nome for i in r] == ["Escolhas", "Faroeste"]
    assert r[0].motivo == "tem Choices Matter, como Detroit: Become Human"


def test_pesos_tag_do_seed():
    jogos = [_novo(10, "Terror"), _novo(11, "Faroeste")]
    infos = {10: InfoLoja(10, tags=("Horror",)), 11: InfoLoja(11, tags=("Western",))}
    r = _indicar(jogos, infos, pesos_tag={"horror": 5.0})
    assert [i.nome for i in r] == ["Terror", "Faroeste"]


def test_motivo_cita_estudio_serie_ou_favorito_em_uma_frase():
    jogos = [
        _novo(10, "Heavy Rain", desenvolvedores=("Quantic Dream",)),
        _novo(11, "Red Dead Redemption", franquias=("Red Dead",)),
        _novo(12, "Outro faroeste"),
        _novo(13, "Mundo aberto ruim"),
    ]
    infos = {
        10: InfoLoja(10),
        11: InfoLoja(11, tags=("Western",)),
        12: InfoLoja(12, tags=("Western", "Open World", "Indie")),
        13: InfoLoja(13, tags=("Open World",), proton="silver"),
    }
    r = {i.nome: i.motivo for i in _indicar(jogos, infos)}
    assert r["Heavy Rain"] == "é do mesmo estúdio do Detroit: Become Human, que você jogou 16 h"
    assert r["Red Dead Redemption"] == "é da série Red Dead"
    assert r["Outro faroeste"] == "tem Western e Open World, como Red Dead Redemption 2"
    assert r["Mundo aberto ruim"] == "tem Open World, como Red Dead Redemption 2, mas no Linux roda prata"
    assert all(_frase_unica(m) for m in r.values())


def test_motivo_parado_e_novo():
    parado = Jogo("steam:30", "Hollow Knight", appid=30, minutos=12 * 60, ultima_vez=AGORA - 40 * DIA)
    ind = Indicacao("Hollow Knight", "parado", "", chave="steam:30",
                    info=InfoLoja(30, proton="bronze"))
    m = motivo(ind, [RDR], jogo=parado, agora=AGORA, ultima_conquista="Falso Cavaleiro")
    assert m == ("você tem 12 h e parou há 40 dias, a última conquista foi Falso Cavaleiro, "
                 "mas no Linux roda bronze")
    novo = Indicacao("Hades", "novo", "Roguelike de ação na mitologia grega. O herói foge do inferno.")
    assert motivo(novo, []) == "Roguelike de ação na mitologia grega"
    assert motivo(Indicacao("X", "biblioteca", ""), []) == "está na sua biblioteca e você ainda não abriu"


def test_quanto_falta():
    j = Jogo("steam:1", "Elden Ring", appid=1, minutos=20 * 60)
    assert quanto_falta(j, None) == "não sei a duração de Elden Ring"
    assert quanto_falta(j, Duracao(principal=None, extra=90)) == "não sei a duração de Elden Ring"
    assert quanto_falta(j, Duracao(principal=55.5)) == (
        "faltam umas 36 h da história principal de Elden Ring (dura 56 h e você jogou 20 h)")
    assert quanto_falta(j, Duracao(principal=12)) == (
        "você já jogou 20 h de Elden Ring, mais que as 12 h da história principal")
    novo = Jogo("steam:2", "Inside", appid=2, minutos=0)
    assert quanto_falta(novo, Duracao(principal=3.5)) == "a história principal de Inside dura umas 3,5 h"


def test_cabe():
    jogos = [
        Jogo("steam:1", "Quase", minutos=30 * 60),
        Jogo("steam:2", "Curto", minutos=0),
        Jogo("steam:3", "Longo", minutos=0),
        Jogo("steam:4", "Zerado", minutos=0),
        Jogo("steam:5", "Oculto", minutos=0, oculto_steam=True),
        Jogo("steam:6", "Sem HLTB", minutos=0),
        Jogo("steam:7", "Passou", minutos=50 * 60),
    ]
    duracoes = {
        "steam:1": Duracao(principal=38), "steam:2": Duracao(principal=4), "steam:3": Duracao(principal=60),
        "steam:4": Duracao(principal=2), "steam:5": Duracao(principal=2), "steam:7": Duracao(principal=40),
    }
    st = {"steam:4": StatusJogo("steam:4", "Zerado", status="zerado")}
    assert [j.nome for j in cabe(jogos, st, duracoes, 10)] == ["Quase", "Curto"]
    assert cabe(jogos, st, duracoes, 1) == []

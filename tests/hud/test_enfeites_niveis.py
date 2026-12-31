"""(quarto-vivo, T10) Os enfeites que crescem com o tempo de jogo: a regra, a conta e o ``niveis`` do toml."""

from __future__ import annotations

import json
import math

import pytest
from wired import enfeites_niveis as en
from wired import santuario_generos as sg
from wired.acessorio_regra import Jogo

MIN = (0, 45, 180, 480, 960)
LEGO = Jogo("steam", "990002", "LEGO Inventado")
TAGS = {*(f"nivel-{k}" for k in range(1, 6)), *(f"sobe-{k}" for k in range(1, 5)),
        "parada", "encaixa", "encaixa-3"}


@pytest.fixture
def arq(tmp_path):
    return tmp_path / "estado" / "niveis.json"


def jogar(t: en.TempoDeJogo, id_: str, segundos: int, mono: float = 0.0, passo: int = 1) -> float:
    """``segundos`` de jogo a um poll por ``passo`` s; devolve o mono do fim (com o jogo ainda aberto)."""
    t.passo(id_, mono)
    for _ in range(segundos // passo):
        mono += passo
        t.passo(id_, mono)
    return mono


# ---------------------------------------------------------------- a regra


def test_o_nivel_sai_dos_minutos():
    minutos = (0, 44.9, 45, 179, 180, 480, 960, 99999)
    assert [en.nivel_de(m * 60, MIN) for m in minutos] == [1, 1, 2, 2, 3, 4, 5, 5]
    assert en.nivel_de(-10, MIN) == 1


def test_as_tags_do_nivel():
    assert en.tag_repouso(2) == "nivel-2" and en.tag_sobe(2) == "sobe-2"
    assert en.tag_no_nivel("encaixa", 3, TAGS) == "encaixa-3"
    assert en.tag_no_nivel("encaixa", 2, TAGS) == en.tag_no_nivel("encaixa", None, TAGS) == "encaixa"
    assert en.tags_que_faltam(5, TAGS) == []
    assert en.tags_que_faltam(5, TAGS - {"sobe-2"}) == ["sobe-2"]


# ---------------------------------------------------------------- a conta


def test_primeira_vez_comeca_baixa_e_sobe_um_nivel_por_vez(arq):
    t = en.TempoDeJogo(arq)
    c = en.crescimento(t, "lego", MIN, TAGS)
    assert c.nivel == 1 and not c.falta() and c.daqui_a() == 45 * 60
    mono = jogar(t, "lego", 45 * 60 - 1)
    assert not c.falta() and c.daqui_a() == 1
    t.passo("lego", mono + 1)
    assert c.falta() and c.nivel == 1 and c.daqui_a() == 0   # à vista ainda o de antes: falta tocar o sobe-1
    c.subiu()
    assert c.nivel == 2 and not c.falta()
    assert json.loads(arq.read_text())["ids"]["lego"]["nivel"] == 2


def test_volta_no_dia_seguinte_de_onde_parou(arq):
    t = en.TempoDeJogo(arq)
    mono = jogar(t, "lego", 40 * 60)
    t.passo(None, mono + 1)                      # fechou o jogo: grava
    t2 = en.TempoDeJogo(arq)                     # outro dia, outro processo, o monotônico recomeçou
    assert t2.segundos("lego") == 40 * 60
    c = en.crescimento(t2, "lego", MIN, TAGS)
    assert c.nivel == 1
    jogar(t2, "lego", 5 * 60, mono=3.0)
    assert c.falta()


def test_o_nivel_que_chegou_fora_de_vista_ainda_encaixa_na_volta(arq):
    t = en.TempoDeJogo(arq)
    t.passo(None, jogar(t, "lego", 200 * 60, passo=10) + 1)
    c = en.crescimento(en.TempoDeJogo(arq), "lego", MIN, TAGS)
    assert c.nivel == 1 and c.falta()
    c.subiu()
    assert c.nivel == 2 and c.falta()
    c.subiu()
    assert c.nivel == 3 and not c.falta()


def test_relogio_para_tras_e_buraco_nao_inventam_tempo(arq):
    t = en.TempoDeJogo(arq)
    t.passo("lego", 1000.0)
    t.passo("lego", 1010.0)
    t.passo("lego", 400.0)                       # para trás: soma zero e segue daqui
    assert t.segundos("lego") == 10
    t.passo("lego", 401.0)
    assert t.segundos("lego") == 11
    t.passo("lego", 9000.0)                      # o HUD travou: no máximo a lacuna
    assert t.segundos("lego") == 11 + en.LACUNA_S
    t.passo(None, 9001.0)
    t.passo("lego", 20000.0)                     # o jogo ficou fechado: não conta
    assert t.segundos("lego") == 11 + en.LACUNA_S


@pytest.mark.parametrize("texto", ["", "{", "[]", '{"versao": 9, "ids": {}}', '{"versao": 1}', "\x00\x01"])
def test_arquivo_corrompido_comeca_do_zero_e_guarda_o_ruim(arq, texto):
    arq.parent.mkdir()
    arq.write_text(texto)
    t = en.TempoDeJogo(arq)
    assert t.segundos("lego") == 0 and t.visto("lego") == 1
    t.passo(None, jogar(t, "lego", 60) + 1)
    assert en.TempoDeJogo(arq).segundos("lego") == 60
    assert arq.with_name(arq.name + ".ruim").read_text() == texto


@pytest.mark.parametrize("v", ['{"s": -5}', '{"s": "10"}', '{"s": NaN}', '{"s": true}', "7", '{"s": 1e999}'])
def test_uma_conta_invalida_nao_derruba_as_outras(arq, v):
    arq.parent.mkdir()
    arq.write_text('{"versao": 1, "ids": {"lego": ' + v + ', "fazenda": {"s": 90, "nivel": "x"}}}')
    t = en.TempoDeJogo(arq)
    assert t.segundos("lego") == 0 and t.segundos("fazenda") == 90 and t.visto("fazenda") == 1


def test_grava_pouco_e_nada_sem_jogo(arq, monkeypatch):
    vezes = []
    troca = en.os.replace
    monkeypatch.setattr(en.os, "replace", lambda a, b: (vezes.append(b), troca(a, b)))
    t = en.TempoDeJogo(arq)
    for m in range(600):
        t.passo(None, float(m))
    assert not vezes and not arq.exists()
    jogar(t, "lego", 1000, mono=600.0)
    assert len(vezes) == 3                       # a cada 300 s de jogo
    t.fechar()
    t.fechar()
    assert len(vezes) == 4 and en.TempoDeJogo(arq).segundos("lego") == 1000
    assert [p.name for p in arq.parent.iterdir()] == [arq.name]   # nenhum .tmp para trás


def test_disco_que_falha_nao_derruba_nem_perde_a_conta(tmp_path):
    (tmp_path / "x").write_text("um arquivo onde devia ser a pasta")
    t = en.TempoDeJogo(tmp_path / "x" / "niveis.json")
    jogar(t, "lego", 700)
    t.fechar()
    assert t.segundos("lego") == 700


def test_o_caminho_muda_pela_variavel(tmp_path, monkeypatch):
    monkeypatch.setenv(en.ENV, str(tmp_path / "a.json"))
    assert en.TempoDeJogo().caminho == tmp_path / "a.json"


def test_limites_novos_nao_deixam_acima_do_tempo(arq):
    t = en.TempoDeJogo(arq)
    t.marcar("lego", 5)
    assert en.crescimento(t, "lego", MIN, TAGS).nivel == 1
    assert en.crescimento(t, "lego", MIN[:2], TAGS).nivel == 1


def test_no_ultimo_nivel_para(arq):
    t = en.TempoDeJogo(arq)
    jogar(t, "lego", 960 * 60, passo=20)
    t.marcar("lego", 5)
    c = en.crescimento(t, "lego", MIN, TAGS)
    assert c.nivel == 5 and not c.falta() and c.daqui_a() == math.inf


def test_folha_sem_niveis_ou_incompleta_nao_cresce(arq, caplog):
    t = en.TempoDeJogo(arq)
    assert en.crescimento(t, "lego", (), TAGS) is None
    assert en.crescimento(None, "lego", MIN, TAGS) is None
    assert en.crescimento(t, "lego", MIN, {"parada", "encaixa"}) is None
    assert "nivel-1" in caplog.text


# ---------------------------------------------------------------- o enfeites.toml


def _toml(raiz, extra: str, id_: str = "lego") -> None:
    (raiz / id_).mkdir(parents=True, exist_ok=True)
    (raiz / id_ / sg.ARQUIVO).write_text(
        '[[enfeite]]\nnome = "torre"\nvaga = "chao-esq"\nfolha = "torre.png"\n'
        'caixa = [958, 690, 107, 299]\n' + extra,
        encoding="utf-8")


def test_ler_os_niveis(tmp_path):
    _toml(tmp_path, "niveis = [0, 45, 180]\nalturas = [80, 140, 299]\n")
    d, = sg.ler("lego", tmp_path).defs
    assert d.niveis == (0, 45, 180) and d.alturas == (80, 140, 299)
    assert d.caixa_no_nivel(d.caixa, 1) == (958, 690 + 299 - 80, 107, 80)
    assert d.caixa_no_nivel(d.caixa, 3) == d.caixa_no_nivel(d.caixa, None) == d.caixa


def test_o_toml_de_antes_continua_valido(tmp_path):
    _toml(tmp_path, "")
    d, = sg.ler("lego", tmp_path).defs
    assert d.niveis == () and d.alturas == () and d.caixa_no_nivel(d.caixa, 2) == d.caixa


@pytest.mark.parametrize("ruim", ["niveis = [0]", "niveis = [5, 10]", "niveis = [0, 10, 10]", "niveis = 3",
                                  'niveis = [0, "a"]', "niveis = [0, nan]", "niveis = [0, inf]",
                                  "niveis = [0, 10]\nalturas = [80]", "niveis = [0, 10]\nalturas = [0, 9]"])
def test_niveis_ruins_so_tiram_o_crescer(tmp_path, caplog, ruim):
    _toml(tmp_path, ruim + "\n")
    d, = sg.ler("lego", tmp_path).defs
    assert d.nome == "torre" and d.niveis == () and "sem crescer" in caplog.text


# ---------------------------------------------------------------- o jogo aberto conta


def test_o_jogo_aberto_conta_so_se_algum_enfeite_cresce(tmp_path, arq):
    raiz = tmp_path / "generos"
    _toml(raiz, "niveis = [0, 45]\n")
    t = en.TempoDeJogo(arq)
    ej = sg.EnfeitesDoJogo(raiz=raiz, tempo=t)
    for m in range(66):
        ej.atualizar([LEGO], float(m))
    assert t.segundos("lego") == 60              # os 5 s do debounce não contam
    for m in range(66, 80):
        ej.atualizar([], float(m))
    assert 60 <= t.segundos("lego") <= 63 and arq.exists()

    _toml(raiz, "")
    arq2 = arq.with_name("outro.json")
    t2 = en.TempoDeJogo(arq2)
    ej2 = sg.EnfeitesDoJogo(raiz=raiz, tempo=t2)
    for m in range(400):
        ej2.atualizar([LEGO], float(m))
    t2.fechar()
    assert t2.segundos("lego") == 0 and not arq2.exists()


def test_sem_a_conta_nada_e_gravado(tmp_path, monkeypatch):
    monkeypatch.setenv(en.ENV, str(tmp_path / "n.json"))
    raiz = tmp_path / "generos"
    _toml(raiz, "niveis = [0, 45]\n")
    ej = sg.EnfeitesDoJogo(raiz=raiz)
    for m in range(400):
        ej.atualizar([LEGO], float(m))
    assert not (tmp_path / "n.json").exists()

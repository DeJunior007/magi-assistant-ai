"""Condessa companhia (A1): um bom dia por dia (b3) e o nome certo do jogo (b6)."""

from __future__ import annotations

import json
import struct
import time

import gamerhud
from wired import condessa_estado
from wired.reacoes import atividade
from wired.reacoes.atividade import Atividade


def em(h: float, dia: int = 5) -> float:
    return time.mktime((2026, 3, dia, 0, 0, 0, 0, 0, -1)) + h * 3600


def test_um_bom_dia_por_dia_com_o_hud_reabrindo(tmp_path):
    """Os dois módulos na mesma pasta, o HUD abrindo 4 vezes por dia: um bom dia em cada."""
    novo, comum = tmp_path / atividade.ESTADO_FILE.name, tmp_path / condessa_estado.ESTADO_FILE.name
    assert novo != comum
    bons = 0
    for dia in (5, 6, 7):
        for h in (8, 11, 15, 22):
            a = Atividade(novo)
            bons += a.evento(em(h, dia), "faixa")
            condessa_estado.gravar(condessa_estado.Estado(), "hud", None, comum, em(h, dia))
            bons += a.evento(em(h + 0.5, dia), "jogo")
    assert bons == 3


def test_migra_a_data_do_arquivo_antigo(tmp_path):
    (tmp_path / atividade.ANTIGO).write_text(json.dumps({"ultimo": em(9), "dia": "2026-03-05"}))
    a = Atividade(tmp_path / atividade.ESTADO_FILE.name)
    assert a.parado_s(em(10)) == 3600
    assert not a.evento(em(10), "clique") and a.evento(em(8, 6), "clique")


def test_migra_do_registro_quando_o_antigo_ja_foi_pisado(tmp_path):
    (tmp_path / atividade.ANTIGO).write_text(json.dumps({"atividade": "acordada", "t": em(10)}))
    linhas = [{"t": em(8), "chave": "bom_dia"}, {"t": em(9), "chave": "hot"}, {"t": em(8, 20), "chave": "bom_dia"}]
    (tmp_path / atividade.REGISTRO).write_text("\n".join(json.dumps(x) for x in linhas) + "\n{quebrada")
    novo = tmp_path / atividade.ESTADO_FILE.name
    assert not Atividade(novo).evento(em(10), "clique")  # o de data futura não vale
    assert Atividade(tmp_path / "outro.json").evento(em(10), "clique")  # só o arquivo do HUD migra


def _atalhos(raiz, jogos):
    pasta = raiz / "userdata" / "1" / "config"
    pasta.mkdir(parents=True)
    b = b"\x00shortcuts\x00"
    for i, (appid, nome) in enumerate(jogos):
        b += b"\x00%d\x00\x02appid\x00" % i + struct.pack("<I", appid)
        b += (b"\x01AppName\x00" + nome.encode() + b"\x00" if nome else b"") + b"\x01Exe\x00x\x00\x08"
    (pasta / "shortcuts.vdf").write_bytes(b + b"\x08\x08")


def test_nome_do_jogo_de_fora_da_steam(tmp_path, monkeypatch):
    _atalhos(tmp_path, [(3430692954, "Jogo de Exemplo"), (7, None), (8, "Outro Título")])
    monkeypatch.setattr(gamerhud, "STEAM_ROOT", str(tmp_path))
    monkeypatch.setattr(gamerhud, "_steam_names", {})
    assert gamerhud.steam_game_name("3430692954") == "JOGO DE EXEMPLO"
    assert gamerhud.steam_game_name("8") == "OUTRO TÍTULO"
    assert gamerhud.steam_game_name("7") == "Jogo"  # sem nome no atalho: não pega o do vizinho
    assert gamerhud.steam_game_name("99") == "Jogo"

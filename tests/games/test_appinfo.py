"""CA-I49: ``parse_binary_vdf`` com tabela de strings (DSJ4), ``ler_appinfo`` v29 e coleções."""

from __future__ import annotations

import json
import struct

import pytest

from magi.core.steam_local import parse_binary_vdf
from magi.games.appinfo import AppinfoFormatError, ler_appinfo
from magi.games.colecoes import ARQUIVO, ler_colecoes
from tests.games.vdf_fixture import Int64, Tabela, UInt64, appinfo_v29, common, kv


def test_vdf_com_tabela_de_strings_e_int64():
    tabela = Tabela()
    d = {"a": {"b": "c", "n": -5, "grande": Int64(-(2**40)), "u": UInt64(2**63), "f": 1.5}, "b": "x"}
    data = kv(d, tabela)
    assert parse_binary_vdf(data, tabela.strings) == d
    with pytest.raises(ValueError):
        parse_binary_vdf(data, [])  # chave fora da tabela


def test_vdf_antigo_sem_tabela():
    assert parse_binary_vdf(kv({"a": {"b": "c", "n": -5}})) == {"a": {"b": "c", "n": -5}}
    assert parse_binary_vdf(kv({"t": Int64(-1)})) == {"t": -1}


def test_appinfo_v29_so_o_game(tmp_path):
    path = tmp_path / "appinfo.vdf"
    path.write_bytes(appinfo_v29({
        10: common("Jogo Exemplo", "Game", devs=("Estúdio A", "Estúdio B"), franquias=("Série X",)),
        11: common("Jogo Exemplo - Trilha", "DLC", devs=("Estúdio A",)),
        12: common("Ferramenta Exemplo", "Tool"),
    }))
    apps = ler_appinfo(path)
    assert set(apps) == {10, 11, 12}
    games = [a for a in apps.values() if a.tipo == "game"]
    assert len(games) == 1
    g = games[0]
    assert (g.appid, g.nome, g.desenvolvedores, g.franquias) == (
        10, "Jogo Exemplo", ("Estúdio A", "Estúdio B"), ("Série X",))
    assert apps[11].tipo == "dlc" and apps[12].tipo == "tool"


def test_appinfo_magic_errado(tmp_path):
    path = tmp_path / "appinfo.vdf"
    path.write_bytes(appinfo_v29({10: common("A", "game")}, magic=0x07564428))
    with pytest.raises(AppinfoFormatError, match="0x07564428"):
        ler_appinfo(path)
    path.write_bytes(b"\x00" * 4)
    with pytest.raises(AppinfoFormatError):
        ler_appinfo(path)


def test_appinfo_app_quebrado_e_pulado(tmp_path):
    bom = appinfo_v29({10: common("A", "game"), 11: common("B", "game")})
    # estraga o KV do 1º app (tipo desconhecido logo depois dos 60 bytes de cabeçalho)
    ruim = bytearray(bom)
    ruim[16 + 8 + 60] = 0x55
    path = tmp_path / "appinfo.vdf"
    path.write_bytes(bytes(ruim))
    assert set(ler_appinfo(path)) == {11}
    # offset da tabela apontando para fora do arquivo
    path.write_bytes(bom[:4] + struct.pack("<I", 1) + struct.pack("<q", len(bom) + 99) + bom[16:])
    with pytest.raises(AppinfoFormatError):
        ler_appinfo(path)


def _cloud(conta, pares):
    d = conta / "config" / "cloudstorage"
    d.mkdir(parents=True)
    (d / ARQUIVO).write_text(json.dumps(pares), encoding="utf-8")


def test_colecoes(tmp_path):
    conta = tmp_path / "userdata" / "0"
    _cloud(conta, [
        ["user-collections.favorite", {"key": "user-collections.favorite",
                                       "value": json.dumps({"id": "favorite", "added": [10, 20, 30],
                                                            "removed": [30]})}],
        ["user-collections.hidden", {"value": json.dumps({"id": "hidden", "added": [40]})}],
        ["user-collections.uc-xyz", {"value": json.dumps({"added": [99]})}],
        ["outra-coisa", {"value": "não é json"}],
    ])
    c = ler_colecoes(conta)
    assert c.favoritos == {10, 20} and c.ocultos == {40}


def test_colecoes_ausente_ou_quebrada(tmp_path):
    assert ler_colecoes(tmp_path / "nada") == ler_colecoes(tmp_path / "nada2")
    assert not ler_colecoes(tmp_path / "nada").favoritos
    conta = tmp_path / "c"
    (conta / "config" / "cloudstorage").mkdir(parents=True)
    (conta / "config" / "cloudstorage" / ARQUIVO).write_text("{quebrado", encoding="utf-8")
    assert not ler_colecoes(conta).ocultos
    apagada = tmp_path / "d"
    _cloud(apagada, [["user-collections.hidden", {"is_deleted": True, "value": json.dumps({"added": [1]})}]])
    assert not ler_colecoes(apagada).ocultos

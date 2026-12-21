"""Jogo fora da Steam (umu, Proton avulso): o nome do MangoHud vira ``Jogo("avulso")`` e o gênero vem da
correção local por nome (specs/condessa-acessorios/jogo-avulso.md). Nada de rede."""
from __future__ import annotations

import types

import pytest
from wired import acessorio_hud as ah
from wired import acessorio_regra, integration
from wired import santuario_generos as sg
from wired import santuario_telas as st
from wired.acessorio_loja import DESLIGAR, Loja, ler_correcoes, ler_correcoes_nome
from wired.acessorio_regra import AVULSO, Jogo, Seletor, compacto, consultar, jogos_do_estado
from wired.emulador import Emulacao

MANGO = "SILVERPALACECLIENT WIN64 SHIPPING"   # o nome que o MangoHud dá ao SilverPalaceClient-Win64-Shipping.exe
SILVER = Jogo(AVULSO, None, MANGO)


@pytest.fixture
def correcoes(tmp_path):
    p = tmp_path / "acessorios.toml"
    p.write_text(
        'desligar = ["730"]\n'
        "[appid]\n"
        '"413150" = "fazenda"\n'
        "[nome]\n"
        'silverpalace = "jrpg"\n'
        '"Silver Palace Online" = "rpg"\n'   # mais longa: vence a de cima
        'lancador = "desligar"\n'
        'invalido = "nao-existe"\n',
        encoding="utf-8")
    return p


@pytest.fixture
def loja(tmp_path, correcoes):
    return Loja(cache=tmp_path / "cache.json", correcoes=correcoes, rede=False)


def test_compacto():
    assert compacto(MANGO) == "silverpalaceclientwin64shipping"
    assert compacto("Pokémon™ Ação: 2") == "pokemonacao2"


def test_jogos_do_estado_avulso_so_sem_steam_e_sem_emulador():
    assert jogos_do_estado(None, None, MANGO) == [SILVER]
    assert jogos_do_estado(None, None, "  ") == [] and jogos_do_estado(None, None, None) == []
    assert jogos_do_estado(("10", "QUALQUER"), None, MANGO) == [Jogo("steam", "10", "QUALQUER")]
    emu = Emulacao("ryujinx", False)
    assert [j.fonte for j in jogos_do_estado(None, emu, "RYUJINX")] == ["emulador"]   # o nome é o do emulador
    assert SILVER.chave == (AVULSO, MANGO)


def test_correcoes_por_nome(correcoes):
    nomes = ler_correcoes_nome(correcoes)
    assert nomes == {"silverpalace": "jrpg", "silverpalaceonline": "rpg", "lancador": DESLIGAR}
    assert ler_correcoes(correcoes) == {"413150": "fazenda", "730": DESLIGAR}   # o [appid] segue igual


def test_loja_correcao_nome_pelo_prefixo_mais_longo(loja):
    assert loja.correcao_nome(MANGO) == "jrpg"
    assert loja.correcao_nome("SILVER PALACE ONLINE CLIENT") == "rpg"
    assert loja.correcao_nome("LANCADOR X") == DESLIGAR
    assert loja.correcao_nome("OUTRO JOGO") is None and loja.correcao_nome("") is None


def test_consultar(loja):
    assert consultar(loja, SILVER) == ("jrpg", None)
    assert consultar(None, SILVER) == (None, None)
    assert consultar(loja, Jogo("minecraft", None, "MINECRAFT")) == (None, None)
    assert consultar(types.SimpleNamespace(), SILVER) == (None, None)   # loja antiga, sem correcao_nome


def test_seletor_avulso_com_e_sem_correcao(loja):
    sel = Seletor(loja, entrar=0, sair=0)
    assert sel.escolha_crua(SILVER) == "jrpg"
    assert sel.escolha_crua(Jogo(AVULSO, None, "LANCADOR X")) is None
    assert sel.escolha_crua(Jogo(AVULSO, None, "OUTRO JOGO")) is None   # sem correção, nada inventado


def test_enfeites_do_avulso(loja, tmp_path):
    ej = sg.EnfeitesDoJogo(loja, entrar=0, sair=0, raiz=tmp_path, tem_pasta=lambda i: i == "jrpg")
    (tmp_path / "jrpg").mkdir()
    (tmp_path / "jrpg" / sg.ARQUIVO).write_text("", encoding="utf-8")
    assert ej.atualizar([SILVER], 0.0) == "jrpg"


def test_telas_do_avulso_sem_capturas(loja):
    assert st.JogoDasTelas(loja, entrar=0, sair=0).atualizar([SILVER], 0.0) == (None, "jrpg")


class _Ator:
    def tem_arte(self, id_):
        return id_ == "jrpg"

    def definir_acessorio(self, id_):
        self.acessorio = id_

    def definir_visual(self, fn=None):
        self.visual = fn


def test_set_jogo_usa_o_nome_do_mangohud_sem_steam(loja):
    acc = ah.Acessorios(_Ator(), loja=loja, visuais={})
    w = types.SimpleNamespace(acessorios=acc, _jogo_debounce=acessorio_regra.Debounce(), _game=MANGO)
    integration.WiredUI.set_jogo(w, None, None, mono=0.0)
    assert integration.WiredUI.set_jogo(w, None, None, mono=5.0).acessorio == "jrpg"
    assert w._jogo_debounce.atual == "jogo"
    # com um jogo da Steam aberto, o nome do poll é o da Steam: nada de avulso
    w2 = types.SimpleNamespace(acessorios=ah.Acessorios(_Ator(), loja=loja, visuais={}),
                               _jogo_debounce=acessorio_regra.Debounce(), _game="QUALQUER")
    integration.WiredUI.set_jogo(w2, ("10", "QUALQUER"), None, mono=0.0)
    assert integration.WiredUI.set_jogo(w2, ("10", "QUALQUER"), None, mono=5.0) is None

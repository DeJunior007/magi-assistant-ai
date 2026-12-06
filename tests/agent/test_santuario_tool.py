"""Ferramenta ``santuario_tema`` (specs/santuario-pecas §12.6): grava a escolha que o HUD vigia."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from magi.agent.tools import santuario as st
from magi.common.contracts import TurnContext, WakeSource

CTX = TurnContext(satellite="local", source=WakeSource.PTT, started_at=datetime(2026, 1, 1, tzinfo=UTC))
RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def pc(tmp_path, monkeypatch):
    mod = st.carregar_pecas()
    monkeypatch.setenv(mod.ENV_ESCOLHA, str(tmp_path / "estado" / "escolha.json"))
    monkeypatch.setenv(mod.ENV_DIR, str(tmp_path / "santuario"))
    monkeypatch.setenv("MAGI_CONFIG", str(tmp_path / "nao.toml"))
    monkeypatch.delenv(mod.ENV_TEMA, raising=False)
    temas = {"fundo": ["base", "teste-ceu"], "cenario": ["base", "teste-jardim", "torre-a", "torre-b"],
             "graficos": ["base"]}
    monkeypatch.setattr(mod, "temas_da_camada", lambda c, pastas=None: temas[c])
    return mod


def tool(pgrep: int = 0) -> st.SantuarioTemaTool:
    return st.SantuarioTemaTool(runner=lambda argv: pgrep)


async def pedir(camada: str, tema: str, pgrep: int = 0):
    return await tool(pgrep).run({"camada": camada, "tema": tema}, CTX)


def gravado(pc) -> dict | None:
    p = pc.escolha_path()
    return json.loads(p.read_text()) if p.exists() else None


async def test_grava_so_a_camada_pedida(pc):
    pc.gravar_escolha("fundo", "teste-ceu")
    r = await pedir("cenario", "teste-jardim")
    assert r.ok and "cenário" in r.speech and "teste-jardim" in r.speech
    assert gravado(pc) == {"fundo": "teste-ceu", "cenario": "teste-jardim"}
    assert [p.name for p in pc.escolha_path().parent.iterdir()] == ["escolha.json"]  # sem temporário


@pytest.mark.parametrize("dito", ["Teste Jardim", "TESTE-JARDIM", "téste jardim", "teste"])
async def test_nome_como_ele_fala(pc, dito):
    assert (await pedir("Cenário", dito)).ok
    assert gravado(pc) == {"cenario": "teste-jardim"}


@pytest.mark.parametrize("dito", ["base", "o de sempre", "normal", "padrão"])
async def test_volta_ao_de_sempre(pc, dito):
    pc.gravar_escolha("fundo", "teste-ceu")
    r = await pedir("fundo", dito)
    assert r.ok and "o de sempre" in r.speech and gravado(pc) == {"fundo": "base"}


@pytest.mark.parametrize("dito", ["inventado", "../teste-jardim/x", "torre", "teste-ceu", "!!"])
async def test_nome_que_nao_existe_diz_quais_ha(pc, dito):
    r = await pedir("cenario", dito)  # "torre" casa com dois; "teste-ceu" só existe no fundo
    assert not r.ok and gravado(pc) is None
    assert "o de sempre, teste-jardim, torre-a e torre-b" in r.speech


async def test_so_a_base_e_listar(pc):
    r = await pedir("graficos", "inventado")
    assert not r.ok and "Só há o de sempre" in r.speech
    r = await pedir("fundo", "")
    assert r.ok and "o de sempre e teste-ceu" in r.speech and gravado(pc) is None


@pytest.mark.parametrize("camada", ["", "parede"])
async def test_sem_camada_pergunta(pc, camada):
    r = await pedir(camada, "teste-ceu")
    assert not r.ok and r.speech == st.SAY_QUAL_CAMADA and gravado(pc) is None


async def test_hud_fechado_ja_e_esse_e_pgrep_quebrado(pc):
    r = await pedir("fundo", "teste-ceu", pgrep=1)
    assert r.ok and "quando o HUD abrir" in r.speech and gravado(pc) == {"fundo": "teste-ceu"}
    assert "já é" in (await pedir("fundo", "teste-ceu")).speech
    assert "quando o HUD abrir" not in (await pedir("fundo", "base", pgrep=127)).speech


async def test_falhas_nao_derrubam_o_turno(pc, monkeypatch):
    def quebra(*_a):
        raise OSError("disco")
    monkeypatch.setattr(pc, "gravar_escolha", quebra)
    assert (await pedir("fundo", "teste-ceu")).speech == st.SAY_FALHOU
    monkeypatch.setattr(st, "carregar_pecas", lambda: quebra())
    assert (await pedir("fundo", "teste-ceu")).speech == st.SAY_SEM_HUD


async def test_com_o_tema_do_jogo_ativo_ela_nao_troca(pc):
    jg = st.carregar_jogo()
    jg.gravar_ativo({"fundo": "teste-ceu"})  # o HUD (este processo, vivo) diz que o tema do jogo vale
    try:
        r = await pedir("cenario", "teste-jardim")
        assert not r.ok and r.speech == st.SAY_JOGO_ATIVO and gravado(pc) is None
        assert (await pedir("cenario", "")).ok  # dizer quais há continua
    finally:
        jg.gravar_ativo(None)
    r = await pedir("cenario", "teste-jardim")  # o jogo fechou: volta ao normal
    assert r.ok and gravado(pc) == {"cenario": "teste-jardim"}


async def test_tema_de_jogo_so_com_o_jogo(pc):
    """Pedro, 2026-12-05: "só com o jogo". O tema que um jogo pede ela nem lista nem escolhe."""
    jogo = pc.pastas_temas()[0].parent / "jogos" / "990001"
    jogo.mkdir(parents=True)
    (jogo / "santuario.toml").write_text('cenario = "teste-jardim"\n', encoding="utf-8")
    r = await pedir("cenario", "teste jardim")
    assert not r.ok and "só vale com ele aberto" in r.speech and gravado(pc) is None
    assert "o de sempre, torre-a e torre-b" in r.speech
    r = await pedir("cenario", "")
    assert r.ok and "teste-jardim" not in r.speech
    assert (await pedir("cenario", "torre-a")).ok and gravado(pc) == {"cenario": "torre-a"}


def test_nao_puxa_o_qt_para_o_nucleo():
    codigo = ("import sys; from magi.agent.tools.santuario import carregar_pecas, carregar_jogo; "
              "pc = carregar_pecas(); pc.temas_da_camada('fundo'); carregar_jogo().ativo(); "
              "carregar_jogo().temas_de_jogo(); "
              "print([m for m in ('PySide6', 'numpy', 'PIL') if m in sys.modules])")
    out = subprocess.run([sys.executable, "-B", "-c", codigo], cwd=RAIZ, capture_output=True, text=True,
                         timeout=60, check=True)
    assert out.stdout.strip() == "[]"

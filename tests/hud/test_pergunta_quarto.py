"""A pergunta dela com botões no HUD do quarto (leva 3, P1), com a caixa e o mouse reais."""
import time

import pytest
from PySide6.QtCore import QPointF

from .test_companhia_hud import SIZE, clicar, hud  # noqa: F401
from .test_conversa_quarto import andar, conv, opcao  # noqa: F401

ASK = {"id": "a1", "text": "Quer um som pra acompanhar o Dead Cells?", "yes": "Quero", "no": "Agora não",
       "ttl": 60.0}


@pytest.fixture
def perg(hud, conv, monkeypatch):  # noqa: F811
    """Com jogo aberto e ela falando a pergunta, como às 10:46 de 2026-12-31."""
    monkeypatch.setattr(hud, "jogando", lambda: True)
    hud.enviados = []
    monkeypatch.setattr(hud.bridge, "send_cmd", lambda nome, args=None: hud.enviados.append((nome, args)))
    hud.wired.magui_state = "speaking"
    hud.bridge.subtitle.emit(ASK["text"], "")
    hud.bridge.ask.emit(dict(ASK))
    return conv.pergunta


@pytest.mark.parametrize(("botao", "v"), [(0, "yes"), (1, "no")])
def test_botao_com_jogo_aberto(hud, conv, perg, botao, v):  # noqa: F811
    c = hud.wired.main.caixa
    assert perg.no_ar and conv.aberta and c._planta.rotulos == ("Quero", "Agora não")
    conv.tick(time.monotonic())
    assert conv.aberta  # nem o jogo nem a voz dela fecham
    opcao(hud, botao)
    assert hud.enviados == [("answer", {"id": "a1", "v": v})]
    andar(hud)
    assert not c.viva and not perg.no_ar
    hud.wired.snap.caption = ASK["text"]
    assert hud.wired.main._balao_quer(hud.wired.snap) is None  # o balão não repete a pergunta
    hud.wired.snap.caption = "Pronto, tá tocando Numb."
    assert hud.wired.main._balao_quer(hud.wired.snap) == "texto"


def test_fora_some_sem_fala_e_sem_recusa(hud, conv, perg):  # noqa: F811
    andar(hud)
    clicar(hud, QPointF(20, 20))
    assert hud.enviados == [("answer", {"id": "a1", "v": "skip"})] and not conv.aberta
    assert hud.gestos == []


def test_sem_resposta_some_calada(hud, conv, perg):  # noqa: F811
    hud.adiante += 61
    conv.tick(time.monotonic())
    assert not conv.aberta and hud.enviados == [] and perg.msg is None


def test_respondida_por_voz_some(hud, conv, perg):  # noqa: F811
    hud.bridge.askEnd.emit("outra")
    assert conv.aberta
    hud.bridge.askEnd.emit("a1")
    assert not conv.aberta and hud.enviados == []


def test_outra_fala_pega_a_vez_e_a_pergunta_volta(hud, conv, perg):  # noqa: F811
    hud.bridge.subtitle.emit("A GPU tá em 90 graus.", "")
    assert not conv.aberta and perg.msg is not None
    andar(hud)
    conv.tick(time.monotonic())
    assert not conv.aberta  # ela ainda fala
    hud.wired.magui_state = "sleeping"
    hud.wired.snap.caption = None
    hud.wired.main.balao_visivel = lambda snap: False
    conv.tick(time.monotonic())
    assert conv.aberta and perg.no_ar


def test_espera_o_hud_dar_para_ver(hud, conv, perg, monkeypatch):  # noqa: F811
    hud.bridge.askEnd.emit("a1")
    andar(hud)
    monkeypatch.setattr(hud, "a_vista", lambda: False)
    hud.bridge.ask.emit(dict(ASK, id="a2"))
    assert not perg.no_ar
    monkeypatch.setattr(hud, "a_vista", lambda: True)
    hud.abertura = object()
    conv.tick(time.monotonic())
    assert not perg.no_ar
    hud.abertura = None
    conv.tick(time.monotonic())
    assert perg.no_ar


def test_nucleo_caiu_some(hud, conv, perg):  # noqa: F811
    hud.on_bridge_connected(False)
    assert perg.msg is None and not conv.aberta


def test_parada_nao_gasta_quadro(hud, conv, perg):  # noqa: F811
    """Com jogo aberto, a caixa pronta não pede quadro nenhum."""
    andar(hud, 9.0)
    c = hud.wired.main.caixa
    assert c.fase == "aberta" and c.prazo(time.monotonic()) == float("inf")
    assert not c.avancar(time.monotonic())

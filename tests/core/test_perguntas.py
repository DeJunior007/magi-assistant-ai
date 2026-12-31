"""Perguntas dela com botão no HUD e o "sim" que acontece (condessa-companhia, leva 3: P1 e P2)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import pytest
from keyring.errors import NoKeyringError

from magi.common.contracts import (
    ActionRequest,
    ActionResult,
    AskEndMsg,
    AskMsg,
    Intent,
    SubtitleMsg,
    TurnContext,
    WakeSource,
)
from magi.core.actions import spotify_mpris as sm
from magi.core.actions.spotify_api import SAY_LOGIN, SpotifyAuthError
from magi.core.music import retomar as rt
from magi.core.music.pick import MusicPicker
from magi.core.proactive.sink import SAY_DECLINED, SAY_FAILED, Offer, ProactiveSink


class Hud:
    def __init__(self) -> None:
        self.msgs: list[Any] = []

    async def send(self, msg: Any) -> None:
        self.msgs.append(msg)

    def de(self, tipo: type) -> list[Any]:
        return [m for m in self.msgs if isinstance(m, tipo)]


class Relogio:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t

    async def dormir(self, s: float) -> None:
        self.t += s
        await asyncio.sleep(0)


async def _ok() -> ActionResult:
    return ActionResult(ok=True, speech="Feito.")


async def _gira() -> None:
    for _ in range(10):
        await asyncio.sleep(0)


def _sink() -> tuple[ProactiveSink, Hud, Relogio]:
    hud, rel = Hud(), Relogio()
    return ProactiveSink(hud, clock=rel), hud, rel


async def test_so_na_tela_tambem_tem_botao() -> None:
    sink, hud, _ = _sink()  # sem satélite: só a tela
    await sink.deliver("music", "Quer um som?", offer=Offer(accept=_ok))
    ask = hud.de(AskMsg)[0]
    assert [type(m) for m in hud.msgs] == [SubtitleMsg, AskMsg]
    assert sink.responder(ask.id, "yes")
    await _gira()
    assert [m.text for m in hud.de(SubtitleMsg)] == ["Quer um som?", "Feito."]
    assert hud.de(AskEndMsg) == [AskEndMsg(ask.id)]


async def test_aviso_sem_oferta_nao_tem_botao() -> None:
    sink, hud, _ = _sink()
    await sink.deliver("x", "Só um aviso.")
    assert hud.de(AskMsg) == []


async def test_velha_vencida_e_resposta_estranha_nao_fazem_nada() -> None:
    sink, hud, rel = _sink()
    feitos: list[str] = []

    def oferta(nome: str) -> Offer:
        async def aceitar() -> ActionResult:
            feitos.append(nome)
            return ActionResult(ok=True, speech="")
        return Offer(accept=aceitar)

    await sink.deliver("a", "Primeira?", offer=oferta("a"))
    await sink.deliver("b", "Segunda?", offer=oferta("b"))
    a, b = hud.de(AskMsg)
    assert not sink.responder(a.id, "yes") and not sink.responder("inventado", "yes")
    assert not sink.responder(b.id, "talvez")
    rel.t += 62  # o clique no último segundo do HUD ainda vale
    assert sink.responder(b.id, "yes") and not sink.responder(b.id, "yes")
    await sink.deliver("c", "Terceira?", offer=oferta("c"))
    rel.t += 64
    assert not sink.responder(hud.de(AskMsg)[2].id, "yes")
    await _gira()
    assert feitos == ["b"]


async def test_o_sim_que_falha_diz_a_verdade_e_o_nao_recusa() -> None:
    sink, hud, _ = _sink()
    recusas: list[int] = []

    async def quebra() -> ActionResult:
        raise RuntimeError("boom")

    for v, dito in (("yes", SAY_FAILED), ("no", SAY_DECLINED)):
        await sink.deliver("x", "Quer?", offer=Offer(accept=quebra, decline=lambda: recusas.append(1)))
        sink.responder(hud.de(AskMsg)[-1].id, v)
        await _gira()
        assert hud.de(SubtitleMsg)[-1].text == dito
    assert recusas == [1]


async def test_acao_perigosa_vira_outra_pergunta() -> None:
    sink, hud, _ = _sink()
    rodou: list[ActionRequest] = []
    ctx = TurnContext(satellite="", source=WakeSource.WAKE, started_at=None)  # type: ignore[arg-type]
    req = ActionRequest(Intent("autofix.apply"), ctx, confirmed=True)

    async def pede() -> ActionResult:
        return ActionResult(ok=True, speech="Aplico?", needs_confirmation=True, dangerous=True,
                            on_confirm=req)

    async def executar(r: ActionRequest) -> ActionResult:
        rodou.append(r)
        return ActionResult(ok=True, speech="Apliquei.")

    sink.executar = executar
    await sink.deliver("autofix", "Quer aplicar?", offer=Offer(accept=pede))
    sink.responder(hud.de(AskMsg)[0].id, "yes")
    await _gira()
    segunda = hud.de(AskMsg)[1]
    assert (segunda.text, segunda.yes) == ("Aplico?", "Confirmo") and rodou == []
    sink.responder(segunda.id, "yes")
    await _gira()
    assert rodou == [req] and hud.de(SubtitleMsg)[-1].text == "Apliquei."


async def test_retirar_some_com_os_botoes_e_com_a_da_fila() -> None:
    sink, hud, _ = _sink()
    o = Offer(accept=_ok)
    await sink.deliver("x", "Confirma?", offer=o)
    sink.retirar(o)
    await _gira()
    assert hud.de(AskEndMsg) and not sink.responder(hud.de(AskMsg)[0].id, "yes")

    class Ocupado:
        in_call, falas = False, 0

        async def announce(self, *_a: Any, **_k: Any) -> bool:
            Ocupado.falas += 1
            return False

    sink = ProactiveSink(hud, lambda: [Ocupado()], sleep=lambda _s: asyncio.sleep(0))
    await sink.deliver("x", "Confirma?", offer=o)
    await _gira()
    sink.retirar(o)
    await sink.drain()
    assert Ocupado.falas and len(hud.de(AskMsg)) == 1
    await sink.aclose()


# ---------------------------------------------------------------------------------------------
# P2: sem login do Spotify, o que ele ouvia por último
# ---------------------------------------------------------------------------------------------


class Player:
    """O Spotify de mentira: toca depois de ``plays`` pedidos; ``sobe``: consultas que falham antes."""

    def __init__(self, *, abre: bool = True, plays: int = 1, sobe: int = 0, titulo: str = "Numb") -> None:
        self.abre, self.plays, self.sobe, self.titulo = abre, plays, sobe, titulo
        self.pedidos = 0

    async def ensure_running(self) -> bool:
        return self.abre

    async def is_running(self) -> bool:
        return True

    async def play(self) -> None:
        self.pedidos += 1
        if self.sobe > 0:
            raise sm.MprisError("org.freedesktop.DBus.Error.UnknownObject")

    async def state(self) -> sm.PlayerState:
        if self.sobe > 0:
            self.sobe -= 1
            raise sm.MprisError("org.freedesktop.DBus.Error.UnknownObject")
        tocando = self.pedidos >= self.plays
        return sm.PlayerState("Playing" if tocando else "Paused", title=self.titulo,
                              artists=("Linkin Park",) if self.titulo else ())


@pytest.mark.parametrize(
    ("player", "ok", "fala"),
    [
        (Player(), True, "Pronto, tá tocando Numb, de Linkin Park."),
        (Player(plays=2, sobe=3), True, "Pronto, tá tocando Numb, de Linkin Park."),
        (Player(titulo=""), True, rt.SAY_TOCANDO),
        (Player(abre=False), False, rt.SAY_NAO_ABRIU),
        (Player(plays=99), False, rt.SAY_NAO_TOCOU),
    ],
)
async def test_retomar_so_diz_que_tocou_se_tocou(player: Player, ok: bool, fala: str) -> None:
    rel = Relogio()
    r = await rt.retomar(player, dormir=rel.dormir, clock=rel)
    assert (r.ok, r.speech) == (ok, fala)
    assert rel.t - 100.0 <= rt.ESPERA_S + rt.PASSO_S and player.pedidos <= 5


class Api:
    market = "BR"

    def __init__(self, erro: Callable[[], Exception]) -> None:
        self.erro = erro

    async def get(self, *_a: Any, **_k: Any) -> dict[str, Any]:
        raise self.erro()

    search = get


@pytest.mark.parametrize("erro", [lambda: SpotifyAuthError("sem conta"), lambda: NoKeyringError("x")])
async def test_picker_sem_login_usa_a_saida_da_oferta(erro: Callable[[], Exception]) -> None:
    picker = MusicPicker(Player(), Api(erro))  # type: ignore[arg-type]
    assert (await picker.pick()).speech == SAY_LOGIN  # "coloca uma boa" segue pedindo o login
    assert (await picker.pick(sem_login=_ok)).speech == "Feito."

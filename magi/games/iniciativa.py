"""Iniciativa de jogo: lembrete de parado e pergunta de zerado (spec §17.8, RL.21, D22, D26). Dono: IL6.5.

Brecha: ``brecha_apos_fechar_s`` depois de fechar um jogo, ou quando a Steam abre com o PC ligado há
≥ 10 min. Sai se tem jogo aberto, call, ou se a cota do dia (``game_iniciativa``, DSJ8) acabou.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable
from datetime import date

from magi.common.contracts import ActionResult
from magi.core.game_context import GameEvent
from magi.core.proactive.sink import Offer, Outcome, Priority, ProactiveSink
from magi.core.steam_local import Achievement
from magi.games.config import GamesConfig
from magi.games.tipos import IniciativaRepo, Jogo, StatusRepo, chave_local, chave_steam

FINAL_RE = re.compile(
    r"final|ending|epílogo|epilogue|credits|créditos|zer(ou|ar)|beat the game"
    r"|finish(ed)? the (game|story)|complete(d)? the (game|story)",
    re.IGNORECASE,
)

log = logging.getLogger(__name__)

KIND = "jogo"  # kind do ProactiveSink.deliver


class IniciativaJogos:
    """``escolher_parado``: (jogo, gancho) do parado da vez ou ``None``; ``conquistas_novas(appid,
    since, at)``: conquistas desbloqueadas na sessão; ``marcar_zerado``/``abrir``: aceites da
    ``Offer``; ``status``: ``StatusRepo`` para não perguntar de jogo já ``zerado`` (``None`` = não
    confere); ``dormir``: espera injetável (testes passam uma falsa)."""

    def __init__(
        self,
        sink: ProactiveSink,
        repo: IniciativaRepo,
        cfg: GamesConfig,
        agora: Callable[[], float],
        jogo_aberto: Callable[[], bool],
        escolher_parado: Callable[[], Awaitable[tuple[Jogo, str] | None]],
        conquistas_novas: Callable[[int, float, float], list[Achievement]],
        marcar_zerado: Callable[[Jogo], Awaitable[None]],
        abrir: Callable[[Jogo], Awaitable[ActionResult]],
        status: StatusRepo | None = None,
        dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._sink = sink
        self._repo = repo
        self._cfg = cfg
        self._agora = agora
        self._jogo_aberto = jogo_aberto
        self._escolher_parado = escolher_parado
        self._conquistas_novas = conquistas_novas
        self._marcar_zerado = marcar_zerado
        self._abrir = abrir
        self._status = status
        self._dormir = dormir
        self._lock = asyncio.Lock()
        self._ultimo: Jogo | None = None
        # (jogo, conquista de final) da última sessão fechada, à espera da pergunta de zerado
        self._final: tuple[Jogo, Achievement] | None = None

    @property
    def ultimo(self) -> Jogo | None:
        """Último jogo lembrado ou perguntado (alvo do "esquece esse jogo")."""
        return self._ultimo

    async def on_game(self, event: GameEvent) -> None:
        """Ouvinte do ``GameWatcher``: no ``closed``, guarda o jogo e as conquistas novas, espera a
        brecha e chama ``tentar("fechou")``."""
        if not self._cfg.enabled or event.kind != "closed":
            return
        g = event.game
        jogo = Jogo(
            chave=chave_steam(g.appid) if g.appid is not None else chave_local(g.name),
            nome=g.name,
            appid=g.appid,
        )
        self._final = None
        if g.appid is not None:
            try:
                novas = self._conquistas_novas(g.appid, g.since, event.at)
            except Exception:
                log.exception("não consegui ler as conquistas de %s", g.name)
                novas = []
            final = next((a for a in novas if _e_final(a)), None)
            if final is not None:
                self._final = (jogo, final)
        await self._dormir(self._cfg.brecha_apos_fechar_s)
        await self.tentar("fechou")

    async def on_steam_aberta(self) -> None:
        """Chamado pela montagem quando a Steam abre com o PC ligado há ≥ 10 min."""
        if self._cfg.enabled:
            await self.tentar("steam")

    async def tentar(self, motivo: str) -> bool:
        """Tenta uma fala (``motivo``: ``"fechou"`` ou ``"steam"``); ``True`` se entregou."""
        if not self._cfg.enabled:
            return False
        async with self._lock:  # dois fechamentos seguidos não furam a cota
            por_que = await self._bloqueio()
            if por_que is not None:
                log.info("iniciativa de jogo (%s): nada, %s", motivo, por_que)
                return False
            fala = await self._pergunta_zerado() or await self._lembrete_parado()
            if fala is None:
                log.info("iniciativa de jogo (%s): nada a dizer", motivo)
                return False
            tipo, jogo, texto, offer = fala
            out = await self._sink.deliver(KIND, texto, None, Priority.VOICE, offer=offer)
            # conta para a cota mesmo se caiu para legenda (D26, DSJ8)
            await self._repo.registrar(tipo, jogo.chave, self._agora())
            self._ultimo = jogo
            log.info(
                "iniciativa de jogo (%s): %s de %s (%s)",
                motivo, tipo, jogo.nome, "voz" if out is Outcome.QUEUED else "tela",
            )
            return True

    async def _bloqueio(self) -> str | None:
        if self._jogo_aberto():
            return "jogo aberto"
        in_call = self._sink.in_call
        if in_call() if callable(in_call) else in_call:
            return "em call"
        hoje = date.fromtimestamp(self._agora())
        if await self._repo.no_dia(hoje) >= self._cfg.cota_dia:
            return "cota do dia"
        return None

    async def _pergunta_zerado(self) -> tuple[str, Jogo, str, Offer] | None:
        if self._final is None:
            return None
        jogo, conquista = self._final
        self._final = None  # uma pergunta por sessão
        if self._status is not None:
            s = await self._status.get(jogo.chave)
            if s is not None and s.status == "zerado":
                return None

        async def aceitar() -> ActionResult:
            await self._marcar_zerado(jogo)
            return ActionResult(ok=True, speech=f"Marquei {jogo.nome} como zerado.")

        texto = f"Vi a conquista {conquista.name} em {jogo.nome}. Zerou? Marco como zerado?"
        return "zerado", jogo, texto, Offer(accept=aceitar, sim="Marca", nao="Ainda não")

    async def _lembrete_parado(self) -> tuple[str, Jogo, str, Offer] | None:
        escolha = await self._escolher_parado()
        if escolha is None:
            return None
        jogo, gancho = escolha
        ultima = await self._repo.ultima(jogo.chave)
        if ultima is not None and self._agora() - ultima < self._cfg.pausa_jogo_dias * 86400:
            log.info("iniciativa de jogo: %s lembrado há menos de %d dias", jogo.nome,
                     self._cfg.pausa_jogo_dias)
            return None

        async def aceitar() -> ActionResult:
            return await self._abrir(jogo)

        texto = f"{jogo.nome}: {gancho}. Bora voltar?"
        return "parado", jogo, texto, Offer(accept=aceitar, sim="Bora")


def _e_final(a: Achievement) -> bool:
    return bool(FINAL_RE.search(a.name) or FINAL_RE.search(a.desc))

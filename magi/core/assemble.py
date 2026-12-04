"""Montagem do núcleo a partir da ``Config`` (tarefa 1.19, R3.3).

``assemble(config, hud)`` liga as peças prontas e devolve um ``Core`` com o ``TurnDeps``:

- provedores (``magi.providers.registry.Registry``) sobre um ``SwitchBudget``: começa nulo
  (permissivo) e troca para o ``MonthlyBudget`` (3.2) quando o Postgres responde;
- Postgres: migração com a dimensão dos embeddings da config, ``CorrectionsRepo``, ``CostsRepo`` e
  ``TasteRepo`` (gosto do Spotify importado em segundo plano se a tabela estiver vazia, 2.3);
- ``SteamCatalog`` → ``LocalRouter``; ``HintedStt`` (dica com jogos e correções);
  ``Corrections`` (corretor + ``correction.fix``); ações de jogos, HUD, sistema e Spotify;
  ``PhraseSpeaker`` com cache em ``[paths].cache_dir/tts``;
- proatividade (5.3, 5.4, 6.10): ``ProactiveSink`` + ``AlertMonitor`` (``[alerts]``) + ``NewsDelivery``
  (``[news.delivery]``, só com Postgres) + ``MusicSuggester`` (ouvinte do ``GameWatcher``,
  ``[music] suggest``), ligados aos satélites
  por ``Core.start_proactive`` depois que o serviço Wyoming sobe; o aviso de 80% do orçamento
  passa pelo monitor (fala fora de call, só tela em call).

Degradação (nada derruba a partida; cada aviso sai uma vez, no log e em ``Core.warnings``):

- Postgres fora → correções só em memória (valem até reiniciar) e orçamento permissivo sem
  registro;
- provedor sem chave (ou tarefa não configurada) → STT e/ou TTS indisponíveis: o turno responde
  "não peguei" ou só com a legenda no HUD;
- agente (``GraphAgent`` + ferramentas de sistema) sem chave → perguntas respondem "ainda não
  sei fazer isso".

Os parâmetros com padrão (``providers``, ``open_db``, ``catalog``, ``handlers``, ``agent``) são os
pontos de injeção dos testes, que não abrem nem mudam nada real.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import shutil
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from magi.common.config import Config, ConfigError
from magi.common.contracts import (
    ActionHandler,
    ActionRegistry,
    Agent,
    Budget,
    BudgetStatus,
    CardLevel,
    CardMsg,
    Correction,
    CorrectionsRepo,
    GameCatalog,
    HudSink,
    IntentId,
    ProviderTask,
    SubtitleMsg,
    Usage,
)
from magi.core import actions, i18n
from magi.core.actions import falas, games, hud, spotify_mpris, system
from magi.core.corrections import Corrections
from magi.core.corrections import handlers as correction_handlers
from magi.core.proactive.alerts import STATE_FILE as ALERTS_STATE_FILE
from magi.core.proactive.alerts import AlertMonitor, AlertsConfig
from magi.core.proactive.news import DeliveryConfig, NewsDelivery
from magi.core.proactive.sink import ProactiveSink, Targets
from magi.core.turn import TurnDeps
from magi.learning import intent_action as learning_voice

log = logging.getLogger(__name__)

DB_TIMEOUT_S = 3


# ---------------------------------------------------------------------------------------------
# Orçamento
# ---------------------------------------------------------------------------------------------


class NullBudget:
    """``Budget`` permissivo e sem registro: usado enquanto não há Postgres."""

    def __init__(self, cap_usd: float = 0.0) -> None:
        self.cap_usd = cap_usd

    async def ensure_allowed(self, task: ProviderTask) -> None:
        return None

    async def record(self, usage: Usage) -> None:
        log.debug("gasto não registrado (sem banco): %s", usage)

    async def status(self) -> BudgetStatus:
        return BudgetStatus(spent_usd=0.0, cap_usd=self.cap_usd)

    async def set_cap(self, usd: float) -> None:
        self.cap_usd = usd


class SwitchBudget:
    """``Budget`` que delega a ``inner``. Ponto de troca: o registro de provedores nasce com ele
    antes do banco, e ``use()`` liga o orçamento real (``MonthlyBudget``) quando o banco sobe."""

    def __init__(self, inner: Budget) -> None:
        self.inner = inner

    def use(self, inner: Budget) -> None:
        self.inner = inner

    async def ensure_allowed(self, task: ProviderTask) -> None:
        await self.inner.ensure_allowed(task)

    async def record(self, usage: Usage) -> None:
        await self.inner.record(usage)

    async def status(self) -> BudgetStatus:
        return await self.inner.status()

    async def set_cap(self, usd: float) -> None:
        await self.inner.set_cap(usd)


# ---------------------------------------------------------------------------------------------
# Banco
# ---------------------------------------------------------------------------------------------


class CostsStore(Protocol):
    async def add(self, usage: Usage, at: Any) -> int: ...

    async def month_total(self, year: int, month: int) -> float: ...


@dataclass
class Repos:
    """Repositórios Postgres abertos. ``close`` fecha a conexão."""

    corrections: CorrectionsRepo
    costs: CostsStore
    close: Callable[[], Awaitable[None]]
    taste: Any = None  # magi.memory.taste_repo.TasteRepo (tarefa 2.3)
    news: Any = None  # ``NewsRepo`` (``PgNewsRepo``) para a entrega de notícias (6.10)
    music_signals: Any = None  # magi.memory.music_signals_repo.MusicSignalsRepo (tarefa 2.4)
    memories: Any = None  # magi.memory.memories_repo.PgMemoriesRepo (tarefa 4.1)
    turns: Any = None  # magi.memory.memories_repo.PgTurnsRepo (histórico local, 4.1)
    mood_events: Any = None  # magi.memory.mood.PgMoodEventsRepo (humor, 4.3)
    help: Any = None  # magi.memory.help.PgHelpLogRepo (ajuda no jogo, 4.5)
    profile: Any = None  # magi.memory.profile.PgProfileRepo (perfil e estilo, 4.2)
    vocab: Any = None  # magi.memory.profile.PgVocabRepo (gírias/nomes para a dica do STT, 4.2)
    conn: Any = None  # magi.memory.conn.SerialConn compartilhada (Learning Mode, LM1.3/LM1.4)


class MemoryCorrectionsRepo:
    """``CorrectionsRepo`` em memória: o "não, eu falei X" funciona sem banco, sem persistir."""

    def __init__(self) -> None:
        self._rows: dict[str, Correction] = {}
        self._next = 1

    async def add(self, heard: str, correct: str) -> Correction:
        key = heard.casefold()
        old = self._rows.get(key)
        if old is None:
            old = Correction(heard, correct, id=self._next)
            self._next += 1
        row = dataclasses.replace(old, heard=heard, correct=correct, created_at=datetime.now(UTC))
        self._rows[key] = row
        return row

    async def all(self) -> list[Correction]:
        return list(self._rows.values())

    async def bump(self, correction_id: int) -> None:
        for k, c in self._rows.items():
            if c.id == correction_id:
                self._rows[k] = dataclasses.replace(c, uses=c.uses + 1)

    async def delete(self, correction_id: int) -> None:
        self._rows = {k: c for k, c in self._rows.items() if c.id != correction_id}


OpenDb = Callable[[Config, "int | None", "int | None"], Awaitable[Repos]]


async def open_postgres(config: Config, memories_dim: int | None, news_dim: int | None) -> Repos:
    """Migra (dimensões dos embeddings da config; ``None`` = padrão) e abre a conexão do núcleo."""
    import psycopg

    from magi.memory.conn import SerialConn
    from magi.memory.corrections_repo import CorrectionsRepo
    from magi.memory.costs_repo import CostsRepo
    from magi.memory.help import PgHelpLogRepo
    from magi.memory.memories_repo import PgMemoriesRepo, PgTurnsRepo
    from magi.memory.migrate import migrate
    from magi.memory.music_signals_repo import MusicSignalsRepo
    from magi.memory.profile import PgProfileRepo, PgVocabRepo
    from magi.memory.taste_repo import TasteRepo

    dsn = config.database.dsn

    def _migrate() -> list[str]:
        with psycopg.connect(dsn, connect_timeout=DB_TIMEOUT_S) as conn:
            return migrate(conn, memories_dim=memories_dim, news_dim=news_dim)

    applied = await asyncio.to_thread(_migrate)
    if applied:
        log.info("migrações aplicadas: %s", ", ".join(applied))
    from magi.memory.mood import PgMoodEventsRepo
    from magi.news.repo import PgNewsRepo

    raw = await psycopg.AsyncConnection.connect(dsn, autocommit=True, connect_timeout=DB_TIMEOUT_S)
    conn = SerialConn(raw)  # repositórios compartilham a conexão: transações em fila
    return Repos(
        corrections=CorrectionsRepo(conn), costs=CostsRepo(conn), close=conn.close,
        taste=TasteRepo(conn), news=PgNewsRepo(conn), music_signals=MusicSignalsRepo(conn),
        memories=PgMemoriesRepo(conn), turns=PgTurnsRepo(conn), mood_events=PgMoodEventsRepo(conn),
        help=PgHelpLogRepo(conn), profile=PgProfileRepo(conn), vocab=PgVocabRepo(conn), conn=conn,
    )


# ---------------------------------------------------------------------------------------------
# Ações
# ---------------------------------------------------------------------------------------------

HandlerFactory = Callable[[GameCatalog, HudSink, Corrections | None], list[ActionHandler]]


def default_handlers(
    catalog: GameCatalog, hud_sink: HudSink, corrections: Corrections | None
) -> list[ActionHandler]:
    """Ações reais: jogos (1.9), HUD (1.10), volume/RGB (1.11), Spotify (2.1), sinais de música
    (2.4), comentários de música (R4.1) e correção (1.6). Construir não toca em nada: cada módulo
    só abre D-Bus/Pulse/OpenRGB ao executar. O ``MusicSignals`` (sem banco até o ``assemble`` ligar
    o repo) marca o que o ``play_query`` toca como escolha da Magui."""
    from magi.core.actions.spotify_api import SpotifyApi, make_play_query
    from magi.core.music import pick, signals
    from magi.news import feedback as news_feedback

    mpris = spotify_mpris.SpotifyMpris()
    music = signals.MusicSignals(mpris)
    found = [
        *games.handlers(catalog),
        *hud.handlers(hud_sink),
        *system.handlers(),
        *spotify_mpris.handlers(mpris, play_query=make_play_query(mpris, on_play=music.mark_picked)),
        *signals.handlers(music),
        *pick.handlers(pick.MusicPicker(mpris, SpotifyApi(), music)),
        *news_feedback.handlers(),
        *falas.handlers(),
    ]
    if corrections is not None:
        found += correction_handlers(corrections)
    return found


AgentFactory = Callable[..., Agent]  # (providers, registry, self_model, *, game=None)


def default_agent(
    providers: Any, registry: ActionRegistry, self_model: Any = None, *, game: Callable[[], Any] | None = None
) -> Agent:
    """``GraphAgent`` (3.4) com as ferramentas de sistema e de mídia (3.5) sobre o registro de
    ações, a pesquisa (3.8, se ``[tasks.search]`` existir), a visão (3.7, ``screenshot`` sobre
    ``providers.vision()``) e, com a ficha (3.9, ``SelfModel``), a ferramenta ``self_info`` e a
    seção "Sobre você" no prompt. ``game``: jogo aberto como ``GameContext`` (1.21)."""
    from magi.agent.graph import GraphAgent
    from magi.agent.self_model import SelfInfoTool
    from magi.agent.tools.media import media_tools
    from magi.agent.tools.santuario import santuario_tools
    from magi.agent.tools.search import search_tools
    from magi.agent.tools.system import system_tools
    from magi.agent.tools.tv import tv_tools
    from magi.agent.tools.vision import vision_tools
    from magi.core.actions.tv import tv_actions_de
    from magi.core.espera import EsperaCfg

    user = getattr(getattr(providers, "config", None), "raw", None) or {}
    name = str((user.get("user") or {}).get("name") or "") if isinstance(user, dict) else ""
    tools: list[Any] = [
        *system_tools(registry),
        *media_tools(registry),
        *search_tools(providers, private_terms=(name,) if name else ()),
        *vision_tools(providers),
        *santuario_tools(),
    ]
    handles = getattr(registry, "handles", None)
    if callable(handles) and handles(IntentId.TV_POWER_ON.value):  # ``[casa]`` ligado (C2.2)
        tools += tv_tools(registry, tv_actions_de(registry))
    paralelo = EsperaCfg.from_raw(user.get("espera") if isinstance(user, dict) else None).ferramentas_paralelo
    if self_model is None:
        return GraphAgent(providers, tools, game=game, ferramentas_paralelo=paralelo)
    tools.append(SelfInfoTool(self_model))
    self_model.tools = tuple(t.spec for t in tools)
    return GraphAgent(
        providers, tools, game=game, about=self_model.about_section, ferramentas_paralelo=paralelo
    )


# ---------------------------------------------------------------------------------------------
# Montagem
# ---------------------------------------------------------------------------------------------


@dataclass
class Core:
    """Núcleo montado. ``deps`` vai para o ``CoreService``; ``aclose()`` ao parar."""

    deps: TurnDeps
    budget: SwitchBudget
    providers: Any = None
    catalog: GameCatalog | None = None
    corrections: Corrections | None = None
    repos: Repos | None = None
    proactive: ProactiveSink | None = None
    alerts: AlertMonitor | None = None
    news: NewsDelivery | None = None
    warnings: list[str] = field(default_factory=list)
    tasks: list[asyncio.Task[Any]] = field(default_factory=list)  # tarefas de fundo (gosto, 2.3)
    music: Any = None  # magi.core.music.signals.MusicSignals (2.4); observa em ``start_proactive``
    music_task: asyncio.Task[Any] | None = None
    self_model: Any = None  # magi.agent.self_model.SelfModel (3.9): ficha viva da Magui
    memory: Any = None  # magi.memory.memories_repo.MemoryStore (4.1)
    news_query: Any = None  # magi.agent.tools.news.NewsQuery (6.12): "novidades?" e news_query
    mood: Any = None  # magi.memory.mood.MoodTracker (4.3)
    help: Any = None  # magi.memory.help.HelpTracker (4.5): degrau da ajuda no jogo
    steam: Any = None  # magi.core.steam_local.SteamLocal: horas e conquistas lidas do disco
    profile: Any = None  # magi.memory.profile.ProfileUpdater (4.2): perfil 1×/dia + vocab do STT
    game: Any = None  # magi.core.game_context.GameWatcher (1.21): jogo aberto; varre em ``start_proactive``
    game_task: asyncio.Task[Any] | None = None
    news_feedback: Any = None  # magi.news.feedback.NewsFeedback (6.11): ``cfg`` trocada na recarga (1.22)
    autofix: Any = None  # magi.maintenance.autofix.Autofix: autoconserto com o Claude Code
    casa: Any = None  # magi.core.actions.tv.TvActions (C2.2): aquece o elo em ``start_proactive``
    ayanami: Any = None  # magi.elo.pc.NoPc (ayanami-central Y6.2): só com ``[ayanami]``
    jogos: Any = None  # magi.games.servico.ServicoJogos (ideias-assistente IL6.6): só com ``[games]``
    _brain_args: tuple | None = None  # (config, catalog, agent) para ``revive``
    _revived_at: float = -1e9

    async def revive(self) -> bool:
        """Keyring trancado na subida deixou STT/TTS/agente de fora: relê as chaves e remonta o que
        faltou. No máximo a cada ``REVIVE_EVERY_S``. ``True`` se algo voltou."""
        missing = self.deps.stt is None or self.deps.speaker is None or self.deps.agent is None
        now = time.monotonic()
        if not missing or self.providers is None or self._brain_args is None \
                or now - self._revived_at < REVIVE_EVERY_S:
            return False
        self._revived_at = now
        refresh = getattr(self.providers, "refresh_unreadable", None)
        if refresh is None or not refresh():
            return False
        before = (self.deps.stt, self.deps.speaker, self.deps.agent)
        await _wire_brain(self, *self._brain_args)
        back = [n for n, a, b in zip(("STT", "TTS", "agente"), before,
                                     (self.deps.stt, self.deps.speaker, self.deps.agent), strict=True)
                if a is None and b is not None]
        if back:
            log.info("chaves relidas do keyring: %s de volta", ", ".join(back))
        return bool(back)

    def warn(self, msg: str) -> None:
        if msg not in self.warnings:
            self.warnings.append(msg)
            log.warning("%s", msg)

    def start_proactive(self, targets: Targets) -> None:
        """Liga a entrega proativa aos satélites do serviço e inicia alertas (5.3), notícias (6.10)
        a observação do Spotify para os sinais de música (2.4) e a do jogo aberto (1.21)."""
        if self.proactive is not None:
            self.proactive.targets = targets
        if self.alerts is not None:
            self.alerts.start()
        if self.news is not None:
            self.news.start()
        if self.music is not None and self.music_task is None:
            self.music_task = asyncio.create_task(self.music.run())
            self.tasks.append(self.music_task)
        if self.game is not None and self.game_task is None:
            self.game_task = asyncio.create_task(self.game.run())
            self.tasks.append(self.game_task)
        if self.casa is not None:  # catálogo das TVs para o roteador (C2.2); nunca levanta
            self.tasks.append(asyncio.create_task(self.casa.aquecer(), name="casa-aquecer"))
        if self.deps.prewarm is not None:  # clientes HTTP prontos já na subida (1.23)
            self.tasks.append(asyncio.create_task(self.deps.prewarm(), name="prewarm"))

    async def aclose(self) -> None:
        if self.news is not None:
            await self.news.aclose()
        if self.alerts is not None:
            await self.alerts.aclose()
        if self.proactive is not None:
            await self.proactive.aclose()
        speaker = self.deps.speaker
        if speaker is not None and hasattr(speaker, "aclose"):
            await speaker.aclose()
        if self.casa is not None:
            await self.casa.aclose()
        if self.ayanami is not None:
            await self.ayanami.aclose()
        for task in self.tasks:
            task.cancel()
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)
            self.tasks.clear()
        if self.repos is not None:
            try:
                await self.repos.close()
            except Exception:
                log.exception("erro ao fechar o banco")
            self.repos = None


def _budget_warner(hud_sink: HudSink) -> Callable[[BudgetStatus], Awaitable[None]]:
    async def warn(status: BudgetStatus) -> None:
        pct = round(status.fraction * 100)
        text = f"Gasto do mês em {pct}% do teto (US$ {status.spent_usd:.2f} de {status.cap_usd:.2f})."
        log.warning("%s", text)
        text = i18n.tr(text)
        await hud_sink.send(CardMsg(CardLevel.ALTA, text))
        await hud_sink.send(SubtitleMsg(text))

    return warn


def _has_key(providers: Any, task: str) -> str | None:
    """``None`` se a tarefa tem provedor com chave; senão o motivo."""
    cfg: Config = providers.config
    t = cfg.tasks.get(task)
    if t is None:
        return f"tarefa '{task}' não está em [tasks]"
    if providers.pool(t.provider).available() == 0:
        return f"sem chave para '{t.provider}' no keyring (magi-keys add <nome>)"
    return None


def _dims(providers: Any) -> tuple[int | None, int | None]:
    """Dimensões dos vetores (memórias, notícias) a partir da config; ``None`` = padrão."""
    out: list[int | None] = []
    for task in (ProviderTask.EMBEDDINGS, ProviderTask.NEWS):
        try:
            known = task.value in providers.config.tasks
            out.append(int(providers.embeddings(task).dimensions) if known else None)
        except Exception as e:
            log.debug("dimensão de %s indisponível: %s", task, e)
            out.append(None)
    return out[0], out[1]


def utterance_saver(config: Config) -> Any:
    """``[debug] save_audio = true`` (1.26): WAV de cada fala do STT em ``<cache>/utterances``."""
    debug = config.raw.get("debug") or {}
    if not isinstance(debug, dict) or debug.get("save_audio") is not True:
        return None
    from magi.core.utterance import UtteranceSaver

    saver = UtteranceSaver(config.paths.cache_dir / "utterances", max_files=int(debug.get("max_files", 50)))
    log.info("[debug] save_audio ligado: falas em %s", saver.directory)
    return saver


async def assemble(
    config: Config,
    hud_sink: HudSink,
    *,
    providers: Callable[[Config, Budget], Any] | None = None,
    open_db: OpenDb | None = open_postgres,
    catalog: GameCatalog | None = None,
    handlers: HandlerFactory = default_handlers,
    agent: AgentFactory | None = default_agent,
) -> Core:
    """Monta o núcleo. Nunca levanta por peça faltando: avisa e degrada."""
    speech_cfg = config.raw.get("speech") or {}
    i18n.configure(speech_cfg.get("language", i18n.DEFAULT))
    i18n.configure_listen(speech_cfg.get("listen"))
    i18n.configure_aula(None)
    budget = SwitchBudget(NullBudget(config.budget.monthly_usd))
    core = Core(deps=TurnDeps(save_audio=utterance_saver(config)), budget=budget)
    _espera(config, core)

    # Provedores
    try:
        if providers is None:
            from magi.providers.registry import Registry

            providers = Registry
        core.providers = providers(config, budget)
    except Exception as e:
        core.warn(f"provedores indisponíveis: {e}")

    # Proatividade: fila de avisos e alertas (R15.1, R15.2); o monitor só roda em ``start_proactive``
    core.proactive = ProactiveSink(hud_sink)
    try:
        alerts_cfg = AlertsConfig.from_raw(config.raw.get("alerts"))
    except ConfigError as e:
        core.warn(f"{e}; alertas com os padrões")
        alerts_cfg = AlertsConfig()
    if alerts_cfg.enabled:
        core.alerts = AlertMonitor(
            core.proactive, alerts_cfg, budget=budget, state_path=config.paths.data_dir / ALERTS_STATE_FILE
        )
    on_warn = core.alerts.check_cost if core.alerts is not None else _budget_warner(hud_sink)
    core.autofix = _autofix(core, config)

    # Banco: migração, correções, custos e orçamento real
    if open_db is not None:
        memories_dim, news_dim = _dims(core.providers) if core.providers is not None else (None, None)
        try:
            core.repos = await open_db(config, memories_dim, news_dim)
        except Exception as e:
            core.warn(
                f"Postgres indisponível ({config.database.dsn.rsplit('@', 1)[-1]}): {type(e).__name__}: {e}; "
                "seguindo com correções só em memória e orçamento sem registro"
            )
    if core.repos is not None and core.repos.taste is not None:
        # Gosto do Spotify (R8.2): na primeira configuração e depois 1×/dia, em segundo plano (2.4).
        from magi.core.music.import_taste import STATE_FILE, refresh_loop

        state = config.paths.data_dir / STATE_FILE
        core.tasks.append(asyncio.create_task(refresh_loop(core.repos.taste, state)))
    if core.repos is not None:
        from magi.core.budget import MonthlyBudget

        try:
            budget.use(MonthlyBudget.from_config(config, core.repos.costs, on_warn=on_warn))
        except Exception as e:
            core.warn(f"orçamento real indisponível: {e}; seguindo permissivo")
    _wire_news(core, config)
    core.corrections = Corrections(core.repos.corrections if core.repos else MemoryCorrectionsRepo())

    # Catálogo, roteador e ações
    from magi.core.router import LocalRouter

    if catalog is None:
        from magi.core.catalog import SteamCatalog, custom_games

        game_raw = config.raw.get("game") if isinstance(config.raw, dict) else None
        custom = game_raw.get("custom") if isinstance(game_raw, dict) else None
        catalog = SteamCatalog(custom=custom_games(custom))
        from magi.core.steam_local import SteamLocal

        core.steam = SteamLocal()  # só com o catálogo real (testes passam um catálogo dublê)
    core.catalog = catalog
    core.game = _game_watcher(config, catalog)
    core.deps.jogo = _jogo_aberto(core.game)
    core.deps.router = LocalRouter(catalog)
    core.deps.corrector = core.corrections
    found = handlers(catalog, hud_sink, core.corrections)
    found = _wire_casa(core, config, found)  # TVs pela magi-casa (ayanami-central C2.2)
    _wire_ayanami(core, config)  # elo do PC com a Ayanami (ayanami-central Y6.2)
    found = _wire_celular(core, config, found)  # "pareia o celular" (ayanami-central Y6.6b)
    found = _wire_memory_store(core, found)
    found = _wire_mood(core, config, hud_sink, found)
    found = _wire_news_query(core, found)
    found = _wire_jogos(core, config, found)  # biblioteca de jogos (ideias-assistente IL6.6)
    if core.autofix is not None:
        from magi.maintenance.autofix import AutofixHandler

        found = [*found, AutofixHandler(core.autofix)]
    core.self_model = _self_model(core, config)
    if not any(IntentId.HELP.value in h.intents for h in found):
        from magi.agent.self_model import HelpHandler

        found = [*found, HelpHandler(core.self_model)]
    found = learning_voice.wire(config, core.deps, found,  # "modo aula"/"end session" (LM1.4)
                                topics=_learning_topics(core, config))  # tema da aula (LM1.8)
    core.deps.actions = actions.Registry(found)
    core.self_model.registry = core.deps.actions
    _wire_music(core, found)
    _wire_pick(core, config, found)
    _wire_news_feedback(core, config, found)

    core.profile = _profile_updater(core, catalog)
    await _wire_brain(core, config, catalog, agent)
    core.deps.revive = core.revive
    core._brain_args = (config, catalog, agent)
    return core


def _wire_ayanami(core: Core, config: Config) -> None:
    """``NoPc`` (Y6.2) só com ``[ayanami]`` no config; sem a seção nada muda. Nunca levanta: sem
    token no keyring ou URL, avisa e segue sem o elo. Liga de fato em ``run`` (``iniciar``)."""
    if not isinstance(config.raw.get("ayanami"), Mapping):
        return
    try:
        from magi.elo.pc import NoPc

        core.ayanami = NoPc.de_config(config, core)
    except Exception as e:
        core.warn(f"elo com a Ayanami desligado: {e}")


def _wire_celular(core: Core, config: Config, found: list[ActionHandler]) -> list[ActionHandler]:
    """``celular.parear`` (Y6.6b) sempre registrado: sem ``[ayanami]`` responde que não está
    configurada; com ela, o código vai só para o card do HUD pelo ``core.proactive``."""
    if any(IntentId.CELULAR_PAREAR.value in h.intents for h in found):
        return found
    from magi.core.actions.celular import CelularActions

    return [*found, CelularActions.de_config(config, core)]


def _wire_casa(core: Core, config: Config, found: list[ActionHandler]) -> list[ActionHandler]:
    """``TvActions`` (C2.2) com ``[casa] ligado``: o ``ola`` da casa troca ``LocalRouter.casa``.
    Sem a ``magi-casa`` no ar, os ``tv.*`` respondem "A casa está fora do ar." (nunca travam)."""
    cfg = getattr(config, "casa", None)
    if cfg is None or not cfg.ligado or any(IntentId.TV_POWER_ON.value in h.intents for h in found):
        return found
    from magi.core.actions.tv import TvActions

    router = core.deps.router

    def ao_catalogo(cat: Any) -> None:
        if router is not None:
            router.casa = cat

    # ``casa.token`` mora ao lado do ``config.toml`` (~/.config/magi); config sem arquivo (testes)
    # não aponta para o token real.
    pasta = config.source.parent if getattr(config, "source", None) is not None else config.paths.data_dir
    core.casa = TvActions(cfg.host, cfg.port, pasta / "casa.token", timeout_s=cfg.timeout_s,
                          timeout_longo_s=cfg.timeout_longo_s, ao_catalogo=ao_catalogo,
                          casa_toml=pasta / "casa.toml")
    return [*found, core.casa]


AULA_SOLTA_S = 20.0  # a aula fechou: a última fala dela termina antes de o modelo sair da memória


def _voz_cfg(config: Config, core: Core | None = None) -> Any:
    """``[voz]``; valor inválido = padrão (a voz de IA) com aviso."""
    from magi.core.sintese.config import VozCfg

    try:
        return VozCfg.from_raw((config.raw or {}).get("voz"))
    except ConfigError as e:
        if core is not None:
            core.warn(f"{e}; fico com a voz de IA")
        return VozCfg()


def _wire_sintese(core: Core, config: Config) -> None:
    """Voz sintetizada (specs/condessa-voz): fora do padrão, ``VozRoteada`` entra na frente da voz de IA.
    Não precisa de TTS configurado; sem ``[voz]``, o ``speaker`` fica como está."""
    from magi.core.sintese.config import IA, OFF, SINTETIZADOR
    from magi.core.sintese.speaker import VozRoteada

    voz, ia = _voz_cfg(config), core.deps.speaker
    if isinstance(ia, VozRoteada):
        return
    if voz.modo == SINTETIZADOR or (ia is not None and voz.celular == OFF):
        def em_aula() -> bool:
            return learning_voice.session_active(core.deps)

        core.deps.speaker = VozRoteada(voz, ia, em_aula)
        if voz.modo != SINTETIZADOR:
            return
        ia_na_aula = voz.aula == IA and ia is not None
        i18n.configure_aula(em_aula if ia_na_aula else None)
        if callable(getattr(core.providers, "warm", None)):  # o modelo da voz de IA só com a aula aberta
            core.deps.prewarm = lambda: core.providers.warm(
                tts=voz.celular == IA or (ia_na_aula and em_aula()))


def aula_mudou(core: Core, ativa: bool) -> None:
    """A aula abriu ou fechou (``LearningSession.ao_mudar``): com o sintetizador, a voz de IA entra na memória
    ao abrir e sai ao fechar. Com a voz de IA de sempre, nada."""
    from magi.core.sintese.config import IA, SINTETIZADOR

    cfg = getattr(core.deps.speaker, "cfg", None)
    if getattr(cfg, "modo", "") != SINTETIZADOR or cfg.aula != IA or core.providers is None:
        return
    if ativa:
        core.tasks.append(asyncio.create_task(core.providers.warm(), name="aula-voz"))
    elif cfg.celular != IA:  # o celular ainda fala com ela: fica
        asyncio.get_running_loop().call_later(AULA_SOLTA_S, _soltar_voz, core)


def _soltar_voz(core: Core) -> None:
    if not learning_voice.session_active(core.deps):  # reabriu: fica
        asyncio.get_running_loop().run_in_executor(None, core.providers.unload_tts)


async def _wire_brain(core: Core, config: Config, catalog: GameCatalog, agent: Any) -> None:
    """STT, TTS e agente (com as ferramentas dele). Chamado na subida e de novo por
    ``Core.revive`` quando o keyring estava trancado e algum deles ficou de fora."""
    if core.providers is not None and (core.deps.stt is None or core.deps.speaker is None):
        _wire_voice(core, config, catalog)
    _wire_sintese(core, config)
    if core.deps.stt is None:
        core.warn("STT indisponível: toda fala responde 'não peguei'")
    if core.deps.speaker is None:
        core.warn("TTS indisponível: respostas só na legenda do HUD")
    if core.deps.agent is not None:
        return
    if agent is not None and core.providers is not None:
        why = _has_key_safe(core.providers, "agent")
        if why is None:
            try:
                game = _game_for_prompt(core) if core.game is not None else None
                core.deps.agent = agent(core.providers, core.deps.actions, core.self_model, game=game)
            except Exception as e:
                why = f"{type(e).__name__}: {e}"
        if why is not None:
            core.warn(f"agente: {why}")
    if core.deps.agent is None:
        core.warn("agente indisponível: perguntas respondem 'ainda não sei fazer isso'")
    _wire_memory_agent(core)
    await _wire_history(core)
    _wire_profile(core)
    _wire_help(core)
    _wire_news_agent(core)
    _wire_jogos_agent(core)
    learning_voice.wire_persona(config, core.deps)  # bloco "Learning Mode" com sessão ativa (LM1.4)
    core.self_model.agent_ready = core.deps.agent is not None


SPOTIFY_CHECK_TTL_S = 60.0
REVIVE_EVERY_S = 30.0  # releitura do keyring quando a voz/agente ficou de fora na subida


def _self_model(core: Core, config: Config) -> Any:
    """Ficha da Magui (3.9) com leituras baratas do estado: keyring do Spotify (cache de 60 s),
    call pelo ``ProactiveSink``, chaves por tarefa e o orçamento."""
    import time

    from magi.agent.self_model import SelfModel, condessa_linhas

    seen: list[tuple[float, bool]] = []

    def spotify() -> bool:
        now = time.monotonic()
        if not seen or now - seen[0][0] > SPOTIFY_CHECK_TTL_S:
            from magi.core.actions.spotify_api import TokenStore

            store = TokenStore()
            seen[:] = [(now, bool(store.client_id() and store.load()))]
        return seen[0][1]

    def missing() -> list[str]:
        if core.providers is None:
            return sorted(config.tasks)
        return [f"{t} ({c.provider})" for t, c in config.tasks.items() if _has_key_safe(core.providers, t)]

    proactive = core.proactive
    return SelfModel(
        raw=config.raw,
        spotify=spotify,
        in_call=proactive.in_call if proactive is not None else None,
        missing_keys=missing,
        budget=core.budget.status,
        condessa=condessa_linhas,  # placar e "sem sentido" do HUD (V1.9)
    )


def _autofix(core: Core, config: Config) -> Any:
    """Autoconserto com o Claude Code (``[autofix]``: ``enabled``, ``model``, ``max_runs``). Fala
    pelo canal proativo e checa falhas de serviço junto com os alertas."""
    raw = config.raw.get("autofix")
    cfg = raw if isinstance(raw, dict) else {}
    if not cfg.get("enabled", True) or core.proactive is None:
        return None
    from magi.core.proactive.sink import Offer
    from magi.maintenance.autofix import Autofix

    claude = shutil.which(str(cfg.get("claude", "claude"))) or str(Path("~/.local/bin/claude").expanduser())
    autofix = Autofix(
        config.paths.data_dir / "autofix", claude=claude, model=str(cfg.get("model", "sonnet")),
        max_runs=int(cfg.get("max_runs", 3)), deliver=core.proactive.deliver,
        offer_factory=lambda accept: Offer(accept=accept),
        busy=lambda: bool(core.game is not None and core.game.running()),  # jogando: depois
    )
    if core.alerts is not None:
        core.alerts.autofix = autofix
    return autofix


def _wire_news(core: Core, config: Config) -> None:
    """Entrega de notícias (6.10, ``[news.delivery]``): precisa do Postgres; roda em ``start_proactive``."""
    news_raw = config.raw.get("news")
    try:
        cfg = DeliveryConfig.from_raw(news_raw.get("delivery") if isinstance(news_raw, dict) else None)
    except ConfigError as e:
        core.warn(f"{e}; entrega de notícias com os padrões")
        cfg = DeliveryConfig()
    if not cfg.enabled or core.proactive is None:
        return
    repo = core.repos.news if core.repos is not None else None
    if repo is None:
        log.info("notícias: sem Postgres, nada é entregue")
        return
    core.news = NewsDelivery(core.proactive, repo, cfg)


def _wire_news_feedback(core: Core, config: Config, found: list[ActionHandler]) -> None:
    """Liga o repo de notícias ao retorno por voz (6.11); sem Postgres o handler recusa."""
    from magi.news.feedback import FeedbackConfig, NewsFeedbackHandler

    repo = core.repos.news if core.repos is not None else None
    news_raw = config.raw.get("news")
    raw = news_raw.get("feedback") if isinstance(news_raw, dict) else None
    for h in found:
        if isinstance(h, NewsFeedbackHandler):
            try:
                h.feedback.cfg = FeedbackConfig.from_raw(raw if isinstance(raw, dict) else None)
            except ConfigError as e:
                core.warn(f"{e}; retorno de notícias com os padrões")
            h.feedback.repo = repo
            core.news_feedback = h.feedback
            return


def _wire_mood(
    core: Core, config: Config, hud_sink: HudSink, found: list[ActionHandler]
) -> list[ActionHandler]:
    """Termômetro de humor (4.3): estado em ``data_dir``, ``mood`` ao HUD, "pega leve"/"pode pegar
    pesado" locais e ajustes em ``mood_events`` quando há banco."""
    from magi.memory import mood

    events = core.repos.mood_events if core.repos is not None else None
    core.mood = mood.MoodTracker(config.paths.data_dir / mood.STATE_FILE, hud=hud_sink, events=events)
    core.deps.mood = core.mood
    if any(IntentId.MOOD_SOFTER.value in h.intents for h in found):
        return found
    return [*found, *mood.handlers(core.mood)]


def _wire_memory_store(core: Core, found: list[ActionHandler]) -> list[ActionHandler]:
    """Histórico de turnos e ``MemoryStore`` (4.1): repo do banco (ou em memória, sem persistir) e
    embeddings da tarefa ``embeddings``. Liga o "esquece isso" local."""
    from magi.agent.tools.memory import ForgetHandler
    from magi.memory.memories_repo import InMemoryMemoriesRepo, MemoryStore, provider_embed

    if core.repos is not None and core.repos.turns is not None:
        core.deps.turns = core.repos.turns
    if core.providers is None:
        return found
    why = _has_key_safe(core.providers, "embeddings")
    if why is not None:
        core.warn(f"memórias: {why}")
        return found
    repo = core.repos.memories if core.repos is not None and core.repos.memories is not None else None
    if repo is None:
        core.warn("memórias sem banco: valem só até reiniciar")
        repo = InMemoryMemoriesRepo()
    core.memory = MemoryStore(repo, provider_embed(core.providers))
    if not any(IntentId.MEMORY_FORGET.value in h.intents for h in found):
        found = [*found, ForgetHandler(core.memory)]
    return found


def _wire_news_query(core: Core, found: list[ActionHandler]) -> list[ActionHandler]:
    """"Novidades?" local (6.12): usa o ``WhatsNewHandler`` dos handlers ou acrescenta um; liga o
    repo de notícias (sem Postgres, responde que não tem banco)."""
    from magi.agent.tools.news import NewsQuery, WhatsNewHandler

    repo = core.repos.news if core.repos is not None else None
    for h in found:
        if isinstance(h, WhatsNewHandler):
            h.query.repo = h.query.repo or repo
            core.news_query = h.query
            _news_narrator(core)
            return found
    core.news_query = NewsQuery(repo)
    _news_narrator(core)
    if any(IntentId.NEWS_WHATS_NEW.value in h.intents for h in found):
        return found
    return [*found, WhatsNewHandler(core.news_query)]


def _news_narrator(core: Core) -> None:
    """Modelo da tarefa ``news`` para narrar as notícias em português no modo rádio."""
    if core.news_query is None or core.providers is None:
        return
    why = _has_key_safe(core.providers, ProviderTask.NEWS.value)
    if why is not None:
        core.warn(f"novidades sem narração (só a manchete): {why}")
        return
    core.news_query.chat = core.providers.chat(ProviderTask.NEWS)


def _wire_news_agent(core: Core) -> None:
    """Dá ao ``GraphAgent`` a ferramenta ``news_query`` (6.12), com a ``search`` (3.8) de fallback."""
    from magi.agent.graph import GraphAgent
    from magi.agent.tools.news import news_tools

    agent = core.deps.agent
    if core.news_query is None or not isinstance(agent, GraphAgent):
        return
    core.news_query.search = agent.tool("search")
    tools = news_tools(core.news_query)
    if not tools:
        return
    agent.add_tools(tools)
    if core.self_model is not None:
        core.self_model.tools = agent.tool_specs


def _wire_jogos(core: Core, config: Config, found: list[ActionHandler]) -> list[ActionHandler]:
    """Biblioteca de jogos (ideias-assistente §17.9, IL6.6), só com ``[games] enabled`` (padrão
    ligado) e a Steam local: ``BibliotecaLocal``, repos (Pg sobre a conexão do núcleo; sem banco, em
    memória com aviso, DSJ8), ``LojaSteam``, ``HltbCache``, ``ServicoJogos`` e o ``JogosHandler``;
    ``RegistroSessoes`` e ``IniciativaJogos`` no ``GameWatcher``; seed, aquecimento das tags e a
    vigia da Steam aberta em segundo plano (``core.tasks``). As tools entram em ``_wire_jogos_agent``."""
    from magi.games.config import GamesConfig

    try:
        cfg = GamesConfig.de_raw(config.raw)
    except ConfigError as e:
        core.warn(f"{e}; biblioteca de jogos com os padrões")
        cfg = GamesConfig()
    if not cfg.enabled or core.steam is None or any(IntentId.JOGOS_INDICAR.value in h.intents for h in found):
        return found
    try:
        return _montar_jogos(core, config, cfg, found)
    except Exception as e:  # nada derruba a partida
        core.warn(f"biblioteca de jogos desligada: {type(e).__name__}: {e}")
        return found


def _montar_jogos(core: Core, config: Config, cfg: Any, found: list[ActionHandler]) -> list[ActionHandler]:
    from magi.agent.tools.search import search_tools
    from magi.common.contracts import (
        ActionRequest,
        ActionResult,
        Intent,
        Slot,
        SlotName,
        TurnContext,
        WakeSource,
    )
    from magi.core.actions.jogos import JogosHandler
    from magi.core.catalog import custom_games
    from magi.core.steam_tags import CACHE_FILE, SteamTags
    from magi.games import hltb, pontuacao, protondb
    from magi.games.biblioteca import BibliotecaLocal
    from magi.games.indicar import motivo
    from magi.games.iniciativa import IniciativaJogos
    from magi.games.loja import LojaSteam
    from magi.games.seed import aplicar_seed, pesos_tag
    from magi.games.servico import ServicoJogos, vigiar_steam
    from magi.games.sessoes import RegistroSessoes
    from magi.games.tipos import Indicacao, Jogo, StatusJogo
    from magi.memory import game_status_repo as gr

    conn = core.repos.conn if core.repos is not None else None
    if conn is not None:
        status_repo: Any = gr.PgStatusRepo(conn)
        sessoes_repo: Any = gr.PgSessoesRepo(conn)
        ini_repo: Any = gr.PgIniciativaRepo(conn)
        ind_repo: Any = gr.PgIndicacoesRepo(conn)
    else:
        core.warn("biblioteca de jogos sem banco: status, sessões, indicações e cota só em memória")
        status_repo, sessoes_repo = gr.InMemoryStatusRepo(), gr.InMemorySessoesRepo()
        ini_repo, ind_repo = gr.InMemoryIniciativaRepo(), gr.InMemoryIndicacoesRepo()

    game_raw = config.raw.get("game") if isinstance(config.raw, dict) else None
    game_raw = game_raw if isinstance(game_raw, dict) else {}
    custom = custom_games(game_raw.get("custom"))
    known = game_raw.get("known_processes")
    conhecidos = {str(k): str(v) for k, v in known.items()} if isinstance(known, dict) else {}
    horas: dict[str, tuple[int, float]] = {}  # sessões fora da Steam (o repo é assíncrono)
    steam = core.steam
    biblioteca = BibliotecaLocal(steam.root, steam, custom, conhecidos, lambda: horas)
    cache = config.paths.cache_dir
    tags = SteamTags(cache / CACHE_FILE, ttl_days=cfg.cache_dias)
    loja = LojaSteam(tags, protondb.ProtonDb(cache / protondb.CACHE_FILE, ttl_dias=cfg.cache_dias))
    hltb_cache = hltb.HltbCache(cache / hltb.CACHE_FILE, ttl_dias=cfg.cache_dias)
    raw_user = config.raw.get("user") if isinstance(config.raw, dict) else None
    nome = str(raw_user.get("name") or "") if isinstance(raw_user, dict) else ""
    busca = next(iter(search_tools(core.providers, private_terms=(nome,) if nome else ())), None)
    memoria = core.memory

    async def lembrar(texto: str) -> None:
        if memoria is not None:
            memoria.remember(texto, "game")

    servico = ServicoJogos(
        biblioteca, status_repo, sessoes_repo, ind_repo, loja, hltb_cache, busca, cfg, time.time,
        lembrar if memoria is not None else None, pesos_tag(),
    )
    core.jogos = servico
    watcher = core.game

    def jogo_aberto() -> bool:
        return bool(watcher is not None and watcher.running() is not None)

    def conquistas_novas(appid: int, inicio: float, fim: float) -> list[Any]:
        return [a for a in steam.achievements(appid)
                if a.got and a.unlocked_at is not None and inicio <= a.unlocked_at <= fim]

    async def escolher_parado() -> tuple[Jogo, str] | None:
        agora = time.time()
        jogos = await asyncio.to_thread(biblioteca.jogos)
        status = {s.chave: s for s in await status_repo.todos()}
        lista = pontuacao.parados(jogos, status, cfg, agora)
        if not lista:
            return None
        jogo = lista[0][0]
        ultima = None
        if jogo.appid is not None:  # só as não secretas: o nome de uma secreta pode ser spoiler
            feitas = [a for a in steam.achievements(jogo.appid) if a.got and a.unlocked_at and not a.hidden]
            ultima = max(feitas, key=lambda a: a.unlocked_at).name if feitas else None
        ind = Indicacao(jogo.nome, "parado", "", chave=jogo.chave, appid=jogo.appid, instalado=jogo.instalado)
        return jogo, motivo(ind, [], jogo=jogo, cfg=cfg, agora=agora, ultima_conquista=ultima)

    async def marcar_zerado(jogo: Jogo) -> None:
        s = StatusJogo(jogo.chave, jogo.nome, "zerado", fonte="fala", atualizado_em=time.time())
        await status_repo.marcar(s)
        await lembrar(f"Zerou {jogo.nome}")

    async def abrir(jogo: Jogo) -> ActionResult:
        achado = next((j for j in await asyncio.to_thread(biblioteca.jogos) if j.chave == jogo.chave), None)
        if achado is None or not achado.instalado or achado.appid is None or core.deps.actions is None:
            return ActionResult(ok=False, speech=f"{jogo.nome} não está instalado.")
        slot = Slot(SlotName.GAME, str(achado.appid), display=achado.nome)
        intent = Intent(IntentId.GAME_OPEN.value, slots=(slot,))
        ctx = TurnContext(satellite="local", source=WakeSource.PTT, started_at=datetime.now(UTC))
        return await core.deps.actions.run(ActionRequest(intent=intent, ctx=ctx))

    iniciativa = None
    if core.proactive is not None:
        iniciativa = IniciativaJogos(core.proactive, ini_repo, cfg, time.time, jogo_aberto, escolher_parado,
                                     conquistas_novas, marcar_zerado, abrir, status=status_repo)
    registro = RegistroSessoes(sessoes_repo)
    pendentes: set[asyncio.Task[Any]] = set()

    async def ao_jogo(event: Any) -> None:
        await registro.on_game(event)
        if event.kind == "closed" and event.game.appid is None:
            horas.update(await sessoes_repo.horas())
        if iniciativa is not None:  # espera a brecha (120 s) fora do laço do GameWatcher
            t = asyncio.create_task(iniciativa.on_game(event), name="jogos-iniciativa")
            pendentes.add(t)
            t.add_done_callback(pendentes.discard)

    if watcher is not None:
        watcher.subscribe(ao_jogo)

    async def fundo() -> None:  # seed uma vez, sessões e o aquecimento das tags (para com jogo aberto)
        try:
            horas.update(await sessoes_repo.horas())
            jogos = await asyncio.to_thread(biblioteca.jogos)
            await aplicar_seed(status_repo, biblioteca)
            appids = [j.appid for j in jogos if j.appid is not None]
            await tags.aquecer(appids, cfg.aquecer_intervalo_s, parar=jogo_aberto)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("biblioteca de jogos: falha no segundo plano")

    core.tasks.append(asyncio.create_task(fundo(), name="jogos-fundo"))
    if iniciativa is not None:
        core.tasks.append(asyncio.create_task(vigiar_steam(iniciativa.on_steam_aberta), name="jogos-steam"))
    ultimo = (lambda: iniciativa.ultimo) if iniciativa is not None else None
    log.info("biblioteca de jogos ligada (%s)", "banco" if conn is not None else "memória")
    return [*found, JogosHandler(servico, ultimo)]


def _wire_jogos_agent(core: Core) -> None:
    """Dá ao ``GraphAgent`` as tools ``jogos_indicar``/``jogos_ver``/``jogos_marcar`` (IL6.6)."""
    from magi.agent.graph import GraphAgent
    from magi.agent.tools.jogos import jogos_tools

    agent = core.deps.agent
    if core.jogos is None or not isinstance(agent, GraphAgent):
        return
    agent.add_tools(jogos_tools(core.jogos))
    if core.self_model is not None:
        core.self_model.tools = agent.tool_specs


def _profile_updater(core: Core, catalog: GameCatalog) -> Any:
    """Perfil e estilo (4.2): só com o histórico de turnos no banco (sem banco não há fonte)."""
    from magi.memory.profile import ProfileUpdater, agent_chat

    repos = core.repos
    if repos is None or repos.turns is None or repos.profile is None:
        return None
    chat = agent_chat(core.providers) if core.providers is not None else None
    return ProfileUpdater(repos.turns, repos.profile, vocab=repos.vocab, chat=chat, catalog=catalog)


def _wire_profile(core: Core) -> None:
    """Liga o perfil ao prompt do ``GraphAgent`` e inicia a conferência diária em segundo plano."""
    from magi.agent.graph import GraphAgent

    if core.profile is None:
        return
    if isinstance(core.deps.agent, GraphAgent):
        core.deps.agent.profile = core.profile.current
    core.tasks.append(asyncio.create_task(core.profile.run()))


def _wire_memory_agent(core: Core) -> None:
    """Dá ao ``GraphAgent`` a busca de memórias e as ferramentas ``remember``/``forget``."""
    from magi.agent.graph import GraphAgent
    from magi.agent.tools.memory import memory_tools

    agent = core.deps.agent
    if core.memory is None or not isinstance(agent, GraphAgent):
        return
    agent.memory = core.memory
    agent.add_tools(memory_tools(core.memory))
    if core.self_model is not None:
        core.self_model.tools = agent.tool_specs


HISTORY_LOAD_TIMEOUT_S = 2.0


async def _wire_history(core: Core) -> None:
    """Repõe no ``GraphAgent`` a conversa recente gravada em ``turns``, para o contexto não zerar
    quando o núcleo reinicia. Falha do banco só avisa."""
    from datetime import UTC, datetime

    from magi.agent.graph import GraphAgent, history_from_turns

    agent = core.deps.agent
    if core.deps.turns is None or not isinstance(agent, GraphAgent):
        return
    try:
        turns = await asyncio.wait_for(core.deps.turns.recent(20), HISTORY_LOAD_TIMEOUT_S)
    except Exception as e:
        core.warn(f"histórico da conversa não carregado: {type(e).__name__}: {e}")
        return
    messages = history_from_turns(turns, datetime.now(UTC))
    agent.seed_history(messages)
    if messages:
        log.info("histórico da conversa: %d turnos repostos do banco", len(messages) // 2)


def _game_for_prompt(core: Core) -> Callable[[], Any]:
    """``GameContext`` do jogo aberto com a linha de ajuda (último trecho e degrau, 4.5)."""

    def game() -> Any:
        ctx = core.game.game_context()
        running = core.game.running()
        if ctx is not None and running is not None and getattr(running, "appid", None) and core.steam:
            from dataclasses import replace

            try:
                line = core.steam.stats(running.appid).summary()
            except Exception:  # disco da Steam mudando no meio da leitura: segue sem a linha
                log.debug("steam: sem horas/conquistas de %s", running.appid, exc_info=True)
                line = ""
            ctx = replace(ctx, steam=line or None)
        if core.help is None or ctx is None or running is None:
            return ctx
        from magi.memory.help import game_key

        return core.help.annotate(ctx, game_key(running.appid, running.name))

    return game


def _wire_help(core: Core) -> None:
    """Ajuda no jogo (4.5): ``HelpTracker`` sobre ``help_log`` (ou memória) e a ferramenta
    ``game_help`` com a pesquisa com fontes. Tópicos casados por embeddings, se houver chave."""
    from magi.agent.graph import GraphAgent
    from magi.agent.tools.help import help_tools
    from magi.agent.tools.search import search_tools
    from magi.memory.help import HelpTracker, InMemoryHelpLogRepo
    from magi.memory.memories_repo import provider_embed

    agent = core.deps.agent
    if core.game is None or not isinstance(agent, GraphAgent):
        return
    repo = core.repos.help if core.repos is not None and core.repos.help is not None else None
    if repo is None:
        repo = InMemoryHelpLogRepo()
    embeds = core.providers is not None and _has_key_safe(core.providers, "embeddings") is None
    idle = None
    if core.steam is not None:
        steam = core.steam

        async def idle(appid: int) -> float | None:  # minutos sem conquista nova (4.5)
            return steam.idle_minutes(appid)

    core.help = HelpTracker(repo, provider_embed(core.providers) if embeds else None, achievements_idle=idle)
    raw = getattr(getattr(core.providers, "config", None), "raw", None) or {}
    name = str((raw.get("user") or {}).get("name") or "") if isinstance(raw, dict) else ""
    private = (name,) if name else ()
    search = next(iter(search_tools(core.providers, private_terms=private)), None)
    agent.add_tools(help_tools(core.help, core.game.running, search, private_terms=private))
    if core.steam is not None:
        from magi.agent.tools.steam import SteamGameTool

        agent.add_tools([SteamGameTool(core.steam, core.game.running)])
    if core.self_model is not None:
        core.self_model.tools = agent.tool_specs


def _learning_topics(core: Core, config: Config) -> Any:
    """Fontes do tema da aula (LM1.8): ``GameWatcher``, Steam local e ``NewsRepo`` em leitura.
    Só com ``[learning] enabled``; ``[learning] interview_role`` opcional (P14)."""
    if not learning_voice.enabled(config):
        return None
    from magi.learning.topic import TopicBuilder

    raw = config.raw.get("learning") if isinstance(config.raw, dict) else None
    role = raw.get("interview_role") if isinstance(raw, dict) else None
    return TopicBuilder(game=core.game, steam=core.steam,
                        news=core.repos.news if core.repos is not None else None,
                        interview_role=str(role) if isinstance(role, str) else None)


def _jogo_aberto(watcher: Any) -> Callable[[], str | None]:
    """Nome do jogo aberto agora para o ``TurnContext.jogo`` (E5.1, moldes ``{jogo}`` da espera)."""

    def nome() -> str | None:
        game = watcher.running() if watcher is not None else None
        return game.name if game is not None else None

    return nome


def _game_watcher(config: Config, catalog: GameCatalog) -> Any:
    """Contexto de jogo (1.21): ``[game] known_processes`` = nome do processo → jogo fora da Steam."""
    from magi.core.game_context import GameWatcher
    from magi.core.steam_tags import CACHE_FILE, SteamTags

    raw = config.raw.get("game") if isinstance(config.raw, dict) else None
    known = (raw or {}).get("known_processes") if isinstance(raw, dict) else None
    known = {str(k): str(v) for k, v in known.items()} if isinstance(known, dict) else {}
    for entry in (raw or {}).get("custom", []) if isinstance(raw, dict) else []:  # [[game.custom]] process
        if isinstance(entry, dict) and entry.get("process") and entry.get("name"):
            known.setdefault(str(entry["process"]), str(entry["name"]))
    return GameWatcher(catalog, SteamTags(config.paths.cache_dir / CACHE_FILE), known_processes=known)


def _wire_music(core: Core, found: list[ActionHandler]) -> None:
    """Acha o ``MusicSignals`` dos handlers (2.4) e liga o repo do banco, se houver."""
    from magi.core.music.signals import MusicSignalsHandler

    for h in found:
        if isinstance(h, MusicSignalsHandler):
            core.music = h.signals
            repo = getattr(core.repos, "music_signals", None) if core.repos is not None else None
            if repo is not None:
                core.music.repo = repo
            return


def _wire_pick(core: Core, config: Config, found: list[ActionHandler]) -> None:
    """ "Coloca uma boa" (2.5): liga o gosto do banco e o cache de gêneros ao ``MusicPicker`` e,
    havendo chave da tarefa ``news`` (cota gratuita), classifica os gêneros em segundo plano."""
    from magi.core.music import pick

    picker = next((h.picker for h in found if isinstance(h, pick.MusicPickHandler)), None)
    if picker is None:
        return
    if core.game is not None:
        picker.game = core.game.current
        _wire_suggest(core, config, picker)
    picker.genres = pick.GenreCache(config.paths.data_dir / pick.GENRE_FILE)
    taste = core.repos.taste if core.repos is not None else None
    if taste is None:
        return
    picker.taste = taste
    if core.providers is None:
        return
    why = _has_key(core.providers, ProviderTask.NEWS.value)
    if why is not None:
        core.warn(f"gêneros musicais: {why}")
        return
    chat = core.providers.chat(ProviderTask.NEWS)
    core.tasks.append(asyncio.create_task(pick.genre_loop(taste, picker.genres, chat)))


def _wire_suggest(core: Core, config: Config, picker: Any) -> None:
    """Sugestão de música ao abrir jogo casual (5.4, ``[music] suggest``, padrão ligado)."""
    music_raw = config.raw.get("music")
    if isinstance(music_raw, dict) and not music_raw.get("suggest", True):
        return
    if core.proactive is None or core.game is None:
        return
    from magi.core.proactive.music import MusicSuggester

    core.game.subscribe(MusicSuggester(core.proactive, picker, picker.player).on_game)


def _wire_voice(core: Core, config: Config, catalog: GameCatalog) -> None:
    from magi.core.sintese.config import IA
    from magi.core.stt import HintedStt
    from magi.core.tts import PhraseCache, PhraseSpeaker

    p, voz = core.providers, _voz_cfg(config, core)
    if callable(getattr(p, "warm", None)):
        core.deps.prewarm = p.warm  # a cada ativação abre as conexões de STT/TTS/agente (1.23)
    why = _check(p, "stt")
    if why is None:
        repo = core.corrections.repo if core.corrections else None
        vocab = core.profile.vocab if core.profile is not None else None
        core.deps.stt = HintedStt(p.stt, catalog=catalog, corrections=repo, vocab=vocab)
    else:
        core.warn(f"STT: {why}")
    why = _check(p, "tts")
    if why is None:
        # A voz vem de ``GuardedTts.voice`` a cada fala: recarga da config troca a voz a quente (1.22).
        core.deps.speaker = PhraseSpeaker(
            p.tts, cache=PhraseCache(config.paths.cache_dir / "tts"), auto_warm=voz.modo == IA)
    else:
        core.warn(f"TTS: {why}")


def _has_key_safe(providers: Any, task: str) -> str | None:
    try:
        return _has_key(providers, task)
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def _check(providers: Any, task: str) -> str | None:
    try:
        why = _has_key(providers, task)
        if why is None:
            getattr(providers, task)()  # monta o backend agora: erro de config aparece na subida
        return why
    except Exception as e:
        return f"{type(e).__name__}: {e}"


def _espera(config: Config, core: Core) -> None:
    """Espera viva (E2.3): ``[espera]``, catálogo ``magi/core/espera.yaml`` (+ vetadas de
    ``condessa-gosto.toml`` ao lado do ``config.toml``) e cotas por satélite no ``TurnDeps.espera``."""
    from magi.common.config import config_path
    from magi.core.espera import Catalogo, EsperaCfg
    from magi.core.turn import EsperaDeps

    try:
        cfg = EsperaCfg.from_raw(config.raw.get("espera"))
        gosto = config_path().parent / "condessa-gosto.toml"
        cat = Catalogo.load(Path(__file__).with_name("espera.yaml"), gosto)
    except ConfigError as e:
        core.warn(f"espera viva desligada: {e}")
        return
    core.deps.espera = EsperaDeps(cfg=cfg, catalogo=cat)

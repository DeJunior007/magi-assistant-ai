"""Serviço ``magi-core``: servidor Wyoming dos satélites e socket do HUD (§3, §4.1, tarefa 1.4).

Cada conexão TCP é um satélite. O primeiro evento deve ser ``magi-hello``; depois os eventos são
decodificados (``from_event``) e entregues ao ``TurnMachine`` daquele satélite. A resposta volta
pela mesma conexão (``WyomingLink``, que implementa ``SatelliteLink``).

Uso em código (e nos testes)::

    hud = HudServer(path)
    await hud.start()
    service = CoreService(TurnDeps(stt=..., router=..., speaker=...), hud, port=0)
    await service.start()          # service.port tem a porta real
    ...
    await service.stop()
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import signal
from collections.abc import AsyncIterable, Mapping
from pathlib import Path
from typing import Any

from wyoming.event import Event, async_read_event, async_write_event

from magi.common.config import Config, ConfigError, load_config, parse_config
from magi.common.contracts import (
    CONFIRM_TIMEOUT_MS,
    WYOMING_HOST,
    WYOMING_PORT,
    AudioEnd,
    CmdMsg,
    CoreToSatellite,
    HudSink,
    PcmFormat,
    SatelliteHello,
    SatelliteLink,
)
from magi.common.events import EventDecodeError, audio_chunk, audio_start, from_event, to_event
from magi.core.assemble import Core, assemble, aula_mudou
from magi.core.hud_client import HudServer, NullHud
from magi.core.turn import (
    CONFIRM_GRACE_MS,
    TurnDeps,
    TurnMachine,
    TurnPipeline,
    followup_ms_from_config,
)

log = logging.getLogger(__name__)

#: Prazo para o satélite mandar ``magi-hello`` depois de conectar (s).
HELLO_TIMEOUT_S = 5.0


class WyomingLink:
    """Conexão com um satélite; implementa ``SatelliteLink`` (R22.1, R22.3)."""

    def __init__(self, hello: SatelliteHello, writer: asyncio.StreamWriter) -> None:
        self.hello = hello
        self._writer = writer
        self._lock = asyncio.Lock()

    async def write_event(self, event: Event) -> None:
        # Cada evento sai inteiro (escrita síncrona); o lock só ordena escritores concorrentes.
        async with self._lock:
            await async_write_event(event, self._writer)

    async def send(self, msg: CoreToSatellite) -> None:
        await self.write_event(to_event(msg))

    async def play(
        self, audio: AsyncIterable[bytes], fmt: PcmFormat, *, duck: bool = True, suave: bool = False
    ) -> None:
        """``audio-start``, ``audio-chunk``..., ``audio-stop``. Volta ao fim do envio."""
        await self.write_event(audio_start(fmt, duck=duck, suave=suave))
        async for pcm in audio:
            if pcm:
                await self.write_event(audio_chunk(pcm, fmt))
        await self.send(AudioEnd())


class CoreService:
    """Servidor Wyoming do núcleo, um ``TurnMachine`` por satélite conectado (§3.1)."""

    def __init__(
        self,
        deps: TurnDeps | None = None,
        hud: HudSink | None = None,
        *,
        host: str = WYOMING_HOST,
        port: int = WYOMING_PORT,
        confirm_timeout_ms: int = CONFIRM_TIMEOUT_MS,
        confirm_grace_ms: int = CONFIRM_GRACE_MS,
        followup_ms: int | None = None,
    ) -> None:
        self.pipeline = TurnPipeline(deps)
        self.hud: HudSink = hud if hud is not None else NullHud()
        self.host = host
        self._port = port
        self.confirm_timeout_ms = confirm_timeout_ms
        self.confirm_grace_ms = confirm_grace_ms
        self.followup_ms = followup_ms  # janela de continuação (1.20); None = desligada
        self._server: asyncio.Server | None = None
        self._machines: dict[str, TurnMachine] = {}
        # satélites sem socket (``anexar``, celular pela Ayanami, Y6.2): fora de ``satellites``,
        # então avisos proativos e o clique no rosto nunca vão para eles
        self._remotos: dict[str, TurnMachine] = {}
        self._conns: set[asyncio.Task[None]] = set()

    @property
    def deps(self) -> TurnDeps:
        return self.pipeline.deps

    @property
    def port(self) -> int:
        """Porta real (útil com ``port=0``)."""
        if self._server is not None and self._server.sockets:
            return self._server.sockets[0].getsockname()[1]
        return self._port

    @property
    def satellites(self) -> Mapping[str, TurnMachine]:
        """Satélites conectados, por id do ``magi-hello``."""
        return self._machines

    def machine(self, satellite: str) -> TurnMachine | None:
        return self._machines.get(satellite) or self._remotos.get(satellite)

    async def anexar(
        self,
        link: SatelliteLink,
        *,
        pipeline: TurnPipeline | None = None,
        hud: HudSink | None = None,
        followup_ms: int | None = None,
    ) -> TurnMachine:
        """Registra um satélite sem conexão TCP (o ``RemoteLink`` do celular, ayanami-central
        Y6.2): mesmo ``TurnMachine`` do ``_serve``, sem janela de continuação por padrão. Fecha o
        anterior do mesmo id. Não entra em ``satellites`` (proatividade e clique no rosto)."""
        machine = TurnMachine(
            link,
            hud if hud is not None else NullHud(),
            pipeline if pipeline is not None else self.pipeline,
            confirm_timeout_ms=self.confirm_timeout_ms,
            confirm_grace_ms=self.confirm_grace_ms,
            followup_ms=followup_ms,
        )
        old = self._remotos.get(link.hello.satellite)
        if old is not None:
            await old.close()
        self._remotos[link.hello.satellite] = machine
        log.info("satélite remoto anexado: %s", link.hello.satellite)
        return machine

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._serve, self.host, self._port)
        log.info("núcleo: Wyoming em %s:%d", self.host, self.port)

    async def stop(self) -> None:
        for machine in list(self._remotos.values()):
            with contextlib.suppress(Exception):
                await machine.close()
        self._remotos.clear()
        if self._server is not None:
            self._server.close()
        for task in list(self._conns):
            task.cancel()
        if self._conns:
            await asyncio.gather(*self._conns, return_exceptions=True)
        if self._server is not None:
            with contextlib.suppress(Exception):
                await self._server.wait_closed()
            self._server = None

    async def on_hud_command(self, cmd: CmdMsg) -> None:
        """Comandos vindos do HUD (§6). ``push_to_talk`` (clique no rosto): o satélite do PC
        (ou o único conectado) começa a ouvir sem wake word."""
        if cmd.name == "push_to_talk":
            machine = self._machines.get("pc") or next(iter(self._machines.values()), None)
            if machine is None:
                log.info("HUD pediu push_to_talk sem satélite conectado")
                return
            if await machine.listen_now():
                log.info("%s: ouvindo pelo clique no rosto", machine.satellite)
            return
        log.info("HUD pediu %s (sem tratamento ainda)", cmd.name)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task is not None:
            self._conns.add(task)
        machine: TurnMachine | None = None
        try:
            hello = await self._read_hello(reader)
            if hello is None:
                return
            link = WyomingLink(hello, writer)
            machine = TurnMachine(
                link,
                self.hud,
                self.pipeline,
                confirm_timeout_ms=self.confirm_timeout_ms,
                confirm_grace_ms=self.confirm_grace_ms,
                followup_ms=self.followup_ms,
            )
            old = self._machines.get(hello.satellite)
            if old is not None:
                log.warning("satélite %s reconectou; a conexão antiga perde o turno", hello.satellite)
                await old.close()
            self._machines[hello.satellite] = machine
            log.info("satélite conectado: %s", hello.satellite)
            await self._loop(reader, machine)
        except (OSError, asyncio.IncompleteReadError) as e:
            log.info("conexão encerrada: %s", e)
        finally:
            if machine is not None:
                with contextlib.suppress(Exception):
                    await machine.close()
                if self._machines.get(machine.satellite) is machine:
                    del self._machines[machine.satellite]
                log.info("satélite desconectado: %s", machine.satellite)
            writer.close()
            if task is not None:
                self._conns.discard(task)

    async def _read_hello(self, reader: asyncio.StreamReader) -> SatelliteHello | None:
        try:
            event = await asyncio.wait_for(async_read_event(reader), HELLO_TIMEOUT_S)
        except TimeoutError:
            log.warning("satélite não mandou magi-hello a tempo")
            return None
        if event is None:
            return None
        try:
            msg = from_event(event)
        except EventDecodeError as e:
            log.warning("primeiro evento inválido: %s", e)
            return None
        if not isinstance(msg, SatelliteHello):
            log.warning("primeiro evento não é magi-hello: %s", event.type)
            return None
        return msg

    async def _loop(self, reader: asyncio.StreamReader, machine: TurnMachine) -> None:
        while (event := await async_read_event(reader)) is not None:
            try:
                msg = from_event(event)
            except EventDecodeError as e:
                log.warning("%s: evento ignorado: %s", machine.satellite, e)
                continue
            try:
                await machine.handle(msg)
            except Exception:
                log.exception("%s: erro tratando %s", machine.satellite, event.type)


async def run(
    *,
    host: str = WYOMING_HOST,
    port: int = WYOMING_PORT,
    hud_path: Path | None = None,
    deps: TurnDeps | None = None,
    config: Config | None = None,
) -> None:
    """Sobe HUD e Wyoming e roda até SIGINT/SIGTERM. Sem ``deps``, monta o núcleo a partir de
    ``config`` (``magi.core.assemble``; sem config, tudo degradado)."""
    hud = HudServer(hud_path)
    core: Core | None = None
    if deps is None:
        core = await assemble(config if config is not None else parse_config({}), hud)
        deps = core.deps
    followup_ms = followup_ms_from_config(config.raw if config is not None else None)
    service = CoreService(deps, hud, host=host, port=port, followup_ms=followup_ms)
    hud.on_command = service.on_hud_command
    runtime = _learning_runtime(config)
    runtime.boot()  # container órfão de um núcleo que caiu: parado já na partida
    learning = _install_learning(config, core, hud, service, runtime=runtime)
    try:
        await hud.start()
    except OSError as e:
        log.warning("HUD indisponível (%s): seguindo sem HUD", e)
    await service.start()
    if core is not None:
        core.start_proactive(lambda: list(service.satellites.values()))
        if core.ayanami is not None:  # [ayanami]: turnos do celular pela Ayanami (Y6.2)
            core.ayanami.iniciar(service)
    stop = asyncio.Event()
    watch = _watch_config(core, config, hud, service, stop)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    try:
        await stop.wait()
    finally:
        if watch is not None:
            watch.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await watch
        if learning is not None:
            await learning.aclose()
        else:
            await runtime.stop()
        await service.stop()
        await hud.stop()
        if core is not None:
            await core.aclose()


def _learning_runtime(config: Config | None) -> Any:
    """Container local das observações (``[learning] local_container``; ``magi.learning.runtime``).
    Montado mesmo com ``[learning] enabled = false``: a partida garante o container parado.
    Sem config, config inválida ou ``local_container`` vazio = ``NullRuntime`` (nada a ligar)."""
    from magi.learning.config import learning_config
    from magi.learning.runtime import NullRuntime, make_runtime

    if config is None:
        return NullRuntime()
    try:
        return make_runtime(learning_config(config))
    except ConfigError as e:
        log.warning("learning: config inválida (%s); sem container local", e)
        return NullRuntime()


def _install_learning(
    config: Config | None, core: Core | None, hud: HudServer, service: CoreService, *,
    runtime: Any = None,
) -> Any:
    """Learning Mode (LM1.3): registra ``magi.learning.wiring`` só com ``[learning] enabled``;
    desligado, devolve ``None`` e nada muda. Usa a conexão do núcleo (a mesma dos repositórios)
    e monta o ``LearningEngine`` (ações e observações, LM3.3/LM4.1) com ``_learning_engine``.
    ``runtime`` (container local) vem de ``_learning_runtime``; o wiring o liga e desliga com a
    sessão."""
    if config is None:
        return None
    from magi.learning.wiring import install, speak_via

    if runtime is None:
        runtime = _learning_runtime(config)

    repos = core.repos if core is not None else None
    conn = getattr(repos, "conn", None)
    budget = _learning_budget(config, core)
    try:
        found = install(config, hud, service.pipeline, conn=conn,
                       speak=speak_via(lambda: service.satellites.values()),
                       engine_factory=lambda cfg, repo: _learning_engine(config, core, service, cfg, repo,
                                                                         runtime=runtime, budget=budget),
                       runtime=runtime,
                       job_model=_learning_job_model(config, core, budget))
        if found is not None and core is not None:
            found.session.ao_mudar = lambda ativa: aula_mudou(core, ativa)  # a voz da aula (T5)
        return found
    except Exception:
        log.exception("learning: falha ao ligar o Learning Mode; seguindo sem ele")
        return None


#: Folga do prazo do engine sobre o ``timeout_s`` da tarefa: o ``OpenAIModel`` corta primeiro
#: (``ModelTimeout``) e o engine só segura um provedor que não respeitou o prazo.
LEARNING_TIMEOUT_MARGIN_S = 2.0


def _learning_budget(config: Config, core: Core | None) -> Any:
    """Orçamento do Learning Mode sobre o do núcleo, um só para o engine e o modelo da vaga
    (LI2.5). ``None`` sem núcleo ou com ``[learning]`` inválido (o engine monta o seu)."""
    if core is None:
        return None
    from magi.learning.budget import LearningBudget
    from magi.learning.config import learning_config

    try:
        return LearningBudget.from_config(core.budget, learning_config(config))
    except Exception as e:  # noqa: BLE001 - o install loga e desliga o modo com config inválida
        log.debug("learning: orçamento não montado (%s)", e)
        return None


def _learning_job_model(config: Config, core: Core | None, budget: Any) -> Any:
    """Modelo da extração da vaga e do retorno (LI1.1/LI2.3, D8) com ``registry=core.providers``
    (provedor real em produção). ``None``: o ``install`` cai no modelo de ações do engine."""
    if core is None or budget is None:
        return None
    from magi.learning.interview.extract import build_job_model

    try:
        return build_job_model(config, budget=budget, registry=core.providers)
    except Exception as e:  # noqa: BLE001 - sem modelo a vaga responde error = "model"
        log.warning("learning: modelo da vaga indisponível (%s); usa o das ações", e)
        return None


def _learning_engine(
    config: Config, core: Core | None, service: CoreService, cfg: Any, repo: Any, *, runtime: Any = None,
    budget: Any = None,
) -> Any:
    """``LearningEngine`` de produção: modelo de ``[tasks] learning_actions`` e, com
    ``[learning] observe``, de ``learning_observe``; orçamento sobre o do núcleo; gate de estado
    pelos satélites. Sem núcleo, sem tarefa ou sem chave: loga e devolve ``None`` (ações
    respondem ``error = "model"``, como antes); só a observação falhando não impede as ações.
    Com ``runtime``, o gate também fecha enquanto o container sobe (teto: ``local_start_timeout_s``;
    depois disso a observação vai e falha quieta, ou o wiring já a descarta)."""
    if core is None:
        log.warning("learning: sem núcleo montado; ações e observações desligadas")
        return None
    from magi.learning.analyzers import PromptOptions
    from magi.learning.budget import LearningBudget, LearningCostTask
    from magi.learning.config import learning_tasks
    from magi.learning.engine import LearningEngine, state_gate
    from magi.learning.model import build_model

    if budget is None:
        budget = LearningBudget.from_config(core.budget, cfg)
    tasks = learning_tasks(config)
    try:
        model = build_model(config, LearningCostTask.ACTIONS, budget=budget, registry=core.providers)
    except Exception as e:
        log.warning("learning: modelo de ações indisponível (%s); seguindo sem engine", e)
        return None
    observe_model = None
    if cfg.observe and tasks.observe is not None:
        try:
            observe_model = build_model(config, LearningCostTask.OBSERVE, budget=budget,
                                        registry=core.providers)
        except Exception as e:
            log.warning("learning: modelo de observação indisponível (%s); sem observações", e)
    elif cfg.observe:
        log.info("learning: [tasks] learning_observe ausente; sem observações")
    actions_s = tasks.actions.timeout_s if tasks.actions is not None else None
    observe_s = tasks.observe.timeout_s if tasks.observe is not None else None
    return LearningEngine(
        model, repo,
        budget=budget,
        options=PromptOptions.from_config(cfg),
        timeout_s=actions_s + LEARNING_TIMEOUT_MARGIN_S if actions_s else None,
        observe_model=observe_model,
        observe_timeout_s=observe_s + LEARNING_TIMEOUT_MARGIN_S if observe_s else None,
        gate=_runtime_gate(state_gate(lambda: [m.state for m in service.satellites.values()]), runtime),
    )


def _runtime_gate(gate: Any, runtime: Any) -> Any:
    """Gate de estado + container: fechado enquanto o ``runtime`` está subindo."""
    if runtime is None or not runtime.configured:
        return gate
    return lambda: not runtime.starting and gate()


def _watch_config(
    core: Core | None, config: Config | None, hud: HudServer, service: CoreService, stop: asyncio.Event
) -> asyncio.Task[None] | None:
    """Recarga do config a quente (1.22); só com núcleo montado e config lido de um arquivo."""
    if core is None or config is None or config.source is None:
        return None
    from magi.core.reload import ConfigReloader

    reloader = ConfigReloader(core, config, hud, service=service)
    log.info("observando %s (recarga a quente)", reloader.path)
    return asyncio.create_task(reloader.watch(stop), name="config-watch")


def main(argv: list[str] | None = None) -> None:
    """Entry point ``magi-core``."""
    parser = argparse.ArgumentParser(prog="magi-core", description="Núcleo da Magui")
    parser.add_argument("--host", default=WYOMING_HOST)
    parser.add_argument("--port", type=int, default=WYOMING_PORT)
    parser.add_argument("--hud-socket", type=Path, default=None, help="padrão: hud_socket_path()")
    parser.add_argument("--config", type=Path, default=None, help="padrão: ~/.config/magi/config.toml")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        config = load_config(args.config)
        log.info("config: %s", config.source)
    except ConfigError as e:
        log.warning("%s; seguindo com os padrões (sem provedores)", e)
        config = parse_config({})
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run(host=args.host, port=args.port, hud_path=args.hud_socket, config=config))


if __name__ == "__main__":
    main()

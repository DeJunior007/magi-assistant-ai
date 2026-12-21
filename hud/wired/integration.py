"""Ponte entre o `gamerhud.py` e as telas "wired" (U4, R23.6/R23.8/R23.9; termômetro R13.7).

O `gamerhud` continua dono das fontes de dados (`Sensors`, `FpsSource`, `ProcStats`, controles,
OpenRGB, ponte com a Magui) e do ciclo Qt (timers, `paintEvent`, cliques). Aqui fica o que é do
tema novo, sem depender do QWidget, para dar para testar com fontes falsas:

- `build_snapshot(...)`: monta o `Snapshot` a partir das fontes existentes + `data.py` (pura);
- `WiredUI`: as duas telas (mascote compartilhado), os dados novos (rede, histórico, FPS,
  Spotify, log do rodapé), o estado da Magui (expressão, boca, legenda, humor) e do LED, os
  eventos do rodapé, o roteamento de cliques e o painel de detalhes por processo no estilo wired.
"""

from __future__ import annotations

import os
import time
from collections import deque

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize
from PySide6.QtGui import QPainter

from . import (
    acessorio_hud,
    acessorio_regra,
    condessa_ator,
    condessa_estado,
    energia,
    fila_jogo,
    geometria,
    graficos_estado,
    kit,
    pokemon_vigia,
    santuario_generos,
    santuario_jogo,
    santuario_telas,
    sons_bichos,
    tela_santuario,
)
from . import data as _data
from .data import (
    ClaudeStats,
    EventLog,
    FpsSnapshot,
    FpsStats,
    LoadHistory,
    NetRate,
    NowPlaying,
    SelfUsage,
    SelfView,
)
from .learning_screen import LearningScreen
from .learning_summary import SummaryCard
from .main_screen import (
    NA,
    PROJECT_CWD,
    SCENE,
    C,
    MainScreen,
    Pilot,
    R,
    Snapshot,
    Track,
    dev_rect,
    heading,
    label,
    text,
)
from .mascot import EXPRESSIONS, Mascot
from .pairing_card import PairingCard, is_pairing
from .pikachu_rotina import Rotina as PikachuRotina
from .portrait import make_mascot
from .reactions import Reactor
from .standby_screen import StandbyScreen
from .steam_estado import SteamEstado
from .tela_discreta import criar as criar_tela_discreta
from .theme import CPU, GPU, LINE, PANEL, RAM, TEXT, TEXT_DIM, alpha, color

# dados novos do painel (data.py da nova UI); ausentes = campos None no Snapshot
SysExtra = getattr(_data, "SysExtra", None)
net_info = getattr(_data, "net_info", None)
GitStatus = getattr(_data, "GitStatus", None)
Volume = getattr(_data, "Volume", None)  # R2.D: volume do PipeWire (wpctl numa thread)
Notificacoes = getattr(_data, "Notificacoes", None)  # R2.E: dbus-monitor (só escuta) numa thread
Ventoinha = getattr(_data, "Ventoinha", None)  # R2.G: hwmon fan*_input numa thread
Reinicio = getattr(_data, "Reinicio", None)  # R2.G: dnf needs-restarting -r a cada 6 h
Capturas = getattr(_data, "Capturas", None)  # R2.G: mtime da pasta de capturas de tela

CARD_DETAIL = {"card:cpu": "cpu", "card:gpu": "gpu", "card:ram": "mem"}  # alvo → ProcStats.poll
PLAYER = ("prev", "playpause", "next")
ALERT_LEVELS = ("bomba", "alta")  # cards da ponte que viram aviso no rodapé
IDLE_STATES = ("sleeping",)  # parada: as reações do HUD aparecem no rosto (ouvindo, nunca: ela está atenta)
RADIO_SOURCE = "radio"  # cards das notícias contadas no modo rádio (Rádio Ayanami)
DETAIL_RECT = SCENE.adjusted(1, 1, -1, -1)  # painel de detalhes cobre o "cam 01"
DETAIL_INFO = {
    "cpu": ("Melchior", "詳細解析 · cpu por aplicativo", CPU),
    "gpu": ("Balthasar", "詳細解析 · gpu por aplicativo", GPU),
    "mem": ("Casper", "詳細解析 · ram (pss) e vram", RAM),
}


# o Pikachu no palco (acordo do Conselho 2026-11-26, ``persona/conselho/atas/2026-11-26-pikachu/``)
PK_ROSTO_CHEGADA = "B7 C12 2000"  # §2.2: desconfiada de canto, ~2 s, antes da legenda
PK_ROSTO_FAISCA = "B9 C7 500 | B7 C12 1200"  # §3.1: susto e olhada torta
PK_ROSTO_SORRISO = "B1 C10 900 | F1 C1 800"  # §3.2: escapa o canto da boca e ela desvia o olhar
PK_ROSTO_SAIDA = "look:radio B1 C1 900 | B4 C1 700"  # §3.3: olha para onde ele sumiu e se ajeita
PK_FALA_ATRASO_S = 2.0
PK_FALA_PRIO = 3  # §2.1: passa por cima da ``game_on`` (prio 2)
PK_SORRISO_APOS_S = 20 * 60.0
PK_SORRISO_CHANCE = 1 / 600  # por segundo, depois dos 20 min: em média ~10 min
PK_MADRUGADA = (22, 4)


def _madrugada(wall: float) -> bool:
    h = time.localtime(wall).tm_hour
    return h >= PK_MADRUGADA[0] or h < PK_MADRUGADA[1]


SEM_SENTIDO = "sem_sentido:"  # alvo do ✗ no hover: ``sem_sentido:<índice em snap.expressoes>``


def expressao_texto(linha: dict) -> str:
    """Linha de expressão no hover: ``suspiro (claude_demorando)`` (a causa; sem ela, o motivo)."""
    por = linha.get("causa") or linha.get("motivo")
    return f"{linha.get('chave')}" + (f" ({por})" if por else "")


def rgb_hex(rgb) -> str | None:
    """(r, g, b[, nível]) do OpenRGB → "#rrggbb"; preto (LEDs apagados) ou None → None."""
    if not rgb:
        return None
    r, g, b = (max(0, min(255, int(round(v)))) for v in rgb[:3])
    if max(r, g, b) < 10:
        return None
    return f"#{r:02x}{g:02x}{b:02x}"


def short_gpu(spec_gpu: str | None) -> str | None:
    """"AMD RADEON RX 9060 XT · 16 GB" → "AMD RADEON RX 9060 XT" (a VRAM já aparece na Casper)."""
    if not spec_gpu or spec_gpu == "--":
        return None
    return spec_gpu.split(" · ")[0]


def build_snapshot(data: dict, *, spec=(), pads=(), gaming: bool = False, fps: FpsSnapshot | None = None,
                   net: NetRate | None = None, history: LoadHistory | None = None,
                   now_playing: NowPlaying | None = None, events: EventLog | None = None,
                   led_on: bool = False, led_rgb: str | None = None, magui_state: str = "sleeping",
                   mouth_level: float = 0.0, caption: str | None = None, mood: int | None = None,
                   self_usage: SelfView | None = None, now: float | None = None, extra: dict | None = None,
                   netinfo: dict | None = None, git: dict | None = None) -> Snapshot:
    """Snapshot das telas. `data` = `Sensors.data`; `spec` = `system_info()`; `pads` = `controllers()`.
    Sem GPU (`vram_txt == "--"`) as leituras de GPU/VRAM viram None ("– –", R23.3). `extra` =
    `SysExtra.poll()` (clock, swap, disco), `netinfo` = `net_info()` (IP, gateway, DNS), `git` =
    `GitStatus.poll()` (branch e +/- do projeto; o ``head`` alimenta as reações)."""
    d = data or {}
    has_gpu = d.get("vram_txt") not in (None, "--")
    sp = dict(spec)
    track = None
    if now_playing is not None and now_playing.active:
        track = Track(now_playing.title, now_playing.artist, now_playing.album, now_playing.year,
                      now_playing.position(now), now_playing.length, now_playing.status == "Playing",
                      now_playing.cover_pixmap())
    snap = Snapshot(
        gaming=gaming,
        cpu=d.get("cpu"), cpu_temp=d.get("cpu_temp"),
        gpu=d.get("gpu") if has_gpu else None, gpu_temp=d.get("gpu_temp"), gpu_w=d.get("gpu_w"),
        ram=d.get("ram"), ram_txt=d.get("ram_txt"),
        vram=d.get("vram") if has_gpu else None, vram_txt=d.get("vram_txt") if has_gpu else None,
        cpu_label=sp.get("CPU") or None, gpu_label=short_gpu(sp.get("GPU")), ram_label=sp.get("RAM") or None,
        specs=list(spec),
        pilots=[Pilot(str(n), b, c or "", bool(ch)) for n, b, c, ch in pads],
        track=track, led_on=bool(led_on), led_rgb=led_rgb if led_on else None,
        magui_state=magui_state if magui_state in EXPRESSIONS else "sleeping",
        mouth_level=mouth_level, caption=caption or None,
        mood=None if mood is None else max(0, min(4, int(mood))),
        self_usage=self_usage,
    )
    ex, ni, gi = extra or {}, netinfo or {}, git or {}
    snap.cpu_mhz, snap.disk_pct = ex.get("cpu_mhz"), ex.get("disk_pct")
    snap.swap_used_gb, snap.swap_total_gb = ex.get("swap_used_gb"), ex.get("swap_total_gb")
    snap.net_ip, snap.net_gateway, snap.net_dns = ni.get("ip"), ni.get("gateway"), ni.get("dns")
    snap.git_branch, snap.git_added, snap.git_removed = gi.get("branch"), gi.get("added"), gi.get("removed")
    if net is not None:
        snap.net_down, snap.net_up = net.down, net.up
        snap.net_series = list(net.down_series)
        snap.net_series_up = list(getattr(net, "up_series", ()))
        snap.net_total = getattr(net, "total", None)
    if history is not None:
        snap.history = {k: history.series(k) for k in ("cpu", "gpu", "ram")}
        snap.history_axis = history.axis()
    if fps is not None:
        snap.fps, snap.fps_min, snap.fps_avg, snap.fps_max = fps.current, fps.min, fps.avg, fps.max
        snap.fps_series = list(fps.series)
    if events is not None:
        snap.events = events.ticker(3)
    return snap


# ---------------------------------------------------------------- Learning Mode: troca de tela (LM1.7)

LM_RETURN_VIEWS = ("full", "idle")  # views de onde se entra no modo e para onde se volta


def learning_toggle(view: str, retorno: str | None, msg: dict) -> tuple[str, str | None]:
    """Troca de tela do Learning Mode (pura, design §10): ``(view_atual, retorno, msg) → (view,
    retorno)``. O núcleo é a fonte da verdade: o botão só pede (``lm_mode`` sai pelo bridge) e a
    tela muda aqui, ao receber a confirmação — venha ela do botão ou da voz (LM1.4).

    - ``{"t": "lm_mode", "on": True}``: guarda a view atual (``full``/``idle``) e vai para
      ``learning``; já em ``learning`` (reenvio na reconexão, ``learning.start`` repetido) nada muda.
    - ``{"t": "lm_mode", "on": False}``: volta à view guardada (``full`` se não houver); fora do
      modo só esquece o retorno.
    - ``{"t": "view", "view": v}`` (Meta+M / ``settings.json``): fora do modo troca a view como
      antes; durante o modo só muda a view de retorno.
    Qualquer outra mensagem não muda nada."""
    t = msg.get("t")
    if t == "lm_mode":
        if msg.get("on"):
            if view == "learning":
                return view, retorno
            return "learning", view if view in LM_RETURN_VIEWS else "full"
        if view != "learning":
            return view, None
        return (retorno if retorno in LM_RETURN_VIEWS else "full"), None
    if t == "view":
        new = msg.get("view")
        if view == "learning":
            return view, new if new in LM_RETURN_VIEWS else retorno
        return (new or view), retorno
    return view, retorno


def _liberadas(ui) -> frozenset[str]:
    """As etapas da fila do jogo já liberadas na ``ui`` (sem a fila: todas; vazia = todas presas)."""
    v = getattr(ui, "_liberadas", None)
    return frozenset(fila_jogo.ETAPAS) if v is None else v


def _pedir_telas(ui, jogos, mono: float) -> None:
    """(telas dos PCs, 2026-12-10) O jogo aberto vai para as telas do santuário (as capturas dele e o tom do
    gênero) na vez das ``bandeiras`` da fila, junto com os enfeites; sem a vez, as telas voltam ao de
    sempre."""
    tj = getattr(ui, "telas_jogo", None)
    pedir = getattr(getattr(ui, "main", None), "pedir_telas", None)
    if tj is None or pedir is None:
        return
    try:
        jogo = tj.atualizar(jogos, mono)
        pedir(*(jogo if jogo is not None and "bandeiras" in _liberadas(ui) else (None, None)))
    except Exception:  # noqa: BLE001 - tela quebrada não derruba o HUD
        import logging
        logging.getLogger(__name__).exception("santuário: falharam as telas do jogo")


def _pedir_enfeites(ui, jogos, mono: float) -> None:
    """(enfeites por gênero) O id dos enfeites do jogo vai para a tela na vez das ``bandeiras`` da fila
    (depois da roupa, com o tcham dela): nada troca junto. Sem a vez (outro jogo abrindo), os de antes
    saem."""
    enf = getattr(ui, "enfeites_jogo", None)
    pedir = getattr(getattr(ui, "main", None), "pedir_enfeites", None)
    if enf is None or pedir is None:
        return
    try:
        id_ = enf.atualizar(jogos, mono)
        pedir(id_ if "bandeiras" in _liberadas(ui) else None)
    except Exception:  # noqa: BLE001 - enfeite quebrado não derruba o HUD
        import logging
        logging.getLogger(__name__).exception("santuário: falharam os enfeites do jogo")


class WiredUI:
    """Estado e telas do tema wired. O HUD chama `poll` a 1 Hz, `build` quando algo muda, repassa
    os eventos da Magui e usa `screen(view)` para pintar/invalidar e `hit` para os cliques."""

    def __init__(self, now_playing: NowPlaying | None = None, net: NetRate | None = None,
                 history: LoadHistory | None = None, fps: FpsStats | None = None,
                 events: EventLog | None = None, mascot: Mascot | None = None,
                 claude: ClaudeStats | None = None, self_usage: SelfUsage | None = None,
                 sys_extra=None, git=None, project_cwd: str | None = None, volume=None,
                 notif=None, ventoinha=None, reinicio=None, capturas=None, condessa=None,
                 tela: str | None = None):
        self.mascot = mascot or make_mascot("sleeping")  # retrato da Condessa, se houver a arte
        # tela principal: o santuário (padrão, D1) ou a "pixel" antiga; ``[hud] tela`` no config.toml
        self.tela = tela or tela_santuario.escolher_tela()
        santo = self.tela == "santuario"
        self.main = tela_santuario.TelaSantuario(self.mascot) if santo else MainScreen(self.mascot)
        if santo:
            self.main.ligar_temas()  # os temas do config.toml (fundo, cenário, gráficos) e a vigia dele
            self.main.ligar_luz(jogo_aberto=self.jogo_aberto)  # ``[hud] luz = "gpu"``; o padrão é "cpu"
        # a Condessa em pixel art no palco (condessa_ator; o diretor dela, ``diretor.py``, recebe os
        # eventos e o ator pede os clipes a ele a cada tick do palco); MAGI_NO_CONDESSA=1 desliga. A
        # geometria (pisos, pontos, troca de piso, bordas dos pets) é a do palco desta tela: o antigo
        if condessa is None and os.environ.get("MAGI_NO_CONDESSA") != "1":
            condessa = condessa_ator.criar(geo=self.main.geometria() if santo else geometria.PALCO_PIXEL)
        self.condessa = condessa
        self.main.palco.ator = condessa
        if condessa is not None and condessa is not False:   # (Sandevistan) desligado com
            # ``graficos_animados = false``
            condessa.quieto = self._condessa_quieta
        if santo and condessa is not None:  # o teletransporte dela é só em Night City (o tema do cenário)
            condessa.cenario_temas = self.main.cenario_temas
            condessa.poses_cenario = self.main.poses_cenario   # (netrunner) a pose do PC do tema inteiro
        self.sons = sons_bichos.Sons()  # (condessa-voz A2) sons raros dos animais; nascem mudos no config
        self._falando = False
        self.standby = StandbyScreen(self.mascot)
        # view idle: Modo Discreto / Cartão Noturno (tela_discreta); sem a arte, fica a tela de espera
        self.discreta = criar_tela_discreta(self.mascot)
        self.learning = LearningScreen(self.mascot)  # view "learning" (LM1.5)
        # cartão LAST SESSION (LM4.6): o resumo e o instante de chegada ficam no learning_model
        self.summary_card = SummaryCard()
        self.main.summary = self.standby.summary = self.summary_now
        # cartão do código de pareamento do celular (Y6.6c): mesmo lugar, por cima do LAST SESSION
        self.pairing_card = PairingCard()
        self.main.pairing = self.standby.pairing = self.pairing_now
        if self.discreta is not None:
            self.discreta.summary, self.discreta.pairing = self.summary_now, self.pairing_now
        # o estado da Condessa comum a todas as telas (palco, Modo Discreto, overlay): condessa_estado
        self.fonte_condessa = condessa_estado.Fonte("hud")
        self.estado_condessa = condessa_estado.Estado()
        if self.discreta is not None and self.discreta.cena is not None:
            self.discreta.cena.fonte_estado = lambda: self.estado_condessa
        if self.condessa_diretor is not None:
            self.condessa_diretor.atividade = lambda: self.estado_condessa.atividade
            self.condessa_diretor.jogo = self.jogo_aberto  # (condessa-rotinas R3) a noite com jogo
        if santo:  # a placa de madeira mostra o momento dela (I6), dormindo/cochilando inclusive
            self.main._condessa_estado = self._atividade_visivel
        self.now_playing = now_playing if now_playing is not None else NowPlaying()
        self.net = net or NetRate()
        self.history = history or LoadHistory()
        self.fps = fps or FpsStats()
        # os gráficos voltam como estavam quando o HUD fechou (com o buraco do tempo fechado); gravados a cada
        # minuto e ao fechar (graficos_estado)
        self._graficos_gravados = time.time()
        graficos_estado.carregar(self.history, self.net, self._graficos_gravados)
        # a energia do PC (CPU/GPU medidos, resto estimado) desde o boot; MAGI_NO_ENERGIA=1 ou
        # [hud] energia = false desligam
        self.energia: energia.Energia | None = None
        if os.environ.get("MAGI_NO_ENERGIA") != "1":
            cfg = energia.ler_config()
            if cfg.modo is not None:
                e = energia.Energia(config=cfg)
                self.energia = e if e.ok else None
        self.events = events or EventLog()
        self.magui_state = "sleeping"
        self.mouth_level = 0.0
        self.caption: str | None = None
        self.mood: int | None = None
        self.turn_tag: tuple[str, float] | None = None  # última TurnTagMsg (tag, monotônico)
        self.led_on = False
        self.led_rgb: str | None = None
        self._game: str | None = None
        # (condessa-rotinas R3.3) há jogo aberto? O sinal dos acessórios (``set_jogo``), com o debounce deles
        self._jogo_debounce = acessorio_regra.Debounce()
        # (início calmo, 2026-12-04) as trocas do jogo em fila depois da abertura e de 15 s; o HUD liga
        # (``fila_jogo.FilaJogo``). None = tudo na hora, como antes (testes, ferramentas)
        self.fila: fila_jogo.FilaJogo | None = None
        self._liberadas: frozenset[str] = frozenset(fila_jogo.ETAPAS)
        self._emulacao_real = None  # o emulador aberto de verdade; ``_emulacao`` é o que a fila já soltou
        # a equipe do save aberto nas bandeiras do santuário: só com ``[hud] pokemon_equipe = true``
        self.pokemon_vigia = pokemon_vigia.Vigia(ligado=santo and tela_santuario.pokemon_equipe())
        self._pokemon_versao = 0
        self._emulacao = None  # emulador.Emulacao aberto (o Pikachu no palco); None = nenhum
        # (I1 condessa-acessorios) jogo aberto → acessório e visual da Condessa; MAGI_NO_ACESSORIOS=1 desliga
        self.acessorios = acessorio_hud.Acessorios(condessa) if condessa is not None else None
        # (santuario_jogo) jogo com tema aberto → o santuário troca para ele e volta ao fechar; com
        # ``MAGI_SANTUARIO_TEMA`` (prévias, testes) o tema é fixo e a pasta dos jogos nem é lida
        self.tema_jogo = santuario_jogo.TemaDoJogo() if santo and santuario_jogo.ligado() else None
        # (enfeites por gênero, 2026-12-08) jogo de um gênero aberto → enfeites no quarto padrão; a mesma loja
        # (gêneros e tags) dos acessórios (sem eles, só os jogos sem loja: Minecraft, emulador)
        loja = self.acessorios.seletor.loja if self.acessorios is not None else None
        self.enfeites_jogo = santuario_generos.EnfeitesDoJogo(loja) if santo else None
        # (telas dos PCs, 2026-12-10) jogo aberto → as capturas dele e o tom do gênero nas telas do santuário
        self.telas_jogo = santuario_telas.JogoDasTelas(loja) if santo else None
        self.pikachu_rotina = PikachuRotina()
        self._pk_elemento = None  # o Pikachu do palco (False = não há)
        self._pk_chegou_em: float | None = None
        self._pk_faisca_ok = True
        self._pk_fala: tuple[str | None, float] | None = None  # (linha, quando) depois do rosto
        self._track: tuple | None = None
        self._led_warned = False
        self.news: deque[tuple[str, str]] = deque(maxlen=8)  # Rádio Ayanami: (HH:MM, manchete)
        self.claude = claude  # ClaudeStats (consumo do Claude Code); None = painel sem dado
        self.self_usage = self_usage or SelfUsage()  # o que a própria Condessa gasta (linha no MAGI)
        # nova UI: clock/swap/disco, IP/gateway/DNS e o git do projeto (card CLAUDE CODE)
        self.sys_extra = sys_extra if sys_extra is not None else (SysExtra() if SysExtra else None)
        self.project_cwd = project_cwd or PROJECT_CWD
        self.git = git if git is not None else (GitStatus(self.project_cwd) if GitStatus else None)
        self.extra: dict = {}
        self.netinfo: dict = {}
        self.steam = None if os.environ.get("MAGI_NO_STEAM") == "1" else SteamEstado()
        self.steaminfo: dict = {}
        self.gitinfo: dict = {}
        self.snap = Snapshot()
        self.reactor = Reactor()  # reações dela ao HUD, à música e aos cliques (só rosto/texto)
        self._alvos: list[dict] = []  # expressões do hover, na ordem de ``snap.expressoes`` (alvos do ✗)
        # volume do PipeWire (R2.D): thread de 1 s com wpctl; MAGI_NO_VOLUME=1 desliga (testes)
        if volume is None and Volume is not None and os.environ.get("MAGI_NO_VOLUME") != "1":
            volume = Volume().start()
        self.volume = volume
        # notificações (R2.E): dbus-monitor só escutando Notify; MAGI_NO_NOTIF=1 desliga (testes)
        if notif is None and Notificacoes is not None and os.environ.get("MAGI_NO_NOTIF") != "1":
            notif = Notificacoes().start()
        self.notif = notif
        # sinais menores (R2.G): ventoinha, reinício pendente, capturas; MAGI_NO_EXTRAS=1 desliga
        extras = os.environ.get("MAGI_NO_EXTRAS") != "1"
        if ventoinha is None and Ventoinha is not None and extras:
            ventoinha = Ventoinha().start()
        if reinicio is None and Reinicio is not None and extras:
            reinicio = Reinicio().start()
        if capturas is None and Capturas is not None and extras:
            capturas = Capturas().start()
        self.ventoinha, self.reinicio, self.capturas = ventoinha, reinicio, capturas

    def screen(self, view: str) -> MainScreen | StandbyScreen | LearningScreen:
        self.mascot.layout = "idle" if view == "idle" else "main"  # learning: retrato do painel
        if view == "learning":
            return self.learning
        if view == "idle":
            return self.discreta or self.standby
        return self.main

    # ---------------------------------------------------------------- dados (1 Hz)

    def poll(self, data: dict, fps: float | None, game: str | None, mono: float | None = None,
             wall: float | None = None) -> None:
        mono = time.monotonic() if mono is None else mono
        wall = time.time() if wall is None else wall
        self.net.poll(mono)
        has_gpu = (data or {}).get("vram_txt") not in (None, "--")
        self.history.push(data.get("cpu"), data.get("gpu") if has_gpu else None, data.get("ram"), wall)
        if self.energia is not None:
            self.energia.poll(mono, wall)
        if wall - self._graficos_gravados >= graficos_estado.GRAVAR_S:
            self._graficos_gravados = wall
            graficos_estado.gravar(self.history, self.net, wall)
        self.fps.push(fps, mono)
        self.now_playing.tick(mono)
        self.self_usage.poll(mono)
        self._poll_extra(mono)
        self.atualizar_condessa()  # 1 Hz: a rotina (noite, cochilos) e o sinal de vida do arquivo
        self._pikachu_tick(mono, wall)
        self._sons_tick(mono, wall)
        if game != self._game:
            if game:
                self.events.add(f"jogo detectado: {game}")
            elif self._game:
                self.events.add(f"jogo fechado: {self._game}")
            self._game = game
        np = self.now_playing
        key = (np.title, np.artist) if np.active else None
        if key != self._track:
            if key is not None:
                self.events.add(f"♪ {np.title}" + (f" — {np.artist}" if np.artist else ""))
            self._track = key

    # ---------------------------------------------------------------- o Pikachu (acordo 2026-11-26)

    def set_jogo(self, steam, emulacao, mono: float | None = None):
        """(I1) ``steam``: ``gamerhud.steam_app()`` (``(appid, nome)``, ``(None, MINECRAFT)`` ou None);
        ``emulacao``: a do ``set_emulacao``. Passa pelo seletor (debounce) e aplica no ator; a ``Escolha``."""
        mono = time.monotonic() if mono is None else mono
        # jogo fora da Steam: o nome que o ``poll`` recebeu (``steam_game or fpsrc.name``) é o do MangoHud
        avulso = getattr(self, "_game", None) if not steam else None
        jogos = acessorio_regra.jogos_do_estado(steam, emulacao, avulso)
        self._jogo_debounce.passo("jogo" if jogos else None, mono)
        tema_jogo = getattr(self, "tema_jogo", None)  # (os testes chamam com um objeto parcial)
        pedido = None
        if tema_jogo is not None:
            try:  # o debounce do tema anda sempre (5 s), junto com a espera da fila
                pedido = tema_jogo.atualizar(jogos, mono)
            except Exception:  # noqa: BLE001 - tema quebrado não derruba o HUD
                tema_jogo = None
                import logging
                logging.getLogger(__name__).exception("santuário: falhou o tema do jogo")
        fila = getattr(self, "fila", None)
        if fila is not None:
            chave = frozenset(j.chave for j in jogos) or None
            self._liberadas = fila.passo(chave, mono, self._etapa_ocupada)
        if tema_jogo is not None:
            self._pedir_tema_jogo(pedido)
        _pedir_enfeites(self, jogos, mono)
        _pedir_telas(self, jogos, mono)
        if "roupa" not in _liberadas(self):
            steam, emulacao, avulso = None, None, None  # roupa de sempre até a vez dela
        if self.acessorios is None:
            return None
        try:
            return self.acessorios.atualizar(steam, emulacao, mono, avulso)
        except Exception:  # noqa: BLE001 - acessório quebrado não derruba o HUD
            import logging
            logging.getLogger(__name__).exception("acessorios: falhou ao atualizar")
            return None

    def _pedir_tema_jogo(self, pedido) -> None:
        """(santuario_jogo + fila do jogo) O tema do jogo só entra no santuário na vez do ``cenario``, depois
        da abertura e da espera da fila: antes dela o cenário fica como está (nem o tema de um jogo que já
        valia sai). Voltar à escolha (``pedido`` None: o jogo com tema fechou) não espera, como tudo que
        fecha."""
        if pedido is not None and "cenario" not in _liberadas(self):
            return
        try:
            self.main.pedir_jogo(pedido)
        except Exception:  # noqa: BLE001 - tema quebrado não derruba o HUD
            import logging
            logging.getLogger(__name__).exception("santuário: falhou o tema do jogo")

    def _etapa_ocupada(self, etapa: str) -> bool:
        """A etapa da fila ainda anda (a próxima espera): a troca de tema, a roupa esperando o tempo dela ou
        no meio da magia (até o tcham)."""
        try:
            if etapa == "cenario":  # a magia do tema em andamento, ou o tema do jogo esperando o tempo dele
                tema_jogo = getattr(self, "tema_jogo", None)
                return getattr(self.main, "troca", None) is not None or bool(
                    tema_jogo is not None and tema_jogo.debounce.pendente)
            if etapa == "roupa" and self.acessorios is not None:
                c = self.condessa
                return (self.acessorios.seletor.debounce.pendente or getattr(c, "magia", None) is not None
                        or getattr(c, "_troca_pendente", None) is not None)
        except Exception:  # noqa: BLE001 - um palco estranho não prende a fila
            return False
        return False

    def jogo_aberto(self) -> bool:
        """Há um jogo (Steam, Minecraft ou emulador) aberto, pelo sinal dos acessórios, sem piscar."""
        return self._jogo_debounce.atual is not None

    def _condessa_quieta(self) -> bool:
        """O modo quieto para o Sandevistan dela: só ``graficos_animados = false`` (o ``player`` do santuário
        lê o config). Com jogo aberto ele vale, ao contrário do resto do HUD (Pedro, 2026-12-06: a roupa do
        Cyberpunk só existe com o jogo aberto)."""
        anim = getattr(getattr(self.main, "player", None), "animado", True)
        return anim is False

    def _atividade_visivel(self) -> str:
        """O estado comum, corrigido pelo palco: a placa não diz DORMINDO com ela ainda acordada (a ação
        que acaba, a ida para a fogueira) (condessa-rotinas R7)."""
        a, d = self.estado_condessa.atividade, self.condessa_diretor
        return "acordada" if a != "acordada" and getattr(d, "vida", False) and not d.no_sono else a

    def set_emulacao(self, e, mono: float | None = None, wall: float | None = None) -> None:
        """Emulador Nintendo aberto (``emulador.Emulacao``) ou None. O Pikachu do palco lê do ator; o que a
        Condessa faz com ele (rosto, legenda) sai em ``_pikachu_tick``, quando ele chega e quando sai. Com a
        fila do jogo, a equipe espera a vez das bandeiras e o Pikachu a vez dele."""
        self._emulacao_real = e
        lib = _liberadas(self)
        equipe = e if "bandeiras" in lib else None
        e = e if "pikachu" in lib else None
        antes, self._emulacao = self._emulacao, e
        if self.condessa is not None:
            self.condessa.emulacao = e
        mono = time.monotonic() if mono is None else mono
        wall = time.time() if wall is None else wall
        pk = self._pikachu()
        if e is not None and antes is None:
            self.events.add("pikachu: " + ("pokémon" if e.pokemon else "emulador nintendo"))
            if pk is not None:
                pk.gata_arrepia = self.pikachu_rotina.gata_arrepia(wall)
            else:  # sem a arte dele no PC: a chegada é a abertura do emulador
                self._pikachu_evento("chegou", mono, wall)
        elif e is None and antes is not None and pk is None:
            self._pikachu_evento("saiu", mono, wall)
        self._equipe_tick(equipe)

    def _equipe_tick(self, e) -> None:
        """1 Hz: diz ao vigia o jogo aberto e leva a equipe nova à tela. O vigia lê noutra thread; aqui só
        se olha a ``versao``, por isso nada do Qt roda fora da linha da interface."""
        v = self.pokemon_vigia
        v.ver(e)
        if v.versao != self._pokemon_versao:
            self._pokemon_versao = v.versao
            self.main.definir_equipe(v.equipe)

    def _pikachu(self):
        if self.condessa is None or not hasattr(self.condessa, "elementos"):
            return None
        if self._pk_elemento is None:
            try:
                els = self.condessa.elementos()
            except Exception:  # noqa: BLE001 - palco quebrado: sem Pikachu
                els = []
            self._pk_elemento = next((x for x in els if type(x).__name__ == "Pikachu"), False)
        return self._pk_elemento or None

    def _pikachu_evento(self, ev: str, mono: float, wall: float) -> None:
        r, rot, e = self.reactor, self.pikachu_rotina, self._emulacao
        if ev == "chegou":
            self._pk_chegou_em, self._pk_faisca_ok = mono, True
            fala = rot.chegou(wall, getattr(e, "emulador", ""), bool(getattr(e, "pokemon", False)))
            r.rosto("pikachu_chegou", PK_ROSTO_CHEGADA, mono, "pikachu:chegou")  # §2.2: rosto antes
            if fala:
                self._pk_fala = (self._pikachu_linha(e), mono + PK_FALA_ATRASO_S)
        elif ev == "faisca" and self._pk_faisca_ok:  # §3.1: 1 por sessão
            self._pk_faisca_ok = not r.rosto("pikachu_faisca", PK_ROSTO_FAISCA, mono, "pikachu:faisca")
        elif ev == "saiu":
            self._pk_chegou_em, self._pk_fala = None, None
            rot.saiu(wall)
            r.rosto("pikachu_saiu", PK_ROSTO_SAIDA, mono, "pikachu:saiu")  # §3.3: olha e se ajeita

    def _pikachu_linha(self, e) -> str | None:
        """§1: ``pokemon`` (com o ``letsgo`` no sorteio no Let's Go) ou ``nintendo``."""
        t = self.reactor.taste.lines_for("pikachu")
        opts = list(t.get("pokemon" if getattr(e, "pokemon", False) else "nintendo") or [])
        if getattr(e, "letsgo", False):
            opts += list(t.get("letsgo") or [])
        return self.reactor.rng.choice(opts) if opts else None

    def _pikachu_tick(self, mono: float, wall: float) -> None:
        pk = self._pikachu()
        if pk is not None:
            evs, pk.eventos = list(pk.eventos), []
            for ev in evs:
                self._pikachu_evento(ev, mono, wall)
        if self._pk_fala is not None and mono >= self._pk_fala[1]:
            linha, self._pk_fala = self._pk_fala[0], None
            if linha:
                self.pikachu_rotina.fala(wall, self.reactor.dizer(linha, mono, prio=PK_FALA_PRIO))
        # §3.2: sorriso que escapa (≤ 1/dia, ≥ 20 min com ele, nunca de madrugada nem com o Pedro mal)
        if (self._pk_chegou_em is not None and mono - self._pk_chegou_em >= PK_SORRISO_APOS_S
                and self.magui_state in IDLE_STATES and not (self.mood is not None and self.mood <= 1)
                and not _madrugada(wall) and self.pikachu_rotina.pode_sorrir(wall)
                and self.reactor.rng.random() < PK_SORRISO_CHANCE):
            if self.reactor.rosto("pikachu_sorriso", PK_ROSTO_SORRISO, mono, "pikachu:sorriso"):
                self.pikachu_rotina.sorriu(wall)

    def _sons_tick(self, mono: float, wall: float) -> None:
        if self.condessa is None or not hasattr(self.condessa, "elementos"):
            return
        try:
            elementos = self.condessa.elementos()
            for e in elementos:
                if getattr(e, "NOME", "") == "lobo" and e.ao_uivar is None:
                    e.ao_uivar = lambda agora, lobo=e: self._lobo_uivou(lobo, agora)
            self.sons.olhar(self.condessa, elementos, mono, sons_bichos.hora_local(wall), self.jogo_aberto())
        except Exception:  # noqa: BLE001 - som é enfeite: nunca derruba o poll
            import logging
            logging.getLogger(__name__).exception("sons dos animais: falhou")

    def _lobo_uivou(self, lobo, mono: float) -> None:
        try:
            self.sons.pedir("lobo:uivo", mono, sons_bichos.hora_local(time.time()), self.jogo_aberto(),
                            tocou=lambda atraso: lobo.uivo_com_som(mono + atraso + sons_bichos.UIVO_S))
        except Exception:  # noqa: BLE001 - som é enfeite: nunca derruba o palco
            import logging
            logging.getLogger(__name__).exception("uivo do lobo: falhou")

    def _poll_extra(self, mono: float) -> None:
        """Dados novos do painel; fonte que falha fica sem dado (nunca derruba o poll)."""
        for attr, fn in (("extra", lambda: self.sys_extra.poll() if self.sys_extra else {}),
                         ("netinfo", lambda: net_info(mono) if net_info else {}),
                         ("steaminfo", lambda: {"estado": self.steam.poll(mono)} if self.steam else {}),
                         ("gitinfo", lambda: self._git_poll(mono))):
            try:
                setattr(self, attr, dict(fn() or {}))
            except Exception:  # noqa: BLE001 - leitura de /sys, rede ou git que falhou
                setattr(self, attr, {})

    def _git_poll(self, mono: float) -> dict:
        return self.git.poll(mono) if self.git else {}

    def claude_alive(self) -> bool:
        """● ONLINE do card CLAUDE CODE: o ``claude`` rodando num terminal de fora (processos vistos
        pelo ``ClaudeStats``, a mesma fonte das reações do ``det_claude``)."""
        view = getattr(self.claude, "view", None)
        return (getattr(view, "running", 0) or 0) > 0

    def build(self, data: dict, *, spec=(), pads=(), gaming: bool = False) -> Snapshot:
        self.snap = build_snapshot(
            data, spec=spec, pads=pads, gaming=gaming, fps=self.fps.snapshot(), net=self.net,
            history=self.history, now_playing=self.now_playing, events=self.events,
            led_on=self.led_on, led_rgb=self.led_rgb, magui_state=self.magui_state,
            mouth_level=self.mouth_level, caption=self.caption, mood=self.mood,
            self_usage=self.self_usage.view, extra=self.extra, netinfo=self.netinfo, git=self.gitinfo)
        self.snap.steam = self.steaminfo.get("estado")
        self.snap.energia = self.energia.leitura() if self.energia is not None else None
        head = getattr(self.git, "head", None)
        self.snap.git_head = head if isinstance(head, str) else None
        self.snap.turn_tag = self.turn_tag
        self.snap.volume = getattr(self.volume, "atual", None)
        self.snap.notif = getattr(self.notif, "atual", None)
        self.snap.fan = getattr(self.ventoinha, "atual", None)
        self.snap.reinicio = getattr(self.reinicio, "atual", None)
        self.snap.captura = getattr(self.capturas, "atual", None)
        self.snap.project = self.project_cwd
        self.snap.claude_online = self.claude_alive()
        self.snap.news = list(self.news)
        self.snap.claude = self.claude.view if self.claude is not None else None
        self.snap.lm_on = bool(getattr(self.learning.info, "mode_on", False))
        self._react(time.monotonic())
        return self.snap

    def _react(self, mono: float) -> None:
        r = self.reactor
        r.observe(self.snap, mono)
        if self.magui_state not in IDLE_STATES:
            r.cancel()
        self.mascot.react(r.active(mono), r.until)
        set_rest = getattr(self.mascot, "set_rest", None)  # o rosto parado pela faixa/momento
        if set_rest is not None and r.repouso is not None:
            set_rest(r.repouso)
        s = self.snap  # o medidor dela (acordo §6): ânimo, cor da faixa, momento e 3 causas
        s.mood_dela, s.mood_dela_cor, s.momento, s.causas = r.medidor(mono)
        self._hover_dados()
        if self.caption is None and self.magui_state in IDLE_STATES:
            self.snap.caption = r.caption(mono)  # a fala dela (texto, sem voz)

    def _hover_dados(self) -> None:
        """Hover do medidor (acordo-pj §3–§4): placar, "ajustes: N" e as 3 últimas expressões."""
        r, s = self.reactor, self.snap
        pl = r.placar_resumo() or {}
        s.placar, s.placar_ultimos = pl.get("texto"), tuple(pl.get("ultimos") or ())
        s.ajustes = r.ajustes()
        self._alvos = r.ultimas_expressoes(3)
        agora = r.clock()
        s.expressoes = tuple((expressao_texto(x), agora - float(x.get("t") or agora)) for x in self._alvos)

    def sem_sentido(self, idx: int | None = None, gesto: str = "hover",
                    mono: float | None = None) -> dict | None:
        """"Isso foi sem sentido" (acordo-pj §4): ``idx`` = a expressão do ✗ (em ``snap.expressoes``);
        None = a última expressão, agora (o atalho). Ela faz o "hm… anotado"; devolve a linha gravada."""
        mono = time.monotonic() if mono is None else mono
        alvo = None
        if idx is not None:
            if not 0 <= idx < len(self._alvos):
                return None
            alvo = self._alvos[idx]
        linha = self.reactor.marcar_sem_sentido(alvo, gesto, now=mono)
        if self.magui_state in IDLE_STATES:
            self.mascot.react(self.reactor.active(mono), self.reactor.until)
        self._hover_dados()
        return linha

    def atalho_sem_sentido(self) -> str:
        """Tecla do "sem sentido" (``[vida.sem_sentido] atalho``, QKeySequence); vazio = sem atalho."""
        return str((self.reactor.vida.get("sem_sentido") or {}).get("atalho") or "").strip()

    def on_click(self, target: str, mono: float | None = None) -> None:
        """Clique do Pedro no HUD: ela olha para lá (e às vezes comenta em texto). O ✗ do hover
        (``sem_sentido:i``) marca a expressão, sem virar clique para ela olhar."""
        mono = time.monotonic() if mono is None else mono
        if target.startswith(SEM_SENTIDO):
            self.sem_sentido(int(target[len(SEM_SENTIDO):]), "hover", mono)
            return
        self.reactor.on_click(target, mono)
        if self.magui_state in IDLE_STATES:
            self.mascot.react(self.reactor.active(mono), self.reactor.until)

    def on_hover(self, evento: str, mono: float | None = None) -> None:
        """Mouse no retrato (R2.A): ``in``/``move``/``out`` e gestos ``dbl``/``long``/``arrasto``;
        a reação sai no próximo tick pelo ``det_entrada``."""
        self.reactor.on_hover(evento, time.monotonic() if mono is None else mono)

    # ---------------------------------------------------------------- LED (RGB Sync)

    def set_led(self, on: bool, rgb: str | None) -> None:
        """`on` = RGB Sync ligado; `rgb` = cor do OpenRGB ou None se ele não respondeu (visual off)."""
        if on and rgb is None and not self._led_warned:
            self.events.add("openrgb sem resposta · led off")
            self._led_warned = True
        elif rgb is not None or not on:
            self._led_warned = False
        self.led_on, self.led_rgb = bool(on), (rgb if on else None)

    # ---------------------------------------------------------------- Magui (hud_bridge)

    def set_state(self, expr: str) -> None:
        if expr not in EXPRESSIONS:
            return
        if self.magui_state == "sleeping" and expr != "sleeping":
            self.events.add("magui ativada")
        self.magui_state = expr
        self.sons.ocupar(expr != "sleeping")  # ela ouve, pensa ou fala: animal nenhum por cima (R23)
        self.snap.magui_state = expr
        self.mascot.set_expression(expr)
        self.atualizar_condessa()
        d = self.condessa_diretor
        if d is not None:  # o diretor escolhe o clipe; o face_tick do HUD repinta
            d.estado(expr)

    def set_mouth(self, level: float) -> None:
        self.mouth_level = min(1.0, max(0.0, float(level)))
        self.snap.mouth_level = self.mouth_level  # o paint repassa o snapshot ao mascote
        self.mascot.set_level(self.mouth_level)
        d = self.condessa_diretor
        if d is not None:  # boca do sprite pela amplitude (quadros de ``bocas``)
            d.boca(self.mouth_level)

    def set_fala(self, ativa: bool) -> None:
        """Ela está falando (a fase do turno do HUD, ``TurnPhase.speaking``): vai ao diretor do sprite."""
        d = self.condessa_diretor
        if d is not None:
            d.fala(bool(ativa))
        if ativa != self._falando:  # fala por texto: o estado do núcleo continua "sleeping"
            self._falando = ativa
            self.sons.ocupar(ativa or self.magui_state != "sleeping")

    @property
    def condessa_diretor(self):
        """O diretor do sprite do palco (``hud/wired/diretor.py``), se houver sprite."""
        return getattr(self.condessa, "diretor", None) if self.condessa is not None else None

    def set_caption(self, txt: str | None) -> None:
        self.caption = txt or None

    def caption_rects(self, txt: str | None, view: str, size: QSize) -> list[QRect]:
        """Legenda que se escreve conforme ela fala (várias vezes por segundo): troca só o texto,
        sem remontar o Snapshot, e devolve os retângulos do grupo da fala a redesenhar (vazio =
        não mudou)."""
        txt = txt or None
        if txt == self.caption and txt == self.snap.caption:
            return []
        self.caption = self.snap.caption = txt
        return self.screen(view).group_rects("talk", size)

    def gravar_estado(self, final: bool = False, wall: float | None = None) -> None:
        """Grava os gráficos e a conta da energia (``final``: o HUD fechando; o intervalo em curso do LOAD
        HISTORY vira ponto). Chamado no fechamento (``stop_readers`` e o ``aboutToQuit`` do HUD); nunca
        levanta."""
        wall = time.time() if wall is None else wall
        try:
            if final:
                self.history.fechar(wall)
            graficos_estado.gravar(self.history, self.net, wall)
            self._graficos_gravados = wall
            if self.energia is not None:
                self.energia.gravar(wall)
        except Exception:  # noqa: BLE001 - fechando: nada aqui segura o HUD
            import logging

            logging.getLogger(__name__).exception("gravar_estado: falhou")

    def stop_readers(self) -> None:
        """Fecha os leitores em thread das reações (volume, notificações, ventoinha, reinício,
        capturas) e solta a luz na GPU. Chamado no fechamento do HUD; as threads são daemon, isto só adianta
        o fim."""
        self.gravar_estado(final=True)
        self.pokemon_vigia.parar()
        if hasattr(self.main, "fechar_luz"):
            self.main.fechar_luz()
        self.sons.fechar()
        for r in (self.volume, self.notif, self.ventoinha, self.reinicio, self.capturas):
            stop = getattr(r, "stop", None)
            if stop is not None:
                try:
                    stop()
                except Exception:  # noqa: BLE001 - fechando: um leitor com erro não segura os outros
                    pass

    def atualizar_condessa(self) -> condessa_estado.Estado:
        """O estado comum dela (atividade, fala, humor) a partir do núcleo; publica para o overlay."""
        try:
            self.estado_condessa = self.fonte_condessa.atualizar(
                self.magui_state, self.mood, vigilia=getattr(self.condessa_diretor, "em_vigilia", False))
        except Exception:  # noqa: BLE001 - o estado comum é enfeite: nunca derruba o HUD
            pass
        return self.estado_condessa

    def set_mood(self, v: int | None) -> None:
        self.mood = None if v is None else max(0, min(4, int(v)))
        self.atualizar_condessa()
        d = self.condessa_diretor
        if d is not None and hasattr(d, "humor"):  # o termômetro decide como ela comemora
            d.humor(self.mood)

    def set_turn_tag(self, tag: str | None, mono: float | None = None) -> None:
        """Última tag do turno do Pedro (``TurnTagMsg``, R2.B) com a hora de chegada (monotônica)."""
        self.turn_tag = None if not tag else (str(tag), time.monotonic() if mono is None else mono)
        self.snap.turn_tag = self.turn_tag

    def set_think(self, kind: str, tool: str | None, mono: float | None = None, n: int = 0) -> None:
        """Aviso de espera do núcleo (``ThinkMsg``, espera viva): repassa ao retrato (pose de pensar).
        Retrato sem pose de pensar (quadros, mascote simples) ignora."""
        set_think = getattr(self.mascot, "set_think", None)
        if set_think is not None:
            set_think(kind, tool or None, time.monotonic() if mono is None else mono, n=n)

    def on_card(self, card: dict, wall: float | None = None, now: float | None = None) -> None:
        title = card.get("title")
        if is_pairing(card):  # cartão próprio; o código não vai para o rodapé de eventos
            self.pairing_card.set(card, time.monotonic() if now is None else now)
            return
        if card.get("source") == RADIO_SOURCE and title:
            hhmm = time.strftime("%H:%M", time.localtime(time.time() if wall is None else wall))
            if not self.news or self.news[0][1] != title:  # "conta mais" repete o card: não duplica
                self.news.appendleft((hhmm, title))
            self.snap.news = list(self.news)
            return
        if card.get("level") in ALERT_LEVELS and title:
            self.events.add(f"⚠ {title}")

    def on_connected(self, up: bool) -> None:
        # núcleo fora do ar: o retrato na GPU mostra interferência de sinal até voltar
        if hasattr(self.mascot, "glitch"):
            self.mascot.glitch = 0.0 if up else 0.6
        if not up:
            self.set_state("sleeping")
            self.set_caption(None)

    # ---------------------------------------------------------------- cliques

    # ---------------------------------------------------------------- cartão LAST SESSION (LM4.6)

    def _lm_now(self) -> float:
        return getattr(self.learning.info, "clock", time.monotonic)()

    def pairing_now(self, now: float | None = None) -> dict | None:
        """Cartão do código de pareamento visível agora (Y6.6c), senão None."""
        return self.pairing_card.current(time.monotonic() if now is None else now)

    def pairing_deadline(self) -> float | None:
        return self.pairing_card.deadline() if self.pairing_now() is not None else None

    def pairing_close(self) -> None:
        self.pairing_card.close()

    def summary_now(self, now: float | None = None) -> dict | None:
        """Resumo da última sessão se o cartão está visível agora (``visible(now)``), senão None."""
        return self.summary_card.current(self.learning.info, self._lm_now() if now is None else now)

    def summary_mode(self, on: bool, now: float | None = None) -> None:
        """``lm_mode`` confirmado: ``off`` marca o instante (descarte do resumo > 10 s); ``on``
        esconde o cartão."""
        self.summary_card.mode(on, self._lm_now() if now is None else now)

    def summary_close(self) -> None:
        """Clique no cartão: fecha (só este resumo)."""
        self.summary_card.close(getattr(self.learning.info, "summary_at", None))

    def summary_deadline(self, now: float | None = None) -> float | None:
        """Instante (monotônico) em que o cartão visível some sozinho; None sem cartão."""
        if self.summary_now(now) is None:
            return None
        return self.summary_card.deadline(getattr(self.learning.info, "summary_at", None))

    def hit(self, pos: QPoint | QPointF, size: QSize, view: str, detail: str | None = None) -> str | None:
        """Alvo do clique: "led", "prev"/"playpause"/"next", "card:cpu|gpu|ram", "detail" (fecha
        o painel aberto), "face" (mascote → push-to-talk), "lm_summary" (cartão LAST SESSION,
        LM4.6: fecha), "learning" (LM1.7: o HUD pede ``lm_mode``; o botão LEARNING do topo da tela pixel e o
        ``[ LEARNING ]`` da espera antiga), "learning_rodape" (2026-12-06: o "LEARNING · " antes do META+M no
        rodapé do santuário, da tela pixel e do Modo Discreto; o mesmo pedido, com o tcham) ou None. Na view
        learning só os alvos
        da ``LearningScreen`` (END SESSION → "learning"): o retrato não é push-to-talk lá; os
        eventos de mouse dessa view vão por ``learning_mouse``."""
        if view == "learning":
            return self.learning.hit_test(pos, size)
        scr = self.screen(view)
        s = scr.scale(size)
        pt = QPointF(pos.x() / s, pos.y() / s)
        if view != "idle" and detail and DETAIL_RECT.contains(pt):
            return "detail"
        i = scr.tip_hit(pos, size)  # ✗ do hover do medidor: por cima de tudo
        if i is not None:
            return f"{SEM_SENTIDO}{i}"
        if scr.SUMMARY_RECT.contains(pt) and self.pairing_now() is not None:
            return "pairing"  # cartão do código de pareamento: clique fecha (Y6.6c)
        if scr.SUMMARY_RECT.contains(pt) and self.summary_now() is not None:
            return "lm_summary"  # cartão LAST SESSION: clique fecha (LM4.6)
        if scr.MASCOT_RECT.contains(pt):
            return "face"
        return scr.hit_test(pos, size)

    def learning_mouse(self, kind: str, pos: QPoint | QPointF, size: QSize,
                       delta: float = 0.0) -> str | None:
        """Despachante único do mouse na view learning (LM1.6): press/move/release/double/wheel
        em pixels do widget → ``LearningScreen.mouse`` em coordenadas lógicas. Devolve o alvo de
        um clique (``"learning"``) ou ``None``. Duplo clique nunca fecha nada (só seleção, LM2.2)."""
        s = self.learning.scale(size)
        return self.learning.mouse(kind, (pos.x() / s, pos.y() / s), delta)

    def player(self, target: str) -> bool:
        """Controles do Spotify (MPRIS). True se `target` era um deles."""
        np = self.now_playing
        action = {"prev": np.previous, "playpause": np.play_pause, "next": np.next}.get(target)
        if action is None:
            return False
        action()
        return True

    # ---------------------------------------------------------------- detalhes por processo

    @staticmethod
    def detail_rect(size: QSize) -> QRect:
        return dev_rect(DETAIL_RECT, size.width() / 1920.0)

    def paint_detail(self, p: QPainter, size: QSize, region: QRect, kind: str, rows) -> None:
        """Painel de detalhes (`ProcStats.poll`) sobre o "cam 01" do painel completo. ``kind="academia"``: a
        visão geral da academia, pintada pela tela do santuário (``TelaSantuario.pintar_visao``)."""
        if kind == "academia":
            pintar = getattr(self.main, "pintar_visao", None)
            if pintar is not None:
                pintar(p, size, region)
            return
        dev = self.detail_rect(size)
        if not region.intersects(dev):
            return
        name, sub, base = DETAIL_INFO.get(kind, DETAIL_INFO["cpu"])
        col = color(self.led_rgb) if (self.led_on and self.led_rgb) else color(base)
        s = size.width() / 1920.0
        r = DETAIL_RECT
        p.save()
        p.setClipRect(region.intersected(dev))
        p.scale(s, s)
        p.fillRect(r, color(PANEL))
        p.fillRect(r, alpha(col, 14))
        x0, x1 = r.left() + 22, r.right() - 22
        heading(p, x0, r.top() + 42, name, px=26, color_=col)
        label(p, x0, r.top() + 64, sub, upper=False)
        label(p, x1, r.top() + 42, "✕ fechar · 閉じる", color_=TEXT, align=R)
        p.fillRect(QRectF(x0, r.top() + 78, x1 - x0, 1), color(LINE))
        if not rows:
            text(p, r.center().x(), r.center().y(), "解析中 · analisando", key="jp", px=16, color_=TEXT_DIM,
                 align=C)
            p.restore()
            return
        scale = max(rows[0][1], 2.0 if kind == "mem" else 10.0)
        row_h = min(46.0, (r.bottom() - 18 - (r.top() + 90)) / max(8, len(rows)))
        for i, (app, val, extra) in enumerate(rows[:8]):
            y = r.top() + 90 + i * row_h
            cy = y + row_h / 2
            if i % 2 == 0:
                p.fillRect(QRectF(x0 - 8, y, x1 - x0 + 16, row_h - 2), alpha(col, 10))
            label(p, x0, cy + 4.5, f"{i + 1:02d}", color_=col)
            text(p, x0 + 30, cy + 5, app, px=13, max_w=160)
            kit.segments(p, QRectF(x0 + 200, cy - 5, 120, 10), 20, min(100.0, 100.0 * val / scale), col)
            label(p, x0 + 400, cy + 4.5, extra or "", px=11, upper=False, align=R)
            main = f"{val:.1f} GB" if kind == "mem" else f"{val:.1f}%"
            text(p, x1, cy + 5, main, px=14, color_=TEXT, align=R)
        p.restore()


__all__ = ["CARD_DETAIL", "DETAIL_RECT", "LM_RETURN_VIEWS", "NA", "PLAYER", "WiredUI", "build_snapshot",
           "learning_toggle", "rgb_hex", "short_gpu"]

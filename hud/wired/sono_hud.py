"""O HUD dorme (frente C do ``specs/pc-leve-ayanami/PLANO.md``, 2026-12-10; terminado em 2026-12-30).

Três estados, decididos a cada tique do cenário:

- **dormindo**: não dá para ver o HUD (janela escondida, coberta por outra em tela cheia no monitor dele,
  tela bloqueada ou o monitor dele apagado). Nada é desenhado e a luz da GPU para (``a_vista = False``). O
  cenário ainda anda um passo por segundo (``DORMINDO_S``), para nada acumular e dar um salto quando acordar.
- **cochilo**: o HUD aparece, mas ninguém mexe no PC há ``[hud] cochilo_min`` minutos (padrão 5, aprovado
  pelo Pedro). O cenário segue, no máximo a ``COCHILO_QPS`` quadros por segundo: a "respiração" mínima. Com
  jogo aberto não cochila (o controle não conta como "mexer" e o HUD está à vista), nem por
  ``ATIVIDADE_S`` depois de a Condessa falar ou chegar um aviso.
- **acordado**: o ritmo de sempre. Um jogo no **outro** monitor não muda nada: o HUD segue acordado.

De onde vem cada sinal (nada de polling pesado):

- coberto: um script curto no KWin (``script_coberto``) olha as janelas do monitor do HUD e avisa pelo D-Bus
  só quando muda. O Wayland não conta isso ao programa: no KWin 6.7 a janela coberta segue recebendo os
  avisos de quadro e o ``isExposed()`` do Qt fica ``True`` (medido em 2026-12-30);
- tela bloqueada: o sinal ``ActiveChanged`` do ``org.freedesktop.ScreenSaver`` (KDE), lido uma vez no
  começo pelo ``GetActive``;
- monitor apagado: o ``/sys/class/drm/card*-<conector>/dpms`` do monitor do HUD, lido no máximo a cada
  ``DPMS_S`` (apagado, a cada ``DPMS_APAGADO_S``, para acordar logo);
- ninguém mexendo: o ``magi-ocioso`` (``hud/system/ocioso``), que escreve "ocioso"/"ativo" quando o
  compositor avisa. Sem ele (não compilado, X11), o HUD nunca cochila.

Quem acorda o HUD chama ``ao_mudar`` na hora, sem esperar o próximo tique. ``MAGI_SONO=0`` ou
``[hud] sono = false`` desliga tudo.
"""

from __future__ import annotations

import glob
import logging
import math
import os
import shutil
import time
import tomllib
from collections.abc import Callable
from pathlib import Path

log = logging.getLogger(__name__)

COCHILO_MIN = 5.0  # minutos sem mexer = cochilo (Pedro, 2026-12-10)
COCHILO_QPS = 4  # quadros por segundo no cochilo
DORMINDO_S = 1.0  # um passo do cenário por segundo, sem desenhar
COBERTO_S = 1.0  # coberto por menos que isto não conta (a animação da janela que abre, um Alt+Tab)
ATIVIDADE_S = 30.0  # a Condessa falou ou chegou um aviso: sem cochilo por este tempo
DPMS_S = 2.0  # de quanto em quanto tempo o estado do monitor é relido
DPMS_APAGADO_S = 0.25  # com ele apagado: acender não pode mostrar a tela parada
OCIOSO_BIN = Path.home() / ".local/share/gamerhud/magi-ocioso"
SCRIPT = "magi-sono"  # o nome do script no KWin

ACORDADO, COCHILO, DORMINDO = "acordado", "cochilo", "dormindo"


def ler_config(caminho: Path) -> tuple[bool, float]:
    """``[hud] sono`` e ``[hud] cochilo_min`` → (ligado, segundos até o cochilo; ``inf`` = nunca cochila).
    Ausente ou estranho fica no padrão."""
    try:
        hud = tomllib.loads(caminho.read_text(encoding="utf-8")).get("hud")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        hud = None
    hud = hud if isinstance(hud, dict) else {}
    v = hud.get("cochilo_min", COCHILO_MIN)
    if v is False or (not isinstance(v, bool) and v == 0):
        minutos = math.inf
    elif isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v) or v < 0:
        minutos = COCHILO_MIN
    else:
        minutos = float(v)
    return hud.get("sono", True) is not False, minutos * 60


def decidir(visivel: bool, bloqueada: bool, monitor_ligado: bool, ocioso: bool, coberto: bool = False) -> str:
    """O estado do HUD a partir dos sinais (pura, testável)."""
    if not visivel or bloqueada or coberto or not monitor_ligado:
        return DORMINDO
    if ocioso:
        return COCHILO
    return ACORDADO


def prazo(estado: str, deadline: float, agora: float) -> float:
    """O próximo tique: dormindo, um por segundo; no cochilo, nunca antes de 1/COCHILO_QPS."""
    if estado == DORMINDO:
        return agora + DORMINDO_S
    if estado == COCHILO:
        return max(deadline, agora + 1.0 / COCHILO_QPS)
    return deadline


def dpms_ligado(conector: str | None, base: str = "/sys/class/drm") -> bool:
    """``False`` só quando o arquivo ``dpms`` do conector diz ``Off``; sem conector ou sem arquivo, ligado."""
    if not conector:
        return True
    for f in glob.glob(os.path.join(base, f"card*-{conector}", "dpms")):
        try:
            return Path(f).read_text(encoding="ascii").strip() != "Off"
        except OSError:
            return True
    return True


def ler_linha(estado_ocioso: bool, linha: str) -> bool:
    """Uma linha do ``magi-ocioso`` muda o estado; qualquer outra coisa não mexe."""
    linha = linha.strip()
    if linha == "ocioso":
        return True
    if linha == "ativo":
        return False
    return estado_ocioso


# O script do KWin. Coberto = uma janela comum acima do HUD, opaca, do tamanho do monitor dele inteiro e em
# tela cheia (ou sem borda e não maximizada: o jogo "janela sem borda"). Maximizada não conta: pode ser um
# terminal translúcido, e o KWin não diz. As janelas do próprio HUD (a capa da abertura) e as que não pegam
# foco (o overlay da Condessa) também não. O HUD minimizado ou em outra área de trabalho conta como coberto.
_JS = """(function () {
    var PID = %(pid)d, ultimo = null, ouvidas = {}, espera = new QTimer();
    function aqui(w) {
        var d = workspace.currentDesktopForScreen ? workspace.currentDesktopForScreen(w.output)
                                                  : workspace.currentDesktop;
        var a = w.activities;
        return !w.deleted && !w.minimized && !w.hidden
            && (w.onAllDesktops || w.desktops.indexOf(d) >= 0)
            && (!a || a.length === 0 || a.indexOf(workspace.currentActivity) >= 0);
    }
    function cobre(w, hud) {
        if (w.pid === PID || w.stackingOrder < hud.stackingOrder || w.output !== hud.output) return false;
        if (!w.normalWindow || !w.wantsInput || w.opacity < 0.999 || !aqui(w)) return false;
        if (!w.fullScreen && !(w.noBorder && w.maximizeMode === 0)) return false;
        var g = w.frameGeometry, t = hud.output.geometry;
        return g.x <= t.x && g.y <= t.y && g.x + g.width >= t.x + t.width && g.y + g.height >= t.y + t.height;
    }
    function olhar() {
        var ws = workspace.windowList(), hud = null, i;
        for (i = 0; i < ws.length; i++)
            if (ws[i].pid === PID && !ws[i].deleted && ws[i].caption.indexOf("%(titulo)s") === 0) hud = ws[i];
        if (hud === null) return;
        var c = !aqui(hud);
        for (i = 0; i < ws.length && !c; i++) c = cobre(ws[i], hud);
        if (c !== ultimo) {
            ultimo = c;
            callDBus("%(destino)s", "%(caminho)s", "", "coberto", c);
        }
    }
    function logo() { if (!espera.active) espera.start(); }
    function ouvir(w) {
        var id = String(w.internalId);
        if (ouvidas[id]) return;
        ouvidas[id] = true;
        ["fullScreenChanged", "minimizedChanged", "hiddenChanged", "outputChanged", "frameGeometryChanged",
         "stackingOrderChanged", "opacityChanged", "desktopsChanged", "activitiesChanged", "maximizedChanged",
         "captionChanged"].forEach(function (s) { if (w[s]) w[s].connect(logo); });
    }
    espera.interval = 0;
    espera.singleShot = true;
    espera.timeout.connect(olhar);
    workspace.windowList().forEach(ouvir);
    workspace.windowAdded.connect(function (w) { ouvir(w); logo(); });
    workspace.windowRemoved.connect(function (w) { delete ouvidas[String(w.internalId)]; logo(); });
    ["windowActivated", "currentDesktopChanged", "currentActivityChanged", "screensChanged"].forEach(
        function (s) { if (workspace[s]) workspace[s].connect(logo); });
    olhar();
})();
"""
CAMINHO_DBUS = "/MagiSono"


def script_coberto(pid: int, titulo: str, destino: str) -> str:
    """O script do KWin para o HUD ``titulo`` do processo ``pid``; ``destino``: o nome dele no D-Bus."""
    return _JS % {"pid": pid, "titulo": titulo, "destino": destino, "caminho": CAMINHO_DBUS}


class SonoHud:
    """Junta os sinais. ``conector()`` dá o nome do monitor do HUD (``QScreen.name()``, ex.: ``DP-2``);
    ``jogando()``: tem jogo aberto?; ``ao_mudar()`` é chamado assim que um sinal muda."""

    def __init__(self, parent=None, conector=None, relogio=time.monotonic, jogando=None,
                 ao_mudar: Callable[[], None] | None = None, config: Path | None = None):
        self.ligado, self.ocioso_s = os.environ.get("MAGI_SONO", "1") != "0", COCHILO_MIN * 60
        if self.ligado and config is not None:
            self.ligado, self.ocioso_s = ler_config(config)
        self.conector = conector or (lambda: None)
        self.jogando = jogando or (lambda: False)
        self.ao_mudar = ao_mudar or (lambda: None)
        self.relogio = relogio
        self.bloqueada = False
        self.ocioso = False
        self._coberto_desde: float | None = None
        self._ativo_ate = -math.inf
        self._monitor = True
        self._dpms_em = -math.inf
        self._proc = None
        self._receptor = self._vigia_kwin = self._parent = None
        self.ultimo = ACORDADO
        if self.ligado and parent is not None:
            self._parent = parent
            self._ouvir_dbus(parent)
            self._ouvir_ocioso(parent)

    # ---------- sinais ----------
    def coberto(self, sim: bool) -> None:
        """O KWin avisou: coberto (vale depois de ``COBERTO_S``) ou à vista (vale já)."""
        if not sim:
            self._coberto_desde = None
            self.ao_mudar()
        elif self._coberto_desde is None:
            self._coberto_desde = self.relogio()

    def bloquear(self, sim: bool) -> None:
        self.bloqueada = sim
        self.ao_mudar()

    def ocupar(self, ocioso: bool) -> None:
        """Ninguém mexe há um tempo (``True``) ou voltaram a mexer: aí o monitor também pode ter acendido."""
        if ocioso != self.ocioso:
            self.ocioso = ocioso
            if not ocioso:
                self._dpms_em = -math.inf
            self.ao_mudar()

    def atividade(self) -> None:
        """A Condessa falou, ouviu ou chegou um aviso: quem está perto do PC vai olhar para o HUD."""
        self._ativo_ate = self.relogio() + ATIVIDADE_S

    def viram(self) -> None:
        """O mouse passou no HUD: coberto ele não está (se o aviso do KWin se perdeu, isto conserta)."""
        if self._coberto_desde is not None:
            self.coberto(False)

    def _ouvir_dbus(self, parent) -> None:
        try:
            from PySide6.QtCore import SLOT, QObject, Slot
            from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusServiceWatcher
            from PySide6.QtGui import QGuiApplication

            sono = self

            class _Receptor(QObject):
                @Slot(bool)
                def mudou(self, ativo):
                    sono.bloquear(bool(ativo))

                @Slot(bool)
                def coberto(self, sim):
                    sono.coberto(bool(sim))

            self._receptor = _Receptor(parent)
            bus = QDBusConnection.sessionBus()
            nome, caminho = "org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver"
            if not bus.connect(nome, caminho, nome, "ActiveChanged", self._receptor, SLOT("mudou(bool)")):
                log.info("sono: o sinal de tela bloqueada não ligou")
            r = QDBusInterface(nome, caminho, nome, bus).call("GetActive")
            args = r.arguments() if r is not None else []
            self.bloqueada = args[0] is True if args else False
            if QGuiApplication.platformName() != "wayland":  # offscreen e X11: sem script no KWin
                return
            bus.registerObject(CAMINHO_DBUS, self._receptor, QDBusConnection.RegisterOption.ExportAllSlots)
            # o KWin reiniciou: o script se foi com ele, e o "coberto" de antes não vale mais
            modo = QDBusServiceWatcher.WatchModeFlag.WatchForRegistration
            self._vigia_kwin = QDBusServiceWatcher("org.kde.KWin", bus, modo, parent)
            self._vigia_kwin.serviceRegistered.connect(lambda *_: self._por_script())
            self._por_script()
        except Exception:  # noqa: BLE001 - sem D-Bus o HUD só não sabe que está coberto ou bloqueado
            log.info("sono: sem os sinais do D-Bus", exc_info=True)

    def _por_script(self) -> None:
        """Carrega o script no KWin (no lugar do que um HUD morto tenha deixado)."""
        from PySide6.QtDBus import QDBusConnection, QDBusInterface

        self.coberto(False)
        bus = QDBusConnection.sessionBus()
        kwin = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", bus)
        if not kwin.isValid():
            log.info("sono: sem o KWin; coberto por outra janela o HUD não dorme")
            return
        pasta = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
        arq = pasta / f"{SCRIPT}.js"
        js = script_coberto(os.getpid(), self._parent.windowTitle(), bus.baseService())
        arq.write_text(js, encoding="utf-8")
        kwin.call("unloadScript", SCRIPT)
        args = kwin.call("loadScript", str(arq), SCRIPT).arguments()
        if not args or not isinstance(args[0], int) or args[0] < 0:
            log.warning("sono: o KWin recusou o script; coberto por outra janela o HUD não dorme")
            return
        QDBusInterface("org.kde.KWin", f"/Scripting/Script{args[0]}", "org.kde.kwin.Script", bus).call("run")

    def _ouvir_ocioso(self, parent) -> None:
        if not math.isfinite(self.ocioso_s):
            return
        exe = str(OCIOSO_BIN) if OCIOSO_BIN.is_file() else shutil.which("magi-ocioso")
        if not exe:
            log.info("sono: magi-ocioso não instalado; o HUD não cochila")
            return
        try:
            from PySide6.QtCore import QProcess

            p = QProcess(parent)
            p.setProgram(exe)
            p.setArguments([str(max(1, round(self.ocioso_s)))])
            p.readyReadStandardOutput.connect(self._ler_ocioso)
            p.finished.connect(lambda *_: self.ocupar(False))
            p.start()
            self._proc = p
        except Exception:  # noqa: BLE001
            log.info("sono: magi-ocioso não abriu", exc_info=True)

    def _ler_ocioso(self) -> None:
        p = self._proc
        while p is not None and p.canReadLine():
            self.ocupar(ler_linha(self.ocioso, bytes(p.readLine()).decode("utf-8", "replace")))

    def monitor_ligado(self) -> bool:
        agora = self.relogio()
        if agora - self._dpms_em >= (DPMS_S if self._monitor else DPMS_APAGADO_S):
            self._dpms_em = agora
            self._monitor = dpms_ligado(self.conector())
        return self._monitor

    # ---------- uso pelo HUD ----------
    @property
    def dormindo(self) -> bool:
        """Ninguém vê: não pinta. Com o sono desligado, nunca."""
        return self.ligado and self.ultimo == DORMINDO

    def estado(self, visivel: bool) -> str:
        if not self.ligado:
            return ACORDADO if visivel else DORMINDO
        agora = self.relogio()
        coberto = self._coberto_desde is not None and agora - self._coberto_desde >= COBERTO_S
        ocioso = self.ocioso and agora >= self._ativo_ate and not self.jogando()
        e = decidir(visivel, self.bloqueada, self.monitor_ligado(), ocioso, coberto)
        if e != self.ultimo:
            log.warning("sono: %s -> %s", self.ultimo, e)  # raro (poucas vezes por dia): aparece no journal
            self.ultimo = e
        return e

    def presenca(self) -> tuple[bool | None, float]:
        """(sem mouse/teclado?, há quantos segundos). ``None`` = o ``magi-ocioso`` não está rodando:
        parado ele não avisa a volta, e o último valor valeria para sempre."""
        p = self._proc
        if p is None or p.state() != p.ProcessState.Running:
            return None, 0.0
        return self.ocioso, self.ocioso_s if self.ocioso else 0.0

    def espera(self) -> float:
        """Dormindo, em quanto tempo olhar os sinais de novo: só o monitor apagado precisa ser perguntado."""
        return DORMINDO_S if self._monitor else DPMS_APAGADO_S

    def parar(self) -> None:
        p, self._proc = self._proc, None
        if p is not None:
            p.finished.disconnect()
            p.kill()
            p.waitForFinished(500)
        v, self._vigia_kwin = self._vigia_kwin, None
        if v is not None:
            from PySide6.QtDBus import QDBusConnection, QDBusInterface

            QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                           QDBusConnection.sessionBus()).call("unloadScript", SCRIPT)

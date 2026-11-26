#!/usr/bin/python3
"""Palco 2D da Condessa no centro do HUD (protótipo da fase 6). QPainter puro, sem WebEngine.

Roda no Python do sistema (``/usr/bin/python3``: PySide6 6.11 + layer-shell-qt); o PySide6 do
``uv`` não carrega o layer-shell (ver ``spikes/condessa-pet/RESULTADO.md``).

    /usr/bin/python3 hud/pet2d/palco.py --demo                 # layer-shell no DP-1, demo sozinha
    /usr/bin/python3 hud/pet2d/palco.py --demo --janela        # janela comum, sem layer-shell
    /usr/bin/python3 hud/pet2d/palco.py                        # ouve o socket do HUD (só leitura)
    /usr/bin/python3 hud/pet2d/palco.py --cmd "falar Oi, Pedro"   # manda comando ao palco aberto
    /usr/bin/python3 hud/pet2d/palco.py --png /tmp/quadros     # renderiza quadros da demo em PNG

Camadas, de trás para a frente: fundo (cidade) + frente (ponte, chroma key feito por
``preparar.py``) num único QImage estático; sombra; Condessa (folha do Aseprite, escala inteira,
vizinho mais próximo); balão. Só a área que mudou é repintada e o timer acorda no próximo
instante em que algo muda (troca de quadro, próxima letra, piscada, passo da demo).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import resource
import socket
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import preparar  # noqa: E402
from balao import DesenhoBalao, Fala  # noqa: E402
from PySide6.QtCore import QElapsedTimer, QMargins, QObject, QPoint, QRect, Qt, QTimer, Signal  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBitmap,
    QColor,
    QFontDatabase,
    QGuiApplication,
    QImage,
    QPainter,
    QRegion,
    QTransform,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from sprites import LOOPS, Folha, Player  # noqa: E402

FOLHA_PADRAO = Path(os.environ.get(
    "PET2D_FOLHA", Path.home() / "Documentos/condessa-pet/pixel-art/sprites/condessa-sheet.json"))
TELA_ALVO = os.environ.get("PET2D_TELA", "DP-1")
FONTES = AQUI.parent / "fonts"

# Pés da Condessa no palco (px do palco, escala 1): em cima da ponte, pela posição do mockup.
PES = (640, 702)
PISCA_MIN_MS, PISCA_MAX_MS = 3000, 6000
PISCA_DUPLA = 0.25  # chance de piscada dupla

# Estados do HUD (EXPRESSIONS de hud_bridge.py) → para onde ela olha. Loop de expressão
# (dormir, falar...) só toca se a tag existir na folha: ver ESTADO_TAG.
ESTADO_OLHAR = {"thinking": "idle-virada"}
ESTADO_TAG: dict[str, str] = {"sleeping": "dormir"}  # vale quando a tag "dormir" existir


def _sock_controle() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "magi-pet2d.sock"


def _sock_hud() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "magi" / "hud.sock"  # = hud_bridge.hud_socket_path()


# -------------------------------------------------------------------------------------------------
# Cena: estado + desenho (sem janela; o relógio vem de fora em ms)
# -------------------------------------------------------------------------------------------------

@dataclass
class Demo:
    """Roteiro em ms, repetido a cada ``periodo``."""
    periodo: float = 20000.0
    passos: list[tuple[float, str]] = field(default_factory=lambda: [
        (3000, "olhar"),
        (6500, "frente"),
        (8000, "falar 2.8 Aqui é o MAGI. Tudo certo por enquanto."),
        (14000, "olhar"),
        (15000, "falar 2.2 Hm... a cidade tá bonita hoje."),
        (18500, "frente"),
    ])
    _ciclo: int = 0
    _i: int = 0

    def proximo_ms(self) -> float:
        return self._ciclo * self.periodo + self.passos[self._i][0]

    def vencidos(self, agora: float) -> list[str]:
        out = []
        while agora >= self.proximo_ms():
            out.append(self.passos[self._i][1])
            self._i += 1
            if self._i >= len(self.passos):
                self._i = 0
                self._ciclo += 1
        return out


class Cena(QObject):
    sujo = Signal(QRect)  # área do palco a repintar
    mexeu = Signal()  # comando/evento de fora: o laço deve reagendar o timer

    def __init__(self, folha: Folha, tamanho: tuple[int, int], camadas: Path, escala: int = 1,
                 pes: tuple[int, int] = PES, demo: bool = False, semente: int | None = None) -> None:
        super().__init__()
        self.w, self.h = tamanho
        self.escala = max(1, int(escala))
        self.folha = folha
        self.player = Player(folha)
        self.rng = random.Random(semente)
        self.fala = Fala()
        self.balao = DesenhoBalao(_familia_fonte())
        self.demo = Demo() if demo else None
        self.pintados = 0

        # camada estática: fundo + frente num QImage só (opaco)
        fundo = QImage(str(camadas / "fundo.png"))
        frente = QImage(str(camadas / "frente.png"))
        self.estatico = QImage(self.w, self.h, QImage.Format.Format_RGB32)
        self.estatico.fill(QColor(9, 8, 15))
        p = QPainter(self.estatico)
        p.drawImage(0, 0, fundo)
        p.drawImage(0, 0, frente)
        p.end()

        # folha de sprites e silhueta (máscara de entrada = união dos quadros)
        self.folha_img = QImage(str(folha.imagem)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        fw, fh = folha.tamanho
        silh = QRegion()
        base = 0
        for i, q in enumerate(folha.quadros):
            alfa = self.folha_img.copy(q.x, q.y, q.w, q.h).createAlphaMask()
            reg = QRegion(QBitmap.fromImage(alfa))
            silh = silh.united(reg)
            if i == 0:
                base = reg.boundingRect().bottom() + 1  # linha dos pés no quadro
        s = self.escala
        self.ret_sprite = QRect(pes[0] - fw * s // 2, pes[1] - base * s, fw * s, fh * s)
        self.silhueta = QTransform().translate(self.ret_sprite.x(), self.ret_sprite.y()).scale(s, s).map(silh)
        self.pes = pes
        self.ret_balao = QRect()
        self._prox_pisca = float("inf")
        self._balao_desenhado: tuple = (False, "", 0, False)

    # -- comandos ----------------------------------------------------------------------------------
    def iniciar(self, agora: float) -> None:
        self.player.iniciar(agora)
        self._agendar_pisca(agora)
        self.sujo.emit(QRect(0, 0, self.w, self.h))

    def olhar(self) -> bool:
        return self.player.ir_para("idle-virada")

    def frente(self) -> bool:
        return self.player.ir_para("idle")

    def piscar(self, dupla: bool = False) -> bool:
        ok = self.player.pedir("piscada")
        if ok and dupla:
            self.player.pedir("piscada")
        return ok

    def falar(self, texto: str, agora: float, dur_s: float | None = None) -> None:
        self._sujar_balao()
        self.fala.falar(texto, agora, dur_s)
        tw, th = self.balao.tamanho(self.fala.texto)
        r = self.ret_sprite
        topo_cabeca = self.silhueta.boundingRect().top()
        x = min(max(16, r.center().x() + 40 - tw), self.w - tw - 16)
        y = min(max(16, topo_cabeca - 18 - th), self.h - th - 16)
        self.ret_balao = QRect(x, y, tw, th)
        self._sujar_balao()

    def tocar(self, tag: str, agora: float, loop: bool = True) -> bool:
        return self.player.tocar(tag, agora, loop=loop)

    def comando(self, linha: str, agora: float) -> str:
        """Comando de texto: olhar | frente | piscar [dupla] | falar [dur] texto | tocar tag [uma]
        | calar."""
        try:
            return self._comando(linha, agora)
        finally:
            self.mexeu.emit()

    def _comando(self, linha: str, agora: float) -> str:
        partes = linha.strip().split(maxsplit=1)
        if not partes:
            return "vazio"
        cmd, resto = partes[0].lower(), (partes[1] if len(partes) > 1 else "")
        if cmd == "olhar":
            return "ok" if self.olhar() else "sem regra"
        if cmd == "frente":
            return "ok" if self.frente() else "sem regra"
        if cmd == "piscar":
            return "ok" if self.piscar(resto == "dupla") else "sem regra"
        if cmd == "falar":
            dur = None
            p = resto.split(maxsplit=1)
            if len(p) == 2:
                try:
                    dur, resto = float(p[0]), p[1]
                except ValueError:
                    pass
            self.falar(resto, agora, dur)
            return "ok"
        if cmd == "calar":
            self._sujar_balao()
            self.fala.calar()
            return "ok"
        if cmd == "tocar":
            p = resto.split()
            return "ok" if p and self.tocar(p[0], agora, loop=not (len(p) > 1 and p[1] == "uma")) else "tag?"
        return f"comando desconhecido: {cmd}"

    # -- eventos do HUD (socket, só leitura) -------------------------------------------------------
    def evento_hud(self, msg: dict, agora: float) -> None:
        try:
            self._evento_hud(msg, agora)
        finally:
            self.mexeu.emit()

    def _evento_hud(self, msg: dict, agora: float) -> None:
        t = msg.get("t")
        if t == "speech" and isinstance(msg.get("text"), str):
            dur = msg.get("dur")
            self.falar(msg["text"], agora, float(dur) if isinstance(dur, (int, float)) else None)
        elif t == "state":
            v = msg.get("v")
            tag = ESTADO_TAG.get(v)
            if tag and self.player.tem(tag):
                self.tocar(tag, agora)
                return
            if self.player.tag not in LOOPS and self.player.tag in ESTADO_TAG.values():
                self.tocar("idle", agora)  # saiu de um loop de expressão
            if ESTADO_OLHAR.get(v) == "idle-virada":
                self.olhar()
            else:
                self.frente()

    # -- tempo -------------------------------------------------------------------------------------
    def _agendar_pisca(self, agora: float) -> None:
        self._prox_pisca = agora + self.rng.uniform(PISCA_MIN_MS, PISCA_MAX_MS)

    def _sujar_balao(self) -> None:
        if not self.ret_balao.isEmpty():
            self.sujo.emit(self.ret_balao)

    def tick(self, agora: float) -> float:
        """Processa tudo até ``agora``; devolve o próximo instante (ms) em que algo muda."""
        if self.demo:
            for c in self.demo.vencidos(agora):
                self._comando(c, agora)
        if agora >= self._prox_pisca:
            if self.player.loop_atual == "idle" and not self.player.ocupado():
                self.piscar(dupla=self.rng.random() < PISCA_DUPLA)
            self._agendar_pisca(agora)
        if self.player.avancar(agora):
            self.sujo.emit(self.ret_sprite)
        self.fala.avancar(agora)
        estado = (self.fala.ativo, self.fala.texto, self.fala.visiveis(agora), self.fala.completo(agora))
        if estado != self._balao_desenhado:  # letra nova, ▼, sumiu: repinta só o balão
            self._balao_desenhado = estado
            self._sujar_balao()
        prox = min(self.player.proximo_ms(), self.fala.proximo_ms(agora), self._prox_pisca)
        if self.demo:
            prox = min(prox, self.demo.proximo_ms())
        return prox

    # -- desenho -----------------------------------------------------------------------------------
    def desenhar(self, p: QPainter, agora: float, area: QRect | None = None) -> None:
        self.pintados += 1
        area = area or QRect(0, 0, self.w, self.h)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.drawImage(area.topLeft(), self.estatico, area)
        if area.intersects(self.ret_sprite):
            # sombra no chão (elipse em "pixels" grossos)
            s = self.escala
            cx, cy = self.pes
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(8, 4, 16, 110))
            p.drawEllipse(QPoint(cx, cy - 2 * s), 46 * s, 7 * s)
            q = self.player.quadro_atual
            src = QRect(q.x, q.y, q.w, q.h)
            dst = QRect(self.ret_sprite.x(), self.ret_sprite.y(), q.w * s, q.h * s)
            p.drawImage(dst, self.folha_img, src)
        if self.fala.ativo and area.intersects(self.ret_balao):
            self.balao.desenhar(p, self.ret_balao, self.fala, agora)

    def render(self, agora: float) -> QImage:
        img = QImage(self.w, self.h, QImage.Format.Format_RGB32)
        p = QPainter(img)
        self.desenhar(p, agora)
        p.end()
        return img


def _familia_fonte() -> str:
    f = FONTES / "JetBrainsMono[wght].ttf"
    if f.exists():
        fid = QFontDatabase.addApplicationFont(str(f))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        if fams:
            return fams[0]
    return "monospace"


# -------------------------------------------------------------------------------------------------
# Janela (QML: layer-shell ou janela comum) com um QQuickPaintedItem que chama a Cena
# -------------------------------------------------------------------------------------------------

QML_LAYER = """
import QtQuick
import org.kde.layershell 1.0 as LayerShell
Window {
    color: "#09080f"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    LayerShell.Window.scope: "condessa-palco"
    LayerShell.Window.layer: palcoCamada === "top" ? LayerShell.Window.LayerTop : LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorLeft
    LayerShell.Window.margins: palcoMargens
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.activateOnShow: false
    LayerShell.Window.screenConfiguration: LayerShell.Window.ScreenFromQWindow
    width: palcoW; height: palcoH
    visible: false
}
"""

QML_JANELA = """
import QtQuick
Window {
    color: "#09080f"
    title: "Condessa — palco (pet2d)"
    width: palcoW; height: palcoH
    minimumWidth: palcoW; minimumHeight: palcoH; maximumWidth: palcoW; maximumHeight: palcoH
    visible: false
}
"""


def _criar_janela(cena: Cena, relogio, layer: bool, camada: str, rect: tuple[int, int, int, int],
                  tela_nome: str):
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickPaintedItem

    class ItemPalco(QQuickPaintedItem):
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setOpaquePainting(True)
            self.setAntialiasing(False)
            self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)

        def paint(self, p: QPainter) -> None:  # noqa: N802 - API do Qt
            area = p.clipBoundingRect().toAlignedRect() if p.hasClipping() else None
            cena.desenhar(p, relogio(), area)

        def mousePressEvent(self, ev):  # noqa: N802 - clique nela: olha/desolha
            if cena.silhueta.contains(ev.position().toPoint()):
                cena.comando("frente" if cena.player.loop_atual == "idle-virada" else "olhar", relogio())
                ev.accept()
            else:
                ev.ignore()

    eng = QQmlApplicationEngine()
    ctx = eng.rootContext()
    x, y, w, h = rect
    ctx.setContextProperty("palcoW", w)
    ctx.setContextProperty("palcoH", h)
    ctx.setContextProperty("palcoCamada", camada)
    ctx.setContextProperty("palcoMargens", QMargins(x, y, 0, 0))
    eng.loadData((QML_LAYER if layer else QML_JANELA).encode())
    if not eng.rootObjects():
        raise SystemExit("QML não carregou (layer-shell-qt instalado? use --janela)")
    win = eng.rootObjects()[0]
    tela = next((s for s in QGuiApplication.screens() if s.name() == tela_nome), None)
    if tela is not None:
        win.setScreen(tela)
    else:
        print(f"[pet2d] tela {tela_nome} não encontrada; o compositor escolhe", file=sys.stderr)
    item = ItemPalco(win.contentItem())
    item.setSize(win.contentItem().size())
    win.contentItem().widthChanged.connect(lambda: item.setWidth(win.contentItem().width()))
    win.contentItem().heightChanged.connect(lambda: item.setHeight(win.contentItem().height()))
    cena.sujo.connect(lambda r: item.update(r))
    if layer:
        # clique atravessa fora dela: região de entrada = silhueta (1×1 antes de mostrar não
        # é preciso: a máscara já existe quando a superfície nasce)
        win.setMask(cena.silhueta)
    win.show()
    return eng, win, item


# -------------------------------------------------------------------------------------------------
# Socket do HUD (só leitura) e comando local
# -------------------------------------------------------------------------------------------------

class OuvinteHud(QObject):
    """Cliente **só leitura** de ``$XDG_RUNTIME_DIR/magi/hud.sock``. O núcleo manda cada linha a
    todos os clientes conectados (``HudServer.send``), então um cliente a mais não muda nada para o
    HUD; este nunca escreve. Reconecta com backoff (0,5 → 5 s)."""

    mensagem = Signal(dict)

    def __init__(self, caminho: Path) -> None:
        super().__init__()
        self.caminho = caminho
        self.sock = QLocalSocket(self)
        self.buf = b""
        self.espera = 0.5
        self.sock.readyRead.connect(self._ler)
        self.sock.connected.connect(self._conectou)
        self.sock.disconnected.connect(self._reagendar)
        self.sock.errorOccurred.connect(lambda _e: self._reagendar())

    def start(self) -> None:
        self.buf = b""
        self.sock.abort()
        self.sock.connectToServer(str(self.caminho), QLocalSocket.OpenModeFlag.ReadOnly)

    def _conectou(self) -> None:
        self.espera = 0.5
        print(f"[pet2d] ouvindo {self.caminho}", file=sys.stderr)

    def _reagendar(self) -> None:
        if getattr(self, "_agendado", False):
            return
        self._agendado = True

        def de_novo():
            self._agendado = False
            self.start()
        QTimer.singleShot(int(self.espera * 1000), de_novo)
        self.espera = min(5.0, self.espera * 2)

    def _ler(self) -> None:
        self.buf += bytes(self.sock.readAll().data())
        *linhas, self.buf = self.buf.split(b"\n")
        if len(self.buf) > 64 * 1024:
            self.buf = b""
        for ln in linhas:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if isinstance(d, dict):
                self.mensagem.emit(d)


def _servidor_controle(cena: Cena, relogio) -> QLocalServer | None:
    caminho = _sock_controle()
    QLocalServer.removeServer(str(caminho))
    srv = QLocalServer()
    if not srv.listen(str(caminho)):
        print(f"[pet2d] sem socket de comando: {srv.errorString()}", file=sys.stderr)
        return None

    def nova():
        c = srv.nextPendingConnection()

        def ler():
            while c.canReadLine():
                linha = bytes(c.readLine().data()).decode("utf-8", "replace")
                resp = cena.comando(linha, relogio())
                c.write((resp + "\n").encode())
                if linha.strip() == "sair":
                    QGuiApplication.quit()
            c.flush()
        c.readyRead.connect(ler)
    srv.newConnection.connect(nova)
    return srv


def enviar_comando(texto: str) -> int:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.connect(str(_sock_controle()))
    except OSError as e:
        print(f"palco não está aberto ({e})", file=sys.stderr)
        return 1
    s.sendall((texto.strip() + "\n").encode())
    s.settimeout(2)
    try:
        print(s.recv(4096).decode().strip())
    except OSError:
        pass
    return 0


# -------------------------------------------------------------------------------------------------
# Medição e main
# -------------------------------------------------------------------------------------------------

def _pss_kb() -> int | None:
    try:
        for ln in Path("/proc/self/smaps_rollup").read_text().splitlines():
            if ln.startswith("Pss:"):
                return int(ln.split()[1])
    except OSError:
        pass
    return None


def _rss_kb() -> int | None:
    try:
        for ln in Path("/proc/self/status").read_text().splitlines():
            if ln.startswith("VmRSS:"):
                return int(ln.split()[1])
    except OSError:
        pass
    return None


class Medidor:
    """CPU (todas as threads, % de 1 núcleo), RSS/PSS e repinturas por segundo numa janela de tempo
    que começa ``aquecer`` s depois de abrir (fora a carga inicial)."""

    def __init__(self, cena: Cena, aquecer: float = 2.0) -> None:
        self.cena = cena
        self.t0 = time.monotonic()
        self.marca = None
        QTimer.singleShot(int(aquecer * 1000), self._marcar)

    def _marcar(self) -> None:
        t = os.times()
        self.marca = (time.monotonic(), t.user + t.system, self.cena.pintados)

    def relatorio(self) -> str:
        if self.marca is None:
            self._marcar()
        m0, c0, p0 = self.marca
        t = os.times()
        dt = max(1e-6, time.monotonic() - m0)
        cpu = (t.user + t.system - c0) / dt * 100
        pps = (self.cena.pintados - p0) / dt
        rss, pss = _rss_kb(), _pss_kb()
        maxrss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return (f"[pet2d] medição {dt:.1f} s (depois de aquecer): CPU {cpu:.1f}% de 1 núcleo · "
                f"repinturas {pps:.1f}/s · RSS {rss / 1024:.0f} MB · PSS {pss / 1024:.0f} MB · "
                f"pico RSS {maxrss / 1024:.0f} MB")


def _camadas(rect: tuple[int, int, int, int]) -> Path:
    if not preparar.atualizado(rect):
        print("[pet2d] preparando camadas (chroma key da frente)...", file=sys.stderr)
        preparar.preparar(rect)
    return preparar.ASSETS


def _rodar_png(args, rect) -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication(sys.argv)  # noqa: F841
    folha = Folha.carregar(args.folha)
    cena = Cena(folha, rect[2:], _camadas(rect), args.escala, PES, demo=True, semente=7)
    out = Path(args.png)
    out.mkdir(parents=True, exist_ok=True)
    tempos = [int(t) for t in args.tempos.split(",")]
    cena.iniciar(0)
    agora = 0.0
    log = []
    for alvo in tempos:
        while agora < alvo:
            agora = min(alvo, agora + 10)
            cena.tick(agora)
            log.append((agora, cena.player.tag, cena.player.pos_na_tag))
        img = cena.render(agora)
        nome = out / f"palco_{alvo:05d}ms.png"
        img.save(str(nome))
        print(f"{nome}  tag={cena.player.tag} quadro={cena.player.pos_na_tag} "
              f"fala={cena.fala.visiveis(agora)}/{len(cena.fala.texto)}")
    # resumo das tags tocadas (com o quadro do loop onde cada transição entrou)
    trocas = []
    for (_t0, tag0, p0), (t1, tag1, p1) in zip(log, log[1:], strict=False):
        if tag1 != tag0:
            trocas.append(f"{t1 / 1000:.2f}s {tag0}[{p0}]→{tag1}[{p1}]")
    print("trocas:", "; ".join(trocas))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Palco 2D da Condessa (protótipo)")
    ap.add_argument("--demo", action="store_true", help="roda sozinho: idle, piscadas, olhar, fala")
    ap.add_argument("--janela", action="store_true", help="janela comum (sem layer-shell)")
    ap.add_argument("--segundos", type=float, default=0, help="fecha sozinho depois disso (0 = nunca)")
    ap.add_argument("--rect", help="x,y,w,h do palco no monitor (padrão: proporção do mockup)")
    ap.add_argument("--escala", type=int, default=1, help="escala inteira da Condessa (padrão 1)")
    ap.add_argument("--camada", choices=("overlay", "top"), default="overlay", help="camada do layer-shell")
    ap.add_argument("--tela", default=TELA_ALVO, help="monitor (padrão DP-1)")
    ap.add_argument("--folha", default=str(FOLHA_PADRAO), help="JSON da folha do Aseprite")
    ap.add_argument("--sem-hud", action="store_true", help="não ouve o socket do HUD")
    ap.add_argument("--cmd", help="manda um comando ao palco aberto e sai (olhar, frente, piscar, falar ...)")
    ap.add_argument("--png", metavar="DIR", help="renderiza quadros da demo em PNG (relógio simulado) e sai")
    ap.add_argument("--tempos", default="500,3300,5000,8600,10500,15600,19500",
                    help="instantes (ms) dos PNGs")
    args = ap.parse_args(argv)

    if args.cmd:
        return enviar_comando(args.cmd)
    rect = tuple(int(v) for v in args.rect.split(",")) if args.rect else preparar.rect_padrao()
    if args.png:
        return _rodar_png(args, rect)

    app = QGuiApplication(sys.argv)
    app.setApplicationName("condessa-palco")
    folha = Folha.carregar(args.folha)
    relogio_qt = QElapsedTimer()
    relogio_qt.start()
    relogio = lambda: float(relogio_qt.elapsed())  # noqa: E731
    cena = Cena(folha, rect[2:], _camadas(rect), args.escala, PES, demo=args.demo)
    eng, win, item = _criar_janela(cena, relogio, not args.janela, args.camada, rect, args.tela)  # noqa: F841

    timer = QTimer()
    timer.setSingleShot(True)
    timer.setTimerType(Qt.TimerType.PreciseTimer)

    def passo():
        agora = relogio()
        prox = cena.tick(agora)
        timer.start(int(max(1.0, min(1000.0, prox - relogio()))))

    timer.timeout.connect(passo)
    cena.iniciar(relogio())
    passo()

    def acordar():  # comando/evento chegou: processa já e reagenda
        timer.stop()
        passo()

    cena.mexeu.connect(lambda: QTimer.singleShot(0, acordar), Qt.ConnectionType.QueuedConnection)
    srv = _servidor_controle(cena, relogio)  # noqa: F841
    ouvinte = None
    if not args.sem_hud and not args.demo:
        ouvinte = OuvinteHud(_sock_hud())
        ouvinte.mensagem.connect(lambda m: cena.evento_hud(m, relogio()))
        ouvinte.start()

    medidor = Medidor(cena)
    if args.segundos > 0:
        QTimer.singleShot(int(args.segundos * 1000), app.quit)
    rc = app.exec()
    print(medidor.relatorio(), file=sys.stderr)
    QLocalServer.removeServer(str(_sock_controle()))
    return rc


if __name__ == "__main__":
    sys.exit(main())

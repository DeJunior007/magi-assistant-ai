#!/usr/bin/python3
"""Spike condessa-pet: janela do pet no KDE Plasma 6 Wayland.

Modos:
  layer  -> superfície wlr-layer-shell (org.kde.layershell), camada overlay, 4 âncoras,
            sem teclado, exclusionZone -1, monitor inteiro.
  plain  -> janela Qt comum sem moldura, StaysOnTop/DoesNotAcceptFocus (a alternativa com regra do KWin).
Dentro: WebEngineView QML transparente com three-vrm (web/index.html, servido em 127.0.0.1).
A máscara de entrada (QWindow.setMask) segue o BBOX que a página manda pelo console.

Uso: /usr/bin/python3 pet_spike.py [layer|plain] [segundos]
"""

import functools
import http.server
import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QRect, QTimer, QUrl, Slot
from PySide6.QtGui import QGuiApplication, QRegion
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWebEngineQuick import QtWebEngineQuick

WEB = Path(__file__).resolve().parent / "web"

QML_LAYER = """
import QtQuick
import QtWebEngine
import org.kde.layershell 1.0 as LayerShell
Window {
    id: win
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    LayerShell.Window.scope: "condessa-pet"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom
                             | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.activateOnShow: false
    width: Screen.width; height: Screen.height
    visible: true
    WEBVIEW
}
"""

QML_PLAIN = """
import QtQuick
import QtWebEngine
Window {
    id: win
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus | Qt.Tool
    title: "condessa-pet"
    width: Screen.width; height: Screen.height
    visible: true
    WEBVIEW
}
"""

WEBVIEW = """
    WebEngineView {
        anchors.fill: parent
        backgroundColor: "transparent"
        url: petUrl
        onJavaScriptConsoleMessage: function(level, message, line, source) { ponte.console(message) }
    }
"""


class Ponte(QObject):
    def __init__(self, engine):
        super().__init__()
        self.engine = engine

    @Slot(str)
    def console(self, msg):
        print("JS:", msg, flush=True)
        if " BBOX " in msg:
            x, y, w, h = (int(v) for v in msg.split(" BBOX ")[1].split())
            win = self.engine.rootObjects()[0]
            win.setMask(QRegion(QRect(x, y, w, h)))  # região de entrada = caixa do personagem


def servir():
    class Quieto(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    handler = functools.partial(Quieto, directory=str(WEB))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "layer"
    segundos = float(sys.argv[2]) if len(sys.argv) > 2 else 8
    porta = servir()
    QtWebEngineQuick.initialize()
    app = QGuiApplication(sys.argv)
    engine = QQmlApplicationEngine()
    ponte = Ponte(engine)
    engine.rootContext().setContextProperty("ponte", ponte)
    engine.rootContext().setContextProperty(
        "petUrl", QUrl(f"http://127.0.0.1:{porta}/index.html?px=320&fps={os.environ.get('PET_FPS', '60')}"))
    qml = (QML_LAYER if modo == "layer" else QML_PLAIN).replace("WEBVIEW", WEBVIEW)
    engine.loadData(qml.encode())
    if not engine.rootObjects():
        print("QML_FALHOU", flush=True)
        return 2
    # até o 1º BBOX: entrada só num pixel, para a superfície do monitor inteiro não engolir cliques
    engine.rootObjects()[0].setMask(QRegion(QRect(0, 0, 1, 1)))
    print(f"PID {os.getpid()} modo={modo}", flush=True)
    QTimer.singleShot(int(segundos * 1000), app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

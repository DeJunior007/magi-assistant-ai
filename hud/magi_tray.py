#!/usr/bin/env python3
"""Ícone do MAGI na bandeja do sistema (como o da Steam): o HUD e o overlay ficam fora da barra de
tarefas (regras do KWin em ``install.sh``) e o controle visual mora aqui.

Clique: abre/fecha o MAGI Gamer. Menu: HUD, tela de ociosidade, overlay da Condessa, RGB Sync e
Sair (fecha HUD, overlay e o próprio ícone; os serviços de voz seguem no systemd). As ações usam
os mesmos comandos dos atalhos (``alternar.py``), soltos em segundo plano para não travar o menu."""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import alternar  # noqa: E402

HERE = Path(__file__).resolve().parent
LOCK = Path.home() / ".cache/gamerhud/tray.lock"


def _soltar(cmd: Sequence[str]) -> int:
    """Roda sem esperar (o ``gamerhud`` espera o HUD sair por até 3 s)."""
    try:
        subprocess.Popen(list(cmd), start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return 1
    return 0


def rgb_ligado(caminho: Path = alternar.SETTINGS) -> bool:
    try:
        cfg = json.loads(caminho.read_text())
    except (OSError, ValueError):
        return True
    return not isinstance(cfg, dict) or bool(cfg.get("rgb_sync", True))


def travar(caminho: Path = LOCK):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    f = open(caminho, "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    return f


def main() -> int:
    from PySide6.QtGui import QAction, QGuiApplication, QIcon
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

    trava = travar()
    if trava is None:
        print("magi-tray: já tem um ícone na bandeja", file=sys.stderr)
        return 0
    QGuiApplication.setDesktopFileName("magi-tray")
    app = QApplication(sys.argv)
    app.setApplicationName("magi-tray")
    app.setQuitOnLastWindowClosed(False)

    icone = QIcon.fromTheme("gamerhud")
    if icone.isNull():
        icone = QIcon.fromTheme("applications-games")
    tray = QSystemTrayIcon(icone)
    tray.setToolTip("MAGI")

    menu = QMenu()
    a_hud = QAction(menu)
    a_view = QAction("Alternar tela de ociosidade", menu)
    a_overlay = QAction("Condessa (overlay)", menu, checkable=True)
    a_rgb = QAction("RGB Sync", menu, checkable=True)
    a_sair = QAction("Sair", menu)

    def hud_aberto() -> bool:
        return alternar.hud_aberto()

    def overlay_vivo() -> bool:
        return alternar.processo_vivo(alternar.OVERLAY_PATTERN)

    def atualizar() -> None:
        hud = hud_aberto()
        a_hud.setText("Fechar MAGI Gamer" if hud else "Abrir MAGI Gamer")
        a_view.setEnabled(hud)
        a_overlay.setChecked(overlay_vivo())
        a_rgb.setChecked(rgb_ligado())

    def alternar_hud() -> None:
        alternar.executar((alternar.ABRIR_HUD,), rodar=_soltar)   # ``gamerhud`` abre ou fecha

    def alternar_overlay() -> None:
        alternar.executar((alternar.LIGAR_OVERLAY,), rodar=_soltar)  # ``condessa-overlay`` alterna

    def sair() -> None:
        if hud_aberto():
            alternar_hud()
        if overlay_vivo():
            alternar_overlay()
        app.quit()

    a_hud.triggered.connect(alternar_hud)
    a_view.triggered.connect(lambda: alternar.alternar_view())
    a_overlay.triggered.connect(alternar_overlay)
    a_rgb.triggered.connect(lambda: _soltar(["python3", str(HERE / "gamerhud.py"), "--toggle-rgb"]))
    a_sair.triggered.connect(sair)
    for a in (a_hud, a_view, None, a_overlay, a_rgb, None, a_sair):
        menu.addSeparator() if a is None else menu.addAction(a)
    menu.aboutToShow.connect(atualizar)
    tray.setContextMenu(menu)

    def clicou(motivo) -> None:
        if motivo == QSystemTrayIcon.ActivationReason.Trigger:
            alternar_hud()

    tray.activated.connect(clicou)
    tray.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

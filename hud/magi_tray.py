#!/usr/bin/env python3
"""Ícone do MAGI na bandeja do sistema (como o da Steam): o HUD e o overlay ficam fora da barra de
tarefas (regras do KWin em ``install.sh``) e o controle visual mora aqui.

Clique: abre/fecha o MAGI Gamer. Clique do meio: Condessa surda (mudo só para ela; o ícone vira um
microfone cortado). Menu: HUD, tela de ociosidade, Learning Mode (liga e desliga, com o HUD aberto),
overlay da Condessa, surda, RGB Sync e Sair
(fecha HUD, overlay e o próprio ícone; os serviços de voz seguem no systemd). As ações usam os
mesmos comandos dos atalhos (``alternar.py``), soltos em segundo plano para não travar o menu."""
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
ICONES_SURDA = ("microphone-sensitivity-muted", "audio-input-microphone-muted", "audio-volume-muted")
CONFERIR_SURDA_MS = 1000  # o atalho do KDE também muda o estado: um stat por segundo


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


def caminho_surda(env: dict[str, str] | None = None) -> Path:
    """`$XDG_RUNTIME_DIR/magi/surda`, igual a ``magi.satellite.surda`` (a bandeja roda no python3 do
    sistema, sem o pacote ``magi``)."""
    env = os.environ if env is None else env
    base = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "magi" / "surda"


class ControleSurda:
    """Item do menu, ícone e dica da bandeja para a Condessa surda. Quem manda é o arquivo: a tela
    sempre mostra o que está nele, mesmo se a escrita falhar."""

    def __init__(self, tray, acao, normal, mudo, caminho: Path | None = None) -> None:
        self.tray, self.acao = tray, acao
        self.normal, self.mudo = normal, mudo
        self.caminho = caminho or caminho_surda()
        self._mostrada: bool | None = None
        acao.triggered.connect(self.definir)
        self.atualizar()

    def definir(self, surda: bool) -> None:
        try:
            if surda:
                self.caminho.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                self.caminho.touch(mode=0o600)
            else:
                self.caminho.unlink(missing_ok=True)
        except OSError as e:
            print(f"magi-tray: não consegui mudar {self.caminho}: {e}", file=sys.stderr)
            self.tray.showMessage("MAGI", "Não consegui mudar se a Condessa ouve ou não.")
        self.atualizar()

    def alternar(self) -> None:
        self.definir(not self.caminho.exists())

    def atualizar(self) -> None:
        surda = self.caminho.exists()
        self.acao.setChecked(surda)
        if surda == self._mostrada:
            return
        self._mostrada = surda
        self.tray.setIcon(self.mudo if surda else self.normal)
        self.tray.setToolTip("MAGI: Condessa surda (não te ouve)" if surda else "MAGI: Condessa ouvindo")


CAMADAS = (("fundo", "Fundo"), ("cenario", "Cenário"), ("graficos", "Gráficos"))
JOGO_ATIVO = "tema do jogo ativo"


def menu_santuario(pai, pecas=None, jogo=None):
    """O submenu "Santuário": uma entrada por camada com os temas instalados. Escolher só grava; quem troca
    é o HUD
    aberto, com a animação (``santuario_pecas.gravar_escolha``). Montado ao abrir: os temas podem ter
    mudado. Com o tema de um jogo valendo (``santuario_jogo.ativo``), as camadas ficam desabilitadas, com a
    dica "tema do jogo ativo". Os temas de jogo (``santuario_jogo.temas_de_jogo``) nem aparecem: só valem
    com o jogo deles aberto (Pedro, 2026-12-05: "só com o jogo")."""
    from PySide6.QtGui import QAction, QActionGroup

    if pecas is None:
        from wired import santuario_pecas as pecas
    if jogo is None:
        from wired import santuario_jogo as jogo
    raiz = pai.addMenu("Santuário")
    raiz.setToolTipsVisible(True)
    subs = []

    def por_trava() -> None:
        ativo = jogo.ativo() is not None
        for sub, nome in subs:
            sub.menuAction().setEnabled(not ativo)
            sub.menuAction().setText(f"{nome} ({JOGO_ATIVO})" if ativo else nome)
            sub.menuAction().setToolTip(JOGO_ATIVO if ativo else "")

    def encher(sub, camada: str) -> None:
        sub.clear()
        if jogo.ativo() is not None:  # abriu antes de travar: nada para escolher
            sub.addAction(JOGO_ATIVO).setEnabled(False)
            return
        try:
            fora = jogo.temas_de_jogo()
        except Exception:  # noqa: BLE001 - pasta dos jogos estranha: o menu abre mesmo assim
            fora = frozenset()
        atual = pecas.ler_config(fora=fora).da_camada(camada)
        grupo = QActionGroup(sub)
        for tema in pecas.temas_da_camada(camada, fora=fora):
            a = QAction("o de sempre" if tema == pecas.BASE else tema, sub, checkable=True)
            a.setChecked(tema == atual)
            a.triggered.connect(lambda _=False, t=tema: pecas.gravar_escolha(camada, t))
            grupo.addAction(a)
            sub.addAction(a)

    for camada, nome in CAMADAS:
        sub = raiz.addMenu(nome)
        sub.addAction("…")  # o menu vazio não abre em algumas bandejas
        sub.aboutToShow.connect(lambda s=sub, c=camada: encher(s, c))
        subs.append((sub, nome))
    raiz.aboutToShow.connect(por_trava)
    por_trava()
    return raiz


def main() -> int:
    from PySide6.QtCore import QTimer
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
    mudo = next((i for i in map(QIcon.fromTheme, ICONES_SURDA) if not i.isNull()), icone)

    menu = QMenu()
    a_hud = QAction(menu)
    a_view = QAction("Alternar tela de ociosidade", menu)
    a_learning = QAction("Learning Mode", menu)  # (2026-12-06) o mesmo do LEARNING do rodapé
    a_overlay = QAction("Condessa (overlay)", menu, checkable=True)
    a_surda = QAction("Condessa surda (não me ouve)", menu, checkable=True)
    surda = ControleSurda(tray, a_surda, icone, mudo)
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
        a_learning.setEnabled(hud)  # quem abre o Learning Mode é o HUD (pede ao núcleo)
        a_overlay.setChecked(overlay_vivo())
        surda.atualizar()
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
    a_learning.triggered.connect(lambda: alternar.pedir_learning())
    a_overlay.triggered.connect(alternar_overlay)
    a_rgb.triggered.connect(lambda: _soltar(["python3", str(HERE / "gamerhud.py"), "--toggle-rgb"]))
    a_sair.triggered.connect(sair)
    for a in (a_hud, a_view, a_learning, None, a_overlay, a_surda, a_rgb, None, a_sair):
        menu.addSeparator() if a is None else menu.addAction(a)
    santuario = menu_santuario(menu)
    menu.insertMenu(a_rgb, santuario)
    menu.aboutToShow.connect(atualizar)
    tray.setContextMenu(menu)

    def clicou(motivo) -> None:
        if motivo == QSystemTrayIcon.ActivationReason.Trigger:
            alternar_hud()
        elif motivo == QSystemTrayIcon.ActivationReason.MiddleClick:
            surda.alternar()

    tray.activated.connect(clicou)
    relogio = QTimer()
    relogio.timeout.connect(surda.atualizar)
    relogio.start(CONFERIR_SURDA_MS)
    tray.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

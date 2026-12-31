#!/usr/bin/env python3
"""Condessa overlay: o retrato dela na área de trabalho (specs/condessa-overlay, spec §3, §5).

Processo próprio (D1), mais um cliente do socket do HUD. Estilo ``cartao`` (padrão desde 2026-11-12):
o Cartão Noturno em pixel art (``wired/tela_cartao.CartaoVivo``, 576×287: o cartão recomposto a
2 × 2,5 px por célula) — o quarto
seguindo a hora, a Condessa sentada acordada e deitada dormindo, a gata, placa do título e do estado
real; a máscara é o retângulo todo e só os retângulos sujos são repintados. Sem a arte do cartão cai no
``card``. Estilo ``card`` (O4.1): o retrato
com fundo num cartão com moldura na cor do humor, cantos marcados e uma placa ``CONDESSA`` + estado;
a máscara é o retângulo todo e o botão esquerdo arrasta. Por padrão roda no XWayland (O4.2, D4
revista): o app sabe e define a própria posição e, ao soltar, gruda num dos 8 pontos de encaixe da
tela (cantos + meio das bordas, na área útil) com uma animação curta. Estilo ``solto``: só o rosto,
sem fundo, máscara recortada. Sempre acima, sem foco; o clique no rosto só faz reação (nunca liga a
escuta). A cada 5 s ``decidir_lugar`` diz onde ficar (D2: HUD aberto → some; D3: em jogo → monitor
oposto, um monitor só → some) e a janela só aplica; a trava do HUD é vista na hora (O4.2: vigia na
pasta da trava + recaída de 1 Hz).

Nada de D-Bus aqui: a posição/regras no Wayland ficam com a regra do KWin (spec §4).

O que ela fala aparece numa caixa de RPG ao lado do cartão (2026-12-30, ``wired.overlay_fala``; ``fala =
false`` desliga): outra janela, que segue esta; o cartão não muda de tamanho nem de lugar por causa dela.

Nada some nem aparece seco (2026-12-05, ``wired.overlay_magia``): o SIGTERM (o vigia, quando um jogo
abre), o menu "Sair" e o ``close()`` começam a **saída com magia** (o cartão esmaece, a gata anda até ela,
ela vira silhueta, o brilho lilás apaga as duas e o tcham; 1,6 s) e só depois a janela fecha. Esconder (HUD
aberto, jogo, "Esconder 1 h") é a mesma saída terminando em ``hide``; aparecer (ao subir e ao voltar) é a
entrada, na linguagem da abertura do HUD, e a gata chega andando; trocar de monitor é a saída aqui e a
entrada lá.
A saída sempre termina: um ``QTimer`` de prazo e, no processo, uma thread que sai à força se o laço travar.
``MAGI_NO_MAGIA=1`` desliga (tudo seco, como antes).
"""

from __future__ import annotations

import fcntl
import logging
import math
import os
import signal
import socket
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import IO, Any

from PySide6.QtCore import QFileSystemWatcher, QPoint, QRect, QRectF, QSocketNotifier, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPixmap, QRegion
from PySide6.QtWidgets import QApplication, QMenu, QWidget

sys.path.insert(0, str(Path(__file__).resolve().parent))  # wired/ e hud_bridge ao lado

import fala_texto  # noqa: E402
from speech_caption import atraso_da_voz  # noqa: E402
from wired import fonts, kit, overlay, overlay_fala, overlay_gata, overlay_magia, theme  # noqa: E402
from wired.overlay import (  # noqa: E402
    ANCORAS,
    Config,
    Gestos,
    Lugar,
    canto_para_posicao,
    decidir_lugar,
    encaixar,
    fundo_efetivo,
    ponto_ancora,
    tamanho_quadro,
)

log = logging.getLogger("condessa-overlay")

ACCENT = "#b4a0e6"
IDLE_STATES = ("sleeping",)  # parada: as reações aparecem no rosto (como no HUD)
LUGAR_MS = 5000  # D2/D3: hud_aberto/jogo_aberto a cada 5 s
LACO_MS = 1000  # snapshot leve → Reactor a 1 Hz
PAUSA_MS = 3600 * 1000  # menu "Esconder 1 h"
GLITCH_MS = 2000  # núcleo caiu: interferência por 2 s
ROSTO_Y = 0.32  # centro do rosto (fração da altura do quadro): acima = "alto" (arrasto)
TAMANHO_PASSO = 20
TAMANHO_MIN, TAMANHO_MAX = 120, 480
REAFIRMA_MS = (250, 750, 2000)  # conferências da posição depois do show (somadas: 0,25, 1 e 3 s)
TELAS_MS = 200  # espera os monitores assentarem antes de conferir a posição
CANTO_REDIM = 28  # px do canto de baixo à direita onde Shift+arraste redimensiona o cartão
PASSO_CARTAO = 1.05  # Ctrl+roda / menu: ±5 % na largura do cartão
POS_SALVAR_MS = 600  # sem release depois do startSystemMove: grava quando a janela parar
ANIM_S = 0.18  # O4.2: do ponto solto até a âncora
ANIM_MS = 16
MAGIA_MS = 16  # a saída/entrada com magia (``overlay_magia``): ~60 quadros/s, só durante ela
CARTAO_ACESO = 0.9  # na entrada, quanto do cartão já aparece quando a caixa de fala pode abrir
VIGIA_SAIDA_S = 1.0  # depois do prazo da saída (``Passagem.prazo``, 2,4 s): o processo sai à força
ROTULO_ANCORA = {"sup_esq": "Canto superior esquerdo", "sup_meio": "Meio de cima",
                 "sup_dir": "Canto superior direito", "meio_esq": "Meio da esquerda",
                 "meio_dir": "Meio da direita", "inf_esq": "Canto inferior esquerdo",
                 "inf_meio": "Meio de baixo", "inf_dir": "Canto inferior direito"}

# -- card (O4.1) ------------------------------------------------------------------------------
CARD_PAD = 7.0  # da borda do card ao retrato
CARD_GAP = 3.0  # entre o retrato e a placa
PLACA_H = 22.0
CARD_CHANFRO = 12.0  # cantos cima-direita/baixo-esquerda chanfrados (kit.panel_path)
RETRATO_RAIO = 6.0  # cantos arredondados do retrato
CANTO_L, CANTO_E = 16, 2  # cantos marcados: comprimento e espessura (px)
COR_HUMOR = theme.CPU  # recaída da borda: o acento #b392f0 (estado.COR_FAIXA das faixas calmas)
ESTADO_CURTO = {"sleeping": "dormindo", "listening": "ouvindo", "thinking": "pensando",
                "speaking": "falando"}


def estado_curto(s: str) -> str:
    """Texto da placa; reações (happy/confused/alert) contam como acordada."""
    return ESTADO_CURTO.get(s, "acordada")


def card_retangulos(w: float, h: float) -> tuple[QRectF, QRectF]:
    """(retrato, placa) dentro de um card ``w``×``h``."""
    placa = QRectF(CARD_PAD, h - CARD_PAD - PLACA_H, w - 2 * CARD_PAD, PLACA_H)
    retrato = QRectF(CARD_PAD, CARD_PAD, w - 2 * CARD_PAD, placa.top() - CARD_GAP - CARD_PAD)
    return retrato, placa


def _pixmap(w: int, h: int, dpr: float) -> QPixmap:
    pm = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    return pm


def card_fundo(w: int, h: int, cor: str, estado: str, dpr: float = 1.0) -> QPixmap:
    """Camada de baixo do card: painel chanfrado, scanlines e a placa (nome + estado)."""
    pm = _pixmap(w, h, dpr)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    contorno = kit.panel_path(QRectF(0, 0, w, h), CARD_CHANFRO)
    p.fillPath(contorno, theme.alpha(theme.PANEL, 240))
    kit.draw_scanlines(p, QRectF(0, 0, w, h), contorno)
    _, placa = card_retangulos(w, h)
    p.fillRect(placa, theme.alpha(cor, 26))
    p.fillRect(QRectF(placa.left(), placa.top(), placa.width(), 1), theme.alpha(cor, 110))
    texto = placa.adjusted(7, 0, -7, 0)
    p.setFont(fonts.font("cond", 13, 600, 0.22))
    p.setPen(theme.color(theme.TEXT))
    p.drawText(texto, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "CONDESSA")
    p.setFont(fonts.font("mono", 9.5, 400, 0.04))
    acordada = estado != "dormindo"
    p.setPen(theme.color(theme.TEXT if acordada else theme.TEXT_DIM))
    larg = p.fontMetrics().horizontalAdvance(estado)
    p.drawText(texto, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, estado)
    led = QRectF(texto.right() - larg - 10, placa.center().y() - 2.5, 5, 5)  # LED do estado
    p.fillRect(led, theme.color(cor) if acordada else theme.alpha(cor, 90))
    p.end()
    return pm


def card_moldura(w: int, h: int, cor: str, dpr: float = 1.0) -> QPixmap:
    """Camada de cima do card: borda fina na cor do humor, contorno do retrato e cantos marcados."""
    pm = _pixmap(w, h, dpr)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(theme.alpha(cor, 170))
    p.drawPath(kit.panel_path(QRectF(0.5, 0.5, w - 1, h - 1), CARD_CHANFRO))
    retrato, _ = card_retangulos(w, h)
    p.setPen(theme.color(theme.LINE_STRONG))
    p.drawRoundedRect(retrato.adjusted(-0.5, -0.5, 0.5, 0.5), RETRATO_RAIO, RETRATO_RAIO)
    c = min(CARD_CHANFRO, w / 2, h / 2)  # chanfros: traço grosso na diagonal
    pen = p.pen()
    pen.setColor(theme.color(cor))
    pen.setWidthF(CANTO_E)
    p.setPen(pen)
    p.drawLine(QPoint(round(w - c), 1), QPoint(w - 1, round(c)))
    p.drawLine(QPoint(1, round(h - c)), QPoint(round(c), h - 1))
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    q = theme.color(cor)
    L, E = CANTO_L, CANTO_E  # noqa: N806
    p.fillRect(0, 0, L * 2, E, q)  # topo-esquerdo: traço longo (o acento do kit) e a perna
    p.fillRect(0, 0, E, L, q)
    p.fillRect(w - L, h - E, L, E, q)  # baixo-direito
    p.fillRect(w - E, h - L, E, L, q)
    p.end()
    return pm


class RetratoNulo:
    """No estilo ``cartao`` não há retrato: o que a janela chama nele não faz nada."""

    fundo = True
    glitch = 0.0

    def tick(self, now: float) -> tuple[bool, float]:
        return False, now + 3600.0

    def react(self, *_: Any) -> None:
        pass

    def set_rest(self, *_: Any) -> None:
        pass

    def set_expression(self, *_: Any) -> None:
        pass

    def set_level(self, *_: Any) -> None:
        pass

    def paint(self, *_: Any) -> None:
        pass


def _cartao_vivo(clock: Callable[[], float]) -> Any:
    try:
        from wired.tela_cartao import criar_vivo
        return criar_vivo(relogio=clock)
    except Exception:  # noqa: BLE001 - arte ou módulo quebrado: o card de sempre
        log.exception("cartão do overlay não carregou")
        return None


def travar(caminho: Path) -> IO[str] | None:
    """Trava de instância única (flock não bloqueante). None = já tem um overlay rodando."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    f = open(caminho, "w")  # noqa: SIM115 — fica aberto enquanto o processo vive
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


class OverlayWindow(QWidget):
    """A janela do overlay (spec §5). Dependências injetadas para os testes (offscreen)."""

    fechada = Signal()
    saindo = Signal(float)  # a saída com magia começou: o prazo (s) até a janela fechar à força

    def __init__(
        self,
        cfg: Config,
        portrait: Any,
        bridge: Any,
        reactor: Any,
        now_playing: Any,
        *,
        trava: IO[str] | None = None,
        clock: Callable[[], float] = time.monotonic,
        jogo: Callable[[], bool] = overlay.jogo_aberto,
        hud: Callable[[], bool] = overlay.hud_aberto,
        xcb: bool = False,
        cena: Any = None,
        magia: bool | None = None,
    ) -> None:
        super().__init__(None)
        self.viva = None  # estilo "cartao": o CartaoVivo (pinta e diz o que repintar)
        if cfg.estilo == "cartao":
            self.viva = cena if cena is not None else _cartao_vivo(clock)
            if self.viva is None:  # sem a arte do cartão: o card com o retrato
                log.warning("sem a arte do cartão; usando o estilo card")
                cfg = replace(cfg, estilo="card")
            else:  # a largura gravada (tamanho livre, proporção fixa)
                self.viva.redimensionar(overlay.largura_cartao(cfg), clock())
        self.cfg = cfg
        self._redim: tuple[QPoint, int] | None = None  # Shift+arraste no canto: (ponto inicial, largura)
        self.portrait = portrait
        self.bridge = bridge
        self.reactor = reactor
        self.now_playing = now_playing
        self.trava = trava
        self.clock = clock
        self.jogo = jogo
        self.hud = hud
        self.xcb = xcb  # XWayland: o app se posiciona (O4.2); False = Wayland nativo (O4.1)
        self.encaixe = xcb and cfg.encaixe
        self.ancora: tuple[str | None, str] = (cfg.tela, cfg.canto)  # (monitor, ponto)  O4.2
        self.card = cfg.estilo == "card"
        portrait.fundo = fundo_efetivo(cfg)

        self.magui = "sleeping"
        self.mouth_level = 0.0
        self._pulso: tuple[str, float, float] | None = None  # voz sintetizada: (frase, começo, ritmo)
        self.mood: int | None = None
        self.turn_tag: str | None = None
        self.gaming = False
        self._lugar: Lugar | None = None
        self._volta: tuple[str | None, QPoint] | None = None  # (monitor, posição) antes de sair
        self._pausa = False
        self._reacao: Any = None
        self._mascara_t = -1e18
        self.cor_humor = COR_HUMOR
        self._card_cache: tuple[tuple, QPixmap, QPixmap] | None = None
        self._movendo = False  # arraste pelo usuário em curso (grava a posição ao soltar)
        self._arrasto: QPoint | None = None  # arraste manual (sem startSystemMove): deslocamento
        self._press_global = QPoint()
        self._anim: tuple[float, QPoint, QPoint] | None = None  # (início, de, para)
        self._alvo: QPoint | None = None  # última posição pedida (reafirmada depois do show)
        self._hud_visto = False  # último hud_aberto (O4.2: checado a 1 Hz + vigia)
        self._vigia: QFileSystemWatcher | None = None
        # a saída/entrada com magia (overlay_magia): a em curso, o que fazer no fim e o fechamento de verdade
        self.magia = os.environ.get("MAGI_NO_MAGIA") != "1" if magia is None else magia
        self._passagem: overlay_magia.Passagem | None = None
        # "fechar", "esconder", ("mover", tela, pos) (troca de monitor: sai, muda e entra) ou None (entrada)
        self._depois: str | tuple | None = None
        self._fechar_ja = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setWindowTitle("Condessa")
        self.resize(*tamanho_quadro(cfg))

        self.gestos = Gestos(reactor.on_click, self._hover, lado=cfg.tamanho)  # O4.5

        bridge.stateChanged.connect(self.on_state)
        bridge.mouth.connect(self.on_mouth)
        bridge.speech.connect(self.on_speech)
        bridge.mood.connect(self.on_mood)
        bridge.turnTag.connect(self.on_turn_tag)
        bridge.connectedChanged.connect(self.on_connected)
        self.caixa: overlay_fala.CaixaFala | None = None  # o que ela diz, numa janela ao lado do cartão
        if self.viva is not None and cfg.fala:
            self.caixa = overlay_fala.CaixaFala(self, self.contexto_da_fala, clock, atraso_da_voz)
            bridge.stateChanged.connect(self.caixa.on_state)
            bridge.mouth.connect(self.caixa.on_mouth)
            bridge.subtitle.connect(self.caixa.on_subtitle)
            bridge.speech.connect(self.caixa.on_speech)

        self._t_quadro = self._timer(True, self.quadro)
        self._t_quadro.setTimerType(Qt.TimerType.PreciseTimer)  # o comum pode adiantar 5 %: acordar em vão
        self._t_boca = self._timer(True, self._passo_boca)
        self._t_laco = self._timer(False, self.passo, LACO_MS)
        self._t_lugar = self._timer(False, self.checar_lugar, LUGAR_MS)
        self._t_pausa = self._timer(True, self._fim_pausa, PAUSA_MS)
        self._t_glitch = self._timer(True, self._fim_glitch, GLITCH_MS)
        self._t_gesto = self._timer(True, lambda: self.gestos.tick(self.clock()), Gestos.DBL_MS + 10)
        self._t_pos = self._timer(True, self._fim_movimento, POS_SALVAR_MS)
        self._t_anim = self._timer(False, self._passo_anim, ANIM_MS)
        self._t_reafirma = self._timer(True, self._reafirmar, 0)
        self._reafirma_fila: list[int] = []  # as próximas conferências depois do show (ms)
        self._t_telas = self._timer(True, self._telas_mudaram, TELAS_MS)
        app = QGuiApplication.instance()
        if app is not None:  # monitor ligado, desligado ou rearrumado (no login ainda mudam de lugar)
            app.screenAdded.connect(self._vigiar_tela)
            app.screenRemoved.connect(lambda *_: self._t_telas.start())
            for s in QGuiApplication.screens():
                self._vigiar_tela(s)
        self._t_magia = self._timer(False, self._passo_magia, MAGIA_MS)
        self._t_prazo = self._timer(True, self._fim_forcado)

    def _timer(self, unico: bool, alvo: Callable[[], None], ms: int = 0) -> QTimer:
        t = QTimer(self)
        t.setSingleShot(unico)
        t.setInterval(ms)
        t.timeout.connect(alvo)
        return t

    # -- ciclo -----------------------------------------------------------------------------

    def iniciar(
        self,
        pos: tuple[int, int, str | None] | None = None,
        ancora: tuple[str | None, str] | None = None,
    ) -> None:
        """Posição inicial, ponte, laços; mostra conforme o ``decidir_lugar``.

        Com encaixe (O4.2): ``ancora`` = ``overlay.ler_ancora()``; sem ela, o canto D6 (``canto``
        na principal); tela ausente → a principal com a mesma âncora. Sem encaixe: ``pos`` =
        ``overlay.ler_posicao()`` (O4.1), vale antes do canto D6 se cair numa tela.
        """
        if self.encaixe:
            tela, nome = ancora if ancora is not None else (self.cfg.tela, self.cfg.canto)
            permitidas = self.cfg.ancoras or ANCORAS
            if nome not in permitidas:  # limitada no toml: a permitida mais perto da salva
                p = self.posicao_ancora(tela, nome)
                w, h = tamanho_quadro(self.cfg)
                s = self._tela(tela)
                nome = encaixar(QPoint(p.x() + w // 2, p.y() + h // 2),
                                [(s.name(), s.availableGeometry())], (w, h), self.cfg.margem,
                                permitidas).nome
            self.ancora = (tela, nome)
            self._ir_para(tela, self.posicao_ancora(tela, nome))
        elif pos is not None and self._pos_valida(pos):
            self._ir_para(pos[2], QPoint(pos[0], pos[1]))
        else:
            tela = self._tela(self.cfg.tela)
            if tela is not None:
                self.move(canto_para_posicao(self.cfg, tela.geometry()))
        self.bridge.start()
        self.checar_lugar()
        self.passo()
        self._t_laco.start()
        self.vigiar_hud()
        self._t_lugar.start()
        self.quadro()

    def _pos_valida(self, pos: tuple[int, int, str | None]) -> bool:
        tela = self._tela(pos[2])
        return tela is not None and tela.geometry().contains(QPoint(pos[0], pos[1]))

    def quadro(self) -> None:
        """Redesenho no ritmo do ``portrait.tick`` (60/40/6 fps), timer de disparo único. No
        ``cartao``: o ``tick`` do cartão (só os retângulos que mudaram, no prazo que ele pede)."""
        now = self.clock()
        if self.viva is not None:
            rects, prazo = self.viva.tick(now)
            if self.isVisible():
                for r in rects:
                    self.update(r)
            self._agendar_quadro(prazo - now)
            return
        mudou, prazo = self.portrait.tick(now)
        if mudou and self.isVisible():
            self.update()
        self._agendar_quadro(prazo - now)

    def _agendar_quadro(self, falta: float) -> None:
        """Nunca antes do prazo: meio milissegundo antes nada mudou, e o quadro só viria na volta seguinte.
        Escondida, a cena não anda (o ``showEvent`` retoma)."""
        if self.isVisible():
            self._t_quadro.start(max(5, min(1000, math.ceil(falta * 1000 - 0.01))))
        else:
            self._t_quadro.stop()

    def passo(self) -> None:
        """Laço de 1 Hz: snapshot leve → ``Reactor`` → rosto (design §3, passo 3)."""
        self.checar_hud()  # O4.2: HUD abriu/fechou → some/volta em ≤ 1 s
        now = self.clock()
        if self.viva is not None:  # a hora do quarto (degraus): refaz tudo só quando muda
            for r in self.viva.atualizar(mono=now):
                self.update(r)
        track = None
        np_ = self.now_playing
        if np_ is not None:
            np_.tick(now)
            if np_.active:
                from wired.main_screen import Track

                track = Track(np_.title, np_.artist, np_.album, np_.year, np_.position(now),
                              np_.length, np_.status == "Playing", np_.cover_pixmap())
        snap = overlay.snapshot_leve(self.magui, self.mouth_level, self.mood, self.turn_tag, track,
                                     self.gaming)
        r = self.reactor
        r.observe(snap, now)
        if self.magui not in IDLE_STATES:
            r.cancel()
        ativa = r.active(now)
        self.portrait.react(ativa, r.until)
        repouso = getattr(r, "repouso", None)
        if repouso is not None and hasattr(self.portrait, "set_rest"):
            self.portrait.set_rest(repouso)
        if ativa is not self._reacao:  # início/fim de reação: a silhueta pode mudar (braço)
            self._reacao = ativa
            self.remascarar(now)
        cor = self._cor_do_humor(now)
        if cor != self.cor_humor:
            self.cor_humor = cor
            if self.card:
                self.update()

    def _cor_do_humor(self, now: float) -> str:
        """Cor do medidor (``estado.COR_FAIXA``) pelo ``Reactor.medidor``; sem ela → o acento."""
        medidor = getattr(self.reactor, "medidor", None)
        try:
            cor = medidor(now)[1] if medidor is not None else None
        except Exception:  # noqa: BLE001 — o humor é enfeite: nunca derruba o laço
            log.debug("medidor do humor falhou", exc_info=True)
            cor = None
        return cor if isinstance(cor, str) and QColor.isValidColorName(cor) else COR_HUMOR

    # -- lugar (D2/D3) ----------------------------------------------------------------------

    def _tela(self, nome: str | None):
        for s in QGuiApplication.screens():
            if s.name() == nome:
                return s
        return QGuiApplication.primaryScreen()

    def checar_lugar(self, jogo: bool = True) -> Lugar:
        """A cada 5 s: ``decidir_lugar(cfg, telas, principal, jogo_aberto(), hud_aberto())``.

        ``jogo=False`` reaproveita o último ``jogo_aberto`` (checagem rápida do HUD, O4.2).
        """
        if jogo:
            self.gaming = bool(self.jogo())
        self._hud_visto = bool(self.hud())
        telas = [s.name() for s in QGuiApplication.screens()]
        prim = QGuiApplication.primaryScreen()
        cfg = replace(self.cfg, tela=self.ancora[0]) if self.encaixe else self.cfg  # tela da âncora
        lugar = decidir_lugar(cfg, telas, prim.name() if prim else None, self.gaming,
                              self._hud_visto)
        self.aplicar(lugar)
        self.conferir_posicao()
        return lugar

    def checar_hud(self, *_: Any) -> bool:
        """Trava do HUD mudou? (O4.2: o laço de 1 Hz e o vigia da pasta da trava chamam; flock sem
        bloquear, barato.) Mudou → ``checar_lugar`` na hora, sem refazer o ``jogo_aberto``."""
        if bool(self.hud()) == self._hud_visto:
            return False
        self.checar_lugar(jogo=False)
        return True

    def vigiar_hud(self) -> None:
        """``QFileSystemWatcher`` na trava do HUD e na pasta dela: o HUD abre a trava com ``"w"``
        (trunca = evento) e esconde na hora; soltar não gera evento, aí vale o laço de 1 Hz."""
        trava = overlay.HUD_LOCK
        caminhos = [str(c) for c in (trava, trava.parent) if c.exists()]
        if self._vigia is None:
            self._vigia = QFileSystemWatcher(self)
            self._vigia.fileChanged.connect(self.checar_hud)
            self._vigia.directoryChanged.connect(self._pasta_hud_mudou)
        novos = [c for c in caminhos if c not in self._vigia.files() + self._vigia.directories()]
        if novos:
            self._vigia.addPaths(novos)

    def _pasta_hud_mudou(self, *_: Any) -> None:
        self.vigiar_hud()  # a trava pode ter acabado de nascer (ou sido recriada)
        self.checar_hud()

    def aplicar(self, lugar: Lugar, forcar: bool = False) -> None:
        """Só aplica o ``Lugar``: esconde, troca de monitor (canto/margem) ou volta onde estava."""
        if self._depois == "fechar":  # saindo de vez: nada mais muda
            return
        ant, self._lugar = self._lugar, lugar
        if ant == lugar and not forcar:
            return
        if (ant is not None and ant.motivo == "normal" and lugar.motivo != "normal"
                and self._volta is None):
            self._volta = (self._nome_tela(), QPoint(self.pos()))  # guarda antes de sair
        if self._pausa or not lugar.visivel:
            self._parar_anim()
            self.sumir()
            return
        destino = None
        if lugar.motivo == "jogo_oposto":
            destino = (lugar.tela, None)  # encaixe: a mesma âncora no monitor oposto
        elif self._volta is not None:
            nome, pos = self._volta
            self._volta = None
            if self.encaixe:  # volta à âncora salva (O4.2)
                nome, pos = self.ancora[0], self.posicao_ancora(*self.ancora)
            destino = (nome, pos)
        elif ant is not None and ant.tela != lugar.tela:
            destino = (lugar.tela, None)
        if destino is not None and self._trocar_de_lugar(*destino):
            return  # visível: sai daqui com a magia, muda e entra lá
        self.aparecer()

    def _trocar_de_lugar(self, nome: str | None, pos: QPoint | None) -> bool:
        """Muda de lugar (outro monitor, a volta do canto do jogo). Visível e com magia: a saída aqui, a
        mudança com a janela vazia e a entrada lá (True: quem chamou não faz mais nada). Escondida: muda já
        (False)."""
        alvo = self._destino(nome, pos)
        if alvo is None:
            return False
        tela, p = alvo
        if tela is self.screen() and p == self.pos():
            return False  # já está lá
        if not self.magia or not self.isVisible():
            self._ir_para(nome, pos)
            return False
        pa = self._passagem
        if pa is not None and not pa.entrando:  # já sumindo: muda no fim dela e entra lá
            self._depois = ("mover", nome, pos)
        else:
            self._comecar(False, ("mover", nome, pos))
        return True

    def _nome_tela(self) -> str | None:
        s = self.screen()
        return s.name() if s is not None else None

    def _destino(self, nome: str | None, pos: QPoint | None):
        """(tela, posição) de ``_ir_para``, sem mover; None sem tela."""
        tela = self._tela(nome)
        if tela is None:
            return None
        if pos is None:
            pos = (self.posicao_ancora(tela.name(), self.ancora[1]) if self.encaixe
                   else canto_para_posicao(self.cfg, tela.geometry()))
        return tela, QPoint(pos)

    def _ir_para(self, nome: str | None, pos: QPoint | None) -> None:
        alvo = self._destino(nome, pos)
        if alvo is None:
            return
        tela, pos = alvo
        if tela is not self.screen():
            self.setScreen(tela)  # no Wayland pode não valer (Sobras O0.1): O3.1 mede
        self._mover_ja(pos)

    # -- encaixe (O4.2) -----------------------------------------------------------------------

    def posicao_ancora(self, tela: str | None, nome: str) -> QPoint:
        """Topo-esquerdo da âncora ``nome`` na área útil de ``tela`` (ausente → a principal)."""
        s = self._tela(tela)
        area = s.availableGeometry() if s is not None else self.geometry()
        return ponto_ancora(nome, area, tamanho_quadro(self.cfg), self.cfg.margem)

    def telas_uteis(self) -> list[tuple[str | None, Any]]:
        return [(s.name(), s.availableGeometry()) for s in QGuiApplication.screens()]

    def grudar(self, nome: str, tela: str | None = None, animar: bool = True) -> None:
        """Vai à âncora ``nome`` (menu "Grudar em"); ``tela`` None = a da âncora atual."""
        s = self._tela(tela if tela is not None else self.ancora[0])
        self.ancora = (s.name() if s is not None else None, nome)
        alvo = self.posicao_ancora(*self.ancora)
        if animar and self.isVisible():
            self.animar_para(alvo)
        else:
            self._mover_ja(alvo)
        overlay.gravar_ancora(*self.ancora)

    def animar_para(self, alvo: QPoint) -> None:
        """~180 ms (``ANIM_S``) até ``alvo``, em passos no relógio injetado; termina exato nele."""
        self._alvo = QPoint(alvo)
        self._anim = (self.clock(), QPoint(self.pos()), QPoint(alvo))
        self._t_anim.start()

    def _passo_anim(self) -> None:
        if self._anim is None:
            self._t_anim.stop()
            return
        t0, de, para = self._anim
        f = (self.clock() - t0) / ANIM_S
        if f >= 1.0:
            self._parar_anim()
            self.move(para)
            return
        e = 1.0 - (1.0 - max(0.0, f)) ** 3  # sai rápido, chega devagar
        self.move(QPoint(round(de.x() + (para.x() - de.x()) * e),
                         round(de.y() + (para.y() - de.y()) * e)))

    def _parar_anim(self) -> None:
        self._anim = None
        self._t_anim.stop()

    def _mover_ja(self, pos: QPoint) -> None:
        self._parar_anim()
        self._alvo = QPoint(pos)
        self.move(pos)

    def _alvo_certo(self) -> QPoint | None:
        """Onde a janela tem de estar agora: a âncora no monitor do ``Lugar`` (None = a dela)."""
        if not self.encaixe or self._lugar is None:
            return self._alvo
        tela = self._lugar.tela if self._lugar.motivo == "jogo_oposto" else self.ancora[0]
        return self.posicao_ancora(tela, self.ancora[1])

    def conferir_posicao(self) -> bool:
        """A janela saiu da âncora sem o Pedro mexer (a regra do KWin aplicou uma posição velha no login, o
        monitor mudou de lugar)? Volta para ela. True se corrigiu."""
        if (not self.encaixe or self._anim is not None or self._movendo or self._redim is not None
                or self._passagem is not None or not self.isVisible()):
            return False
        alvo = self._alvo_certo()
        if alvo is None or self.pos() == alvo:
            return False
        log.info("fora do lugar: estava em %d,%d e volta para %d,%d", self.x(), self.y(), alvo.x(), alvo.y())
        self._mover_ja(alvo)
        return True

    def _reafirmar(self) -> None:
        """Depois do show: a regra do KWin (posição lembrada) não ganha da âncora (XWayland). No login o KWin
        pode aplicar a regra bem depois do show, então confere de novo algumas vezes (``REAFIRMA_MS``)."""
        if self.encaixe and self._alvo is not None and self._anim is None and not self._movendo:
            self.move(self._alvo)
        if self._reafirma_fila:
            self._t_reafirma.start(self._reafirma_fila.pop(0))

    def _vigiar_tela(self, tela: Any) -> None:
        for sinal in (tela.geometryChanged, tela.availableGeometryChanged):
            sinal.connect(lambda *_: self._t_telas.start())
        self._t_telas.start()

    def _telas_mudaram(self) -> None:
        self.conferir_posicao()

    # -- ponte ------------------------------------------------------------------------------

    def on_state(self, s: str) -> None:
        mudou = estado_curto(s) != estado_curto(self.magui)
        self.magui = s
        if self._pulso is not None and s in ("sleeping", "listening", "thinking"):
            self._pulso = None  # acabou ou foi interrompida: a boca fecha
            self._boca(0.0)
        self.portrait.set_expression(s)
        if self.viva is not None:  # atores e placa do estado: só o que mudou
            for r in self.viva.estado(s, self.clock()):
                self.update(r)
            return
        if self.card and mudou:
            self.update()  # placa

    def on_mouth(self, v: float) -> None:
        if self._pulso is None:
            self._boca(v)

    def _boca(self, v: float) -> None:
        self.mouth_level = v
        self.portrait.set_level(v)
        if self.viva is not None and hasattr(self.viva, "boca"):  # o Discreto não tem boca
            for r in self.viva.boca(v):
                self.update(r)

    def on_speech(self, texto: str, _dur: float, _i: int, ritmo: float = -1.0) -> None:
        """Voz sintetizada (``ritmo`` > 0): a boca segue as sílabas da lista, não o volume do som."""
        self._pulso = (texto, self.clock() + atraso_da_voz(), ritmo) if ritmo > 0 else None
        self._passo_boca()

    def _passo_boca(self) -> None:
        if self._pulso is None:
            return
        texto, em, ritmo = self._pulso
        t = (self.clock() - em) / ritmo
        self._boca(fala_texto.boca(texto, t))
        prox = fala_texto.proxima_boca(texto, t)
        if prox is not None:  # no fim ela fica fechada: o resto do som é eco, o volume dele não conta
            self._t_boca.start(max(1, int((prox - t) * ritmo * 1000) + 1))

    def contexto_da_fala(self) -> tuple[bool, QRect, QRect, int]:
        """Para a caixa de fala: (dá para mostrar, o cartão na tela, a área útil do monitor, o x dela).

        Na entrada com magia a caixa espera o cartão acender; na saída ela se recolhe com ele."""
        pa = self._passagem
        pode = self.isVisible() and self._depois != "fechar" and (
            pa is None or pa.entrando and pa.cartao(self.clock()) >= CARTAO_ACESO)
        cartao = QRect(self.pos(), self.size())
        s = QGuiApplication.screenAt(cartao.center()) or self.screen()
        area = s.availableGeometry() if s is not None else cartao
        return pode, cartao, area, self.viva.mascote_rect().center().x()

    def _caixa_anda(self) -> None:
        if self.caixa is not None:
            self.caixa.seguir()

    def _caixa_ve(self) -> None:
        """O cartão apareceu, sumiu ou acendeu: a caixa abre ou fecha."""
        if self.caixa is not None:
            self.caixa.tick()

    def on_mood(self, v: int) -> None:
        self.mood = v

    def on_turn_tag(self, v: str) -> None:
        self.turn_tag = v

    def on_connected(self, ok: bool) -> None:
        if ok:
            return
        self.on_state("sleeping")  # núcleo fora: dormindo, com interferência por 2 s
        if self.caixa is not None:
            self.caixa.caiu()
        self.portrait.glitch = 0.4
        self._t_glitch.start()

    def _fim_glitch(self) -> None:
        self.portrait.glitch = 0.0

    # -- pintura e máscara --------------------------------------------------------------------

    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        if self._passagem is not None:  # saída/entrada com magia: o quadro inteiro, por cima do transparente
            p.fillRect(self.rect(), Qt.GlobalColor.transparent)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            self._passagem.pintar(p, self.conteudo(), self.clock())
            p.end()
            return
        if self.viva is not None:  # cartão: copia o pedaço pedido da imagem pronta (transparente fora)
            img = self.viva.imagem()
            if img is None:
                self.viva.atualizar(mono=self.clock())
                img = self.viva.imagem()
            r = ev.rect()
            p.drawImage(r, img, r)
            p.end()
            return
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.card:
            self.pintar_card(p)
        else:
            self.portrait.paint(p, QRectF(self.rect()), ACCENT, self.clock())
        p.end()

    def camadas_card(self) -> tuple[QPixmap, QPixmap]:
        """Fundo e moldura do card em cache; refeitas só quando tamanho/humor/estado mudam."""
        dpr = self.devicePixelRatioF()
        chave = (self.width(), self.height(), self.cor_humor, estado_curto(self.magui), dpr)
        if self._card_cache is None or self._card_cache[0] != chave:
            w, h = self.width(), self.height()
            self._card_cache = (chave, card_fundo(w, h, self.cor_humor, chave[3], dpr),
                                card_moldura(w, h, self.cor_humor, dpr))
        return self._card_cache[1], self._card_cache[2]

    def pintar_card(self, p: QPainter) -> None:
        fundo, moldura = self.camadas_card()
        p.drawPixmap(0, 0, fundo)
        retrato, _ = card_retangulos(self.width(), self.height())
        recorte = QPainterPath()
        recorte.addRoundedRect(retrato, RETRATO_RAIO, RETRATO_RAIO)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setClipPath(recorte)
        self.portrait.paint(p, retrato, ACCENT, self.clock())
        p.restore()
        p.drawPixmap(0, 0, moldura)

    def imagem(self, now: float | None = None) -> QImage:
        """Um quadro do retrato num ``QImage`` fora da tela (base da região de entrada)."""
        img = QImage(self.width(), self.height(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        self.portrait.paint(p, QRectF(0, 0, self.width(), self.height()), ACCENT,
                            self.clock() if now is None else now)
        p.end()
        return img

    def remascarar(self, now: float | None = None, forcar: bool = False) -> QRegion:
        """``setMask`` com a ``regiao_entrada`` (≤ 1×/s fora de show/resize); vazia → quadro todo.

        No ``card`` e no ``cartao`` a máscara é o retângulo inteiro (O4.1: dá para pegar em qualquer ponto).
        """
        if self.card or self.viva is not None or self._passagem is not None:  # a magia passa da silhueta
            reg = QRegion(self.rect())
            if self.mask() != reg:
                self.setMask(reg)
            return reg
        now = self.clock() if now is None else now
        if not forcar and now - self._mascara_t < 1.0:
            return self.mask()
        self._mascara_t = now
        reg = QRegion()
        for r in overlay.regiao_entrada(self.imagem(now)):
            reg = reg.united(r)
        if reg.isEmpty():
            reg = QRegion(self.rect())  # nunca "inclicável"
        self.setMask(reg)
        return reg

    def showEvent(self, ev) -> None:  # noqa: N802
        super().showEvent(ev)
        self.remascarar(forcar=True)
        self.quadro()  # a cena parou enquanto ela estava escondida: acerta antes de pintar
        self._caixa_ve()
        if self.encaixe:
            self._reafirma_fila = list(REAFIRMA_MS)
            self._t_reafirma.start(0)

    def hideEvent(self, ev) -> None:  # noqa: N802
        super().hideEvent(ev)
        self._t_quadro.stop()
        if self.caixa is not None:
            self.caixa.parar()

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        self.remascarar(forcar=True)
        self._caixa_anda()

    # -- mouse --------------------------------------------------------------------------------

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if self._depois == "fechar":  # saindo: o clique não arrasta nem abre o menu
            return
        b = ev.button()
        pos = ev.position()
        self._press_global = ev.globalPosition().toPoint()
        if (b == Qt.MouseButton.LeftButton and self.viva is not None
                and ev.modifiers() & Qt.KeyboardModifier.ShiftModifier
                and pos.x() >= self.width() - CANTO_REDIM and pos.y() >= self.height() - CANTO_REDIM):
            self._redim = (QPoint(self._press_global), overlay.largura_cartao(self.cfg))  # redimensiona
            return
        if b == Qt.MouseButton.LeftButton:
            alto = (self.card or self.viva is not None  # card/cartão: arrasta de qualquer ponto
                    or pos.y() < self.height() * ROSTO_Y)
            self.gestos.press(pos.x(), pos.y(), alto, self.clock())
        elif b == Qt.MouseButton.MiddleButton:
            self.arrastar()  # dentro do press: o Wayland exige o serial do clique
        elif b == Qt.MouseButton.RightButton:
            self.menu().popup(ev.globalPosition().toPoint())

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._redim is not None:  # Shift+arraste no canto de baixo à direita: a largura segue o mouse
            p0, l0 = self._redim
            self.mudar_largura(l0 + ev.globalPosition().toPoint().x() - p0.x(), gravar=False)
            return
        if self._arrasto is not None:  # XWayland (O4.2) ou startSystemMove recusado: na mão
            self.move(ev.globalPosition().toPoint() - self._arrasto)
            return
        pos = ev.position()
        self.gestos.move(pos.x(), pos.y(), True, self.clock())  # arrasto → _hover → arrastar()

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        b = ev.button()
        if self._redim is not None and b == Qt.MouseButton.LeftButton:
            self._redim = None
            self.mudar_largura(self.cfg.tamanho)  # grava e reencaixa
            return
        if b == Qt.MouseButton.LeftButton:
            self.gestos.release(self.clock())
            self._t_gesto.start()  # vence a espera do duplo
        if b in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton) and self._movendo:
            self._fim_movimento()

    def _hover(self, ev: str, agora: float) -> None:
        """Hover do ``Gestos``; no card o ``arrasto`` move a janela em vez de virar reação."""
        if ev == "arrasto" and (self.card or self.viva is not None):
            self.arrastar()
            return
        self.reactor.on_hover(ev, agora)

    def leaveEvent(self, ev) -> None:  # noqa: N802
        self.gestos.move(None, None, False, self.clock())
        super().leaveEvent(ev)

    def wheelEvent(self, ev) -> None:  # noqa: N802
        """Ctrl+roda no cartão: tamanho ±5 % (a proporção fica); fora disso a roda passa adiante."""
        if self.viva is not None and ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            d = ev.angleDelta().y()
            if d:
                self.passo_tamanho(+1 if d > 0 else -1)
            ev.accept()
            return
        ev.ignore()

    def mover(self) -> bool:
        """Movimento interativo pelo compositor (R4); a regra do KWin lembra a posição."""
        h = self.windowHandle()
        if h is None:
            return False
        if not h.startSystemMove():
            return False
        self._movendo = True  # é o Pedro mexendo: quando parar, encaixa e grava (e ninguém o puxa de volta)
        return True

    def arrastar(self) -> None:
        """Começa um arraste do usuário (chamado dentro do press/move do mouse).

        XWayland (O4.2): o próprio app move a janela atrás do mouse (controle para encaixar).
        Wayland nativo: ``startSystemMove`` (O4.1); recusado → na mão.
        """
        self._movendo = True
        self._parar_anim()
        if self.xcb:
            self._arrasto = self._press_global - self.pos()
        elif not self.mover():  # compositor recusou: move na mão com o mouse
            log.info("startSystemMove recusado; arraste manual")
            self._arrasto = self._press_global - self.pos()

    def moveEvent(self, ev) -> None:  # noqa: N802
        super().moveEvent(ev)
        self._caixa_anda()
        if self._movendo and self._arrasto is None:  # o compositor pode engolir o release do
            self._t_pos.start()  # startSystemMove: grava quando parar (na mão, vale o release)

    def _fim_movimento(self) -> None:
        self._t_pos.stop()
        self._arrasto = None
        if self._movendo:
            self._movendo = False
            self.salvar_posicao()

    def salvar_posicao(self) -> None:
        """Ao soltar. Com encaixe (O4.2): âncora mais próxima (qualquer monitor), anima até ela e
        grava ``{"tela", "ancora"}``. Sem encaixe: ``x, y, tela`` (O4.1).

        No Wayland nativo o app não sabe onde está (``pos()`` não é a posição real): não grava;
        quem lembra é a regra do KWin.
        """
        if self.encaixe:
            w, h = tamanho_quadro(self.cfg)
            a = encaixar(QPoint(self.x() + w // 2, self.y() + h // 2), self.telas_uteis(), (w, h),
                         self.cfg.margem, self.cfg.ancoras)
            self.ancora = (a.tela, a.nome)
            self.animar_para(QPoint(a.x, a.y))
            overlay.gravar_ancora(a.tela, a.nome)
        elif QGuiApplication.platformName() != "wayland":
            overlay.gravar_posicao(self.x(), self.y(), self._nome_tela())

    def menu(self) -> QMenu:
        m = QMenu(self)
        m.addAction("Mover", self.mover)
        if self.encaixe:  # O4.2: atalho para quem não quer arrastar
            sub = m.addMenu("Grudar em")
            for nome in self.cfg.ancoras or ANCORAS:
                sub.addAction(ROTULO_ANCORA[nome], lambda n=nome: self.grudar(n))
        if self.viva is not None:  # cartão: ±5 % com a proporção, e o padrão (576)
            m.addAction("Tamanho +", lambda: self.passo_tamanho(+1))
            m.addAction("Tamanho −", lambda: self.passo_tamanho(-1))
            m.addAction("Tamanho padrão", lambda: self.mudar_largura(overlay.CARTAO_PADRAO))
        else:
            m.addAction("Tamanho +", lambda: self.mudar_tamanho(+TAMANHO_PASSO))
            m.addAction("Tamanho −", lambda: self.mudar_tamanho(-TAMANHO_PASSO))
        m.addAction("Esconder 1 h", self.esconder_1h)
        m.addAction("Sair", self.sair)
        return m

    def passo_tamanho(self, sentido: int) -> None:
        """Um passo de ~5 % na largura do cartão (Ctrl+roda, menu)."""
        L = overlay.largura_cartao(self.cfg)
        self.mudar_largura(round(L * PASSO_CARTAO) if sentido > 0 else round(L / PASSO_CARTAO))

    def mudar_largura(self, largura: int, gravar: bool = True) -> None:
        """Largura nova do cartão (presa em 288..1152 e à largura útil da tela; a altura segue a
        proporção): refaz as camadas no tamanho novo, redimensiona e, ao gravar, reaplica a âncora."""
        if self.viva is None:
            return
        teto = overlay.CARTAO_MAX
        s = self.screen()
        if s is not None:
            teto = min(teto, s.availableGeometry().width())
        L = max(overlay.CARTAO_MIN, min(teto, int(largura)))
        self.cfg.tamanho = L
        if self.viva.redimensionar(L, self.clock()):
            self.resize(*tamanho_quadro(self.cfg))
            self.update()
        if gravar:
            self.cfg.gravar()
            if self.encaixe:  # a âncora (ex.: canto de cima à direita) segue valendo no tamanho novo
                self._mover_ja(self.posicao_ancora(*self.ancora))

    def mudar_tamanho(self, delta: int) -> None:
        if self.viva is not None:
            self.passo_tamanho(1 if delta > 0 else -1)
            return
        self.cfg.tamanho = max(TAMANHO_MIN, min(TAMANHO_MAX, self.cfg.tamanho + delta))
        self.cfg.gravar()
        self.gestos.redimensionar(self.cfg.tamanho)  # O4.5: limiar de arraste segue o card
        self.resize(*tamanho_quadro(self.cfg))

    def esconder_1h(self) -> None:
        self._pausa = True
        self.sumir()
        self._t_pausa.start()

    def _fim_pausa(self) -> None:
        self._pausa = False
        if self._lugar is not None:
            self.aplicar(self._lugar, forcar=True)
        else:
            self.checar_lugar()

    # -- magia: saída e entrada (overlay_magia) ----------------------------------------------------

    def conteudo(self) -> QImage | None:
        """O quadro de agora como a janela pinta fora da magia (o cartão ao vivo, o card ou o rosto)."""
        if self.viva is not None:
            img = self.viva.imagem()
            if img is None:
                self.viva.atualizar(mono=self.clock())
                img = self.viva.imagem()
            return img
        img = QImage(self.width(), self.height(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(0, 0, 0, 0))
        p = QPainter(img)
        if self.card:
            self.pintar_card(p)
        else:
            self.portrait.paint(p, QRectF(0, 0, self.width(), self.height()), ACCENT, self.clock())
        p.end()
        return img

    def ela_imagem(self) -> QImage | None:
        """Só a Condessa, no tamanho da janela (de onde saem a silhueta e o brilho da magia)."""
        if self.viva is not None:
            try:
                op = self.viva.c.condessa.op()
            except Exception:  # noqa: BLE001 - sem ela, a magia é só o cartão e o tcham
                log.debug("sem a imagem dela no cartão", exc_info=True)
                return None
            return None if op is None else overlay_magia.so_ela(self.size(), op.img, op.pos)
        fundo = self.portrait.fundo
        self.portrait.fundo = False  # a silhueta dela, não a do retângulo do retrato
        try:
            if not self.card:
                return self.imagem()
            img = QImage(self.width(), self.height(), QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(QColor(0, 0, 0, 0))
            p = QPainter(img)
            retrato, _ = card_retangulos(self.width(), self.height())
            self.portrait.paint(p, retrato, ACCENT, self.clock())
            p.end()
            return img
        finally:
            self.portrait.fundo = fundo

    def sair(self) -> None:
        """Fecha com a saída (SIGTERM do vigia, menu "Sair", ``close()``): 1,6 s de magia e só então a janela
        fecha. Escondida, sem magia ou já fechando: fecha na hora (não há o que ver). Sempre termina: o
        ``_t_prazo`` fecha à força e o ``main`` arma a ``vigia_da_saida`` com o sinal ``saindo``."""
        if self._fechar_ja or self._depois == "fechar":
            return
        if not self.magia or not self.isVisible():
            self.fechar_ja()
            return
        self._parar_lacos()
        pa = self._passagem
        if pa is not None and not pa.entrando:  # já sumindo (o HUD abriu primeiro): fecha no fim dela
            self._depois = "fechar"
        else:
            self._comecar(False, "fechar")
        self.saindo.emit(self._passagem.prazo() if self._passagem is not None else overlay_magia.prazo(False))

    def fechar_ja(self) -> None:
        """Fecha agora, sem a saída (o fim dela, o prazo estourado, o fim do app)."""
        self._fechar_ja = True
        self.close()

    def sumir(self) -> None:
        """Esconde com a saída (HUD aberto, jogo, "Esconder 1 h"); sem magia ou já escondida: na hora."""
        if self._depois in ("esconder", "fechar"):
            return
        if not self.magia or not self.isVisible():
            self._parar_magia()
            self.hide()
            return
        self._comecar(False, "esconder")

    def aparecer(self) -> None:
        """Mostra com a entrada (ao subir e ao voltar); no meio de uma saída que ia esconder, vira entrada
        dali."""
        if self._depois == "fechar":
            return
        pa = self._passagem
        if pa is not None and not pa.entrando:
            if isinstance(self._depois, tuple):  # trocando de lugar: a entrada vem lá, no fim da saída
                return
            self._comecar(True, None)
            return
        if self.isVisible():
            return
        self.show()
        if self.magia:
            self._comecar(True, None)

    def passagem(self) -> overlay_magia.Passagem | None:
        return self._passagem

    def _gata(self, entrando: bool) -> overlay_gata.GataAndando | None:
        """A gata do cartão andando (sai até a Condessa, chega pela direita); None sem o cartão ou a folha."""
        f = overlay_gata.folha() if self.viva is not None else None
        if f is None:
            return None
        try:
            pose, apoio, kx, ky = overlay_gata.pose_do_cartao(self.viva)
            if entrando:
                return overlay_gata.da_entrada(f, pose, apoio, kx, ky, overlay_gata.quarto(self.viva))
            return overlay_gata.da_saida(f, pose, apoio, kx, ky)
        except Exception:  # noqa: BLE001 - a gata é enfeite da magia: sem ela, some e aparece com o cartão
            log.debug("gata andando não montou", exc_info=True)
            return None

    def _comecar(self, entrando: bool, depois: str | tuple | None) -> None:
        now = self.clock()
        pa = self._passagem
        if pa is not None and pa.entrando == entrando:  # a mesma já corre: só o fim muda
            self._depois = depois
            return
        if self.viva is not None and self.viva.imagem() is None:
            self.viva.atualizar(mono=now)  # antes da 1ª pintura: a pose dela e da gata ainda não existem
        desde = 0.0 if pa is None else overlay_magia.t_equivalente(entrando, pa.cartao(now))  # vira sem pulo
        ela = pa.ela if pa is not None else self.ela_imagem()
        self._passagem = overlay_magia.Passagem(entrando, self.size(), ela, now, desde=desde, viva=self.viva,
                                                gata=self._gata(entrando))
        self._depois = depois
        self.remascarar(forcar=True)
        self._t_prazo.start(round(self._passagem.prazo() * 1000))
        self._t_magia.start()
        self.update()
        self._caixa_ve()

    def _passo_magia(self) -> None:
        pa = self._passagem
        if pa is None:
            self._t_magia.stop()
            return
        if pa.acabou(self.clock()):
            self._fim_passagem()
            return
        self.update()
        if pa.entrando and self.caixa is not None and self.caixa.fase is None:
            self.caixa.tick()  # falando no meio da entrada: abre assim que o cartão acende

    def _fim_forcado(self) -> None:
        log.warning("a magia passou do prazo: terminando já")
        self._fim_passagem()

    def _parar_magia(self) -> None:
        self._t_magia.stop()
        self._t_prazo.stop()
        self._passagem = None
        self._depois = None

    def _fim_passagem(self) -> None:
        depois = self._depois
        self._parar_magia()
        if depois == "fechar":
            self.fechar_ja()
        elif depois == "esconder":
            self.hide()
        elif isinstance(depois, tuple):  # troca de lugar: a janela está vazia; muda e entra lá
            _, nome, pos = depois
            self._ir_para(nome, pos)
            self._comecar(True, None)
        else:  # entrada: volta a pintar ao vivo
            self.remascarar(forcar=True)
            self.update()
            self._caixa_ve()

    def _parar_lacos(self) -> None:
        """Saindo de vez: nada de lugar, HUD, pausa ou arraste no meio (nada a esconde seco)."""
        for t in (self._t_laco, self._t_lugar, self._t_pausa, self._t_gesto, self._t_pos, self._t_anim,
                  self._t_reafirma):
            t.stop()
        if self._vigia is not None:
            self._vigia.blockSignals(True)

    # -- fim ----------------------------------------------------------------------------------

    def closeEvent(self, ev) -> None:  # noqa: N802
        if not self._fechar_ja and self.magia and self.isVisible():
            ev.ignore()  # close() de qualquer lado (SIGTERM, menu, KWin): sai com a magia e fecha no fim
            self.sair()
            return
        for t in (self._t_quadro, self._t_laco, self._t_lugar, self._t_pausa, self._t_glitch, self._t_gesto,
                  self._t_pos, self._t_anim, self._t_reafirma, self._t_telas, self._t_magia, self._t_prazo):
            t.stop()
        self._passagem = None
        if self.caixa is not None:
            self.caixa.parar()
        self.bridge.stop()
        if self.trava is not None:
            self.trava.close()  # solta a trava
            self.trava = None
        super().closeEvent(ev)
        self.fechada.emit()


def vigia_da_saida(prazo: float, sair: Callable[[int], Any] = os._exit) -> threading.Timer:
    """Rede de segurança da saída: se o processo ainda vive ``prazo`` s depois, ``sair(0)`` (o laço do Qt
    travado não roda o ``_t_prazo``). Thread daemon: o fim normal do processo a leva junto."""
    t = threading.Timer(prazo, sair, args=(0,))
    t.daemon = True
    t.start()
    return t


def acordar_com_sinais() -> tuple[socket.socket, socket.socket, QSocketNotifier]:
    """O laço do Qt não deixa o Python atender os sinais; o byte que o ``set_wakeup_fd`` escreve acorda o laço
    só quando chega um (antes era um timer de 100 ms, o dia todo). Quem chama guarda o que volta."""
    le, escreve = socket.socketpair()
    le.setblocking(False)
    escreve.setblocking(False)
    signal.set_wakeup_fd(escreve.fileno(), warn_on_full_buffer=False)
    aviso = QSocketNotifier(le.fileno(), QSocketNotifier.Type.Read)
    aviso.activated.connect(lambda *_: le.recv(64))
    return le, escreve, aviso


def main(argv: list[str] | None = None) -> int:
    """Sobe o overlay. Sai com 0 se desligado, sem arte em partes (R1.2) ou já rodando."""
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    argv = sys.argv if argv is None else argv
    cfg = Config.ler()
    if not cfg.ligado:
        log.info("desligado no overlay.toml (ligado = false)")
        return 0
    plataforma = cfg.plataforma  # O4.2 (D4 revista): XWayland por padrão
    if os.environ.get("MAGI_OVERLAY_WAYLAND") == "1":
        plataforma = "wayland"
    elif os.environ.get("MAGI_OVERLAY_XCB") == "1":
        plataforma = "xcb"
    if plataforma == "xcb":  # antes do QApplication; sem XWayland cai no nativo
        os.environ["QT_QPA_PLATFORM"] = "xcb;wayland"
    trava = travar(overlay.LOCK_FILE)
    if trava is None:
        log.info("já tem um overlay rodando")
        return 0
    from wired.portrait import PartsAssets, PartsPortrait, is_parts, portrait_dir

    viva = _cartao_vivo(time.monotonic) if cfg.estilo == "cartao" else None
    if cfg.estilo == "cartao" and viva is None:
        cfg = replace(cfg, estilo="card")  # sem a arte do cartão: o card com o retrato
    pasta = portrait_dir()
    if viva is None and not is_parts(pasta):
        log.warning("sem a arte em partes em %s; o overlay não mostra o mascote vetorial", pasta)
        trava.close()
        return 0

    QGuiApplication.setDesktopFileName("condessa-overlay")  # app_id que a regra do KWin casa
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("condessa-overlay")
    xcb = QGuiApplication.platformName() == "xcb"
    log.info("plataforma %s", QGuiApplication.platformName())

    from hud_bridge import HudBridge
    from wired.data import NowPlaying
    from wired.reacoes.atividade import Atividade
    from wired.reactions import Reactor

    if viva is not None:
        portrait = RetratoNulo()
    else:
        assets = PartsAssets(pasta)
        assets.renderer = cfg.renderer  # o overlay sobrepõe o portrait.toml (cpu por padrão)
        portrait = PartsPortrait(assets, "sleeping")
    reactor = Reactor(detectores=overlay.DETECTORES_OVERLAY, registro_file=overlay.REGISTRO_FILE,
                      atividade=Atividade(overlay.ATIVIDADE_FILE))
    win = OverlayWindow(cfg, portrait, HudBridge(), reactor, NowPlaying(poll=3.0), trava=trava,
                        xcb=xcb, cena=viva)
    win.fechada.connect(app.quit)
    app.aboutToQuit.connect(win.fechar_ja)  # o app já está saindo: sem magia
    win.saindo.connect(lambda prazo: vigia_da_saida(prazo + VIGIA_SAIDA_S))
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: win.close())  # close() → a saída com magia → fecha
    acorda = acordar_com_sinais()  # noqa: F841 - vive enquanto o app roda
    telas = [(s.name(), s.availableGeometry()) for s in QGuiApplication.screens()]
    win.iniciar(overlay.ler_posicao(),  # sem encaixe: o x,y do último arraste (O4.1)
                ancora=overlay.ler_ancora(telas, tamanho_quadro(cfg), cfg.margem))  # O4.2
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

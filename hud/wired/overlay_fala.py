"""A caixa de fala do overlay (2026-12-30): o que a Condessa diz, numa caixa de RPG presa ao cartão.

- **O texto e o tempo** são os do HUD: ``speech_caption.SpeechCaption`` (letra a letra na voz sintetizada,
  palavra a palavra nas outras, a resposta sem voz também se escreve) e ``turn_phase.TurnPhase``.
- **É outra janela**, sem borda e sem clique, por cima do cartão: a do cartão não muda de tamanho nem anda,
  e a âncora, a máscara e a conferência de posição dela não sabem que a caixa existe. No XWayland ela é
  ``ToolTip``: o KWin não a move nem aplica regra nela.
- **Onde fica** (``lugar``): cartão na metade de cima da tela, embaixo dele; na de baixo, em cima. Sem espaço
  para as ``LINHAS``, o outro lado ou menos linhas; sem espaço nenhum, sobre os pés dela, nunca sobre o rosto.
- **Como anda**: abre a partir do rabinho que aponta para ela (``ABRIR_S``), rola uma página por vez e fecha
  depois do tempo de leitura da última (``santuario_balao.leitura_s``). Parada, não há quadro nenhum.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect, Qt, QTextBoundaryFinder, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QWidget
from speech_caption import SpeechCaption
from turn_phase import LISTENING, SPEAKING, THINKING, TurnPhase

from . import fonts
from .santuario_balao import _caixa, leitura_s

LINHAS = 3
FPS = 30.0
ABRIR_S, FECHAR_S = .26, .20
ROLA_S = .22  # a página nova empurra a velha para cima
CRESCE_S = .14  # mais uma linha na caixa
PISCA_S = .4  # o ▼ de "tem mais"
AGORA_S = 1.0  # a palavra de agora volta à cor do texto
CHANFRO = 4  # células
RABO = 5  # células de altura
ROSTO_FIM = .62  # da altura do cartão: daqui para baixo não há rosto (só se a caixa não couber fora)

# as cores da moldura e das placas do cartão
BORDA, CANTO, FAIXA, LINHA, FUNDO = "#8a33ad", "#bd4ae6", "#1e0d2a", "#4d1b6c", "#170a22"
TEXTO, AGORA, FLOR, CLARAO = "#f4e3fb", "#ffb3dc", "#ff4fa8", "#f0c8ff"


def _suave(u: float) -> float:
    return 1 - (1 - max(0.0, min(1.0, u))) ** 3


# ------------------------------------------------------------------ medidas e lugar


@dataclass(frozen=True)
class Medidas:
    """Os tamanhos da caixa para um cartão de ``larg`` px (tudo segue ``larg / 576``; a letra tem piso)."""

    larg: int

    @property
    def esc(self) -> float:
        return self.larg / 576

    @property
    def c(self) -> int:  # a célula do pixel
        return max(1, round(2 * self.esc))

    @property
    def px(self) -> int:  # a da placa do estado é 14 × esc
        return max(13, round(17 * self.esc))

    @property
    def lh(self) -> int:
        return math.ceil(self.px * 1.4)

    @property
    def pad(self) -> tuple[int, int]:
        return max(11, round(18 * self.esc)), max(7, round(11 * self.esc))

    @property
    def x(self) -> int:  # onde a moldura do cartão começa
        return round(14 * self.esc)

    @property
    def w(self) -> int:
        return self.larg - 2 * self.x

    @property
    def w_texto(self) -> int:
        return self.w - 2 * self.pad[0]

    def altura(self, linhas: int) -> int:
        return linhas * self.lh + 2 * self.pad[1]


@dataclass(frozen=True)
class Lugar:
    lado: str  # "baixo" | "cima" do cartão
    linhas: int
    corpo: QRect  # a caixa com todas as ``linhas``, na tela


def lugar(cartao: QRect, area: QRect, m: Medidas, lado: str | None = None) -> Lugar:
    """Onde a caixa abre, dentro de ``area`` (a parte útil do monitor). ``lado`` = o de agora: arrastando pelo
    meio da tela ele não fica trocando."""
    livre = {"baixo": area.bottom() + 1 - (cartao.bottom() + 1 + m.c) - 2 * m.c,
             "cima": cartao.top() - m.c - area.top()}
    dif = cartao.center().y() - area.center().y()
    folga = area.height() * .04
    quer = "baixo" if dif <= (folga if lado != "cima" else -folga) else "cima"
    cabe = {k: max((n for n in range(LINHAS + 1) if n == 0 or m.altura(n) <= v), default=0)
            for k, v in livre.items()}
    outro = "cima" if quer == "baixo" else "baixo"
    if cabe[outro] > cabe[quer]:
        quer = outro
    x = max(area.left(), min(cartao.x() + m.x, area.right() + 1 - m.w))
    n = cabe[quer]
    if n == 0:  # o cartão toma a tela toda: sobre os pés dela
        fundo = min(area.bottom() + 1 - 2 * m.c, cartao.bottom() + 1 + m.altura(LINHAS))
        rosto = cartao.y() + round(cartao.height() * ROSTO_FIM)
        n = max((k for k in range(1, LINHAS + 1) if fundo - m.altura(k) >= rosto), default=1)
        return Lugar("baixo", n, QRect(x, fundo - m.altura(n), m.w, m.altura(n)))
    h = m.altura(n)
    y = cartao.bottom() + 1 + m.c if quer == "baixo" else cartao.top() - m.c - h
    return Lugar(quer, n, QRect(x, y, m.w, h))


# ------------------------------------------------------------------ o texto


class Folha:
    """``texto`` quebrado em linhas de ``larg`` px sem cortar palavra (só a maior que a linha, e nunca um
    emoji no meio). As posições são índices do ``str``."""

    def __init__(self, texto: str, m: Medidas) -> None:
        self.texto = texto
        self.fonte = fonts.font("mono", m.px, 500)
        self.fm = QFontMetrics(self.fonte)
        i16 = [0]  # o Qt conta em UTF-16: a posição de cada caractere
        for ch in texto:
            i16.append(i16[-1] + (2 if ord(ch) > 0xFFFF else 1))
        de16 = {u: i for i, u in enumerate(i16)}
        self.linhas: list[tuple[int, int]] = []
        lay = QTextLayout(texto, self.fonte)
        op = QTextOption()
        op.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        lay.setTextOption(op)
        lay.beginLayout()
        while (lin := lay.createLine()).isValid():
            lin.setLineWidth(m.w_texto)
            a, b = lin.textStart(), lin.textStart() + lin.textLength()
            self.linhas.append((de16[a], de16[b]))
        lay.endLayout()
        bf = QTextBoundaryFinder(QTextBoundaryFinder.BoundaryType.Grapheme, texto)
        self._cortes = {0, len(texto)}
        while (u := bf.toNextBoundary()) >= 0:
            self._cortes.add(de16.get(u, 0))

    def corte(self, n: int) -> int:
        """``n`` caracteres, recuados para não partir um emoji ou um acento."""
        n = max(0, min(n, len(self.texto)))
        while n not in self._cortes:
            n -= 1
        return n

    def linha_de(self, n: int) -> int:
        """A linha em que está o último dos ``n`` caracteres."""
        return max((j for j, (a, _) in enumerate(self.linhas) if a < n), default=0)


class Fala:
    """O que há para ler agora, pelos sinais da ponte. Sem janela; o relógio vem de fora."""

    def __init__(self) -> None:
        self.sc = SpeechCaption(ritmo=True)
        self.sc.texto_manda = True
        self.fase = TurnPhase()
        self._frases: list[str] = []  # as que já começaram a tocar nesta fala
        self._nova: str | None = None  # legenda de outra fala, no meio desta: vale quando a voz dela começar
        self._lida: str | None = None
        self._passou: str | None = None  # o turno mudou: a legenda que já foi
        self._vista: tuple[str, float] | None = None  # (texto parado, até quando fica)

    # -- sinais ------------------------------------------------------------------------------

    def on_state(self, s: str, now: float) -> None:
        falava, antes = self.fase.speaking, self.fase.phase
        self.fase.on_state(s, now)
        if self.fase.speaking and not falava:
            self._frases, self._nova = [], None
        self.sc.on_state("speaking" if self.fase.speaking else s, now)
        if self.fase.phase in (LISTENING, THINKING) and self.fase.phase != antes:
            self._passou = self.sc.full  # a fala de antes já foi

    def on_mouth(self, v: float, now: float) -> bool:
        """True = o áudio começou agora (a estimativa passa a contar daqui)."""
        self.fase.on_mouth(v, now)
        return self.sc.on_mouth(now, v)

    def on_subtitle(self, texto: str, now: float) -> None:
        t = " ".join(texto.split())
        if self.fase.speaking and self._frases and t and not t.startswith(self.texto(now)):
            self._nova = t
            return
        self.sc.on_subtitle(texto, now)

    def on_speech(self, texto: str, dur: float, ritmo: float, atraso: float, now: float) -> None:
        self.fase.on_speech(now)
        frase = " ".join(texto.split())
        if self._nova is not None and frase and self._nova.startswith(frase):  # a outra fala começou: do zero
            nova = self._nova
            self.sc = SpeechCaption(ritmo=True)
            self.sc.texto_manda = True
            self.sc.on_state("speaking", now)
            self.sc.on_subtitle(nova)
            self._frases, self._nova = [], None
        self.sc.atraso = atraso
        self.sc.on_speech(texto, dur if dur > 0 else None, now, ritmo if ritmo > 0 else None)
        if self.fase.speaking and frase:
            self._frases.append(frase)

    # -- leitura -----------------------------------------------------------------------------

    def texto(self, now: float) -> str:
        """O já dito."""
        t = " ".join(self.sc.text(now).split())
        ditas = " ".join(self._frases)
        if not self.sc.speaking and t and ditas != t and ditas.endswith(t):
            return ditas  # a legenda só tem o fim do que ela disse: o começo não some
        return t

    def inteira(self, dito: str) -> str:
        """A fala toda, se já se sabe (as linhas saem dela, e nenhuma palavra pula de linha)."""
        for c in (" ".join(self.sc.full.split()), " ".join(self._frases)):
            if c.startswith(dito):
                return c
        return dito

    def escrevendo(self, now: float) -> bool:
        return self.sc.speaking or self.sc.escrevendo(now)

    def quer(self, now: float, leitura: Callable[[str], float] = leitura_s) -> str:
        """O texto a mostrar agora ("" = nada a dizer: a caixa fecha)."""
        if self.sc.no_pulso():  # muda, o satélite só manda boca 0: quem diz que ela fala é a lista
            self.fase.on_mouth(self.sc.boca(now), now)
        t = self.texto(now)
        if self.fase.phase == SPEAKING or self.sc.escrevendo(now):
            self._lida = self._vista = self._passou = None
            return t
        if not t or t == self._lida or self.sc.full == self._passou:
            return ""
        if self._vista is None or self._vista[0] != t:
            self._vista = (t, now + leitura(t))
        elif now >= self._vista[1]:
            self._lida, self._vista = t, None
            return ""
        return t

    def prazo(self, now: float) -> float:
        ps = [x for x in (self.sc.deadline(now), self._vista and self._vista[1]) if x is not None]
        return min(ps, default=math.inf)


# ------------------------------------------------------------------ a janela


class CaixaFala(QWidget):
    """A janela da caixa. ``contexto()`` diz como está o cartão agora: (pode mostrar, retângulo do cartão na
    tela, área útil do monitor, x dela dentro do cartão)."""

    def __init__(self, dono: QWidget, contexto: Callable[[], tuple[bool, QRect, QRect, int]],
                 relogio: Callable[[], float], atraso: Callable[[], float]) -> None:
        super().__init__(dono, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWindowTitle("Condessa: fala")
        self.contexto, self.relogio, self.atraso = contexto, relogio, atraso
        self.fala = Fala()
        self.m = Medidas(576)
        self.lugar: Lugar | None = None
        self.fase: str | None = None  # None | "abrindo" | "aberta" | "fechando"
        self._desde = 0.0
        self.folha: Folha | None = None
        self.ditos = 0  # caracteres já escritos da folha
        self.topo = 0  # a primeira linha à mostra
        self._topo_antes = 0
        self._virou = self._letra_em = self._cresceu = -1e9
        self._linhas = self._linhas_antes = 1
        self._escrevendo = False
        self.rabo_x = 0  # na janela
        self._quadro: tuple = ()  # o que está pintado
        self._moldura: tuple[tuple, QImage] | None = None
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.setTimerType(Qt.TimerType.PreciseTimer)
        self._t.timeout.connect(self.tick)

    # -- sinais da ponte ------------------------------------------------------------------------

    def on_state(self, s: str) -> None:
        self.fala.on_state(s, self.relogio())
        self.tick()

    def on_mouth(self, v: float) -> None:
        if self.fala.on_mouth(v, self.relogio()):
            self.tick()

    def on_subtitle(self, texto: str, _cheio: str = "") -> None:
        self.fala.on_subtitle(texto, self.relogio())
        self.tick()

    def on_speech(self, texto: str, dur: float, _i: int, ritmo: float = -1.0) -> None:
        self.fala.on_speech(texto, dur, ritmo, self.atraso(), self.relogio())
        self.tick()

    def caiu(self) -> None:
        """O núcleo saiu do ar: a fala acaba aqui."""
        self.fala = Fala()
        self.tick()

    def parar(self) -> None:
        self._t.stop()
        self.fase = None
        self.hide()

    # -- o tempo ------------------------------------------------------------------------------

    def tick(self) -> None:
        now = self.relogio()
        pode, cartao, area, ela_x = self.contexto()
        texto = self.fala.quer(now, self._leitura)
        abre = pode and bool(texto)
        if self.fase in ("abrindo", "aberta") and not abre:
            self.fase, self._desde = "fechando", now
        if self.fase == "fechando" and now - self._desde >= FECHAR_S - 1e-6:
            self.fase = None
            self.hide()
        if self.fase is None and abre:
            self.folha, self.lugar = None, None
            self._virou = self._cresceu = -1e9
            self._por(cartao, area, ela_x)
            self._escrever(texto, now)
            self.fase, self._desde, self._quadro = "abrindo", now, ()
            self.show()
        elif self.fase in ("abrindo", "aberta"):
            self._escrever(texto, now)
        if self.fase == "abrindo" and now - self._desde >= ABRIR_S - 1e-6:
            self.fase = "aberta"
        self._repintar(now)
        p = min(self._prazo(now), self.fala.prazo(now) if pode or self.fase else math.inf)
        if p == math.inf:
            self._t.stop()
        else:
            self._t.start(max(1, min(60_000, math.ceil((p - now) * 1000))))

    def _leitura(self, _texto: str) -> float:
        """O tempo de ler a página que fica na tela (a última)."""
        if self.folha is None or self.lugar is None:
            return leitura_s(_texto)
        a = self.folha.linhas[self.topo][0] if self.folha.linhas else 0
        return leitura_s(self.folha.texto[a:])

    def _prazo(self, now: float) -> float:
        if self.fase is None:
            return math.inf
        if (self.fase != "aberta" or now - self._virou < ROLA_S or now - self._cresceu < CRESCE_S):
            return now + 1 / FPS
        ps = [math.inf]
        if self._tem_mais():
            ps.append((math.floor(now / PISCA_S + 1e-6) + 1) * PISCA_S)
        if now - self._letra_em < AGORA_S:
            ps.append(self._letra_em + AGORA_S)
        return max(now + .001, min(ps))

    def seguir(self) -> None:
        """O cartão andou ou mudou de tamanho: a caixa vai junto."""
        if self.fase is None:
            return
        _, cartao, area, ela_x = self.contexto()
        antes = self.lugar
        self._por(cartao, area, ela_x)
        if antes is not None and antes.lado != self.lugar.lado and self.fase != "fechando":
            self.fase, self._desde = "abrindo", self.relogio()  # trocou de lado: abre de novo do outro
            self.tick()

    def _por(self, cartao: QRect, area: QRect, ela_x: int) -> None:
        m = Medidas(cartao.width())
        lu = lugar(cartao, area, m, self.lugar.lado if self.lugar else None)
        refaz = m != self.m or self.lugar is None or lu.linhas != self.lugar.linhas
        self.m, self.lugar = m, lu
        s, r = 2 * m.c, RABO * m.c
        g = lu.corpo.adjusted(-s, -r, s, s) if lu.lado == "baixo" else lu.corpo.adjusted(-s, 0, s, max(r, s))
        if g.size() != self.size():
            self.setFixedSize(g.size())
        self.move(g.topLeft())
        meio = cartao.x() + ela_x - g.x()
        lim = s + (CHANFRO + RABO + 3) * m.c
        self.rabo_x = max(lim, min(meio, g.width() - lim))
        if refaz and self.folha is not None:  # outro tamanho: as linhas e a página são outras
            self.folha = Folha(self.folha.texto, m)
            self.topo = self._topo_de(self.ditos)
            self._linhas = self._linhas_antes = self._quantas()
            self._quadro = ()
            self.update()

    def _quantas(self) -> int:
        return max(1, min(self.lugar.linhas, len(self.folha.linhas)))

    def _topo_de(self, n: int) -> int:
        """A primeira linha da página do último dos ``n`` caracteres. A última página vem cheia: repete
        linhas da anterior em vez de deixar uma sozinha na caixa."""
        k = self.lugar.linhas
        return max(0, min(self.folha.linha_de(n) // k * k, len(self.folha.linhas) - k))

    def _escrever(self, texto: str, now: float) -> None:
        inteira = self.fala.inteira(texto)
        nova = self.folha is None
        if nova or self.folha.texto != inteira:
            seguia = not nova and texto.startswith(self.folha.texto[:self.ditos])
            self.folha = Folha(inteira, self.m)
            n = self._quantas()
            if n != self._linhas and not nova:
                self._linhas_antes, self._cresceu = self._linhas, now
            self._linhas = n
            if nova:
                self._linhas_antes = n
            if not seguia:
                self.topo, self.ditos = 0, 0
        n = self.folha.corte(len(texto))
        if n != self.ditos:
            self._letra_em = now
        self.ditos, self._escrevendo = n, self.fala.escrevendo(now)
        topo = self._topo_de(n)
        if topo != self.topo:
            if topo > self.topo and not nova:
                self._topo_antes, self._virou = self.topo, now
            self.topo = topo

    def _tem_mais(self) -> bool:
        return (self._escrevendo and self.folha is not None
                and self.topo + self.lugar.linhas < len(self.folha.linhas))

    # -- o quadro -----------------------------------------------------------------------------

    def corpo(self, now: float) -> QRect:
        """A caixa neste instante, na janela: abre em largura a partir do rabinho e depois em altura, a
        partir do lado do cartão; fecha ao contrário."""
        m, lu = self.m, self.lugar
        c, cheio = m.c, m.altura(self._linhas)
        if now - self._cresceu < CRESCE_S:
            de = m.altura(self._linhas_antes)
            cheio = de + round((cheio - de) * _suave((now - self._cresceu) / CRESCE_S) / c) * c
        kw = kh = 1.0
        t = now - self._desde
        if self.fase == "abrindo":
            kw, kh = _suave(t / .13), _suave((t - .08) / (ABRIR_S - .08))
        elif self.fase == "fechando":
            kh, kw = 1 - _suave(t / .12), 1 - _suave((t - .07) / (FECHAR_S - .07))
        baixo = lu.lado == "baixo"
        s, w0, h0 = 2 * c, (2 * CHANFRO + 8) * c, (2 * CHANFRO + 2) * c
        x0, x1 = self.rabo_x - w0 // 2, self.rabo_x + w0 // 2
        x0 = round(x0 + (s - x0) * kw)
        x1 = round(x1 + (s + m.w - x1) * kw)
        h = cheio if kh >= 1 else min(cheio, h0 + round((cheio - h0) * kh / c) * c)
        y = RABO * c if baixo else lu.corpo.height() - h
        return QRect(x0, y, x1 - x0, h)

    def _estado(self, now: float) -> tuple:
        r = self.corpo(now)
        rola = 0
        if now - self._virou < ROLA_S:
            h = min(self.topo - self._topo_antes, self.lugar.linhas) * self.m.lh
            rola = round(h * (1 - _suave((now - self._virou) / ROLA_S)))
        clarao = self.fase == "abrindo" and now - self._desde < .10
        agora = self._escrevendo and now - self._letra_em < AGORA_S
        seta = int(now / PISCA_S + 1e-6) % 2 if self._tem_mais() else -1
        caixa = (r.getRect(), clarao, r.width() < self.m.w)
        return caixa, (self.topo, rola, seta, self._escrevendo), (self.ditos, agora)

    def _repintar(self, now: float) -> None:
        """Pede só o que mudou: a caixa toda, ou as linhas em que a letra nova entrou."""
        if self.fase is None:
            return
        q = self._estado(now)
        ant, self._quadro = self._quadro, q
        if q == ant:
            return
        if not ant or ant[:2] != q[:2]:
            self.update()
            return
        js = sorted({self.folha.linha_de(ant[2][0]), self.folha.linha_de(q[2][0])})
        r, (px, py), lh = QRect(*q[0][0]), self.m.pad, self.m.lh
        a, b = js[0] - self.topo, js[-1] - self.topo
        self.update(QRect(r.x() + px - 2, r.y() + py + a * lh, self.m.w_texto + 4, (b - a + 1) * lh))

    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setClipRect(ev.rect())
        self.pintar(p, self.relogio(), ev.rect())
        p.end()

    def pintar(self, p: QPainter, now: float, sujo: QRect | None = None) -> None:
        """O quadro de agora; ``sujo`` = o pedaço pedido (as linhas fora dele não são desenhadas)."""
        sujo = self.rect() if sujo is None else sujo
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.fase is None or self.lugar is None or self.folha is None:
            return
        (caixa, clarao, vazia), (_, rola, seta, _), (_, agora) = self._estado(now)
        r = QRect(*caixa)
        p.drawImage(sujo, self._img_moldura(r, clarao), sujo)
        if vazia:
            return
        m = self.m
        px, py = m.pad
        p.save()
        p.setClipRect(QRect(r.x() + px - 2, r.y() + py - 2, m.w_texto + 4, max(0, r.height() - 2 * py + 4)),
                      Qt.ClipOperation.IntersectClip)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        self._linhas_da(p, r.x() + px, r.y() + py + rola, agora, bool(rola), sujo)
        p.restore()
        c = m.c
        x, y = r.right() + 1 - 10 * c, r.bottom() + 1 - 12 * c
        if seta >= 0:  # tem mais página: o ▼ de diálogo de RPG, ao lado da última linha
            for i in range(3):
                p.fillRect(QRect(x + i * c, y + (i - seta) * c, (5 - 2 * i) * c, c), QColor(FLOR))

    def _linhas_da(self, p: QPainter, x: int, y: int, agora: bool, rolando: bool,
                   sujo: QRect) -> None:
        fo, m, n = self.folha, self.m, self.lugar.linhas
        fm = fo.fm
        p.setFont(fo.fonte)
        base = (m.lh - fm.height()) // 2 + fm.ascent()
        dito = fo.texto[:self.ditos]
        ultima = dito.rfind(" ") + 1  # onde começa a palavra de agora
        for j in range(-n if rolando else 0, n):  # rolando, as linhas velhas saem por cima
            i = self.topo + j
            if i < 0:
                continue
            if i >= len(fo.linhas):
                break
            a, b = fo.linhas[i]
            if a >= self.ditos:
                break
            if y + (j + 1) * m.lh <= sujo.top() or y + j * m.lh > sujo.bottom():
                continue
            b = min(b, self.ditos)
            k = max(a, min(b, ultima)) if agora else b
            feito = fo.texto[a:k]
            p.setPen(QColor(TEXTO))
            p.drawText(QPoint(x, y + j * m.lh + base), feito)
            if k < b:
                p.setPen(QColor(AGORA))
                p.drawText(QPoint(x + fm.horizontalAdvance(feito), y + j * m.lh + base), fo.texto[k:b])

    def _img_moldura(self, r: QRect, clarao: bool) -> QImage:
        """A caixa vazia (sombra, moldura do cartão, cantos vivos e o rabinho), guardada até mudar."""
        chave = (r.getRect(), clarao, self.rabo_x, self.lugar.lado, self.size().toTuple(), self.m.c)
        if self._moldura is not None and self._moldura[0] == chave:
            return self._moldura[1]
        c, n = self.m.c, CHANFRO
        img = QImage(self.size(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        p.setOpacity(.35)
        _caixa(p, r.translated(c, 2 * c).intersected(self.rect()), "#000000", n, c)
        p.setOpacity(1.0)
        borda, canto = (CLARAO, CLARAO) if clarao else (BORDA, CANTO)
        _caixa(p, r, canto, n, c)
        q, z = QColor(borda), (n + 4) * c  # os lados retos, mais escuros que os cantos (como no cartão)
        for lado in (QRect(r.x() + z, r.y(), r.width() - 2 * z, c),
                     QRect(r.x() + z, r.bottom() + 1 - c, r.width() - 2 * z, c),
                     QRect(r.x(), r.y() + z, c, r.height() - 2 * z),
                     QRect(r.right() + 1 - c, r.y() + z, c, r.height() - 2 * z)):
            if lado.width() > 0 and lado.height() > 0:
                p.fillRect(lado, q)
        _caixa(p, r.adjusted(c, c, -c, -c), FAIXA, n + 1, c)
        if min(r.width(), r.height()) > (2 * n + 10) * c:
            _caixa(p, r.adjusted(3 * c, 3 * c, -3 * c, -3 * c), LINHA, n, c)
            _caixa(p, r.adjusted(4 * c, 4 * c, -4 * c, -4 * c), FUNDO, n, c)
        self._rabinho(p, r, canto)
        p.end()
        self._moldura = (chave, img)
        return img

    def _rabinho(self, p: QPainter, r: QRect, borda: str) -> None:
        """O triângulo em degraus que sai da borda e aponta para ela, com o brilho dos cantos."""
        c, x = self.m.c, self.rabo_x
        baixo = self.lugar.lado == "baixo"
        for i in range(RABO + 1):  # 0 = na borda da caixa (abre a passagem), RABO = a ponta
            meia = RABO - i
            y = r.y() - i * c if baixo else r.bottom() + 1 + (i - 1) * c
            p.fillRect(QRect(x - meia * c - c // 2, y, (2 * meia + 1) * c, c), QColor(borda))
            if meia > 0:
                p.fillRect(QRect(x - (meia - 1) * c - c // 2, y, (2 * meia - 1) * c, c), QColor(FAIXA))


__all__ = ["ABRIR_S", "FECHAR_S", "LINHAS", "CaixaFala", "Fala", "Folha", "Lugar", "Medidas", "lugar"]

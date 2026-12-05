"""Palco da tela principal (nova UI pixel, 2026-11-09): o cenário em pixel art onde a Condessa mora.

O palco ocupa o miolo do painel e o canto de baixo à direita (``B_PALCO``, coordenadas do mockup
1672×941); os cards são desenhados por cima dele. Ele tem duas camadas fixas, as duas artes do
Pedro reduzidas por ``hud/tools/palco_camadas.py``:

1. **fundo** (``images/palco/fundo.webp``): cidade, lua, sakuras, sob o véu ``VEU_FUNDO``;
2. **frente** (``images/palco/frente.webp``): ponte de pedra, estandarte do gato, computador, com o
   fundo escuro já transparente, sob o véu ``VEU_FRENTE`` (as cores do mockup).

No mockup as duas cobrem a tela inteira (largura 1920 da base, centradas na vertical) e só
aparecem dentro do palco; o arquivo guarda só o recorte do palco (``CROP_SRC``), na escala do
monitor 2 (2560 de largura), então lá elas saem 1:1. As camadas são fixas: vão para a camada
estática da tela (``paint_camadas``, em cache por tamanho).

Por cima das camadas, nesta ordem, entram as partes vivas:

3. **o sprite da Condessa** — ``condessa_ator.CondessaAtor`` (o player de ``sprites.py`` com os
   pedidos do ``diretor``; o ``WiredUI`` o liga) entra como ``Palco.ator`` (protocolo
   ``Ator`` abaixo). Sem ator, nada é desenhado (as camadas ficam como estão).
4. **o balão de fala** (``draw_balao``): "◆ Condessa", o chip de estado, a fala digitada pelo
   ``Typewriter`` e o medidor de humor; quem desenha é o ``MainScreen`` (grupo ``talk``), que
   chama ``draw_balao`` com o retângulo ``BALAO`` (fixo por enquanto, onde o mockup o põe).

PONTO DE ENCAIXE DO SPRITE: ``MainScreen.palco.ator = <player>``. O ``MainScreen`` chama
``ator.tick(mono)`` no ``scene_tick`` (o gamerhud já agenda o próximo quadro pelo prazo devolvido)
e, quando mudou, repinta ``ator.rects()``; na repintura o fundo (camadas + cards) sai do cache e
``ator.paint(p, mono)`` desenha por cima, recortado ao palco menos os cards (``clip_palco``).
O clique sobre ``ATOR_AREA`` é o "face" (push-to-talk), como era o retrato.

Desde 2026-11-11 ela anda entre pontos do palco (``condessa_pontos``: casa, fogueira, parapeito, pc) e o
ator traz elementos próprios (``ator.elementos()``: a fogueira e a luz dela, o pilar do parapeito e a gata
Ayanami), que entram na lista do cenário quando ``Palco.ator`` é ligado. Na pintura o palco passa ao ator
o recorte do palco sem os cards (``ator.cobertura``): é por trás deles que ela troca de piso.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap

from . import pre_carga

IMAGES = Path(__file__).resolve().parent.parent / "images"
PALCO_DIR = IMAGES / "palco"
FUNDO_PATH = PALCO_DIR / "fundo.webp"
FRENTE_PATH = PALCO_DIR / "frente.webp"

BASE_W, BASE_H = 1920.0, 1080.0
MOCK_W, MOCK_H = 1672.0, 941.0
F = BASE_W / MOCK_W

# ---------------------------------------------------------------- geometria (coordenadas do mockup)

B_PALCO = (465.0, 108.0, 1207.0, 791.0)  # x 465..1672 (borda direita da tela), y 108..899 (regra do rodapé)
# espaço da Condessa no palco: o quadrado do antigo retrato (272×272), pés no piso da ponte (y ≈ 556)
B_ATOR = (765.0, 284.0, 272.0, 272.0)
# balão de fala: onde o mockup o põe (acima e à esquerda dela)
B_BALAO = (615.0, 194.0, 302.0, 90.0)

# ---------------------------------------------------------------- camadas (pixels das artes)

SRC_SIZE = (2752, 1536)  # tamanho das duas artes originais
# a camada cobre a largura da tela e fica centrada na vertical (medido no mockup: escala 1672/2752,
# topo em y ≈ 3,9 do mockup)
LAYER_K = BASE_W / SRC_SIZE[0]  # base 1920 por pixel da arte
LAYER_TOP = (BASE_H - SRC_SIZE[1] * LAYER_K) / 2
# recorte guardado (pixels da arte): o palco com 6 px de folga
CROP_SRC = (759, 165, 1993, 1315)
STORE_SCALE = 2560 / SRC_SIZE[0]  # o arquivo fica na escala do monitor 2 (2560 de largura)
# véus de cor medidos no mockup (ajuste linear por canal das artes contra o mockup): o fundo vem bem
# apagado (a lua quase some no roxo) e a frente um pouco, para os cards e a Condessa saltarem
VEU_FUNDO = ("#1b153e", 0.527)
VEU_FRENTE = ("#15114f", 0.27)


def _mq(x: float, y: float, w: float, h: float) -> QRectF:
    def h2(v: float) -> float:
        return round(v * F * 2) / 2
    return QRectF(h2(x), h2(y), h2(x + w) - h2(x), h2(y + h) - h2(y))


PALCO = _mq(*B_PALCO)  # base 1920
ATOR_AREA = _mq(*B_ATOR)
BALAO = _mq(*B_BALAO)


def camada_rect() -> QRectF:
    """Onde o recorte guardado cai na base 1920."""
    x, y, w, h = CROP_SRC
    return QRectF(x * LAYER_K, LAYER_TOP + y * LAYER_K, w * LAYER_K, h * LAYER_K)


@lru_cache(maxsize=2)
def _camada(path: str) -> QPixmap | None:
    pm = pre_carga.pixmap(path)
    return None if pm.isNull() else pm


def _veu(cor: str, a: float):
    from .theme import alpha
    return alpha(cor, round(a * 255))


@lru_cache(maxsize=1)
def _com_veu(path: str) -> QPixmap:
    """A frente com o véu só onde ela é opaca (SourceAtop: o vazio continua vazio)."""
    pm = QPixmap(_camada(path))
    p = QPainter(pm)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
    p.fillRect(pm.rect(), _veu(*VEU_FRENTE))
    p.end()
    return pm


def camadas_ok() -> bool:
    return _camada(str(FUNDO_PATH)) is not None and _camada(str(FRENTE_PATH)) is not None


_GRADUADA: dict[tuple, QPixmap] = {}


def _ceu_key(sky) -> tuple:
    return () if sky is None else tuple(sky.key)


def camada_graduada(nome: str, sky=None) -> QPixmap | None:
    """A camada ``nome`` ("fundo" sem véu; "frente" já com o véu) com a cor da hora do dia.

    A hora do dia é do ``cenario_ceu`` (opcional): ``graduar(nome, pixmap, sky) -> QPixmap`` devolve
    a camada repintada para o céu ``sky`` (``sky.Sky``, que muda a cada ``sky.STEP_MIN`` minutos).
    Sem o módulo, ou sem ``sky``, a camada sai como está. Memorizada pelo ``sky.key``."""
    base = _camada(str(FUNDO_PATH)) if nome == "fundo" else (
        _com_veu(str(FRENTE_PATH)) if _camada(str(FRENTE_PATH)) is not None else None)
    if base is None:
        return None
    mod = cenario_mod("cenario_ceu")
    if sky is None or mod is None or not hasattr(mod, "graduar"):
        return base
    key = (nome, _ceu_key(sky))
    pm = _GRADUADA.get(key)
    if pm is None:
        if len(_GRADUADA) > 4:
            _GRADUADA.clear()
        pm = _GRADUADA[key] = mod.graduar(nome, base, sky)
    return pm


def _no_dispositivo(s: float, sky, nome: str) -> QPixmap | None:
    """A camada ``nome`` sozinha no tamanho do palco em pixels do dispositivo (escala ``s`` da base
    1920), com a hora do dia; o fundo já com o ``VEU_FUNDO``. Memorizada por tamanho e hora."""
    camada = camada_graduada(nome, sky)
    if camada is None:
        return None
    dw, dh = round(PALCO.width() * s), round(PALCO.height() * s)
    key = (nome, dw, dh, _ceu_key(sky))
    pm = _NO_DISP.get(key)
    if pm is None:
        pm = QPixmap(dw, dh)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        q.scale(s, s)
        q.translate(-PALCO.left(), -PALCO.top())
        q.drawPixmap(camada_rect(), camada, QRectF(camada.rect()))
        if nome == "fundo":
            q.fillRect(PALCO, _veu(*VEU_FUNDO))
        q.end()
        if len(_NO_DISP) > 5:
            _NO_DISP.clear()
        _NO_DISP[key] = pm
    return pm


_NO_DISP: dict[tuple, QPixmap] = {}


def composto(s: float, sky=None) -> QPixmap | None:
    """Fundo + frente compostos no tamanho do palco em pixels do dispositivo: as duas camadas já no
    dispositivo (``_no_dispositivo``), coladas 1:1. Quem repinta um pedaço (``repor_fundo`` +
    ``repor_frente``) faz as mesmas operações e chega nos mesmos pixels. Não é memorizado: o
    ``MainScreen`` guarda a tela estática inteira."""
    fundo, frente = _no_dispositivo(s, sky, "fundo"), _no_dispositivo(s, sky, "frente")
    if fundo is None and frente is None:
        return None
    base = fundo if fundo is not None else frente
    pm = QPixmap(base.size())
    pm.fill(Qt.GlobalColor.transparent)
    q = QPainter(pm)
    for camada in (fundo, frente):
        if camada is not None:
            q.drawPixmap(0, 0, camada)
    q.end()
    return pm


def origem_dispositivo(s: float) -> QPoint:
    """Canto do palco em pixels inteiros do dispositivo: as camadas são coladas 1:1 nele (sem
    reamostrar; em 2560 o palco começa em y = 165,33, e reamostrar ali muda pixels)."""
    return QPoint(round(PALCO.left() * s), round(PALCO.top() * s))


def _colar(p: QPainter, pm: QPixmap, rect: QRectF | None, substituir: bool = False) -> None:
    """Cola ``pm`` (camada no dispositivo) 1:1 na origem do palco, só dentro de ``rect`` (base
    1920). O painter vem na base 1920 escalado; a escala e o recorte saem da transformação dele."""
    t = p.worldTransform()
    s = t.m11() or 1.0
    p.save()
    if rect is not None:
        p.setClipRect(rect, Qt.ClipOperation.IntersectClip)
    p.resetTransform()
    if substituir:
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    o = origem_dispositivo(s)
    p.drawPixmap(QPoint(o.x() + round(t.dx()), o.y() + round(t.dy())), pm)
    p.restore()


def paint_camadas(p: QPainter, s: float, fallback: str = "#140c29", sky=None) -> None:
    """As duas camadas no palco (painter na base 1920; ``s`` = escala para o dispositivo)."""
    pm = composto(s, sky)
    if pm is None:  # sem as artes (instalação incompleta): o palco fica na cor do fundo
        from .theme import color
        p.fillRect(PALCO, color(fallback))
        return
    _colar(p, pm, None)


def veu_fundo(c: QColor) -> QColor:
    """A cor ``c`` como ela sai no fundo do palco (sob o ``VEU_FUNDO``): para quem desenha na camada
    "fundo" (janelas, nuvens): o que vai por cima do cache tem de vir já com o véu."""
    v, a = QColor(VEU_FUNDO[0]), VEU_FUNDO[1]
    return QColor(round(c.red() * (1 - a) + v.red() * a), round(c.green() * (1 - a) + v.green() * a),
                  round(c.blue() * (1 - a) + v.blue() * a), c.alpha())


def repor_fundo(p: QPainter, rect: QRectF, sky=None) -> None:
    """Repõe só o fundo (com véu e hora) dentro de ``rect`` (base 1920), cobrindo o que havia: o
    palco faz isso antes de um elemento da camada "fundo" desenhar."""
    pm = _no_dispositivo(p.worldTransform().m11() or 1.0, sky, "fundo")
    if pm is not None:
        _colar(p, pm, rect, substituir=True)


def repor_frente(p: QPainter, rect: QRectF, sky=None) -> None:
    """Põe a frente (com véu e hora) por cima, dentro de ``rect`` (base 1920): depois de um
    elemento da camada "fundo", para a ponte continuar na frente dele. Fica idêntico ao cache
    quando o que está embaixo é o fundo (``repor_fundo``) mais o elemento."""
    pm = _no_dispositivo(p.worldTransform().m11() or 1.0, sky, "frente")
    if pm is not None:
        _colar(p, pm, rect)


def clip_palco(cards: list[QRectF]) -> QPainterPath:
    """Palco menos os cards (base 1920): o sprite nunca passa por cima de um painel."""
    path = QPainterPath()
    path.addRect(PALCO)
    for r in cards:
        sub = QPainterPath()
        sub.addRect(r)
        path = path.subtracted(sub)
    return path


# ---------------------------------------------------------------- o sprite (condessa_ator.py)


class Ator(Protocol):
    """O que o palco espera do sprite da Condessa (``condessa_ator.CondessaAtor``)."""

    def tick(self, mono: float) -> tuple[bool, float]:
        """Avança a animação: (mudou desde a última pintura, próximo prazo em ``time.monotonic``)."""

    def rects(self) -> list[QRectF]:
        """Áreas (base 1920) a repintar quando mudou: onde o sprite estava e onde está agora."""

    def paint(self, p: QPainter, mono: float) -> None:
        """Desenha o quadro atual (painter na base 1920, já recortado ao palco sem os cards)."""


class Elemento(Protocol):
    """Uma parte viva do cenário (``cenario_*.py``): pétalas, janelas, lanterna, estandarte etc.

    ``camada`` diz onde ele entra na pintura do palco:

    - ``"fundo"``: atrás da ponte (céu, lua, nuvens, janelas). Pinta por cima do cache com as cores
      já sob o véu (``veu_fundo``) e o palco repõe a frente por cima dos seus ``rects``
      (``repor_frente``), então ele pode desenhar à vontade dentro deles;
    - ``"frente"``: nos objetos da ponte (lanterna, tela do computador, estandarte, plantas), depois
      do "fundo" e antes da Condessa. Quem mexe uma peça (balanço) repinta o que fica atrás dela;
    - ``"cima"``: na frente de tudo, inclusive da Condessa (pétalas, vagalumes).

    ``plano`` (opcional, só no santuário; SDD ``santuario-vivo`` V0): ``"ambiente"`` (o padrão quando
    falta: anda com o chão no parallax) ou ``"molduras"`` (parado). ``rects`` ficam sempre no plano dele.

    Tudo em coordenadas da base 1920; o painter já vem recortado ao palco menos os cards. O
    elemento desenha em escala inteira do pixel da arte (sem suavizar) e, para custar pouco, só
    pede repintura (``tick`` → ``mudou``) quando algo visível muda, com ``rects`` pequenos."""

    camada: str

    def tick(self, mono: float, sky) -> tuple[bool, float]:
        """Avança: (mudou desde a última pintura, próximo prazo em ``time.monotonic``). ``sky``:
        o ``sky.Sky`` da hora (pode ser ``None``)."""

    def rects(self) -> list[QRectF]:
        """Áreas (base 1920) que ele ocupa agora e, se mudou, as que ocupava antes."""

    def paint(self, p: QPainter, mono: float, sky) -> None:
        """Desenha o estado atual (painter na base 1920)."""


# módulos do cenário, cada um com ``criar() -> list[Elemento]`` (opcionais: faltando ou com erro,
# o palco segue sem eles). A ordem é a de pintura dentro de cada camada.
CENARIO = ("cenario_ceu", "cenario_vento", "cenario_luzes", "cenario_particulas")
_MODS: dict[str, object | None] = {}


def cenario_mod(nome: str):
    if nome not in _MODS:
        import importlib
        import logging
        try:
            _MODS[nome] = importlib.import_module(f"{__package__}.{nome}")
        except ModuleNotFoundError as e:
            if e.name != f"{__package__}.{nome}":
                logging.getLogger(__name__).exception("cenário %s não carregou", nome)
            _MODS[nome] = None
        except Exception:  # noqa: BLE001 - um elemento quebrado não pode derrubar o HUD
            logging.getLogger(__name__).exception("cenário %s não carregou", nome)
            _MODS[nome] = None
    return _MODS[nome]


def criar_elementos() -> list[Elemento]:
    import logging
    out: list[Elemento] = []
    for nome in CENARIO:
        mod = cenario_mod(nome)
        if mod is None or not hasattr(mod, "criar"):
            continue
        try:
            out += list(mod.criar())
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).exception("cenário %s: criar() falhou", nome)
    return out


CAMADAS_VIVAS = ("fundo", "frente", "cima")


class Palco:
    """Estado vivo do palco: os elementos do cenário (``cenario_*.py``) e o ator (a Condessa).

    ``rects()`` = tudo o que é vivo (o grupo "scene" da tela: quem repinta por cima dele, como o
    balão, também o redesenha); ``sujos()`` = só o que mudou no último ``tick``."""

    def __init__(self, elementos: list[Elemento] | None = None) -> None:
        self._ator: Ator | None = None
        self._do_ator: list[Elemento] = []  # elementos que vieram com o ator (fogueira, parapeito, gata)
        self.sky = None  # o ``sky.Sky`` da hora; o ``MainScreen`` atualiza
        self.elementos: list[Elemento] = criar_elementos() if elementos is None else list(elementos)
        self._sujos: list[QRectF] = []

    @property
    def ator(self) -> Ator | None:
        return self._ator

    @ator.setter
    def ator(self, ator: Ator | None) -> None:
        """Liga o ator; os elementos que ele traz (``ator.elementos()``, se houver: os pontos da
        Condessa, ``condessa_pontos``) entram no fim da lista do cenário, e os do ator antigo saem."""
        self.elementos = [e for e in self.elementos if not any(e is x for x in self._do_ator)]
        self._ator = ator
        self._do_ator = []
        fn = getattr(ator, "elementos", None)
        if callable(fn):
            try:
                self._do_ator = list(fn())
            except Exception:  # noqa: BLE001
                import logging
                logging.getLogger(__name__).exception("palco: elementos do ator falharam")
        self.elementos += self._do_ator

    def rects(self) -> list[QRectF]:
        out = list(self.ator.rects()) if self.ator is not None else []
        for e in self.elementos:
            out += e.rects()
        return out

    def sujos(self) -> list[QRectF]:
        return list(self._sujos)

    def tick(self, mono: float) -> tuple[bool, float]:
        mudou, prazo, sujos = False, mono + 1.0, []
        if self.ator is not None:
            m, prazo = self.ator.tick(mono)
            if m:
                mudou = True
                sujos += self.ator.rects()
        for e in list(self.elementos):
            try:
                m, nxt = e.tick(mono, self.sky)
            except Exception:  # noqa: BLE001
                import logging
                logging.getLogger(__name__).exception("cenário: tick de %r falhou; removido", e)
                self.elementos.remove(e)
                continue
            prazo = min(prazo, nxt)
            if m:
                mudou = True
                sujos += e.rects()
        self._sujos = sujos
        return mudou, prazo

    def paint(self, p: QPainter, mono: float, clip: QPainterPath) -> None:
        if self.ator is None and not self.elementos:
            return
        if self.ator is not None and hasattr(self.ator, "cobertura"):
            self.ator.cobertura = clip  # o ator sabe o que os cards escondem (passar por trás deles)
        p.save()
        p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        janela = p.clipBoundingRect()

        def toca(e: Elemento) -> bool:
            return any(r.intersects(janela) for r in e.rects())

        fundo = [e for e in self.elementos if e.camada == "fundo" and toca(e)]
        for e in fundo:  # o cache já tem a ponte: volta ao fundo puro nesses retângulos
            for r in e.rects():
                repor_fundo(p, r, self.sky)
        for e in fundo:
            e.paint(p, mono, self.sky)
        for e in fundo:  # a ponte continua na frente do que está atrás dela
            for r in e.rects():
                repor_frente(p, r, self.sky)
        for e in self.elementos:
            if e.camada == "frente" and toca(e):
                e.paint(p, mono, self.sky)
        if self.ator is not None and any(r.intersects(janela) for r in self.ator.rects()):
            self.ator.paint(p, mono)
        for e in self.elementos:
            if e.camada == "cima" and toca(e):
                e.paint(p, mono, self.sky)
        p.restore()


__all__ = [
    "ATOR_AREA",
    "Ator",
    "BALAO",
    "B_ATOR",
    "B_BALAO",
    "B_PALCO",
    "CENARIO",
    "CROP_SRC",
    "Elemento",
    "PALCO",
    "Palco",
    "STORE_SCALE",
    "camada_graduada",
    "camada_rect",
    "camadas_ok",
    "clip_palco",
    "composto",
    "paint_camadas",
    "repor_frente",
    "repor_fundo",
    "origem_dispositivo",
    "veu_fundo",
]

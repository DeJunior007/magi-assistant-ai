"""O balão dela no santuário (2026-12-03): pixel roxo, segue a cabeça, vivo no ritmo da voz.

- **O que mostra**: a fala (páginas de ``LINHAS`` linhas, palavra por palavra com a voz, letra a letra sem
  ela, na hora que a ``SpeechCaption`` diz), o "pensando" (três pontos em onda e bolinhas no lugar do rabo) ou
  o "ouvindo" (barras azul-gelo). O momento dela vai numa abinha na borda de cima. Calada, nada: depois da
  fala o balão espera ``leitura_s`` e se recolhe.
- **Onde fica**: acima da cabeça; sem espaço em cima, do lado livre (``lugar``). Desliza atrás dela em passos
  inteiros e nunca cobre o rosto (``afastar``); trocar de lado é fechar de um e abrir do outro. Parado, não há
  quadro nenhum.
- **Como anda**: ``alimentar`` diz o que ela quer mostrar, ``avancar`` o leva até ``mono`` e devolve se algum
  pixel mudou; ``prazo`` é o próximo quadro (``inf`` = parado). Abrir e fechar: ``FPS``; deslizar:
  ``FPS_DESLIZA``; enfeites: ``FPS_ENFEITE``.

Tudo em px do dispositivo, em células de ``cel`` px (5 em QHD), sem reamostrar nada. Letra de 26 px em QHD.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QColor, QFontMetrics, QPainter

from . import fonts
from . import santuario_layout as L
from . import santuario_textos as ST

AREA = (800, 180, 1200, 800)  # px QHD (x, y, w, h): o quarto, onde o balão pode ficar
LINHAS = 3
LARG = 100  # células de texto por linha
PAD = 4  # células entre a borda e o texto
ABA = 6  # células que a abinha do momento sobe acima do corpo
MARGEM = 9  # células em volta do corpo que o rabo, a sombra e as partículas podem usar
FPS = 30.0
FPS_DESLIZA = 20.0
FPS_ENFEITE = 8.0
ABRIR = ((0.0, .30), (.05, .62), (.10, 1.06), (.17, 1.0))  # (s, tamanho): abre com um passo a mais
ABRIR_S = .22
FECHAR = ((0.0, .80), (.05, .50), (.10, .22))
FECHAR_S = .15
TCHAM_S = .45  # as faíscas da abertura
POP_S = .07  # a palavra nova nasce uma célula acima
TAU_S = .10  # o deslizar: 63% do caminho a cada TAU_S
FOLGA_MOVE = 2.5  # células: a cabeça balança no idle; o balão só sai do lugar por mais que isso
PARADA_S = .35  # seguindo, a cabeça tem de ficar parada isso tudo para o balão travar de novo
LEITURA_S = (4.0, .05, 12.0)  # depois da fala: mínimo, por letra, máximo
RODA_S = 6.0  # a página escolhida na roda do mouse volta sozinha
HUMORES = ((.5, "radiante"), (.25, "contente"), (-.35, "neutra"))

FUNDO, LUZ, FORA, TEXTO, ROTULO = "#1c1038", "#2c1c54", "#0b0620", "#f4f2fb", "#b8b4d8"
#: borda e palavra de agora, por humor e por estado
CORES = {"neutra": ("#b8a0e8", "#f7c3e4"), "contente": ("#f0b8dc", "#ffd9ec"),
         "radiante": ("#ffc9a8", "#ffe6c8"), "emburrada": ("#8fb4e0", "#cfe6ff"),
         "ouvindo": ("#a2dbff", "#d8f1ff"), "pensando": ("#c690db", "#ecd2f7")}
CORACAO = (".X.X.", "XXXXX", "XXXXX", ".XXX.", "..X..")
BRILHO = ("..X..", "..X..", "XXXXX", "..X..", "..X..")
PONTO = (".X.", "XXX", ".X.")
BRAVA = ("..X.X..", "..X.X..", "XX...XX", ".......", "XX...XX", "..X.X..", "..X.X..")
PARTICULAS = {"neutra": (PONTO, "#ecd2f7"), "contente": (CORACAO, "#f7c3e4"), "radiante": (BRILHO, "#ffe6c8")}

Ret = tuple[float, float, float, float]


# ------------------------------------------------------------------ geometria pura


def _preso(v: float, lo: float, hi: float) -> float:
    return max(lo, min(v, max(lo, hi)))


def lugar(cabeca: Ret, tam: tuple[float, float], area: Ret, cel: float, lado: str | None = None,
          ) -> tuple[float, float, str]:
    """(x, y, lado) do corpo de tamanho ``tam`` para a ``cabeca`` (x, y, w, h): "cima" quando cabe; senão
    "dir" ou "esq". ``lado`` é o de agora: entre os dois de lado, ele fica enquanto couber (sem vaivém)."""
    cx, cy, cw, ch = cabeca
    w, h = tam
    ax, ay, aw, ah = area
    topo, baixo = ay + ABA * cel, ay + ah - h
    y = cy - 8 * cel - h
    folga = 0.0 if lado == "cima" else 2 * cel  # voltar para cima pede um pouco mais de espaço
    if y >= topo + folga:
        return _preso(cx + cw / 2 - w / 2, ax, ax + aw - w), y, "cima"
    y = _preso(cy + ch * .6 - h / 2, topo, baixo)
    dir_, esq = cx + cw + 12 * cel, cx - 12 * cel - w
    cabe = {"dir": dir_ + w <= ax + aw, "esq": esq >= ax}
    if lado in cabe and cabe[lado]:
        escolha = lado
    elif cabe["dir"] or not cabe["esq"]:
        escolha = "dir"
    else:
        escolha = "esq"
    return (_preso(dir_, ax, ax + aw - w) if escolha == "dir" else _preso(esq, ax, ax + aw - w)), y, escolha


def afastar(r: Ret, cabeca: Ret, lado: str, cel: float) -> tuple[float, float]:
    """(x, y) de ``r`` empurrado para fora da cabeça (com 2 células de folga), para o ``lado`` dele."""
    x, y, w, h = r
    cx, cy, cw, ch = (cabeca[0] - 2 * cel, cabeca[1] - 2 * cel, cabeca[2] + 4 * cel, cabeca[3] + 4 * cel)
    if x + w <= cx or x >= cx + cw or y + h <= cy or y >= cy + ch:
        return x, y
    if lado == "cima":
        return x, cy - h
    return (cx + cw, y) if lado == "dir" else (cx - w, y)


def leitura_s(texto: str) -> float:
    lo, por, hi = LEITURA_S
    return max(lo, min(hi, por * len(texto)))


def humor_de(animo: float | None) -> str:
    if animo is None:
        return "neutra"
    return next((n for lim, n in HUMORES if animo >= lim), "emburrada")


def _fase(tabela: tuple[tuple[float, float], ...], t: float) -> float:
    return [v for s, v in tabela if t >= s - 1e-6 or s == 0.0][-1]


# ------------------------------------------------------------------ o texto


@dataclass(frozen=True)
class Folha:
    """O texto quebrado: ``linhas`` de palavras e quantas palavras há antes de cada uma."""

    linhas: tuple[tuple[str, ...], ...]
    antes: tuple[int, ...]
    largura: int  # px da linha mais comprida

    @property
    def paginas(self) -> int:
        return max(1, math.ceil(len(self.linhas) / LINHAS))

    def pagina_de(self, palavra: int) -> int:
        """A página em que a palavra ``palavra`` (a partir de 0) está."""
        i = max((i for i, n in enumerate(self.antes) if n <= palavra), default=0)
        return i // LINHAS


def folha(texto: str, fm: QFontMetrics, larg: int) -> Folha:
    from .tela_santuario import quebrar

    linhas = tuple(tuple(x.split()) for x in quebrar(texto, fm, larg))
    antes, n = [], 0
    for x in linhas:
        antes.append(n)
        n += len(x)
    return Folha(linhas, tuple(antes), max((fm.horizontalAdvance(" ".join(x)) for x in linhas), default=0))


def continua(inteira: str, dita: str) -> bool:
    """``inteira`` começa com ``dita`` (por palavras; a última pode estar no meio)."""
    a, b = inteira.split(), dita.split()
    n = len(b)
    return n == 0 or n <= len(a) and a[:n - 1] == b[:-1] and a[n - 1].startswith(b[-1])


# ------------------------------------------------------------------ o balão


class Balao:
    def __init__(self) -> None:
        self.larg = 2560
        self.desl = (0, 0)  # o deslocamento do plano do ambiente: o balão anda junto com ela
        self.tipo: str | None = None  # "texto" | "pensando" | "ouvindo"; None = não quer aparecer
        self.desenho = ""  # o tipo do que está desenhado (fica enquanto fecha)
        self.humor, self.momento = "neutra", ""
        self.ditas = 0  # palavras já ditas da folha
        self.letras = 0  # quantas letras da última já apareceram
        self.texto = ""
        self._folha = Folha((), (), 0)
        self._chave_folha: tuple = ()
        self.fase: str | None = None  # None | "abrindo" | "aberto" | "fechando"
        self._desde = 0.0
        self._tcham = -1e9
        self._palavra_em = -1e9
        self._por_letra = False  # a última mudança foi só uma letra a mais na mesma palavra
        self._pagina: tuple[int, float] | None = None  # a da roda do mouse: (página, até quando)
        self._virou = -1e9
        self._pag_vista = 0
        self.cabeca: Ret | None = None  # px do dispositivo
        self.lado = "cima"
        self._alvo: tuple[float, float] | None = None
        self._pos = (0.0, 0.0)
        self._tam = (0.0, 0.0)
        self._seguindo = False
        self._mexeu_em = -1e9
        self._cab_alvo: Ret | None = None  # a cabeça de quando o alvo foi escolhido
        self.mono: float | None = None
        self._chave: tuple = (None,)
        self._saltar = False  # fecha de um lado e abre do outro

    # ---------------------------------------------------------------- medidas

    @property
    def cel(self) -> int:
        return max(2, round(self.larg * 5 / 2560))

    @property
    def pf(self) -> int:
        return L.px_fonte(2, self.larg)

    @property
    def lh(self) -> int:
        return round(self.pf * 34 / 26)

    def area(self) -> Ret:
        k = self.larg / 2560
        return AREA[0] * k, AREA[1] * k, AREA[2] * k, AREA[3] * k

    def _quer_tam(self) -> tuple[int, int]:
        c = self.cel
        aba = 0
        if self.momento:
            aba = QFontMetrics(fonts.font("pixel", self.pf)).horizontalAdvance(self.rotulo) + 12 * c
        if self.desenho == "texto":
            w = math.ceil(self._folha.largura / c) * c + 2 * PAD * c
            n = min(LINHAS, max(1, len(self._folha.linhas)))
            h = n * self.lh + (2 * PAD - 1) * c + (2 * c if self._folha.paginas > 1 else 0)
        else:
            w, h = 30 * c, 12 * c
        return max(w, math.ceil(aba / c) * c, 16 * c), math.ceil(h / c) * c

    @property
    def rotulo(self) -> str:
        return f"◆ {self.momento}" if self.momento else ""

    # ---------------------------------------------------------------- o que mostrar

    def alimentar(self, tipo: str | None, texto: str, inteira: str, animo: float | None, momento: str,
                  mono: float) -> None:
        """``texto``: o já dito; ``inteira``: a fala toda, se já se sabe (a quebra e o tamanho saem dela)."""
        if mono > (self.mono or 0.0) + 2.0 and self.fase in ("abrindo", "fechando"):
            self._desde = -1e9  # a tela ficou escondida no meio do caminho
        if tipo is None:
            if self.tipo is not None:
                self.tipo = None
                if self.fase in ("abrindo", "aberto"):
                    self.fase, self._desde = "fechando", mono
            return
        novo = self.fase is None or self.fase == "fechando" and not self._saltar
        trocou = not novo and tipo != self.desenho
        self.tipo = self.desenho = tipo
        self.humor = humor_de(animo)
        self.momento = ST.limpar(momento.upper()) if momento else ""
        if tipo == "texto":
            texto = " ".join(ST.limpar(texto).split())
            base = " ".join(ST.limpar(inteira).split())
            if not continua(base, texto):
                base = texto
            chave = (base, self.larg)
            if chave != self._chave_folha:
                self._chave_folha = chave
                self._folha = folha(base, QFontMetrics(fonts.font("pixel", self.pf)), LARG * self.cel)
            n = sum(len(x) for x in self._folha.linhas) if texto == base else len(texto.split())
            letras = len(texto.split()[-1]) if texto else 0  # da última palavra: ela pode vir letra a letra
            if n != self.ditas or letras != self.letras or not continua(texto, self.texto):
                self._palavra_em, self._por_letra = mono, n == self.ditas and letras != self.letras
                if self._folha.linhas:
                    p = self._folha.pagina_de(max(0, n - 1))
                    if p != self._pag_vista:
                        self._pag_vista, self._virou = p, mono
            self.ditas, self.letras, self.texto = n, letras, texto
        if novo:
            self.fase, self._desde, self._tcham = "abrindo", mono, mono
            self._alvo = None
            self._tam = self._quer_tam()
        elif trocou:
            self._tcham = mono

    def roda(self, linhas: float, mono: float) -> bool:
        """A roda do mouse: ``linhas`` > 0 volta uma página."""
        if self.desenho != "texto" or self.fase != "aberto" or self._folha.paginas < 2:
            return False
        ultima = self._folha.pagina_de(max(0, self.ditas - 1))
        p = max(0, min(ultima, self.pagina(mono) - (1 if linhas > 0 else -1)))
        if p == self.pagina(mono):
            return False
        self._pagina = (p, mono + RODA_S) if p != ultima else None
        return True

    def lendo(self, mono: float) -> bool:
        """Ele está numa página para trás pela roda do mouse."""
        return self._pagina is not None and mono < self._pagina[1]

    def pagina(self, mono: float) -> int:
        if self.lendo(mono):
            return self._pagina[0]
        return self._folha.pagina_de(max(0, self.ditas - 1)) if self._folha.linhas else 0

    # ---------------------------------------------------------------- o tempo

    @property
    def vivo(self) -> bool:
        return self.fase is not None

    def pronto(self) -> None:
        """Aberto e no lugar, sem animação (prévia de um quadro só)."""
        if self.fase == "abrindo":
            self.fase = "aberto"
        self._tcham = self._palavra_em = self._virou = -1e9
        self._alvo = None
        self._tam = self._quer_tam() if self.vivo else self._tam
        self._por_no_lugar(self.mono or 0.0, 0.0)
        self._chave = self._calcula_chave(self.mono or 0.0)

    def avancar(self, cabeca: Ret | None, mono: float) -> bool:
        """Leva o balão até ``mono`` com a cabeça dela em ``cabeca`` (px do dispositivo). True = repintar."""
        dt = 0.0 if self.mono is None else max(0.0, min(.2, mono - self.mono))
        self.mono = mono
        if cabeca is not None:
            self.cabeca = cabeca
        if self.fase == "abrindo" and mono - self._desde >= ABRIR_S:
            self.fase = "aberto"
        elif self.fase == "fechando" and mono - self._desde >= FECHAR_S:
            self.fase = None
            if self._saltar and self.tipo is not None:  # do outro lado
                self.fase, self._desde, self._tcham, self._alvo = "abrindo", mono, mono, None
            self._saltar = False
        if self.vivo:
            self._por_no_lugar(mono, dt)
        chave = self._calcula_chave(mono)
        mudou, self._chave = chave != self._chave, chave
        return mudou

    def _por_no_lugar(self, mono: float, dt: float) -> None:
        quer = self._quer_tam()
        c = self.cel
        a = 1 - math.exp(-dt / TAU_S)
        self._tam = tuple(q if abs(q - v) < c / 2 else v + (q - v) * a
                          for v, q in zip(self._tam, quer, strict=True))
        cab = self.cabeca
        if cab is None:  # sem ator: em cima do meio do quarto
            ax, ay, aw, ah = self.area()
            cab = (ax + aw * .45, ay + ah * .7, 20.0 * c, 20.0 * c)
        velha = self._cab_alvo
        longe = velha is None or max(abs(velha[0] - cab[0]), abs(velha[1] - cab[1])) > FOLGA_MOVE * c
        if longe:
            self._mexeu_em = mono
            self._cab_alvo = cab
        self._seguindo = mono - self._mexeu_em < PARADA_S
        if self._cab_alvo is None:
            self._cab_alvo = cab
        de_agora = self.lado if self._alvo is not None else None
        x, y, lado = lugar(self._cab_alvo, quer, self.area(), c, de_agora)
        if self._alvo is None:
            self.lado, self._pos, self._tam = lado, (x, y), quer
        elif lado != self.lado and self.fase in ("abrindo", "aberto"):
            if self._saltar is False:
                self._saltar, self.fase, self._desde = True, "fechando", mono
        if self.fase == "fechando":  # fecha onde está, mas sem esperar a cabeça entrar embaixo
            self._pos = afastar((*self._pos, *self._tam), cab, self.lado, c)
            return
        self._alvo = (x, y)
        px, py = (q if abs(q - v) < 1 else v + (q - v) * a for v, q in zip(self._pos, (x, y), strict=True))
        self._pos = afastar((px, py, *self._tam), cab, self.lado, c)

    def _deslizando(self) -> bool:
        if self._alvo is None or self.fase not in ("abrindo", "aberto"):
            return False
        longe = any(abs(a - b) >= 1 for a, b in zip(self._pos, self._alvo, strict=True))
        return longe and not self._encostado()

    def _encostado(self) -> bool:
        """Parado pelo empurrão de ``afastar``, sem chegar ao alvo."""
        if self.cabeca is None or self._alvo is None:
            return False
        r = (*self._alvo, *self._tam)
        return afastar(r, self.cabeca, self.lado, self.cel) != self._alvo

    def _crescendo(self) -> bool:
        return any(abs(a - b) >= 1 for a, b in zip(self._tam, self._quer_tam(), strict=True))

    def _enfeitado(self, mono: float) -> bool:
        """Há enfeite se mexendo (pensando, ouvindo, as partículas do humor enquanto ela fala)."""
        return self.desenho in ("pensando", "ouvindo") or self._falando(mono) and self.humor != "neutra"

    def _falando(self, mono: float) -> bool:
        return self.desenho == "texto" and mono - self._palavra_em < 1.5

    def prazo(self, mono: float) -> float:
        """Quando o próximo quadro muda (``inf`` = parado)."""
        if not self.vivo:
            return math.inf
        if self.fase != "aberto":
            return mono + 1 / FPS
        if self._deslizando() or self._crescendo():
            return mono + 1 / FPS_DESLIZA
        ps = []
        if mono - self._tcham < TCHAM_S:
            ps.append(mono + 1 / 15)
        if self._seguindo:
            ps.append(mono + 1 / 15)
        if mono - self._palavra_em < POP_S:
            ps.append(self._palavra_em + POP_S + .001)
        if mono - self._virou < POP_S:
            ps.append(self._virou + POP_S + .001)
        if self._enfeitado(mono):
            ps.append((math.floor(mono * FPS_ENFEITE + 1e-6) + 1) / FPS_ENFEITE)
        elif self._falando(mono):  # a cor da última palavra volta ao normal
            ps.append(self._palavra_em + 1.5)
        if self.lendo(mono):
            ps.append(self._pagina[1])
        return max(mono + 1 / FPS, min(ps)) if ps else math.inf

    # ---------------------------------------------------------------- o quadro

    def corpo(self) -> QRect:
        """O corpo no tamanho e lugar de agora (sem a escala de abrir e fechar), em px do dispositivo."""
        c = self.cel
        w, h = (math.ceil(v / c) * c for v in self._tam)
        return QRect(round(self._pos[0]) + self.desl[0], round(self._pos[1]) + self.desl[1], w, h)

    def toda(self) -> QRect:
        """Tudo o que o balão pode pintar: corpo, sombra, abinha, rabo, partículas."""
        m = MARGEM * self.cel
        r = self.corpo().adjusted(-m, -m, m, m)
        return r if self.lado == "cima" else r.adjusted(-3 * self.cel, 0, 3 * self.cel, 0)

    def _escala(self, mono: float) -> float:
        if self.fase == "abrindo":
            return _fase(ABRIR, mono - self._desde)
        if self.fase == "fechando":
            return _fase(FECHAR, mono - self._desde)
        return 1.0

    def _ponta(self) -> tuple[int, int]:
        """Para onde o rabo aponta: o alto da cabeça (balão em cima) ou a boca (de lado)."""
        r = self.corpo()
        if self.cabeca is None:
            return r.center().x(), r.bottom() + 8 * self.cel
        x, y, w, h = self.cabeca
        c = self.cel
        y += 0 if self.lado == "cima" else h * .9
        return round((x + w / 2) / c) * c + self.desl[0], round(y / c) * c + self.desl[1]

    def _calcula_chave(self, mono: float) -> tuple:
        if not self.vivo:
            return (None,)
        r = self.corpo()
        tcham = int((mono - self._tcham) * 15) if mono - self._tcham < TCHAM_S else -1
        return (r.x(), r.y(), r.width(), r.height(), self.lado, self._ponta(), self._escala(mono),
                self.desenho, self.humor, self.momento, self._chave_folha, self.ditas, self.letras,
                self.pagina(mono),
                mono - self._palavra_em < POP_S, mono - self._virou < POP_S, self._falando(mono), tcham,
                math.floor(mono * FPS_ENFEITE + 1e-6) if self._enfeitado(mono) else 0)

    def chave(self) -> tuple:
        return self._chave

    # ---------------------------------------------------------------- pintura

    def pintar(self, p: QPainter) -> None:
        """Em px do dispositivo, no estado do último ``avancar``."""
        mono = self.mono or 0.0
        if not self.vivo:
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        c, r, k = self.cel, self.corpo(), self._escala(mono)
        cheio = k >= 1.0 and self.fase != "fechando"
        if k != 1.0:  # cresce a partir do lado dela
            w, h = max(6 * c, round(r.width() * k / c) * c), max(5 * c, round(r.height() * k / c) * c)
            x = r.center().x() - w // 2
            if self.lado == "dir":
                x = r.x()
            elif self.lado == "esq":
                x = r.right() + 1 - w
            y = r.bottom() + 1 - h if self.lado == "cima" else r.center().y() - h // 2
            r = QRect(x, y, w, h)
        borda, agora = CORES[self.desenho if self.desenho in CORES else self.humor]
        if mono - self._tcham < .10:
            borda = TEXTO
        pensa = self.desenho == "pensando"
        rabo = not pensa and k >= .5  # pequenininho, ainda é só um botão
        n = 3 if pensa else 2
        p.setOpacity(.35)
        _caixa(p, r.translated(c, 2 * c), "#000000", n, c)
        p.setOpacity(1.0)
        _caixa(p, r.adjusted(-c, -c, c, c), FORA, n, c)
        if rabo:
            self._rabo(p, r, FORA, 1)
        _caixa(p, r, borda, n, c)
        if rabo:
            self._rabo(p, r, borda, 0)
        _caixa(p, r.adjusted(c, c, -c, -c), FUNDO, n - 1, c)
        if rabo:
            self._rabo(p, r, FUNDO, -1)
        elif pensa and cheio:
            self._bolinhas(p, r, borda, mono)
        p.fillRect(QRect(r.x() + 3 * c, r.y() + c, r.width() - 6 * c, max(1, c // 2)), QColor(LUZ))
        if self.desenho == "texto" and self.humor == "emburrada":
            self._espinhos(p, r, borda)
        if cheio:
            if self.momento:
                self._abinha(p, r, borda)
            if pensa:
                self._pontos(p, r, borda, agora, mono)
            elif self.desenho == "ouvindo":
                self._barras(p, r, borda, agora, mono)
            else:
                self._fala(p, r, agora, mono)
        self._faiscas(p, r, mono)
        p.restore()

    def _rabo(self, p: QPainter, r: QRect, cor: str, g: int) -> None:
        """A pontinha em degraus até perto dela. ``g``: 1 contorno de fora, 0 borda, −1 miolo."""
        c, n, q = self.cel, 5, QColor(cor)
        ax, ay = self._ponta()
        if self.lado == "cima":
            lo, hi = r.x() + 6 * c, r.right() - 6 * c
            x0 = max(lo, min(ax, hi)) if lo < hi else r.center().x()
            pende = max(-1, min(1, round((ax - x0) / (12 * c))))
            for i in range(n - 1 if g < 0 else n):
                w = (n - i + 1 + 2 * g) * c
                if w <= 0:
                    continue
                y = r.bottom() + 1 + (i - (1 if g < 0 else 0)) * c
                h = c * (2 if g > 0 and i == n - 1 else 1)
                p.fillRect(QRect(x0 + pende * i * c - w // 2, y, w, h), q)
            return
        lo, hi = r.y() + 4 * c, r.bottom() - 5 * c
        y0 = max(lo, min(ay, hi)) if lo < hi else r.center().y()
        for i in range(n - 1 if g < 0 else n):
            h = (n - i + 2 * g) * c
            if h <= 0:
                continue
            w = c * (2 if g > 0 and i == n - 1 else 1)
            d = (i - (1 if g < 0 else 0)) * c
            x = r.x() - d - w if self.lado == "dir" else r.right() + 1 + d
            p.fillRect(QRect(x, y0 - h // 2, w, h), q)

    def _bolinhas(self, p: QPainter, r: QRect, borda: str, mono: float) -> None:
        """O rabo do pensamento: duas bolinhas indo para a cabeça, que acendem uma de cada vez."""
        c = self.cel
        ax, ay = self._ponta()
        vez = int(mono * 2) % 2
        for i, (d, n) in enumerate(((2, 3), (6, 2))):
            cor = CORES["pensando"][1] if i == vez else borda
            if self.lado == "cima":
                x0 = max(r.x() + 6 * c, min(ax, r.right() - 6 * c))
                q = QRect(x0 - n * c // 2, r.bottom() + 1 + (d - 1) * c, n * c, n * c)
            else:
                y0 = max(r.y() + 3 * c, min(ay, r.bottom() - 3 * c))
                x = r.x() - (d + n - 1) * c if self.lado == "dir" else r.right() + d * c
                q = QRect(x, y0 - n * c // 2, n * c, n * c)
            _caixa(p, q.adjusted(-c, -c, c, c), FORA, 1, c)
            if n > 2:
                _caixa(p, q, cor, 1, c)
            else:
                p.fillRect(q, QColor(cor))

    def _espinhos(self, p: QPainter, r: QRect, cor: str) -> None:
        c = self.cel
        for x, y, dx, dy in ((r.x(), r.y(), -1, -1), (r.right() + 1, r.y(), 1, -1),
                             (r.x(), r.bottom() + 1, -1, 1), (r.right() + 1, r.bottom() + 1, 1, 1)):
            for i in range(3):
                q = QRect(x + dx * i * c - (c if dx < 0 else 0), y + dy * i * c - (c if dy < 0 else 0), c, c)
                p.fillRect(q, QColor(cor))

    def _abinha(self, p: QPainter, r: QRect, borda: str) -> None:
        c, f = self.cel, fonts.font("pixel", self.pf)
        fm = QFontMetrics(f)
        w = math.ceil((fm.horizontalAdvance(self.rotulo) + 4 * c) / c) * c
        alto = math.ceil((self.pf * 9 / 13 + 3 * c) / c) * c
        q = QRect(r.x() + 3 * c, r.y() + 2 * c - alto, w, alto)
        _caixa(p, q.adjusted(-c, -c, c, c), FORA, 1, c)
        _caixa(p, q, borda, 1, c)
        p.fillRect(q.adjusted(c, c, -c, -c), QColor(LUZ))
        p.setFont(f)
        p.setPen(QColor(ROTULO))
        p.drawText(QPoint(q.x() + 2 * c, self._base(q.y(), q.height())), self.rotulo)

    def _base(self, y: int, h: int) -> int:
        """A linha de base que centra as maiúsculas (9 de 13 pontos) em ``y..y+h``."""
        return y + round((h + 9 * self.pf / L.PX_PONTO) / 2)

    def _pontos(self, p: QPainter, r: QRect, borda: str, agora: str, mono: float) -> None:
        c = self.cel
        x0, y0 = r.center().x() - 5 * c, r.center().y() + (c if self.momento else 0)
        for i in range(3):
            d = round(1.6 * max(0.0, math.sin(mono * 6 - i * .9))) * c
            p.fillRect(QRect(x0 + i * 4 * c, y0 - d, 2 * c, 2 * c), QColor(agora if d else borda))

    def _barras(self, p: QPainter, r: QRect, borda: str, agora: str, mono: float) -> None:
        c = self.cel
        y = r.center().y() + (c if self.momento else 0)
        for i in range(9):
            h = 1 + round(2 * abs(math.sin(mono * 5 + i * 1.3) * math.cos(i * .45 - 1.8 + mono)))
            p.fillRect(QRect(r.center().x() - 9 * c + i * 2 * c, y - h * c, c, 2 * h * c),
                       QColor(agora if h > 2 else borda))

    def _fala(self, p: QPainter, r: QRect, agora: str, mono: float) -> None:
        c, f, fo = self.cel, fonts.font("pixel", self.pf), self._folha
        fm = QFontMetrics(f)
        p.setFont(f)
        pag, espaco = self.pagina(mono), fm.horizontalAdvance(" ")
        pop, falando = mono - self._palavra_em < POP_S, self._falando(mono)
        desce = c if mono - self._virou < POP_S else 0  # a página nova sobe uma célula
        p.save()
        p.setClipRect(r.adjusted(c, c, -c, -c))
        for j in range(LINHAS):
            i = pag * LINHAS + j
            if i >= len(fo.linhas):
                break
            x, y = r.x() + PAD * c, self._base(r.y() + (PAD - 1) * c + j * self.lh, self.lh) + desce
            for k, w in enumerate(fo.linhas[i], fo.antes[i]):
                if k >= self.ditas:
                    break
                ultima = k == self.ditas - 1
                p.setPen(QColor(agora if ultima and falando else TEXTO))
                if ultima and self.letras < len(w) or ultima and self._por_letra:  # só a letra nova sobe
                    feito = w[:max(0, self.letras - 1)]
                    p.drawText(QPoint(x, y), feito)
                    p.drawText(QPoint(x + fm.horizontalAdvance(feito), y - (c if pop else 0)),
                               w[len(feito):self.letras])
                else:
                    p.drawText(QPoint(x, y - (c if ultima and pop else 0)), w)
                x += fm.horizontalAdvance(w) + espaco
        p.restore()
        if fo.paginas > 1:  # as páginas, em pontinhos no canto
            n = min(fo.paginas, 12)
            for i in range(n):
                q = QRect(r.right() + 1 - (4 + 2 * (n - i)) * c, r.bottom() + 1 - 3 * c, c, c)
                p.fillRect(q, QColor(agora if i == min(pag, n - 1) else ROTULO))

    def _faiscas(self, p: QPainter, r: QRect, mono: float) -> None:
        """O "tcham" da abertura e, enquanto ela fala, as partículas do humor."""
        c = self.cel
        px = max(2, round(c * .6))
        t = mono - self._tcham
        if 0 <= t < TCHAM_S and self.fase != "fechando":
            u = int(t * 15) / 15 / TCHAM_S
            sai = round(1 + 4 * u) * c
            p.setOpacity(1.0 if u < .5 else .55)
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1))[:4 if self.momento else 5]:
                x = r.center().x() + dx * (r.width() // 2 + sai) if dx else r.center().x()
                y = r.center().y() + dy * (r.height() // 2 + sai // 2)
                _sprite(p, x - px, y - px, PONTO, TEXTO if u < .4 else "#f7c3e4", px)
            p.setOpacity(1.0)
        if self.fase != "aberto" or self.humor == "neutra" or not self._falando(mono):
            return
        q = math.floor(mono * FPS_ENFEITE + 1e-6)
        if self.humor == "emburrada":
            y = r.y() + (c if q // 2 % 2 else 2 * c)
            _sprite(p, r.right() + 2 * c, y, BRAVA, "#ffb3a8", max(2, round(c * .7)))
            return
        desenho, cor = PARTICULAS[self.humor]
        for i, (fx, fy) in enumerate(((0.0, .7), (1.0, .55), (.62, 0.0), (1.0, .95))):
            u = ((q + i * 3) % 12) / 12  # sobe 5 células e apaga
            x = {0.0: r.x() - 6 * c, 1.0: r.right() + 2 * c}.get(fx, r.x() + round(r.width() * fx))
            y = r.y() - 3 * c if fy == 0.0 else r.y() + round(r.height() * fy)
            p.setOpacity(1.0 if u < .5 else .75 if u < .75 else .4)
            _sprite(p, x, y - round(5 * u) * c, desenho, cor, px)
        p.setOpacity(1.0)


def _caixa(p: QPainter, r: QRect, cor: str, n: int, c: int) -> None:
    """Retângulo com os cantos em ``n`` degraus de célula."""
    q = QColor(cor)
    for i in range(n):
        d = (n - i) * c
        p.fillRect(QRect(r.x() + d, r.y() + i * c, r.width() - 2 * d, c), q)
        p.fillRect(QRect(r.x() + d, r.bottom() + 1 - (i + 1) * c, r.width() - 2 * d, c), q)
    p.fillRect(QRect(r.x(), r.y() + n * c, r.width(), r.height() - 2 * n * c), q)


def _sprite(p: QPainter, x: int, y: int, linhas: tuple[str, ...], cor: str, k: int) -> None:
    q = QColor(cor)
    for j, lin in enumerate(linhas):
        for i, ch in enumerate(lin):
            if ch == "X":
                p.fillRect(QRect(x + i * k, y + j * k, k, k), q)


__all__ = ["AREA", "Balao", "Folha", "afastar", "continua", "folha", "humor_de", "leitura_s", "lugar"]

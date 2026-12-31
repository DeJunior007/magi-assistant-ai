"""A caixa da conversa com escolhas (SDD ``condessa-companhia``, A5): ela fala, o Pedro clica numa opção.

- **O que mostra**: a fala letra a letra (um clique completa) e as opções como teclas em pixel, na linguagem
  do ``santuario_balao``. A última opção é sempre a saída: mais discreta, no ar desde o primeiro quadro e no
  mesmo lugar em toda tela. As outras aparecem quando a fala termina. O X e clicar fora valem "fechar".
- **Onde fica**: em cima dela, do lado livre ou embaixo (``escolher_lugar``), sem cobrir nem o rosto nem o
  corpo e dentro do quarto. Aberta, fica parada; só se ela entrar embaixo a caixa fecha ali e abre noutro
  lugar.
- **Como anda**: ``situar`` diz onde ela está, ``mostrar``/``fechar`` pedem, ``avancar`` leva até ``mono`` e
  devolve se algum pixel mudou, ``area`` é o que mudou e ``prazo`` o próximo quadro (``inf`` = parada).
- **Para as reações** (só na memória, zerados a cada tela): ``pronto_em`` é o instante em que o texto terminou
  de aparecer e ``passou`` são as opções por onde o mouse passou, na ordem.

Tudo em px do dispositivo, em células de ``cel`` px (5 em QHD). Não toca som: ``ao_letra`` é o gancho.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPixmap

from . import fonts
from . import santuario_layout as L
from . import santuario_textos as ST
from .santuario_balao import (
    ABRIR,
    AREA,
    CORES,
    FECHAR,
    FECHAR_S,
    FORA,
    FPS,
    FUNDO,
    LUZ,
    ROTULO,
    TEXTO,
    Ret,
    _caixa,
    _fase,
    _sprite,
    afastar,
    lugar,
)

LARG = 116  # células do corpo com fala; o menu (sem fala) tem a largura das opções
LARG_MENU = 56  # o menor menu
PAD = 5  # células entre a borda e a fala
PAD_OP = 4  # entre a borda e as teclas
LINHAS = 3  # as linhas da fala que o lugar já deixa reservadas
LINHAS_MAX = 5  # mais que isso, corta com reticências
OPCOES = 4  # três e a saída
TECLA = 9  # altura da tecla: 8 da face e 1 da beirada (45 px em QHD)
PASSO = 10  # de uma tecla à outra
FOLGA_SAIDA = 1  # a mais, antes da saída
XIS = 8  # o quadrado do X, montado no canto de cima

ABRE_S = ABRIR[-1][0]  # no tamanho certo, já aberta
LETRAS_S = 45.0
PAUSAS = {",": .07, ";": .10, ":": .10, ".": .16, "!": .16, "?": .16, "…": .22}
SURGE_S = .045  # uma opção depois da outra
TROCA_S = .16  # de uma tela à outra: a escolhida acesa e a caixa no tamanho novo
ACESA_S = .07
INERTE_S = .35  # ao abrir, o resto do duplo clique que abriu não escolhe nada
COMPLETOU_S = .20  # nem o do clique que completou a fala
INVADIU_S = .6  # ela embaixo da caixa isso tudo: abre em outro lugar

#: a borda de cada jeito, nas cores do balão: (borda, realce)
JEITOS = {"rainha": CORES["contente"], "experimento": CORES["ouvindo"], "trilha": CORES["radiante"]}
MENU = ("Conversar", "Só passei pra dar oi", "Nada, esquece")
X_PIXEL = ("X...X", ".X.X.", "..X..", ".X.X.", "X...X")
SETA = ("X..", "XX.", "XXX", "XX.", "X..")


@dataclass(frozen=True)
class Menu:
    """Uma tela só de opções, com os campos da ``Tela`` do motor."""

    opcoes: tuple[str, ...]
    texto: str = ""
    gesto: str | None = None
    jeito: str | None = None
    fim: bool = False


def menu(opcoes: tuple[str, ...] = MENU, jeito: str | None = None) -> Menu:
    """O menu do duplo clique nela: ``caixa.mostrar(menu(), mono)``."""
    return Menu(tuple(opcoes), jeito=jeito)


# ------------------------------------------------------------------ geometria e texto


def _cruza(a: Ret, b: Ret) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _dentro(r: Ret, area: Ret) -> bool:
    return (r[0] >= area[0] and r[1] >= area[1] and r[0] + r[2] <= area[0] + area[2]
            and r[1] + r[3] <= area[1] + area[3])


def escolher_lugar(cabeca: Ret, corpo: Ret, tam: tuple[float, float], area: Ret, cel: float,
                   ) -> tuple[float, float, str]:
    """(x, y, lado) de uma caixa ``tam``: o do balão, com a largura do corpo todo; se cruza com ela ou sai do
    quarto, embaixo dela. ``lado``: "cima", "dir", "esq" ou "baixo"."""
    w, h = tam
    bx, by, bw, bh = corpo
    alvo = (bx, cabeca[1], bw, cabeca[3])
    x, y, lado = lugar(alvo, tam, area, cel)
    if _dentro((x, y, w, h), area) and not _cruza((x, y, w, h), corpo):
        return x, y, lado
    ax, ay, aw, ah = area
    baixo = by + bh + 8 * cel
    if baixo + h <= ay + ah:
        return max(ax, min(bx + bw / 2 - w / 2, ax + aw - w)), baixo, "baixo"
    return *afastar((x, y, w, h), corpo, lado, cel), lado


def quebrar_fala(texto: str, fm: QFontMetrics, larg: int) -> tuple[str, ...]:
    """As linhas da fala: nenhuma começa por pontuação solta, e a última não é uma palavrinha só."""
    from .tela_santuario import quebrar

    linhas = quebrar(texto, fm, larg)
    for i in range(1, len(linhas)):
        primeira = linhas[i].split()[0]
        orfa = i == len(linhas) - 1 and len(linhas[i]) <= 4
        if any(ch.isalnum() for ch in primeira) and not orfa or " " not in linhas[i - 1]:
            continue
        antes, puxada = linhas[i - 1].rsplit(" ", 1)
        nova = f"{puxada} {linhas[i]}"
        if fm.horizontalAdvance(nova) <= larg:
            linhas[i - 1], linhas[i] = antes, nova
    if len(linhas) > LINHAS_MAX:
        ultima = linhas[LINHAS_MAX - 1]
        while ultima and fm.horizontalAdvance(ultima + "…") > larg:
            ultima = ultima[:-1]
        linhas = [*linhas[:LINHAS_MAX - 1], ultima.rstrip(" ,;:.") + "…"]
    return tuple(linhas)


def tempos_da_fala(linhas: tuple[str, ...]) -> tuple[float, ...]:
    """O instante (s) de cada letra, com um respiro depois da pontuação."""
    out, t = [], 0.0
    for i, linha in enumerate(linhas):
        for j, ch in enumerate(linha):
            t += 1 / LETRAS_S
            out.append(t)
            fim_de_palavra = j + 1 == len(linha) or linha[j + 1] == " "
            if fim_de_palavra and not (i == len(linhas) - 1 and j + 1 == len(linha)):
                t += PAUSAS.get(ch, 0.0)
    return tuple(out)


@dataclass(frozen=True)
class _Palavra:
    texto: str
    antes: int  # letras da fala antes dela
    ret: QRect  # a faixa dela, a partir do canto do corpo
    base: int  # a linha de base


@dataclass(frozen=True)
class _Planta:
    """Uma tela medida: tudo a partir do canto do corpo, em px do dispositivo."""

    w: int
    h: int
    reserva: int  # a altura que o lugar deixa livre: a saída não sai do lugar de uma tela para outra
    palavras: tuple[_Palavra, ...]
    tempos: tuple[float, ...]
    letras: str
    teclas: tuple[QRect, ...]
    rotulos: tuple[str, ...]
    borda: str
    realce: str
    com_fala: bool


# ------------------------------------------------------------------ a caixa


class CaixaDialogo:
    def __init__(self) -> None:
        self.larg = 2560
        self.cabeca: Ret | None = None  # px do dispositivo
        self.corpo_dela: Ret | None = None
        self.fase: str | None = None  # None | "abrindo" | "aberta" | "trocando" | "fechando"
        self.lado = "cima"
        self.pronto_em: float | None = None
        self.passou: tuple[int, ...] = ()
        self.mono = 0.0
        self._desde = 0.0
        self._de = 1.0  # o tamanho em que o fechar começou
        self._planta: _Planta | None = None
        self._r = QRect()
        self._velha: tuple[_Planta, QRect, int | None] | None = None
        self._marcada: int | None = None  # a escolhida, acesa até a tela seguinte
        self._t0 = 0.0  # quando a fala começa
        self._ditas = 0
        self._teclas_em = math.inf  # quando a primeira opção aparece
        self._mudas_ate = 0.0
        self._inerte_ate = 0.0
        self._mouse: QPoint | None = None
        self._sobre: int | str | None = None
        self._apertada: int | str | None = None
        self._invadida_em: float | None = None
        self._reabrir = False
        self._ao_letra: Callable[[str], None] | None = None
        self._partes: dict[str, tuple[QRect, tuple]] = {}
        self._suja = QRect()
        self._foto: tuple[dict, QPixmap] | None = None  # a caixa parada, pronta para colar

    # ---------------------------------------------------------------- medidas

    @property
    def cel(self) -> int:
        return max(2, round(self.larg * 5 / 2560))

    @property
    def pf(self) -> int:
        return L.px_fonte(2, self.larg)

    @property
    def viva(self) -> bool:
        return self.fase is not None

    @property
    def falando(self) -> bool:
        """A fala ainda está saindo (um clique completa)."""
        return self.fase in ("abrindo", "aberta", "trocando") and self.pronto_em is None

    def _area(self) -> Ret:
        k = self.larg / 2560
        return AREA[0] * k, AREA[1] * k, AREA[2] * k, AREA[3] * k

    def _medir(self, tela) -> _Planta:
        c, fm = self.cel, QFontMetrics(fonts.font("pixel", self.pf))
        lh = round(self.pf * 34 / 26)
        rotulos = tuple(" ".join(ST.limpar(o).split()) for o in tela.opcoes)[:OPCOES]
        if len(tela.opcoes) > OPCOES:  # a saída nunca fica de fora
            rotulos = (*rotulos[:-1], " ".join(ST.limpar(tela.opcoes[-1]).split()))
        texto = " ".join(ST.limpar(tela.texto).split())
        numero = 11 * c  # a coluna do número e as folgas da tecla
        w = LARG * c
        if not texto:
            maior = max((fm.horizontalAdvance(r) for r in rotulos), default=0)
            w = max(LARG_MENU * c, min(w, math.ceil((maior + numero + 2 * PAD_OP * c) / c) * c))
        cabe = w - numero - 2 * PAD_OP * c
        rotulos = tuple(fm.elidedText(r, Qt.TextElideMode.ElideRight, cabe) for r in rotulos)
        linhas = quebrar_fala(texto, fm, w - 2 * PAD * c) if texto else ()

        def teclas_h(n: int) -> int:
            return ((n - 1) * PASSO + TECLA + (FOLGA_SAIDA if n > 1 else 0)) * c if n else 0

        def altura(n_linhas: int, n_ops: int) -> int:
            fala = (PAD * c + n_linhas * lh + (3 * c if n_ops else 0)) if texto else 6 * c
            return math.ceil((fala + teclas_h(n_ops) + 4 * c) / c) * c

        h = altura(len(linhas), len(rotulos))
        palavras, antes, espaco = [], 0, fm.horizontalAdvance(" ")
        for i, linha in enumerate(linhas):
            x, y = PAD * c, (PAD - 1) * c + i * lh
            for p in linha.split():
                pw = fm.horizontalAdvance(p)
                palavras.append(_Palavra(p, antes, QRect(x - 2, y, pw + 4, lh), y + self._meio(lh)))
                x, antes = x + pw + espaco, antes + len(p) + 1
        n = len(rotulos)
        # de baixo para cima: a saída é a referência
        sobe = [TECLA + (n - 1 - i) * PASSO + (FOLGA_SAIDA if i < n - 1 else 0) for i in range(n)]
        teclas = tuple(QRect(PAD_OP * c, h - (4 + k) * c, w - 2 * PAD_OP * c, TECLA * c) for k in sobe)
        borda, realce = JEITOS.get(tela.jeito, CORES["neutra"])
        # a letra de cada instante: um espaço no fim de cada linha, como na conta das palavras
        com_fim = tuple(f"{x} " for x in linhas[:-1]) + linhas[-1:]
        reserva = max(h, altura(LINHAS, OPCOES)) if texto else h
        return _Planta(w, h, reserva, tuple(palavras), tempos_da_fala(com_fim), "".join(com_fim), teclas,
                       rotulos, borda, realce, bool(texto))

    def _meio(self, h: int) -> int:
        """A linha de base que centra as maiúsculas (9 de 13 pontos) numa faixa de ``h``."""
        return round((h + 9 * self.pf / L.PX_PONTO) / 2)

    # ---------------------------------------------------------------- pedidos

    def ao_letra(self, callback: Callable[[str], None] | None) -> None:
        """``callback(letra)`` a cada letra que aparece no ritmo (completar com um clique não chama)."""
        self._ao_letra = callback

    def situar(self, larg: int, cabeca: Ret | None, corpo: Ret | None = None) -> None:
        """A largura da tela e onde ela está agora (px do dispositivo). Barato: pode ser a cada passo."""
        self.larg = larg
        if cabeca is not None:
            self.cabeca = cabeca
            x, y, w, h = cabeca
            bx, by, bw, bh = corpo or cabeca
            x1, y1 = max(x + w, bx + bw), max(y + h, by + bh)
            self.corpo_dela = (min(x, bx), min(y, by), x1 - min(x, bx), y1 - min(y, by))

    def mostrar(self, tela, mono: float) -> None:
        """Abre com ``tela`` ou troca para ela. O fim sem opções só fecha: a despedida dela sai no balão."""
        if tela.fim and not tela.opcoes or not tela.opcoes and not tela.texto:
            self.fechar(mono)
            return
        velha, planta = self._planta, self._medir(tela)
        r, lado = self._por(planta)
        if self.fase in ("aberta", "trocando") and velha is not None and velha.com_fala == planta.com_fala:
            # na mesma conversa a caixa não muda de lugar: só cresce ou encolhe, com a saída parada
            r = QRect(self._r.x(), self._r.bottom() + 1 - planta.h, planta.w, planta.h)
            self._velha = (velha, QRect(self._r), self._marcada)
            self.fase, self._desde, self._t0 = "trocando", mono, mono + TROCA_S
        else:  # outra caixa: abre do pequeno
            self.fase, self._desde, self._t0, self.lado = "abrindo", mono, mono + ABRE_S, lado
            self._velha, self._inerte_ate = None, mono + INERTE_S
        self._planta, self._r = planta, r
        self._marcada = self._apertada = self._sobre = self._invadida_em = None
        self._reabrir = False
        self._ditas, self.passou = 0, ()
        self.pronto_em, self._teclas_em, self._mudas_ate = None, math.inf, 0.0

    def fechar(self, mono: float) -> None:
        """Some em ``FECHAR_S``, de qualquer estado."""
        if self.fase is None:
            return
        self._reabrir = False
        if self.fase != "fechando":
            self._de = min(1.0, self._escala(mono))
            self.fase, self._desde, self._velha = "fechando", mono, None

    def completar(self, mono: float) -> bool:
        """A fala toda de uma vez."""
        if self.fase != "aberta" or self.pronto_em is not None:
            return False
        self._ditas = len(self._planta.tempos)
        self.pronto_em = self._teclas_em = mono
        self._mudas_ate = mono + COMPLETOU_S
        return True

    def _por(self, pl: _Planta) -> tuple[QRect, str]:
        c = self.cel
        ax, ay, aw, ah = area = self._area()
        cab = self.cabeca or (ax + aw * .45, ay + ah * .7, 20.0 * c, 20.0 * c)
        corpo = self.corpo_dela or cab
        x, y, lado = escolher_lugar(cab, corpo, (pl.w, pl.reserva), area, c)
        return QRect(round(x), round(y) + pl.reserva - pl.h, pl.w, pl.h), lado

    # ---------------------------------------------------------------- o mouse e o teclado

    def corpo(self) -> QRect:
        return QRect(self._r)

    def _x(self) -> QRect:
        """O X, montado no canto de cima."""
        c = self.cel
        return QRect(self._r.right() + 1 - (XIS + 2) * c, self._r.y() - 4 * c, XIS * c, XIS * c)

    def _no_ar(self, i: int) -> bool:
        """A tecla ``i`` já apareceu (a saída, desde o primeiro quadro)."""
        saida = i == len(self._planta.teclas) - 1
        return self.fase == "aberta" and (saida or self.mono >= self._teclas_em + i * SURGE_S)

    def _alvo(self, pos: QPoint | QPointF | None) -> int | str | None:
        """O que está em ``pos``: o índice da tecla, "x", "fora" ou ``None`` (o corpo da caixa)."""
        if pos is None or self.fase in (None, "fechando"):
            return None
        pt = pos.toPoint() if isinstance(pos, QPointF) else pos
        if self._x().contains(pt):
            return "x"
        if not self._r.contains(pt):
            return "fora"
        for i, q in enumerate(self._planta.teclas):
            if q.translated(self._r.topLeft()).contains(pt):
                saida = i == len(self._planta.teclas) - 1
                espera = self._inerte_ate if saida else max(self._inerte_ate, self._mudas_ate)
                return i if self._no_ar(i) and self.mono >= espera else None
        return None

    def acerto(self, pos: QPoint | QPointF) -> int | str | None:
        """A opção em ``pos``; "fechar" no X e fora da caixa; ``None`` no resto dela (ou fechando)."""
        a = self._alvo(pos)
        if a == "fora" and self.mono < self._inerte_ate:
            return None
        return "fechar" if a in ("x", "fora") else a

    def sobre(self, pos: QPoint | QPointF | None) -> bool:
        """O mouse está em ``pos`` (``None`` = saiu). True = em cima de algo clicável (a mãozinha)."""
        self._mouse = pos.toPoint() if isinstance(pos, QPointF) else pos
        self._olhar_mouse()
        return self._sobre is not None

    def _olhar_mouse(self) -> None:
        a = self._alvo(self._mouse)
        a = None if a == "fora" else a
        if a != self._sobre and isinstance(a, int):
            self.passou = (*self.passou, a)
        self._sobre = a

    def apertar(self, pos: QPoint | QPointF, mono: float) -> None:
        """O botão do mouse desceu: afunda a tecla ou completa a fala."""
        self.mono = max(self.mono, mono)
        self._mouse = pos.toPoint() if isinstance(pos, QPointF) else pos
        self._olhar_mouse()
        self._apertada = self._alvo(pos)
        if self._apertada == "fora" and self.acerto(pos) is None:
            self._apertada = None
        if self._apertada is None:
            self.completar(mono)

    def soltar(self, pos: QPoint | QPointF, mono: float) -> int | str | None:
        """O botão subiu: a resposta, se foi no mesmo lugar em que desceu."""
        self.mono = max(self.mono, mono)
        a, self._apertada = self._apertada, None
        return self.acerto(pos) if a is not None and a == self._alvo(pos) else None

    def tecla(self, nome: str) -> int | str | None:
        """"1" a "4" (a opção, se já está no ar) e "Esc"."""
        if self.fase in (None, "fechando"):
            return None
        if nome.lower() in ("esc", "escape"):
            return "fechar"
        i = int(nome) - 1 if nome in ("1", "2", "3", "4") else -1
        return i if 0 <= i < len(self._planta.teclas) and self._no_ar(i) else None

    def marcar(self, i: int) -> None:
        """A opção escolhida: fica acesa enquanto a tela troca."""
        self._marcada = i

    # ---------------------------------------------------------------- o tempo

    def _escala(self, mono: float) -> float:
        if self.fase == "abrindo":
            return _fase(ABRIR, mono - self._desde)
        if self.fase == "fechando":
            return min(self._de, _fase(FECHAR, mono - self._desde))
        return 1.0

    def avancar(self, mono: float) -> bool:
        """Leva a caixa até ``mono``; True = há o que repintar, em ``area``."""
        self.mono = mono
        if self.fase == "abrindo" and mono - self._desde >= ABRE_S:
            self.fase = "aberta"
        elif self.fase == "trocando" and mono - self._desde >= TROCA_S:
            self.fase, self._velha = "aberta", None
        elif self.fase == "fechando" and mono - self._desde >= FECHAR_S:
            self.fase = self._foto = None
            if self._reabrir:  # a mesma tela, em outro lugar, sem repetir a fala
                self._reabrir, self._invadida_em = False, None
                self._r, self.lado = self._por(self._planta)
                self.fase, self._desde, self._inerte_ate = "abrindo", mono, mono + INERTE_S
        if self.fase == "aberta":
            self._andar_fala(mono)
            self._olhar_invasao(mono)
        if self.viva:
            self._olhar_mouse()
        antes, self._partes = self._partes, self._fotografar(mono)
        self._suja = QRect()
        for nome in antes.keys() | self._partes.keys():
            a, b = antes.get(nome), self._partes.get(nome)
            if a != b:
                for parte in (a, b):
                    if parte is not None:
                        self._suja = self._suja.united(parte[0])
        return not self._suja.isEmpty()

    def _andar_fala(self, mono: float) -> None:
        if self.pronto_em is not None:
            return
        pl = self._planta
        n = bisect_right(pl.tempos, mono - self._t0 + 1e-6)
        novas = pl.letras[self._ditas:n]
        self._ditas = n
        if self._ao_letra is not None:
            for ch in novas[-3:]:  # um engasgo não vira rajada de som
                if ch != " ":
                    self._ao_letra(ch)
        if n >= len(pl.tempos):
            self.pronto_em = self._teclas_em = self._t0 + (pl.tempos[-1] if pl.tempos else 0.0)

    def _olhar_invasao(self, mono: float) -> None:
        r = (self._r.x(), self._r.y(), self._r.width(), self._r.height())
        if self.corpo_dela is None or not _cruza(r, self.corpo_dela):
            self._invadida_em = None
        elif self._invadida_em is None:
            self._invadida_em = mono
        elif mono - self._invadida_em >= INVADIU_S and self._por(self._planta)[0] != self._r:
            self.fase, self._desde, self._de, self._reabrir = "fechando", mono, 1.0, True

    def prazo(self, mono: float) -> float:
        """Quando o próximo quadro muda (``inf`` = parada)."""
        if self.fase is None:
            return math.inf
        if self.fase != "aberta":
            return mono + 1 / FPS
        ps = []
        if self.pronto_em is None:
            t = self._planta.tempos
            ps.append(self._t0 + t[self._ditas] if self._ditas < len(t) else mono)
        else:
            surgem = [self._teclas_em + i * SURGE_S for i in range(len(self._planta.teclas))]
            ps += [t for t in surgem if t > mono]
            if self._mudas_ate > mono:  # o mouse já em cima acende quando a tecla passa a valer
                ps.append(self._mudas_ate)
        if self._inerte_ate > mono:
            ps.append(self._inerte_ate)
        if self._invadida_em is not None:
            ps.append(max(mono, self._invadida_em + INVADIU_S))
        return max(mono + 1 / FPS, min(ps)) if ps else math.inf

    def area(self) -> QRect:
        """O menor retângulo que o último ``avancar`` mudou (vazio se nada)."""
        return QRect(self._suja)

    def toda(self, r: QRect | None = None) -> QRect:
        """Tudo o que a caixa pode pintar: corpo, contorno, sombra, X e rabo."""
        c = self.cel
        q = (self._r if r is None else r).adjusted(-c, -5 * c, 2 * c, 2 * c)
        fora = 7 * c
        return {"cima": q.adjusted(0, 0, 0, fora - 2 * c), "baixo": q.adjusted(0, 5 * c - fora, 0, 0),
                "dir": q.adjusted(c - fora, 0, 0, 0), "esq": q.adjusted(0, 0, fora - 2 * c, 0)}[self.lado]

    def _fotografar(self, mono: float) -> dict[str, tuple[QRect, tuple]]:
        """parte → (onde, como está): o que difere de um passo para o outro é o que se repinta."""
        if not self.viva or self._planta is None:
            return {}
        o, pl = self._r.topLeft(), self._planta
        if self.fase != "aberta":
            r = self._r_agora(mono)
            chave = (self.fase, r.getRect(), self._acendendo(mono), mono - self._desde < .10)
            return {"corpo": (self.toda(r), chave)}
        out = {"corpo": (self.toda(), ("aberta", self._r.getRect(), self.lado, pl))}
        for i, w in enumerate(pl.palavras):
            n = max(0, min(len(w.texto), self._ditas - w.antes))
            if n:
                out[f"p{i}"] = (w.ret.translated(o), (n, self._acesa(w)))
        for i, q in enumerate(pl.teclas):
            out[f"t{i}"] = (q.translated(o), (self._estado(i),))
        out["x"] = (self._x().adjusted(-self.cel, -self.cel, self.cel, self.cel), (self._estado("x"),))
        return out

    def _acesa(self, w: _Palavra) -> bool:
        """A palavra que ela está dizendo agora."""
        return self.pronto_em is None and w.antes < self._ditas <= w.antes + len(w.texto)

    def _estado(self, i: int | str) -> str:
        if i != "x" and not self._no_ar(i):
            return "vazia"
        if i == self._marcada:
            return "apertada"
        if i == self._apertada:
            return "apertada" if self._sobre == i else "normal"
        return "sobre" if i == self._sobre else "normal"

    def _acendendo(self, mono: float) -> bool:
        return self.fase == "trocando" and mono - self._desde < ACESA_S

    def _r_agora(self, mono: float) -> QRect:
        """O corpo no quadro de agora: crescendo do lado dela, ou indo do tamanho velho ao novo."""
        c, r = self.cel, self._r
        if self.fase == "trocando" and self._velha is not None:
            v = self._velha[1]
            u = max(0.0, min(1.0, (mono - self._desde - ACESA_S) / (TROCA_S - ACESA_S)))
            h = v.height() + round((r.height() - v.height()) * (1 - (1 - u) ** 2) / c) * c
            return QRect(r.x(), r.bottom() + 1 - h, r.width(), h)
        k = self._escala(mono)
        if k == 1.0:
            return QRect(r)
        w, h = (min(v + 2 * c, max(menor * c, round(v * k / c) * c))
                for v, menor in ((r.width(), 8), (r.height(), 6)))
        x = {"dir": r.x(), "esq": r.right() + 1 - w}.get(self.lado, r.center().x() - w // 2)
        y = {"cima": r.bottom() + 1 - h, "baixo": r.y()}.get(self.lado, r.center().y() - h // 2)
        return QRect(x, y, w, h)

    # ---------------------------------------------------------------- pintura

    def pintar(self, p: QPainter) -> None:
        """Em px do dispositivo, no estado do último ``avancar`` (o recorte é de quem chama). Com a fala
        pronta cola a caixa guardada: o quarto que se mexe atrás dela repinta a toda hora."""
        if not self.viva or self._planta is None:
            return
        if self.fase != "aberta" or self.pronto_em is None:
            self._foto = None
            self._desenhar(p)
            return
        estado, r = self._fotografar(self.mono), self.toda()
        if self._foto is None or self._foto[0] != estado:
            pm = QPixmap(r.size())
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.translate(-r.topLeft())
            self._desenhar(q)
            q.end()
            self._foto = estado, pm
        p.drawPixmap(r.topLeft(), self._foto[1])

    def _desenhar(self, p: QPainter) -> None:
        mono, pl, r = self.mono, self._planta, self._r_agora(self.mono)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        pisca = self.fase == "abrindo" and mono - self._desde < .10
        self._quadro(p, r, TEXTO if pisca else pl.borda, self._escala(mono) >= .5)
        if self._acendendo(mono) and self._velha is not None:
            velha, vr, marcada = self._velha
            for i, q in enumerate(velha.teclas):
                if i in (marcada, len(velha.teclas) - 1):
                    estado = "apertada" if i == marcada else "normal"
                    self._tecla(p, q.translated(vr.topLeft()), velha, i, estado)
        elif self.fase in ("aberta", "trocando"):
            for i, q in enumerate(pl.teclas):
                estado = self._estado(i)
                if self.fase == "trocando":  # só a saída, que não sai do lugar
                    estado = "normal" if i == len(pl.teclas) - 1 else ""
                if estado:
                    self._tecla(p, q.translated(r.x(), r.bottom() + 1 - pl.h), pl, i, estado)
            if self.fase == "aberta":
                self._fala(p, pl)
        if self.fase in ("aberta", "trocando"):
            self._xis(p, self._x().translated(0, r.y() - self._r.y()), pl)
        p.restore()

    def _quadro(self, p: QPainter, r: QRect, borda: str, rabo: bool) -> None:
        c = self.cel
        p.setOpacity(.35)
        _caixa(p, r.translated(c, 2 * c), "#000000", 2, c)
        p.setOpacity(1.0)
        for g, cor, n in ((1, FORA, 2), (0, borda, 2), (-1, FUNDO, 1)):
            _caixa(p, r.adjusted(-g * c, -g * c, g * c, g * c), cor, n, c)
            if rabo:
                self._rabo(p, r, cor, g)
        p.fillRect(QRect(r.x() + 3 * c, r.y() + c, r.width() - 6 * c, max(1, c // 2)), QColor(LUZ))

    def _rabo(self, p: QPainter, r: QRect, cor: str, g: int) -> None:
        """A pontinha em degraus para o lado dela. ``g``: 1 contorno de fora, 0 borda, −1 miolo."""
        if self.cabeca is None:
            return
        c, n = self.cel, 5
        x, y, w, h = self.cabeca
        em_pe = self.lado in ("cima", "baixo")
        if em_pe:
            meio, lo, hi = x + w / 2, r.x() + 6 * c, r.right() - 6 * c
            if self.lado == "baixo":
                hi -= XIS * c  # o X mora nesse canto
        else:
            meio, lo, hi = y + h * .9, r.y() + 6 * c, r.bottom() - 6 * c
        meio = round(max(lo, min(meio, hi)) / c) * c if lo < hi else round((lo + hi) / 2)
        for i in range(n - 1 if g < 0 else n):
            grosso = (n - i + 2 * g) * c
            if grosso <= 0:
                continue
            fundo = c * (2 if g > 0 and i == n - 1 else 1)
            d = (i - (1 if g < 0 else 0)) * c
            longe = {"cima": r.bottom() + 1 + d, "baixo": r.y() - d - fundo,
                     "dir": r.x() - d - fundo, "esq": r.right() + 1 + d}[self.lado]
            q = (QRect(meio - grosso // 2, longe, grosso, fundo) if em_pe
                 else QRect(longe, meio - grosso // 2, fundo, grosso))
            p.fillRect(q, QColor(cor))

    def _fala(self, p: QPainter, pl: _Planta) -> None:
        o = self._r.topLeft()
        p.setFont(fonts.font("pixel", self.pf))
        for w in pl.palavras:
            n = self._ditas - w.antes
            if n <= 0:
                break
            p.setPen(QColor(pl.realce if self._acesa(w) else TEXTO))
            p.drawText(QPoint(o.x() + w.ret.x() + 2, o.y() + w.base), w.texto[:n])

    def _tecla(self, p: QPainter, q: QRect, pl: _Planta, i: int, estado: str) -> None:
        """A tecla: face de 8 células e beirada de 1; apertada, a face desce em cima da beirada."""
        c, saida = self.cel, i == len(pl.teclas) - 1
        face = QRect(q.x(), q.y(), q.width(), q.height() - c)
        mistura = L.misturar_hex
        if estado == "vazia":  # o encaixe, esperando a fala
            _caixa(p, face.translated(0, c // 2), mistura(FUNDO, FORA, .45), 1, c)
            return
        borda, fundo, letra, numero = {
            "normal": (mistura(FUNDO, pl.borda, .45), LUZ, TEXTO, ROTULO),
            "sobre": (pl.borda, mistura(LUZ, pl.borda, .22), "#ffffff", pl.realce),
            "apertada": (pl.realce, mistura(LUZ, pl.borda, .45), "#ffffff", pl.realce)}[estado]
        if saida and estado == "normal":
            borda, fundo, letra = mistura(FUNDO, pl.borda, .22), FUNDO, ROTULO
        elif saida and estado == "sobre":
            borda, fundo, letra = mistura(FUNDO, pl.borda, .65), mistura(FUNDO, LUZ, .8), TEXTO
        if estado == "apertada":
            face.translate(0, c)
        else:
            _caixa(p, face.translated(0, c), mistura(FORA, borda, .25), 1, c)
        _caixa(p, face, borda, 1, c)
        p.fillRect(face.adjusted(c, c, -c, -c), QColor(fundo))
        base = face.y() + self._meio(face.height())
        p.setFont(fonts.font("pixel", self.pf))
        if estado == "normal":
            p.setPen(QColor(numero))
            p.drawText(QPoint(face.x() + 3 * c, base), str(i + 1))
        else:
            k = max(2, round(c * .8))
            _sprite(p, face.x() + 3 * c, face.center().y() + 1 - 5 * k // 2, SETA, numero, k)
        p.setPen(QColor(letra))
        p.drawText(QPoint(face.x() + 7 * c, base), pl.rotulos[i])

    def _xis(self, p: QPainter, q: QRect, pl: _Planta) -> None:
        c, estado = self.cel, self._estado("x") if self.fase == "aberta" else "normal"
        mistura = L.misturar_hex
        _caixa(p, q.adjusted(-c, -c, c, c), FORA, 1, c)
        _caixa(p, q, pl.realce if estado == "apertada" else pl.borda, 1, c)
        p.fillRect(q.adjusted(c, c, -c, -c),
                   QColor({"normal": LUZ, "sobre": mistura(LUZ, pl.borda, .3)}.get(estado, FORA)))
        k = max(2, round(c * .8))
        _sprite(p, q.x() + (q.width() - 5 * k) // 2, q.y() + (q.height() - 5 * k) // 2, X_PIXEL,
                ROTULO if estado == "normal" else "#ffffff", k)


__all__ = ["MENU", "CaixaDialogo", "Menu", "escolher_lugar", "menu", "quebrar_fala", "tempos_da_fala"]

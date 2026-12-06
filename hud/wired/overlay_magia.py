"""Saída e entrada do overlay da Condessa com magia (pedido do Pedro, 2026-12-05: "nada some seco").

Antes, o vigia (``gamerhud-watch.py``) mandava SIGTERM quando um jogo abria e o overlay fechava na hora; o HUD
abria logo depois, com a abertura em que ela surge de uma silhueta com brilho lilás (``abertura``). Agora o
overlay sai na mesma linguagem, para a Condessa "passar" da área de trabalho para o HUD:

**Saída** (``SAIDA_S``, 1,6 s):

1. o cartão (quarto, moldura, placas) esmaece até sumir, com uma faixa de luz lilás suave que sobe por ele
   (a cascata dos painéis da abertura, ao contrário);
2. a gata **levanta e anda** até a Condessa (``overlay_gata``), enquanto a silhueta escura cobre a Condessa da
   cabeça para os pés;
3. um brilho lilás (com luz no meio, borda esfumada e uma faixa clara na frente que sobe) envolve as duas dos
   pés para cima, e elas se apagam dentro dele;
4. o **tcham**: um clarão lilás luminoso (degradê radial até alfa 0) e estrelas de pixel com halo; a janela
   fica vazia e só então fecha.

**Entrada** (~1,4 s da Condessa + a gata): o contrário, como na abertura do HUD: o cartão acende com a
faixa de luz descendo, ela é uma silhueta escura que ganha o brilho dos pés para cima e se mostra, o tcham;
depois que ela surge, a gata **entra andando** pela direita, de trás da moldura, e se acomoda no lugar dela.

Pinta numa janela transparente (o overlay), sobre qualquer papel de parede (claro ou escuro): nada depende do
fundo escuro do HUD (sem ``Plus``; o clarão e o brilho trazem a própria cor e o próprio alfa). Reaproveita da
abertura a silhueta escura (``abertura.silhueta``), os degradês e as posições das estrelas.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient

from . import abertura as ab
from . import overlay_gata as og

SAIDA_S = 1.6
ENTRADA_S = 1.4  # a parte da Condessa; a gata que chega andando estende a passagem (``Passagem.dur``)
#: passou disto e a passagem não acabou (relógio parado, laço travado): a janela termina assim mesmo
FOLGA_PRAZO_S = 0.8

# a linha do tempo da saída (s)
SAI_CARTAO = (0.0, 0.7)  # o cartão esmaece (a faixa sobe)
SAI_SOMBRA = (0.1, 0.6)  # a silhueta escura cobre a Condessa, da cabeça para os pés
SAI_AURA = (0.7, 1.05, 1.4)  # o brilho: começa, no máximo, acaba (envolve ela e a gata)
SAI_GATA_APAGA = (0.95, 1.15)  # a gata, já parada junto dela, some dentro do brilho
SAI_APAGA = (0.95, 1.2)  # a silhueta dela some dentro do brilho
SAI_TCHAM = (1.15, 1.6)

# a linha do tempo da entrada (s), na ordem da abertura
ENTRA_CARTAO = (0.0, 0.63)
ENTRA_VEU = (0.0, 0.25)  # a silhueta escura aparece com o cartão
ENTRA_REVELA = (0.5, 0.98)  # a silhueta some dos pés para a cabeça, mostrando-a
ENTRA_AURA = (0.35, 0.7, 1.1)
ENTRA_TCHAM = (1.0, 1.4)

FAIXA_A = 0.30  # força da faixa de luz no cartão
PENA = 0.35  # a borda do degradê vertical (fração da altura dela), a mesma do ``abertura._de_baixo``
LILAS = QColor(201, 168, 255)  # ab.ACENTO
LILAS_FUNDO = QColor(150, 105, 235)  # a borda do brilho: lilás mais fundo
LUZ = QColor(255, 243, 255)  # o miolo do brilho e do clarão


def _mistura(a: QColor, b: QColor, f: float) -> QColor:
    """``a`` → ``b`` na fração ``f``."""
    return QColor(*(round(x + (y - x) * f) for x, y in ((a.red(), b.red()), (a.green(), b.green()),
                                                         (a.blue(), b.blue()))))


def duracao(entrando: bool) -> float:
    return ENTRADA_S if entrando else SAIDA_S


def prazo(entrando: bool) -> float:
    """Segundos até a janela terminar a saída à força (o QTimer de segurança); a entrada usa
    ``Passagem.prazo`` (a gata pode estender)."""
    return duracao(entrando) + FOLGA_PRAZO_S


def _frente_descendo(s: float) -> float:
    """A linha do ``_de_baixo`` indo da cabeça (s = 0, nada coberto) aos pés (s = 1, tudo coberto)."""
    return 1 + PENA / 2 - (1 + PENA) * s


def visivel_cartao(entrando: bool, t: float) -> float:
    """Quanto do cartão aparece ``t`` s depois do começo."""
    if entrando:
        return ab._passo(t, *ENTRA_CARTAO)
    return 1 - ab._passo(t, *SAI_CARTAO)


def t_equivalente(entrando: bool, k: float) -> float:
    """O instante em que o cartão de uma passagem ``entrando`` mostra ``k``: para virar no meio sem pulo."""
    a, b = ENTRA_CARTAO if entrando else SAI_CARTAO
    lo, hi = a, b
    for _ in range(30):  # a curva é monótona: busca binária
        m = (lo + hi) / 2
        if (visivel_cartao(entrando, m) < k) == entrando:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


# ------------------------------------------------------------ imagens

def _alfa_de(img: QImage, mascara: QImage) -> QImage:
    q = QPainter(img)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    q.drawImage(0, 0, mascara)
    q.end()
    return img


def _borrar(img: QImage, f: int) -> QImage:
    """Borrão barato: reduz ``f`` vezes e amplia suave."""
    p = img.scaled(max(1, img.width() // f), max(1, img.height() // f), Qt.AspectRatioMode.IgnoreAspectRatio,
                   Qt.TransformationMode.SmoothTransformation)
    return p.scaled(img.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)


def brilho(mascara: QImage, caixa: QRect) -> QImage:
    """O brilho lilás da silhueta (tamanho da ``caixa``): um halo largo e esfumado e, por dentro, a forma
    dela com luz no meio (degradê radial claro → lilás → lilás fundo) e a borda suave. Alfa próprio: vale em
    qualquer fundo."""
    rec = mascara.copy(caixa).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    w, h = rec.width(), rec.height()
    halo = QImage(rec.size(), QImage.Format.Format_ARGB32_Premultiplied)
    halo.fill(LILAS)
    halo = _borrar(_alfa_de(halo, rec), 10)
    corpo = QImage(rec.size(), QImage.Format.Format_ARGB32_Premultiplied)
    corpo.fill(0)
    q = QPainter(corpo)
    g = QRadialGradient(QPointF(w / 2, h * 0.42), max(w, h) * 0.6)
    g.setColorAt(0.0, LUZ)
    g.setColorAt(0.35, QColor(232, 205, 255))
    g.setColorAt(0.7, LILAS)
    g.setColorAt(1.0, LILAS_FUNDO)
    q.fillRect(corpo.rect(), g)
    q.end()
    corpo = _alfa_de(corpo, _borrar(rec, 3))  # a borda suave (sem o recorte duro do sprite)
    out = QImage(rec.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(0)
    q = QPainter(out)
    q.setOpacity(0.75)
    q.drawImage(0, 0, halo)
    q.drawImage(0, 0, halo)
    q.setOpacity(0.92)
    q.drawImage(0, 0, corpo)
    q.end()
    return out


def unir(size: QSize, *partes: tuple[QImage | None, QPoint]) -> QImage | None:
    """As imagens coladas numa só do tamanho da janela (a máscara dela e da gata)."""
    out, alguma = QImage(size, QImage.Format.Format_ARGB32_Premultiplied), False
    out.fill(0)
    q = QPainter(out)
    for img, pos in partes:
        if img is not None and not img.isNull():
            q.drawImage(pos, img)
            alguma = True
    q.end()
    return out if alguma else None


def so_ela(size: QSize, img: QImage | None, pos: QPoint) -> QImage | None:
    """A imagem ``img`` (a Condessa) colada em ``pos`` numa imagem transparente do tamanho da janela."""
    return unir(size, (img, pos))


def compor_cartao(viva, gata: object | None) -> QImage:
    """O cartão como o ``CartaoVivo`` monta, mas com a gata trocada por ``gata`` (um ``Op``; None = sem
    ela)."""
    from . import tela_base as tb

    c = viva.c
    c.atores_ops = lambda: [o for o in (gata, c.condessa.op()) if o is not None]  # a ordem do CenaBase
    try:
        img = QImage(viva.size, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(0)
        p = QPainter(img)
        tb.compor(p, img.rect(), QColor(c.FUNDO), c.ops() + viva._textos())
        p.end()
    finally:
        c.__dict__.pop("atores_ops", None)
    return img


# ------------------------------------------------------------ a passagem

class Passagem:
    """Uma saída (``entrando=False``) ou entrada do overlay. ``ela`` é a imagem do tamanho da janela só com a
    Condessa; ``viva`` (o cartão) e ``gata`` (``overlay_gata.GataAndando``) põem a gata andando; ``pintar``
    a cada quadro com o cartão de agora."""

    def __init__(self, entrando: bool, size: QSize, ela: QImage | None, mono: float, desde: float = 0.0,
                 semente: int = 11, viva=None, gata: og.GataAndando | None = None) -> None:
        self.entrando = entrando
        self.size = QSize(size)
        self.viva = viva
        self.gata = gata if viva is not None else None
        self.dur = duracao(entrando)
        if self.gata is not None:
            self.dur = max(self.dur, self.gata.fim)
        self.t0 = mono - desde
        self.ela = ela
        mascara = ela
        if self.gata is not None and not entrando:  # o brilho envolve as duas: a gata parada junto dela
            op = self.gata.op(self.gata.fim)
            mascara = unir(self.size, (ela, QPoint(0, 0)), (None if op is None else op.img,
                                                            QPoint() if op is None else op.pos))
        self._ab = ab.Abertura(size, semente=semente)  # a silhueta escura e as estrelas da abertura do HUD
        self._ab.comecar(mono, None, mascara)
        self.sil = self._ab.sil  # (caixa, sombra, brilho da abertura)
        self.sombra_ela = ab.silhueta(ela) if mascara is not ela else self.sil
        self.luz = brilho(mascara, self.sil[0]) if self.sil is not None else None

    def tempo(self, mono: float) -> float:
        return max(0.0, mono - self.t0)

    def fracao(self, mono: float) -> float:
        return min(1.0, self.tempo(mono) / self.dur)

    def acabou(self, mono: float) -> bool:
        return mono - self.t0 >= self.dur - 1e-6

    def prazo(self) -> float:
        return self.dur + FOLGA_PRAZO_S

    def cartao(self, mono: float) -> float:
        return visivel_cartao(self.entrando, self.tempo(mono))

    def quadro_cartao(self, quadro: QImage | None, mono: float) -> QImage | None:
        """O cartão a pintar: com a gata andando, o cartão sem a gata dele (na entrada, com a que chega)."""
        if self.gata is None:
            return quadro
        op = self.gata.op(self.tempo(mono)) if self.entrando else None
        return compor_cartao(self.viva, op)

    # ------------------------------------------------------------ pintura

    def pintar(self, p: QPainter, quadro: QImage | None, mono: float) -> None:
        """Um quadro da passagem por cima do que já está em ``p`` (a janela limpa, transparente)."""
        t = self.tempo(mono)
        k = self.cartao(mono)
        p.save()
        quadro = self.quadro_cartao(quadro, mono) if k > 0 else quadro
        if quadro is not None and not quadro.isNull() and k > 0:
            p.setOpacity(k)
            p.drawImage(QPoint(0, 0), quadro)
            p.setOpacity(1.0)
            if k < 1:
                self._faixa(p, k, quadro)
        if self.entrando:
            self._entrada(p, t)
        else:
            self._saida(p, t)
        p.restore()

    def _faixa(self, p: QPainter, k: float, quadro: QImage) -> None:
        """A faixa de luz lilás na altura ``k`` do cartão (desce na entrada, sobe na saída), só onde o cartão
        tem tinta (nada de retângulo sobrando nos cantos transparentes)."""
        w, h = self.size.width(), self.size.height()
        y = h * k
        faixa = max(12.0, h * 0.35)
        g = QLinearGradient(0, y - faixa, 0, y + faixa * 0.25)
        c = QColor(LILAS)
        c.setAlpha(0)
        g.setColorAt(0.0, c)
        c.setAlphaF(FAIXA_A * math.sin(math.pi * k))
        g.setColorAt(0.8, c)
        c.setAlpha(0)
        g.setColorAt(1.0, c)
        luz = QImage(self.size, QImage.Format.Format_ARGB32_Premultiplied)
        luz.fill(0)
        q = QPainter(luz)
        q.fillRect(QRectF(0, y - faixa, w, faixa * 1.25), g)
        q.end()
        p.setOpacity(k)  # a faixa vai junto com o cartão
        p.drawImage(QPoint(0, 0), _alfa_de(luz, quadro))
        p.setOpacity(1.0)

    def _saida(self, p: QPainter, t: float) -> None:
        cobre = ab._passo(t, *SAI_SOMBRA)
        apaga = ab._passo(t, *SAI_APAGA)
        if self.ela is not None and cobre < 1:  # ela segue inteira enquanto o quarto some
            p.drawImage(QPoint(0, 0), self.ela)
        s = self.sombra_ela
        if s is not None and cobre > 0 and apaga < 1:
            caixa, sombra, _ = s
            img = ab._de_baixo(sombra, _frente_descendo(cobre)) if cobre < 1 else sombra
            p.setOpacity(1 - apaga)
            p.drawImage(caixa.topLeft(), img)
            p.setOpacity(1.0)
        if self.gata is not None:  # a gata andando até ela, inteira, até sumir no brilho
            op = self.gata.op(t)
            some = ab._passo(t, *SAI_GATA_APAGA)
            if op is not None and some < 1:
                p.setOpacity(1 - some)
                p.drawImage(op.pos, op.img)
                p.setOpacity(1.0)
        self._aura(p, t, SAI_AURA)
        self._tcham(p, t, SAI_TCHAM)

    def _entrada(self, p: QPainter, t: float) -> None:
        if self.sil is not None:
            caixa, sombra, _ = self.sil
            veu = ab._passo(t, *ENTRA_VEU)
            revela = ab._passo(t, *ENTRA_REVELA)
            if self.ela is not None and revela > 0:  # ela por baixo da silhueta (sai dos pés para a cabeça)
                p.drawImage(QPoint(0, 0), self.ela)
            if revela < 1:
                img = ab._de_baixo(sombra, revela) if revela > 0 else sombra
                p.setOpacity(veu)
                p.drawImage(caixa.topLeft(), img)
                p.setOpacity(1.0)
        self._aura(p, t, ENTRA_AURA)
        self._tcham(p, t, ENTRA_TCHAM)

    def _aura(self, p: QPainter, t: float, tempos: tuple[float, float, float]) -> None:
        if self.sil is None or self.luz is None:
            return
        a = ab._sino(t, *tempos)
        if a <= 0:
            return
        caixa = self.sil[0]
        sobe = ab._passo(t, tempos[0], tempos[1] + 0.1)  # sobe dos pés
        img = ab._de_baixo(self.luz, sobe, mostrar_abaixo=True) if sobe < 1 else QImage(self.luz)
        if 0 < sobe < 1:  # a frente que sobe é mais clara (a luz varia, não é um lilás chapado)
            h = img.height()
            y = h * (1 - sobe)
            g = QLinearGradient(0, y - h * 0.12, 0, y + h * 0.12)
            c = QColor(236, 210, 255)  # lilás claro (branco sobre a sombra escura ficaria cinza)
            c.setAlpha(0)
            g.setColorAt(0.0, c)
            c.setAlphaF(0.7)
            g.setColorAt(0.5, c)
            c.setAlpha(0)
            g.setColorAt(1.0, c)
            faixa = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
            faixa.fill(0)
            q = QPainter(faixa)
            q.fillRect(faixa.rect(), g)
            q.end()
            q = QPainter(img)
            q.drawImage(0, 0, _alfa_de(faixa, QImage(img)))  # só no que já se revelou: a borda que sobe
            q.end()
        opac = a
        if t > tempos[1]:  # depois do pico o brilho evapora para cima, ainda claro (não um lilás ralo)
            k = ab._passo(t, tempos[1], tempos[2])
            img = ab._de_baixo(img, k * (1 + PENA) - PENA / 2)
            opac = 1 - k ** 3
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)  # soma: sobre a sombra clareia;
        p.setOpacity(opac)  # na janela transparente é a própria cor (não depende do papel de parede)
        p.drawImage(caixa.topLeft(), img)
        p.restore()

    def _tcham(self, p: QPainter, t: float, tempos: tuple[float, float]) -> None:
        a, b = tempos
        if not a <= t < b or self.sil is None:
            return
        u = (t - a) / (b - a)
        caixa = self.sil[0].adjusted(ab.FOLGA_SIL, ab.FOLGA_SIL, -ab.FOLGA_SIL, -ab.FOLGA_SIL)
        c = QPointF(caixa.center())
        forca = math.sin(math.pi * min(1.0, u * 1.6)) if u < 0.625 else 0.0
        cresce = u <= 0.3125
        raio = max(caixa.width(), caixa.height()) * (0.55 + 0.3 * u if cresce else 0.65 * (0.3 + 0.7 * forca))
        if forca > 0:  # o clarão: lilás luminoso, degradê radial até alfa 0 (vale em fundo claro e escuro)
            g = QRadialGradient(c, raio)
            miolo = _mistura(LILAS, LUZ, forca)  # branco-lilás no pico; ao apagar, lilás (nunca cinza)
            for pos, cor, alfa in ((0.0, miolo, 0.9), (0.18, QColor(236, 205, 255), 0.75), (0.45, LILAS, 0.5),
                                   (0.75, LILAS_FUNDO, 0.18), (1.0, LILAS_FUNDO, 0.0)):
                q = QColor(cor)
                q.setAlphaF(alfa * forca ** 0.7)  # ao apagar encolhe para o meio, ainda luminoso
                g.setColorAt(pos, q)
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, raio, raio)
            p.restore()
        cel = max(2, round(3 * ab.escala(self.size)))
        for x, y, cor, atraso in self._ab.estrelas:
            v = (u - atraso) / max(0.01, 1 - atraso)
            if not 0 <= v < 1:
                continue
            braco = ab.ESTRELA[min(len(ab.ESTRELA) - 1, int(v * len(ab.ESTRELA)))]
            some = math.sin(math.pi * v)
            halo = QRadialGradient(QPointF(x, y), cel * (braco + 2.5))  # cada estrela com halo lilás
            q = QColor(LILAS)
            q.setAlphaF(0.55 * some)
            halo.setColorAt(0.0, q)
            q.setAlphaF(0.0)
            halo.setColorAt(1.0, q)
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(x, y), cel * (braco + 2.5), cel * (braco + 2.5))
            p.restore()
            cruz = {(0, 0)} | {(e * d, 0) for d in range(1, braco + 1) for e in (1, -1)} \
                | {(0, e * d) for d in range(1, braco + 1) for e in (1, -1)}
            viz = ((1, 0), (-1, 0), (0, 1), (0, -1))
            borda = {(cx + ex, cy + ey) for cx, cy in cruz for ex, ey in viz} - cruz
            q = QColor(LILAS_FUNDO)  # contorno lilás fundo: a estrela aparece também no papel de parede claro
            q.setAlphaF(0.55 * some)
            for ex, ey in borda:
                p.fillRect(x - cel // 2 + ex * cel, y - cel // 2 + ey * cel, cel, cel, q)
            q = QColor(cor)
            q.setAlphaF(some)
            p.fillRect(x - cel // 2, y - cel // 2, cel, cel, q)
            for d in range(1, braco + 1):
                q.setAlphaF(some * max(0.15, 1 - d / (braco + 1)))
                for ex, ey in ((d, 0), (-d, 0), (0, d), (0, -d)):
                    p.fillRect(x - cel // 2 + ex * cel, y - cel // 2 + ey * cel, cel, cel, q)


__all__ = ["ENTRADA_S", "FOLGA_PRAZO_S", "SAIDA_S", "Passagem", "brilho", "compor_cartao", "duracao", "prazo",
           "so_ela", "t_equivalente", "unir", "visivel_cartao"]

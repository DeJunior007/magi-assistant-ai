"""O quadro do Spotify no santuário (SDD specs/hud-graficos §6, D7): a capa viva do NOW PLAYING.

Três visuais que **se revezam por música** (``VISUAIS``): a capa em pixel com equalizador, o disco girando e
a tela de tubo. A capa é reduzida à grade da arte e à paleta do quarto (``PALETA``), numa thread à parte (só
numpy); sem capa, sai um desenho próprio (``desenho_proprio``), escolhido pelo nome da música.

- **Troca de faixa** (``TROCA_S``): a capa antiga sai no jeito do visual dela, a nova entra no do dela, o
  texto sai e entra em blocos, e termina com o "tcham". A capa que chega depois (o download) entra em blocos;
  se não chegar em ``ESPERA_CAPA_S``, entra o desenho próprio.
- **Pausa** (``PAUSA_S``): o equalizador cai, o braço do disco sobe, a tela apaga um pouco; depois, nada se
  mexe.
- **Quieto** (jogo aberto, ou ``[hud] graficos_animados = false``): tudo vai direto ao estado final e para.

O equalizador é falso: uma conta com o relógio, não lê o som. Quem manda no tempo é ``tick``; ``pintar`` só
mostra o último estado, então pintar em pedaços dá o mesmo que pintar inteiro. A tela repinta só ``rect_arte``
(opaco) a cada quadro, e o visor pintado do aparelho (``rect_visor``) no tubo.
"""

from __future__ import annotations

import threading
import zlib
from dataclasses import dataclass, field, replace

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap

VISUAIS = ("capa", "disco", "tubo")
CAPA = (2114, 285, 133)  # o disco pintado do player (px QHD): x, y, lado
TEXTO = (2264, 284, 236, 144)  # o título, o artista, a barra e os tempos (px QHD)
VISOR = (2386, 520, 116, 21)  # as barrinhas pintadas no aparelho (px QHD)
QPS, QPS_TROCA = 8, 10
TROCA_S, PAUSA_S, TCHAM_S, BLOCOS_S = 1.0, 0.4, 0.4, 0.5
VOLTA = 36  # desenhos do disco numa volta (10° cada um, um por quadro)
ESPERA_CAPA_S = 2.5  # sem capa depois disto: o desenho próprio
ESPERA_S = 1.0  # parado, de quanto em quanto tempo olha se a música mudou (não repinta)

#: 28 cores da cena do quarto (corte mediano) e 8 das lanternas, das folhas, da lua e das flores dele
PALETA = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in (
    "140332 0f0542 1d0747 1b0d42 1e1643 231054 3d154b 271c65 3d1360 411e67 571d53 342e77 581d6d 651e68 "
    "3a3090 4c3485 423795 7b1e6b 673277 4d39a1 564aa0 9d3463 6b4bb2 bc4b6c 7966b4 c06794 a979cb d2a5d2 "
    "8e4736 e97657 f8c28a 415534 778450 3139a3 fde2fd d8526a").split()], np.uint8)

FUNDO, VINIL, SULCO, REFLEXO = (33, 22, 78), (24, 16, 44), (44, 32, 78), (92, 74, 140)
NOITE, CLARO, BARRA, PICO = (20, 12, 52), (236, 232, 255), (162, 219, 255), (240, 160, 208)
BRACO, ROTULO = (214, 200, 236), (240, 230, 250)
FAIXA_EQ = .7  # (capa) daqui para baixo, o equalizador
ESTRELA = (1, 3, 4, 2)  # o raio do "tcham" em cada quadro


# ------------------------------------------------------------------ a capa na grade e na paleta


def _lab(rgb: np.ndarray) -> np.ndarray:
    """RGB 0..255 → OKLab (float32)."""
    c = np.asarray(rgb, np.float32) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[.4122215, .2119035, .0883025], [.5363325, .6806995, .2817188],
                                [.0514460, .1073970, .6299787]], np.float32))
    return lms @ np.array([[.2104543, 1.9779985, .0259040], [.7936178, -2.4285922, .7827718],
                           [-.0040720, .4505937, -.8086758]], np.float32)


_PAL_LAB = _lab(PALETA)


def na_paleta(a: np.ndarray) -> np.ndarray:
    """Cada pixel na cor mais próxima da ``PALETA`` (sem pontilhado)."""
    d = ((_lab(a)[..., None, :] - _PAL_LAB) ** 2).sum(-1)
    return PALETA[d.argmin(-1)]


def _media(a: np.ndarray, k: int) -> np.ndarray:
    h, w = a.shape[0] // k, a.shape[1] // k
    return a[:h * k, :w * k].reshape(h, k, w, k, 3).mean((1, 3))


def da_imagem(pm: QPixmap | QImage, n: int) -> np.ndarray:
    """A capa em ``2n × 2n`` RGB (a parte transparente sobre o azul-noite). Roda na linha do desenho."""
    img = pm.toImage() if isinstance(pm, QPixmap) else pm
    out = QImage(2 * n, 2 * n, QImage.Format.Format_RGB888)
    out.fill(QColor(*NOITE))
    q = QPainter(out)
    q.drawImage(0, 0, img.scaled(2 * n, 2 * n, Qt.AspectRatioMode.IgnoreAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation))
    q.end()
    b = np.frombuffer(out.constBits(), np.uint8, out.sizeInBytes()).reshape(2 * n, out.bytesPerLine())
    return b[:, :6 * n].reshape(2 * n, 2 * n, 3).copy()


def desenho_proprio(nome: str, n: int) -> np.ndarray:
    """Sem capa: uma lua, um sol listrado ou um céu de estrelas (``2n × 2n``), pelo nome da faixa."""
    semente = zlib.crc32(nome.encode())
    yy, xx = (v / (2 * n) for v in np.mgrid[:2 * n, :2 * n])
    if semente % 3 == 0:
        a = np.dstack([40 + 120 * yy, 30 + 60 * yy, 110 + 90 * yy])
        a[np.hypot(xx - .62, yy - .32) < .17] = (250, 226, 240)
        a[np.hypot(xx - .55, yy - .28) < .14] = (70, 48, 134)
        for k in range(5):
            a[yy > .58 + .08 * k + .03 * np.sin(9 * xx + 1.7 * k)] = (30 + 22 * k, 60 + 34 * k, 130 + 22 * k)
    elif semente % 3 == 1:
        a = np.dstack([230 - 120 * yy, 110 - 40 * yy, 150 + 20 * yy])
        listra = (yy > .46) & ((yy * 26).astype(int) % 2 == 0)
        a[(np.hypot(xx - .5, yy - .46) < .27) & ~listra] = (255, 214, 150)
        for k, h in enumerate((.72, .6, .78, .66, .8, .57, .7, .64)):
            a[(xx >= k / 8) & (xx < (k + .86) / 8) & (yy > h)] = (36, 22, 74)
    else:
        a = np.dstack([30 + 60 * yy, 18 + 40 * yy, 80 + 80 * yy])
        rnd = np.random.default_rng(semente)
        for _ in range(26):
            x, y = rnd.integers(2, 2 * n - 4, 2)
            a[y:y + 2, x:x + 2] = (250, 226, 250)
        a[yy > .78 + .08 * np.sin(5 * xx)] = (26, 14, 58)
    return np.clip(a, 0, 255).astype(np.uint8)


@dataclass
class Arte:
    """Uma faixa pronta: a capa na grade (``n × n``) e o rótulo do disco nos ``VOLTA`` ângulos (``n/2``)."""

    capa: np.ndarray
    rotulos: np.ndarray | None = None


def fazer_arte(a: np.ndarray, n: int, disco: bool) -> Arte:
    """``a``: a capa em ``2n × 2n``. Só numpy: roda em qualquer thread."""
    arte = Arte(na_paleta(_media(a, 2)))
    if disco:
        eixo = np.arange(2 * n) - n + .5
        x, y = np.meshgrid(eixo, eixo)
        giros = []
        for i in range(VOLTA):
            t = -2 * np.pi * i / VOLTA
            xi = np.clip(np.cos(t) * x - np.sin(t) * y + n, 0, 2 * n - 1).astype(int)
            yi = np.clip(np.sin(t) * x + np.cos(t) * y + n, 0, 2 * n - 1).astype(int)
            giros.append(na_paleta(_media(a[yi, xi], 4)))
        arte.rotulos = np.stack(giros)
    return arte


# ------------------------------------------------------------------ os três visuais (n × n células)


def _equalizador(i: float, n: int, ligado: float) -> np.ndarray:
    """Altura (0..1) de ``n`` barrinhas no quadro ``i``."""
    k = np.arange(n)
    return (.25 + .75 * np.abs(np.sin(.9 * i + 1.9 * k) * np.cos(.37 * i + .8 * k))) * ligado


def _sorteio(n: int) -> np.ndarray:
    """Quando cada bloco de 4 células da capa vira (0..1)."""
    lado = -(-n // 4)
    g = np.random.default_rng(7).permutation(lado * lado).reshape(lado, lado) / (lado * lado)
    return np.kron(g, np.ones((4, 4)))[:n, :n]


def _capa(arte: Arte, n: int, i: int, toca: float, aberto: float) -> np.ndarray:
    a = arte.capa * (1 - .35 * (1 - toca))
    faixa = round(n * FAIXA_EQ)
    a[faixa:] = a[faixa:] * .38 + np.array(NOITE) * .62
    nb, larg = 10, max(2, n // 11)
    x0, alto = (n - 10 * larg) // 2, n - faixa - 3
    for k, v in enumerate(_equalizador(i, nb, toca)):
        h = max(1, round(alto * v))
        x = x0 + k * larg
        for d in range(h):
            a[n - 2 - d, x:x + larg - 1] = PICO if d >= alto * .75 else BARRA
    if aberto < 1:
        a[_sorteio(n) >= aberto] = NOITE
    return a


def _disco(arte: Arte, n: int, giro: int, toca: float, aberto: float) -> np.ndarray:
    yy, xx = np.mgrid[:n, :n] - (n - 1) / 2
    r = np.hypot(xx, yy)
    meio = n / 2
    a = np.empty((n, n, 3))
    a[:] = FUNDO
    a[r < meio - .2] = VINIL
    a[(r < meio - 1) & (r.astype(int) % 3 == 0)] = SULCO
    ang = np.degrees(np.arctan2(yy, xx)) % 180
    a[(abs(ang - 45) < 9) & (r < meio - 1) & (r > n / 4)] = REFLEXO
    if arte.rotulos is not None:
        m, q = arte.rotulos.shape[1], (n - arte.rotulos.shape[1]) // 2
        dentro = r[q:q + m, q:q + m] < n / 4 - .5
        a[q:q + m, q:q + m][dentro] = arte.rotulos[giro % VOLTA][dentro]
    a *= 1 - .25 * (1 - toca)
    a[r < 1.5] = ROTULO
    if aberto < 1:  # sobe e some pela borda de cima
        f = round(n * (1 - aberto))
        novo = np.empty_like(a)
        novo[:] = FUNDO
        novo[:n - f] = a[f:]
        a = novo
    levanta = max(1 - toca, 1 - aberto)  # o braço sobe na pausa e na troca
    for k in range(round(n * .42)):
        x, y = n - 4 - round(k * (.66 - .5 * levanta)), 2 + k
        a[y, max(0, x - 1):x + 1] = BRACO if k < n * .42 - 2 else PICO
    return a


def _tubo(arte: Arte, n: int, i: int, toca: float, aberto: float) -> np.ndarray:
    yy, xx = np.mgrid[:n, :n] / n - .5
    a = arte.capa * (1 - .8 * np.maximum(abs(xx), abs(yy))[..., None] ** 2)
    if 0 < toca:
        a[i * 2 % n] += 34  # a linha que desce
    a *= 1 - .45 * (1 - toca)
    if aberto < 1:  # fecha numa linha e abre da linha
        d = abs(np.arange(n) - (n - 1) / 2)
        a[d > max(.6, n / 2 * aberto)] = NOITE
        a[d < 1] = CLARO
    a[(abs(xx) + abs(yy)) > .93] = NOITE  # os cantos do vidro
    return a


def _tcham(a: np.ndarray, quadro: int) -> None:
    n = len(a)
    for (x, y), atraso, cor in (((.14, .13), 0, CLARO), ((.88, .78), 1, BARRA), ((.72, .2), 1, PICO)):
        q = quadro - atraso
        if 0 <= q < len(ESTRELA):
            cx, cy, r = round(x * n), round(y * n), ESTRELA[q]
            a[cy, max(0, cx - r):cx + r + 1] = cor
            a[max(0, cy - r):cy + r + 1, cx] = cor


# ------------------------------------------------------------------ o player


def _chave(t) -> tuple | None:
    return None if t is None or not t.title else (t.title, t.artist)


@dataclass
class _Faixa:
    """O que está (ou estava) no quadro: a faixa, o visual dela e a arte."""

    track: object = None  # ``main_screen.Track`` ou None (nada tocando)
    visual: str = VISUAIS[0]
    arte: Arte | None = None
    capa: int | None = None  # ``cacheKey`` da capa que virou ``arte``; None = desenho próprio


@dataclass
class Player:
    animado: bool = True  # ``[hud] graficos_animados``
    threaded: bool = True  # False: a arte fica pronta na hora (testes e prévias)
    atual: _Faixa = field(default_factory=_Faixa)
    antes: _Faixa | None = None  # durante a troca, até a metade dela
    visto: bool = False  # já recebeu o primeiro estado

    def __post_init__(self) -> None:
        self._vez = -1  # quantas músicas já passaram (o visual é ``_vez % 3``)
        self._n = 0
        self._t0 = self._blocos0 = self._desde = -1e9  # começo da troca, da chegada da capa e da faixa
        self._velha: np.ndarray | None = None  # a capa que os blocos cobrem
        self._toca = 0.0  # 0 pausado … 1 tocando
        self._mono: float | None = None
        self._quadro, self._giro = 0, 0.0
        self._prox = -1e18
        self._trava = threading.Lock()
        self._pronta: tuple | None = None  # (chave, capa, visual, n, Arte) da thread
        self._pedida: tuple | None = None
        self._vivo = self._trocava = False  # como estava no último ``tick``
        self._fora: np.ndarray | None = None  # o último quadro

    # ---------------------------------------------------------------- geometria

    @staticmethod
    def rect_painel(w: int) -> QRect:
        x, y, n = CAPA
        k = w / 2560
        x0, y0 = round(x * k), round(y * k)
        return QRect(x0, y0, round((x + n) * k) - x0, round((y + n) * k) - y0)

    @classmethod
    def celula(cls, w: int) -> int:
        return max(1, int(3 * w / 2560 + 1e-6))

    @classmethod
    def rect_arte(cls, w: int) -> QRect:
        """A arte em px de tela: um número par de células inteiras, no meio do quadro pintado."""
        r, cel = cls.rect_painel(w), cls.celula(w)
        n = r.width() // cel // 2 * 2 * cel
        return QRect(r.x() + (r.width() - n) // 2, r.y() + (r.height() - n) // 2, n, n)

    @staticmethod
    def _rect(q: tuple[int, int, int, int], w: int) -> QRect:
        k = w / 2560
        x0, y0 = int(q[0] * k), int(q[1] * k)
        return QRect(x0, y0, -int(-(q[0] + q[2]) * k) - x0, -int(-(q[1] + q[3]) * k) - y0)

    @classmethod
    def rect_texto(cls, w: int) -> QRect:
        return cls._rect(TEXTO, w)

    @classmethod
    def rect_visor(cls, w: int) -> QRect:
        return cls._rect(VISOR, w)

    # ---------------------------------------------------------------- estado

    def _quieto(self, snap) -> bool:
        return not self.animado or bool(getattr(snap, "gaming", False))

    def _pedir_arte(self, f: _Faixa, capa: int | None) -> None:
        """Manda fazer a arte de ``f`` (a capa, ou o desenho próprio) fora da linha do desenho."""
        t = f.track
        pedido = (_chave(t), capa, f.visual, self._n)
        if pedido == self._pedida:
            return
        self._pedida = pedido
        n = self._n
        a = da_imagem(t.cover, n) if capa is not None else None

        def fazer() -> None:
            b = a if a is not None else desenho_proprio(str(t.title), n)
            arte = fazer_arte(b, n, f.visual == "disco")
            with self._trava:
                self._pronta = (*pedido, arte)

        if self.threaded:
            threading.Thread(target=fazer, daemon=True, name="magi-capa").start()
        else:
            fazer()

    def _receber(self, mono: float, quieto: bool) -> bool:
        with self._trava:
            p, self._pronta = self._pronta, None
        f = self.atual
        if p is None or p[0] != _chave(f.track) or p[2] != f.visual or p[3] != self._n:
            return False
        velha = f.arte.capa if f.arte is not None else self._sem_arte().capa
        if not quieto and mono - self._t0 > TROCA_S / 2 and len(velha) == self._n and self._mono is not None:
            self._velha, self._blocos0 = velha, mono  # a capa chegou depois: entra em blocos
        f.capa, f.arte = p[1], p[4]
        return True

    def _sem_arte(self) -> Arte:
        """Enquanto a capa não chega: o vidro escuro."""
        a = np.empty((self._n, self._n, 3), np.uint8)
        a[:] = NOITE
        return Arte(a)

    def trocando(self, mono: float) -> bool:
        return mono - self._t0 < TROCA_S + TCHAM_S

    def atualizar(self, snap, mono: float, w: int) -> bool:
        """Olha o ``Snapshot`` e avança o estado até ``mono``. True se algo mudou além do ritmo."""
        quieto, t = self._quieto(snap), snap.track
        ch = _chave(t)
        n = self.rect_arte(w).width() // self.celula(w)
        mudou = False
        if n != self._n:
            self._n, self._pedida, self._velha = n, None, None
            mudou = True
        if ch != _chave(self.atual.track) or not self.visto:
            anima = self.visto and not quieto
            self.antes = self.atual if anima else None
            if ch is not None:
                self._vez += 1
            self.atual = _Faixa(t if ch is not None else None, VISUAIS[max(0, self._vez) % len(VISUAIS)])
            self._t0 = mono if anima else -1e9
            self._blocos0, self._velha = -1e9, None
            self._toca, self._fora = float(ch is not None and t.playing), None
            self._desde = mono if self.visto else -1e9
            self.visto = mudou = True
        elif ch is not None:
            self.atual.track = t  # a posição e o estado
        if self.antes is not None and (quieto or mono - self._t0 >= TROCA_S / 2):
            self.antes, mudou = None, True
        if quieto and (self._t0 > -1e9 or self._velha is not None):
            self._t0 = self._blocos0 = -1e9
            self._velha, mudou = None, True
        if ch is not None:
            capa = t.cover.cacheKey() if t.cover is not None else None
            f = self.atual
            velha = f.arte is None or len(f.arte.capa) != self._n
            # sem capa: espera um pouco por ela (o download); a que já está no quadro não sai por sumir do HUD
            if (capa is not None and (velha or f.capa != capa)) or (
                    capa is None and velha and mono - self._desde >= ESPERA_CAPA_S):
                self._pedir_arte(f, capa)
            mudou |= self._receber(mono, quieto)
        dt = 0.0 if self._mono is None else max(0.0, min(1.0, mono - self._mono))
        self._mono = mono
        alvo = 1.0 if ch is not None and t.playing else 0.0
        if self._toca != alvo:
            passo = 1.0 if quieto else dt / PAUSA_S
            self._toca = min(alvo, self._toca + passo) if alvo > self._toca else max(alvo, self._toca - passo)
            mudou = True
        if not quieto and self._toca:
            self._giro += dt * QPS * self._toca  # 10° por quadro, devagar na pausa
        if self._velha is not None and mono - self._blocos0 >= BLOCOS_S:
            self._velha, mudou = None, True
        return mudou

    def vivo(self, snap, mono: float) -> bool:
        return not self._quieto(snap) and self.visto and (
            self._toca > 0 or self.antes is not None or self.trocando(mono) or self._velha is not None)

    def tick(self, snap, mono: float, w: int) -> tuple[list[QRect], float]:
        """(retângulos a repintar, próximo prazo). Parado, só volta a olhar em ``ESPERA_S``."""
        if snap is None:
            return [], mono + ESPERA_S
        if mono < self._prox and _chave(snap.track) == _chave(self.atual.track):
            return [], self._prox
        era, era_antes, visto = self.atual, self.antes, self.visto
        mudou = self.atualizar(snap, mono, w)
        vivo, troca = self.vivo(snap, mono), self.trocando(mono)
        rapido = troca or self._velha is not None or self._toca not in (0.0, 1.0)
        self._prox = mono + (1 / (QPS_TROCA if rapido else QPS) if vivo else ESPERA_S)
        sujo, trocava = mudou or vivo or self._vivo, troca or self._trocava
        self._vivo, self._trocava = vivo, troca
        if not sujo:
            return [], self._prox
        self._quadro += 1
        self._fora = None
        out = [self.rect_arte(w)]
        virou = self.atual is not era or self.antes is not era_antes or not visto
        if trocava or virou:
            out += [self.rect_painel(w).adjusted(-8, -8, 8, 8), self.rect_texto(w)]
        if trocava or virou or self.atual.visual == "tubo":
            out.append(self.rect_visor(w))
        return out, self._prox

    # ---------------------------------------------------------------- o que aparece

    def faixa_texto(self, track):
        """A faixa que o texto mostra: a antiga até a metade da troca (e até o ``tick`` ver a nova)."""
        if not self.visto:
            return track
        if self.antes is not None:
            return self.antes.track
        return track if _chave(track) == _chave(self.atual.track) else self.atual.track

    def corte_texto(self, w: int) -> QRect | None:
        """O pedaço do texto que está escondido agora (a troca em blocos, da esquerda para a direita)."""
        if self._mono is None or not self._mono - self._t0 < TROCA_S:
            return None
        r, bloco = self.rect_texto(w), max(2, 2 * round(w / 480))
        f = abs(2 * (self._mono - self._t0) / TROCA_S - 1)
        x = r.x() + round(r.width() * f / bloco) * bloco
        return QRect(x, r.y(), r.right() + 1 - x, r.height()) if x <= r.right() else None

    def _compor(self) -> np.ndarray | None:
        """O quadro de agora em células (``n × n`` RGB), ou None sem nada para mostrar."""
        mono = self._mono or 0.0
        f, aberto = self.atual, 1.0
        if self.antes is not None:
            f, aberto = self.antes, max(0.0, 1 - 2 * (mono - self._t0) / TROCA_S)
        elif mono - self._t0 < TROCA_S:
            aberto = min(1.0, 2 * (mono - self._t0) / TROCA_S - 1)
        if f.track is None:
            return None
        n, toca = self._n, self._toca
        arte = f.arte if f.arte is not None and len(f.arte.capa) == n else self._sem_arte()
        if self._velha is not None:
            v = (mono - self._blocos0) / BLOCOS_S
            arte = replace(arte, capa=np.where((_sorteio(n) >= v)[..., None], self._velha, arte.capa))
            if arte.rotulos is not None:
                r = arte.rotulos[int(self._giro) % VOLTA]
                r = np.where((_sorteio(len(r)) >= v)[..., None], np.array(VINIL, np.uint8), r)
                arte.rotulos = np.broadcast_to(r, (VOLTA, *r.shape))
        if f.visual == "capa":
            a = _capa(arte, n, self._quadro, toca, aberto)
        elif f.visual == "disco":
            a = _disco(arte, n, int(self._giro), toca, aberto)
        else:
            a = _tubo(arte, n, self._quadro, toca, aberto)
        if self.antes is None and self.trocando(mono):
            _tcham(a, int((mono - self._t0 - TROCA_S * .8) * QPS_TROCA + 1e-6))
        return np.clip(a, 0, 255).astype(np.uint8)

    def so_arte(self, dev: QRect, w: int) -> bool:
        """``dev`` cai todo dentro da arte, que é opaca: nada embaixo dela precisa ser pintado."""
        if not self.rect_arte(w).contains(dev):
            return False
        if self._fora is None:
            self._fora = self._compor()
        return self._fora is not None

    def pintar(self, p: QPainter, w: int) -> None:
        """A arte (painter em px de tela). O chanfro é ``pintar_moldura``."""
        if self._fora is None:
            self._fora = self._compor()
        a = self._fora
        if a is None:
            return
        r = self.rect_arte(w)
        n = len(a)
        img = QImage(a.tobytes(), n, n, 3 * n, QImage.Format.Format_RGB888)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(r, img)
        f, cel = self.antes or self.atual, self.celula(w)
        if f.track is None or f.visual == "disco" or cel < 2:
            return
        # 1 px escuro por célula: as linhas do tubo e, na capa, os degraus do equalizador
        topo = r.y() if f.visual == "tubo" else r.y() + round(n * FAIXA_EQ) * cel
        c = QColor(*NOITE, 96 if f.visual == "tubo" else 170)
        for y in range(topo, r.bottom() + 1, cel):
            p.fillRect(QRect(r.x(), y, r.width(), max(1, cel // 3)), c)

    def pintar_moldura(self, p: QPainter, w: int) -> None:
        """O chanfro em volta da arte: luz em cima e à esquerda, sombra embaixo, rebites nos cantos."""
        if self._fora is None:
            self._fora = self._compor()
        if self._fora is None:
            return
        r, k = self.rect_arte(w), w / 2560
        e = max(2, round(4 * k))
        fora = self.rect_painel(w).united(r.adjusted(-e, -e, e, e))
        claro, medio, escuro = (QColor(*c) for c in ((176, 150, 214), (104, 78, 160), (46, 30, 92)))
        vao = QColor(*NOITE)
        p.fillRect(fora, escuro)
        p.fillRect(QRect(fora.x(), fora.y(), fora.width(), r.y() - fora.y()), claro)
        p.fillRect(QRect(fora.x(), r.y(), r.x() - fora.x(), r.height()), medio)
        b, m = max(3, round(6 * k)), max(1, round(2 * k))
        for cx in (r.x(), r.right() + 1):
            for cy in (r.y(), r.bottom() + 1):
                p.fillRect(QRect(cx - b, cy - b, 2 * b, 2 * b), medio)
                p.fillRect(QRect(cx - b, cy - b, m, m), vao)
                p.fillRect(QRect(cx - m, cy - m, 2 * m, 2 * m), claro)

    def pintar_visor(self, p: QPainter, w: int) -> None:
        """No tubo, o equalizador sai no visor pintado do aparelho."""
        f = self.antes or self.atual
        if f.visual != "tubo" or f.track is None:
            return
        r, k = self.rect_visor(w), w / 2560
        d, passo = max(1, round(3 * k)), max(2, round(4 * k))
        larg = r.width() / 14
        for i, v in enumerate(_equalizador(self._quadro, 14, self._toca)):
            x = r.x() + round(i * larg)
            for j in range(max(1, round(v * 4))):
                p.fillRect(QRect(x, r.bottom() + 1 - j * passo - d, round(larg) - d, d), QColor(*BARRA))


__all__ = ["PALETA", "VISUAIS", "Arte", "Player", "da_imagem", "desenho_proprio", "fazer_arte", "na_paleta"]

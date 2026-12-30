"""W2/A4 do SDD condessa-acessorios: o ``vivo`` das peças (design §4.2). O ``vibra`` do medalhão e o
``led`` da narrativa.

``Vibra`` é só a linha do tempo (relógio injetado, como a ``Magia``): de tempos em tempos (40–120 s,
sorteado) o medalhão **treme 1 px** para os lados por ``DURACAO_S`` (0,6 s) e **brilha fraco** (os pixels
da peça puxados para um azul-prata pálido, até ``BRILHO_MAX``, subindo e descendo). ``disparar(mono)``
começa um tremor já (quando o lobo do W4 entra, por exemplo).

O ator pergunta ``estado(mono)`` → ``(dx, nível do brilho)`` ou ``None`` (parado), e pinta a peça com
``brilhar(img, nivel)``; o nível vai de 1 a ``NIVEIS`` para caber num cache pequeno.

``Queda`` é a linha do tempo do chapéu que desce sobre os olhos quando ela dorme e sobe quando acorda (peças com
``alto`` na variante ``dormindo``; ``acessorio_camada``).

``Led`` (2026-12-30) é o LED na cabeça da narrativa: a cor e o ritmo seguem o humor dela (``HUMORES``). Quem diz o
humor é o ``humor_do_ator``: o sono, a expressão que ela está tocando, o estado do núcleo e o termômetro 0 a 4
(``set_mood`` → ``Diretor.humor``). A cor passa pelo meio-termo em ``TROCA_S`` e o LED respira, nunca pisca: não
é luz de aviso. ``acender`` só troca os pixels do LED (o ciano da arte); o resto da peça não muda.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np
from PySide6.QtGui import QColor, QImage

DURACAO_S = 0.6
INTERVALO_S = (40.0, 120.0)
QUADROS_S = 1 / 24            # o tremor repinta a 24 quadros/s
PASSO_S = 0.05                # o lado do tremor muda a cada 50 ms
TREMOR = (1, -1, 1, 0, -1, 1, -1, 0, 1, -1, 1, 0)   # 12 passos de 50 ms = 0,6 s
BRILHO = "#d8ecff"            # a prata "acordando" do medalhão do lobo
BRILHO_MAX = 0.45
NIVEIS = 6
VIVOS = ("vibra", "led")

# o chapéu que desce sobre os olhos no sono (2026-12-02): frações do caminho, um passo por quadro
DESCE = (0.12, 0.42, 0.82, 1.0, 0.86, 1.0)     # cai, bate e quica
DESCE_S = 0.5
SOBE = (0.4, 0.8, 1.06, 1.0)                   # mais rápido, com 1 px a mais no alto
SOBE_S = 0.35
BRILHO_QUEDA = "#ffe9b0"
TCHAM_S = 0.25                                 # o brilhinho quando ele assenta


class Vibra:
    def __init__(self, mono: float, semente: int = 0) -> None:
        self._rnd = random.Random(semente)
        self.inicio: float | None = None
        self.proximo = mono + self._rnd.uniform(*INTERVALO_S)

    def disparar(self, mono: float) -> None:
        self.inicio = mono

    def tick(self, mono: float) -> None:
        """Começa o tremor quando chega a hora; agenda o próximo quando ele acaba."""
        if self.inicio is not None and mono - self.inicio >= DURACAO_S:
            self.inicio = None
            self.proximo = mono + self._rnd.uniform(*INTERVALO_S)
        if self.inicio is None and mono >= self.proximo:
            self.inicio = mono

    def ativo(self, mono: float) -> bool:
        return self.inicio is not None and 0.0 <= mono - self.inicio < DURACAO_S

    def prazo(self, mono: float) -> float:
        """Quando o ator tem de acordar de novo por causa do medalhão."""
        return mono + QUADROS_S if self.ativo(mono) else self.proximo

    def estado(self, mono: float) -> tuple[int, int] | None:
        """(dx em px do quadro, nível do brilho 0…NIVEIS) no instante, ou ``None`` parado."""
        if not self.ativo(mono):
            return None
        d = mono - self.inicio
        dx = TREMOR[min(len(TREMOR) - 1, int(d / PASSO_S))]
        nivel = round(NIVEIS * math.sin(math.pi * d / DURACAO_S))
        return dx, max(0, min(NIVEIS, nivel))


class Queda:
    """Onde o chapéu está entre em cima (0) e sobre os olhos (1). ``alvo(dormindo, mono)`` a cada tick: a mudança
    começa **de onde ele está** (interromper no meio não salta); a primeira vez assenta sem animar."""

    def __init__(self) -> None:
        self.de = self.para = 0.0
        self.inicio: float | None = None
        self.novo = True

    def alvo(self, dormindo: bool, mono: float) -> None:
        para = 1.0 if dormindo else 0.0
        if self.novo:
            self.novo, self.de, self.para, self.inicio = False, para, para, None
        elif para != self.para:
            self.de, self.para, self.inicio = self.valor(mono), para, mono

    def _curva(self) -> tuple[tuple[float, ...], float]:
        return (DESCE, DESCE_S) if self.para else (SOBE, SOBE_S)

    def valor(self, mono: float) -> float:
        if self.inicio is None:
            return self.para
        curva, dur = self._curva()
        d = mono - self.inicio
        if d >= dur:
            return self.para
        f = curva[max(0, int(d / dur * len(curva) + 1e-6))] if d > 0 else 0.0
        return self.de + (self.para - self.de) * f

    def ativo(self, mono: float) -> bool:
        """Andando, ou no tcham do fim."""
        return self.inicio is not None and mono - self.inicio < self._curva()[1] + TCHAM_S

    def tcham(self, mono: float) -> int:
        """0 sem brilho; 1, 2 e 1 px de braço da estrelinha nos ``TCHAM_S`` depois de assentar."""
        if self.inicio is None:
            return 0
        d = mono - self.inicio - self._curva()[1]
        return (1, 2, 1)[min(2, int(3 * d / TCHAM_S))] if 0 <= d < TCHAM_S else 0

    def prazo(self, mono: float) -> float:
        return mono + QUADROS_S if self.ativo(mono) else math.inf


@dataclass(frozen=True)
class Ritmo:
    cor: str
    periodo: float      # s de uma respiração
    fundo: float        # quanto a luz baixa no fim da respiração (0 a 1)


LED_ARTE = (0x34, 0xdc, 0xe8)     # o ciano com que a arte pinta o LED
#: tons suaves: nada de vermelho ou âmbar puros, que parecem aviso
HUMORES: dict[str, Ritmo] = {
    "calma": Ritmo("#34dce8", 5.0, 0.25),      # a cor da arte
    "feliz": Ritmo("#8cf0b0", 3.2, 0.30),
    "brava": Ritmo("#f09a90", 2.6, 0.35),      # coral, não vermelho
    "triste": Ritmo("#7c9cf0", 7.0, 0.45),
    "pensando": Ritmo("#c4a4f8", 2.8, 0.45),
    "dormindo": Ritmo("#5c80a8", 8.0, 0.55),
}
TROCA_S = 1.6
SEGURA_S = 5.0                    # uma expressão curta pinta o LED por pelo menos isto
NIVEIS_LED = 8                    # degraus da respiração (e do cache)
PASSO_COR = 8                     # a cor em degraus de 8 (de 255) no meio da troca
EXPRESSOES_LED = {
    "emburrada": "brava", "expr2:brava": "brava", "expr2:triste": "triste", "thinking": "pensando",
    "expr2:pensando": "pensando", "happy": "feliz", "pulinho": "feliz", "orgulhosa": "feliz",
    "expr2:rindo": "feliz",
}
#: o termômetro do núcleo (``condessa_estado.CORES_HUMOR``): 0 baixa, 1 incomodada, 2 neutra, 3 e 4 bem
TERMOMETRO_LED = {0: "triste", 1: "brava", 4: "feliz"}


def humor_led(dormindo: bool, tag: str = "", estado: str = "", humor: int | None = None) -> str:
    """O humor do LED: o sono ganha de tudo; depois a expressão tocando, o núcleo pensando e o termômetro."""
    if dormindo:
        return "dormindo"
    if tag in EXPRESSOES_LED:
        return EXPRESSOES_LED[tag]
    if estado == "thinking":
        return "pensando"
    return TERMOMETRO_LED.get(humor, "calma")


def humor_do_ator(ator) -> tuple[str, bool]:
    """(o humor do LED, veio de uma expressão?) pelo ``CondessaAtor`` e o diretor dele."""
    d, tag = ator.diretor, ator.player.tag
    h = humor_led(ator.dormindo, tag, getattr(d, "estado_atual", ""), getattr(d, "_humor", None))
    return h, h != "dormindo" and tag in EXPRESSOES_LED


def _rgb(cor: str) -> tuple[float, ...]:
    c = QColor(cor)
    return float(c.red()), float(c.green()), float(c.blue())


class Led:
    """A linha do tempo do LED, que chega na cor da arte. ``alvo`` a cada tick; ``estado`` → ``((r, g, b), nível)`` do último tick."""

    def __init__(self) -> None:
        self.humor: str | None = None
        self._de = self._para = _rgb(HUMORES["calma"].cor) + (HUMORES["calma"].periodo, HUMORES["calma"].fundo)
        self._t0 = self._mono = 0.0
        self._segura = -math.inf
        self._fase = 0.0

    def _agora(self, mono: float) -> tuple[float, ...]:
        t = min(1.0, max(0.0, (mono - self._t0) / TROCA_S))
        t = t * t * (3 - 2 * t)
        return tuple(a + (b - a) * t for a, b in zip(self._de, self._para, strict=True))

    def alvo(self, humor: str, mono: float, curta: bool = False) -> None:
        """``curta``: uma expressão passageira; a cor dela fica ``SEGURA_S`` (o sono não espera)."""
        if self.humor is not None:   # a fase anda pelo período de agora: mudar de ritmo não salta
            self._fase = (self._fase + max(0.0, mono - self._mono) / self._agora(mono)[3]) % 1.0
        self._mono = mono
        if curta:
            self._segura = mono + SEGURA_S
        elif mono < self._segura and humor != "dormindo":
            return
        if humor == self.humor:
            return
        r = HUMORES[humor]
        self._de, self._para = self._agora(mono), (*_rgb(r.cor), r.periodo, r.fundo)
        self.humor, self._t0 = humor, mono

    def estado(self) -> tuple[tuple[int, int, int], int]:
        *cor, _periodo, fundo = self._agora(self._mono)
        if self._mono - self._t0 < TROCA_S:
            cor = [PASSO_COR * round(c / PASSO_COR) for c in cor]
        luz = 1.0 - fundo * (0.5 - 0.5 * math.cos(2 * math.pi * self._fase))
        return tuple(min(255, round(c)) for c in cor), round(NIVEIS_LED * luz)


def _do_led(a: np.ndarray) -> np.ndarray:
    """Onde a peça tem o ciano do LED (h × w × RGBA em float): verde e azul bem acima do vermelho."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (a[..., 3] > 0) & (np.minimum(g, b) - r > 50) & (np.abs(g - b) < 60)


def acender(img: QImage, cor: tuple[int, int, int], nivel: int = NIVEIS_LED) -> QImage:
    """A peça com só os pixels do LED na ``cor``, no brilho ``nivel/NIVEIS_LED`` (alfa e resto iguais)."""
    a = _ler(img)
    m = _do_led(a)
    if not m.any():
        return img
    claro = a[m][:, :3].max(1, keepdims=True) / max(LED_ARTE)      # o sombreado da arte fica
    a[..., :3][m] = np.minimum(255.0, claro * np.array(cor, np.float32) * (nivel / NIVEIS_LED))
    return _escrever(a)


def _ler(img: QImage) -> np.ndarray:
    im = img.convertToFormat(QImage.Format.Format_RGBA8888)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes()).reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).astype(np.float32)


def _escrever(a: np.ndarray) -> QImage:
    h, w = a.shape[:2]
    out = np.ascontiguousarray(np.rint(a).astype(np.uint8))
    return QImage(out.tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def brilhar(img: QImage, nivel: int) -> QImage:
    """A peça com os pixels opacos puxados para ``BRILHO`` em ``BRILHO_MAX × nivel/NIVEIS`` (alfa igual)."""
    if nivel <= 0:
        return img
    a = _ler(img)
    c = QColor(BRILHO)
    f = BRILHO_MAX * min(nivel, NIVEIS) / NIVEIS
    alvo = np.array((c.red(), c.green(), c.blue()), np.float32)
    op = a[..., 3] > 0
    a[..., :3][op] = a[..., :3][op] * (1 - f) + alvo * f
    return _escrever(a)


__all__ = ["DESCE_S", "DURACAO_S", "HUMORES", "INTERVALO_S", "Led", "NIVEIS", "NIVEIS_LED", "Queda", "SOBE_S",
           "TCHAM_S", "TROCA_S", "VIVOS", "Vibra", "acender", "brilhar", "humor_do_ator", "humor_led"]

"""A câmera do santuário vivo (SDD ``specs/santuario-vivo``, §4, D2 e D3). Sem Qt.

O que ela decide é o deslocamento ``(dx, dy)`` do plano do ambiente, em px inteiros do dispositivo (a
``TelaSantuario`` passa a ``santuario.definir_deslocamento``).

- **Alvo (D2 = c + a).** Pela Condessa: o x dela entre os limites do piso vira ``u`` em −1…+1 e o piso
  (pelo y dele entre o mais alto e o mais baixo) vira ``v`` em −1…+1; o ambiente vai para o lado
  contrário, ``(dx, dy) = (−ax·u, −ay·v)``. Com o mouse sobre o HUD (só os eventos de hover da própria
  janela: no Wayland não há cursor global), o alvo é o mouse, normalizado na janela, com a mesma conta.
  ``SEGURA_MOUSE`` s depois que ele sai, o alvo volta para ela.
- **Mola.** O valor real persegue o alvo com uma mola criticamente amortecida, em forma fechada
  (``x(t) = alvo + (c1 + c2·t)·e^(−ωt)``); trocar o alvo re-ancora a mola no estado do instante.
- **Passo inteiro com histerese (D3).** O inteiro só anda 1 px (por eixo) quando o valor real passa
  ``0,5 + HISTERESE`` dele, no máximo ``PASSOS_POR_S`` passos por segundo; cada passo é uma repintura da
  tela inteira. ``tick`` diz se o inteiro mudou; ``prazo`` é o instante do próximo passo previsto
  (``inf`` parada: nenhum timer).
- **Amplitude.** ``amplitude(largura, borda)``: ±3 px em x e ±2 em y em QHD, na escala da tela, nunca
  além da folga medida na M0 (``FOLGA_PARALLAX`` + a borda estendida do ambiente em x; ≥ 49 px em y).
- **Parada por padrão (2026-12-03).** A tela multiplica a amplitude por ``[hud] camera`` (0 a 1, ou
  ``true`` = 1; ``ler_fator``); sem a chave é ``FATOR_PADRAO``, 0: a câmera não anda, e o código fica.
"""

from __future__ import annotations

import logging
import math
import tomllib
from pathlib import Path

from . import santuario_pontos as SP

REF_W = 2560  # a largura QHD em que a amplitude e as folgas foram medidas
AMP_X_QHD = 3  # ±0,125% da largura (I14)
AMP_Y_QHD = 2  # bem dentro da folga em y (+80 / −49 px QHD)
OMEGA = 2.5  # rad/s da mola: "de leve", uma travessia assenta em ≈ 2 s
HISTERESE = 0.2  # o inteiro anda quando o real passa 0,5 + isto dele
PASSOS_POR_S = 10.0  # D3
SEGURA_MOUSE = 2.0  # s que o mouse segura a câmera depois de sair do HUD (D2)
_AMOSTRA = 0.02  # s entre as amostras da previsão do próximo passo
_HORIZONTE = 8.0  # s no máximo de previsão (a mola já assentou bem antes)


FATOR_PADRAO = 0.0  # o Pedro em 2026-12-03: tirar o paralaxe por enquanto e focar na profundidade
log = logging.getLogger(__name__)


def ler_fator(caminho: Path) -> float:
    """``[hud] camera`` do ``config.toml``: 0 (parada) a 1 (a amplitude inteira); ``true`` = 1, ``false`` = 0.
    Sem a chave, ou com valor ruim (com aviso), ``FATOR_PADRAO``."""
    try:
        hud = tomllib.loads(caminho.read_text(encoding="utf-8")).get("hud")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return FATOR_PADRAO
    v = hud.get("camera") if isinstance(hud, dict) else None
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)) and 0 <= v <= 1:
        return float(v)
    if v is not None:
        log.warning("[hud] camera = %r: vai de 0 a 1; fica %s", v, FATOR_PADRAO)
    return FATOR_PADRAO


def amplitude(largura: int, borda: int) -> tuple[int, int]:
    """(ax, ay) em px do dispositivo para a tela de ``largura`` px; ``borda``: a borda estendida do
    ambiente nessa tela (``santuario.borda_ambiente``)."""
    k = largura / REF_W
    fx = borda + math.floor(min(SP.FOLGA_PARALLAX["+x"], SP.FOLGA_PARALLAX["-x"]) * k)
    fy = math.floor(min(SP.FOLGA_PARALLAX["+y"], SP.FOLGA_PARALLAX["-y"]) * k)
    ax = min(max(1, round(AMP_X_QHD * k)), fx)
    ay = min(max(1, round(AMP_Y_QHD * k)), fy)
    return max(0, ax), max(0, ay)


def _lim(v: float, a: float = 1.0) -> float:
    return max(-a, min(a, v))


class Camera:
    """A câmera (ver o topo do módulo). Tempos em ``time.monotonic``."""

    def __init__(self, ax: int = AMP_X_QHD, ay: int = AMP_Y_QHD) -> None:
        self.ax, self.ay = ax, ay
        self._dela: tuple[float, float] = (0.0, 0.0)  # (u, v) da Condessa
        self._mouse: tuple[float, float] | None = None  # (u, v) do mouse
        self._saiu: float | None = None  # quando o mouse saiu (None: dentro ou já devolveu)
        self._iniciada = False
        # mola: alvo, âncora t0, coeficientes por eixo
        self._alvo = (0.0, 0.0)
        self._t0 = 0.0
        self._c1 = (0.0, 0.0)
        self._c2 = (0.0, 0.0)
        self.desl: tuple[int, int] = (0, 0)  # o inteiro (o deslocamento do ambiente)
        self._ultimo = -math.inf  # instante do último passo
        self.passos = 0  # contador (testes, medição)

    # ------------------------------------------------------------ mola

    def _estado(self, t: float) -> tuple[tuple[float, float], tuple[float, float]]:
        """(posição, velocidade) da mola em ``t``."""
        dt = max(0.0, t - self._t0)
        e = math.exp(-OMEGA * dt)
        pos, vel = [], []
        for a, c1, c2 in zip(self._alvo, self._c1, self._c2):
            pos.append(a + (c1 + c2 * dt) * e)
            vel.append((c2 - OMEGA * (c1 + c2 * dt)) * e)
        return (pos[0], pos[1]), (vel[0], vel[1])

    def _ancorar(self, t: float, alvo: tuple[float, float]) -> None:
        if not self._iniciada:  # o primeiro alvo: já começa lá, sem passos
            self._iniciada = True
            self._alvo, self._t0, self._c1, self._c2 = alvo, t, (0.0, 0.0), (0.0, 0.0)
            self.desl = (round(alvo[0]), round(alvo[1]))
            return
        if alvo == self._alvo:
            return
        (x, y), (vx, vy) = self._estado(t)
        c1 = (x - alvo[0], y - alvo[1])
        self._alvo, self._t0, self._c1 = alvo, t, c1
        self._c2 = (vx + OMEGA * c1[0], vy + OMEGA * c1[1])

    def _alvo_de(self, t: float) -> tuple[float, float]:
        if self._mouse is not None and (self._saiu is None or t < self._saiu + SEGURA_MOUSE):
            u, v = self._mouse
        else:
            u, v = self._dela
        return (-self.ax * u, -self.ay * v)

    # ------------------------------------------------------------ entradas

    def ajustar(self, ax: int, ay: int, t: float) -> None:
        """Nova amplitude (a tela mudou de tamanho): o inteiro fica dentro dela."""
        if (ax, ay) == (self.ax, self.ay):
            return
        self.ax, self.ay = ax, ay
        self.desl = (int(_lim(self.desl[0], ax)), int(_lim(self.desl[1], ay)))
        self._ancorar(t, self._alvo_de(t))

    def condessa(self, u: float, v: float, t: float) -> None:
        """Onde ela está: ``u`` (x entre os limites do piso) e ``v`` (o piso), em −1…+1."""
        self._dela = (_lim(u), _lim(v))
        self._ancorar(t, self._alvo_de(t))

    def mouse(self, u: float | None, v: float | None, t: float) -> None:
        """O mouse sobre o HUD (normalizado na janela, −1…+1), ou ``None`` quando ele sai."""
        if u is None or v is None:
            if self._mouse is not None and self._saiu is None:
                self._saiu = t
            return
        self._mouse, self._saiu = (_lim(u), _lim(v)), None
        self._ancorar(t, self._alvo_de(t))

    # ------------------------------------------------------------ passo e prazo

    def _limiar(self) -> float:
        return 0.5 + HISTERESE

    def _passo_em(self, pos: tuple[float, float]) -> tuple[int, int]:
        """O passo (−1, 0, +1 por eixo) que o real em ``pos`` pede ao inteiro de agora."""
        lim = self._limiar()
        out = []
        for p, i, a in zip(pos, self.desl, (self.ax, self.ay)):
            d = p - i
            s = (1 if d > 0 else -1) if abs(d) >= lim else 0
            if abs(i + s) > a:
                s = 0
            out.append(s)
        return out[0], out[1]

    def tick(self, t: float) -> bool:
        """Avança a câmera até ``t``; True quando o inteiro mudou (repintar a tela inteira)."""
        if self._mouse is not None and self._saiu is not None and t >= self._saiu + SEGURA_MOUSE:
            fim = self._saiu + SEGURA_MOUSE
            self._mouse, self._saiu = None, None
            self._ancorar(fim, self._alvo_de(t))
        if t - self._ultimo < 1.0 / PASSOS_POR_S - 1e-9:
            return False
        sx, sy = self._passo_em(self._real(t))
        if (sx, sy) == (0, 0):
            return False
        self.desl = (self.desl[0] + sx, self.desl[1] + sy)
        self._ultimo = t
        self.passos += 1
        return True

    def prazo(self, t: float) -> float:
        """O instante do próximo ``tick`` útil: o próximo passo previsto ou a devolução do mouse;
        ``inf`` quando nada vai mudar."""
        cand = math.inf
        if self._mouse is not None and self._saiu is not None:
            cand = self._saiu + SEGURA_MOUSE
        cedo = max(t, self._ultimo + 1.0 / PASSOS_POR_S)
        tt = t
        fim = t + _HORIZONTE
        while tt <= fim and tt < cand:
            if self._passo_em(self._real(tt)) != (0, 0):
                return min(cand, max(cedo, tt))
            if self._assentou(tt):
                break
            tt += _AMOSTRA
        if self._passo_em(self._alvo) != (0, 0):  # o alvo pede passo: no máximo no assentamento
            return min(cand, max(cedo, tt))
        return cand

    def _real(self, t: float) -> tuple[float, float]:
        """O valor real em ``t`` (o alvo, quando a mola já assentou: a previsão não fica presa num
        resto de 0,01 px)."""
        return self._alvo if self._assentou(t) else self._estado(t)[0]

    def _assentou(self, t: float) -> bool:
        dt = t - self._t0
        if dt < 1.0 / OMEGA:  # (a + b·dt)·e^(−ω·dt) só decresce depois do pico, que é antes de 1/ω
            return all(c1 == 0 and c2 == 0 for c1, c2 in zip(self._c1, self._c2))
        e = math.exp(-OMEGA * dt)
        return all((abs(c1) + abs(c2) * dt) * e < 0.01 for c1, c2 in zip(self._c1, self._c2))

    @property
    def mouse_manda(self) -> bool:
        return self._mouse is not None

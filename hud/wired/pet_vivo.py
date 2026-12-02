"""O que os pets de chão (a gata, o Pikachu, o lobo e o corvo) têm em comum para se mexer melhor
(condessa-pets, onda 0 do ``ANDAR-2026-12-02``). Não conhece a geometria nem o palco.

- ``Passeio``: como o x anda até o alvo. Sem ``avanco``, com **rampa** na partida e na parada (``Rampa``). Com
  ``avanco``, **casado ao quadro** (``Passadas``): é a entrada das folhas novas de 8 fases. Basta a folha trazer,
  no json, ``meta.magi.avanco = {"gato-andar": [5, 5, 5, 5, 5, 5, 5, 5]}`` (px do sprite que o corpo
  anda ao entrar em cada quadro); o número de quadros é livre. Cada volta estica ou encolhe um pouco para acabar no
  alvo, sempre no quadro 0 (o contato);
- ``espelhar_no_corpo``: o espelho em torno do meio do corpo, e não do rosto (o ``ref``): virar não empurra o pet;
- ``PlayerSaidas``: mais quadros de saída num loop comprido (quase iguais ao de entrada);
- ``respirar``, ``fechar_olhos`` e ``Parado``: a vida de uma pose de 1 quadro só (o tronco desce, a piscada).
"""

from __future__ import annotations

import dataclasses
import json
import math
import random
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

from .folhas import QuadroM, _qimage_np, espelhar
from .sprites import Player

RAMPA_S = 0.25        # de 0 à velocidade cheia (e de volta)
RESPIRA_S = 1.6       # cada metade da respiração
PISCA_S = 0.13
PISCA_CADA_S = (3.0, 7.0)


# ---------------------------------------------------------------- o x


class Rampa:
    """Velocidade com rampa: acelera em ``RAMPA_S`` e freia para chegar devagar ao alvo."""

    def __init__(self, vel: float) -> None:
        self.vel, self.v = vel, 0.0

    def parar(self) -> None:
        self.v = 0.0

    def passo(self, falta: float, dt: float) -> float:
        """Quanto anda em ``dt``, faltando ``falta`` (nunca passa do alvo)."""
        a = self.vel / RAMPA_S
        freio = max(self.vel * 0.2, math.sqrt(2 * a * falta))
        self.v = min(self.vel, self.v + a * dt, freio)
        return min(falta, self.v * dt)


class Passadas:
    """O x casado aos quadros do andar. ``avanco``: o peso de cada quadro; ``volta``: quanto uma volta anda
    (base 1920). ``suave``: dentro do quadro o x corre (pulos, no ar); sem ele, só muda na troca de quadro."""

    def __init__(self, avanco, volta: float, suave: bool = False) -> None:
        self.avanco = [float(v) for v in avanco]
        self.volta, self.suave = float(volta), suave
        self.parar()

    def parar(self) -> None:
        self.x0: float | None = None   # o x no começo desta volta
        self.d = 0.0                   # quanto esta volta anda (com sinal)
        self.pos = 0
        self.na_base = True            # no quadro 0: dá para parar ou virar

    def comecar(self, x: float, alvo: float) -> None:
        """Uma volta nova a partir de ``x``: um número inteiro de voltas acaba no ``alvo``."""
        falta = alvo - x
        self.x0, self.d, self.pos = x, falta / max(1, round(abs(falta) / self.volta)), 0

    def fracao(self, frac: float = 0.0) -> float:
        """Quanto da volta já andou. Na troca de quadro, o peso do 0 entra ao **voltar** a ele (o fim da volta)."""
        av, p = self.avanco, self.pos
        return (sum(av[:p]) + av[p] * frac if self.suave else sum(av[1:p + 1])) / sum(av)

    def x(self, frac: float = 0.0) -> float:
        return self.x0 + self.d * self.fracao(frac)


def ler_avanco(json_path: str | Path, tag: str) -> list[float] | None:
    """O ``avanco`` da tag na folha (``meta.magi.avanco``), se tiver um valor por quadro; senão ``None``."""
    meta = json.loads(Path(json_path).read_text(encoding="utf-8")).get("meta", {})
    av = meta.get("magi", {}).get("avanco", {}).get(tag)
    t = next((t for t in meta.get("frameTags", []) if t["name"] == tag), None)
    if not av or t is None or len(av) != int(t["to"]) - int(t["from"]) + 1 or sum(av) <= 0:
        return None
    return [float(v) for v in av]


class Passeio:
    """Mistura: ``_passear`` leva ``self.x`` até um alvo (``Rampa`` ou ``Passadas``). Usa ``self.player``,
    ``self.folha`` e ``self.ator``; ``loops`` são as tags do andar (esquerda e direita)."""

    passadas: Passadas | None = None

    def _preparar_passeio(self, vel: float, loops: tuple[str, ...], avanco=None,
                          passadas: Passadas | None = None) -> None:
        self.rampa, self._loops_andar = Rampa(vel), loops
        self._avanco, self.passadas = avanco, passadas
        self._alvo_passo: float | None = None
        if avanco is not None:
            self.passadas = Passadas(avanco, sum(avanco))
        self.player.aviso = self._quadro_do_andar

    def _frear(self) -> None:
        """Parou ou virou: a próxima partida começa do zero."""
        self.rampa.parar()
        if self.passadas is not None:
            self.passadas.parar()

    @property
    def _no_meio_do_passo(self) -> bool:
        """Pulando (``suave``) e ainda no ar: só vira ou para quando pousar."""
        ps = self.passadas
        return ps is not None and ps.suave and ps.x0 is not None and not ps.na_base

    def _quadro_do_andar(self, tag: str, pos: int) -> None:
        ps = self.passadas
        if ps is None or ps.x0 is None or tag not in self._loops_andar:
            return
        if pos == 0:  # acabou a volta: para, vira ou segue (``_passear`` decide no alvo novo)
            self.x = ps.x0 = ps.x0 + ps.d
            ps.pos, ps.na_base, alvo = 0, True, self._alvo_passo
            falta = 0.0 if alvo is None else alvo - self.x
            if abs(falta) < 0.5 or (falta > 0) != (ps.d > 0):
                ps.d = 0.0
                return
            ps.comecar(self.x, alvo)
            return
        ps.pos, ps.na_base = pos, False
        if not ps.suave:
            self.x = ps.x()

    def _passear(self, alvo: float, mono: float, dt: float) -> bool:
        """Anda um tick; ``True`` chegou ao ``alvo`` (ou, casado ao quadro, precisa decidir o rumo de novo)."""
        self._alvo_passo = alvo
        ps = self.passadas
        if ps is None:
            falta = alvo - self.x
            passo = self.rampa.passo(abs(falta), dt)
            self.x = alvo if abs(falta) - passo < 1e-6 else self.x + math.copysign(passo, falta)
            return self.x == alvo
        p = self.player
        if p.tag not in self._loops_andar:  # a ponte da partida: os pés ainda não andam
            return False
        if ps.x0 is None:
            if self._avanco is not None:  # px do sprite → base 1920, na escala de agora
                s = self.ator.escala_atual[0]
                ps.volta = sum(self._avanco) * self.ator.escala_inteira(s) / s
            ps.comecar(self.x, alvo)
            ps.pos = p.pos_na_tag
            ps.x0 -= ps.d * ps.fracao()  # entrou no meio da volta
            ps.na_base = ps.pos == 0
        if ps.na_base and abs(alvo - self.x) < 0.5 and (ps.d == 0.0 or not ps.suave):
            self.x = alvo
            return True
        if ps.d == 0.0:
            return True
        if ps.suave:
            dur = max(1.0, float(self.folha.quadros[p.indice].dur))
            self.x = ps.x(min(1.0, max(0.0, 1.0 - (p.proximo_ms() - mono * 1000.0) / dur)))
        return False


# ---------------------------------------------------------------- as folhas


def pixels(quadros: list[QuadroM]) -> list[np.ndarray]:
    """ARGB32 premultiplicado de cada quadro de folha (sem mistura); cada PNG é lida uma vez só."""
    imgs = {img: QImage(img) for img in {q.img for q in quadros}}
    out = [_qimage_np(imgs[q.img].copy(q.x, q.y, q.w, q.h)) for q in quadros]
    return [a[:, ::-1] if q.espelho else a for a, q in zip(out, quadros, strict=True)]


def desvio_do_corpo(quadros: list[QuadroM]) -> int:
    """Quanto somar ao ``ref`` do espelho para o meio do corpo (a média dos ``quadros``) não sair do lugar."""
    cs = [q.ref[0] - np.nonzero(a[..., 3])[1].mean() - 0.5
          for q, a in zip(quadros, pixels(quadros), strict=True) if a[..., 3].any()]
    return round(2 * float(np.mean(cs))) if cs else 0


def espelhar_no_corpo(q: QuadroM, desvio: int) -> QuadroM:
    e = espelhar(q)
    return dataclasses.replace(e, ref=(e.ref[0] + desvio, e.ref[1]))


def parecidos(quadros: list[QuadroM], alvo: QuadroM, maximo: float, silhueta: bool = False) -> set[int]:
    """Posições dos quadros (mesmo canvas) que diferem do ``alvo`` em até ``maximo`` (fração dos px opacos)."""
    a, *outros = pixels([alvo, *quadros])
    out = set()
    for i, (q, b) in enumerate(zip(quadros, outros, strict=True)):
        if b.shape != a.shape or q.ref != alvo.ref:
            continue
        ma, mb = a[..., 3] > 0, b[..., 3] > 0
        dif = (ma != mb) if silhueta else (a != b).any(-1)
        if dif.sum() <= maximo * max(1, (ma | mb).sum()):
            out.add(i)
    return out


class PlayerSaidas(Player):
    """``Player`` em que um loop de ``saidas`` ({loop: posições}) larga a fila em qualquer dessas posições, e
    não só na de entrada da regra; com pressa, corre até a mais perto."""

    saidas: dict[str, set[int]] = {}

    def _correndo(self, c) -> int:
        bons = self.saidas.get(c.tag)
        if not bons or not (self._pressa and self._fila and c.loop):
            return super()._correndo(c)
        n = len(c.seq)
        if c.pos in bons:
            return 0
        return -1 if min((c.pos - b) % n for b in bons) < min((b - c.pos) % n for b in bons) else 1

    def _tentar_entrar(self, quando: float) -> None:
        c = self._clipe
        if c is not None and c.loop and self._fila and c.pos in self.saidas.get(c.tag, ()):
            r = self.regras[self._fila[0]]
            if c.tag in r.de and not r.segura:
                c.pos = r.quadro_entrada  # quase o mesmo quadro: entra daqui
        super()._tentar_entrar(quando)


# ---------------------------------------------------------------- a vida parada


def respirar(a: np.ndarray) -> np.ndarray:
    """O tronco 1 px para baixo: some a linha do meio do corpo mais parecida com a vizinha; as patas ficam."""
    ys = np.nonzero(a[..., 3].any(1))[0]
    if len(ys) < 12:
        return a
    topo, h = int(ys[0]), int(ys[-1] - ys[0] + 1)
    faixa = range(topo + h * 55 // 100, topo + h * 75 // 100)
    corte = min(faixa, key=lambda y: int(np.abs(a[y].astype(int) - a[y - 1]).sum()))
    out = a.copy()
    out[topo + 1:corte + 1] = a[topo:corte]
    out[topo] = 0
    return out


def fechar_olhos(a: np.ndarray, olhos: list[tuple[int, int, int, int]]) -> np.ndarray:
    """A piscada: cada olho (y0, x0, y1, x1, com as bordas) vira a pelagem em volta e um risco escuro embaixo."""
    out = a.copy()
    for y0, x0, y1, x1 in olhos:
        anel = a[max(0, y0 - 2):y1 + 3, max(0, x0 - 2):x1 + 3].reshape(-1, 4)
        anel = anel[anel[:, 3] == 255]
        if not len(anel):
            continue
        soma = anel[:, :3].astype(int).sum(1)
        claro = anel[soma >= np.percentile(soma, 60)]
        cores, n = np.unique(claro, axis=0, return_counts=True)
        opaco = a[y0:y1 + 1, x0:x1 + 1, 3] > 0
        out[y0:y1 + 1, x0:x1 + 1][opaco] = cores[n.argmax()]
        risco = (y0 + y1 + 1) // 2 + 1
        linha = a[risco, x0:x1 + 1, 3] > 0
        out[risco, x0:x1 + 1][linha] = anel[soma.argmin()]
    return out


class Parado:
    """A respiração e a piscada de uma pose de 1 quadro: ``fase(mono)`` → (tronco embaixo, olhos fechados)."""

    def __init__(self, rng: random.Random, pisca: bool = True) -> None:
        self.rng, self.pisca = rng, pisca
        self._t0: float | None = None
        self._pisca_em = math.inf

    def parar(self) -> None:
        self._t0 = None

    def fase(self, mono: float) -> tuple[bool, bool]:
        if self._t0 is None:
            self._t0 = mono
            self._pisca_em = mono + self.rng.uniform(*PISCA_CADA_S) if self.pisca else math.inf
        if mono >= self._pisca_em + PISCA_S:
            self._pisca_em = mono + self.rng.uniform(*PISCA_CADA_S)
        return int((mono - self._t0) / RESPIRA_S) % 2 == 1, mono >= self._pisca_em

    def prazo(self, mono: float) -> float:
        """Quando a fase muda."""
        if self._t0 is None:
            return mono
        r = self._t0 + (int((mono - self._t0) / RESPIRA_S) + 1) * RESPIRA_S
        return min(r, self._pisca_em + PISCA_S if mono >= self._pisca_em else self._pisca_em)


__all__ = ["Parado", "Passadas", "Passeio", "PlayerSaidas", "Rampa", "desvio_do_corpo", "espelhar_no_corpo",
           "fechar_olhos", "ler_avanco", "parecidos", "pixels", "respirar"]

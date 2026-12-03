"""O que os pets de chão (a gata, o Pikachu, o lobo e o corvo) têm em comum para se mexer melhor
(condessa-pets, onda 0 do ``ANDAR-2026-12-02``). Não conhece a geometria nem o palco.

- ``Passeio``: como o x anda até o alvo. Sem ``avanco``, com **rampa** na partida e na parada (``Rampa``). Com
  ``avanco``, **casado ao quadro** (``Passadas``): é a entrada das folhas novas de 8 fases. Basta a folha trazer,
  no json, ``meta.magi.avanco = {"gato-andar": [5, 5, 5, 5, 5, 5, 5, 5]}`` (px do sprite que o corpo
  anda ao entrar em cada quadro); o número de quadros é livre. Cada volta estica ou encolhe um pouco para acabar no
  alvo, sempre no quadro 0 (o contato);
- ``Marcha``: a folha que também tem ``<pre>-partir``, ``<pre>-parar`` e ``<pre>-virar`` (``VOO-E-GIROS``,
  seções 2 e 3): o x anda por quadro do partir ao parar, e o pet gira com desenhos, parado no lugar;
- ``espelhar_no_corpo``: o espelho em torno do meio do corpo, e não do rosto (o ``ref``): virar não empurra o pet;
- ``PlayerSaidas``: mais quadros de saída num loop comprido (quase iguais ao de entrada);
- ``respirar``, ``fechar_olhos`` e ``Parado``: a vida de uma pose de 1 quadro só (o tronco desce, a piscada);
- ``Vida``: o movimento secundário de uma folha que traz ``meta.magi.vida`` (o rabo em atraso, as orelhas,
  o pelo, a cabeça, o dorso, a respiração e a piscada), parado e andando. Só desloca pixels inteiros.
"""

from __future__ import annotations

import dataclasses
import json
import math
import random
from collections import OrderedDict
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

from .folhas import QuadroM, _np_qimage, _qimage_np, espelhar
from .sprites import Player

RAMPA_S = 0.25        # de 0 à velocidade cheia (e de volta)
RESPIRA_S = 1.6       # cada metade da respiração
PISCA_S = 0.13
PISCA_CADA_S = (3.0, 7.0)
PISCA_VIVA_S = (3.0, 6.0)  # com ``meta.magi.vida`` (a ``Vida``)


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


def ler_desenhados(json_path: str | Path) -> set[str]:
    """Os tiros que a folha já traz com os desenhos do meio (``meta.magi.desenhados``): sem dissolve."""
    meta = json.loads(Path(json_path).read_text(encoding="utf-8")).get("meta", {})
    return set(meta.get("magi", {}).get("desenhados", []))


class Marcha:
    """O plano de uma caminhada com a partida, a parada e o giro desenhados. ``pesos``: px do sprite que o
    corpo anda ao **entrar** em cada quadro do ``partir``, do ``andar`` e do ``parar``; ``eixo``: px do ``ref``
    ao meio do corpo, em volta do qual ele gira. O caminho é partir, ``n`` voltas inteiras e parar; ``escala``
    estica ou encolhe os passos para o último quadro cair no alvo."""

    def __init__(self, partir, andar, parar, eixo: float) -> None:
        self.pesos = {"partir": list(partir), "andar": list(andar), "parar": list(parar)}
        self.eixo = eixo
        self.volta, self.para = sum(andar), sum(parar)
        self.parte = sum(partir) + andar[0]       # até o quadro 0 do ciclo
        self.alvo: float | None = None
        self.n: int | None = None                 # voltas que faltam no quadro 0 (``None``: refazer a conta)
        self.escala = 1.0
        self.some = False                         # o alvo é escondido: anda até passar dele e some, sem parar
        self.forcado = False                      # vai mesmo que o alvo seja perto
        self.pula = False                         # o próximo quadro não anda (entrou já no ciclo)
        self.partiu = False                       # o próximo quadro 0 vem do partir: não gasta uma volta
        self.lado = -1                            # (``some``) para que lado fica a borda
        self.sumiu = False

    def plano(self, falta: float, ja: float) -> tuple[int, float]:
        """(voltas, escala) para andar ``falta`` px do sprite, além das voltas, ``ja`` px de partida e
        parada."""
        n = max(0, round((falta - ja) / self.volta))
        return n, falta / (n * self.volta + ja)


def ler_marcha(json_path: str | Path, pre: str) -> Marcha | None:
    """A ``Marcha`` da folha, se ela tiver o giro e o ``avanco`` do partir, do andar e do parar; senão
    ``None``."""
    pesos = [ler_avanco(json_path, f"{pre}-{t}") for t in ("partir", "andar", "parar")]
    meta = json.loads(Path(json_path).read_text(encoding="utf-8")).get("meta", {})
    if None in pesos or not {f"{pre}-virar", f"{pre}-em-pe"} <= {t["name"] for t in meta.get("frameTags", [])}:
        return None
    return Marcha(*pesos, float(meta.get("magi", {}).get("eixo", 0)))


def tags_da_marcha(m, pre: str, para: str, eixo: float, parar: str = "parar") -> None:
    """Põe no ``Montador`` as tags que a ``Marcha`` toca: ``<para>:partir``, ``andar``, ``<parar>`` e
    ``virar`` (acaba olhando para a esquerda), e as ``-d`` (para a direita: o espelho em volta do ``eixo``;
    ``virar-d`` é o giro da folha, da esquerda para a direita, e ``virar`` o mesmo de trás para a frente)."""
    desvio = round(-2 * eixo)
    for nome, t in (("em-pe", "em-pe"), ("partir", "partir"), ("andar", "andar"), (parar, "parar")):
        qs = m.tag(f"{pre}-{t}")
        if f"{para}:{nome}" not in m.tags:
            m.add_tag(f"{para}:{nome}", qs)
        m.add_tag(f"{para}:{nome}-d", [espelhar_no_corpo(q, desvio) for q in qs])
    giro = m.tag(f"{pre}-virar")
    m.add_tag(f"{para}:virar-d", giro)
    m.add_tag(f"{para}:virar", giro[::-1])


class Passeio:
    """Mistura: ``_passear`` leva ``self.x`` até um alvo (``Rampa`` ou ``Passadas``). Usa ``self.player``,
    ``self.folha`` e ``self.ator``; ``loops`` são as tags do andar (esquerda e direita). Com ``marcha``, quem
    leva é o ``_marchar``/``_passo_da_marcha``: em pé, vira se precisa, parte, anda, para e vira de volta para
    a esquerda."""

    passadas: Passadas | None = None
    marcha: Marcha | None = None
    PARAR = "parar"  # (marcha) o nome da tag de parar

    @property
    def _k(self) -> float:
        """Base 1920 por px do sprite, na escala de agora."""
        s = self.ator.escala_atual[0]
        return self.ator.escala_inteira(s) / s

    @property
    def _perto(self) -> float:
        """Um alvo até essa distância não faz sair do lugar (com a marcha, uma volta: não dá meia-volta por
        tão pouco)."""
        return 0.5 if self.marcha is None else self.marcha.volta * self._k

    def _marchar(self, alvo: float, some: bool = False, forcado: bool = False) -> None:
        """O alvo da caminhada (ou um novo, no meio dela: vale no fim da volta, ou do giro)."""
        m = self.marcha
        m.alvo, m.some, m.forcado, m.n, m.sumiu = alvo, some, forcado, None, False
        m.lado = 1 if alvo > self.x else -1

    def _entrar_marchando(self, alvo: float, ms: float, recua: bool) -> None:
        """Entra em cena já andando, escondido na borda. ``recua``: começa um pouco antes dela, para o caminho
        dar um número inteiro de voltas."""
        m, falta = self.marcha, abs(alvo - self.x) / self._k
        self._marchar(alvo, forcado=True)
        lado = 1 if alvo > self.x else -1
        if recua:
            m.n, m.escala = max(1, math.ceil((falta - m.para) / m.volta)), 1.0
            self.x = alvo - lado * (m.n * m.volta + m.para) * self._k
        else:
            m.n, m.escala = m.plano(falta, m.para)
            m.n = max(1, m.n)
            m.escala = falta / (m.n * m.volta + m.para)
        m.pula, m.partiu = True, False
        self.player.tocar(self._loops_andar[lado > 0], ms, loop=True)

    def _passo_da_marcha(self, mono: float) -> bool:
        """Um tick: decide o que tocar a seguir. ``True``: parado no alvo (ou perto que chegue), ou sumiu
        atrás da borda."""
        m, p = self.marcha, self.player
        if m.sumiu:
            m.alvo, m.sumiu = None, False
            return True
        if p.ocupado() or p.tag in self._loops_andar:
            return False
        ns, d = p.tag.split(":")[0], "-d" if p.tag.endswith("-d") else ""
        falta = (m.alvo - self.x) / self._k
        quer = "-d" if falta > 0 else ""
        chega = m.parte + m.para
        perto = abs(falta) * self._k < 0.5 or (not m.forcado and not m.some
                                              and abs(falta) < (m.volta if quer != d else chega / 2))
        if perto:
            quer = ""
        if quer != d:
            p.tocar(f"{ns}:virar{quer}", mono * 1000.0, loop=False, destino=f"{ns}:em-pe{quer}")
            return False
        if perto:
            m.alvo = None
            return True
        m.n, m.escala = (None, 1.0) if m.some else m.plano(abs(falta), chega)
        m.partiu = True
        p.tocar(f"{ns}:partir{d}", mono * 1000.0, loop=False, destino=f"{ns}:andar{d}")
        return False

    def _quadro_da_marcha(self, tag: str, pos: int) -> None:
        m = self.marcha
        ns, _, nome = tag.partition(":")
        lado = 1 if nome.endswith("-d") else -1
        nome = nome.removesuffix("-d")
        nome = "parar" if nome == self.PARAR else nome
        if m.alvo is None or m.sumiu or nome not in m.pesos:
            return
        entrou, m.pula = m.pula, False
        if not entrou:
            self.x += lado * m.pesos[nome][pos] * m.escala * self._k
        falta = (m.alvo - self.x) * lado
        if m.some and lado == m.lado:
            m.escala, m.sumiu = 1.0, falta <= 0
        elif nome == "parar":
            if pos == len(m.pesos[nome]) - 1 and abs(falta) < 1:
                self.x = m.alvo
        elif nome == "andar" and pos == 0 and not entrou:  # acabou a volta: outra, ou para
            if m.n is None:  # alvo novo: para trás ou perto demais, para com o passo normal e decide de novo em pé
                cabe = falta / self._k >= m.para / 2
                m.n, m.escala = m.plano(falta / self._k, m.para) if cabe else (0, 1.0)
            elif not m.partiu:
                m.n -= 1
            m.partiu = False
            if m.n <= 0:
                d = "-d" if lado > 0 else ""
                p = self.player
                p.tocar(f"{ns}:{self.PARAR}{d}", p._clipe.inicio, loop=False, destino=f"{ns}:em-pe{d}")

    def _preparar_passeio(self, vel: float, loops: tuple[str, ...], avanco=None,
                          passadas: Passadas | None = None) -> None:
        self.rampa, self._loops_andar = Rampa(vel), loops
        if self.marcha is not None:
            self.player.aviso = self._quadro_da_marcha
            return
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
                ps.volta = sum(self._avanco) * self._k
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


def fase_do_andar(player, parar: str = "parar") -> tuple[int, int] | None:
    """(quadro, quantos) do ciclo do andar em que o pet está; o partir acaba e o parar começa no começo do
    ciclo. ``None``: não está andando."""
    ns, _, nome = player.tag.partition(":")
    nome = nome.removesuffix("-d")
    if nome not in ("andar", "partir", parar) or f"{ns}:andar" not in player.folha.tags:
        return None
    t = player.folha.tags[f"{ns}:andar"]
    n, pos = t.ate - t.de + 1, player.pos_na_tag
    if nome == "partir":
        t = player.folha.tags[player.tag]
        pos += n - (t.ate - t.de + 1)
    return pos % n, n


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


# ---------------------------------------------------------------- a vida da folha (``meta.magi.vida``)

ONDA = 8                       # passos de uma volta do balanço
ONDA_S = 0.4                   # (parado) cada passo: 3,2 s a volta; andando, casada ao quadro do andar
VENTO_CADA = (1, 3)            # voltas sem vento entre uma volta com vento e outra (parado)
ORELHA_S = 0.07
ORELHA = (1, 2, 1, 0, 1, 2, 1)  # a tremida: quanto a ponta está virada
ORELHA_CADA_S = (5.0, 14.0)
VIVAS_MAX = 64                 # imagens prontas guardadas por pet (~35 KB cada)


def deslocar(a: np.ndarray, caixa, linhas: bool, ds) -> None:
    """Desloca, dentro da ``caixa`` (x0, y0, x1, y1), a linha ``i`` (ou a coluna) ``ds[i]`` px inteiros para a
    direita (ou para baixo). O vão que abre repete o px da beira da caixa: sem costura no meio do pelo."""
    x0, y0, x1, y1 = caixa
    b = a[y0:y1, x0:x1]
    if not linhas:
        b = b.transpose(1, 0, 2)
    i, n = 0, len(ds)
    while i < n:
        d, j = ds[i], i + 1
        while j < n and ds[j] == d:
            j += 1
        if d > 0:
            t = b[i:j]
            t[:, d:], t[:, :d] = t[:, :-d].copy(), t[:, :1].copy()
        elif d < 0:
            t = b[i:j]
            t[:, :d], t[:, d:] = t[:, -d:].copy(), t[:, -1:].copy()
        i = j


def deslocar_solto(a: np.ndarray, caixa, linhas: bool, ds) -> None:
    """Como ``deslocar``, para o que está solto no ar (o rabo): em cada coluna só anda a corrida de px opacos
    de cima (em cada linha, a da direita). A pata que passa por baixo fica onde está; o vão é transparente."""
    x0, y0, x1, y1 = caixa
    b = a[y0:y1, x0:x1]
    if linhas:
        b, ds = b[:, ::-1], [-d for d in ds]
    else:
        b = b.transpose(1, 0, 2)
    n = b.shape[1]
    cheio = b[..., 3] > 0
    for i, d in enumerate(ds):
        if not d or not cheio[i].any():
            continue
        s = int(cheio[i].argmax())
        e = n if cheio[i, s:].all() else s + int(cheio[i, s:].argmin())
        corrida = b[i, s:e].copy()
        b[i, s:e] = 0
        if e == n and d < 0:  # encostada na beira: o pelo continua
            b[i, d:] = corrida[-1]
        t, f = max(0, s + d), min(n, e + d)
        b[i, t:f] = corrida[t - s - d:f - s - d]


def _rabo(u, amp, fase, e):
    """Uma onda que sai da base e chega atrasada à ponta. ``amp`` negativa: só levanta (o rabo no chão)."""
    v = math.sin(math.tau * (e.onda / ONDA - 0.3 * u + fase))
    return amp * u * v if amp > 0 else amp * u * (v + 1) / 2


def _pendulo(u, amp, fase, e):
    return amp * u * math.sin(math.tau * (e.onda / ONDA + fase))


def _orelha(u, amp, fase, e):
    """A ponta vira na tremida; andando, cede um pouco 2 vezes por volta. ``fase``: 0 a 1ª, 1 a 2ª orelha."""
    lado, quanto = e.orelha
    quanto = quanto / 2 if lado == fase else 0.0
    if e.anda and e.onda % 4 in (1, 2):
        quanto = max(quanto, 0.5)
    return amp * u * quanto


def _passo(u, amp, fase, e):
    """Andando, o ombro e a anca se alternam, 2 vezes por volta."""
    v = math.sin(math.tau * (2 * e.onda / ONDA - 0.5 * u + fase)) if e.anda else 0.0
    return amp if v > 0.3 else 0


def _vento(u, amp, fase, e):
    """Parado, de vez em quando, uma onda de vento corre o pelo."""
    return amp if e.vento and not e.anda and abs(u - (e.onda + 0.5) / ONDA) < 0.17 else 0


def _pelo(u, amp, fase, e):
    """O pelo solto (peito, juba): a onda do vento, e sempre ao andar."""
    return amp if (e.anda or e.vento) and abs(u - (e.onda + 0.5) / ONDA) < 0.17 else 0


def _cabeca(u, amp, fase, e):
    """A cabeça vem um quadro atrás do tronco, que já sobe e desce no desenho."""
    return amp if e.anda and e.onda % 4 in (0, 1) else 0


def _respiro(u, amp, fase, e):
    """Parado: o tronco murcha, a frente antes e a garupa depois."""
    return 0 if e.anda else amp * (math.sin(math.tau * (e.onda / ONDA - 0.15 * u + fase)) + 1) / 2


CANAIS = {"rabo": _rabo, "pendulo": _pendulo, "orelha": _orelha, "passo": _passo, "vento": _vento,
          "pelo": _pelo, "cabeca": _cabeca, "respiro": _respiro}


@dataclasses.dataclass(frozen=True)
class Estado:
    """Tudo o que muda o desenho de um quadro: a chave da imagem pronta."""

    onda: int = 0
    anda: bool = False
    vento: bool = False
    orelha: tuple[int, int] = (0, 0)  # (qual, quanto)
    olhos: bool = False  # fechados


QUIETO = Estado()


def animar(a: np.ndarray, pecas, e: Estado) -> np.ndarray:
    """O quadro ``a`` com as ``pecas`` no estado ``e``. Peça: {canal, caixa, linhas, de, amp, fase}; ``de``:
    1 se a base (que fica parada) é a última linha (ou coluna) da caixa, e não a primeira."""
    out = a.copy()
    for p in pecas:
        x0, y0, x1, y1 = p["caixa"]
        f, n = CANAIS[p["canal"]], (y1 - y0 if p["linhas"] else x1 - x0)
        ds = [round(f(i / (n - 1), p["amp"], p.get("fase", 0), e)) for i in range(n)]
        if any(ds):
            mover = deslocar_solto if p["canal"] == "rabo" else deslocar
            mover(out, p["caixa"], p["linhas"], ds[::-1] if p.get("de") else ds)
    return out


class Vida:
    """O movimento secundário de um pet com ``meta.magi.vida`` na folha: as ``pecas``; em ``quadros``, as de
    cada quadro e quanto a caixa anda nele (``"peça dx dy, ..."``); e, se a folha tiver o olho fechado
    desenhado, a ``palpebra`` (o quadro ``fechado``, o ``aberto`` e a ``caixa``). ``olhos``, por quadro: onde
    colar a pálpebra (``"dx dy"``), ``"auto"`` (os olhos se acham na imagem; é o padrão), ``"fechado"`` ou
    ``""`` (não pisca).

    ``tick`` diz o estado de agora e quando ele muda; ``imagem`` desenha (com cache de ``VIVAS_MAX``). O
    ritmo: parado, um passo de onda a cada ``ONDA_S``; andando, a onda anda com os quadros do andar."""

    def __init__(self, json_path: str | Path, folha, rng: random.Random, pisca: bool = True) -> None:
        d = json.loads(Path(json_path).read_text(encoding="utf-8"))
        v = d["meta"]["magi"]["vida"]
        img = str(Path(json_path).parent / d["meta"]["image"])
        cel = [f["frame"] for f in d["frames"]]
        for p in v["pecas"]:
            if p["canal"] not in CANAIS:
                raise ValueError(f"vida: canal {p['canal']!r}")
        grupos = [[self._peca(v["pecas"], *map(int, x.split())) for x in g.split(",") if x]
                  for g in v["quadros"]]
        por_xy: dict = {}
        for i, c in enumerate(cel):  # (o mesmo desenho em várias tags: vale a primeira)
            por_xy.setdefault((c["x"], c["y"]), i)
        self.pecas, self.olhos = {}, {}   # {índice na folha montada: ...}; sem entrada, o quadro fica como é
        for i, q in enumerate(folha.quadros):
            j = por_xy.get((q.x, q.y)) if getattr(q, "img", "") == img and q.mistura is None else None
            if j is not None:
                self.pecas[i] = grupos[j]
                self.olhos[i] = v["olhos"][j] if "olhos" in v else "auto"
        self.palpebra = None
        if "palpebra" in v:
            p = v["palpebra"]
            x0, y0, x1, y1 = p["caixa"]
            fe, ab = (QuadroM(c["x"], c["y"], c["w"], c["h"], 0, img=img)
                      for c in (cel[p["fechado"]], cel[p["aberto"]]))
            fe, ab = (a[y0:y1, x0:x1] for a in pixels([fe, ab]))
            self.palpebra = (x0, y0, (fe != ab).any(-1), fe.copy())
        self.rng, self.pisca = rng, pisca
        self.e = QUIETO
        self._onda_em = self._pisca_em = self._orelha_em = math.inf
        self._qual, self._calma = 0, 1
        self._antes: tuple | None = None
        self._ultimo = -math.inf
        self._prontas: OrderedDict = OrderedDict()

    @staticmethod
    def _peca(pecas, k: int, dx: int, dy: int) -> dict:
        x0, y0, x1, y1 = pecas[k]["caixa"]
        return {**pecas[k], "caixa": [x0 + dx, y0 + dy, x1 + dx, y1 + dy]}

    # -- o relógio
    def _sortear(self, mono: float) -> None:
        self._pisca_em = mono + self.rng.uniform(*PISCA_VIVA_S) if self.pisca else math.inf
        self._orelha_em = mono + self.rng.uniform(*ORELHA_CADA_S)
        self._onda_em = mono + ONDA_S

    def _andar_onda(self, passo: int) -> None:
        onda, vento = self.e.onda + passo, self.e.vento
        if onda >= ONDA:
            self._calma -= 1
            vento = self._calma < 0
            if vento:
                self._calma = self.rng.randint(*VENTO_CADA)
        self.e = dataclasses.replace(self.e, onda=onda % ONDA, vento=vento)

    def tick(self, mono: float, i: int, anda: tuple[int, int] | None) -> float:
        """``i``: o quadro na tela; ``anda``: (posição, quantos) no ciclo do andar (``fase_do_andar``).
        Devolve quando o desenho muda de novo."""
        if not 0 <= mono - self._ultimo < 2.0:  # fora de cena (ou o palco parado): recomeça
            self._sortear(mono)
        self._ultimo = mono
        self.e = dataclasses.replace(self.e, anda=anda is not None)
        if anda is None:
            if mono >= self._onda_em:
                self._andar_onda(1)
                self._onda_em = mono + ONDA_S
        else:
            if anda != self._antes:  # um quadro novo: alcança a fase do passo sem pular
                pos, n = anda
                falta = (pos * ONDA // n - self.e.onda) % ONDA
                self._andar_onda(min(falta, ONDA // n + 1))
            self._onda_em = mono + ONDA_S
        self._antes = anda
        if self.olhos.get(i) == "fechado":  # a folha piscou sozinha
            self._pisca_em = mono + self.rng.uniform(*PISCA_VIVA_S) if self.pisca else math.inf
        elif mono >= self._pisca_em + PISCA_S:
            self._pisca_em = mono + self.rng.uniform(*PISCA_VIVA_S)
        k = int((mono - self._orelha_em) / ORELHA_S) if mono >= self._orelha_em else -1
        if k >= len(ORELHA):
            self._orelha_em, k = mono + self.rng.uniform(*ORELHA_CADA_S), -1
            self._qual = self.rng.randint(0, 1)
        quanto = ORELHA[k] if k >= 0 else 0
        self.e = dataclasses.replace(self.e, orelha=(self._qual, quanto) if quanto else (0, 0),
                                     olhos=mono >= self._pisca_em)
        return min(self._onda_em if anda is None else math.inf,
                   self._pisca_em + PISCA_S if self.e.olhos else self._pisca_em,
                   self._orelha_em + (k + 1) * ORELHA_S if k >= 0 else self._orelha_em)

    # -- o desenho
    def colar_palpebra(self, a: np.ndarray, i: int) -> np.ndarray:
        x, y, m, fe = self.palpebra
        dx, dy = map(int, self.olhos[i].split())
        out = a.copy()
        out[y + dy:y + dy + m.shape[0], x + dx:x + dx + m.shape[1]][m] = fe[m]
        return out

    def imagem(self, i: int, img: QImage, espelho: bool, olhar, chave=None) -> QImage:
        """A imagem do quadro ``i`` agora. ``olhar(a, fechados)``: os pixels (no lado do desenho) com os olhos
        no ponto; ``chave``: o que mais muda o resultado dele."""
        if i not in self.pecas:
            return img
        k = (i, self.e, chave)
        r = self._prontas.get(k)
        if r is not None:
            self._prontas.move_to_end(k)
            return r
        a = _qimage_np(img)
        fechados = self.e.olhos and self.olhos[i] not in ("", "fechado")
        a = animar(olhar(a[:, ::-1] if espelho else a, fechados), self.pecas[i], self.e)
        r = self._prontas[k] = _np_qimage(a[:, ::-1] if espelho else a)
        if len(self._prontas) > VIVAS_MAX:
            self._prontas.popitem(last=False)
        return r


def ler_vida(json_path: str | Path, folha, rng: random.Random, pisca: bool = True) -> Vida | None:
    """A ``Vida`` da folha, se ela trouxer ``meta.magi.vida``; senão ``None`` (o pet fica como sempre foi)."""
    meta = json.loads(Path(json_path).read_text(encoding="utf-8")).get("meta", {})
    return Vida(json_path, folha, rng, pisca) if "vida" in meta.get("magi", {}) else None


__all__ = ["Estado", "Marcha", "Parado", "Passadas", "Passeio", "PlayerSaidas", "Rampa", "Vida", "animar",
           "desvio_do_corpo", "deslocar", "espelhar_no_corpo", "fase_do_andar", "fechar_olhos", "ler_avanco",
           "ler_desenhados", "ler_marcha", "ler_vida", "parecidos", "pixels", "respirar", "tags_da_marcha"]

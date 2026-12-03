"""W4 do SDD condessa-acessorios: os pets do The Witcher 3 no palco, o **corvo** e o **lobo branco**.

Os dois são pets de chão no molde do Pikachu (``pikachu.Pikachu`` é a base): com o acessório ``witcher`` à
vista na Condessa (``ator.acessorio``), eles **chegam andando** pela borda dos pets (R10: por enquanto
todos chegam andando, como o Pikachu), ficam no lugar deles (``Geometria.pontos_do_pet``) e, quando o
medalhão sai, **vão embora andando** pela mesma borda.

No santuário os dois também **dão licença** e só a seguem depois de ``pikachu.SEGUE_LONGE_S``, como o Pikachu
(``condessa_pontos.Licenca``; condessa-rotinas, M2).

- **corvo**: chega logo; parado, pisca de vez em quando. A gata não liga para ele.
- **lobo**: chega ``ATRASO_LOBO`` (3–6 s, D9: logo atrás do corvo) depois dele; a gata desconfia dele na chegada (D6); só no
  andar de baixo (D7: com ela lá em cima, ele espera deitado no pé da escada); quando ele aparece, o medalhão
  vibra (``ator.vibrar``); sentado, deitado e dormindo
  (mais à noite) e, de vez em quando, um uivo (mais à noite). ``MAGI_LOBO_ATRASO_S`` muda o atraso (prévias).
  **Olhos noturnos** (R11, design §6): com o peso da noite do céu ≥ ``NOITE_OLHOS`` os olhos amarelos da folha
  acendem quase brancos com um halo âmbar de 2 px, entrando e saindo em ``OLHOS_FADE_S`` (de olhos fechados, nada).

Arte de jogo: as folhas ficam **fora do repo**, em ``$MAGI_ACESSORIOS_DIR/pets/{lobo,corvo}/``
(``condessa-pet/pixel-art/witcher_folha.py``); sem elas, nada aparece. A do lobo com o
partir, o parar e o giro anda pela ``pet_vivo.Marcha``; sem eles, e no corvo, pelo passeio de antes.
"""

from __future__ import annotations

import logging
import os
import random
from collections import OrderedDict
from pathlib import Path

import numpy as np

from . import condessa_pontos as cp
from .geometria import Geometria
from .pet_vivo import Passadas
from .pikachu import Pikachu

log = logging.getLogger(__name__)

PETS_DIR = Path(os.environ.get("MAGI_ACESSORIOS_DIR") or Path.home() / ".local/share/magi/acessorios") / "pets"
ACESSORIO = "witcher"
ATRASO_LOBO = (3.0, 6.0)       # s depois do corvo (D9, Pedro 01/12: logo depois, não minutos)
NOITE_OLHOS = 0.5              # peso da noite (vivo_tecnica.pesos) a partir do qual os olhos acendem
OLHOS_FADE_S = 1.0
OLHOS_NIVEIS = 8               # degraus do fade (cache por quadro × degrau)
OLHO_ACESO = (255, 244, 186)   # o olho aceso (quase branco-quente: Pedro 01/12, "brilho mais forte")
OLHO_HALO = (255, 168, 40)     # o halo âmbar: 1 px forte + 1 px fraco em volta
HALO = ((1, 0.75, 210), (2, 0.35, 90))   # (raio, quanto puxa o pelo para o âmbar, alfa sobre o fundo)
OLHO_MAX_PX = 8                # amarelo em pedaço maior que isto não é olho


def olhos(a: np.ndarray) -> np.ndarray:
    """Máscara dos olhos do lobo num quadro RGBA: os pedacinhos amarelos (os olhos de bruxo da folha)."""
    r, g, b = (a[..., i].astype(int) for i in range(3))
    m = (r > 170) & (g > 140) & (b < 130) & (r - b > 80) & (a[..., 3] > 0)
    if not m.any():
        return m
    from .visual_recolor import _rotulos
    lab = _rotulos(m)
    tam = np.bincount(lab[m])
    return m & (tam[np.maximum(lab, 0)] <= OLHO_MAX_PX)


def acender(a: np.ndarray, f: float) -> np.ndarray:
    """O quadro com os olhos acesos na fração ``f`` (0…1): o olho vai para ``OLHO_ACESO`` e ganha o halo (``HALO``)."""
    m = olhos(a)
    if f <= 0 or not m.any():
        return a
    from .visual_recolor import _dilatar
    out = a.astype(float)
    out[m, :3] += (np.array(OLHO_ACESO) - out[m, :3]) * f
    dentro = m
    for raio, puxa, alfa in HALO:
        anel = _dilatar(m, raio) & ~dentro
        dentro = dentro | anel
        cheio = anel & (a[..., 3] > 0)
        out[cheio, :3] += (np.array(OLHO_HALO) - out[cheio, :3]) * puxa * f
        vazio = anel & (a[..., 3] == 0)
        out[vazio, :3] = OLHO_HALO
        out[vazio, 3] = alfa * f
    return np.clip(out.round(), 0, 255).astype(np.uint8)


def _peso_noite(sky) -> float:
    try:
        from .vivo_tecnica import pesos
        return float(pesos(sky).get("noite", 0.0))
    except Exception:   # céu num formato inesperado: sem brilho, nada quebra
        return 0.0


def _atraso_lobo(rng: random.Random) -> float:
    v = os.environ.get("MAGI_LOBO_ATRASO_S")
    if v:
        try:
            return max(0.0, float(v))
        except ValueError:
            log.warning("MAGI_LOBO_ATRASO_S inválido: %r", v)
    return rng.uniform(*ATRASO_LOBO)


class _PetDoJogo(Pikachu):
    """Base dos pets do Witcher: aparecem com o acessório à vista e se evitam no chão."""

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self.vizinho: _PetDoJogo | None = None   # o outro pet do Witcher (para não parar em cima dele)

    def _witcher(self) -> bool:
        return getattr(self.ator, "acessorio", None) == ACESSORIO

    def _ativo(self) -> bool:
        return self._witcher()

    def _pontos(self):
        return self.geo.pontos_do_pet(self.NOME)

    def _outros(self, piso: str) -> list[tuple[float, float]]:
        v = self.vizinho
        if v is None or not v.visivel or v.andando or v.piso != piso:
            return []
        return [self.geo.faixa(v.NOME, v.x)]

    def tick(self, mono, sky):
        self.eventos.clear()   # só o Pikachu tem quem leia os eventos (o rosto dela)
        return super().tick(mono, sky)


class Corvo(_PetDoJogo):
    NOME = "corvo"
    PRE = "cv"
    POSES = ("em-pe",)
    EXTRAS = ("piscar",)
    CHEGADA = "piscar"
    DESCONFIA = False
    VEL = 70.0
    PISCA = False           # o piscar dele é da folha (``cv-piscar``)
    NO_AR = (0, 1, 1, 1)    # (onda 0) o x só anda nos quadros no ar do pulinho; folha nova: ``avanco`` no json

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        qs = [self.folha.quadros[i] for i in self.folha.tags["cv:andar"].sequencia()]
        if self.passadas is not None:
            self.passadas.suave = True
        elif len(qs) == len(self.NO_AR):
            self.passadas = Passadas(self.NO_AR, self.VEL * sum(q.dur for q in qs) / 1000.0, suave=True)

    def _ocioso(self, mono: float, ms: float) -> None:
        if self.rng.random() < 0.6:
            self._one_shot("cv:piscar", ms)
        self._prox = mono + self.rng.uniform(6, 20)


class Lobo(_PetDoJogo):
    NOME = "lobo"
    PRE = "lb"
    POSES = ("em-pe", "sentado", "deitado", "dormindo")
    EXTRAS = ("uivar",)
    CHEGADA = None          # chega, para em pé e senta (o uivo fica para depois)
    DESCONFIA = True        # D6: a gata desconfia dele
    VEL = 95.0

    def __init__(self, *a, **kw) -> None:
        super().__init__(*a, **kw)
        self._desde: float | None = None     # quando o medalhão apareceu
        self._atraso = _atraso_lobo(self.rng)
        self.brilho = 0.0                     # os olhos acesos (0…1, com fade)
        self._acesos: OrderedDict = OrderedDict()

    def tick(self, mono, sky):
        antes = self._t
        mudou, prazo = super().tick(mono, sky)
        dt = 0.0 if antes is None else max(0.0, min(0.5, mono - antes))
        alvo = 1.0 if _peso_noite(sky) >= NOITE_OLHOS else 0.0
        nivel = round(self.brilho * OLHOS_NIVEIS)
        passo = dt / OLHOS_FADE_S
        self.brilho = min(alvo, self.brilho + passo) if alvo > self.brilho else max(alvo, self.brilho - passo)
        if self.visivel and self.brilho != alvo:
            prazo = min(prazo, mono + OLHOS_FADE_S / OLHOS_NIVEIS / 2)
        if self.visivel and round(self.brilho * OLHOS_NIVEIS) != nivel:
            mudou = True
        return mudou, prazo

    def _chave_viva(self):
        return round(self.brilho * OLHOS_NIVEIS)

    def _olhar(self, a, fechados):
        n = self._chave_viva()
        if fechados or n == 0:
            return super()._olhar(a, fechados)
        out = acender(a[..., [2, 1, 0, 3]], n / OLHOS_NIVEIS)[..., [2, 1, 0, 3]]  # (o quadro vem em BGRA)
        fora = a[..., 3] == 0  # o halo no ar: aqui os px são premultiplicados
        out[fora, :3] = np.round(out[fora, :3] * (out[fora, 3:] / 255.0)).astype(np.uint8)
        return out

    def _imagem(self):
        img = super()._imagem()
        n = self._chave_viva()
        if n == 0 or (self.vida is not None and self.player.indice in self.vida.pecas):
            return img
        chave = (self.player.indice, n, self._fase)
        r = self._acesos.get(chave)
        if r is None:
            from .visual_recolor import _np, _qimage
            r = _qimage(acender(_np(img), n / OLHOS_NIVEIS), img.format())
            self._acesos[chave] = r
            if len(self._acesos) > 64:
                self._acesos.popitem(last=False)
        return r

    def _olhos(self, a):
        from .visual_recolor import _rotulos
        m = olhos(a[..., [2, 1, 0, 3]])  # (o quadro vem em BGRA)
        if not m.any():
            return []
        lab = _rotulos(m)
        caixas = []
        for k in np.unique(lab[m]):
            ys, xs = np.nonzero((lab == k) & m)
            y0, x0, y1, x1 = int(ys.min()) - 1, int(xs.min()) - 1, int(ys.max()) + 1, int(xs.max()) + 1
            # o contorno escuro do olho continua até 2 px para trás
            escuro = (a[y0:y1 + 1, x1 + 1:x1 + 3, :3].max(-1) < 110).any(0)
            caixas.append((y0, x0, y1, x1 + int(escuro.sum())))
        return caixas

    def _ativo(self) -> bool:
        if not self._witcher():
            self._desde = None
            return False
        agora = self._t or 0.0
        if self._desde is None:
            self._desde, self._atraso = agora, _atraso_lobo(self.rng)
        return agora - self._desde >= self._atraso or self.visivel

    def _cerebro(self, mono: float) -> None:
        antes = self.visivel
        super()._cerebro(mono)
        if self.visivel and not antes:   # o medalhão sente o lobo chegando
            vibrar = getattr(self.ator, "vibrar", None)
            if vibrar is not None:
                vibrar(mono)

    def _ocioso(self, mono: float, ms: float) -> None:
        noite, r = self._noite(), self.rng.random()
        p = self.pose
        if p == "em-pe":
            if r < (0.25 if noite else 0.08):
                self._atirar("lb:uivar", "sentado", ms)
            else:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(20, 50)
        elif p == "sentado":
            if r < (0.6 if noite else 0.4):
                self._para("deitado", ms)
            elif r < (0.7 if noite else 0.5):
                self.player.tocar("lb:uivar", ms, loop=False, destino="lb:sentado")
            elif r < 0.75:
                self._para("em-pe", ms)
            self._prox = mono + self.rng.uniform(40, 120)
        elif p == "deitado":
            if r < (0.7 if noite else 0.35):
                self._para("dormindo", ms)
            elif r < 0.8:
                self._para("sentado", ms)
            self._prox = mono + self.rng.uniform(60, 180)
        elif p == "dormindo":
            if not noite or r < 0.15:
                self._para("deitado", ms)
            self._prox = mono + self.rng.uniform(120, 360) * (2 if noite else 1)
        else:
            self._para("sentado", ms)
            self._prox = mono + 5


def criar(ator, gata=None, geo: Geometria | None = None) -> list[_PetDoJogo]:
    """[corvo, lobo] com as folhas no PC (fora do repositório); sem elas, nenhum. ``MAGI_NO_ACESSORIOS=1``
    desliga (R12)."""
    if os.environ.get("MAGI_NO_ACESSORIOS") == "1":
        return []
    geo = geo or cp.GEO
    out: list[_PetDoJogo] = []
    for cls in (Corvo, Lobo):
        js = PETS_DIR / cls.NOME / f"{cls.NOME}-sheet.json"
        if not js.exists() or cls.NOME not in geo.bordas:
            continue
        try:
            out.append(cls(ator, gata, json_path=js, geo=geo))
        except (OSError, KeyError, ValueError) as e:
            log.warning("%s desligado: %s", cls.NOME, e)
    if len(out) == 2:
        out[0].vizinho, out[1].vizinho = out[1], out[0]
    return out


__all__ = ["ACESSORIO", "ATRASO_LOBO", "NOITE_OLHOS", "Corvo", "Lobo", "PETS_DIR", "acender", "criar", "olhos"]

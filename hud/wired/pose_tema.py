"""A pose de um tema (SDD ``netrunner``, 2026-12-06): uma folha própria do cenário inteiro que faz uma rotina
dela num lugar dele (em Night City, o netrunner: ela deita na cadeira do canto, pluga o cabo e fica na rede).

A arte é do tema e mora **fora do repo**, na pasta dele (``[[cenario.pose]]`` no ``tema.toml``):

- ``folha``: o ``.json`` do Aseprite (json-array, ``frameTags``, ``ref`` por quadro: o ponto que vai nos pés
  dela) e o PNG dela, **recolorido** com a roupa;
- ``por_cima``: a folha do que fica na frente dela (a frente da cadeira, o cabo), **nunca recolorida**;
- ``ela_cima``: a folha dela que fica por cima do ``por_cima`` (o cabelo sobre a cabeceira, os dedos no
  plugue), recolorida **junto** com a ``folha`` (``juntas``): recoloridas separadas sobram pedacinhos da cor
  dela de sempre;
- ``passos``: ``[tag, mín, máx]`` na ordem; ``mín = máx = 0`` é uma vez só, senão a tag fica em laço por um
  tempo sorteado (s) e sai no fim de uma volta;
- ``saida``: ``{laço = tag}``: encerrada antes do fim (conversa, sono, troca de cenário), ela sai do laço
  pela primeira ``tag`` depois dele (deitada → levantar; plugada → desplugar);
- ``rastro``: as tags com o neon (o ``sandevistan.Rastro`` no ``ESTILO_NEON``: as 2 silhuetas de antes,
  atrás dela);
- ``roupa``: o acessório do jogo sem o qual a pose não vale (itens de um jogo só com ele ativo).

Nada seco: ela entra e sai da pose por uma **ponte** em pontilhado (Bayer 4×4 presa nos pés) do quadro de pé
dela para o primeiro da pose, e do último para o de pé.

Memória: as três folhas ficam comprimidas (``folhas.Quadros``, com o cache em disco da abertura): ~1,8 MB.
Decodificados, só os últimos ``CACHE`` quadros de cada e as ``CACHE`` duplas recoloridas (290×330: ~380 KB
cada imagem; ~15 MB no pior caso). As folhas só são lidas quando ela vai fazer a pose (a abertura do HUD não
muda): ~390 ms na primeira vez de todas, ~2 ms depois (o cache em disco).
"""
from __future__ import annotations

import json
import logging
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage, QImageReader, QPainter

from . import sandevistan
from .folhas import BAYER4, QuadroM, Quadros, _np_qimage, _qimage_np
from .sprites import Folha, Tag

log = logging.getLogger(__name__)

#: a ponte em pontilhado para dentro e para fora da pose: quadros e duração de cada
PONTE_N, PONTE_MS = 4, 70
#: quadros decodificados (e duplas recoloridas) guardados por folha: um laço inteiro (8 quadros) cabe
CACHE = 8


class PoseTema(NamedTuple):
    """``[[cenario.pose]]`` lido do ``tema.toml`` (caminhos já absolutos)."""

    nome: str
    rotina: str
    folha: Path
    por_cima: Path | None = None
    ela_cima: Path | None = None
    roupa: str = ""
    rastro: tuple[str, ...] = ()
    passos: tuple[tuple[str, float, float], ...] = ()
    saida: tuple[tuple[str, str], ...] = ()


def _rel_ok(v: object) -> bool:
    return (isinstance(v, str) and v.endswith((".png", ".json")) and ".." not in v and v.count("/") <= 1
            and not v.startswith("/"))


def ler_poses(bruto: object, pasta: Path, tema: str = "") -> tuple[PoseTema, ...]:
    """As ``[[cenario.pose]]`` bem formadas (as estranhas ficam de fora, com aviso). Os arquivos moram na
    pasta do tema (uma subpasta no máximo, nada de ``..``)."""
    out = []
    for e in bruto if isinstance(bruto, list) else ():
        try:
            ok = (isinstance(e, dict) and isinstance(e.get("nome"), str) and e["nome"]
                  and isinstance(e.get("rotina"), str) and e["rotina"]
                  and _rel_ok(e.get("folha")) and str(e["folha"]).endswith(".json")
                  and all(e.get(k) is None or (_rel_ok(e[k]) and str(e[k]).endswith(".png"))
                          for k in ("por_cima", "ela_cima"))
                  and isinstance(e.get("roupa", ""), str))
            passos = tuple((str(t), float(a), float(b)) for t, a, b in e.get("passos") or ()) if ok else ()
            ok = ok and bool(passos) and all(0 <= a <= b for _, a, b in passos)
            rastro = tuple(str(t) for t in e.get("rastro") or ()) if ok else ()
            saida = tuple((str(k), str(v)) for k, v in (e.get("saida") or {}).items()) if ok else ()
        except (TypeError, ValueError, AttributeError):
            ok = False
        if not ok:
            log.warning("tema %s: [[cenario.pose]] %r ignorada", tema, e)
            continue
        arq = {k: (pasta / e[k]).absolute() if e.get(k) else None for k in ("folha", "por_cima", "ela_cima")}
        out.append(PoseTema(e["nome"], e["rotina"], arq["folha"], arq["por_cima"], arq["ela_cima"],
                            e.get("roupa", ""), rastro, passos, saida))
    return tuple(out)


def arquivos(p: PoseTema) -> tuple[Path, ...]:
    """Os arquivos da pose (o ``.json``, o PNG dela e as camadas)."""
    out = [p.folha]
    try:
        d = json.loads(p.folha.read_text(encoding="utf-8"))
        out.append(p.folha.parent / d.get("meta", {}).get("image", p.folha.with_suffix(".png").name))
    except (OSError, ValueError, AttributeError):
        out.append(p.folha.with_suffix(".png"))
    return tuple(out + [c for c in (p.por_cima, p.ela_cima) if c is not None])


# ---------------------------------------------------------------- as folhas


class FolhasPose:
    """As três folhas da pose, com os mesmos quadros (o ``ref`` de cada um vem do ``.json``)."""

    def __init__(self, p: PoseTema, cache: int = CACHE) -> None:
        f = Folha.carregar(p.folha)
        d = json.loads(p.folha.read_text(encoding="utf-8"))
        frames = d["frames"] if isinstance(d["frames"], list) else list(d["frames"].values())
        self.refs = [tuple(int(v) for v in fr.get("ref") or (0, 0)) for fr in frames]
        self.tags: dict[str, Tag] = dict(f.tags)
        self.durs = [q.dur for q in f.quadros]
        self.tamanhos = [(q.w, q.h) for q in f.quadros]

        def quadros(img: Path | None) -> Quadros | None:
            if img is None:
                return None
            if QImageReader(str(img)).size() != QImageReader(str(f.imagem)).size():
                raise ValueError(f"{img.name}: outro tamanho que a folha")
            qs = [QuadroM(q.x, q.y, q.w, q.h, q.dur, img=str(img), ref=r)
                  for q, r in zip(f.quadros, self.refs, strict=True)]
            return Quadros(Folha(img, qs, {}), cache=cache)

        self.ela = quadros(f.imagem)
        self.por_cima = quadros(p.por_cima)
        self.ela_cima = quadros(p.ela_cima)
        self._juntas: dict[tuple, tuple[QImage, QImage | None]] = {}
        self._cache_n = cache

    def __len__(self) -> int:
        return len(self.durs)

    def juntas(self, i: int, visual, chave_visual=None) -> tuple[QImage, QImage | None]:
        """(ela, ela_cima) do quadro ``i`` recoloridas juntas por ``visual`` (fn QImage → QImage; ``None`` =
        as cores da folha)."""
        k = (i, chave_visual if chave_visual is not None else id(visual))
        r = self._juntas.get(k)
        if r is None:
            ela = self.ela.imagem(i)
            cima = self.ela_cima.imagem(i) if self.ela_cima is not None else None
            r = juntas(ela, cima, visual)
            self._juntas[k] = r
            while len(self._juntas) > self._cache_n:
                self._juntas.pop(next(iter(self._juntas)))
        return r


def juntas(ela: QImage, cima: QImage | None, visual) -> tuple[QImage, QImage | None]:
    """Recolore ``ela`` e ``cima`` como uma figura só e separa de novo (o ``recolor_juntas`` da arte): a
    recolor vê o cabelo inteiro e não deixa pedacinho na cor de sempre."""
    if visual is None:
        return ela, cima
    a = _qimage_np(ela)
    if cima is None:
        return visual(ela), None
    c = _qimage_np(cima)
    mc = c[..., 3] > 0
    junta = a.copy()
    junta[mc] = c[mc]
    r = _qimage_np(visual(_np_qimage(junta)))
    so_ela = (a[..., 3] > 0) & ~mc
    oe = np.zeros_like(a)
    oe[so_ela] = r[so_ela]
    oe[(a[..., 3] > 0) & mc] = a[(a[..., 3] > 0) & mc]   # embaixo da ela-cima: não aparece
    oc = np.zeros_like(c)
    oc[mc] = r[mc]
    return _np_qimage(oe), _np_qimage(oc)


def ponte(a: np.ndarray, ref_a: tuple[int, int], b: np.ndarray, ref_b: tuple[int, int], t: float
          ) -> tuple[np.ndarray, tuple[int, int]]:
    """O pontilhado de ``a`` para ``b`` (ARGB premultiplicado) na fração ``t``, presos pelos pés: (imagem,
    ref).
    Cada pixel vem inteiro de um dos dois (Bayer 4×4 presa no ref): nada de cor nova."""
    x0 = min(-ref_a[0], -ref_b[0])
    y0 = min(-ref_a[1], -ref_b[1])
    x1 = max(a.shape[1] - ref_a[0], b.shape[1] - ref_b[0])
    y1 = max(a.shape[0] - ref_a[1], b.shape[0] - ref_b[1])
    w, h = x1 - x0, y1 - y0
    ref = (-x0, -y0)
    pa = np.zeros((h, w, 4), np.uint8)
    pb = np.zeros_like(pa)
    for src, r, dst in ((a, ref_a, pa), (b, ref_b, pb)):
        ox, oy = ref[0] - r[0], ref[1] - r[1]
        dst[oy:oy + src.shape[0], ox:ox + src.shape[1]] = src
    ys = (np.arange(h) - ref[1]) % 4
    xs = (np.arange(w) - ref[0]) % 4
    usa_b = (BAYER4[ys[:, None], xs[None, :]] + 0.5) / 16.0 < t
    return np.where(usa_b[..., None], pb, pa), ref


def conferir(p: PoseTema) -> list[str]:
    """Os problemas da pose (vazio = boa): arquivos, tamanhos, tags dos passos e da saída, ``ref``."""
    erros = []
    try:
        f = FolhasPose(p, cache=1)
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [f"pose {p.nome}: folha ilegível ({e})"]
    if f.ela is None or not len(f):
        return [f"pose {p.nome}: folha vazia"]
    for t, _a, _b in p.passos:
        if t not in f.tags:
            erros.append(f"pose {p.nome}: o passo {t} não é tag da folha")
    nomes = [t for t, _a, _b in p.passos]
    for laco, alvo in p.saida:
        if laco not in nomes or alvo not in nomes:
            erros.append(f"pose {p.nome}: saída {laco} → {alvo} fora dos passos")
    for t in p.rastro:
        if t not in f.tags:
            erros.append(f"pose {p.nome}: rastro {t} não é tag da folha")
    for i, (w, h) in enumerate(f.tamanhos):
        rx, ry = f.refs[i]
        if not (0 <= rx <= w and 0 <= ry <= h):
            erros.append(f"pose {p.nome}: quadro {i} com o ref fora do quadro")
            break
    for c, q in (("por_cima", p.por_cima), ("ela_cima", p.ela_cima)):
        if q is not None and not q.is_file():
            erros.append(f"pose {p.nome}: falta o {c}")
    return erros


# ---------------------------------------------------------------- a pose em curso


@dataclass
class EmCurso:
    """A pose andando: a ponte de entrada, os ``passos`` (com os laços sorteados) e a ponte de saída.

    ``quadro(t)`` diz o que pintar: ``("ponte", fração da pose, índice)`` ou ``("pose", índice)``; ``None``
    quando acabou."""

    pose: PoseTema
    folhas: FolhasPose
    ini: float
    rng: random.Random = field(default_factory=random.Random)
    _passo: int = -1               # -1: a ponte de entrada; len(passos): a de saída
    _passo_ini: float = 0.0
    _laco_fim: float | None = None
    _encerrar: bool = False
    acabou: bool = False

    def __post_init__(self) -> None:
        self._passo_ini = self.ini
        self._saida = dict(self.pose.saida)

    # o tempo de cada parte
    def _seq(self, tag: str) -> list[int]:
        return self.folhas.tags[tag].sequencia()

    def _volta_ms(self, tag: str) -> float:
        return float(sum(self.folhas.durs[i] for i in self._seq(tag)))

    def _dur(self, i: int) -> float | None:
        """A duração da parte ``i`` (``None`` = um laço ainda sem fim marcado)."""
        n = len(self.pose.passos)
        if i < 0 or i >= n:
            return PONTE_N * PONTE_MS
        tag, a, b = self.pose.passos[i]
        volta = self._volta_ms(tag)
        if a == b == 0:
            return volta
        if self._laco_fim is None:
            return None
        voltas = max(1, -(-(self._laco_fim - self._passo_ini) // max(1.0, volta)))
        return voltas * volta

    def _entrar(self, i: int, t: float) -> None:
        n = len(self.pose.passos)
        while 0 <= i < n and self._encerrar and self._eh_laco(i):
            i = self._depois(i)
        self._passo, self._passo_ini = i, t
        self._laco_fim = None
        if 0 <= i < n and self._eh_laco(i):
            _tag, a, b = self.pose.passos[i]
            self._laco_fim = t + self.rng.uniform(a, b) * 1000.0

    def _eh_laco(self, i: int) -> bool:
        _t, a, b = self.pose.passos[i]
        return not (a == b == 0)

    def _depois(self, i: int) -> int:
        """O passo depois do laço ``i`` encerrado: a primeira tag de saída depois dele (ou o seguinte)."""
        alvo = self._saida.get(self.pose.passos[i][0])
        if alvo is not None:
            for j in range(i + 1, len(self.pose.passos)):
                if self.pose.passos[j][0] == alvo:
                    return j
        return i + 1

    def avancar(self, t: float) -> None:
        n = len(self.pose.passos)
        while not self.acabou:
            d = self._dur(self._passo)
            if d is None or t < self._passo_ini + d:
                return
            fim = self._passo_ini + d
            if self._passo >= n:
                self.acabou = True
                return
            prox = self._depois(self._passo) if self._encerrar and 0 <= self._passo < n and self._eh_laco(
                self._passo) else self._passo + 1
            self._entrar(prox, fim)

    def encerrar(self, t: float) -> None:
        """Sair já: o laço em curso acaba no fim da volta e ela vai pela ``saida``; o que é uma vez só
        termina antes."""
        if self._encerrar:
            return
        self.avancar(t)
        self._encerrar = True
        n = len(self.pose.passos)
        if self._passo < 0:   # ainda na ponte de entrada: volta por ela mesma
            feito = min(PONTE_N * PONTE_MS, t - self._passo_ini)
            self._passo, self._passo_ini = n, t - (PONTE_N * PONTE_MS - feito)
        elif 0 <= self._passo < n and self._eh_laco(self._passo):
            self._laco_fim = t

    @property
    def encerrando(self) -> bool:
        return self._encerrar

    @property
    def tag(self) -> str | None:
        """A tag da folha em curso (``None`` nas pontes)."""
        n = len(self.pose.passos)
        return self.pose.passos[self._passo][0] if 0 <= self._passo < n else None

    def _no_passo(self, t: float) -> tuple[int, float]:
        """(índice do quadro, ms até o próximo) no passo em curso."""
        seq = self._seq(self.tag)
        volta = self._volta_ms(self.tag)
        dt = (t - self._passo_ini) % max(1.0, volta) if self._eh_laco(self._passo) else t - self._passo_ini
        acc = 0.0
        for i in seq:
            acc += self.folhas.durs[i]
            if dt < acc:
                return i, acc - dt
        return seq[-1], 1.0

    def quadro(self, t: float) -> tuple | None:
        self.avancar(t)
        if self.acabou:
            return None
        n = len(self.pose.passos)
        if 0 <= self._passo < n:
            return ("pose", self._no_passo(t)[0])
        k = min(PONTE_N - 1, int((t - self._passo_ini) // PONTE_MS))
        if self._passo < 0:
            return ("ponte", (k + 1) / (PONTE_N + 1), self._seq(self.pose.passos[0][0])[0])
        return ("ponte", (PONTE_N - k) / (PONTE_N + 1), self._seq(self.pose.passos[-1][0])[-1])

    def prazo_ms(self, t: float) -> float:
        """Quando o quadro muda (ms, no relógio de ``t``)."""
        self.avancar(t)
        if self.acabou:
            return t
        n = len(self.pose.passos)
        if 0 <= self._passo < n:
            return t + self._no_passo(t)[1]
        return self._passo_ini + (int((t - self._passo_ini) // PONTE_MS) + 1) * PONTE_MS


# ---------------------------------------------------------------- no palco


class Atuacao:
    """A pose no palco: ``EmCurso`` + o neon (``sandevistan.Rastro`` no ``ESTILO_NEON``) + a pintura das três
    camadas. Coordenadas: ``(px, py)`` são os pés dela no dispositivo; ``k`` a escala inteira."""

    def __init__(self, pose: PoseTema, folhas: FolhasPose, t_ms: float, rng: random.Random | None = None,
                 estilo: sandevistan.Estilo = sandevistan.ESTILO_NEON) -> None:
        self.pose, self.folhas = pose, folhas
        self.em = EmCurso(pose, folhas, t_ms, rng or random.Random())
        self.estilo = estilo
        self.rastro: sandevistan.Rastro | None = None
        self._mapas = sandevistan.Mapas(limite=8)
        self._ultimo: int | None = None
        self._ponte: dict = {}

    @property
    def acabou(self) -> bool:
        return self.em.acabou and (self.rastro is None or self.rastro.acabou(self._t))

    _t = 0.0

    def encerrar(self, t_ms: float) -> None:
        self.em.encerrar(t_ms)

    def tick(self, t_ms: float) -> tuple | None:
        """Anda a pose e o neon: semeia a silhueta do quadro que acabou de sair (nas tags do ``rastro``)."""
        self._t = t_ms
        q = self.em.quadro(t_ms)
        i = q[1] if q is not None and q[0] == "pose" else None
        tag = self.em.tag
        if i is not None and i != self._ultimo:
            if tag in self.pose.rastro and self._ultimo is not None:
                if self.rastro is None or self.rastro.desligou is not None:
                    self.rastro = sandevistan.Rastro(self.estilo, self._mapas)
                j = self._ultimo
                w, h = self.folhas.tamanhos[j]
                ref = self.folhas.refs[j]
                self.rastro.semear(t_ms, ("pose", self.pose.nome, j), lambda j=j: self.folhas.ela.imagem(j),
                                   -ref[0], -ref[1])
            elif self.rastro is not None:
                self.rastro.desligar(t_ms)
            self._ultimo = i
        if q is None and self.rastro is not None:
            self.rastro.desligar(t_ms)
        if self.rastro is not None and self.rastro.acabou(t_ms):
            self.rastro = None
        return q

    def prazo_ms(self, t_ms: float) -> float:
        p = self.em.prazo_ms(t_ms)
        if self.rastro is not None and self.rastro.desligou is not None:
            p = min(p, t_ms + 30.0)
        return p

    def desenho(self, t_ms: float) -> tuple:
        q = self.em.quadro(t_ms)
        r = () if self.rastro is None else tuple((id(c), nv) for c, nv in self.rastro.visiveis(t_ms))
        return (q, r)

    def caixa(self, q: tuple | None) -> tuple[int, int, int, int]:
        """(x, y, w, h) do quadro da pose em volta dos pés (px do sprite)."""
        i = q[-1] if q is not None else self.em._seq(self.pose.passos[0][0])[0]
        w, h = self.folhas.tamanhos[i]
        rx, ry = self.folhas.refs[i]
        return -rx, -ry, w, h

    def pintar(self, p: QPainter, t_ms: float, px: int, py: int, k: int, visual, chave_visual,
               corpo: tuple[QImage, tuple[int, int]] | None) -> QRect:
        """Pinta o neon, ela (recolorida junto da ``ela_cima``), o ``por_cima`` e a ``ela_cima``; na ponte, o
        pontilhado de ``corpo`` (a imagem dela de pé, com o ref) para a pose. Devolve a área pintada."""
        q = self.em.quadro(t_ms)
        if self.rastro is not None:
            self.rastro.pintar(p, t_ms, lambda c, im: QRect(px + round(c.x) * k, py + round(c.y) * k,
                                                             im.width() * k, im.height() * k))
        if q is None:
            return QRect()
        i = q[-1]
        ela, cima = self.folhas.juntas(i, visual, chave_visual)
        ref = self.folhas.refs[i]
        if q[0] == "ponte" and corpo is not None:
            chave = (q[1], i, corpo[0].cacheKey(), chave_visual)
            r = self._ponte.get(chave)
            if r is None:
                b = _qimage_np(ela)
                if cima is not None:
                    c = _qimage_np(cima)
                    b[c[..., 3] > 0] = c[c[..., 3] > 0]
                arr, rp = ponte(_qimage_np(corpo[0]), corpo[1], b, ref, q[1])
                r = (_np_qimage(arr), rp)
                if len(self._ponte) > 2 * PONTE_N:
                    self._ponte.clear()
                self._ponte[chave] = r
            img, rp = r
            area = QRect(px - rp[0] * k, py - rp[1] * k, img.width() * k, img.height() * k)
            p.drawImage(area, img)
            cima = None
        else:
            area = QRect(px - ref[0] * k, py - ref[1] * k, ela.width() * k, ela.height() * k)
            p.drawImage(area, ela)
        dst = QRect(px - ref[0] * k, py - ref[1] * k, ela.width() * k, ela.height() * k)
        if self.folhas.por_cima is not None:
            p.drawImage(dst, self.folhas.por_cima.imagem(i))
        if cima is not None:
            p.drawImage(dst, cima)
        return area.united(dst)


__all__ = ["CACHE", "Atuacao", "EmCurso", "FolhasPose", "PONTE_MS", "PONTE_N", "PoseTema", "arquivos",
           "conferir", "juntas", "ler_poses", "ponte"]

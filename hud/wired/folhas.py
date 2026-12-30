"""Várias folhas de sprite numa só (``sprites.Folha``): um ``sprites.Player`` toca tags de temas diferentes.

A Condessa tem a folha oficial (``condessa-sheet``) e os temas da onda 2 em ``images/condessa/<tema>/``
(fogueira, costas2, terreno, comer, comer2, expr2; formato em ``hud/tools/condessa_temas.py``); a gata
Ayanami tem a dela. Cada tema tem **canvas próprio** e um **ponto de encaixe** por quadro (``ref``: o
ponto que vai na posição dela no palco, x do corpo e linha do chão). O ``Montador`` junta tudo numa folha só:

- as tags de um tema entram com namespace (``fogueira:sentar``): há nomes repetidos entre as folhas
  (``acordar`` na oficial e na fogueira);
- cada quadro é um ``QuadroM`` (o recorte de uma PNG, com o ``ref``, espelhado ou não) ou uma
  **mistura pontilhada** de dois quadros (``mistura``): o dissolve das pontes entre poses que não têm
  quadro em comum. Cada pixel vem inteiro de um dos dois (matriz de Bayer 4×4 presa no ponto de
  encaixe): nada de cor nova, nada reamostrado;
- uma tag nova pode ser uma sequência qualquer de quadros já existentes (a ponte + a tag do tema), que
  o montador copia para o fim da folha (o ``Player`` só conhece tags contíguas).

``Quadros`` guarda as imagens: lidas uma vez, cada quadro distinto comprimido (zlib), só os últimos
``cache`` decodificados.
"""

from __future__ import annotations

import hashlib
import json
import zlib
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import qVersion
from PySide6.QtGui import QImage

from . import cabelo_solto, cache_disco
from .sprites import Folha, Quadro, Tag

_FMT = QImage.Format.Format_ARGB32_Premultiplied
NIVEL_ZLIB = 1  # 6 dá ~7 MB em vez de ~10 MB, mas dobra o tempo de carga (~2,2 s)
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.int16)


@dataclass(frozen=True)
class QuadroM(Quadro):
    """Quadro de uma folha montada: o recorte (x, y, w, h) de ``img``, colado com ``ref`` na posição
    dela; ``espelho`` = virado na horizontal (o ``ref`` já vem espelhado); ``mistura`` = (a, b, t): o
    dissolve pontilhado de ``a`` para ``b`` na fração ``t`` (0..1), no canvas que cobre os dois; ``origem`` =
    o quadro da folha que este **redesenha** (mesmo canvas e ``ref``, o corpo igual; ``cabelo_dormindo``):
    os pixels vêm de ``img``, e a âncora dos acessórios e as máscaras da frente vêm da ``origem``;
    ``cabelo`` = os mapas do cabelo solto ao longo do tempo do quadro (``cabelo_solto``; vazio = parado). Não
    entra na comparação: com ou sem ele, é o mesmo quadro (âncoras, bocas e regras)."""

    img: str = ""
    ref: tuple[int, int] = (0, 0)
    espelho: bool = False
    mistura: tuple | None = None
    origem: QuadroM | None = None
    cabelo: tuple[int, ...] = field(default=(), compare=False)


VAZIO = QuadroM(0, 0, 1, 1, 1000, img="", ref=(0, 0))  # quadro transparente (sumir/surgir por dissolve)


def com_dur(q: QuadroM, dur: int) -> QuadroM:
    return QuadroM(q.x, q.y, q.w, q.h, int(dur), img=q.img, ref=q.ref, espelho=q.espelho, mistura=q.mistura,
                   origem=q.origem, cabelo=q.cabelo)


def espelhar(q: QuadroM) -> QuadroM:
    if q.mistura is not None:   # o dissolve: o dos dois espelhados (``espelho`` numa mistura não vira nada)
        a, b, t = q.mistura
        return misturar(espelhar(a), espelhar(b), t, q.dur)
    return QuadroM(q.x, q.y, q.w, q.h, q.dur, img=q.img, ref=(q.w - q.ref[0], q.ref[1]),
                   espelho=not q.espelho, mistura=q.mistura, origem=q.origem, cabelo=q.cabelo)


def misturar(a: QuadroM, b: QuadroM, t: float, dur: int) -> QuadroM:
    """Quadro do dissolve de ``a`` para ``b`` em ``t``: canvas = a união dos dois, encaixados pelo ref. O
    cabelo dos dois é o do primeiro passo (``Montador.add_tag`` troca o de ``a`` se ele acabou de tocar)."""
    x0 = min(-a.ref[0], -b.ref[0])
    y0 = min(-a.ref[1], -b.ref[1])
    x1 = max(a.w - a.ref[0], b.w - b.ref[0])
    y1 = max(a.h - a.ref[1], b.h - b.ref[1])
    return QuadroM(0, 0, x1 - x0, y1 - y0, int(dur), img="", ref=(-x0, -y0), mistura=(a, b, float(t)))


def ponte(a: QuadroM, b: QuadroM, passos: int, dur: int) -> list[QuadroM]:
    """Os ``passos`` quadros intermediários do dissolve de ``a`` para ``b`` (sem os dois extremos)."""
    return [misturar(a, b, (i + 1) / (passos + 1), dur) for i in range(passos)]


class Montador:
    """Junta folhas e tags sintéticas numa ``sprites.Folha`` (ver o docstring do módulo)."""

    def __init__(self) -> None:
        self.quadros: list[QuadroM] = []
        self.tags: dict[str, Tag] = {}
        self.extras: dict[str, dict] = {}  # meta.magi de cada tema
        self.imagem: Path | None = None
        self.mapas = cabelo_solto.Mapas()
        #: mapas de tags que não estão na folha (a ``fogueira:erguer``, montada pelo ator): {nome: por quadro}
        self.cabelo_extra: dict[str, list[tuple[int, ...]]] = {}

    def tag(self, nome: str) -> list[QuadroM]:
        t = self.tags[nome]
        return [self.quadros[i] for i in t.sequencia()]

    def add_tag(self, nome: str, quadros: list[QuadroM]) -> None:
        de = len(self.quadros)
        quadros = list(quadros)
        cab = self.cabelo_extra.get(nome)
        if cab is not None and len(cab) == len(quadros):
            quadros = [replace(q, cabelo=c) for q, c in zip(quadros, cab, strict=True)]
        antes = None                   # o último quadro inteiro que tocou
        for i, q in enumerate(quadros):
            if q.mistura is None:
                antes = q
            elif antes is not None and antes.cabelo and q.mistura[0] == antes:
                a, b, t = q.mistura    # o dissolve parte do cabelo como ele ficou, não do primeiro passo
                quadros[i] = replace(q, mistura=(replace(a, cabelo=antes.cabelo[-1:]), b, t))
        self.quadros += quadros
        self.tags[nome] = Tag(nome, de, len(self.quadros) - 1)

    def add_folha(self, json_path: str | Path, prefixo: str = "", ref: tuple[int, int] | None = None) -> None:
        """Lê uma folha json-array do Aseprite; ``ref`` padrão por quadro = ``frames[i].ref`` (ou o dado)."""
        json_path = Path(json_path)
        d = json.loads(json_path.read_text(encoding="utf-8"))
        frames = d["frames"]
        if isinstance(frames, dict):
            frames = list(frames.values())
        img = str(json_path.parent / d.get("meta", {}).get("image", json_path.with_suffix(".png").name))
        if self.imagem is None:
            self.imagem = Path(img)
        base = len(self.quadros)
        for f in frames:
            r = f.get("ref") or ref or (0, 0)
            fr = f["frame"]
            self.quadros.append(QuadroM(fr["x"], fr["y"], fr["w"], fr["h"], int(f.get("duration", 100)),
                                        img=img, ref=(int(r[0]), int(r[1]))))
        for t in d.get("meta", {}).get("frameTags", []):
            nome = f"{prefixo}{t['name']}"
            self.tags[nome] = Tag(nome, base + int(t["from"]), base + int(t["to"]),
                                  t.get("direction", "forward"))
        nomes = {t["name"]: int(t["to"]) - int(t["from"]) + 1 for t in d.get("meta", {}).get("frameTags", [])}
        for nome, cab in self.mapas.carregar(json_path, nomes).items():
            t = self.tags.get(f"{prefixo}{nome}") if nome in nomes else None
            if t is None:
                self.cabelo_extra[f"{prefixo}{nome}"] = cab
                continue
            for i, c in zip(range(t.de, t.ate + 1), cab, strict=True):
                self.quadros[i] = replace(self.quadros[i], cabelo=c)
        if prefixo:
            self.extras[prefixo.rstrip(":")] = d.get("meta", {}).get("magi", {})

    def folha(self) -> Folha:
        return Folha(self.imagem or Path(""), list(self.quadros), dict(self.tags))


# ---------------------------------------------------------------- imagens


def _qimage_np(im: QImage) -> np.ndarray:
    im = im.convertToFormat(_FMT)
    a = np.frombuffer(im.constBits(), np.uint8, count=im.sizeInBytes())
    a = a.reshape(im.height(), im.bytesPerLine())
    return a[:, :im.width() * 4].reshape(im.height(), im.width(), 4).copy()


def _np_qimage(a: np.ndarray) -> QImage:
    h, w = a.shape[:2]
    a = np.ascontiguousarray(a)
    return QImage(a.tobytes(), w, h, w * 4, _FMT).copy()


def _imagens(quadros) -> set[str]:
    """As PNG de onde saem os pixels dos quadros (as das misturas também)."""
    out: set[str] = set()
    vistos: set[int] = set()
    todo = list(quadros)
    while todo:
        q = todo.pop()
        if id(q) in vistos:
            continue
        vistos.add(id(q))
        if q.img:
            out.add(q.img)
        if q.mistura is not None:
            todo += [q.mistura[0], q.mistura[1]]
    return out


def _cache_ok(salvo, n: int) -> bool:
    """O que veio do ``cache_disco`` tem a forma de (chaves, dados) para ``n`` quadros?"""
    if not (isinstance(salvo, tuple) and len(salvo) == 2):
        return False
    chaves, dados = salvo
    return (isinstance(chaves, list) and isinstance(dados, dict) and len(chaves) == n
            and all(k in dados for k in chaves))


class Quadros:
    """Os quadros de uma folha (montada ou não), comprimidos; ``imagem(i)`` decodifica sob demanda (LRU).

    Montar (ler as PNG, achar a caixa opaca, comprimir) levava ~1,2 s na abertura do HUD: o resultado fica no
    ``cache_disco``, refeito quando a lista de quadros ou uma das PNG muda.

    ``chaves[i]``: hash dos pixels **e** do ponto de encaixe (dois quadros só são "o mesmo" se também
    caem no mesmo lugar)."""

    def __init__(self, folha: Folha, cache: int = 48, mapas: cabelo_solto.Mapas | None = None) -> None:
        self.mapas = mapas or cabelo_solto.Mapas()
        self._fontes: dict[str, np.ndarray] = {}
        self._dados: dict[bytes, tuple[int, int, bytes]] = {}
        self.chaves: list[bytes] = []
        self._cache_n = cache
        self._memo: dict[tuple, np.ndarray] = {}
        self._cache: OrderedDict[bytes, QImage] = OrderedDict()
        quadros = [q if isinstance(q, QuadroM) else QuadroM(q.x, q.y, q.w, q.h, q.dur, img=str(folha.imagem))
                   for q in folha.quadros]
        # o resultado (chaves + recortes comprimidos) só depende da lista de quadros e das PNG: fica em disco
        k = cache_disco.chave("folhas.Quadros", NIVEL_ZLIB, qVersion(), quadros)
        assin = cache_disco.assinatura(_imagens(quadros) | set(self.mapas.arquivos))
        salvo = cache_disco.ler("quadros", k, assin)
        if _cache_ok(salvo, len(quadros)):
            self.chaves, self._dados = salvo
            return
        self._montar(quadros)
        cache_disco.gravar("quadros", k, assin, (self.chaves, self._dados))

    def _montar(self, quadros: list[QuadroM]) -> None:
        for q in quadros:
            px = self._pixels(q)
            k = hashlib.blake2b(px.tobytes() + repr((q.w, q.h, q.ref)).encode(), digest_size=16).digest()
            self.chaves.append(k)
            if k not in self._dados:
                # guarda só a caixa dos pixels opacos (o canvas dos temas é bem maior que ela)
                ys, xs = np.nonzero(px[..., 3])
                cx = (0, 0, 0, 0) if len(xs) == 0 else (int(xs.min()), int(ys.min()), int(xs.max()) + 1,
                                                         int(ys.max()) + 1)
                corte = np.ascontiguousarray(px[cx[1]:cx[3], cx[0]:cx[2]])
                self._dados[k] = (q.w, q.h, cx, zlib.compress(corte.tobytes(), NIVEL_ZLIB))
        self._fontes.clear()
        self._memo.clear()

    def _fonte(self, path: str) -> np.ndarray:
        a = self._fontes.get(path)
        if a is None:
            im = QImage(path)
            if im.isNull():
                raise FileNotFoundError(path)
            a = self._fontes[path] = _qimage_np(im)
        return a

    def _pixels(self, q: QuadroM) -> np.ndarray:
        """ARGB32 premultiplicado (h, w, 4) do quadro."""
        if q.mistura is not None:
            a, b, t = q.mistura
            k = (q, a.cabelo[:1], b.cabelo[:1])
            m = self._memo.get(k)
            if m is not None:
                return m
            out = np.zeros((q.h, q.w, 4), np.uint8)
            pa = np.zeros_like(out)
            pb = np.zeros_like(out)
            for src, dst in ((a, pa), (b, pb)):
                if src is VAZIO or src.w <= 1 and not src.img and src.mistura is None:
                    continue
                s = self._pixels(src)
                if src.cabelo:
                    s = self.mapas.aplicar(s, src.cabelo[0], src.espelho)
                ox, oy = q.ref[0] - src.ref[0], q.ref[1] - src.ref[1]
                dst[oy:oy + src.h, ox:ox + src.w] = s
            ys = (np.arange(q.h) - q.ref[1]) % 4
            xs = (np.arange(q.w) - q.ref[0]) % 4
            limiar = (BAYER4[ys[:, None], xs[None, :]] + 0.5) / 16.0
            usa_b = limiar < t
            out[:] = np.where(usa_b[..., None], pb, pa)
            self._memo[k] = out
            return out
        if not q.img:
            return np.zeros((q.h, q.w, 4), np.uint8)
        s = self._fonte(q.img)[q.y:q.y + q.h, q.x:q.x + q.w]
        return s[:, ::-1].copy() if q.espelho else s.copy()

    def imagem(self, i: int) -> QImage:
        k = self.chaves[i]
        im = self._cache.get(k)
        if im is not None:
            self._cache.move_to_end(k)
            return im
        w, h, (x0, y0, x1, y1), z = self._dados[k]
        a = np.zeros((h, w, 4), np.uint8)
        if x1 > x0:
            a[y0:y1, x0:x1] = np.frombuffer(zlib.decompress(z), np.uint8).reshape(y1 - y0, x1 - x0, 4)
        im = _np_qimage(a)
        self._cache[k] = im
        if len(self._cache) > self._cache_n:
            self._cache.popitem(last=False)
        return im

    def caixa_opaca(self, i: int) -> tuple[int, int, int, int]:
        """(x0, y0, x1, y1) dos pixels opacos do quadro ``i`` no canvas dele (memorizado)."""
        return self._dados[self.chaves[i]][2]

    @property
    def distintos(self) -> int:
        return len(self._dados)

    def bytes_comprimidos(self) -> int:
        return sum(len(d[3]) for d in self._dados.values())


__all__ = ["BAYER4", "Montador", "QuadroM", "Quadros", "VAZIO", "com_dur", "espelhar", "misturar", "ponte"]

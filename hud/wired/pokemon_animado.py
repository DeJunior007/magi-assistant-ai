"""O desenho animado do líder da equipe Pokémon (o 1º) para o santuário: baixa sozinho da PokeAPI, uma vez
por espécie, e fica guardado fora do repo (arte de terceiros; D20 do SDD ``santuario-pecas``).

Aprovado pelo Pedro em 2026-12-02 e 2026-12-08 (``APROVACAO-2026-12-02.md``, "Enfeites por jogo e luz"): o
pixel animado de batalha; depois da 5ª geração, o 3D animado; sem animação, o parado. A ordem das fontes no
repositório de sprites da PokeAPI (``FONTES``):

1. ``versions/generation-v/black-white/animated/<id>.gif`` (Black/White, o pixel animado, até o 649);
2. ``other/showdown/<id>.gif`` (o 3D animado, das gerações seguintes);
3. ``<id>.png`` (o parado).

Brilhante: primeiro as três em ``shiny/``, depois as comuns. Formas: o id vem da API, como nos ícones das
bandeiras (``pokemon_icones.id_da_forma``). A bola do líder (``bola``) vem dos sprites de item
(``items/<nome>-ball.png``); sem ela, a Poké Ball comum.

Mesma política dos ícones das bandeiras (``pokemon_icones``): só o **número da espécie** (e o da forma) vai
para a rede; o log nunca diz quem é; uma thread por pedido; falha (sem rede) espera ``ESPERA_FALHA_S``; um
404 passa para a fonte seguinte. Desligado com ``MAGI_NO_ICONES=1`` ou ``MAGI_NO_EMULADOR=1`` (testes).

A altura de verdade da espécie (``height`` de ``pokemon/<id>``, em decímetros; Pedro, 2026-12-08: "grandes são
grandes, pequenos pequenos") vem junto, uma vez, e fica em ``<pasta>/lider/alturas.json`` (``altura``).

Guardado em ``<pasta dos desenhos>/lider/<n>[-<forma>][-brilhante].gif`` (ou ``.png``) e
``<pasta>/lider/bolas/<chave>.png``. ``carregar`` lê os quadros (``Quadros``: recortados à caixa de todos,
com a duração de cada um), dentro do teto de memória ``LIMITE_BYTES`` (quadros demais: pula de dois em dois).
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImage, QImageReader

from . import pokemon_icones

log = logging.getLogger(__name__)

RAW = pokemon_icones.RAW
ITENS = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/"
API_POKEMON = "https://pokeapi.co/api/v2/pokemon/"
#: (nome, subpasta, extensão), na ordem em que se tenta
FONTES = (
    ("animado", "versions/generation-v/black-white/animated/", ".gif"),
    ("3d", "other/showdown/", ".gif"),
    ("parado", "", ".png"),
)
MAX_BYTES = 1_500_000  # um desenho
MAX_JSON = 4_000_000  # o ``pokemon/<id>`` traz todos os golpes: é grande
MAX_LADO = 512
MAX_QUADROS = 400
LIMITE_BYTES = 48 * 1024 * 1024  # o teto dos quadros (regra da Condessa)
DURACAO_PADRAO = 0.1  # s, quando o gif não diz
DURACAO_MIN = 0.02
ESPERA_FALHA_S = pokemon_icones.ESPERA_FALHA_S
BOLA_COMUM = "poke"

Baixar = Callable[[str], bytes]


class NaoHa(Exception):
    """A fonte não tem este desenho (404): passa para a próxima."""


def ligado() -> bool:
    return pokemon_icones.ligado()


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "magi-icones"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - só os hosts fixos acima
            return r.read(MAX_JSON + 1)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NaoHa(url) from None
        raise


def pasta_padrao() -> Path:
    from . import santuario_bandeiras

    return santuario_bandeiras.pasta_desenhos() / "lider"


def nome_base(n: int, forma: int, brilhante: bool) -> str:
    base = f"{int(n)}-{int(forma)}" if forma else str(int(n))
    return f"{base}-brilhante" if brilhante else base


def achar(n: int, forma: int, brilhante: bool, pasta: Path) -> Path | None:
    """O desenho já guardado (o animado antes do parado), ou None."""
    base = nome_base(n, forma, brilhante)
    for ext in (".gif", ".png"):
        p = pasta / f"{base}{ext}"
        if p.is_file():
            return p
    return None


# ---------------------------------------------------------------- os quadros


@dataclass(frozen=True)
class Quadros:
    """Os quadros de um desenho, recortados à caixa de todos juntos (o pé fica no mesmo lugar)."""

    imagens: tuple[QImage, ...]
    duracoes: tuple[float, ...]

    @property
    def tamanho(self) -> tuple[int, int]:
        return self.imagens[0].width(), self.imagens[0].height()

    @property
    def total(self) -> float:
        return sum(self.duracoes)

    @property
    def animado(self) -> bool:
        return len(self.imagens) > 1

    @property
    def bytes(self) -> int:
        return sum(i.sizeInBytes() for i in self.imagens)

    def indice(self, t: float) -> int:
        """O quadro no tempo ``t`` (s) do laço."""
        if not self.animado:
            return 0
        t %= self.total
        for i, d in enumerate(self.duracoes):
            if t < d:
                return i
            t -= d
        return len(self.imagens) - 1

    def ate_o_proximo(self, t: float) -> float:
        """Quanto falta (s) para o próximo quadro a partir de ``t``."""
        if not self.animado:
            return float("inf")
        t %= self.total
        acc = 0.0
        for d in self.duracoes:
            acc += d
            if t < acc:
                return max(1e-3, acc - t)
        return 1e-3


def _alfa(img: QImage) -> np.ndarray:
    img = img.convertToFormat(QImage.Format.Format_ARGB32)
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4, 4)
    return a[:, : img.width(), 3].copy()  # a cópia: a imagem convertida acaba aqui


def _ler(reader: QImageReader) -> Quadros | None:
    imgs, durs = [], []
    while len(imgs) < MAX_QUADROS:
        img = reader.read()
        if img.isNull():
            break
        if max(img.width(), img.height()) > MAX_LADO:
            return None
        d = reader.nextImageDelay() / 1000.0
        imgs.append(img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied))
        durs.append(max(DURACAO_MIN, d) if d > 0 else DURACAO_PADRAO)
        if not reader.supportsAnimation() or reader.imageCount() == 1:
            break
    if not imgs:
        return None
    caixa = None
    for img in imgs:
        a = _alfa(img)
        ys, xs = np.nonzero(a)
        if not len(ys):
            continue
        r = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
        caixa = r if caixa is None else (min(caixa[0], r[0]), min(caixa[1], r[1]),
                                         max(caixa[2], r[2]), max(caixa[3], r[3]))
    if caixa is None:
        return None
    x0, y0, x1, y1 = caixa
    imgs = [i.copy(x0, y0, x1 - x0, y1 - y0) for i in imgs]
    q = Quadros(tuple(imgs), tuple(durs))
    while q.bytes > LIMITE_BYTES and len(q.imagens) > 1:  # o teto: um quadro sim, outro não
        im, du = q.imagens, q.duracoes
        q = Quadros(im[::2], tuple(sum(du[i:i + 2]) for i in range(0, len(du), 2)))
    return q


def quadros_de_bytes(b: bytes) -> Quadros | None:
    buf = QBuffer()
    buf.setData(QByteArray(b))
    buf.open(QIODevice.OpenModeFlag.ReadOnly)
    q = _ler(QImageReader(buf))
    buf.close()
    return q


def carregar(caminho: Path) -> Quadros | None:
    """Os quadros do arquivo guardado; None = ilegível."""
    try:
        if caminho.stat().st_size > MAX_BYTES:
            return None
        return quadros_de_bytes(caminho.read_bytes())
    except OSError:
        return None


# ---------------------------------------------------------------- baixar


def _conferir(b: bytes, ext: str) -> None:
    if len(b) > MAX_BYTES:
        raise ValueError("grande demais")
    if ext == ".gif" and not b.startswith((b"GIF87a", b"GIF89a")):
        raise ValueError("não é um GIF")
    if ext == ".png" and not b.startswith(b"\x89PNG"):
        raise ValueError("não é um PNG")
    if quadros_de_bytes(b) is None:
        raise ValueError("desenho ilegível")


def _gravar(alvo: Path, b: bytes) -> Path:
    alvo.parent.mkdir(parents=True, exist_ok=True)
    tmp = alvo.with_name(f".{alvo.name}.tmp")
    tmp.write_bytes(b)
    os.replace(tmp, alvo)
    return alvo


def urls(pid: int, brilhante: bool) -> list[tuple[str, str]]:
    """(url, extensão) na ordem: brilhante primeiro (se for), e em cada um animado, 3D, parado."""
    out = []
    for brilho in (True, False) if brilhante else (False,):
        for _nome, sub, ext in FONTES:
            out.append((f"{RAW}{sub}{'shiny/' if brilho else ''}{pid}{ext}", ext))
    return out


def baixar(n: int, forma: int, brilhante: bool, pasta: Path, get: Baixar = _get) -> Path:
    """Baixa e grava o desenho do líder; devolve o caminho. ``NaoHa`` se nenhuma fonte tem; outras exceções =
    sem rede (tenta mais tarde)."""
    ja = achar(n, forma, brilhante, pasta)
    if ja is not None:
        return ja
    pid = pokemon_icones.id_da_forma(n, forma, get)
    if pid is None:
        raise NaoHa("forma sem id")
    for url, ext in urls(pid, brilhante):
        try:
            b = get(url)
        except NaoHa:
            continue
        try:
            _conferir(b, ext)
        except ValueError:
            continue
        return _gravar(pasta / f"{nome_base(n, forma, brilhante)}{ext}", b)
    raise NaoHa("sem desenho")


ALTURAS = "alturas.json"
_trava_alturas = threading.Lock()


def _chave_altura(n: int, forma: int) -> str:
    return nome_base(n, forma, False)


def altura(n: int, forma: int, pasta: Path) -> float | None:
    """A altura de verdade da espécie (m), se já veio da PokeAPI; None = não se sabe."""
    try:
        d = json.loads((pasta / ALTURAS).read_text(encoding="utf-8"))
        dm = d.get(_chave_altura(n, forma))
    except (OSError, ValueError, AttributeError):
        return None
    return dm / 10 if isinstance(dm, int | float) and not isinstance(dm, bool) and dm > 0 else None


def baixar_altura(n: int, forma: int, pasta: Path, get: Baixar = _get) -> float:
    """Pede o ``height`` (dm) de ``pokemon/<id>`` e o guarda em ``alturas.json``; devolve em metros."""
    ja = altura(n, forma, pasta)
    if ja is not None:
        return ja
    pid = pokemon_icones.id_da_forma(n, forma, get)
    if pid is None:
        raise NaoHa("forma sem id")
    b = get(f"{API_POKEMON}{int(pid)}/")
    if len(b) > MAX_JSON:
        raise ValueError("grande demais")
    dm = json.loads(b)["height"]
    if isinstance(dm, bool) or not isinstance(dm, int) or not 0 < dm < 1000:
        raise ValueError("altura estranha")
    with _trava_alturas:
        try:
            d = json.loads((pasta / ALTURAS).read_text(encoding="utf-8"))
            d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            d = {}
        d[_chave_altura(n, forma)] = dm
        _gravar(pasta / ALTURAS, json.dumps(d, sort_keys=True).encode())
    return dm / 10


def nome_bola(chave: str) -> str:
    """A chave da bola (``pokemon_dados.bola``) → o nome do item na PokeAPI."""
    return f"{chave}-ball"


def achar_bola(chave: str, pasta: Path) -> Path | None:
    for c in (chave, BOLA_COMUM):
        p = pasta / "bolas" / f"{c}.png"
        if p.is_file():
            return p
    return None


def baixar_bola(chave: str, pasta: Path, get: Baixar = _get) -> Path:
    """A bola dele; sem ela na PokeAPI, a comum."""
    for c in dict.fromkeys((chave, BOLA_COMUM)):
        alvo = pasta / "bolas" / f"{c}.png"
        if alvo.is_file():
            return alvo
        try:
            b = get(f"{ITENS}{nome_bola(c)}.png")
            _conferir(b, ".png")
        except (NaoHa, ValueError):
            continue
        return _gravar(alvo, b)
    raise NaoHa("sem bola")


# ---------------------------------------------------------------- os pedidos (uma thread cada)

_trava = threading.Lock()
_em_curso: set[tuple] = set()
_prontos: set[tuple] = set()
_falhas: dict[tuple, float] = {}


def pedir(n: int, forma: int, brilhante: bool, bola: str, pasta: Path, get: Baixar = _get,
          sincrono: bool = False) -> None:
    """Pede o desenho (e a bola) do líder: baixa numa thread, uma vez; falhou, tenta de novo só depois de
    ``ESPERA_FALHA_S`` (sem desenho em nenhuma fonte: não tenta mais nesta sessão)."""
    if not ligado() and get is _get:
        return
    chave = (int(n), int(forma or 0), bool(brilhante))
    with _trava:
        if chave in _em_curso or chave in _prontos or time.monotonic() < _falhas.get(chave, -1.0):
            return
        _em_curso.add(chave)

    def rodar() -> None:
        try:
            try:  # a altura primeiro (pequena); sem ela na API, fica o tamanho padrão
                baixar_altura(chave[0], chave[1], pasta, get)
            except (NaoHa, ValueError, KeyError, TypeError):
                log.info("líder: a PokeAPI não deu a altura; fica o tamanho padrão")
            baixar(chave[0], chave[1], chave[2], pasta, get)
        except NaoHa:
            log.info("líder: a PokeAPI não tem desenho para ele; fica sem")
            with _trava:
                _falhas[chave] = float("inf")
                _em_curso.discard(chave)
            return
        except Exception:  # noqa: BLE001 - sem rede: tenta de novo mais tarde
            log.info("líder: o desenho não baixou; tento de novo mais tarde")
            with _trava:
                _falhas[chave] = time.monotonic() + ESPERA_FALHA_S
                _em_curso.discard(chave)
            return
        try:
            baixar_bola(bola, pasta, get)
        except Exception:  # noqa: BLE001 - sem a bola, a desenhada
            log.info("líder: a bola não baixou; fica a desenhada")
        with _trava:
            _prontos.add(chave)
            _em_curso.discard(chave)
        log.info("líder: um desenho novo chegou")

    if sincrono:
        rodar()
    else:
        threading.Thread(target=rodar, name="pokemon-lider", daemon=True).start()


def desistiu(n: int, forma: int, brilhante: bool) -> bool:
    """O pedido falhou (sem rede ou sem desenho) e ainda está na espera."""
    with _trava:
        return time.monotonic() < _falhas.get((int(n), int(forma or 0), bool(brilhante)), -1.0)


def chegou(n: int, forma: int, brilhante: bool) -> bool:
    with _trava:
        return (int(n), int(forma or 0), bool(brilhante)) in _prontos


def esquecer() -> None:
    """Para os testes."""
    with _trava:
        _em_curso.clear()
        _prontos.clear()
        _falhas.clear()


__all__ = ["FONTES", "LIMITE_BYTES", "NaoHa", "Quadros", "achar", "achar_bola", "altura", "baixar",
           "baixar_altura", "baixar_bola", "carregar", "chegou", "desistiu", "esquecer", "ligado",
           "nome_base", "pasta_padrao", "pedir", "quadros_de_bytes", "urls"]

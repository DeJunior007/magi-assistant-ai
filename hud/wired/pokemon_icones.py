"""Os ícones das bandeiras baixam sozinhos (pedido do Pedro, 2026-12-04: "a gente não tinha feito para bater na
API e já puxar certinho?").

Antes, faltando o desenho de alguém da equipe, a bandeira ficava só com a bola e o nível até alguém rodar o
``baixar_icones.py`` à mão. Agora a bandeira pede (``pedir``) e uma thread baixa o ícone das sprites da PokeAPI
para a pasta dos desenhos (fora do repo: arte de terceiros):

- espécies até a 7ª geração (e as formas com id próprio): o ícone 40×30 (``generation-vii/icons``);
- sem ícone pequeno (8ª/9ª geração): o desenho de 96 px, reduzido sem filtro até caber em ``ALTURA`` px;
- formas: o id da forma vem da API (``pokemon-species/<n>`` → ``varieties``); o arquivo vira ``<n>-<forma>.png``.

Só o **número da espécie** (e o da forma) vai para a rede; o log nunca diz quem é. Uma falha (sem rede, sem
ícone) espera ``ESPERA_FALHA_S`` antes de tentar de novo. Quando chega, ``chegou`` diz que sim e a bandeira
enrola, troca e desce de novo com o desenho (nada seco).

Desligado com ``MAGI_NO_ICONES=1`` ou ``MAGI_NO_EMULADOR=1`` (testes).
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QImage

log = logging.getLogger(__name__)

RAW = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"
API = "https://pokeapi.co/api/v2/pokemon-species/"
ALTURA = 34
MAX_BYTES = 200_000
ESPERA_FALHA_S = 600.0
ULTIMO_ICONE = 807  # até a 7ª geração há ícone pequeno

Baixar = Callable[[str], bytes]

_trava = threading.Lock()
_em_curso: set[tuple[int, int]] = set()
_prontos: set[tuple[int, int]] = set()
_falhas: dict[tuple[int, int], float] = {}


def ligado() -> bool:
    return os.environ.get("MAGI_NO_ICONES") != "1" and os.environ.get("MAGI_NO_EMULADOR") != "1"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "magi-icones"})
    with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - só os dois hosts fixos acima
        return r.read(MAX_BYTES + 1)


def _png(b: bytes) -> QImage:
    if not b.startswith(b"\x89PNG") or len(b) > MAX_BYTES:
        raise ValueError("não é um PNG pequeno")
    img = QImage.fromData(QByteArray(b), "PNG")
    if img.isNull() or max(img.width(), img.height()) > 512:
        raise ValueError("PNG inválido")
    return img.convertToFormat(QImage.Format.Format_ARGB32)


def _recorte(img: QImage) -> QImage:
    """Sem as sobras transparentes em volta."""
    w, h = img.width(), img.height()
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            if (img.pixel(x, y) >> 24) & 0xFF:
                xs.append(x)
                ys.append(y)
    if not xs:
        raise ValueError("imagem vazia")
    return img.copy(min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


def reduzir(img: QImage, altura: int = ALTURA) -> QImage:
    """O desenho grande, recortado e reduzido por um fator inteiro, sem filtro, até caber em ``altura``."""
    img = _recorte(img)
    k = 1
    while img.height() / k > altura:
        k += 1
    w, h = max(1, round(img.width() / k)), max(1, round(img.height() / k))
    return img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)


def id_da_forma(n: int, forma: int, get: Baixar = _get) -> int | None:
    if not forma:
        return n
    var = json.loads(get(f"{API}{int(n)}/"))["varieties"]
    ids = [int(v["pokemon"]["url"].rstrip("/").split("/")[-1]) for v in var]
    return ids[forma] if 0 <= forma < len(ids) else None


def nome_do_arquivo(n: int, forma: int) -> str:
    return f"{n}-{forma}.png" if forma else f"{n}.png"


def baixar(n: int, forma: int, pasta: Path, get: Baixar = _get) -> Path:
    """Baixa e grava o desenho de ``n`` (``forma``) em ``pasta``; devolve o caminho. Levanta se não der."""
    alvo = pasta / nome_do_arquivo(n, forma)
    if alvo.exists():
        return alvo
    pid = id_da_forma(n, forma, get)
    if pid is None:
        raise ValueError("forma sem id")
    img = None
    if pid <= ULTIMO_ICONE or (forma and pid > 10000):
        try:
            img = _png(get(f"{RAW}versions/generation-vii/icons/{pid}.png"))
        except Exception:  # noqa: BLE001 - sem ícone pequeno: o desenho grande reduzido
            img = None
    if img is None:
        img = reduzir(_png(get(f"{RAW}{pid}.png")))
    pasta.mkdir(parents=True, exist_ok=True)
    tmp = alvo.with_suffix(".tmp.png")
    if not img.save(str(tmp), "PNG"):
        raise OSError("não gravou")
    os.replace(tmp, alvo)
    return alvo


def pedir(n: int, forma: int, pasta: Path, get: Baixar = _get, sincrono: bool = False) -> None:
    """Pede o desenho de ``n`` (``forma``): baixa numa thread, uma vez por espécie (falhou: tenta de novo só
    depois de ``ESPERA_FALHA_S``)."""
    if not ligado() and get is _get:
        return
    chave = (int(n), int(forma or 0))
    with _trava:
        if chave in _em_curso or chave in _prontos:
            return
        if time.monotonic() < _falhas.get(chave, -1.0):
            return
        _em_curso.add(chave)

    def rodar() -> None:
        try:
            baixar(chave[0], chave[1], pasta, get)
        except Exception:  # noqa: BLE001 - sem rede ou sem ícone: a bola com o nível continua
            log.info("bandeiras: um desenho não baixou; tento de novo mais tarde")
            with _trava:
                _falhas[chave] = time.monotonic() + ESPERA_FALHA_S
                _em_curso.discard(chave)
            return
        with _trava:
            _prontos.add(chave)
            _em_curso.discard(chave)
        log.info("bandeiras: um desenho novo chegou")

    if sincrono:
        rodar()
    else:
        threading.Thread(target=rodar, name="pokemon-icones", daemon=True).start()


def chegou(n: int, forma: int) -> bool:
    with _trava:
        return (int(n), int(forma or 0)) in _prontos


def esquecer() -> None:
    """Para os testes."""
    with _trava:
        _em_curso.clear()
        _prontos.clear()
        _falhas.clear()


__all__ = ["ALTURA", "baixar", "chegou", "esquecer", "id_da_forma", "ligado", "nome_do_arquivo", "pedir", "reduzir"]

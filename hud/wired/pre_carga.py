"""Pré-carga das imagens da abertura do HUD numa thread (pedido de 2026-12-05: a abertura mais rápida).

Abrir as PNG/WebP do santuário, do retrato, do céu e da folha da Condessa custava ~0,5 s na thread da
interface, com a capa parada. Decodificar uma ``QImage`` solta o GIL, então isso pode correr em outras
threads enquanto a capa esmaece (``Capa.abrir``):

- ``iniciar()`` (só o ``main()`` do HUD chama) lê a lista gravada na abertura anterior e põe cada imagem
  para decodificar em ``TRABALHADORES`` threads;
- ``imagem(caminho)`` / ``pixmap(caminho)`` entregam a imagem já pronta (ou esperam a que está sendo lida) e
  anotam o pedido; o que não estava na lista é lido na hora, como antes. O resultado é o mesmo da leitura
  direta: ``QImage(caminho)`` e ``QPixmap.fromImage(QImage(caminho))``, o mesmo leitor;
- ``encerrar()`` (quando a abertura começa) solta o que sobrou e grava, no ``cache_disco``, a lista do que
  foi pedido, na ordem: a próxima abertura já sabe o que ler. Sem ``iniciar()`` (testes, ferramentas,
  overlay), nada muda: ``imagem``/``pixmap`` só leem o arquivo.
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from PySide6.QtGui import QImage, QPixmap

from . import cache_disco

TRABALHADORES = 2
MAX_LISTA = 128
_NOME = "pre-carga"
_CHAVE = cache_disco.chave("pre_carga.lista")

_ativa = False
_pool: ThreadPoolExecutor | None = None
_futuros: dict[str, Future] = {}
_pedidas: dict[str, None] = {}  # ordem do 1º pedido
_lista: tuple[str, ...] = ()


def iniciar() -> int:
    """Começa a ler, noutra thread, as imagens pedidas na abertura anterior. Devolve quantas."""
    global _ativa, _pool, _lista
    if _ativa:
        return len(_futuros)
    _ativa = True
    lista = cache_disco.ler(_NOME, _CHAVE, ())
    _lista = tuple(c for c in lista if isinstance(c, str))[:MAX_LISTA] if isinstance(lista, tuple) else ()
    if _lista:
        _pool = ThreadPoolExecutor(TRABALHADORES, thread_name_prefix="pre-carga")
        for c in _lista:
            if c not in _futuros:
                _futuros[c] = _pool.submit(QImage, c)
    return len(_futuros)


def _pegar(caminho: str) -> QImage | None:
    if not _ativa:
        return None
    _pedidas.setdefault(caminho)
    f = _futuros.pop(caminho, None)
    if f is None:
        return None
    try:
        return f.result()
    except Exception:  # noqa: BLE001 — falhou na thread: lê de novo aqui
        return None


def imagem(caminho: str | Path) -> QImage:
    """``QImage(caminho)``, já lida se estava na pré-carga."""
    c = str(caminho)
    img = _pegar(c)
    return img if img is not None else QImage(c)


def pixmap(caminho: str | Path) -> QPixmap:
    """``QPixmap(caminho)``, a partir da imagem já lida se estava na pré-carga."""
    c = str(caminho)
    img = _pegar(c)
    return QPixmap.fromImage(img) if img is not None else QPixmap(c)


def encerrar() -> None:
    """Solta o que não foi pedido e grava a lista desta abertura (se mudou)."""
    global _ativa, _pool, _lista
    if not _ativa:
        return
    _ativa = False
    for f in _futuros.values():
        f.cancel()
    _futuros.clear()
    if _pool is not None:
        _pool.shutdown(wait=False, cancel_futures=True)
        _pool = None
    pedidas = tuple(_pedidas)[:MAX_LISTA]
    _pedidas.clear()
    if pedidas and pedidas != _lista:
        cache_disco.gravar(_NOME, _CHAVE, (), pedidas)
    _lista = ()


__all__ = ["encerrar", "imagem", "iniciar", "pixmap"]

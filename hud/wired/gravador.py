"""Grava os arquivos pequenos de estado sem parar a interface.

Com o disco cheio de trabalho, só o ``open()`` de arquivos novos deixou a thread da interface do HUD parada
por 4,9 s dentro de 40 s (2026-12-30, btrfs, amostrando o processo vivo). Os gráficos e a
conta da energia são gravados a cada minuto; ``depois`` deixa isso com uma thread própria, que dorme até ter
o que gravar:

- ``depois(caminho, texto)``: enfileira e volta na hora; se já havia um texto esperando para o mesmo caminho,
  vale o mais novo;
- ``agora(caminho, texto)``: grava nesta thread (fechando o HUD, testes). O que esperava para o mesmo caminho
  sai da fila, e uma gravação em curso termina antes: o velho nunca cai por cima do novo.

A escrita é atômica (arquivo temporário + ``os.replace``) e erro de disco não derruba ninguém.
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

log = logging.getLogger(__name__)

_fila: dict[Path, str] = {}  # o texto mais novo de cada caminho
_tem = threading.Condition()
_disco = threading.Lock()  # uma gravação por vez
_ocupado = False
_thread: threading.Thread | None = None


def _escrever(caminho: Path, texto: str) -> bool:
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = caminho.with_name(f"{caminho.name}.{os.getpid()}.tmp")
        tmp.write_text(texto, encoding="utf-8")
        os.replace(tmp, caminho)
        return True
    except OSError as e:
        log.debug("gravador: não gravou %s (%s)", caminho, e)
        return False


def agora(caminho: Path, texto: str) -> bool:
    """Grava já, nesta thread. False se o disco recusou."""
    with _tem:
        _fila.pop(caminho, None)
    with _disco:
        return _escrever(caminho, texto)


def depois(caminho: Path, texto: str) -> None:
    """Grava noutra thread, assim que der."""
    global _thread
    with _tem:
        _fila[caminho] = texto
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_rodar, name="magi-gravador", daemon=True)
            _thread.start()
        _tem.notify_all()


def _rodar() -> None:
    global _ocupado
    while True:
        with _tem:
            while not _fila:
                _tem.wait()
            _ocupado = True
        with _disco:
            with _tem:  # só tira da fila já com o disco na mão: um ``agora`` no meio não é desfeito
                item = _fila.popitem() if _fila else None
            if item is not None:
                _escrever(*item)
        with _tem:
            _ocupado = False
            _tem.notify_all()


def esperar(prazo: float = 5.0) -> bool:
    """Espera a fila esvaziar (testes). False se não deu tempo."""
    with _tem:
        return _tem.wait_for(lambda: not _fila and not _ocupado, prazo)


__all__ = ["agora", "depois", "esperar"]

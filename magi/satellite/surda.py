"""Condessa surda: mudo só para ela. O microfone do sistema não é tocado (jogo, Discord e
navegador continuam ouvindo); o satélite é que joga fora o que capta.

O estado é um arquivo vazio, ``$XDG_RUNTIME_DIR/magi/surda``: existe = surda. Ele some no reboot,
então não fica esquecido. Quem mexe: ``magi-satellite --surda`` e a bandeja (``hud/magi_tray.py``,
que repete só o caminho). Quem lê: ``wake_loop``, com um ``stat`` por bloco de 80 ms.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

#: Ações aceitas por ``aplicar`` (``magi-satellite --surda AÇÃO``).
ACOES = ("on", "off", "alternar", "estado")


def caminho(env: Mapping[str, str] | None = None) -> Path:
    """``$XDG_RUNTIME_DIR/magi/surda`` (sem a variável, ``/run/user/<uid>``)."""
    env = os.environ if env is None else env
    base = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / "magi" / "surda"


def ligada(path: Path | None = None) -> bool:
    return os.path.exists(path or caminho())


def definir(surda: bool, path: Path | None = None) -> None:
    """Liga ou desliga. Só a existência conta, então criar/apagar o arquivo vazio já é atômico."""
    path = path or caminho()
    if surda:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch(mode=0o600)
    else:
        path.unlink(missing_ok=True)


def aplicar(acao: str, path: Path | None = None) -> bool:
    """Executa uma de ``ACOES`` e devolve o estado que ficou."""
    path = path or caminho()
    if acao not in ACOES:
        raise ValueError(f"ação desconhecida: {acao!r}")
    if acao != "estado":
        definir(not ligada(path) if acao == "alternar" else acao == "on", path)
    return ligada(path)


def descrever(surda: bool) -> str:
    if surda:
        return "Condessa surda: não te ouve (só segurando o atalho)"
    return "Condessa ouvindo"

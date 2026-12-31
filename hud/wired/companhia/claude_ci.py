"""Como foi a CI do último push, perguntando ao ``gh`` (v11, v12). Só depois de um push, só daquele projeto,
a cada ``INTERVALO_S`` e numa thread própria. Sem ``gh``, sem rede ou sem achar a pasta: nada.

Resultado (``dizer(proj, resultado)``), um por push: ``verde``, ``quebrou``, ``nem_comecou`` (3 execuções
seguidas morreram em segundos) ou ``cobranca`` (idem, e o próprio GitHub diz que é pagamento).
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

INTERVALO_S = 60.0
DESISTE_S = 45 * 60.0
SEM_CI_S = 5 * 60.0  # nenhuma execução apareceu: o projeto não tem CI
PRAZO_S = 10.0  # de cada chamada ao ``gh``
FOLGA_S = 30.0  # relógio daqui × de lá
MORREU_S = 20.0
SEGUIDAS = 3
RUINS = frozenset({"failure", "startup_failure", "timed_out"})
_COBRANCA = re.compile(r"payments? have failed|spending limit|billing", re.I)
CAMPOS = "databaseId,status,conclusion,createdAt,startedAt,updatedAt"


def _hora(v) -> float:
    try:
        return datetime.fromisoformat(str(v)).timestamp()
    except ValueError:
        return 0.0


def _morreu_cedo(r: dict) -> bool:
    ini = _hora(r.get("startedAt")) or _hora(r.get("createdAt"))
    return r.get("conclusion") in RUINS and 0 <= _hora(r.get("updatedAt")) - ini < MORREU_S


def julgar(execucoes: list[dict], push_em: float) -> str | None:
    """``None`` = ainda não dá para saber. ``execucoes``: a mais nova primeiro, como o ``gh`` devolve."""
    minhas = [r for r in execucoes if _hora(r.get("createdAt")) >= push_em - FOLGA_S]
    if not minhas:
        return None
    prontas = [r for r in execucoes if r.get("status") == "completed"]
    if any(r.get("conclusion") in RUINS for r in minhas):
        cedo = len(prontas) >= SEGUIDAS and all(map(_morreu_cedo, prontas[:SEGUIDAS]))
        return "nem_comecou" if cedo else "quebrou"
    if any(r.get("status") != "completed" for r in minhas):
        return None
    return "verde" if any(r.get("conclusion") == "success" for r in minhas) else "outro"


def _gh(args: list[str], pasta: Path) -> str | None:
    try:
        r = subprocess.run(["gh", *args], cwd=pasta, capture_output=True, text=True, timeout=PRAZO_S,
                           stdin=subprocess.DEVNULL, env={**os.environ, "GH_PROMPT_DISABLED": "1"})
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def pastas_do_claude(proc: str = "/proc") -> Iterable[Path]:
    """Onde os processos ``claude`` deste usuário estão (o evento só traz o nome da pasta)."""
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return
    for pid in pids:
        base = Path(proc, pid)
        try:
            if base.stat().st_uid == os.getuid() and (base / "comm").read_text().strip() == "claude":
                yield Path(os.readlink(base / "cwd"))
        except OSError:
            continue


def achar_pasta(proj: str, raizes: Iterable[Path] = (), abertas: Iterable[Path] | None = None) -> Path | None:
    """A pasta do repositório ``proj``: sob uma das ``raizes`` ou acima de onde há um Claude aberto."""
    for r in raizes:
        if (r / proj / ".git").exists():
            return r / proj
    for p in pastas_do_claude() if abertas is None else abertas:
        for c in (p, *p.parents):
            if c.name == proj and (c / ".git").exists():
                return c
    return None


class VigiaCI:
    """Uma thread por projeto com push recente; um push novo no mesmo projeto recomeça a espera."""

    def __init__(self, dizer: Callable[[str, str], None], achar: Callable[[str], Path | None] = achar_pasta,
                 gh: Callable[[list[str], Path], str | None] = _gh, clock=time.time,
                 parar: threading.Event | None = None) -> None:
        self.dizer, self.achar, self.gh, self.clock = dizer, achar, gh, clock
        self.parar = parar or threading.Event()
        self._pushes: dict[str, float] = {}
        self._trava = threading.Lock()

    def empurrou(self, proj: str, t: float) -> None:
        with self._trava:
            novo = proj not in self._pushes
            self._pushes[proj] = t
        if novo:
            threading.Thread(target=self._rodar, args=(proj,), name="claude-ci", daemon=True).start()

    def _rodar(self, proj: str) -> None:
        try:
            while not self.parar.wait(INTERVALO_S):
                t = self._pushes[proj]
                r = self.olhar(proj, t)
                with self._trava:
                    if r is not None and self._pushes[proj] == t:
                        del self._pushes[proj]
                        break
            else:
                return
            if r != "nada":
                self.dizer(proj, r)
        except Exception as e:  # noqa: BLE001 - a CI é um extra
            log.debug("ci: %s", e)
            with self._trava:
                self._pushes.pop(proj, None)

    def olhar(self, proj: str, push_em: float) -> str | None:
        """Uma consulta; ``None`` = pergunta de novo depois, ``"nada"`` = desiste."""
        pasta, ha = self.achar(proj), self.clock() - push_em
        if pasta is None or ha > DESISTE_S:
            return "nada"
        cru = self.gh(["run", "list", "--limit", "10", "--json", CAMPOS], pasta)
        try:
            execucoes = [r for r in json.loads(cru or "") if isinstance(r, dict)]
        except (ValueError, TypeError):
            return "nada"
        r = julgar(execucoes, push_em)
        if r is None:
            chegou = any(_hora(x.get("createdAt")) >= push_em - FOLGA_S for x in execucoes)
            return "nada" if not chegou and ha > SEM_CI_S else None
        if r == "nem_comecou":
            id_ = next(x.get("databaseId") for x in execucoes if x.get("conclusion") in RUINS)
            if _COBRANCA.search(self.gh(["run", "view", str(id_)], pasta) or ""):
                return "cobranca"
        return "nada" if r == "outro" else r


__all__ = ["VigiaCI", "achar_pasta", "julgar"]

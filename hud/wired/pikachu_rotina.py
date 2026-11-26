"""O que a Condessa faz com o Pikachu (acordo do Conselho, ``atas/2026-11-26-pikachu/``). Sem Qt.

Guarda, em ``~/.local/state/magi/pikachu.json`` (``MAGI_PIKACHU_ESTADO`` muda), o que as regras precisam
lembrar entre sessões:

- **habituação** (§2.3): a legenda sai só na 1ª chegada do dia ou depois de 3 h sem emulador; nas outras
  chegadas, só o rosto;
- **a gata se acostumando** (§3.4): ela arrepia nos 5 primeiros dias diferentes com o Pikachu;
- **sorriso que escapa** (§3.2): no máximo 1 por dia;
- **log de uma semana** (§2.4): ``pikachu-log.jsonl`` ao lado (chegadas, saídas, legenda mostrada ou
  engolida pelo intervalo entre falas), para ver se a habituação se justifica.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

ESTADO_FILE = Path.home() / ".local/state/magi/pikachu.json"
SEM_EMULADOR_S = 3 * 3600.0  # §2.3: 3 h sem emulador e ela volta a falar
DIAS_ARREPIO = 5  # §3.4
DIAS_GUARDADOS = 60


def _hoje(wall: float) -> str:
    return datetime.fromtimestamp(wall).date().isoformat()


class Rotina:
    def __init__(self, arquivo: Path | None = None) -> None:
        env = os.environ.get("MAGI_PIKACHU_ESTADO")
        self.arquivo = Path(arquivo or env or ESTADO_FILE)
        self.log_file = self.arquivo.with_name(self.arquivo.stem + "-log.jsonl")
        self.estado: dict = {"dias": [], "ultima_chegada": None, "ultima_saida": None, "sorriso_dia": None}
        try:
            self.estado.update(json.loads(self.arquivo.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    # -- persistência (enfeite: erro de disco nunca derruba o HUD)
    def _salvar(self) -> None:
        try:
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            self.arquivo.write_text(json.dumps(self.estado), encoding="utf-8")
        except OSError:
            pass

    def _log(self, wall: float, ev: str, **campos) -> None:
        try:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with self.log_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"t": round(wall, 1), "ev": ev, **campos}) + "\n")
        except OSError:
            pass

    # -- regras
    def gata_arrepia(self, wall: float) -> bool:
        """§3.4: hoje ainda está entre os 5 primeiros dias diferentes com ele."""
        dias = set(self.estado["dias"]) | {_hoje(wall)}
        return len(dias) <= DIAS_ARREPIO

    def chegou(self, wall: float, emulador: str = "", pokemon: bool = False) -> bool:
        """Ele chegou ao palco: registra o dia; ``True`` = esta chegada leva legenda (§2.3)."""
        hoje = _hoje(wall)
        ult_c, ult_s = self.estado.get("ultima_chegada"), self.estado.get("ultima_saida")
        fala = ult_c is None or _hoje(ult_c) != hoje or (ult_s is not None and wall - ult_s >= SEM_EMULADOR_S)
        if hoje not in self.estado["dias"]:
            self.estado["dias"] = sorted({*self.estado["dias"], hoje})[-DIAS_GUARDADOS:]
        self.estado["ultima_chegada"] = wall
        self._salvar()
        self._log(wall, "chegada", emulador=emulador, pokemon=pokemon, legenda=fala)
        return fala

    def saiu(self, wall: float) -> None:
        self.estado["ultima_saida"] = wall
        self._salvar()
        self._log(wall, "saida")

    def fala(self, wall: float, mostrada: bool) -> None:
        self._log(wall, "fala", mostrada=mostrada)

    def pode_sorrir(self, wall: float) -> bool:
        return self.estado.get("sorriso_dia") != _hoje(wall)

    def sorriu(self, wall: float) -> None:
        self.estado["sorriso_dia"] = _hoje(wall)
        self._salvar()
        self._log(wall, "sorriso")


__all__ = ["DIAS_ARREPIO", "ESTADO_FILE", "Rotina", "SEM_EMULADOR_S"]

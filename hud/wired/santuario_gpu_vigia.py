"""A proteção da luz na GPU (SDD ``specs/santuario-luz``, T4): vigia, escada e disjuntor. Sem Qt;
relógio injetado.

- ``processo()``: quanto de GPU e de VRAM **este processo** usou (``/proc/self/fdinfo``, amdgpu).
- ``Vigia``: a cada ``CADA_S`` junta GPU, VRAM e o p95 do tempo do quadro na thread da interface.
- ``Escada``: 10 quadros → sem raios e brilho → sem sombra em relevo → CPU. Desce depois de
  ``RUINS`` medidas ruins seguidas; sobe um degrau depois de ``HISTERESE_S`` com folga (o dobro a
  cada vez que a subida não se sustenta). No último degrau ela não volta: a luz fica na CPU até o
  HUD reabrir. A mudança de cada efeito leva ``RAMPA_S``.
- ``Disjuntor``: um arquivo de marca enquanto a GPU ainda não provou 30 s bons. Se ele já está lá ao
  abrir, a última sessão morreu com a GPU recém-ligada: o HUD abre na CPU e avisa no log. Vale por
  ``VALE_S``, depois tenta uma vez mais. **Não pega** uma queda depois dos 30 s bons (é o que o
  design pede).

Tetos do Pedro: ``TETO_GPU`` e ``TETO_VRAM_MB``. Com jogo aberto nada disto foi medido ainda (T10).
"""

from __future__ import annotations

import glob
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

log = logging.getLogger(__name__)

TETO_GPU, TETO_VRAM_MB, TETO_QUADRO_MS = 2.0, 400.0, 12.0  # %, MB e ms do p95 na thread da interface
FOLGA = 0.75  # só sobe se a medida cabe nisto do teto
CADA_S = 5.0
RUINS = 2
HISTERESE_S = 60.0
RAMPA_S = 1.0
BOM_S = 30.0
VALE_S = 24 * 3600.0


class Degrau(NamedTuple):
    fps: float
    raios: float = 1.0  # raios e brilho
    relevo: float = 1.0


# (F0, 2026-12-10) o topo era 15 quadros: o Pedro escolheu 10 (prévia aprovacao/custo/01), e o degrau dos
# 10 deixou de existir à parte
DEGRAUS = (Degrau(10), Degrau(10, 0.0), Degrau(10, 0.0, 0.0), Degrau(0, 0.0, 0.0))
CPU = len(DEGRAUS) - 1


class Medida(NamedTuple):
    gpu: float
    vram: float
    p95: float

    def cabe(self, folga: float = 1.0) -> bool:
        return (
            self.gpu <= TETO_GPU * folga and self.vram <= TETO_VRAM_MB and self.p95 <= TETO_QUADRO_MS * folga
        )


def processo() -> tuple[float, float]:
    """(ns de GPU, somados todos os motores; MB de VRAM) deste processo, desde que ele abriu."""
    vistos, ns, kib = set(), 0, 0
    for c in glob.glob("/proc/self/fd/*"):
        try:  # só os da placa: ler o ``fdinfo`` de todos custa mais
            if not os.readlink(c).startswith("/dev/dri/"):
                continue
            linhas = Path(c.replace("/fd/", "/fdinfo/")).read_text().splitlines()
        except OSError:
            continue
        d = dict(x.split(":", 1) for x in linhas if ":" in x)
        cli = d.get("drm-client-id")
        if cli is None or cli in vistos:
            continue
        vistos.add(cli)
        ns += sum(int(v.split()[0]) for k, v in d.items() if k.startswith("drm-engine-"))
        kib += int(d.get("drm-memory-vram", "0").split()[0])
    return ns, kib / 1024


class Vigia:
    """``quadro(ms)`` a cada quadro; ``olhar(mono)`` devolve a ``Medida`` quando dá a hora, senão ``None``."""

    def __init__(self, ler: Callable[[], tuple[float, float]] = processo) -> None:
        self._ler = ler
        self._antes: tuple[float, float] | None = None
        self._ms: list[float] = []
        self.ultima: Medida | None = None

    def quadro(self, ms: float) -> None:
        self._ms.append(ms)

    def parar(self) -> None:
        """A luz parou de desenhar: a próxima janela começa do zero."""
        self._antes, self._ms = None, []

    def olhar(self, mono: float) -> Medida | None:
        if self._antes is None:
            self._antes, self._ms = (mono, self._ler()[0]), []
            return None
        t0, ns0 = self._antes
        if mono - t0 < CADA_S:
            return None
        ns, vram = self._ler()
        ms = sorted(self._ms) or [0.0]
        self.ultima = Medida(max(0.0, ns - ns0) / (mono - t0) / 1e7, vram, ms[int(len(ms) * 0.95)])
        self._antes, self._ms = (mono, ns), []
        return self.ultima


class Escada:
    """``medir(medida, mono)`` move o degrau; ``forcas(mono)`` = (raios e brilho, relevo), já em rampa."""

    def __init__(self, fixa: bool = False) -> None:
        self.fixa = fixa  # nunca se mexe (ferramentas)
        self.i = 0
        self._ruins = 0
        self._bom_desde: float | None = None
        self._espera = HISTERESE_S
        self._subiu = -1e9
        self._de = (1.0, 1.0)
        self._t0 = -1e9

    @property
    def degrau(self) -> Degrau:
        return DEGRAUS[self.i]

    @property
    def cpu(self) -> bool:
        return self.i == CPU

    def forcas(self, mono: float) -> tuple[float, float]:
        t = min(1.0, max(0.0, (mono - self._t0) / RAMPA_S))
        d = self.degrau
        return self._de[0] + (d.raios - self._de[0]) * t, self._de[1] + (d.relevo - self._de[1]) * t

    def _ir(self, i: int, mono: float) -> None:
        self._de, self._t0 = self.forcas(mono), mono
        self.i, self._ruins, self._bom_desde = i, 0, None

    def segurar(self) -> None:
        """Fica no degrau de agora; as medidas de antes não contam depois (S7: com jogo aberto)."""
        self._ruins, self._bom_desde = 0, None

    def medir(self, m: Medida, mono: float) -> bool:
        """True se o degrau mudou."""
        if self.fixa or self.cpu:
            return False
        if not m.cabe():
            self._bom_desde = None
            self._ruins += 1
            if self._ruins < RUINS:
                return False
            if mono - self._subiu < HISTERESE_S:  # a subida não se sustentou: espera mais da próxima vez
                self._espera = min(self._espera * 2, 3600.0)
            self._ir(self.i + 1, mono)
            log.warning("luz na GPU: %.2f%% de GPU, %.0f MB, %.1f ms: degrau %d %s", *m, self.i, self.degrau)
            return True
        self._ruins = 0
        if self.i == 0 or not m.cabe(FOLGA):
            self._bom_desde = None
            return False
        if self._bom_desde is None:
            self._bom_desde = mono
        if mono - self._bom_desde < self._espera:
            return False
        self._ir(self.i - 1, mono)
        self._subiu = mono
        return True


def marca_path() -> Path:
    env = os.environ.get("MAGI_HUD_LUZ_MARCA")
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/hud-luz-gpu.marca"


class Disjuntor:
    """``abrir()`` antes de criar o contexto (False = não ligue); ``quadro_bom(mono)`` a cada quadro;
    ``fechar()`` no fim limpo. ``relogio``: a hora do mundo (a marca sobrevive ao processo)."""

    def __init__(self, marca: Path | None = None, relogio: Callable[[], float] = time.time) -> None:
        self.marca = marca or marca_path()
        self.relogio = relogio
        self._desde: float | None = None
        self._armado = False

    def abrir(self) -> bool:
        try:
            idade = self.relogio() - self.marca.stat().st_mtime
        except OSError:
            idade = None
        if idade is not None and idade < VALE_S:
            log.warning(
                "luz na GPU desligada: a última sessão não fechou bem com ela recém-ligada (%s; apague o "
                "arquivo para tentar de novo)",
                self.marca,
            )
            return False
        try:
            self.marca.parent.mkdir(parents=True, exist_ok=True)
            self.marca.write_text(
                "a luz do HUD na GPU foi ligada e ainda não completou 30 s bons\n", encoding="utf-8"
            )
            agora = self.relogio()
            os.utime(self.marca, (agora, agora))
        except OSError as e:  # sem marca não há proteção: não liga
            log.warning("luz na GPU desligada: não gravei a marca (%s)", e)
            return False
        self._armado = True
        return True

    def quadro_bom(self, mono: float) -> None:
        if not self._armado:
            return
        if self._desde is None:
            self._desde = mono
        elif mono - self._desde >= BOM_S:
            self.fechar()

    def fechar(self) -> None:
        if self._armado:
            self._armado = False
            self.marca.unlink(missing_ok=True)

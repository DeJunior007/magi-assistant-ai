"""A medida e a proteção da luz na GPU (SDD ``specs/santuario-luz``, T4): vigia, interruptor e disjuntor.
Sem Qt; relógio injetado.

- ``processo()``: quanto de GPU e de VRAM **este processo** usou (``/proc/self/fdinfo``, amdgpu).
- ``Vigia``: a cada ``CADA_S`` junta GPU, VRAM e o p95 do tempo do quadro na thread da interface.
- **Interruptor** (Pedro, 2026-12-29): quem desliga a luz é ele, segurando o gato do canto por 2 s
  (``tela_santuario.gato_segurado``). ``desligada()`` lê a escolha e ``gravar_desligada`` grava. Até aqui uma
  ``Escada`` baixava os efeitos e, com o quadro acima de 12 ms, matava a luz até o HUD reabrir: com a placa
  folgada (1,2% de GPU), nenhum jogo tinha luz. Medida ruim agora só vai para o log.
- ``Disjuntor``: um arquivo de marca enquanto a GPU ainda não provou 30 s bons. Se ele já está lá ao
  abrir, a última sessão morreu com a GPU recém-ligada: o HUD abre na CPU e avisa no log. Vale por
  ``VALE_S``, depois tenta uma vez mais. **Não pega** uma queda depois dos 30 s bons (é o que o
  design pede). O gato passa por cima dele (``religar``).

Tetos do Pedro: ``TETO_GPU`` e ``TETO_VRAM_MB``, para as ferramentas de medir.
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
CADA_S = 5.0
FPS = 10.0  # (F0, 2026-12-10) eram 15: o Pedro escolheu 10 pela prévia
BOM_S = 30.0
VALE_S = 24 * 3600.0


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


def marca_path() -> Path:
    env = os.environ.get("MAGI_HUD_LUZ_MARCA")
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/hud-luz-gpu.marca"


def desligada_path() -> Path:
    """A escolha do gato, ao lado da marca do disjuntor: o arquivo existe = a luz está desligada."""
    return marca_path().with_name("hud-luz-desligada")


def desligada() -> bool:
    return desligada_path().exists()


def gravar_desligada(sim: bool) -> None:
    """Falha só vai ao log: a escolha vale nesta sessão de qualquer jeito."""
    try:
        if sim:
            desligada_path().parent.mkdir(parents=True, exist_ok=True)
            desligada_path().write_text("a luz do HUD foi desligada no gato do canto\n", encoding="utf-8")
        else:
            desligada_path().unlink(missing_ok=True)
    except OSError as e:
        log.warning("luz na GPU: não gravei a escolha do gato (%s)", e)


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

    def religar(self) -> None:
        """Ligada à mão: a marca de uma sessão que caiu não segura mais."""
        try:
            self.marca.unlink(missing_ok=True)
        except OSError as e:
            log.warning("luz na GPU: não apaguei a marca (%s)", e)
        self._armado, self._desde = False, None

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

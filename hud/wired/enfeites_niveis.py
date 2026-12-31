"""Enfeites que crescem com o tempo de jogo (quarto-vivo, T10): a regra de tempo → nível e a conta do tempo.
Sem Qt. O primeiro é a torre de blocos do gênero ``lego``.

**De onde vem o tempo.** O da Steam (``magi.core.steam_local``) não serve: só existe para jogo da Steam, e
quem já tem horas no jogo veria a torre pronta no primeiro dia. Aqui conta o tempo com um jogo do gênero
aberto e o HUD ligado, a partir de zero, somando todos os jogos do gênero.

- ``TempoDeJogo``: a conta por id de enfeites, em ``~/.local/state/magi/enfeites-niveis.json``
  (``MAGI_ENFEITES_NIVEIS`` muda). ``passo(id, mono)`` a cada poll do HUD (1 Hz). O relógio é o monotônico:
  mexer na hora do PC não muda nada, e uma leitura que ande para trás soma zero. Grava de forma atômica a cada
  ``GRAVAR_S`` de jogo, quando o enfeite sobe de nível e quando o jogo fecha; parado, não encosta no disco.
- ``Crescimento``: um enfeite no palco. ``nivel`` é o que está **à vista** (gravado à parte do tempo): se o
  tempo já passou do próximo, ``falta()`` diz para tocar ``tag_sobe`` e depois ``subiu()``. Assim o bloco novo
  sempre desce e encaixa, mesmo quando a hora chegou com a torre fora de vista.

**Tags da folha:** ``nivel-1``…``nivel-n`` (o repouso de cada nível), ``sobe-1``…``sobe-(n-1)`` (de um nível
para o seguinte; o último quadro é o repouso do seguinte) e, opcional, ``<vez>-k`` (a versão da
``[[enfeite.vez]]`` no nível ``k``).
"""

from __future__ import annotations

import json
import logging
import math
import os
from collections.abc import Collection, Sequence
from pathlib import Path

log = logging.getLogger(__name__)

ENV = "MAGI_ENFEITES_NIVEIS"
GRAVAR_S = 300.0    # s de jogo entre duas gravações
LACUNA_S = 30.0     # um buraco maior entre dois polls (HUD travado) conta no máximo isto
VERSAO = 1


def caminho_padrao() -> Path:
    env = os.environ.get(ENV)
    return Path(env).expanduser() if env else Path.home() / ".local/state/magi/enfeites-niveis.json"


# ---------------------------------------------------------------- a regra


def nivel_de(segundos: float, minutos: Sequence[float]) -> int:
    """O nível (1…n) com ``segundos`` de jogo; ``minutos``: quando cada nível chega (o primeiro é 0)."""
    return max(1, sum(segundos >= m * 60 for m in minutos))


def tag_repouso(nivel: int) -> str:
    return f"nivel-{nivel}"


def tag_sobe(nivel: int) -> str:
    """A tag de ``nivel`` para ``nivel + 1``."""
    return f"sobe-{nivel}"


def tag_no_nivel(tag: str, nivel: int | None, tags: Collection[str]) -> str:
    """A versão de ``tag`` naquele nível, se a folha tiver; senão, a própria ``tag``."""
    t = f"{tag}-{nivel}"
    return t if nivel is not None and t in tags else tag


def tags_que_faltam(n: int, tags: Collection[str]) -> list[str]:
    """As tags que uma folha de ``n`` níveis precisa ter e não tem."""
    todas = [tag_repouso(k) for k in range(1, n + 1)] + [tag_sobe(k) for k in range(1, n)]
    return [t for t in todas if t not in tags]


# ---------------------------------------------------------------- a conta do tempo


def _numero(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v < 1e12:   # (nan também cai aqui)
        return None
    return float(v)


class TempoDeJogo:
    """Segundos de jogo e nível à vista, por id de enfeites. O arquivo é lido no primeiro uso."""

    def __init__(self, caminho: Path | None = None, gravar_s: float = GRAVAR_S) -> None:
        self._caminho = caminho
        self.gravar_s = gravar_s
        self._d: dict[str, list] | None = None      # id → [segundos, nível à vista]
        self._id: str | None = None
        self._mono: float | None = None
        self._por_gravar = 0.0
        self._sujo = False
        self._ruim = False                          # o arquivo existe e não deu para ler

    @property
    def caminho(self) -> Path:
        return self._caminho or caminho_padrao()

    def _dados(self) -> dict[str, list]:
        if self._d is None:
            self._d = self._ler()
        return self._d

    def _ler(self) -> dict[str, list]:
        try:
            bruto = json.loads(self.caminho.read_text(encoding="utf-8"))
            if (not isinstance(bruto, dict) or bruto.get("versao") != VERSAO
                    or not isinstance(bruto["ids"], dict)):
                raise ValueError("formato que não conheço")
        except FileNotFoundError:
            return {}
        except (OSError, ValueError, KeyError) as e:
            log.warning("enfeites: não li o tempo de jogo (%s); começa do zero", e)
            self._ruim = True
            return {}
        out = {}
        for id_, v in bruto["ids"].items():
            s = _numero(v.get("s")) if isinstance(v, dict) else None
            if s is None:
                log.warning("enfeites: tempo de jogo de %r inválido; começa do zero", id_)
                continue
            out[id_] = [s, max(1, int(_numero(v.get("nivel")) or 1))]
        return out

    def _gravar(self) -> None:
        if not self._sujo:
            return
        arq = self.caminho
        ids = {k: {"s": round(s, 1), "nivel": n} for k, (s, n) in self._dados().items()}
        d = {"versao": VERSAO, "ids": ids}
        self._por_gravar = 0.0   # com o disco falhando, tenta de novo só na próxima vez
        try:
            arq.parent.mkdir(parents=True, exist_ok=True)
            if self._ruim and arq.exists():   # não apaga o que não entendeu
                os.replace(arq, arq.with_name(f"{arq.name}.ruim"))
            self._ruim = False
            tmp = arq.with_name(f"{arq.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, arq)
            self._sujo = False
        except OSError as e:
            log.warning("enfeites: não gravei o tempo de jogo (%s)", e)

    def passo(self, id_: str | None, mono: float) -> None:
        """``id_``: os enfeites que crescem do jogo aberto agora (None: nenhum)."""
        if id_ != self._id:
            self._gravar()   # o jogo fechou (ou trocou)
            self._id, self._mono = id_, mono
            return
        if id_ is None:
            return
        dt = min(LACUNA_S, max(0.0, mono - self._mono))
        self._mono = mono
        if dt <= 0:
            return
        self._dados().setdefault(id_, [0.0, 1])[0] += dt
        self._sujo = True
        self._por_gravar += dt
        if self._por_gravar >= self.gravar_s:
            self._gravar()

    def fechar(self) -> None:
        """O HUD está fechando: grava o que falta."""
        self._gravar()

    def segundos(self, id_: str) -> float:
        return self._dados().get(id_, (0.0, 1))[0]

    def visto(self, id_: str) -> int:
        return self._dados().get(id_, (0.0, 1))[1]

    def marcar(self, id_: str, nivel: int) -> None:
        """O nível ``nivel`` já está à vista."""
        d = self._dados().setdefault(id_, [0.0, 1])
        if d[1] != nivel:
            d[1] = nivel
            self._sujo = True
            self._gravar()


# ---------------------------------------------------------------- um enfeite no palco


class Crescimento:
    """Um enfeite que cresce: o nível à vista e quando subir. ``minutos``: o ``niveis`` do toml."""

    def __init__(self, tempo: TempoDeJogo, id_: str, minutos: Sequence[float]) -> None:
        self.tempo, self.id, self.minutos = tempo, id_, tuple(minutos)
        # nunca acima do que o tempo dá: os limites podem ter mudado, ou a folha perdido um nível
        self.nivel = min(tempo.visto(id_), nivel_de(tempo.segundos(id_), self.minutos))

    def falta(self) -> bool:
        """O tempo já dá para o próximo nível (sobe um por vez)."""
        return nivel_de(self.tempo.segundos(self.id), self.minutos) > self.nivel

    def subiu(self) -> None:
        """A tag ``sobe-<nivel>`` acabou de tocar."""
        self.nivel = min(self.nivel + 1, len(self.minutos))
        self.tempo.marcar(self.id, self.nivel)

    def daqui_a(self) -> float:
        """Segundos de jogo até o próximo nível (``inf`` no último; 0 se já passou): o prazo do ``tick``."""
        if self.nivel >= len(self.minutos):
            return math.inf
        return max(0.0, self.minutos[self.nivel] * 60 - self.tempo.segundos(self.id))


def crescimento(tempo: TempoDeJogo | None, id_: str, minutos: Sequence[float],
                tags: Collection[str]) -> Crescimento | None:
    """O ``Crescimento`` de um enfeite, ou None: sem ``niveis``, sem a conta do tempo ou com a folha
    incompleta (aí ele fica no ``laco``/``parada`` de sempre)."""
    if tempo is None or not minutos:
        return None
    faltam = tags_que_faltam(len(minutos), tags)
    if faltam:
        log.warning("enfeites: %s: a folha não tem %s; fica sem crescer", id_, ", ".join(faltam))
        return None
    return Crescimento(tempo, id_, minutos)


__all__ = [
    "Crescimento", "TempoDeJogo", "caminho_padrao", "crescimento", "nivel_de", "tag_no_nivel", "tag_repouso",
    "tag_sobe", "tags_que_faltam",
]

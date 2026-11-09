"""Duração pelo HowLongToBeat, com cache por chave (spec §17.6, RL.20, D29, DSJ7). Dono: IL6.3.

``buscar`` padrão = ``howlongtobeatpy`` (``HowLongToBeat().async_search(nome)``, maior ``similarity``
≥ 0,8, ``main_story``/``main_extra``/``completionist``), importado só na hora (DSJ7). Sem pacote, erro
ou sem resultado → ``None``; falha não é gravada, "sem resultado" é. Cache ``~/.cache/magi/hltb.json``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from magi.games.protondb import caminho_cache, gravar_cache, ler_cache
from magi.games.tipos import Duracao

log = logging.getLogger(__name__)

SIMILARIDADE_MIN = 0.8
CACHE_FILE = "hltb.json"
RETRY_S = 3600.0

# buscar(nome) -> Duracao | None; None = sem resultado (gravado); exceção = falha (não gravada)
Buscar = Callable[[str], Awaitable[Duracao | None]]


class SemPacote(RuntimeError):
    """``howlongtobeatpy`` não instalado (DSJ7)."""


def _horas(v: Any) -> float | None:
    try:
        h = float(v)
    except (TypeError, ValueError):
        return None
    return round(h, 1) if h > 0 else None


async def buscar_howlongtobeat(nome: str) -> Duracao | None:
    """``buscar`` padrão: import preguiçoso do ``howlongtobeatpy``; sem pacote → :class:`SemPacote`."""
    try:
        from howlongtobeatpy import HowLongToBeat  # type: ignore[import-not-found]
    except ImportError as exc:
        raise SemPacote("howlongtobeatpy não instalado") from exc
    resultados = await HowLongToBeat().async_search(nome)
    if resultados is None:  # a lib devolve None quando a requisição falha
        raise RuntimeError("HowLongToBeat não respondeu")
    bons = [r for r in resultados if float(getattr(r, "similarity", 0) or 0) >= SIMILARIDADE_MIN]
    if not bons:
        return None
    r = max(bons, key=lambda x: float(x.similarity))
    d = Duracao(_horas(getattr(r, "main_story", None)), _horas(getattr(r, "main_extra", None)),
                _horas(getattr(r, "completionist", None)))
    return d if d != Duracao() else None


def _de_json(e: dict[str, Any]) -> Duracao | None:
    if e.get("vazio"):
        return None
    return Duracao(_horas(e.get("principal")), _horas(e.get("extra")), _horas(e.get("completo")))


class HltbCache:
    """Implementa :class:`magi.games.tipos.Hltb`. ``path`` None = ``~/.cache/magi/hltb.json``."""

    def __init__(
        self,
        path: Path | None = None,
        agora: Callable[[], float] = time.time,
        ttl_dias: float = 30.0,
        buscar: Buscar | None = None,
    ) -> None:
        self.path = Path(path) if path is not None else caminho_cache(CACHE_FILE)
        self.agora = agora
        self.ttl_s = ttl_dias * 86400
        self.buscar = buscar or buscar_howlongtobeat
        self._dados: dict[str, dict[str, Any]] | None = None
        self._falhas: dict[str, float] = {}
        self._sem_pacote = False

    def _cache(self) -> dict[str, dict[str, Any]]:
        if self._dados is None:
            self._dados = ler_cache(self.path)
        return self._dados

    def get(self, chave: str) -> Duracao | None:
        """Só o cache."""
        e = self._cache().get(chave)
        return _de_json(e) if e is not None else None

    async def duracao(self, nome: str, chave: str) -> Duracao | None:
        e = self._cache().get(chave)
        if e is not None and self.agora() - float(e.get("em") or 0.0) < self.ttl_s:
            return _de_json(e)
        falha = self._falhas.get(chave)
        if self._sem_pacote or (falha is not None and self.agora() - falha < RETRY_S):
            return self.get(chave)
        try:
            d = await self.buscar(nome)
        except SemPacote:
            log.warning("howlongtobeatpy não instalado: duração dos jogos fica sem resposta")
            self._sem_pacote = True
            return self.get(chave)
        except Exception as exc:  # noqa: BLE001 — a lib de terceiros pode levantar qualquer coisa
            log.info("HowLongToBeat falhou para %r: %s", nome, exc)
            self._falhas[chave] = self.agora()
            return self.get(chave)
        self._falhas.pop(chave, None)
        agora = self.agora()
        if d is None:
            self._cache()[chave] = {"vazio": True, "em": agora}
        else:
            self._cache()[chave] = {"principal": d.principal, "extra": d.extra,
                                    "completo": d.completo, "em": agora}
        gravar_cache(self.path, self._cache())
        return d

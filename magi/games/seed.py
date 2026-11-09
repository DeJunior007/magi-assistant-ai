"""Seed do que o Pedro já contou (spec §17.5, DSJ5, D28). Dono: IL6.2.

``aplicar_seed`` resolve cada nome do ``seed.toml`` pela ``Biblioteca.achar`` (nota ≥ 0,85; senão
``local:<slug>`` com o nome dado), grava com fonte ``fala`` e marca a versão em ``game_seed``: a 2ª
chamada com a mesma versão não grava nada (devolve 0).
"""

from __future__ import annotations

import logging
import tomllib
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from magi.games.tipos import STATUS, Biblioteca, StatusJogo, StatusRepo, chave_local

log = logging.getLogger(__name__)

SEED_PATH = Path(__file__).with_name("seed.toml")
NOTA_MIN = 0.85


@runtime_checkable
class SeedRepo(StatusRepo, Protocol):
    """``StatusRepo`` que também guarda as versões aplicadas do seed (tabela ``game_seed``)."""

    async def seed_aplicado(self, versao: int) -> bool: ...

    async def marcar_seed(self, versao: int) -> None: ...


async def aplicar_seed(
    repo: SeedRepo, biblioteca: Biblioteca, caminho: Path = SEED_PATH, versao: int = 1
) -> int:
    """Grava o seed uma vez por versão; devolve quantos jogos gravou."""
    if await repo.seed_aplicado(versao):
        return 0
    gravados = 0
    for item in _ler(caminho).get("jogo", []):
        s = _status_do_item(item, biblioteca)
        if s is not None and await repo.marcar(s):
            gravados += 1
    await repo.marcar_seed(versao)
    log.info("seed de jogos v%d aplicado: %d gravados", versao, gravados)
    return gravados


def pesos_tag(caminho: Path = SEED_PATH) -> dict[str, float]:
    """Tabela ``[tags]`` do seed: tag do SteamSpy → peso."""
    out: dict[str, float] = {}
    for tag, peso in (_ler(caminho).get("tags") or {}).items():
        try:
            out[str(tag)] = float(peso)
        except (TypeError, ValueError):
            log.warning("seed: peso de tag inválido para %r: %r", tag, peso)
    return out


def _ler(caminho: Path) -> dict[str, Any]:
    try:
        with open(caminho, "rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        log.warning("seed de jogos ilegível (%s): %s", caminho.name, exc)
        return {}


def _status_do_item(item: Any, biblioteca: Biblioteca) -> StatusJogo | None:
    nome = str(item.get("nome") or "").strip() if isinstance(item, dict) else ""
    if not nome:
        log.warning("seed: [[jogo]] sem nome, ignorado")
        return None
    status = item.get("status")
    gosto = item.get("gosto")
    if status is not None and status not in STATUS:
        log.warning("seed: status inválido para %s: %r (ignorado)", nome, status)
        status = None
    if gosto is not None and (not isinstance(gosto, int) or not -2 <= gosto <= 2):
        log.warning("seed: gosto inválido para %s: %r (ignorado)", nome, gosto)
        gosto = None
    achados = biblioteca.achar(nome, limite=1)
    if achados and achados[0][1] >= NOTA_MIN:
        jogo = achados[0][0]
        chave, nome = jogo.chave, jogo.nome or nome
    else:
        chave = chave_local(nome)
    return StatusJogo(chave=chave, nome=nome, status=status, gosto=gosto, fonte="fala")

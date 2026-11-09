"""Coleções da Steam: Favoritos e Ocultos (spec §17.4, D25). Dono: IL6.1.

Lê o ``cloud-storage-namespace-1.json`` da conta (lista de pares ``[chave, {value, is_deleted}]``),
chaves ``user-collections.favorite`` e ``user-collections.hidden``; ``value`` é JSON com ``added``.
Arquivo ausente ou quebrado → coleções vazias.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

ARQUIVO = "cloud-storage-namespace-1.json"
CHAVE_FAVORITOS = "user-collections.favorite"
CHAVE_OCULTOS = "user-collections.hidden"


@dataclass(frozen=True, slots=True)
class Colecoes:
    favoritos: frozenset[int] = frozenset()
    ocultos: frozenset[int] = frozenset()


def ler_colecoes(userdata_conta: Path) -> Colecoes:
    """Coleções da conta em ``userdata_conta`` (o ``userdata/<id>``; o id nunca vai para log)."""
    path = Path(userdata_conta) / "config" / "cloudstorage" / ARQUIVO
    try:
        pares = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Colecoes()
    except (OSError, ValueError) as exc:
        log.warning("coleções da Steam ilegíveis (%s)", type(exc).__name__)
        return Colecoes()
    achados: dict[str, frozenset[int]] = {}
    for par in pares if isinstance(pares, list) else ():
        if not isinstance(par, list) or len(par) != 2 or par[0] not in (CHAVE_FAVORITOS, CHAVE_OCULTOS):
            continue
        achados[par[0]] = _appids(par[1])
    return Colecoes(
        favoritos=achados.get(CHAVE_FAVORITOS, frozenset()),
        ocultos=achados.get(CHAVE_OCULTOS, frozenset()),
    )


def _appids(entrada: Any) -> frozenset[int]:
    """``added`` menos ``removed`` do ``value`` (JSON dentro de string); apagada → vazia."""
    if not isinstance(entrada, dict) or entrada.get("is_deleted"):
        return frozenset()
    try:
        valor = json.loads(entrada.get("value") or "{}")
    except (TypeError, ValueError):
        return frozenset()
    if not isinstance(valor, dict):
        return frozenset()

    def ints(xs: Any) -> set[int]:
        return {int(x) for x in xs if isinstance(x, int) or (isinstance(x, str) and x.isdigit())} \
            if isinstance(xs, list) else set()

    return frozenset(ints(valor.get("added")) - ints(valor.get("removed")))

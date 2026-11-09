"""Coleções da Steam: Favoritos e Ocultos (spec §17.4, D25). Dono: IL6.1.

Lê o ``cloud-storage-namespace-1.json`` da conta (lista de pares ``[chave, {value, is_deleted}]``),
chaves ``user-collections.favorite`` e ``user-collections.hidden``; ``value`` é JSON com ``added``.
Arquivo ausente ou quebrado → coleções vazias.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ARQUIVO = "cloud-storage-namespace-1.json"
CHAVE_FAVORITOS = "user-collections.favorite"
CHAVE_OCULTOS = "user-collections.hidden"


@dataclass(frozen=True, slots=True)
class Colecoes:
    favoritos: frozenset[int] = frozenset()
    ocultos: frozenset[int] = frozenset()


def ler_colecoes(userdata_conta: Path) -> Colecoes:
    """Coleções da conta em ``userdata_conta`` (o ``userdata/<id>``; o id nunca vai para log)."""
    raise NotImplementedError("IL6.1")

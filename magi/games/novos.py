"""Jogos novos para comprar, pela pesquisa com fontes (spec §17.7, RL.19). Dono: IL6.4.

O prompt só leva nomes (nada de horas exatas nem dado pessoal); a resposta vem uma linha por jogo,
``Nome | motivo curto``, só premissa, sem enredo.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from magi.games.config import GamesConfig
from magi.games.tipos import Biblioteca, FonteLoja, Indicacao, Pesquisa, StatusJogo

NOTA_MIN = 0.85


def montar_prompt(
    top: Sequence[str],
    zerados: Sequence[str],
    nao_curti: Sequence[str],
    tenho: Sequence[str],
    n: int,
) -> str:
    """Pede ``n`` jogos **de PC** que ele não tem, no formato ``Nome | motivo curto``."""
    raise NotImplementedError("IL6.4")


async def sugerir(
    pesquisa: Pesquisa,
    loja: FonteLoja,
    biblioteca: Biblioteca,
    status: Mapping[str, StatusJogo],
    cfg: GamesConfig,
    *,
    agora: float,
    top: Sequence[str] = (),
) -> list[Indicacao]:
    """≤ ``novos_max`` indicações ``origem="novo"`` com preço e info, sem o que ele tem, já marcou ou
    é ``borked``. Pesquisa falhou → ``[]``. ``top``: nomes dos favoritos (vazio = calcula pelo
    ``ranking``); nada é gravado no ``game_status``."""
    raise NotImplementedError("IL6.4")

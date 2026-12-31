"""Qual cena vem agora, e quando ela convida. Sem Qt.

``conversar`` é ele puxando conversa (com marca-página, é dela que se fala primeiro); ``convidar`` é ela
puxando, e respeita o dia e a situação. Uma cena largada descansa antes de voltar, e volta por último.
"""

from __future__ import annotations

import random
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime

from .cena import NORMAL, Cena, Saidas, escolher_fala
from .motor import Conversa
from .vinculo import Vinculo

SEM_CONVITE = frozenset({"jogo", "chamada", "foco", "noite", "tela_apagada"})
RECENTE_DIAS = 14  # a marca que ainda está quente
DESCANSO_DIAS = 3  # largou sem responder nada
DESCANSO_MEIO_DIAS = 30  # largou no meio: já viu parte das falas


@dataclass(frozen=True)
class Convite:
    cena: Cena
    texto: str
    gesto: str | None


def serve(cena: Cena, v: Vinculo) -> bool:
    """A cena pode começar agora?"""
    c = v.contexto()
    if c.jeito not in cena.jeitos or not cena.pede.vale(c) or v.dias_desde(v.ultima) < cena.depois:
        return False
    if cena.hora:
        de, ate = cena.hora
        agora = datetime.fromtimestamp(v.agora()).hour
        if not (de <= agora < ate if de < ate else agora >= de or agora < ate):
            return False
    h = v.cenas.get(cena.id)
    if h is None:
        return True
    if h.vista is not None and (cena.repete is None or v.dias_desde(h.vista) < cena.repete):
        return False
    return v.dias_desde(h.largou) >= (DESCANSO_MEIO_DIAS if h.trocas else DESCANSO_DIAS)


def _nota(cena: Cena, v: Vinculo) -> tuple[bool, bool, int]:
    """Nunca largada, depois nunca vista, depois a que combina com as marcas (recente vale 2) e o jeito."""
    h = v.cenas.get(cena.id)
    combina = sum(2 if v.dias_desde(v.marcas.get(m)) <= RECENTE_DIAS else 1 for m in cena.pede.tem)
    do_jeito = NORMAL not in cena.jeitos  # só chega aqui se o jeito de hoje serve
    return h is None or h.largou is None, h is None, combina + do_jeito


def proxima(cenas: Iterable[Cena], v: Vinculo, rng: random.Random | None = None) -> Cena | None:
    """A melhor cena para começar; as que têm marca-página ficam de fora."""
    paginas = v.paginas()
    notas = [(_nota(c, v), c) for c in cenas if c.id not in paginas and serve(c, v)]
    if not notas:
        return None
    topo = max(n for n, _ in notas)
    return (rng or random.Random()).choice([c for n, c in notas if n == topo])


def conversar(cenas: Collection[Cena], v: Vinculo, saidas: Saidas | None = None,
              rng: random.Random | None = None) -> Conversa | None:
    """Ele quer conversar: a cena do marca-página mais novo, ou a próxima. None: hoje não tem assunto."""
    por_id = {c.id: c for c in cenas}
    paradas = (por_id[k] for k, p in v.paginas().items() if k in por_id and p.passo in por_id[k].passos)
    cena = next(paradas, None) or proxima(cenas, v, rng)
    if cena is None:
        return None
    return Conversa(cena, v, clock=v.agora, rng=rng, saidas=saidas, outra=lambda: proxima(cenas, v, rng))


def convidar(cenas: Collection[Cena], v: Vinculo, situacao: Collection[str], saidas: Saidas,
             rng: random.Random | None = None) -> Convite | None:
    """O convite dela, já anotado: no máximo um por dia, nunca numa situação de ``SEM_CONVITE``, nunca no dia
    em que ele saiu de uma conversa, e nunca sobre a que ficou no meio."""
    largou_hoje = any(v.dias_desde(h.largou) <= 0 for h in v.cenas.values())
    if SEM_CONVITE & set(situacao) or v.dias_desde(v.convite) <= 0 or largou_hoje:
        return None
    rng = rng or random.Random()
    cena = proxima(cenas, v, rng)
    if cena is None:
        return None
    c = v.contexto()
    fala = (escolher_fala(cena.convite, c, rng, v.convites)
            or escolher_fala(saidas.falas["convite"], c, rng, v.convites))
    if fala is None:
        return None
    v.convidou(fala.texto)
    return Convite(cena, fala.texto, fala.gesto)

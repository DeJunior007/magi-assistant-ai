"""Tipos e protocolos da biblioteca de jogos (spec §17.1, IL6.0).

Contrato das tarefas IL6.1–IL6.6: não muda sem atualizar a spec §17 no mesmo commit (DSJ1).
Chave do jogo (DSJ2): ``steam:<appid>`` ou ``local:<slug>``, com ``slug`` = ``catalog.normalize(nome)``
e espaço trocado por ``-`` (ver :func:`chave_steam` e :func:`chave_local`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal, Protocol, runtime_checkable

from magi.common.contracts import SearchResult
from magi.core.catalog import normalize

Status = Literal["zerado", "jogando", "largado", "nao_curti", "quero_jogar", "nunca_abri"]
Fonte = Literal["fala", "inferido"]
Origem = Literal["biblioteca", "parado", "novo"]

STATUS: tuple[Status, ...] = ("zerado", "jogando", "largado", "nao_curti", "quero_jogar", "nunca_abri")


def chave_steam(appid: int) -> str:
    """Chave de um jogo da Steam (DSJ2)."""
    return f"steam:{int(appid)}"


def chave_local(nome: str) -> str:
    """Chave de um jogo fora da Steam (DSJ2): ``local:`` + nome normalizado com ``-``."""
    return "local:" + normalize(nome).replace(" ", "-")


@dataclass(frozen=True, slots=True)
class Jogo:
    chave: str  # DSJ2
    nome: str
    appid: int | None = None  # None fora da Steam
    instalado: bool = False
    minutos: int | None = None  # None = sem horas conhecidas; 0 = nunca abriu
    ultima_vez: float | None = None  # epoch
    fonte_horas: Literal["steam", "sessoes"] | None = None
    favorito_steam: bool = False
    oculto_steam: bool = False
    desenvolvedores: tuple[str, ...] = ()
    franquias: tuple[str, ...] = ()
    conquistas: tuple[int, int] | None = None  # (feitas, total); None = sem conquistas


@dataclass(frozen=True, slots=True)
class StatusJogo:
    chave: str
    nome: str
    status: Status | None = None
    gosto: int | None = None  # −2..+2
    nota: int | None = None  # 1..5
    fonte: Fonte = "fala"
    atualizado_em: float = 0.0


@dataclass(frozen=True, slots=True)
class Duracao:  # horas do HLTB
    principal: float | None = None
    extra: float | None = None
    completo: float | None = None


@dataclass(frozen=True, slots=True)
class Preco:
    centavos: int
    desconto_pct: int = 0
    moeda: str = "BRL"


@dataclass(frozen=True, slots=True)
class InfoLoja:
    appid: int
    tags: tuple[str, ...] = ()  # SteamSpy, mais votadas primeiro
    generos: tuple[str, ...] = ()
    categorias: tuple[str, ...] = ()  # "Online Co-op", "Shared/Split Screen Co-op", "LAN Co-op", …
    proton: str | None = None  # platinum|gold|silver|bronze|borked|native|None
    hltb: Duracao | None = None
    preco: Preco | None = None


@dataclass(frozen=True, slots=True)
class Parcela:
    rotulo: str  # "horas (102 h)", "jogou há 3 dias", "conquistas 64%", "você disse que adora"
    valor: float


@dataclass(frozen=True, slots=True)
class Conta:
    chave: str
    total: float
    partes: tuple[Parcela, ...]


@dataclass(frozen=True, slots=True)
class Indicacao:
    nome: str
    origem: Origem
    motivo: str  # uma frase, sem enredo
    chave: str | None = None  # None para jogo novo sem appid achado
    appid: int | None = None
    instalado: bool = False
    info: InfoLoja | None = None
    pontos: float = 0.0


@dataclass(frozen=True, slots=True)
class Pedido:
    tipo: Literal["hoje", "biblioteca", "novos", "coop"] = "hoje"
    parecido_com: str | None = None  # "tipo Red Dead"
    jogadores: int | None = None  # co-op
    horas: float | None = None  # "o que cabe em 10 h"


@dataclass(frozen=True, slots=True)
class Resposta:
    fala: str  # ≤ [games] fala_max jogos, cada um com motivo
    legenda: str = ""  # lista completa para o HUD (ActionResult.full_text)
    ok: bool = True


# --- protocolos (implementações nas tarefas donas) ------------------------------------------


@runtime_checkable
class Biblioteca(Protocol):
    """Biblioteca inteira (IL6.1). ``aproximada``: lista vinda do cache da Steam; ``aviso``: frase
    que fecha a legenda das respostas de lista."""

    @property
    def aproximada(self) -> bool: ...

    @property
    def aviso(self) -> str: ...

    def jogos(self) -> list[Jogo]: ...

    def achar(self, nome: str, limite: int = 3) -> list[tuple[Jogo, float]]: ...


@runtime_checkable
class StatusRepo(Protocol):
    """Status e gosto falados (IL6.2). ``marcar`` → ``False`` = inferido sobre fala, nada gravado."""

    async def get(self, chave: str) -> StatusJogo | None: ...

    async def todos(self) -> list[StatusJogo]: ...

    async def marcar(self, s: StatusJogo) -> bool: ...


@runtime_checkable
class SessoesRepo(Protocol):
    """Sessões dos jogos fora da Steam (IL6.2). ``horas``: chave → (minutos, última vez)."""

    async def somar(self, chave: str, nome: str, inicio: float, fim: float) -> None: ...

    async def horas(self) -> dict[str, tuple[int, float]]: ...


@runtime_checkable
class IniciativaRepo(Protocol):
    """Cota da iniciativa de jogo (IL6.2, DSJ8). ``tipo``: ``parado`` ou ``zerado``."""

    async def registrar(self, tipo: str, chave: str, quando: float) -> None: ...

    async def no_dia(self, dia: date) -> int: ...

    async def ultima(self, chave: str) -> float | None: ...


@runtime_checkable
class IndicacoesRepo(Protocol):
    """Indicações faladas e recusas (IL6.2). Chave ou ``nome:<slug>`` para jogo novo sem appid."""

    async def registrar(self, chaves_ou_nomes: list[str], quando: float) -> None: ...

    async def recentes(self, desde: float) -> set[str]: ...

    async def recusar(self, chave_ou_nome: str, quando: float) -> None: ...

    async def recusas(self) -> dict[str, int]: ...


@runtime_checkable
class FonteLoja(Protocol):
    """Loja Steam + ProtonDB (IL6.3). ``get``: só cache, sem rede."""

    async def info(self, appid: int) -> InfoLoja | None: ...

    async def buscar(self, nome: str) -> int | None: ...

    async def preco(self, appid: int) -> Preco | None: ...

    def get(self, appid: int) -> InfoLoja | None: ...


@runtime_checkable
class Hltb(Protocol):
    """HowLongToBeat com cache (IL6.3, DSJ7). ``get``: só cache."""

    async def duracao(self, nome: str, chave: str) -> Duracao | None: ...

    def get(self, chave: str) -> Duracao | None: ...


@runtime_checkable
class Pesquisa(Protocol):
    """Pesquisa com fontes (é o ``SearchTool.lookup``)."""

    async def lookup(self, prompt: str) -> tuple[SearchResult | None, bool]: ...

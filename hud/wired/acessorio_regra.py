"""Acessórios da Condessa pelo jogo rodando: o jogo, a regra e o debounce (sem Qt, sem rede).

Design em specs/condessa-acessorios/design.md §3; decisões D1–D12 em APROVACAO-2026-11-29.md.

- `Jogo` é o que está aberto (Steam por appid, Minecraft, emulador Nintendo, ou avulso: fora da Steam,
  pelo nome do MangoHud, com o gênero só pela correção local por nome; specs/condessa-acessorios/jogo-avulso.md).
- `escolher(jogo, info, tem_arte, correcao)` desce os níveis: correção local → específico (appid,
  nome como plano B) → LEGO → gênero (tags do SteamSpy antes dos gêneros da loja) → fixos sem loja
  (D3). Sem a arte de um nível, cai no próximo (D12).
- Emulador rodando Pokémon (``pokemon``/``pokémon`` na ROM ou no nome, sem caixa) → específico
  `pokemon` (Pokébola no lugar do Pochita, pet Pikachu; APROVACAO 2026-11-29), que vence o JRPG.
- `Debounce` segura a troca: 5 s para entrar ou trocar, 2,5 s para sair (D10; Pedro, 2026-12-01: "2 a 3 s,
  não precisa esperar 15").
- `Seletor` junta tudo: dado o estado (jogos abertos, relógio monotônico) devolve `Escolha`
  `(acessorio, pets, cores)` ou None; com dois jogos, vale o mais recente a abrir (D2).

O cache de gêneros/tags vem de `acessorio_loja.Loja` (duck typing: `info(appid)` e
`correcao(appid)`), que nunca bloqueia a thread da interface.
"""
from __future__ import annotations

import logging
import unicodedata
from dataclasses import dataclass, field
from typing import Callable, Iterable, NamedTuple, Protocol

log = logging.getLogger(__name__)

MINECRAFT = "MINECRAFT"  # o mesmo nome que o gamerhud usa no chip
AVULSO = "avulso"        # jogo fora da Steam (umu, Proton avulso): só o nome do MangoHud
DESLIGAR = "desligar"    # correção local: este appid nunca ganha acessório
HUMOR = "humor"          # cor da magia que segue `cor_humor` (narrativa)

# Cores da magia (design §5, D11). Os hex finais são acertados na arte.
_DOURADO, _BRANCO_QUENTE = "#ffd36b", "#fff8e0"


@dataclass(frozen=True)
class Jogo:
    fonte: str              # "steam" | "minecraft" | "emulador" | "avulso"
    appid: str | None = None
    nome: str = ""
    pokemon: bool = False   # só no emulador

    @property
    def chave(self) -> tuple:
        return (self.fonte, self.appid or self.nome)


@dataclass(frozen=True)
class Info:
    """O que a loja sabe do appid: só gêneros (appdetails) e tags (SteamSpy), sem nome nem descrição."""
    generos: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Acessorio:
    id: str
    pets: tuple[str, ...] = ()
    cores: tuple[str, ...] = (_DOURADO, _BRANCO_QUENTE)
    as_vezes: str | None = None   # cor que entra de vez em quando (o "Igni" do Witcher, o lenço do RDR2)


class Escolha(NamedTuple):
    acessorio: str
    pets: tuple[str, ...]
    cores: tuple[str, ...]


ACESSORIOS: dict[str, Acessorio] = {a.id: a for a in (
    # específicos (arte fora do repo, MAGI_ACESSORIOS_DIR)
    Acessorio("cyberpunk", ("drone", "capri"), ("#00f0ff", "#ff2a6d")),
    Acessorio("witcher", ("corvo", "lobo"), ("#f4f8ff", "#5aa9ff"), as_vezes="#e0402a"),
    Acessorio("rdr2", ("gata-bandana",), ("#e8b44a", "#fff3c4"), as_vezes="#c0392b"),
    Acessorio("sonserina", ("coruja",), ("#1a7a3a", "#c8d0d4")),
    Acessorio("lego", ("torre-lego",), ("#d01012", "#f2cd37", "#0057a8", "#237841")),
    Acessorio("pokemon", ("pikachu",), ("#e3350d", "#fff8e0")),
    # gêneros (arte no repo)
    Acessorio("luta"), Acessorio("fps"), Acessorio("party"), Acessorio("jrpg"), Acessorio("cartas"),
    Acessorio("fazenda"), Acessorio("sobrevivencia"),
    Acessorio("narrativa", cores=(_DOURADO, HUMOR)),
    Acessorio("esporte"), Acessorio("rpg"), Acessorio("aventura"),
)}

# Específicos: appid → id; o nome normalizado (prefixo) é o plano B.
ESPECIFICOS_APPID = {"1091500": "cyberpunk", "292030": "witcher", "1174180": "rdr2", "990080": "sonserina"}
ESPECIFICOS_NOME = (
    ("cyberpunk 2077", "cyberpunk"),
    ("the witcher 3", "witcher"),
    ("red dead redemption 2", "rdr2"),
    ("hogwarts legacy", "sonserina"),
)


@dataclass(frozen=True)
class Genero:
    id: str
    tags: frozenset[str] = field(default_factory=frozenset)
    generos: frozenset[str] = field(default_factory=frozenset)


def _g(id_: str, tags: Iterable[str] = (), generos: Iterable[str] = ()) -> Genero:
    return Genero(id_, frozenset(t.lower() for t in tags), frozenset(g.lower() for g in generos))


# Do mais específico ao mais geral (design §3.2).
GENEROS: tuple[Genero, ...] = (
    _g("luta", ["Fighting", "2D Fighter", "3D Fighter"]),
    _g("fps", ["FPS"]),
    _g("party", ["Party Game", "Party"]),
    _g("jrpg", ["JRPG"]),
    _g("cartas", ["Roguelike", "Roguelite", "Card Game", "Deckbuilding", "Card Battler"]),
    _g("fazenda", ["Farming Sim", "Agriculture"]),
    _g("sobrevivencia", ["Survival", "Open World Survival Craft"]),
    _g("narrativa", ["Story Rich", "Visual Novel", "Interactive Fiction"]),
    _g("esporte", generos=["Sports", "Racing"]),
    _g("rpg", ["Open World"], generos=["RPG"]),
    _g("aventura", generos=["Action", "Adventure"]),
)


def normalizar(nome: str) -> str:
    """Minúsculas, sem acento e sem ®/™/© (o NFKD vira ™ em "TM", então eles saem antes)."""
    for marca in "®™©":
        nome = nome.replace(marca, " ")
    s = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def compacto(nome: str) -> str:
    """``normalizar`` só com letras e dígitos: ``SILVERPALACECLIENT WIN64 SHIPPING`` → ``silverpalaceclientwin64shipping``."""
    return "".join(c for c in normalizar(nome) if c.isalnum())


def _niveis(jogo: Jogo, info: Info | None, correcao: str | None) -> Iterable[str]:
    """Os candidatos em ordem de prioridade (sem olhar a arte)."""
    if correcao and correcao != DESLIGAR:
        yield correcao
    if jogo.fonte == "steam":
        if jogo.appid in ESPECIFICOS_APPID:
            yield ESPECIFICOS_APPID[jogo.appid]
        nome = normalizar(jogo.nome)
        for prefixo, id_ in ESPECIFICOS_NOME:
            if nome.startswith(prefixo):
                yield id_
        if nome.startswith("lego"):
            yield "lego"
        if info is not None:
            yield from _por_genero(info)
    elif jogo.fonte == "minecraft":
        yield "sobrevivencia"
    elif jogo.fonte == "emulador":
        if jogo.pokemon or "pokemon" in normalizar(jogo.nome):
            yield "pokemon"   # específico (vence o JRPG); sem a arte dele, cai no JRPG
            yield "jrpg"
        else:
            yield "aventura"


def _por_genero(info: Info) -> Iterable[str]:
    """As tags vencem os gêneros; dentro de cada um, a ordem de GENEROS (o mais específico primeiro)."""
    tags = {t.lower() for t in info.tags}
    generos = {g.lower() for g in info.generos}
    for g in GENEROS:
        if g.tags & tags:
            yield g.id
    for g in GENEROS:
        if g.generos & generos:
            yield g.id


def escolher(jogo: Jogo | None, info: Info | None = None,
             tem_arte: Callable[[str], bool] = lambda _id: True,
             correcao: str | None = None) -> str | None:
    """O id do acessório do jogo, ou None. Sem a arte de um nível, desce para o próximo (D12)."""
    if jogo is None or correcao == DESLIGAR:
        return None
    vistos = set()
    for id_ in _niveis(jogo, info, correcao):
        if id_ in vistos:
            continue
        vistos.add(id_)
        if id_ not in ACESSORIOS:
            log.info("acessorios: id desconhecido %r ignorado", id_)
            continue
        if tem_arte(id_):
            return id_
        log.info("acessorios: sem a arte de %r, desce um nível", id_)
    return None


SAIR_S = 2.5   # D10: o jogo fechado há 2,5 s tira o acessório (era 15 s)


class Debounce:
    """Só troca quando a escolha nova dura `entrar` s (entrar ou trocar) ou `sair` s (para None)."""

    def __init__(self, entrar: float = 5.0, sair: float = SAIR_S):
        self.entrar, self.sair = entrar, sair
        self.atual: str | None = None
        self._pendente: str | None = None
        self._desde: float | None = None

    @property
    def pendente(self) -> bool:
        """Há uma escolha nova esperando o tempo dela (a fila do jogo espera a roupa entrar)."""
        return self._desde is not None

    def passo(self, escolha: str | None, mono: float) -> str | None:
        if escolha == self.atual:
            self._desde = None
            return self.atual
        if self._desde is None or escolha != self._pendente:
            self._pendente, self._desde = escolha, mono
        espera = self.sair if escolha is None else self.entrar
        if mono - self._desde >= espera:
            self.atual, self._desde = escolha, None
        return self.atual


def jogos_do_estado(steam: tuple[str | None, str] | None, emulacao=None, avulso: str | None = None) -> list[Jogo]:
    """Monta os `Jogo` a partir de `gamerhud.steam_app()` e `emulador.emulacao_atual()`; `avulso` é o nome do
    MangoHud, que só vira jogo sem Steam e sem emulador (o nome de um emulador no MangoHud é o dele)."""
    jogos = []
    if not steam and emulacao is None and avulso and avulso.strip():
        return [Jogo(AVULSO, None, avulso.strip())]
    if steam:
        appid, nome = steam
        if appid is None and nome == MINECRAFT:
            jogos.append(Jogo("minecraft", None, MINECRAFT))
        elif appid is not None:
            jogos.append(Jogo("steam", str(appid), nome or ""))
    if emulacao is not None:
        jogos.append(Jogo("emulador", None, emulacao.emulador, pokemon=bool(emulacao.pokemon)))
    return jogos


class _Loja(Protocol):
    def info(self, appid: str) -> Info | None: ...
    def correcao(self, appid: str) -> str | None: ...
    def correcao_nome(self, nome: str) -> str | None: ...


def consultar(loja, jogo: Jogo | None) -> tuple[str | None, Info | None]:
    """`(correcao, info)` do jogo na loja: pelo appid (Steam) ou, no avulso, só a correção por nome.
    Sem loja ou sem como consultar, `(None, None)`. Pode levantar (quem chama segura)."""
    if loja is None or jogo is None:
        return None, None
    if jogo.appid:
        return loja.correcao(jogo.appid), loja.info(jogo.appid)
    if jogo.fonte == AVULSO:
        por_nome = getattr(loja, "correcao_nome", None)
        return (por_nome(jogo.nome) if por_nome else None), None
    return None, None


class Seletor:
    """Estado → `Escolha` estável (D2 + D10). Chamar `atualizar` a cada ciclo do chip."""

    def __init__(self, loja: _Loja | None = None, tem_arte: Callable[[str], bool] = lambda _id: True,
                 entrar: float = 5.0, sair: float = SAIR_S):
        self.loja = loja
        self.tem_arte = tem_arte
        self.debounce = Debounce(entrar, sair)
        self._desde: dict[tuple, tuple[float, int]] = {}   # chave → (quando apareceu, ordem)
        self._ordem = 0

    def atual(self, jogos: Iterable[Jogo], mono: float) -> Jogo | None:
        """O jogo mais recente a abrir entre os abertos (D2)."""
        jogos = list(jogos)
        chaves = {j.chave for j in jogos}
        for k in list(self._desde):
            if k not in chaves:
                del self._desde[k]
        for j in jogos:
            if j.chave not in self._desde:
                self._ordem += 1
                self._desde[j.chave] = (mono, self._ordem)
        return max(jogos, key=lambda j: self._desde[j.chave], default=None)

    def escolha_crua(self, jogo: Jogo | None) -> str | None:
        correcao, info = consultar(self.loja, jogo)
        return escolher(jogo, info, self.tem_arte, correcao)

    def atualizar(self, jogos: Iterable[Jogo], mono: float) -> Escolha | None:
        id_ = self.debounce.passo(self.escolha_crua(self.atual(jogos, mono)), mono)
        if id_ is None:
            return None
        a = ACESSORIOS[id_]
        return Escolha(a.id, a.pets, a.cores)

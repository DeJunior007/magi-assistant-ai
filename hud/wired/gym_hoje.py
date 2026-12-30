"""A ACADEMIA na RÁDIO AYANAMI: o ``GET /ayanami/hoje`` do assist-gym (design §5.10 do gym), lido numa
thread a cada ``INTERVALO_S`` (o leitor comum, ``leitor_hoje``).

O token do dispositivo (``agd_…``, criado no app em Perfil → Dispositivos) fica **só** no config local,
``~/.config/magi/config.toml``, que não é do repositório::

    [gym]
    token = "agd_…"
    # url = "https://api-gym.dekasis.com.br"   (o padrão)
    # app = "https://gym.dekasis.com.br"        (o clique na rádio abre)

O token nunca vai para log: das falhas só sai o tipo do erro (e o código HTTP). A resposta não leva peso,
medidas nem PAR-Q (a API não manda); daqui só sai o que a página mostra. Sem ``[gym] token`` não há thread
nem rede, e a estação fica fora do ar.
"""

from __future__ import annotations

import datetime as dt
import json
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from .leitor_hoje import VALIDADE_S, Leitor, Leitura, ler, ler_secao
from .leitor_hoje import inteiro as _inteiro
from .leitor_hoje import opcional as _opcional
from .leitor_hoje import texto as _texto

URL_PADRAO = "https://api-gym.dekasis.com.br"
APP_PADRAO = "https://gym.dekasis.com.br"


class Config(NamedTuple):
    token: str
    url: str = URL_PADRAO
    app: str = APP_PADRAO


class Hoje(NamedTuple):
    dia: str  # "A".."F" ou "R" (descanso)
    titulo: str
    feito: bool
    feitos: int
    planejados: int
    proximo: str | None
    sequencia: int
    ciclo_semana: int
    ultimo_pr: tuple[str, str] | None = None  # (exercício, "AAAA-MM-DD")
    articulacao: tuple[str, str] | None = None  # (junta, "ok" | "incomodo" | "dor")
    comida: Comida | None = None  # a comida de hoje (AL12 do gym); ``None`` com o diário fora


class Comida(NamedTuple):
    """O ``comida`` do ``/ayanami/hoje``: kcal e proteína de hoje contra a meta (``None`` sem meta)."""

    kcal: int
    proteina: int
    meta_kcal: int | None
    meta_proteina: int | None


class Item(NamedTuple):
    nome: str
    series: int
    reps: tuple[int, int]
    feitas: int = 0


class Proximo(NamedTuple):
    dia: str
    titulo: str
    data: str
    itens: tuple[Item, ...]


class Dia(NamedTuple):
    data: str
    dia_semana: int  # 0 = domingo
    dia: str  # "A".."F" ou "R"
    estado: str  # feito | hoje | faltou | futuro | descanso


class Visao(NamedTuple):
    """O ``GET /ayanami/visao``: o que a visão geral da ACADEMIA mostra (sem carga, peso, medidas e PAR-Q)."""

    resumo: Hoje
    itens: tuple[Item, ...]
    cardio: tuple[tuple[str, int, str], ...]  # (tipo, minutos, quando)
    minutos: int
    proximo: Proximo | None
    dias: tuple[Dia, ...]
    semanas: tuple[tuple[str, bool], ...]  # (estado, estrela) de S1 a S8
    nivel: int
    xp: int
    xp_nivel: int
    xp_proximo: int
    escudos: int
    sem_dor: int | None


def ler_config(caminho: Path) -> Config | None:
    """``[gym]`` do config.toml; ``None`` sem token (ou com o config ilegível ou uma URL sem https)."""
    lido = ler_secao(caminho, "gym", "agd_", URL_PADRAO, APP_PADRAO, "academia")
    return None if lido is None else Config(*lido)


def interpretar(corpo: bytes) -> Hoje:
    """O JSON do ``/ayanami/hoje`` → ``Hoje``. Campo faltando ou de tipo errado: ``ValueError``."""
    return _hoje(json.loads(corpo))


def _par(v, a: str, b: str, nome: str) -> tuple[str, str] | None:
    if v is None:
        return None
    if not isinstance(v, dict):
        raise ValueError(nome)
    return _texto(v.get(a), nome), _texto(v.get(b), nome, 12)


def _comida(v) -> Comida | None:
    """O ``comida`` (AL12). Ausente (um gym de antes) ou ``null``: sem a linha da comida."""
    if v is None:
        return None
    if not isinstance(v, dict):
        raise ValueError("comida")
    return Comida(
        _inteiro(v.get("kcal"), "comida.kcal"),
        _inteiro(v.get("proteina"), "comida.proteina"),
        _opcional(v.get("metaKcal"), "comida.metaKcal"),
        _opcional(v.get("metaProteina"), "comida.metaProteina"),
    )


def _hoje(d) -> Hoje:
    if not isinstance(d, dict):
        raise ValueError("corpo")
    semana = d.get("semana")
    if not isinstance(semana, dict):
        raise ValueError("semana")
    feito = d.get("feito")
    if not isinstance(feito, bool):
        raise ValueError("feito")
    proximo = d.get("proximo")
    return Hoje(
        dia=_texto(d.get("dia"), "dia", 2),
        titulo=_texto(d.get("titulo"), "titulo", 40),
        feito=feito,
        feitos=_inteiro(semana.get("feitos"), "semana.feitos"),
        planejados=_inteiro(semana.get("planejados"), "semana.planejados"),
        proximo=None if proximo is None else _texto(proximo, "proximo"),
        sequencia=_inteiro(d.get("sequencia"), "sequencia"),
        ciclo_semana=_inteiro(d.get("cicloSemana"), "cicloSemana"),
        ultimo_pr=_par(d.get("ultimoPr"), "exercicio", "quando", "ultimoPr"),
        articulacao=_par(d.get("articulacao"), "nome", "ultimo", "articulacao"),
        comida=_comida(d.get("comida")),
    )


def _lista(v, nome: str, maximo: int = 40) -> list:
    if not isinstance(v, list) or len(v) > maximo:
        raise ValueError(nome)
    return v


def _item(d, nome: str) -> Item:
    if not isinstance(d, dict):
        raise ValueError(nome)
    reps = _lista(d.get("reps"), nome, 2)
    if len(reps) != 2:
        raise ValueError(nome)
    feitas = d.get("feitas", 0)
    return Item(_texto(d.get("nome"), nome), _inteiro(d.get("series"), nome),
                (_inteiro(reps[0], nome), _inteiro(reps[1], nome)), _inteiro(feitas, nome))


def interpretar_visao(corpo: bytes) -> Visao:
    """O JSON do ``/ayanami/visao`` → ``Visao``. Campo faltando ou de tipo errado: ``ValueError``."""
    d = json.loads(corpo)
    if not isinstance(d, dict):
        raise ValueError("corpo")
    cardio = []
    for c in _lista(d.get("cardio"), "cardio"):
        if not isinstance(c, dict):
            raise ValueError("cardio")
        cardio.append((_texto(c.get("tipo"), "cardio", 30), _inteiro(c.get("minutos"), "cardio"),
                       _texto(c.get("quando"), "cardio", 12)))
    p = d.get("proximoTreino")
    proximo = None
    if p is not None:
        if not isinstance(p, dict):
            raise ValueError("proximoTreino")
        proximo = Proximo(_texto(p.get("dia"), "proximoTreino", 2),
                          _texto(p.get("titulo"), "proximoTreino", 40),
                          _texto(p.get("data"), "proximoTreino", 10),
                          tuple(_item(i, "proximoTreino") for i in _lista(p.get("itens"), "proximoTreino")))
    dias = []
    for x in _lista(d.get("dias"), "dias", 7):
        if not isinstance(x, dict):
            raise ValueError("dias")
        dias.append(Dia(_texto(x.get("data"), "dias", 10), _inteiro(x.get("diaSemana"), "dias") % 7,
                        _texto(x.get("dia"), "dias", 2), _texto(x.get("estado"), "dias", 12)))
    if len(dias) != 7:
        raise ValueError("dias")
    semanas = []
    for x in _lista(d.get("semanas"), "semanas", 8):
        if not isinstance(x, dict) or not isinstance(x.get("estrela"), bool):
            raise ValueError("semanas")
        semanas.append((_texto(x.get("estado"), "semanas", 12), x["estrela"]))
    n = d.get("nivel")
    if not isinstance(n, dict):
        raise ValueError("nivel")
    sem_dor = d.get("semDorSeguidos")
    return Visao(
        resumo=_hoje(d.get("resumo")),
        itens=tuple(_item(i, "itens") for i in _lista(d.get("itens"), "itens")),
        cardio=tuple(cardio),
        minutos=_inteiro(d.get("minutosEstimados"), "minutosEstimados"),
        proximo=proximo,
        dias=tuple(dias),
        semanas=tuple(semanas),
        nivel=_inteiro(n.get("nivel"), "nivel"),
        xp=_inteiro(n.get("xp"), "nivel"),
        xp_nivel=_inteiro(n.get("xpDoNivel"), "nivel"),
        xp_proximo=_inteiro(n.get("xpProximoNivel"), "nivel"),
        escudos=_inteiro(d.get("escudos"), "escudos"),
        sem_dor=None if sem_dor is None else _inteiro(sem_dor, "semDorSeguidos"),
    )


def buscar(cfg: Config) -> Hoje:
    return interpretar(ler(cfg, "/ayanami/hoje"))


def buscar_visao(cfg: Config) -> Visao:
    return interpretar_visao(ler(cfg, "/ayanami/visao"))


class Gym(Leitor):
    """O leitor da ACADEMIA, mais a visão geral. ``fonte`` e ``relogio`` são injetáveis (testes)."""

    estacao = "academia"

    def __init__(self, cfg: Config, fonte: Callable[[Config], Hoje] | None = None,
                 relogio: Callable[[], float] = time.monotonic,
                 fonte_visao: Callable[[Config], Visao] | None = None,
                 parede: Callable[[], dt.datetime] = dt.datetime.now) -> None:
        super().__init__(cfg, fonte or buscar, relogio, parede)
        self._fonte_visao = fonte_visao or buscar_visao
        self._visao: Visao | None = None
        self.visao_versao = 0  # sobe a cada leitura boa da visão (a tela repinta e anima de novo)
        self.visao_falhou = False
        self._pedindo = threading.Lock()
        self.visao_em: dt.datetime | None = None  # a hora da última visão geral lida

    def visao(self) -> Visao | None:
        """A última visão geral lida (a do clique anterior serve até chegar a nova)."""
        return self._visao

    def consultar_visao(self) -> bool:
        """Uma leitura da visão geral, na thread de quem chama. Duas ao mesmo tempo: a segunda desiste."""
        if not self._pedindo.acquire(blocking=False):
            return False
        try:
            v = self._fonte_visao(self.cfg)
        except Exception as e:  # noqa: BLE001 - sem rede, resposta estranha: o painel diz que está sem sinal
            self._avisar("visão geral", e)
            self.visao_falhou = True
            return False
        finally:
            self._pedindo.release()
        self._visao = v
        self.visao_em = self._parede()
        self._ultimo = (v.resumo, self._relogio(), self.visao_em)  # o resumo vale também para a rádio
        self.visao_falhou = self._falhou = False
        self.visao_versao += 1
        return True

    def pedir_visao(self) -> None:
        """O clique na rádio: lê a visão geral numa thread (a tela não espera a rede)."""
        threading.Thread(target=self.consultar_visao, name="radio-academia-visao", daemon=True).start()


def criar(caminho: Path) -> Gym | None:
    cfg = ler_config(caminho)
    return None if cfg is None else Gym(cfg)


__all__ = ["APP_PADRAO", "URL_PADRAO", "VALIDADE_S", "Comida", "Config", "Dia", "Gym", "Hoje", "Item",
           "Leitura", "Proximo", "Visao", "buscar", "buscar_visao", "criar", "interpretar",
           "interpretar_visao", "ler_config"]

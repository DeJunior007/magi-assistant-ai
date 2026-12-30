"""Os ESTUDOS na RÁDIO AYANAMI: o ``GET /ayanami/hoje`` do assist-learn, lido numa thread a cada
``INTERVALO_S`` (o leitor comum, ``leitor_hoje``).

O token do dispositivo (``ald_…``, criado no assist-learn em Perfil → Dispositivos) fica **só** no config
local, ``~/.config/magi/config.toml``, que não é do repositório::

    [learn]
    token = "ald_…"
    # url = "https://ocr.dekasis.com.br"                (o padrão)
    # app = "https://assistlearn.dekasis.com.br/hoje"   (o clique na rádio abre)

O token nunca vai para log. A resposta é conferida campo a campo e só fica o que a página mostra: um campo a
mais é ignorado, e o clique abre o ``app`` do config, nunca o endereço que veio na resposta. Sem ``[learn]
token`` não há thread nem rede, e a estação fica fora do ar. A Ayanami e a Condessa não falam disso: os
estudos só aparecem no painel.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from .leitor_hoje import VALIDADE_S, Leitor, Leitura, inteiro, ler, ler_secao, texto

log = logging.getLogger(__name__)

URL_PADRAO = "https://ocr.dekasis.com.br"
APP_PADRAO = "https://assistlearn.dekasis.com.br/hoje"
MAXIMO = 99_999  # número maior que isso é resposta estranha


class Config(NamedTuple):
    token: str
    url: str = URL_PADRAO
    app: str = APP_PADRAO


class Proximo(NamedTuple):
    materia: str
    titulo: str
    minutos: int


class Hoje(NamedTuple):
    data: str  # "AAAA-MM-DD"
    dias_para_prova: int | None
    sequencia: int
    feitos: int
    total: int
    minimo_feito: bool
    erros_hoje: int  # os erros do ENEM que voltam até hoje
    proximo: Proximo | None  # ``None``: tudo feito (ou, com ``total`` 0, um dia sem bloco)


def ler_config(caminho: Path) -> Config | None:
    """``[learn]`` do config.toml; ``None`` sem token (ou com o config ilegível ou uma URL sem https)."""
    lido = ler_secao(caminho, "learn", "ald_", URL_PADRAO, APP_PADRAO, "estudos")
    if lido is None:
        return None
    cfg = Config(*lido)
    if not cfg.app.startswith("https://"):  # o que abre no navegador: nem na própria máquina sem https
        log.warning("[learn] app sem https: estudos fora do ar")
        return None
    return cfg


def _objeto(v, nome: str) -> dict:
    if not isinstance(v, dict):
        raise ValueError(nome)
    return v


def _numero(d: dict, nome: str) -> int:
    n = inteiro(d.get(nome), nome)
    if n > MAXIMO:
        raise ValueError(nome)
    return n


def _proximo(v) -> Proximo | None:
    if v is None:
        return None
    d = _objeto(v, "proximo")
    if not texto(d.get("url"), "proximo.url").startswith("https://"):  # conferida, mas não usada
        raise ValueError("proximo.url")
    p = Proximo(texto(d.get("materia"), "proximo.materia"), texto(d.get("titulo"), "proximo.titulo"),
                _numero(d, "minutos"))
    if not p.materia:
        raise ValueError("proximo.materia")
    return p


def interpretar(corpo: bytes) -> Hoje:
    """O JSON do ``/ayanami/hoje`` → ``Hoje``. Campo faltando ou de tipo errado: ``ValueError``."""
    d = _objeto(json.loads(corpo), "corpo")
    for nome in ("diasParaProva", "proximo"):  # podem ser ``null``, mas têm de vir
        if nome not in d:
            raise ValueError(nome)
    blocos = _objeto(d.get("blocos"), "blocos")
    minimo = d.get("minimoFeito")
    if not isinstance(minimo, bool):
        raise ValueError("minimoFeito")
    return Hoje(
        data=dt.date.fromisoformat(texto(d.get("data"), "data")).isoformat(),
        dias_para_prova=None if d["diasParaProva"] is None else _numero(d, "diasParaProva"),
        sequencia=_numero(d, "sequencia"),
        feitos=_numero(blocos, "feitos"),
        total=_numero(blocos, "total"),
        minimo_feito=minimo,
        erros_hoje=_numero(d, "errosHoje"),
        proximo=_proximo(d["proximo"]),
    )


def buscar(cfg: Config) -> Hoje:
    return interpretar(ler(cfg, "/ayanami/hoje"))


class Learn(Leitor):
    """O leitor dos ESTUDOS. ``fonte``, ``relogio`` e ``parede`` são injetáveis (testes)."""

    estacao = "estudos"

    def __init__(self, cfg: Config, fonte: Callable[[Config], Hoje] | None = None,
                 relogio: Callable[[], float] = time.monotonic,
                 parede: Callable[[], dt.datetime] = dt.datetime.now) -> None:
        super().__init__(cfg, fonte or buscar, relogio, parede)


def criar(caminho: Path) -> Learn | None:
    cfg = ler_config(caminho)
    return None if cfg is None else Learn(cfg)


__all__ = ["APP_PADRAO", "URL_PADRAO", "VALIDADE_S", "Config", "Hoje", "Learn", "Leitura", "Proximo",
           "buscar", "criar", "interpretar", "ler_config"]

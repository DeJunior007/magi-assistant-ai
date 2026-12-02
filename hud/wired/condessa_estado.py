"""Estado da Condessa compartilhado por todas as telas (palco, Modo Discreto, overlay). Sem Qt.

Antes cada tela decidia sozinha se ela dormia (o palco na fogueira das 20h às 6h, o Discreto das 23h às
7h, o overlay pela lua), e ela podia estar dormindo numa e acordada na outra. Agora tudo sai daqui:

``Estado(atividade, fala, humor, desde)``:

- ``atividade`` ∈ {``acordada``, ``cochilando``, ``dormindo``} pela **rotina** (``rotina``), igual em
  todos os processos sem conversarem: ``NOITE`` (20h–6h, a faixa em que o palco a põe para dormir na
  fogueira) → dormindo; à tarde (``TARDE``), cochilos em horários **determinísticos** — cada faixa de
  ``FAIXA_MIN`` minutos sorteia, com a semente ``data + faixa``, se tem cochilo, quando começa e quanto
  dura; resto → acordada;
- ``fala`` ∈ {``nada``, ``ouvindo``, ``pensando``, ``falando``} pelo estado do núcleo (o ``magui_state``
  que o HUD e o overlay recebem da mesma ponte). Fala/escuta/pensamento **acordam** ela em todas as
  telas e, quando acabam, ela volta à rotina depois de ``ACORDADA_APOS_FALA_S`` (o mesmo atraso em
  todos: o instante da última fala vai no arquivo);
- ``humor``: o termômetro do núcleo (0–4 ou None), o mesmo para as três telas;
- ``desde``: hora (``time.time``) em que a atividade atual começou.

**Publicação** (``Fonte``): cada processo calcula o seu (``Rastreador``) e o grava em ``ESTADO_FILE``
(escrita atômica, só quando muda + um sinal de vida a cada ``VIDA_S``). Quem lê um arquivo **fresco**
(< ``FRESCO_S``) de uma fonte de prioridade maior (o HUD > o overlay) usa o de lá; arquivo velho ou de
prioridade menor → a própria conta (que, pela rotina determinística, dá o mesmo). O arquivo não é o
``condessa-estado.json`` (esse é das reações, ``reacoes/estado.py``).
"""

from __future__ import annotations

import json
import logging
import os
import random
import time
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from pathlib import Path

log = logging.getLogger(__name__)

ESTADO_FILE = Path.home() / ".local/state/magi/condessa-atividade.json"
NOITE = (20 * 60, 6 * 60)  # dormindo (minutos do dia: de, até) — a fogueira do palco
TARDE = (13 * 60, 18 * 60)  # cochilos de vez em quando
FAIXA_MIN = 10  # uma faixa de sorteio de cochilo a cada 10 min
COCHILO_CHANCE = 0.25  # chance de uma faixa da tarde ter cochilo
COCHILO_S = (60.0, 150.0)  # duração do cochilo
ACORDADA_APOS_FALA_S = 45.0  # depois da última fala/escuta, ela segue acordada esse tempo
FRESCO_S = 10.0
VIDA_S = 4.0
FALAS = {"listening": "ouvindo", "thinking": "pensando", "speaking": "falando"}
ATIVIDADES = ("acordada", "cochilando", "dormindo")
PRIORIDADE = {"hud": 2, "overlay": 1}


@dataclass(frozen=True)
class Estado:
    atividade: str = "acordada"
    fala: str = "nada"
    humor: int | None = None
    desde: float = 0.0

    @property
    def dormindo(self) -> bool:
        return self.atividade == "dormindo"

    @property
    def cochilando(self) -> bool:
        return self.atividade == "cochilando"


def _entre(m: float, faixa: tuple[int, int]) -> bool:
    a, b = faixa
    return a <= m < b if a <= b else (m >= a or m < b)


def cochilo_da_faixa(dia: date, faixa: int) -> tuple[float, float] | None:
    """O cochilo da faixa ``faixa`` (índice de ``FAIXA_MIN`` min no dia) de ``dia``: (início, fim) em
    segundos desde a meia-noite, ou None. Determinístico (semente = data + faixa)."""
    ini_min = faixa * FAIXA_MIN
    if not _entre(ini_min, TARDE) or not _entre(ini_min + FAIXA_MIN - 1, TARDE):
        return None
    r = random.Random(f"condessa:{dia.isoformat()}:{faixa}")
    if r.random() >= COCHILO_CHANCE:
        return None
    dur = r.uniform(*COCHILO_S)
    ini = ini_min * 60 + r.uniform(0, FAIXA_MIN * 60 - dur)
    return ini, ini + dur


def rotina(agora: datetime) -> str:
    """A atividade pela hora (sem fala): ``dormindo`` à noite, ``cochilando`` num cochilo da tarde,
    ``acordada`` no resto."""
    m = agora.hour * 60 + agora.minute + agora.second / 60
    if _entre(m, NOITE):
        return "dormindo"
    s = m * 60
    c = cochilo_da_faixa(agora.date(), int(m // FAIXA_MIN))
    if c is not None and c[0] <= s < c[1]:
        return "cochilando"
    return "acordada"


#: cor do humor (o termômetro do núcleo): 0 brava/baixa, 1 incomodada, 2 neutra, 3–4 bem
CORES_HUMOR = {0: "#e5695b", 1: "#e8b04a", 2: "#a183c2", 3: "#3fe680", 4: "#3fe680"}


def cor_humor(humor: int | None) -> str:
    """A cor do humor para placa/subtítulo (None → a de "bem")."""
    return CORES_HUMOR.get(humor if humor is not None else 3, "#3fe680")


def fala_de(magui: str | None) -> str:
    return FALAS.get(magui or "", "nada")


def estado(agora: datetime, magui: str | None, humor: int | None = None,
           ultima_fala: float | None = None, desde: float = 0.0, vigilia: bool = False) -> Estado:
    """O estado puro: a rotina da hora, acordada se ela está falando/ouvindo/pensando ou falou há menos
    de ``ACORDADA_APOS_FALA_S`` (``ultima_fala`` em ``time.time``) ou na ``vigilia`` (a noite com jogo aberto
    do santuário, ``rotinas_vida.Vigilia``)."""
    fala = fala_de(magui)
    t = agora.timestamp()
    atividade = rotina(agora)
    if vigilia or fala != "nada" or (ultima_fala is not None and t - ultima_fala < ACORDADA_APOS_FALA_S):
        atividade = "acordada"
    return Estado(atividade, fala, None if humor is None else max(0, min(4, int(humor))), desde)


class Rastreador:
    """Guarda o instante da última fala e de quando a atividade mudou (``desde``)."""

    def __init__(self) -> None:
        self.ultima_fala: float | None = None
        self.atual = Estado()

    def atualizar(self, agora: datetime, magui: str | None, humor: int | None = None,
                  vigilia: bool = False) -> Estado:
        t = agora.timestamp()
        if fala_de(magui) != "nada":
            self.ultima_fala = t
        novo = estado(agora, magui, humor, self.ultima_fala, self.atual.desde, vigilia)
        if novo.atividade != self.atual.atividade or not self.atual.desde:
            novo = replace(novo, desde=t)
        self.atual = novo
        return novo


def arquivo(caminho: Path | None = None) -> Path:
    """O arquivo comum: ``caminho``, ou ``MAGI_CONDESSA_ESTADO_FILE`` (testes), ou ``ESTADO_FILE``."""
    if caminho is not None:
        return caminho
    env = os.environ.get("MAGI_CONDESSA_ESTADO_FILE")
    return Path(env) if env else ESTADO_FILE


def ler(caminho: Path | None = None, agora: float | None = None) -> tuple[Estado, str, float | None] | None:
    """(estado, fonte, última fala) do arquivo se fresco (< ``FRESCO_S``); senão None."""
    caminho = arquivo(caminho)
    agora = time.time() if agora is None else agora
    try:
        d = json.loads(caminho.read_text(encoding="utf-8"))
        if agora - float(d["t"]) >= FRESCO_S or d.get("atividade") not in ATIVIDADES:
            return None
        e = Estado(d["atividade"], d.get("fala", "nada"), d.get("humor"), float(d.get("desde", 0.0)))
        return e, str(d.get("fonte", "")), d.get("ultima_fala")
    except (OSError, ValueError, KeyError, TypeError):
        return None


def gravar(e: Estado, fonte: str, ultima_fala: float | None, caminho: Path | None = None,
           agora: float | None = None) -> None:
    caminho = arquivo(caminho)
    dados = {**asdict(e), "fonte": fonte, "pid": os.getpid(), "ultima_fala": ultima_fala,
             "t": time.time() if agora is None else agora}
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = caminho.with_name(caminho.name + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(dados), encoding="utf-8")
        os.replace(tmp, caminho)
    except OSError as err:  # disco cheio, pasta sem permissão: as telas seguem com a conta própria
        log.debug("condessa_estado: não gravou (%s)", err)


class Fonte:
    """O estado deste processo (``nome`` = "hud" ou "overlay"): conta própria + o arquivo comum."""

    def __init__(self, nome: str, caminho: Path | None = None) -> None:
        self.nome = nome
        self.caminho = caminho
        self.rastreador = Rastreador()
        self.atual = Estado()
        self._gravado: tuple | None = None
        self._gravado_t = 0.0

    def atualizar(self, magui: str | None, humor: int | None = None,
                  agora: datetime | None = None, vigilia: bool = False) -> Estado:
        agora = agora or datetime.now()
        t = agora.timestamp()
        lido = ler(self.caminho, t)
        if lido is not None and PRIORIDADE.get(lido[1], 0) > PRIORIDADE.get(self.nome, 0):
            e, _, ultima = lido  # uma fonte de prioridade maior está viva: vale a dela
            if isinstance(ultima, (int, float)):
                self.rastreador.ultima_fala = max(ultima, self.rastreador.ultima_fala or 0.0)
            self.rastreador.atual = e
            self.atual = e
            return e
        e = self.rastreador.atualizar(agora, magui, humor, vigilia)
        chave = (e.atividade, e.fala, e.humor, e.desde)
        if chave != self._gravado or t - self._gravado_t >= VIDA_S:
            gravar(e, self.nome, self.rastreador.ultima_fala, self.caminho, t)
            self._gravado, self._gravado_t = chave, t
        self.atual = e
        return e


__all__ = ["ACORDADA_APOS_FALA_S", "ESTADO_FILE", "Estado", "Fonte", "NOITE", "Rastreador", "TARDE",
           "arquivo", "cochilo_da_faixa", "cor_humor", "estado", "fala_de", "gravar", "ler", "rotina"]

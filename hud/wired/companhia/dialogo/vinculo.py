"""O que fica entre as conversas: marcas, confiança, provocação, o jeito dela e o marca-página. Sem Qt.

- **Confiança** (0 a 100) fica. **Provocação** e os **pontos de cada jeito** (até ``PONTOS_MAX``) caem pela
  metade a cada ``MEIA_VIDA_DIAS``: sem conversa, ela volta ao normal sozinha.
- **O jeito** só troca na virada da noite (``VIRADA_H``, ela dormindo): entra com ``ENTRA`` pontos e
  ``VANTAGEM`` sobre os outros, sai abaixo de ``SAI``. Cada jeito ganha no máximo ``GANHO_DIA`` pontos por
  dia (de virada a virada), então uma conversa só nunca troca. A conta é feita no instante da virada: não
  importa quando, nem quantas vezes, alguém pergunta.
- **Sair não muda nada disso.** Só a escolha de uma opção (``andou``) mexe no vínculo; de uma saída ficam o
  marca-página, o histórico da cena (``largou``) e a despedida dita.

Cada passo é gravado junto com o efeito da escolha que levou a ele, então fechar o HUD no meio não perde nem
repete efeito. A gravação é atômica e noutra thread (``gravador.depois``); ``gravar_agora`` é para quando o
HUD fecha. Arquivo que não dá para ler vira ``.ruim`` e ela começa do zero.
"""

from __future__ import annotations

import json
import logging
import math
import os
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path

from ... import gravador
from .cena import CONFIANCA_INICIAL, CONFIANCA_MAX, JEITOS, NORMAL, PONTOS_MAX, Cena, Contexto, Opcao, limitar

log = logging.getLogger(__name__)

ARQUIVO = Path.home() / ".local/state/magi/condessa-vinculo.json"
VERSAO = 1
DIA_S = 86400.0
MEIA_VIDA_DIAS = 2
ENTRA, VANTAGEM, SAI = 4.0, 2.0, 1.5
GANHO_DIA = 3
VIRADA_H = 4  # a mesma hora em que o placar do dia fecha
VIRADAS_MAX = 30  # mais dias parado que isto não muda a conta
PAGINA_DIAS = 7
CONVITES_MAX = 10
DESPEDIDAS_MAX = 12


@dataclass(frozen=True)
class Pagina:
    """O marca-página: onde a conversa parou."""

    passo: str
    trocas: int
    em: float


@dataclass(frozen=True)
class Historico:
    """``vista``: foi até o fim. ``largou``: abriu e não acabou, com ``trocas`` respostas (some se acabar)."""

    vista: float | None = None
    largou: float | None = None
    trocas: int = 0
    despedida: str = ""  # a última que ela disse nesta cena


def dia_de(t: float) -> date:
    return datetime.fromtimestamp(t).date()


def _viradas(de: float, ate: float) -> list[float]:
    """As viradas da noite em (de, ate], no máximo as ``VIRADAS_MAX`` últimas."""
    fim = datetime.fromtimestamp(ate).replace(hour=VIRADA_H, minute=0, second=0, microsecond=0)
    todas = ((fim - timedelta(days=k)).timestamp() for k in range(VIRADAS_MAX, -1, -1))
    return [t for t in todas if de < t <= ate]


def _numero(v: object) -> float | None:
    return float(v) if type(v) in (int, float) and math.isfinite(v) else None


class Vinculo:
    def __init__(self, estado_file: Path | None = None, clock: Callable[[], float] = time.time) -> None:
        self.caminho = Path(estado_file or os.environ.get("MAGI_CONDESSA_VINCULO") or ARQUIVO)
        self.agora = clock
        self.marcas: dict[str, float] = {}  # nome → quando
        self.confianca = CONFIANCA_INICIAL
        self.cenas: dict[str, Historico] = {}
        self.ultima: float | None = None  # a última resposta dele
        self.convite: float | None = None  # o último convite dela
        self.convites: list[str] = []  # os textos dos últimos
        self._pontos: dict[str, tuple[float, float]] = {}  # jeito ou provocacao → (quanto, quando)
        self._hoje: dict[str, int] = {}  # quanto cada jeito já ganhou desde a última virada
        self._jeito = NORMAL
        self._virou = clock()  # até quando as viradas já foram contadas
        self._paginas: dict[str, Pagina] = {}
        self._ler()

    # ---------------------------------------------------------------- leitura do vínculo

    def _quanto(self, nome: str, quando: float) -> float:
        n, em = self._pontos.get(nome, (0.0, quando))
        return n * 0.5 ** (max(0.0, quando - em) / (MEIA_VIDA_DIAS * DIA_S))

    @property
    def provocacao(self) -> int:
        return round(self._quanto("provocacao", self.agora()))

    def pesos(self) -> dict[str, float]:
        """Os pontos de cada jeito agora."""
        agora = self.agora()
        return {j: self._quanto(j, agora) for j in JEITOS}

    def jeito(self) -> str | None:
        """O jeito de hoje; None é o normal."""
        self._virar()
        return None if self._jeito == NORMAL else self._jeito

    def _virar(self) -> None:
        agora = self.agora()
        antes = self._jeito
        for t in _viradas(self._virou, agora):
            self._hoje = {}
            pesos = {j: self._quanto(j, t) for j in JEITOS}
            primeiro, segundo = sorted(JEITOS, key=pesos.__getitem__, reverse=True)[:2]
            if pesos[primeiro] >= ENTRA and pesos[primeiro] - pesos[segundo] >= VANTAGEM:
                self._jeito = primeiro
            elif self._jeito != NORMAL and pesos[self._jeito] < SAI:
                self._jeito = NORMAL
        self._virou = max(self._virou, agora)
        if self._jeito != antes:
            self._gravar()

    def contexto(self, jeito: str | None = None, momento: frozenset[str] = frozenset()) -> Contexto:
        """``jeito``: o da conversa aberta (com ``"normal"`` no lugar de None); sem ele, o de hoje."""
        return Contexto(jeito or self.jeito() or NORMAL, frozenset(self.marcas), self.confianca,
                        self.provocacao, momento)

    def dias_desde(self, t: float | None) -> float:
        """Dias do calendário desde ``t`` (infinito se nunca)."""
        return math.inf if t is None else (dia_de(self.agora()) - dia_de(t)).days

    def paginas(self) -> dict[str, Pagina]:
        """Os marca-páginas que ainda valem, por cena, do mais novo ao mais velho."""
        desde = self.agora() - PAGINA_DIAS * DIA_S
        return dict(sorted(((k, p) for k, p in self._paginas.items() if p.em > desde),
                           key=lambda kp: kp[1].em, reverse=True))

    def despedidas(self) -> list[str]:
        """As últimas despedidas ditas, para não repetir."""
        ditas = [h for h in self.cenas.values() if h.despedida]
        ditas.sort(key=lambda h: max(h.vista or 0.0, h.largou or 0.0))
        return [h.despedida for h in ditas[-DESPEDIDAS_MAX:]]

    # ---------------------------------------------------------------- o que a conversa anota

    def andou(self, cena: Cena, passo: str, trocas: int, final: bool, opcao: Opcao | None = None) -> None:
        """Chegou num passo; ``opcao`` é a resposta que levou a ele."""
        self._virar()  # as viradas de antes não podem contar os pontos de agora
        agora = self.agora()
        if opcao:
            self._aplicar(opcao, agora)
        h = self.cenas.get(cena.id, Historico())
        self._paginas = self.paginas()
        self._paginas.pop(cena.id, None)
        if final:
            self.cenas[cena.id] = Historico(vista=agora, despedida=h.despedida)
            self.ultima = agora
        else:
            self.cenas[cena.id] = replace(h, largou=agora, trocas=trocas)
            if passo != cena.comeco:
                self._paginas[cena.id] = Pagina(passo, trocas, agora)
        self._gravar()

    def _aplicar(self, opcao: Opcao, agora: float) -> None:
        for nome, n in opcao.efeitos:
            if nome == "confianca":
                self.confianca = limitar(self.confianca + n, CONFIANCA_MAX)
                continue
            if nome in JEITOS:
                if self._hoje.get(nome, 0) >= GANHO_DIA:
                    continue
                self._hoje[nome] = self._hoje.get(nome, 0) + n
            self._pontos[nome] = (limitar(self._quanto(nome, agora) + n, PONTOS_MAX), agora)
        for m in opcao.marcas:
            self.marcas[m] = agora
        if not opcao.segue:
            self.ultima = agora

    def despediu(self, cena_id: str, texto: str) -> None:
        self.cenas[cena_id] = replace(self.cenas.get(cena_id, Historico()), despedida=texto)
        self._gravar()

    def convidou(self, texto: str) -> None:
        self.convite = self.agora()
        self.convites = [*self.convites, texto][-CONVITES_MAX:]
        self._gravar()

    # ---------------------------------------------------------------- disco

    def _texto(self) -> str:
        return json.dumps({
            "versao": VERSAO, "marcas": self.marcas, "confianca": self.confianca, "pontos": self._pontos,
            "hoje": self._hoje, "jeito": self._jeito, "virou": self._virou, "ultima": self.ultima,
            "convite": self.convite, "convites": self.convites,
            "cenas": {k: asdict(h) for k, h in self.cenas.items()},
            "paginas": {k: asdict(p) for k, p in self._paginas.items()},
        }, ensure_ascii=False, separators=(",", ":"))

    def _gravar(self) -> None:
        gravador.depois(self.caminho, self._texto())

    def gravar_agora(self) -> bool:
        """Para quando o HUD fecha: só volta com o arquivo no disco."""
        return gravador.agora(self.caminho, self._texto())

    def _ler(self) -> None:
        try:
            d = json.loads(self.caminho.read_text(encoding="utf-8"))
            if not isinstance(d, dict) or d.get("versao") != VERSAO:
                raise ValueError("formato que não conheço")
        except FileNotFoundError:
            return
        except (OSError, ValueError, RecursionError) as e:
            log.warning("vínculo: não li %s (%s); começa do zero", self.caminho.name, e)
            try:
                os.replace(self.caminho, self.caminho.with_name(f"{self.caminho.name}.ruim"))
            except OSError:
                pass
            return
        agora = self.agora()

        def quando(v: object) -> float | None:
            """Uma data; a do futuro (o relógio esteve errado) vira agora, senão travaria tudo até lá."""
            t = _numero(v)
            return None if t is None or t < 0 else min(t, agora)

        def tabela(chave: str) -> dict:
            v = d.get(chave)
            return v if isinstance(v, dict) else {}

        self.marcas = {k: t for k, v in tabela("marcas").items() if (t := quando(v)) is not None}
        c = _numero(d.get("confianca"))
        self.confianca = CONFIANCA_INICIAL if c is None else limitar(int(c), CONFIANCA_MAX)
        for k, v in tabela("pontos").items():
            if isinstance(v, list) and len(v) == 2:
                n, em = _numero(v[0]), quando(v[1])
                if n is not None and em is not None:
                    self._pontos[k] = (limitar(n, PONTOS_MAX), em)
        self._hoje = {k: int(n) for k, v in tabela("hoje").items() if (n := _numero(v)) is not None}
        self._jeito = d["jeito"] if d.get("jeito") in JEITOS else NORMAL
        virou = quando(d.get("virou"))
        self._virou = agora if virou is None else virou
        self.ultima, self.convite = quando(d.get("ultima")), quando(d.get("convite"))
        convites = d.get("convites")
        if isinstance(convites, list):
            self.convites = [x for x in convites if isinstance(x, str)][-CONVITES_MAX:]
        for k, h in tabela("cenas").items():
            if isinstance(h, dict):
                dita = h.get("despedida")
                self.cenas[k] = Historico(quando(h.get("vista")), quando(h.get("largou")),
                                          int(_numero(h.get("trocas")) or 0),
                                          dita if isinstance(dita, str) else "")
        for k, p in tabela("paginas").items():
            em = quando(p.get("em")) if isinstance(p, dict) else None
            if em is not None and isinstance(p.get("passo"), str):
                self._paginas[k] = Pagina(p["passo"], int(_numero(p.get("trocas")) or 0), em)

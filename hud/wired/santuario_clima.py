"""Quando chove no santuário (SDD ``specs/santuario-luz``, S5). Sem Qt e sem a placa.

``[hud] clima = { lat = …, lon = … }`` no ``config.toml`` liga a leitura do tempo de fora; sem a chave
(ou com ela errada), a chuva vem por **sorteio**. A coordenada só existe no ``config.toml`` de cada um:
nunca vai para o repositório nem para o log.

- ``Clima`` é quem a ``LuzGpu`` e o clima do topo (``santuario_clima_topo``) consultam: ``agora()`` e
  ``tempo()`` só leem um valor pronto. Quem o cria e o fecha é a ``TelaSantuario`` (um só para os dois). A
  rede fica numa thread própria, com a menor prioridade, que só existe com o HUD à vista e com um lugar no
  config.
- **Leitura:** Open-Meteo, sem chave e sem cookie: o ``current`` (``weather_code``, ``precipitation``,
  ``cloud_cover``; e, para o topo, ``temperature_2m``, ``precipitation_probability`` e ``is_day``) e o
  ``daily`` de hoje (máxima, mínima e a chance de chuva do dia), a cada ``INTERVALO_S``. Na URL vai só a
  coordenada com 2 casas. Os campos do topo são opcionais: faltando um, a chuva continua.
- **Regra:** chove com precipitação, com código de chuva, ou com nuvens a partir de ``NUBLADO``.
  Começa na primeira leitura assim; só para com ``SECAS`` leituras seguidas secas e com menos de
  ``ABERTO`` de nuvens (entre os dois limites, fica fechado, com a garoa rala).
- **Intensidade** (``Chuva.forca``, 0 a 1, contínua): o maior entre os mm/h e o do código. Só nublado é
  ``RALA``: céu fechado e uma garoa quase sem gotas. O código 95 para cima é trovoada.
- **Sem rede:** a última leitura boa vale ``VALIDADE_S``; depois, o sorteio, até uma leitura boa.
- ``[hud] clima_clarao = false`` desliga o clarão da trovoada.
- **Chuva à força** (para ver a chuva sem esperar): ``MAGI_CHUVA=0.7`` no ambiente do HUD faz chover com essa
  força (0 a 1) o tempo todo; ``MAGI_CHUVA=0.7,trovoada`` troveja junto. Só no lançamento que a põe.
- **Nuvens** (``cobertura()``, 0 a 1): o ``cloud_cover`` da última leitura boa, para as nuvens que passam no
  céu (``santuario_nuvens``). Sem lugar, sem leitura ou com ela vencida: 0 (céu limpo; a chuva do sorteio
  fecha o céu sozinha).

Quem anima é ``santuario_gpu_horas.RampaChuva``.
"""

from __future__ import annotations

import json
import logging
import math
import os
import random
import threading
import time
import tomllib
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

log = logging.getLogger(__name__)

URL = (
    "https://api.open-meteo.com/v1/forecast?latitude={lat:.2f}&longitude={lon:.2f}"
    "&current=weather_code,precipitation,cloud_cover,temperature_2m,precipitation_probability,is_day"
    "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&forecast_days=1&timezone=auto"
)
USER_AGENT = "weather-client/1.0"  # genérico: nada do HUD, do PC ou da pessoa
TIMEOUT_S = 5.0
MAX_BYTES = 65536
INTERVALO_PADRAO_S = 900.0
INTERVALO_S = 30 * 60.0
VALIDADE_S = 3 * 3600.0
OLHAR_S = 60.0  # a thread acorda para ver se já é hora: a espera não conta o tempo do PC suspenso

NUBLADO = 70.0  # % de nuvens: a partir daqui chove
ABERTO = 55.0  # % de nuvens: abaixo daqui pode parar
SECAS = 2
RALA = 0.08  # só nublado
#: a força de cada código WMO de garoa, chuva, pancada e trovoada. A neve entra pela precipitação
CODIGOS = {
    **{51: 0.15, 53: 0.22, 55: 0.30, 56: 0.20, 57: 0.30},
    **{61: 0.35, 63: 0.60, 65: 0.85, 66: 0.35, 67: 0.70},
    **{80: 0.40, 81: 0.65, 82: 0.95, 95: 0.85, 96: 0.95, 99: 1.0},
}
TROVOADA = frozenset({95, 96, 99})
#: mm/h → força; entre dois pontos, reta
MM_H = ((0.0, 0.08), (0.2, 0.15), (1.0, 0.28), (2.5, 0.42), (10.0, 0.75), (30.0, 1.0))

#: o sorteio: (peso, força mínima, força máxima, trovoada)
SORTEIO_NIVEIS = (
    (25, RALA, RALA, False),
    (20, 0.12, 0.28, False),
    (25, 0.30, 0.45, False),
    (15, 0.50, 0.68, False),
    (10, 0.75, 0.90, False),
    (5, 0.88, 1.0, True),
)
SORTEIO_CHUVA_S = (20 * 60.0, 45 * 60.0)
SORTEIO_DESCANSO_S = (3 * 3600.0, 8 * 3600.0)


class Lugar(NamedTuple):
    lat: float
    lon: float


class Leitura(NamedTuple):
    codigo: int
    precipitacao: float  # mm/h
    nuvens: float  # %
    # o resto só o topo usa (None = a resposta não trouxe)
    temperatura: float | None = None  # °C agora
    chance: float | None = None  # % de chuva agora
    dia: bool | None = None  # o sol está de pé?
    maxima: float | None = None  # °C de hoje
    minima: float | None = None
    chance_dia: float | None = None  # a maior % de chuva de hoje


class Chuva(NamedTuple):
    """O que a luz pede: o céu fechado, o quanto cai (0 a 1) e se troveja."""

    fechado: bool = False
    forca: float = 0.0
    trovoada: bool = False


SECO = Chuva()


class Tempo(NamedTuple):
    """O que o topo mostra: a última leitura boa e a chuva que a regra tirou dela (a mesma do quarto)."""

    leitura: Leitura
    chuva: Chuva


def agora_s() -> float:
    """Segundos que também andam com o PC suspenso e não pulam com o acerto do relógio."""
    return time.clock_gettime(time.CLOCK_BOOTTIME)


# ---------------------------------------------------------------- configuração


def _numero(v, limite: float) -> float | None:
    if isinstance(v, bool) or not isinstance(v, int | float):
        return None
    return float(v) if math.isfinite(v) and abs(v) <= limite else None


def _hud(caminho: Path) -> dict:
    try:
        hud = tomllib.loads(caminho.read_text(encoding="utf-8")).get("hud")
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return {}
    return hud if isinstance(hud, dict) else {}


def ler_clarao(caminho: Path) -> bool:
    """``[hud] clima_clarao``: só ``true`` ou a falta da chave ligam (na dúvida, sem clarão)."""
    return _hud(caminho).get("clima_clarao", True) is True


def ler_lugar(caminho: Path) -> Lugar | None:
    """``[hud] clima``, já com 2 casas; ausente ou errado = ``None`` (o sorteio). O aviso não diz o valor."""
    v = _hud(caminho).get("clima")
    if v is None:
        return None
    lat = _numero(v.get("lat"), 90.0) if isinstance(v, dict) else None
    lon = _numero(v.get("lon"), 180.0) if isinstance(v, dict) else None
    if lat is None or lon is None:
        log.warning("[hud] clima inválido (esperado { lat = …, lon = … }): a chuva fica por sorteio")
        return None
    return Lugar(round(lat, 2), round(lon, 2))


# ---------------------------------------------------------------- a rede


class _SemDesvio(urllib.request.HTTPRedirectHandler):
    """Um desvio levaria a coordenada a outro endereço: vira erro."""

    def redirect_request(self, *_a, **_k):
        return None


def _abrir_url(req: urllib.request.Request, timeout: float):
    return urllib.request.build_opener(_SemDesvio).open(req, timeout=timeout)


def interpretar(corpo: bytes) -> Leitura:
    """A resposta vira ``Leitura``; qualquer coisa fora do esperado levanta ``ValueError``."""
    dados = json.loads(corpo)
    atual = dados.get("current") if isinstance(dados, dict) else None
    if not isinstance(atual, dict):
        raise ValueError("resposta sem current")
    codigo = _numero(atual.get("weather_code"), 99)
    chuva = _numero(atual.get("precipitation"), 1000.0)
    nuvens = _numero(atual.get("cloud_cover"), 100.0)
    if codigo is None or chuva is None or nuvens is None or min(codigo, chuva, nuvens) < 0:
        raise ValueError("valores fora do esperado")
    intervalo = _numero(atual.get("interval"), 3600.0)  # a precipitação é a soma destes segundos
    if intervalo is None or intervalo < 60:
        intervalo = INTERVALO_PADRAO_S
    temp = _numero(atual.get("temperature_2m"), 80.0)
    chance = _pct(atual.get("precipitation_probability"))
    dia = atual.get("is_day")
    dia = bool(dia) if isinstance(dia, int) and dia in (0, 1) else None
    hoje = dados.get("daily")
    hoje = hoje if isinstance(hoje, dict) else {}

    def primeiro(nome: str):
        v = hoje.get(nome)
        return v[0] if isinstance(v, list) and v else None

    maxima = _numero(primeiro("temperature_2m_max"), 80.0)
    minima = _numero(primeiro("temperature_2m_min"), 80.0)
    return Leitura(int(codigo), chuva * 3600 / intervalo, nuvens, temp, chance, dia, maxima, minima,
                   _pct(primeiro("precipitation_probability_max")))


def _pct(v) -> float | None:
    v = _numero(v, 100.0)
    return v if v is not None and v >= 0 else None


def buscar(lugar: Lugar) -> Leitura:
    """Uma leitura. Levanta em qualquer falha."""
    req = urllib.request.Request(URL.format(lat=lugar.lat, lon=lugar.lon), headers={"User-Agent": USER_AGENT})
    with _abrir_url(req, TIMEOUT_S) as r:
        corpo = r.read(MAX_BYTES + 1)
    if len(corpo) > MAX_BYTES:
        raise ValueError("resposta grande demais")
    return interpretar(corpo)


# ---------------------------------------------------------------- a regra


def molha(x: Leitura) -> bool:
    return x.precipitacao > 0 or x.codigo in CODIGOS or x.nuvens >= NUBLADO


def forca(x: Leitura) -> float:
    """0 a 1, contínua nos mm/h."""
    v = MM_H[-1][1]
    for (a, fa), (b, fb) in zip(MM_H, MM_H[1:], strict=False):
        if x.precipitacao < b:
            v = fa + (fb - fa) * (x.precipitacao - a) / (b - a)
            break
    return max(v, CODIGOS.get(x.codigo, 0.0))


class Regra:
    """A histerese entre as leituras (ver o topo do módulo)."""

    def __init__(self) -> None:
        self._fechado = False
        self._secas = 0

    def ler(self, x: Leitura) -> Chuva:
        if molha(x):
            self._fechado, self._secas = True, 0
        elif x.nuvens < ABERTO:
            self._secas += 1
            if self._secas >= SECAS:
                self._fechado = False
        else:
            self._secas = 0  # no meio: fica como estava
        return Chuva(True, forca(x), x.codigo in TROVOADA) if self._fechado else SECO


class Sorteio:
    """Chuva de vez em quando, cada uma com a sua força: começa no descanso, depois alterna. ``agora``
    aceita qualquer salto."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.recomecar()

    def recomecar(self) -> None:
        self._chuva, self._fim = SECO, None

    def _nivel(self) -> Chuva:
        _, a, b, trovoada = self.rng.choices(SORTEIO_NIVEIS, [n[0] for n in SORTEIO_NIVEIS])[0]
        return Chuva(True, self.rng.uniform(a, b), trovoada)

    def agora(self, agora: float) -> Chuva:
        if self._fim is None:
            self._fim = agora + self.rng.uniform(*SORTEIO_DESCANSO_S)
        while agora >= self._fim:
            self._chuva = SECO if self._chuva.fechado else self._nivel()
            self._fim += self.rng.uniform(*(SORTEIO_CHUVA_S if self._chuva.fechado else SORTEIO_DESCANSO_S))
        return self._chuva


# ---------------------------------------------------------------- quem a luz consulta


ENV_CHUVA = "MAGI_CHUVA"


def chuva_forcada(valor: str | None) -> Chuva | None:
    """``"0.7"`` / ``"0.7,trovoada"`` → a chuva fixa; vazio ou ilegível → ``None`` (o clima de sempre)."""
    if not valor:
        return None
    partes = [x.strip().lower() for x in valor.split(",")]
    try:
        f = float(partes[0])
    except ValueError:
        log.warning("%s ilegível (%r): fica o clima de sempre", ENV_CHUVA, valor)
        return None
    return Chuva(True, min(1.0, max(0.0, f)), "trovoada" in partes[1:])


class Clima:
    """``fonte`` (lugar → ``Leitura``), ``relogio`` e ``sorteio`` são injetáveis (testes)."""

    def __init__(
        self,
        lugar: Lugar | None = None,
        fonte: Callable[[Lugar], Leitura] | None = None,
        relogio: Callable[[], float] = agora_s,
        sorteio: Sorteio | None = None,
        clarao: bool = True,
    ) -> None:
        self.clarao = clarao
        self._lugar = lugar
        self._fonte = fonte or buscar
        self._relogio = relogio
        self._sorteio = sorteio or Sorteio()
        self._regra = Regra()
        # (chuva, quando, a leitura): trocado inteiro pela thread
        self._ultimo: tuple[Chuva, float, Leitura] | None = None
        self._no_sorteio = True
        self._falhou = False
        self._thread: threading.Thread | None = None
        self._parar = threading.Event()
        self._forcada = chuva_forcada(os.environ.get(ENV_CHUVA))

    @property
    def tem_lugar(self) -> bool:
        """Há um lugar no config (sem ele, a chuva é por sorteio e o topo não tem o que mostrar)."""
        return self._lugar is not None

    @property
    def latitude(self) -> float | None:
        """A latitude do config (o sol e a lua só leem o sinal dela, o hemisfério); ``None`` sem lugar."""
        return None if self._lugar is None else self._lugar.lat

    @property
    def falhou(self) -> bool:
        """A última consulta falhou (sem rede, resposta estranha)."""
        return self._falhou

    def tempo(self) -> Tempo | None:
        """O tempo de fora para o topo: a última leitura boa, até ``VALIDADE_S``; ``None`` sem ela (sem lugar,
        sem rede há muito tempo, ainda sem a primeira). Barato, como ``agora()``."""
        ultimo = self._ultimo
        if ultimo is None or self._relogio() - ultimo[1] >= VALIDADE_S:
            return None
        return Tempo(ultimo[2], ultimo[0])

    def cobertura(self) -> float:
        """As nuvens de fora (0 a 1, o ``cloud_cover``) da última leitura boa, até ``VALIDADE_S``; 0 sem ela.
        Barato, como ``agora()``."""
        t = self.tempo()
        return 0.0 if t is None else min(1.0, max(0.0, t.leitura.nuvens / 100.0))

    def agora(self) -> Chuva:
        """Barato: pode ser chamado a cada quadro."""
        if self._forcada is not None:
            return self._forcada
        agora, ultimo = self._relogio(), self._ultimo
        if ultimo is not None and agora - ultimo[1] < VALIDADE_S:
            self._no_sorteio = False
            return ultimo[0]
        if not self._no_sorteio:  # a última leitura venceu: o sorteio começa do descanso
            self._no_sorteio = True
            self._sorteio.recomecar()
        return self._sorteio.agora(agora)

    def consultar(self) -> bool:
        """Uma leitura, na thread de quem chama. Falha não muda nada: a última continua até vencer."""
        try:
            x = self._fonte(self._lugar)
            antes = self._ultimo
            if antes is not None and self._relogio() - antes[1] >= VALIDADE_S:
                self._regra = Regra()  # depois de um buraco grande, a histerese antiga não vale
            self._ultimo = (self._regra.ler(x), self._relogio(), x)
        except Exception as e:  # noqa: BLE001 - sem rede, resposta estranha: nada derruba o HUD
            if not self._falhou:  # só o tipo: a mensagem pode trazer a URL
                log.info("clima: leitura falhou (%s)", type(e).__name__)
            self._falhou = True
            return False
        self._falhou = False
        return True

    def iniciar(self) -> None:
        """Começa a ler o tempo de fora. Sem lugar no config não há thread nem rede."""
        if self._lugar is None or self._thread is not None or self._parar.is_set():
            return
        self._thread = threading.Thread(target=self._rodar, name="santuario-clima", daemon=True)
        self._thread.start()

    def fechar(self) -> None:
        self._parar.set()

    def _rodar(self) -> None:
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)  # no Linux vale só para a thread
        except OSError:
            pass
        while not self._parar.is_set():
            proxima = self._relogio() + INTERVALO_S
            self.consultar()
            while (falta := proxima - self._relogio()) > 0:
                if self._parar.wait(min(OLHAR_S, falta)):
                    return


def criar(caminho: Path) -> Clima:
    return Clima(ler_lugar(caminho), clarao=ler_clarao(caminho))

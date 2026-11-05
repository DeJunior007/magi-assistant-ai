"""Config da Ayanami (dono: Y0.2; spec §9.1–§9.2, [DS8]).

- ``ayanami.toml`` (montado só-leitura em ``/etc/ayanami/ayanami.toml``): tudo que não é segredo.
  :func:`ler` devolve um :class:`AyanamiConfig` (dataclasses ``frozen``). Chave desconhecida, tipo
  errado ou valor fora da faixa → :class:`ConfigError` com o caminho da chave; a API não sobe.
- ``.env`` (``0600``, fora do git): só segredos. :func:`ler_segredos` lê **por nome** e devolve
  :class:`Segredos`, cujo ``repr`` nunca mostra valores; ``faltando`` lista só os nomes das
  obrigatórias da fase ligada que não vieram (a API sobe degradada, ``/saude`` ``ok=false``).
"""

from __future__ import annotations

import logging
import os
import re
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CAMINHO_PADRAO = Path("/etc/ayanami/ayanami.toml")
ESCOPOS_MCP = frozenset({
    "ler", "tarefas", "casa", "memoria-escrever",
    # ayanami-plataforma (spec §4, D13 revisto)
    "web", "pessoal-ler", "email-ler",
    # ideias-assistente (spec §4, DSI3): fora do padrão; só por +pessoal-escrever no token
    "pessoal-escrever",
})
ESCOPOS_MCP_PADRAO = ("ler", "tarefas", "web")  # D13 revisto

log = logging.getLogger(__name__)


class ConfigError(ValueError):
    """Erro de config com o caminho da chave (``secao.chave``)."""

    def __init__(self, caminho: str, motivo: str) -> None:
        self.caminho = caminho
        self.motivo = motivo
        super().__init__(f"{caminho}: {motivo}")


# --------------------------------------------------------------------------- seções


@dataclass(frozen=True)
class Geral:
    url_base: str
    fuso: str = "America/Sao_Paulo"


@dataclass(frozen=True)
class Rede:
    batimento_s: int = 10
    offline_apos_s: int = 30
    longpoll_s: int = 25


@dataclass(frozen=True)
class Fila:
    rapida_concorrencia: int = 8
    agendada_concorrencia: int = 2
    lenta_concorrencia: int = 1


@dataclass(frozen=True)
class Budget:
    teto_nuvem_usd: float = 2.0
    teto_geral_usd: float = 5.0
    teto_lote_usd: float = 1.0  # sub-teto "lote" (D4, plataforma spec §11)


@dataclass(frozen=True)
class Nuvem:
    ligado: bool = True
    stt_modelo: str = "gpt-transcribe"
    tts_voz: str = "marin"
    kokoro_reserva: bool = True
    contexto_turnos: int = 20


@dataclass(frozen=True)
class Noticias:
    ligado: bool = True
    dim: int = 768  # = NEWS_DIM do PC (magi/memory/migrate.py)
    # demais chaves = as de [news] do config.toml do PC; passam adiante sem interpretação aqui
    fontes: tuple[str, ...] | None = None
    timeout_s: float | None = None
    embedder: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class Backup:
    ligado: bool = True
    restore_teste: bool = True
    alerta_sem_snapshot_h: int = 36


@dataclass(frozen=True)
class Push:
    max_hora: int = 10
    noticias_dia: int = 3
    silencio_padrao: str = "23:00-07:30"
    ntfy_hosts: tuple[str, ...] = ()  # hosts aceitos no endpoint ``unifiedpush`` (spec §9.6)


@dataclass(frozen=True)
class Mcp:
    escopos: tuple[str, ...] = ESCOPOS_MCP_PADRAO
    memoria_ler: bool = False


@dataclass(frozen=True)
class Voz:
    modelo: str = "kokoro-v1.0.int8.onnx"
    voz: str = "pf_dora"
    descarregar_apos_s: int = 600


@dataclass(frozen=True)
class Embeddings:
    ligado: bool = False


@dataclass(frozen=True)
class App:
    """``[app]`` (condessa-celular M1.1): onde ficam ``versao.json`` e ``condessa-<vc>.apk``."""

    dir: str = "/dados/app"


# ----- ayanami-plataforma (spec §2; nascem na P0.5, as demais tarefas só leem)


@dataclass(frozen=True)
class Plataforma:
    janela: str = "00:00-07:00"  # D3, hora local (BRT)
    cpus_dia: int = 3
    cpus_noite: int = 6
    ceder_apos_s: float = 2.0
    ceder_max_s: int = 900
    ping_ligado: bool = False  # D12 (vinha do antigo [ops]); só documenta o estado


@dataclass(frozen=True)
class Web:
    searxng_url: str = "http://searxng:8080"
    motores: tuple[str, ...] = ("brave", "duckduckgo", "bing", "mojeek", "wikipedia")


@dataclass(frozen=True)
class Rss:
    ligado: bool = False  # até o Miniflux subir
    miniflux_url: str = "http://miniflux:8080"


@dataclass(frozen=True)
class LlmLocal:
    ligado: bool = False  # D2, até o F.6
    url: str = "http://llm-local:8080/v1"
    modelo: str = "qwen3-4b-q4_k_m"
    timeout_s: int = 600
    tarefas_aprovadas: tuple[str, ...] = ()  # R4.4: só depois do A/B


@dataclass(frozen=True)
class Noite:
    bom_dia: str = "05:30"
    diario: bool = True
    aula: bool = True
    opt_in_api: tuple[str, ...] = ()


@dataclass(frozen=True)
class Email:
    ligado: bool = False  # D7b
    servidor: str = "imap.exemplo.invalid"
    pastas: tuple[str, ...] = ("INBOX",)


# ideias-assistente (spec §1, DSI11): tudo que depende de chave, URL ou hardware nasce desligado.


@dataclass(frozen=True)
class Porteiro:
    ligado: bool = True  # D11: único ligado de fábrica
    cota_dia: int = 6
    intervalo_min: int = 20
    teclado_rajada_por_s: int = 4
    ocioso_brecha_s: int = 90
    retencao_log_dias: int = 30


@dataclass(frozen=True)
class Casa:
    """D1/D2: os valores reais vêm do Pedro (IF.1, IF.2); ``host_sonda=""`` = sonda desligada."""

    cep: str = "00000-000"
    uf: str = ""
    municipio: str = ""
    lat: float = 0.0
    lon: float = 0.0
    host_sonda: str = ""
    histerese_s: int = 180

    def __post_init__(self) -> None:  # D1: nunca guarda mais que 3 casas
        object.__setattr__(self, "lat", round(self.lat, 3))
        object.__setattr__(self, "lon", round(self.lon, 3))


@dataclass(frozen=True)
class Clima:
    ligado: bool = False
    chuva_pct: int = 60
    calor_c: int = 33
    frio_c: int = 12
    vento_kmh: int = 40


@dataclass(frozen=True)
class Agenda:
    ligado: bool = False
    aviso_min: int = 60


@dataclass(frozen=True)
class Desejos:
    ligado: bool = False
    intervalo_h: int = 6
    lojas_no_pc: tuple[str, ...] = ()


@dataclass(frozen=True)
class Steam:
    ligado: bool = False
    steamid: str = "0"


@dataclass(frozen=True)
class Tmdb:
    ligado: bool = False
    servicos: tuple[int, ...] = ()  # ids de provedor BR


@dataclass(frozen=True)
class Anilist:
    ligado: bool = False


@dataclass(frozen=True)
class Lastfm:
    ligado: bool = False
    usuario: str = ""


@dataclass(frozen=True)
class Notas:
    teto_originais_gb: int = 5
    aviso_pct: int = 80
    dir_originais: str = "/dados/notas"


@dataclass(frozen=True)
class Revisao:
    ligado: bool = False
    por_dia: int = 5


@dataclass(frozen=True)
class Gastos:
    ligado: bool = False
    retencao_meses: int = 24


@dataclass(frozen=True)
class Rastreio:
    ligado: bool = False
    intervalo_h: int = 3
    parado_dias: int = 4


@dataclass(frozen=True)
class VozHumor:
    ligado: bool = False
    humor: Mapping[str, Any] = field(default_factory=dict)  # humor → {mistura, speed, volume} (IF.10)


@dataclass(frozen=True)
class Tuya:
    ligado: bool = False
    dispositivos: tuple[Mapping[str, Any], ...] = ()  # {id, nome, ip}; local_key só no .env


@dataclass(frozen=True)
class AyanamiConfig:
    geral: Geral
    rede: Rede = field(default_factory=Rede)
    fila: Fila = field(default_factory=Fila)
    budget: Budget = field(default_factory=Budget)
    nuvem: Nuvem = field(default_factory=Nuvem)
    noticias: Noticias = field(default_factory=Noticias)
    backup: Backup = field(default_factory=Backup)
    push: Push = field(default_factory=Push)
    mcp: Mcp = field(default_factory=Mcp)
    voz: Voz = field(default_factory=Voz)
    embeddings: Embeddings = field(default_factory=Embeddings)
    app: App = field(default_factory=App)
    plataforma: Plataforma = field(default_factory=Plataforma)
    web: Web = field(default_factory=Web)
    rss: Rss = field(default_factory=Rss)
    llm_local: LlmLocal = field(default_factory=LlmLocal)
    noite: Noite = field(default_factory=Noite)
    email: Email = field(default_factory=Email)
    porteiro: Porteiro = field(default_factory=Porteiro)
    casa: Casa = field(default_factory=Casa)
    clima: Clima = field(default_factory=Clima)
    agenda: Agenda = field(default_factory=Agenda)
    desejos: Desejos = field(default_factory=Desejos)
    steam: Steam = field(default_factory=Steam)
    tmdb: Tmdb = field(default_factory=Tmdb)
    anilist: Anilist = field(default_factory=Anilist)
    lastfm: Lastfm = field(default_factory=Lastfm)
    notas: Notas = field(default_factory=Notas)
    revisao: Revisao = field(default_factory=Revisao)
    gastos: Gastos = field(default_factory=Gastos)
    rastreio: Rastreio = field(default_factory=Rastreio)
    voz_humor: VozHumor = field(default_factory=VozHumor)
    tuya: Tuya = field(default_factory=Tuya)


# --------------------------------------------------------------------------- validação

_OBRIGATORIA = object()
_HORARIO_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d$")


def _faixa(minimo: float | None = None, maximo: float | None = None) -> Callable[[Any], str | None]:
    def checar(v: Any) -> str | None:
        if minimo is not None and v < minimo:
            return f"fora da faixa ({v} < {minimo})"
        if maximo is not None and v > maximo:
            return f"fora da faixa ({v} > {maximo})"
        return None

    return checar


def _https(v: str) -> str | None:
    return None if v.startswith("https://") and len(v) > len("https://") else "precisa começar com https://"


def _fuso(v: str) -> str | None:
    try:
        ZoneInfo(v)
    except (ZoneInfoNotFoundError, ValueError):
        return f"fuso desconhecido: {v!r}"
    return None


def _nao_vazio(v: str) -> str | None:
    return None if v.strip() else "não pode ser vazio"


def _absoluto(v: str) -> str | None:
    return None if v.startswith("/") else "esperado caminho absoluto"


def _horario(v: str) -> str | None:
    return None if _HORARIO_RE.match(v) else "formato HH:MM-HH:MM"


_HOST_PORTA = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]{1,5})?$")


def _hosts(v: tuple[str, ...]) -> str | None:
    ruins = [h for h in v if not _HOST_PORTA.match(h)]
    if ruins:
        return f"cada item é host[:porta], sem esquema nem caminho: {ruins}"
    return None


def _escopos(v: tuple[str, ...]) -> str | None:
    fora = [e for e in v if e not in ESCOPOS_MCP]
    if fora:
        return f"escopo fora da lista {sorted(ESCOPOS_MCP)}: {fora}"
    if len(set(v)) != len(v):
        return "escopo repetido"
    return None


_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _hhmm(v: str) -> str | None:
    return None if _HHMM_RE.match(v) else "esperado HH:MM"


def _url_http(v: str) -> str | None:
    return None if re.match(r"^https?://[^\s/]+", v) else "precisa começar com http:// ou https://"


def _strs_nao_vazias(v: tuple[str, ...]) -> str | None:
    return "item vazio" if any(not x.strip() for x in v) else None


_CEP_RE = re.compile(r"^\d{5}-\d{3}$")
_UF_RE = re.compile(r"^[A-Z]{2}$")
_STEAMID_RE = re.compile(r"^\d{1,20}$")


def _cep(v: str) -> str | None:
    return None if _CEP_RE.match(v) else "esperado 00000-000"


def _uf(v: str) -> str | None:
    return None if not v or _UF_RE.match(v) else "esperadas 2 letras maiúsculas"


def _host_sonda(v: str) -> str | None:
    return None if v in ("", "tv", "pc") else "esperado tv, pc ou vazio (desligada)"


def _steamid(v: str) -> str | None:
    return None if _STEAMID_RE.match(v) else "esperado só dígitos"


def _ints_positivos(v: tuple[int, ...]) -> str | None:
    return "esperados inteiros > 0" if any(x <= 0 for x in v) else None


def _humores(v: Mapping[str, Any]) -> str | None:
    for humor, valores in v.items():
        if not isinstance(valores, dict) or set(valores) != {"mistura", "speed", "volume"}:
            return f"{humor}: esperado {{mistura, speed, volume}}"
    return None


def _dispositivos_tuya(v: tuple[Mapping[str, Any], ...]) -> str | None:
    return "cada dispositivo precisa de id, nome e ip" if any(
        set(d) != {"id", "nome", "ip"} for d in v) else None


# tipo: bool | int | float | str | "strs" (lista de str → tupla) | "ints" (lista de int → tupla)
#       | "tabela" (dict) | "tabelas" (lista de dict)
_Campo = tuple[Any, Any, Callable[[Any], str | None] | None]

_ESQUEMA: dict[str, tuple[type, dict[str, _Campo]]] = {
    "geral": (Geral, {"url_base": (str, _OBRIGATORIA, _https), "fuso": (str, "America/Sao_Paulo", _fuso)}),
    "rede": (
        Rede,
        {
            "batimento_s": (int, 10, _faixa(5, 30)),
            "offline_apos_s": (int, 30, _faixa(1)),
            "longpoll_s": (int, 25, _faixa(10, 55)),
        },
    ),
    "fila": (
        Fila,
        {
            "rapida_concorrencia": (int, 8, _faixa(1, 16)),
            "agendada_concorrencia": (int, 2, _faixa(1, 4)),
            "lenta_concorrencia": (int, 1, _faixa(1, 2)),
        },
    ),
    "budget": (
        Budget,
        {
            "teto_nuvem_usd": (float, 2.0, _faixa(0)),
            "teto_geral_usd": (float, 5.0, _faixa(0)),
            "teto_lote_usd": (float, 1.0, _faixa(0)),
        },
    ),
    "nuvem": (
        Nuvem,
        {
            "ligado": (bool, True, None),
            "stt_modelo": (str, "gpt-transcribe", _nao_vazio),
            "tts_voz": (str, "marin", _nao_vazio),
            "kokoro_reserva": (bool, True, None),
            "contexto_turnos": (int, 20, _faixa(0, 50)),
        },
    ),
    "noticias": (
        Noticias,
        {
            "ligado": (bool, True, None),
            "dim": (int, 768, _faixa(1, 2000)),
            "fontes": ("strs", None, None),
            "timeout_s": (float, None, _faixa(0.1)),
            "embedder": ("tabela", None, None),
        },
    ),
    "backup": (
        Backup,
        {
            "ligado": (bool, True, None),
            "restore_teste": (bool, True, None),
            "alerta_sem_snapshot_h": (int, 36, _faixa(1)),
        },
    ),
    "push": (
        Push,
        {
            "max_hora": (int, 10, _faixa(1, 60)),
            "noticias_dia": (int, 3, _faixa(0, 10)),
            "silencio_padrao": (str, "23:00-07:30", _horario),
            "ntfy_hosts": ("strs", (), _hosts),
        },
    ),
    "mcp": (Mcp, {"escopos": ("strs", ESCOPOS_MCP_PADRAO, _escopos), "memoria_ler": (bool, False, None)}),
    "voz": (
        Voz,
        {
            "modelo": (str, "kokoro-v1.0.int8.onnx", _nao_vazio),
            "voz": (str, "pf_dora", _nao_vazio),
            "descarregar_apos_s": (int, 600, _faixa(0)),
        },
    ),
    "embeddings": (Embeddings, {"ligado": (bool, False, None)}),
    "app": (App, {"dir": (str, "/dados/app", _absoluto)}),
    # ----- ayanami-plataforma (spec §2)
    "plataforma": (
        Plataforma,
        {
            "janela": (str, "00:00-07:00", _horario),
            "cpus_dia": (int, 3, _faixa(1, 8)),
            "cpus_noite": (int, 6, _faixa(1, 8)),
            "ceder_apos_s": (float, 2.0, _faixa(0)),
            "ceder_max_s": (int, 900, _faixa(0, 7200)),
            "ping_ligado": (bool, False, None),
        },
    ),
    "web": (
        Web,
        {
            "searxng_url": (str, "http://searxng:8080", _url_http),
            "motores": ("strs", ("brave", "duckduckgo", "bing", "mojeek", "wikipedia"), _strs_nao_vazias),
        },
    ),
    "rss": (Rss, {"ligado": (bool, False, None), "miniflux_url": (str, "http://miniflux:8080", _url_http)}),
    "llm_local": (
        LlmLocal,
        {
            "ligado": (bool, False, None),
            "url": (str, "http://llm-local:8080/v1", _url_http),
            "modelo": (str, "qwen3-4b-q4_k_m", _nao_vazio),
            "timeout_s": (int, 600, _faixa(1, 7200)),
            "tarefas_aprovadas": ("strs", (), _strs_nao_vazias),
        },
    ),
    "noite": (
        Noite,
        {
            "bom_dia": (str, "05:30", _hhmm),
            "diario": (bool, True, None),
            "aula": (bool, True, None),
            "opt_in_api": ("strs", (), _strs_nao_vazias),
        },
    ),
    "email": (
        Email,
        {
            "ligado": (bool, False, None),
            "servidor": (str, "imap.exemplo.invalid", _nao_vazio),
            "pastas": ("strs", ("INBOX",), _strs_nao_vazias),
        },
    ),
    # ideias-assistente (spec §1)
    "porteiro": (
        Porteiro,
        {
            "ligado": (bool, True, None),
            "cota_dia": (int, 6, _faixa(0)),
            "intervalo_min": (int, 20, _faixa(0)),
            "teclado_rajada_por_s": (int, 4, _faixa(1)),
            "ocioso_brecha_s": (int, 90, _faixa(0)),
            "retencao_log_dias": (int, 30, _faixa(1)),
        },
    ),
    "casa": (
        Casa,
        {
            "cep": (str, "00000-000", _cep),
            "uf": (str, "", _uf),
            "municipio": (str, "", None),
            "lat": (float, 0.0, _faixa(-90, 90)),
            "lon": (float, 0.0, _faixa(-180, 180)),
            "host_sonda": (str, "", _host_sonda),
            "histerese_s": (int, 180, _faixa(0)),
        },
    ),
    "clima": (
        Clima,
        {
            "ligado": (bool, False, None),
            "chuva_pct": (int, 60, _faixa(0, 100)),
            "calor_c": (int, 33, None),
            "frio_c": (int, 12, None),
            "vento_kmh": (int, 40, _faixa(0)),
        },
    ),
    "agenda": (Agenda, {"ligado": (bool, False, None), "aviso_min": (int, 60, _faixa(0))}),
    "desejos": (
        Desejos,
        {
            "ligado": (bool, False, None),
            "intervalo_h": (int, 6, _faixa(1)),
            "lojas_no_pc": ("strs", (), _strs_nao_vazias),
        },
    ),
    "steam": (Steam, {"ligado": (bool, False, None), "steamid": (str, "0", _steamid)}),
    "tmdb": (Tmdb, {"ligado": (bool, False, None), "servicos": ("ints", (), _ints_positivos)}),
    "anilist": (Anilist, {"ligado": (bool, False, None)}),
    "lastfm": (Lastfm, {"ligado": (bool, False, None), "usuario": (str, "", None)}),
    "notas": (
        Notas,
        {
            "teto_originais_gb": (int, 5, _faixa(1)),
            "aviso_pct": (int, 80, _faixa(1, 100)),
            "dir_originais": (str, "/dados/notas", _absoluto),
        },
    ),
    "revisao": (Revisao, {"ligado": (bool, False, None), "por_dia": (int, 5, _faixa(1))}),
    "gastos": (Gastos, {"ligado": (bool, False, None), "retencao_meses": (int, 24, _faixa(1))}),
    "rastreio": (
        Rastreio,
        {
            "ligado": (bool, False, None),
            "intervalo_h": (int, 3, _faixa(1)),
            "parado_dias": (int, 4, _faixa(1)),
        },
    ),
    "voz_humor": (VozHumor, {"ligado": (bool, False, None), "humor": ("tabela", {}, _humores)}),
    "tuya": (Tuya, {"ligado": (bool, False, None), "dispositivos": ("tabelas", (), _dispositivos_tuya)}),
}


# Seções que a P0.7 (poda ao aprovado) tirou: um ``ayanami.toml`` antigo com elas ainda sobe (aviso e
# ignora) por uma versão; depois viram "seção desconhecida" como as outras.
SECOES_PODADAS = frozenset({  # histórico P0.7
    "ci", "sessoes", "codigo", "node1", "sandbox", "ops", "audiolivro", "gateway",  # histórico P0.7
})  # histórico P0.7


def _converter(caminho: str, tipo: Any, v: Any) -> Any:
    if tipo is bool:
        if isinstance(v, bool):
            return v
        raise ConfigError(caminho, f"esperado bool, veio {type(v).__name__}")
    if tipo is int:
        if isinstance(v, int) and not isinstance(v, bool):
            return v
        raise ConfigError(caminho, f"esperado inteiro, veio {type(v).__name__}")
    if tipo is float:
        if isinstance(v, int | float) and not isinstance(v, bool):
            return float(v)
        raise ConfigError(caminho, f"esperado número, veio {type(v).__name__}")
    if tipo is str:
        if isinstance(v, str):
            return v
        raise ConfigError(caminho, f"esperado texto, veio {type(v).__name__}")
    if tipo == "strs":
        if isinstance(v, list) and all(isinstance(x, str) for x in v):
            return tuple(v)
        raise ConfigError(caminho, "esperada lista de textos")
    if tipo == "ints":
        if isinstance(v, list) and all(isinstance(x, int) and not isinstance(x, bool) for x in v):
            return tuple(v)
        raise ConfigError(caminho, "esperada lista de inteiros")
    if tipo == "tabela":
        if isinstance(v, dict):
            return dict(v)
        raise ConfigError(caminho, "esperada tabela")
    if tipo == "tabelas":
        if isinstance(v, list) and all(isinstance(x, dict) for x in v):
            return tuple(dict(x) for x in v)
        raise ConfigError(caminho, "esperada lista de tabelas")
    raise AssertionError(tipo)  # pragma: no cover


def _secao(nome: str, dados: Any) -> Any:
    classe, campos = _ESQUEMA[nome]
    if not isinstance(dados, dict):
        raise ConfigError(nome, "esperada tabela")
    for chave in dados:
        if chave not in campos:
            raise ConfigError(f"{nome}.{chave}", "chave desconhecida")
    valores: dict[str, Any] = {}
    for chave, (tipo, padrao, checar) in campos.items():
        caminho = f"{nome}.{chave}"
        if chave not in dados:
            if padrao is _OBRIGATORIA:
                raise ConfigError(caminho, "obrigatória")
            valores[chave] = padrao
            continue
        v = _converter(caminho, tipo, dados[chave])
        if checar is not None and (erro := checar(v)):
            raise ConfigError(caminho, erro)
        valores[chave] = v
    return classe(**valores)


def de_dict(dados: Mapping[str, Any]) -> AyanamiConfig:
    """Valida um dicionário já carregado (mesmas regras de :func:`ler`)."""
    podadas = [n for n in dados if n in SECOES_PODADAS]
    if podadas:
        log.warning("config: seções podadas ignoradas (tire do ayanami.toml): %s", ", ".join(podadas))
        dados = {n: v for n, v in dados.items() if n not in SECOES_PODADAS}
    for nome in dados:
        if nome not in _ESQUEMA:
            raise ConfigError(nome, "seção desconhecida")
    if "geral" not in dados:
        raise ConfigError("geral.url_base", "obrigatória")
    secoes = {nome: _secao(nome, dados[nome]) for nome in _ESQUEMA if nome in dados}
    cfg = AyanamiConfig(**secoes)
    # regras entre chaves
    if cfg.rede.offline_apos_s < 3 * cfg.rede.batimento_s:
        raise ConfigError(
            "rede.offline_apos_s",
            f"precisa ser ≥ 3 × rede.batimento_s ({3 * cfg.rede.batimento_s})",
        )
    if cfg.budget.teto_nuvem_usd > cfg.budget.teto_geral_usd:
        raise ConfigError("budget.teto_nuvem_usd", "maior que budget.teto_geral_usd")
    if cfg.budget.teto_lote_usd > cfg.budget.teto_geral_usd:
        raise ConfigError("budget.teto_lote_usd", "maior que budget.teto_geral_usd")
    return cfg


def ler(caminho: str | os.PathLike[str] = CAMINHO_PADRAO) -> AyanamiConfig:
    """Lê e valida o ``ayanami.toml``. Qualquer problema → :class:`ConfigError` (a API não sobe)."""
    p = Path(caminho)
    try:
        with p.open("rb") as f:
            dados = tomllib.load(f)
    except FileNotFoundError as e:
        raise ConfigError(str(p), "arquivo não encontrado") from e
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(str(p), f"TOML inválido: {e}") from e
    return de_dict(dados)


# --------------------------------------------------------------------------- segredos (.env)

SEGREDOS_SEMPRE = ("POSTGRES_PASSWORD", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
SEGREDOS_PUSH = ("VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUB")
SEGREDOS_NUVEM_LLM = ("OPENAI_API_KEY",)
SEGREDOS_BACKUP = ("B2_ACCOUNT_ID", "B2_ACCOUNT_KEY", "B2_BUCKET", "RESTIC_PASSWORD")
# ayanami-plataforma (spec §2): opcionais por frente; faltou → a frente fica desligada com aviso (Y4.2),
# nunca entram em ``faltando`` nem derrubam o boot.
SEGREDOS_FRENTES: Mapping[str, tuple[str, ...]] = {
    "email": ("IMAP_USUARIO", "IMAP_SENHA"),
    "rss": ("MINIFLUX_TOKEN",),
}
SEGREDOS_SO_COMPOSE = ("MINIFLUX_DB_SENHA", "SEARXNG_SECRET", "BESZEL_AGENTE_CHAVE", "HC_PING_URL")
SEGREDOS_PLATAFORMA = (
    tuple(dict.fromkeys(n for ns in SEGREDOS_FRENTES.values() for n in ns)) + SEGREDOS_SO_COMPOSE
)
# ideias-assistente (spec §1, DSI11): frente sem o segredo fica desligada e a tarefa dona pula com log.
SEGREDOS_IDEIAS: Mapping[str, tuple[str, ...]] = {
    "agenda": ("ICAL_URL", "ICAL_ANIVERSARIOS_URL"),
    "steam": ("ITAD_CHAVE",),
    "tmdb": ("TMDB_CHAVE",),
    "anilist": ("ANILIST_TOKEN",),
    "lastfm": ("LASTFM_CHAVE",),
    "notas": ("NOTAS_CHAVE_CIFRA",),
    "tuya": ("TUYA_CHAVES",),
}
NOMES_SEGREDOS = (
    SEGREDOS_SEMPRE + SEGREDOS_NUVEM_LLM + SEGREDOS_PUSH + SEGREDOS_BACKUP + SEGREDOS_PLATAFORMA
    + tuple(n for ns in SEGREDOS_IDEIAS.values() for n in ns)
)


def segredos_obrigatorios(cfg: AyanamiConfig) -> tuple[str, ...]:
    """Nomes obrigatórios para as fases ligadas em ``cfg`` (spec §9.1)."""
    nomes = list(SEGREDOS_SEMPRE) + list(SEGREDOS_PUSH)
    if cfg.nuvem.ligado and cfg.budget.teto_nuvem_usd > 0:
        nomes += SEGREDOS_NUVEM_LLM
    if cfg.backup.ligado:
        nomes += SEGREDOS_BACKUP
    return tuple(nomes)


@dataclass(frozen=True)
class Segredos:
    """Segredos lidos por nome. ``repr``/``str`` mostram só nomes, nunca valores."""

    _valores: Mapping[str, str] = field(repr=False)
    faltando: tuple[str, ...] = ()
    desligadas: tuple[str, ...] = ()  # frentes da plataforma sem segredo (:data:`SEGREDOS_FRENTES`)

    def frente_ligada(self, frente: str) -> bool:
        """``False`` se a frente (``email``, ``rss``) ficou sem o segredo dela."""
        return frente not in self.desligadas

    def get(self, nome: str) -> str | None:
        return self._valores.get(nome)

    def __getitem__(self, nome: str) -> str:
        return self._valores[nome]

    def __contains__(self, nome: object) -> bool:
        return nome in self._valores

    @property
    def presentes(self) -> tuple[str, ...]:
        return tuple(sorted(self._valores))

    def __repr__(self) -> str:
        return (f"Segredos(presentes={list(self.presentes)}, faltando={list(self.faltando)}, "
                f"desligadas={list(self.desligadas)})")

    __str__ = __repr__


def _ler_env(caminho: Path) -> dict[str, str]:
    """Formato ``NOME=valor`` (``#`` comenta; aspas simples/duplas em volta são tiradas)."""
    saida: dict[str, str] = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        nome, _, valor = linha.partition("=")
        nome = nome.removeprefix("export ").strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "'\"":
            valor = valor[1:-1]
        saida[nome] = valor
    return saida


def ler_segredos(
    cfg: AyanamiConfig,
    arquivo: str | os.PathLike[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> Segredos:
    """Lê só os nomes de :data:`NOMES_SEGREDOS`: do ``env`` (padrão ``os.environ``; no contêiner o
    Compose passa o ``.env`` por ``env_file``) e, por cima, do ``arquivo`` se dado. Valor vazio
    conta como faltando."""
    fonte: dict[str, str] = dict(os.environ if env is None else env)
    if arquivo is not None:
        fonte.update(_ler_env(Path(arquivo)))
    valores = {n: fonte[n] for n in NOMES_SEGREDOS if fonte.get(n)}
    faltando = tuple(n for n in segredos_obrigatorios(cfg) if n not in valores)
    desligadas: list[str] = []
    for frente, ns in SEGREDOS_FRENTES.items():
        sem = [n for n in ns if n not in valores]
        if sem:
            desligadas.append(frente)
            log.warning("frente %s desligada: falta %s", frente, ", ".join(sem))  # só nomes
    return Segredos(valores, faltando, tuple(desligadas))


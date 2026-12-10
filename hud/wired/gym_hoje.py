"""A ACADEMIA na RÁDIO AYANAMI: o ``GET /ayanami/hoje`` do assist-gym (design §5.10 do gym), lido numa
thread a cada ``INTERVALO_S``.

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

import json
import logging
import os
import threading
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

log = logging.getLogger(__name__)

URL_PADRAO = "https://api-gym.dekasis.com.br"
APP_PADRAO = "https://gym.dekasis.com.br"
TIMEOUT_S = 5.0
INTERVALO_S = 5 * 60.0
VALIDADE_S = 3 * 3600.0  # sem rede há mais que isso: a estação sai do ar
OLHAR_S = 30.0  # a thread acorda para ver se já é hora (o tempo do PC suspenso não conta)
LIMITE_CORPO = 64 * 1024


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


def _url_ok(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" or (u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1"))


def ler_config(caminho: Path) -> Config | None:
    """``[gym]`` do config.toml; ``None`` sem token (ou com o config ilegível ou uma URL sem https)."""
    try:
        bruto = tomllib.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        log.warning("config.toml ilegível (%s): academia fora do ar", type(e).__name__)
        return None
    gym = bruto.get("gym")
    if not isinstance(gym, dict):
        return None
    token = gym.get("token")
    if not isinstance(token, str) or not token.startswith("agd_") or any(c.isspace() for c in token):
        if token is not None:
            log.warning("[gym] token em formato estranho: academia fora do ar")
        return None
    url = str(gym.get("url") or URL_PADRAO).rstrip("/")
    app = str(gym.get("app") or APP_PADRAO).rstrip("/")
    if not _url_ok(url) or not _url_ok(app):
        log.warning("[gym] url/app sem https: academia fora do ar")
        return None
    return Config(token, url, app)


def _inteiro(v, nome: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(nome)
    return v


def _texto(v, nome: str, limite: int = 80) -> str:
    if not isinstance(v, str):
        raise ValueError(nome)
    return " ".join(v.split())[:limite]


def interpretar(corpo: bytes) -> Hoje:
    """O JSON do ``/ayanami/hoje`` → ``Hoje``. Campo faltando ou de tipo errado: ``ValueError``."""
    d = json.loads(corpo)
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
    )


class _SemDesvio(urllib.request.HTTPRedirectHandler):
    """Redirecionamento não é seguido: o token não vai para outro endereço."""

    def redirect_request(self, *_a, **_k):
        return None


def buscar(cfg: Config) -> Hoje:
    req = urllib.request.Request(
        cfg.url + "/ayanami/hoje",
        headers={"Authorization": f"Bearer {cfg.token}", "Accept": "application/json",
                 "User-Agent": "magi-hud"},
    )
    with urllib.request.build_opener(_SemDesvio).open(req, timeout=TIMEOUT_S) as r:
        return interpretar(r.read(LIMITE_CORPO))


class Gym:
    """``fonte`` e ``relogio`` são injetáveis (testes)."""

    def __init__(self, cfg: Config, fonte: Callable[[Config], Hoje] | None = None,
                 relogio: Callable[[], float] = time.monotonic) -> None:
        self.cfg = cfg
        self._fonte = fonte or buscar
        self._relogio = relogio
        self._ultimo: tuple[Hoje, float] | None = None
        self._falhou = False
        self._thread: threading.Thread | None = None
        self._parar = threading.Event()

    def hoje(self) -> Hoje | None:
        """A última leitura boa, até ``VALIDADE_S``. Barato: pode ser chamado a cada quadro."""
        u = self._ultimo
        if u is None or self._relogio() - u[1] >= VALIDADE_S:
            return None
        return u[0]

    def consultar(self) -> bool:
        try:
            h = self._fonte(self.cfg)
        except Exception as e:  # noqa: BLE001 - sem rede, token apagado, resposta estranha: nada derruba o HUD
            if not self._falhou:  # só o tipo (e o código): a mensagem pode trazer a URL
                cod = f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""
                log.info("academia: leitura falhou (%s%s)", type(e).__name__, cod)
            self._falhou = True
            return False
        self._ultimo = (h, self._relogio())
        self._falhou = False
        return True

    def iniciar(self) -> None:
        if self._thread is not None or self._parar.is_set():
            return
        self._thread = threading.Thread(target=self._rodar, name="radio-academia", daemon=True)
        self._thread.start()

    def fechar(self) -> None:
        self._parar.set()

    def _rodar(self) -> None:
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19)
        except OSError:
            pass
        while not self._parar.is_set():
            proxima = self._relogio() + INTERVALO_S
            self.consultar()
            while (falta := proxima - self._relogio()) > 0:
                if self._parar.wait(min(OLHAR_S, falta)):
                    return


def criar(caminho: Path) -> Gym | None:
    cfg = ler_config(caminho)
    return None if cfg is None else Gym(cfg)

"""O leitor de um ``/ayanami/hoje`` para a RÁDIO AYANAMI: o que a ACADEMIA (``gym_hoje``) e os ESTUDOS
(``learn_hoje``) têm de igual. Sem Qt.

- A seção do config.toml: o token com o prefixo certo e as URLs com https (http só na própria máquina).
- O pedido: ``Bearer``, sem seguir redirecionamento, com prazo e teto de tamanho.
- ``Leitor``: a thread a cada ``INTERVALO_S``, a última leitura boa e a hora dela. Falha não derruba nada, e
  o token nunca vai para log: das falhas só sai o tipo do erro (e o código HTTP).
"""

from __future__ import annotations

import datetime as dt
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
from typing import Any, NamedTuple

log = logging.getLogger(__name__)

TIMEOUT_S = 5.0
INTERVALO_S = 5 * 60.0
VALIDADE_S = 3 * 3600.0  # ``Leitor.hoje``: sem rede há mais que isso, nada
OLHAR_S = 30.0  # a thread acorda para ver se já é hora (o tempo do PC suspenso não conta)
LIMITE_CORPO = 64 * 1024


class Leitura(NamedTuple):
    """A última leitura boa, com a hora dela. ``sinal`` False: a tentativa mais nova falhou."""

    hoje: Any
    lida_em: dt.datetime
    sinal: bool


# ------------------------------------------------------------------ o config


def _url_ok(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return u.scheme == "https" or (u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1"))


def ler_secao(caminho: Path, secao: str, prefixo: str, url: str, app: str,
              estacao: str) -> tuple[str, str, str] | None:
    """(token, url, app) da ``[secao]`` do config.toml; ``None`` sem token (ou com o config ilegível ou uma
    URL sem https). ``url`` e ``app``: os padrões; ``estacao``: o nome dela no log."""
    try:
        bruto = tomllib.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        log.warning("config.toml ilegível (%s): %s fora do ar", type(e).__name__, estacao)
        return None
    sec = bruto.get(secao)
    if not isinstance(sec, dict):
        return None
    token = sec.get("token")
    if not isinstance(token, str) or not token.startswith(prefixo) or any(c.isspace() for c in token):
        if token is not None:
            log.warning("[%s] token em formato estranho: %s fora do ar", secao, estacao)
        return None
    url = str(sec.get("url") or url).rstrip("/")
    app = str(sec.get("app") or app).rstrip("/")
    if not _url_ok(url) or not _url_ok(app):
        log.warning("[%s] url/app sem https: %s fora do ar", secao, estacao)
        return None
    return token, url, app


# ------------------------------------------------------------------ a resposta (dado externo)


def inteiro(v, nome: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError(nome)
    return v


def texto(v, nome: str, limite: int = 80) -> str:
    if not isinstance(v, str):
        raise ValueError(nome)
    return " ".join(v.split())[:limite]


def opcional(v, nome: str) -> int | None:
    return None if v is None else inteiro(v, nome)


# ------------------------------------------------------------------ o pedido


class _SemDesvio(urllib.request.HTTPRedirectHandler):
    """Redirecionamento não é seguido: o token não vai para outro endereço."""

    def redirect_request(self, *_a, **_k):
        return None


def ler(cfg, rota: str) -> bytes:
    """O corpo de ``cfg.url`` + ``rota``, com o ``cfg.token``."""
    req = urllib.request.Request(
        cfg.url + rota,
        headers={"Authorization": f"Bearer {cfg.token}", "Accept": "application/json",
                 "User-Agent": "magi-hud"},
    )
    with urllib.request.build_opener(_SemDesvio).open(req, timeout=TIMEOUT_S) as r:
        return r.read(LIMITE_CORPO)


class Leitor:
    """``fonte``, ``relogio`` e ``parede`` são injetáveis (testes)."""

    estacao = ""  # o nome no log e na thread

    def __init__(self, cfg, fonte: Callable[[Any], Any], relogio: Callable[[], float] = time.monotonic,
                 parede: Callable[[], dt.datetime] = dt.datetime.now) -> None:
        self.cfg = cfg
        self._fonte = fonte
        self._relogio = relogio
        self._parede = parede
        self._ultimo: tuple[Any, float, dt.datetime] | None = None
        self.a_vista = True  # a tela põe False com o HUD escondido ou dormindo: a leitura espera
        self._falhou = False
        self._thread: threading.Thread | None = None
        self._parar = threading.Event()

    def hoje(self):
        """A última leitura boa, até ``VALIDADE_S``. Barato: pode ser chamado a cada quadro."""
        u = self._ultimo
        if u is None or self._relogio() - u[1] >= VALIDADE_S:
            return None
        return u[0]

    def ultima(self) -> Leitura | None:
        """A última leitura boa, de qualquer idade: sem rede, a rádio segue com ela e com a hora dela."""
        u = self._ultimo
        return None if u is None else Leitura(u[0], u[2], not self._falhou)

    def consultar(self) -> bool:
        try:
            h = self._fonte(self.cfg)
        except Exception as e:  # noqa: BLE001 - sem rede, token apagado, resposta estranha: nada derruba o HUD
            if not self._falhou:  # só o tipo (e o código): a mensagem pode trazer a URL
                self._avisar("leitura", e)
            self._falhou = True
            return False
        self._ultimo = (h, self._relogio(), self._parede())
        self._falhou = False
        return True

    def _avisar(self, oque: str, e: Exception) -> None:
        cod = f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""
        log.info("%s: %s falhou (%s%s)", self.estacao, oque, type(e).__name__, cod)

    def iniciar(self) -> None:
        if self._thread is not None or self._parar.is_set():
            return
        self._thread = threading.Thread(target=self._rodar, name=f"radio-{self.estacao}", daemon=True)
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
            # sem ninguém vendo o HUD, a leitura espera ele voltar
            while (falta := proxima - self._relogio()) > 0 or not self.a_vista:
                if self._parar.wait(min(OLHAR_S, falta) if falta > 0 else OLHAR_S):
                    return

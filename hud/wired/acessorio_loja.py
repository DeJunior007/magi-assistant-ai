"""Cache appid → gêneros/tags da Steam para os acessórios da Condessa (design §3.3, D1).

- Arquivo `$XDG_CACHE_HOME/magi/steam-generos.json` (padrão `~/.cache/magi/`), fora do repo. Guarda só
  appid, gêneros, tags e a data: nem nome, nem preço, nem descrição.
- Busca só com o appid: `appdetails` da loja (gêneros) + SteamSpy (tags), `urllib`, timeout 5 s, sem
  cookie, sem chave, User-Agent genérico. Nunca SteamID nem dado da conta.
- Uma busca por vez, numa thread daemon; a thread da interface só lê o que já chegou (fila), nunca
  espera rede nem disco. O appid entra no cache inteiro (as duas respostas) ou não entra.
- Validade 30 dias; falha vira `{"falhou": data}` e tenta de novo depois de 1 dia.
- Correções em `$XDG_CONFIG_HOME/magi/acessorios.toml` (opcional):
    desligar = ["730"]          # nunca acessório
    [appid]
    "413150" = "fazenda"        # forçar
    [nome]                      # jogo fora da Steam (avulso), pelo nome do MangoHud
    silverpalace = "jrpg"       # prefixo do nome compacto (minúsculas, só letras e dígitos)
- `MAGI_NO_STEAM_LOJA=1`: só cache e correções, sem rede.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import queue
import threading
import tomllib
import urllib.request
from pathlib import Path
from typing import Callable

from wired.acessorio_regra import ACESSORIOS, DESLIGAR, Info, compacto

log = logging.getLogger(__name__)

URL_LOJA = "https://store.steampowered.com/api/appdetails?appids={appid}&filters=genres&l=english"
URL_STEAMSPY = "https://steamspy.com/api.php?request=appdetails&appid={appid}"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64)"
TIMEOUT = 5.0
VALIDADE = dt.timedelta(days=30)
NOVA_TENTATIVA = dt.timedelta(days=1)
MAX_TAGS = 20   # as mais votadas no SteamSpy: as do rodapé não decidem o gênero


def caminho_cache() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return Path(base) / "magi" / "steam-generos.json"


def caminho_correcoes() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "magi" / "acessorios.toml"


def _appid_ok(appid) -> str | None:
    s = str(appid).strip()
    return s if s.isascii() and s.isdigit() and len(s) <= 10 else None


def _ler_toml(caminho: Path) -> dict:
    try:
        return tomllib.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, tomllib.TOMLDecodeError) as e:
        log.warning("acessorios: correções ilegíveis em %s: %s", caminho, e)
        return {}


def ler_correcoes(caminho: Path) -> dict[str, str]:
    """appid → id do acessório (ou DESLIGAR). Arquivo ausente ou inválido → {}."""
    dados = _ler_toml(caminho)
    out: dict[str, str] = {}
    for appid, id_ in (dados.get("appid") or {}).items():
        a = _appid_ok(appid)
        if a and isinstance(id_, str) and (id_ in ACESSORIOS or id_ == DESLIGAR):
            out[a] = id_
        else:
            log.warning("acessorios: correção ignorada %r = %r", appid, id_)
    for appid in dados.get("desligar") or []:
        if a := _appid_ok(appid):
            out[a] = DESLIGAR
    return out


def _json(urlopen, url: str):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


def buscar(appid: str, urlopen=urllib.request.urlopen) -> dict:
    """As duas respostas → `{"generos": [...], "tags": [...]}`. Levanta em qualquer falha."""
    loja = _json(urlopen, URL_LOJA.format(appid=appid))[appid]
    if not loja.get("success"):
        raise ValueError("appdetails sem sucesso")
    generos = [g["description"] for g in (loja.get("data") or {}).get("genres", []) if g.get("description")]
    spy = _json(urlopen, URL_STEAMSPY.format(appid=appid))
    tags = spy.get("tags") or {}
    if isinstance(tags, dict):   # {"Survival": 1234, …}; sem tags o SteamSpy manda []
        tags = [t for t, _ in sorted(tags.items(), key=lambda kv: -int(kv[1] or 0))]
    else:
        tags = []
    return {"generos": [str(g) for g in generos], "tags": [str(t) for t in tags[:MAX_TAGS]]}


def _data(s) -> dt.date | None:
    try:
        return dt.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def ler_correcoes_nome(caminho: Path) -> dict[str, str]:
    """A tabela ``[nome]``: prefixo compacto → id do acessório (ou DESLIGAR). Arquivo ausente ou inválido → {}."""
    out: dict[str, str] = {}
    for nome, id_ in (_ler_toml(caminho).get("nome") or {}).items():
        chave = compacto(str(nome))
        if chave and isinstance(id_, str) and (id_ in ACESSORIOS or id_ == DESLIGAR):
            out[chave] = id_
        else:
            log.warning("acessorios: correção por nome ignorada %r = %r", nome, id_)
    return out


class Loja:
    """`info(appid)` e `correcao(appid)` para o `acessorio_regra.Seletor`; nunca bloqueia."""

    def __init__(self, cache: Path | None = None, correcoes: Path | None = None,
                 urlopen: Callable = urllib.request.urlopen,
                 hoje: Callable[[], dt.date] = dt.date.today, rede: bool | None = None):
        self.cache_path = Path(cache) if cache else caminho_cache()
        self.urlopen = urlopen
        self.hoje = hoje
        self.rede = os.environ.get("MAGI_NO_STEAM_LOJA") != "1" if rede is None else rede
        arquivo = Path(correcoes) if correcoes else caminho_correcoes()
        self._correcoes = ler_correcoes(arquivo)
        # o mais longo primeiro: ``silverpalaceonline`` vence ``silverpalace``
        self._nomes = sorted(ler_correcoes_nome(arquivo).items(), key=lambda kv: -len(kv[0]))
        self._cache: dict[str, dict] = self._ler_cache()     # da thread da interface
        self._disco: dict[str, dict] = dict(self._cache)     # da thread de busca (o que vai ao arquivo)
        self._pedidos: queue.Queue[str] = queue.Queue()
        self._prontos: queue.Queue[tuple[str, dict]] = queue.Queue()
        self._pendentes: set[str] = set()
        self._thread: threading.Thread | None = None

    # ---- thread da interface ----

    def correcao(self, appid) -> str | None:
        a = _appid_ok(appid)
        return self._correcoes.get(a) if a else None

    def correcao_nome(self, nome) -> str | None:
        """A correção do jogo avulso: a chave mais longa que é prefixo do nome compacto."""
        c = compacto(str(nome or ""))
        return next((id_ for chave, id_ in self._nomes if c.startswith(chave)), None) if c else None

    def info(self, appid) -> Info | None:
        """O que já se sabe do appid (pode estar vencido); pede a busca se faltar ou vencer."""
        a = _appid_ok(appid)
        if a is None:
            return None
        self._colher()
        e = self._cache.get(a)
        if self._precisa_buscar(e):
            self._pedir(a)
        if e and "falhou" not in e:
            return Info(tuple(e.get("generos") or ()), tuple(e.get("tags") or ()))
        return None

    def _colher(self) -> None:
        while True:
            try:
                a, e = self._prontos.get_nowait()
            except queue.Empty:
                return
            self._cache[a] = e
            self._pendentes.discard(a)

    def _precisa_buscar(self, e: dict | None) -> bool:
        if e is None:
            return True
        hoje = self.hoje()
        if "falhou" in e:
            d = _data(e["falhou"])
            return d is None or hoje - d >= NOVA_TENTATIVA
        d = _data(e.get("em"))
        return d is None or hoje - d >= VALIDADE

    def _pedir(self, appid: str) -> None:
        if not self.rede or appid in self._pendentes:
            return
        self._pendentes.add(appid)
        self._pedidos.put(appid)
        if self._thread is None:
            self._thread = threading.Thread(target=self._trabalhar, name="acessorios-loja", daemon=True)
            self._thread.start()

    def ocupada(self) -> bool:
        return bool(self._pendentes)

    # ---- thread de busca ----

    def _trabalhar(self) -> None:
        while True:
            appid = self._pedidos.get()
            hoje = self.hoje().isoformat()
            try:
                e = {**buscar(appid, self.urlopen), "em": hoje}
            except Exception as ex:  # rede, JSON, formato: tudo vira falha com nova tentativa
                log.info("acessorios: loja falhou para %s: %s", appid, ex)
                e = {"falhou": hoje}
            self._disco[appid] = e
            self._gravar()
            self._prontos.put((appid, e))
            self._pedidos.task_done()

    def _ler_cache(self) -> dict[str, dict]:
        try:
            dados = json.loads(self.cache_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            log.warning("acessorios: cache ilegível em %s: %s", self.cache_path, e)
            return {}
        if not isinstance(dados, dict):
            return {}
        return {a: e for k, e in dados.items() if (a := _appid_ok(k)) and isinstance(e, dict)}

    def _gravar(self) -> None:
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._disco, ensure_ascii=False, indent=1, sort_keys=True),
                           encoding="utf-8")
            os.replace(tmp, self.cache_path)
        except OSError as e:
            log.warning("acessorios: não gravou o cache em %s: %s", self.cache_path, e)

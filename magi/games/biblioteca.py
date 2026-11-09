"""Biblioteca inteira: instalados, não instalados e fora da Steam (spec §17.4, RL.12, RL.13). Dono: IL6.1.

``jogos()`` une, nesta ordem: appids do ``librarycache`` com ``AppInfo.tipo == "game"`` → horas do
``SteamLocal.playtime`` → ``instalado`` pelos ``appmanifest`` (``catalog.scan_games``) → coleções →
conquistas (``SteamLocal.achievements``, contadas) → ``[[game.custom]]`` e ``conhecidos`` como
``local:<slug>`` com horas de ``sessoes()``. Recache só se o ``mtime`` do ``appinfo.vdf`` mudar.

Sem ``appinfo`` legível (RL.12), a parte da Steam cai para os instalados (com horas, coleções e
conquistas) e o ``aviso`` diz isso. Os jogos fora da Steam entram sempre.
"""

from __future__ import annotations

import logging
import re
import struct
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from magi.common.contracts import Game
from magi.core.catalog import _Key, _score, normalize, scan_games
from magi.core.steam_local import SteamLocal
from magi.games.appinfo import AppInfo, AppinfoFormatError, ler_appinfo
from magi.games.colecoes import Colecoes, ler_colecoes
from magi.games.tipos import Jogo, chave_local, chave_steam

log = logging.getLogger(__name__)

AVISO_CACHE = "lista aproximada (cache da Steam)"
AVISO_QUEDA = "só os instalados e os que têm horas (não consegui ler o appinfo)"

TTL_STEAM = 300.0  # s: horas, instalados e conquistas relidos no máximo a cada 5 min
_APPID = re.compile(r"^(\d+)")


class BibliotecaLocal:
    """Implementa :class:`magi.games.tipos.Biblioteca`. ``conhecidos``: processo → nome (os jogos
    fora da Steam que o ``GameWatcher`` reconhece); ``sessoes``: chave → (minutos, última vez)."""

    def __init__(
        self,
        steam_root: Path,
        steam: SteamLocal,
        custom: list[Game],
        conhecidos: Mapping[str, str],
        sessoes: Callable[[], Mapping[str, tuple[int, float]]],
        agora: Callable[[], float] = time.time,
    ) -> None:
        self.steam_root = Path(steam_root)
        self.steam = steam
        self.custom = list(custom)
        self.conhecidos = dict(conhecidos)
        self.sessoes = sessoes
        self.agora = agora
        self._appinfo_mtime: float | None = None
        self._appinfo: dict[int, AppInfo] | None = None
        self._steam_cache: tuple[float | None, float, list[Jogo]] | None = None  # mtime, quando, jogos
        self._chaves: dict[str, list[_Key]] = {}

    # -- Biblioteca -----------------------------------------------------------------------------

    @property
    def aproximada(self) -> bool:
        return True

    @property
    def aviso(self) -> str:
        return AVISO_CACHE if self._ler_appinfo() is not None else AVISO_QUEDA

    def jogos(self) -> list[Jogo]:
        out = self._jogos_steam() + self._jogos_locais()
        return sorted(out, key=lambda j: j.nome.casefold())

    def achar(self, nome: str, limite: int = 3) -> list[tuple[Jogo, float]]:
        """Candidatos por nome com nota 0–1 (``catalog.normalize``/``_score``), melhor primeiro."""
        query = normalize(nome)
        if not query or limite <= 0:
            return []
        ranked: list[tuple[float, float, str, Jogo]] = []
        for jogo in self.jogos():
            chaves = self._chaves.get(jogo.chave) or [_Key(jogo.nome)]
            best, tie = 0.0, 0.0
            for key in chaves:
                s, t = _score(query, key)
                if key.exact and s == 100.0:
                    t = 101.0
                if (s, t) > (best, tie):
                    best, tie = s, t
            if best > 0:
                ranked.append((best, tie, jogo.nome.casefold(), jogo))
        ranked.sort(key=lambda r: (-r[0], -r[1], r[2]))
        return [(j, s / 100.0) for s, _, _, j in ranked[:limite]]

    # -- appinfo --------------------------------------------------------------------------------

    @property
    def _appinfo_path(self) -> Path:
        return self.steam_root / "appcache" / "appinfo.vdf"

    def _mtime(self) -> float | None:
        try:
            return self._appinfo_path.stat().st_mtime
        except OSError:
            return None

    def _ler_appinfo(self) -> dict[int, AppInfo] | None:
        """appinfo lido (recache só quando o ``mtime`` muda); ``None`` = queda do RL.12."""
        mtime = self._mtime()
        if mtime is None:
            self._appinfo_mtime, self._appinfo = None, None
            return None
        if mtime == self._appinfo_mtime:
            return self._appinfo
        self._appinfo_mtime = mtime
        try:
            self._appinfo = ler_appinfo(self._appinfo_path)
        except AppinfoFormatError as exc:
            log.warning("biblioteca: appinfo em formato que não conheço (%s); só os instalados", exc)
            self._appinfo = None
        except (OSError, ValueError, struct.error) as exc:
            log.warning("biblioteca: não li o appinfo (%s); só os instalados", type(exc).__name__)
            self._appinfo = None
        return self._appinfo

    # -- Steam ----------------------------------------------------------------------------------

    def _librarycache(self) -> set[int]:
        try:
            nomes = [p.name for p in (self.steam_root / "appcache" / "librarycache").iterdir()]
        except OSError:
            return set()
        return {int(m.group(1)) for n in nomes if (m := _APPID.match(n)) and int(m.group(1)) > 0}

    def _colecoes(self) -> Colecoes:
        conta = self.steam.account()
        return ler_colecoes(self.steam.root / "userdata" / conta) if conta else Colecoes()

    def _jogos_steam(self) -> list[Jogo]:
        info = self._ler_appinfo()
        mtime = self._appinfo_mtime if info is not None else None
        agora = self.agora()
        hit = self._steam_cache
        if hit and hit[0] == mtime and agora - hit[1] < TTL_STEAM:
            return hit[2]
        nomes: dict[int, str] = {}
        if info is not None:
            for appid in sorted(self._librarycache()):
                app = info.get(appid)
                if app is not None and app.tipo == "game" and app.nome:
                    nomes[appid] = app.nome
        instalados = {g.appid: g for g in scan_games(self.steam_root)}
        for appid, game in instalados.items():
            app = info.get(appid) if info is not None else None
            if app is not None and app.tipo and app.tipo != "game":
                continue  # o appinfo sabe que não é jogo (ferramenta, trilha sonora, …)
            nomes.setdefault(appid, (app.nome if app is not None and app.nome else game.name))
        colecoes = self._colecoes()
        out: list[Jogo] = []
        for appid, nome in nomes.items():
            minutos, ultima = self.steam.playtime(appid)
            conquistas = self.steam.achievements(appid)
            app = info.get(appid) if info is not None else None
            out.append(Jogo(
                chave=chave_steam(appid),
                nome=nome,
                appid=appid,
                instalado=appid in instalados,
                minutos=minutos,
                ultima_vez=ultima,
                fonte_horas="steam" if minutos is not None else None,
                favorito_steam=appid in colecoes.favoritos,
                oculto_steam=appid in colecoes.ocultos,
                desenvolvedores=app.desenvolvedores if app is not None else (),
                franquias=app.franquias if app is not None else (),
                conquistas=(sum(a.got for a in conquistas), len(conquistas)) if conquistas else None,
            ))
        self._steam_cache = (mtime, agora, out)
        return out

    # -- fora da Steam --------------------------------------------------------------------------

    def _jogos_locais(self) -> list[Jogo]:
        nomes: dict[str, tuple[str, bool, tuple[str, ...]]] = {}  # chave → (nome, instalado, apelidos)
        for game in self.custom:
            if game.name.strip():
                nomes.setdefault(chave_local(game.name), (game.name.strip(), True, game.aliases))
        for nome in self.conhecidos.values():
            if nome.strip():
                nomes.setdefault(chave_local(nome), (nome.strip(), False, ()))
        try:
            horas = dict(self.sessoes())
        except Exception as exc:  # noqa: BLE001 - sessões são extra: sem elas, jogos sem horas
            log.warning("biblioteca: sem horas das sessões (%s)", type(exc).__name__)
            horas = {}
        out: list[Jogo] = []
        for chave, (nome, instalado, apelidos) in nomes.items():
            self._chaves[chave] = [_Key(nome), *(_Key(a, exact=True) for a in apelidos)]
            minutos, ultima = horas.get(chave, (None, None))
            out.append(Jogo(
                chave=chave,
                nome=nome,
                instalado=instalado,
                minutos=int(minutos) if minutos is not None else None,
                ultima_vez=float(ultima) if ultima is not None else None,
                fonte_horas="sessoes" if minutos is not None else None,
            ))
        return out

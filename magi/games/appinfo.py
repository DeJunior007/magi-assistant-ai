"""Leitura do ``appinfo.vdf`` v29 da Steam (spec §17.4, RL.12). Dono: IL6.1.

Formato v29: magic ``0x07564429`` (``<IIq``: magic, universe, offset da tabela de strings); tabela =
``u32`` contagem + strings ``\\0``; por app: ``appid u32`` (0 encerra), ``size u32``, 60 bytes de
cabeçalho, KeyValues binário com chaves pela tabela (``parse_binary_vdf(data, strings)``, DSJ4).
"""

from __future__ import annotations

import logging
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from magi.core.steam_local import parse_binary_vdf

log = logging.getLogger(__name__)

MAGIC_V29 = 0x07564429
_CABECALHO = struct.Struct("<IIq")  # magic, universe, offset da tabela de strings
_APP = struct.Struct("<II")  # appid, size
_CABECALHO_APP = 60  # info_state, last_updated, pics_token, sha1, change_number, sha1 binário


class AppinfoFormatError(ValueError):
    """Magic desconhecido no ``appinfo.vdf`` (a mensagem traz o magic em hex)."""


@dataclass(frozen=True, slots=True)
class AppInfo:
    appid: int
    nome: str
    tipo: str  # appinfo.common.type, minúsculo ("game", "dlc", "tool", …)
    desenvolvedores: tuple[str, ...] = ()
    franquias: tuple[str, ...] = ()


def ler_appinfo(path: Path | str) -> dict[int, AppInfo]:
    """appid → :class:`AppInfo` de todos os apps do arquivo. Outro magic → :class:`AppinfoFormatError`.

    App com KeyValues quebrado é pulado; arquivo truncado devolve o que deu para ler."""
    data = Path(path).read_bytes()
    if len(data) < _CABECALHO.size:
        raise AppinfoFormatError("appinfo.vdf curto demais")
    magic, _universe, offset = _CABECALHO.unpack_from(data, 0)
    if magic != MAGIC_V29:
        raise AppinfoFormatError(f"magic desconhecido no appinfo.vdf: {magic:#010x}")
    strings = _tabela(data, offset)
    out: dict[int, AppInfo] = {}
    i, fim, pulados = _CABECALHO.size, min(offset, len(data)), 0
    while i + _APP.size <= fim:
        appid, size = _APP.unpack_from(data, i)
        if appid == 0:
            break
        corpo = i + _APP.size
        i = corpo + size
        if i > fim:
            log.warning("appinfo: arquivo truncado no app %d", appid)
            break
        try:
            kv = parse_binary_vdf(data[corpo + _CABECALHO_APP:i], strings)
        except (ValueError, IndexError, struct.error):
            pulados += 1
            continue
        info = _app(appid, kv)
        if info is not None:
            out[appid] = info
    if pulados:
        log.warning("appinfo: %d apps ilegíveis pulados", pulados)
    return out


def _tabela(data: bytes, offset: int) -> list[str]:
    if offset < _CABECALHO.size or offset + 4 > len(data):
        raise AppinfoFormatError(f"offset da tabela de strings fora do arquivo: {offset}")
    (n,) = struct.unpack_from("<I", data, offset)
    partes = data[offset + 4:].split(b"\0", n)
    if len(partes) <= n:
        raise AppinfoFormatError(f"tabela de strings incompleta ({len(partes) - 1} de {n})")
    return [p.decode("utf-8", "replace") for p in partes[:n]]


def _ci(d: Any, chave: str) -> Any:
    if not isinstance(d, dict):
        return None
    if chave in d:
        return d[chave]
    baixa = chave.lower()
    return next((v for k, v in d.items() if k.lower() == baixa), None)


def _app(appid: int, kv: dict[str, Any]) -> AppInfo | None:
    common = _ci(_ci(kv, "appinfo"), "common")
    if not isinstance(common, dict):
        return None
    nome = _ci(common, "name")
    tipo = _ci(common, "type")
    devs: list[str] = []
    franquias: list[str] = []
    assoc = _ci(common, "associations")
    for item in assoc.values() if isinstance(assoc, dict) else ():
        tipo_assoc, quem = _ci(item, "type"), _ci(item, "name")
        if not isinstance(tipo_assoc, str) or not isinstance(quem, str) or not quem.strip():
            continue
        alvo = {"developer": devs, "franchise": franquias}.get(tipo_assoc.lower())
        if alvo is not None and quem.strip() not in alvo:
            alvo.append(quem.strip())
    return AppInfo(
        appid=appid,
        nome=nome.strip() if isinstance(nome, str) else "",
        tipo=tipo.strip().lower() if isinstance(tipo, str) else "",
        desenvolvedores=tuple(devs),
        franquias=tuple(franquias),
    )

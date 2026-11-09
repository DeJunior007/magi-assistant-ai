"""Leitura do ``appinfo.vdf`` v29 da Steam (spec §17.4, RL.12). Dono: IL6.1.

Formato v29: magic ``0x07564429`` (``<IIq``: magic, universe, offset da tabela de strings); tabela =
``u32`` contagem + strings ``\\0``; por app: ``appid u32`` (0 encerra), ``size u32``, 60 bytes de
cabeçalho, KeyValues binário com chaves pela tabela (``parse_binary_vdf(data, strings)``, DSJ4).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MAGIC_V29 = 0x07564429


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
    """appid → :class:`AppInfo` de todos os apps do arquivo. Outro magic → :class:`AppinfoFormatError`."""
    raise NotImplementedError("IL6.1")

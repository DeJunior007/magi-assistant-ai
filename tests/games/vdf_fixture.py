"""Construtor pequeno de KeyValues binário e ``appinfo.vdf`` v29 para os testes (nada copiado do disco).

O inverso de ``parse_binary_vdf``: ``dict`` → 0 mapa, ``str`` → 1 texto, ``float`` → 3, ``int`` →
2 (int32) se couber, senão 10 (int64); ``Int64``/``UInt64`` forçam 10/7.
"""

from __future__ import annotations

import struct

MAGIC_V29 = 0x07564429


class Int64(int):
    """Valor gravado como tipo 10 (int64)."""


class UInt64(int):
    """Valor gravado como tipo 7 (uint64)."""


class Tabela:
    """Tabela de strings do v29: cada chave vira o seu índice ``u32``."""

    def __init__(self) -> None:
        self.strings: list[str] = []
        self._idx: dict[str, int] = {}

    def __call__(self, chave: str) -> bytes:
        if chave not in self._idx:
            self._idx[chave] = len(self.strings)
            self.strings.append(chave)
        return struct.pack("<I", self._idx[chave])

    def bytes(self) -> bytes:
        return struct.pack("<I", len(self.strings)) + b"".join(s.encode() + b"\0" for s in self.strings)


def kv(d: dict, tabela: Tabela | None = None) -> bytes:
    """KeyValues binário; com ``tabela``, chaves como índice (v29), sem ela, texto com ``\\0``."""

    def chave(k: str) -> bytes:
        return tabela(k) if tabela is not None else k.encode() + b"\0"

    out = b""
    for k, v in d.items():
        if isinstance(v, dict):
            out += b"\x00" + chave(k) + kv(v, tabela)
        elif isinstance(v, str):
            out += b"\x01" + chave(k) + v.encode() + b"\0"
        elif isinstance(v, float):
            out += b"\x03" + chave(k) + struct.pack("<f", v)
        elif isinstance(v, UInt64):
            out += b"\x07" + chave(k) + struct.pack("<Q", v)
        elif isinstance(v, Int64) or not -(2**31) <= v < 2**31:
            out += b"\x0a" + chave(k) + struct.pack("<q", v)
        else:
            out += b"\x02" + chave(k) + struct.pack("<i", v)
    return out + b"\x08"


def common(nome: str, tipo: str, devs: tuple[str, ...] = (), franquias: tuple[str, ...] = ()) -> dict:
    """``appinfo`` de um app com ``common.name``, ``type`` e ``associations``."""
    assoc = [("developer", d) for d in devs] + [("franchise", f) for f in franquias]
    return {"appinfo": {"appid": 0, "common": {
        "name": nome,
        "type": tipo,
        "associations": {str(i): {"type": t, "name": n} for i, (t, n) in enumerate(assoc)},
    }}}


def appinfo_v29(apps: dict[int, dict], magic: int = MAGIC_V29) -> bytes:
    """Arquivo ``appinfo.vdf`` v29: cabeçalho ``<IIq``, apps (60 bytes de cabeçalho + KV), 0, tabela."""
    tabela = Tabela()
    corpo = b""
    for appid, d in apps.items():
        bloco = bytes(60) + kv(d, tabela)
        corpo += struct.pack("<II", appid, len(bloco)) + bloco
    corpo += struct.pack("<I", 0)
    return struct.pack("<IIq", magic, 1, 16 + len(corpo)) + corpo + tabela.bytes()

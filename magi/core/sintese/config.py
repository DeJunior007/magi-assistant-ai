"""``[voz]`` do ``config.toml`` (specs/condessa-voz, §7). Seção ausente = tudo como antes do sintetizador."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from magi.common.config import ConfigError

IA, SINTETIZADOR, OFF = "ia", "sintetizador", "off"


@dataclass(frozen=True, slots=True)
class VozCfg:
    modo: str = IA  # R19: "ia" até o Pedro aprovar
    aula: str = IA  # D3: na aula, a voz de IA
    celular: str = IA  # D5: "off" = nenhum som de voz vai ao celular
    ritmo: float = 1.0  # multiplica o tempo da lista de sílabas
    volume: float = 0.5
    mudo: bool = False
    abaixar_musica: bool = False  # E3
    atraso_ms: int = 0  # a tela espera isto (fone Bluetooth); quem usa é o HUD

    @classmethod
    def from_raw(cls, raw: Any) -> VozCfg:
        """Lê a seção. Valor inválido → ``ConfigError`` com o nome da chave; chave a mais é ignorada
        (``animais`` é do HUD)."""
        if raw is None:
            return cls()
        if not isinstance(raw, Mapping):
            raise ConfigError("[voz] deve ser uma tabela")
        d = cls()
        return cls(
            modo=_um_de(raw, "modo", d.modo, (IA, SINTETIZADOR)),
            aula=_um_de(raw, "aula", d.aula, (IA, SINTETIZADOR)),
            celular=_um_de(raw, "celular", d.celular, (IA, OFF)),
            ritmo=_num(raw, "ritmo", d.ritmo, 0.75, 1.3),
            volume=_num(raw, "volume", d.volume, 0.0, 1.0),
            mudo=_bool(raw, "mudo", d.mudo),
            abaixar_musica=_bool(raw, "abaixar_musica", d.abaixar_musica),
            atraso_ms=int(_num(raw, "atraso_ms", d.atraso_ms, 0, 400)),
        )


def _um_de(raw: Mapping[str, Any], chave: str, padrao: str, pode: tuple[str, ...]) -> str:
    v = raw.get(chave, padrao)
    if v not in pode:
        raise ConfigError(f"[voz] {chave} deve ser um de {', '.join(pode)}; veio {v!r}")
    return v


def _num(raw: Mapping[str, Any], chave: str, padrao: float, lo: float, hi: float) -> float:
    v = raw.get(chave, padrao)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise ConfigError(f"[voz] {chave} deve ser um número de {lo} a {hi}; veio {v!r}")
    return float(v)


def _bool(raw: Mapping[str, Any], chave: str, padrao: bool) -> bool:
    v = raw.get(chave, padrao)
    if not isinstance(v, bool):
        raise ConfigError(f"[voz] {chave} deve ser true ou false; veio {v!r}")
    return v

"""Seção ``[games]`` da config (spec §17.2, IL6.0).

``GamesConfig.de_raw(config.raw)`` lê a seção ``[games]`` do toml inteiro; sem a seção, os padrões.
Chave desconhecida é ignorada com log; ``enabled = false`` desliga a biblioteca de jogos inteira.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass, fields
from typing import Any

from magi.common.config import ConfigError

log = logging.getLogger(__name__)

TIERS_PROTON = ("borked", "bronze", "silver", "gold", "platinum", "native")


@dataclass(frozen=True, slots=True)
class GamesConfig:
    enabled: bool = True
    parado_min_horas: float = 3.0
    parado_dias: int = 30
    recente_dias: int = 60
    top_favoritos: int = 10
    fala_max: int = 3  # jogos na fala; o resto vai à legenda
    novos_max: int = 5
    nao_repetir_dias: int = 14
    pausa_jogo_dias: int = 14  # lembrete do mesmo jogo
    cota_dia: int = 1  # falas de jogo por dia (lembrete + pergunta, D26)
    brecha_apos_fechar_s: float = 120.0
    cache_dias: float = 30.0  # tags da loja, ProtonDB, HLTB
    aquecer_intervalo_s: float = 2.0  # ritmo do aquecimento das tags
    peso_horas: float = 1.0  # × ln(1 + horas)
    bonus_recente: float = 1.0
    peso_conquistas: float = 2.0  # × fração 0–1
    peso_gosto: float = 3.0  # × gosto falado (−2..+2); nao_curti sem gosto conta −2
    peso_favorito_steam: float = 1.5
    proton_esconde: tuple[str, ...] = ("borked",)
    proton_avisa_abaixo: str = "gold"

    @classmethod
    def de_raw(cls, raw: Mapping[str, Any] | None) -> GamesConfig:
        """``raw``: o toml inteiro (``Config.raw``); lê só ``raw["games"]``."""
        sec = (raw or {}).get("games")
        if sec is None:
            return cls()
        if not isinstance(sec, Mapping):
            raise ConfigError("[games] deve ser uma tabela")
        campos = {f.name: f for f in fields(cls)}
        vals: dict[str, Any] = {}
        for k, v in sec.items():
            f = campos.get(k)
            if f is None:
                log.warning("[games]: chave desconhecida ignorada: %s", k)
                continue
            try:
                if f.type == "bool":
                    if not isinstance(v, bool):
                        raise TypeError("use true/false")
                    vals[k] = v
                elif f.type.startswith("tuple"):
                    if isinstance(v, str) or not isinstance(v, list | tuple):
                        raise TypeError("use uma lista")
                    vals[k] = tuple(str(x).lower() for x in v)
                elif f.type == "str":
                    vals[k] = str(v).lower()
                elif f.type == "int":
                    vals[k] = int(v)
                else:
                    vals[k] = float(v)
            except (TypeError, ValueError) as e:
                raise ConfigError(f"[games] {k} inválido: {e}") from e
        cfg = cls(**vals)
        if cfg.proton_avisa_abaixo not in TIERS_PROTON:
            raise ConfigError(f"[games] proton_avisa_abaixo: use um de {', '.join(TIERS_PROTON)}")
        if min(cfg.fala_max, cfg.novos_max, cfg.top_favoritos) < 1 or cfg.cota_dia < 0:
            raise ConfigError("[games]: fala_max, novos_max e top_favoritos >= 1; cota_dia >= 0")
        return cfg

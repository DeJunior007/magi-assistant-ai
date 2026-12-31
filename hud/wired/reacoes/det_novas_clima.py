"""Detector das reações novas do tempo lá fora: n1, n9, n10, n11, n13, n35 e n45.

Lê ``snap.clima`` (``santuario_clima.Tempo``: a leitura boa e a chuva que a regra tirou dela). Sem ele
(``None``: sem lugar, sem rede) nada sai, e a leitura seguinte só marca. A temperatura fica na memória por
hora: é com ela que se compara ontem e se sabe quantas horas de hoje foram vistas.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from .contratos import Disparo
from .det_novas_base import DIA_S, memoria, presente, quando, saiu, soltar

ESFRIOU = 6.0  # n9: graus
SECA_D = 5  # n1, variante "estreia"
LIMPO = 40.0  # n10: % de nuvem
CHANCE = 70.0  # n35
VISTAS_H = 7  # n35: horas de hoje, das 8h às 17h, com leitura
MICRO, MICRO_S = 45.0, 600.0  # n45
_HORA = "%Y-%m-%dT%H"


def _chuva(chove: bool, antes: Any, ctx: dict) -> list[Disparo]:
    m, agora = memoria(ctx), float(ctx.get("relogio") or 0.0)
    ultima = m.ler("chuva", "ultima")
    out: list[Disparo] = []
    if chove and not antes["chove"]:
        seca = ultima is not None and agora - ultima >= SECA_D * DIA_S
        out = soltar(ctx, "n1", "começou a chover", "estreia" if seca else None)
    elif antes["chove"] and not chove and presente(ctx) and not saiu(ctx, "n1"):
        out = soltar(ctx, "n11", "parou de chover")
    if chove and (ultima is None or agora - ultima >= 600):
        m.por("chuva", "ultima", agora)
    return out


def _previsao(leitura: Any, ctx: dict) -> list[Disparo]:
    d, m = quando(ctx), memoria(ctx)
    if d.hour != 18 or (leitura.chance_dia or 0) < CHANCE or not presente(ctx):
        return []
    ultima = m.ler("chuva", "ultima")
    if ultima is not None and ultima >= d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp():
        return []
    if sum(m.ler("temp", f"{d:%Y-%m-%d}T{h:02d}") is not None for h in range(8, 18)) < VISTAS_H:
        return []
    return soltar(ctx, "n35", "a previsão errou a chuva", chuva=round(leitura.chance_dia))


def _microclima(snap: Any, temp: float | None, ctx: dict) -> list[Disparo]:
    agora = float(ctx.get("relogio") or 0.0)
    gpu = getattr(snap, "gpu_temp", None)
    if gpu is None or temp is None or gpu - temp < MICRO or ctx.get("_sistema_quente"):
        ctx["_novas_micro"] = None
        return []
    if ctx.get("_novas_micro") is None:
        ctx["_novas_micro"] = agora
    if agora - ctx["_novas_micro"] < MICRO_S:
        return []
    return soltar(ctx, "n45", "a placa num clima, a rua em outro", temp=round(temp))


def detectar(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    """Os disparos do tempo lá fora neste tick."""
    tempo = getattr(snap, "clima", None)
    if tempo is None:
        ctx["_novas_clima"] = None
        return []
    leitura, d, m = tempo.leitura, quando(ctx), memoria(ctx)
    temp = leitura.temperatura
    antes = ctx.get("_novas_clima")
    este = ctx["_novas_clima"] = {"chove": tempo.chuva.forca > 0, "trovoa": bool(tempo.chuva.trovoada),
                                  "dia": leitura.dia}
    out: list[Disparo] = []
    if temp is not None and m.ler("temp", d.strftime(_HORA)) is None:  # uma vez por hora
        m.por("temp", d.strftime(_HORA), temp)
        ontem = m.ler("temp", (d - timedelta(days=1)).strftime(_HORA))
        if ontem is not None and ontem - temp >= ESFRIOU:
            out += soltar(ctx, "n9", "esfriou de ontem para hoje", temp=round(ontem - temp))
    if antes is None:
        if este["chove"]:
            m.por("chuva", "ultima", float(ctx.get("relogio") or 0.0))
    else:
        if este["trovoa"] and not antes["trovoa"]:
            out += soltar(ctx, "n13", "trovoada")
        out += _chuva(este["chove"], antes, ctx)
        if antes["dia"] and este["dia"] is False and leitura.nuvens < LIMPO and presente(ctx):
            out += soltar(ctx, "n10", "o sol foi embora com o céu limpo")
    out += _previsao(leitura, ctx)
    out += _microclima(snap, temp, ctx)
    m.gravar()
    return out

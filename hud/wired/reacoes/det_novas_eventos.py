"""Reações novas que nascem de um gesto dele: n5, n6, n20 a n23, n26 a n31, n33, n34, n38, n40 e n41.

O clique nela, a caixa de conversa, a troca de jeito e o app da frente chegam prontos por ``ao_evento(nome,
dados, ctx)``, na hora, ou pela fila ``ctx["eventos_novos"]`` (``(nome, dados)``), que ``detectar`` esvazia
no tick. Eventos (campo que faltar vale "não"):

- ``clique``: nela. ``t`` (monotônico), ``andando``, ``ponto`` (onde ela está), ``balao_ha_s`` (desde que o
  último balão sumiu), ``balao_id``, ``antes_do_balao`` (1º clique do dia, sem balão dela ainda);
- ``soltou``: ``segurou_s``, ``resumo`` (o resumo já tinha saído);
- ``clique_gata``: ``t`` · ``clique_casa``: ``fora`` (ela está fora de casa) · ``clique_chao``: ``ponto``;
- ``fala_pulada``: ``vezes`` nesta cena · ``puxou_conversa``: ``convite_ha_s``;
- ``jeito``: ``para`` (``"normal"`` = o jeito passou);
- ``app``: ``nome``, ``ha_s`` na frente · ``app_fechou``: ``nome``.
"""

from __future__ import annotations

from typing import Any

from .contratos import Disparo
from .det_novas_base import quando, soltar

PERDEU_S = 10.0  # n6
SEGURA_S = 5.0  # n20
GATA_S = 5.0  # n21
GUARDOU_S = 300.0  # n23
PULOS_N = 3  # n26
CONVITE_S = 6 * 3600.0  # n27
CONFIG_S = 60.0  # n34
COMPASSO_N, COMPASSO_VAR, COMPASSO_PAUSA_S = 4, 0.15, (0.2, 2.0)  # n38
CHAO = frozenset({"pc", "parapeito", "fogueira"})  # n30 (a casa é do n22)
CODIGO = frozenset({"code", "codium", "vscodium", "code-oss"})
MONITORES = frozenset({
    "btop", "htop", "nvtop", "gnome-system-monitor", "org.gnome.systemmonitor", "plasma-systemmonitor",
    "org.kde.plasma-systemmonitor", "missioncenter", "io.missioncenter.missioncenter", "resources"})
CONFIGURACOES = frozenset({
    "systemsettings", "org.kde.systemsettings", "gnome-control-center", "org.gnome.settings"})


def _compasso(tempos: list[float]) -> bool:
    """Os últimos ``COMPASSO_N`` cliques têm a mesma distância entre si?"""
    if len(tempos) < COMPASSO_N:
        return False
    vaos = [b - a for a, b in zip(tempos, tempos[1:], strict=False)]
    media = sum(vaos) / len(vaos)
    lo, hi = COMPASSO_PAUSA_S
    return lo <= media <= hi and max(abs(v - media) for v in vaos) < COMPASSO_VAR * media


def _clique(e: dict, ctx: dict) -> list[Disparo]:
    """Um clique nela dá uma reação só: a primeira que couber."""
    t = float(e.get("t") or 0.0)
    tempos = ctx["_novas_cliques"] = [*ctx.get("_novas_cliques", ()), t][-COMPASSO_N:]
    if _compasso(tempos) and (out := soltar(ctx, "n38", "cliques no compasso")):
        return out
    gata = ctx.get("_novas_gata")
    if gata is not None and 0 <= t - gata <= GATA_S and (out := soltar(ctx, "n21", "a gata primeiro")):
        return out
    ha = e.get("balao_ha_s")
    if ha is not None and ha <= PERDEU_S and ctx.get("_novas_balao") != (b := e.get("balao_id", object())):
        if out := soltar(ctx, "n6", "perdeu o balão"):
            ctx["_novas_balao"] = b
            return out
    if e.get("antes_do_balao") and (out := soltar(ctx, "n41", "ele falou primeiro")):
        return out
    if e.get("andando"):
        return soltar(ctx, "n5", "clique no caminho")
    if e.get("ponto") == "parapeito" and (out := soltar(ctx, "n40", "clique no parapeito")):
        return out
    d = quando(ctx)
    return soltar(ctx, "n31", "clique perto da hora de dormir") if d.hour == 19 and d.minute >= 50 else []


def ao_evento(nome: str, e: dict, ctx: dict) -> list[Disparo]:
    """A reação ao evento ``nome`` (0 ou 1 ``Disparo``)."""
    if nome == "clique":
        return _clique(e, ctx)
    if nome == "clique_gata":
        ctx["_novas_gata"] = float(e.get("t") or 0.0)
    elif nome == "soltou" and e.get("resumo") and (e.get("segurou_s") or 0) > SEGURA_S:
        return soltar(ctx, "n20", "segurou depois do resumo")
    elif nome == "clique_casa" and e.get("fora"):
        return soltar(ctx, "n22", "bateu na porta")
    elif nome == "clique_chao" and e.get("ponto") in CHAO:
        return soltar(ctx, "n30", "mandou ela andar")
    elif nome == "fala_pulada" and e.get("vezes") == PULOS_N:  # uma vez por cena
        return soltar(ctx, "n26", "pulou a fala")
    elif nome == "puxou_conversa" and (e.get("convite_ha_s") is None or e["convite_ha_s"] >= CONVITE_S):
        return soltar(ctx, "n27", "ele puxou a conversa")
    elif nome == "jeito" and e.get("para"):
        if e["para"] == "normal":
            return soltar(ctx, "n29", "o jeito passou")
        return soltar(ctx, "n28", "acordou de outro jeito")
    elif nome == "app":
        app = str(e.get("nome") or "").casefold()
        if app in MONITORES:
            return soltar(ctx, "n33", "monitor de sistema na frente")
        if app in CONFIGURACOES and (e.get("ha_s") or 0) >= CONFIG_S:
            return soltar(ctx, "n34", "configurações abertas")
    elif nome == "app_fechou" and str(e.get("nome") or "").casefold() in CODIGO:
        if quando(ctx).timestamp() - ctx.get("_novas_commit_em", -1e9) <= GUARDOU_S:
            return soltar(ctx, "n23", "guardou antes de sair")
    return []


def detectar(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    """Esvazia ``ctx["eventos_novos"]``."""
    fila = ctx.pop("eventos_novos", None)
    return [d for nome, e in fila for d in ao_evento(nome, e, ctx)] if fila else []

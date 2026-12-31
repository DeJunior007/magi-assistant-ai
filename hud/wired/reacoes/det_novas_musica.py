"""Detector das reações novas de música: n2, n4, n12, n14 a n17, n37, n42, n43 e n47.

Acompanha a faixa do player (``snap.track``: posição, duração, tocando). "Até o fim" = saiu da faixa nos
últimos ``FIM_S`` e tocou de verdade ``INTEIRA`` dela: arrastar a barra não conta. O n12 precisa do tempo lá
fora (``snap.clima``); o n47 usa a hora do evento ``stop`` do hook do Claude.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from .contratos import Disparo
from .det_novas_base import memoria, quando, resumo, soltar

FIM_S = 4.0
INTEIRA = 0.9
MEIO_S = 3600.0  # n2: pausada há mais que isto
LONGA_S = 600.0  # n14
DISCO_N = 8  # n4
CREDITOS_S = 15.0  # n17
PORTA_S = 15.0  # n42
JUNTOS_S = 3.0  # n47
VISTO_S = 30.0  # o evento do Claude chega até 15 s depois


def _titulo(t: str) -> str:
    """O título sem parênteses, colchetes nem o " - Remaster"."""
    return re.sub(r"\s*[(\[].*?[)\]]|\s+-\s.*$", "", t).strip().casefold()


def _acabou(f: dict) -> bool:
    return bool(f["dura"]) and f["pos"] >= f["dura"] - FIM_S and f["tocou"] >= INTEIRA * f["dura"]


def _trocou(f: dict, tr: Any, ctx: dict) -> list[Disparo]:
    """A faixa ``f`` deu lugar a ``tr`` (ou a nada)."""
    out: list[Disparo] = []
    fim = _acabou(f)
    if fim:
        ctx["_novas_fim_faixa"] = float(ctx.get("relogio") or 0.0)
        if f["dura"] > LONGA_S:
            out += soltar(ctx, "n14", "faixa longa até o fim", minutos=round(f["dura"] / 60))
        if f["nota"] <= -1:
            out += soltar(ctx, "n16", "faixa que ela não gosta, até o fim")
    disco, n = ctx.get("_novas_disco") or (None, 0)
    n = (n if disco == f["album"] else 0) + 1 if fim and f["album"] else 0
    disco = f["album"] if n else None
    ctx["_novas_disco"] = (disco, n)
    if n >= DISCO_N and memoria(ctx).ler("albuns", disco) is None:
        novo = soltar(ctx, "n4", f"{DISCO_N} faixas do mesmo disco")
        if novo:
            memoria(ctx).por("albuns", disco, 1)
        out += novo
    if tr is not None and f["titulo"] and f["titulo"] == _titulo(tr.title) and tr.artist and f["artista"] \
            and f["artista"] != tr.artist:
        out += soltar(ctx, "n43", "mesmo título, outro artista")
    return out


def _abertura(tr: Any, ctx: dict) -> list[Disparo]:
    """n15: a primeira faixa do dia (que começa às 5h) é a de ontem."""
    dia = (quando(ctx) - timedelta(hours=5)).date()
    m = memoria(ctx)
    if ctx.get("_novas_abriu") == dia or m.ler("abertura", str(dia)) is not None:
        return []
    ctx["_novas_abriu"] = dia
    esta = resumo(tr.title, tr.artist)
    m.por("abertura", str(dia), esta)
    if m.ler("abertura", str(dia - timedelta(days=1))) == esta:
        return soltar(ctx, "n15", "a mesma abertura de ontem")
    return []


def _claude_junto(snap: Any, ctx: dict) -> list[Disparo]:
    ev = getattr(getattr(snap, "claude", None), "last_event", None)
    fim = ctx.get("_novas_fim_faixa")
    if not ev or len(ev) < 2 or ev[1] != "stop" or fim is None or ctx.get("_novas_junto") == ev[0]:
        return []
    agora = float(ctx.get("relogio") or 0.0)
    if abs(ev[0] - fim) > JUNTOS_S or agora - fim > VISTO_S:
        return []
    ctx["_novas_junto"] = ev[0]
    return soltar(ctx, "n47", "o Claude e a faixa acabaram juntos")


def _commit(snap: Any, anterior: Any, ctx: dict) -> bool:
    head, antes = getattr(snap, "git_head", None), getattr(anterior, "git_head", None)
    return bool(head and antes and head != antes)


def detectar(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    """Compara a faixa de antes com a de agora e devolve os disparos deste tick."""
    if snap is None:
        return []
    out: list[Disparo] = []
    agora = float(ctx.get("relogio") or 0.0)
    tr = getattr(snap, "track", None)
    tr = tr if tr is not None and tr.title else None
    if getattr(anterior, "gaming", False) and not snap.gaming:
        ctx["_novas_jogo_fim"] = agora
    f = ctx.get("_novas_faixa")
    chave = (tr.title, tr.artist) if tr is not None else None
    if f is not None and f["chave"] != chave:
        out += _trocou(f, tr, ctx)
        f = ctx["_novas_faixa"] = None
    out += _claude_junto(snap, ctx)
    if tr is None:
        return out

    tocava = f is not None and f["tocando"]
    if f is None:
        f = ctx["_novas_faixa"] = {
            "chave": chave, "titulo": _titulo(tr.title), "artista": tr.artist, "nota": 0,
            "tocou": 0.0, "t": agora,
            "album": resumo(tr.album, tr.artist) if tr.album else None, "pausa": None, "agua": False,
            "dura": 0.0, "pos": 0.0, "tocando": False}
    pos = float(tr.position or 0.0)
    if tr.playing:
        out += _abertura(tr, ctx)
        if tocava:
            f["tocou"] += max(0.0, min(5.0, agora - f["t"]))
        elif f["pausa"] is not None:  # voltou da pausa
            parada = agora - f["pausa"]
            if parada >= MEIO_S and pos > 5 and abs(pos - f["pos"]) <= 10:
                horas = int(parada // 3600)
                out += soltar(ctx, "n2", "a faixa voltou do meio", **({"horas": horas} if horas > 1 else {}))
        jogo_fim = ctx.get("_novas_jogo_fim")
        if not tocava and not getattr(getattr(anterior, "track", None), "playing", False) \
                and jogo_fim is not None and agora - jogo_fim <= CREDITOS_S:
            ctx["_novas_jogo_fim"] = None
            out += soltar(ctx, "n17", "música logo depois do jogo")
        f["pausa"] = None
    elif tocava:
        f["pausa"] = agora
        falta = float(tr.length or 0.0) - pos
        if pos > 30 and 2 <= falta < PORTA_S:
            out += soltar(ctx, "n42", "pausou na porta do final", segundos=int(falta))
    f.update(tocando=bool(tr.playing), t=agora, pos=pos, dura=float(tr.length or 0.0),
             nota=int(ctx.get("musica_nota") or 0))

    tempo = getattr(snap, "clima", None)
    if tr.playing and not f["agua"] and ctx.get("faixa_agua") and tempo is not None and tempo.chuva.forca > 0:
        f["agua"] = True
        out += soltar(ctx, "n12", "chove lá fora e no título")
    if tr.playing and f["nota"] >= 2 and _commit(snap, anterior, ctx):
        out += soltar(ctx, "n37", "commit com faixa nota 2")
    memoria(ctx).gravar()
    return out

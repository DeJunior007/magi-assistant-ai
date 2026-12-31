"""Detector das reações novas do PC, do relógio e da volta: n3, n7, n8, n18, n19, n24, n25, n32, n36, n39,
n44, n48 e n49.

- O jogo (n18, n19) entra por ``snap.jogo_nome``; a média de FPS é a da partida inteira, somada aqui
  (``snap.fps_avg`` só vê o último minuto). As falas saem quando o jogo fecha.
- n44 precisa de ``ctx["codigo_hoje"]`` (o VS Code esteve na frente hoje?); sem o sinal (``None``), nada sai.
- A volta é a queda de ``ctx["inatividade_s"]``; ligar o PC é o ``/proc/uptime``, lido uma vez.
"""

from __future__ import annotations

from collections import deque
from datetime import timedelta
from pathlib import Path
from typing import Any

from .contratos import Disparo
from .det_novas_base import memoria, presente, quando, resumo, soltar

UPTIME = Path("/proc/uptime")
LIGOU_S = 300.0  # n32
GPU_FORNO = ((80.0, 300.0), (90.0, 180.0))  # n7: (%, s)
RAM_S, RAM_PONTOS, RAM_GB = 60.0, 30.0, 6.0  # n8
ALERTA_S = 120.0  # n8: sem aperto de RAM há pelo menos isto
PARTIDA_S, FPS_MAIS = 600.0, 1.0  # n18: partida que conta e quanto passar do recorde
MESMA_HORA_MIN, DIAS_N = 15, 3  # n19
FORA_SHOW_S = 900.0  # n36
FORA_ORBITA_S, ORBITA_MIN = 1800.0, 3  # n49
USO_S = 3600.0  # n44


def _uptime(ctx: dict) -> float | None:
    if "uptime_s" in ctx:
        return ctx["uptime_s"]
    try:
        return float(UPTIME.read_text(encoding="ascii").split()[0])
    except (OSError, ValueError, IndexError):
        return None


def _ligou(ctx: dict) -> list[Disparo]:
    if ctx.get("_novas_ligou"):
        return []
    ctx["_novas_ligou"] = True
    ha = _uptime(ctx)
    return soltar(ctx, "n32", "o PC acabou de ligar") if ha is not None and ha < LIGOU_S else []


def _forno(snap: Any, ctx: dict, agora: float) -> list[Disparo]:
    """n7: GPU cheia sem jogo e sem Claude; uma vez por episódio."""
    gpu = getattr(snap, "gpu", None)
    livre = not snap.gaming and not ctx.get("claude")
    desde = ctx.setdefault("_novas_gpu", {})
    out: list[Disparo] = []
    for pct, segundos in GPU_FORNO:
        if gpu is None or gpu <= pct or not livre:
            desde.pop(pct, None)
        elif agora - desde.setdefault(pct, agora) >= segundos and not desde.get("dito"):
            desde["dito"] = True
            out = soltar(ctx, "n7", "placa de vídeo ocupada sem jogo")
    if len(desde) == 1:  # só sobrou o "dito": acabou o episódio
        desde.pop("dito", None)
    return out


def _total_gb(txt: str | None) -> float | None:
    """``"11.4/32G"`` → 32.0."""
    try:
        return float((txt or "").split("/")[1].rstrip("GgBb "))
    except (IndexError, ValueError):
        return None


def _ram(snap: Any, ctx: dict, agora: float) -> list[Disparo]:
    if ctx.get("_sistema_sufoco"):
        ctx["_novas_aperto"] = agora
    ram = getattr(snap, "ram", None)
    if ram is None:
        return []
    amostras = ctx.setdefault("_novas_ram", deque(maxlen=90))
    while amostras and agora - amostras[0][0] > RAM_S:
        amostras.popleft()
    queda = max((r for _, r in amostras), default=ram) - ram
    amostras.append((agora, ram))
    total = _total_gb(getattr(snap, "ram_txt", None))
    gb = queda * total / 100 if total else 0.0
    if queda < RAM_PONTOS and gb < RAM_GB:
        return []
    amostras.clear()
    if agora - ctx.get("_novas_aperto", -1e9) < ALERTA_S:
        return []
    return soltar(ctx, "n8", "a memória esvaziou", **({"gb": f"{gb:.1f}".replace(".", ",")} if gb else {}))


def _mesma_hora(dias: list, hoje: Any) -> bool:
    """Os últimos ``DIAS_N`` dias seguidos, até hoje, abrindo a até ``MESMA_HORA_MIN`` min um do outro."""
    por_dia = dict(dias)
    minutos = [por_dia.get(str(hoje - timedelta(days=i))) for i in range(DIAS_N)]
    return None not in minutos and max(minutos) - min(minutos) <= MESMA_HORA_MIN


def _jogo(anterior: Any, snap: Any, ctx: dict, agora: float) -> list[Disparo]:
    p = ctx.get("_novas_partida")
    if snap.gaming:
        if p is None:
            p = ctx["_novas_partida"] = {"t": agora, "soma": 0.0, "n": 0, "commit": False, "jogo": None}
        nome = getattr(snap, "jogo_nome", None)
        if nome and p["jogo"] is None:
            p["jogo"] = jogo = resumo(nome)
            d, m = quando(ctx), memoria(ctx)
            antes = [x for x in m.ler("horas", jogo, []) if x[0] != str(d.date())]
            m.por("horas", jogo, [*antes, [str(d.date()), d.hour * 60 + d.minute]][-DIAS_N:])
            m.gravar()
        if snap.fps:
            p["soma"], p["n"] = p["soma"] + snap.fps, p["n"] + 1
        head, era = getattr(snap, "git_head", None), getattr(anterior, "git_head", None)
        p["commit"] |= bool(head and era and head != era)
        return []
    if p is None:
        return []
    ctx["_novas_partida"] = None
    out: list[Disparo] = []
    m, jogo = memoria(ctx), p["jogo"]
    if jogo and p["n"] and agora - p["t"] >= PARTIDA_S:
        media, melhor = p["soma"] / p["n"], m.ler("fps", jogo)
        if melhor is None or media >= melhor + FPS_MAIS:
            m.por("fps", jogo, round(media, 1))
            if melhor is not None:
                out += soltar(ctx, "n18", "melhor média deste jogo", sub=jogo, fps=round(media))
    if jogo and _mesma_hora(m.ler("horas", jogo, []), quando(ctx).date()):
        out += soltar(ctx, "n19", "o mesmo jogo na mesma hora", sub=jogo)
    if p["commit"]:
        out += soltar(ctx, "n48", "commit com o jogo aberto")
    m.gravar()
    return out


def _volta(snap: Any, ctx: dict) -> list[Disparo]:
    fora, agora_fora = ctx.get("_novas_fora", 0.0), float(ctx.get("inatividade_s") or 0.0)
    ctx["_novas_fora"] = agora_fora
    toca = bool(getattr(getattr(snap, "track", None), "playing", False))
    if agora_fora >= FORA_SHOW_S:
        ctx["_novas_show"] = toca and ctx.get("_novas_show", True)  # tocou o tempo todo
    if agora_fora >= 60 or fora < FORA_SHOW_S:
        return []
    out: list[Disparo] = []
    if ctx.pop("_novas_show", False) and toca:
        out += soltar(ctx, "n36", "voltou com a música tocando")
    d, m = quando(ctx), memoria(ctx)
    if fora >= FORA_ORBITA_S and d.hour >= 5 and m.ler("volta", str(d.date())) is None:
        minuto = d.hour * 60 + d.minute
        m.por("volta", str(d.date()), minuto)
        ontem = m.ler("volta", str(d.date() - timedelta(days=1)))
        if ontem is not None and abs(minuto - ontem) <= ORBITA_MIN:
            erro = abs(minuto - ontem)
            out += soltar(ctx, "n49", "voltou na hora de ontem", **({"minutos": erro} if erro > 1 else {}))
        m.gravar()
    return out


def _relogio(ctx: dict, agora: float) -> list[Disparo]:
    if not presente(ctx):
        ctx["_novas_uso"] = None
        return []
    desde = ctx.get("_novas_uso")
    if desde is None:
        desde = ctx["_novas_uso"] = agora
    d = quando(ctx)
    marca = (d.date(), d.hour, d.minute)
    if ctx.get("_novas_minuto") == marca:  # as contas do relógio, uma vez por minuto
        return []
    ctx["_novas_minuto"] = marca
    out: list[Disparo] = []
    if d.hour == 6 and d.minute < 5:
        out += soltar(ctx, "n39", "ela acordou e ele já estava aqui")
    if d.hour == d.minute and 11 <= d.hour <= 19:
        out += soltar(ctx, "n3", "hora espelhada", hora=f"{d:%H:%M}")
    if d.hour == 12 and d.minute < 30:
        out += soltar(ctx, "n24", "meio-dia")
    if d.weekday() == 4 and d.hour == 18:
        out += soltar(ctx, "n25", "sexta às seis")
    if d.weekday() >= 5 and d.hour == 18 and ctx.get("codigo_hoje") is False and agora - desde >= USO_S:
        out += soltar(ctx, "n44", "fim de semana sem VS Code")
    return out


def detectar(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    """Os disparos do PC, do relógio e da volta neste tick."""
    if snap is None:
        return []
    agora = float(ctx.get("relogio") or 0.0)
    head, era = getattr(snap, "git_head", None), getattr(anterior, "git_head", None)
    if head and era and head != era:
        ctx["_novas_commit_em"] = agora  # o n23 lê (det_novas_eventos)
    return (_ligou(ctx) + _forno(snap, ctx, agora) + _ram(snap, ctx, agora)
            + _jogo(anterior, snap, ctx, agora) + _volta(snap, ctx) + _relogio(ctx, agora))

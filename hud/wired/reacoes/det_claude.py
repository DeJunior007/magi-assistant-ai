"""Detector `det_claude` (spec §5): 52, 53, 56, 75, 82, 90 · cond. C: 54, 55.
Dono: R1.5 (cond. C: R2.C).

- 52 (`claude` base, Claude passou a rodar) segue no ``fire`` antigo do ``Reactor``: não sai daqui.
- 53 `claude_terminou` (``fmt["dur_s"]``, roteiro de cena da V0.10): rodando → parado depois de
  ≥ 2 min rodando.
- Sinal ``ctx["claude_esperando"]`` (momento Esperando, causa de negativa): o último evento do hook
  foi ``notify``, ainda não veio outro (``stop``/``fail``) e não passou ``ESPERA_MAX_S``.
- 56 `claude`/`demorando`: rodando contínuo ≥ 15 min (1× por rodada).
- 90 `claude`/`pesado`: rodando ≥ 15 min com CPU ≥ 70% por ≥ 30 s (1× por rodada; no lugar do 56
  quando os dois valem no mesmo tick).
- 82 `claude`/`com_musica`: passou a valer Claude rodando **e** música tocando (1× por rodada).
- 75 `ideia`: HEAD do git mudou (``snap.git_head`` ou ``ctx["git_head"]``; o 1º visto só registra).
- 54 `claude_erro` / 55 `claude_espera` (sinal C, R2.C): ``snap.claude.last_event`` =
  ``(epoch, "fail"|"notify", proj)`` vindo do hook (``hud/tools/claude_hook.py``). Cada evento reage
  1× (``_claude_ev_t``) e só se tiver ≤ ``EVENTO_S`` pelo ``ctx["relogio"]``; ``stop`` não reage
  (o 53 já sai da transição rodando → parado). O ``fail`` só vira reação repetido (``ERRO_N`` no mesmo
  projeto em ``ERRO_S``): um comando com erro no meio do trabalho não é notícia.

Estado próprio no ``ctx`` (chaves ``_claude_*``): ``_claude_desde`` (monotônico do início da
rodada ou None), ``_claude_feitos`` (set do que já saiu nesta rodada), ``_claude_cpu_desde``
(início da CPU ≥ 70%), ``_claude_head`` (último HEAD visto), ``_claude_ev_t`` (epoch do último
evento de hook consumido), ``_claude_espera_t`` (epoch do ``notify`` em aberto ou None).

Com o hook novo instalado (``ctx["claude_ligado"]``, ``det_claude_codigo``) as reações v1 a v21 tomam o lugar
de 53, 54, 55, 56, 75 e 90, que mediam processo aberto; aqui ficam só a 82 e a causa "esperando".
"""

from __future__ import annotations

from typing import Any

from ..companhia.claude_sessoes import Estado
from .contratos import Disparo

TROCADAS = frozenset({"claude_terminou", "claude_erro", "claude_espera", "ideia"})  # as que o hook novo troca
TERMINOU_S = 120.0  # 53: rodou pelo menos isso
DEMORANDO_S = 15 * 60.0  # 56/90
CPU_PESADO = 70.0  # 90
CPU_PESADO_S = 30.0  # 90: CPU alta contínua
EVENTO_S = 120.0  # 54/55: evento do hook mais velho que isso é ignorado (ClaudeStats lê a cada 15 s)
ESPERA_MAX_S = 30 * 60.0  # esperando há mais que isso = o Pedro saiu, não é mais espera
ERRO_N, ERRO_S = 3, 10 * 60.0  # 54: um comando com erro é normal; 3 no mesmo projeto em 10 min, não
ERRO_DESCANSO_S = 30 * 60.0  # 54: depois de reagir, o projeto fica esse tempo sem contar
_POR_EVENTO = {"fail": "claude_erro", "notify": "claude_espera"}


def _rodando(snap: Any) -> bool:
    return (getattr(getattr(snap, "claude", None), "running", 0) or 0) > 0


def _musica(snap: Any) -> bool:
    t = getattr(snap, "track", None)
    return t is not None and bool(getattr(t, "playing", False))


def _head(snap: Any, ctx: dict) -> str | None:
    h = getattr(snap, "git_head", None)
    return h if h is not None else ctx.get("git_head")


def _hook(snap: Any, ctx: dict) -> list[Disparo]:
    ev = getattr(getattr(snap, "claude", None), "last_event", None)
    if not ev or len(ev) < 2:
        return []
    t, nome = ev[0], ev[1]
    if t == ctx.get("_claude_ev_t"):
        return []
    ctx["_claude_ev_t"] = t
    ctx["_claude_espera_t"] = t if nome == "notify" else None
    chave = _POR_EVENTO.get(nome)
    relogio = ctx.get("relogio")
    if chave is None or (relogio is not None and relogio - t > EVENTO_S):
        return []
    proj = ev[2] if len(ev) > 2 and ev[2] else "?"
    if nome == "fail" and not _erro_repetido(ctx, proj, float(t)):
        return []
    return [Disparo(chave, f"hook {nome} ({proj})", fmt={"proj": proj})]


def _erro_repetido(ctx: dict, proj: str, t: float) -> bool:
    """O ``ERRO_N``-ésimo erro de ``proj`` em ``ERRO_S`` (e fora do descanso)? Conta este."""
    erros, calado = ctx.setdefault("_claude_erros", {}), ctx.setdefault("_claude_erro_calado", {})
    if t < calado.get(proj, 0.0):
        return False
    erros[proj] = [x for x in erros.get(proj, []) if t - x <= ERRO_S] + [t]
    if len(erros[proj]) < ERRO_N:
        return False
    del erros[proj]
    calado[proj] = t + ERRO_DESCANSO_S
    return True


def _terminou(snap: Any, ctx: dict, agora: float) -> list[Disparo]:
    """Rodando → parado: ``claude_terminou`` com a duração (≥ ``TERMINOU_S``) e zera a rodada."""
    desde = ctx.get("_claude_desde")
    if _rodando(snap) or desde is None:
        return []
    ctx["_claude_desde"] = None
    ctx["_claude_cpu_desde"] = None
    ctx["_claude_feitos"] = set()
    dur = agora - desde
    if dur < TERMINOU_S:
        return []
    return [Disparo("claude_terminou", f"parou depois de {dur:.0f} s", fmt={"dur_s": dur})]


def _esperando(snap: Any, ctx: dict) -> None:
    """``ctx["claude_esperando"]`` deste tick (o ``Reactor`` remonta o ``ctx`` a cada tick)."""
    t = ctx.get("_claude_espera_t")
    relogio = ctx.get("relogio")
    if t is not None and relogio is not None and relogio - t > ESPERA_MAX_S:
        t = ctx["_claude_espera_t"] = None
    ctx["claude_esperando"] = t is not None


def detectar(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    """Compara o Snapshot ``anterior`` com ``snap`` e devolve os disparos deste tick."""
    out = _antigas(anterior, snap, ctx)
    if not ctx.get("claude_ligado"):
        return out
    ctx["claude_esperando"] = bool(ctx["claude_sessoes"].em(Estado.ESPERANDO))
    return [d for d in out if d.chave not in TROCADAS and d.variante not in ("demorando", "pesado")]


def _antigas(anterior: Any, snap: Any, ctx: dict) -> list[Disparo]:
    agora = float(ctx.get("agora", 0.0))
    out: list[Disparo] = _hook(snap, ctx)
    out += _terminou(snap, ctx, agora)
    _esperando(snap, ctx)

    head = _head(snap, ctx)
    if head is not None:
        visto = ctx.get("_claude_head")
        if visto is not None and head != visto:
            out.append(Disparo("ideia", f"HEAD {visto} → {head}", fmt={"head": head}))
        ctx["_claude_head"] = head
    if not _rodando(snap):
        return out

    desde = ctx.get("_claude_desde")
    if desde is None:
        desde = ctx["_claude_desde"] = agora
        ctx["_claude_feitos"] = set()
    feitos: set = ctx.setdefault("_claude_feitos", set())
    cpu = getattr(snap, "cpu", None)
    if cpu is not None and cpu >= CPU_PESADO:
        if ctx.get("_claude_cpu_desde") is None:
            ctx["_claude_cpu_desde"] = agora
    else:
        ctx["_claude_cpu_desde"] = None
    cpu_desde = ctx.get("_claude_cpu_desde")
    longo = agora - desde >= DEMORANDO_S

    if longo and "pesado" not in feitos and cpu_desde is not None and agora - cpu_desde >= CPU_PESADO_S:
        feitos.update(("pesado", "demorando"))
        out.append(Disparo("claude", f"rodando há {(agora - desde) / 60:.0f} min com CPU alta", "pesado"))
    elif longo and "demorando" not in feitos:
        feitos.add("demorando")
        out.append(Disparo("claude", f"rodando há {(agora - desde) / 60:.0f} min", "demorando"))

    junto_antes = anterior is not None and _rodando(anterior) and _musica(anterior)
    if "com_musica" not in feitos and _musica(snap) and not junto_antes:
        feitos.add("com_musica")
        out.append(Disparo("claude", "Claude rodando com música", "com_musica"))
    return out

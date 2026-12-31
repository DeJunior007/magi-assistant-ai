#!/usr/bin/env python3
"""Eventos falsos do Claude Code, para ver as reações v1 a v21 sem instalar hook nem gastar cota.

    python3 hud/tools/claude_falso.py mandar pergunta --arquivo /tmp/ev.jsonl   (passa pelo hook de verdade)
    python3 hud/tools/claude_falso.py dia                                       (um dia cheio: quantas saem)

``mandar`` escreve onde ``--arquivo`` disser; apontando para o arquivo do hook, a Condessa do HUD reage.
``dia`` não escreve nada fora de uma pasta temporária.
"""

from __future__ import annotations

import argparse
import io
import json
import random
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(Path(__file__).resolve().parent)]

import claude_hook  # noqa: E402


def _bash(cmd: str, saida: str = "", falhou: bool = False) -> dict:
    d = {"tool_name": "Bash", "tool_input": {"command": cmd}}
    return ({**d, "hook_event_name": "PostToolUseFailure", "error": f"Exit code 1\n{saida}"} if falhou
            else {**d, "hook_event_name": "PostToolUse", "tool_response": {"stdout": saida, "stderr": ""}})


#: nome → o JSON que o Claude Code mandaria (os textos existem para provar que não são gravados)
CASOS: dict[str, dict] = {
    "pedido": {"hook_event_name": "UserPromptSubmit", "prompt": "TEXTO SECRETO"},
    "fim": {"hook_event_name": "Stop", "last_assistant_message": "TEXTO SECRETO", "background_tasks": []},
    "limite": {"hook_event_name": "StopFailure", "error": "rate_limit", "error_details": "TEXTO SECRETO"},
    "pergunta": {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion",
                 "tool_input": {"questions": ["TEXTO SECRETO"]}},
    "resposta": {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion",
                 "tool_response": "TEXTO SECRETO"},
    "permissao": {"hook_event_name": "Notification", "notification_type": "permission_prompt",
                  "message": "TEXTO SECRETO"},
    "agente": {"hook_event_name": "SubagentStart", "agent_type": "general-purpose"},
    "agente-fim": {"hook_event_name": "SubagentStop", "last_assistant_message": "TEXTO SECRETO"},
    "vermelho": _bash("pytest -q # TEXTO SECRETO", "3 failed, 2 passed", True),
    "verde": _bash("pytest -q # TEXTO SECRETO", "5 passed in 0.1s"),
    "commit": _bash('git commit -m "TEXTO SECRETO"', "[main abc1234] TEXTO SECRETO"),
    "push": _bash("git push origin main", "   abc1234..def5678  main -> main"),
    "deploy": _bash("npm run deploy", "ok"),
}


def mandar(caso: str, arquivo: Path, agora: float | None = None, sessao: str = "falsa",
           pasta: str = "/tmp/projeto-falso", **extra) -> None:
    dados = {"session_id": sessao, "cwd": pasta, **CASOS[caso], **extra}
    claude_hook.main([], io.StringIO(json.dumps(dados)), arquivo, agora)


def roteiro(inicio: float, rng: random.Random, fins: int = 220, equipe: int = 7) -> list[tuple]:
    """``[(quando, caso, sessão, pasta, extra)]`` de um dia cheio: ``fins`` pedidos em 8 sessões entre
    8h e 1h, com as durações do levantamento (metade abaixo de 100 s, 1 em 3 acima de 5 min), perguntas, uma
    equipe de ``equipe`` agentes a cada 25 pedidos, testes, commits e um limite."""
    linha, livre = [], [inicio + 8 * 3600 + 300 * i for i in range(8)]
    fim_do_dia = inicio + 25 * 3600
    for i in range(fins):
        k = min(range(8), key=livre.__getitem__)
        s, pasta = f"s{k}", f"/tmp/projeto-{k % 5}"
        t = livre[k]
        dur = min(3600.0, rng.lognormvariate(4.6, 1.75))
        linha.append((t, "pedido", s, pasta, {}))
        if rng.random() < 0.06:  # pergunta: mediana de 2 min para responder
            espera = min(900.0, rng.lognormvariate(4.8, 0.9))
            linha += [(t + dur * 0.4, "pergunta", s, pasta, {}),
                      (t + dur * 0.4 + espera, "resposta", s, pasta, {})]
            dur += espera
        if i % 25 == 10:
            dur = max(dur, 1500.0)
            for a in range(equipe):
                ag = {"agent_id": f"a{i}-{a}"}
                linha += [(t + 20 + 10 * a, "agente", s, pasta, ag),
                          (t + 20 + 10 * a + rng.uniform(300, dur - 150), "agente-fim", s, pasta, ag)]
        for _ in range(rng.randint(0, 3)):
            caso = rng.choice(("vermelho", "verde", "verde", "commit"))
            linha.append((t + dur * rng.random(), caso, s, pasta, {}))
        if i in (60, 150):
            linha.append((t + dur * 0.9, "push", s, pasta, {}))
        if i == 100:
            linha.append((t + dur * 0.8, "deploy", s, pasta, {}))
        linha.append((t + dur, "limite" if i == 130 else "fim", s, pasta, {}))
        livre[k] = t + dur + rng.expovariate(1 / max(60.0, (fim_do_dia - t) * 8 / (fins - i) - 560))
    return sorted(linha, key=lambda x: x[0])


def simular(fins: int = 220, equipe: int = 7, semente: int = 7, passo: float = 1.0):
    """O dia inteiro pelo hook, pela fila e pelo detector de verdade; devolve ``(disparos, linhas, fora)``."""
    from hud.wired.companhia.claude_projetos import Projetos
    from hud.wired.data import ClaudeStats
    from hud.wired.reacoes import det_claude_codigo as det

    inicio = time.mktime(time.strptime("2030-03-05", "%Y-%m-%d"))
    rng = random.Random(semente)
    plano = roteiro(inicio, rng, fins, equipe)
    saidas: list[tuple[float, object]] = []
    with tempfile.TemporaryDirectory() as tmp:
        arq = Path(tmp) / "ev.jsonl"
        st = ClaudeStats(events_file=arq)
        st.events()
        ctx = {"_claude_vigia": det.Vigia(Projetos(Path(tmp) / "nada.toml"), Path(tmp) / "vida.json")}
        almoco, volta = inicio + 12.5 * 3600, inicio + 13.4 * 3600
        t, i, fim = inicio + 8 * 3600 - 60, 0, plano[-1][0] + 3600
        while t < fim:
            while i < len(plano) and plano[i][0] <= t:
                q, caso, s, pasta, extra = plano[i]
                mandar(caso, arq, q, s, pasta, **extra)
                i += 1
            st.events()
            h = time.localtime(t).tm_hour
            ctx.update(relogio=t, agora=t, inatividade_s=t - almoco if almoco <= t < volta else 5.0,
                       madrugada=h >= 22 or h < 4)
            snap = SimpleNamespace(claude=st.view)
            saidas += [(t, d) for d in det.detectar(None, snap, ctx)]
            t += passo
        linhas = arq.read_text(encoding="utf-8")
        from hud.wired import gravador
        gravador.esperar()
    return saidas, linhas, (almoco, volta)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="modo", required=True)
    m = sub.add_parser("mandar")
    m.add_argument("caso", choices=sorted(CASOS))
    m.add_argument("--arquivo", type=Path, required=True)
    m.add_argument("--sessao", default="falsa")
    m.add_argument("--ha", type=float, default=0.0, help="o evento aconteceu há N segundos")
    d = sub.add_parser("dia")
    d.add_argument("--fins", type=int, default=220)
    d.add_argument("--agentes", type=int, default=7)
    d.add_argument("--semente", type=int, default=7)
    a = ap.parse_args()
    if a.modo == "mandar":
        mandar(a.caso, a.arquivo, time.time() - a.ha, a.sessao)
        return 0
    saidas, linhas, _ = simular(a.fins, a.agentes, a.semente)
    falas = Counter(x.chave for _, x in saidas if x.fmt["fala"])
    gestos = Counter(x.chave for _, x in saidas)
    print(f"{linhas.count(chr(10))} eventos, {len(linhas) / 1024:.0f} KB: "
          f"{sum(gestos.values())} gestos, {sum(falas.values())} com fala")
    for k in sorted(gestos, key=lambda k: int(k[1:])):
        print(f"  {k:4} {gestos[k]:3} gestos {falas[k]:3} falas")
    return 0


if __name__ == "__main__":
    sys.exit(main())

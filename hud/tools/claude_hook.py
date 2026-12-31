#!/usr/bin/env python3
"""Hook do Claude Code para as reações da Condessa. Só biblioteca padrão, ~15 ms com ``python3 -S -E``.

    python3 -S -E hud/tools/claude_hook.py            (JSON do hook no stdin; o evento vem dele)
    python3 hud/tools/claude_hook.py fail|notify|stop (instalação antiga, continua valendo)

Acrescenta 1 linha em ``~/.cache/magi/claude-events.jsonl`` (gira em 1 MB; o antigo vira ``.1``):
``{"t": epoch, "ev": evento, "proj": pasta, "s": sessão, ...}``. Campo sem valor não é gravado.

- ``ev``: ``prompt``, ``stop``, ``limite``, ``caiu`` (outro erro da API), ``parou`` (Esc), ``fim`` (a sessão
  fechou), ``pergunta``, ``notify`` (permissão), ``segue`` (respondido), ``agente+``, ``agente-``, ``ok`` e
  ``fail`` (comando), ``volta`` (a cota voltou e ele retomou sozinho).
- ``s`` e ``ag``: sessão e agente, só um hash curto. ``bg``: agentes ainda em segundo plano no ``stop``.
- ``cl``: classe do comando (``teste``, ``build``, ``deploy``, ``commit``, ``push``, ``outro``); ``main``:
  push na principal.

O texto do pedido, da resposta, do comando e do erro é lido, classificado e jogado fora: nunca é gravado.
Na dúvida sobre ter dado certo (``| tail`` esconde o resultado), não grava. Defensivo: JSON ausente ou
quebrado não é erro, nada sai no stdout e o código é sempre 0.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import zlib

EVENTS_FILE = os.path.expanduser("~/.cache/magi/claude-events.jsonl")
MAX_BYTES = 1024 * 1024  # gira em 1 MB
NOME_MAX = 60
SAIDA_MAX = 4000  # o fim da saída do comando que é olhado
# argumento da instalação antiga → evento, para quando o ``hook_event_name`` faltar
_POR_ARG = {"fail": "PostToolUseFailure", "notify": "Notification", "stop": "Stop"}
_FIXOS = {"Stop": "stop", "Interrupt": "parou", "SessionEnd": "fim", "SubagentStart": "agente+",
          "SubagentStop": "agente-"}
_AVISOS = {"permission_prompt": "notify", "agent_needs_input": "notify", "elicitation_dialog": "notify",
           "elicitation_url_dialog": "notify", "elicitation_complete": "segue",
           "elicitation_response": "segue", "quota_auto_resume_fired": "volta"}
_AGENTES = ("subagent", "workflow", "teammate")

# ---------------------------------------------------------------- classe do comando

_ENTRE_ASPAS = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", re.S)
_HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?.*?^\s*\1\s*$", re.S | re.M)
_SO_LE = re.compile(r"^\s*(?:\w+=\S+\s+)*(?:echo|printf|grep|rg|cat|sed|awk|ls|head|tail|find|man|which|less|"
                    r"wc|diff|type|file)\b")
_GIT = r"\bgit(?:\s+-[Cc]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+"
_RODA = r"(?:npm|pnpm|yarn|bun|make|just|task|composer)(?:\s+run)?\s+(?:-\S+\s+)*"
_CLASSES = (
    ("push", re.compile(_GIT + r"push\b")),
    ("commit", re.compile(_GIT + r"commit\b")),
    ("deploy", re.compile(
        r"\bdocker\s+stack\s+deploy\b|\bkubectl\s+(?:apply|rollout\s+restart|set\s+image)\b"
        r"|\bhelm\s+(?:upgrade|install)\b|\b(?:vercel|netlify)\b.*--prod\b|\b(?:fly|flyctl|firebase|sls|"
        r"serverless|cdk|kamal|copilot|wrangler(?:\s+pages)?|gcloud\s+(?:run|app|functions))\s+deploy\b"
        r"|\bwrangler\s+publish\b|\bterraform\s+apply\b|\brailway\s+up\b|\beas\s+(?:submit|update)\b"
        r"|\bcap\s+production\b|\bansible-playbook\b|\bgit\s+push\s+(?:heroku|dokku)\b"
        r"|\b" + _RODA + r"deploy\b|(?:^|[\s/])deploy(?:[-_.]\w+)*\.sh\b"
        r"|\bdocker[ -]compose\b.*\bprod\w*\b.*\bup\b")),
    ("teste", re.compile(
        r"(?:^|[\s/])(?:pytest|py\.test|vitest|jest|mocha|phpunit|pest|rspec|ctest|tox|nox)(?:\s|$)"
        r"|\b(?:go|cargo|dotnet|mvn|gradle|gradlew|flutter|deno|swift|artisan|playwright|cypress|mix)\s+(?:run\s+)?"
        r"test\b|\bcypress\s+run\b|-m\s+unittest\b|\b" + _RODA + r"(?:test|e2e)\b")),
    ("build", re.compile(
        r"\b(?:cargo|go|docker|gradle|gradlew|flutter|dotnet|vite|next|eas|swift)\s+(?:buildx\s+)?build\b"
        r"|\bdocker[ -]compose\b.*\sbuild\b|\bmvn\s+(?:package|install)\b|(?:^|\s)tsc(?:\s|$)"
        r"|\b" + _RODA + r"build\b|\bcmake\s+--build\b")),
)
_REMOTO = re.compile(r"\bdocker[ -]compose\b.*\bup\b|\bdocker\s+(?:service\s+update|stack\s+deploy)\b"
                     r"|\bsystemctl\s+(?:--user\s+)?restart\b|deploy(?:[-_.]\w+)*\.sh\b|\bkubectl\s+apply\b")
_ENSAIO = re.compile(r"\s(?:--dry-run\S*|--help|--version|--collect-only|--listTests|-h)(?:\s|$)")
_RUIM = re.compile(r"\b[1-9]\d* (?:failed|failing|failures?|errors?)\b|^FAILED\b|\bFAILURES!|"
                   r"test result: FAILED|\bno tests ran\b", re.M | re.I)
_BOM = re.compile(r"\b[1-9]\d* (?:passed|passing)\b|^OK\b|test result: ok|^ok\s+\S+\s+[\d.]+s", re.M | re.I)
_DEU_ERRO = re.compile(r"^\s*(?:fatal|error|npm ERR!)|\[(?:remote )?rejected\]|^Error\b", re.M | re.I)
_COMMITOU = re.compile(r"^\[[^\]\n]+ [0-9a-f]{7,}\]", re.M)
_EMPURROU = re.compile(r"^\s*[ +*]?\s*\S+(?:\.\.\S+|\s+branch\])\s+\S+\s+->\s+\S+", re.M)


def _trechos(cmd: str) -> list[tuple[str, str, str]]:
    """O comando em pedaços ``(sem aspas, cru, separador que vem depois)``; o que está entre aspas (mensagem
    de commit, texto procurado) não conta como comando."""
    cmd = _HEREDOC.sub(" ", cmd).replace("\\\n", " ")
    guardados: list[str] = []

    def esconder(m):
        guardados.append(m.group(0))
        return f"\0{len(guardados) - 1}\0"

    partes = re.split(r"(&&|\|\||;|\||\n)", _ENTRE_ASPAS.sub(esconder, cmd))
    saida = []
    for i in range(0, len(partes), 2):
        nu = partes[i]
        cru = re.sub(r"\0(\d+)\0", lambda m: guardados[int(m.group(1))], nu)
        saida.append((re.sub(r"\0\d+\0", "''", nu), cru, partes[i + 1] if i + 1 < len(partes) else ""))
    return saida


def classes(cmd: str) -> list[tuple[str, bool]]:
    """``[(classe, escondido)]`` na ordem do comando; ``escondido`` = o código de saída não é o dele (vem um
    ``|``, ``;`` ou ``||`` depois)."""
    trechos, achadas = _trechos(cmd), []
    for i, (nu, cru, _) in enumerate(trechos):
        if _SO_LE.match(nu) or _ENSAIO.search(nu + " "):
            continue
        if re.match(r"\s*(?:\w+=\S+\s+)*ssh\s", nu):
            nome = "deploy" if _REMOTO.search(cru) else None
        else:
            nome = next((n for n, r in _CLASSES if r.search(nu)), None)
        if nome and nome not in [n for n, _ in achadas]:
            resto = [sep for *_, sep in trechos[i:-1] if sep]
            achadas.append((nome, any(s != "&&" for s in resto) and "pipefail" not in cmd))
    return achadas


def _texto(resp) -> str:
    if isinstance(resp, dict):
        resp = "\n".join(str(resp.get(k) or "")[-SAIDA_MAX:] for k in ("stdout", "stderr"))
    return resp[-2 * SAIDA_MAX:] if isinstance(resp, str) else ""


def _falhou(resp) -> bool:
    """A resposta da ferramenta (``tool_response``) indica erro? Na dúvida, não."""
    if isinstance(resp, dict):
        if resp.get("is_error") is True or resp.get("error"):
            return True
        return any(isinstance(resp.get(k), int) and not isinstance(resp[k], bool) and resp[k] != 0
                   for k in ("exit_code", "exitCode", "returncode", "code"))
    return isinstance(resp, str) and resp.lstrip().lower().startswith("error")


def resultado(cmd: str, resp, falhou: bool) -> tuple[str, list[str]] | None:
    """``("ok"|"fail", classes)`` de um comando, ou ``None`` = não dá para saber."""
    achadas, saida = classes(cmd), _texto(resp)
    nomes = [n for n, _ in achadas]
    if "teste" in nomes and _RUIM.search(saida):
        return "fail", ["teste"]
    if falhou:  # de vários, não se sabe qual caiu
        return "fail", nomes if len(nomes) == 1 else ["outro"]
    if not nomes:
        return "ok", ["outro"]
    certos = []
    for nome, escondido in achadas:
        if nome == "push" and "Everything up-to-date" in saida:
            continue
        prova = {"teste": _BOM, "commit": _COMMITOU, "push": _EMPURROU}.get(nome)
        if not escondido or (prova is not None and prova.search(saida) and not _DEU_ERRO.search(saida)):
            certos.append(nome)
    return ("ok", certos) if certos else None


# ---------------------------------------------------------------- projeto e ramo

def _ler(caminho: str) -> str:
    try:
        with open(caminho, encoding="utf-8", errors="replace") as f:
            return f.read(4096)
    except OSError:
        return ""


def raiz_git(pasta: str) -> tuple[str, str] | None:
    """``(pasta do repositório principal, pasta do .git desta árvore)``: um worktree conta como o projeto."""
    for _ in range(12):
        git = os.path.join(pasta, ".git")
        if os.path.isdir(git):
            return pasta, git
        if os.path.isfile(git):
            alvo = os.path.join(pasta, _ler(git).partition("gitdir:")[2].strip())
            dono, meio, _resto = alvo.partition("/.git/worktrees/")
            return (dono if meio else pasta), alvo
        acima = os.path.dirname(pasta)
        if acima == pasta:
            break
        pasta = acima
    return None


def _pasta(dados: dict, cmd: str = "") -> str:
    cwd = dados.get("cwd")
    cwd = cwd if isinstance(cwd, str) and cwd else os.getcwd()
    m = (re.search(r"\bgit\s+-C\s+['\"]?([^\s'\"]+)", cmd)
         or re.match(r"\s*cd\s+['\"]?([^\s'\";&|]+)['\"]?\s*(?:&&|;|\n)", cmd))
    if m:
        cwd = os.path.join(cwd, os.path.expanduser(m.group(1)))
    return os.path.normpath(cwd)


def na_principal(cmd: str, git: str | None) -> bool:
    """O push vai para a ``main``/``master``? Pelo destino escrito no comando ou, sem ele, pelo ramo atual."""
    trecho = next((nu for nu, _, _ in _trechos(cmd) if _CLASSES[0][1].search(nu)), "")
    args = [a for a in re.split(r"\bpush\b", trecho, maxsplit=1)[-1].split() if not a.startswith("-")]
    if re.search(r"\s(?:--delete|-d|--tags)(?:\s|$)", trecho + " "):
        return False
    destinos = [a.rpartition(":")[2].removeprefix("refs/heads/").lstrip("+") for a in args[1:]]
    if destinos and "HEAD" not in destinos:
        return any(d in ("main", "master") for d in destinos)
    return bool(git) and _ler(os.path.join(git, "HEAD")).strip() in ("ref: refs/heads/main",
                                                                      "ref: refs/heads/master")


# ---------------------------------------------------------------- evento

def _curto(v) -> str | None:
    return f"{zlib.crc32(v.encode()):08x}" if isinstance(v, str) and v else None


def _hook(arg: str | None, dados: dict) -> str:
    hook = dados.get("hook_event_name")
    return hook if isinstance(hook, str) and hook else _POR_ARG.get(arg or "", "")


def evento(arg: str | None, dados: dict) -> dict | None:
    """A linha a gravar, sem a hora (``None`` = nada a gravar)."""
    hook, extra, cmd = _hook(arg, dados), {}, ""
    ev = _FIXOS.get(hook)
    ferramenta = dados.get("tool_name")
    entrada = dados.get("tool_input") if isinstance(dados.get("tool_input"), dict) else {}
    if hook == "UserPromptSubmit":  # o aviso de um agente que acabou também chega como pedido
        aviso = str(dados.get("prompt") or "").lstrip().startswith("<task-notification")
        ev = "segue" if aviso else "prompt"
    elif hook == "StopFailure":
        ev = "limite" if dados.get("error") == "rate_limit" else "caiu"
    elif hook == "Notification":
        tipo = dados.get("notification_type")
        ev = _AVISOS.get(tipo) if isinstance(tipo, str) else "notify"
    elif hook == "PreToolUse":
        ev = "pergunta" if ferramenta == "AskUserQuestion" else None
    elif hook in ("PostToolUse", "PostToolUseFailure"):
        cmd = entrada.get("command") if isinstance(entrada.get("command"), str) else ""
        resp = dados.get("tool_response", dados.get("error"))
        falhou = hook == "PostToolUseFailure" or _falhou(resp)
        r = resp if isinstance(resp, dict) else {}
        if ferramenta == "AskUserQuestion":
            ev = "segue"
        elif (dados.get("is_interrupt") is True or entrada.get("run_in_background") is True
              or r.get("interrupted") is True or r.get("backgroundTaskId")):
            ev = None  # não acabou: não há resultado
        elif cmd:
            ev, extra["cl"] = resultado(cmd, resp, falhou) or (None, None)
        else:
            ev = "fail" if falhou else None
    if ev is None:
        return None
    fundo = dados.get("background_tasks")
    if ev in ("stop", "agente-") and isinstance(fundo, list):
        extra["bg"] = sum(isinstance(b, dict) and b.get("type") in _AGENTES for b in fundo)
    pasta = _pasta(dados, cmd)
    repo = raiz_git(pasta)
    if ev == "ok" and "push" in extra["cl"] and na_principal(cmd, repo and repo[1]):
        extra["main"] = 1
    linha = {"ev": ev, "proj": (os.path.basename(repo[0] if repo else pasta) or pasta)[:NOME_MAX],
             "s": _curto(dados.get("session_id")), "ag": _curto(dados.get("agent_id")), **extra}
    return {k: v for k, v in linha.items() if v is not None}


def gravar(linha: dict, caminho=None, max_bytes: int = MAX_BYTES) -> None:
    caminho = os.fspath(caminho or EVENTS_FILE)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    try:
        if os.stat(caminho).st_size >= max_bytes:
            os.replace(caminho, caminho + ".1")
    except FileNotFoundError:
        pass
    fd = os.open(caminho, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:  # uma escrita só: sessões ao mesmo tempo não misturam as linhas
        os.write(fd, (json.dumps(linha, ensure_ascii=False) + "\n").encode())
    finally:
        os.close(fd)


def main(argv=None, stdin=None, caminho=None, agora: float | None = None) -> int:
    try:
        argv = sys.argv[1:] if argv is None else argv
        try:
            dados = json.loads((sys.stdin if stdin is None else stdin).read() or "{}")
        except (ValueError, OSError, AttributeError):
            dados = {}
        linha = evento(argv[0] if argv else None, dados if isinstance(dados, dict) else {})
        if linha is not None:
            gravar({"t": round(time.time() if agora is None else agora, 3), **linha}, caminho)
    except Exception:  # noqa: BLE001 - hook nunca quebra o Claude Code
        pass
    return 0


if __name__ == "__main__":
    main()
    sys.exit(0)

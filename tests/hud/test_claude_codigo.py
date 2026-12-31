"""condessa-companhia v1 a v21: o hook, a fila, o estado por sessão e cada reação com o seu limite."""

import importlib.util
import json
import random
import subprocess
import time
import tomllib
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

from hud.wired.companhia import claude_ci
from hud.wired.companhia.claude_projetos import Projetos, dizivel, ler_nota
from hud.wired.companhia.claude_sessoes import Estado, Evento, Sessoes, ler
from hud.wired.data import ClaudeStats
from hud.wired.reacoes import catalogo, det_claude
from hud.wired.reacoes import det_claude_codigo as det

RAIZ = Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("claude_falso", RAIZ / "hud" / "tools" / "claude_falso.py")
falso = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(falso)
hook = falso.claude_hook


def as_(h, m=0, dia=5):
    return time.mktime((2030, 3, dia, h, m, 0, 0, 0, -1))


class Dia:
    """O detector com relógio de mentira: ``ev`` põe um evento, ``ate`` anda de segundo em segundo."""

    def __init__(self, tmp_path, inicio=None, config=""):
        self.t, self.n, self.eventos, self.saiu = inicio or as_(14), 0, [], []
        self.parado, self.jogo, self.janela = 0.0, False, None
        arq = tmp_path / "projetos.toml"
        arq.write_text(config, encoding="utf-8")
        self.memo = tmp_path / "vida.json"
        self.ctx = {"_claude_vigia": det.Vigia(Projetos(arq), self.memo)}
        self.v = self.ctx["_claude_vigia"]

    def ev(self, nome, s="a", proj="p", cl=(), t=None, **k):
        self.n += 1
        self.eventos.append(Evento(self.n, self.t if t is None else t, nome, proj, s, cl=tuple(cl), **k))
        return self

    def tick(self):
        self.ctx.update(relogio=self.t, agora=self.t, inatividade_s=self.parado, jogo=self.jogo,
                        madrugada=time.localtime(self.t).tm_hour in (22, 23, 0, 1, 2, 3))
        snap = SimpleNamespace(claude=SimpleNamespace(eventos=tuple(self.eventos), running=1, last_event=None,
                                                      window_end_t=self.janela))
        self.saiu += [(self.t, d) for d in det.detectar(None, snap, self.ctx)]

    def anda(self, s, parado=None):
        for _ in range(int(s)):
            self.t += 1
            if parado is not None:
                self.parado = parado if parado == 0 else self.parado + 1
            self.tick()
        return self

    def de(self, chave):
        return [d for _, d in self.saiu if d.chave == chave]

    def variantes(self, chave):
        return [d.variante for d in self.de(chave)]


@pytest.fixture
def d(tmp_path):
    x = Dia(tmp_path)
    for nome in ("v16", "v13p"):  # o dia já começou
        x.v._marcar(f"{nome}#0", x.t - 3600)
    return x


# ---------------------------------------------------------------- hook


def _gravou(tmp_path, dados):
    arq = tmp_path / "h.jsonl"
    arq.unlink(missing_ok=True)
    hook.main([], __import__("io").StringIO(json.dumps(dados)), arq, 5.0)
    return json.loads(arq.read_text()) if arq.exists() else None


def test_hook_nunca_grava_texto(tmp_path):
    arq = tmp_path / "ev.jsonl"
    for caso in falso.CASOS:
        falso.mandar(caso, arq, 1.0, "0a1b2c3d-sessao-inteira")
    texto = arq.read_text()
    assert texto.count("\n") == len(falso.CASOS)
    assert "SECRETO" not in texto and "0a1b2c3d" not in texto and "/tmp" not in texto
    assert max(map(len, texto.splitlines())) < 200
    assert set().union(*(json.loads(x) for x in texto.splitlines())) <= {"t", "ev", "proj", "s", "ag", "cl",
                                                                          "bg", "main"}


@pytest.mark.parametrize(("cmd", "esperado"), [
    ("pytest -q", ["teste"]), ("cd /x && npm run test:unit", ["teste"]), ("python -m pytest a", ["teste"]),
    ('git commit -m "fix deploy e pytest"', ["commit"]), ("git -C /x push origin main", ["push"]),
    ("git add . && git commit -m x && git push", ["commit", "push"]), ("grep -rn 'git push' .", []),
    ("cat pytest.ini", []), ("npm run build", ["build"]), ("vercel --prod", ["deploy"]),
    ("ssh no 'cd app && docker compose up -d'", ["deploy"]), ("ssh no uptime", []),
    ("docker compose up -d", []), ("kubectl apply -f x.yml", ["deploy"]), ("kubectl get pods", []),
    ("git push --dry-run", []), ("terraform plan", []), ("./deploy.sh", ["deploy"]),
    ("git commit -F - <<'EOF'\nrodar npm run deploy\nEOF", ["commit"]),
])
def test_hook_classe_do_comando(cmd, esperado):
    assert [n for n, _ in hook.classes(cmd)] == esperado


def test_hook_so_diz_que_passou_quando_sabe():
    r = hook.resultado
    assert r("pytest | tail -3", {"stdout": "5 passed in 1s"}, False) == ("ok", ["teste"])
    assert r("pytest | tail -3", {"stdout": "2 failed, 5 passed"}, False) == ("fail", ["teste"])
    assert r("pytest | tail -3", {"stdout": "..."}, False) is None
    assert r("npm run deploy | tail", {"stdout": "tudo"}, False) is None
    assert r("npm run deploy", {"stdout": "tudo"}, False) == ("ok", ["deploy"])
    assert r("git push", {"stderr": "Everything up-to-date"}, False) is None
    assert r("npm test && git commit -m x", {}, True) == ("fail", ["outro"])  # qual dos dois?


def test_hook_eventos_e_o_que_ignora(tmp_path):
    def ev(**k):
        g = _gravou(tmp_path, {"cwd": "/tmp/p", **k})
        return g and g["ev"]

    assert ev(hook_event_name="Notification", notification_type="idle_prompt") is None  # não é pergunta
    assert ev(hook_event_name="Notification", notification_type="quota_auto_resume_fired") == "volta"
    assert ev(hook_event_name="UserPromptSubmit", prompt="<task-notification>x") == "segue"
    assert ev(hook_event_name="StopFailure", error="server_error") == "caiu"
    assert ev(hook_event_name="PreToolUse", tool_name="Bash") is None
    assert ev(hook_event_name="PostToolUse", tool_name="Bash", tool_input={
        "command": "pytest", "run_in_background": True}, tool_response={}) is None
    g = _gravou(tmp_path, {"hook_event_name": "Stop", "cwd": "/tmp/p", "background_tasks": [
        {"type": "subagent"}, {"type": "shell"}]})
    assert g["bg"] == 1


def test_hook_worktree_conta_como_o_projeto_e_push_na_main(tmp_path):
    repo, wt = tmp_path / "casa", tmp_path / "wt" / "galho"
    (repo / ".git" / "worktrees" / "galho").mkdir(parents=True)
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (repo / ".git" / "worktrees" / "galho" / "HEAD").write_text("ref: refs/heads/x\n")
    wt.mkdir(parents=True)
    (wt / ".git").write_text(f"gitdir: {repo}/.git/worktrees/galho\n")

    def push(cmd, cwd):
        return _gravou(tmp_path, {"cwd": str(cwd), **falso._bash(cmd, "  abc..def  x -> x")})

    assert push("git push", repo)["main"] == 1
    assert push("git push", wt)["proj"] == "casa" and "main" not in push("git push", wt)
    assert push("git push origin HEAD:main", wt)["main"] == 1
    assert "main" not in push("git push -u origin x", repo)
    assert "main" not in push("git push --tags", repo)


# ---------------------------------------------------------------- fila


def test_fila_nao_perde_evento_e_o_passado_so_monta_o_estado(tmp_path):
    arq = tmp_path / "ev.jsonl"
    agora = time.time()
    falso.mandar("pedido", arq, agora - 600, "x")
    falso.mandar("pedido", arq, agora - 3 * 86400, "velha")
    st = ClaudeStats(events_file=arq)
    assert st.events() is None and [e.ev for e in st.view.eventos] == ["prompt"]
    for i in range(50):
        falso.mandar("pergunta" if i % 2 else "fim", arq, agora + i, f"s{i}")
    st.events()
    assert len(st.view.eventos) == 51 and [e.n for e in st.view.eventos] == list(range(1, 52))
    antes = st.view
    st.events()
    assert st.view is antes  # nada novo: nem troca a referência


def test_push_novo_acorda_a_ci(tmp_path):
    arq, vistos = tmp_path / "ev.jsonl", []
    falso.mandar("push", arq, time.time())
    st = ClaudeStats(events_file=arq)
    st.ci = SimpleNamespace(empurrou=lambda proj, t: vistos.append(proj))
    st.events()
    assert not vistos  # o de antes de abrir, não
    falso.mandar("push", arq, time.time())
    st.events()
    assert vistos == ["projeto-falso"]
    st._ci_acabou("projeto-falso", "quebrou")
    assert (st.view.eventos[-1].ev, st.view.eventos[-1].cl) == ("ci", ("quebrou",))


# ---------------------------------------------------------------- estado


def test_estado_por_sessao():
    s = Sessoes()

    def ap(ev, t, quem="a", **k):
        return s.aplicar(Evento(0, t, ev, "p", quem, **k))

    ap("prompt", 0)
    ap("prompt", 5, "b")
    ap("agente+", 10, ag="1")
    ap("agente+", 11, ag="2")
    assert s.agentes() == 2 and s.resumo(100).trabalhando == 2 and s.resumo(100).mais_velho_s == 100
    ap("pergunta", 20)
    ap("ok", 25, ag="1")  # o agente segue trabalhando; a pergunta continua aberta
    assert s.por_id["a"].estado == Estado.ESPERANDO and s.por_id["a"].ha(50) == 30
    assert ap("stop", 21, "b").dur_s == 16  # o fim de uma não mexe na outra
    assert s.por_id["a"].estado == Estado.ESPERANDO
    ap("segue", 60)
    assert ap("stop", 70, bg=2) is None and s.por_id["a"].estado == Estado.TRABALHANDO
    ap("agente-", 80, ag="1", bg=1)
    ap("agente-", 90, ag="2", bg=0)
    assert s.passar(100) == []  # espera o Claude retomar
    fim, = s.passar(200)
    assert fim.dur_s == 90 and s.por_id["a"].estado == Estado.TERMINOU
    ap("limite", 300)
    assert s.por_id["a"].estado == Estado.LIMITE
    ap("fim", 301)
    assert "a" not in s.por_id


def test_agente_que_morre_calado_some():
    s = Sessoes()
    s.aplicar(Evento(0, 0, "agente+", "p", "a", ag="1"))
    s.passar(91 * 60)
    assert s.agentes() == 0


def test_ler_linha_quebrada():
    assert ler("lixo") is None and ler('{"t": 1, "ev": "???"}') is None and ler("[1]") is None


# ---------------------------------------------------------------- v1 a v21


def test_v1_so_pedido_longo_e_sem_agente_rodando(d):
    d.ev("prompt").anda(200).ev("stop").anda(30)
    assert not d.de("v1")
    d.ev("prompt").anda(400).ev("stop", bg=2).anda(30)
    assert not d.de("v1")
    d.ev("stop", bg=0).anda(60)
    assert d.variantes("v1") == [None] and d.de("v1")[0].fmt["projeto"] == "um projeto"
    d.ev("prompt").anda(1000).ev("stop").anda(60)
    assert d.variantes("v1") == [None, "longo"]


def test_v1_nao_sai_se_ele_ja_pediu_outra_coisa(d):
    d.ev("prompt").anda(400).ev("stop").ev("prompt").anda(60)
    assert not d.de("v1")


def test_v2_tres_degraus_e_silencio(d):
    d.ev("prompt").anda(10).ev("pergunta").anda(3000)
    assert d.variantes("v2") == ["olha", "padrao", "demora"] and d.de("v2")[2].fmt["minutos"] == 5
    d.ev("segue").anda(5).ev("notify").anda(60).ev("ok", cl=["outro"]).anda(600)
    assert d.variantes("v2")[3:] == ["olha"]  # respondeu: para


def test_v2_passa_em_jogo_e_o_resto_nao(d):
    d.jogo = True
    d.ev("prompt").ev("prompt", s="b").anda(400).ev("stop").ev("pergunta", s="b").anda(200)
    assert d.variantes("v2") == ["olha", "padrao"] and not d.de("v1")


def test_v3_abre_e_fecha_uma_vez(d):
    d.ev("prompt")
    for i in range(7):
        d.ev("agente+", ag=str(i)).anda(5)
    d.anda(60)
    assert d.variantes("v3") == ["abriu"] and d.de("v3")[0].fmt["agentes"] == 7
    for i in range(7):
        d.ev("agente-", ag=str(i)).anda(30)
    assert d.variantes("v3") == ["abriu", "fechando"] and d.de("v3")[1].fmt["agentes"] == 2


def test_v4_uma_por_janela_e_v5_na_volta(d):
    d.janela = d.t + 3600
    d.ev("prompt").anda(5).ev("limite").ev("limite", s="b").anda(600).ev("limite", s="c").anda(60)
    assert len(d.de("v4")) == 1 and not d.de("v5")
    d.anda(3600)
    assert len(d.de("v5")) == 1


def test_v5_calada_se_ele_ja_voltou_a_trabalhar(d):
    d.janela = d.t + 1800
    d.ev("prompt").anda(5).ev("limite").anda(60).ev("prompt").anda(30).ev("stop").anda(3600)
    assert d.de("v4") and not d.de("v5")


def test_v5_de_madrugada_espera_a_manha(tmp_path):
    d = Dia(tmp_path, as_(23, 30))
    d.janela = as_(3, 0, 6)
    d.ev("prompt").anda(5).ev("limite").anda(3 * 3600 + 3600)
    assert not d.de("v5")
    d.t = as_(7, 0, 6)
    d.anda(60)
    assert len(d.de("v5")) == 1


def test_v6_uma_por_pedido_e_so_com_ele_ali(d):
    d.ev("prompt").anda(1500)
    assert len(d.de("v6")) == 1 and d.de("v6")[0].fmt["minutos"] == 10
    d.parado = 900
    d.ev("prompt").anda(1500)
    assert len(d.de("v6")) == 1


def test_v7_junta_tudo_numa_fala(d):
    d.ev("prompt").ev("prompt", s="b").anda(400).anda(200, parado=1)
    d.ev("stop").anda(300, parado=1).ev("stop", s="b").anda(1200, parado=1)
    assert not d.de("v1") and not d.de("v7")
    d.anda(60, parado=0)
    assert len(d.de("v7")) == 1 and d.de("v7")[0].fmt["prontos"] == 2 and not d.de("v1")


def test_v7_saida_curta_vira_v1(d):
    d.ev("prompt").anda(400).anda(300, parado=1).ev("stop").anda(120, parado=1)
    assert not d.de("v1")
    d.anda(30, parado=0)
    assert len(d.de("v1")) == 1 and not d.de("v7")


def test_v8_so_depois_de_duas_falhas_ou_dez_minutos(d):
    d.ev("prompt", t=d.t - 3000).ev("fail", cl=["teste"]).anda(60).ev("ok", cl=["teste"]).anda(60)
    assert not d.de("v8")
    d.ev("fail", cl=["teste"]).anda(9).ev("fail", cl=["teste"]).anda(9).ev("ok", cl=["teste"]).anda(60)
    assert len(d.de("v8")) == 1
    d.anda(1800).ev("fail", cl=["teste"]).anda(700).ev("ok", cl=["teste"]).anda(60)
    assert len(d.de("v8")) == 2


def test_v9_cinco_da_mesma_classe_uma_por_hora(d):
    d.ev("prompt", t=d.t - 3000)
    for i in range(12):
        d.ev("fail", cl=["build" if i % 2 else "teste"]).anda(60)
    assert d.variantes("v9") == ["cinco"]
    for _ in range(9):
        d.ev("fail", cl=["outro"]).anda(5)
    assert len(d.de("v9")) == 1


def test_v10_um_por_projeto_por_hora(d):
    d.ev("prompt", t=d.t - 3000).ev("ok", cl=["deploy"]).anda(60).ev("ok", cl=["deploy"]).anda(60)
    assert len(d.de("v10")) == 1
    d.ev("fail", cl=["deploy"], proj="q").anda(60).ev("ok", cl=["deploy"], proj="r").anda(60)
    assert len(d.de("v10")) == 2


def test_v11_v12_ci(d):
    d.ev("prompt", t=d.t - 3000).ev("ci", cl=["quebrou"]).anda(300)
    assert len(d.de("v11")) == 1
    d.ev("ci", cl=["cobranca"]).anda(300).ev("ci", cl=["nem_comecou"]).anda(300)
    assert d.variantes("v12") == [None] and len(d.de("v11")) == 1  # cala o aviso anterior


def test_v13_primeiro_brilho_e_muitos(tmp_path):
    d = Dia(tmp_path, as_(9))
    d.ev("prompt", t=d.t - 3000).ev("ok", cl=["commit"]).anda(1900)
    for _ in range(3):
        d.ev("ok", cl=["commit"]).anda(300)
    assert d.variantes("v13") == ["primeiro", "brilho"]
    for _ in range(12):
        d.ev("ok", cl=["commit"]).anda(150)
    assert d.variantes("v13")[-1] == "muitos" and d.de("v13")[-1].fmt["commits"] >= 10
    assert [x.fmt["fala"] for x in d.de("v13")] == [True, False, True]


def test_v14_um_por_noite_so_com_ele_ali(tmp_path):
    d = Dia(tmp_path, as_(2))
    d.parado = 600
    d.ev("prompt", t=d.t - 3000).ev("ok", cl=["commit"]).anda(60)
    assert not d.saiu
    d.parado = 0
    for _ in range(3):
        d.ev("ok", cl=["commit"]).anda(4000)
    assert [x.chave for _, x in d.saiu] == ["v14"]


def test_v15_duas_por_dia_e_desliga_por_projeto(tmp_path):
    d = Dia(tmp_path, as_(14), '[main_normal]\npastas = ["q"]\n')
    d.ev("prompt", t=d.t - 3000)
    d.ev("ok", cl=["push"], main=True, proj="q").anda(60).ev("ok", cl=["push"]).anda(60)
    assert not d.de("v15")
    for _ in range(4):
        d.ev("ok", cl=["push"], main=True).anda(600)
    assert len(d.de("v15")) == 2


def test_v16_um_por_dia_e_divide_com_o_bom_dia(tmp_path):
    d = Dia(tmp_path, as_(8))
    d.ctx["estado"] = SimpleNamespace(toques={"bom_dia": [d.t - 60]})
    d.ev("prompt").anda(60).ev("prompt").anda(60)
    assert [x.fmt["fala"] for x in d.de("v16")] == [False]
    d.t += 86400
    d.ev("prompt").anda(60)
    assert [x.fmt["fala"] for x in d.de("v16")] == [False, True]


NOTA = """---
atualizado: {data}
---
# Nota
## Pendências
- [x] já foi
- **Trocar a caixa de fala**: detalhe longo que ninguém lê.
- Rodar em https://exemplo.invalid
## Estado
- outra coisa
"""


@pytest.mark.parametrize(("data", "variante"), [("2030-03-04", "ontem"), ("2030-03-01", "aberta"),
                                                ("2030-02-03", "velha")])
def test_v17_primeira_pendencia_da_nota(tmp_path, data, variante):
    (tmp_path / "p.md").write_text(NOTA.format(data=data), encoding="utf-8")
    (tmp_path / "q.md").write_text(NOTA.format(data=data), encoding="utf-8")
    d = Dia(tmp_path, as_(9), f'notas = "{tmp_path}"\n[nomes]\np = "o site"\n')
    d.ev("prompt").anda(400).ev("prompt").ev("prompt", proj="q").anda(600)
    x, = d.de("v17")  # um por projeto por dia, e só de quem está na lista
    assert x.variante == variante and x.fmt["pendencia"] == "trocar a caixa de fala"
    assert x.fmt.get("dia") == ("3/02" if variante == "velha" else None)
    assert "caixa" not in x.motivo and "caixa" not in x.fmt["causa"]  # o registro não guarda a nota


def test_nota_so_diz_o_que_da_para_dizer():
    assert ler_nota("# X\n- a\n") is None
    assert ler_nota(NOTA.format(data="2030-01-01")).pendencias == ("trocar a caixa de fala", "")
    assert dizivel("[[outra-nota|A nota]] do quarto; resto") == "a nota do quarto"
    assert dizivel("mexer em ~/coisa/privada") == dizivel("pagar R$ 90") == dizivel("x" * 80) == ""


def test_v18_projeto_parado_e_o_sobrio_de_quem_nao_esta_na_lista(tmp_path):
    d = Dia(tmp_path, as_(14), '[nomes]\np = "o site"\n')
    d.v.memo["uso"] = {"p": d.t - 8 * 86400, "q": d.t - 9 * 86400, "r": d.t - 86400}
    d.ev("prompt").anda(400).ev("prompt", proj="q").anda(400).ev("prompt", proj="r").ev("prompt").anda(400)
    assert d.variantes("v18") == [None, "sobrio"]
    assert [x.fmt["projeto"] for x in d.de("v18")] == ["o site", "um projeto"]


def test_v19_quatro_projetos_uma_por_dia(d):
    for i in range(6):
        d.ev("prompt", proj=f"p{i}", s=str(i)).anda(301)
    assert len(d.de("v19")) == 1 and d.de("v19")[0].fmt["projetos"] == 4


def test_v20_foco_cala_o_resto_menos_o_que_fura(d):
    d.ev("prompt", s="b")
    for _ in range(5):
        d.anda(120).ev("prompt")
    d.anda(30)
    assert len(d.de("v20")) == 1 and d.ctx["claude_foco"] and not d.de("v20")[0].fmt["fala"]
    d.ev("stop", s="b").ev("ci", cl=["quebrou"]).ev("pergunta").anda(130)
    assert not d.de("v1") and d.de("v11") and d.variantes("v2") == ["olha", "padrao"]
    d.ev("segue").anda(600)
    assert not d.ctx["claude_foco"]


def test_v21_fecha_o_dia_uma_vez(tmp_path):
    d = Dia(tmp_path, as_(17))
    for i in range(6):
        d.ev("prompt", proj=f"p{i % 3}").anda(400).ev("stop").anda(5)
    d.ev("agente+", ag="1").ev("agente+", ag="2").ev("stop", bg=0).anda(2400)
    assert len(d.de("v21")) == 1
    assert (d.de("v21")[0].fmt["agentes"], d.de("v21")[0].fmt["projetos"]) == (2, 3)
    d.ev("prompt").anda(5).ev("stop").anda(4000)
    assert len(d.de("v21")) == 1


# ---------------------------------------------------------------- por cima


def test_hud_reaberto_nao_reage_ao_passado_nem_esquece_o_dia(tmp_path):
    from hud.wired import gravador

    d = Dia(tmp_path, as_(9))
    d.ev("prompt").anda(60)
    assert d.de("v16")
    gravador.esperar()
    e = Dia(tmp_path, d.t + 600)
    e.memo = d.memo
    e.ev("prompt", t=e.t - 700).ev("limite", t=e.t - 600).ev("ok", cl=["deploy"], t=e.t - 500).anda(60)
    assert not e.saiu
    e.ev("prompt").anda(60)
    assert not e.de("v16")


def test_hook_antigo_mantem_as_reacoes_antigas(d):
    d.ev("notify", s="").ev("stop", s="").anda(200)
    assert not d.saiu and not d.ctx.get("claude_ligado")


def test_det_claude_se_cala_com_o_hook_novo():
    s = Sessoes()
    s.aplicar(Evento(0, 990.0, "notify", "p", "a"))
    view = SimpleNamespace(running=1, last_event=(990.0, "notify", "p"))
    snap = SimpleNamespace(claude=view, track=None, cpu=None, git_head=None)
    ctx = {"agora": 10.0, "relogio": 1000.0}
    assert [x.chave for x in det_claude.detectar(None, snap, dict(ctx))] == ["claude_espera"]
    ctx.update(claude_ligado=True, claude_sessoes=s)
    assert det_claude.detectar(None, snap, ctx) == [] and ctx["claude_esperando"]


def test_registro_e_gestos_completos():
    chaves = {f"v{i}" for i in range(1, 22)}
    assert {x.chave for x in catalogo.CODE} == chaves == set(det.ORDEM)
    assert chaves <= set(det.GESTOS) and chaves <= catalogo.ATIVAS


def test_falas_do_lote_e_variantes_do_detector():
    falas = tomllib.loads((RAIZ / "persona" / "falas" / "code-2.toml").read_text(encoding="utf-8"))
    fonte = (RAIZ / "hud" / "wired" / "reacoes" / "det_claude_codigo.py").read_text(encoding="utf-8")
    for chave, t in falas.items():
        for var, linhas in t.items():
            if var in ("nome", "gesto", "gestos", "repete", "numeros"):
                continue
            assert var == "padrao" or f'"{var}"' in fonte, (chave, var)
            assert all(len(x) <= 80 and "—" not in x for x in linhas)
    assert set(falas) == {f"v{i}" for i in range(1, 22)} - {"v20"}


def test_dia_de_220_fins_e_7_agentes():
    saidas, linhas, (sai, volta) = falso.simular(220, 7)
    fins = [json.loads(x)["ev"] for x in linhas.splitlines()].count("stop")
    falas = [(t, x) for t, x in saidas if x.fmt["fala"]]
    assert fins == 219 and "SECRETO" not in linhas and len(linhas) < 200_000
    assert 0 < len(falas) < len(saidas) < 220
    por_hora = Counter(int(t // 3600) for t, x in falas if x.chave not in ("v2", "v4"))
    assert max(por_hora.values()) <= det.FALAS_HORA
    assert not [x for t, x in saidas if sai + det.AUSENTE_S < t < volta and x.chave != "v2"]
    seguidas = [b - a for (a, _), (b, y) in zip(saidas, saidas[1:], strict=False) if y.chave != "v2"]
    assert min(seguidas) >= det.GESTO_S


# ---------------------------------------------------------------- CI


def _run(ha, dur, conclusao="failure", status="completed"):
    def iso(t):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    return {"databaseId": 1, "status": status, "conclusion": conclusao, "createdAt": iso(10_000 - ha),
            "startedAt": iso(10_000 - ha), "updatedAt": iso(10_000 - ha + dur)}


def _vigia(execucoes, view="", t=10_000.0):
    def gh(args, pasta):
        return view if args[1] == "view" else None if execucoes is None else json.dumps(execucoes)
    return claude_ci.VigiaCI(lambda *a: None, lambda p: Path("/x"), gh, lambda: t)


def test_ci_julga_so_o_push_dele():
    push = 9_900.0
    assert _vigia([_run(50, 40)]).olhar("p", push) == "quebrou"
    assert _vigia([_run(50, 40, "success")]).olhar("p", push) == "verde"
    assert _vigia([_run(50, 40, "", "in_progress"), _run(900, 40)]).olhar("p", push) is None
    assert _vigia([_run(900, 40)]).olhar("p", push) is None  # a dele ainda não apareceu
    assert _vigia([_run(900, 40)], t=10_500.0).olhar("p", push) == "nada"
    cedo = [_run(50, 3), _run(900, 4), _run(1800, 2)]
    assert _vigia(cedo).olhar("p", push) == "nem_comecou"
    assert _vigia(cedo, "recent account payments have failed").olhar("p", push) == "cobranca"
    assert _vigia([_run(50, 3), _run(900, 400), _run(1800, 2)]).olhar("p", push) == "quebrou"
    assert _vigia(None).olhar("p", push) == "nada"  # sem gh ou sem rede


def test_ci_gh_travado_ou_ausente(monkeypatch, tmp_path):
    def cai(*a, **k):
        assert k["timeout"] == claude_ci.PRAZO_S
        raise subprocess.TimeoutExpired("gh", 1)
    monkeypatch.setattr(claude_ci.subprocess, "run", cai)
    assert claude_ci._gh(["run", "list"], tmp_path) is None


def test_ci_thread_diz_uma_vez(monkeypatch):
    monkeypatch.setattr(claude_ci, "INTERVALO_S", 0.01)
    ditos = []
    v = _vigia([_run(50, 40)])
    v.dizer = lambda *a: ditos.append(a)
    v.empurrou("p", 9_900.0)
    v.empurrou("p", 9_900.0)
    for _ in range(100):
        time.sleep(0.01)
        if ditos and not v._pushes:
            break
    time.sleep(0.05)
    assert ditos == [("p", "quebrou")]


def test_ci_acha_a_pasta_pelo_nome(tmp_path):
    (tmp_path / "casa" / ".git").mkdir(parents=True)
    assert claude_ci.achar_pasta("casa", [tmp_path], []) == tmp_path / "casa"
    assert claude_ci.achar_pasta("casa", [], [tmp_path / "casa" / "sub"]) == tmp_path / "casa"
    assert claude_ci.achar_pasta("outra", [tmp_path], [tmp_path]) is None


def test_roteiro_repete_com_a_mesma_semente():
    assert falso.roteiro(0.0, random.Random(1), 20) == falso.roteiro(0.0, random.Random(1), 20)

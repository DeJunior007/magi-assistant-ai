"""O clique nela (specs/condessa-companhia, A2): c1 a c12, um bloco por id."""
import random
import time
from types import SimpleNamespace as NS

import pytest
from wired.companhia import cliques as C

TARDE = time.mktime((2026, 12, 8, 15, 0, 0, 0, 0, -1))
MADRUGADA = time.mktime((2026, 12, 8, 2, 0, 0, 0, 0, -1))


class Relogio:
    def __init__(self, t=TARDE):
        self.t = t

    def __call__(self):
        return self.t


class Rng(random.Random):
    """``random()`` fixo: 1.0 nunca sorteia a origem."""

    valor = 0.999

    def random(self):
        return self.valor


@pytest.fixture
def m(tmp_path):
    return nova(tmp_path)


def nova(tmp_path, relogio=None, dele=frozenset()):
    return C.Cliques(tmp_path / "c.json", relogio or Relogio(), Rng(1), dele)


def sit(modo="acordada", **kw):
    return C.Situacao(modo, **kw)


def clicar(m, n, s=None, parte="corpo", passo=0.2):
    out = []
    for _ in range(n):
        m.relogio.t += passo
        out.append(m.clique(parte, s or sit()))
    return out


def test_c1_um_tres_e_dez(m):
    rs = clicar(m, 10)
    assert rs[0].fala == "Oi. Pois não?"
    assert (rs[2].gesto, rs[2].fala) == ("emburrar", "Três. Eu contei.")
    assert (rs[9].gesto, rs[9].fala) == ("brava", "Dez cliques. Isso vai para o relatório.")
    assert m.brava and all(r.fala for r in rs)


def test_c1_a_contagem_zera_com_a_pausa(m):
    clicar(m, 2)
    assert clicar(m, 1, passo=10)[0].fala == "Oi. Pois não?"


def test_c1_brava_so_uma_vez_por_hora_e_passa_sozinha(m):
    clicar(m, 10)
    m.relogio.t += C.BRAVA_S + 1
    assert not m.brava and clicar(m, 1)[0].fala == "Pronto. Passou. Não abusa."
    m.relogio.t += 60
    r = clicar(m, 10)[-1]
    assert not m.brava and r.gesto == "emburrar"
    m.relogio.t += C.HORA
    clicar(m, 10)
    assert m.brava


def test_c1_de_madrugada_para_no_terceiro(tmp_path):
    m = nova(tmp_path, Relogio(MADRUGADA))
    assert clicar(m, 12)[-1].fala == C.FALAS["madrugada"][0] and not m.brava


@pytest.mark.parametrize("parte", [p for p in C.GESTO_DA if p not in ("corpo", "chaveiro")])
def test_c2_cada_regiao_responde_sempre_e_piora(m, parte):
    """31/12, Pedro: "os cliques nela têm que ter reação adversa dependendo da região"."""
    for _ in range(3):  # não é mais só no primeiro clique do dia
        a, b, c = clicar(m, 3, parte=parte)
        assert (a.gesto, b.gesto, c.gesto) == C.GESTO_DA[parte]
        assert a.fala == C.FALAS[parte][0] and b.fala == C.FALAS[f"{parte}-2"][0]
        m.relogio.t += 60


def test_c2_as_regioes_nao_reagem_igual():
    assert len(set(C.GESTO_DA.values())) == len(C.GESTO_DA)


def test_c3_carinho_cora_a_cada_dez_minutos(m):
    a, b = m.arrastar("cabelo", sit()), m.arrastar("cabelo", sit())
    assert a.gesto == "envergonhar" and b.gesto is None and a.fala != b.fala
    m.relogio.t += 601
    assert m.arrastar("cabelo", sit()).gesto == "envergonhar"
    assert m.arrastar("botas", sit()) == C.Resposta()


def test_c4_so_o_fora_do_normal_com_numero_lido():
    snap = NS(disk_pct=91.2, gpu_temp=52.0, cpu_temp=None, ram=40.0, vram=None, reinicio=None, claude=None)
    assert C.resumo(snap, TARDE) == "Disco em 91%. Memória em 40%."
    snap.disk_pct = 50.0
    assert C.resumo(snap, TARDE) == "Nada pegando fogo. Memória em 40%. De nada."
    snap.claude = NS(running=0, sessions=[], last_event=(TARDE - 370, "stop", "x"))
    assert C.resumo(snap, TARDE) == "PC em ordem. Claude esperando você há seis minutos. Memória em 40%."


def test_c4_sem_leitura_nao_inventa(m):
    for snap in (None, NS()):
        fala = m.segurar(sit(snap=snap)).fala
        assert fala == "Sem leitura do PC agora. Não vou inventar." and not any(c.isdigit() for c in fala)


def test_c5_dormindo_vira_e_no_terceiro_acorda_duas_vezes_por_noite(tmp_path):
    m = nova(tmp_path, Relogio(MADRUGADA))
    rs = clicar(m, 9, sit("dormindo"), passo=2)
    assert [r.gesto for r in rs] == (["virar-dormindo"] * 2 + ["acordar"]) * 2 + ["virar-dormindo"] * 3
    m.relogio.t += C.DIA
    assert clicar(m, 3, sit("dormindo"), passo=2)[-1].gesto == "acordar"


def test_c5_duplo_dormindo_nao_abre_conversa(m):
    assert m.duplo(sit("dormindo")).extra is None


def test_c6_no_pc_nao_para_de_digitar_e_vira_no_terceiro(m):
    rs = clicar(m, 3, sit("pc"))
    assert [r.gesto for r in rs] == [None, None, "olhar"]
    assert rs[2].fala == C.FALAS["pc-vira"][0]
    m.relogio.t += 60
    assert clicar(m, 3, sit("pc"))[-1].gesto is None


def test_c7_comendo_nao_larga_a_comida(m):
    rs = clicar(m, 3, sit("comendo"), passo=50)
    assert rs[0].fala in C.FALAS["comendo"] and rs[1].fala not in C.FALAS["comendo"]
    assert [r.gesto for r in rs] == [None] * 3


def test_c8_gelo_com_o_tempo_que_falta_e_desculpa_no_duplo(m):
    clicar(m, 10)
    m.relogio.t += 49.6
    a, b = clicar(m, 2)
    assert a.fala == "Não tô falando com você." and b.fala == "Falta um minuto e dez."
    assert m.duplo(sit()).fala == "Aceito. Desta vez." and not m.brava
    assert m.duplo(sit()).extra == "menu"


def test_c8_a_raiva_dura_o_reinicio_e_nunca_passa_de_dois_minutos(m, tmp_path):
    clicar(m, 10)
    outra = nova(tmp_path, m.relogio)
    assert outra.brava
    outra.relogio.t -= 3600  # o relógio do PC voltou
    assert not outra.brava


def view(*sessoes, ev=None):
    return NS(running=sum(r for _, r, _ in sessoes), sessions=list(sessoes), last_event=ev)


def test_c9_resumo_sem_nome_de_projeto_de_fora():
    um = view(("segredo", True, 0), ev=(TARDE - 60, "notify", "outro"))
    assert C.resumo_claude(um, TARDE) == "Tem um Claude trabalhando, e outro está esperando você."
    dele = frozenset({"segredo"})
    assert C.resumo_claude(um, TARDE, dele) == (
        "Tem um Claude trabalhando em segredo, e outro está esperando você.")
    assert C.resumo_claude(um, TARDE, frozenset({"outro"})) == (
        "Tem um Claude trabalhando, e o de outro está esperando você.")
    tres = view(("a", True, 0), ("b", True, 0), ("c", True, 0))
    assert C.resumo_claude(tres, TARDE) == "Tem três Claudes trabalhando."
    assert C.resumo_claude(view(("a", False, 9)), TARDE) == "O Claude está parado. É a sua vez."


def test_c9_primeiro_clique_resumo_segundo_cutucada(m):
    s = sit(snap=NS(claude=view(("a", True, 0))))
    a, b = clicar(m, 2, s)
    assert (a.gesto, a.fala) == ("pensar", "Tem um Claude trabalhando. Só esse.")
    assert b.fala == C.FALAS["dois"][0]


def test_c9_aviso_respondido_ou_velho_nao_espera():
    assert C.esperando(view(("a", True, 0), ev=(TARDE - 60, "stop", "a")), TARDE) is None
    assert C.esperando(view(ev=(TARDE - 4 * C.HORA, "stop", "a")), TARDE) is None


def test_c9_lista_local(tmp_path):
    f = tmp_path / "p.txt"
    assert C.projetos_dele(f) == frozenset()
    f.write_text("# meus\nMeu-App\n\n")
    assert C.projetos_dele(f) == {"meu-app"}


def test_c10_flagra_a_cada_dez_minutos_e_nunca_em_jogo(m):
    assert m.parado(sit(jogo=True)) == C.Resposta() == m.parado(sit("dormindo"))
    assert m.parado(sit()).gesto == "envergonhar" and m.parado(sit()) == C.Resposta()
    m.relogio.t += 601
    m.rng.valor = 0.1
    assert m.parado(sit(musica=True)).fala == "Não tô cantarolando. É ruído térmico."


def test_c11_chaveiro_pisca_sempre_e_fala_uma_vez_por_dia(m):
    a, b = clicar(m, 2, parte="chaveiro", passo=30)
    assert a.gesto == b.gesto == "piscar" and a.fala and b.fala is None


def test_c12_origem_uma_por_semana_sem_repetir(m):
    m.rng.valor = 0.0
    ditas = []
    for _ in range(3):
        ditas.append(clicar(m, 1, passo=60)[0].fala)
        assert clicar(m, 1, passo=60)[0].fala == "Oi. Pois não?"
        m.relogio.t += 7 * C.DIA
    assert set(ditas) == set(C.FALAS["origem"])


def test_duplo_devolve_o_que_o_primeiro_clique_gastou(m):
    m.rng.valor = 0.0
    assert clicar(m, 1)[0].fala in C.FALAS["origem"]
    r = m.duplo(sit())
    assert r.extra == "menu" and r.fala
    assert clicar(m, 1, passo=60)[0].fala in C.FALAS["origem"]


def test_h10_fala_cortada_nao_volta_nem_depois_de_reiniciar(m, tmp_path):
    assert m.cortar(C.FALAS["carinho"][0]) and not m.cortar("Disco em 91%.")
    outra = nova(tmp_path)
    assert C.FALAS["carinho"][0] not in {outra.arrastar("cabelo", sit()).fala for _ in range(6)}


def test_estado_quebrado_comeca_do_zero(tmp_path):
    (tmp_path / "c.json").write_text('{"vez": 3}')
    assert clicar(nova(tmp_path), 1)[0].fala == "Oi. Pois não?"

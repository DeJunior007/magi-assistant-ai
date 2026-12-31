"""As 49 reações novas (n1 a n49): cada uma dispara no caso dela, não no vizinho, e respeita o limite."""

from __future__ import annotations

import copy
import json
import tomllib
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from wired.companhia.corpo import GESTOS
from wired.main_screen import Snapshot, Track
from wired.reacoes import det_novas_base as base
from wired.reacoes import det_novas_clima, det_novas_eventos, det_novas_musica, det_novas_pc
from wired.reacoes.catalogo import ATIVAS, DEFS, GESTO_NOVAS, NOVAS
from wired.santuario_clima import Chuva, Leitura, Tempo

FALAS = Path(__file__).resolve().parents[2] / "persona/falas/reacoes-novas.toml"
DETS = (det_novas_musica, det_novas_clima, det_novas_pc, det_novas_eventos)
TERCA = datetime(2026, 3, 10, 10, 0, 30)
N = [f"n{i}" for i in range(1, 50)]


class Mundo:
    """Um HUD de mentira: ``tick`` muda o snapshot ou o ``ctx``, anda ``s`` segundos e roda os detectores."""

    def __init__(self, pasta: Path, quando: datetime = TERCA) -> None:
        self.agora = quando.timestamp()
        self.snap = Snapshot()
        self.saiu: list = []
        self.ctx = {"atividade": SimpleNamespace(caminho=pasta / "atividade.json"), "uptime_s": 1e6,
                    "inatividade_s": 0.0, "musica_nota": 0}

    def em(self, quando: datetime) -> Mundo:
        self.agora = quando.timestamp()
        return self

    def tick(self, s: float = 1.0, *, ctx: dict | None = None, **snap) -> list[str]:
        self.agora += s
        novo = copy.copy(self.snap)
        for k, v in snap.items():  # ``clima`` e ``jogo_nome`` ainda não são campos
            setattr(novo, k, v)
        self.ctx.update(ctx or {}, relogio=self.agora, agora=self.agora, jogo=novo.gaming)
        out = [d for det in DETS for d in det.detectar(self.snap, novo, self.ctx)]
        self.snap = novo
        self.saiu += out
        return [d.chave for d in out]

    def evento(self, nome: str, /, **e) -> list[str]:
        self.ctx.update(relogio=self.agora, jogo=False)
        return [d.chave for d in det_novas_eventos.ao_evento(nome, e, self.ctx)]

    def toca(self, titulo="A", de=0.0, ate=200.0, dura=200.0, passo=5.0, **kw) -> list[str]:
        """Toca ``titulo`` de ``de`` a ``ate``, tick a tick."""
        out, pos = [], de
        while pos <= ate:
            out += self.tick(passo if pos > de else 1.0, track=faixa(titulo, pos, dura, **kw))
            pos += passo
        return out


def faixa(titulo="A", pos=0.0, dura=200.0, artista="X", album=None, tocando=True) -> Track:
    return Track(title=titulo, artist=artista, album=album, position=pos, length=dura, playing=tocando)


def tempo(chove=False, *, temp=20.0, trovoa=False, dia=True, nuvens=10.0, chance=10.0) -> Tempo:
    return Tempo(Leitura(0, 0.0, nuvens, temp, chance, dia, None, None, chance),
                 Chuva(chove, 0.5 if chove else 0.0, trovoa))


@pytest.fixture
def m(tmp_path) -> Mundo:
    return Mundo(tmp_path)


# --- clima ---

def test_n1_comecou_a_chover(m) -> None:
    assert m.tick(clima=tempo(True)) == []  # a 1ª leitura só marca
    m.tick(clima=tempo())
    assert m.tick(clima=tempo(True)) == ["n1"] and m.saiu[-1].variante is None
    m.tick(clima=tempo())
    assert "n1" not in m.tick(clima=tempo(True))  # 1 por dia
    m.tick(clima=tempo())
    m.em(TERCA + timedelta(days=6))
    assert m.tick(clima=tempo(True)) == ["n1"] and m.saiu[-1].variante == "estreia"


def test_n11_a_chuva_parou(m) -> None:
    m.tick(clima=tempo(True))
    assert m.tick(clima=tempo()) == ["n11"]
    m.em(TERCA + timedelta(days=1)).tick(clima=tempo(True))  # hoje saiu o n1
    assert m.tick(clima=tempo()) == []
    m.em(TERCA + timedelta(days=2)).tick(clima=None)
    m.tick(clima=tempo(True))
    assert m.tick(clima=tempo(), ctx={"inatividade_s": 900.0}) == []  # sem ele aqui


def test_n9_esfriou(m) -> None:
    m.tick(clima=tempo(temp=25.0))
    m.em(TERCA + timedelta(days=1))
    assert m.tick(clima=tempo(temp=18.0)) == ["n9"] and m.saiu[-1].fmt == {"temp": 7}
    m.em(TERCA + timedelta(days=2))
    assert m.tick(clima=tempo(temp=10.0)) == []  # 1 a cada 3 dias


def test_n9_cinco_graus_nao_bastam(m) -> None:
    m.tick(clima=tempo(temp=25.0))
    assert m.em(TERCA + timedelta(days=1)).tick(clima=tempo(temp=20.0)) == []


def test_n10_o_sol_indo_embora(m) -> None:
    tarde = TERCA.replace(hour=17, minute=50)
    m.em(tarde).tick(clima=tempo())
    assert m.tick(clima=tempo(dia=False, nuvens=90.0)) == []  # céu fechado
    m.tick(clima=tempo())
    assert m.tick(clima=tempo(dia=False)) == ["n10"]
    m.em(tarde + timedelta(days=2)).tick(clima=tempo())
    assert m.tick(clima=tempo(dia=False)) == []  # 1 por semana


def test_n12_agua_dentro_agua_fora(m) -> None:
    m.tick(clima=tempo())
    assert m.tick(track=faixa("Rain"), ctx={"faixa_agua": "rain"}) == []  # não chove
    m.tick(clima=tempo(True), ctx={"faixa_agua": None})
    assert m.tick(ctx={"faixa_agua": "rain"}) == ["n12"]
    assert m.tick(track=faixa("Mar")) == []  # 1 por semana


def test_n13_trovoada(m) -> None:
    m.tick(clima=tempo(True))
    assert m.tick(clima=tempo(True, trovoa=True)) == ["n13"]
    assert m.tick() == []
    m.tick(clima=tempo(True))
    assert m.tick(clima=tempo(True, trovoa=True)) == []  # 1 por dia


def test_n35_a_previsao_errou(m) -> None:
    for h in range(8, 18):
        m.em(TERCA.replace(hour=h)).tick(clima=tempo(chance=80.0))
    assert m.em(TERCA.replace(hour=18)).tick() == ["n35"] and m.saiu[-1].fmt == {"chuva": 80}
    assert m.tick() == []


@pytest.mark.parametrize(("inicio", "chance", "choveu"), [
    (15, 80.0, False), (8, 50.0, False), (8, 80.0, True)])
def test_n35_nao_afirma_o_que_nao_viu(m, inicio, chance, choveu) -> None:
    for h in range(inicio, 18):
        m.em(TERCA.replace(hour=h)).tick(clima=tempo(choveu and h == 12, chance=chance))
    assert "n35" not in m.em(TERCA.replace(hour=18)).tick()


def test_n45_dois_climas(m) -> None:
    m.tick(clima=tempo(temp=15.0), gpu_temp=62.0)
    assert m.tick(300) == []
    assert m.tick(301) == ["n45"] and m.saiu[-1].fmt == {"temp": 15}
    assert m.tick(700) == []
    m.em(TERCA + timedelta(days=8)).tick(gpu_temp=50.0)
    assert m.tick(700) == []  # só 35 graus acima


# --- música ---

def test_n2_do_mesmo_compasso(m) -> None:
    m.toca(ate=60)
    m.tick(track=faixa(pos=60, tocando=False))
    assert m.tick(1800, track=faixa(pos=61)) == []  # meia hora é pouco
    m.tick(track=faixa(pos=62, tocando=False))
    assert m.tick(3 * 3600, track=faixa(pos=63)) == ["n2"] and m.saiu[-1].fmt == {"horas": 3}
    m.tick(track=faixa(pos=64, tocando=False))
    assert "n2" not in m.tick(3700, track=faixa(pos=65))  # 1 a cada 3 dias


def test_n2_recomecar_do_zero_nao_conta(m) -> None:
    m.toca(ate=60)
    m.tick(track=faixa(pos=60, tocando=False))
    assert m.tick(4000, track=faixa(pos=0)) == []


def _disco(m, album, n=8, **kw) -> list[str]:
    out = []
    for i in range(n):
        out += m.toca(f"{album}{i}", album=album, **kw)
    return out + m.tick(track=faixa("fim"))


def test_n4_o_disco_inteiro(m) -> None:
    assert "n4" not in _disco(m, "Zero", n=7)
    assert "n4" not in _disco(m, "Meio", ate=150)  # pulou o fim de cada uma
    assert _disco(m, "Um").count("n4") == 1
    m.agora += base.DIA_S
    assert "n4" not in _disco(m, "Um")  # 1 por disco
    m.agora += base.DIA_S
    assert "n4" in _disco(m, "Dois")


def test_n14_faixa_longa(m) -> None:
    m.toca("Longa", ate=720, dura=720)
    assert m.tick(track=faixa("B")) == ["n14"] and m.saiu[-1].fmt == {"minutos": 12}
    m.toca("Longa", ate=720, dura=720)
    assert m.tick(track=faixa("B")) == []  # 1 por semana


def test_n14_arrastar_a_barra_nao_conta(m) -> None:
    m.toca("Longa", ate=60, dura=720)
    m.toca("Longa", de=700, ate=720, dura=720)
    assert m.tick(track=faixa("B")) == []


def test_n15_mesma_abertura(m) -> None:
    dia = timedelta(days=1)
    m.tick(track=faixa("A"))
    m.em(TERCA + dia).tick(track=None)
    assert m.tick(track=faixa("A")) == ["n15"]
    m.em(TERCA + 2 * dia).tick(track=None)
    assert m.tick(track=faixa("A")) == []  # 1 por semana
    m.em(TERCA + 10 * dia).tick(track=None)
    m.tick(track=faixa("A"))
    m.em(TERCA + 11 * dia).tick(track=None)
    assert m.tick(track=faixa("B")) == []


def test_n16_aturou_por_amizade(m) -> None:
    m.ctx["musica_nota"] = -1
    m.toca(ate=100)
    assert m.tick(track=faixa("B")) == []  # pulou no meio
    m.toca()
    assert m.tick(track=faixa("B")) == ["n16"]
    m.toca()
    assert m.tick(track=faixa("B")) == []


def test_n17_creditos_com_trilha(m) -> None:
    m.tick(gaming=True)
    m.tick(gaming=False)
    assert m.tick(10, track=faixa()) == ["n17"]
    m.tick(track=None, gaming=True)
    m.tick(gaming=False)
    assert m.tick(track=faixa()) == []  # 1 por dia
    m.em(TERCA + timedelta(days=1)).tick(track=None, gaming=True)
    m.tick(gaming=False)
    assert m.tick(20, track=faixa("B")) == []


def test_n37_commit_com_trilha(m) -> None:
    m.tick(track=faixa(), git_head="a", ctx={"musica_nota": 1})
    assert m.tick(git_head="b") == []
    m.tick(ctx={"musica_nota": 2})
    assert m.tick(git_head="c") == ["n37"]
    assert m.tick(git_head="d") == []


def test_n42_pausa_na_porta(m) -> None:
    m.toca(ate=150)
    assert m.tick(track=faixa(pos=150, tocando=False)) == []
    m.toca(de=150, ate=190)
    assert m.tick(track=faixa(pos=190, tocando=False)) == ["n42"] and m.saiu[-1].fmt == {"segundos": 10}
    m.toca(de=190, ate=190)
    assert m.tick(track=faixa(pos=191, tocando=False)) == []


def test_n43_mesma_musica_outro_dono(m) -> None:
    m.tick(track=faixa("Hurt (Live)", artista="X"))
    assert m.tick(track=faixa("Hurt", artista="X")) == []
    assert m.tick(track=faixa("Hurt - Remastered", artista="Y")) == ["n43"]
    assert m.tick(track=faixa("Hurt", artista="Z")) == []


def test_n47_acabaram_juntos(m) -> None:
    m.toca()
    m.tick(track=faixa("B"))
    fim = m.ctx["_novas_fim_faixa"]
    assert m.tick(claude=SimpleNamespace(running=0, last_event=(fim + 9, "stop", "p"))) == []
    ev = SimpleNamespace(running=0, last_event=(fim + 2, "stop", "p"))
    assert m.tick(10, claude=ev) == ["n47"]
    assert m.tick() == []


# --- PC, relógio e volta ---

@pytest.mark.parametrize(("chave", "certo", "vizinho", "dias"), [
    ("n3", TERCA.replace(hour=15, minute=15), TERCA.replace(hour=15, minute=16), 10),
    ("n39", TERCA.replace(hour=6, minute=1), TERCA.replace(hour=6, minute=20), 7),
    ("n25", datetime(2026, 3, 13, 18, 2), datetime(2026, 3, 12, 18, 2), 14),
])
def test_relogio(m, chave, certo, vizinho, dias) -> None:
    assert m.em(vizinho).tick() == []
    assert m.em(certo).tick(ctx={"inatividade_s": 900.0}) == []  # sem ele no PC
    assert m.em(certo).tick(ctx={"inatividade_s": 0.0}) == [chave]
    m.tick()
    assert chave not in m.em(certo + timedelta(days=dias - (dias % 7 or 7))).tick()
    assert m.em(certo + timedelta(days=dias)).tick() == [chave]


def test_n24_meio_dia_duas_por_semana(m) -> None:
    assert m.em(TERCA.replace(hour=12, minute=40)).tick() == []
    dias = [m.em(TERCA.replace(hour=12, minute=5) + timedelta(days=i)).tick() for i in range(4)]
    assert dias == [["n24"], ["n24"], [], []]


def test_n7_o_que_esta_no_forno(m) -> None:
    m.tick(gpu=85.0)
    assert m.tick(200) == []
    assert m.tick(101) == ["n7"]
    assert m.tick(600) == []
    m.em(TERCA + timedelta(days=1)).tick(gpu=10.0)
    m.tick(gpu=95.0, ctx={"claude": 1})
    assert m.tick(400) == []  # é o Claude
    m.tick(ctx={"claude": 0})
    assert m.tick(181) == ["n7"]


def test_n8_a_ram_respirou(m) -> None:
    m.tick(ram=70.0, ram_txt="22.4/32G")
    assert m.tick(ram=60.0) == []
    assert m.tick(ram=45.0) == ["n8"] and m.saiu[-1].fmt == {"gb": "8,0"}
    m.tick(ram=80.0)
    assert m.tick(ram=30.0) == []


def test_n8_depois_do_aperto_nao(m) -> None:
    m.tick(ram=95.0, ctx={"_sistema_sufoco": True})
    assert m.tick(ram=40.0, ctx={"_sistema_sufoco": False}) == []


def _partida(m, fps: float, nome="Jogo", s=700.0) -> list[str]:
    m.tick(gaming=True, jogo_nome=nome, fps=fps)
    assert m.tick(s) == []  # em jogo, nada
    return m.tick(gaming=False, jogo_nome=None, fps=None)


def test_n18_recorde_da_casa(m) -> None:
    assert _partida(m, 60.0) == []  # a primeira só guarda
    assert _partida(m, 60.4) == []
    assert _partida(m, 70.0) == ["n18"] and m.saiu[-1].fmt == {"fps": 70}
    assert _partida(m, 80.0) == []  # 1 por jogo por mês
    _partida(m, 60.0, "Outro")
    assert _partida(m, 90.0, "Outro", s=60.0) == []  # partida curta
    assert _partida(m, 90.0, "Outro") == ["n18"]


def test_n19_encontro_marcado(m) -> None:
    dia = timedelta(days=1)
    assert [_partida(m.em(TERCA + i * dia), 60.0) for i in range(4)] == [[], [], ["n19"], []]
    horas = (0, 40, 0)
    assert [_partida(m.em(TERCA + i * dia + timedelta(minutes=x)), 60.0, "Outro")
            for i, x in enumerate(horas)] == [[], [], []]


def test_n32_o_pc_religou(tmp_path) -> None:
    a = Mundo(tmp_path)
    assert a.tick(ctx={"uptime_s": 400.0}) == []
    b = Mundo(tmp_path)
    assert b.tick(ctx={"uptime_s": 60.0}) == ["n32"] and b.tick() == []
    assert Mundo(tmp_path).tick(ctx={"uptime_s": 90.0}) == []  # 1 por dia, mesmo com o HUD reaberto


def test_n36_show_para_ninguem(m) -> None:
    m.tick(track=faixa(), ctx={"inatividade_s": 1000.0})
    assert m.tick(ctx={"inatividade_s": 0.0}) == ["n36"]
    m.tick(ctx={"inatividade_s": 1000.0})
    assert m.tick(ctx={"inatividade_s": 0.0}) == []
    m.em(TERCA + timedelta(days=1)).tick(track=None, ctx={"inatividade_s": 1000.0})
    assert m.tick(track=faixa("B"), ctx={"inatividade_s": 0.0}) == []  # a música veio com ele


def _voltou(m, quando: datetime) -> list[str]:
    m.em(quando - timedelta(seconds=2)).tick(ctx={"inatividade_s": 4000.0})
    return m.tick(ctx={"inatividade_s": 0.0})


def test_n49_orbita(m) -> None:
    dia = timedelta(days=1)
    assert _voltou(m, TERCA) == []
    assert _voltou(m, TERCA + dia + timedelta(minutes=2)) == ["n49"] and m.saiu[-1].fmt == {"minutos": 2}
    assert _voltou(m, TERCA + 2 * dia + timedelta(minutes=2)) == []  # 1 por semana
    assert _voltou(m, TERCA + 10 * dia) == []
    assert _voltou(m, TERCA + 11 * dia + timedelta(minutes=9)) == []


def test_n44_fim_de_semana_sem_codigo(m) -> None:
    sabado = datetime(2026, 3, 14, 16, 50)
    m.em(sabado).tick()
    assert m.em(sabado.replace(hour=18)).tick() == []  # sem o sinal, não afirma
    m.ctx["codigo_hoje"] = True
    assert m.tick(60) == []
    m.ctx["codigo_hoje"] = False
    assert m.tick(60) == ["n44"]
    m.em(sabado + timedelta(days=1)).tick()
    assert m.em(sabado.replace(hour=18) + timedelta(days=1)).tick() == []


def test_n48_duas_maos(m) -> None:
    m.tick(gaming=True, git_head="a")
    assert m.tick(gaming=False) == []
    m.tick(gaming=True)
    assert m.tick(git_head="b") == []
    assert m.tick(gaming=False) == ["n48"]
    m.tick(gaming=True)
    m.tick(git_head="c")
    assert m.tick(gaming=False) == []


# --- eventos prontos ---

@pytest.mark.parametrize(("chave", "nome", "certo", "vizinho"), [
    ("n5", "clique", {"t": 1, "andando": True}, {"t": 50, "andando": False}),
    ("n20", "soltou", {"segurou_s": 6, "resumo": True}, {"segurou_s": 6, "resumo": False}),
    ("n22", "clique_casa", {"fora": True}, {"fora": False}),
    ("n27", "puxou_conversa", {"convite_ha_s": 7 * 3600}, {"convite_ha_s": 3600}),
    ("n30", "clique_chao", {"ponto": "fogueira"}, {"ponto": "casa"}),
    ("n33", "app", {"nome": "btop"}, {"nome": "firefox"}),
    ("n34", "app", {"nome": "systemsettings", "ha_s": 61}, {"nome": "systemsettings", "ha_s": 5}),
    ("n41", "clique", {"t": 1, "antes_do_balao": True}, {"t": 50}),
])
def test_eventos_simples(m, chave, nome, certo, vizinho) -> None:
    assert m.evento(nome, **vizinho) == []
    assert m.evento(nome, **{**certo, "t": 100}) == [chave]
    assert m.evento(nome, **{**certo, "t": 200}) == []  # o limite
    m.agora += base.LIMITES[chave][1]
    assert m.evento(nome, **{**certo, "t": 300}) == [chave]


def test_n40_vista_para_dois_duas_por_semana(m) -> None:
    assert m.evento("clique", t=1, ponto="pc") == []
    assert [m.evento("clique", t=t, ponto="parapeito") for t in (10, 30, 70)] == [["n40"], ["n40"], []]


def test_n6_perdeu_o_balao(m) -> None:
    assert m.evento("clique", t=1, balao_ha_s=11, balao_id=1) == []
    assert m.evento("clique", t=20, balao_ha_s=3, balao_id=1) == ["n6"]
    assert m.evento("clique", t=50, balao_ha_s=3, balao_id=1) == []  # 1 por balão
    assert m.evento("clique", t=90, balao_ha_s=3, balao_id=2) == ["n6"]


def test_n21_a_gata_primeiro(m) -> None:
    m.evento("clique_gata", t=10)
    assert m.evento("clique", t=16) == []
    m.evento("clique_gata", t=20)
    assert m.evento("clique", t=24) == ["n21"]
    m.evento("clique_gata", t=40)
    assert m.evento("clique", t=41) == []


def test_n23_guardou_antes_de_sair(m) -> None:
    m.tick(git_head="a")
    assert m.evento("app_fechou", nome="code") == []
    m.tick(git_head="b")
    assert m.evento("app_fechou", nome="firefox") == []
    m.agora += 200
    assert m.evento("app_fechou", nome="code") == ["n23"]
    assert m.evento("app_fechou", nome="code") == []


def test_n26_pulou_a_fala_uma_vez_por_cena(m) -> None:
    assert [m.evento("fala_pulada", vezes=v) for v in (1, 2, 3, 4)] == [[], [], ["n26"], []]


def test_n28_e_n29_a_troca_de_jeito(m) -> None:
    assert m.evento("jeito", para="rainha") == ["n28"]
    assert m.evento("jeito", para="normal") == ["n29"]
    assert m.evento("jeito") == []


def test_n31_na_hora_de_dormir(m) -> None:
    assert m.em(TERCA.replace(hour=19, minute=40)).evento("clique", t=1) == []
    assert m.em(TERCA.replace(hour=19, minute=55)).evento("clique", t=90) == ["n31"]
    assert m.evento("clique", t=95) == []


def test_n38_clique_no_compasso(m) -> None:
    assert [m.evento("clique", t=t) for t in (0, 0.5, 1.6, 2.0)] == [[]] * 4  # torto
    assert [m.evento("clique", t=t) for t in (10, 10.5, 11.02, 11.5)] == [[], [], [], ["n38"]]
    assert [m.evento("clique", t=t) for t in (20, 20.5, 21, 21.5)] == [[]] * 4


def test_eventos_pela_fila_do_tick(m) -> None:
    m.ctx["eventos_novos"] = [("clique_casa", {"fora": True})]
    assert m.tick() == ["n22"] and "eventos_novos" not in m.ctx


# --- o que vale para todas ---

@pytest.mark.parametrize("bloqueio", ["jogo", "estudando", "noite"])
def test_calada_nao_gasta_o_limite(m, bloqueio) -> None:
    m.ctx["relogio"] = (TERCA.replace(hour=21) if bloqueio == "noite" else TERCA).timestamp()
    m.ctx[bloqueio] = True
    assert base.soltar(m.ctx, "n7", "x") == []
    m.ctx.update({bloqueio: False, "relogio": TERCA.timestamp()})
    assert len(base.soltar(m.ctx, "n7", "x")) == 1


def test_memoria_pequena_sem_nomes_e_a_prova_de_lixo(tmp_path) -> None:
    m = Mundo(tmp_path)
    for i in range(200):
        base.memoria(m.ctx).por("fps", base.resumo(f"Jogo {i}"), i)
    m.toca("Nome da Faixa", artista="Artista", ate=20)
    arq = tmp_path / base.ARQUIVO
    dados = json.loads(arq.read_text())
    assert len(dados["fps"]) == base.TAMANHO["fps"] and arq.stat().st_size < 20_000
    assert "Faixa" not in arq.read_text() and "Jogo" not in arq.read_text()
    assert [p.name for p in tmp_path.iterdir()] == [base.ARQUIVO]
    arq.write_text("[lixo")
    assert Mundo(tmp_path).tick() == []


def test_parado_nao_grava(m, monkeypatch) -> None:
    m.tick(clima=tempo(), track=faixa())
    monkeypatch.setattr(base.os, "replace", lambda *a: pytest.fail("gravou sem mudança"))
    for i in range(120):
        m.tick(track=faixa(pos=float(i)))


def test_chega_ao_rosto_pelo_reactor(tmp_path) -> None:
    from wired.reacoes.atividade import Atividade
    from wired.reactions import Reactor, Taste
    t0 = TERCA.timestamp()
    relogio = [t0]
    r = Reactor(Taste(tmp_path / "g.json", tmp_path / "gosto.toml"), cleanup_file=tmp_path / "c.json",
                seen_file=tmp_path / "s.json", clock=lambda: relogio[0], sortear=lambda ctx, agora, rng: None,
                registro_file=tmp_path / "r.jsonl", estado_file=tmp_path / "e.json", boot_id="b",
                atividade=Atividade(tmp_path / "a.json"))
    for i in range(200):  # passa a pausa entre reações do diretor
        relogio[0] = t0 + i
        r.observe(Snapshot(ram=80.0 if i < 150 else 30.0, ram_txt="25.6/32G"), float(i))
    tocadas = [json.loads(x)["chave"] for x in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert "n8" in tocadas and (tmp_path / base.ARQUIVO).exists()


def test_catalogo_e_falas() -> None:
    falas = tomllib.loads(FALAS.read_text(encoding="utf-8"))
    assert [d.chave for d in NOVAS] == N == list(falas)
    assert set(GESTO_NOVAS.values()) <= set(GESTOS)
    assert set(N) - ATIVAS == {"n46"} and set(N) <= set(DEFS)  # n46 espera o hook do Claude
    raras = {c for c, (_v, janela) in base.LIMITES.items() if janela >= 7 * base.DIA_S} | {"n44"}
    for c in N:
        assert falas[c]["nome"] == DEFS[c].nome or c in ("n3", "n5")
        assert len(falas[c]["padrao"]) >= (2 if c in raras else 4), c

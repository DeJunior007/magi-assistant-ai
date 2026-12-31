"""Condessa companhia (A1): a reação chega ao corpo (b1) e o placar só conta o que se viu (b10)."""

from __future__ import annotations

import random
import time
from collections import Counter
from types import SimpleNamespace

import pytest
from wired import integration
from wired import rotinas_vida as rv
from wired.companhia import corpo
from wired.diretor import ENTRE_REACOES_S, Diretor
from wired.geometria import SANTUARIO
from wired.reacoes.catalogo import CENAS, DEFS
from wired.reactions import REACTIONS

ROTINAS = {"andar", "fogueira", "pc", "expr2"}


class Corpo:
    """Um ator de mentira: cada gesto ocupa 2,8 s, cada ida 6 s; anda e guarda o que tocou."""

    def __init__(self, hora=12 * 60, semente=1, rotinas=ROTINAS, **kw):
        self.t, self.livre_em, self.lugar, self.tocou = 0.0, 0.0, SANTUARIO.casa, []
        self.base = hora
        self.d = Diretor(rng=random.Random(semente), rotinas=rotinas, geo=SANTUARIO,
                         hora=lambda: (self.base + self.t / 60) % 1440, **kw)

    def passo(self, dt=0.5):
        self.t += dt
        d = self.d
        pedidos = d.tick(self.t, self.t < self.livre_em, "virada" if d.loop == "idle-virada" else "frente",
                         self.lugar, frozenset(SANTUARIO.pontos))
        for p in pedidos:
            if p[0] == "tocar":
                self.tocou.append((self.t, p[1]))
                self.livre_em = self.t + (0.2 if p[1] == "piscada" else 2.8)
            elif p[0] == "ir":
                self.lugar, self.livre_em = p[1], self.t + 6.0

    def ate(self, seg, dt=0.5):
        fim = self.t + seg
        while self.t < fim:
            self.passo(dt)

    def tags(self):
        return [t for _, t in self.tocou]


def parada(**kw) -> Corpo:
    """Acordada, em casa e sem rotina por um bom tempo."""
    c = Corpo(rotina_s=(9e5, 9e5), gesto=(9e5, 9e5), piscada=(9e5, 9e5), **kw)
    c.ate(2)
    return c


def test_mapa_so_tem_reacao_e_gesto_que_existem():
    chaves = {k if isinstance(k, str) else k[0] for k in [*DEFS, *CENAS, *REACTIONS]}
    pares = {f"{k[0]}/{k[1]}" for k in [*DEFS, *CENAS] if not isinstance(k, str)} | {"game_off/curto"}
    for nome, (gesto, prio) in corpo.REACOES.items():
        assert nome in (pares if "/" in nome else chaves), nome
        assert gesto in corpo.GESTOS and prio in (corpo.COMUM, corpo.IMPORTANTE)
    assert len(corpo.REACOES) >= 25
    assert corpo.gesto_da("fps_drop", "vergonha") != corpo.gesto_da("fps_drop") == ("confusa", 1)
    assert corpo.gesto_da("bom_dia", "qualquer") == corpo.gesto_da("bom_dia")
    assert corpo.gesto_da("atencao") is None and corpo.gesto_da("piscada_dupla") is None


def test_sem_a_folha_cai_para_o_gesto_vizinho():
    c = parada(rotinas={"andar"})
    assert c.d.pedir("rir", "reacao:x")
    c.ate(2)
    assert c.tags() == ["happy"]
    c.d.corpo = SimpleNamespace(folha=SimpleNamespace(tags={"idle"}))
    assert not c.d.pedir("rir", "clique") and not c.d.pedir("nao_existe", "clique")


def test_comum_nao_corta_a_rotina_e_some():
    c = parada()
    assert c.d.iniciar_rotina("pc")
    c.ate(20)
    assert c.d.rotina == "pc"
    assert c.d.pedir("feliz", "reacao:x")
    c.ate(12)
    assert c.d.rotina == "pc" and "happy" not in c.tags() and not c.d.mostrou


def test_comum_sai_quando_a_rotina_acaba_em_ate_8_s():
    c = parada()
    c.d._rotina_nome, c.d._rotina = "gesto", [("ficar", (5.0, 5.0), ())]
    c.passo()
    assert c.d.pedir("feliz", "reacao:x")
    c.ate(3)
    assert "happy" not in c.tags()
    c.ate(4)
    assert c.tags() == ["happy"] and list(c.d.mostrou) == ["reacao:x"]


@pytest.mark.parametrize(("causa", "prio"), [("reacao:x", corpo.IMPORTANTE), ("clique:cabeca", corpo.COMUM)])
def test_importante_e_clique_cortam_a_rotina(causa, prio):
    c = parada()
    c.d.iniciar_rotina("pc")
    c.ate(20)
    assert c.d.pedir("feliz", causa, prio)
    c.ate(7)
    assert c.d.rotina is None and "happy" in c.tags() and list(c.d.mostrou) == [causa]


def test_um_gesto_de_reacao_a_cada_25_s_e_o_clique_nao_espera():
    c = parada()
    assert c.d.pedir("feliz", "reacao:a")
    c.ate(5)
    assert not c.d.pedir("feliz", "reacao:b", corpo.IMPORTANTE)
    assert c.d.pedir("acenar", "clique:mao")
    c.ate(ENTRE_REACOES_S - 1)
    assert not c.d.pedir("feliz", "reacao:c")
    c.ate(3)
    assert c.d.pedir("feliz", "reacao:c")
    c.ate(3)
    assert c.tags() == ["happy", "acenar", "happy"]


def test_dormindo_falando_ou_ouvindo_nada():
    c = parada()
    c.d.fala(True)
    assert not c.d.pedir("feliz", "clique")
    c.d.fala(False)
    c.d.estado("listening")
    assert not c.d.pedir("feliz", "reacao:x", corpo.IMPORTANTE)
    n = Corpo(hora=23 * 60)
    n.ate(400)
    assert n.d.no_sono
    antes = n.tags()
    assert not n.d.pedir("alerta", "reacao:hot", corpo.IMPORTANTE) and not n.d.pedir("feliz", "clique")
    n.passo()
    assert n.d.no_sono and n.tags() == antes


def test_olhar_vira_e_volta():
    c = parada()
    assert c.d.pedir("olhar", "reacao:notificacao")
    c.ate(15)
    assert c.tags() == ["virar", "desvirar"] and c.d.loop == "idle"


def test_um_dia_com_200_eventos():
    """Das 8h às 20h, 200 reações espalhadas na proporção do uso real: ela mostra uma parte, nunca agitada,
    e a rotina continua sendo a vida dela."""
    rng = random.Random(7)
    pesos = {"sacada_olhar": 40, "torcida": 30, "notificacao": 25, "claude_espera": 8, "observando_hud": 15,
             "fps_drop": 6, "mao_no_queixo": 8, "suspiro": 8, "game_on": 5, "bom_dia": 1, "ideia": 5,
             "pedro_voltou": 6, "sorriso_canto": 6, "cabeca_ritmo": 6, "musica_dancante": 4, "hot": 2}
    c = Corpo(hora=8 * 60)
    quando = sorted(rng.uniform(5, 12 * 3600 - 60) for _ in range(200))
    aceitos, saiu, cortes = 0, [], 0
    for t in quando:
        while c.t < t:
            c.passo()
            saiu += [(c.t, x) for x in c.d.mostrou]
            c.d.mostrou.clear()
        chave = rng.choices(list(pesos), list(pesos.values()))[0]
        gesto, prio = corpo.gesto_da(chave)
        tinha = c.d.rotina
        ok = c.d.pedir(gesto, f"reacao:{chave}", prio)
        aceitos += ok
        cortes += bool(ok and tinha and prio >= corpo.IMPORTANTE)
    c.ate(30)
    saiu += [(c.t, x) for x in c.d.mostrou]
    acoes = [n for _, n in c.d.log_rotinas if n in rv.NOMES]
    print(f"200 eventos: {aceitos} aceitos, {len(saiu)} gestos, {cortes} cortes, {len(acoes)} rotinas;",
          Counter(x for _, x in saiu).most_common())
    ts = [t for t, _ in saiu]
    assert all(b - a >= ENTRE_REACOES_S - 0.5 for a, b in zip(ts, ts[1:], strict=False))
    assert 40 <= len(saiu) <= 160
    assert len(acoes) >= 100 and cortes <= 40


# ---------------------------------------------------------------- WiredUI e placar


@pytest.fixture
def ui(monkeypatch):
    u = integration.WiredUI(tela="santuario")
    if u.condessa_diretor is None:
        pytest.skip("sem a folha da Condessa")
    u.condessa_diretor.hora = lambda: 12 * 60
    u.condessa_diretor.atividade = lambda: "acordada"
    return u


def test_reacao_do_reactor_vira_pedido_ao_corpo(ui, monkeypatch):
    pedidos = []
    monkeypatch.setattr(ui.condessa_diretor, "pedir", lambda *a: pedidos.append(a) or True)
    r = ui.reactor
    r._log("cena", "bom_dia", "teste", 1.0)
    r._log("atencao", "atencao:fps", "teste", 1.0)
    r._log("repouso", "repouso", "teste", 1.0)
    ui._corpo_tick()
    assert pedidos == [("acenar", "reacao:bom_dia", corpo.IMPORTANTE)] and not r.para_o_corpo
    ui.magui_state = "listening"
    assert not ui.gesto("feliz", "clique")
    assert len(pedidos) == 1


def test_o_ator_de_verdade_faz_o_gesto(ui):
    ator, d = ui.condessa, ui.condessa_diretor
    t, visto = time.monotonic() + 1, set()  # o player conta do relógio de verdade
    fim = t + 12
    ator.tick(t)
    assert ui.gesto("acenar", "clique:mao") and not d.mostrou
    while t < fim:
        t += 0.05
        ator.tick(t)
        visto.add(ator.player.tag)
    assert "acenar" in visto and list(d.mostrou) == ["clique:mao"]


def test_dizer(ui):
    assert ui.dizer("Oi.", secs=3.0) and ui.snap.caption == "Oi."
    assert not ui.dizer("De novo.")  # o intervalo entre falas
    assert ui.dizer("Resposta ao clique.", prio=3)
    ui.caption = "ela falando"
    assert not ui.dizer("Por cima, não.", prio=3)


def _truque(ui, mostra: bool):
    dr, agora = ui.reactor.diretor, 1_800_000_000.0
    dr.truque_em, dr.truque_visto = agora, not dr.exige_corpo
    if mostra:
        ui.condessa_diretor.mostrou.append("reacao:truque")
    ui._corpo_tick()
    dr._pendentes(agora + dr.vida["truque_aplauso_s"] + 1)
    return ui.reactor.placar.hoje(agora)


def test_truque_que_nao_apareceu_nao_conta(ui):
    assert _truque(ui, mostra=False) == (0, 0)
    assert _truque(ui, mostra=True) == (0, 1)


def test_trabalho_na_madrugada_nao_conta(ui, monkeypatch):
    r, pontos = ui.reactor, []
    monkeypatch.setattr(r.placar, "ativo", lambda *a: pontos.append(a))
    r._placar_tick({"inatividade_s": 0.0}, [], 0.0)
    r._placar_tick({"inatividade_s": 0.0, "jogo": True, "claude": True}, [], 0.0)
    assert not pontos
    r._placar_tick({"inatividade_s": 0.0, "jogo": True}, [], 0.0)
    assert len(pontos) == 1

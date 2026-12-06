"""I2 do SDD ``santuario-cenario-inteiro`` (D5): num tema, a rotina sem lugar sai do sorteio; dormir nunca sai
(sem lugar, ela dorme sentada na casa). Um lugar inventado, sem chá, parapeito, pétala nem PC."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from wired import condessa_ator as ca
from wired import condessa_estado as ce
from wired import geometria_tema as gt
from wired import rotinas_vida as rv
from wired.diretor import Diretor
from wired.geometria import SANTUARIO

#: só a casa e um banco: nada de chá, parapeito, pétala ou PC
SEM_LUGARES = {
    "pisos": {"baixo": 990, "cima": 560},
    "limites": {"baixo": [900, 1800], "cima": [900, 1750]},
    "troca": "borda",
    "borda_pets_x": 690,
    "pontos": {"casa": [1450, "baixo"], "banco": [1150, "baixo"], "jirau": [1300, "cima"]},
    "rotinas": {"onigiri": "casa", "cha": "", "parapeito": "", "petala": ""},
    "pets": {"gata": {"casa": [1570, "baixo"], "banco": [1270, "baixo"], "jirau": [1450, "cima"]}},
}


def _geo(bruto=SEM_LUGARES):
    geo, erros = gt.ler(bruto, "lugar-teste")
    assert erros == []
    return geo


def _ctx(**kw):
    disp = frozenset({"andar", "pc", "parapeito", "petala", "onigiri", "cha", "fogueira"})
    base = dict(rng=random.Random(1), pontos={"onigiri": "casa"}, casa="casa", disponiveis=disp,
                alcanca=frozenset({"casa"}), dia=True, tarde=True, gestos=("acenar",))
    return rv.Contexto(**{**base, **kw})


def test_sem_ponto_num_tema_nao_cabe():
    c = _ctx(tema=True)
    cabem = {a.nome for a in rv.ACOES if a.cabe(c)}
    assert cabem == {"onigiri", "olhar", "gesto"}


def test_sem_ponto_no_palco_antigo_e_onde_ela_esta():
    c = _ctx(tema=False)
    assert {"parapeito", "petala", "cha", "pc"} <= {a.nome for a in rv.ACOES if a.cabe(c)}


def test_a_noite_sem_ponto_e_na_casa():
    passos = rv.noite(_ctx(pontos={}))
    assert passos[0] == ("ir", "casa") and ("t", "fogueira:sentar", rv.S) in passos


def test_o_sorteio_nunca_escolhe_uma_rotina_sem_lugar():
    c = _ctx(tema=True)
    for semente in range(40):
        a = rv.sortear(_ctx(tema=True, rng=random.Random(semente)), reserva=True)
        assert a is None or a.nome in {"onigiri", "olhar", "gesto"}
    assert rv.sortear(c, reserva=False) is not None


class Sim:
    """O ator de verdade (sem pintar) com o diretor, numa geometria de tema, com relógio injetado."""

    def __init__(self, quando: datetime, geo, semente=3, jogo=lambda t: False):
        self.ini, self.t = quando, 0.0
        self.a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=geo)
        self.rast = ce.Rastreador()
        self.d = Diretor(rng=random.Random(semente), rotinas=self.a.rotinas_disponiveis(), hora=self._hora,
                         geo=geo)
        self.a.diretor = self.d
        self.d.atividade = lambda: self.rast.atual.atividade
        self.d.jogo = lambda: jogo(self.t)
        self.rotinas: list[str] = []
        self.lugares: set[str | None] = set()
        self._estado_t = -1.0

    def _hora(self):
        n = self.ini + timedelta(seconds=self.t)
        return n.hour * 60 + n.minute + n.second / 60

    def rodar(self, ate: float, parar=None) -> bool:
        while self.t < ate:
            if self.t - self._estado_t >= 1.0:
                self._estado_t = self.t
                self.rast.atualizar(self.ini + timedelta(seconds=self.t), None, vigilia=self.d.em_vigilia)
            _, prazo = self.a.tick(self.t)
            r = self.d.rotina
            if r and (not self.rotinas or self.rotinas[-1] != r):
                self.rotinas.append(r)
            if not self.a.andando:
                self.lugares.add(self.a.lugar)
            if parar is not None and parar(self):
                return True
            self.t = min(max(self.t + 0.01, prazo), ate)
        return False


def test_o_dia_num_tema_sem_lugares_nada_quebra_e_nada_sai_do_lugar():
    geo = _geo()
    s = Sim(datetime(2026, 12, 2, 13, 0), geo)
    s.rodar(3 * 3600)   # a tarde: o chá teria vez
    assert s.rotinas and set(s.rotinas) <= {"onigiri", "olhar", "gesto", "voltar"}
    assert s.lugares <= {*geo.pontos, None}


def test_a_noite_num_tema_sem_fogueira_ela_dorme_sentada_na_casa():
    geo = _geo()
    assert "noite" not in geo.rotinas
    s = Sim(datetime(2026, 12, 2, 19, 55), geo, semente=5)
    assert s.rodar(2 * 3600, lambda s: s.a.player.loop_final in rv.LOOPS_SONO and not s.a.ocupado)
    assert s.a.lugar == "casa" and s.a.player.loop_final in (rv.DS, rv.DD)
    assert not s.a.fogo_aceso or "braseiro" not in geo.itens   # sem item, nenhum fogo aparece
    assert not [e for e in s.a.elementos() if type(e).__name__ in ("Braseiro", "Fogueira")]


def test_o_quarto_continua_igual():
    s = Sim(datetime(2026, 12, 2, 8, 0), SANTUARIO, semente=11)
    s.rodar(2 * 3600)
    assert {"pc", "parapeito", "petala"} & set(s.rotinas)
    assert not s.d.do_tema

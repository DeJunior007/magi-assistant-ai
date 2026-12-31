"""M1 do SDD ``condessa-rotinas``: o ritmo das ações no santuário, o fim no repouso e a noite com jogo."""

import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

from wired import condessa_ator as ca  # noqa: E402
from wired import condessa_estado as ce  # noqa: E402
from wired import rotinas_vida as rv  # noqa: E402
from wired.diretor import ROTINA_S, Diretor  # noqa: E402
from wired.geometria import PALCO_PIXEL, SANTUARIO  # noqa: E402
from wired.integration import WiredUI  # noqa: E402

TODAS = ca.ROTINAS_COM_DISSOLVE


class Sim:
    """O ator de verdade no santuário, sem pintar, com o estado comum a 1 Hz (como o HUD) e relógio injetado.

    ``trilha``: (hora em s desde o início, evento) de cada mudança de ação, sono e vigília."""

    def __init__(self, quando: datetime, jogo=lambda s: False, semente=5, sem=frozenset()):
        self.ini, self.jogo = quando, jogo
        self.t = 0.0
        self.a = ca.CondessaAtor(relogio=lambda: 0.0, diretor=False, geo=SANTUARIO)
        self.rast = ce.Rastreador()
        self.d = Diretor(rng=random.Random(semente), rotinas=self.a.rotinas_disponiveis() - sem,
                         hora=self._hora, geo=SANTUARIO)
        self.a.diretor = self.d
        self.d.atividade = lambda: self.rast.atual.atividade
        self.d.jogo = lambda: self.jogo(self.t)
        self.trilha: list[tuple[float, str]] = []
        self.tags: list[str] = []
        self._antes = (None, None, None)
        self._estado_t = -1.0

    def _hora(self):
        n = self.ini + timedelta(seconds=self.t)
        return n.hour * 60 + n.minute + n.second / 60

    def rodar(self, ate: float, parar=None):
        while self.t < ate:
            if self.t - self._estado_t >= 1.0:
                self._estado_t = self.t
                self.rast.atualizar(self.ini + timedelta(seconds=self.t), None, vigilia=self.d.em_vigilia)
            _, prazo = self.a.tick(self.t)
            agora = (self.d.rotina, self.d.no_sono, self.d.em_vigilia)
            for antes, novo, nome in zip(self._antes, agora, ("rotina", "sono", "vigilia"), strict=True):
                if antes != novo:
                    self.trilha.append((self.t, f"{nome}:{novo}"))
            self._antes = agora
            c = self.a.player._clipe
            if not self.tags or self.tags[-1] != c.tag:
                self.tags.append(c.tag)
            if parar is not None and parar(self):
                return True
            self.t = min(max(self.t + 0.01, prazo), ate)
        return False

    def eventos(self, prefixo: str) -> list[tuple[float, str]]:
        return [(t, e.split(":", 1)[1]) for t, e in self.trilha if e.startswith(prefixo + ":")]

    def acoes(self) -> list[tuple[float, str]]:
        return [(t, n) for t, n in self.eventos("rotina") if n in rv.NOMES]


def _acordadas(s: Sim) -> list[tuple[float, float]]:
    """(de, até) de cada vez que ela esteve fora do sono depois do primeiro adormecer."""
    ev = s.eventos("sono")
    ini = next(i for i, (_, v) in enumerate(ev) if v == "True")
    ev = ev[ini:]
    return [(ev[i][0], ev[i + 1][0]) for i in range(1, len(ev) - 1, 2)]


# ---------------------------------------------------------------- dia


@pytest.mark.parametrize("sem", [frozenset(), TODAS])
def test_dia_uma_acao_a_cada_1_a_3_min_sem_repetir(sem, monkeypatch):
    monkeypatch.setattr(ca.CondessaAtor, "_gata_vem", lambda _a: True)  # a do parapeito é o carinho na gata
    s = Sim(datetime(2026, 12, 2, 8, 0), semente=11, sem=sem)
    s.rodar(5 * 3600)  # até as 13h, sem cochilos
    ac = s.acoes()
    assert all(a[1] != b[1] for a, b in zip(ac, ac[1:], strict=False))
    fins = [t for t, e in s.eventos("rotina") if e == "None"]
    for (t0, nome), (t1, _) in zip(ac, ac[1:], strict=False):
        assert t1 - t0 >= rv.RITMO_S[0]
        fim = next(t for t in fins if t > t0)
        # a próxima vem dentro do ritmo ou logo que a anterior acaba (o respiro e um gesto/piscada em curso)
        assert t1 - t0 <= rv.RITMO_S[1] + 5 or t1 - fim <= rv.RESPIRO_S[1] + 5, (nome, t1 - t0, t1 - fim)
    for ini in range(0, 5 * 3600 - 1800, 600):
        assert 10 <= sum(ini <= t < ini + 1800 for t, _ in ac) <= 30
    if not sem:
        assert {n for _, n in ac} == {"pc", "parapeito", "petala", "onigiri"}  # o chá é à tarde
    else:
        assert "pc" in {n for _, n in ac} and not {n for _, n in ac} & TODAS  # sem as folhas: a reserva


def test_as_quatro_rotinas_ligadas_so_no_santuario():
    """D6: o Pedro viu V/04 a V/07 e ligou as quatro; a tela "pixel" não muda."""
    santo = ca.CondessaAtor(diretor=False, geo=SANTUARIO).rotinas_disponiveis()
    pixel = ca.CondessaAtor(diretor=False, geo=PALCO_PIXEL).rotinas_disponiveis()
    assert TODAS <= santo and not pixel & TODAS and santo - TODAS == pixel


def test_cochilo_acaba_a_acao_no_repouso():
    s = Sim(datetime(2026, 12, 2, 10, 0))
    assert s.rodar(3600, lambda s: s.a.player.loop_final == rv.D and s.d.rotina == "pc" and not s.a.ocupado)
    t0, s.tags = s.t, []
    s.rast.atualizar = lambda *a, **k: None
    s.rast.atual = ce.Estado("cochilando")
    assert s.rodar(t0 + 12, lambda s: s.d.rotina is None)
    i = s.tags.index("costas2:parar-digitar")
    assert "costas2:desvirar-costas" in s.tags[i:] and "costas2:comecar-digitar" not in s.tags[i:]
    s.rodar(s.t + 20)
    assert s.d.rotina is None and s.a.player.loop_final == "dormindo"  # o cochilo de sempre


def test_bloco_corta_so_para_encerrar():
    passos = rv.pc(rv.Contexto(random.Random(1), {"pc": "terminal"}, "casa"))
    assert passos[0] == ("ir", "terminal") and passos[-1] == ("ir", "casa")
    marcas = {p[1] for p in passos if p[0] == "marca"}
    assert {p[1] for p in passos if p[0] == "bloco"} <= marcas
    assert rv.cortar(passos, "casa") == [("ir", "casa")]
    assert rv.cortar(passos, "sair")[0] == ("t", "costas2:desvirar-costas", "idle")


# ---------------------------------------------------------------- noite


def test_noite_sem_jogo_e_a_de_hoje():
    s = Sim(datetime(2026, 12, 2, 19, 50))
    s.rodar(10 * 3600)  # até 5h50
    assert not _acordadas(s) and not s.eventos("vigilia")[1:]
    assert all(t < 600 for t, _ in s.acoes())  # nada depois das 20h


@pytest.mark.parametrize("semente", [1, 2, 3])
def test_noite_com_jogo_acorda_as_vezes(semente):
    s = Sim(datetime(2026, 12, 2, 19, 50), jogo=lambda t: True, semente=semente)
    s.rodar(10 * 3600)
    ac = _acordadas(s)
    assert 10 <= len(ac) <= 20
    sono = [t for t, v in s.eventos("sono") if v == "True"]
    assert sono[0] < 600 + 420  # 20h: foi dormir como hoje
    for (de, ate), dormiu in zip(ac, sono, strict=False):
        assert 25 * 60 <= de - dormiu <= 45 * 60 + 2
        assert 4 * 60 <= ate - de <= 8 * 60, ate - de
        n = [x for t, x in s.acoes() if de <= t < ate]
        assert 1 <= len(n) <= 2 and n[0] in TODAS | {"pc"}  # a 1ª é de verdade
    i = s.tags.index("fogueira:dormindo-sentada")
    assert s.tags[i + 1] == "fogueira:acordar"  # o espreguiçar é dele


def test_jogo_fecha_com_ela_acordada_volta_a_dormir():
    aberto = [True]
    s = Sim(datetime(2026, 12, 2, 19, 50), jogo=lambda t: aberto[0], semente=4)
    assert s.rodar(3 * 3600, lambda s: s.d.em_vigilia and s.a.player.loop_final == rv.D and not s.a.ocupado)
    aberto[0] = False
    t0, s.tags = s.t, []
    assert s.rodar(t0 + 60, lambda s: s.d.no_sono and not s.a.ocupado)
    i = s.tags.index("costas2:desvirar-costas")
    assert "costas2:comecar-digitar" not in s.tags
    assert "fogueira:sentar" in s.tags[i:] and s.tags[-1] in rv.LOOPS_SONO
    s.rodar(s.t + 2 * 3600)
    assert s.d.no_sono and not s.d.em_vigilia


def test_jogo_abre_com_ela_deitada_boceja_de_pe():
    for semente in range(20):
        t_jogo = 3600.0
        s = Sim(datetime(2026, 12, 2, 19, 50), jogo=lambda t, j=t_jogo: t > j, semente=semente)
        s.rodar(t_jogo)
        if s.a.player.loop_final == rv.DD:
            break
    else:
        pytest.fail("nenhuma semente deitou")
    assert s.rodar(s.t + 3600, lambda s: s.d.em_vigilia)
    s.tags = []
    s.rodar(s.t + 45)
    assert [t for t in s.tags if t in ("fogueira:erguer", "desvirar", "expr2:bocejo")] == [
        "fogueira:erguer", "desvirar", "expr2:bocejo"]


def test_fala_na_vigilia_e_de_manha_o_dia_comeca():
    s = Sim(datetime(2026, 12, 3, 4, 0), jogo=lambda t: True, semente=8)
    assert s.rodar(7200, lambda s: s.d.em_vigilia and s.d.rotina == "pc" and s.a.player.loop_final == rv.D
                   and not s.a.ocupado)
    s.d.fala(True)
    t0 = s.t
    assert s.rodar(t0 + 3, lambda s: s.a.player.loop_final == "idle" and not s.a.ocupado)
    s.d.fala(False)
    v = rv.Vigilia(random.Random(0))
    v.ativa = True
    assert v.passo(10.0, noite=False, jogo=True, dormindo=False) is None and not v.ativa


# ---------------------------------------------------------------- palco antigo, estado, sinal e placa


def test_palco_antigo_segue_como_era():
    d = Diretor(rotinas={"andar", "pc"}, geo=PALCO_PIXEL)
    assert not d.vida and d.rotina_s == ROTINA_S and not d._encerrar()
    assert Diretor(rotinas={"andar", "pc"}).rotina_s == ROTINA_S
    assert Diretor(rotinas={"andar", "pc"}, geo=SANTUARIO).rotina_s == rv.RITMO_S


def test_estado_comum_acordado_na_vigilia():
    noite = datetime(2026, 12, 2, 23, 0)
    assert ce.estado(noite, None).atividade == "dormindo"
    assert ce.estado(noite, None, vigilia=True).atividade == "acordada"


def test_sinal_de_jogo_e_placa(monkeypatch, tmp_path):
    monkeypatch.setenv("MAGI_CONDESSA_ESTADO_FILE", str(tmp_path / "e.json"))
    ui = WiredUI(tela="santuario")
    d = ui.condessa_diretor
    assert not d.jogo()
    ui.set_jogo((None, "MINECRAFT"), None, mono=0.0)
    assert not d.jogo()  # o debounce dos acessórios: 5 s para entrar
    ui.set_jogo((None, "MINECRAFT"), None, mono=6.0)
    assert d.jogo()
    ui.set_jogo(None, None, mono=7.0)
    assert d.jogo()
    ui.set_jogo(None, None, mono=10.0)
    assert not d.jogo()
    ui.estado_condessa = ce.Estado("dormindo")
    assert ui.main._condessa_estado() == "acordada"  # hora de dormir, mas ela ainda está de pé
    d.loop = rv.DS
    assert ui.main._condessa_estado() == "dormindo"

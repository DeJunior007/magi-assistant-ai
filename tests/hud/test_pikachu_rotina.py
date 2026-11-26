"""A Condessa e o Pikachu (acordo do Conselho 2026-11-26): habituação, gata, sorriso, prioridade e log."""
import json
from datetime import datetime

from wired.emulador import Emulacao
from wired.pikachu_rotina import DIAS_ARREPIO, Rotina


def _t(d, h=15, m=0):
    return datetime(2026, 11, d, h, m).timestamp()


def test_habituacao_fala_na_primeira_do_dia_e_depois_de_3h(tmp_path):
    r = Rotina(tmp_path / "pk.json")
    assert r.chegou(_t(26, 15))  # 1ª do dia
    r.saiu(_t(26, 16))
    assert not r.chegou(_t(26, 17))  # 1 h depois: só o rosto
    r.saiu(_t(26, 18))
    assert r.chegou(_t(26, 21, 30))  # 3 h 30 sem emulador
    assert r.chegou(_t(27, 9))  # outro dia
    linhas = [json.loads(x) for x in r.log_file.read_text().splitlines()]
    assert [x["legenda"] for x in linhas if x["ev"] == "chegada"] == [True, False, True, True]


def test_estado_persiste_entre_sessoes(tmp_path):
    Rotina(tmp_path / "pk.json").chegou(_t(26, 15))
    assert not Rotina(tmp_path / "pk.json").chegou(_t(26, 15, 30))


def test_gata_arrepia_nos_5_primeiros_dias_diferentes(tmp_path):
    r = Rotina(tmp_path / "pk.json")
    for d in range(1, DIAS_ARREPIO + 1):
        assert r.gata_arrepia(_t(d))
        r.chegou(_t(d))
        r.chegou(_t(d, 20))  # duas sessões no mesmo dia contam 1
    assert r.gata_arrepia(_t(DIAS_ARREPIO))  # o 5º dia de novo ainda conta
    assert not r.gata_arrepia(_t(DIAS_ARREPIO + 1))


def test_sorriso_uma_vez_por_dia(tmp_path):
    r = Rotina(tmp_path / "pk.json")
    assert r.pode_sorrir(_t(26))
    r.sorriu(_t(26))
    assert not r.pode_sorrir(_t(26, 22)) and r.pode_sorrir(_t(27))


class _Pk:
    def __init__(self):
        self.eventos, self.gata_arrepia = [], None


def _ui():
    from wired.integration import WiredUI
    ui = WiredUI()
    ui._pk_elemento = _Pk()
    return ui


def test_chegada_rosto_antes_da_legenda_e_por_cima_da_game_on():
    from wired import integration as it
    ui = _ui()
    pk, r = ui._pk_elemento, ui.reactor
    assert r.dizer("Modo jogo. Eu monitoro, você joga.", 100.0, prio=2)  # a game_on chegou antes
    ui.set_emulacao(Emulacao("ryujinx", True, letsgo=True), mono=100.0, wall=_t(26))
    assert pk.gata_arrepia is True
    pk.eventos.append("chegou")
    ui._pikachu_tick(101.0, _t(26))
    rosto = r.active(101.0)
    assert rosto is not None and (rosto.eyes, rosto.mouth) == ("B7", "C12")
    assert r.caption(101.0) == "Modo jogo. Eu monitoro, você joga."  # a legenda ainda não subiu
    ui._pikachu_tick(101.0 + it.PK_FALA_ATRASO_S, _t(26))
    t = r.taste.lines_for("pikachu")
    assert r.caption(103.5) in t["pokemon"] + t["letsgo"]
    assert "Pikachu" not in " ".join(t["pokemon"] + t["nintendo"] + t["letsgo"])


def test_segunda_chegada_do_dia_so_rosto_e_faisca_uma_por_sessao():
    ui = _ui()
    pk, r = ui._pk_elemento, ui.reactor
    ui.set_emulacao(Emulacao("cemu", False), mono=0.0, wall=_t(26))
    pk.eventos.append("chegou")
    ui._pikachu_tick(0.0, _t(26))
    ui._pikachu_tick(3.0, _t(26))
    assert r.caption(3.0) in r.taste.lines_for("pikachu")["nintendo"]
    pk.eventos.append("faisca")
    ui._pikachu_tick(10.0, _t(26))
    assert r.active(10.2).eyes == "B9"  # susto
    pk.eventos.append("faisca")
    ui._pikachu_tick(20.0, _t(26))
    assert r.active(20.0) is None or r.active(20.0).eyes != "B9"  # 1 por sessão
    pk.eventos.append("saiu")
    ui.set_emulacao(None, mono=30.0, wall=_t(26, 15, 30))
    ui._pikachu_tick(30.0, _t(26, 15, 30))
    assert r.active(30.1).look == "radio"
    r.line = None
    ui.set_emulacao(Emulacao("cemu", False), mono=400.0, wall=_t(26, 16))
    pk.eventos.append("chegou")
    ui._pikachu_tick(400.0, _t(26, 16))
    ui._pikachu_tick(403.0, _t(26, 16))
    assert r.caption(403.0) is None  # habituação: só o rosto

"""A3: quando ela pode puxar assunto (s3, s5, s6) e o registro (b9)."""

from __future__ import annotations

import json
import time

import pytest

from hud.wired import gravador
from hud.wired.companhia import teto as t_
from hud.wired.companhia.teto import Teto, ler_registro

HORA, DIA = 3600.0, 86400.0
MANHA = time.mktime((2026, 10, 12, 5, 0, 0, 0, 0, -1))


class Relogio:
    t = MANHA

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def mesa(tmp_path):
    relogio = Relogio()

    def abrir() -> Teto:
        assert gravador.esperar()
        return Teto(tmp_path / "teto.json", relogio)

    abrir.relogio, abrir.estado = relogio, tmp_path / "teto.json"
    yield abrir
    assert gravador.esperar()


def test_tres_por_hora_a_toa(mesa):
    t = mesa()
    for i in range(3):
        assert t.pode("v1", "a_toa")
        t.anotar("v1", f"v1.{i}", True)
    assert t.motivo("v1", "a_toa") == "hora_cheia"
    mesa.relogio.t += HORA
    assert mesa().pode("v1", "a_toa")


@pytest.mark.parametrize("onde", ["foco", "jogo", "chamada", "jogando", "no_flow"])
def test_zero_em_foco_jogo_e_chamada(mesa, onde):
    t = mesa()
    assert t.motivo("v1", onde) == onde
    assert t.motivo("v1", ("a_toa", onde)) == onde
    assert t.pode("serio:k4", onde) and t.pode("clique:c1", onde)


def test_quatorze_por_dia_e_o_dia_vira_as_4h(mesa):
    t = mesa()
    for i in range(14):
        assert t.pode("v1", "a_toa"), i
        t.anotar("v1", "v1.x", True)
        mesa.relogio.t += HORA
    t = mesa()
    assert t.motivo("v1", "a_toa") == "dia_cheio"
    assert t.pode("serio:k4", "a_toa")
    mesa.relogio.t = MANHA + 22.9 * HORA  # 3h54
    assert not t.pode("v1", "a_toa")
    mesa.relogio.t = MANHA + 23.1 * HORA
    assert t.pode("v1", "a_toa")


def test_clique_nao_conta_e_serio_conta(mesa):
    t = mesa()
    for _ in range(40):
        t.anotar("clique:c1", "c1.x", True)
    assert t.pode("v1", "a_toa")
    for _ in range(3):
        t.anotar("serio:k4", "k4.x", True)
    assert not t.pode("v1", "a_toa")


def test_shh_vale_uma_hora(mesa):
    t = mesa()
    t.shh()
    t = mesa()
    assert t.motivo("v1", "a_toa") == "shh"
    assert t.pode("serio:k4", "a_toa") and t.pode("clique:c1", "a_toa")
    mesa.relogio.t += HORA
    assert t.pode("v1", "a_toa")


def test_duas_recusas_calam_o_assunto_por_7_dias(mesa):
    t = mesa()
    t.agora_nao("v1")
    assert t.motivo("d6", "a_toa") == "agora_nao"  # 1 h para tudo
    mesa.relogio.t += HORA
    assert t.pode("v1", "a_toa")
    t = mesa()
    t.agora_nao("v1")
    mesa.relogio.t += HORA
    assert t.motivo("v1", "a_toa") == "recusado" and t.pode("d6", "a_toa")
    mesa.relogio.t += 7 * DIA
    assert t.pode("v1", "a_toa")
    t.agora_nao("v1")  # a conta recomeçou
    mesa.relogio.t += HORA
    assert t.pode("v1", "a_toa")


def test_recusas_de_assuntos_diferentes_ou_muito_longe_nao_somam(mesa):
    t = mesa()
    t.agora_nao("v1")
    t.agora_nao("d6")
    mesa.relogio.t += 31 * DIA
    t.agora_nao("v1")
    mesa.relogio.t += HORA
    assert t.pode("v1", "a_toa") and t.pode("d6", "a_toa")


def test_dois_ignorados_seguidos(mesa):
    t = mesa()
    t.ignorou()
    t.reagiu()
    t.ignorou()
    assert t.pode("v1", "a_toa")
    t = mesa()
    t.ignorou()
    assert t.motivo("v1", "a_toa") == "ignorada"
    mesa.relogio.t += HORA
    assert t.pode("v1", "a_toa")
    t.ignorou()
    assert t.pode("v1", "a_toa")


def test_registro_so_tem_nome(mesa):
    t = mesa()
    t.anotar("v1", "v1.abc", True)
    t.anotar("v1", "v1", False, t.motivo("v1", "jogo"))
    t.anotar("v1", "uma frase dele, inteira", False, "motivo com espaço")
    linhas = ler_registro(t.registro_file)
    assert linhas[0] == {"t": round(MANHA), "tipo": "v1", "id": "v1.abc", "saiu": True, "motivo": ""}
    assert linhas[1]["motivo"] == "jogo" and linhas[1]["saiu"] is False
    assert " " not in linhas[2]["id"] + linhas[2]["motivo"]


def test_barrada_repetida_nao_enche_o_registro(mesa):
    t = mesa()
    for _ in range(50):
        t.anotar("v1", "v1", False, "jogo")
        mesa.relogio.t += 1
    assert len(ler_registro(t.registro_file)) == 1


def test_registro_gira(mesa, monkeypatch):
    monkeypatch.setattr(t_, "GIRO_BYTES", 400)
    t = mesa()
    for i in range(30):
        t.anotar("v1", f"v1.{i}", True)
    arqs = [t.registro_file, t.registro_file.with_name(t.registro_file.name + ".1")]
    assert all(a.stat().st_size < 600 for a in arqs)
    assert ler_registro(t.registro_file)[-1]["id"] == "v1.29"


@pytest.mark.parametrize("lixo", [
    "", "{", "[]", '{"saidas": 1, "ate": [], "mudos": {"v1": "x"}, "ignorados": "a"}'])
def test_estado_corrompido_nao_derruba(mesa, lixo):
    mesa.estado.write_text(lixo, encoding="utf-8")
    t = mesa()
    assert t.pode("v1", "a_toa")
    t.anotar("v1", "v1.x", True)
    assert gravador.esperar()
    assert len(json.loads(mesa.estado.read_text())["saidas"]) == 1


def test_relogio_que_andou_para_tras_nao_cala_para_sempre(mesa):
    t = mesa()
    mesa.relogio.t += 300 * DIA
    t.shh()
    t.agora_nao("v1")
    t.agora_nao("v1")
    mesa.relogio.t = MANHA
    assert mesa().pode("v1", "a_toa")

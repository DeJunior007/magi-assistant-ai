"""O HUD dorme (specs/pc-leve-ayanami, frente C): estados, ritmo e leitura dos sinais."""

from __future__ import annotations

import itertools
import sys
import time
from pathlib import Path

import pytest
from PySide6.QtWidgets import QWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))

import gamerhud  # noqa: E402
from wired import sono_hud as s  # noqa: E402

from .test_wired_integration import make_hud  # noqa: E402, F401 - fixture do HUD real


def test_decidir_dormindo_ganha_de_tudo():
    assert s.decidir(False, False, True, False) == s.DORMINDO
    assert s.decidir(True, True, True, False) == s.DORMINDO
    assert s.decidir(True, False, False, True) == s.DORMINDO


def test_decidir_cochilo_e_acordado():
    assert s.decidir(True, False, True, True) == s.COCHILO
    assert s.decidir(True, False, True, False) == s.ACORDADO


def test_prazo_por_estado():
    assert s.prazo(s.ACORDADO, 10.03, 10.0) == 10.03
    assert s.prazo(s.COCHILO, 10.03, 10.0) == 10.0 + 1.0 / s.COCHILO_QPS
    assert s.prazo(s.COCHILO, 12.0, 10.0) == 12.0  # quem já pedia devagar continua devagar
    assert s.prazo(s.DORMINDO, 10.03, 10.0) == 10.0 + s.DORMINDO_S


def test_dpms(tmp_path):
    d = tmp_path / "card1-DP-2"
    d.mkdir()
    (d / "dpms").write_text("Off\n")
    assert s.dpms_ligado("DP-2", str(tmp_path)) is False
    (d / "dpms").write_text("On\n")
    assert s.dpms_ligado("DP-2", str(tmp_path)) is True
    assert s.dpms_ligado("HDMI-A-1", str(tmp_path)) is True  # sem arquivo: ligado
    assert s.dpms_ligado(None, str(tmp_path)) is True


def test_ler_linha():
    assert s.ler_linha(False, "ocioso\n") is True
    assert s.ler_linha(True, "ativo\n") is False
    assert s.ler_linha(True, "sem-suporte\n") is True


def test_estado_sem_qt_e_desligado(monkeypatch):
    monkeypatch.setenv("MAGI_SONO", "1")  # o conftest desliga o sono nos testes do HUD
    sono = s.SonoHud(parent=None, conector=lambda: None, relogio=lambda: 0.0)
    assert sono.estado(True) == s.ACORDADO
    sono.ocioso = True
    assert sono.estado(True) == s.COCHILO
    sono.bloqueada = True
    assert sono.estado(True) == s.DORMINDO
    monkeypatch.setenv("MAGI_SONO", "0")
    desligado = s.SonoHud(parent=None)
    desligado.ocioso = desligado.bloqueada = True
    assert desligado.estado(True) == s.ACORDADO
    assert desligado.estado(False) == s.DORMINDO


def test_monitor_relido_so_a_cada_dpms_s(monkeypatch):
    monkeypatch.setenv("MAGI_SONO", "1")
    t = [0.0]
    lidas = []
    monkeypatch.setattr(s, "dpms_ligado", lambda c: lidas.append(c) or True)
    sono = s.SonoHud(parent=None, conector=lambda: "DP-2", relogio=lambda: t[0])
    sono.estado(True)
    t[0] = 1.0
    sono.estado(True)
    t[0] = 2.5
    sono.estado(True)
    assert lidas == ["DP-2", "DP-2"]


def test_coberto_dorme_so_depois_de_um_tempo_e_acorda_na_hora(monkeypatch):
    monkeypatch.setenv("MAGI_SONO", "1")
    t, avisos = [10.0], []
    sono = s.SonoHud(relogio=lambda: t[0], ao_mudar=lambda: avisos.append(t[0]))
    sono.coberto(True)
    assert sono.estado(True) == s.ACORDADO  # a janela ainda está abrindo
    t[0] += s.COBERTO_S
    assert sono.estado(True) == s.DORMINDO and sono.dormindo
    avisos.clear()
    sono.coberto(False)
    assert avisos == [t[0]] and sono.estado(True) == s.ACORDADO  # o HUD é chamado já
    sono.coberto(True)
    t[0] += 60
    sono.viram()  # o mouse passou no HUD: o aviso do KWin se perdeu
    assert sono.estado(True) == s.ACORDADO


def test_monitor_apagado_e_perguntado_mais_vezes(monkeypatch):
    monkeypatch.setenv("MAGI_SONO", "1")
    t, ligado = [0.0], [False]
    monkeypatch.setattr(s, "dpms_ligado", lambda c: ligado[0])
    sono = s.SonoHud(relogio=lambda: t[0])
    assert sono.estado(True) == s.DORMINDO and sono.espera() == s.DPMS_APAGADO_S
    ligado[0] = True
    t[0] += s.DPMS_APAGADO_S
    assert sono.estado(True) == s.ACORDADO and sono.espera() == s.DORMINDO_S


def test_cochilo_nao_vem_com_jogo_nem_logo_depois_de_um_aviso(monkeypatch):
    monkeypatch.setenv("MAGI_SONO", "1")
    t, jogo = [0.0], [True]
    sono = s.SonoHud(relogio=lambda: t[0], jogando=lambda: jogo[0])
    sono.ocupar(True)
    assert sono.estado(True) == s.ACORDADO  # jogando no controle: o HUD está à vista
    jogo[0] = False
    assert sono.estado(True) == s.COCHILO
    sono.atividade()
    assert sono.estado(True) == s.ACORDADO
    t[0] += s.ATIVIDADE_S
    assert sono.estado(True) == s.COCHILO


def test_config(tmp_path):
    arq = tmp_path / "config.toml"

    def ler(texto):
        arq.write_text(texto, encoding="utf-8")
        return s.ler_config(arq)

    assert s.ler_config(tmp_path / "nada.toml") == (True, 300.0)
    assert ler("[hud]\ncochilo_min = 2.5\n") == (True, 150.0)
    assert ler("[hud]\ncochilo_min = 0\n") == ler("[hud]\ncochilo_min = false\n") == (True, float("inf"))
    assert ler('[hud]\ncochilo_min = "x"\n') == ler("[hud]\ncochilo_min = true\n") == (True, 300.0)
    assert ler("[hud]\nsono = false\n") == (False, 300.0)
    exemplo = Path(__file__).resolve().parents[2] / "config.example.toml"
    assert s.ler_config(exemplo) == (True, s.COCHILO_MIN * 60)


def test_script_do_kwin_leva_o_processo_e_o_destino():
    js = s.script_coberto(4242, "MAGI Gamer", ":1.99")
    assert "PID = 4242" in js and '"MAGI Gamer"' in js
    assert f'callDBus(":1.99", "{s.CAMINHO_DBUS}", "", "coberto", c)' in js
    assert "%(" not in js and js.count("{") == js.count("}")


# ---------- no HUD de verdade (offscreen) ----------
@pytest.fixture
def hud_sono(request, make_hud, monkeypatch):  # noqa: F811 - fixture
    """(hud, relógio, pinturas): o sono ligado à mão, sem D-Bus nem magi-ocioso; os timers não contam."""
    t = [time.monotonic() + 10]
    monkeypatch.setattr(gamerhud.time, "monotonic", lambda: t[0])
    monkeypatch.setenv("MAGI_HUD_TELA", getattr(request, "param", "pixel"))
    w = make_hud()
    w.sono.ligado, w.sono.relogio = True, lambda: t[0]
    w.sono._dpms_em = -1e9
    monkeypatch.setattr(s, "dpms_ligado", lambda c: True)
    pinturas = []
    monkeypatch.setattr(QWidget, "update", lambda self, *a: pinturas.append(a) if self is w else None)
    w.show()
    return w, t, pinturas


def andar(w, t, seg):
    """O relógio anda ``seg`` segundos pelo prazo que o próprio HUD pediu; quantos tiques foram."""
    fim, n = t[0] + seg, 0
    while t[0] < fim:
        t[0] += max(1, w.face_timer.interval()) / 1000
        w.face_tick()
        n += 1
    return n


def test_hud_coberto_nao_pinta_e_volta_na_hora(hud_sono):
    w, t, pinturas = hud_sono
    andar(w, t, 1)
    w.sono.coberto(True)
    andar(w, t, 1.1)
    assert w.dormindo() and w.rgb_timer.interval() == gamerhud.RGB_DORMINDO_MS
    pinturas.clear()
    assert andar(w, t, 20) <= 21  # um passo por segundo
    w.wired_beat()
    w.on_bridge_card({"kind": "news", "title": "x"})
    w.on_face_state("alert")
    w.on_face_subtitle("Lembrete: água.")
    assert pinturas == [] and w.wired.snap.magui_state == "alert"  # chegou tudo; só não pintou
    w.sono.coberto(False)
    assert not w.dormindo() and () in pinturas  # a tela inteira, sem esperar o próximo tique
    assert w.rgb_timer.interval() == gamerhud.RGB_MS


def test_hud_escondido_e_mostrado(hud_sono):
    w, _, pinturas = hud_sono
    w.hide()
    assert w.dormindo()
    pinturas.clear()
    w.show()
    assert not w.dormindo() and () in pinturas


def test_hud_com_jogo_no_outro_monitor_segue_acordado(hud_sono):
    w, t, pinturas = hud_sono
    w.steam_game = "Jogo"
    w.sono.ocupar(True)  # no controle: ninguém mexe no mouse nem no teclado
    andar(w, t, 600)
    assert w.sono.ultimo == s.ACORDADO and pinturas


def test_monitor_apagado_acorda_em_um_quarto_de_segundo(hud_sono, monkeypatch):
    w, t, pinturas = hud_sono
    monkeypatch.setattr(s, "dpms_ligado", lambda c: False)
    andar(w, t, s.DPMS_S + 1)
    assert w.dormindo()
    monkeypatch.setattr(s, "dpms_ligado", lambda c: True)
    pinturas.clear()
    antes = t[0]
    while w.dormindo():
        andar(w, t, 0.01)
    assert t[0] - antes <= 2 * s.DPMS_APAGADO_S and () in pinturas


def test_volta_sem_salto(hud_sono, monkeypatch):
    """Uma hora dormindo não vira uma rajada de quadros na volta."""
    w, t, _ = hud_sono
    tela, passos = w.wired.main, []
    tick = tela.scene_tick
    monkeypatch.setattr(tela, "scene_tick", lambda mono, size: passos.append(mono) or tick(mono, size))
    ritmo = andar(w, t, 10) / 10
    w.sono.coberto(True)
    andar(w, t, 3600)
    assert w.dormindo()
    assert max(b - a for a, b in itertools.pairwise(passos)) <= s.DORMINDO_S + 0.01
    passos.clear()
    w.sono.coberto(False)
    assert len(passos) == 1  # um passo só, o de agora: nada do tempo dormido é reposto
    n = andar(w, t, 10) / 10
    assert n <= 2 * max(ritmo, 1)


@pytest.mark.parametrize("hud_sono", ["santuario"], indirect=True)
def test_condessa_nao_pula_de_lugar_na_volta(hud_sono):
    """No santuário, dormindo no meio de uma caminhada dela: do primeiro quadro pintado na volta em diante,
    cada quadro anda no máximo o que andava acordado."""
    w, t, _ = hud_sono
    ela = w.wired.main.palco.ator
    ela.relogio = lambda: t[0]   # o dela é o ``time.monotonic`` de antes do teste
    casa = ela.geo.pontos["parapeito"]
    longe = max((p for p, (_, piso) in ela.geo.pontos.items() if piso == casa[1]),
                key=lambda p: abs(ela.geo.pontos[p][0] - casa[0]))

    def partir():
        for _ in range(2000):   # até ela estar livre
            ela._x, ela._piso = casa
            if ela.ir(longe):
                return
            t[0] += 0.1
            w.face_tick()
        pytest.fail("ela não partiu")

    def passos(seg):
        fim, out = t[0] + seg, []
        while t[0] < fim and ela.andando:
            x = ela._x
            t[0] += max(1, w.face_timer.interval()) / 1000
            w.face_tick()
            out.append(abs(ela._x - x))
        return out

    partir()
    normal = passos(60)
    assert max(normal) > 0
    for dormiu in (2, 3, 4):
        partir()
        passos(1.0)
        w.sono.coberto(True)
        andar(w, t, dormiu)
        assert w.dormindo()
        w.sono.coberto(False)   # aqui sai a primeira pintura
        volta = passos(60)
        assert volta and max(volta) <= max(normal) + 1


@pytest.mark.parametrize("estado, ocioso, sai", [
    (None, True, (None, 0.0)), ("NotRunning", True, (None, 0.0)),
    ("Running", True, (True, 300.0)), ("Running", False, (False, 0.0)),
])
def test_presenca_so_vale_com_o_magi_ocioso_vivo(estado, ocioso, sai):
    from types import SimpleNamespace as NS

    from wired.sono_hud import SonoHud

    est = NS(Running="Running", NotRunning="NotRunning")
    proc = None if estado is None else NS(state=lambda: estado, ProcessState=est)
    assert SonoHud.presenca(NS(_proc=proc, ocioso=ocioso, ocioso_s=300.0)) == sai

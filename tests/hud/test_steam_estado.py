"""O estado da Steam no NETWORK: o leitor do log (linhas inventadas) e a troca animada do valor."""

from __future__ import annotations

import os
import time

import pytest
from wired import santuario_letreiro as LT
from wired import steam_estado as SE

HORA = "[2026-01-01 00:00:00] "
ON, OFF, LIGANDO = (HORA + f"[{e}, 1, dado-inventado] texto\n"
                    for e in ("Logged On", "Logged Off", "Connecting"))
BATIDA = HORA + "Heartbeat inventado [Logged Off, no meio da linha]\n"


class Pc:
    """Um PC de mentira: home, /proc e o registro do Flatpak."""

    def __init__(self, raiz):
        self.home, self.proc, self.run = raiz / "home", raiz / "proc", raiz / "run"
        for d in (self.home, self.proc, self.run):
            d.mkdir()
        (self.proc / "uptime").write_text("10000.0 0")
        self.log = self.home / ".local/share/Steam/logs/connection_log.txt"
        self.log.parent.mkdir(parents=True)
        self.mono = 0.0
        self.leitor = SE.SteamEstado(self.home, self.proc, self.run)

    def abrir(self, pid=77, comm="steam", ha=5000.0):
        (self.home / ".steam").mkdir(exist_ok=True)
        (self.home / ".steam/steam.pid").write_text(f"{pid}\n")
        self._processo(pid, comm, ha)

    def _processo(self, pid, comm, ha):
        d = self.proc / str(pid)
        d.mkdir(exist_ok=True)
        (d / "comm").write_text(comm + "\n")
        tiques = int((10000.0 - ha) * os.sysconf("SC_CLK_TCK"))
        (d / "stat").write_text(f"{pid} (a b) c) S " + "0 " * 18 + f"{tiques} 0 0")

    def fechar(self, pid=77):
        for f in (self.proc / str(pid)).iterdir():
            f.unlink()
        (self.proc / str(pid)).rmdir()

    def mais(self, txt):
        with open(self.log, "a") as f:
            f.write(txt)

    def ler(self):
        self.mono += SE.INTERVALO_S
        return self.leitor.poll(self.mono)


@pytest.fixture
def pc(tmp_path):
    return Pc(tmp_path)


def test_fechada_e_pid_de_outro_programa(pc):
    pc.mais(ON)
    assert pc.ler() == "fechada"
    pc.abrir(comm="outro")
    assert pc.ler() == "fechada"


def test_estados_e_batida_sem_estado(pc):
    pc.abrir()
    pc.mais(OFF + ON + BATIDA * 3)
    assert pc.ler() == "online"
    pc.mais(BATIDA)
    assert pc.ler() == "online"
    pc.mais(LIGANDO)
    assert pc.ler() == "offline"
    pc.mais(ON[:30])  # a linha pela metade fica para a próxima
    assert pc.ler() == "offline"
    pc.mais(ON[30:])
    assert pc.ler() == "online"


@pytest.mark.parametrize("n", [0, 1, 60, 400, 3000])
def test_acha_a_ultima_linha_longe_do_fim(pc, n):
    pc.abrir()
    pc.mais(BATIDA * 500 + OFF + ON + BATIDA * n)
    assert pc.ler() == "online"


def test_linha_maior_que_o_bloco(pc):
    pc.abrir()
    pc.mais(ON + "x" * (2 * SE.BLOCO) + "\n" + BATIDA + "y" * (3 * SE.BLOCO))
    assert pc.ler() == "online"


def test_depois_so_le_o_que_cresceu(pc, monkeypatch):
    pc.abrir()
    pc.mais(BATIDA * 5000 + ON)
    pc.ler()
    lidos = []
    original = SE.SteamEstado._para_tras
    monkeypatch.setattr(SE.SteamEstado, "_para_tras",
                        staticmethod(lambda f, a, b: lidos.append(b - a) or original(f, a, b)))
    assert pc.ler() == "online" and lidos == []  # nada mudou: nem lê
    pc.mais(BATIDA)
    assert pc.ler() == "online" and lidos == [len(BATIDA)]


def test_log_girado_encolhido_e_ausente(pc):
    pc.abrir()
    pc.mais(BATIDA * 50 + ON)
    assert pc.ler() == "online"
    pc.log.write_text(BATIDA)  # encolheu, ainda sem estado: fica o que se sabia
    assert pc.ler() == "online"
    pc.log.unlink()
    pc.log.with_name("novo").write_text(OFF * 100)
    os.replace(pc.log.with_name("novo"), pc.log)
    assert pc.ler() == "offline"
    pc.log.unlink()
    assert pc.ler() == "aberta"


def test_log_mais_velho_que_a_steam(pc):
    pc.mais(ON)
    velho = time.time() - 9000
    os.utime(pc.log, (velho, velho))
    pc.abrir(ha=5000)
    assert pc.ler() == "aberta"
    pc.mais(ON)
    assert pc.ler() == "online"


def test_reabrir_nao_usa_a_sessao_que_acabou(pc):
    pc.abrir()
    pc.mais(ON)
    assert pc.ler() == "online"
    pc.fechar()
    assert pc.ler() == "fechada"
    pc.abrir(pid=78, ha=1)
    pc.mais(BATIDA)
    assert pc.ler() == "aberta"
    pc.mais(ON)
    assert pc.ler() == "online"


def test_flatpak(pc):
    caixa = pc.run / ".flatpak/123"
    caixa.mkdir(parents=True)
    (caixa / "info").write_text(f"[Application]\nname={SE.FLATPAK}\n")
    (caixa / "pid").write_text("90")
    pc._processo(90, "bwrap", 5000)
    assert pc.ler() == "fechada"  # sem a pasta da Steam do Flatpak nem procura
    log = pc.home / ".var/app" / SE.FLATPAK / ".local/share/Steam/logs/connection_log.txt"
    log.parent.mkdir(parents=True)
    log.write_text(ON)
    pc.leitor = SE.SteamEstado(pc.home, pc.proc, pc.run)
    assert pc.ler() == "online"


def test_le_no_maximo_a_cada_5_s_e_so_guarda_a_palavra(pc):
    pc.abrir()
    pc.mais(ON)
    assert pc.ler() == "online"
    pc.mais(OFF)
    assert pc.leitor.poll(pc.mono + SE.INTERVALO_S - .1) == "online"
    assert pc.leitor.poll(pc.mono + SE.INTERVALO_S) == "offline"
    assert "inventado" not in repr(vars(pc.leitor))


def test_letreiro_troca_termina_e_para():
    lt = LT.Letreiro()
    assert lt.tick("online", 0.0, False) == (False, float("inf"))  # a primeira vez entra pronta
    assert lt.mostra() == ("online", 1.0, False)
    sujo, prazo = lt.tick("offline", 10.0, False)
    vistos, mono = [lt.mostra()], prazo
    while prazo < float("inf") and mono < 12:
        sujo, prazo = lt.tick("offline", mono, False)
        vistos.append(lt.mostra())
        mono = prazo
    assert vistos[0][0] == "online" and any(v[2] for v in vistos)
    assert sujo and vistos[-1] == ("offline", 1.0, False)
    assert 10.8 < lt._mono < 11.1 and len(vistos) <= 13
    assert lt.tick("offline", 13.0, False) == (False, float("inf"))


def test_letreiro_quieto_troca_direto():
    lt = LT.Letreiro()
    lt.tick("online", 0.0, True)
    assert lt.tick("fechada", 1.0, True) == (True, float("inf"))
    assert lt.mostra() == ("fechada", 1.0, False)

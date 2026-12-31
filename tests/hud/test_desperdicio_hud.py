"""Trabalho à toa do HUD fora do desenho (2026-12-30): cada teste conta o que se repetia."""

from __future__ import annotations

import gc
import importlib.util
import os
import subprocess
import sys
import threading
import time
import weakref
from pathlib import Path

import pytest
from wired import data, energia, graficos_estado, gravador
from wired.data import ClaudeStats, LoadHistory, NetRate, Volume

HUD_DIR = Path(__file__).resolve().parents[2] / "hud"


def _ate(cond, prazo: float = 5.0) -> bool:
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        if cond():
            return True
        time.sleep(0.005)
    return cond()


# ---------------------------------------------------------------- volume: wpctl só quando algo muda

class _Avisos:
    """Um ``pactl subscribe`` de mentira: um processo com ``stdout`` de verdade (um cano)."""

    def __init__(self):
        r, self.w = os.pipe()
        self.stdout = os.fdopen(r, "rb", buffering=0)
        self.fechado = False

    def diz(self, linha: str) -> None:
        os.write(self.w, linha.encode() + b"\n")

    def terminate(self) -> None:
        if not self.fechado:
            self.fechado = True
            os.close(self.w)

    def wait(self, timeout=None):
        return 0


@pytest.fixture
def volume():
    lidas: list[float] = []
    procs: list[_Avisos] = []

    def run():
        lidas.append(time.monotonic())
        return "Volume: 0.50"

    def avisos():
        procs.append(_Avisos())
        return procs[-1]

    v = Volume(run=run, intervalo=0.05, avisos=avisos)
    yield v, lidas, procs
    v.stop()
    v._thread.join(5.0)
    assert not v._thread.is_alive()
    assert all(p.fechado for p in procs)  # nenhum pactl fica para trás


def test_volume_parado_le_uma_vez(volume):
    v, lidas, _ = volume
    v.start()
    time.sleep(0.6)  # antes: um wpctl por intervalo (12 aqui; no HUD, 86 mil por dia)
    assert len(lidas) == 1 and v.atual == (50.0, False)


def test_volume_que_muda_e_lido_na_hora(volume):
    v, lidas, procs = volume
    v.start()
    assert _ate(lambda: len(lidas) == 1)
    time.sleep(0.1)
    procs[0].diz("Event 'change' on client #12")  # o próprio wpctl ligando e desligando não conta
    procs[0].diz("Event 'new' on sink-input #90")
    time.sleep(0.2)
    assert len(lidas) == 1
    t = time.monotonic()
    procs[0].diz("Event 'change' on sink #54")
    assert _ate(lambda: len(lidas) == 2) and lidas[1] - t < 0.5
    time.sleep(0.1)
    procs[0].diz("Event 'change' on server")  # trocou a saída padrão
    assert _ate(lambda: len(lidas) == 3)


def test_volume_arrastado_le_no_maximo_no_intervalo_e_pega_o_fim(volume):
    v, lidas, procs = volume
    v.intervalo = 0.1
    v.start()
    assert _ate(lambda: len(lidas) == 1)
    ini = time.monotonic()
    while time.monotonic() - ini < 0.5:
        procs[0].diz("Event 'change' on sink #54")
        time.sleep(0.005)
    fim = time.monotonic()
    assert _ate(lambda: lidas[-1] >= fim - 0.005)  # o último valor sempre é lido
    assert len(lidas) <= 8


def test_volume_sem_pactl_ou_com_ele_caindo_le_a_cada_intervalo(volume):
    v, lidas, procs = volume
    v.start()
    assert _ate(lambda: len(lidas) == 1)
    procs[0].terminate()  # o servidor de som reiniciou
    assert _ate(lambda: len(lidas) >= 5)
    assert len(procs) == 1  # e não fica reabrindo sem parar

    lidas2: list[int] = []
    v2 = Volume(run=lambda: lidas2.append(1), intervalo=0.02, avisos=lambda: None).start()
    try:
        assert _ate(lambda: len(lidas2) >= 4)
    finally:
        v2.stop()


def test_volume_real_usa_os_avisos():
    assert Volume().avisos is data._pactl_avisos
    assert Volume(run=lambda: None).avisos is None


# ---------------------------------------------------------------- Claude Code: a memória volta

def _stats(monkeypatch, demora: float):
    devolveu = threading.Event()
    monkeypatch.setattr(data, "devolver_memoria", devolveu.set)
    monkeypatch.setattr(data, "LEITURA_PESADA_S", 0.05)
    c = ClaudeStats(every=0.01)
    vezes = []

    def refresh():
        vezes.append(1)
        time.sleep(demora)

    c.refresh = refresh
    c.start()
    return c, vezes, devolveu


def test_leitura_pesada_devolve_a_memoria(monkeypatch):
    c, _, devolveu = _stats(monkeypatch, 0.08)
    try:
        assert devolveu.wait(5.0)
    finally:
        c.stop()


def test_leitura_leve_nao_devolve(monkeypatch):
    c, vezes, devolveu = _stats(monkeypatch, 0.0)
    try:
        assert _ate(lambda: len(vezes) > 5)
        assert not devolveu.is_set()
    finally:
        c.stop()


@pytest.mark.skipif(not Path("/proc/self/status").exists(), reason="só no Linux")
def test_devolver_memoria_solta_o_que_o_glibc_segura():
    """Num processo à parte: blocos soltos no meio do heap só voltam com o ``malloc_trim``."""
    codigo = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "from wired.data import devolver_memoria\n"
        "rss = lambda: int(next(x for x in open('/proc/self/status') if x.startswith('VmRSS')).split()[1])\n"
        "b = [bytes(20_000) for _ in range(5000)]\n"
        "fica = b[::50]\n"
        "del b\n"
        "a = rss(); ok = devolver_memoria(); print(ok, a - rss())\n")
    r = subprocess.run([sys.executable, "-B", "-c", codigo, str(HUD_DIR)], capture_output=True, text=True,
                       timeout=60, check=True)
    ok, solto = r.stdout.split()
    assert ok == "True" and int(solto) > 50_000  # KB


# ---------------------------------------------------------------- gravações fora da thread da interface

@pytest.fixture
def quem_escreve(monkeypatch):
    nomes: list[str] = []
    orig = gravador._escrever
    monkeypatch.setattr(gravador, "_escrever",
                        lambda c, t: nomes.append(threading.current_thread().name) or orig(c, t))
    return nomes


def test_graficos_do_minuto_gravam_noutra_thread(tmp_path, quem_escreve):
    h, n = LoadHistory(), NetRate(path="/nonexistent", sys_net=None)
    h.push(1.0, 2.0, 3.0, 1000.0)
    arq = tmp_path / "g.json"
    assert graficos_estado.gravar(h, n, 1000.0, arq, depois=True)
    assert gravador.esperar() and arq.exists()
    assert graficos_estado.gravar(h, n, 1001.0, arq)  # fechando o HUD: nesta thread, sem depender da outra
    assert quem_escreve == ["magi-gravador", threading.current_thread().name]


def test_poll_do_hud_nao_escreve_na_thread_da_interface(monkeypatch, quem_escreve):
    from wired.integration import WiredUI

    monkeypatch.setenv("MAGI_NO_CONDESSA", "1")
    ui = WiredUI(net=NetRate(path="/nonexistent", sys_net=None))
    ui.poll({"cpu": 1.0, "ram": 2.0}, None, None, 100.0, 1_800_000_000.0)
    assert gravador.esperar()
    assert set(quem_escreve) == {"magi-gravador"}   # os gráficos e o estado dela


def test_energia_do_minuto_grava_noutra_thread(tmp_path, monkeypatch, quem_escreve):
    e = energia.Energia.__new__(energia.Energia)
    e.caminho, e.boot, e._prev, e._gravado = tmp_path / "e.json", 1.0, (0.0, 5.0, None), 0.0
    for k in energia.Energia.CAMPOS:
        setattr(e, k, 0.0)
    e.gravar(100.0, depois=True)
    assert gravador.esperar() and e._gravado == 100.0
    assert quem_escreve == ["magi-gravador"]


def test_gravador_disco_parado_nao_segura_e_vale_o_mais_novo(tmp_path, monkeypatch):
    solta, entrou = threading.Event(), threading.Event()
    orig = gravador._escrever
    escritos = []

    def lento(c, t):
        entrou.set()
        solta.wait(5.0)
        escritos.append(t)
        return orig(c, t)

    monkeypatch.setattr(gravador, "_escrever", lento)
    arq = tmp_path / "x.json"
    t = time.monotonic()
    gravador.depois(arq, "1")
    assert entrou.wait(5.0)
    for i in range(2, 9):
        gravador.depois(arq, str(i))
    assert time.monotonic() - t < 1.0  # o disco parou 5 s; quem pediu, não
    solta.set()
    assert gravador.esperar()
    assert escritos == ["1", "8"] and arq.read_text() == "8"


def test_gravador_agora_ganha_do_que_esperava(tmp_path, monkeypatch):
    solta, entrou = threading.Event(), threading.Event()
    orig = gravador._escrever

    def lento(c, t):
        if t == "velho":
            entrou.set()
            solta.wait(5.0)
        return orig(c, t)

    monkeypatch.setattr(gravador, "_escrever", lento)
    arq = tmp_path / "x.json"
    gravador.depois(arq, "velho")
    assert entrou.wait(5.0)
    gravador.depois(arq, "na fila")
    threading.Timer(0.1, solta.set).start()
    assert gravador.agora(arq, "final")  # espera a gravação em curso e joga fora a da fila
    assert gravador.esperar() and arq.read_text() == "final"


# ---------------------------------------------------------------- vigia: um /proc por volta

def test_vigia_le_o_proc_uma_vez_por_volta(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("gamerhud_watch_desperdicio", HUD_DIR / "gamerhud-watch.py")
    vigia = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vigia)
    monkeypatch.setattr(vigia, "CACHE", str(tmp_path))
    leituras = []

    class Fim(Exception):
        pass

    def cmdlines():
        leituras.append(1)
        yield 1, b"bash\0"

    def dormir(_s):
        raise Fim

    monkeypatch.setattr(vigia, "cmdlines", cmdlines)
    monkeypatch.setattr(vigia, "rescue_wallpaper", lambda: False)
    monkeypatch.setattr(vigia, "ensure_plugin_patch", lambda: None)
    monkeypatch.setattr(vigia, "mango_game", lambda: None)
    monkeypatch.setattr(vigia.signal, "signal", lambda *a: None)
    monkeypatch.setattr(vigia.time, "sleep", dormir)
    with pytest.raises(Fim):
        vigia.main()
    assert len(leituras) == 1  # antes: uma varredura por busca (Steam e Minecraft)

    reaper = b"reaper\0SteamLaunch\0AppId=570\0--\0x"
    java = b"/usr/bin/java\0--gameDir\0/x\0--assetsDir\0/y"
    monkeypatch.setattr(vigia, "cmdlines", lambda: iter([(3, java), (2, reaper)]))
    assert vigia.jogo_agora() == "steam:570"
    monkeypatch.setattr(vigia, "cmdlines", lambda: iter([(3, java)]))
    assert vigia.jogo_agora() == "minecraft"  # a segunda busca vê a mesma lista
    assert vigia.steam_game() is None and vigia.minecraft_game() == "minecraft"  # fora da volta, lê o /proc


# ---------------------------------------------------------------- ciclos: sem reler tudo a cada 30 s

class _No:
    pass


def _ciclo() -> weakref.ref:
    a = _No()
    a.eu = a
    return weakref.ref(a)


@pytest.fixture
def coletor():
    import gamerhud

    t = gamerhud.coleta_na_thread_da_interface()
    t.stop()  # aqui quem dá o tique é o teste
    yield gamerhud, lambda n: [t.timeout.emit() for _ in range(n)]
    gc.unfreeze()
    gc.enable()


def test_coleta_cheia_so_olha_o_que_nasceu_depois(coletor):
    g, tiques = coletor
    velhos = [[] for _ in range(50_000)]  # o que o HUD guarda desde a abertura
    assert gc.get_freeze_count() < 5_000
    tiques(g.COLETA_CHEIA_A_CADA)
    assert gc.get_freeze_count() >= len(velhos)
    r = _ciclo()
    tiques(g.COLETA_CHEIA_A_CADA)
    assert r() is None  # o lixo novo continua saindo
    assert gc.get_freeze_count() >= len(velhos)
    assert len(gc.get_objects()) < len(velhos)  # antes: a completa repassava todos eles


def test_ciclo_congelado_sai_na_volta_dos_congelados(coletor):
    g, tiques = coletor
    a = _No()
    a.eu = a
    r = weakref.ref(a)
    tiques(g.COLETA_CHEIA_A_CADA)  # congelado ainda em uso (o cenário do tema que vai sair)
    del a
    tiques(g.COLETA_CHEIA_A_CADA * (g.DESCONGELA_A_CADA - 1))
    assert r() is not None
    tiques(g.COLETA_CHEIA_A_CADA)
    assert r() is None

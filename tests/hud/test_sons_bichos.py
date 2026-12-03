"""Sons dos animais (specs/condessa-voz, R21 a R24 e R26): a regra, os gatilhos e os arquivos. Nada toca."""

from __future__ import annotations

import time
import wave
from types import SimpleNamespace as NS

import numpy as np
import pytest
from wired import condessa_pontos, sons_bichos
from wired.sons_bichos import SONS, SONS_DIR, Config, Gatilhos, Regra, Sons, Tocador, em_call, ler_config

LIGADO = Config(mudo=False)


def pode(r: Regra, animal="gata", mono=0.0, hora=15, ocupada=False, jogo=False, cfg=LIGADO) -> bool:
    return r.pode(animal, mono, hora, ocupada=ocupada, jogo=jogo, cfg=cfg)


def test_regra_quando_cala():
    r = Regra()
    assert pode(r)
    assert not pode(r, cfg=Config())  # nasce mudo
    assert not pode(r, ocupada=True)
    assert not pode(r, jogo=True)
    assert pode(r, jogo=True, cfg=Config(mudo=False, com_jogo=True))
    assert [h for h in range(24) if pode(r, hora=h)] == list(range(7, 23))


def test_regra_quatro_por_hora_e_dez_minutos_por_animal():
    r = Regra()
    r.tocou("gata", 0)
    assert not pode(r, mono=599) and pode(r, mono=600)
    assert pode(r, "corvo", 1)
    r.tocou("corvo", 1)
    r.tocou("gata", 700)
    r.tocou("gata", 1400)
    assert not pode(r, "coruja", 3599)  # quatro na última hora
    assert pode(r, "coruja", 3600)
    r.tocou("coruja", 3600)
    assert not pode(r, "coruja", 7199) and pode(r, "coruja", 7300)


class Gata:
    NOME = "gata"

    def __init__(self):
        self.onde, self.vai, self.estado = (900.0, "baixo"), None, "gato:sentado"

    def aqui(self):
        return self.onde

    def parada(self):
        return self.vai or self.onde


def ator(**kw):
    return NS(**{"acessorio": None, "posicao": (960.0, "baixo"), **kw})


def test_gatilhos_da_gata():
    g, gata, a = Gatilhos(), Gata(), ator()
    gata.estado = "gato:deitado"
    assert g.olhar(a, [gata], 15) == []  # abriu o HUD: só aprende
    assert g.olhar(a, [gata], 15) == []
    gata.estado = "gato:sentado"
    assert g.olhar(a, [gata], 15) == []
    gata.estado = "gato:deitado"
    assert g.olhar(a, [gata], 15) == ["gata:ronronar"]
    gata.estado = "gato:andar-d"
    gata.vai = (500.0, "baixo")  # anda de um lado a outro sem sair de cena: não mia
    assert g.olhar(a, [gata], 15) == []
    gata.vai = None
    assert g.olhar(a, [gata], 15) == []
    gata.onde = None
    assert g.olhar(a, [gata], 15) == []
    gata.onde, gata.vai = (10.0, "baixo"), (900.0, "baixo")
    assert g.olhar(a, [gata], 15) == []
    gata.onde, gata.vai = (900.0, "baixo"), None
    assert g.olhar(a, [gata], 15) == ["gata:miado"]
    assert g.olhar(a, [gata], 15) == []
    gata.estado, gata.onde = "gato:deitado", (100.0, "baixo")  # longe dela: não ronrona
    assert g.olhar(a, [gata], 15) == []


def test_gatilhos_do_corvo_e_da_coruja():
    g, corvo, a = Gatilhos(), NS(NOME="corvo", visivel=False, _chegou_cb=False), ator()
    lobo = NS(NOME="lobo", visivel=True, _chegou_cb=True)
    assert g.olhar(a, [corvo, lobo], 15) == []
    corvo.visivel = True
    assert g.olhar(a, [corvo, lobo], 15) == []
    corvo._chegou_cb = True
    assert g.olhar(a, [corvo, lobo], 15) == ["corvo:grasnado"]
    a.acessorio = "sonserina"
    assert g.olhar(a, [corvo, lobo], 17) == []
    assert g.olhar(a, [corvo, lobo], 18) == ["coruja:pio"]
    assert g.olhar(a, [corvo, lobo], 19) == []


def test_o_uivo_nao_espera_a_olhada_e_avisa_quando_comeca():
    """O lobo pede no quadro em que começa; sem som, o aviso não vem (a pose é a de sempre)."""
    for cfg, call, jogo, soa in ((LIGADO, False, False, True), (LIGADO, True, False, False),
                                 (LIGADO, False, True, False), (Config(mudo=True), False, False, False)):
        s, f, fila = montar(call=lambda call=call: call, cfg=cfg)
        avisos: list[float] = []
        for mono in (0.0, 60.0):  # o segundo cai nos dez minutos por animal
            s.pedir("lobo:uivo", mono, 22, jogo, tocou=avisos.append)
            while fila:
                fila.pop()()
        assert len(avisos) == len(f.tocados) == int(soa) and all(0 < x <= 0.2 for x in avisos)


def test_perto_e_a_mesma_medida_da_gata():
    assert sons_bichos.PERTO == condessa_pontos.GATA_LONGE
    for nome in ("aqui", "parada", "estado"):
        assert hasattr(condessa_pontos.Gata, nome)


class Falso:
    def __init__(self):
        self.tocados, self.sumiu = [], 0

    def tocar(self, arquivo, volume):
        self.tocados.append((arquivo.name, volume))

    def sumir(self):
        self.sumiu += 1

    def soltar(self):
        pass


def montar(call=lambda: False, cfg=LIGADO):
    fila: list = []
    f = Falso()
    s = Sons(f, config=lambda: cfg, call=call, agendar=lambda ms, fn: fila.append(fn), lado=lambda fn: fn())
    return s, f, fila


def miar(s: Sons, gata: Gata, mono: float, jogo=False):
    gata.onde = None
    s.olhar(ator(), [gata], mono, 15, jogo)
    gata.onde = (900.0, "baixo")
    s.olhar(ator(), [gata], mono, 15, jogo)


def test_sons_revezam_os_miados_e_ficam_abaixo_da_voz():
    s, f, fila = montar()
    gata = Gata()
    for k in range(4):
        miar(s, gata, 1000.0 * k)
        fila.pop()()
    assert [n for n, _ in f.tocados] == [f"gata-miado-{k}.wav" for k in (1, 2, 3, 1)]
    assert all(20 * np.log10(v / LIGADO.volume) <= -12 for _, v in f.tocados)


def test_sons_em_call_mudo_ou_com_jogo_nao_tocam():
    for kw, jogo in (({"call": lambda: True}, False), ({"cfg": Config()}, False), ({}, True)):
        s, f, fila = montar(**kw)
        miar(s, Gata(), 0.0, jogo)
        while fila:
            fila.pop()()
        assert f.tocados == []


def test_ela_comeca_a_falar_e_o_som_some():
    s, f, fila = montar()
    miar(s, Gata(), 0.0)
    s.ocupar(True)  # entre o pedido e a resposta da call
    fila.pop()()
    assert f.tocados == [] and f.sumiu == 1
    s.ocupar(False)
    miar(s, Gata(), 1.0)
    fila.pop()()
    assert len(f.tocados) == 1


def test_call_que_nao_responde_desiste():
    s, f, fila = montar()
    s._lado = lambda fn: None
    miar(s, Gata(), 0.0)
    voltas = 0
    while fila:
        fila.pop()()
        voltas += 1
    assert f.tocados == [] and voltas <= sons_bichos.VALE_S * 1000 / sons_bichos.PASSO_MS


def test_tocador_escreve_no_tempo_e_some_sem_estalo(tmp_path):
    saida = tmp_path / "pcm"
    t = Tocador(("sh", "-c", f"cat > '{saida}'"))  # nada vai para a caixa de som
    com = SONS_DIR / "corvo.wav"
    with wave.open(str(com)) as w:
        inteiro = np.frombuffer(w.readframes(w.getnframes()), "<i2")
    t.tocar(com, 0.5)
    time.sleep(0.5)
    t.sumir()
    t.thread.join(2)
    x = np.frombuffer(saida.read_bytes(), "<i2")
    assert 0.4 <= len(x) / sons_bichos.TAXA <= 0.75  # quase em tempo real: nada de jogar tudo no cano
    assert abs(int(x[-1])) <= 1
    assert np.abs(x[:4800] - inteiro[:4800] * 0.5).max() <= 1
    pior = sons_bichos.BLOCO_S + sons_bichos.ADIANTE_S + sons_bichos.SUMIR_S + sons_bichos.SAIDA_MS / 1000
    assert pior <= 0.15 + 1e-9
    curto = SONS_DIR / "gata-miado-2.wav"
    t.tocar(curto, 1.0)
    t.thread.join(3)
    assert saida.stat().st_size == curto.stat().st_size - 44


def test_tocador_sem_pacat_nao_quebra():
    t = Tocador(("nao-existe-este-programa",))
    t.tocar(SONS_DIR / "corvo.wav", 0.5)
    t.thread.join(2)
    assert not t.thread.is_alive()


def test_call_pelo_pactl():
    discord = 'Source Output #7\n\tCorked: no\n\tapplication.process.binary = "Discord"\n'
    outro = 'Source Output #8\n\tCorked: no\n\tapplication.name = "magi"\n'
    assert em_call(discord) and em_call(outro + discord)
    assert not em_call(outro) and not em_call("") and not em_call(discord.replace("no", "yes"))


def test_config(tmp_path, monkeypatch):
    c = tmp_path / "config.toml"
    assert ler_config(c) == Config() and Config().mudo
    c.write_text('[voz]\nvolume = 0.8\n[voz.animais]\nmudo = false\npor_hora = 99\n')
    assert ler_config(c) == Config(mudo=False, por_hora=4, volume=0.8)
    c.write_text('[voz]\nvolume = "alto"\n[voz.animais]\nmudo = "nao"\n')
    assert ler_config(c) == Config()
    c.write_text("[voz")
    assert ler_config(c) == Config()
    c.write_text("[voz.animais]\nmudo = false\n")
    monkeypatch.setenv("MAGI_CONFIG", str(c))
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    assert sons_bichos.config_do_hud().mudo  # teste ou prévia nunca faz barulho


@pytest.mark.parametrize("nome", sorted(a for arqs in SONS.values() for a in arqs))
def test_arquivos(nome):
    with wave.open(str(SONS_DIR / nome)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (24_000, 1, 2)
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
    assert x[0] == x[-1] == 0 and np.abs(x).max() <= 10 ** (-6 / 20) + 1e-3
    assert len(x) / 24_000 <= 6  # R22


def test_nada_da_equipe_nem_de_rede():
    fonte = (SONS_DIR.parent / "wired" / "sons_bichos.py").read_text(encoding="utf-8")
    for proibido in ("pokemon", "urllib", "socket", "http"):
        assert proibido not in fonte.lower()

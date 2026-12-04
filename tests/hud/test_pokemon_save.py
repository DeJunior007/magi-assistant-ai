"""Leitor da equipe Pokémon: só com saves **sintéticos**, montados aqui. Nenhum byte de save de verdade."""
import dataclasses
import json
import logging
import os
import random
import struct
import threading
import time
from itertools import permutations

import pytest
from wired import pokemon_dados as dados
from wired import pokemon_save as ps
from wired import pokemon_vigia as pv
from wired.emulador import Emulacao, reconhecer

XOR = bytes(random.Random(7).randrange(256) for _ in range(127))  # inventado: o leitor tem de deduzir
EQUIPE = 0x3AA1A9AD


# ------------------------------------------------- escritor do formato (o contrário do leitor, à parte)


def _xs(x):
    x ^= (x << 2) & 0xFFFFFFFF
    x ^= x >> 15
    return x ^ ((x << 13) & 0xFFFFFFFF)


def _cifra_bloco(chave, corpo):
    s = chave
    for _ in range(bin(chave).count("1")):
        s = _xs(s)
    fluxo = bytearray()
    while len(fluxo) < len(corpo):
        fluxo += struct.pack("<I", s)
        s = _xs(s)
    return struct.pack("<I", chave) + bytes(a ^ b for a, b in zip(corpo, fluxo, strict=False))


def main_sintetico(equipe, xor=XOR, zeros=20_000, antes=((0x10, b"\x02"), (0x20, b"\x0b" + b"\x07" * 8))):
    blocos = [*antes, (0x30, b"\x05" + struct.pack("<IB", 3, 10) + b"\x01" * 12)]
    if equipe is not None:
        blocos.append((EQUIPE, b"\x04" + struct.pack("<I", len(equipe)) + equipe))
    blocos.append((0x7000_0001, b"\x04" + struct.pack("<I", zeros) + bytes(zeros)))
    claro = b"".join(_cifra_bloco(k, c) for k, c in blocos)
    return bytes(b ^ xor[i % 127] for i, b in enumerate(claro)) + b"H" * 32


def _lcrng(b, s):
    out = b""
    for (v,) in struct.iter_unpack("<H", b):
        s = (s * 0x41C64E6D + 0x6073) % 2**32
        out += struct.pack("<H", v ^ (s >> 16))
    return out


def _cifra_pokemon(claro, bloco, ec):
    corpo, festa = claro[8:8 + 4 * bloco], claro[8 + 4 * bloco:]
    soma = sum(v for (v,) in struct.iter_unpack("<H", corpo)) % 65536
    ordem = list(permutations("0123"))[(ec >> 13 & 31) % 24]
    mexido = b"".join(corpo[int(q) * bloco:(int(q) + 1) * bloco] for q in ordem)
    return struct.pack("<IHH", ec, 0, soma) + _lcrng(mexido, ec) + _lcrng(festa, ec)


def pk9(especie, ec=0x12345678, forma=0, nivel=50, nome="Teste", bola=4, brilho=False, ovo=False,
        apelidado=False, vida=100, vida_max=120, vaga=344):
    p = bytearray(344)
    struct.pack_into("<H", p, 0x08, especie)
    struct.pack_into("<HH", p, 0x0C, 111, 222)
    struct.pack_into("<HH", p, 0x1C, 111 if brilho else 5000, 222)
    p[0x24] = forma
    p[0x58:0x58 + 2 * len(nome)] = nome.encode("utf-16-le")
    struct.pack_into("<H", p, 0x8A, vida)
    struct.pack_into("<I", p, 0x8C, ovo << 30 | apelidado << 31 | 0x1234)
    p[0x124], p[0x148] = bola, nivel
    struct.pack_into("<H", p, 0x14A, vida_max)
    return _cifra_pokemon(bytes(p), 80, ec).ljust(vaga, b"\0")


def sv(*pokes, vagas=None):
    cheio = list(pokes) + [bytes(344)] * (6 - len(pokes))
    return main_sintetico(b"".join(cheio) + bytes([len(pokes) if vagas is None else vagas, 5, 0, 0]))


def pb7(especie, ec, forma=0, nivel=10, nome="Teste", bola=4, brilho=False, vida=20, ovo=False):
    p = bytearray(260)
    struct.pack_into("<H", p, 0x08, especie)
    struct.pack_into("<HH", p, 0x0C, 1, 2)
    struct.pack_into("<HH", p, 0x18, 1 if brilho else 9000, 2)
    p[0x1D] = forma << 3 | 0b010
    p[0x40:0x40 + 2 * len(nome)] = nome.encode("utf-16-le")
    struct.pack_into("<I", p, 0x74, ovo << 30)
    p[0xDC], p[0xEC] = bola, nivel
    struct.pack_into("<HH", p, 0xF0, vida, 25)
    return _cifra_pokemon(bytes(p), 56, ec)


def _crc(b):
    r = 0
    for x in b:
        r ^= x
        for _ in range(8):
            r = r >> 1 ^ (0xA001 if r & 1 else 0)
    return r


def letsgo(lugares, pokes):
    """``pokes``: {lugar na lista: bytes}; a lista sintética é curta (a tabela de blocos diz o tamanho)."""
    c = bytearray(0x100000)
    ind = b"".join(struct.pack("<H", k) for k in (*lugares, *[1001] * (6 - len(lugares)))) + bytes(6)
    c[0x5A00:0x5A00 + len(ind)] = ind
    for k, b in pokes.items():
        c[0x5C00 + 260 * k:0x5C00 + 260 * (k + 1)] = b
    tab, pos = b"FEEB", 0
    for i, tam in enumerate((0x5A00, len(ind), 260 * 10)):
        tab += struct.pack("<IHH", tam, i, _crc(bytes(c[pos:pos + tam])))
        pos += -(-tam // 512) * 512
    c[0xB8610:0xB8610 + len(tab)] = tab
    return bytes(c)


@pytest.fixture(autouse=True)
def _sem_memoria(monkeypatch):
    monkeypatch.setattr(ps, "_xor_bom", None)
    monkeypatch.delenv("MAGI_RYUJINX_DIR", raising=False)


def gravar(raiz, titulo, conteudo, pasta="0000000000000001", arquivo="main", versao="0"):
    d = raiz / "bis/user/save" / pasta
    (d / versao).mkdir(parents=True, exist_ok=True)
    (d / "ExtraData0").write_bytes(struct.pack("<Q", titulo).ljust(512, b"\0"))
    (d / versao / arquivo).write_bytes(conteudo)
    return d / versao / arquivo


# ------------------------------------------------------------------------------------- dados


def test_tabela_nacional_inteira():
    assert dados.ULTIMA == 1025 and len({n for n, _ in dados.ESPECIES.values()}) == 1025
    marcos = {1: "Bulbasaur", 54: "Psyduck", 151: "Mew", 152: "Chikorita", 251: "Celebi", 386: "Deoxys",
              493: "Arceus", 494: "Victini", 649: "Genesect", 721: "Volcanion", 809: "Melmetal",
              905: "Enamorus", 906: "Sprigatito", 1000: "Gholdengo", 1025: "Pecharunt"}
    assert {n: dados.nome(n) for n in marcos} == marcos
    assert all(1 <= len(t) <= 2 for _, t in dados.ESPECIES.values())


def test_numero_interno_da_9a_geracao():
    assert [dados.nacional_de_interno9(n) for n in (1, 54, 916)] == [1, 54, 916]
    marcos = {917: 982, 919: 918, 952: 978, 1000: 957, 1008: 983, 1023: 1018, 1025: 1013}
    assert {i: dados.nacional_de_interno9(i) for i in marcos} == marcos
    assert sorted(dados.nacional_de_interno9(i) for i in range(917, 1026)) == list(range(917, 1026))
    assert dados.nacional_de_interno9(0) is None and dados.nacional_de_interno9(1026) is None


def test_tipos_pela_forma():
    assert dados.tipos(150) == ("psiquico",) and dados.tipos(150, 1) == ("psiquico", "lutador")
    assert dados.nome_forma(150, 1) == "Mega X" and dados.nome_forma(150, 0) == ""
    assert dados.tipos(37, 1) == ("gelo",) and dados.tipos(479, 2) == ("eletrico", "agua")
    assert dados.tipos(460, 1) == ("planta", "gelo")  # Mega com os tipos da espécie
    assert dados.tipos(201, 27) == ("psiquico",)       # forma fora da tabela
    assert dados.bola(37) == "hisui-origin" and dados.bola(4) == "poke" and dados.bola(200) == "poke"


# ------------------------------------------------------------------------------------- formatos


def test_scarlet_equipe_completa_de_campos():
    c = sv(pk9(1008, forma=0, nivel=33, bola=17, nome="Fulana", apelidado=True, brilho=True),
           pk9(39, ec=0xCAFEBABE, vida=0), pk9(133, ec=1, ovo=True, nome="Egg", vida=0))
    e = ps.equipe_dos_bytes("scarlet", c)
    assert e.vagas[3:] == (None, None, None) and len(e.vagas) == 6
    a, b, o = e.vagas[:3]
    assert a == ps.Pokemon(983, 0, 33, "Fulana", True, 17, True, False, 100, 120) and e.lider == a
    assert (a.nome, a.nome_forma, a.tipos) == ("Kingambit", "", ("sombrio", "aco"))
    assert b.nacional == 39 and b.desmaiado and not b.brilhante
    assert o.ovo and not o.desmaiado
    assert ps.equipe_dos_bytes("violet", c).vagas == e.vagas


def test_todas_as_ordens_dos_blocos():
    for i in range(32):
        e = ps.equipe_dos_bytes("scarlet", sv(pk9(52, ec=i << 13 | 0x55)))
        assert e.lider.nacional == 52 and e.lider.apelido == "Teste" and e.lider.nivel == 50


def test_vaga_alem_da_contagem_e_vazia():
    e = ps.equipe_dos_bytes("scarlet", sv(pk9(1), pk9(4), vagas=1))
    assert e.vagas[0].nacional == 1 and e.vagas[1:] == (None,) * 5


def test_vaga_vazia_cifrada_e_zerada():
    vazio = _cifra_pokemon(bytes(344), 80, 0)
    e = ps.equipe_dos_bytes("legends-za", main_sintetico(
        pk9(150, forma=1, vaga=480) + vazio.ljust(480, b"\0") + bytes(480) * 4))
    assert e.vagas[0].nome_forma == "Mega X" and e.vagas[1:] == (None,) * 5


def test_letsgo():
    c = letsgo((2, 0), {0: pb7(98, 0x9999), 2: pb7(37, 0xABCDEF01, forma=1, brilho=True)})
    e = ps.equipe_dos_bytes("letsgo-pikachu", c)
    a, b = e.vagas[:2]
    assert (a.nacional, a.forma, a.nivel, a.brilhante, a.vida, a.vida_max) == (37, 1, 10, True, 20, 25)
    assert b.nacional == 98 and not b.brilhante and e.vagas[2:] == (None,) * 4


# ------------------------------------------------------------------------------------- save ruim


def _troca(c, i):
    return c[:i] + bytes([c[i] ^ 0x40]) + c[i + 1:]


def test_save_ruim_da_none():
    bom = sv(pk9(52))
    ruins = [b"", b"\0" * 10, bytes(len(bom)), bytes(100_000), os.urandom(60_000), bom[:-1], bom + b"\0",
             bom[: len(bom) // 2], bom[: len(bom) // 2] + bytes(len(bom) // 2),
             main_sintetico(None),                        # sem o bloco da equipe
             main_sintetico(pk9(52) * 5),                 # tamanho de outro jogo
             sv(pk9(52), vagas=7), sv(pk9(1026)), sv(pk9(52, nivel=0)), sv(pk9(52, nivel=101)),
             main_sintetico(pk9(52) * 6 + bytes(4), zeros=0)]  # sem zeros: não há como deduzir
    for c in ruins:
        ps._xor_bom = None
        assert ps.equipe_dos_bytes("scarlet", c) is None
    assert ps.equipe_dos_bytes("legends-za", bom) is None and ps.equipe_dos_bytes("xadrez", bom) is None


def test_soma_de_verificacao_errada_descarta_tudo():
    p = pk9(52)
    assert ps.equipe_dos_bytes("scarlet", sv(p, pk9(4))) is not None
    for i in (6, 8, 100, 327):
        assert ps.equipe_dos_bytes("scarlet", sv(_troca(p, i), pk9(4))) is None


def test_letsgo_crc_errado_ou_cortado():
    c = letsgo((0,), {0: pb7(98, 5)})
    assert ps.equipe_dos_bytes("letsgo-pikachu", c) is not None
    for ruim in (_troca(c, 0x5A01), _troca(c, 0x5C00 + 2000), _troca(c, 0xB8610), _troca(c, 0xB8614), c[:-1],
                 bytes(len(c))):
        assert ps.equipe_dos_bytes("letsgo-pikachu", ruim) is None


def test_lixo_nunca_levanta():
    r, bom = random.Random(3), sv(pk9(52), pk9(58))
    ps.equipe_dos_bytes("scarlet", bom)
    for _ in range(150):
        c = bytearray(bom)
        for _ in range(r.randrange(1, 6)):
            c[r.randrange(2500)] = r.randrange(256)
        for k in ps.JOGOS:
            ps.equipe_dos_bytes(k, bytes(c))


def test_xor_de_outro_jogo_e_deduzido_de_novo():
    outro = bytes(random.Random(8).randrange(256) for _ in range(127))
    assert ps.equipe_dos_bytes("scarlet", sv(pk9(1))).lider.nacional == 1 and ps._xor_bom == XOR
    c = main_sintetico(pk9(4) + bytes(344 * 5) + b"\x01\0\0\0", xor=outro)
    assert ps.equipe_dos_bytes("scarlet", c).lider.nacional == 4 and ps._xor_bom == outro


# ------------------------------------------------------------------------------------- achar o save


SCARLET = ps.JOGOS["scarlet"].titulo


def test_acha_pelo_id_e_pega_o_perfil_mais_novo(tmp_path):
    velho = gravar(tmp_path, SCARLET, sv(pk9(1)), "0000000000000001")
    novo = gravar(tmp_path, SCARLET, sv(pk9(4)), "0000000000000002")
    gravar(tmp_path, 0x0100000000010000, b"outro jogo", "0000000000000003")
    gravar(tmp_path, SCARLET, b"nao confirmado", "0000000000000004", versao="1")
    (tmp_path / "bis/user/save/lixo").mkdir()
    os.utime(velho, (1000, 1000))
    assert ps.achar_save("scarlet", tmp_path) == novo
    assert ps.ler_equipe("scarlet", tmp_path).lider.nacional == 4
    assert ps.achar_save("violet", tmp_path) is None and ps.ler_equipe("violet", tmp_path) is None
    assert ps.achar_save("scarlet", tmp_path / "nada") is None and ps.achar_save("xadrez", tmp_path) is None


def test_raizes_do_ambiente_e_fechadas_nos_testes(tmp_path, monkeypatch):
    assert ps.raizes() == ()  # MAGI_NO_EMULADOR=1 no conftest
    monkeypatch.setenv("MAGI_RYUJINX_DIR", str(tmp_path))
    assert ps.raizes() == (tmp_path,)
    monkeypatch.delenv("MAGI_RYUJINX_DIR")
    monkeypatch.delenv("MAGI_NO_EMULADOR")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert len(ps.raizes()) == 3 and all(tmp_path in r.parents for r in ps.raizes())


def test_le_sem_tocar_no_arquivo(tmp_path):
    arq = gravar(tmp_path, SCARLET, sv(pk9(1)))
    arq.chmod(0o400)
    antes, st = arq.read_bytes(), arq.stat()
    assert ps.ler_equipe("scarlet", tmp_path) is not None
    assert arq.read_bytes() == antes and arq.stat().st_mtime_ns == st.st_mtime_ns
    assert sorted(p.name for p in arq.parent.iterdir()) == ["main"]


def test_fifo_pasta_e_arquivo_enorme_nao_prendem(tmp_path, monkeypatch):
    os.mkfifo(tmp_path / "f")
    assert ps.ler_bytes(tmp_path / "f") is None and ps.ler_bytes(tmp_path) is None
    assert ps.ler_bytes(tmp_path / "nada") is None
    (tmp_path / "g").write_bytes(b"12345")
    monkeypatch.setattr(ps, "MAX_BYTES", 4)
    assert ps.ler_bytes(tmp_path / "g") is None


# ------------------------------------------------------------------------------------- qual jogo


@pytest.mark.parametrize(("rom", "chave"), [
    ("/g/Pokemon Scarlet.xci", "scarlet"), ("/g/POKÉMON Violet.nsp", "violet"),
    ("/g/Pokemon Legends Z-A.nsp", "legends-za"), ("/g/Pokémon Legends_ Z-A [v0].nsp", "legends-za"),
    ("/g/Pokemon Lets Go Pikachu.nsp", "letsgo-pikachu"), ("/g/Pokemon Let's Go, Eevee!.nsp", "letsgo-eevee"),
    ("/g/Pokemon [0100A3D008C5C000][v0].nsp", "scarlet"), ("/g/Pokemon Legends Arceus.nsp", None),
    ("/g/Pokemon Sword.nsp", None), ("/g/Scarlet Nexus.nsp", None),
])
def test_jogo_pela_linha_de_comando(rom, chave):
    assert ps.jogo_da_linha(["--fullscreen", rom]) == chave
    e = reconhecer(["/app/bin/Ryujinx", "--fullscreen", rom])
    assert e.jogo == chave


# ------------------------------------------------------------------------------------- vigia


def _mexe(arq, c, quando):
    arq.write_bytes(c)
    os.utime(arq, (quando, quando))


def test_olheiro_abre_assenta_e_guarda_a_boa(tmp_path):
    arq = gravar(tmp_path, SCARLET, b"")
    _mexe(arq, sv(pk9(1)), 1000)
    o = pv.Olheiro("scarlet", tmp_path)
    assert o.passo(2000.0).lider.nacional == 1          # abriu: o save antigo é lido logo
    assert o.passo(2005.0) is None
    _mexe(arq, sv(pk9(4)), 2006)
    assert o.passo(2007.0) is None                      # assentando
    _mexe(arq, sv(pk9(4), pk9(7)), 2009)
    assert o.passo(2010.0) is None and o.passo(2014.0) is None
    assert o.passo(2015.0).vagas[1].nacional == 7
    _mexe(arq, sv(pk9(4), pk9(7)), 2020)                # salvou sem mudar a equipe
    assert o.passo(2021.0) is None and o.passo(2027.0) is None
    arq.rename(arq.with_name("x"))                      # o emulador trocando a pasta
    assert o.passo(2030.0) is None and o.equipe.lider.nacional == 4


def test_olheiro_desiste_do_ilegivel_ate_mudar(tmp_path, monkeypatch, caplog):
    arq = gravar(tmp_path, SCARLET, b"")
    _mexe(arq, sv(pk9(1)), 1000)
    o = pv.Olheiro("scarlet", tmp_path)
    o.passo(2000.0)
    _mexe(arq, bytes(5000), 2000)
    lidas = []
    ler = ps.ler_bytes
    monkeypatch.setattr(ps, "ler_bytes", lambda a: lidas.append(1) or ler(a))
    with caplog.at_level(logging.DEBUG):
        for t in range(2005, 2100, 5):
            assert o.passo(float(t)) is None
    assert len(lidas) == pv.TENTATIVAS and o.equipe.lider.nacional == 1
    assert str(tmp_path) not in caplog.text and "Bulbasaur" not in caplog.text and "Teste" not in caplog.text
    _mexe(arq, sv(pk9(7)), 2100)
    assert o.passo(2101.0) is None and o.passo(2106.0).lider.nacional == 7


def _espera(cond, s=5.0):
    fim = time.monotonic() + s
    while not cond() and time.monotonic() < fim:
        time.sleep(0.005)
    return cond()


def test_vigia_na_thread_dele(tmp_path):
    _mexe(gravar(tmp_path, SCARLET, b""), sv(pk9(1)), 1000)
    avisos = []
    v = pv.Vigia(lambda e: avisos.append((e, threading.current_thread().name)), raiz=tmp_path, passo_s=0.01)
    v.ver(None)
    assert v.versao == 0 and not avisos
    aberto = Emulacao("ryujinx", True, jogo="scarlet")
    v.ver(aberto)
    v.ver(aberto)
    assert _espera(lambda: avisos) and v.versao == 1 and v.equipe.lider.nacional == 1
    assert avisos[0][1] == "pokemon-vigia"
    assert _espera(lambda: sum(t.name == "pokemon-vigia" for t in threading.enumerate()) == 1)
    v.ver(Emulacao("ryujinx", True))  # outro Pokémon, sem leitor
    assert v.equipe is None and v.versao == 2 and avisos[-1][0] is None
    assert _espera(lambda: not any(t.name == "pokemon-vigia" for t in threading.enumerate()))


def test_vigia_desligado_ou_outro_emulador_nao_le(tmp_path, monkeypatch):
    monkeypatch.setattr(pv.Olheiro, "passo", lambda *a: pytest.fail("leu"))
    for v, emu in ((pv.Vigia(ligado=False, raiz=tmp_path), "ryujinx"), (pv.Vigia(raiz=tmp_path), "melonds")):
        v.ver(Emulacao(emu, True, jogo="scarlet"))
        assert v._fim is None and v.equipe is None


def test_vigia_sobrevive_a_erro_e_nao_conta_a_equipe(tmp_path, monkeypatch, caplog):
    def quebra(self, agora):
        raise RuntimeError("segredo")
    monkeypatch.setattr(pv.Olheiro, "passo", quebra)
    v = pv.Vigia(raiz=tmp_path, passo_s=0.01)
    v.ver(Emulacao("ryujinx", True, jogo="scarlet"))
    assert _espera(lambda: caplog.text.count("RuntimeError") >= 2)
    v.parar()
    assert "segredo" not in caplog.text


def test_repr_nao_mostra_a_equipe():
    e = ps.equipe_dos_bytes("scarlet", sv(pk9(52, nome="Fulana")))
    for t in (repr(e), str(e), repr(e.vagas), f"{e.lider}"):
        assert "Fulana" not in t and "52" not in t and "Meowth" not in t


def test_modulos_sem_qt_e_sem_rede():
    for m in (ps, pv, dados):
        fonte = open(m.__file__, encoding="utf-8").read()
        assert not any(x in fonte for x in ("PySide6", "import socket", "urllib", "requests", "subprocess"))


# ------------------------------------------------------------------------------------- qual save


def metadata(raiz, titulo, quando):
    d = raiz / "games" / f"{titulo:016x}" / "gui"
    d.mkdir(parents=True, exist_ok=True)
    (d / "metadata.json").write_text(json.dumps({"timespan_played": "00:00:00", "last_played_utc": quando}))


def jogos_inventados(monkeypatch):
    j = {c: dataclasses.replace(ps.JOGOS["scarlet"], chave=c, titulo=t)
         for c, t in (("jogo-a", 0x0100AAAA00000000), ("jogo-b", 0x0100BBBB00000000),
                      ("jogo-c", 0x0100CCCC00000000))}
    monkeypatch.setattr(ps, "JOGOS", j)
    return j


def test_ultimo_jogado_pelo_metadata(tmp_path, monkeypatch):
    j = jogos_inventados(monkeypatch)
    assert ps.ultimo_jogado(tmp_path) is None
    metadata(tmp_path, j["jogo-a"].titulo, "2026-01-02T03:04:05.1234567Z")
    metadata(tmp_path, j["jogo-b"].titulo, "2026-01-02T03:04:06Z")
    metadata(tmp_path, j["jogo-c"].titulo, None)  # nunca jogado
    assert ps.ultimo_jogado(tmp_path) == "jogo-b"
    metadata(tmp_path, j["jogo-a"].titulo, "2026-01-02T03:05:00+00:00")
    assert ps.ultimo_jogado(tmp_path) == "jogo-a"
    (tmp_path / "games" / f"{j['jogo-a'].titulo:016x}" / "gui" / "metadata.json").write_text("{lixo")
    assert ps.ultimo_jogado(tmp_path) == "jogo-b"
    outra = tmp_path / "portatil"
    metadata(outra, j["jogo-c"].titulo, "2027-01-01T00:00:00Z")
    assert ps.ultimo_jogado(extras=(str(outra),)) == "jogo-c"  # vale em qualquer das pastas


def test_pastas_portateis_lembradas(tmp_path, monkeypatch):
    assert ps.lembradas() == () and ps.lembrar(tmp_path / "x") is None  # nos testes: nada em disco
    estado = tmp_path / "estado" / "pastas.json"
    monkeypatch.setenv("MAGI_RYUJINX_PASTAS", str(estado))
    for k in range(ps.MAX_PASTAS + 3):
        ps.lembrar(tmp_path / f"p{k}")
    ps.lembrar(tmp_path / "p4")
    vistas = ps.lembradas()
    assert len(vistas) == ps.MAX_PASTAS and vistas[0] == tmp_path / "p4" and vistas[1] == tmp_path / "p10"
    assert ps.raizes(extras=(str(tmp_path / "p4"),)) == vistas  # a da linha de comando primeiro, sem repetir
    assert ps.raizes(tmp_path / "so") == (tmp_path / "so",)
    estado.write_text("{lixo")
    assert ps.lembradas() == ()


def test_save_da_pasta_portatil_ganha_se_for_o_mais_novo(tmp_path):
    comum, portatil = tmp_path / "comum", tmp_path / "portatil"
    velho = gravar(comum, SCARLET, sv(pk9(1)))
    os.utime(velho, (1000, 1000))
    gravar(portatil, SCARLET, sv(pk9(4)))
    assert ps.ler_equipe("scarlet", extras=(str(comum),)).lider.nacional == 1
    assert ps.ler_equipe("scarlet", extras=(str(portatil), str(comum))).lider.nacional == 4


def test_vigia_sem_pokemon_aberto_nao_mostra_equipe(tmp_path):
    _mexe(gravar(tmp_path, SCARLET, b""), sv(pk9(1)), 1000)
    metadata(tmp_path, SCARLET, "2026-01-02T03:04:05Z")  # jogado antes, mas fechado agora
    v = pv.Vigia(raiz=tmp_path, passo_s=0.01)
    v.ver(None)
    time.sleep(0.05)
    assert v.equipe is None  # sem Pokémon aberto, nada de bandeira
    v.ver(Emulacao("ryujinx", True, jogo="scarlet"))
    assert _espera(lambda: v.equipe is not None) and v.equipe.lider.nacional == 1
    v.ver(Emulacao("melonds", True, jogo="scarlet"))  # um Pokémon que o leitor não lê
    assert v.equipe is None
    v.ver(Emulacao("ryujinx", True, jogo="scarlet"))
    assert _espera(lambda: v.equipe is not None)
    v.ver(Emulacao("cemu", False))  # fechou e abriu outro jogo: as bandeiras saem
    assert _espera(lambda: v.equipe is None)
    v.parar()
    assert v.equipe is None
    assert _espera(lambda: not any(t.name == "pokemon-vigia" for t in threading.enumerate()))


def test_vigia_le_e_lembra_a_pasta_portatil(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_RYUJINX_PASTAS", str(tmp_path / "pastas.json"))
    portatil = tmp_path / "portatil"
    _mexe(gravar(portatil, SCARLET, b""), sv(pk9(7)), 1000)
    metadata(portatil, SCARLET, "2026-01-02T03:04:05Z")
    v = pv.Vigia(passo_s=0.01)
    v.ver(Emulacao("ryujinx", True, jogo="scarlet", dados=str(portatil)))
    assert _espera(lambda: v.equipe is not None) and v.equipe.lider.nacional == 7
    assert ps.lembradas() == (portatil,)
    v.ver(None)  # fechou: as bandeiras saem; a pasta continua lembrada para a próxima vez
    assert _espera(lambda: v.equipe is None)
    assert ps.lembradas() == (portatil,)
    v.parar()


def gravar_yuzu(raiz, titulo, conteudo, perfil="00112233445566778899AABBCCDDEEFF", arquivo="main"):
    d = raiz / "nand/user/save/0000000000000000" / perfil / f"{titulo:016X}"
    d.mkdir(parents=True, exist_ok=True)
    (d / arquivo).write_bytes(conteudo)
    return d / arquivo


def test_save_da_familia_do_yuzu(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_EDEN_DIR", str(tmp_path / "eden"))
    assert ps.achar_save("scarlet") is None
    backup = gravar_yuzu(tmp_path / "eden", SCARLET, sv(pk9(3)), arquivo="backup")
    assert ps.achar_save("scarlet") == backup  # sem o arquivo do jogo, vale o backup (o Eden grava assim)
    assert ps.ler_equipe("scarlet").lider.nacional == 3
    main = gravar_yuzu(tmp_path / "eden", SCARLET, sv(pk9(5)))
    os.utime(main, ns=(1, 1))  # mais velho que o backup, mas é o arquivo do jogo: o backup não conta
    assert ps.achar_save("scarlet") == main
    outro = gravar_yuzu(tmp_path / "eden", SCARLET, sv(pk9(7)), perfil="FFEEDDCCBBAA99887766554433221100")
    assert ps.achar_save("scarlet") == outro  # dois perfis: o gravado por último
    assert ps.achar_save("scarlet", raiz=tmp_path / "ryujinx") is None  # pasta do Ryujinx pedida: só ela


def test_raizes_yuzu_isoladas_nos_testes(tmp_path, monkeypatch):
    monkeypatch.delenv("MAGI_EDEN_DIR", raising=False)
    assert ps.raizes_yuzu() == ()  # MAGI_NO_EMULADOR=1 no conftest
    assert ps.raizes_yuzu((str(tmp_path),)) == (tmp_path,)


def test_vigia_le_o_save_do_eden(tmp_path, monkeypatch):
    monkeypatch.setenv("MAGI_EDEN_DIR", str(tmp_path))
    os.utime(gravar_yuzu(tmp_path, SCARLET, sv(pk9(9)), arquivo="backup"), (1000, 1000))
    v = pv.Vigia(passo_s=0.01)
    v.ver(Emulacao("eden", True, jogo="scarlet"))
    assert _espera(lambda: v.equipe is not None) and v.equipe.lider.nacional == 9
    v.ver(Emulacao("dolphin-emu", True, jogo="scarlet"))  # outro formato de save: nada
    assert _espera(lambda: v.equipe is None)
    v.parar()

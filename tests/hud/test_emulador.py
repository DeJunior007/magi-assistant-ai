"""Detector de emulador Nintendo (gatilho do Pikachu no palco): função pura sobre as linhas de comando."""
from wired.emulador import Emulacao, escolher, reconhecer


def test_ryujinx_flatpak_com_pokemon():
    args = ["/app/bin/Ryujinx", "--fullscreen", "/home/x/Games/Switch/Pokemon Scarlet.xci"]
    assert reconhecer(args) == Emulacao("ryujinx", True)


def test_pokemon_com_acento_e_caixa():
    assert reconhecer(["dolphin-emu", "-e", "/roms/POKÉMON Colosseum.iso"]).pokemon


def test_emulador_sem_rom_conta_como_nintendo_sem_pokemon():
    assert reconhecer(["/usr/bin/ryujinx"]) == Emulacao("ryujinx", False)
    assert reconhecer(["melonDS", "/roms/mario kart ds.nds"]) == Emulacao("melonds", False)


def test_retroarch_so_com_nucleo_nintendo():
    args = ["retroarch", "-L", "/cores/mgba_libretro.so", "/roms/Pokemon Emerald.gba"]
    assert reconhecer(args) == Emulacao("retroarch:mgba", True)
    assert reconhecer(["retroarch", "-L", "/cores/genesis_plus_gx_libretro.so", "/roms/sonic.md"]) is None
    assert reconhecer(["retroarch"]) is None


def test_outros_processos_nao_contam():
    assert reconhecer(["/usr/bin/python3", "pokemon.py"]) is None
    assert reconhecer(["bwrap", "--args", "io.github.ryubing.Ryujinx"]) is None
    assert reconhecer([]) is None
    assert reconhecer([""]) is None


def test_escolher_prefere_o_pokemon():
    linhas = [["bash"], ["cemu"], ["Ryujinx", "/g/Pokemon Legends Z-A.nsp"], ["firefox"]]
    assert escolher(linhas) == Emulacao("ryujinx", True)
    assert escolher([["bash"], ["cemu"]]) == Emulacao("cemu", False)
    assert escolher([["bash"]]) is None


def test_pasta_de_dados_do_ryujinx_portatil():
    args = ["/opt/ryu/Ryujinx", "--root-data-dir", "/dados/ryu", "--fullscreen", "/g/Pokemon Legends Z-A.nsp"]
    e = reconhecer(args)
    assert e.dados == "/dados/ryu" and e.jogo == "legends-za" and e == Emulacao("ryujinx", True)
    assert reconhecer(["Ryujinx", "-r", "/d2", "/g/Pokemon Scarlet.xci"]).dados == "/d2"
    assert reconhecer(["Ryujinx", "--root-data-dir=/d3"]).dados == "/d3"
    assert reconhecer(["Ryujinx", "--root-data-dir"]).dados is None
    assert reconhecer(["/app/bin/Ryujinx", "/g/Pokemon Scarlet.xci"]).dados is None
    assert reconhecer(["yuzu", "-r", "/d4", "/g/Pokemon Scarlet.xci"]).dados is None  # só o Ryujinx

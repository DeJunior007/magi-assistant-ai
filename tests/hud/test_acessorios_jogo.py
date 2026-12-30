"""J1: o jogo, a regra e o debounce dos acessórios da Condessa (sem Qt, sem rede)."""
import pytest
from wired.acessorio_regra import (
    ACESSORIOS,
    DESLIGAR,
    HUMOR,
    Debounce,
    Escolha,
    Info,
    Jogo,
    Seletor,
    escolher,
    jogos_do_estado,
    normalizar,
)
from wired.emulador import Emulacao


def steam(appid, nome):
    return Jogo("steam", appid, nome)


# ---- específicos e LEGO ----

@pytest.mark.parametrize("appid,nome,id_", [
    ("1091500", "CYBERPUNK 2077", "cyberpunk"),
    ("292030", "THE WITCHER 3: WILD HUNT", "witcher"),
    ("1174180", "RED DEAD REDEMPTION 2", "rdr2"),
    ("990080", "HOGWARTS LEGACY", "sonserina"),
])
def test_especificos_por_appid(appid, nome, id_):
    # mesmo com gêneros que levariam a outro acessório, o específico ganha
    assert escolher(steam(appid, nome), Info(("Action", "RPG"), ("Open World", "FPS"))) == id_


def test_especifico_pelo_nome_quando_o_appid_nao_bate():
    assert escolher(steam("1", "The Witcher® 3: Wild Hunt – Game of the Year")) == "witcher"
    assert escolher(steam("2", "Hogwarts Legacy™ Deluxe")) == "sonserina"


def test_lego_pelo_comeco_do_nome():
    assert normalizar("LEGO® Star Wars™: The Skywalker Saga") == "lego star wars : the skywalker saga"
    assert escolher(steam("21000", "LEGO® Batman™: The Videogame"), Info(("Action",))) == "lego"
    assert escolher(steam("3", "LEGO® Star Wars"), None) == "lego"
    assert escolher(steam("4", "Megalego Adventures"), None) is None   # só no começo


# ---- gêneros ----

def test_palworld_sobrevivencia_e_stardew_fazenda():
    palworld = Info(("Action", "Adventure", "RPG", "Indie", "Early Access"),
                    ("Open World Survival Craft", "Multiplayer", "Survival", "Open World",
                     "Creature Collector"))
    assert escolher(steam("9000001", "PALWORLD"), palworld) == "sobrevivencia"
    stardew = Info(("Indie", "RPG", "Simulation"),
                   ("Farming Sim", "Pixel Graphics", "Multiplayer", "Relaxing", "Life Sim", "Story Rich"))
    assert escolher(steam("9000002", "STARDEW VALLEY"), stardew) == "fazenda"


def test_ordem_do_mais_especifico_e_tags_vencem_generos():
    assert escolher(steam("5", "X"), Info((), ("Roguelike", "FPS"))) == "fps"
    assert escolher(steam("5", "X"), Info((), ("story rich", "fighting"))) == "luta"   # sem caixa
    # gênero Sports com a tag Open World: a tag vence
    assert escolher(steam("5", "X"), Info(("Sports",), ("Open World",))) == "rpg"
    assert escolher(steam("5", "X"), Info(("Racing", "Action"), ())) == "esporte"
    assert escolher(steam("5", "X"), Info(("RPG", "Action"), ())) == "rpg"
    assert escolher(steam("5", "X"), Info(("Adventure",), ())) == "aventura"
    assert escolher(steam("5", "X"), Info(("Simulation", "Strategy"), ("Strategy",))) is None
    assert escolher(steam("5", "X"), None) is None   # a loja ainda não respondeu


# ---- fixos sem loja (D3) ----

def test_minecraft_e_emuladores():
    assert escolher(Jogo("minecraft", None, "MINECRAFT")) == "sobrevivencia"
    assert escolher(Jogo("emulador", None, "ryujinx", pokemon=True)) == "pokemon"
    assert escolher(Jogo("emulador", None, "dolphin", pokemon=False)) == "aventura"
    assert escolher(None) is None


def test_pokemon_e_especifico_e_vence_o_jrpg():
    assert ACESSORIOS["pokemon"].pets == ("pikachu",)
    assert escolher(Jogo("emulador", None, "retroarch:mgba", pokemon=True)) == "pokemon"
    # pelo nome/título também, com ou sem acento e caixa
    assert escolher(Jogo("emulador", None, "Pokémon Esmeralda")) == "pokemon"
    assert escolher(Jogo("emulador", None, "POKEMON-firered")) == "pokemon"
    # sem a arte do específico, cai no gênero JRPG (D12)
    poke = Jogo("emulador", None, "ryujinx", pokemon=True)
    assert escolher(poke, tem_arte=lambda i: i != "pokemon") == "jrpg"
    # Steam não é emulador: o nome sozinho não liga o específico
    assert escolher(steam("1", "Pokemon Fan Game")) is None


def test_jogos_do_estado_pokemon_vira_especifico():
    jogos = jogos_do_estado(None, Emulacao("ryujinx", True))
    assert jogos == [Jogo("emulador", None, "ryujinx", pokemon=True)]
    s = Seletor(None)
    s.atualizar(jogos, 0.0)
    assert s.atualizar(jogos, 5.0) == Escolha("pokemon", ("pikachu",), ACESSORIOS["pokemon"].cores)


def test_jogos_do_estado():
    assert jogos_do_estado(None, None) == []
    assert jogos_do_estado((None, "MINECRAFT")) == [Jogo("minecraft", None, "MINECRAFT")]
    assert jogos_do_estado(("1091500", "CYBERPUNK 2077"), Emulacao("ryujinx", True)) == [
        Jogo("steam", "1091500", "CYBERPUNK 2077"), Jogo("emulador", None, "ryujinx", pokemon=True)]


# ---- correção local e arte (D12) ----

def test_correcao_local_forca_e_desliga():
    assert escolher(steam("6", "X"), Info(("Action",)), correcao="fazenda") == "fazenda"
    assert escolher(steam("1091500", "CYBERPUNK 2077"), correcao=DESLIGAR) is None
    assert escolher(steam("6", "X"), Info(("Action",)), correcao="inexistente") == "aventura"


def test_sem_arte_desce_um_nivel():
    def sem_especificos(id_):
        return id_ not in {"cyberpunk", "witcher", "rdr2", "sonserina", "lego"}

    assert escolher(steam("1091500", "CYBERPUNK 2077"), Info(("Action", "RPG"), ("Open World",)),
                    sem_especificos) == "rpg"
    assert escolher(steam("1091500", "CYBERPUNK 2077"), None, sem_especificos) is None
    assert escolher(steam("7", "LEGO® Star Wars"), Info(("Action",)), sem_especificos) == "aventura"
    assert escolher(steam("8", "X"), Info((), ("FPS", "Survival")), lambda i: i != "fps") == "sobrevivencia"
    assert escolher(steam("8", "X"), Info((), ("FPS",)), lambda i: False) is None


# ---- debounce (D10) ----

def test_debounce_entra_em_5s_sai_em_2_5s():
    d = Debounce()
    assert d.passo("rpg", 0.0) is None
    assert d.passo("rpg", 4.9) is None
    assert d.passo("rpg", 5.0) == "rpg"
    assert d.passo(None, 6.0) == "rpg"
    assert d.passo(None, 8.4) == "rpg"
    assert d.passo(None, 8.5) is None                # D10 (2026-12-01): 2,5 s


def test_debounce_pula_launcher_e_crash():
    d = Debounce(sair=15.0)
    d.passo("rpg", 0.0)
    assert d.passo(None, 3.0) is None        # launcher fechou antes dos 5 s
    assert d.passo("rpg", 4.0) is None       # recomeça a contar
    assert d.passo("rpg", 8.9) is None
    assert d.passo("rpg", 9.0) == "rpg"
    assert d.passo(None, 10.0) == "rpg"      # crash
    assert d.passo("rpg", 20.0) == "rpg"     # reabriu antes dos 15 s
    assert d.passo(None, 21.0) == "rpg"
    assert d.passo(None, 35.0) == "rpg"      # a contagem do sumiço recomeçou em 21
    assert d.passo(None, 36.0) is None


def test_debounce_troca_entre_acessorios_em_5s():
    d = Debounce()
    d.passo("rpg", 0.0)
    d.passo("rpg", 5.0)
    assert d.passo("fps", 6.0) == "rpg"
    assert d.passo("fps", 11.0) == "fps"


# ---- seletor: estado → escolha (D2 + D10) ----

class LojaFalsa:
    def __init__(self, infos=None, correcoes=None):
        self.infos, self.correcoes, self.pedidos = infos or {}, correcoes or {}, []

    def info(self, appid):
        self.pedidos.append(appid)
        return self.infos.get(appid)

    def correcao(self, appid):
        return self.correcoes.get(appid)


def test_seletor_devolve_acessorio_pets_e_cores():
    s = Seletor(LojaFalsa())
    cp = [steam("1091500", "CYBERPUNK 2077")]
    assert s.atualizar(cp, 0.0) is None
    e = s.atualizar(cp, 5.0)
    assert e == Escolha("cyberpunk", ("drone", "capri"), ("#00f0ff", "#ff2a6d"))
    acessorio, pets, cores = e
    assert acessorio == "cyberpunk"
    assert s.atualizar([], 6.0) == e
    assert s.atualizar([], 21.0) is None


def test_seletor_pets_dos_especificos_e_cores_dos_generos():
    assert ACESSORIOS["witcher"].pets == ("corvo", "lobo")
    assert ACESSORIOS["witcher"].as_vezes   # o "Igni"
    assert ACESSORIOS["rdr2"].pets == ("gata-bandana",)
    assert ACESSORIOS["sonserina"].pets == ("coruja",)
    assert ACESSORIOS["lego"].pets == ("torre-lego",)
    assert ACESSORIOS["fps"].pets == ()
    assert HUMOR in ACESSORIOS["narrativa"].cores


def test_seletor_dois_jogos_vale_o_mais_recente():
    s = Seletor(LojaFalsa())
    hl = steam("990080", "HOGWARTS LEGACY")
    poke = Jogo("emulador", None, "ryujinx", pokemon=True)
    s.atualizar([hl], 0.0)
    assert s.atualizar([hl], 5.0).acessorio == "sonserina"
    assert s.atualizar([hl, poke], 10.0).acessorio == "sonserina"   # a ordem da lista não importa
    assert s.atualizar([poke, hl], 15.0).acessorio == "pokemon"     # o emulador abriu depois
    assert s.atualizar([hl], 16.0).acessorio == "pokemon"           # fechou: volta o outro em 5 s
    assert s.atualizar([hl], 21.0).acessorio == "sonserina"


def test_seletor_genero_chega_depois_pela_loja_e_correcao():
    loja = LojaFalsa()
    s = Seletor(loja)
    pal = [steam("9000001", "PALWORLD")]
    assert s.atualizar(pal, 0.0) is None
    loja.infos["9000001"] = Info((), ("Survival",))
    assert s.atualizar(pal, 2.0) is None
    assert s.atualizar(pal, 7.0).acessorio == "sobrevivencia"
    assert loja.pedidos == ["9000001"] * 3   # só o appid vai à loja

    loja2 = LojaFalsa(correcoes={"1091500": DESLIGAR})
    s2 = Seletor(loja2)
    assert s2.atualizar([steam("1091500", "CYBERPUNK 2077")], 0.0) is None
    assert s2.atualizar([steam("1091500", "CYBERPUNK 2077")], 30.0) is None


def test_seletor_sem_arte_e_minecraft():
    s = Seletor(None, tem_arte=lambda i: i != "sobrevivencia")
    assert s.atualizar([Jogo("minecraft", None, "MINECRAFT")], 0.0) is None
    assert s.atualizar([Jogo("minecraft", None, "MINECRAFT")], 10.0) is None


# ---- gamerhud: steam_app() e o chip igual ----

class _Entrada:
    def __init__(self, name):
        self.name = name


def _proc_falso(monkeypatch, cmdlines):
    import gamerhud
    monkeypatch.setattr(gamerhud.os, "scandir", lambda _p: [_Entrada(str(i)) for i in range(len(cmdlines))]
                        + [_Entrada("self")])
    monkeypatch.setattr(gamerhud, "readb", lambda p: cmdlines[int(p.split("/")[2])])
    monkeypatch.setattr(gamerhud, "steam_game_name", lambda appid: {"1091500": "CYBERPUNK 2077"}[appid])
    return gamerhud


def test_steam_app_e_steam_game(monkeypatch):
    reaper = b"\0".join([b"reaper", b"SteamLaunch", b"AppId=228980", b"AppId=1091500", b"--", b"x"])
    g = _proc_falso(monkeypatch, [b"bash\0", reaper])
    assert g.steam_app() == ("1091500", "CYBERPUNK 2077")
    assert g.steam_game() == "CYBERPUNK 2077"

    java = b"\0".join([b"/usr/bin/java", b"--gameDir", b"/x", b"--assetsDir", b"/y"])
    g = _proc_falso(monkeypatch, [java])
    assert g.steam_app() == (None, g.MINECRAFT)
    assert g.steam_game() == g.MINECRAFT

    g = _proc_falso(monkeypatch, [b"bash\0", b""])
    assert g.steam_app() is None
    assert g.steam_game() is None

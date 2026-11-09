"""CA-I50: ``BibliotecaLocal`` une librarycache + appinfo, horas, instalados, coleções, conquistas e
jogos fora da Steam; sem ``appinfo`` cai para os instalados com o aviso certo (RL.12)."""

from __future__ import annotations

import json
import os

from magi.common.contracts import Game
from magi.core.steam_local import SteamLocal
from magi.games.biblioteca import AVISO_CACHE, AVISO_QUEDA, TTL_STEAM, BibliotecaLocal
from magi.games.tipos import Biblioteca, chave_local, chave_steam
from tests.games.vdf_fixture import appinfo_v29, common, kv

CONTA = "0"
RDR, PORTAL, DLC, FERRAMENTA, HADES = 1001, 1002, 1003, 1004, 1005
NOW = 1_800_000_000.0


class Relogio:
    def __init__(self) -> None:
        self.t = NOW

    def __call__(self) -> float:
        return self.t


def montar(tmp_path, com_appinfo: bool = True):
    root = tmp_path / "Steam"
    apps = root / "steamapps"
    apps.mkdir(parents=True)
    (apps / "libraryfolders.vdf").write_text('"libraryfolders" { }')
    (apps / f"appmanifest_{PORTAL}.acf").write_text(
        f'"AppState" {{ "appid" "{PORTAL}" "name" "Portal 2" "installdir" "Portal 2" }}')
    (apps / f"appmanifest_{HADES}.acf").write_text(
        f'"AppState" {{ "appid" "{HADES}" "name" "Hades" "installdir" "Hades" }}')
    cache = root / "appcache"
    lib = cache / "librarycache"
    lib.mkdir(parents=True)
    for appid in (RDR, PORTAL, DLC, FERRAMENTA):
        (lib / str(appid)).mkdir()
    (lib / f"{HADES}_header.jpg").write_bytes(b"")  # formato antigo (arquivos soltos)
    (lib / "assetcache.vdf").write_text("")
    if com_appinfo:
        (cache / "appinfo.vdf").write_bytes(appinfo_v29({
            RDR: common("Red Dead Redemption 2", "game", devs=("Rockstar Games",),
                        franquias=("Red Dead",)),
            PORTAL: common("Portal 2", "Game", devs=("Valve",), franquias=("Portal",)),
            DLC: common("Red Dead Redemption 2 - Trilha", "DLC"),
            FERRAMENTA: common("Ferramenta", "tool"),
            HADES: common("Hades", "game", devs=("Supergiant Games",)),
        }))
    cfg = root / "userdata" / CONTA / "config"
    cfg.mkdir(parents=True)
    (cfg / "localconfig.vdf").write_text(
        '"UserLocalConfigStore" { "Software" { "Valve" { "Steam" { "apps" { '
        f'"{RDR}" {{ "LastPlayed" "{int(NOW) - 86400}" "Playtime" "6120" }} '
        f'"{PORTAL}" {{ "Playtime" "0" }} }} }} }} }} }}')
    (cfg / "cloudstorage").mkdir()
    (cfg / "cloudstorage" / "cloud-storage-namespace-1.json").write_text(json.dumps([
        ["user-collections.favorite", {"value": json.dumps({"added": [RDR]})}],
        ["user-collections.hidden", {"value": json.dumps({"added": [HADES]})}],
    ]))
    stats = cache / "stats"
    stats.mkdir()
    bits = {str(i): {"name": f"A{i}", "display": {"name": {"english": f"A{i}"}}} for i in range(4)}
    schema = kv({str(PORTAL): {"stats": {"1": {"bits": bits}}}})
    (stats / f"UserGameStatsSchema_{PORTAL}.bin").write_bytes(schema)
    (stats / f"UserGameStats_{CONTA}_{PORTAL}.bin").write_bytes(kv({"cache": {"1": {"data": 0b0111}}}))
    return root


def biblioteca(root, relogio=None, horas=None):
    minecraft = chave_local("Minecraft")
    sess = horas if horas is not None else {minecraft: (300, NOW - 7200)}
    return BibliotecaLocal(
        root, SteamLocal(root),
        custom=[Game(appid=2_000_000_000, name="Jogo Avulso", aliases=("avulso",), command="avulso")],
        conhecidos={"java": "Minecraft"},
        sessoes=lambda: sess,
        agora=relogio or Relogio(),
    )


def test_lista_unida(tmp_path):
    bib = biblioteca(montar(tmp_path))
    assert isinstance(bib, Biblioteca)
    jogos = {j.chave: j for j in bib.jogos()}
    assert set(jogos) == {chave_steam(RDR), chave_steam(PORTAL), chave_steam(HADES),
                          chave_local("Minecraft"), chave_local("Jogo Avulso")}
    rdr = jogos[chave_steam(RDR)]
    assert (rdr.nome, rdr.appid, rdr.instalado, rdr.minutos, rdr.ultima_vez, rdr.fonte_horas) == (
        "Red Dead Redemption 2", RDR, False, 6120, NOW - 86400, "steam")
    assert rdr.favorito_steam and not rdr.oculto_steam
    assert rdr.desenvolvedores == ("Rockstar Games",) and rdr.franquias == ("Red Dead",)
    assert rdr.conquistas is None
    portal = jogos[chave_steam(PORTAL)]
    assert portal.instalado and portal.minutos == 0 and portal.conquistas == (3, 4)
    hades = jogos[chave_steam(HADES)]
    assert hades.instalado and hades.oculto_steam and hades.minutos is None and hades.fonte_horas is None
    mine = jogos[chave_local("Minecraft")]
    assert (mine.nome, mine.appid, mine.minutos, mine.ultima_vez, mine.fonte_horas) == (
        "Minecraft", None, 300, NOW - 7200, "sessoes")
    avulso = jogos[chave_local("Jogo Avulso")]
    assert avulso.instalado and avulso.minutos is None
    assert bib.aproximada and bib.aviso == AVISO_CACHE


def test_achar_acha_o_nao_instalado(tmp_path):
    bib = biblioteca(montar(tmp_path))
    (jogo, nota), *_ = bib.achar("red dead")
    assert jogo.chave == chave_steam(RDR) and not jogo.instalado and 0.85 <= nota <= 1.0
    assert bib.achar("minecraft")[0][0].chave == chave_local("Minecraft")
    assert bib.achar("avulso")[0] == (next(j for j in bib.jogos() if j.nome == "Jogo Avulso"), 1.0)
    assert bib.achar("") == [] and bib.achar("portal", limite=0) == []
    assert len(bib.achar("portal", limite=1)) == 1


def test_queda_sem_appinfo(tmp_path):
    bib = biblioteca(montar(tmp_path, com_appinfo=False))
    chaves = {j.chave for j in bib.jogos()}
    assert chaves == {chave_steam(PORTAL), chave_steam(HADES), chave_local("Minecraft"),
                      chave_local("Jogo Avulso")}
    assert bib.aviso == AVISO_QUEDA and bib.aproximada
    portal = next(j for j in bib.jogos() if j.appid == PORTAL)
    assert portal.nome == "Portal 2" and portal.minutos == 0 and portal.conquistas == (3, 4)


def test_queda_com_appinfo_de_formato_novo(tmp_path):
    root = montar(tmp_path)
    (root / "appcache" / "appinfo.vdf").write_bytes(appinfo_v29({RDR: common("X", "game")}, magic=0x07564430))
    bib = biblioteca(root)
    assert {j.appid for j in bib.jogos() if j.appid} == {PORTAL, HADES}
    assert bib.aviso == AVISO_QUEDA


def test_recache_por_mtime_e_ttl(tmp_path):
    root = montar(tmp_path)
    relogio = Relogio()
    bib = biblioteca(root, relogio)
    assert any(j.appid == RDR for j in bib.jogos())
    path = root / "appcache" / "appinfo.vdf"
    antes = path.stat().st_mtime
    novo = appinfo_v29({RDR: common("Red Dead Redemption 2 Edição Nova", "game")})
    path.write_bytes(novo)
    os.utime(path, (antes, antes))  # mesmo mtime: nada é relido
    assert any(j.nome == "Red Dead Redemption 2" for j in bib.jogos())
    os.utime(path, (antes + 10, antes + 10))
    assert any(j.nome == "Red Dead Redemption 2 Edição Nova" for j in bib.jogos())
    # appmanifest novo só aparece depois do TTL (o appinfo não mudou)
    (root / "steamapps" / f"appmanifest_{RDR}.acf").write_text(
        f'"AppState" {{ "appid" "{RDR}" "name" "Red Dead Redemption 2" "installdir" "RDR2" }}')
    assert not next(j for j in bib.jogos() if j.appid == RDR).instalado
    relogio.t += TTL_STEAM + 1
    assert next(j for j in bib.jogos() if j.appid == RDR).instalado


def test_sem_conta_e_sessoes_quebradas(tmp_path):
    root = montar(tmp_path)
    for p in sorted((root / "userdata").rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()

    def quebra():
        raise RuntimeError("banco fora")

    bib = BibliotecaLocal(root, SteamLocal(root), [], {"java": "Minecraft"}, quebra, agora=Relogio())
    jogos = {j.chave: j for j in bib.jogos()}
    assert not any(j.favorito_steam or j.oculto_steam for j in jogos.values())
    assert jogos[chave_local("Minecraft")].minutos is None
    assert jogos[chave_steam(RDR)].minutos is None

"""Emulador Nintendo aberto (e se o jogo é Pokémon), lido do ``/proc``: o gatilho do Pikachu no palco.

Aprovado pelo Pedro em 2026-11-26: o Pikachu aparece com **qualquer** emulador Nintendo aberto; Pokémon é
reconhecido pelo nome da ROM na linha de comando (os atalhos ``~/.local/bin/pokemon-*`` passam o caminho)
e só muda o que a Condessa diz quando ele chega.

Reconhecimento (função pura sobre as linhas de comando, testável sem processo):

- o executável (``basename`` do ``argv[0]``, sem extensão, minúsculo) está em ``EXECUTAVEIS``;
- ou o RetroArch com um núcleo Nintendo (``-L …/<núcleo>_libretro.so``);
- dentro do flatpak o ``argv[0]`` é ``/app/bin/<Nome>``, o mesmo caso.

Pokémon: ``pokemon``/``pokémon`` em algum argumento (sem acento e sem caixa). Emulador aberto pela interface
(sem ROM na linha de comando) conta como Nintendo sem Pokémon.
"""
from __future__ import annotations

import os
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field

from .pokemon_save import jogo_da_linha

EXECUTAVEIS = frozenset({
    # Switch
    "ryujinx", "ryujinx-wrapper", "yuzu", "suyu", "sudachi", "citron", "eden", "torzu",
    # Wii / GameCube / Wii U
    "dolphin-emu", "dolphin-emu-nogui", "cemu",
    # 3DS / DS
    "citra", "citra-qt", "lime3ds", "lime3ds-gui", "azahar", "mandarine", "melonds", "desmume", "desmume-cli",
    # GBA / GB / N64 / SNES / NES
    "mgba", "mgba-qt", "visualboyadvance-m", "vbam", "sameboy", "mupen64plus", "simple64", "rmg", "snes9x",
    "snes9x-gtk", "bsnes", "fceux", "mesen", "nestopia",
})

# núcleos do RetroArch de consoles Nintendo (prefixo do arquivo ``<núcleo>_libretro.so``)
NUCLEOS = frozenset({
    "mgba", "vba_next", "vbam", "gpsp", "gambatte", "sameboy", "gearboy", "tgbdual", "melonds", "melondsds",
    "desmume", "desmume2015", "citra", "dolphin", "mupen64plus_next", "parallel_n64", "snes9x", "snes9x2010",
    "bsnes", "bsnes_hd_beta", "mesen", "mesen-s", "nestopia", "fceumm", "quicknes", "bsnes_mercury_accuracy",
})

_NUCLEO = re.compile(r"([a-z0-9_\-]+)_libretro\.(so|dll|dylib)$")


@dataclass(frozen=True)
class Emulacao:
    emulador: str  # nome do executável reconhecido (ex.: "ryujinx", "retroarch:mgba")
    pokemon: bool
    letsgo: bool = False  # Pokémon Let's Go Pikachu (a ROM tem "pokemon" e "pikachu"): o parceiro é ele
    #: qual Pokémon (chave de ``pokemon_save.JOGOS``), para achar o save; None = outro ou não sei
    jogo: str | None = field(default=None, compare=False)
    #: a pasta de dados de um Ryujinx portátil (``--root-data-dir`` ou ``-r`` na linha de comando);
    #: None = a comum
    dados: str | None = field(default=None, compare=False)


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _exe(arg0: str) -> str:
    base = os.path.basename(arg0).lower()
    return re.sub(r"\.(exe|appimage|x86_64|bin)$", "", base)


def _pasta_de_dados(args: list[str]) -> str | None:
    """O ``--root-data-dir`` do Ryujinx (``-r``, ou ``--root-data-dir=…``); None = sem ele."""
    for i, a in enumerate(args):
        if a in ("--root-data-dir", "-r") and i + 1 < len(args) and args[i + 1]:
            return args[i + 1]
        if a.startswith("--root-data-dir=") and len(a) > len("--root-data-dir="):
            return a.split("=", 1)[1]
    return None


def reconhecer(args: list[str]) -> Emulacao | None:
    """Uma linha de comando (já separada) → emulação reconhecida ou None."""
    if not args or not args[0]:
        return None
    exe = _exe(args[0])
    nome: str | None = None
    if exe in EXECUTAVEIS:
        nome = exe
    elif exe == "retroarch":
        for a in args[1:]:
            m = _NUCLEO.search(os.path.basename(a).lower())
            if m and m.group(1) in NUCLEOS:
                nome = f"retroarch:{m.group(1)}"
                break
    if nome is None:
        return None
    roms = [_sem_acento(a) for a in args[1:]]
    pokemon = any("pokemon" in a for a in roms)
    letsgo = any("pokemon" in a and "pikachu" in a for a in roms)
    dados = _pasta_de_dados(args[1:]) if nome.startswith("ryujinx") else None
    return Emulacao(nome, pokemon, letsgo, jogo_da_linha(args[1:]) if pokemon else None, dados)


def escolher(cmdlines: Iterable[list[str]]) -> Emulacao | None:
    """Das linhas de comando de todos os processos: a emulação (uma com Pokémon ganha das outras)."""
    achada: Emulacao | None = None
    for args in cmdlines:
        e = reconhecer(args)
        if e is None:
            continue
        if e.pokemon:
            return e
        achada = achada or e
    return achada


def _cmdlines_proc() -> Iterable[list[str]]:
    for e in os.scandir("/proc"):
        if not e.name.isdigit():
            continue
        try:
            with open(f"/proc/{e.name}/cmdline", "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if raw:
            yield [a.decode(errors="ignore") for a in raw.rstrip(b"\0").split(b"\0")]


def emulacao_atual() -> Emulacao | None:
    """O emulador Nintendo aberto agora (lendo o ``/proc``), ou None. ``MAGI_NO_EMULADOR=1``: sempre None
    (testes)."""
    if os.environ.get("MAGI_NO_EMULADOR") == "1":
        return None
    return escolher(_cmdlines_proc())


__all__ = ["EXECUTAVEIS", "NUCLEOS", "Emulacao", "emulacao_atual", "escolher", "reconhecer"]

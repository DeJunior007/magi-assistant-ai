"""Peças comuns dos scripts Blender da Condessa pet (spec ``specs/condessa-pet/spec.md`` §9).

Só roda dentro do Blender 5.2.3 extraído em ``~/.local/opt/blender-5.2.3/`` (modo portátil: a pasta
``portable/`` ao lado do executável é o diretório de usuário, nunca o ``~/.config/blender``):

    ~/.local/opt/blender-5.2.3/blender -b --factory-startup \\
        --python tools/condessa_pet/blender/<etapa>.py -- --saida <dir> [--v N]

Tudo o que os scripts gravam fica dentro de ``--saida`` (cache do add-on, ``.blend``, renders).
"""

from __future__ import annotations

import argparse
import hashlib
import random
import sys
import urllib.request
from pathlib import Path

import bpy

BLENDER_VERSAO = (5, 2, 3)

# Add-on "VRM format" (saturday06/VRM-Addon-for-Blender, MIT), versão fixada.
ADDON_VERSAO = "4.10.2"
ADDON_URL = (
    "https://github.com/saturday06/VRM-Addon-for-Blender/releases/download/"
    "v4.10.2/VRM_Addon_for_Blender-Extension-4_10_2.zip"
)
ADDON_SHA256 = "228e622d158fbbf070b1b49547708f360a223873f00fa81a42170794492e6db9"
ADDON_MODULO = "bl_ext.user_default.vrm"

SEMENTE = 20261029

# Arquivo-base do Pedro (comprado, uso pessoal): fica em <saida>, nunca no repo.
BASE_RELATIVA = Path("ref-cute-anime-girl/Cute Anime Girl/Cute Anime Girl.blend")


def checar_blender() -> None:
    """Recusa qualquer Blender que não seja o 5.2.3 (o do sistema está quebrado e é outra versão)."""
    if tuple(bpy.app.version) != BLENDER_VERSAO:
        raise SystemExit(f"precisa do Blender {BLENDER_VERSAO}, este é {tuple(bpy.app.version)}")


def argumentos(prog: str, extra=None) -> argparse.Namespace:
    """Argumentos depois do ``--``: ``--saida <dir>`` (obrigatório) e ``--v N`` (versão dos renders)."""
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog=prog)
    p.add_argument("--saida", type=Path, required=True, help="diretório de trabalho (fora do repo)")
    p.add_argument("--v", type=int, default=1, help="versão da folha de renders")
    if extra:
        extra(p)
    args = p.parse_args(argv)
    args.saida = args.saida.expanduser().resolve()
    args.saida.mkdir(parents=True, exist_ok=True)
    return args


def preparar(saida: Path) -> None:
    """Checa a versão, fixa a semente e deixa o add-on VRM instalado e ligado."""
    checar_blender()
    random.seed(SEMENTE)
    garantir_addon(saida)


def _sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def garantir_addon(saida: Path) -> None:
    """Instala (se faltar) e liga o add-on VRM fixado, no diretório de usuário do Blender extraído."""
    usuario = Path(bpy.utils.resource_path("USER")).resolve()
    instalacao = Path(bpy.app.binary_path).resolve().parent
    if not usuario.is_relative_to(instalacao):
        raise SystemExit(
            f"diretório de usuário do Blender é {usuario}; crie {instalacao / 'portable'} "
            "para o Blender extraído usar a própria pasta"
        )
    try:
        bpy.ops.preferences.addon_enable(module=ADDON_MODULO)
        return
    except Exception:  # noqa: BLE001 - qualquer falha aqui significa "não instalado"
        pass
    zip_ = saida / "cache" / Path(ADDON_URL).name
    if not zip_.exists() or _sha256(zip_) != ADDON_SHA256:
        zip_.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(ADDON_URL, zip_)  # noqa: S310 - URL fixa do GitHub releases
    if _sha256(zip_) != ADDON_SHA256:
        raise SystemExit(f"sha256 do add-on não confere: {zip_}")
    bpy.ops.extensions.package_install_files(filepath=str(zip_), repo="user_default", enable_on_install=True)
    bpy.ops.preferences.addon_enable(module=ADDON_MODULO)


def dir_renders(saida: Path, etapa: str, v: int) -> Path:
    """``<saida>/renders/<etapa>-v<N>/``, criado se faltar."""
    d = saida / "renders" / f"{etapa}-v{v}"
    d.mkdir(parents=True, exist_ok=True)
    return d

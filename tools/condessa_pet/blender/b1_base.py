"""B1 — corpo base chibi da Condessa pet ("bonecão zero") e folha de renders.

    ~/.local/opt/blender-5.2.3/blender -b --factory-startup \\
        --python tools/condessa_pet/blender/b1_base.py -- \\
        --saida ~/.local/share/magi/condessa-pet/blender [--v N] [--base <arquivo.blend>]

Parte do modelo-base do Pedro (``<saida>/ref-cute-anime-girl/…/Cute Anime Girl.blend``, comprado,
uso pessoal, fora do repo): já é chibi (~3 cabeças), toon, malhas separadas e armature Rigify
(``metarig``). Este script:

1. abre o .blend base;
2. guarda a roupa e o cabelo originais na coleção ``referencia`` (fora do render e do export) e deixa
   o bonecão zero: corpo e rosto, com os nós renomeados como o contrato do modelo (spec §4: ``corpo.*``,
   ``rosto.*``);
3. mapeia os ossos do metarig para os ossos humanoides do VRM 1.0 no add-on (sem exportar);
4. salva ``<saida>/condessa_base.blend`` e a folha em ``<saida>/renders/b1-base-v<N>/``.

Reexecutável: sempre parte do .blend base e sobrescreve as saídas.
"""

from __future__ import annotations

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402
import render  # noqa: E402

# Malhas do base → nome no contrato (spec §4). O que não está aqui vai para a coleção "referencia".
NOMES_BONECO = {
    "Body": "corpo.base",
    "Eyes": "rosto.olhos",
    "Eyebrows": "rosto.sobrancelhas",
    "Eyelashes": "rosto.cilios",
    "Face Details": "rosto.detalhes",
}
NOMES_REFERENCIA = {
    "Hair": "ref.cabelo",
    "Sweatshirt": "ref.roupa.moletom",
    "Socks": "ref.roupa.meias",
    "Shoes": "ref.roupa.sapatos",
}

# Metarig (Rigify) → ossos humanoides do VRM 1.0 (nomes das propriedades do add-on).
# spine.005 fica entre o pescoço e a cabeça como osso intermediário (o VRM permite).
HUMANOIDE = {
    "hips": "spine",
    "spine": "spine.001",
    "chest": "spine.002",
    "upper_chest": "spine.003",
    "neck": "spine.004",
    "head": "Head",
}
for _lado, _s in (("left", "L"), ("right", "R")):
    HUMANOIDE |= {
        f"{_lado}_eye": f"Eye {_s}",
        f"{_lado}_upper_leg": f"thigh.{_s}",
        f"{_lado}_lower_leg": f"shin.{_s}",
        f"{_lado}_foot": f"foot.{_s}",
        f"{_lado}_toes": f"toe.{_s}",
        f"{_lado}_shoulder": f"shoulder.{_s}",
        f"{_lado}_upper_arm": f"upper_arm.{_s}",
        f"{_lado}_lower_arm": f"forearm.{_s}",
        f"{_lado}_hand": f"hand.{_s}",
        f"{_lado}_thumb_metacarpal": f"thumb.01.{_s}",
        f"{_lado}_thumb_proximal": f"thumb.02.{_s}",
        f"{_lado}_thumb_distal": f"thumb.03.{_s}",
    }
    for _vrm, _rig in (("index", "index"), ("middle", "middle"), ("ring", "ring"), ("little", "pinky")):
        HUMANOIDE |= {
            f"{_lado}_{_vrm}_proximal": f"f_{_rig}.01.{_s}",
            f"{_lado}_{_vrm}_intermediate": f"f_{_rig}.02.{_s}",
            f"{_lado}_{_vrm}_distal": f"f_{_rig}.03.{_s}",
        }


def separar_referencia() -> None:
    """Renomeia o bonecão e move roupa/cabelo para a coleção ``referencia`` (sem render)."""
    ref = bpy.data.collections.get("referencia") or bpy.data.collections.new("referencia")
    if ref.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(ref)
    for antigo, novo in NOMES_REFERENCIA.items():
        obj = bpy.data.objects.get(antigo)
        if obj is None:
            continue
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
        ref.objects.link(obj)
        obj.name = novo
        obj.hide_render = True
    ref.hide_render = True
    bpy.context.view_layer.layer_collection.children[ref.name].exclude = True
    for antigo, novo in NOMES_BONECO.items():
        bpy.data.objects[antigo].name = novo
    for luz in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(luz)


def mapear_humanoide(arm: bpy.types.Object) -> list[str]:
    """Marca a armature como VRM 1.0 e liga cada osso humanoide. Devolve os que faltaram."""
    ext = arm.data.vrm_addon_extension
    ext.spec_version = "1.0"
    hb = ext.vrm1.humanoid.human_bones
    faltas = []
    for vrm, osso in HUMANOIDE.items():
        if osso in arm.data.bones:
            getattr(hb, vrm).node.bone_name = osso
        else:
            faltas.append(f"{vrm}={osso}")
    return faltas


def leiame(dir_renders: Path, faltas: list[str], v: int) -> None:
    (dir_renders / "LEIAME.txt").write_text(
        f"B1 base chibi — folha v{v}\n\n"
        "O que é: o bonecão zero (corpo + rosto do modelo-base do Pedro), sem cabelo nem roupa;\n"
        "a roupa e o cabelo originais ficam na coleção 'referencia' do condessa_base.blend.\n"
        "Esqueleto: metarig mapeado para os ossos humanoides do VRM 1.0 (sem export ainda).\n"
        f"Ossos humanoides sem par: {', '.join(faltas) or 'nenhum'}.\n\n"
        "O que conferir: folha.png — frente, 3/4, lado, costas (linha de cima e começo da de baixo) e\n"
        "a silhueta (rosa, 50%) sobre a frente e o lado da ficha 04, com chão e topo do crânio alinhados.\n"
        "O cabelo da ficha passa do crânio de propósito (volume do cabelo, etapa B2).\n",
        encoding="utf-8",
    )


def main() -> None:
    args = comum.argumentos("b1_base.py", lambda p: p.add_argument("--base", type=Path, default=None))
    comum.preparar(args.saida)
    base = (args.base or args.saida / comum.BASE_RELATIVA).expanduser()
    bpy.ops.wm.open_mainfile(filepath=str(base))
    comum.garantir_addon(args.saida)  # abrir um .blend não desliga, mas garante o registro
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arm.name = "Condessa"
    separar_referencia()
    faltas = mapear_humanoide(arm)
    print("b1: ossos humanoides sem par:", faltas or "nenhum")
    bpy.ops.wm.save_as_mainfile(filepath=str(args.saida / "condessa_base.blend"))
    d = comum.dir_renders(args.saida, "b1-base", args.v)
    print("b1: folha", render.folha(d, arm, "b1-base"))
    leiame(d, faltas, args.v)


if __name__ == "__main__":
    main()

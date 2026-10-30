"""Transfere animações da Universal Animation Library (Quaternius, CC0) para o esqueleto de jogo
da Condessa pet.

Os dois esqueletos têm os mesmos 65 nomes de osso (padrão Rigodotify/Unreal), mas as orientações
de repouso diferem um pouco, sobretudo nos dedos. Por isso a transferência é feita no espaço do
mundo: cada osso recebe o quanto girou em relação ao próprio repouso no esqueleto de origem
(delta = rot_pose_origem · rot_repouso_origem⁻¹), aplicado sobre o repouso do destino. O
deslocamento da pelve é escalado pela razão das alturas da pelve.

Uso (no Blender da cena, por exemplo pelo MCP do Blender):
    from retarget_ual import transferir
    transferir("Dance_Loop", bpy.data.objects["Armature.001"], bpy.data.objects["esqueleto.jogo"])
"""

from __future__ import annotations

import bpy
from mathutils import Matrix


def _ordem(arm) -> list[str]:
    """Nomes dos ossos do pai para os filhos, para posar em ordem."""
    saida: list[str] = []

    def andar(b):
        saida.append(b.name)
        for c in b.children:
            andar(c)

    for b in arm.data.bones:
        if b.parent is None:
            andar(b)
    return saida


def transferir(nome_acao: str, origem, destino, passo: int = 1, prefixo: str = "UAL_"):
    """Assa a ação ``nome_acao`` da origem como ``<prefixo><nome>`` no destino; devolve (ação, faixa)."""
    cena = bpy.context.scene
    acao = bpy.data.actions[nome_acao]
    origem.animation_data_create()
    origem.animation_data.action = acao
    f0, f1 = (int(x) for x in acao.frame_range)

    nova = bpy.data.actions.new(prefixo + nome_acao)
    destino.animation_data_create()
    destino.animation_data.action = nova

    ws, wd = origem.matrix_world, destino.matrix_world
    repouso_o = {b.name: (ws @ b.matrix_local).to_quaternion() for b in origem.data.bones}
    repouso_d = {b.name: (wd @ b.matrix_local).to_quaternion() for b in destino.data.bones}
    pelve_o = ws @ origem.data.bones["pelvis"].head_local
    pelve_d = wd @ destino.data.bones["pelvis"].head_local
    escala = pelve_d.z / pelve_o.z if pelve_o.z else 1.0

    for f in range(f0, f1 + 1, passo):
        cena.frame_set(f)
        for n in _ordem(destino):
            if n not in origem.pose.bones:
                continue
            po, pd = origem.pose.bones[n], destino.pose.bones[n]
            delta = (ws @ po.matrix).to_quaternion() @ repouso_o[n].inverted()
            rot = delta @ repouso_d[n]
            pos = (wd @ pd.matrix).translation
            if n == "pelvis":
                pos = pelve_d + ((ws @ po.matrix).translation - pelve_o) * escala
            pd.matrix = wd.inverted() @ (Matrix.Translation(pos) @ rot.to_matrix().to_4x4())
            bpy.context.view_layer.update()
            pd.keyframe_insert("rotation_quaternion", frame=f)
            if n == "pelvis":
                pd.keyframe_insert("location", frame=f)
    nova.use_fake_user = True
    return nova, (f0, f1)

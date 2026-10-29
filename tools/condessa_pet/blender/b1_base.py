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
import numpy as np
from mathutils import Matrix, Vector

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


# Ajuste de proporção (v4), medido na ficha 04 (opção 2, frente): crânio→queixo 117 px, queixo→virilha
# 146 px, virilha→chão 129 px. O base tinha cabeça 85 px, tronco 160 px e pernas 147 px na mesma escala
# (~4,6 cabeças). Fatores (comprimento ao longo do osso, espessura nos outros dois eixos) por osso do
# metarig; ossos fora daqui herdam do pai (olhos e cabelo seguem a cabeça, dedos seguem a mão).
FORMA: dict[str, tuple[float, float]] = {
    "spine": (0.94, 1.0),
    "spine.001": (0.94, 0.95),
    "spine.002": (0.94, 0.95),
    "spine.003": (0.94, 0.85),
    "spine.004": (0.6, 1.0),
    "spine.005": (0.6, 1.0),
    "Head": (1.03, 1.03),
}
for _s in ("L", "R"):
    FORMA |= {
        f"shoulder.{_s}": (0.6, 0.9),
        f"upper_arm.{_s}": (0.9, 0.9),
        f"forearm.{_s}": (0.9, 0.9),
        f"thigh.{_s}": (0.86, 0.55),
        f"shin.{_s}": (0.86, 0.6),
        f"foot.{_s}": (0.8, 0.8),
    }
# Deslocamento (m, espaço da armature) da cabeça do osso; os filhos acompanham. As coxas chegam um
# pouco para dentro: com as pernas afinadas, o vão da ficha (13 px) aparece sem abrir mais.
DESLOC: dict[str, tuple[float, float, float]] = {"thigh.L": (-0.008, 0.0, 0.0), "thigh.R": (0.008, 0.0, 0.0)}
# Rosto: acima da linha dos olhos estica (testa maior, sob a franja), abaixo encolhe (queixo curto).
TESTA, QUEIXO = 1.15, 0.88


def _matrizes_forma(arm: bpy.types.Object) -> tuple[dict, dict, dict]:
    """Matriz nova de descanso N_b e de deformação D_b = N_b·S_b·R_b⁻¹ de cada osso.

    N_b mantém a rotação do descanso; a cabeça do osso cai onde o deslocamento dela no espaço do pai,
    escalado por S_pai = diag(esp, comp, esp), leva a partir de N_pai.
    """
    novas, deform, fator = {}, {}, {}

    def s(comp: float, esp: float) -> Matrix:
        return Matrix.Diagonal((esp, comp, esp, 1.0))

    def visitar(osso: bpy.types.Bone) -> None:
        r = osso.matrix_local.copy()
        n = r.copy()
        if osso.parent is None:
            f = FORMA.get(osso.name, (1.0, 1.0))
        else:
            pai = osso.parent
            f = FORMA.get(osso.name, fator[pai.name])
            offset = pai.matrix_local.inverted() @ osso.head_local
            n.translation = (novas[pai.name] @ s(*fator[pai.name]) @ offset.to_4d()).to_3d()
        n.translation += Vector(DESLOC.get(osso.name, (0.0, 0.0, 0.0)))
        novas[osso.name], fator[osso.name] = n, f
        deform[osso.name] = n @ s(*f) @ r.inverted()
        for filho in osso.children:
            visitar(filho)

    for raiz in [b for b in arm.data.bones if b.parent is None]:
        visitar(raiz)
    return novas, deform, fator


def _pesos(obj: bpy.types.Object, nomes: set[str]) -> np.ndarray:
    """Soma, por vértice, dos pesos dos grupos em ``nomes``."""
    idx = {g.index for g in obj.vertex_groups if g.name in nomes}
    w = np.zeros(len(obj.data.vertices))
    for v in obj.data.vertices:
        w[v.index] = sum(g.weight for g in v.groups if g.group in idx)
    return w


def _transformar_malha(obj: bpy.types.Object, funcao) -> None:
    """Aplica ``funcao(co_armature (n,3)) -> (n,3)`` na base e em todos os shape keys."""
    n = len(obj.data.vertices)
    mw = np.array(obj.matrix_world)
    mi = np.linalg.inv(mw)

    def passo(co: np.ndarray) -> np.ndarray:
        a = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
        b = funcao(a)
        return (b @ mi[:3, :3].T + mi[:3, 3]).ravel()

    blocos = list(obj.data.shape_keys.key_blocks) if obj.data.shape_keys else []
    for kb in blocos:
        co = np.empty(n * 3)
        kb.data.foreach_get("co", co)
        kb.data.foreach_set("co", passo(co))
    co = np.empty(n * 3)
    obj.data.vertices.foreach_get("co", co)
    obj.data.vertices.foreach_set("co", passo(co))
    obj.data.update()


def ajustar_forma(arm: bpy.types.Object) -> None:
    """Aplica ``FORMA`` (skinning linear com os pesos do próprio modelo) e o ajuste do rosto, e grava
    o esqueleto novo como descanso. Vale para todas as malhas presas à armature, inclusive a referência."""
    novas, deform, fator = _matrizes_forma(arm)
    mats = {k: np.array(m)[:3, :4] for k, m in deform.items()}
    malhas = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm]
    cabeca = arm.data.bones["Head"]
    familia = {cabeca.name, *(b.name for b in cabeca.children_recursive)}
    olho = arm.data.bones.get("Eye L")
    z_olho = (novas[olho.name].translation if olho else novas["Head"].translation).z

    def rosto(co: np.ndarray, w: np.ndarray) -> np.ndarray:
        dz = co[:, 2] - z_olho
        novo = co.copy()
        novo[:, 2] = z_olho + np.where(dz > 0, dz * TESTA, dz * QUEIXO)
        return co + w[:, None] * (novo - co)

    for obj in malhas:
        nomes = {i: g.name for i, g in enumerate(obj.vertex_groups)}
        n = len(obj.data.vertices)
        blend = np.zeros((n, 3, 4))
        soma = np.zeros(n)
        for v in obj.data.vertices:
            for g in v.groups:
                m = mats.get(nomes.get(g.group))
                if m is not None and g.weight > 0:
                    blend[v.index] += g.weight * m
                    soma[v.index] += g.weight
        vazio = soma <= 1e-8
        soma[vazio] = 1.0
        blend /= soma[:, None, None]
        blend[vazio] = np.eye(4)[:3, :4]
        w_cab = np.clip(_pesos(obj, familia) / soma, 0.0, 1.0)

        def funcao(co, blend=blend, w_cab=w_cab):
            h = np.concatenate([co, np.ones((len(co), 1))], axis=1)
            return rosto(np.einsum("nij,nj->ni", blend, h), w_cab)

        _transformar_malha(obj, funcao)

    comprimentos = {b.name: b.length for b in arm.data.bones}
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = arm.data.edit_bones
    conectados = {eb.name: eb.use_connect for eb in ebs}
    for eb in ebs:
        eb.use_connect = False
    for nome, n in novas.items():
        eb = ebs[nome]
        eb.matrix = n
        eb.length = comprimentos[nome] * fator[nome][0]
        if nome in familia:
            um = np.ones(1)
            eb.head = rosto(np.array([eb.head]), um)[0]
            eb.tail = rosto(np.array([eb.tail]), um)[0]
    for eb in ebs:
        eb.use_connect = conectados[eb.name]
    bpy.ops.object.mode_set(mode="OBJECT")

    # Pés no chão de novo.
    visiveis = [o for o in malhas if not o.hide_render]
    z_min = min((o.matrix_world @ v.co).z for o in visiveis for v in o.data.vertices)
    t = Matrix.Translation((0.0, 0.0, -z_min))
    for obj in malhas:
        obj.data.transform(obj.matrix_world.inverted() @ t @ obj.matrix_world, shape_keys=True)
    arm.data.transform(t)


def leiame(dir_renders: Path, faltas: list[str], v: int, medidas: list) -> None:
    tabela = "\n".join(f"  {n:<26} {r:6.0f} {f:6.0f} {e:+6.0f}%" for n, r, f, e in medidas)
    (dir_renders / "LEIAME.txt").write_text(
        f"B1 base chibi — folha v{v}\n\n"
        "O que é: o bonecão zero (corpo + rosto do modelo-base do Pedro), sem cabelo nem roupa;\n"
        "a roupa e o cabelo originais ficam na coleção 'referencia' do condessa_base.blend.\n"
        "Esqueleto: metarig mapeado para os ossos humanoides do VRM 1.0 (sem export ainda).\n"
        f"Ossos humanoides sem par: {', '.join(faltas) or 'nenhum'}.\n\n"
        "Proporção: ossos e malha ajustados por b1_base.FORMA (medidas da ficha 04 nos comentários).\n\n"
        "Folha 3×3: linhas 1 e 2 = render | ficha 04 na mesma escala | contorno do render (3 px) sobre\n"
        "a ficha (frente e lado; chão e topo do crânio alinhados, braços em A ~45° só na pose).\n"
        "Linha 3 = 3/4 | costas | rosto do render ao lado do rosto da ficha 01.\n\n"
        "Larguras de frente (px da ficha 04; alvo = pele/meias visíveis ou corpo estimado sob a roupa):\n"
        f"  {'medida':<26} {'render':>6} {'ficha':>6} {'erro':>7}\n{tabela}\n"
        "Alvos medidos à mão: cabeça 98 (crânio sem o volume do cabelo, estimado), ombro 70 e cintura 55\n"
        "(estimados sob capa/vestido), coxas 66 e joelhos 58 (meias, de fora a fora, com o vão).\n",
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
    ajustar_forma(arm)
    faltas = mapear_humanoide(arm)
    print("b1: ossos humanoides sem par:", faltas or "nenhum")
    bpy.ops.wm.save_as_mainfile(filepath=str(args.saida / "condessa_base.blend"))
    d = comum.dir_renders(args.saida, "b1-base", args.v)
    caminho, medidas = render.folha(d, arm, "b1-base")
    print("b1: folha", caminho)
    leiame(d, faltas, args.v, medidas)


if __name__ == "__main__":
    main()

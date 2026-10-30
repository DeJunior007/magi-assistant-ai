"""Etapa 1 do roteiro: prepara uma peça do Tripo (roupa, kigurumi ou cabelo) para ser vestida.

``preparar(obj)`` aplica as transformações, reduz a malha (Decimate) para ~``alvo_verts``, junta
duplicados, dissolve geometria degenerada, recalcula as normais e fecha buracos pequenos.
``remover_mascara_rosto(cabelo, corpo)`` apaga as faces do cabelo que tampam o rosto (a "máscara"
que o Tripo gera): as voltadas para -Y dentro do retângulo do rosto medido na cabeça do corpo.

Uso (Blender 5.2.3, numa CÓPIA do .blend):
    import sys; sys.path.insert(0, "<repo>/tools/condessa_pet/blender")
    from preparar_peca import preparar, remover_mascara_rosto
    preparar(bpy.data.objects["tripo_roupa_padrao"])
"""

from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def aplicar_modificadores(obj) -> None:
    """Troca a malha do objeto pela malha avaliada (todos os modificadores aplicados), sem operadores."""
    dg = bpy.context.evaluated_depsgraph_get()
    nova = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    antiga = obj.data
    obj.modifiers.clear()
    obj.data = nova
    nova.name = antiga.name
    if antiga.users == 0:
        bpy.data.meshes.remove(antiga)


def aplicar_transformacoes(obj) -> None:
    """Assa a matriz do mundo na malha e solta o objeto do pai (fica com matriz identidade)."""
    mw = obj.matrix_world.copy()
    obj.parent = None
    obj.data.transform(mw)
    obj.matrix_world = Matrix.Identity(4)
    obj.data.update()


def bordas_abertas(obj) -> int:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    n = sum(1 for e in bm.edges if e.is_boundary)
    bm.free()
    return n


def preparar(obj, alvo_verts: int = 35000, dist_duplicados: float = 0.0008, lados_buraco: int = 12) -> dict:
    """Prepara a peça no lugar; devolve um resumo (vértices antes/depois, bordas abertas)."""
    resumo = {"verts_antes": len(obj.data.vertices)}
    aplicar_transformacoes(obj)
    if len(obj.data.vertices) > alvo_verts:
        mod = obj.modifiers.new("decimar", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = alvo_verts / len(obj.data.vertices)
        aplicar_modificadores(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist_duplicados)
    bmesh.ops.dissolve_degenerate(bm, dist=dist_duplicados * 0.5, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    abertas = [e for e in bm.edges if e.is_boundary]
    resumo["bordas_abertas_antes_de_fechar"] = len(abertas)
    bmesh.ops.holes_fill(bm, edges=abertas, sides=lados_buraco)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    resumo["verts_depois"] = len(obj.data.vertices)
    resumo["bordas_abertas"] = bordas_abertas(obj)
    return resumo


def alisar(obj, repeticoes: int = 12, lambda_: float = 0.8, angulo_borda: float = 70.0,
           peso_borda: float = 0.15, normais_ponderadas: bool = False) -> int:
    """Tira o ruído "de pedra amassada" do Tripo sem refazer a malha (mantém UV e a separação das
    partes): Laplacian Smooth com volume preservado, mais fraco nos vértices de arestas vivas
    (bainhas, golas, punhos: ângulo diedral > ``angulo_borda``) e nas bordas abertas. Depois shade
    smooth e, se pedido, normais ponderadas (normais próprias assadas ficam erradas depois que a peça é
    deformada no vestir; ``vestir_peca.ligar`` põe um Weighted Normal vivo depois do Armature). Devolve quantos vértices ficaram protegidos."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    lim = math.radians(angulo_borda)
    borda = {v.index for e in bm.edges if e.is_boundary or (e.is_manifold and e.calc_face_angle(0) > lim)
             for v in e.verts}
    n = len(bm.verts)
    bm.free()
    grupo = obj.vertex_groups.get("_alisar") or obj.vertex_groups.new(name="_alisar")
    grupo.add(list(range(n)), 1.0, "REPLACE")
    if borda:
        grupo.add(sorted(borda), peso_borda, "REPLACE")
    mod = obj.modifiers.new("alisar", "LAPLACIANSMOOTH")
    mod.iterations = repeticoes
    mod.lambda_factor = lambda_
    mod.lambda_border = 0.0
    mod.use_volume_preserve = True
    mod.use_normalized = True
    mod.vertex_group = grupo.name
    aplicar_modificadores(obj)
    obj.vertex_groups.remove(obj.vertex_groups["_alisar"])
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    if normais_ponderadas:
        wn = obj.modifiers.new("normais", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
        aplicar_modificadores(obj)
    obj.data.update()
    return len(borda)


def _verts_do_grupo(corpo, nome: str, minimo: float = 0.5) -> list[Vector]:
    """Vértices do corpo (repouso, espaço do mundo) com peso >= ``minimo`` no grupo ``nome``."""
    g = corpo.vertex_groups[nome].index
    mw = corpo.matrix_world
    saida = []
    for v in corpo.data.vertices:
        for ge in v.groups:
            if ge.group == g and ge.weight >= minimo:
                saida.append(mw @ v.co)
                break
    return saida


def retangulo_rosto(corpo, osso_cabeca: str = "Head", frac_largura: float = 0.7,
                    frac_base: float = 0.05, frac_topo: float = 0.55) -> tuple[float, ...]:
    """(x_min, x_max, z_min, z_max, y_centro) do rosto, medido nos vértices da cabeça do corpo.

    A altura é contada da base da cabeça (queixo) até o topo do crânio; ``frac_topo`` fica na
    linha da franja/sobrancelha e ``frac_largura`` é a fração da largura da cabeça.
    """
    vs = _verts_do_grupo(corpo, osso_cabeca)
    xs, ys, zs = [v.x for v in vs], [v.y for v in vs], [v.z for v in vs]
    cx, larg = (min(xs) + max(xs)) / 2, max(xs) - min(xs)
    z0, alt = min(zs), max(zs) - min(zs)
    return (cx - larg * frac_largura / 2, cx + larg * frac_largura / 2,
            z0 + alt * frac_base, z0 + alt * frac_topo, (min(ys) + max(ys)) / 2)


def remover_mascara_rosto(obj_cabelo, corpo=None, normal_min: float = 0.5, **ret) -> int:
    """Apaga as faces do cabelo que tampam o rosto; devolve quantas saíram.

    Uma face sai se a normal aponta para -Y (``-n.y >= normal_min``), o centro está dentro do
    retângulo do rosto e à frente do centro da cabeça. O cabelo já deve estar alinhado à cabeça.
    """
    corpo = corpo or bpy.data.objects["corpo.tripo"]
    x0, x1, z0, z1, yc = retangulo_rosto(corpo, **ret)
    mw = obj_cabelo.matrix_world
    nmat = mw.to_3x3().inverted().transposed()
    bm = bmesh.new()
    bm.from_mesh(obj_cabelo.data)
    apagar = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        n = (nmat @ f.normal).normalized()
        if -n.y >= normal_min and x0 <= c.x <= x1 and z0 <= c.z <= z1 and c.y < yc:
            apagar.append(f)
    bmesh.ops.delete(bm, geom=apagar, context="FACES")
    bm.to_mesh(obj_cabelo.data)
    bm.free()
    obj_cabelo.data.update()
    return len(apagar)

"""Etapa 1 do roteiro: prepara uma peça do Tripo (roupa, kigurumi ou cabelo) para ser vestida.

``preparar(obj)`` aplica as transformações, reduz a malha (Decimate) para ~``alvo_verts``, junta
duplicados, dissolve geometria degenerada, recalcula as normais e fecha buracos pequenos.
``remover_mascara_rosto(cabelo, corpo)`` apaga as faces do cabelo que tampam o rosto (a "máscara"
que o Tripo gera): as voltadas para -Y dentro do retângulo do rosto medido na cabeça do corpo.
``separar_por_cor(vestido, esqueleto)`` parte uma peça já chapada (``toon.chapar_por_face``) em
tronco/saia/cinto/pingente/meia/botas, cada uma um objeto com os mesmos pesos e modificadores.

Uso (Blender 5.2.3, numa CÓPIA do .blend):
    import sys; sys.path.insert(0, "<repo>/tools/condessa_pet/blender")
    from preparar_peca import preparar, remover_mascara_rosto
    preparar(bpy.data.objects["tripo_roupa_padrao"])
"""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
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
    deformada no vestir; ``vestir_peca.ligar`` põe um Weighted Normal vivo depois do Armature).
    Devolve quantos vértices ficaram protegidos."""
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


# ---------------------------------------------------------------- separar uma peça chapada em partes
PERNAS = ("thigh_l", "calf_l", "foot_l", "thigh_r", "calf_r", "foot_r")
ESTENDER = {  # parte: {vizinha: anéis de faces copiados para baixo da vizinha (recuados)}
    "saia": {"tronco": 2, "cinto": 99, "pingente": 99},
    "tronco": {"cinto": 3},
    "meia": {"botas": 3, "saia": 2},
}


def _pares_de_faces(me) -> tuple[np.ndarray, np.ndarray]:
    """Pares (fa, fb) de faces que dividem uma aresta."""
    total = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_total", total)
    face = np.repeat(np.arange(len(me.polygons)), total)
    aresta = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("edge_index", aresta)
    ordem = np.argsort(aresta, kind="stable")
    a, f = aresta[ordem], face[ordem]
    par = np.nonzero(a[1:] == a[:-1])[0]
    return f[par], f[par + 1]


def _dist_ossos(p: np.ndarray, esq, ossos) -> np.ndarray:
    """Menor distância de cada ponto (espaço do mundo) aos segmentos dos ossos (repouso)."""
    mw = esq.matrix_world
    d = np.full(len(p), np.inf)
    for nome in ossos:
        b = esq.data.bones.get(nome)
        if b is None:
            continue
        h, t = np.array(mw @ b.head_local), np.array(mw @ b.tail_local)
        seg = t - h
        s = np.clip(((p - h) @ seg) / (seg @ seg), 0, 1)
        d = np.minimum(d, np.linalg.norm(p - (h + s[:, None] * seg), axis=1))
    return d


def rotular_partes(obj, esq, cor_cinto: str = "3B2A24", cor_pingente: str = "4A7BD0",
                   cor_meia: str = "1A1A1F", cor_botas: str = "1E2A4A", raio_perna: float = 0.11,
                   frac_botas: float = 0.45, meia_faixa_cinto: float = 0.04, raio_cordao: float = 0.02,
                   ilha_minima: int = 30) -> tuple[np.ndarray, list[str], tuple[float, float, float]]:
    """Parte de cada face (índice em ``nomes``) pela cor chapada (nome do material termina no hex),
    pelo plano do cinto (z = a + b·x + c·y ajustado nas faces do cinto) e, para a meia, pela
    distância aos ossos da perna (a meia é colada na perna; o forro escuro da saia não)."""
    from toon import _sem_ilhas

    nomes = ["tronco", "saia", "cinto", "pingente", "meia", "botas"]
    me = obj.data
    cores = [m.name.rsplit(".", 1)[-1].upper() if m else "" for m in me.materials]
    mi = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    cor = np.array(cores, dtype=object)[np.clip(mi, 0, len(cores) - 1)]
    c = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("center", c)
    mw = np.array(obj.matrix_world)
    c = c.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    ping = cor == cor_pingente.upper()
    cinto = cor == cor_cinto.upper()
    A = np.c_[np.ones(cinto.sum()), c[cinto, 0], c[cinto, 1]]
    plano = np.linalg.lstsq(A, c[cinto, 2], rcond=None)[0]
    zc = plano[0] + plano[1] * c[:, 0] + plano[2] * c[:, 1]
    if ping.any():  # o cordão (marrom/azul-escuro) logo acima do pingente e abaixo do cinto vai junto
        centro = c[ping].mean(0)
        perto = np.hypot(c[:, 0] - centro[0], c[:, 1] - centro[1]) < raio_cordao
        perto &= (c[:, 2] > c[ping, 2].min() - 0.01) & (c[:, 2] < zc - meia_faixa_cinto / 2)
        ping |= perto & np.isin(cor, [cor_cinto.upper(), cor_botas.upper()])
    cinto &= ~ping
    acima = c[:, 2] >= zc
    rot = np.where(acima, 0, 1)
    rot[cinto & (np.abs(c[:, 2] - zc) < meia_faixa_cinto)] = 2
    if ping.any():  # o cordão sobe até o cinto, mesmo acima do plano
        ping &= c[:, 2] < zc + 0.01
    rot[ping] = 3
    perna = _dist_ossos(c, esq, PERNAS) < raio_perna
    rot[(cor == cor_meia.upper()) & perna & ~acima] = 4
    rot[(cor == cor_botas.upper()) & (c[:, 2] < frac_botas * float(np.median(zc)))] = 5
    fa, fb = _pares_de_faces(me)
    rot = _sem_ilhas(rot, len(nomes), fa, fb, ilha_minima)
    return rot, nomes, tuple(float(x) for x in plano)


def separar_por_cor(obj, esq, prefixo: str = "vestido", colecao: str | None = None,
                    estender: dict | None = None, recuo: float = 0.002, saliencia: dict | None = None,
                    nome_inteiro: str | None = None, rotulos: tuple | None = None,
                    **rotulo) -> dict[str, int]:
    """Separa uma peça chapada em objetos ``<prefixo>.<parte>`` (tronco, saia, cinto, pingente,
    meia, botas) numa collection ``colecao`` (padrão: nome da peça). Cada parte é uma cópia da peça
    (mesmos grupos de vértices, Armature, normais e contorno) só com as suas faces.

    Para os cortes não abrirem buraco, cada parte de ``estender`` ganha alguns anéis de faces da
    vizinha (99 = a vizinha toda; tapa o buraco que o pingente deixa na saia), recuados ``recuo``
    para dentro e pintados com a cor principal da parte. ``saliencia`` empurra partes para fora
    (o cinto fica por cima do vestido). A peça original fica oculta como ``nome_inteiro``.
    ``rotulos`` = (parte de cada face, nomes das partes) dados prontos para outras peças (ex.: blusa
    em corpo/forro); sem ele, as partes do vestido vêm de ``rotular_partes``.
    Devolve quantas faces cada parte ficou (com as estendidas)."""
    estender = ESTENDER if estender is None else estender
    saliencia = {"cinto": 0.0015, "pingente": 0.001} if saliencia is None else saliencia
    rot, nomes = rotulos if rotulos is not None else rotular_partes(obj, esq, **rotulo)[:2]
    me = obj.data
    fa, fb = _pares_de_faces(me)
    nv = len(me.vertices)
    total = np.empty(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_total", total)
    vert_loop = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", vert_loop)
    face_loop = np.repeat(np.arange(len(me.polygons)), total)
    normal = np.empty(nv * 3)
    me.vertices.foreach_get("normal", normal)
    normal = normal.reshape(-1, 3)
    co0 = np.empty(nv * 3)
    me.vertices.foreach_get("co", co0)
    co0 = co0.reshape(-1, 3)
    mi = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("material_index", mi)
    nome_col = colecao or obj.name
    col = bpy.data.collections.get(nome_col) or bpy.data.collections.new(nome_col)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    contagem = {}
    for i, parte in enumerate(nomes):
        sel = rot == i
        if not sel.any():
            continue
        proprio = np.zeros(nv, dtype=bool)
        proprio[vert_loop[sel[face_loop]]] = True
        ext = sel.copy()
        for viz, aneis in estender.get(parte, {}).items():
            alvo = rot == nomes.index(viz)
            for _ in range(aneis):
                novo = ext.copy()
                novo[fb[ext[fa] & alvo[fb]]] = True
                novo[fa[ext[fb] & alvo[fa]]] = True
                if np.array_equal(novo, ext):
                    break
                ext = novo
        extra = ext & ~sel
        dono = np.zeros(nv, dtype=bool)
        dono[vert_loop[ext[face_loop]]] = True
        co = co0.copy()
        recuar = dono & ~proprio
        co[recuar] -= normal[recuar] * recuo
        co[proprio] += normal[proprio] * saliencia.get(parte, 0.0)
        mat = mi.copy()
        mat[extra] = np.bincount(mi[sel]).argmax()
        nova = obj.copy()
        nova.data = me.copy()
        nova.name = nova.data.name = f"{prefixo}.{parte}"
        nova.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
        nova.data.polygons.foreach_set("material_index", mat.astype(np.int32))
        bm = bmesh.new()
        bm.from_mesh(nova.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[j] for j in np.nonzero(~ext)[0]], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(nova.data)
        bm.free()
        nova.data.update()
        for c in list(nova.users_collection):
            c.objects.unlink(nova)
        col.objects.link(nova)
        contagem[parte] = int(ext.sum())
    obj.name = nome_inteiro or f"_{prefixo}_inteiro"
    obj.hide_set(True)
    obj.hide_viewport = obj.hide_render = True
    return contagem

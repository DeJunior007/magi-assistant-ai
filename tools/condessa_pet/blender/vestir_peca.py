"""Etapas 2–4 do roteiro: veste uma peça preparada (``preparar_peca.preparar``) no corpo da Condessa.

``vestir(peca, corpo, esqueleto)`` faz, para roupas e kigurumi:
 1. posa o esqueleto em A (upperarm/lowerarm/hand no plano XZ, ``angulo_bracos_graus`` abaixo da
    horizontal) e copia o corpo avaliado nessa pose (``_corpo_A``);
 2. alinha a peça: sola no chão, centro em x/y no corpo e topo em ``altura_topo`` (se dada; senão
    mantém a altura da própria peça);
 3. ajusta por região: cada perna da peça (fatias em z onde a peça tem dois componentes) vai para
    o centro da perna do corpo; o tronco é alargado por fatia onde a pele atravessa;
 4. empurra para fora da pele (BVHTree.find_nearest + normal, algumas passadas, ``folga``);
 5. transfere os pesos do corpo-A (Data Transfer, POLYINTERP_NEAREST; até 4 ossos, normalizados);
 6. leva a peça para o repouso T: skinning inverso com repouso = A e pose = repouso T do esqueleto
    (o mesmo que um esqueleto temporário com repouso em A posado para as matrizes de repouso do
    esqueleto de jogo e com o Armature aplicado, sem depender de operadores de modo);
 7. liga ao esqueleto (Armature com preserve volume + parent).
``vestir_cabelo(cabelo, corpo, esqueleto)`` alinha pelo topo do crânio e centro da cabeça e põe
100% do peso no osso ``Head``.

A ação do esqueleto é guardada e devolvida no fim. Uso (Blender 5.2.3, numa CÓPIA do .blend):
    from preparar_peca import preparar
    from vestir_peca import vestir
    preparar(peca); vestir(peca, bpy.data.objects["corpo.tripo"], bpy.data.objects["esqueleto.jogo"])
Linha de comando (salva em outro arquivo, nunca por cima da entrada):
    blender -b --factory-startup copia.blend --python vestir_peca.py -- --peca tripo_roupa_padrao \
        --saida vestida.blend [--cabelo] [--toon] [--altura-topo 0.85] [--angulo 55]
"""

from __future__ import annotations

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preparar_peca import aplicar_modificadores  # noqa: E402

BRACOS = {"l": ("upperarm_l", "lowerarm_l", "hand_l"), "r": ("upperarm_r", "lowerarm_r", "hand_r")}
PERNA = ("thigh", "calf", "foot", "ball")
TRONCO = ("pelvis", "spine", "clavicle", "neck")


# ---------------------------------------------------------------- utilidades de malha / pesos
def _coords(obj) -> np.ndarray:
    co = np.empty(len(obj.data.vertices) * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    return co @ mw[:3, :3].T + mw[:3, 3]


def _gravar_coords(obj, co: np.ndarray) -> None:
    mwi = np.array(obj.matrix_world.inverted())
    local = co @ mwi[:3, :3].T + mwi[:3, 3]
    obj.data.vertices.foreach_set("co", local.astype(np.float32).ravel())
    obj.data.update()


def _pesos(obj) -> tuple[np.ndarray, list[str]]:
    """Matriz densa (n_verts, n_grupos) de pesos e os nomes dos grupos."""
    nomes = [g.name for g in obj.vertex_groups]
    w = np.zeros((len(obj.data.vertices), len(nomes)), dtype=np.float32)
    for v in obj.data.vertices:
        for ge in v.groups:
            if ge.group < len(nomes):
                w[v.index, ge.group] = ge.weight
    return w, nomes


def _mascara_dominante(w: np.ndarray, nomes: list[str], prefixos: tuple[str, ...]) -> np.ndarray:
    sel = np.array([n.startswith(prefixos) for n in nomes])
    return sel[np.argmax(w, axis=1)] & (w.max(axis=1) > 0)


def _vizinhos(obj) -> tuple[np.ndarray, np.ndarray]:
    e = np.empty(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    return e[:, 0], e[:, 1]


def _suavizar(val: np.ndarray, a: np.ndarray, b: np.ndarray, iteracoes: int = 2) -> np.ndarray:
    for _ in range(iteracoes):
        soma = val.copy()
        cont = np.ones(len(val))
        np.add.at(soma, a, val[b])
        np.add.at(soma, b, val[a])
        np.add.at(cont, a, 1)
        np.add.at(cont, b, 1)
        val = soma / cont[:, None]
    return val


# ---------------------------------------------------------------- esqueleto
def _guardar_pose(esq):
    acao = esq.animation_data.action if esq.animation_data else None
    if esq.animation_data:
        esq.animation_data.action = None
    for pb in esq.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return acao


def _restaurar_pose(esq, acao) -> None:
    for pb in esq.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    if acao is not None:
        esq.animation_data.action = acao
    bpy.context.view_layer.update()


def posar_A(esq, angulo_graus: float = 55.0) -> None:
    """Braços (upperarm/lowerarm/hand) retos no plano XZ, ``angulo_graus`` abaixo da horizontal."""
    a = math.radians(angulo_graus)
    for lado, ossos in BRACOS.items():
        sx = 1.0 if lado == "l" else -1.0
        d = Vector((sx * math.cos(a), 0.0, -math.sin(a)))
        for n in ossos:
            pb = esq.pose.bones[n]
            repouso = pb.bone.matrix_local.to_3x3()
            rot = repouso.col[1].normalized().rotation_difference(d).to_matrix() @ repouso
            m = rot.to_4x4()
            m.translation = pb.head.copy()
            pb.matrix = m
            bpy.context.view_layer.update()


def copiar_corpo_avaliado(corpo, nome: str = "_corpo_A"):
    """Objeto novo com a malha do corpo avaliada na pose atual (mundo) e os mesmos grupos de vértice.

    Modificadores Mask (pele escondida sob roupas já vestidas) e Solidify (contorno toon, casca
    invertida que confundiria o empurrão) ficam desligados na cópia."""
    mascaras = [m for m in corpo.modifiers if m.type in ("MASK", "SOLIDIFY") and m.show_viewport]
    for m in mascaras:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    malha = bpy.data.meshes.new_from_object(
        corpo.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg
    )
    for m in mascaras:
        m.show_viewport = True
    malha.transform(corpo.matrix_world)
    velho = bpy.data.objects.get(nome)
    if velho is not None:
        bpy.data.objects.remove(velho, do_unlink=True)
    obj = bpy.data.objects.new(nome, malha)
    bpy.context.scene.collection.objects.link(obj)
    for g in corpo.vertex_groups:
        obj.vertex_groups.new(name=g.name)
    obj.hide_render = True
    obj.hide_set(True)
    return obj


# ---------------------------------------------------------------- alinhamento e ajuste
def alinhar(peca, corpo_a, altura_topo: float | None = None) -> None:
    co, cb = _coords(peca), _coords(corpo_a)
    if altura_topo:
        alt = co[:, 2].max() - co[:, 2].min()
        co = (co - [0, 0, co[:, 2].min()]) * (altura_topo / alt)
    co[:, 2] -= co[:, 2].min()
    zt = co[:, 2].max()
    faixa_b = (cb[:, 2] > 0.25 * zt) & (cb[:, 2] < 0.75 * zt)
    faixa_p = (co[:, 2] > 0.25 * zt) & (co[:, 2] < 0.75 * zt)
    co[:, 0] += (cb[:, 0].min() + cb[:, 0].max()) / 2 - (co[:, 0].min() + co[:, 0].max()) / 2
    co[:, 1] += np.median(cb[faixa_b, 1]) - np.median(co[faixa_p, 1])
    _gravar_coords(peca, co)


def _interp_z(z: np.ndarray, zs: np.ndarray, val: np.ndarray) -> np.ndarray:
    return np.stack([np.interp(z, zs, val[:, k]) for k in range(val.shape[1])], axis=1)


def ajustar_pernas(peca, corpo_a, esq, fatias: int = 24) -> int:
    """Leva cada perna da peça ao centro (x, y) da perna do corpo, fatia a fatia em z."""
    co, cb = _coords(peca), _coords(corpo_a)
    w, nomes = _pesos(corpo_a)
    perna = _mascara_dominante(w, nomes, PERNA)
    z_topo = float(cb[perna, 2].max())
    x_lim = float(np.abs(cb[perna, 0]).max()) + 0.05
    zs = np.linspace(0.0, z_topo, fatias)
    passo = zs[1] - zs[0]
    desl = {s: np.zeros((fatias, 2)) for s in (1, -1)}
    usadas = 0
    for i, z in enumerate(zs):
        bp = perna & (np.abs(cb[:, 2] - z) < passo)
        pp = (np.abs(co[:, 2] - z) < passo) & (np.abs(co[:, 0]) < x_lim)
        if np.count_nonzero(pp & (np.abs(co[:, 0]) < 0.004)) > 2:
            continue  # a peça é uma só peça nesta fatia (saia, barra): não separa as pernas
        ok = True
        for s in (1, -1):
            b, p = bp & (cb[:, 0] * s > 0), pp & (co[:, 0] * s > 0)
            if b.sum() < 10 or p.sum() < 10:
                ok = False
                break
            desl[s][i] = cb[b, :2].mean(0) - co[p, :2].mean(0)
        if not ok:
            desl[1][i] = desl[-1][i] = 0
        else:
            usadas += 1
    for s in (1, -1):
        d = np.convolve(np.pad(desl[s][:, 0], 1, mode="edge"), [1 / 3] * 3, "valid")
        e = np.convolve(np.pad(desl[s][:, 1], 1, mode="edge"), [1 / 3] * 3, "valid")
        lado = (co[:, 0] * s > 0) & (np.abs(co[:, 0]) < x_lim) & (co[:, 2] <= z_topo)
        co[lado, :2] += _interp_z(co[lado, 2], zs, np.stack([d, e], 1))
    _gravar_coords(peca, co)
    return usadas


def alargar_tronco(peca, corpo_a, folga: float = 0.007, fatias: int = 20, limite: float = 1.3) -> float:
    """Escala a peça em x e y (frente/costas) por fatia onde o tronco do corpo passa da peça."""
    co, cb = _coords(peca), _coords(corpo_a)
    w, nomes = _pesos(corpo_a)
    tronco = _mascara_dominante(w, nomes, TRONCO)
    perna = _mascara_dominante(w, nomes, PERNA)
    z0, z1 = float(cb[perna, 2].max()) * 0.85, float(min(cb[tronco, 2].max(), co[:, 2].max()))
    zs = np.linspace(z0, z1, fatias)
    passo = zs[1] - zs[0]
    fat = np.ones((fatias, 3))  # x, y frente, y costas
    centro = np.zeros((fatias, 2))
    for i, z in enumerate(zs):
        b = tronco & (np.abs(cb[:, 2] - z) < passo)
        p = np.abs(co[:, 2] - z) < passo
        if b.sum() < 10 or p.sum() < 10:
            continue
        cx, cy = cb[b, 0].mean(), cb[b, 1].mean()
        centro[i] = cx, cy
        bx, px = np.abs(cb[b, 0] - cx).max(), np.abs(co[p, 0] - cx).max()
        bf, pf = cy - cb[b, 1].min(), cy - co[p, 1].min()
        bt, pt = cb[b, 1].max() - cy, co[p, 1].max() - cy
        fat[i] = [max(1.0, (bx + folga) / max(px, 1e-4)), max(1.0, (bf + folga) / max(pf, 1e-4)),
                  max(1.0, (bt + folga) / max(pt, 1e-4))]
    fat = np.clip(fat, 1.0, limite)
    sel = (co[:, 2] >= z0 - passo) & (co[:, 2] <= z1 + passo)
    f = _interp_z(co[sel, 2], zs, fat)
    c = _interp_z(co[sel, 2], zs, centro)
    x = c[:, 0] + (co[sel, 0] - c[:, 0]) * f[:, 0]
    dy = co[sel, 1] - c[:, 1]
    y = c[:, 1] + dy * np.where(dy < 0, f[:, 1], f[:, 2])
    co[sel, 0], co[sel, 1] = x, y
    _gravar_coords(peca, co)
    return float(fat.max())


def empurrar_para_fora(peca, corpo_a, folga: float = 0.007, passadas: int = 3,
                       alcance: float = 0.06, z_max: float | None = None) -> int:
    """Vértices da peça dentro da pele (ou a menos de ``folga``) saem pela normal do corpo."""
    cb = _coords(corpo_a)
    pol = [tuple(p.vertices) for p in corpo_a.data.polygons]
    arvore = BVHTree.FromPolygons([Vector(v) for v in cb], pol)
    a, b = _vizinhos(peca)
    movidos = 0
    for k in range(passadas):
        co = _coords(peca)
        d = np.zeros_like(co)
        for i, p in enumerate(co):
            if z_max is not None and p[2] > z_max:
                continue
            loc, n, _, dist = arvore.find_nearest(Vector(p), alcance)
            if loc is None:
                continue
            fora = (Vector(p) - loc).dot(n)
            if fora < folga:
                d[i] = np.array(n) * (folga - fora)
        mov = np.linalg.norm(d, axis=1) > 0
        movidos = max(movidos, int(mov.sum()))
        if k < passadas - 1:  # espalha um pouco o deslocamento para não criar pontas
            d = _suavizar(d, a, b, 1) + d * 0.5
        co += d
        _gravar_coords(peca, co)
    return movidos


# ---------------------------------------------------------------- pesos e repouso
def transferir_pesos(peca, corpo_a, max_ossos: int = 4, suavizar: int = 3) -> None:
    peca.vertex_groups.clear()
    for g in corpo_a.vertex_groups:
        peca.vertex_groups.new(name=g.name)
    mod = peca.modifiers.new("pesos", "DATA_TRANSFER")
    mod.object = corpo_a
    mod.use_object_transform = True
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    mod.layers_vgroup_select_src = "ALL"
    mod.layers_vgroup_select_dst = "NAME"
    aplicar_modificadores(peca)
    w, nomes = _pesos(peca)
    if suavizar:  # suavização leve: evita a saia/barra rasgar entre ossos vizinhos
        a, b = _vizinhos(peca)
        w = _suavizar(w.astype(np.float64), a, b, suavizar).astype(np.float32)
    corte = -np.sort(-w, axis=1)[:, max_ossos - 1:max_ossos]
    w = np.where(w >= corte, w, 0)
    w /= np.maximum(w.sum(1, keepdims=True), 1e-8)
    for gi, g in enumerate(peca.vertex_groups):
        idx = np.nonzero(w[:, gi] == 0)[0].tolist()
        if idx:
            g.remove(idx)
        for i in np.nonzero(w[:, gi])[0]:
            g.add([int(i)], float(w[i, gi]), "REPLACE")


def levar_para_repouso(peca, esq, matrizes_a: dict[str, Matrix]) -> None:
    """Skinning inverso: v_T = Σ w · Repouso_b · PoseA_b⁻¹ · v_A (espaço do esqueleto)."""
    w, nomes = _pesos(peca)
    co = _coords(peca)
    mwi = np.array(esq.matrix_world.inverted())
    mw = np.array(esq.matrix_world)
    loc = co @ mwi[:3, :3].T + mwi[:3, 3]
    h = np.c_[loc, np.ones(len(loc))]
    saida = np.zeros_like(h)
    soma = np.zeros(len(h))
    for gi, n in enumerate(nomes):
        b = esq.data.bones.get(n)
        if b is None or not b.use_deform or not w[:, gi].any():
            continue
        m = np.array(b.matrix_local @ matrizes_a[n].inverted())
        saida += w[:, gi, None] * (h @ m.T)
        soma += w[:, gi]
    sem = soma < 1e-6
    saida[sem] = h[sem]
    saida[~sem] /= soma[~sem, None]
    _gravar_coords(peca, saida[:, :3] @ mw[:3, :3].T + mw[:3, 3])


def ligar(peca, esq) -> None:
    mod = peca.modifiers.get("Armature") or peca.modifiers.new("Armature", "ARMATURE")
    mod.object = esq
    mod.use_deform_preserve_volume = True
    mod.use_vertex_groups = True
    if not peca.modifiers.get("normais"):  # normais ponderadas na malha já deformada (vem depois do Armature)
        peca.modifiers.new("normais", "WEIGHTED_NORMAL").keep_sharp = True
    while peca.modifiers[0] != mod:  # o Armature vem antes do contorno (Solidify)
        peca.modifiers.move(peca.modifiers.find(mod.name), 0)
    mw = peca.matrix_world.copy()
    peca.parent = esq
    peca.matrix_parent_inverse = esq.matrix_world.inverted()
    peca.matrix_world = mw


# ---------------------------------------------------------------- cadeias (saia, pingente, mangas)
# Ossos de deformação sem keyframes: as animações não os tocam e eles ficam no repouso. Até a física
# existir, ``seguir_coxas`` põe Copy Rotation leve das coxas no primeiro osso de cada cadeia da saia.
# Na exportação VRM essas constraints são removidas e as cadeias viram spring bones (VRMC_springBone).
DIRECOES = {  # sufixo: direção (x, y) no plano do chão; frente = -Y, esquerda do personagem = +X
    "f": (0.0, -1.0), "fl": (0.7071, -0.7071), "l": (1.0, 0.0), "tl": (0.7071, 0.7071),
    "t": (0.0, 1.0), "tr": (-0.7071, 0.7071), "r": (-1.0, 0.0), "fr": (-0.7071, -0.7071),
}
COXAS = {"l": (("thigh_l", 1.0),), "r": (("thigh_r", 1.0),), "": (("thigh_l", 0.5), ("thigh_r", 0.5))}


def _modo(esq, modo: str) -> None:
    """mode_set no esqueleto, com override de VIEW_3D quando houver janela (MCP/ interface)."""
    bpy.context.view_layer.objects.active = esq
    janela = bpy.context.window_manager.windows[0] if bpy.context.window_manager.windows else None
    area = next((a for a in janela.screen.areas if a.type == "VIEW_3D"), None) if janela else None
    if area is None:
        bpy.ops.object.mode_set(mode=modo)
        return
    regiao = next(r for r in area.regions if r.type == "WINDOW")
    with bpy.context.temp_override(window=janela, area=area, region=regiao, active_object=esq, object=esq):
        bpy.ops.object.mode_set(mode=modo)


def criar_cadeias(esq, cadeias: dict[str, list], pai: str = "pelvis") -> list[str]:
    """Cria em modo de edição, para cada ``{prefixo: [p0, p1, ..., pn]}`` (pontos no mundo), os
    ossos ``prefixo_01..n`` ligados em cadeia, o primeiro filho de ``pai``. Ossos que já existem são
    refeitos. Devolve os nomes criados."""
    mwi = esq.matrix_world.inverted()
    _modo(esq, "EDIT")
    eb = esq.data.edit_bones
    criados = []
    try:
        for prefixo, pts in cadeias.items():
            anterior = eb[pai]
            for k in range(len(pts) - 1):
                nome = f"{prefixo}_{k + 1:02d}"
                if nome in eb:
                    eb.remove(eb[nome])
                b = eb.new(nome)
                b.head = mwi @ Vector(pts[k])
                b.tail = mwi @ Vector(pts[k + 1])
                b.roll = 0.0
                b.parent = anterior
                b.use_connect = k > 0
                b.use_deform = True
                anterior = b
                criados.append(nome)
    finally:
        _modo(esq, "OBJECT")
    return criados


def _gravar_pesos(obj, w: np.ndarray, nomes: list[str]) -> None:
    for gi, nome in enumerate(nomes):
        g = obj.vertex_groups.get(nome) or obj.vertex_groups.new(name=nome)
        zero = np.nonzero(w[:, gi] == 0)[0].tolist()
        if zero:
            g.remove(zero)
        for i in np.nonzero(w[:, gi])[0]:
            g.add([int(i)], float(w[i, gi]), "REPLACE")


def _misturar_pesos(obj, esq, novo: np.ndarray, nomes_novos: list[str], m: np.ndarray,
                    max_ossos: int = 4) -> None:
    """w = (1 - m)·w_atual + m·novo nos grupos de ossos de deformação; até ``max_ossos``, normalizado."""
    w, nomes = _pesos(obj)
    for n in nomes_novos:
        if n not in nomes:
            nomes.append(n)
            w = np.c_[w, np.zeros(len(w), dtype=np.float32)]
    osso = np.array([(b := esq.data.bones.get(n)) is not None and b.use_deform for n in nomes])
    wb = w[:, osso] * (1 - m[:, None])
    idx = [nomes.index(n) for n in nomes_novos]
    pos = {j: i for i, j in enumerate(np.nonzero(osso)[0])}
    for k, j in enumerate(idx):
        wb[:, pos[j]] += m * novo[:, k]
    corte = -np.sort(-wb, axis=1)[:, max_ossos - 1:max_ossos]
    wb = np.where(wb >= corte, wb, 0)
    wb /= np.maximum(wb.sum(1, keepdims=True), 1e-8)
    w[:, osso] = wb
    _gravar_pesos(obj, w, nomes)


def _ponto_na_superficie(co, centro, d, z, faixa, perc: float = 70.0):
    perto = np.abs(co[:, 2] - z) < faixa
    r = (co[perto, :2] - centro) @ d if perto.any() else np.array([0.05])
    return [*(centro + d * np.percentile(r, perc)), z]


def cadeias_saia(saia, esq, ossos: int = 3, pai: str = "pelvis", prefixo: str = "saia",
                 inicio_mistura: float = 1 / 3, setor_graus: float = 30.0, max_ossos: int = 4) -> list[str]:
    """Oito cadeias ``saia_<dir>_01..`` filhas de ``pai`` em volta da saia, seguindo a superfície do
    topo (cinto) à barra. Pesos: até ``inicio_mistura`` da altura ficam como estão (pelve/coxas);
    daí para baixo passam em degradê (smoothstep) para as duas cadeias mais próximas em ângulo,
    com a barra 100% nos ossos da ponta. Até ``max_ossos`` por vértice, normalizado."""
    co = _coords(saia)
    centro = np.array(esq.matrix_world @ esq.data.bones[pai].head_local)[:2]
    ang = np.arctan2(co[:, 0] - centro[0], -(co[:, 1] - centro[1]))  # 0 = frente, +90° = esquerda
    sufixos = list(DIRECOES)
    angs = np.array([math.atan2(x, -y) for x, y in DIRECOES.values()])
    topo, barra, cadeias = [], [], {}
    for suf, a in zip(sufixos, angs, strict=True):
        dif = np.abs((ang - a + np.pi) % (2 * np.pi) - np.pi)
        setor = co[dif < math.radians(setor_graus)]
        z1, z0 = np.percentile(setor[:, 2], 99.5), np.percentile(setor[:, 2], 0.5)
        topo.append(z1)
        barra.append(z0)
        d = np.array(DIRECOES[suf])
        faixa = (z1 - z0) / (3 * ossos)
        zs = [z1 - (z1 - z0) * k / ossos for k in range(ossos + 1)]
        cadeias[f"{prefixo}_{suf}"] = [_ponto_na_superficie(setor, centro, d, z, faixa) for z in zs]
    criar_cadeias(esq, cadeias, pai)
    # duas cadeias vizinhas em ângulo e interpolação de topo/barra entre elas
    passo = 2 * np.pi / len(sufixos)
    rel = (ang - angs[0]) % (2 * np.pi) / passo
    i0 = np.floor(rel).astype(int) % len(sufixos)
    i1 = (i0 + 1) % len(sufixos)
    fa = rel - np.floor(rel)
    topo, barra = np.array(topo), np.array(barra)
    zt = topo[i0] * (1 - fa) + topo[i1] * fa
    zb = barra[i0] * (1 - fa) + barra[i1] * fa
    t = np.clip((zt - co[:, 2]) / np.maximum(zt - zb, 1e-4), 0, 1)
    u = np.clip(t * ossos - 0.5, 0, ossos - 1)
    k0 = np.minimum(np.floor(u).astype(int), ossos - 2)
    fk = u - k0
    nomes = [f"{prefixo}_{s}_{k + 1:02d}" for s in sufixos for k in range(ossos)]
    novo = np.zeros((len(co), len(nomes)), dtype=np.float32)
    lin = np.arange(len(co))
    for ic, pc in ((i0, 1 - fa), (i1, fa)):
        novo[lin, ic * ossos + k0] += pc * (1 - fk)
        novo[lin, ic * ossos + k0 + 1] += pc * fk
    x = np.clip((t - inicio_mistura) / (1 - inicio_mistura), 0, 1)
    _misturar_pesos(saia, esq, novo, nomes, x * x * (3 - 2 * x), max_ossos)
    return nomes


def cadeia_ao_longo(peca, esq, prefixo: str, pai: str, ossos: int = 3, eixo: int = 2,
                    inicio_mistura: float = 0.0, mascara: np.ndarray | None = None,
                    max_ossos: int = 4) -> list[str]:
    """Uma cadeia ``prefixo_01..`` filha de ``pai`` ao longo da peça (do maior para o menor valor
    no ``eixo``; z = pendurado), pelos centros de fatias; pesos em degradê ao longo da cadeia
    (100% nela a partir de ``inicio_mistura``). ``mascara`` limita os vértices (ex.: ponta da manga)."""
    co = _coords(peca)
    sel = np.ones(len(co), dtype=bool) if mascara is None else mascara
    v = co[sel, eixo]
    sinal = 1.0 if eixo == 2 else np.sign(v.mean() or 1.0)
    a1, a0 = (v.max(), v.min()) if sinal > 0 else (v.min(), v.max())
    pts = []
    for k in range(ossos + 1):
        alvo = a1 + (a0 - a1) * k / ossos
        perto = sel & (np.abs(co[:, eixo] - alvo) < abs(a1 - a0) / (2 * ossos))
        p = co[perto].mean(0) if perto.any() else co[sel].mean(0)
        p[eixo] = alvo
        pts.append(p.tolist())
    criar_cadeias(esq, {prefixo: pts}, pai)
    t = np.where(sel, np.clip((co[:, eixo] - a1) / (a0 - a1), 0, 1), 0)
    u = np.clip(t * ossos - 0.5, 0, ossos - 1)
    k0 = np.minimum(np.floor(u).astype(int), ossos - 2)
    fk = u - k0
    nomes = [f"{prefixo}_{k + 1:02d}" for k in range(ossos)]
    novo = np.zeros((len(co), ossos), dtype=np.float32)
    lin = np.arange(len(co))
    novo[lin, k0] = 1 - fk
    novo[lin, k0 + 1] += fk
    x = np.ones(len(t))
    if inicio_mistura:
        x = np.clip((t - inicio_mistura) / max(1 - inicio_mistura, 1e-6), 0, 1)
    m = np.where(sel, x * x * (3 - 2 * x), 0.0)
    _misturar_pesos(peca, esq, novo, nomes, m.astype(np.float32), max_ossos)
    return nomes


def seguir_coxas(esq, prefixo: str = "saia", influencia: float = 0.4, influencia_tras: float = 0.15) -> int:
    """Copy Rotation (local → local na orientação do dono, modo ADD) das coxas no ``<prefixo>_*_01``:
    lados/diagonais seguem a coxa do mesmo lado com ``influencia``; frente/trás as duas com metade.
    As cadeias de trás (t, tl, tr) usam ``influencia_tras``: sentada, a coxa sobe e a barra de trás
    seguindo-a vira um "balão" — atrás a saia deve ficar mais solta.
    Provisório até a física: na exportação VRM estas constraints saem e viram spring bones."""
    n = 0
    for suf in DIRECOES:
        pb = esq.pose.bones.get(f"{prefixo}_{suf}_01")
        if pb is None:
            continue
        for c in [c for c in pb.constraints if c.name.startswith("segue_")]:
            pb.constraints.remove(c)
        lado = "l" if suf.endswith("l") else "r" if suf.endswith("r") else ""
        for coxa, frac in COXAS[lado]:
            c = pb.constraints.new("COPY_ROTATION")
            c.name = f"segue_{coxa}"
            c.target = esq
            c.subtarget = coxa
            c.owner_space = "LOCAL"
            c.target_space = "LOCAL_OWNER_ORIENT"
            c.mix_mode = "ADD"
            c.influence = (influencia_tras if suf.startswith("t") else influencia) * frac
            n += 1
    return n


# ---------------------------------------------------------------- funções principais
def superficie_de_colisao(corpo_a, extras, nome: str = "_colisao_A"):
    """Corpo-A + as peças já vestidas (``extras``, avaliadas na pose atual) num objeto só: a peça
    nova é empurrada para fora de tudo (ex.: blusa por cima do vestido)."""
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(corpo_a.data)
    for e in extras:
        tmp = copiar_corpo_avaliado(e, "_extra_A")
        bm.from_mesh(tmp.data)
        bpy.data.objects.remove(tmp, do_unlink=True)
    malha = bpy.data.meshes.new(nome)
    bm.to_mesh(malha)
    bm.free()
    velho = bpy.data.objects.get(nome)
    if velho is not None:
        bpy.data.objects.remove(velho, do_unlink=True)
    obj = bpy.data.objects.new(nome, malha)
    bpy.context.scene.collection.objects.link(obj)
    obj.hide_render = True
    obj.hide_set(True)
    return obj


def vestir(peca, corpo, esqueleto, angulo_bracos_graus: float = 55.0, folga: float = 0.007,
           altura_topo: float | None = None, alisar_depois: int = 4, por_cima: tuple = (),
           posicionada: bool = False) -> dict:
    """Veste a peça (já preparada) no corpo; devolve um resumo das medidas.

    ``alisar_depois``: repetições de Laplacian Smooth depois do empurrão (o empurrão vértice a vértice
    amassa a superfície), seguidas de um empurrão curto para devolver o que o alisamento puxou para
    dentro da pele. 0 desliga. ``por_cima``: peças já vestidas que a nova cobre (a colisão vira corpo +
    elas, avaliadas em A; os pesos continuam vindo só do corpo). ``posicionada``: a peça já foi posta
    no lugar à mão (blusa, capa): pula o alinhamento pelo chão e o ajuste das pernas."""
    acao = _guardar_pose(esqueleto)
    try:
        posar_A(esqueleto, angulo_bracos_graus)
        matrizes_a = {pb.name: pb.matrix.copy() for pb in esqueleto.pose.bones}
        corpo_a = copiar_corpo_avaliado(corpo)
        colisao = superficie_de_colisao(corpo_a, por_cima) if por_cima else corpo_a
        resumo = {}
        if not posicionada:
            alinhar(peca, corpo_a, altura_topo)
            resumo["fatias_pernas"] = ajustar_pernas(peca, corpo_a, esqueleto)
        resumo["alargamento_tronco"] = alargar_tronco(peca, corpo_a, folga)
        resumo["empurrados"] = empurrar_para_fora(peca, colisao, folga)
        if alisar_depois:
            from preparar_peca import alisar

            alisar(peca, repeticoes=alisar_depois, lambda_=0.5, normais_ponderadas=False)
            resumo["empurrados_depois_de_alisar"] = empurrar_para_fora(peca, colisao, folga, passadas=2)
        transferir_pesos(peca, corpo_a)
        levar_para_repouso(peca, esqueleto, matrizes_a)
    finally:
        _restaurar_pose(esqueleto, acao)
    ligar(peca, esqueleto)
    return resumo


def vestir_cabelo(cabelo, corpo, esqueleto, osso: str = "Head", folga_topo: float = 0.004,
                  escala: float | None = None) -> None:
    """Alinha o cabelo pelo topo do crânio e centro da cabeça (repouso T) e prende 100% em ``osso``."""
    from preparar_peca import _verts_do_grupo

    cab = np.array([tuple(v) for v in _verts_do_grupo(corpo, osso)])
    co = _coords(cabelo)
    if escala:
        co = (co - co.mean(0)) * escala + co.mean(0)
    topo = co[:, 2] > co[:, 2].max() - 0.3 * (co[:, 2].max() - co[:, 2].min())
    co[:, 0] += (cab[:, 0].min() + cab[:, 0].max()) / 2 - (co[topo, 0].min() + co[topo, 0].max()) / 2
    co[:, 1] += (cab[:, 1].min() + cab[:, 1].max()) / 2 - (co[topo, 1].min() + co[topo, 1].max()) / 2
    co[:, 2] += cab[:, 2].max() + folga_topo - co[:, 2].max()
    _gravar_coords(cabelo, co)
    cabelo.vertex_groups.clear()
    g = cabelo.vertex_groups.new(name=osso)
    g.add(list(range(len(cabelo.data.vertices))), 1.0, "REPLACE")
    ligar(cabelo, esqueleto)


def _main() -> None:
    import argparse

    from preparar_peca import preparar, remover_mascara_rosto

    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--peca", required=True)
    ap.add_argument("--saida", required=True)
    ap.add_argument("--corpo", default="corpo.tripo")
    ap.add_argument("--esqueleto", default="esqueleto.jogo")
    ap.add_argument("--cabelo", action="store_true")
    ap.add_argument("--toon", action="store_true")
    ap.add_argument("--altura-topo", type=float)
    ap.add_argument("--angulo", type=float, default=55.0)
    ap.add_argument("--folga", type=float, default=0.007)
    ap.add_argument("--alvo-verts", type=int, default=35000)
    a = ap.parse_args(argv)
    if os.path.abspath(a.saida) == os.path.abspath(bpy.data.filepath):
        sys.exit("--saida não pode ser o arquivo de entrada")
    peca, corpo, esq = (bpy.data.objects[n] for n in (a.peca, a.corpo, a.esqueleto))
    peca.hide_set(False)
    peca.hide_render = False
    print("preparar:", preparar(peca, a.alvo_verts))
    if a.cabelo:
        vestir_cabelo(peca, corpo, esq)
        print("mascara do rosto: faces apagadas =", remover_mascara_rosto(peca, corpo))
    else:
        print("vestir:", vestir(peca, corpo, esq, a.angulo, a.folga, a.altura_topo))
    if a.toon:
        from toon import aplicar_toon

        aplicar_toon(peca)
    bpy.ops.wm.save_as_mainfile(filepath=a.saida, copy=True)


if __name__ == "__main__":
    _main()

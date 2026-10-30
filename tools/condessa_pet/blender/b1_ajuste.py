"""B1 v5 — ajuste da silhueta do bonecão às fichas neutras 18 (corpo) e 19 (cabeça), por fatias.

Antes: ``python3 tools/condessa_pet/blender/alvo_silhueta.py --saida <dir>/alvo``. Depois:

    ~/.local/opt/blender-5.2.3/blender -b --factory-startup \\
        --python tools/condessa_pet/blender/b1_ajuste.py -- --saida <dir> --v 5

Lê ``<dir>/condessa_base.blend`` (B1 v4) e grava ``<dir>/condessa_base.blend`` ajustado + a folha em
``<dir>/renders/b1-base-v5/``. Passos (tudo medido, nada a olho):

1. Braços: ângulo e comprimento (ombro → ponta da mão) medidos nas máscaras de frente do render e do
   alvo; gira/estica ``upper_arm`` na pose e assa a pose como descanso (skinning linear na base e em
   todos os shape keys, ``armature_apply`` no esqueleto). O descanso fica em A, como na ficha.
2. Alturas: mapa linear por partes em z (chão, virilha, pescoço, topo) pelas máscaras de frente.
3. Fatias: para cada linha do render (= fatia z), as bordas dos trechos da máscara do render são levadas
   às do alvo (mesmo número de trechos: tronco, braços, pernas separadas saem sozinhos; linhas com
   contagem diferente são interpoladas das vizinhas). Frente dá Δx, lado dá Δy (sem os braços).
   O mesmo Δ (função da posição de descanso) vai na base e em todos os shape keys (visemas/piscar
   preservados), nas malhas do rosto e nas cabeças/caudas dos ossos.
4. Cabeça pela ficha 19 (topo e queixo alinhados): linha dos olhos em z e fatias de frente/lado só
   acima do pescoço (peso que some na base do pescoço); na cabeça só a casca se move (rosto não ondula).
   Depois mais duas passadas no corpo só abaixo do queixo.
5. Métrica: IoU render × alvo por vista; folha 4 linhas (ver ``folha``).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import b1_base  # noqa: E402
import comum  # noqa: E402
import render  # noqa: E402

R = 1024
PELE = (0xF2, 0xDD, 0xD3)
COLLANT = (0xC9, 0xC9, 0xCD)
REPO = Path(__file__).resolve().parents[3]
FICHAS = {"corpo": REPO / "concepts/condessa-pet/18-neutro-corpo.jpg",
          "cabeca": REPO / "concepts/condessa-pet/19-neutro-cabeca.jpg"}
# vista -> (rotação da câmera em graus, eixo "u" do mundo que aparece à direita na imagem)
VISTAS = {"frente": ((90, 0, 0), (1, 0, 0)), "lado": ((90, 0, 90), (0, 1, 0)),
          "costas": ((90, 0, 180), (-1, 0, 0)),
          "tres_quartos": ((90, 0, 45), (math.cos(math.radians(45)), math.sin(math.radians(45)), 0))}
OSSOS_BRACO = ("upper_arm", "forearm", "hand", "palm", "f_", "thumb")
OSSOS_PELE = ("Head", "Eye", "hand", "palm", "f_", "thumb", "foot", "toe")


# ---------- alvo e câmera ----------

class Alvo:
    def __init__(self, dir_alvo: Path):
        self.info = json.loads((dir_alvo / "alvo.json").read_text(encoding="utf-8"))
        self.masc = dict(np.load(dir_alvo / "alvo.npz"))
        self.rgb = {}

    def imagem(self, ficha: str) -> np.ndarray:
        if ficha not in self.rgb:
            img = bpy.data.images.load(str(FICHAS[ficha]))
            w, h = img.size
            self.rgb[ficha] = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :3]
            bpy.data.images.remove(img)
        return self.rgb[ficha]


def malhas(arm) -> list:
    return [
        o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm and not o.hide_render
    ]


def camera(vista: str, zc: float, escala: float) -> None:
    cena = bpy.context.scene
    cam = cena.camera
    rot, u = VISTAS[vista]
    cam.rotation_euler = tuple(math.radians(a) for a in rot)
    frente = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    cam.data.ortho_scale = escala
    cam.location = (-frente.x * 20, -frente.y * 20, zc)


def mascara_render(caminho: Path) -> tuple[np.ndarray, np.ndarray]:
    px = render.render_png(caminho)
    return px, px[..., 3] > 0.5


def quadro_alvo(alvo: Alvo, ficha: str, vista: str, m_render: np.ndarray, quadro: dict, cor: bool = False):
    """Máscara (e cor) do alvo reamostradas no quadro do render: linhas por (topo, ref) → (z_topo, z_ref),
    colunas pela mesma escala, centro horizontal = centro da cabeça (faixa do topo) nos dois."""
    vi = alvo.info[ficha]["vistas"][vista]
    m = alvo.masc[f"{ficha}_{vista}"]
    i_topo, i_ref = quadro["i_topo"], quadro["i_ref"]
    t_topo, t_ref = quadro["t_topo"], quadro["t_ref"]
    s = (t_ref - t_topo) / (i_ref - i_topo)  # px do alvo por px do render
    faixa = int((t_ref - t_topo) * 0.15)
    xs = np.flatnonzero(m[t_topo + 5 : t_topo + faixa].any(axis=0))
    ct = (xs[0] + xs[-1]) / 2
    i0 = int(round(i_topo))
    js = np.flatnonzero(m_render[i0 + 5 : i0 + int(faixa / s)].any(axis=0))
    jc = (js[0] + js[-1]) / 2 if len(js) else R / 2
    ii = np.round(t_topo + (np.arange(R) - i_topo) * s).astype(int)
    jj = np.round(ct + (np.arange(R) - jc) * s).astype(int)
    ok_i, ok_j = (ii >= 0) & (ii < m.shape[0]), (jj >= 0) & (jj < m.shape[1])
    out = np.zeros((R, R), bool)
    out[np.ix_(ok_i, ok_j)] = m[np.ix_(ii[ok_i], jj[ok_j])]
    if "corte" in quadro:
        out[quadro["corte"] :] = False
    if not cor:
        return out
    img = alvo.imagem(ficha)
    rgb = np.ones((R, R, 3), np.float32) * 0.83
    jj2 = jj + vi["x0"]
    ok_j2 = (jj2 >= 0) & (jj2 < img.shape[1])
    ok_j2 &= (jj >= 0) & (jj < m.shape[1])  # só a vista (as vizinhas da ficha ficam de fora)
    rgb[np.ix_(ok_i, ok_j2)] = img[np.ix_(ii[ok_i], jj2[ok_j2])]
    return out, rgb


# ---------- campos de deslocamento por fatias ----------

def trechos(linha: np.ndarray) -> np.ndarray:
    """Bordas (início, fim) dos trechos da linha, ignorando trechos e vãos menores que 3 px."""
    d = np.diff(np.concatenate([[0], linha.astype(np.int8), [0]]))
    ini, fim = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    if len(ini) > 1:
        vao = ini[1:] - fim[:-1] >= 3
        ini, fim = ini[np.concatenate([[True], vao])], fim[np.concatenate([vao, [True]])]
    ok = fim - ini >= 3
    return np.stack([ini[ok], fim[ok]], axis=1).ravel().astype(float)


def campo(m: np.ndarray, t: np.ndarray, peso_linha=None, ate_casca: int = 0) -> np.ndarray:
    """Δ em px (R×R) que leva as bordas de ``m`` às de ``t``, por linha; suavizado em z.

    Dentro de cada trecho o Δ é afim (tronco/membros escalam inteiros), exceto nas linhas ``< ate_casca``
    (cabeça): lá só a casca se move (Δ some a 30% da largura a partir de cada borda) e o rosto não ondula."""
    xs = np.arange(R, dtype=float)
    d = np.full((R, R), np.nan)
    for i in range(R):
        bm, bt = trechos(m[i]), trechos(t[i])
        if not len(bm) and not len(bt):
            d[i] = 0.0
        elif len(bm) == len(bt):
            d[i] = np.interp(xs, bm, bt - bm)
            dd = bt - bm
            casca = zip(bm[::2], bm[1::2], dd[::2], dd[1::2], strict=True) if i < ate_casca else []
            for s, e, ds, de in casca:
                b = 0.3 * (e - s)
                dentro = (xs >= s) & (xs <= e)
                x = xs[dentro]
                d[i, dentro] = ds * np.clip(1 - (x - s) / b, 0, 1) + de * np.clip(1 - (e - x) / b, 0, 1)
    validas = np.flatnonzero(~np.isnan(d[:, 0]))
    for j in range(R):
        d[:, j] = np.interp(np.arange(R), validas, d[validas, j])
    k = np.ones(15) / 15
    d = np.apply_along_axis(lambda c: np.convolve(np.pad(c, 7, mode="edge"), k, mode="valid"), 0, d)
    if peso_linha is not None:
        d *= peso_linha[:, None]
    return d


def amostrar(d: np.ndarray, i: np.ndarray, j: np.ndarray) -> np.ndarray:
    i = np.clip(i, 0, R - 1.001)
    j = np.clip(j, 0, R - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    fi, fj = i - i0, j - j0
    return ((1 - fi) * (1 - fj) * d[i0, j0] + (1 - fi) * fj * d[i0, j0 + 1]
            + fi * (1 - fj) * d[i0 + 1, j0] + fi * fj * d[i0 + 1, j0 + 1])


def pesos_braco(obj) -> np.ndarray:
    nomes = {g.name for g in obj.vertex_groups if g.name.startswith(OSSOS_BRACO)}
    return np.clip(b1_base._pesos(obj, nomes), 0, 1)


def deformar(arm, funcao) -> None:
    """``funcao(p_mundo (n,3), w_braco (n,)) -> p'``; Δ da base somado em todos os shape keys; ossos idem."""
    for obj in malhas(arm):
        n = len(obj.data.vertices)
        mw = np.array(obj.matrix_world)
        co = np.empty(n * 3)
        obj.data.vertices.foreach_get("co", co)
        p = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
        delta = (funcao(p, pesos_braco(obj)) - p) @ np.linalg.inv(mw[:3, :3]).T
        blocos = list(obj.data.shape_keys.key_blocks) if obj.data.shape_keys else []
        for alvo in [obj.data.vertices, *(kb.data for kb in blocos)]:
            alvo.foreach_get("co", co)
            alvo.foreach_set("co", (co.reshape(n, 3) + delta).ravel())
        obj.data.update()
    am = np.array(arm.matrix_world)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = list(arm.data.edit_bones)
    conect = {eb.name: eb.use_connect for eb in ebs}
    for eb in ebs:
        eb.use_connect = False
    for eb in ebs:
        w = np.array([1.0 if eb.name.startswith(OSSOS_BRACO) else 0.0] * 2)
        pts = np.array([eb.head, eb.tail]) @ am[:3, :3].T + am[:3, 3]
        novo = (funcao(pts, w) - am[:3, 3]) @ np.linalg.inv(am[:3, :3]).T
        roll = eb.roll
        eb.head, eb.tail = novo[0], novo[1]
        eb.roll = roll
    for eb in ebs:
        eb.use_connect = conect[eb.name]
    bpy.ops.object.mode_set(mode="OBJECT")


def deformar_vista(arm, d_px: np.ndarray, vista: str, zc: float, escala: float) -> None:
    """Aplica o campo de uma vista ortográfica (frente: eixo x; lado: eixo y, sem os braços)."""
    u = np.array(VISTAS[vista][1], dtype=float)
    k = escala / R

    def f(p, wb):
        i = R / 2 - (p[:, 2] - zc) / k
        j = R / 2 + (p @ u) / k
        mov = amostrar(d_px, i, j) * k
        if vista == "lado":
            mov = mov * (1 - wb)
        return p + mov[:, None] * u

    deformar(arm, f)


def mapa_z(arm, zs_de: list[float], zs_para: list[float], so_acima: float | None = None) -> None:
    def f(p, wb):
        q = p.copy()
        q[:, 2] = np.interp(p[:, 2], zs_de, zs_para, left=None, right=None)
        fora = p[:, 2] > zs_de[-1]
        q[fora, 2] = p[fora, 2] + zs_para[-1] - zs_de[-1]
        if so_acima is not None:
            q[p[:, 2] < so_acima] = p[p[:, 2] < so_acima]
        return q

    deformar(arm, f)


# ---------- medidas nas máscaras ----------

def marcos(m: np.ndarray) -> dict:
    """Linhas (px) de topo, base, virilha (vão entre as pernas, no centro) e pescoço (mais estreito)."""
    linhas = np.flatnonzero(m.any(axis=1))
    topo, base = linhas[0], linhas[-1]
    cols = np.flatnonzero(m[topo : topo + 20].any(axis=0))
    jc = int((cols[0] + cols[-1]) / 2)
    i = base
    while i > topo and not m[i, jc - 1 : jc + 2].any():
        i -= 1
    h = base - topo
    larg = []
    for r in range(topo + int(0.15 * h), topo + int(0.45 * h)):
        b = trechos(m[r]).reshape(-1, 2)
        dentro = [e - s for s, e in b if s <= jc <= e]
        larg.append(dentro[0] if dentro else 1e9)
    return {"topo": topo, "base": base, "virilha": i, "pescoco": topo + int(0.15 * h) + int(np.argmin(larg)),
            "jc": jc}


def ponta_braco(m: np.ndarray, mc: dict, ombro_px: tuple[float, float], lado: int) -> tuple[float, float]:
    """Ponto da máscara mais longe do ombro, do lado ``lado`` (-1 = esquerda da imagem),
    fora do trecho do tronco, entre o ombro e a virilha."""
    braco = m.copy()
    for i in range(R):  # tira o trecho do tronco (o que contém a coluna central)
        b = trechos(m[i]).reshape(-1, 2).astype(int)
        for s, e in b:
            if s <= mc["jc"] <= e:
                braco[i, s:e] = False
    ii, jj = np.nonzero(braco[: mc["virilha"]])
    sel = ((jj - mc["jc"]) * lado > 0) & (ii > ombro_px[0])
    ii, jj = ii[sel], jj[sel]
    dist = (ii - ombro_px[0]) ** 2 + (jj - ombro_px[1]) ** 2
    k = int(np.argmax(dist))
    return float(ii[k]), float(jj[k])


def iou(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / max((a | b).sum(), 1))


# ---------- assar pose ----------

def assar_pose(arm) -> None:
    """Pose atual → descanso: skinning linear em base + shape keys, ``armature_apply`` no esqueleto."""
    mats = {pb.name: np.array(pb.matrix @ pb.bone.matrix_local.inverted())[:3, :4] for pb in arm.pose.bones}
    am = np.array(arm.matrix_world)
    ai = np.linalg.inv(am)
    for obj in [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm]:
        nomes = {i: g.name for i, g in enumerate(obj.vertex_groups)}
        n = len(obj.data.vertices)
        blend, soma = np.zeros((n, 3, 4)), np.zeros(n)
        for v in obj.data.vertices:
            for g in v.groups:
                mt = mats.get(nomes.get(g.group))
                if mt is not None and g.weight > 0:
                    blend[v.index] += g.weight * mt
                    soma[v.index] += g.weight
        vazio = soma <= 1e-8
        soma[vazio] = 1
        blend /= soma[:, None, None]
        blend[vazio] = np.eye(4)[:3, :4]

        def f(co, blend=blend):
            a = co @ ai[:3, :3].T + ai[:3, 3]
            a = np.einsum("nij,nj->ni", blend, np.concatenate([a, np.ones((len(a), 1))], axis=1))
            return a @ am[:3, :3].T + am[:3, 3]

        b1_base._transformar_malha(obj, f)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")


# ---------- material de comparação ----------

def material_neutro(arm) -> None:
    corpo = bpy.data.objects["corpo.base"]
    nomes = {g.name for g in corpo.vertex_groups if g.name.startswith(OSSOS_PELE)}
    w = np.clip(b1_base._pesos(corpo, nomes), 0, 1)
    attr = corpo.data.color_attributes.new("neutro", "FLOAT_COLOR", "POINT")
    pele = np.array([render._srgb_para_linear(c / 255) for c in PELE] + [1.0])
    coll = np.array([render._srgb_para_linear(c / 255) for c in COLLANT] + [1.0])
    cores = np.where((w > 0.5)[:, None], pele, coll)
    attr.data.foreach_set("color", cores.ravel())
    mat = bpy.data.materials.new("neutro")
    mat.use_nodes = True
    nos = mat.node_tree.nodes
    bsdf = nos["Principled BSDF"]
    at = nos.new("ShaderNodeAttribute")
    at.attribute_name = "neutro"
    mat.node_tree.links.new(at.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    for slot in corpo.material_slots:
        if slot.material and not any(x in slot.material.name.lower() for x in ("line", "emission")):
            print("b1v5: material trocado:", slot.material.name)
            slot.material = mat


# ---------- folha ----------

def borda(m: np.ndarray, e: int = 2) -> np.ndarray:
    er = m.copy()
    for _ in range(e):
        er = er & np.roll(er, 1, 0) & np.roll(er, -1, 0) & np.roll(er, 1, 1) & np.roll(er, -1, 1)
    return m & ~er


def sobre_fundo(px: np.ndarray) -> np.ndarray:
    fundo = np.array(render.FUNDO, np.float32) / 255
    return px[..., :3] * px[..., 3:4] + fundo * (1 - px[..., 3:4])


def paineis(px, m, t, rgb_alvo) -> list[np.ndarray]:
    rr = sobre_fundo(px)
    cont = np.ones((R, R, 3), np.float32)
    cont[borda(t)] = (0.1, 0.3, 1.0)
    cont[borda(m)] = (1.0, 0.1, 0.1)
    return [rr, rgb_alvo, 0.5 * rr + 0.5 * rgb_alvo, cont]


def montar_folha(linhas: list[list[np.ndarray]], caminho: Path, p: int = 512) -> None:
    ncol = max(len(li) for li in linhas)
    folha = np.ones((p * len(linhas), p * ncol, 4), np.float32)
    folha[..., :3] = np.array(render.FUNDO) / 255
    for r, li in enumerate(linhas):
        for c, img in enumerate(li):
            folha[r * p : (r + 1) * p, c * p : (c + 1) * p, :3] = img[:: R // p, :: R // p]
    render._salvar(folha, caminho)


# ---------- principal ----------

def main() -> None:
    args = comum.argumentos("b1_ajuste.py", lambda p: p.add_argument("--iter", type=int, default=6))
    comum.checar_blender()
    bpy.ops.wm.open_mainfile(filepath=str(args.saida / "condessa_base.blend"))
    comum.garantir_addon(args.saida)
    alvo = Alvo(args.saida / "alvo")
    arm = bpy.data.objects["Condessa"]
    d = comum.dir_renders(args.saida, "b1-base", args.v)
    tmp = d / "tmp"
    tmp.mkdir(exist_ok=True)
    material_neutro(arm)
    render.pose_braco(arm, 45.0)
    z0, z1 = render.altura(malhas(arm))
    hm = z1 - z0
    render.montar_cena(z0, z1)
    bpy.context.scene.render.film_transparent = True
    for o in bpy.data.objects:
        if o.name == "Rotulo":
            o.hide_render = True
    gc = alvo.info["corpo"]["guias"]  # topo, queixo, virilha, chão
    escala, zc = hm * 1.15, hm / 2

    def i_de_z(z, zc_=zc, esc=escala):
        return R / 2 - (z - zc_) / esc * R

    q_corpo = {"i_topo": i_de_z(hm), "i_ref": i_de_z(0.0), "t_topo": gc[0], "t_ref": gc[-1]}

    def medir(vista, nome):
        camera(vista, zc, escala)
        px, m = mascara_render(tmp / f"{nome}.png")
        return px, m, quadro_alvo(alvo, "corpo", vista, m, q_corpo)

    def z_de_i(i):
        return zc - (i - R / 2) / R * escala

    # 1. braços: ângulo e comprimento, duas passadas, depois assa a pose em A como descanso
    for passo in range(3):
        _, m, t = medir("frente", f"braco{passo}")
        mm, mt = marcos(m), marcos(t)
        for lado, s in ((-1, "R"), (1, "L")):
            pb = arm.pose.bones[f"upper_arm.{s}"]
            h = arm.matrix_world @ pb.head
            om = (i_de_z(h.z), R / 2 + h.x / escala * R)
            pm, pt = ponta_braco(m, mm, om, lado), ponta_braco(t, mt, om, lado)
            vm = (pm[1] - om[1], -(pm[0] - om[0]))
            vt = (pt[1] - om[1], -(pt[0] - om[0]))
            theta = math.atan2(vm[1], vm[0]) - math.atan2(vt[1], vt[0])
            k = math.hypot(*vt) / math.hypot(*vm)
            print(f"b1v5: braço {s} passo {passo}: giro {math.degrees(theta):+.1f}°, comprimento ×{k:.3f}")
            rest = pb.bone.matrix_local.to_3x3()
            giro = (rest.inverted() @ Matrix.Rotation(theta, 3, "Y") @ rest).to_quaternion()
            pb.rotation_quaternion = giro @ pb.rotation_quaternion
            pb.scale = (1.0, pb.scale[1] * k, 1.0)
            bpy.context.view_layer.update()
    # mãos: a ficha mostra a palma de frente; testa o giro da mão no próprio eixo e fica com o melhor
    base_q = {s: arm.pose.bones[f"hand.{s}"].rotation_quaternion.copy() for s in "LR"}
    notas = {}
    for g in (0.0, 90.0, -90.0):
        for s, sinal in (("L", 1), ("R", -1)):
            pb = arm.pose.bones[f"hand.{s}"]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((0, 1, 0), math.radians(g * sinal)) @ base_q[s]
        bpy.context.view_layer.update()
        _, m, t = medir("frente", f"mao{int(g)}")
        notas[g] = iou(m, t)
    g = max(notas, key=notas.get)
    print("b1v5: giro da mão (IoU frente):", notas, "->", g)
    for s, sinal in (("L", 1), ("R", -1)):
        giro_mao = Quaternion((0, 1, 0), math.radians(g * sinal))
        arm.pose.bones[f"hand.{s}"].rotation_quaternion = giro_mao @ base_q[s]
    notas = {1.0: notas[g]}
    for k in (1.2, 1.4, 1.6):  # a mão da ficha é maior e aberta: escala uniforme da mão (dedos juntos)
        for s in "LR":
            arm.pose.bones[f"hand.{s}"].scale = (k, k, k)
        bpy.context.view_layer.update()
        notas[k] = iou(*medir("frente", f"mao_x{k}")[1:])
    k = max(notas, key=notas.get)
    print("b1v5: escala da mão (IoU frente):", notas, "->", k)
    for s in "LR":
        arm.pose.bones[f"hand.{s}"].scale = (k, k, k)
    bpy.context.view_layer.update()
    assar_pose(arm)

    # 2. alturas por marcos
    _, m, t = medir("frente", "alturas")
    mm, mt = marcos(m), marcos(t)
    de = [0.0, z_de_i(mm["virilha"]), z_de_i(mm["pescoco"]), hm]
    para = [0.0, z_de_i(mt["virilha"]), z_de_i(mt["pescoco"]), hm]
    print("b1v5: marcos z", [round(v, 3) for v in de], "->", [round(v, 3) for v in para])
    mapa_z(arm, de, para)

    # 3. fatias de frente e lado
    ious = {}
    for it in range(args.iter):
        for vista in ("frente", "lado"):
            _, m, t = medir(vista, f"it{it}_{vista}")
            ious[vista] = iou(m, t)
            print(f"b1v5: it {it} {vista} IoU {ious[vista]:.4f}")
            deformar_vista(arm, campo(m, t, ate_casca=marcos(t)["pescoco"]), vista, zc, escala)

    # 4. cabeça pela ficha 19: topo e queixo alinhados com os do corpo ajustado
    gh = alvo.info["cabeca"]["guias"]  # topo, sobrancelha, queixo, base do pescoço, chão
    z_queixo = hm * (gc[-1] - gc[1]) / (gc[-1] - gc[0])
    zb = z_queixo - (hm - z_queixo) * (gh[3] - gh[2]) / (gh[2] - gh[0])  # base do pescoço da 19
    esc_c, zc_c = (hm - zb) * 1.3, (hm + zb) / 2
    q_cab = {"i_topo": i_de_z(hm, zc_c, esc_c), "i_ref": i_de_z(z_queixo, zc_c, esc_c),
             "t_topo": gh[0], "t_ref": gh[2], "corte": int(i_de_z(zb, zc_c, esc_c))}
    olho = arm.data.bones["Eye L"]
    z_olho = (arm.matrix_world @ olho.head_local).z
    fr = (alvo.info["cabeca"]["vistas"]["frente"]["olho"] - gh[0]) / (gh[2] - gh[0])
    z_olho_t = hm - fr * (hm - z_queixo)
    print(f"b1v5: olho z {z_olho:.3f} -> {z_olho_t:.3f}")
    mapa_z(arm, [z_queixo, z_olho, hm], [z_queixo, z_olho_t, hm], so_acima=z_queixo)
    peso = np.clip((np.arange(R) - q_cab["corte"]) / (i_de_z(z_queixo, zc_c, esc_c) - q_cab["corte"]), 0, 1)

    def medir_cab(vista, nome, cor=False):
        camera(vista, zc_c, esc_c)
        px, m = mascara_render(tmp / f"{nome}.png")
        m[q_cab["corte"] :] = False
        return px, m, quadro_alvo(alvo, "cabeca", vista, m, q_cab, cor)

    for it in range(3):
        for vista in ("frente", "lado"):
            _, m, t = medir_cab(vista, f"cab{it}_{vista}")
            print(f"b1v5: cabeça it {it} {vista} IoU {iou(m, t):.4f}")
            deformar_vista(arm, campo(m, t, peso, ate_casca=R), vista, zc_c, esc_c)

    # 4b. mais duas passadas no corpo só abaixo do queixo (a cabeça fica a da ficha 19)
    i_q = i_de_z(z_queixo)
    abaixo = np.clip((np.arange(R) - i_q) / 15, 0, 1)
    for it in range(2):
        for vista in ("frente", "lado"):
            _, m, t = medir(vista, f"pos{it}_{vista}")
            print(f"b1v5: pós-cabeça it {it} {vista} IoU {iou(m, t):.4f}")
            deformar_vista(arm, campo(m, t, abaixo), vista, zc, escala)

    # 5. folha e IoUs finais
    linhas, final = [], {}
    for vista in ("frente", "lado"):
        px, m, _ = medir(vista, f"final_{vista}")
        t, rgb = quadro_alvo(alvo, "corpo", vista, m, q_corpo, cor=True)
        final[f"corpo {vista}"] = iou(m, t)
        linhas.append(paineis(px, m, t, rgb))
    li = []
    for vista in ("costas", "tres_quartos"):
        px, m, _ = medir(vista, f"final_{vista}")
        t, rgb = quadro_alvo(alvo, "corpo", vista, m, q_corpo, cor=True)
        final[f"corpo {vista} (só referência)"] = iou(m, t)
        li += [sobre_fundo(px), rgb]
    linhas.append(li)
    li = []
    for vista in ("frente", "lado", "tres_quartos"):
        px, m, _ = medir_cab(vista, f"final_cab_{vista}")
        t, rgb = quadro_alvo(alvo, "cabeca", vista, m, q_cab, cor=True)
        final[f"cabeça {vista}" + (" (só referência)" if vista == "tres_quartos" else "")] = iou(m, t)
        li += [sobre_fundo(px), rgb]
    linhas.append(li)
    montar_folha(linhas, d / "folha.png")
    for k, v in final.items():
        print(f"b1v5: IoU final {k}: {v:.4f}")
    (d / "iou.json").write_text(json.dumps(final, indent=1), encoding="utf-8")
    render.pose_braco(arm, 0.0)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.saida / "condessa_base.blend"))


if __name__ == "__main__":
    main()

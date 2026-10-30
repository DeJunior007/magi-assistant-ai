"""B1 v6 — corpo por fatias (como a v5) e cabeça ORIGINAL com transformações suaves e globais.

    ~/.local/opt/blender-5.2.3/blender -b --factory-startup \\
        --python tools/condessa_pet/blender/b1_v6.py -- --saida <dir> --v 6

Lê ``<dir>/condessa_base_v4.blend`` (rosto limpo do modelo do Pedro) e grava ``<dir>/condessa_base.blend``
(a v5 anterior fica em ``condessa_base_v5.blend``) + a folha em ``<dir>/renders/b1-base-v6/``.

Peso da cabeça ``wh`` por altura: 0 na base do pescoço, 1 do queixo para cima (smoothstep; os pesos do
modelo já fazem a transição ao longo do pescoço). Toda deformação da cabeça é ``p + wh·(A(p) − p)``, então
o pescoço mistura sem degrau; o corpo recebe ``(1 − wh)·Δ`` das fatias e o rosto não é fatiado.

1. Mãos: antebraço+mão giram no próprio eixo (palma para a frente) e os dedos abrem (``.01`` em leque,
   polegar para fora), pelos ossos; braços medidos como na v5; a pose é assada como descanso.
2. Alturas por marcos (mapa linear por partes em z, v5).
3. Cabeça (ficha 19), só transformações suaves: (a) elevação gaussiana larga no rosto para pôr a linha
   dos olhos na fração da ficha; (b) escala em z com o topo fixo até o queixo cair no queixo-alvo;
   (c) orelhas: escala uniforme ``--orelha`` em torno do próprio centro + subida até o centro-alvo,
   com falloff suave por distância; (d) escalas x/y da cabeça inteira pela largura do crânio (frente) e
   profundidade (lado), e bochecha/queixo com um alargamento gaussiano em z (baixa frequência).
   Shape keys recebem a mesma função (aplicada em cada chave).
4. Corpo: fatias de frente/lado (v5) com peso ``1 − wh``.
5. Render com os materiais toon originais (contorno Solidify), luz de 3 pontos presa à câmera; collant
   cinza só como painel extra; IoU; folha e closes do rosto.
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion

sys.path.insert(0, str(Path(__file__).resolve().parent))
import b1_ajuste as aj  # noqa: E402
import b1_base  # noqa: E402
import comum  # noqa: E402
import render  # noqa: E402

R = aj.R
# Orelha na ficha 19 (frente), lida nas linhas-guia: centro a 0,65 da altura topo→queixo.
ORELHA_T = 0.65
# Luzes presas à câmera (rotação local; o sol ilumina ao longo do −Z local): chave alta à esquerda,
# preenchimento à direita, recorte por trás e de cima.
LUZES = {"Chave": ((-35, -35, 0), 3.0), "Preenchimento": ((-10, 40, 0), 1.3), "Recorte": ((-150, 0, 0), 2.5)}


def familia_cabeca(arm) -> set[str]:
    cab = arm.data.bones["Head"]
    return {cab.name, *(b.name for b in cab.children_recursive)}


def peso_cabeca(obj, zl: float, zh: float) -> np.ndarray:
    """Peso da cabeça por altura: 0 na base do pescoço (``zl``), 1 do queixo (``zh``) para cima,
    smoothstep no meio — o rosto inteiro recebe a mesma transformação e só o pescoço mistura."""
    n = len(obj.data.vertices)
    co = np.empty(n * 3)
    obj.data.vertices.foreach_get("co", co)
    z = (co.reshape(n, 3) @ np.array(obj.matrix_world)[:3, :3].T + np.array(obj.matrix_world)[:3, 3])[:, 2]
    t = np.clip((z - zl) / (zh - zl), 0, 1)
    return t * t * (3 - 2 * t)


OSSOS_MAO = ("hand", "palm", "f_", "thumb")
_WM = {"w": None}  # peso das mãos do objeto em curso (as fatias movem a mão rígida, pelo punho)


def deformar(arm, f, wh: dict, fam: set[str], por_chave: bool) -> None:
    """``f(p_mundo, w_braco, w_cabeca) -> p'``. ``por_chave``: aplica ``f`` em cada shape key (afins);
    senão soma o Δ da base em todas as chaves (fatias, como a v5)."""
    for obj in aj.malhas(arm):
        n = len(obj.data.vertices)
        mw = np.array(obj.matrix_world)
        mi = np.linalg.inv(mw)
        wb, w = aj.pesos_braco(obj), wh[obj.name]
        _WM["w"] = np.clip(b1_base._pesos(obj, {g.name for g in obj.vertex_groups
                                                 if g.name.startswith(OSSOS_MAO)}), 0, 1)
        blocos = list(obj.data.shape_keys.key_blocks) if obj.data.shape_keys else []
        co = np.empty(n * 3)
        obj.data.vertices.foreach_get("co", co)
        p = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
        delta = (f(p, wb, w) - p) @ mi[:3, :3].T
        for alvo in [obj.data.vertices, *(kb.data for kb in blocos)]:
            alvo.foreach_get("co", co)
            if por_chave:
                q = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
                novo = f(q, wb, w) @ mi[:3, :3].T + mi[:3, 3]
            else:
                novo = co.reshape(n, 3) + delta
            alvo.foreach_set("co", novo.ravel())
        obj.data.update()
    am = np.array(arm.matrix_world)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = list(arm.data.edit_bones)
    conect = {eb.name: eb.use_connect for eb in ebs}
    for eb in ebs:
        eb.use_connect = False
    for eb in ebs:
        wb = np.full(2, 1.0 if eb.name.startswith(aj.OSSOS_BRACO) else 0.0)
        w = np.full(2, 1.0 if eb.name in fam else 0.0)
        _WM["w"] = np.full(2, 1.0 if eb.name.startswith(OSSOS_MAO) else 0.0)
        pts = np.array([eb.head, eb.tail]) @ am[:3, :3].T + am[:3, 3]
        novo = (f(pts, wb, w) - am[:3, 3]) @ np.linalg.inv(am[:3, :3]).T
        roll = eb.roll
        eb.head, eb.tail = novo[0], novo[1]
        eb.roll = roll
    for eb in ebs:
        eb.use_connect = conect[eb.name]
    bpy.ops.object.mode_set(mode="OBJECT")


def pontos_cabeca(wh: dict) -> tuple[np.ndarray, np.ndarray]:
    o = bpy.data.objects["corpo.base"]
    n = len(o.data.vertices)
    co = np.empty(n * 3)
    o.data.vertices.foreach_get("co", co)
    mw = np.array(o.matrix_world)
    p = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
    return p, wh["corpo.base"]


def queixo_z(z_min: float) -> float:
    """Queixo = linha mais baixa em que o perfil da frente (linha do meio) ainda está mais perto do rosto
    que do pescoço."""
    o = bpy.data.objects["corpo.base"]
    n = len(o.data.vertices)
    co = np.empty(n * 3)
    o.data.vertices.foreach_get("co", co)
    mw = np.array(o.matrix_world)
    p = co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
    p = p[(np.abs(p[:, 0]) < 0.008) & (p[:, 2] > z_min)]
    zs = np.arange(z_min, p[:, 2].max(), 0.004)
    frente = np.array([p[(p[:, 2] >= z) & (p[:, 2] < z + 0.004), 1].min(initial=np.inf) for z in zs])
    ok = np.isfinite(frente)
    zs, frente = zs[ok], frente[ok]
    y_n, y_f = frente[:5].mean(), frente.min()
    return float(zs[np.flatnonzero(frente < y_n + 0.5 * (y_f - y_n))[0]])


POLEGAR = (1, 0, 0)  # eixo local do polegar.01 (abre para o lado)


def abrir_maos(arm, giro: float, leque: float, polegar: float = 25.0) -> None:
    """Palma para a frente (giro no eixo do osso, metade no antebraço e metade na mão) e dedos abertos.
    Ossos espelhados: rotações em Y e Z trocam de sinal entre L e R."""
    for s, sg in (("L", 1.0), ("R", -1.0)):
        for nome, fr in ((f"forearm.{s}", 0.5), (f"hand.{s}", 0.5)):
            pb = arm.pose.bones[nome]
            pb.rotation_mode = "QUATERNION"
            q = Quaternion((0, 1, 0), math.radians(giro * fr * sg))
            pb.rotation_quaternion = q @ pb.rotation_quaternion
        for dedo, ang in (("f_index", 12), ("f_middle", 2), ("f_ring", -8), ("f_pinky", -16)):
            pb = arm.pose.bones[f"{dedo}.01.{s}"]
            pb.rotation_mode = "QUATERNION"
            q = Quaternion((0, 0, 1), math.radians(ang * leque * sg))
            pb.rotation_quaternion = q @ pb.rotation_quaternion
        pb = arm.pose.bones[f"thumb.01.{s}"]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion(POLEGAR, math.radians(polegar)) @ pb.rotation_quaternion
    bpy.context.view_layer.update()


def prender_luzes() -> None:
    cam = bpy.context.scene.camera
    for nome, (rot, energia) in LUZES.items():
        luz = bpy.data.objects[nome]
        luz.parent = cam
        luz.matrix_parent_inverse = Matrix.Identity(4)
        luz.location = (0, 0, 0)
        luz.rotation_euler = Euler(tuple(math.radians(a) for a in rot))
        luz.data.energy = energia


def faixa(m: np.ndarray, i0: float, i1: float) -> float:
    """Largura média (px) da máscara nas linhas [i0, i1)."""
    ls = []
    for i in range(int(i0), int(i1)):
        c = np.flatnonzero(m[i])
        if len(c):
            ls.append(c[-1] - c[0] + 1)
    return float(np.mean(ls)) if ls else 1.0


def main() -> None:
    def extra(p):
        p.add_argument("--iter", type=int, default=6)
        p.add_argument("--giro", type=float, default=-90.0)
        p.add_argument("--leque", type=float, default=1.0)
        p.add_argument("--polegar", type=float, default=-30.0)
        p.add_argument("--orelha", type=float, default=0.85)
        p.add_argument("--teste-mao", action="store_true")

    args = comum.argumentos("b1_v6.py", extra)
    comum.checar_blender()
    s = args.saida
    if (s / "condessa_base.blend").exists() and not (s / "condessa_base_v5.blend").exists():
        shutil.copy2(s / "condessa_base.blend", s / "condessa_base_v5.blend")
    bpy.ops.wm.open_mainfile(filepath=str(s / "condessa_base_v4.blend"))
    comum.garantir_addon(s)
    alvo = aj.Alvo(s / "alvo")
    arm = bpy.data.objects["Condessa"]
    fam = familia_cabeca(arm)
    d = comum.dir_renders(s, "b1-base", args.v)
    tmp = d / "tmp"
    tmp.mkdir(exist_ok=True)
    corpo = bpy.data.objects["corpo.base"]
    originais = [sl.material for sl in corpo.material_slots]
    aj.material_neutro(arm)
    collant = [sl.material for sl in corpo.material_slots]
    for sl, m in zip(corpo.material_slots, originais, strict=True):
        sl.material = m
    render.pose_braco(arm, 45.0)
    z0, z1 = render.altura(aj.malhas(arm))
    hm = z1 - z0
    render.montar_cena(z0, z1)
    prender_luzes()
    bpy.context.scene.render.film_transparent = True
    bpy.data.objects["Rotulo"].hide_render = True
    gc = alvo.info["corpo"]["guias"]
    escala, zc = hm * 1.15, hm / 2

    def i_de_z(z, zc_=zc, esc=escala):
        return R / 2 - (z - zc_) / esc * R

    def z_de_i(i):
        return zc - (i - R / 2) / R * escala

    q_corpo = {"i_topo": i_de_z(hm), "i_ref": i_de_z(0.0), "t_topo": gc[0], "t_ref": gc[-1]}

    def medir(vista, nome):
        aj.camera(vista, zc, escala)
        px, m = aj.mascara_render(tmp / f"{nome}.png")
        return px, m, aj.quadro_alvo(alvo, "corpo", vista, m, q_corpo)

    if args.teste_mao:
        abrir_maos(arm, args.giro, args.leque, args.polegar)
        h = arm.matrix_world @ arm.pose.bones["hand.L"].head
        for vista in ("frente", "lado"):
            aj.camera(vista, h.z, 0.35)
            cam = bpy.context.scene.camera
            cam.location.x += h.x if vista == "frente" else 0
            render.render_png(d / f"teste_mao_{vista}_{int(args.polegar)}.png")
        return

    # 1. mãos abertas + braços medidos (v5) + escala da mão, pose assada
    abrir_maos(arm, args.giro, args.leque, args.polegar)
    for passo in range(3):
        _, m, t = medir("frente", f"braco{passo}")
        mm, mt = aj.marcos(m), aj.marcos(t)
        for lado, sl in ((-1, "R"), (1, "L")):
            pb = arm.pose.bones[f"upper_arm.{sl}"]
            h = arm.matrix_world @ pb.head
            om = (i_de_z(h.z), R / 2 + h.x / escala * R)
            pm, pt = aj.ponta_braco(m, mm, om, lado), aj.ponta_braco(t, mt, om, lado)
            vm, vt = (pm[1] - om[1], -(pm[0] - om[0])), (pt[1] - om[1], -(pt[0] - om[0]))
            theta = math.atan2(vm[1], vm[0]) - math.atan2(vt[1], vt[0])
            k = math.hypot(*vt) / math.hypot(*vm)
            print(f"b1v6: braço {sl} passo {passo}: giro {math.degrees(theta):+.1f}°, comprimento ×{k:.3f}")
            rest = pb.bone.matrix_local.to_3x3()
            giro = (rest.inverted() @ Matrix.Rotation(theta, 3, "Y") @ rest).to_quaternion()
            pb.rotation_quaternion = giro @ pb.rotation_quaternion
            pb.scale = (1.0, pb.scale[1] * k, 1.0)
            bpy.context.view_layer.update()
    notas = {}
    for k in (1.0, 1.15, 1.3, 1.45):
        for sl in "LR":
            arm.pose.bones[f"hand.{sl}"].scale = (k, k, k)
        bpy.context.view_layer.update()
        notas[k] = aj.iou(*medir("frente", f"mao_x{k}")[1:])
    k = max(notas, key=notas.get)
    print("b1v6: escala da mão (IoU frente):", notas, "->", k)
    for sl in "LR":
        arm.pose.bones[f"hand.{sl}"].scale = (k, k, k)
    bpy.context.view_layer.update()
    aj.assar_pose(arm)

    # 2. alturas por marcos (v5)
    _, m, t = medir("frente", "alturas")
    mm, mt = aj.marcos(m), aj.marcos(t)
    aj.mapa_z(arm, [0.0, z_de_i(mm["virilha"]), z_de_i(mm["pescoco"]), hm],
              [0.0, z_de_i(mt["virilha"]), z_de_i(mt["pescoco"]), hm])
    z_pesc = (arm.matrix_world @ arm.data.bones["spine.004"].head_local).z
    zq_m = queixo_z(z_pesc)
    wh = {o.name: peso_cabeca(o, z_pesc, zq_m) for o in aj.malhas(arm)}
    print(f"b1v6: peso da cabeça: 0 em z {z_pesc:.4f} (base do pescoço) -> 1 em z {zq_m:.4f} (queixo)")

    # 3. cabeça pela ficha 19 — só transformações suaves e globais, pesadas por wh
    gh = alvo.info["cabeca"]["guias"]  # topo, sobrancelha, queixo, base do pescoço, chão
    zq_t = hm * (gc[-1] - gc[1]) / (gc[-1] - gc[0])  # queixo-alvo
    zb = zq_t - (hm - zq_t) * (gh[3] - gh[2]) / (gh[2] - gh[0])
    esc_c, zc_c = (hm - zb) * 1.3, (hm + zb) / 2
    q_cab = {"i_topo": i_de_z(hm, zc_c, esc_c), "i_ref": i_de_z(zq_t, zc_c, esc_c),
             "t_topo": gh[0], "t_ref": gh[2], "corte": int(i_de_z(zb, zc_c, esc_c))}
    fr_olho = (alvo.info["cabeca"]["vistas"]["frente"]["olho"] - gh[0]) / (gh[2] - gh[0])
    hc = hm - zq_t
    p, w = pontos_cabeca(wh)
    yc = float(np.mean(p[w > 0.99, 1]))  # centro da cabeça em y

    def z_olho():
        b = arm.data.bones["Eye L"]
        return (arm.matrix_world @ b.head_local).z

    # (a) elevação gaussiana larga (σ = 0,25 da cabeça) centrada no rosto, até o olho cair na fração-alvo
    t_olho = (hm - z_olho()) / (hm - zq_m)
    a = (t_olho - fr_olho) * (hm - zq_m)
    zg = hm - 0.62 * (hm - zq_m)
    sig = 0.25 * (hm - zq_m)
    print(f"b1v6: olho t {t_olho:.3f} -> {fr_olho:.3f}, elevação {a:+.4f}")
    g_olho = math.exp(-(((z_olho() - zg) / sig) ** 2))

    a /= max(g_olho, 1e-3)

    def f_eleva(p, wb, w, a=a):
        q = p.copy()
        q[:, 2] += w * a * np.exp(-(((p[:, 2] - zg) / sig) ** 2))
        return q

    deformar(arm, f_eleva, wh, fam, True)
    # (b) z com o topo fixo até o queixo-alvo
    zq_m = queixo_z(z_pesc)
    sz = (hm - zq_t) / (hm - zq_m)
    print(f"b1v6: queixo {zq_m:.4f} -> {zq_t:.4f} (sz {sz:.3f})")

    def f_z(p, wb, w, sz=sz):
        q = p.copy()
        q[:, 2] = p[:, 2] + w * ((hm + sz * (p[:, 2] - hm)) - p[:, 2])
        return q

    deformar(arm, f_z, wh, fam, True)
    # (c) orelhas: escala uniforme em torno do centro + subida até o centro-alvo, falloff suave
    p, w = pontos_cabeca(wh)
    for lado in (1, -1):
        ponta = (w > 0.99) & (p[:, 0] * lado > np.percentile(np.abs(p[w > 0.99, 0]), 99.0))
        ponta &= p[:, 2] < hm - 0.4 * hc
        c = p[ponta].mean(axis=0)
        for _ in range(3):  # centro da orelha inteira: vértices laterais a até 0,13·hc do centro
            orelha = p[(w > 0.99) & (np.linalg.norm(p - c, axis=1) < 0.13 * hc) & (p[:, 0] * lado > 0.12)]
            c = orelha.mean(axis=0)
        r_in = float(np.percentile(np.linalg.norm(orelha - c, axis=1), 90))
        r_out = 2.0 * r_in
        dz = (hm - ORELHA_T * hc) - c[2]
        print(f"b1v6: orelha {lado:+d}: {len(orelha)} vértices, centro {np.round(c, 3)}, "
              f"raio {r_in:.3f}/{r_out:.3f}, sobe {dz:+.4f}, escala {args.orelha}")

        def f_or(p, wb, w, c=c, r_in=r_in, r_out=r_out, dz=dz):
            # a orelha inteira (d < r_in) escala e sobe rígida; o entorno mistura com smoothstep até r_out
            t = np.clip((r_out - np.linalg.norm(p - c, axis=1)) / (r_out - r_in), 0, 1)
            fo = (t * t * (3 - 2 * t)) * w
            novo = c + args.orelha * (p - c) + np.array([0, 0, dz])
            return p + fo[:, None] * (novo - p)

        deformar(arm, f_or, wh, fam, True)

    # (d) escalas x/y da cabeça inteira + alargamento gaussiano baixo (bochecha/queixo), 3 passadas
    def medir_cab(vista, nome):
        aj.camera(vista, zc_c, esc_c)
        px, m = aj.mascara_render(tmp / f"{nome}.png")
        m[q_cab["corte"]:] = False
        return px, m, aj.quadro_alvo(alvo, "cabeca", vista, m, q_cab)

    it, ir = q_cab["i_topo"], q_cab["i_ref"]

    def linhas(t0, t1):
        return it + t0 * (ir - it), it + t1 * (ir - it)

    for k in range(3):
        _, m, t = medir_cab("frente", f"cab{k}_frente")
        sx = faixa(t, *linhas(0.08, 0.42)) / faixa(m, *linhas(0.08, 0.42))
        _, m2, t2 = medir_cab("lado", f"cab{k}_lado")
        sy = faixa(t2, *linhas(0.08, 0.6)) / faixa(m2, *linhas(0.08, 0.6))
        print(f"b1v6: cabeça passo {k}: IoU frente {aj.iou(m, t):.4f} lado {aj.iou(m2, t2):.4f}; "
              f"sx {sx:.3f} sy {sy:.3f}")

        def f_xy(p, wb, w, sx=sx, sy=sy):
            q = p.copy()
            q[:, 0] = p[:, 0] + w * (sx - 1) * p[:, 0]
            q[:, 1] = p[:, 1] + w * (sy - 1) * (p[:, 1] - yc)
            return q

        deformar(arm, f_xy, wh, fam, True)
        _, m, t = medir_cab("frente", f"cab{k}_bochecha")
        b = faixa(t, *linhas(0.84, 0.95)) / faixa(m, *linhas(0.84, 0.95)) - 1
        zb_ = hm - 0.9 * hc
        print(f"b1v6: bochecha/queixo passo {k}: alargamento {b:+.3f}")

        def f_boch(p, wb, w, b=b, zb_=zb_):
            q = p.copy()
            q[:, 0] = p[:, 0] * (1 + w * b * np.exp(-(((p[:, 2] - zb_) / (0.3 * hc)) ** 2)))
            return q

        deformar(arm, f_boch, wh, fam, True)

    # 4. corpo por fatias (v5), peso 1 − wh: o rosto não é fatiado
    for k in range(args.iter):
        for vista in ("frente", "lado"):
            _, m, t = medir(vista, f"it{k}_{vista}")
            print(f"b1v6: it {k} {vista} IoU {aj.iou(m, t):.4f}")
            dpx = aj.campo(m, t)
            u = np.array(aj.VISTAS[vista][1], dtype=float)
            kk = escala / R

            punhos = {sl: np.array(arm.matrix_world @ arm.data.bones[f"hand.{sl}"].head_local) for sl in "LR"}

            def f_fat(p, wb, w, dpx=dpx, u=u, kk=kk, vista=vista, punhos=punhos):
                def mv(q):
                    return aj.amostrar(dpx, R / 2 - (q[:, 2] - zc) / kk, R / 2 + (q @ u) / kk) * kk

                pu = np.where((p[:, 0] > 0)[:, None], punhos["L"], punhos["R"])
                wm = _WM["w"]
                mov = ((1 - wm) * mv(p) + wm * mv(pu)) * (1 - w)  # mão rígida: Δ do punho
                if vista == "lado":
                    mov = mov * (1 - wb)
                return p + mov[:, None] * u

            deformar(arm, f_fat, wh, fam, False)

    # 5. folha
    def com_collant(fn):
        for sl, mt in zip(corpo.material_slots, collant, strict=True):
            sl.material = mt
        r = fn()
        for sl, mt in zip(corpo.material_slots, originais, strict=True):
            sl.material = mt
        return r

    linhas_f, final = [], {}
    for vista in ("frente", "lado"):
        px, m, _ = medir(vista, f"final_{vista}")
        t, rgb = aj.quadro_alvo(alvo, "corpo", vista, m, q_corpo, cor=True)
        final[f"corpo {vista}"] = aj.iou(m, t)
        pc = com_collant(lambda vista=vista: medir(vista, f"collant_{vista}")[0])
        linhas_f.append([*aj.paineis(px, m, t, rgb), aj.sobre_fundo(pc)])
    li = []
    for vista in ("costas", "tres_quartos"):
        px, m, _ = medir(vista, f"final_{vista}")
        t, rgb = aj.quadro_alvo(alvo, "corpo", vista, m, q_corpo, cor=True)
        final[f"corpo {vista} (só referência)"] = aj.iou(m, t)
        li += [aj.sobre_fundo(px), rgb]
    linhas_f.append(li)
    li = []
    for vista in ("frente", "lado", "tres_quartos"):
        px, m, _ = medir_cab(vista, f"final_cab_{vista}")
        t, rgb = aj.quadro_alvo(alvo, "cabeca", vista, m, q_cab, cor=True)
        final[f"cabeça {vista}" + (" (só referência)" if vista == "tres_quartos" else "")] = aj.iou(m, t)
        li += [aj.sobre_fundo(px), rgb]
        render._salvar(np.concatenate([aj.sobre_fundo(px), np.ones((R, R, 1), np.float32)], axis=2),
                       d / f"close_{vista}.png")
    linhas_f.append(li)
    aj.montar_folha(linhas_f, d / "folha.png")
    for k, v in final.items():
        print(f"b1v6: IoU final {k}: {v:.4f}")
    (d / "iou.json").write_text(json.dumps(final, indent=1), encoding="utf-8")
    render.pose_braco(arm, 0.0)
    bpy.ops.wm.save_as_mainfile(filepath=str(s / "condessa_base.blend"))


if __name__ == "__main__":
    main()

"""Folha de renders das etapas B (spec §9): frente, 3/4, lado e costas + closes da etapa.

Usado pelos scripts de etapa (``b1_base.py`` chama ``folha``). Também roda sozinho sobre um .blend:

    ~/.local/opt/blender-5.2.3/blender -b --factory-startup \\
        --python tools/condessa_pet/blender/render.py -- \\
        --saida <dir> --blend <dir>/condessa_base.blend --etapa b1-base [--v N]

Regras fixas: Eevee, painéis de 1024², fundo #2A2A30, luz de 3 pontos presa à câmera (o modelo gira,
a câmera e as luzes não), câmera ortográfica com a mesma escala em todas as vistas. A folha é 3×3:
render, ficha 04 na mesma escala e contorno do render (3 px) sobre a ficha, para frente e lado; depois
3/4, costas e o rosto ao lado do rosto da ficha 01. ``medir`` dá as larguras de frente em ``MEDIDAS``.
"""

from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comum  # noqa: E402

LADO = 1024
FUNDO = (0x2A, 0x2A, 0x30)
REPO = Path(__file__).resolve().parents[3]
FICHA = REPO / "concepts/condessa-pet/04-roupa-padrao-vistas.jpg"

# O VRM/modelo olha para -Y e a câmera fica em -Y. Na ficha, lado e 3/4 olham para a esquerda da imagem.
VISTAS = (("FRENTE", 0.0), ("3/4", -35.0), ("LADO", -90.0), ("COSTAS", 180.0))

# Ficha 04 (1200×896), faixa da opção 2: recorte de 300 px de largura centrado em cada figura.
FICHA_CENTRO_X = {"FRENTE": 160, "LADO": 450}  # centro da figura na ficha, em px
FICHA_Y0, FICHA_Y1 = 30, 457
FICHA_CRANIO, FICHA_CHAO = 55, 447  # topo do crânio (sem o volume do cabelo) e chão, em px da ficha
COR_SILHUETA = np.array([0.95, 0.35, 0.55])
ANGULO_BRACO = 20.0  # o descanso do base já é A ~25°; +20° dá a pose A ~45° da ficha
CABECA = "Head"
FICHA01 = REPO / "concepts/condessa-pet/01-roupa-padrao-ficha.png"
FICHA01_ROSTO = (464, 140, 744, 420)  # x0, y0, x1, y1 do rosto da opção 2 na ficha 01 (1312×1199)
# Larguras de frente medidas à mão na ficha 04 (opção 2), em px da ficha, só pele/meias visíveis ou o
# corpo estimado sob a roupa: (nome, linha y, largura alvo, raio em px em volta do meio ou 0 = tudo).
MEDIDAS = (
    ("crânio (testa)", 115, 98.0, 0),
    ("cabeça (olhos, c/ orelhas)", 150, 98.0, 0),
    ("ombro", 205, 70.0, 45),
    ("cintura", 237, 55.0, 40),
    ("coxas (externo)", 320, 66.0, 45),
    ("joelhos (externo)", 360, 58.0, 45),
)


def pose_braco(arm: bpy.types.Object, graus: float) -> None:
    """Gira os braços (só na pose) em torno do eixo frente-trás; 0 volta à pose de descanso."""
    from mathutils import Matrix

    hb = arm.data.vrm_addon_extension.vrm1.humanoid.human_bones
    for lado, sinal in (("left", 1.0), ("right", -1.0)):
        nome = getattr(hb, f"{lado}_upper_arm").node.bone_name
        if not nome:
            continue
        pb = arm.pose.bones[nome]
        rest = pb.bone.matrix_local
        giro = Matrix.Rotation(math.radians(sinal * graus), 4, "Y")
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (rest.inverted() @ giro @ rest).to_quaternion()
    bpy.context.view_layer.update()


def _srgb_para_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def visiveis() -> list[bpy.types.Object]:
    return [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]


def altura(objs: list[bpy.types.Object]) -> tuple[float, float]:
    """(z mínimo, z máximo) das malhas avaliadas (com modificadores e pose)."""
    dg = bpy.context.evaluated_depsgraph_get()
    zs = []
    for o in objs:
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        co = np.empty(len(m.vertices) * 3)
        m.vertices.foreach_get("co", co)
        pts = co.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world.translation)
        zs += [pts[:, 2].min(), pts[:, 2].max()]
        ev.to_mesh_clear()
    return min(zs), max(zs)


def montar_cena(z0: float, z1: float) -> tuple[bpy.types.Object, float, float]:
    """Câmera, luzes, mundo e rótulo. A figura (chão→crânio) ocupa a mesma fração que na ficha."""
    cena = bpy.context.scene
    motores = {e.identifier for e in cena.render.bl_rna.properties["engine"].enum_items}
    cena.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in motores else "BLENDER_EEVEE_NEXT"
    cena.view_settings.view_transform = "Standard"
    cena.render.resolution_x = cena.render.resolution_y = LADO
    cena.render.resolution_percentage = 100
    cena.render.image_settings.media_type = "IMAGE"
    cena.render.image_settings.file_format = "PNG"
    cena.render.image_settings.color_mode = "RGBA"

    mundo = bpy.data.worlds.new("FundoFolha")
    mundo.use_nodes = True
    bg = mundo.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*(_srgb_para_linear(c / 255) for c in FUNDO), 1.0)
    bg.inputs["Strength"].default_value = 1.0
    cena.world = mundo
    for luz in [o for o in bpy.data.objects if o.type in {"LIGHT", "CAMERA"}]:
        bpy.data.objects.remove(luz)

    corte = FICHA_Y1 - FICHA_Y0
    escala = (z1 - z0) * corte / (FICHA_CHAO - FICHA_CRANIO)
    centro_z = z0 + escala * (0.5 - (FICHA_Y1 - FICHA_CHAO) / corte)
    cam = bpy.data.objects.new("CameraFolha", bpy.data.cameras.new("CameraFolha"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = escala
    cam.location = (0.0, -20.0, centro_z)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)
    cena.collection.objects.link(cam)
    cena.camera = cam

    # Luz de 3 pontos (sóis, não dependem da escala):
    # chave à esquerda e alta, preenchimento à direita, recorte atrás.
    for nome, energia, rot in (
        ("Chave", 3.0, (55, 0, -35)),
        ("Preenchimento", 1.2, (70, 0, 40)),
        ("Recorte", 2.5, (-60, 0, 160)),
    ):
        luz = bpy.data.objects.new(nome, bpy.data.lights.new(nome, "SUN"))
        luz.data.energy = energia
        luz.data.angle = math.radians(10)
        luz.rotation_euler = tuple(math.radians(a) for a in rot)
        cena.collection.objects.link(luz)

    rotulo = bpy.data.objects.new("Rotulo", bpy.data.curves.new("Rotulo", "FONT"))
    rotulo.data.size = escala * 0.045
    mat = bpy.data.materials.new("Rotulo")
    mat.use_nodes = True
    nos = mat.node_tree.nodes
    nos.clear()
    em = nos.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.9, 0.9, 0.9, 1.0)
    saida_no = nos.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(em.outputs[0], saida_no.inputs[0])
    rotulo.data.materials.append(mat)
    rotulo.parent = cam
    rotulo.location = (-escala * 0.47, escala * 0.43, -1.0)
    cena.collection.objects.link(rotulo)
    return rotulo, escala, centro_z


def render_png(caminho: Path) -> np.ndarray:
    """Renderiza e devolve RGBA float (linha 0 = topo da imagem)."""
    bpy.context.scene.render.filepath = str(caminho)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(caminho))
    px = np.array(img.pixels[:], dtype=np.float32).reshape(LADO, LADO, 4)[::-1]
    bpy.data.images.remove(img)
    return px


def ficha_painel(vista: str) -> np.ndarray:
    """A vista da ficha 04 (opção 2) num painel 1024², na mesma escala da câmera."""
    img = bpy.data.images.load(str(FICHA))
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    x0 = FICHA_CENTRO_X[vista] - w // 8
    corte = px[FICHA_Y0:FICHA_Y1, x0 : x0 + w // 4]
    escala = LADO / corte.shape[0]
    nw = round(corte.shape[1] * escala)
    ys = (np.arange(LADO) / escala).astype(int).clip(0, corte.shape[0] - 1)
    xs = (np.arange(nw) / escala).astype(int).clip(0, corte.shape[1] - 1)
    painel = np.ones((LADO, LADO, 4), dtype=np.float32)
    painel[..., :3] = np.array(FUNDO) / 255
    x = (LADO - nw) // 2
    painel[:, x : x + nw] = corte[ys][:, xs]
    return painel


def girar(arm: bpy.types.Object, graus: float) -> None:
    arm.rotation_mode = "XYZ"
    arm.rotation_euler = (0.0, 0.0, math.radians(graus))
    bpy.context.view_layer.update()


def _ler(caminho: Path) -> np.ndarray:
    img = bpy.data.images.load(str(caminho))
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return px


def _redimensionar(px: np.ndarray, h: int, w: int) -> np.ndarray:
    ys = (np.arange(h) * px.shape[0] / h).astype(int)
    xs = (np.arange(w) * px.shape[1] / w).astype(int)
    return px[ys][:, xs]


def contorno(mascara: np.ndarray, espessura: int = 3) -> np.ndarray:
    """Borda da máscara (booleana) com ``espessura`` px, sem preenchimento."""
    m = mascara
    dentro = m.copy()
    for eixo, passo in ((0, 1), (0, -1), (1, 1), (1, -1)):
        dentro &= np.roll(m, passo, axis=eixo)
    borda = m & ~dentro
    for _ in range(espessura // 2):
        b = borda.copy()
        for eixo, passo in ((0, 1), (0, -1), (1, 1), (1, -1)):
            b |= np.roll(borda, passo, axis=eixo)
        borda = b
    return borda


def medir(mascara: np.ndarray) -> list[tuple[str, float, float, float]]:
    """Larguras do render (em px da ficha) nas linhas de ``MEDIDAS``: (nome, render, ficha, erro %)."""
    px_ficha = (FICHA_Y1 - FICHA_Y0) / LADO
    centro = LADO // 2
    linhas = []
    for nome, y, alvo, perto in MEDIDAS:
        r = round((y - FICHA_Y0) / px_ficha)
        cols = np.flatnonzero(mascara[r])
        if perto:  # só o que está perto do meio (tira mãos e braços)
            cols = cols[np.abs(cols - centro) < perto / px_ficha]
        largura = (cols.max() - cols.min() + 1) * px_ficha if cols.size else 0.0
        linhas.append((nome, largura, alvo, 100 * (largura - alvo) / alvo))
    return linhas


def folha(saida_dir: Path, arm: bpy.types.Object, etapa: str) -> tuple[Path, list]:
    """Gera ``folha.png`` (3×3) e os painéis soltos. Devolve (folha, medidas da frente).

    Linhas 1 e 2 (frente, lado): render | ficha 04 na mesma escala | contorno do render sobre a ficha.
    Linha 3: 3/4 | costas | rosto do render ao lado do rosto da ficha 01.
    """
    cena = bpy.context.scene
    girar(arm, 0.0)
    pose_braco(arm, ANGULO_BRACO)
    z0, z1 = altura(visiveis())
    rotulo, escala, centro_z = montar_cena(z0, z1)
    cam = cena.camera
    p: dict[str, np.ndarray] = {}
    mascaras = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for nome, graus in VISTAS:
            girar(arm, graus)
            rotulo.data.body = f"{etapa.upper()}  {nome}"
            p[nome] = render_png(tmp / "v.png")
        # Máscaras de frente e lado: fundo transparente, sem rótulo.
        cena.render.film_transparent = True
        rotulo.hide_render = True
        for nome in ("FRENTE", "LADO"):
            girar(arm, dict(VISTAS)[nome])
            mascaras[nome] = render_png(tmp / "m.png")[..., 3] > 0.5
        cena.render.film_transparent = False
        # Close do rosto: mesma câmera, mais perto da cabeça.
        girar(arm, 0.0)
        z_pescoco = (arm.matrix_world @ arm.data.bones[CABECA].head_local).z
        cam.data.ortho_scale = (z1 - z_pescoco) * 1.25
        cam.location.z = (z1 + z_pescoco) / 2
        rosto = render_png(tmp / "r.png")
        cam.data.ortho_scale, cam.location.z = escala, centro_z
        rotulo.hide_render = False
    girar(arm, 0.0)
    pose_braco(arm, 0.0)

    for nome in ("FRENTE", "LADO"):
        f = ficha_painel(nome)
        p[f"FICHA {nome}"] = f.copy()
        borda = contorno(mascaras[nome])
        f[borda, :3] = COR_SILHUETA
        p[f"CONTORNO {nome}"] = f
    f01 = _ler(FICHA01)
    x0, y0, x1, y1 = FICHA01_ROSTO
    painel = np.ones((LADO, LADO, 4), dtype=np.float32)
    painel[..., :3] = np.array(FUNDO) / 255
    meio = LADO // 2
    painel[LADO // 4 : LADO // 4 + meio, :meio] = _redimensionar(rosto, meio, meio)
    painel[LADO // 4 : LADO // 4 + meio, meio:] = _redimensionar(f01[y0:y1, x0:x1], meio, meio)
    p["ROSTO"] = painel
    for nome, px in p.items():
        _salvar(px, saida_dir / f"{nome.replace('/', '-').replace(' ', '-').lower()}.png")
    grade = [
        ["FRENTE", "FICHA FRENTE", "CONTORNO FRENTE"],
        ["LADO", "FICHA LADO", "CONTORNO LADO"],
        ["3/4", "COSTAS", "ROSTO"],
    ]
    caminho = saida_dir / "folha.png"
    _salvar(
        np.concatenate([np.concatenate([p[n] for n in linha], axis=1) for linha in grade], axis=0), caminho
    )
    return caminho, medir(mascaras["FRENTE"])


def _salvar(px: np.ndarray, caminho: Path) -> None:
    h, w = px.shape[:2]
    img = bpy.data.images.new(caminho.stem, width=w, height=h, alpha=True)
    img.pixels = np.ascontiguousarray(px[::-1]).ravel()
    img.filepath_raw = str(caminho)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def main() -> None:
    def extra(p):
        p.add_argument("--blend", type=Path, required=True)
        p.add_argument("--etapa", default="b1-base")

    args = comum.argumentos("render.py", extra)
    comum.preparar(args.saida)
    bpy.ops.wm.open_mainfile(filepath=str(args.blend.expanduser()))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    caminho, medidas = folha(comum.dir_renders(args.saida, args.etapa, args.v), arm, args.etapa)
    print("render: folha", caminho)
    for nome, r, f, e in medidas:
        print(f"render: {nome}: render {r:.0f} px, ficha {f:.0f} px, erro {e:+.0f}%")


if __name__ == "__main__":
    main()

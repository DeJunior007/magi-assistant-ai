"""Folha de renders das etapas B (spec §9): frente, 3/4, lado e costas + closes da etapa.

Usado pelos scripts de etapa (``b1_base.py`` chama ``folha``). Também roda sozinho sobre um .blend:

    ~/.local/opt/blender-5.2.3/blender -b --factory-startup \\
        --python tools/condessa_pet/blender/render.py -- \\
        --saida <dir> --blend <dir>/condessa_base.blend --etapa b1-base [--v N]

Regras fixas: Eevee, painéis de 1024², fundo #2A2A30, luz de 3 pontos presa à câmera (o modelo gira,
a câmera e as luzes não), câmera ortográfica com a mesma escala em todas as vistas. A folha é 2×3 com
rótulo em cada painel. Os closes de silhueta põem a silhueta do modelo (50% de opacidade) sobre a
vista correspondente da ficha 04, com o chão e o topo do crânio alinhados.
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
ANGULO_BRACO = 65.0  # nas silhuetas o braço desce da pose de descanso para a pose A da ficha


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


def folha(saida_dir: Path, arm: bpy.types.Object, etapa: str) -> Path:
    """Gera ``folha.png`` (2×3) e os painéis soltos em ``saida_dir``. Devolve o caminho da folha."""
    cena = bpy.context.scene
    girar(arm, 0.0)
    z0, z1 = altura(visiveis())
    rotulo, _escala, _cz = montar_cena(z0, z1)
    malhas = visiveis()
    paineis: dict[str, np.ndarray] = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cena.render.film_transparent = False
        for nome, graus in VISTAS:
            girar(arm, graus)
            rotulo.data.body = f"{etapa.upper()}  {nome}"
            paineis[nome] = render_png(tmp / "v.png")
        # Silhuetas: material de emissão chapado, fundo transparente → alfa vira máscara.
        cena.render.film_transparent = True
        rotulo.hide_render = True
        cena.view_layers[0].material_override = rotulo.data.materials[0]
        mascaras = {}
        pose_braco(arm, ANGULO_BRACO)
        for nome in ("FRENTE", "LADO"):
            girar(arm, dict(VISTAS)[nome])
            mascaras[nome] = render_png(tmp / "m.png")[..., 3:4]
        cena.view_layers[0].material_override = None
        pose_braco(arm, 0.0)
        # Rótulos dos closes: só o texto, com fundo transparente.
        for o in malhas:
            o.hide_render = True
        rotulo.hide_render = False
        textos = {}
        for nome in ("FRENTE", "LADO"):
            rotulo.data.body = f"SILHUETA {nome} x FICHA 04"
            textos[nome] = render_png(tmp / "t.png")
        for o in malhas:
            o.hide_render = False
    girar(arm, 0.0)
    for nome in ("FRENTE", "LADO"):
        base = ficha_painel(nome)
        a = 0.5 * mascaras[nome]
        base[..., :3] = base[..., :3] * (1 - a) + COR_SILHUETA * a
        t = textos[nome][..., 3:4]
        base[..., :3] = base[..., :3] * (1 - t) + textos[nome][..., :3] * t
        paineis[f"SILHUETA {nome}"] = base
        _salvar(paineis[f"SILHUETA {nome}"], saida_dir / f"silhueta-{nome.lower()}.png")
    for nome, _g in VISTAS:
        _salvar(paineis[nome], saida_dir / f"{nome.replace('/', '-').lower()}.png")
    linhas = [
        np.concatenate([paineis["FRENTE"], paineis["3/4"], paineis["LADO"]], axis=1),
        np.concatenate([paineis["COSTAS"], paineis["SILHUETA FRENTE"], paineis["SILHUETA LADO"]], axis=1),
    ]
    caminho = saida_dir / "folha.png"
    _salvar(np.concatenate(linhas, axis=0), caminho)
    return caminho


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
    print("render: folha", folha(comum.dir_renders(args.saida, args.etapa, args.v), arm, args.etapa))


if __name__ == "__main__":
    main()

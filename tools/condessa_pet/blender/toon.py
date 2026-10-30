"""Etapa 5 do roteiro: visual toon de uma peça (cor chapada da paleta, cel shading em 2 tons, contorno).

``aplicar_toon(obj, paleta)``:
 1. quantiza a textura base (Base Color) de cada material do Tripo para a cor da paleta mais
    próxima em CIE Lab; a imagem nova (``<imagem>_paleta``) fica empacotada no .blend e é lida com
    interpolação ``Closest``. Material sem textura vira a cor da paleta mais próxima da Base Color;
 2. troca cada material por um toon: Diffuse → Shader to RGB → ColorRamp constante (2 tons) que
    multiplica a cor quantizada → Emission (funciona no EEVEE do 5.2);
 3. contorno por casco invertido: Solidify (normais invertidas, para fora) com material preto e
    backface culling, depois do Armature.

Uso (Blender 5.2.3, numa CÓPIA do .blend):
    from toon import aplicar_toon, PALETA_CONDESSA
    aplicar_toon(bpy.data.objects["roupa"], PALETA_CONDESSA)
"""

from __future__ import annotations

import bpy
import numpy as np

# Ficha v1 (APROVACAO-2026-10-29.md) + pele + preto das meias.
PALETA_CONDESSA = ["#3B2A24", "#5A4036", "#4A7BD0", "#1E2A4A", "#F2F2F5", "#C98A2E", "#7A4A12",
                   "#F2DDD3", "#1A1A1F"]
SOMBRA = (0.62, 0.60, 0.74)  # tom da sombra que multiplica a cor (levemente azulado)


def hex_para_srgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def srgb_para_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_para_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def srgb_para_lab(c: np.ndarray) -> np.ndarray:
    lin = srgb_para_linear(np.asarray(c, dtype=np.float64))
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def mais_proxima(srgb: np.ndarray, paleta_srgb: np.ndarray, bloco: int = 1 << 20) -> np.ndarray:
    """Índice da cor da paleta mais próxima (distância em Lab) para cada linha de ``srgb``."""
    lab_p = srgb_para_lab(paleta_srgb)
    idx = np.empty(len(srgb), dtype=np.int64)
    for i in range(0, len(srgb), bloco):
        lab = srgb_para_lab(srgb[i:i + bloco])
        idx[i:i + bloco] = np.argmin(((lab[:, None, :] - lab_p[None]) ** 2).sum(-1), axis=1)
    return idx


def quantizar_imagem(img, paleta: list[str]):
    """Cópia empacotada de ``img`` com cada pixel trocado pela cor da paleta mais próxima."""
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    rgb = linear_para_srgb(px[:, :3]) if img.is_float else px[:, :3]
    pal = np.array([hex_para_srgb(c) for c in paleta])
    novo = np.empty_like(px)
    novo[:, :3] = pal[mais_proxima(rgb, pal)]
    novo[:, 3] = 1.0
    nome = img.name + "_paleta"
    velha = bpy.data.images.get(nome)
    if velha is not None:
        bpy.data.images.remove(velha)
    q = bpy.data.images.new(nome, w, h, alpha=False)
    q.colorspace_settings.name = "sRGB"
    q.pixels.foreach_set(novo.ravel())
    q.pack()
    return q


def _textura_base(mat):
    """Nó de imagem ligado ao Base Color do Principled (ou o primeiro nó de imagem), se houver."""
    if not mat or not mat.node_tree:
        return None, (0.8, 0.8, 0.8)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    cor = tuple(bsdf.inputs["Base Color"].default_value[:3]) if bsdf else (0.8, 0.8, 0.8)
    if bsdf and bsdf.inputs["Base Color"].is_linked:
        n = bsdf.inputs["Base Color"].links[0].from_node
        if n.type == "TEX_IMAGE" and n.image:
            return n, cor
    n = next((n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image
              and not n.image.name.upper().startswith(("ORM", "NORMAL"))), None)
    return n, cor


def material_toon(nome: str, paleta: list[str], imagem=None, cor_linear=(0.8, 0.8, 0.8),
                  limiar: float = 0.35, sombra=SOMBRA):
    mat = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    saida = nt.nodes.new("ShaderNodeOutputMaterial")
    difuso = nt.nodes.new("ShaderNodeBsdfDiffuse")
    para_rgb = nt.nodes.new("ShaderNodeShaderToRGB")
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    mistura = nt.nodes.new("ShaderNodeMix")
    emissao = nt.nodes.new("ShaderNodeEmission")
    rampa.color_ramp.interpolation = "CONSTANT"
    e0, e1 = rampa.color_ramp.elements
    e0.position, e0.color = 0.0, (*sombra, 1.0)
    e1.position, e1.color = limiar, (1.0, 1.0, 1.0, 1.0)
    mistura.data_type = "RGBA"
    mistura.blend_type = "MULTIPLY"
    mistura.inputs[0].default_value = 1.0
    nt.links.new(difuso.outputs[0], para_rgb.inputs[0])
    nt.links.new(para_rgb.outputs[0], rampa.inputs[0])
    if imagem is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = imagem
        tex.interpolation = "Closest"
        nt.links.new(tex.outputs[0], mistura.inputs[6])
    else:
        pal = np.array([hex_para_srgb(c) for c in paleta])
        srgb = pal[mais_proxima(linear_para_srgb(np.array([cor_linear])), pal)[0]]
        mistura.inputs[6].default_value = (*srgb_para_linear(srgb), 1.0)
    nt.links.new(rampa.outputs[0], mistura.inputs[7])
    nt.links.new(mistura.outputs[2], emissao.inputs[0])
    nt.links.new(emissao.outputs[0], saida.inputs[0])
    return mat


def material_contorno(nome: str = "toon.contorno", cor=(0.0, 0.0, 0.0)):
    mat = bpy.data.materials.get(nome) or bpy.data.materials.new(nome)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = (*cor, 1.0)
    nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    mat.use_backface_culling = True
    return mat


def aplicar_toon(obj, paleta: list[str] | None = None, espessura: float = 0.0025,
                 limiar: float = 0.35) -> list[str]:
    """Troca os materiais do objeto pelos toon da paleta e põe o contorno; devolve os nomes."""
    paleta = paleta or PALETA_CONDESSA
    nomes = []
    mats = obj.data.materials
    for i, mat in enumerate(list(mats)):
        if mat is not None and mat.name.startswith("toon."):
            nomes.append(mat.name)
            continue
        no, cor = _textura_base(mat)
        img = quantizar_imagem(no.image, paleta) if no is not None else None
        novo = material_toon(f"toon.{obj.name}.{i}", paleta, img, cor, limiar)
        mats[i] = novo
        nomes.append(novo.name)
    if not len(mats):
        mats.append(material_toon(f"toon.{obj.name}.0", paleta, None, (0.8, 0.8, 0.8), limiar))
    contorno = material_contorno()
    if contorno.name not in [m.name for m in mats if m]:
        mats.append(contorno)
    sol = obj.modifiers.get("contorno") or obj.modifiers.new("contorno", "SOLIDIFY")
    sol.thickness = espessura
    sol.offset = 1.0
    sol.use_flip_normals = True
    sol.use_rim = False
    sol.use_even_offset = False  # com offset uniforme, cantos agudos do Tripo viram espinhos
    sol.material_offset = len(mats) - 1  # índices acima do último caem no contorno
    return nomes

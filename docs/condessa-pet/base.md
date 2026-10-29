# Condessa pet — modelo-base e pipeline Blender (B1)

## Versões
- **Blender 5.2.3 LTS** (hash e13b728c6880), extraído de `~/Documentos/condessa-pet/blender/blender-5.2.3-linux-x64.tar.xz`
  em `~/.local/opt/blender-5.2.3/`, em modo portátil: a pasta `~/.local/opt/blender-5.2.3/portable/` é o
  diretório de usuário (o add-on fica lá, nunca em `~/.config/blender`). O `comum.py` recusa outra versão.
- **Add-on "VRM format"** (saturday06/VRM-Addon-for-Blender, MIT) **4.10.2**, do GitHub releases
  (`VRM_Addon_for_Blender-Extension-4_10_2.zip`, sha256 `228e622d…2e6db9`, fixados em `comum.py`).
  O `comum.py` baixa para `<saida>/cache/`, confere o sha256 e instala se faltar.

## Modelo-base (R1.2)
- **"Cute Anime Girl"** (`Cute Anime Girl.blend` + `Body.png`, `Clothes.png`, `Hair.png`), asset **comprado
  pelo Pedro** (Gumroad), **uso pessoal**. Fica em
  `~/.local/share/magi/condessa-pet/blender/ref-cute-anime-girl/` (original em `~/Documentos/condessa-pet/blender/`).
  **Nunca entra no repo** (público): nem o .blend, nem texturas, nem renders. O repo só tem os scripts.
- Já é chibi (~3 cabeças), toon com contorno (Solidify), malhas separadas, armature Rigify `metarig`
  (vira `Condessa`), shape keys de visemas e pálpebras.
- Plano B descartado: amostra `VRM1_Constraint_Twist_Sample.vrm` (pixiv, VRM Public License 1.0,
  `modification=allowModificationRedistribution`) de `github.com/vrm-c/vrm-specification/samples`; a pele
  do VRoid tem buracos sob a roupa, então exigiria refazer o tronco.

## Como rodar
```
~/.local/opt/blender-5.2.3/blender -b --factory-startup --python tools/condessa_pet/blender/b1_base.py -- \
    --saida ~/.local/share/magi/condessa-pet/blender --v N
```
Gera `<saida>/condessa_base.blend` e `<saida>/renders/b1-base-vN/` (`folha.png` 2×3, painéis soltos e
`LEIAME.txt`). `render.py` refaz só a folha de um .blend (`--blend … --etapa …`).

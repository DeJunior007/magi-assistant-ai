# Aprovação do Pedro — Condessa pet (2026-10-29)

Respostas dele às perguntas de `brainstorm.md`. **Este arquivo manda.**

| Pergunta | Decisão |
|---|---|
| Estilo | **Chibi 3D**, referência: "Frieren Chibi — Blender Character Creation" (https://adiidiin.gumroad.com/l/gpfjdu) |
| 2D ou 3D | **3D VRM** (estilo Capri) |
| Quem faz o modelo | **Claude, solo, por script no Blender** (`/usr/bin/blender` no PC; GPU AMD RX 9060 XT): parte de um modelo-base VRM de licença livre (ex.: amostras do VRoid, conferir licença), deixa chibi por script (cabeça maior, membros curtos), cabelo rosa e franja da Condessa, peças separadas (corpo base "bonecão zero", cabelo, roupas, rosto/feições), expressões (blendshapes), exporta VRM. O Pedro revisa por capturas renderizadas e pode melhorar texturas com IA/Krita. O código não pode depender do modelo: trocar o .vrm depois não muda código. |
| Arte atual 2D | só referência (meio corpo, camadas clonadas) |
| Spike de 1 dia da janela layer-shell no KDE Wayland | **Sim, antes de tudo** |
| Comportamentos do MVP | **andar pelas bordas / pendurar no topo / sentar no rodapé; arrastar e soltar (cai); modo jogo num canto por cima do jogo, calada até ser chamada; dançar com música** |
| Roupas no MVP | **2 roupas (padrão + pijama) + troca automática por contexto** (noite, jogo, datas) |
| Celular/TV | **já com o 3D no MVP do pet** (mesma página three-vrm em WebView) |
| Live2D, Inochi2D, DragonBones, Spine | fora |

**Blender:** usar o **Blender 5.2.3** que o Pedro baixou em `~/Downloads/blender-5.2.3-linux-x64.tar.xz`
(não o `/usr/bin/blender` do sistema). Na tarefa de modelagem: extrair em
`~/.local/opt/blender-5.2.3/` (sem sudo) e rodar headless (`blender -b --python …`).

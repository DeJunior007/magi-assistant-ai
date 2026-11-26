# Aprovação do Pedro — Condessa pet (2026-10-29)

Respostas dele às perguntas de `brainstorm.md`. **Este arquivo manda.**

> **2026-11-05: o 3D foi abandonado, ver "Mudança de rumo" no fim deste arquivo.** As decisões de 3D abaixo ficam só como histórico.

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

**Blender:** usar o **Blender 5.2.3** que o Pedro baixou em `~/Documentos/condessa-pet/blender/blender-5.2.3-linux-x64.tar.xz`
(não o `/usr/bin/blender` do sistema). Na tarefa de modelagem: extrair em
`~/.local/opt/blender-5.2.3/` (sem sudo) e rodar headless (`blender -b --python …`).

## Visual escolhido (concept art no GPT, 2026-10-29)
O Pedro gerou uma folha com 4 conceitos (A–D) e escolheu misturar:
- **Roupa do C:** maga moderna, capa curta azul-escura sobre vestido branco, botinhas.
- **Cabelo do B e do D:** castanho-escuro (#3B2A24, reflexos #5A4036), longo, franja reta, com a
  trança lateral do B e as mechas azuis por baixo do D. Falta escolher entre solto e
  maria-chiquinhas baixas.
- **Olhos:** a cor âmbar do B, desenhados como os da Arima Kana (Oshi no Ko): grandes,
  expressivos, íris em degradê com várias camadas de brilho e cílios marcados.
O concept final aprovado por ele vira a referência do modelo e das texturas.
- **Ficha v1** (a do Pedro, gerada no GPT): `concepts/condessa-pet/01-roupa-padrao-ficha.png` (cópia também em `~/.local/share/magi/condessa-pet/ref/`).
  Paleta: #3B2A24 #5A4036 #4A7BD0 #1E2A4A #F2F2F5 #C98A2E #7A4A12. Mantém as 2 presilhas
  escuras da Condessa atual e o dentinho no sorriso. A ficha completa das duas versões de cabelo foi cancelada: ficam valendo as fichas que já existem.
- **Pijama escolhido:** o **kigurumi de gato (B)** de `concepts/condessa-pet/02-pijamas-opcoes.png`.
  Macacão azul-marinho #1E2A4A com a barriga creme, capuz com orelhas de gato e uma carinha
  dourada #D6C78F, cordão com estrelinha, rabo, pés de pata com unhas douradas e mangas que
  cobrem as mãos.
- **Ficha completa do kigurumi:** `concepts/condessa-pet/03-pijama-kigurumi-completo.png`,
  aprovada. Tem o capuz levantado em 4 vistas, o capuz abaixado de frente e de costas, os
  detalhes (capuz, manga, pé por cima e por baixo, rabo) e 4 expressões de sono. As
  maria-chiquinhas saem pelos lados do capuz mesmo com ele levantado.
- **Monitor do pet:** o **secundário**.
- **Janela:** o spike (`spikes/condessa-pet/RESULTADO.md`) aprovou o layer-shell em overlay com WebEngineView transparente.
- **Arquivos do Pedro (fora do repo):** `~/Documentos/condessa-pet/`, com as subpastas:
  - `conceitos-gpt/`: as fichas e imagens originais do GPT e do Gemini;
  - `referencias-arima/`;
  - `blender/`: o tarball do Blender 5.2.3 e o `Blend+File+++Texture.zip`.
  O `Blend+File+++Texture.zip` traz o modelo chibi "Cute Anime Girl", um asset comprado por ele
  e de **uso pessoal**. Ele vira a **base da modelagem** e foi extraído em
  `~/.local/share/magi/condessa-pet/blender/ref-cute-anime-girl/`. Nunca vai para o repo, que é
  público.

## Estilo de render (decisão do Pedro, 2026-10-30)
- **Formas 3D sem textura detalhada**, como em *Guerreiras do K-Pop* (KPop Demon Hunters). A geometria
  vem do Tripo **sem textura** (20 créditos, não 30). Cada peça leva **cor chapada da paleta**, com
  sombreado toon (cel shading) e contorno.
- **Rosto em camadas 2D, "colagem":** olhos (íris, brilhos, cílios em `concepts/condessa-pet/10..17`),
  sobrancelhas e boca são planos/decalques sobre uma cabeça lisa. A **expressão é a troca de
  camada**: olho aberto, fechado, ^, piscadinha; bocas da fala e de humor. Nada de blendshape de rosto.
- **Peças separadas para trocar conforme o humor:** corpo, roupa padrão (uma peça), kigurumi (uma
  peça), cabelo solto e cabelo maria-chiquinhas.
- Imagens de entrada (frente e costas de cada peça) em
  `~/.local/share/magi/condessa-pet/blender/tripo-entrada/`.

## Mudança de rumo (decisão do Pedro, 2026-11-05)
- **O modelo 3D da Condessa foi abandonado.** No lugar entra um **pet 2D**. As linhas "Chibi 3D", "3D VRM", "Quem faz o modelo", "Celular/TV com three-vrm" e "Estilo de render" acima não valem mais.
- `design.md`, `spec.md`, `tasks.md` e `modelagem-roteiro.md` descrevem o 3D e estão **suspensos**. O pet 2D precisa de brainstorm e aprovação próprios antes de qualquer implementação.
- **Continua valendo como ponto de partida:** comportamentos do MVP, roupas (padrão + kigurumi com troca automática), monitor secundário, o visual escolhido (fichas e paleta), o rosto 2D em camadas e a janela layer-shell aprovada no spike. Cada um ainda será reconfirmado no brainstorm do 2D.
- **Arquivos:** ficaram `condessa_base.blend` (estado de 2026-10-30, com a blusa pela metade), o rosto 2D, as fichas e as imagens. As cópias intermediárias e o Blender 5.2.3 extraído foram para a Lixeira. O tarball continua em `~/Documentos/condessa-pet/blender/`.

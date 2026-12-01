# Retorno do Pedro nos protótipos — 2026-11-29

O resto da pasta de protótipos (01–28) está **aprovado**. Refazer (v2, a partir do 29):

| item | o que ele disse | o que vale |
|---|---|---|
| Cyberpunk 2077 (visor e drone) | genéricos demais, "cyberpunk" em vez de Cyberpunk 2077 | itens **reconhecíveis do jogo**: ópticos no estilo Kiroshi / visor no estilo da interface do jogo; drone no estilo dos drones do jogo (ex.: o "Bombus") |
| Edgerunners | "incorporar a Rebecca, com animações de glitch e efeitos inspirados no anime" | paleta e detalhes do Cyberpunk inspirados na Rebecca (vibrante); efeito **glitch** como magia do Cyberpunk; protótipo da Rebecca chibi como companheira, para ele escolher |
| Medalhão do Witcher | o maior ficou exagerado | **fica o tamanho original** (01); o 02b foi descartado |
| Witcher (olhos) | olhos de mutação | olhos de bruxo **adaptados ao formato e ao estilo dos olhos dela** (sem copiar os personagens) |
| Cachecol da Sonserina | cor errada | **verde vivo, lustroso, brilhante, com aparência de seda** (e prata) |
| Peça de LEGO | vermelho perto demais do cabelo | outra cor com contraste (amarelo ou azul) |
| RPG | "explorar efeitos de magia para ela também" | o RPG ganha efeito de magia próprio (runas, aura, gema brilhando) |
| Coruja | deveria ser a Edwiges | a coruja é a **Edwiges** (coruja-das-neves branca, olhos âmbar) |

Descartados (pasta `descartado/` da aprovação): 01 visor, 02b medalhão maior, 04 cachecol, 05 presilha,
17 drone, 19 coruja.

## Identidade visual (regra para os próximos acessórios)

- **Paleta por universo:** cada jogo/franquia pode ter paleta própria, inspirada na identidade dele.
- **Liberdade de cor:** a escolha considera a personalidade e a identidade dela **e** a temática do
  universo. Sem paleta fixa: as cores habituais dela, só algumas, ou combinações novas — desde que o
  resultado seja harmonioso e ela continue reconhecível.
- **Exceções de estilo:** Cyberpunk 2077 e The Witcher podem fugir um pouco do visual das outras
  referências. Cyberpunk: mais colorido e vibrante (Rebecca/Edgerunners) e glitch. Witcher: traços de
  bruxo (olhos de mutação) adaptados ao estilo dela.
- Itens de franquia são **reconhecíveis** do universo, não genéricos. A arte de IP (Rebecca, Edwiges,
  itens dos jogos) continua fora do repo público (I9).

## Decisões (2026-11-29, depois)

- D1–D12 aprovadas **pela recomendação** ("o resto perfeito, aprovado"), inclusive a D1: gêneros finos
  pela `appdetails` + **SteamSpy** (pública, só com o appid) + arquivo local de correções.
- **Capri** (Cyberpunk: Edgerunners 2) entra como **pet** do Cyberpunk, junto do drone Bombus: pequena
  como no anime, em pixel art, com o glitch dela (que também é a magia do Cyberpunk na Condessa). Fora do
  repo (IP).
- O Cyberpunk na Condessa é um **cosplay de cores da Rebecca** + o glitch da Capri (sem Rebecca chibi).
- Protótipos v2 usam a **referência real** de cada personagem/item junto com a da Condessa e citam o nome
  no prompt (Rebecca, Capri, Bombus, Edwiges, cachecol da Sonserina).

## Protótipos v2 (29–56), retorno de 2026-11-29 à noite

- **Aprovados:** o resto do v2. O **glitch da Capri** na Condessa (32) "ficou incrível".
- **Rebecca:** faltaram a **pele** e os **olhos** dela; no 3/4 voltou rosa. Fica decidido que os visuais
  de jogo que mudam cor (Rebecca, Witcher) são **recolor por material do sprite oficial** (`paleta.py`:
  pele, cabelo, casaco…), aplicado a todas as folhas — não geração no AI Studio. Rebecca: pele
  pálido-azulada, cabelo verde-menta, olhos dela, casaco azul-marinho com acabamento verde-neon.
  Primeiro a frente certinha; ela vira a referência das outras vistas.
- **Witcher:** o verde da roupa vira **marrom escuro** e o cabelo **branco/prata**, com os olhos de bruxo.
- **Pokémon (novo específico, ~100 h no emulador):** hoje só tem o pet (Pikachu). Ganha acessório:
  o **Pochita vira uma Pokébola** (o pingente da corrente) "e algo mais" (proposta: boné de treinador).
  Com isso a D3 muda: emulador com Pokémon → específico `pokemon` (não mais JRPG).

## v3 e escolhas (2026-11-29, noite)

- **Visuais por recolor (57–67) aprovados: "perfeitos"** — Rebecca (pele azulada, cabelo menta, olhos
  dela, casaco marinho com neon) e Witcher (marrom escuro, cabelo prata, olhos de bruxo, medalhão), e o
  glitch. Script fora do repo: `condessa-pet/pixel-art/visual_recolor.py`.
- **Presilha LEGO: azul** (48).
- **Magia do RPG (49–52):** fica como está, **só referência**; as animações de magia são feitas por código.
- **Pokémon:** o protótipo da Pokébola no lugar do Pochita + boné de treinador ainda vai ser gerado
  (ele não viu o boné ainda).

## Retorno da M1 e regra das animações (2026-11-30, manhã)

Depois de ver a magia da M1 (`scratch/condessa-acessorios/m1/magia-pokemon.gif`): "bem legal, mas":

- **A roupa e a Pokébola também têm de ter animação de aparecer**, não só o boné (hoje o casaco e a
  Pokébola trocam secos no começo da magia).
- A animação **pode ser um pouco mais lenta, com mais quadros**.
- **Tem de ter um "tcham" no final**, para ver que o item foi carregado.
- **Regra geral: toda e qualquer alteração na aparência dela tem animação para aparecer ou mudar** (peça,
  roupa/recolor, Pochita → Pokébola, e o que vier: Rebecca, Witcher, acessórios dos gêneros). Nada seco.
- **Os pets, por enquanto, chegam andando para a vista, como o Pikachu já faz.**

Antes disso, na mesma manhã: boné do 72 aprovado nas 4 vistas (das folhas só se aproveita o acessório; a
Condessa delas sai distorcida), Pokébola com o botão virado para baixo e à esquerda, cores da magia do
Pokémon = vermelho, branco e às vezes amarelo de choque. E o **retrabalho dos quadros** dela (correção de
cores para a roupa ficar coerente em todas as animações: bota × meia-calça, bordado do vestido; e quadros
que perdem acessório ou textura, a perna na escada) entra na fila, com a correção de cores como prioridade.


## Retorno do Witcher W1/W2 (2026-11-30, tarde)

Vendo o Witcher no HUD (W1 visual + W2 medalhão): **medalhão e animações aprovados** ("de resto medalhão
etc animações tá legal sim"). Pedidos:

- **Cores:** parte do cabelo ainda ficava rosa em algumas animações e havia bastante erro de cor sentada,
  "até a mão falha". → **RC1 do Witcher feito** (`2007d04`, prévia `A/92-witcher-cores-rc1.png`: mecha solta,
  sombra do cabelo, traço da mão, olho entreaberto).
- **"Colocar o lobo e o corvo, depois continua normal."** → **W4 feito** (`e2e43a3`) com folhas
  **provisórias** (as poses dos protótipos, o andar só balança; prévias `A/93`–`A/95`); as folhas finais do
  Nano Banana precisam do Chrome conectado.
- **A troca de roupa está muito rápida: a animação tem de durar uns 3 segundos.** → vale como **aprovação da
  M2** (design §5.1) com a entrada em **3,0 s** (a saída em 2,0 s).

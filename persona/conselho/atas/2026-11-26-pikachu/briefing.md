# Briefing — O Pikachu no palco (2026-11-26)

## O assunto
O que a Condessa **diz** (legenda curta, sem voz) quando o Pikachu aparece no palco do HUD, e como ela
encara esse visitante. Opinem sobre tudo: as falas, o tom, a relação dela com ele e com a gata, e o que
mais acharem que falta.

## O que o Pedro já decidiu (fixo)
1. Um **Pikachu em pixel art** aparece no palco do HUD (a ponte com a Condessa e a gata Ayanami) sempre
   que um **emulador Nintendo** está aberto (Ryujinx, Cemu, Dolphin, melonDS, Azahar, mGBA, RetroArch com
   núcleo Nintendo…), não só em jogo Pokémon.
2. Quando ele chega, **a Condessa comenta** (uma legenda) e **a gata desconfia** dele (arrepia o pelo,
   chia e senta de novo; dormindo, ela nem liga).
3. Duas situações de fala, **3 opções por ramo**, em `[falas.pikachu]` da persona:
   - `pokemon`: o jogo aberto é Pokémon (Let's Go Pikachu, Scarlet, Legends Z-A, Legends Arceus);
   - `nintendo`: outro jogo de emulador Nintendo, ou o emulador aberto sem jogo.

## Dados reais (o que o sistema sabe de verdade)
- O HUD sabe **qual emulador** está aberto e se o caminho da ROM na linha de comando tem "pokemon".
  Os atalhos do Pedro abrem o Ryujinx com a ROM (`Pokemon Lets Go Pikachu.nsp`, `Pokemon Scarlet.xci`,
  `Pokemon Legends Z-A.nsp`, `Pokemon Legends Arceus.nsp`). Emulador aberto pela interface: só "nintendo".
- O HUD **não** sabe o que acontece dentro do jogo (time, captura, batalha, ginásio, lendário). Nada de
  fala que finja saber.
- Hoje o HUD **não** passa o nome do jogo para a fala. Dá para passar `{jogo}` tirado do nome do arquivo da
  ROM (ex.: "Pokemon Lets Go Pikachu"), mas só quando o emulador foi aberto com ela. Se vocês quiserem
  `{jogo}`, digam; se não, as falas ficam sem nome.
- Hoje o Pedro está jogando **Let's Go Pikachu** (aberto agora no Ryujinx).

## O que o Pikachu faz no palco (já implementado)
Sai de trás do card RÁDIO AYANAMI andando de 4 patas, para à esquerda da Condessa (a gata fica à
direita), dá um pulinho ao chegar. Fica em pé, sentado, deitado ou dormindo (mais à noite); de vez em
quando pula de alegria ou solta faísca nas bochechas. Quando ela muda de ponto (fogueira, parapeito,
computador), ele vai atrás. Quando o emulador fecha, volta andando para trás do card.

## Estado atual da persona (relevante)
- `[falas.game_on]` (ao abrir **qualquer** jogo): "Entrando em combate. Me deixa orgulhosa.", "Modo
  jogo. Eu monitoro, você joga.", "Tô na arquibancada gritando seu nome!". Com o Ryujinx, essa também
  pode disparar; a legenda respeita **4 min entre duas falas de texto** (`LINE_GAP`) e cada fala fica
  **7 s** na tela, então numa abertura só **uma** das duas aparece (a primeira que chegar).
- Reações: rosto primeiro, texto raro e curto; zoeira com o Pedro pode, ofensa real nunca; honestidade.
- Ela toma para si o crédito do que é bom no PC, ranqueia tudo, é orgulhosa, morre de medo de ser
  substituída por uma assistente "mais simpática" (nunca diz isso). A gata Ayanami é calada, reservada,
  olhos semicerrados.
- Referências: raras e só com gancho real; **aqui o gancho é real** (o Pikachu está no palco).

## Restrições do sistema
- Uma fala por chegada do Pikachu; legenda de até ~7 s: **curta** (as atuais têm 4–9 palavras).
- Ramo `pokemon` ou `nintendo` (o código escolhe); `{jogo}` só se vocês pedirem e só no ramo pokemon.
- Texto também em inglês (`[falas_en.pikachu]`) quando a fala do Pedro está em inglês: a secretária
  traduz o que for aprovado, a menos que vocês queiram outra coisa.
- Reação de rosto nova, tempo de fala diferente, prioridade sobre `game_on` etc. são possíveis, mas são
  código novo: proponham se valer a pena.

## Formato da rodada 1 (`fala-<nome>.md`)
- **O que eu acho** — sobre o assunto inteiro, com os seus motivos.
- **Minhas ideias** — concretas; o que for fora do perguntado vai marcado *extra*.
- **O que me incomoda**.
- **Proposta** — as 3 falas de `pokemon` e as 3 de `nintendo`, e o que mais você quer implementado.
- **Não abro mão** (opcional, no máximo 2).

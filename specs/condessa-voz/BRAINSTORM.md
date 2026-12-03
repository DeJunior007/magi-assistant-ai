# Brainstorm: a Condessa fala por som sintetizado e texto em português (2026-12-03)

**São ideias para o Pedro aprovar.** Nada aqui está implementado. Os arquivos de som são os de `VOZ/amostras/`, fora do repositório.

**Como ler.** Custo: `P` até um dia de agente, `M` alguns, `G` projeto. CPU: % de um núcleo enquanto ela fala. Nota de 0 a 10, minha, sem
ter ouvido nada.

## A. O timbre

| # | ideia | som | CPU medida | altura média | nota |
|---|---|---|---|---|---|
| A1 | **Bipe quadrado**, um tom por letra | `01` | 0,3% | 416 Hz | 5: o mais clássico; repetitivo, pode cansar |
| A2 | **Murmúrio claro** com a vogal da sílaba | `02` | 7% | 272 Hz | 8 |
| A3 | **Murmúrio grave**, com sopro e eco de pedra | `03` | 14% (6% em 24 kHz) | 167 Hz | 9: combina com ela |
| A4 | **Cristal**, uma nota por sílaba | `04` | 5% | 880 Hz de base | 6: bonito; parece mais magia do que fala |
| A5 | **FM suave** | `05` | 0,2% | 248 Hz | 7: o mais discreto |
| A6 | **Quatro bits** | `06` | 2% | 219 Hz | 6 |
| A9 | **Segunda rodada, feminina:** 2 murmúrios, 2 misturas com pulso, 2 bipes macios | `20` a `25` | a medir | 243 a 294 Hz | o `20` agradou |
| A10 | **Terceira rodada, do `20` ao estilo vocaloid pop:** quatro passos e um com mais veludo | `30` a `34` | a medir | 271 a 379 Hz | 9: pedido do Pedro |
| A7 | **Trocar o timbre com o acessório** (Cyberpunk = FM com falha) | não feito | — | — | 6, depois |
| A8 | **Timbre por humor** (radiante mais claro, emburrada mais grave) | não feito | — | — | 7, depois: é só altura e brilho |

CPU: gerador de prévia, sem otimizar, 44,1 kHz, um núcleo, com outra carga pesada na máquina. Serve para comparar, não como valor final.

## B. O jeito de falar (decidido: B1)

| # | ideia | som | nota |
|---|---|---|---|
| B1 | **Um som por sílaba**, altura deslizando na frase | `03` e o meio do `07` | 9: a boca já anda por sílaba |
| B2 | **Um som por letra** | começo do `07`, e o `01` | 5: rápido e nervoso |
| B3 | **Um som só na sílaba forte** | fim do `07` | 6: o mais calmo; a boca mexe menos que o texto |
| B4 | **Uma exclamação curta no começo e depois só o texto** | não feito | 6: o mais discreto; fica como modo com jogo aberto |
| B5 | **Dizer de verdade as vogais e consoantes** (sintetizador de fala clássico) | — | 3: soa a robô e contraria "só um sintetizador de som" |

## C. Emoção

- **C1. Pela pontuação** (feito nas amostras): a pergunta sobe no fim, o ponto desce, a vírgula pausa, as reticências demoram.
- **C2. Pela expressão do turno** (`happy`, `confused`, `alert`), que o núcleo já manda.
- **C3. Pelo termômetro de humor** (0 a 4).
- **C4. Suspiro, risada e "hum"** como sons próprios, escolhidos por marca no texto. Depois.

## D. Onde o som nasce

| # | ideia | a favor | contra |
|---|---|---|---|
| D1 | **No núcleo, no lugar do TTS; o satélite toca** (recomendada) | interrupção, fim da fala, boca, call e celular continuam como são | o HUD precisa da mesma lista de instantes |
| D2 | No HUD | sincronia perfeita com o balão | muda com o HUD fechado; refaz interrupção, fim da fala e celular |
| D3 | No satélite, recebendo só o texto | pouco tráfego | protocolo novo e o celular de fora |

## E. Aula de inglês (Learning; decidido: E1)

- **E1.** A voz de IA fica **só na aula**: carrega ao abrir e sai da memória ao fechar.
- **E2.** A aula também vira texto e som: perde-se o ouvido, e na entrevista simulada isso pesa.
- **E3.** Sintetizador na aula, com um botão "ouvir" por mensagem usando a voz de IA.

## F. Animais e Pokémon

- **F1.** Som só quando o animal já faz a ação na tela: lobo uivando, gata ronronando ao lado dela, corvo chegando.
- **F2.** Sons de fundo aleatórios. Nota 3: distrai.
- **F3.** Coruja ao longe, com o acessório da Sonserina. Nota 7.
- **F4.** Pokémon com o conjunto inteiro de sons baixado uma vez. Nota 8 se o Pedro aceitar a licença (design §9).
- **F6. Lobo e miado como som de jogo** (`40`, `41`): curtos, limpos, o miado subindo no fim. Nota 8: a imitação foi recusada duas vezes.
- **F7. Lobo e miado em gravação real**, CC0 ou domínio público. Nota 6: realista, mas pode destoar do pixel art.
- **F5.** Som inventado para Pokémon: **fora**, o pedido é só se vier de API.

## G. Extras que o sintetizador permite

- Letra e sílaba acendendo no balão junto com o som.
- Som de "pensando": uma nota baixa a cada três pontos. Nota 5.
- Assinatura dela: duas notas ao aparecer. Nota 7.

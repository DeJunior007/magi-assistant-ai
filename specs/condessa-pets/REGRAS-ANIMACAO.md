# Regras de animação dos bonecos (2026-12-03)

Vale para todo boneco do HUD: a Condessa, a gata, o lobo, o corvo, o Pikachu e os próximos. Pedro pediu: "vamos deixar como
regras […] use os principios deixe bem esturturado isso para fazer os bonecos".

**Fontes.** O artigo que ele mandou ([the-pixel.art](https://the-pixel.art/articles/pixel-art-animation-principles/)) **ainda não
foi lido**: o site devolveu erro 429 (pedidos demais). Os princípios e os números de partida vêm de dois guias sobre os mesmos
princípios: [sprite-ai.art](https://www.sprite-ai.art/guides/animation-principles) (traz números) e
[cxong](https://cxong.github.io/2023/03/12-principles-of-animation) (10 dos 12, sem números). Quando o artigo for lido, este
arquivo é conferido contra ele. O que está marcado **(Pedro)** já era regra dele e ganha de qualquer guia.

**Núcleo (2026-12-08).** Os truques de animação limitada (batida de 40 ms, uns/dois/três, papéis dos quadros, smear,
congelar, clarão, tremor, overshoot, som, receitas) estão em [NUCLEO-ANIMACAO.md](NUCLEO-ANIMACAO.md), com etiquetas
para o grep, e o código em `hud/wired/anim_nucleo.py` + `hud/tools/anim_check.py`.

## 1. Antes de animar

1. **Fechar o desenho mestre** e ter o ok do Pedro. Cabeça que muda no meio obriga a refazer tudo.
2. Escrever a ficha do boneco em uma linha: peso, humor e jeito de andar. Exemplo: o lobo é velho, pesado e vigia; a gata é leve
   e seca; o corvo é curto e nervoso. Toda duração sai daí.
3. Altura, linha do chão, `ref`, paleta e contorno iguais em todos os quadros.
4. Arte sempre com referência anexada, 1:1 na tela **(Pedro)**.

## 2. Os 12 princípios, como regra

| # | princípio | regra | como conferir |
|---|---|---|---|
| 1 | Tempo | Duração por quadro em ms, nunca igual em todos. Pose forte segura; passagem é rápida | nenhum tiro com todas as durações iguais |
| 2 | Amassar e esticar | 1 a 3% da altura, no pouso, no sentar e no pulo, sem mudar o volume. Nunca em objeto rígido | área opaca do quadro a ± 5% da do mestre |
| 3 | Antecipação | 1 ou 2 quadros ao contrário antes de ação grande (agacha e pula, baixa a cabeça e uiva) | toda ação grande tem o quadro |
| 4 | Silhueta | A ação se entende só pela sombra preta | prévia em preto, 1:1 |
| 5 | Pose a pose | Primeiro contatos e extremos, depois os do meio. Quadro a quadro só em fogo, chuva e partícula | os extremos passam na conferência antes de gerar o resto |
| 6 | Atraso das partes soltas | Rabo, orelha, juba, cabelo e capa chegam 1 ou 2 quadros depois e passam do ponto | a ponta do rabo ainda mexe quando o corpo parou |
| 7 | Entrada e saída suaves | Começo e fim lentos, meio rápido. Feito pela duração e pelo `avanco`, não por meio pixel | partir e parar têm quadros próprios |
| 8 | Arcos | Cabeça, pata, asa e rabo andam em curva | a trilha do ponto, quadro a quadro, não é reta |
| 9 | Ação secundária | Piscar, respirar, vento no pelo, poeira, sombra. Apoia, não rouba a cena | parado, algo se mexe a cada 6 s no máximo |
| 10 | Exagero | O que parece certo, empurrar ~30%. No andar calmo, menos | comparar com o quadro sem exagero |
| 11 | Volume firme | Cabeça, tronco e patas do mesmo tamanho em todos os quadros | medir as caixas das partes |
| 12 | Carisma | O movimento conta quem ele é (ficha da seção 1) | Pedro reconhece o boneco sem ver o rosto |

## 3. Números de partida

Pontos de partida, não lei: bicho maior é mais lento, e o que o Pedro aprovar no quarto ganha.

| ação | quadros | ms por quadro | observação |
|---|---|---|---|
| parado, respirando | 2 a 4 (ou por código) | 300 a 500 | as partes soltas um quadro atrasadas |
| andar, quadrúpede | 8 **(Pedro: as quatro patas, o corpo e a cabeça mexendo)** | 100 a 150; lobo de 175 px perto de 150 | corpo 1 px abaixo no contato e 1 px acima na passagem |
| partir / parar | 3 / 4 | 100 a 160 | entrada e saída suaves |
| girar | 4 a 5 desenhados **(Pedro: nada de espelhar seco)** | 90 a 120 | a cabeça vira antes do corpo |
| sentar, deitar, levantar | 3 a 4 | 100 a 160; a pose final segura | amassa 1 a 3 px ao pousar |
| pulo: saída / alto / pouso | 1 a 2 / 1 / 1 a 2 | 60 a 80 / 120 a 180 / 80 a 120 | poeira no pouso |
| ação forte: preparo / auge / volta | 1 a 2 cada | 60 a 80 / 120 a 200 / 80 a 100 | o auge segura |
| piscar | 1 ou 2 | 80 a 120 | a cada 3 a 6 s, parado e andando **(Pedro)** |

Passo: o pé de apoio não escorrega. O `avanco` é medido na folha, nunca escalado de outra.

## 4. Regras do Pedro que continuam por cima

- Nada seco: aparecer, mudar e sair são animados e terminam com um "tcham". Pets chegam andando ou voando.
- **Sempre, em todo boneco e em toda ação: cabelo ou pelo fluido, olhos vivos e respiração.** Palavras dele (2026-12-03): "sempre
  fazer pensando na animacao fluida de cabelo pelos olhos e respiracao". Já entra no guia e no desenho, não só depois por código:
  - **cabelo, juba, pelo e rabo:** em mechas que se movem em onda, da raiz para a ponta, cada uma com atraso; nunca um bloco só;
  - **olhos:** pisca em quadros próprios (aberto, meio, fechado, meio), olha para onde vai e para quem fala;
  - **respiração:** o peito sobe antes do ombro e da cabeça, mais lenta dormindo e mais forte depois de andar ou uivar; o chão não sai do lugar.
- Rabo, orelhas e pelo mexendo e piscar, parado e andando. Pata certa com tronco travado ainda parece boneco.
- A régua do andar é a P/36. O corvo usa poleiros, nunca o chão.
- Com jogo aberto, o que for enfeite respeita os tetos de CPU, GPU e memória.

## 5. Ordem de trabalho

1. Mestre aprovado → 2. extremos (contatos, pose final) → 3. meios → 4. durações → 5. antecipação, amassar, atraso das partes →
6. vida por código (`meta.magi.vida`) e efeitos → 7. conferência → 8. GIF no quarto de verdade → 9. ok do Pedro → 10. instalar.

Cortar quadro que não muda nada: quadro demais quase igual deixa o andar mole.

## 6. Ficha de conferência (vai em toda prévia)

- [ ] mestre, paleta e contorno iguais em todos os quadros; volume a ± 5%
- [ ] durações diferentes, com a pose forte segurando
- [ ] antecipação e saída suave em toda ação grande
- [ ] partes soltas atrasadas; nenhuma parte parada o ciclo inteiro
- [ ] cabelo ou pelo em onda por mechas, olhos piscando com meio-termo e respiração, nesta ação
- [ ] silhueta legível; arcos na cabeça, nas patas e no rabo
- [ ] pé de apoio sem escorregar; giro com desenhos do meio
- [ ] o que falhou está escrito na prévia

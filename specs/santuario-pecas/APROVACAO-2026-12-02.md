# Pedido do Pedro — 2026-12-02: três camadas com tema, peças geradas inteiras

> **Isto registra um pedido, não uma aprovação.** No mesmo dia o orquestrador avisou que o Pedro quer aprovar as
> ideias do cenário **antes** de implementar. O código está parado e o SDD é **PROPOSTA**.

## O que ele disse

> "solte os agentes para terminar de implementar aquele SDD de mais layers no cenário para a gente poder ir
> mudando, lembrando que gráficos é uma coisa, background é uma e cenário é outra; o cenário tem que ter as
> mesmas dimensões só mudando os temas, o mesmo vale para os outros dois; talvez seja melhor já ir construindo
> em outra instância do Chrome do zero o cenário pensando nisso, para não dar erro que nem estava dando,
> porque os recortes que fez ficaram horrorosos"

Disso sai, direto das palavras dele:

1. **Gráficos, fundo e cenário são três coisas separadas.** Cada uma troca de tema sozinha.
2. **As dimensões não mudam** entre temas, nas três.
3. **Os recortes ficaram ruins.** O caminho A1/A2/R1/R2 (recortar o ambiente pronto) sai.
4. **"Talvez seja melhor"** construir o cenário do zero, numa outra instância do Chrome, já pensando em
   camadas. Ele sugeriu; o orquestrador mandou seguir assim.

## O que é leitura ou proposta nossa (ele ainda não confirmou)

- **O que cabe em cada camada.** FUNDO = céu e cidade (`ceu.webp`). CENÁRIO = a varanda em peças. GRÁFICOS =
  molduras, placa, musgo e o que os cards usam.
- **"Do zero" = gerar cada peça inteira, uma a uma, com o quarto atual como referência** e na mesma caixa. Não é
  desenhar sem referência: a R-ARTE continua valendo.
- **O `ambiente.webp` fica** como tema padrão e reserva até ele aprovar a pilha nova.
- **O teste "pixel a pixel" deixa de valer** para a pilha nova e vira contrato + costura.
- As chaves de config, a animação da troca e as decisões D8–D17 do [requirements.md](requirements.md), todas
  **abertas**.

## O que isto mudaria na aprovação de 2026-11-29 (se ele aprovar)

- **D5 muda.** Céu e molduras viram tema já, um por camada (antes: "ainda não").
- **I1 e I2 saem** (peças recortadas do ambiente, fundo limpo por remendo). A peça gerada já vem inteira.
- **D1, D2, D3, D4, D6 e D7 continuam.** Na D6, o que esperava a R2 passa a esperar a pilha nova aprovada.

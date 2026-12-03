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

## Ideias que ele aprovou por perguntas (2026-12-02, tarde)

Vale só para os **temas**. Animação da troca, chaves de config e as outras D* continuam abertas.

- **Cenário:** ruína de hoje em peças, futurista, estufa, castelo gótico e templo japonês. Também quer enfeites
  **por jogo**, colados por cima do cenário e respeitando o que é imutável (exemplo dele: os 6 Pokémon da equipe,
  lidos do save, em bandeiras). As ideias por jogo ainda vão para ele aprovar.
- **Fundo:** o de hoje, espaço, megacidade com chuva, floresta e montanhas, todos com **dia e noite** se encaixar.
- **Gráficos:** metal com neon, madeira e latão, vidro fosco, "muito bem pensado".
- **Objetos:** pode mudar tudo, **menos o que prejudica as animações da Condessa**, para não refazê-las.
- **Vida:** todo cenário "muito bem animado"; hoje as luzes estão "por fora" e dia e noite "não está tendo".

## Enfeites por jogo e luz (2026-12-02, noite)

Regra dele para todos: usar **elementos que existem de verdade em cada jogo**, não só o tema.

- **Pokémon:** 6 bandeiras da equipe, Snorlax, Gimmighoul, Torre Prisma e Tera Raid. O líder no corrimão foi
  **aprovado** depois de ele ver o exemplo: **pixel animado**; depois da geração 5, o 3D animado e, sem animação, o
  parado em 3D. Sai da bola com clarão e pulinho; na troca, o antigo volta para a bola. Ler o save, só leitura: sim. Desenhos: direto da PokeAPI, só os da
  equipe, uma vez cada (D20).
- **The Witcher 3:** quadro de avisos, Carpeado, Naglfar, troféus, Gwent e Lugar de Poder.
- **Red Dead Redemption 2:** cartaz, trem e balão, varal e Bisão Branco. **Sem** o Homem Estranho.
- **Sonserina:** Lula Gigante, Demiguise, ampulheta e Chama de Flu.
- **LEGO:** estandarte, Gonk, moedinhas e minikits, True Jedi e Bloco Vermelho.
- **Cyberpunk 2077:** netrunner, braindance, AV do Trauma Team, bar Afterlife, Nibbles, Delamain e bandeira ou pôster da
  Samurai.
- **Surpresas (momentos raros):** sim, depois dos enfeites.
- **Luz:** peças geradas apagadas, com a luz presa a cada lâmpada, em todos os temas; três céus; a Condessa escurece de
  leve à noite.
- **Troca de tema:** magia saindo da Condessa, com tcham. Pelo menu da bandeja e pedindo a ela.
- **Ordem:** ruína, bandeiras, temas.

## Código das três camadas: retomado (2026-12-02, noite)

Aprovadas por perguntas, pelo orquestrador:

- **D5:** as três camadas têm tema próprio.
- **D10:** a troca é a magia da Condessa: sai dela, espalha-se em blocos de pixel e termina com tcham.
- **D11:** menu na bandeja (uma entrada por camada) e pedir à Condessa. Ele **não** marcou o arquivo de configuração: a
  escolha só fica gravada.
- **D24:** sim, em todos, inclusive a ruína: peças apagadas, luz presa a cada lâmpada, três céus por fundo, ela
  escurecendo de leve à noite.
- **D28:** ruína em peças com luz de verdade → bandeiras do Pokémon → futurista e os outros.

**Não perguntadas (seguimos a recomendação; ele pode mudar):** D8, D9, D12, D14, D15, D16, D25, D26 e D27. A D13 ficou
coberta pela D24 (três céus). O padrão continua o quarto de hoje até ele ver a pilha nova no monitor (D15).

## Prévias 03 e 04 (2026-12-02, noite)

- **Luz por hora (S/04):** aprovada.
- **Troca de tema (S/03):** o começo, "comendo em pixel", ficou excelente e não muda. O **final** pode ser mais criativo:
  três opções (S/05 a S/07) ainda vão para ele aprovar.

## Final da magia, luz com shaders e profundidade (2026-12-02, 23:00, por perguntas)

- **Final da magia (S/05 a S/07):** "se juntar o a e o b fica ótimo, com a pose do b somado a um pulinho". Ou seja: um
  final só com a joia (a) e o despertar (b), com a pose do **b** (`happy`) mais um **pulinho**. O **c** não foi escolhido; fica no
  código como protótipo. O GIF do final juntado (S/08) ainda vai para ele aprovar antes de virar padrão.
- **Luz com shaders, como nos mods de Stardew Valley:** quer os quatro grupos de efeitos: sombras e luz dinâmica, cor e
  brilho (bloom), raios e névoa, reflexos e água.
- **Motor:** GPU **sempre**, inclusive com jogo aberto, com teste de desempenho. Teto: **2% de GPU e 400 MB de VRAM**
  (ele escreveu "nao deve usar mais q 2% da gpu e mais de 400mb de vram").
- **Aparência:** fazer os dois estilos (pixel em degraus e suave) e comparar também o desempenho.
- **Luz nela e nos pets:** iluminação completa (ela muda de cor com a cena).
- **Cenário:** shaders no **quarto de hoje primeiro**. Muda a ordem anterior (ruína primeiro) só para a luz.
- **Profundidade:** "quero que o efeito 3D do cenário seja ampliado […] uma sensação maior de profundidade que hoje não tem
  apesar de bonito". Marcou mapa de profundidade, luz e névoa por distância e desfoque leve no fundo; **não** marcou mais
  camadas no parallax. Também: talvez melhorar as artes do cenário buscando isso, "não só algo bonito".

## Final da magia a+b: aprovado (2026-12-02, noite)

A S/08 foi **aprovada e vira o padrão** das trocas de tema. A mudança grande de hora continua com o clarão.

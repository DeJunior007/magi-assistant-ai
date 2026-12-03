# Requisitos (PRD): a voz sintetizada da Condessa

> **Status (2026-12-03): PROPOSTA. Abertas: D1 (terceira rodada do timbre) e D6c (lobo e miado).** O resto
> das perguntas de agora está respondido. Nada foi instalado. Decisões em [DECISOES.md](DECISOES.md), ideias em
> [BRAINSTORM.md](BRAINSTORM.md), arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md). `NN` é um arquivo de
> `VOZ/amostras/`.

## O que o Pedro disse (2026-12-03, ao pé da letra)

- "um ponto acho que quero abrir mao da voz dela de ia memso e deixar so um sintetizador de som igual pokemon ou celeste"
- "dai ela fala so em ptbr por texto"
- "dai pode dar sons pros animais tbm, pros poekmon so se vier da api algo asisim"
- "faço u msdd disso que preciso aprova a maneira e tal de como ela fala por sintetizaodr e o timbre dele"
- sobre as amostras: "achei o 7 legal e o 1 mas o 1 robozao demais e o 7 ta muito masculino muito" e "so o tudo do lobo e o primeiro
  miad odo gato q ficaram estranho"
- sobre a segunda rodada: "20 fico boa, acho q algo q dfa pra fazer eh aproximar perto da voz da miku em world mine"; lobo, "acho q temq refazer
  emsmo ta muito um murmurio inves de um lobo"; miados, "nenhum, parece lamentacao os miados"
- "celular deixa off por enquanto nao tamo usando"

O que está além destas frases é leitura ou proposta nossa. Os jogos e a cantora citados são referência de **estilo**.

## Problema

1. A voz de hoje é de IA (Kokoro local, inglês britânico) e o Pedro não quer mais.
2. Ela pode falar em inglês: `[speech] language` muda o idioma do prompt do agente e das frases fixas.
3. O modelo de voz fica na memória do núcleo o tempo todo, mesmo sem ela falar.
4. Sem voz, hoje, a resposta aparece inteira, seca. A frente do balão já está resolvendo a parte do texto.

## Objetivos

- Ela fala em português, por texto, letra a letra, com um som próprio que segue a mesma lista de instantes.
- O som diz o tom (calma, pergunta, animação, ironia); o texto diz o conteúdo.
- Trocar de voz e voltar atrás por uma chave do config, sem desinstalar nada.
- Animais com sons raros e baixos.

## Não-objetivos

- Trocar o microfone, a transcrição ou o "Condessa" que a acorda: continuam iguais (D8).
- Copiar som, amostra ou melodia de jogo ou de música, ou usar voicebank ou gravação de voz.
- Voz no celular, por enquanto (D5).
- Gerar som para Pokémon.
- Refazer o balão ou a separação de sílabas: é da outra frente (`fala_texto`).

## O que se perde, dito claramente

**Som sem palavras não informa.** Hoje ela avisa com o jogo em tela cheia e o Pedro entende só de ouvir. Com o sintetizador, só
sabe que ela falou: o conteúdo exige olhar a tela ou o celular. O mesmo vale para ler notícias em voz alta, para o celular no
bolso com fone. A aula de inglês é a exceção: guarda a voz de IA (D3). A D4 e a D5 já estão respondidas.

## Requisitos (EARS)

### Fala

- **R0 — Timbre.** A voz DEVE soar feminina, jovem, elegante, mimada e confiante, partindo do `20` na direção de uma voz de vocaloid pop:
  altura mediana de 240 a 440 Hz (o valor final é o do timbre escolhido na D1), formantes de trato curto (1,15 a 1,30), brilho em 3 a 5 kHz e
  ≤ 5% da energia abaixo de 200 Hz. Nem robô, nem homem. DEVE ser síntese do zero: NENHUMA amostra, voicebank ou melodia existente. Quem
  confere é o ouvido do Pedro.
- **R1 — Português.** Fora da aula, toda fala dela DEVE sair em pt-BR: agente, frases fixas, avisos, notícias e reações do HUD.
- **R2 — Uma lista só.** O som DEVE ser um por sílaba (D2). Texto, boca e som DEVEM seguir `fala_texto.pulsos(texto)`. NENHUM outro módulo DEVE separar sílabas
  ou calcular pausas para a fala. O ritmo é o da lista, 0,11 s por sílaba (E1).
- **R3 — Sincronia.** O começo do som de cada sílaba DEVE ficar a ≤ 40 ms do instante da lista, dentro do áudio gerado, e a
  ≤ 80 ms da letra na tela, com saída com fio. Fone Bluetooth: um ajuste fixo `atraso_ms`.
- **R4 — Contorno.** Pergunta DEVE terminar ≥ 4 semitons acima do meio da frase; afirmação, ≥ 2 abaixo. Vírgula, ponto e
  reticências DEVEM calar o som pelo tempo da lista.
- **R5 — Emoção.** A expressão do turno DEVE mudar altura, alcance e velocidade, dentro de ±5 semitons e de 0,75 a 1,3 vez.
- **R6 — Igual sempre.** A mesma frase com a mesma emoção DEVE dar o mesmo som.
- **R7 — Início.** Do texto pronto ao primeiro som: ≤ 250 ms na primeira frase.
- **R8 — Interromper.** Chamar a Condessa ou usar o atalho durante a fala DEVE cortar o som em ≤ 100 ms, com uma saída de 10 ms
  para não estalar, e o texto DEVE aparecer inteiro.
- **R9 — Sem estalo.** Pico ≤ -6 dBFS antes do volume; nenhum salto isolado; pontas em zero.
- **R10 — Texto longo.** Acima de 240 caracteres o som DEVE parar no fim de uma frase, e o texto DEVE continuar sem som.

### Volume, mudo e contexto

- **R11 — Volume e mudo.** DEVE haver volume e mudo da voz, e **outro** mudo para os animais, no config e na bandeja. Muda, o
  texto e a boca DEVEM continuar.
- **R12 — Música e jogo.** O som sintetizado NÃO DEVE baixar o Spotify nem o jogo por padrão (E3).
- **R13 — Jogo em tela cheia.** A resposta a um pedido DEVE soar. Aviso não pedido DEVE soar só uma exclamação curta.
- **R14 — Call.** Em call no Discord, aviso NÃO DEVE soar, como hoje.
- **R15 — Madrugada.** Das 23h às 7h: voz a 40% do volume, aviso sem som e animais mudos.

### Custo

- **R16 — CPU.** ≤ 8% de um núcleo enquanto ela fala; zero calada.
- **R17 — Memória.** ≤ 10 MB a mais no núcleo. Fora da aula, o modelo do Kokoro NÃO DEVE estar carregado.
- **R18 — Rede.** Nenhuma chamada paga de voz no PC.

### Saída da voz antiga

- **R19 — Chave.** `[voz] modo` DEVE aceitar `"sintetizador"` e `"ia"`. O padrão continua `"ia"` até o Pedro
  aprovar. Até a T6 aprovada, NADA DEVE ser apagado e voltar a `"ia"` DEVE valer sem reinstalar. Depois dela, o que não serve à aula DEVE
  sair (D4b), e `"ia"` fora da aula deixa de existir.
- **R19b — Celular.** Com `celular = "off"` (D5), NENHUM som de voz DEVE ser gerado para o celular, nem no PC nem na nuvem, e o turno DEVE terminar
  normalmente, em texto.
- **R20 — Aula.** Na aula ela DEVE falar com a voz de IA, e só na aula (D3). O modelo DEVE entrar na memória ao abrir a aula e
  sair ao fechar. A transcrição DEVE continuar aceitando inglês.

### Animais e Pokémon

- **R21 — Só com ação.** Som de animal DEVE sair só junto de uma ação visível dele, com o HUD aberto.
- **R22 — Limite.** No máximo 4 sons por hora somando todos e 1 a cada 10 min por animal. Ronronar: ≤ 6 s.
- **R23 — Nunca por cima.** SE ela fala, ouve ou pensa, ENTÃO nenhum animal DEVE soar. SE ela começa a falar ou ouvir, o som do
  animal DEVE sumir em ≤ 150 ms. O mesmo em call, com jogo em tela cheia e de madrugada.
- **R24 — Discreto.** Pelo menos 12 dB abaixo da voz dela.
- **R25 — Pokémon.** SÓ DEVE tocar arquivo vindo da fonte aprovada (`PokeAPI/cries`, já baixada), guardado fora do repo: primeiro
  `latest`, e `legacy` de reserva. SE não houver arquivo em nenhum dos dois, ENTÃO fica mudo,
  sem som substituto.
- **R26 — Equipe secreta.** NENHUM pedido de rede, log, teste ou nome de arquivo criado DEVE depender da equipe.

### Animação

- **R27 — Nada seco.** A boca DEVE abrir na vogal e fechar na pausa; o balão DEVE pulsar de leve na sílaba forte; abrir e
  fechar continuam animados. Sem som (muda), a animação é a mesma.
- **R28 — Trocar de voz.** A troca do modo DEVE ter o "tcham" e uma frase curta dela na voz nova.

## Critérios de sucesso

1. O Pedro escolhe o timbre e o jeito **de ouvido** e aprova numa gravação da tela.
2. Sem olhar o texto, ele diz se foi pergunta, afirmação ou comemoração.
3. Um dia de uso, com jogo e música, sem querer deixá-la muda.
4. A aula abre com a voz de IA, e fora dela o modelo não está na memória.
5. Os testes medem R2 a R4, R6, R9, R22, R23 e R26 sem abrir áudio.

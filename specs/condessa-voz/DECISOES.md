# Decisões para o Pedro: a voz sintetizada

**Ligada no PC em 2026-12-03 (D9 e D10, no fim), com o timbre 32 instalado em 60431d6.** As outras foram respondidas em 2026-12-03 e estão no fim. Uma pergunta por vez, com o
som. A primeira opção é a recomendada. Os sons estão em `aprovacao/voz/`, fora do repositório. **Ninguém que escreveu isto ouviu os sons:** a recomendação vem de
medida e de estilo, então o ouvido do Pedro manda.

## De agora

### D1 — O timbre da voz dela, terceira rodada · `30-todos.wav`

Sobre a segunda rodada: "20 fico boa, acho q algo q dfa pra fazer eh aproximar perto da voz da miku em world mine". Os novos saem do 20 e
andam em passos para uma voz de vocaloid pop. É só o estilo, feito do zero: nenhuma amostra, nenhum voicebank, nenhuma melodia. O 20 abre o
arquivo (0:00), para comparar.

1. **34, veludo com brilho e atitude** (recomendada): mais agudo e brilhante, guardando a maciez do 20 · 1:00
2. **32, três quartos do caminho:** mais pop, bem mais aguda · 0:36
3. **31, metade do caminho:** perto do 34, com menos veludo · 0:24
4. **Outro:** 30, quase o 20 (0:12); 33, o estilo inteiro, o mais agudo (0:48); ou ficar no 20 (0:00). Vale misturar: "o 34 mais agudo".

### D6c — O lobo e o miado da gata · `40-lobo-jogo.wav` e `41-gata-jogo.wav`

O uivo e os miados imitados foram recusados duas vezes. Ronronar, corvo e coruja estão aprovados e não entram aqui.

1. **Som de jogo** (recomendada): efeito curto e estilizado, que combina com o pixel art e com a voz dela. Escolher pelo número, ou usar os três para
   variar. Uivos em 0:00, 0:02 e 0:04 do `40`; miados em 0:00, 0:01 e 0:02 do `41`.
2. **Gravação real**, livre para uso, da lista do `LEIA.md` (ouvir pelos links; nada foi baixado).
3. **Um de cada:** por exemplo, uivo gravado e miado de jogo.
4. **Lobo mudo e gata só com o ronronar.**

## Podem esperar

- **E2 — Aviso com jogo em tela cheia:** só uma exclamação curta (recomendada), a fala toda, ou nada.
- **E3 — Baixar a música enquanto ela fala:** não (recomendada), um pouco (70%), ou como hoje (30%).
- **E4 — Madrugada (23h às 7h):** 40% do volume e aviso sem som (recomendada), muda, ou normal.
- **E5 — Comentários soltos do HUD** (música, cliques): só texto (recomendada), ou também com som.
- **E6 — Ler notícias:** som na primeira frase e o resto em texto (recomendada), ou som o tempo todo.
- **E7 — Timbre mudando com acessório ou humor:** depois de um mês de uso (recomendada).

## Não vou perguntar (seguem a recomendação e são fáceis de desfazer)

- O som é gerado no núcleo e tocado pelo satélite, como a voz de hoje.
- Altura, pausas e emoção pela pontuação e pela expressão do turno.
- O texto em português junto com a troca, com a transcrição em `auto` para a aula continuar entendendo inglês.
- Som até 240 caracteres; o texto continua.

## Respondidas pelo Pedro (2026-12-03)

- **D1, primeira rodada** (ao pé da letra): "achei o 7 legal e o 1 mas o 1 robozao demais e o 7 ta muito masculino muito".
- **D1, segunda rodada** (ao pé da letra): "20 fico boa, acho q algo q dfa pra fazer eh aproximar perto da voz da miku em world mine". Segue
  aberta, com a terceira rodada.
- **D2, jeito de falar: um som por sílaba.** Decidida.
- **D3, aula de inglês: "Voz de IA só na aula".** Decidida.
- **D4, voz antiga fora da aula: "Nada, e apagar tudo já".** Ajustada pela D4b.
- **D4b, o Kokoro: fica só para a aula, e sai o resto da voz antiga.** Decidida. Nada foi apagado por este SDD; é a T9.
- **D5, celular** (ao pé da letra): "celular deixa off por enquanto nao tamo usando". Sem voz no celular; volta como pergunta se ele voltar
  a usar.
- **D6, animais** (ao pé da letra): "so o tudo do lobo e o primeiro miad odo gato q ficaram estranho". Leitura nossa: refazer o lobo inteiro
  e o miado da gata. Os limites (4 por hora, nunca por cima da fala, mudo separado) estavam na
  opção e seguem valendo.
- **D6b, lobo e miados refeitos** (ao pé da letra): lobo, "acho q temq refazer emsmo ta muito um murmurio inves de um lobo"; miados, "nenhum,
  parece lamentacao os miados". Recusados; ver D6c. Ronronar, corvo e coruja aprovados.
- **D7, Pokémon: "Baixar o conjunto".** Já baixado, fora deste SDD. Uso privado, fora do repositório.
- **D8, microfone: continua igual.** Decidida.
- **E1, velocidade: o ritmo do balão** (0,11 s por sílaba). Decidida.
- **D9, instalar e ligar: "Instalar e ligar".** Ligada no PC em 2026-12-03, às 16:09: `[voz] modo = "sintetizador"`, `celular = "off"`,
  `[speech] language = "pt-br"` e `listen = "auto"`. Cópia de antes em `config.toml.bak-voz-sintetizada-20261203`. A volta: `modo = "ia"` e
  `language = "en-gb"`.
- **D10, bichos com jogo aberto** (ao pé da letra): "soam com jogo baixinho, mas bem de vez em quando". Ficou `[voz.animais] mudo = false`,
  `com_jogo = true` e `por_hora = 1`.
- **E2 a E6, respondidas em 2026-12-03:**
  - **E2:** com jogo em tela cheia, "Só uma exclamação curta".
  - **E3:** a música abaixa "Como hoje (30%)".
  - **E4:** de madrugada, "Normal", igual ao dia.
  - **E5:** os comentários soltos do HUD, "Com som".
  - **E6:** nas notícias, "Som só na primeira frase".
  - A E7 segue para depois de um mês. Vão para a T7.

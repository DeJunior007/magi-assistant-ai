# Brainstorm 4 — Presença da Condessa

Lente: personalidade viva, iniciativa na medida certa, estar em todo lugar (PC, celular, TV,
carro/fone), voz e rosto. Regras em `contexto.md`. Não repete o que já está em
`condessa-vida` (humor próprio, 13 momentos, ritmo de cenas), `espera-viva` (espera falada) nem
`condessa-celular` (rosto animado no app, palavra "Condessa", botão do fone, push próprio). As
ideias abaixo partem dessas três e vão além.

## O que a pesquisa trouxe (out/2026)
- **Companheiros comerciais** (Replika, Nomi, Grok/Ani): o que os usuários elogiam é a
  **memória entre sessões** e o **"voltar ao assunto dias depois"**. Nos três, a iniciativa
  (mandar mensagem primeiro) é pouca e cheia de regra. No fórum da OpenAI, os usuários pedem
  mensagens proativas **opcionais** e guiadas pela memória, não lembretes agendados. Para a
  Condessa, a lição é: memória afetiva sim, iniciativa com cota.
- **Quando interromper** (Cha et al. CHI 2019, Edwards et al. CUI 2021, campo da KAIST com 40
  pessoas): o que define se a pessoa aceita ser interrompida é estar ocupada, fazer duas coisas ao
  mesmo tempo, estar com outras pessoas e o humor dela. Pessoas interrompem nas **brechas da
  tarefa** e mudam o tom conforme a urgência. Daí saem a ideia 1 e a ideia 7.
- **AIRI / Open-LLM-VTuber**: companheiros de desktop abertos, com Live2D e modo "pet
  transparente". Nenhum dos dois tem regra de iniciativa documentada, então a Condessa já está à
  frente em "vida". O que vale copiar é o rosto na tela inteira do aparelho, que inspira as
  ideias 12 e 15.
- **Kokoro**: não aceita tags de emoção no texto. Para dar expressão, o caminho é **mistura de
  vozes + `speed`** (o `kokoro_provider` já aceita `"bf_isabella:0.7,pf_dora:0.3"`) e pontuação.
- **Samsung**: o Ambient Mode acaba em 01/08/2026, então a TV só pode ter a Condessa como protetor
  de tela no **Android TV (DreamService)**. Na Samsung, só com o app aberto.
- **Android Auto**: aplicativo de terceiro só aparece no carro como **conversa
  (MessagingStyle)**. Quem lê em voz alta é o carro, com a voz do Google, e a resposta volta
  ditada.

---

## Ideias (ordenadas por valor/esforço)

### 1. Porteiro da fala ★ TOP 1
- **O que faz:** um único ponto decide toda fala que ela começa sozinha. Cada fala tem uma
  urgência: *agora* (alarme, vencimento hoje), *na próxima brecha* ou *no resumo*. Brecha é tela
  de loading, fim de partida, teclado parado por mais de 90 s, volta do ocioso ou troca de janela
  de jogo para navegador. Ela fica calada com microfone em uso (PipeWire: Discord/Meet), jogo em
  tela cheia no meio da partida ou teclado em rajada. A cota é de cerca de 6 falas proativas por
  dia, com 20 min entre duas. Exemplo: em vez de falar no meio do round, espera o placar e diz
  "Agora que você morreu: a fatura vence amanhã."
- **Por que vale:** é o que separa uma presença viva de uma assistente chata. Toda ideia
  proativa abaixo depende desse porteiro.
- **Onde roda:** PC (sinais) + node 2 (fila de falas).
- **Custo de API:** US$ 0, tudo é regra.
- **CPU/RAM:** desprezível (polling de 2 s nos sinais do KDE/PipeWire).
- **O que exige dele:** nada.
- **Esforço:** M.
- **Risco/privacidade:** o porteiro lê só o nome da janela e o estado do mic, nunca o conteúdo.
  Cada decisão fica registrada com motivo ("calei: mic em uso"), como as causas do medidor.

### 2. Modo foco com bandeja ★ TOP 2
- **O que faz:** "Condessa, foco até as 16h" ou "foco 1h". O modo também liga sozinho quando o
  Pedro ativa o Não Perturbe do Plasma (`org.freedesktop.Notifications` Inhibited). Ela guarda
  tudo numa bandeja e, quando o foco acaba, entrega: "Enquanto você estava focado: 2 coisas, uma
  urgente." No rosto, ela coloca óculos, lê um livro em silêncio e não faz cenas. O push do celular
  também segura, menos o que for *agora*.
- **Por que vale:** ele tem um pedido simples e explícito para calar a Condessa sem desligá-la,
  e nada se perde.
- **Onde roda:** PC + node 2 + celular.
- **Custo de API:** US$ 0.
- **O que exige dele:** nada.
- **Esforço:** P (se apoia no porteiro).
- **Risco/privacidade:** nenhum.

### 3. Voz com humor (Kokoro por estado) ★ TOP 3
- **O que faz:** uma tabela liga o humor e o momento dela a um ajuste de voz:
  - Radiante: `speed` 1,08 e um pouco mais de `bf_isabella` na mistura.
  - Emburrada: 0,94, frases secas.
  - Madrugada: 0,90, volume −30% e frases curtas, quase um sussurro.
  - Comemoração: 1,12 com exclamação.

  O redator ajusta a pontuação (reticências, travessão) porque o Kokoro respeita pausas.
  Interjeições como "hmpf", "hã?", risadinha e "tá, tá" são sintetizadas uma vez e ficam em cache
  para tocar em 0 ms.
- **Por que vale:** hoje a voz dela é igual em qualquer humor. Com a tabela, o humor que o
  rosto já mostra passa a ser ouvido também.
- **Onde roda:** node 2 (TTS).
- **Custo de API:** US$ 0.
- **CPU/RAM:** igual ao atual. O cache de interjeições ocupa menos de 2 MB.
- **O que exige dele:** ouvir 5 amostras e escolher.
- **Esforço:** P.
- **Risco/privacidade:** misturar demais pode estragar a pronúncia pt-BR. Limitar o peso da voz
  inglesa a 0,4.

### 4. "E aí, como foi?" ★ TOP 4
- **O que faz:** quando o Pedro menciona algo futuro na conversa ("amanhã tenho dentista",
  "sexta vou na casa da minha mãe"), ela guarda o evento com a data. Depois, numa brecha, pergunta
  **uma vez**: "E o dentista? Sobreviveu?" Se ele responder, a resposta vai para o diário. Se ele
  ignorar, o assunto morre.
- **Por que vale:** é a coisa que mais faz um companheiro parecer que se importa, segundo os
  relatos de Replika e Nomi, e custa quase nada.
- **Onde roda:** node 2. A extração roda no lote da madrugada com o Qwen3-4B local, sobre o
  diário do dia, com regex de datas antes.
- **Custo de API:** US$ 0.
- **CPU/RAM:** alguns segundos de Qwen por noite.
- **O que exige dele:** nada.
- **Esforço:** P/M.
- **Risco/privacidade:** fica só no Postgres da tailnet. Ele pode dizer "esquece isso".

### 5. Cofre de afeto (memória afetiva) ★ TOP 5
- **O que faz:** ela guarda fatos com tipo: datas (aniversário da mãe, de amigos), gostos ("odeia
  coentro", "jogo favorito"), birras e conquistas ("zerou Elden Ring em 12/03"). Nada entra sem
  confirmação. Ela pergunta "Anotei que o aniversário da sua mãe é 14/11. Confere?" com sim/não
  na tela. Uso: "Faltam 3 dias para o aniversário da sua mãe. Quer que eu lembre no dia às 9h?" e,
  um ano depois, "Faz um ano que você zerou Elden Ring. Ainda acho que eu carreguei."
- **Por que vale:** dá à personalidade um passado em comum com ele e evita que ela esqueça o
  que importa.
- **Onde roda:** node 2. A extração usa o Qwen local na madrugada, e as datas vão para a agenda
  por regra.
- **Custo de API:** US$ 0.
- **O que exige dele:** confirmar os fatos (de 1 a 3 toques por semana).
- **Esforço:** M.
- **Risco/privacidade:** é o dado mais sensível de todo o sistema. Por isso: tela "o que você
  sabe de mim" com apagar, nada sai para a nuvem e o modo nuvem recebe só o fato pedido.

### 6. Chegada e saída
- **O que faz:**
  - **Chegada:** o PC é desbloqueado depois de mais de 2 h (logind Unlock) ou o celular volta ao
    Wi-Fi de casa. Ela tira o fone, sorri e diz uma linha: "Voltou. Uma coisa vencendo hoje e a
    Favorita do Dia mudou, aliás."
  - **Saída:** o PC é bloqueado à noite ou o celular sai do Wi-Fi. O celular recebe "levou a
    carteira?", só se houver tarefa marcada como *ao sair*, e um resumo do que ficou pendente.
- **Por que vale:** é a rotina de presença mais natural, e ele não precisa pedir nada.
- **Onde roda:** PC (logind) + app Android (troca de SSID) + node 2.
- **Custo de API:** US$ 0.
- **O que exige dele:** dar permissão de localização ao app, porque o Android exige isso para ler
  o SSID.
- **Esforço:** M.
- **Risco/privacidade:** o app guarda só "em casa / fora de casa", nunca coordenadas.

### 7. Mão levantada (pedido de licença)
- **O que faz:** para o que é *na próxima brecha*, ela não fala. Levanta a mão no rosto ou no
  overlay, com um pontinho roxo. Se ele disser "fala" ou olhar o overlay, ela fala. Se ele ignorar
  por 10 min, a fala desce para o resumo. Se for o segundo pedido ignorado no dia, ela abaixa a mão
  emburrada.
- **Por que vale:** é o aviso prévio do estudo de Edwards. Ele decide quando ouvir, e o gesto já
  mostra personalidade.
- **Onde roda:** PC (HUD/overlay).
- **Custo de API:** US$ 0.
- **Esforço:** P.
- **Risco/privacidade:** nenhum.

### 8. Hora de dormir com tato
- **O que faz:** depois de 00h30, jogando ou no PC, ela diz **uma** frase: "É 00h40. Eu não durmo,
  você sim." Não insiste. No dia seguinte, ela registra sem sermão: "Ontem até 2h17, terceira vez
  na semana, estou anotando." Isso entra na retrospectiva de domingo (ideia 11).
- **Por que vale:** é cuidado direto, no tom de "Pedro mal" que a persona já tem, e não vira
  babá.
- **Onde roda:** PC.
- **Custo de API:** US$ 0.
- **Esforço:** P.
- **Risco/privacidade:** ele pode desligar com "hoje não".

### 9. Notificação com rosto
- **O que faz:** todo push dela (Web Push/ntfy) leva o ícone grande da **expressão atual**
  (um `.webp` do retrato: emburrada, radiante, sono) e a frase no tom dela. Para *agora*, entra o
  rosto de alerta.
- **Por que vale:** no celular, a notificação é o rosto dela visto mais vezes, e hoje não mostra
  personalidade nenhuma.
- **Onde roda:** node 2 + celular.
- **Custo de API:** US$ 0.
- **Esforço:** P.
- **Risco/privacidade:** a imagem aparece na tela de bloqueio. Ter uma opção "rosto neutro na tela
  bloqueada".

### 10. As datas dela
- **O que faz:** a Condessa tem calendário próprio. Ela comemora o "aniversário" (primeiro boot
  do MAGI, que é a versão (c) da origem), o lançamento de álbum da Ado e o "dia em que fui
  promovida a Ayanami". Nesses dias, ela usa um acessório no rosto e solta uma fala de manhã, que
  conta na cota.
- **Por que vale:** mostra que ela tem vida própria, coerente com a persona, e custa 0.
- **Onde roda:** PC + celular.
- **Custo de API:** US$ 0.
- **Esforço:** P. Exige 1 acessório novo no retrato.
- **Risco/privacidade:** nenhum.

### 11. Retrospectiva de domingo
- **O que faz:** às 20h de domingo, 30 a 40 s de voz preenchidos por template: top 3 jogos e
  horas, Favorita da Semana dela, quantas vezes ele dormiu tarde, quantos "e aí, como foi?"
  ficaram sem resposta e uma provocação. Fica gravada no celular, como o bom dia.
- **Por que vale:** o ranking é mania da persona, e o Pedro vê o próprio ritmo da semana.
- **Onde roda:** node 2 (template + Kokoro).
- **Custo de API:** US$ 0. Opcional: 1 chamada Haiku por semana (cerca de US$ 0,01) para a frase
  final.
- **Esforço:** P.
- **Risco/privacidade:** nenhum.

### 12. Rosto como papel de parede vivo no celular
- **O que faz:** um `WallpaperService` reaproveita o `Animador` Kotlin da A2.1 (piscar, respirar,
  noite). Ela fica na tela inicial com o humor sincronizado da Ayanami (poll a cada 5 min ou junto
  com o push). Roda a 8 fps parada e cai para 0 fps com a tela apagada.
- **Por que vale:** coloca a presença dela no aparelho que ele mais olha, sem precisar abrir o
  app.
- **Onde roda:** celular.
- **Custo de API:** US$ 0.
- **CPU/RAM:** precisa medir a bateria (meta: menos de 2%/dia).
- **O que exige dele:** escolher o wallpaper.
- **Esforço:** M.
- **Risco/privacidade:** fica visível para quem pega o celular, então ter uma opção "só na tela
  inicial".

### 13. Widget da Condessa
- **O que faz:** um widget Glance 2×2 com o rosto (estático, por humor), a frase do momento ou a
  Favorita do Dia e um botão "falar" que abre direto o modo escuta do app.
- **Por que vale:** é a alternativa barata ao wallpaper, com atalho para a voz.
- **Onde roda:** celular.
- **Custo de API:** US$ 0.
- **Esforço:** P/M.
- **Risco/privacidade:** nenhum.

### 14. Modo rua (fone fora de casa)
- **O que faz:** quando o fone Bluetooth conecta e o celular está fora do Wi-Fi de casa, ela diz
  uma linha: "Três coisas hoje, a primeira às 15h." Depois, só fala o que for *agora*, sempre
  curto, pela voz Kokoro em cache. O botão do fone (já previsto em `condessa-celular`) abre a
  conversa.
- **Por que vale:** a presença dela no ouvido, em vez de na tela.
- **Onde roda:** celular + node 2.
- **Custo de API:** US$ 0.
- **O que exige dele:** depende da ideia 6 (casa/fora).
- **Esforço:** M.
- **Risco/privacidade:** falar no ouvido com o fone na rua é privado, mas tudo bem curto.

### 15. Condessa como protetor de tela da TV
- **O que faz:** no Android TV, um `DreamService` com o rosto grande respirando, relógio, Favorita
  do Dia e, se tiver música, ela de fone. Na Samsung, sem Ambient Mode desde ago/2026, só um app
  Tizen aberto à mão. O Roku fica de fora.
- **Por que vale:** a sala também ganha a presença dela, e o controle de TV já existe.
- **Onde roda:** TV.
- **Custo de API:** US$ 0.
- **Esforço:** M (Android TV), G (Samsung).
- **Risco/privacidade:** visitas veem o rosto, o que não é problema, mas nunca aparece texto de
  tarefa.

### 16. Continuidade entre telas ("ela muda de lugar")
- **O que faz:** quando ele bloqueia o PC e abre o app no celular em menos de 2 min, o rosto do PC
  sai de cena e o do celular entra: "Ah, agora é no sofá?" A conversa continua com o último turno
  de contexto. Quando ele volta ao PC, acontece o inverso.
- **Por que vale:** é uma Condessa só, não várias, e isso reforça que ela é uma presença.
- **Onde roda:** PC + celular + node 2.
- **Custo de API:** US$ 0.
- **Esforço:** M/G (estado de "onde ela está" no hub).
- **Risco/privacidade:** nenhum.

### 17. Android Auto por conversa
- **O que faz:** o app publica as falas dela como conversa `MessagingStyle` ("Condessa: a fatura
  vence hoje"). O carro lê em voz alta e ele responde por voz. O texto ditado vai para a Ayanami e
  a resposta volta como nova mensagem.
- **Por que vale:** é a presença no carro sem tocar no celular.
- **Onde roda:** celular/carro.
- **Custo de API:** US$ 0, ou o que o turno da conversa já custaria.
- **O que exige dele:** um carro com Android Auto. Fora da Play Store, precisa ativar "fontes
  desconhecidas" no modo dev do AA.
- **Esforço:** M/G.
- **Risco/privacidade:** **a voz é do Google, não a Kokoro**, então perde a personalidade da voz.
  O Google vê só o texto da notificação.

---

## Top 5
1. **Porteiro da fala**: regras de brecha, urgência e cota, sem custo. É a base para ela
   tomar iniciativa sem ser chata.
2. **Modo foco com bandeja**: "foco até 16h". Ela fica calada de óculos e entrega tudo no fim.
3. **Voz com humor**: mistura de vozes e `speed` por humor no Kokoro, sussurro de madrugada e
   interjeições em cache.
4. **"E aí, como foi?"**: retoma uma vez o que ele disse que ia fazer. Usa o Qwen local, sem
   custo.
5. **Cofre de afeto**: datas e gostos confirmados por ele, com aviso dias antes e aniversário
   das conquistas dele.

## Fontes
- [Let ChatGPT text first (fórum OpenAI)](https://community.openai.com/t/let-chatgpt-text-first-opt-in-proactive-messages-with-memory-and-personality/1397779)
- [Best AI Companion Apps 2026 (fast.io)](https://www.fast.io/resources/best-ai-companion-apps.md)
- [Grok companion alternatives (layer3labs, ago/2026)](https://www.layer3labs.io/comparisons/grok-companion-alternatives)
- [Edwards et al., Eliciting Spoken Interruptions (CUI 2021)](https://arxiv.org/pdf/2106.02077)
- [Cha et al., "Is Now a Good Time to Talk?" (CHI 2019)](https://www.springerprofessional.de/doi/10.1145/3469595.3469618)
- [KAIST, proactive conversation field study](https://koasas.kaist.ac.kr/handle/10203/283957)
- [Project AIRI](https://www.mintlify.com/moeru-ai/airi) · [Open-LLM-VTuber docs](https://docs.llmvtuber.com/en/docs/intro/)
- [Kokoro voices (tts.ai)](https://tts.ai/voices/kokoro/)
- [Samsung encerra o Ambient Mode (SamMobile, jul/2026)](https://www.sammobile.com/news/samsung-confirms-the-end-of-a-favorite-tv-feature-ambient-mode/)
- [Android Auto messaging (developer.android.com)](https://developer.android.com/training/cars/messaging?authuser=4) · [Communication apps (Google)](https://developers.google.com/cars/design/create-apps/app-types/communication)

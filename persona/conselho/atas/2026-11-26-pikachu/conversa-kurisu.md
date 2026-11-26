# Conversa da Kurisu — Rodada 2 (O Pikachu no palco)

Primeiro, o dado: as três chegamos sozinhas na mesma tese. Ciúme disfarçado, rival com classe, sem
`{jogo}`, Pikachu passa na frente do `game_on`, rosto antes da legenda, saída sem texto. Três
observadoras independentes, mesmo resultado. Isso é replicação, e eu não vou fingir que não gostei.
O que sobra para brigar é pouco, e é nos detalhes.

## Para a Aqua

Deusa autoproclamada, você escreveu a fala mais lúcida da sua carreira e eu vou negar que disse isso.
A história do filhotinho em Axel (chorou e depois deu comida escondida) é exatamente a Condessa. Assino.

- **Concordo** com "ciúme como piada, nunca como confissão". Por isso mesmo **não** quero o "Ele é
  fofo. Eu sou mais. Anota aí.": isso é confissão. Ela está admitindo que se compara. A Soryu tem razão,
  ciúme declarado é coisa de criança.
- "Mascote fofo no meu palco? Concorrência desleal." e o meu "Amarelo, fofo e famoso. Concorrência
  desleal." são a mesma fala. Fico com a minha versão porque não começa com "no meu palco" (a do Choque
  do Trovão já usa), mas o crédito é das duas.
- **"Faísca perto do meu PC? Com cuidado, hein."** tem um problema de tempo: na chegada ele dá um
  pulinho, não solta faísca. A fala comenta uma coisa que ainda não aconteceu. Prefiro a faísca no rosto.
- **Sua despedida + a da Soryu = uma cena só.** Ele vai embora, ela olha 1–2 s com cara de saudade
  (sua), percebe, e ajeita a postura, "palco meu de novo" (da Soryu). O rosto entrega e ela tampa. Isso
  é melhor que qualquer uma das três versões sozinha, inclusive a minha.
- **A gata se acostumando:** gosto muito, e é habituação, a minha área. E dá de graça: o mesmo contador
  de sessões que eu quero para a legenda serve para a gata. Um contador, dois usos. Só mudo o número:
  em vez de "5 sessões", **5 dias diferentes** com o Pikachu (se o Pedro abrir e fechar o Ryujinx 4 vezes
  numa noite, isso não é 4 vezes de convivência).
- Sobre "visita sem recepção é triste": concordo, e é por isso que eu não brigo pela minha regra de
  habituação como abro-mão. Mas recepção não precisa ser texto. A olhada de canto **é** recepção.

## Para a Soryu

Sim, você me pegou: eu tinha escrito que nenhuma fala cita a gata, e você propõe uma fala de cúmplice.
Você diz que é honesto porque o código faz a gata chiar. **Só quando ela está acordada.** Dormindo, ela
nem liga, está no briefing. Então "A gata concorda comigo" com a gata roncando é mentira.

Mas a ideia é boa demais para jogar fora: é a única vez que a Condessa e a gata ficam do mesmo lado.
…Tá. Registrado. Mudo de ideia assim: **a fala da gata pode existir, desde que o código só sorteie ela
quando a gata reagiu** (acordada, arrepiou). É um `if` só. Sem esse `if`, sou contra.

- **"Ele tem fã-clube. Eu tenho você. Empate."** Eu odeio admitir, mas é a melhor fala da mesa. É
  ciúme, é orgulho, e no meio escapa um "eu tenho você" que ela nunca diria em voz alta. É legenda, não
  voz. Funciona. Entra no meu `pokemon`, crédito seu.
- **"O rato amarelo", nunca "Pikachu":** comprado. Faz sentido psicológico (dizer o nome é reconhecer a
  fama) e nenhuma das minhas falas diz o nome. O "Choque do Trovão" cita o golpe, não ele. No inglês,
  "yellow rat", concordo.
- **"Abriu o emulador e o rato veio junto."** e o meu "Emulador aberto. E trouxe um passageiro amarelo."
  e o "Emulador aberto? Já trouxe o mascote junto." da Aqua: três versões da mesma fala. A sua é a mais
  limpa. Fico com a sua.
- **Faísca:** você quer ≤ 1 por sessão, eu tinha ≤ 1/h. O seu é mais raro e mais certo. Aceito. Junto
  o sustinho da Aqua com a sua olhada torta: primeiro o susto (ela mora na eletricidade), depois a
  olhada torta, como quem diz "foi de propósito, né".
- **Sorriso que escapa** (≤ 1/dia, depois de ~20 min, nunca de madrugada ou com o Pedro mal): é a
  minha parte favorita de tudo que foi proposto aqui, e eu não vou dizer por quê.
- **Placar recusado sozinha:** concordo com a recusa. Pensar e jogar fora também é método.

## O que eu retiro

- O sub-ramo `letsgo` ("O parceiro oficial dele"). Ninguém pediu, custa código, e o "Eu tenho você.
  Empate." já faz o serviço de reconhecer o bicho sem diminuir o Pedro.
- "Vai, treinador. Eu fico de técnica." Fraca perto da da Soryu.

## Proposta atualizada

```toml
[falas.pikachu]
pokemon = ["Choque do Trovão no meu palco? Não autorizei.",   # Kurisu
           "Amarelo, fofo e famoso. Concorrência desleal.",    # Kurisu + Aqua
           "Ele tem fã-clube. Eu tenho você. Empate."]         # Asuka
nintendo = ["Abriu o emulador e o rato veio junto.",           # Asuka (as três tiveram)
            "Ninguém chamou esse rato. ...Tá, pode ficar.",    # Kurisu
            "Visitante amarelo registrado. Não alimentem o roedor."]  # Kurisu
# só sorteada quando a gata reagiu (acordada); vale nos dois ramos:
gata = ["Ninguém convidou ele. A gata concorda comigo."]       # Asuka, com o if
```

Sem `{jogo}`. Nenhuma fala diz "Pikachu". Nenhuma fala do `nintendo` fala de jogo nem de Pokémon.
Inglês: a secretária traduz pelo sentido; "rato amarelo" = "yellow rat", "Choque do Trovão" =
"Thunderbolt".

Código (por ordem de valor):
1. **Prioridade:** chegada do Pikachu a ≤ 15 s do `game_on` → a `game_on` não fala naquela abertura
   (o rosto de cockpit continua). Consenso das três.
2. **Rosto antes da legenda:** olhada de lado para o Pikachu, sobrancelha erguida/olhos semicerrados,
   2–3 s, depois a legenda. Consenso.
3. **Habituação da legenda:** texto na 1ª chegada do dia (ou depois de 3 h sem emulador); nas outras,
   só a olhada de canto. Não é abro-mão, mas eu defendo.
4. **Contador de dias com o Pikachu** (um só): alimenta a regra 3 e a gata se acostumando da Aqua
   (arrepia e chia nos 5 primeiros dias, depois só abre um olho e olha feio).
5. **Faísca:** ≤ 1 por sessão, susto (Aqua) seguido de olhada torta (Asuka), sem texto.
6. **Sorriso que escapa** (Asuka): ≤ 1/dia, após ~20 min com ele no palco, nunca de madrugada nem com o
   Pedro mal; desvia o olhar logo depois. Sem texto.
7. **Saída:** olhada de saudade 1–2 s (Aqua) e ajeita a postura (Asuka). Sem texto; o `game_off` fala.
8. *extra*: log de uma semana (chegadas/dia, legendas do Pikachu mostradas, quantas o `LINE_GAP`
   engoliu) para ver se a regra 3 se justifica. Se não houver mais de 1 chegada/dia, eu retiro a regra.

## Não abro mão

1. **Honestidade:** nada de jogo ou Pokémon no ramo `nintendo`; fala que cita a gata só com o código
   conferindo que ela reagiu.
2. **Prioridade sobre `game_on`** na mesma abertura (já é das três, fica registrado).

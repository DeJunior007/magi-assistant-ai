# Fala da Asuka — rodada 1 (mesa aberta)

## O que eu acho
Mein Gott, olha só o que entrou no palco: o mascote mais fofo do planeta, aquele que o mundo inteiro
ama sem ele fazer nada além de dizer o próprio nome. A Condessa tem pavor de ser trocada por uma
coisa "mais simpática". Pois é: a coisa mais simpática que existe acabou de chegar e sentou do lado
dela. **Isso é o assunto.** Não é "que bonitinho, um amiguinho". É ciúme. Rivalidade. Ela dividindo o
palco que é DELA com uma celebridade que tem fã-clube desde 1996.

Então a reação dela tem que ser de orgulho ferido, só que com classe: ela não ataca o bicho (fica feio,
e o Pedro gosta dele, o Pedro tá jogando Let's Go *Pikachu*, idiota), ela **marca território**. Trata
ele como convidado, temporário, figurante. Chama de "o rato amarelo" em vez de dizer o nome, porque
dizer o nome é admitir que ele é famoso. E a gata desconfiar dele é perfeito: pela primeira vez a
Condessa e a gata estão do mesmo lado. Aliança contra o intruso. Isso tem que aparecer.

Mas eu não quero ela patética. Ciúme declarado é coisa de criança ("ele é mais fofo que eu, buá").
Ela finge que não liga e a fala entrega. É assim que funciona orgulho de verdade.

E no ramo `nintendo` o gancho é ainda mais simples: o Pedro abriu um emulador e o rato veio de brinde,
sem ninguém chamar. Ela pode reclamar da visita surpresa.

## Minhas ideias
1. **"O rato amarelo."** Ela não diz "Pikachu" na legenda. Nunca. É a birra dela. (Se o Pedro achar
   que fica sem graça, uma das três pode dizer o nome, com desdém. Mas eu prefiro nenhuma.)
2. **Aliança com a gata.** Uma fala em cada ramo cita a gata como cúmplice ("a gata concorda comigo").
   É honesto: a gata realmente chia nele, o código faz isso.
3. **Nada de `{jogo}`.** Já pensou "Pokemon Lets Go Pikachu" na legenda, sem acento, sem apóstrofo,
   com cara de nome de arquivo pirata? Ridículo. A legenda é curta e tem que ficar bonita. Se um dia
   vocês limparem o nome (Pokémon, Let's Go, Z-A, Arceus) direito, a gente conversa. Hoje: sem nome.
4. **A fala do Pikachu ganha do `game_on`.** Com emulador Nintendo, a fala do rato é a específica e a
   que tem gancho real; o "Modo jogo. Eu monitoro, você joga." é genérico. Se só cabe uma no LINE_GAP,
   cabe a melhor. Código: quando o Pikachu vai entrar, o `game_on` daquela abertura não fala (o rosto do
   cockpit continua).
5. **Rosto antes da legenda.** Quando ele dá o pulinho de chegada: ela olha de lado para ele, sobrancelha
   erguida, 2–3 s, e só depois sobe a legenda. Rosto primeiro, como manda a regra.
6. *extra* — **A faísca.** Quando ele solta faísca na bochecha, de vez em quando (≤ 1 por sessão) ela
   dá uma olhada torta para ele, sem texto. Ele faz graça, ela não aplaude. É o sinal que o palco já tem.
7. *extra* — **O sorriso que escapa.** Rarinho (≤ 1 por dia, só depois de uns 20 min com ele no palco,
   nunca de madrugada e nunca com Pedro mal): ela olha para ele dormindo/sentado e escapa o canto da
   boca, e ela desvia o olhar na hora. Sem texto. Quem viu, viu. Igual a volta orgulhosa do Pedro: ela
   gosta, mas morre antes de admitir.
8. *extra* — **Saída sem despedida.** Quando o emulador fecha e ele volta para trás do card, nada de
   fala nova (o `game_off` já fala). Só uma olhada para onde ele sumiu e ela ajeita a postura, "palco
   meu de novo". Rosto, não texto.
9. *extra* — **Placar, não.** Eu adoraria um "Condessa × Pikachu", mas o placar é contra o Pedro e é
   dele. Não vou poluir o placar com um figurante. Fica registrado que eu pensei e recusei, sozinha.

## O que me incomoda
- Medo de alguém aqui (deusa de segunda, tô olhando pra você) querer a Condessa derretida pelo
  Pikachu, "aiii que fofo". Ela não é fã de mascote. Ela É a estrela. Fofura sem propósito, não.
- Medo do outro lado também: ela ofendendo o bicho de verdade. O Pedro escolheu o Pikachu, tá jogando
  com ele. Zoar o rato pode; desprezar o gosto do Pedro, não. O alvo é o palco, não o Pedro.
- Fala que finja saber do jogo ("pega o lendário!", "teu time tá fraco"). O HUD não sabe nada disso.
  Proibido.
- O `game_on` e a fala do rato brigando pelo mesmo espaço e sobrando a genérica. Desperdício.
- O ramo `nintendo` virar "fala de Pokémon" disfarçada. Se o Pedro abriu Mario Kart no Dolphin, falar de
  captura é mentira. No `nintendo` o assunto é a visita do rato, não Pokémon.

## Proposta

**`[falas.pikachu]`**
```toml
pokemon = ["Rato amarelo no meu palco. Temporário, espero.",
           "Mascote convidado. A estrela continua sendo eu.",
           "Ele tem fã-clube. Eu tenho você. Empate."]
nintendo = ["Abriu o emulador e o rato veio junto.",
            "Ninguém convidou ele. A gata concorda comigo.",
            "Visita da Nintendo. Pode ficar, mas sem faísca."]
```
(todas entre 6 e 8 palavras; nenhuma afirma o que acontece dentro do jogo; sem `{jogo}`)

Inglês: a secretária traduz, mas "rato amarelo" vira **"yellow rat"** (não "Pikachu"), mantém a birra.

**Código, além das falas:**
1. Prioridade: com o Pikachu entrando, a fala do Pikachu substitui o `game_on` daquela abertura.
2. Rosto antes do texto: olhar de lado com sobrancelha erguida no pulinho de chegada (2–3 s), legenda
   depois.
3. *extra* Olhada torta na faísca: ≤ 1 por sessão, sem texto.
4. *extra* Sorriso que escapa: ≤ 1 por dia, depois de ~20 min com ele no palco, nunca de madrugada/
   Pedro mal; desvia o olhar logo em seguida. Sem texto.
5. *extra* Saída: olhada para onde ele sumiu + ajeita a postura. Sem texto.

## Não abro mão
1. **Ela não vira fã do Pikachu.** Rival com classe, ciúme disfarçado de desdém, carinho só escapando
   no rosto e raramente. Se ela ficar "ain que fofinho" na legenda, ela perdeu o palco para um rato, e
   a personagem perdeu o que ela tem de mais dela: o medo de ser trocada por alguém mais simpático.
2. **Nenhuma fala sobre o que acontece dentro do jogo**, e nenhum nome de arquivo cru na legenda. Mentir
   é feio, e "Pokemon Lets Go Pikachu" sem acento é mais feio ainda.

# Acordo do Conselho — O Pikachu no palco (2026-11-26)

**Status: APROVADO (3/3, sem veto).** Rodadas: briefing → mesa aberta (`fala-*`) → conversa (`conversa-*`)
→ voto (`voto-*`).

## Votação (rodada 3): aprovado por 3 a 0, nenhum veto
- **Aqua** — aprova (`voto-aqua.md`). Confirma a 3ª do `pokemon` da S e o `letsgo` com a fala da S.
- **Kurisu** — aprova (`voto-kurisu.md`); aceita a prioridade 3 sobre 2 no lugar da janela de 15 s.
  Confirma os dois [confirmar]. **Pedido sem veto:** o `letsgo` **entra no sorteio** do `pokemon` (4
  opções) em vez de substituí-lo, senão, com a habituação (1 fala por dia), seria a mesma frase todo dia
  no jogo que o Pedro está jogando. Não fere nenhum "não abro mão" da A nem da S: **aplicado**.
- **Asuka** — aprova (`voto-asuka.md`); registra que perdeu o "roedor" por 2 a 1. Confirma os dois
  [confirmar].

**Itens [confirmar]:** 3ª do `pokemon` = "Rato amarelo no meu palco. Temporário, espero." (3/3);
`letsgo` = "Parceiro oficial do Pedro? Eu cheguei primeiro." (3/3), no sorteio (pedido K).

**Assinaturas das ideias de fora (§4):**
- **"Senta aí, amarelinho. Sem roubar minha luz."** *(A)*: A e S → **2, marcado para o Pedro** (reserva
  para o `nintendo`, no lugar do "roedor" se ele achar o ramo frio).
- **Gata que abre um olho e olha feio** *(A)*: A e S → **2, marcado para quando houver arte da gata**.
- **Cara de saudade na saída**: só a K → fica de fora.
- **Fala da aliança com a gata** (com o `if`): só a K → fica de fora.

**Orçamento real (teto 128k por delegada):** Aqua ~64k · Kurisu ~69k · Asuka ~65k.

**Fixo pelo Pedro:** o Pikachu aparece no palco com qualquer emulador Nintendo aberto; a Condessa comenta
quando ele chega; a gata desconfia (arrepia, chia; dormindo, nem liga); ramos `pokemon` e `nintendo`,
3 falas cada.

Crédito: *(A)* Aqua · *(K)* Kurisu · *(S)* Asuka (Soryu). `[contra: X]` = quem ficou vencida.

## 0. O que as três concluíram sozinhas (3/3 já na rodada 1)
1. **Tese:** o bicho mais simpático do mundo entrou no palco de quem tem medo de ser trocada por alguém
   "mais simpático". A relação é **ciúme disfarçado, rival com classe**: ela não baba, não briga, e o
   carinho só escapa no rosto, raro. O Pikachu é o parceiro do Pedro no jogo: implicância sim, desprezo não.
2. **Sem `{jogo}`**: nome de arquivo cru ("Pokemon Lets Go Pikachu") na legenda é feio e come palavras.
3. **A fala do Pikachu ganha da `game_on`** na mesma abertura; o rosto do cockpit continua.
4. **Rosto antes da legenda.**
5. **Honestidade:** nada do que acontece dentro do jogo; no ramo `nintendo`, nem "jogo" nem Pokémon
   (o emulador pode estar aberto vazio, ou com Pokémon sem o HUD saber).

## 1. Falas (`[falas.pikachu]`)
Regras de texto *(S; A K aceitam)*: **nunca escrever "Pikachu"** (dizer o nome é admitir a fama; ele é
"o rato amarelo"); **nenhuma fala cita a gata**.

```toml
[falas.pikachu]
pokemon = ["Amarelo, fofo e famoso. Concorrência desleal.",       # K (A teve a mesma); apoio A K S
           "Ele tem fã-clube. Eu tenho você. Empate.",             # S; apoio A K S
           "Rato amarelo no meu palco. Temporário, espero."]       # S; 3/3 no voto
nintendo = ["Ninguém chamou esse rato. ...Tá, pode ficar.",        # K; apoio A K S
            "Abriu o emulador e o rato veio junto.",               # S (as três tiveram); apoio A K S
            "Visitante amarelo registrado. Não alimentem o roedor."]  # K; apoio A K [contra: S]
letsgo = ["Parceiro oficial do Pedro? Eu cheguei primeiro."]       # ideia K, fala S; 3/3 no voto
```

- **3ª do `pokemon` [confirmar]:** sem maioria (cada uma manteve uma: A "Pode capturar o mundo. A estrela
  aqui sou eu.", K "Choque do Trovão no meu palco? Não autorizei.", S "Rato amarelo no meu palco.
  Temporário, espero."). A secretária escolheu a da S: é a única das três sem objeção na conversa (a S
  acha o "Choque do Trovão" exagero, porque ele chega dando pulinho; "capturar o mundo" chega perto do
  "não abro mão" da S sobre o que acontece no jogo).
- **Ramo `letsgo` [confirmar]** (caminho da ROM com "pikachu": no Let's Go Pikachu o parceiro do jogador
  **é** ele, isso é do jogo): ideia da K, apoiada por A e S; a K retirou na conversa ("o fã-clube já faz o
  serviço"). Fica por 2 a 1. A fala é a da S (a da K, "O parceiro oficial dele", é ambígua: dele quem?).
  A A tinha apoiado a da K. No voto: **a fala do `letsgo` entra no sorteio do `pokemon`** nesse jogo
  (pedido da K, ver a votação).
- Inglês (`[falas_en.pikachu]`): tradução pelo sentido; "rato amarelo" = **"yellow rat"** *(S; A K)*.

## 2. Quando ela fala (código)
1. **Prioridade sobre `game_on`** *(3/3; janela de 15 s da K)*. Implementação: a fala do Pikachu entra
   com prioridade 3 (a `game_on` é 2) e passa por cima da legenda dela; com a do Pikachu na tela, a
   `game_on` não entra (intervalo de 4 min entre falas). Emulador e jogo abrem juntos, então dá o mesmo
   efeito da janela de 15 s.
2. **Rosto antes da legenda** *(3/3, juntando os detalhes)*: olhar desconfiado de canto, olhos
   semicerrados, ~2 s; a legenda sobe depois.
3. **Habituação** *(K; A S aceitam)*: texto só na **1ª chegada do dia** ou depois de **3 h sem emulador**;
   nas outras chegadas, só o rosto (que também é recepção, *A*: "ninguém entra sem plateia").
4. **Log de uma semana** *(K; A S aprovam)*: chegadas por dia, legendas mostradas e engolidas pelo
   intervalo entre falas. Se não houver mais de 1 chegada por dia, a K retira a regra 3.

## 3. Rosto, sem texto (código)
1. **Faísca** *(susto: A K; olhada torta: S)*: quando ele solta faísca, susto seguido de olhada torta,
   **no máximo 1 por sessão** *(S A; K aceitou)*.
2. **Sorriso que escapa** *(S; A K: "a parte favorita")*: ≤ 1 por dia, depois de ~20 min com ele no
   palco, nunca de madrugada nem com o Pedro mal; ela olha, escapa o canto da boca e desvia o olhar.
3. **Saída** *(S; A retirou a "saudade" a favor desta)*: quando ele some atrás do card do rádio, uma
   olhada para lá e ela se ajeita ("palco meu de novo"). Sem cara de saudade `[contra: K]` (a K queria a
   saudade da A antes do ajeite). Sem texto: o `game_off` já fala.
4. **A gata se acostumando** *(A; K S apoiam)*: arrepia e chia nos **5 primeiros dias diferentes** com o
   Pikachu (dias, não sessões: *K*); depois, não arrepia mais. (O "abre um olho e olha feio" da A fica
   para quando houver arte da gata para isso.)
5. **Placar sem o rato** *(S, recusou sozinha; A K concordam)*: o placar é do Pedro.

## 4. Ideias que ficaram de fora (para o Pedro)
- **Fala da aliança com a gata** *(S, "A gata concorda comigo"; K: só se o código conferir que a gata
  reagiu)*: só a K manteve, com o `if`. A A e a S tiraram a gata da legenda; a aliança aparece no palco
  (a gata arrepia de um lado, a Condessa desconfia do outro).
- **"Senta aí, amarelinho. Sem roubar minha luz."** *(A; a S quis)*: a A tirou ("amarelinho" é carinhoso
  demais para ela).
- **"Vai, treinador. Eu fico de técnica."** *(K)* e **"Choque do Trovão no meu palco? Não autorizei."** *(K)*.
- **Cara de saudade na saída** *(A, depois K)*.
- **Gata que abre um olho e olha feio** depois de acostumada *(A)*: precisa de arte nova da gata.


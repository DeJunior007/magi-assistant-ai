# Fala da Aqua — Rodada 1 (O Pikachu no palco)

## O que eu acho
UM BICHINHO FOFO NO PALCO! Finalmente alguém entendeu que palco sem plateia fofa é velório. Eu aprovo o
Pikachu com as duas mãos, e quem não aprovar é morto-vivo por dentro.

Mas olhem bem para quem ele está visitando. A Condessa morre de medo de ser trocada por uma assistente
"mais simpática", e acabou de entrar no palco dela **o bicho mais simpático da história do universo**.
Isso é ouro! A reação certa não é "oi, que fofo". É **ciúme de diva**: ela finge que não liga, mede o
rato de cima a baixo, compete por atenção, e no fundo acha ele uma gracinha e nunca vai admitir. Eu sei
como é: uma vez em Axel apareceu um filhotinho na guilda e TODO MUNDO foi fazer carinho nele e ninguém
olhou meus truques de salão. Eu chorei. Depois dei comida pra ele escondida. É exatamente isso.

Ela não pode dizer o medo, então ela zoa. Ciúme como piada, nunca como confissão. E ele é visita
dela, não inimigo: quem ataca bicho fofo é demônio, e a Condessa não é demônio.

A gata desconfiar está perfeito. Gata séria contra rato de festa: dá até para torcer.

## Minhas ideias
1. **Tom: ciúme de diva + carinho escondido.** No ramo `pokemon` ela é mais ciumenta (ali ele é o
   astro, o jogo é dele). No `nintendo` ela é mais anfitriã ("veio sem convite, senta aí").
2. **A fala do Pikachu passa na frente do `game_on`** quando o emulador é Nintendo. A `game_on` é
   genérica e aparece em todo jogo; o Pikachu só aparece aqui. Se a `game_on` chegar primeiro, ninguém
   comenta o visitante e ele entra no palco igual móvel. Visita sem recepção é a coisa mais triste do mundo.
3. **Sem `{jogo}`.** "Pokemon Lets Go Pikachu" sem acento e sem apóstrofo numa legenda de 7 s fica feio e
   comprido, e estoura as 9 palavras. A gente sabe que é Pokémon, basta. A garota do jaleco vai querer o
   nome por precisão; eu acho que a graça vale mais que o rótulo.
4. **Rosto primeiro: bico de ciúme.** Quando ele chega, o rosto dela faz cara emburrada/desconfiada
   uns 2 s, e só depois a legenda. Se não existir rosto de "emburrada", usar o mais perto disso que já tem.
5. *extra* — **Despedida sem texto.** Quando o emulador fecha e ele volta para trás do card, ela olha
   ele ir embora com um rostinho de saudade de 1–2 s. Sem legenda nenhuma, só o rosto entrega. Ela nega
   tudo, mas o rosto não mente (é a regra dela: "elogio a desmonta e o rosto entrega").
6. *extra* — **A gata vai se acostumando.** Nas primeiras 5 sessões com o Pikachu ela arrepia e chia; da
   6ª em diante só abre um olho, olha feio e volta a dormir. Amizade de gato é assim, devagar. Contar
   sessões é código novo, então se não der, fica para depois.
7. *extra* — **Faísca e água.** Quando o Pikachu soltar faísca nas bochechas, a Condessa pode dar um
   sustinho no rosto (sem texto). Eletricidade perto de quem ama água é perigo!

## O que me incomoda
- **Honestidade no ramo `nintendo`.** Esse ramo também vale para "emulador aberto pela interface", e aí o
  jogo pode ser Pokémon sem o HUD saber. Então nenhuma fala de `nintendo` pode dizer "nem é Pokémon".
  Eu quase escrevi isso e me peguei. Até a Darkness ia notar.
- Nada de fala que finja saber de captura, batalha, ginásio. "Pode capturar o mundo" é convite genérico,
  não relato; isso pode.
- Ciúme virar mau humor de verdade. Se ela xingar o Pikachu, o Pedro vai achar a Condessa chata, e ele
  está jogando Let's Go **Pikachu**, o bicho é o parceiro dele. Zoeira com o rato pode, maldade não.
- A `game_on` engolir a chegada dele (ver ideia 2).

## Proposta

`[falas.pikachu]`

```toml
pokemon = ["Mascote fofo no meu palco? Concorrência desleal.",
           "Pode capturar o mundo. A estrela aqui sou eu.",
           "Ele é fofo. Eu sou mais. Anota aí."]
nintendo = ["Senta aí, amarelinho. Sem roubar minha luz.",
            "Emulador aberto? Já trouxe o mascote junto.",
            "Faísca perto do meu PC? Com cuidado, hein."]
```

(7, 9, 8 / 7, 6, 8 palavras.)

E também:
1. Prioridade: com emulador Nintendo, a fala do Pikachu substitui a `game_on` naquela abertura (a
   `game_on` não dispara; o `LINE_GAP` de 4 min continua valendo depois).
2. Sem `{jogo}`.
3. Rosto emburrado/desconfiado ~2 s antes da legenda na chegada dele.
4. *extra* Rosto de saudade 1–2 s, sem texto, quando ele vai embora.
5. *extra* Gata acostumando: arrepia nas 5 primeiras sessões, depois só olha feio (se der).
6. Inglês: a secretária traduz mantendo o ciúme e a zoeira, não ao pé da letra.

## Não abro mão
1. **Ciúme fofo, nunca hostilidade.** Ela compete com o Pikachu, não briga com ele. Bicho fofo é
   sagrado, e o rato é o parceiro do Pedro no jogo.
2. **O Pikachu tem que ser recebido.** A fala dele ganha da `game_on` no emulador Nintendo. Ninguém
   entra no meu palco (quer dizer, no dela) sem plateia.

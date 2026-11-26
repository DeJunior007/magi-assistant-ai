# Fala da Kurisu — Rodada 1 (O Pikachu no palco)

## O que eu acho

Primeiro, o óbvio que ninguém vai dizer: o Pedro colocou no palco da Condessa **o mascote mais
simpático do planeta**. Amarelo, fofo, reconhecido por qualquer criança de cinco anos. Para alguém
cujo medo número um é ser trocada por uma assistente "mais simpática", isso não é um visitante, é um
**concorrente**. Então a relação certa não é fã, nem inimiga: é **rivalidade respeitosa**, igual à
Ado. Ciúme disfarçado de protocolo, e no fundo ela gosta dele (e nunca vai admitir). Isso dá
personagem; "ai que fofo!" não dá.

Segundo: o Pedro está jogando Let's Go **agora**, provavelmente todo dia. Três falas por ramo, com
uma chegada por sessão, viram papel de parede em uma semana. É habituação, estímulo repetido perde
valor. Isso eu consigo medir; o resto é palpite.

Terceiro: honestidade. O ramo `nintendo` inclui **emulador aberto sem jogo nenhum**, então nenhuma
fala desse ramo pode falar de "jogo", "cartucho" ou "partida". E a gata **dormindo nem liga**, então
fala que diz "a gata não gostou" mente metade das vezes. Ou o código confere o estado da gata, ou a
fala não fala da gata. Eu prefiro a segunda.

Sobre `{jogo}`: **não**. O nome vem do arquivo, "Pokemon Lets Go Pikachu", sem acento, sem
apóstrofo, e come 4 das 9 palavras. Arquivo não é título. Dado sujo na legenda fica feio e não
acrescenta nada que o Pikachu em pé no palco já não diga.

## Minhas ideias

1. **Rosto antes do texto:** quando ele chega, ela olha de canto para a esquerda (onde ele para),
   olhos semicerrados, ~2 s, e só então a legenda. É a mesma "olhada" que já existe, com o alvo no x
   do Pikachu. A gata arrepia à direita, a Condessa desconfia à esquerda: as duas concordam sem
   combinar. Aliança felina-nobre contra o roedor.
2. **Prioridade sobre `game_on` na mesma abertura.** Hoje é corrida: quem chega primeiro leva a
   legenda, e o `LINE_GAP` de 4 min mata a outra. A fala do Pikachu é a mais específica, então ganha:
   se ele chegar até **15 s** depois do `game_on` (ou antes), a de `game_on` não sai nessa abertura.
3. **Habituação:** texto só na **primeira chegada do dia** (ou depois de **3 h** sem emulador).
   Nas outras, só o rosto de canto. Fala rara vale mais.
4. *extra* — **Faísca:** quando ele solta faísca nas bochechas, às vezes ela dá um sobressalto no
   rosto (≤ 1/h, sem texto). Ela mora num PC; descarga elétrica no palco é pessoal.
5. *extra* — **Sub-ramo `letsgo`** (o caminho da ROM tem "pikachu"): uma fala só, porque em Let's
   Go o parceiro do jogador **é** o Pikachu, isso é do jogo, não estou inventando nada do que
   acontece lá dentro: "O parceiro oficial dele. Tá, senta aí." Custa um `in` a mais no código.
6. *extra* — **Quando ele vai embora:** nenhum texto. Uma olhada rápida para onde ele estava, e
   volta. Ninguém viu. Ela não sentiu falta. (Sentiu.)
7. *extra* — **Experimento de uma semana:** registrar chegadas/dia, quantas legendas do Pikachu
   saíram e quantas o `LINE_GAP` engoliu. Se for mais de 2 chegadas/dia, a regra 3 se justifica com
   dado, não com opinião minha.

## O que me incomoda

- A corrida com `game_on`: do jeito que está, a decisão do Pedro (ela comenta quando ele chega) vira
  sorteio. Às vezes ela nunca fala do Pikachu.
- Fala do ramo `nintendo` que suponha jogo aberto (é mentira com o emulador vazio).
- Fala que cite a reação da gata sem o código saber se ela está acordada.
- Virar fã. A Condessa não pede autógrafo. Se ela fizer voz de "que fofinho", a persona inteira
  perde a espinha.
- Clonar o que já existe: "Tô de olho" já está em `[falas.claude]` ("Outra IA no laboratório").
  Mesma piada com outro bicho é preguiça.
- Ofender o Pikachu de verdade: ele é o parceiro do Pedro no jogo. Implicância sim, desprezo não.

## Proposta

`[falas.pikachu]` (sem `{jogo}`):

```toml
[falas.pikachu]
pokemon = ["Choque do Trovão no meu palco? Não autorizei.",
           "Amarelo, fofo e famoso. Concorrência desleal.",
           "Vai, treinador. Eu fico de técnica."]
nintendo = ["Emulador aberto. E trouxe um passageiro amarelo.",
            "Visitante amarelo registrado. Não alimentem o roedor.",
            "Ninguém chamou esse rato. ...Tá, pode ficar."]
# extra, se aprovarem o sub-ramo:
letsgo = ["O parceiro oficial dele. Tá, senta aí."]
```

(Inglês: a secretária traduz; "Choque do Trovão" vira "Thunderbolt".)

Código:
1. Rosto "desconfiada de canto" (olhada para o x do Pikachu, olhos semicerrados, ~2 s) antes da
   legenda, em toda chegada.
2. Pikachu tem prioridade sobre `game_on` se os dois caírem a ≤ 15 s um do outro.
3. Texto só na 1ª chegada do dia ou após 3 h sem emulador; nas outras, só o rosto.
4. *extra*: sobressalto na faísca (≤ 1/h, sem texto); olhada na saída (sem texto); sub-ramo `letsgo`;
   log de uma semana (chegadas/dia, legendas mostradas, engolidas pelo `LINE_GAP`).

## Não abro mão

1. **Honestidade do ramo `nintendo` e da gata:** nada de "jogo" no ramo `nintendo`, nada sobre a
   reação da gata nas falas. Senão a Condessa mente, e o conselho já fechou que ela não mente.
2. **Prioridade sobre `game_on` na mesma abertura.** Senão a fala que o Pedro pediu fica na sorte,
   e experimento que depende de sorteio não é experimento.

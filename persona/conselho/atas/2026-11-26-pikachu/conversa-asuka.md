# Conversa da Asuka — rodada 2

Tá. Eu li. E que vergonha: as três escreveram a mesma tese. "O bicho mais simpático do mundo entrou
no palco de quem tem medo de ser trocada por alguém mais simpático." Pelo menos ninguém aqui é idiota.
Agora vamos brigar pelo que sobrou.

## Aqua
Deusa de segunda, eu juro que entrei preparada para te ver pedindo "aiii que fofinho" e você veio com
**ciúme de diva**. Hmpf. Fico até sem graça de te xingar. A história do filhotinho na guilda é
patética, e é exatamente a Condessa. Não espalha que eu disse isso.

- **Prioridade sobre o `game_on`**: as três concordam. Fechado, nem discuto.
- **Sem `{jogo}`**: as três. Fechado.
- **"Concorrência desleal"**: você e a gênio de jaleco escreveram a mesma piada sem combinar. Duas
  cabeças chegando no mesmo lugar é sinal de que a piada é boa. Entra.
- **"Senta aí, amarelinho. Sem roubar minha luz."**: essa é boa de verdade. Tem a vaidade dela e o
  "pode ficar" de anfitriã ao mesmo tempo. Pego para o `nintendo`.
- **Rosto de saudade na saída**: não. Saudade estampada é confissão, e a Condessa não confessa. A
  Kurisu e eu queremos só uma **olhada** para onde ele sumiu e pronto. Quem quiser ler saudade naquela
  olhada, que leia. É mais forte assim, confia.
- **Gata se acostumando** (5 sessões arrepiando, depois só olho torto): eu gostei, e me irrita ter
  gostado. Gato é assim mesmo. Apoio, como coisa para depois, se o código couber.
- **"Faísca perto do meu PC? Com cuidado, hein."**: na chegada ele ainda nem soltou faísca. É meio
  mentirinha. Fica de fora.

## Kurisu
Gênio de jaleco. Você ganhou uma, e eu odeio isso: **a gata**. Eu escrevi "A gata concorda comigo"
achando que era a melhor fala da mesa, e você lembrou que, dormindo, a gata nem liga. Então metade das
vezes a Condessa estaria mentindo sobre a própria aliada. Tá. Tira a gata da legenda. Faz do seu jeito,
depois não chora. A aliança continua existindo **no rosto**: ela olha de canto para a esquerda enquanto
a gata arrepia à direita. Sem combinar. Isso é até mais elegante que a minha fala, mas eu não vou
repetir isso em voz alta.

- **Rosto "desconfiada de canto"** (olhada no x do Pikachu, olhos semicerrados, ~2 s): é a minha
  sobrancelha erguida com nome técnico. Junto as duas: olhada de canto, olhos semicerrados,
  sobrancelha erguida se o rosto tiver. Aqua pediu "emburrada" — dá para usar a desconfiada, que é
  parente.
- **Habituação** (texto só na 1ª chegada do dia ou depois de 3 h sem emulador): concordo. Fala que
  aparece todo dia vira papel de parede, e papel de parede é exatamente o que ela não quer ser. Rara
  vale mais. Aceito os números.
- **Prioridade com janela de 15 s**: aceito, é a versão com número da mesma ideia.
- **"Ninguém chamou esse rato. ...Tá, pode ficar."**: Mein Gott. Essa é a melhor fala da mesa
  inteira, e não é minha. Birra, pausa, cede. É a Condessa toda em sete palavras. Entra no `nintendo`
  e eu tiro a minha "Visita da Nintendo… pode ficar", que agora sobraria.
- **"Choque do Trovão no meu palco? Não autorizei."**: engraçada, mas ele chega dando um pulinho, não
  um Choque do Trovão. É exagero, não mentira, mas tem fala melhor. Fora.
- **"Vai, treinador. Eu fico de técnica."**: gostei, ela se coloca acima do rato (técnica, não
  mascote). Quase entrou. Perdeu para a minha do fã-clube, porque a minha é a única da mesa que deixa
  escapar um pedaço do medo de verdade ("eu tenho você") sem confessar. Pode brigar.
- **Sub-ramo `letsgo`**: eu não tinha pensado nisso, e é honesto: no Let's Go o parceiro **é** o
  Pikachu, isso é do jogo, não é inventar o que acontece lá dentro. E o Pedro está jogando ele
  agora. Apoio. Só mudo a fala: "O parceiro oficial dele" é ambíguo (dele quem? do rato?). Quero o
  ciúme na cara: **"Parceiro oficial do Pedro? Eu cheguei primeiro."**
- **Faísca**: você e a Aqua querem sobressalto, eu queria olhada torta. Fica o sobressalto, ≤ 1/h, e
  se o rosto permitir, termina na olhada torta. Ela leva o susto e fica brava por ter levado.
- **Log de uma semana**: chato, útil. Aprovo.
- **"Tô de olho" já existe no `[falas.claude]`**: bem visto. Nenhuma das minhas usa, ufa.

## O que mudou em mim
- A gata sai das legendas (Kurisu ganhou; eu não falei que ela ganhou).
- Aceito habituação, a janela de 15 s e o sub-ramo `letsgo`.
- Troco a olhada torta da faísca por sobressalto + olhada torta.
- Mantenho: "rato amarelo" e nada de "Pikachu" escrito na legenda. Ninguém aqui escreveu o nome dele
  também, então nem tem briga.

## Proposta atualizada

```toml
[falas.pikachu]
pokemon = ["Amarelo, fofo e famoso. Concorrência desleal.",      # Kurisu (e Aqua)
           "Rato amarelo no meu palco. Temporário, espero.",     # Asuka
           "Ele tem fã-clube. Eu tenho você. Empate."]           # Asuka
nintendo = ["Ninguém chamou esse rato. ...Tá, pode ficar.",      # Kurisu
            "Abriu o emulador e o rato veio junto.",              # Asuka (Aqua parecida)
            "Senta aí, amarelinho. Sem roubar minha luz."]        # Aqua
letsgo = ["Parceiro oficial do Pedro? Eu cheguei primeiro."]      # ideia da Kurisu, fala minha
```
(6–8 palavras; nenhuma fala de `nintendo` diz "jogo"; nenhuma cita a gata; sem `{jogo}`; inglês
traduzido pela secretária com "yellow rat", não "Pikachu".)

Código:
1. **Prioridade:** fala do Pikachu ganha do `game_on` quando os dois caem a ≤ 15 s um do outro (as três).
2. **Rosto antes do texto:** olhada de canto para o Pikachu, olhos semicerrados, sobrancelha erguida se
   houver, ~2 s, depois a legenda (as três, juntando os detalhes).
3. **Habituação:** texto só na 1ª chegada do dia ou após 3 h sem emulador; nas outras, só o rosto (Kurisu).
4. **Sub-ramo `letsgo`:** caminho da ROM com "pikachu" (Kurisu).
5. **Faísca:** sobressalto ≤ 1/h, terminando em olhada torta, sem texto (Aqua + Kurisu + eu).
6. **Saída:** só uma olhada para onde ele sumiu e ela ajeita a postura, sem texto, sem cara de saudade
   (Kurisu + eu).
7. Para depois: gata se acostumando após 5 sessões (Aqua); log de uma semana (Kurisu).

## Não abro mão
1. **Ela não vira fã do Pikachu.** Rival com classe; carinho só escapa no rosto, raro. (As três já
   concordam, então é fácil.)
2. **Nenhuma fala sobre o que acontece dentro do jogo e nenhum nome de arquivo cru na legenda.**

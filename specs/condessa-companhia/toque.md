# Tocar nela: regiões e passeio pela mão (2026-12-31)

**Pedido do Pedro:** "os cliques nela têm que ter reação adversa dependendo da região" e "segurar o clique na mão
e ir levando ela a algum lugar legal também, com ela reagindo".

## Como ficou
- **Regiões** (`companhia/alvos.py`): rosto, cabelo, botas, chaveiro, ombro, mão e corpo. Cada uma responde em todo
  clique, com gesto e fala próprios, e piora no 2º e no 3º seguido (`cliques.GESTO_DA`). Do Claude trabalhando ela
  só fala de meia em meia hora.
- **Pela mão** (`companhia/mao.py`, `CondessaAtor.levar`): segurar a mão e puxar. Ela vai atrás do mouse, muda de
  piso se o mouse ficar no outro, reclama de puxão e de parede. Solta perto do PC, da gata, do braseiro, da varanda
  ou de casa, faz o que se faz ali; no meio do nada, volta sozinha. Só de pé, livre e acordada.
- **Jogar para cima** (`wired/voo.py`, `companhia/jogar.py`; pedidos do Pedro: "quero poder jogar a gata pra cima e
  ela ter física, mas sempre cair de pé" e "tenho que poder mandar a Condessa pra cima também"). Uma física só para as
  duas: a velocidade vem do mouse ao soltar, com peso, parede, teto e os dois pisos (quem passa do de cima cai nele).
  Tudo em curva (Pedro: "ficou muito rápida, tinha que ser bem mais soft, com curvas de velocidade, não dura"): sai
  acelerando, flutua no alto, cai com limite e freia antes do chão; na mão, uma mola.
  - **A gata:** pega por qualquer parte. Dá uma volta contínua (devagar, depressa, devagar), prevista para acabar antes do
    chão; o giro só usa as cores do desenho dela. Caindo em cima da Condessa ou de um móvel, dá um pulinho para o lado; depois volta andando.
  - **A Condessa:** puxar para cima pelo corpo, ombro, botas ou mão. O corpo dela **não gira** (regra de `subidas.md`):
    cara de susto na mão, braços para cima no ar. No rosto e no cabelo, arrastar continua sendo carinho.
  - Durante o carinho da Condessa, a gata não sai da mão dela.
- **Botão direito:** o menu da conversa.
- Falas: `persona/falas/clique-3.toml` (`c2` e `c13`) e `clique-4.toml` (`c14`).

## Falta
- A pose dela de braço esticado sendo levada (hoje é o andar de sempre). Pede folha nova do AI Studio e o ok do
  Pedro antes de entrar.
- Os desenhos dela sendo segurada e no ar ("novas imagens e frames pra ela sendo segurada era bom também"): hoje são
  a `surpresa` e o `pulinho`. Na fila de arte (`FILA.md` do condessa-pet); o Pedro vê antes de entrar.
- O mesmo no overlay (com jogo aberto).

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
- **Botão direito:** o menu da conversa.
- Falas: `persona/falas/clique-3.toml` (`c2` e `c13`).

## Falta
- A pose dela de braço esticado sendo levada (hoje é o andar de sempre). Pede folha nova do AI Studio e o ok do
  Pedro antes de entrar.
- O mesmo no overlay (com jogo aberto).

# Telas dos computadores do santuário — aprovação de 2026-12-10

Pedido do Pedro (2026-12-10): "hoje temos computadores diferentes, o Cyberpunk tem até o do netrunner, mas as
telas não têm animação nenhuma. Seria legal passar animações soft legais, ou imagens (print) do jogo atual,
se for o caso, ou a soft do gênero em execução, caso não tenha."

## As telas

| Cenário | Computador | Onde (px QHD, ≈; medir na arte) |
|---|---|---|
| quarto de sempre | o quiosque do gato | `santuario_pontos.QUIOSQUE_TELA` (1651, 769, 71, 53) |
| Night City (cenário inteiro) | os 2 monitores do netrunner | ≈ (1010–1083, 794–843) e (1090–1166, 794–843) |
| Lumiose (cenário inteiro) | o terminal antigo | ≈ (1652–1734, 767–823) |

## Decisões (respostas do Pedro)

- **D1 — Com jogo aberto:** **prints do jogo atual, senão o gênero.** As capturas da Steam daquele jogo
  (`santuario_animados.pasta_capturas`/`listar_capturas`) se revezam na tela, entrando com um esmaecer,
  pixeladas na grade da tela, com scanline. Sem captura daquele jogo, uma animação suave do gênero dele
  (`santuario_generos`; RPG: mapinha, FPS: radar, corrida: velocímetro…).
- **D2 — Sem jogo:** **só quando ela usa o PC.** Fora da rotina do PC as telas ficam quase apagadas (só um
  brilho e a scanline); na rotina `pc` (o quiosque no quarto; o netrunner plugado no Night City) elas ganham
  vida: digitando, linhas subindo, cursor piscando, o gato do quiosque piscando.
- **D3 — Arte:** **AI Studio + código.** As figuras (o gato piscando, os ícones e mapinhas dos gêneros) saem
  do AI Studio com a ref do Pedro, para aprovação em `condessa-pet/pixel-art/aprovacao/telas/`. O abstrato
  (linhas de código, gráfico, cursor, scanline, clarão da troca, esmaecer) o código desenha, em pixel art.

## Regras que valem (memória)

- Nada seco: entrar, trocar e sair com animação e o "tcham".
- Itens de um jogo só com ele ativo.
- Na GPU, o que brilha vai na camada `vivo` (luz própria); teto de 2% de GPU e de CPU parado.

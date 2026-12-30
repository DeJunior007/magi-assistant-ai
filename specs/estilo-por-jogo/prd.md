---
tema: estilo-por-jogo
projeto: magi-assistant-ai
tamanho: completo
modo: direto
estado: pronto (falta ver a luz com um jogo de verdade aberto)
atualizado: 2026-12-30
---
# Estilo por jogo: luz que não se desliga, Ayanami por jogo, acessórios e enfeites de todos os gêneros

Pedido do Pedro (2026-12-29): terminar os acessórios e enfeites de todos os gêneros, a Ayanami com um estilo por
jogo e a luz (shaders), que não aparecia em jogo nenhum. Sobre a luz: tirar o desligamento automático e deixar um
interruptor manual escondido no gato do canto superior esquerdo (segurar 2 s: ele pisca e liga ou desliga).

## O que estava errado na luz (medido em 2026-12-29 no HUD aberto)

`luz.morta = "não coube no teto nem no último degrau (1.22% de GPU, 129 MB)"`, p95 do quadro 17,9 ms (teto 12 ms).
A placa estava dentro do teto (2% e 400 MB); só o tempo do quadro na thread da interface passou, a `Escada` desceu até
a CPU e a luz ficou morta até reabrir o HUD. Simulado na placa com a arte instalada, Night City e Lumiose acendem a luz.

## Critérios de pronto

| # | Antes → depois | Prova |
|---|---|---|
| P1 | a proteção desliga a luz sozinha → medida ruim nunca desliga nem baixa os efeitos | teste com medida ruim por 60 s: luz inteira |
| P2 | placa ocupada 3 s matava a luz → ela descansa e volta sozinha | teste |
| P3 | sem interruptor → segurar o gato 2 s pisca e alterna; a escolha fica gravada | teste do gesto e da gravação |
| P4 | um cartaz só → o cartaz da Ayanami troca pelo jogo ou gênero, animado, com o tcham | teste + imagem |
| P5 | nenhum acessório de gênero → os 11 com sprite nas vistas | prévia por gênero |
| P6 | 4 gêneros e meio com enfeite → os 11 | pastas em `generos/` + prévia |

## Fora do escopo

Personalidade, lacre, chaves e lanterna da Ayanami (D11 a D17); enfeites dos jogos específicos (Witcher 3, RDR2,
Sonserina, LEGO); os ajustes "depois vemos" dos enfeites prontos.

## Quem usa hoje

- `Escada`/`DEGRAUS`/`luz_jogo = "baixa"`: `santuario_gpu_luz`, `santuario_gpu_check.py`, testes de `test_santuario_gpu.py` → mudam junto.
- `luz.morta`: ferramentas de checagem e `gamerhud.luz_pronta` (abertura) → a abertura passa a aceitar luz desligada à mão.
- Clique no canto do gato: nenhum alvo hoje → livre. `hit` não muda.
- `papel.png`: continua o cartaz de sempre; o do jogo vai por cima.
- `pedir_telas(appid, genero)`: já traz o id do jogo ou gênero; o cartaz usa o mesmo.

## Decisões

- O disjuntor (o HUD morreu com a placa recém-ligada) fica: evita o HUD cair em laço. O gato passa por cima dele.
- Cartazes: identidade maid-cavaleira (decisão de 2026-12-10), não os 17 de 03/12 (a personagem antiga).
- Arte só do AI Studio ou recortada de protótipo aprovado, nunca pintada à mão. Arte fica fora do repo.

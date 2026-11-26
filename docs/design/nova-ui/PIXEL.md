# Nova UI "pixel edition" (tela principal) — 2026-11-09

Mockup do Pedro (fora do repo): `~/Downloads/nova-ui/image.png`, **1672×941, a mesma grade do mockup
de 2026-10-08** (base 1920 = valor × F, F = 1920/1672). O centro vira um **palco** em pixel art onde
a Condessa mora (sprite + balão). Tudo é desenhado ao vivo no QPainter (`hud/wired/main_screen.py`,
`palco.py`, `kit.py`, `theme.py`); a imagem do mockup não é usada como fundo.

As imagens são geradas por IA: valores congelados (7 %, 53 °C, 15:03…) e textos com erro (no
`…3_13PM.jpg`: "INTEL CODE", "GIBARYTE", "swop", "dick"…). Copiamos desenho, cores e hierarquia; os
textos e valores vêm dos dados reais.

Conferência: `.venv/bin/python hud/tools/nova_ui_pixel_check.py ~/Downloads/nova-ui/image.png
scratch/nova-ui-pixel` (render 1672×941 e 2560×1440, lado a lado, sobreposição, diferença).

## Caixas (externas, com a moldura de 2 px por dentro) — medidas por bordas no mockup

| bloco | antes (mockup) | agora (mockup) |
|---|---|---|
| MAGI SYSTEM | 23,125 440×353 | 16,132 469×348 |
| · botão LED | ≈ 345,140 103×27 | 332,143 137×33 |
| · MELCHIOR / BALTHASAR / CASPER | 38,y 410×84 | 33,{191, 287, 381} 436×84 |
| SYSTEM ACTIVITY | 23,493 440×218 | 16,495 462×198 |
| NETWORK | 23,727 440×132 | 16,703 462×163 |
| CAM 01 | 482,125 509×428 | **saiu → palco** |
| CONDESSA | 1012,125 310×428 | **saiu → balão no palco** (ver abaixo) |
| LOAD HISTORY | 482,572 509×287 | 491,645 546×225 (gráfico 556..1008 × 697..825) |
| UNIT SPEC + PILOTS | 1012,572 310×287 | 1052,646 351×247 (pilotos 1070,{834, 862} 320×24) |
| NOW PLAYING | 1340,125 310×240 | 1360,132 296×247 (capa 1381,187 87×88; botões 1380+46,5·i, 327, 37×35) |
| RÁDIO AYANAMI | 1340,381 310×478 | 1360,390 296×215 (Rei 1511,421 126×128) |
| PALCO | — | 465,108 → 1672,899 (o centro e o canto de baixo à direita; cards por cima) |
| · espaço da Condessa | — | 765,284 272×272 (pés no piso da ponte, y ≈ 556); clique = "face" |
| · balão de fala | — | 615,194 302×90 |
| topo: gato (logo) | — | 25,14 (22×21 células de 3,35) |
| topo: título | 23,26 Shippori 40 | 126, base 53,5 · Zen Kaku 500 36 + "MAGI GAMER // …" mono 13 |
| topo: "私は、ここにいる。" | texto solto 650..1039 | caixa 608,19 442×78 |
| topo: LEARNING | 1068,30 196×52 | 1074,19 244×68 (livro em pixel) |
| topo: data + relógio | 1296,18 356×74 | relógio Barlow 600 58 à direita em 1621, segundos rosa em 1632 |
| linha do topo | y 100 (1 px) | y 101 (2 px) 30..1645, losangos nas pontas, lacinho em 1350 |
| linha do rodapé | y 876 (1 px) | y 900 (3 px), divisas em 632/1040, trio em 835, gato em 25,5,895,5 |

## Paleta (`theme.PX_*`)

| uso | cor |
|---|---|
| fundo / faixa do rodapé | `#140c29` / `#0f0921` |
| miolo dos cards / contorno escuro por fora | `#150d2b` / `#0b0619` |
| moldura dos cards (2 px, cantos chanfrados 3 px) | `#5e3689` |
| divisórias / trilhos / grade | `#4a2f6e` / `#3a2858` / `#2f204f` |
| títulos / valores / rótulos | `#f4e9fc` / `#d6c4e8` / `#a183c2` |
| rosa (segundos, nome no balão, equalizador) / losangos das regras | `#ff5fb4` / `#ff6aa8` |
| regra do topo (2 px) / do rodapé (3 px) | `#b858c0`+`#ee6ae0` / `#d04f98`+`#ff6abb`+`#a03070` |
| losango dos títulos | dourado `#efc58a` |
| MELCHIOR / BALTHASAR / CASPER (nome) | `#c95ef9` / `#46f685` / `#fbeffe` (barra lateral `#6b78de`) |
| verde "正常", pontos ok / texto verde pequeno | `#3fe680` / `#3fd07a` |
| séries do LOAD HISTORY | CPU `#b455f0`, GPU `#34e97a`, RAM `#6d8bf0` (área sob a RAM translúcida) |
| véus do palco (medidos por ajuste linear) | fundo `#1b153e` a 52,7 %; frente `#15114f` a 27 % |

Fontes: Barlow Condensed 600 (títulos, nomes, relógio), JetBrains Mono **500** (texto; o mockup é
mais encorpado que o 400 antigo), Zen Kaku Gothic New (japonês; o título do topo em 500).

## Palco (`hud/wired/palco.py`)

- Camadas: `…3_09PM.jpg` (fundo) e `…3_12PM.jpg` (frente) cobrem a tela inteira no mockup (largura
  da tela, centradas na vertical; medido por correlação: escala 1672/2752, topo em y ≈ 3,9). O
  arquivo guarda só o recorte do palco, na escala do monitor 2 (`hud/images/palco/{fundo,frente}.webp`,
  1854×1223, ~240/290 KB), gerado por `hud/tools/palco_camadas.py`. A frente tem o fundo escuro
  (`#110920`) removido: o que liga na borda e os vãos das grades (faixas `VAOS_SRC`); argamassa,
  porta e sombras ficam opacas. As duas vão para a camada estática (cache por tamanho).
- **Onde o sprite entra:** `MainScreen.palco.ator = CondessaAtor` (o `WiredUI` liga; protocolo `palco.Ator`:
  `tick(mono) -> (mudou, prazo)`, `rects()`, `paint(p, mono)`). O `scene_tick` do `MainScreen` chama
  o `tick` e devolve os `rects()` para repintar; na repintura o fundo (camadas + cards) sai do cache
  e `paint` desenha por cima, recortado ao palco **sem os cards** (`clip_palco`).
- **Onde o balão entra:** grupo `talk` → `MainScreen._g_talk` desenha em `palco.BALAO` (fixo onde o
  mockup o põe; quando o sprite andar, basta mover `B_BALAO`/`BALAO`).

## O que saiu do card CONDESSA e para onde foi

| antes | agora |
|---|---|
| retrato 272×272 (mascote animado) | sai do painel; a Condessa vira o sprite do palco (`condessa_ator`, ver abaixo). O espaço dela no palco tem o mesmo tamanho (`MASCOT_MAIN`, 312,5 na base) e continua sendo o "face" (push-to-talk, hover, arrasto). O mascote segue vivo nas telas de espera e learning. |
| chip de estado (SPEAKING · 発話中…) | no cabeçalho do balão, à direita; a moldura do balão acende junto (foco ouvindo/pensando, lilás falando). |
| terminal da fala (› + digitação, cursor, rolagem) | o texto do balão: mono 15 em 2 linhas, revelado pelo mesmo `Typewriter`, rolagem pela roda (`CaptionScroll`), cursor lilás só falando, ▼ aceso quando há texto abaixo. Sem fala, a linha parada em pt-BR ("Aqui é o MAGI. Tudo certo por enquanto."). |
| régua de humor / medidor dela (e o hover com placar, causas e ✗) | régua vertical sob o ◆ do balão (630,222 12×56); o hover e os ✗ continuam iguais. |
| nome do momento (escrito de lado) | no cabeçalho do balão, depois de "Condessa" ("· pilotando"). |
| "MAGI-01 // CONDESSA 人格" e os três pontos | saíram (o balão diz quem fala). |
| CAM 01 (céu, fios, REC, SIGNAL/LATENCY) | saiu; o palco ocupa o lugar. O painel de detalhes por processo cobre a área livre do palco (`SCENE`). |

## Outras mudanças

- Rádio: 2 manchetes à vista (antes 8): o card ficou com 215 de altura e a Rei ocupa o alto.
- Rodapé: "META+M · CONDESSA · PIXEL EDITION" (o mockup escreve "META-H"; o atalho real é Meta+M); o
  log de eventos continua no meio, apagado. Sem vinheta e sem scanlines (o mockup não tem).
- `CaptionScroll.acompanhar`: com 2 linhas, o 1º salto da digitação de uma fala nova já passava da
  janela e ela parava de acompanhar (o resto da fala sumia embaixo); agora acompanha.

## Diferenças que ficaram (e por quê)

- Textos: valores reais e corretos ("周波 clock"/"映像 vram" e não o "時脈" do mockup; "MAGI 自己 · USO
  PRÓPRIO" e não "ログ"; separador "·" que vem dos dados). Fontes reais: larguras de ±2–8 px.
- O mockup tem a Condessa, o gato preto dormindo com "Zz" e o balão "…" — são do sprite/animação
  (o gato e o "…" ainda não existem; a Condessa é a da folha oficial, ver abaixo).
- "接続中" ao lado do ponto do NETWORK (o mockup só tem o ponto; a cor não vai sozinha, R23.7).
- Equalizador do player: rosa só tocando (o mockup mostra aceso com "nada tocando").
- Chip de estado no balão (o mockup não tem; precisava ficar).
- A Rei usa o desenho existente (`hud/images/rei.png`) tingido de lilás: traço mais fino que o do mockup.
- Palco: a gradação do mockup não é linear; os véus levam o erro médio do palco de 33 para ~13 por canal.
  A pilastra de pedra atrás da lanterna aparece um pouco (no mockup some sob o card MAGI SYSTEM).

## A Condessa no palco (`condessa_ator.py`, 2026-11-09)

- **Folha:** `hud/images/condessa/condessa-sheet.{png,json}` (Aseprite json-array "packed", 407 quadros
  158×260, 22 tags) + a boca da fala em camada (`condessa-bocas.{png,json}`, `condessa-cabeca.json`); origem
  no README da pasta. O player (`wired/sprites.py`, antes `hud/pet2d/sprites.py`, que agora só reexporta)
  toca as tags com as regras de encadeamento em `sprites.REGRAS` (entram no quadro 7, devolvem ao 7).
- **Diretor x ator:** o diretor (`hud/wired/diretor.py`, sem Qt, outro módulo) recebe `estado`/`boca`/`fala`
  do HUD (`WiredUI.set_state`/`set_mouth`/`set_fala`; o `gamerhud` manda `fala` pela `TurnPhase`) e devolve
  pedidos no `tick(agora, ocupado=, cabeca=)`; o ator faz `aplicar(...)` a cada tick do palco. Pedidos:
  `("tocar", tag)`, `("loop", tag)`, `("boca", 0..4)`, `("boca_fim",)`; o ator expõe `ocupado` e `cabeca`.
  O `bridge.mood` vai ao `humor` do diretor (como ela comemora).
- **Fala:** a boca é uma camada colada sobre o quadro atual (`pos` + `dy` da cabeça): ela continua
  respirando enquanto fala; quadros com `cabeca: null` (expressões, sono, pulinho) ficam sem boca.
  Sem os arquivos da camada, cai na tag `bocas` segurada no quadro 7 (o corpo para).
- **Desenho:** escala inteira, vizinho mais próximo, em pixels do dispositivo (`resetTransform`). k = o inteiro
  mais perto da altura dela no mockup (190 px do mockup), no mínimo 1: **em 2560×1440 k = 1** (229 px de
  altura, ~79 % do mockup; k = 2 daria 458 px, 157 %), 1920×1080 k = 1 (≈ o mockup), 4K k = 2. Pés no piso da
  ponte em (901, 556) do mockup (o pé do antigo espaço do retrato). Conferido pixel a pixel (nenhum borrado).
- **Repintura:** só o retângulo do quadro (158×260 × k), e só quando o quadro ou a boca mudam (pose parada,
  boca igual, entre respirações: nada). Medido (`hud/tools/condessa_check.py`, 60 s simulados em
  2560×1440 com expressões, 7 s de fala e sono): ~7,2 repinturas/s, `paint` ~0,35 ms (p95 0,7 ms), `tick`
  ~0,06 ms. Memória: quadros guardados comprimidos (+~6 MB; a folha decodificada teria 50 MB).
- **Limitações:** um pedido urgente espera o loop chegar ao quadro 7 (≤ ~360 ms, com pressa) ou o fim do
  trecho de rosto de um gesto em curso (até ~2 s; o corte só acontece em quadro idêntico ao idle); o
  `andar` é tocado no lugar (só anda para a esquerda e não há volta).

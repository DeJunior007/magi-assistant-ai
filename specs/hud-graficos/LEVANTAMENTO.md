# Levantamento medido: gráficos, textos e cores da tela principal (2026-12-02)

Medido por `hud/tools/graficos_proto.py medir` na tela de verdade, 2560×1440, com dados comuns (`dados_cheios`) e com
`dados_extremos`. As imagens `NN-…` estão em `ARTE/aprovacao/graficos/`.

**Como foi medido**

- **Contraste:** WCAG, a cor do texto contra cada pixel do fundo real embaixo dele. "Pior" é o percentil 5 (os pixels
  piores). Referência: 4,5:1 para texto comum, 3:1 para texto grande.
- **Ocupação:** área dos retângulos de tinta ÷ área da caixa (`CAIXAS`). "Tinta" é só o pixel pintado.
- **Folga:** distância da tinta até o miolo pintado da moldura acabar (achado pela cor, na arte).
- **Cor:** distância em OKLab × 100. O alvo é ≥ 15 na visão comum e ≥ 10 com daltonismo simulado (Machado 2009).
- **Limite da medida:** o WCAG não vê a espessura do traço. Um texto de 13 px tem traço de 1 px e parece mais fraco que o
  número. A folga medida na rádio é imprecisa, porque as tábuas e o papel confundem a busca pela cor.

## Resumo

| medida | hoje | conjunto recomendado (13) |
|---|---|---|
| textos em 13 px (maiúscula de 9 px) | **102 de 126 (81%)** | 0 de 127 (11 de 131 nos extremos) |
| textos com contraste abaixo de 7:1 | 74 de 126 | ver G2 |
| pior trecho abaixo de 4,5:1 | 6 textos | 0 |
| textos cortados com "…", dados comuns | 0 | 0 |
| textos cortados com "…", extremos | 5 | 2 (artista e eventos do rodapé) |
| MELCHIOR × BALTHASAR × CASPER, menor distância | 11,2 (7,3 com protanopia) | 18,7 (12,5 no pior daltonismo) |
| molduras das três, cor média, menor distância | 3,3 | 8,3 |

Ocupação por caixa (retângulos de tinta):

| caixa | hoje | recomendada | | caixa | hoje | recomendada |
|---|---|---|---|---|---|---|
| NOW PLAYING | **4,1%** | 15,7% | | cabeçalho | 18,4% | 25,4% |
| RÁDIO | **6,9%** | 19,2% | | centro | 12,0% | 17,7% |
| UNIT SPEC / PILOTS | **9,0%** | 28,7% | | LEARNING | 10,4% | 21,6% |
| nome do MELCHIOR | 8,2% | 19,4% | | relógio | 17,5% | 21,1% |
| nome do BALTHASAR | 8,7% | 21,8% | | placa | 16,2% | 32,0% |
| nome do CASPER | 6,2% | 20,6% | | LED | 12,8% | 51,1% |
| dados do MELCHIOR | 17,6% | 26,3% | | NETWORK | 30,3% | 41,3% |
| dados do BALTHASAR | 16,1% | 25,9% | | LOAD HISTORY | 58,3% | 60,1% |
| dados do CASPER | 15,0% | 25,0% | | rodapé (pontas) | **3,6%** | 12,3% |
| SYSTEM ACTIVITY | 15,5% | 24,6% | | rodapé (eventos) | 3,6% | 17,2% |

As caixas da proposta foram remedidas na arte, então as áreas não são idênticas. A leitura é de ordem de grandeza. NOW
PLAYING não conta a capa, que ocupa 18% da caixa.

## Itens

Gravidade: **A** atrapalha a leitura ou engana; **B** incomoda; **C** acabamento.

### Letras e contraste

| # | grav. | caixa | medida | proposta |
|---|---|---|---|---|
| G1 | A | todas | 102 de 126 textos têm maiúscula de 9 px. Num QHD de 27" a 70 cm são ≈ 10 minutos de arco; pelo que lembro, a ISO 9241 pede pelo menos 16 (não conferi na norma; 27" e 70 cm são suposição) | dados e rótulos em 26 px (18 px de maiúscula, ≈ 20'). O 13 px só quando o valor não cabe (01 × 13) |
| G2 | A | todas | 74 textos abaixo de 7:1, quase todos rótulos `mu` #b080c0 (5,1 a 5,6) com traço de 1 px | rótulo `mu` #b8b4d8 (≈ 8,7:1), longe do lilás do MELCHIOR |
| G3 | A | CASPER, legenda RAM | azul #7070d0: 3,7:1 no nome e 4,0:1 na legenda de 13 px | azul-gelo #a2dbff (11,6:1) |
| G4 | A | RÁDIO | a hora da manchete cai em cima da emenda da tábua: pior trecho 2,0:1. "◆ ÚLTIMAS" 3,9:1 | chapa de madeira escura atrás das manchetes (10) |
| G5 | A | NETWORK (título) | o japonês cruza uma placa com rabiscos pintados (resto do texto apagado da arte): pior 3,0:1. O título, 8,7:1 no pior trecho, contra 13,8 na mediana | placa lisa; título e estado em 26 px (06) |
| G6 | B | quase todas | japonês de apoio em 13 px: 曜, 続, 縦, 履 viram uma mancha (traços de 1 px colados) | japonês só em 26 px, e só onde tem função: títulos, dia e estado |
| G7 | B | MAGI Pixel | em 26 px, 続 e 縦 continuam ilegíveis: os radicais encostam (06 e 08) | redesenhar esses glifos na fonte |
| G8 | B | IP e DNS | o ponto ocupa 3 px em 13 px: "100.100.100.100" lê-se como um número só | 26 px; ponto com avanço próprio |
| G9 | B | 1920×1080 | `px_fonte(2)` e `px_fonte(1)` dão os dois 13 px: o título fica do tamanho do dado | a hierarquia vem também da cor do título, não só do tamanho |
| G10 | C | todas | os títulos e os valores têm a mesma cor (#f8f0f8) | título em rosa-pastel #f0b8dc, valor em branco |

### Cores e significado

| # | grav. | caixa | medida | proposta |
|---|---|---|---|---|
| G11 | A | MELCHIOR | o "lilás dele" (#b080d0) está a **2,4** do lilás dos rótulos (#b080c0): é a mesma cor para o olho. É o "tudo num tom roxo" | cor própria, a pelo menos 9 do rótulo (02) |
| G12 | A | molduras das unidades | cores médias quase iguais: 5,1 / 3,3 / 5,2; matizes 312°, 310° e 299° | pedra recolorida: 316°, 153° e 237°; menor distância 8,3 na paleta A, 6,6 na C e 5,3 na B (02, 03) |
| G13 | A | unidades, LOAD HISTORY | CPU × RAM a 11,2; com protanopia, 7,3 | paletas A, B e C, todas ≥ 16,8 na visão comum e ≥ 10,8 no pior daltonismo |
| G14 | A | unidades | **正常 / NORMAL é texto fixo**: continua "normal" com 999 °C e 100% (15). O índice de alerta que vem de `unit_rows` é ignorado | estado de verdade, com cor quente só no alerta (14, 19) |
| G15 | B | `gr` #b0b070 | uma cor, seis sentidos: BALTHASAR, "normal", SIGNAL OK, conectado, download, Spotify | verde só no BALTHASAR; estado bom em cor calma |
| G16 | B | `pk` #e070c0 | uma cor, cinco sentidos: LIVE, upload, CONDESSA, carregando **e** bateria fraca | rosa é enfeite; alerta usa âmbar e coral |
| G17 | B | PILOTS | controle a 100% carregando e controle a 5% saem no mesmo rosa (15) | carregando em branco com ⚡; fraca em âmbar (14) |
| G18 | B | barras | trilho #281858 contra o miolo: 1,12:1. O vazio da barra não se vê | trilho #352c6c (1,43:1), barra de 3 células |
| G19 | C | barras das unidades | o mínimo de 8% finge carga: com 0% a barra ainda mostra 8% | mínimo de 2% (uma célula) |
| G20 | C | grade dos gráficos | 1,38:1: some | 1,82:1, pontilhada na célula da arte, com 0, 50 e 100% contínuos |

### Enquadramento e espaço

| # | grav. | caixa | medida | proposta |
|---|---|---|---|---|
| G21 | A | relógio | não tem moldura. A hora começa em x 2299, **em cima do poste pintado** (2297–2332). Há 52 px entre a hora e os segundos, e os segundos terminam a 18 px da borda da tela (a data começa a 171 px da moldura do LEARNING) | A: moldura própria, cópia da do LEARNING; B: data à esquerda do poste e hora à direita (04) |
| G22 | A | RÁDIO | o título e as manchetes começam em x 2112, em cima da borda da moldura (o miolo começa em ≈ 2118). Folga 0 | começar em 2130 |
| G23 | A | SYSTEM ACTIVITY | o "S" do título encosta na pedra quebrada (folga 0). "960M" e "0M" também (0 e 1 px) | margens de 92 e 682, medidas na parte lascada |
| G24 | A | NOW PLAYING | 4,1% usado: três linhas de 13 px numa área de 232×150 px. Sem barra de progresso | título em até 2 linhas, artista, barra e tempos em 26 px (09) |
| G25 | A | UNIT SPEC | 9% usado: a metade direita da caixa é vazia e o texto é de 13 px | 26 px com 29 px de passo (08) |
| G26 | A | nomes das unidades | 6 a 9% usado: 92 px de nome num painel de 205×106 | nome em 39 px, função em 26 px (03) |
| G27 | B | rodapé | 3,6% usado; vãos de 1094 e 1047 px dos dois lados do evento, tudo em 13 px | 26 px nos três blocos (11) |
| G28 | B | unidades | 69 px entre "LOAD" e a barra e 83 px entre a barra e o valor: o olho perde a linha | rótulo, barra e valor em colunas próximas |
| G29 | B | unidades | passo das linhas diferente em cada uma: 29, 31 e 34 px. As três caixas não se alinham | 33 px nas três, centradas no painel |
| G30 | B | SYSTEM ACTIVITY | "30" em 39 px sem contexto, com 300 px vazios ao lado | FPS em 78 px com mínimo, média e máximo, que o HUD **já mede e não mostra** (07) |
| G31 | B | SYSTEM ACTIVITY | ↓ e ↑ repetidos do NETWORK | tirar daqui |
| G32 | B | NETWORK | MAC e PING saem **sempre** "– –": nada no HUD os preenche (2 de 5 linhas) | tirar até existir dado (D11) |
| G33 | B | NETWORK (gráfico) | o gráfico não diz a escala nem o tempo | "PICO 15.4 KB/S", "60 S" e "AGORA" |
| G34 | B | NETWORK (gráfico) | a linha do ↑ **nunca aparece**: `NetRate.up_series` existe, mas não chega ao `Snapshot` | levar a série até a tela |
| G35 | B | LOAD HISTORY | a legenda não mostra o valor de agora e está espalhada (53 px entre os itens) | legenda com valor ("■ GPU 67%") e o ponto de agora marcado (05) |
| G36 | C | margens | o título começa a cerca de 9, 20, 0, 15, 20, 23 e 15 px do miolo (medida aproximada), conforme a caixa | uma regra: ≥ 12 px nos lados e ≥ 6 em cima e embaixo |
| G37 | C | cabeçalho, centro, LEARNING | subtítulo em 13 px com 158 a 304 px livres | 26 px (12) |
| G38 | C | placa da Condessa | momento e estado em 13 px numa placa de 395 px | 26 px (12) |
| G39 | C | extremos | 5 cortes: música, artista, rodapé e as duas manchetes | a manchete e a música descem para 13 px antes de cortar (14) |

### Arte e movimento (pedido novo)

| # | grav. | caixa | medida | proposta |
|---|---|---|---|---|
| G40 | A | RÁDIO (papel) | `papel.png`: 212×191 px, **19 785 cores**, só 4% dos pixels iguais ao vizinho. O rosto está em negativo. Causa abaixo | desenho novo, ou o traço antigo em tinta (21) |
| G41 | A | NOW PLAYING (capa) | `_capa` é um `drawPixmap` suave de 640 px ou menos para 133 px: sem moldura, sem grade, canto reto, sem animação | capa na paleta do quarto, com moldura e vida (16, 17, 18) |
| G42 | B | NOW PLAYING (ícone) | o ♫ da fonte em 13 px é fino e parado | nota em células de 2 px, que pula de leve só enquanto toca |
| G43 | B | NOW PLAYING (botões) | ▶ é pintado na moldura: não vira ⏸ quando toca. O visor e as barrinhas também são pintados | peças por código por cima, com estado |
| G44 | B | todas | nenhuma mudança de valor, série, estado ou faixa é animada. A regra do Pedro é "nada seco" | D7 e D8 (16 a 20) |
| G45 | C | molduras | paradas; nada reage a um alerta | luz que corre uma vez e aviso no alerta (19) |

## O papel da Ayanami: a causa do borrado

Não é o HUD. Em QHD ele cola o `papel.png` 1:1 (`k = 1`, sem suavização). O borrado já vem no arquivo, e são três perdas em
série:

1. **A fonte era pequena e em linha clara no escuro.** `hud/images/rei.png` tem 148×126 px.
2. **O mockup a "imprimiu" no papel com as luzes trocadas**, e a geração da tela inteira redesenhou por cima. O papel
   ocupa só 226×204 px de um quadro de 2752×1536, salvo em JPG. O rosto virou uma mancha escura.
3. **A camada foi reduzida por 0,93** (2752 → 2560), um fator quebrado, que mistura os vizinhos em toda a imagem.

Quantizar ou reduzir numa grade (21) deixa a borda dura: 10 cores e 72 a 87% de pixels iguais. Mas o desenho continua
errado, porque a informação não existe mais. **Só reamostrar não resolve.** Duas coisas do que já está no PC ficam boas: o
traço antigo, em tinta, 1:1; e a "locutora" descartada em novembro, reduzida a uma grade.

## O que a prévia recomendada ainda não cumpre (medido em 2026-12-02)

Os limites do PRD ficam como estão; estes pontos são trabalho das tarefas.

| requisito | onde falha | medida |
|---|---|---|
| R3, mediana ≥ 7:1 | "LED ON" | 6,0:1 (com os dados extremos) |
| R3, mediana ≥ 7:1 | "■" da CPU no LOAD HISTORY | 6,9:1 (é marca, não letra) |
| R7, lados ≥ 12 px | SYSTEM ACTIVITY, MAGI SYSTEM, NETWORK | 8, 9 e 9 px à esquerda |
| R7, lados ≥ 12 px | artista comprido no NOW PLAYING | 9 px à direita (extremos) |
| R7, em cima ≥ 6 px | 接続中 na placa do NETWORK | 4 px |
| R7, em cima ≥ 6 px | uma barra do BALTHASAR | 5 px |
| R7 | rádio | 0 a 12 px; pouco confiável, porque a medida para nas tábuas e nas chapas |
| R8, cabeçalho ≥ 18% | quadro do centro | 17,7% |
| R10, ≥ 20 px da borda | relógio B (segundos alinhados em x 2544) | cerca de 16 px; o A cumpre |
| R14, não só pela cor | alerta e perigo usam o mesmo 異常 | só a cor muda; falta o glifo (T6) |
| R25 | traço a tinta e locutora reduzida (21) | 8028 e 6275 cores; 46% e 54% iguais ao vizinho |

O R25 sozinho não basta: o papel de hoje só quantizado passa (10 cores, 72%) e continua feio. O olho do Pedro decide.
O `conferir` foi rodado em 1920×1080 e 2560×1440. **3840×2160 não foi testado.**

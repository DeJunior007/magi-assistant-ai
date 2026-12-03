# Design: gráficos, letras e cores da tela principal

> **PROPOSTA (2026-12-02).** Implementa [requirements.md](requirements.md). Tudo em px QHD (2560×1440), salvo indicação. A
> prévia executável é `hud/tools/graficos_proto.py`: cada número daqui está lá, e a função entre parênteses diz onde.

## 1. Paleta

### 1.1 As três unidades (`UNIDADES_COR`)

Escolhidas por busca: matiz frio ou pastel, croma baixo, e a maior distância possível nas quatro visões.

| paleta | MELCHIOR (CPU) | BALTHASAR (GPU) | CASPER (memória) | menor distância | pior daltonismo | contraste no miolo |
|---|---|---|---|---|---|---|
| hoje | #b080d0 | #b0b070 | #7070d0 | 11,2 | 7,3 | 5,6 · 7,6 · 4,0 |
| **A brejo e gelo** (recomendada) | #c690db | #68be83 | #a2dbff | **18,7** | **12,5** | 6,9 · 7,6 · 11,6 |
| B aurora | #fbbaf2 | #34c1a6 | #9d96e5 | 17,6 | 10,8 | 11,0 · 7,7 · 6,5 |
| C névoa (a mais discreta) | #ebc8ff | #a6c690 | #62a2c7 | 16,8 | 11,1 | 11,7 · 9,1 · 6,2 |

A paleta A mantém a ideia de hoje (lilás, verde, azul) e só separa as três. Na moldura, a distância cai, porque a pedra é
escura: A 8,3, C 6,6 e B 5,3. **Só a A cumpre o R12 nas molduras** sem forçar o croma.

### 1.2 O resto (`NEUTRAS`)

| nome | hoje | proposta | uso |
|---|---|---|---|
| `tx` | #f8f0f8 | #f4f2fb | valor |
| `mu` | #b080c0 | #b8b4d8 | rótulo (8,7:1; sai do roxo) |
| `ti` | (não existe) | #f0b8dc | título das caixas |
| `pk` | #e070c0 | #f0a0d0 | segundos, LIVE, progresso |
| `ok` | `gr` | #b8b4d8 | estado bom (calmo) |
| `alerta`, `perigo` | (não existem) | #f4c078, #ff9a8c | só estado ruim |
| `fundo`, `grade` | #281858, #382868 | #352c6c, #443c80 | trilho e grade |
| `cr`, `dr` | #f0c0a0, #d0b090 | #ffe2c4, #ecc8a4 | sobre a madeira |

`vi`, `gr` e `bl` passam a ser **só** das unidades. O download usa `bl` e o upload, `pk` (linha e seta, não o texto).

## 2. Letras e grade

- **26 px** é o padrão (`pontos = 2`); **39 px** nos nomes das unidades, no título japonês e nos segundos; **78 px** na hora e no
  FPS; **13 px** só por falta de espaço.
- **`desce`**: campo novo do `Texto`. Se o valor não cabe em 26 px, sai em 13 px; se ainda não cabe, "…". Texto em várias linhas
  faz o mesmo (`bloco`): N linhas de 26 px ou, se sobrar, linhas de 13 px a cada 17 px.
- **Passo das linhas:** 33 px nas unidades e no SYSTEM ACTIVITY, 34 no NETWORK, 29 no UNIT SPEC (9 linhas em 287 px).
- **Âncoras** continuam na grade da arte (5,33 px). As caixas de `CAIXAS` são remedidas no miolo **pintado**, com a pedra lascada
  e o musgo descontados (`recomendada`, lista `_caixa`).
- **Coluna de valor** alinhada à direita; o rótulo e a barra ficam perto dele.

## 3. O que muda em cada caixa

| caixa | muda |
|---|---|
| unidades | nome 39 px + função 26 px; três linhas rótulo, barra (128×16) e valor; estado calculado no lugar do 正常 fixo |
| SYSTEM ACTIVITY | FPS 78 px com mínimo, média e máximo; "USO DA MAGI" na linha do título; sai a taxa de rede repetida |
| NETWORK | placa lisa; IP, gateway e DNS; ↓ e ↑; gráfico com pico, "60 S" e "AGORA"; a série do ↑ ligada |
| LOAD HISTORY | legenda com o valor de agora; linhas de 3 px; grade pontilhada; ponto de agora com anel |
| UNIT SPEC, PILOTS | 26 px; bateria fraca em âmbar; vaga livre diz "VAZIO" |
| NOW PLAYING | título em 2 linhas, artista, progresso e tempos; capa e ícone do §6 |
| RÁDIO | chapas escuras atrás das manchetes; hora + 5 linhas na coluna e 2 linhas embaixo |
| relógio | opção A (moldura própria) ou B (poste respeitado) |
| cabeçalho, centro, LEARNING, LED, placa, rodapé | 26 px |

### Arquivos

- **`santuario_layout.py`:** `PALETA`, `CAIXAS`, `TEXTOS`, `BARRAS`, `GRAFICOS`; `Texto.desce`; `UNIDADES` com passo único.
- **`santuario_textos.py`:** chaves novas (`estado.u`, `agora.cpu`, `fps_min`, `fps_avg`, `fps_max`, `pico_rede`), `desce`,
  `bloco`, `grafico` novo, `radio` novo e o player (hoje em `pintar_extras`).
- **`santuario_estado.py` (novo, sem Qt):** `EstadoUnidade`, com limites e histerese.
- **`santuario_vida.py` (novo):** as animações do §5, cada uma com `rects()`, `prazo(mono)` e `paint()`, como os elementos do
  palco.
- **`integration.py` e `main_screen.Snapshot`:** levar `net.up_series` à tela (campo `net_series_up`).
- **`tela_santuario.py`:** `_capa` sai e entra o player do §6; o grupo da caixa ganha o prazo da animação.
- **Testes:** `test_santuario_textos` (cores da paleta, `desce`), `test_graficos_medidas` (R1, R3, R6 a R8, R12),
  `test_santuario_estado`, `test_santuario_vida`.

## 4. A arte das molduras

Nada é desenhado do zero: parte sempre da `molduras.webp` oficial. A prévia faz tudo em memória, sem gravar.

| peça | como a prévia faz | como fica a final |
|---|---|---|
| três unidades | `tingir`: em OKLab, mantém a luz de cada pixel, troca o matiz, sobe o croma com a luz; musgo e rebites ficam | a mesma função numa ferramenta que grava uma **cópia** da camada; é conversão 1:1, não usa cota |
| relógio (A) | `moldura_relogio`: copia a moldura do LEARNING e repete o meio | idem; retocar à mão a hera que some atrás dela |
| placa do NETWORK | `limpar_placa`: retângulo liso com chanfro simples | **refazer**: recorte da placa no AI Studio, "placa lisa, sem marcas", com a hera por cima (1 imagem) |
| chapas da rádio | `chapa_radio`: a própria tábua, mais escura | a mesma conta, ou uma chapa nova no mesmo pedido da placa |

As molduras são a camada **gráficos** dos temas (`santuario-pecas`). A arte nova é o padrão dela, com as mesmas dimensões. Um
tema pode trazer as cores das unidades dele, conferidas pelo R12.

## 5. Movimento

**Regra geral:** a animação é um elemento com começo e fim. Parada, devolve `prazo = inf` e nenhum retângulo. Em jogo com tela
cheia, pula para o fim (R18).

| o quê | como | duração | pintura |
|---|---|---|---|
| abrir a tela | a luz corre uma vez em cada unidade; as linhas do LOAD HISTORY entram da esquerda | 1,6 s | bordas e gráfico |
| ponto novo (30 s) | o gráfico anda um passo em 3 quadros; o número da legenda rola | 0,3 s | 1,7 ms × 3 |
| pico da hora | bandeira com o valor e dois losangos | 0,7 s | gráfico |
| estado → alerta | dois pulsos âmbar na pedra, o texto troca em blocos, tcham; depois um tom fixo | 1 s | 1 unidade |
| estado → normal | o âmbar escorre para baixo em 4 degraus, sem tcham | 0,6 s | 1 unidade |
| valor que muda a cada segundo | só o dígito que mudou, em 2 quadros, sem tcham | 0,15 s | o número |
| paleta nova | a magia de blocos da troca de tema (`santuario_troca`) | a dela | a dela |

**Estado (R14), limites a decidir (D6):** alerta em 80 °C por 5 s ou memória em 88%; perigo em 90 °C ou 95%; volta 5 °C (ou 4
pontos) abaixo, por 10 s.

## 6. Player

- **Capa:** 44×44 células de 3 px (132 px), reduzida por média de área e levada à paleta do quarto (28 cores tiradas da cena),
  sem pontilhado. É calculada uma vez por faixa, fora da linha do desenho. O HUD roda sem Pillow e sem scipy: usar `QImage` e
  numpy.
- **Três versões** (16, 17 e 18): disco, cristal e TV. Todas têm o chanfro, a nota, a troca em blocos e a pausa.
- **Equalizador:** falso e assumido, uma soma de senos com semente por faixa. Não lê o som.
- **Ritmo:** 8 quadros/s tocando, só o retângulo da capa (0,43 ms → ≈ 0,35% de um núcleo). A barra anda a cada segundo.
- **Botões:** peça por cima da pintada, com ▶ ou ⏸ pelo `track.playing`; afunda 2 px no clique.

## 7. Cartaz da Ayanami

- **Pasta:** `MAGI_SANTUARIO_DIR/cartazes/<id>.png`, 212×191 px (a caixa do papel de hoje), com alfa fora da folha. `<id>` é o do
  acessório (`cyberpunk`, `rpg`, …) ou `padrao`. Sem a pasta, vale o `papel.png`; sem ele, o papel liso do repo.
- **Escolha:** o `acessorio_regra.Seletor` já diz o id. O cartaz ouve a mesma escolha, não refaz a regra.
- **Pintura:** hoje o papel entra na camada das molduras, em cache. Para trocar com animação ele vira um elemento próprio, por cima
  das molduras, com a caixa dele (0,68 ms por pintura). Parado, entra de volta no cache.
- **Troca (B1 do brainstorm):** a ponta solta (0,2 s), a folha cai girando em 4 ângulos (0,5 s), a nova desce (0,4 s) e o prego bate
  com 3 losangos (0,2 s).
- **Entrada da arte:** AI Studio em folha 2×2, reduzida à grade de 2 px com até 24 cores, conferida pelo R25. Pedidos prontos em
  `ARTE/retomada-2026-12-03/graficos/PROMPTS-ayanami.md`, **só depois** de ele aprovar a ideia.

## 8. Riscos

- **26 px no UNIT SPEC:** 9 linhas em 287 px deixam 6 px em cima. Se mudar a caixa, refazer a conta.
- **Recolorir a pedra** pode "apagar" a moldura perto do musgo amarelo. Ver a 02 e a 03 ampliadas antes de aprovar.
- **`CAIXAS_RECT` e `ITENS`** da tela são calculados na importação. A tabela nova tem de entrar na importação, não depois.
- **Troca de tema:** `brilho` e `estrelas` usam as molduras; o cartaz fora da camada precisa seguir a troca.
- **Alerta falso** é pior que nenhum: por isso a histerese e os limites perguntados.
- **`rei.png`** no repositório público é um desenho de personagem de terceiros. Decidir se sai (D12).

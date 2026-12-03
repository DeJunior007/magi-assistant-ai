# Design: luz em shader e profundidade do santuário

> **Status (2026-12-03): proposta, nada ligado ao HUD.** Protótipo: `hud/tools/santuario_shader_proto.py` e
> `hud/tools/santuario_profundidade.py`. Prévias em `ARTE/aprovacao/shader/` (`ARTE` =
> `~/Documentos/condessa-pet/pixel-art`). Decisões abertas em [DECISOES.md](DECISOES.md).

## 1. Como funciona

### 1.1 O mapa de profundidade

`santuario_profundidade.py` (precisa do scipy, roda uma vez por cenário) lê o `ambiente.webp` e grava dois PNG que o HUD
abre só com o Qt:

- `mapa-profundidade.png`: R = profundidade (0 é céu, 255 é perto), G = profundidade do que está **atrás** de cada
  silhueta, B = material (piso, vidro).
- `mapa-atras.png`: a cor do que está atrás, numa faixa de 26 px em volta das silhuetas. É a própria arte espelhada na
  borda, não é desenho novo. É o que evita o buraco quando a câmera anda.

A silhueta vem dos pixels:

- o alfa do ambiente;
- a cor: o azul do céu de hoje que ficou preso em volta do estandarte, das correntes e nos vãos das grades vira céu de
  verdade. Some a "sombra azul" que hoje aparece ao lado do estandarte, e a cidade passa a aparecer pelos vãos de baixo;
- entre duas peças pintadas, um contorno aproximado refinado por cor e distância.

Piso, parede da direita e o lado de baixo da viga são rampas: os pés de cada coisa dizem a profundidade dela.

### 1.2 Os passes

| passe | tamanho | o que faz |
|---|---|---|
| cena | 1420×870 | procura, em 18 degraus, a superfície mais perto que cai em cada ponto com a câmera de agora; céu fora de foco; põe ela e os pets |
| luz | 1420×870, 16 bits | multiplica a arte (1 = a arte de hoje): 6 lanternas com sombra em relevo, luz de fora pelos vãos, contorno de luz, sombra dela e da gata no piso, poças, névoa |
| brilho e raios | 1/4 | o que passa do limiar e a luz que atravessa o céu; quadro sim, quadro não |
| borrão | 1/4 | 4 passadas |
| fim | 1420×870 | soma o brilho, a chuva do lado de fora e a poeira; cor e vinheta |

Com a câmera parada e ela no mesmo quadro, o passe da cena não roda.

### 1.3 A câmera

- **O plano dos pés dela é o pivô e não sai do lugar.** O fundo anda para um lado, a frente para o outro.
- Amplitude do protótipo: 34 px em x e 10 px em y entre o céu e a frente. Nos extremos, o céu anda 24 px, o guarda-corpo do
  fundo 10 px e a borda da frente 5 px para o outro lado. Hoje: ambiente 3 px, céu 11 px, sempre para o mesmo lado.
- Conferência dos extremos: seção 4.

### 1.4 Os dois estilos

- **Pixel:** luz medida na grade da arte (2 px no cenário, 4/3 px nela) e em degraus, céu em blocos de 3 px, câmera de 2 em 2 px, luz em 12
  passos por segundo. **Sem trama de Bayer** (era ela que sujava o céu).
- **Suave:** tudo contínuo. A arte continua com o pixel nítido: só a luz é lisa.

### 1.5 O sol e a noite com mais contraste

- **Sol de dia e de tarde:** no arquivo a lua é um disco inteiro de 114 px de raio. A borda reta era o meio do lado esquerdo dela, o
  único pedaço que cabe entre a viga e a placa. O shader esconde a lua e desenha um sol de 40 px de raio que cabe no
  vão, com clarão. O PNG não mudou. A corrente ainda pode passar na frente, conforme a câmera. De noite e na chuva, a
  lua fica como é.
- **`noite-forte`** (prévia 11, não substitui a `noite`): paredes e céu mais fundos, lanternas mais fortes. Luz média, pixel:
  ela 70 → 82, piso 107 → 110, imagem inteira 75 → 65. A escolha é do Pedro (S3).

## 2. Como entrar no HUD

Hoje o HUD é um `QWidget` pintado por `QPainter` na CPU, com retângulos sujos. Três caminhos:

| | A. FBO e leitura de volta | B. `QOpenGLWidget` | C. `QRhiWidget` |
|---|---|---|---|
| como | desenha fora da tela, traz um `QImage` e o `QPainter` cola | um filho da janela mostra a textura sem passar pela CPU | o mesmo, pela camada RHI do Qt (OpenGL ou Vulkan) |
| custo medido | seção 3, linhas "lendo de volta" | **não medido**: precisa de janela na tela. A linha "só GPU" é o limite de baixo; falta a composição | **não medido**; parecido com o B |
| CPU | a cópia e a colagem; a janela ainda é enviada ao compositor a cada quadro | quase nada | quase nada |
| o que muda no HUD | uma chamada no `paint`, no lugar do fundo e da cena | painéis, textos, balão e cartões vão para outro filho, por cima; a janela inteira passa a ser composta pela GPU | o mesmo do B, mais os shaders compilados com `qsb` (só existe como programa do sistema, `qsb-qt6`) |
| risco | baixo: o `portrait_gl.py` já faz isto no retrato antigo | médio: recriar a janela, a troca de buffers pode travar a interface com o monitor apagado, o caminho de falha precisa trocar a árvore de widgets | alto: API com compatibilidade limitada entre versões do Qt, e os exemplos em Python são poucos |
| voltar para a CPU | trocar uma chamada | trocar widgets com a tela aberta | o mesmo do B |

**Recomendação: A agora, a 15 quadros.** Cabe no teto com folga (a 20 fica no limite, seção 3), mantém texto e painéis como são e volta para a CPU sem mexer na janela. O B
fica para depois, se a CPU ou a folga de GPU incomodarem; os shaders são os mesmos.

### O que sobe para a GPU

| textura | quem pinta | quando sobe de novo |
|---|---|---|
| céu | a CPU, como hoje (`santuario`) | troca de tema ou de hora |
| cenário | a CPU: ambiente + elementos do fundo, **sempre com deslocamento (0, 0)** | só o retângulo sujo |
| atores | a CPU: ela, pets, itens, acessórios, com fundo transparente | só o retângulo sujo |
| luz própria | a CPU: fogo, vagalumes, pétalas acesas. É somada, não multiplicada | só o retângulo sujo |
| mapas | arquivos do tema | troca de tema |

No protótipo só existem céu, cenário e atores, e a camada dela sobe inteira 8 vezes por segundo (pior que o real).

### Condessa, pets e acessórios

- Ela é pintada pelo `CondessaAtor.paint` de hoje, com acessórios, boca e recoloração. O shader só recebe a imagem pronta.
- A ordem com o cenário sai da profundidade: quem está no piso de baixo fica na frente do guarda-corpo do fundo e atrás da
  viga. O remendo `frente-cima.png` deixa de ser preciso com a GPU ligada.
- Luz nela: volume pela silhueta, contorno do lado da lanterna mais perto, cor da hora, com **piso de luz** (`min_ela`,
  0,86 à noite). A sombra usa a silhueta dela de verdade e cai para a frente, longe da lanterna de poste mais perto.
  Nasce colada na sola (contato de poucos px) e clareia com a distância. Ela e os pets não entram na sombra em relevo do
  cenário (era isso que fazia retângulos em volta das pernas).
- **A altura da sola é fixa no protótipo** (`SOLA`, 4 px acima do ponto dos pés, medida na pose parada). No HUD ela tem de vir do
  quadro atual, senão a sombra descola no andar, no pulo e ao sentar. Não testado nesses quadros.
- Pets novos entram só com x, y dos pés e meia largura (`ator[]`, hoje 2, dá para 4).
- Clique, balão e `MASCOT_RECT`: o pivô é o plano dela, então o contrato V0 (somar o deslocamento) fica com (0, 0) no piso de
  baixo. No andar de cima ela está na profundidade dos pés de baixo, então também não anda.

### Troca de tema e hora

- A magia da troca (`santuario_troca`) continua na CPU, nas camadas: o shader ilumina o que ela pintar. O mapa do tema novo
  entra **bloco a bloco junto com a varredura**, nos mesmos retângulos.
- Cada tema precisa do seu `mapa-profundidade.png`, feito pela ferramenta. Com as peças separadas é mais fácil: cada peça já
  tem caixa e pé. **Sem mapa**, o shader usa duas profundidades (cenário e céu), como hoje.
- `santuario_luz.hora_em` continua mandando na hora e no nível de cada lanterna. O shader mistura as receitas `dia`, `tarde`,
  `noite` pelos mesmos minutos. Salto grande: transição animada de 2 s.
- Com a GPU ligada, `santuario_luz.aplicar` e `iluminar` **não rodam**, para não somar duas luzes. Com a GPU
  desligada, rodam como hoje. A poça e o halo por código também saem.
- Tema com peças apagadas: `deslav = 0` e o vidro aceso vem do material do mapa. No quarto de hoje o shader tira só uma
  parte da luz pintada (`deslav`), por isso **o dia ainda puxa para o roxo**.

## 3. Desempenho

Medido em `/proc/self/fdinfo`, só este processo, sem jogo aberto, com a trava de processo pesado. Cena: **chuva**, a mais cara,
com ela mudando de quadro 8 vezes por segundo. 4 s por linha, um processo por par. GPU é a soma de todos os motores da placa.

**Máquina quieta** (00:05 e 00:13 de 03/12, sem navegador, pytest nem render nosso; restavam o HUD, o editor e o assistente),
com a câmera **andando**. Cada célula é GPU / CPU de um núcleo.

| quadros por segundo | pixel, só GPU | pixel, lendo de volta | suave, só GPU | suave, lendo de volta |
|---|---|---|---|---|
| 10 | 0,83% / 0,8% | 1,02% / 3,5% | 0,56% / 0,8% | 0,89% / 4,3% |
| 15 | 1,22% / 1,0% | **1,52% / 5,1%** | 0,71% / 1,0% | **1,09% / 5,4%** |
| 20 | 1,28% / 1,2% | 1,68% / 6,5% | 0,87% / 1,2% | 1,35% / 7,1% |
| 30 | 2,00% / 1,5% (no limite) | **2,42% / 9,6% (fora)** | 1,72% / 1,6% | **2,50% / 9,7% (fora)** |

VRAM: 79 MB (pixel) e 81 MB (suave), dos 400 MB. Quadro p95: até 1,0 ms sem leitura, 3,0 a 3,9 ms com leitura.

**A medida varia.** O mesmo quadro, com o mesmo código, em três rodadas. A de 23:54 tinha um navegador sem janela de outra
sessão usando mais de um núcleo; a de 23:47 pode ter pego o começo dele:

| câmera andando, 20 quadros, lendo de volta | 23:47 (suspeita) | 23:54 (suja) | quieta |
|---|---|---|---|
| pixel | 1,63% | **2,13% (fora)** | 1,68% |
| suave | 1,88% | não medido | 1,35% |

Com a câmera **parada** (00:20 e 00:21; a série pixel começou com um `chrome` a 79% de um núcleo, que já tinha sumido no fim):

| quadros por segundo | pixel, só GPU | pixel, lendo de volta | suave, só GPU | suave, lendo de volta |
|---|---|---|---|---|
| 10 | 0,75% / 0,8% | 1,02% / 3,6% | 0,79% / 0,8% | 0,98% / 3,5% |
| 15 | 0,94% / 1,0% | 1,32% / 5,3% | 1,11% / 1,0% | 1,45% / 5,0% |
| 20 | 1,22% / 1,1% | 1,48% / 6,6% | 1,22% / 1,2% | 1,74% / 6,5% |
| 30 | 1,58% / 1,4% | 2,25% / 9,7% (fora) | 1,86% / 1,4% | 2,41% / 9,8% (fora) |

**Depois das correções de sombra, grade e sol** (00:34 e 00:35 de 03/12, máquina quieta, câmera andando, 15 quadros, 3 s por linha):

| estilo | só GPU | lendo de volta | antes das correções, lendo de volta |
|---|---|---|---|
| pixel | 1,21% / 1,0% | **1,54% / 5,0%** | 1,52% / 5,1% |
| suave | 1,09% / 1,0% | **1,34% / 5,1%** | 1,09% / 5,4% |

VRAM igual (79 e 81 MB). As tabelas de 10, 20 e 30 quadros acima são de **antes** das correções e não foram refeitas.

**Conclusão**

- VRAM: folga grande (um quinto do teto).
- **10 e 15 quadros com leitura: dentro do teto** em todas as rodadas (15 só foi medido depois que o navegador parou).
- **20 quadros com leitura: dentro na máquina quieta, mas no limite.** Uma rodada suja passou (2,13%). Não dá para prometer.
- **30 quadros com leitura: fora**, com a câmera andando ou parada, nos dois estilos. Sem leitura fica no limite.
- Os dois estilos custam **quase o mesmo**: a diferença entre eles é do tamanho da variação entre rodadas (o relógio da placa
  muda conforme o resto do desktop). Escolher pelo visual.
- Sem leitura de volta a CPU cai de 5 a 7% para cerca de 1% de um núcleo. Mas "só GPU" não inclui a composição na janela, que
  não foi medida.

Antes de otimizar (poeira calculada no vértice, cena guardada com a câmera parada, brilho quadro sim, quadro não), o pixel a 20
quadros com leitura dava 2,00% numa rodada.

### Medido no HUD (2026-12-03, 07:19 a 07:25)

`hud/tools/santuario_gpu_check.py medir`, com a `TelaSantuario` de verdade fora da tela, estilo suave, chuva, 5 s por linha, um
processo por linha, carga da máquina de 0,8 a 1,7. "Luz" é o que a thread da interface gasta no quadro (camadas, envio,
desenho e leitura); "pintura" é colar o quarto e repintar as molduras por cima.

| câmera e ela | leitura | quadros | GPU | VRAM | CPU de um núcleo | luz p50 / p95 | pintura p95 | juntos p95 |
|---|---|---|---|---|---|---|---|---|
| andando | síncrona | 10 | 0,78% | 85 MB | 7,0% | 3,5 / 4,4 ms | 2,5 ms | 6,8 ms |
| andando | PBO | 10 | 0,75% | 85 MB | 7,6% | 3,3 / 3,9 ms | 2,3 ms | 6,2 ms |
| andando | síncrona | 15 | 1,27 e 1,29% | 85 MB | 8,8 e 9,0% | 3,4 / 4,3 ms | 2,3 ms | 6,6 ms |
| andando | PBO | 15 | 1,40 e 1,52% | 85 MB | 8,9 e 9,7% | 3,1 / 3,8 ms | 2,5 ms | 6,3 ms |
| parada | síncrona | 15 | 1,24% | 85 MB | 9,0% | 3,3 / 4,4 ms | 2,3 ms | 6,7 ms |
| parada | PBO | 15 | 1,29% | 85 MB | 9,0% | 2,6 / 3,3 ms | 2,3 ms | 5,6 ms |

- **Tudo dentro do teto** (2% e 400 MB).
- **O PBO ganha pouco sem jogo:** 0,5 a 1,1 ms no p95 da luz, com a GPU de 0,03 ponto a menos até 0,23 a mais (perto da
  variação entre rodadas). Ele é o padrão porque nunca espera a placa: se o quadro não chegou, fica o anterior. Esse ganho só aparece com jogo.
- **A CPU sobe:** a mesma cena com a pintura de hoje gasta 6,1% (andando) e 2,8% (parada) de um núcleo; com a GPU, 9%. Em troca, a
  pintura de hoje tem picos de 15 a 17 ms quando a câmera dá um passo, e com a GPU 95% dos quadros
  ficam abaixo de 7 ms.
- **Com jogo aberto NÃO foi medido** (T10).

### Com um jogo usando a placa

**A medida sem jogo não prova o caso com jogo.** O que muda:

- A porcentagem tende a **cair**: ociosa, a placa baixa o relógio e o mesmo quadro ocupa mais tempo dela. Com o relógio
  cheio, desenhando sem pausa, o quadro sem leitura custou cerca de 0,2 a 0,3 ms e com leitura cerca de 0,7 ms.
- Esse tempo passa a ser **tirado do jogo**. A 15 quadros com leitura são cerca de 10 ms por segundo, perto de 1%. Num
  jogo a 60 quadros, um em cada quatro quadros fica cerca de 0,7 ms mais longo. É conta, não medida.
- O nosso quadro pode **esperar na fila** do jogo. A leitura de volta é síncrona: a interface do HUD espera junto. Esse é o
  risco maior do caminho A, e só se mede com jogo.
- VRAM: o uso é fixo, mas num jogo que enche a placa o driver pode jogar textura para a memória do PC.
- A queda da GPU com Pokémon (02/12) não foi investigada. Até ser, a estreia com jogo aberto deve ser com o Pedro olhando.

### Proteção

1. **Vigia:** a cada 5 s, GPU e VRAM pelo `fdinfo` e o p95 do quadro.
2. **Escada** (cada degrau com histerese de 60 s, e a mudança em 1 s, sem salto): 15 quadros → 10 → sem raios e brilho
   → sem sombra em relevo → CPU.
3. **Leitura por PBO** (a imagem do quadro anterior): tira a espera síncrona, com 1 quadro de atraso. Fazer na T2 e medir.
4. **Nada à toa:** tela oculta ou outra vista, 0 quadros. Câmera parada, sem passe da cena.

### Se o GL falhar

- Qualquer erro (contexto, shader, FBO, imagem nula, contexto perdido) desliga a GPU **para esta sessão** e a tela volta para
  a pintura de hoje com uma mistura de 0,5 s. O último quadro bom fica na tela durante a troca.
- **Disjuntor:** antes de ligar o GL o HUD grava um arquivo de marca; 30 s bons depois, apaga. Se ao abrir a marca está
  lá, a última sessão morreu com a GPU ligada: abre na CPU e avisa no log.
- Chave em `[hud]`: `luz = "gpu" | "cpu"` e `luz_estilo = "pixel" | "suave"`. Teste e ferramenta usam a CPU por padrão.

## 4. Conferência da câmera

80 posições por estilo (uma volta de 72 quadros mais os 8 extremos), hora da noite, com `conferir_camera.py`. O programa conta os pedaços
de céu menores que 60 px, que é como um rasgo aparece. Parte deles é da arte (vãos entre folhas e correntes).

| estilo | câmera parada no centro | pior das 80 posições |
|---|---|---|
| pixel | 17 pedaços, 440 px | 28 pedaços, 674 px |
| suave | 17 pedaços, 440 px | 26 pedaços, 650 px |

São até 234 px a mais, em 1,2 milhão. Não abri as 80 posições uma a uma: nas que ampliei, o que aparece são vãos de folhas e
correntes que se dividem quando a câmera anda.

Olhados também em 2× os quatro cantos (`09-camera-extremos.png`). Não vi buraco nem rasgo. O que ainda se vê de perto, nos extremos:

- o fundo atrás da escada e do quiosque é textura espelhada: de perto, repete;
- a arte de hoje tem traves finas no lado direito do guarda-corpo de cima; sem a "sombra azul" isso aparece mais;
- em x, 34 px é o que esta arte aguenta bem. Acima disso não testei.

## 5. Arquivos novos na integração

| arquivo | papel |
|---|---|
| `hud/wired/santuario_gpu.py` | contexto, texturas, passes e leitura de volta (`Motor`) |
| `hud/wired/santuario_gpu_luz.py` | a ponte com a tela: config, camadas, solas, ritmo e queda para a CPU (`LuzGpu`) |
| `hud/wired/santuario_gpu_vigia.py` | vigia, escada e disjuntor, sem Qt |
| `hud/tools/santuario_gpu_check.py` | imagens, GIF da sombra e medida, sem janela |
| `hud/wired/santuario_gpu_shaders.py` | o GLSL |
| `hud/wired/santuario_gpu_horas.py` | as receitas por hora e a mistura, sem Qt (testável) |
| `hud/images/santuario/mapa-*.png` | os dois mapas, só depois de aprovados |
| `hud/wired/tela_santuario.py` | `paint` com a GPU ligada; sem ela, o código de hoje sem mudança |

## 6. Testes

- Sem GPU: receitas e mistura por minuto, escada e disjuntor com relógio injetado, mapas (tamanho, 32 degraus, céu onde o
  alfa é 0, pés dela no pivô).
- Com GPU, só à mão: imagem contra referência com tolerância, câmera nos extremos, medida por processo.
- Com a chave em `"cpu"`, a tela tem de ser **igual pixel a pixel** à de hoje.

## 7. O que o protótipo não tem

(Na integração entraram o braseiro, os dois andares, a escada, a mistura entre horas, o PBO e a proteção.)

Braseiro aceso como luz, ela no andar de cima e na escada, Pikachu e pets do Witcher, acessórios com brilho, elementos vivos do fundo,
troca de tema, mistura entre horas, clima, leitura por PBO, a escada de proteção.

## 8. Que arte refazer para ganhar profundidade

O shader resolve movimento, névoa e desfoque. O que a arte ainda segura:

| ordem | o que | por que |
|---|---|---|
| 1 | Peças **sem luz pintada** | o laranja e o roxo pintados impedem um dia de verdade e dobram a luz. A ficha já existe: [FICHA-ruina-pecas.md](../santuario-pecas/FICHA-ruina-pecas.md) |
| 2 | **Três céus** sem lua, e a cidade em dois planos (longe e perto) | hoje a cidade é um recorte só e anda inteira junto |
| 3 | **Piso e lado de baixo da viga** em perspectiva | as juntas do piso são quase paralelas: o olho não lê fundo. A faixa de 80 px fica |
| 4 | **Frente perto da câmera**, escura e em silhueta | dá a moldura que falta. É peça nova: precisa da resposta S9 |
| 5 | Paredes dos lados que fogem para o fundo | a da esquerda é de frente; a da direita já foge |

Não muda: y 925 a 999 do piso, viga y 542 a 585, quiosque, escada e tudo o que as animações dela usam.

### Pedidos prontos para o AI Studio (nada foi gerado)

Sempre anexar o recorte **oficial** citado, ampliado 2× sem suavizar. Uma imagem por pedido. Saídas em
`ARTE/fonte/santuario/profundidade/`, com o texto do pedido junto.

**P1. Estrutura sem luz pintada e com perspectiva.** Anexo: `ambiente.webp` inteiro, aberturas em verde puro.

> Edit this pixel art image. Keep the exact same canvas size, composition and pixel positions; same fine pixel size, dark
> outline, crisp edges. Show ONLY the bare architecture (walls, posts, braces, beam, plank floor, stone edge). The flat
> green areas are openings: keep them flat pure green (#00FF00). Change two things only. (1) LIGHT: neutral overcast
> daylight, white diffuse light, no orange or purple light painted on any surface, no glow, no light pools, no cast
> shadows. (2) DEPTH: inside the floor strip, redraw only the plank seams so they converge toward one vanishing point in
> the middle of the lower opening; planks wider and more detailed near the front edge, narrower and simpler at the back.
> The floor strip keeps exactly the same top and bottom lines. No objects, no plants, no characters, no text.

**P2. Lado de baixo da viga.** Anexo: recorte x 780–1860, y 540–660.

> Edit this pixel art crop. Keep the same size, the same front beam and the same green areas. Redraw ONLY the dark strip
> right under the front beam as the wooden ceiling of the room seen from below: short planks converging to the center,
> darker toward the back. Neutral overcast light, no glow. Same pixel size and dark outline. No objects, no text.

**P3. Cidade ao longe.** Anexo: `ceu.webp`.

> Edit this pixel art image. Same canvas, same palette, same pixel size. REMOVE the moon, the stars, the clouds and all
> the near, dark buildings. Keep ONLY the farthest, palest skyline and continue it behind the removed buildings, with a
> soft haze at its base. Clear night sky gradient above. No text.

**P4. Cidade perto.** Anexo: `ceu.webp`.

> Use this pixel art image as reference. Draw ONLY its near, dark buildings, exactly where they are, same silhouettes and
> same windows, complete down to the bottom edge. Everything else is one flat pure green (#00FF00): no sky, no moon, no
> far buildings, no haze, no glow. Same pixel size, hard edges. No text.

**P5. Frente perto da câmera, lado esquerdo** (repetir espelhando para o direito). Anexo: recorte x 600–1000, y 150–1020.

> Use this pixel art crop only as a reference for style, stone, vines and pixel size. Draw ONE foreground piece for the
> left border of the scene: the edge of a broken stone arch with hanging vines and a few leaves, very close to the
> camera, pixels two times larger than in the reference, almost a dark silhouette in deep violet with a thin lighter
> edge. It occupies only the left 25% of the image and the top corner. Neutral light, no glow. Background: flat pure
> magenta (#FF00FF). No floor, no characters, no text.

**P6. Parede da esquerda fugindo para o fundo.** Anexo: recorte x 700–870, y 600–1010.

> Edit this pixel art crop. Keep the size, the stone pillar on the left, the floor line and the wooden post. Redraw ONLY the
> dark wall between the pillar and the post as a stone side wall receding into the room: stone rows converging to the
> right, smaller and darker toward the post. Neutral overcast light, no glow. Same pixel size and outline. No text.

Depois de cada peça: conferir a grade de pixel, a franja de verde ou magenta e as linhas do piso, gerar o mapa de novo e
mostrar o GIF ao Pedro antes de instalar.

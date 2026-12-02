# PROPOSTA — enfeites por jogo, luz e vida do cenário (2026-12-02)

> **PROPOSTA, não aprovada.** Só ideias: nenhum código, nenhuma arte e nenhuma geração foi feita. Os **temas** de cada
> camada já foram escolhidos pelo Pedro ([APROVACAO-2026-12-02.md](APROVACAO-2026-12-02.md)). O que está aqui é como
> os jogos entram por cima deles e como a luz passa a funcionar. Decisões novas: D18–D28 (§5).
>
> Coordenadas em **px QHD** (2560×1440), caixas em (x, y, largura, altura). Os `arquivo:linha` são de hoje e os
> arquivos ficam em `hud/wired/`; `santuario.py`, `santuario_ceu.py` e `tela_santuario.py` são os da árvore, ainda sem
> commit. "≈" = lido na prévia; medir antes da arte.

## 1. Imutáveis × mutáveis

A regra do Pedro: "só não mudamos o que prejudica as animações da Condessa, para não precisar ficar refazendo".

### 1.1 Imutáveis (posição e função; a textura pode mudar)

| o quê | valor | onde está | quem depende |
|---|---|---|---|
| linha de pé de baixo | y **975** | `santuario_pontos.py:40` | ela, gata, Pikachu, lobo, corvo |
| linha de pé de cima (escondida atrás da viga) | y **565** | `santuario_pontos.py:41` | os mesmos, menos o lobo |
| limites de andar | baixo x 860–1840, cima x 860–1830 (estendidos até a escada) | `santuario_pontos.py:45`, `geometria.py:424` | rotas |
| saída dos pets, atrás dos painéis | some a partir de x 760 e anda até x 690 | `santuario_pontos.py:47`, `geometria.py:532` | pets |
| tábuas do piso | y 925–999, x 789–2083 | `santuario_pecas_medidas.py:21-23` | pés, sombras, pétalas |
| escada: centro e trilhos | centro x **1912**; trilhos x 1852–1867 e 1957–1975, y 569–986 | `santuario_pontos.py:51-54` | subir e descer |
| degraus | y 617, 663, 694, 730, 755, 795, 843, 892, 944 | `santuario_pecas_medidas.py:18` | mãos e pés na subida |
| passo nominal do degrau | 50 | `santuario_pontos.py:55` | quantas voltas do ciclo cabem |
| pé, topo e saída da escada | ela em x 1942 e 1890; sai do vaso em x 1720 | `geometria.py:466-470` | entrar e sair da escada |
| o que cobre quem está em cima | canto (790, 430), 1215×155 | `santuario_pontos.py:88-89` | a frente do andar de cima |
| grade e viga de cima | corrimão y 449, fim das grades y 542, viga y 542–585 | `santuario_pecas_medidas.py:26-31` | a faixa tem de continuar opaca onde é hoje |
| corrimão de baixo | (790, 861, 1060, 64); topo y 862 | `santuario_pontos.py:90`, `santuario_pecas_medidas.py:29` | mãos dela no parapeito |
| quiosque: corpo e pé | (1630, 800, 115, 184); pé y 984 | `santuario_pontos.py:91`, `santuario_pecas_medidas.py:35` | ela no PC |
| quiosque: tela | (1651, 769, 71, 53) | `santuario_pontos.py:127` | animação da tela |
| quiosque: teclado | x 1622–1717, y 834–860; mãos de pé (1620, 842) e (1756, 846) | `santuario_pontos.py:63-64`, `santuario_pecas_medidas.py:36` | pose sentada e de costas |
| assento do PC | ponto `teclado` (x 1596), tampo a 65 px do chão | `santuario_pontos.py:65`, `assento.py:67-68` | pose sentada (a posição final está em `condessa-rotinas`) |
| braseiro | (1096, 893, 126, 96); chama (1161, 921); borda da frente y 917 | `santuario_pontos.py:93-98` | sentar, chá, dormir |
| ganchos das 6 lanternas | (992,177) (1546,183) (823,614) (1508,614) (1832,616) (2037,628) | `santuario_pecas_medidas.py:44-51` | balanço e halo |
| vidro, chama e halo das lanternas | tabela `LANTERNAS` | `santuario_pontos.py:118-125` | luz |
| pontos dela | casa 1450, terminal 1690, teclado 1596, parapeito 1000, braseiro 1308 (baixo); varanda 1250 (cima) | `santuario_pontos.py:60-71`, `geometria.py:466` | rotinas |
| vagas da gata | 1562, 1560, 1791, 890, 1791 e 1440 (baixo); 1760 e 1120 (cima) | `santuario_pontos.py:75-84` | gata |
| vagas do Pikachu | 1315, 1450, 1450, 1290, 1560 e 1000 (baixo); 1630 e 1380 (cima) | `geometria.py:484-487` | Pikachu |
| vagas do lobo e do corvo | tabela `PETS_SANTUARIO` | `geometria.py:507-516` | pets do Witcher |
| larguras, itens no chão, folga | `LARGURAS_SANTUARIO`, `OCUPADOS_SANTUARIO` (braseiro, quiosque, escada), 8 px | `geometria.py:494-502`, `518-522`, `528` | ninguém em cima de ninguém |
| área do balão de fala | (800, 180, 1380, 800), 20 px acima da cabeça | `santuario_pontos.py:108-109` | balão por cima de tudo |
| caixas de texto, barras e gráficos | `CAIXAS` e tabelas (quadro 1672×941) | `santuario_layout.py:108-128` em diante | textos do HUD |
| placa do momento | (1022, 255, 475, 85) | `santuario_pontos.py:99` | texto da placa |
| botões e recorte do quarto | `B_BTNS`, `LED_BTN`, `LEARN_BTN`, `B_COVER`; quarto (700, 170, 1400, 860) | `tela_santuario.py:107-113` | cliques e o que é vivo |
| aberturas para o céu | (827,177,1080,269) (898,657,595,203) (1540,657,286,203) | `santuario_pecas_medidas.py:14` | fundo, chuva, astros |

### 1.2 Mutáveis (podem mudar à vontade)

- **Textura, cor e material** de tudo, inclusive do que está na tabela acima.
- **Forma livre:** vasos e plantas, estandarte, sakura, trepadeiras, correntes, flores do canto, musgo, vasinhos,
  escada decorativa da direita, buracos e nichos das paredes, e o desenho do corpo das lanternas (o gancho e o
  vidro ficam).
- **Objetos que podem sumir ou virar outra coisa** (um vaso vira bonsai, gárgula ou robô): os cinco `VASOS`
  (`santuario_pontos.py:133-139`) e o estandarte (`:129`). Se for um objeto novo no chão, entra em `OCUPADOS`.
- **Cuidado:** as pétalas nascem na copa da sakura (`SAKURA_COPA`, `:141`). Tema sem sakura troca o que cai (§4.5).

## 2. Enfeites por jogo, por cima de qualquer cenário

### 2.1 Como funciona

- Uma quarta camada, **enfeites do jogo**, colada entre o cenário e as molduras. O cenário, o fundo e os gráficos
  escolhidos não mudam: só ganham peças por cima, e as peças recebem a mesma luz da hora (§4).
- Quem liga é o jogo que já escolhe o acessório dela (`acessorio_regra.py`): entra depois de 5 s e sai 2,5 s depois
  de fechar. Nada aparece seco: surge com a magia dela (≈ 3 s, "tcham" no fim) e some em ≈ 2 s.
- Cada enfeite mora num **lugar fixo** abaixo, então a mesma arte serve para todos os temas.
- **Arte de terceiros fica fora do repo**, em `~/.local/share/magi/santuario/jogos/<id>/`. Sem a arte, não aparece
  nada e vai uma linha para o log. O repo fica só com o código e um desenho neutro para os testes.

| lugar | caixa (≈) | o que cabe | plano |
|---|---|---|---|
| **E1** varal da viga, vão grande | (870, 588, 610, 90) | 6 peças de até 64×84, uma a cada 100 px | atrás dela; a cabeça dela chega a y ≈ 746 |
| **E2** varal da viga, vão menor | (1545, 588, 265, 90) | 2 ou 3 peças, um letreiro | atrás dela |
| **E3** parede da direita | (1985, 765, 95, 140) | cartaz, quadro, ampulheta | atrás da escada e dela |
| **E4** estandarte | (1592, 186, 118, 195) | o pano do jogo, cobrindo o do gato | atrás dela |
| **E5** tela do quiosque | `QUIOSQUE_TELA` | desenho do jogo na tela | atrás dela; o que ela faz no PC tem prioridade |
| **E6** céu | as três aberturas | algo voando ou passando ao longe | entre o fundo e o cenário |
| **E7** chão pintado | tábuas, y 925–999 | pegadas, folhas, peças rasas; não ocupa vaga | atrás de todos |
| **E8** corrimão de cima | (1440, 400, 90, 49) | 1 objeto pequeno pousado | na frente da grade |

Com ela falando embaixo, o balão (por cima de tudo) cobre parte de E1 ou E2 por alguns segundos.

### 2.2 Ideias por jogo

Três tipos de dado:

- **já temos:** o jogo aberto, o tempo da sessão (`gamerhud.session_minutes`), a hora real e o humor dela;
- **Steam local:** horas e conquistas lidas do disco, sem rede. O leitor já existe (`magi/core/steam_local.py`),
  mas hoje serve ao núcleo; o HUD teria de usá-lo. Não conferi jogo a jogo se há dados;
- **save do jogo:** **viabilidade não verificada** em nenhum jogo fora Pokémon. Nenhum save deles foi aberto.

**Pokémon** (detalhe no §3)

| ideia | onde | dado | como anima | de onde vem |
|---|---|---|---|---|
| **P1. As 6 bandeiras da equipe**: o Pokémon, o nível e a ponta na cor da bola em que ele está | E1 | equipe, ordem, nível, forma, brilhante, bola | desenrolam uma a uma; balançam com o vento; trocou a equipe, a bandeira velha sobe e a nova desce | save |
| **P2. O líder passeia**: às vezes uma Pokébola abre no corrimão e o primeiro da equipe espia a cidade | E8 | o 1º da equipe | bola quica, luz branca, ele olha e volta para a bola, a cada 15–30 min | save |
| **P3. Céu do líder**: partículas leves do tipo dele (brasas, bolhas, folhas, faíscas) | E6, E7 | tipo do 1º | poucas partículas, no lugar das pétalas | save + tabela de tipos |

**The Witcher 3**

| ideia | onde | dado | como anima | de onde vem |
|---|---|---|---|---|
| **W1. Quadro de contratos**: um papel novo pregado a cada 30 min de jogo | E3 | tempo da sessão | a adaga crava, o papel treme; com vento, as pontas levantam | já temos |
| **W2. A Caçada Selvagem**: raro, de madrugada, cavaleiros espectrais cruzam o céu com geada na borda da abertura | E6 | hora real | ≈ 8 s, uma vez por noite; o medalhão vibra junto | já temos |
| **W3. Troféus na viga**: um troféu por conquista recente | E2 | últimas conquistas | balança na corrente; o novo cai e assenta com o "tcham" | Steam local (qual contrato: save, não verificado) |

**Red Dead Redemption 2**

| ideia | onde | dado | como anima | de onde vem |
|---|---|---|---|---|
| **R1. Cartaz de procurada da Condessa**: a recompensa sobe enquanto ele joga | E3 | tempo da sessão | os números viram como placa de estação; um furo de bala novo por hora | já temos |
| **R2. O trem no horizonte** ao entardecer, com fumaça e janelas acesas | E6, abertura de baixo | hora real | cruza em ≈ 20 s, uma vez por hora cheia; apito só visual (vapor) | já temos |
| **R3. Varal do acampamento**: lenço, ferradura, caneca; um item novo por capítulo ou conquista | E1 | conquistas; o capítulo exige o save | ao vento; a ferradura gira | Steam local; capítulo: não verificado |

**Hogwarts Legacy (Sonserina)**

| ideia | onde | dado | como anima | de onde vem |
|---|---|---|---|---|
| **S1. Ampulheta das esmeraldas** da casa | E3 | tempo da sessão, com um punhado extra por conquista | caem uma a uma; numa conquista cai um monte e brilha | já temos + Steam local |
| **S2. Velas flutuantes** no vão de cima | E6, na frente do céu | hora real | acendem uma a uma ao anoitecer, sobem e descem 2–3 px; a luz quente segue a chama | já temos |
| **S3. Um patrono passa pela janela** de madrugada | E6 | hora real (a forma do patrono no save: não verificado) | animal de luz prateada, ≈ 6 s, rastro que some; clareia o corrimão | já temos |

**Cyberpunk 2077**

| ideia | onde | dado | como anima | de onde vem |
|---|---|---|---|---|
| **C1. Letreiro de neon** na viga com uma frase que muda | E2 | tempo da sessão ou hora | liga com falha, um tubo pisca de vez em quando, reflexo no chão | já temos |
| **C2. Trânsito aéreo e propaganda holográfica** atrás da varanda | E6 | hora real | carros voadores com faróis; o holograma troca com o glitch dela | já temos |
| **C3. Ficha de mercenária no quiosque**: nível, reputação e origem | E5 | dados do personagem | linhas digitadas, varredura, glitch na troca | save: não verificado |

**LEGO**

| ideia | onde | dado | como anima | de onde vem |
|---|---|---|---|---|
| **L1. O estandarte montado peça a peça** | E4 | abrir e fechar o jogo | os tijolos caem e encaixam de baixo para cima; ao sair, desmonta | já temos |
| **L2. Chuva de moedinhas** que se junta no chão | E7, raso | tempo da sessão | quicam com brilho; somem em ondas para não virar bagunça | já temos |
| **L3. Dez canecos de minikit** que enchem | E1 | conquistas do jogo (%) | a peça cai no caneco; completo, fogos de blocos | Steam local; minikits de verdade: save, não verificado |

A **torre de LEGO** no chão já foi aprovada em `condessa-acessorios` e não se repete aqui.

**Primeira leva recomendada:** P1, W1, R1, S2, C1 e L1. Só a P1 lê save; as outras usam o que já temos.

## 3. Pokémon em detalhe: os 6 da equipe

### 3.1 É possível

Conferido em 2026-12-02, **só em cópias locais e só de saves de Pokémon**, com a autorização do Pedro. Nenhum dado
dele está neste arquivo.

- **O jogo:** `emulador.py` já acha o emulador e a palavra "pokemon" no caminho da ROM (`emulador.py:76-98`). Falta
  dizer **qual** Pokémon é: uma tabela nome → id do jogo.
- **O save:** no Ryujinx, `bis/user/save/<pasta>/`. A pasta certa é a que tem o id do jogo nos 8 primeiros bytes do
  `ExtraData0`. O arquivo fica em `0/`, que é a versão gravada por último.
- **Formatos que li por inteiro, em Python puro:**
  - geração 9 e Legends novo (`main`, blocos cifrados): o bloco `0x3AA1A9AD` é a equipe, com 6 espaços iguais.
    O tamanho de cada espaço muda por jogo (tamanho do bloco ÷ 6);
  - Let's Go (`savedata.bin`, 1 MB): 6 índices em `0x5A00` apontam para a lista em `0x5C00`, com 260 bytes cada.
- **O que dá para ler:** espécie, forma, nível, apelido, bola, brilhante, ovo e vida. A soma de verificação de cada
  Pokémon bateu em todos os lidos, então dá para descartar leitura ruim.
- **Custo:** 7 a 61 ms por leitura, numa thread à parte, só quando o arquivo muda.
- **Não conferido:** Legends Arceus, e emuladores que não sejam o Ryujinx.

### 3.2 Quando atualiza

- A equipe só chega ao disco quando o jogo **salva**, manual ou automático. A bandeira é a do último save: não é ao
  vivo, e o mesmo vale para a vida.
- O HUD olha a data do arquivo a cada 10 s, espera 5 s sem mudança, lê tudo para a memória e confere as somas. Deu
  errado (save no meio, zerado): fica a última equipe boa e tenta no próximo.
- **Casos a tratar:** espaço vazio (bandeira recolhida), ovo, forma Mega guardada no save, e equipe temporária de
  evento do jogo (aparece como está e volta sozinha no save seguinte).
- As espécies novas (número interno acima de 916) usam outra numeração: precisa de uma tabela de conversão.

### 3.3 Como aparece

- Seis bandeiras em E1, 64×84, uma a cada 100 px, na ordem da equipe. No pano, a cor do tipo e o desenho do Pokémon;
  embaixo, o nível; a ponta é a bola.
- Brilhante: duas estrelinhas a cada 20–40 s. Desmaiado no último save: pano cinza e meio caído. Subiu de nível:
  brilho na bandeira e o número vira.
- Passar o mouse: nome e apelido (opcional).
- **Desenhos:** de terceiros, fora do repo, só os que estiverem na equipe. Sem o desenho, a bandeira mostra a
  Pokébola e o nível.

### 3.4 Segurança e privacidade

- **Só leitura.** O HUD nunca abre o save para escrita, não copia para o repo e não põe a equipe em log nem na rede.
- Lê só a pasta do Pokémon aberto. `[hud] pokemon_equipe = false` desliga.
- Os testes usam um save **sintético**, feito no próprio teste.
- **Licença:** o PKHeX, referência do formato, é GPL-3. O leitor deve ser escrito do zero. O formato de blocos
  precisa de uma tabela fixa de 127 bytes: recomendo guardá-la fora do repo, junto da arte (D21).

## 4. Luz e vida de todo cenário

### 4.1 Diagnóstico: por que hoje não há dia e noite

**O santuário calcula a hora, mas não a usa para pintar.**

| peça | situação | prova |
|---|---|---|
| hora do céu (`sky.Sky`) | calculada certo a cada 5 min | `main_screen.py:737-745` |
| **fundo e cenário** | **ligado sem efeito:** quando a hora muda, o cache é descartado e a tela inteira repinta **a mesma imagem**, 57 vezes num dia inteiro aberto, porque `paint_fundo` não recebe a hora | `main_screen.py:762` e `:818`, `tela_santuario.py:578-579`, `santuario.py:361` |
| `santuario_ceu.py` (C1 do vivo) | escrito, sem commit, e **nenhum módulo do HUD o importa**; ficou em espera de propósito | `tasks.md` deste SDD |
| véu da madrugada (D8 aprovada) | só existe dentro desse rascunho | `santuario_ceu.py:63-87` |
| 6 lanternas | **pintadas acesas no `ambiente.webp`**, com ou sem sol; não há chama, halo nem apagar (L1 não feita) | `santuario_pontos.py:118` só tem as medidas |
| piso e paredes | a luz laranja está na textura: as tábuas têm a mesma cor às 13h e às 2h | `ambiente.webp` |
| janelas da cidade, lua, estrelas | pintadas no `ceu.webp`; fixas (C2–C4 não feitas) | — |
| tela do quiosque, plantas, estandarte | parados (L2, W1 não feitas) | — |
| luzes e vento do palco antigo | não servem: medidos na arte antiga | `cenario_luzes.py`, `cenario_vento.py` |
| **funciona pela hora hoje** | fogo do braseiro (19h15–6h30), vagalumes, tom das pétalas, olhos do lobo, sono dela | `diretor.py:127`, `santuario_particulas.py` |

**Por que as luzes parecem "por fora":**

1. As lanternas não são fonte de luz: são desenho. Nada em volta muda com elas.
2. A única luz viva é a do braseiro, e ela é a **mancha da fogueira do palco antigo**, um retângulo de 443×267 em
   (933, 789), reaproveitado. Somada a um piso que já é laranja, quase não aparece (≈ +20 de 255 no vermelho).
3. Ela não sabe o que é parede e o que é vão: **≈ 18% da área acesa cai sobre a abertura**, clareando a cidade lá
   longe.
4. As peças recortadas da arte noturna trazem uma **franja azul de céu** nas beiradas (estandarte, plantas,
   lanternas). Com outro céu atrás, a franja aparece.

**Ligar o rascunho não resolve.** Rodei-o em memória (1h30, 6h, 13h e 18h15) e ele tem defeitos visíveis: retângulos
e listras verticais no céu de dia, o contorno da lua às 13h e as lanternas acesas ao meio-dia. Cada troca de hora custou 225–243 ms
em outra thread (o design previa < 150), mais 242 ms na primeira. Fazer o dia recolorindo uma pintura noturna não fica
bom: por isso a proposta abaixo usa arte própria para cada luz.

### 4.2 O ciclo

| fase | horas | céu | cenário e ela | luzes |
|---|---|---|---|---|
| madrugada | 23h–5h | noite, menos janelas, névoa baixa | véu azul-roxo até 30% (D8), nela também | lanternas fracas; braseiro manda |
| amanhecer | 5h–7h30 | rosa no horizonte, vai para o claro | frio → neutro | apagam uma a uma, 5h30–6h30 |
| dia | 7h30–17h | claro, sol, nuvens | neutro e claro, sombras curtas | apagadas; só telas e neon fracos |
| entardecer | 17h–19h15 | laranja e roxo, sol baixo | quente (≈ +4%), luz vindo da abertura | acendem uma a uma, 18h15–19h15 |
| noite | 19h15–23h | lua na fase real, estrelas | frio (≈ −6%) | todas, com chama e halo |

São as horas do `sky.py` e dos SDDs aprovados. A passagem é contínua, em passos de 5 min.

**Por fundo:**

| fundo | dia | entardecer | noite e madrugada | vida |
|---|---|---|---|---|
| **o de hoje** (cidade roxa) | lavanda claro, prédios com névoa | horizonte rosa, primeiras janelas | a arte de hoje | janelas uma a uma, luz das antenas, nuvens, estrela cadente |
| **espaço** | a estrela de perto: a face iluminada do planeta, céu azul-claro na borda | a linha da noite cruza o planeta | planeta escuro com luzes, via láctea | planeta gira devagar, nave, meteoros |
| **megacidade com chuva** | cinza-azulado, chuva fina, neon fraco | nuvem laranja por baixo | neon forte, chuva cheia, relâmpago raro | chuva, faróis no ar, vapor, letreiros |
| **floresta e montanhas** | verde, montanha azul, sol | contraluz, vale dourado | silhueta, lua, neblina no vale | neblina, pássaros, folhas; às vezes cabana acesa ou aurora |

### 4.3 Luz presa às lâmpadas

Cada lâmpada é um conjunto de quatro coisas na mesma âncora, então a luz nunca fica "por fora":

1. **vidro apagado** (na peça) e **vidro aceso** (por cima);
2. **chama ou tubo** em 3 degraus, trocando 4–7 vezes por segundo;
3. **halo** em 3 anéis pontilhados, **recortado pela máscara do que é sólido** (não passa para o céu) e deslocado
   junto quando a lanterna balança;
4. **poça de luz** na superfície certa: elipse no piso (y 925–999), mancha na coluna ou na parede.

- **Nela e nos pets:** quem entra no raio recebe a mesma luz, recortada pela silhueta, com o acessório junto. É a
  técnica do palco antigo (`condessa_pontos.LuzNela`), que o santuário não usa hoje.
- **No braseiro:** sai a mancha antiga e entra uma luz medida para este piso, recortada, com fagulhas e fumaça.
- **Piso molhado** (chuva) e **metal** (futurista): reflexo vertical da lâmpada em 2–3 faixas quebradas.
- **Ordem de pintura:** fundo → vivos do céu → cenário neutro com a luz da hora → enfeites → ela e os pets → véu →
  luzes somadas → molduras e textos. **Os textos nunca escurecem.**
- Hoje não há plano entre o céu e o cenário: os dois são um fundo só em cache. É a mudança estrutural desta parte.
  Vale para chuva, astros, nuvens, janelas e tudo que for E6.

### 4.4 Como gerar as peças com a luz separada

Para cada tema de **cenário**, na mesma caixa e a partir da mesma peça aprovada:

1. **Peça apagada e neutra:** "todas as lâmpadas apagadas, luz branca difusa de dia nublado, sem luz colorida
   pintada no piso, nas paredes ou nas bordas". É a peça que vai para a tela.
2. **Peça acesa:** a mesma, só com as lâmpadas ligadas. Serve só para tirar o **vidro aceso** e a cor dele, dentro
   da caixa do vidro. O resto é descartado, porque o modelo sempre desloca um pouco a imagem.
3. **Máscara de luz (por código):** 1 canal por lâmpada, com halo e poça calculados da âncora e recortados pelo tipo
   de superfície (piso, parede, coluna ou vazio). Sem arte nova e sempre alinhada.
4. **Máscara emissiva:** neon, telas, brasas e janelas que não escurecem com a noite.
5. **Borda limpa:** alfa 0 ou 255 nas beiradas, sem resto de céu. Um teste procura cor de céu na franja.

Para cada tema de **fundo**: três céus (dia, entardecer, noite) com **a mesma silhueta**, sem sol, lua, nuvens nem
chuva, que são peças vivas; e uma máscara das janelas e letreiros. A madrugada é a noite com menos janelas e névoa.
Só o pedaço x 823–1910 × y 169–867 aparece (`santuario_pontos.py:168-170`): guardar em memória só ele custa
≈ 3 MB por céu, contra ≈ 15 MB da tela inteira.

**Isto muda o pedido de arte da G1.** Nenhuma peça deve ser gerada antes da D24: peça gerada acesa seria refeita.
As amostras de hoje já têm luz laranja no piso e entram só como referência.

### 4.5 Vida por tema

| cenário | o que cai ou flutua | o que se mexe | a luz |
|---|---|---|---|
| **ruína de hoje** | pétalas, vagalumes | plantas, estandarte, correntes, heras | lanternas a chama |
| **estufa** | pólen, borboletas de dia | folhas grandes, gotas no vidro, regador pingando | lâmpadas de jardim, sol entrando em faixas |
| **castelo gótico** | poeira, morcegos ao longe, névoa no chão | flâmulas, correntes | tochas, vitral que pinta o piso de dia |
| **templo japonês** | folhas de bordo ou pétalas | sinos de vento, cordas, bambu que bate | lanternas de papel (luz difusa, balançam) |
| **futurista** | partículas de holograma, vapor | ventoinhas, painéis, braço mecânico lento | tubos de neon, telas, reflexo no metal |

- **Vento único** (`vivo_tecnica.Vento`) para plantas, panos, lanternas, chuva e bandeiras dos jogos.
- **Chuva** só no fundo que a pede: riscos em dois planos nas aberturas, gotas pingando da viga, respingo no corrimão de
  baixo. **Não chove dentro da varanda.** Névoa: 2 faixas bem lentas.
- **Gráficos:** metal com neon (um tubo respira ou falha a cada 1–3 min), madeira e latão (brilho que corre no
  metal), vidro fosco (o reflexo muda com a hora). Só na borda, nunca atrás do texto.

### 4.6 Custo e limites

Referência medida nos SDDs: parada, 11,2 repinturas/s a 0,39 ms; a tela inteira custa ≈ 4–5 ms só de camadas e 12–20 ms
com os textos. **O HUD só abre com jogo aberto: o que ele gasta sai do jogo.** Abaixo são **estimativas**, a medir
antes de aprovar o resultado.

| item | repinturas | CPU de um núcleo (estimada) |
|---|---|---|
| troca da hora | 1 a cada 5 min, só nas transições, fora da thread da tela | ≈ 0 |
| 6 lanternas | 4–7/s cada, caixas de ≈ 80×90 | 0,5–1% |
| vento, folhas e partículas | ≤ 10/s, caixas pequenas | 0,5–1% |
| nuvens, sol, lua, janelas | ≤ 2/s | < 0,3% |
| **chuva nas aberturas** (≈ 13% da tela) | 10/s | 1,5–3% |
| enfeites do jogo | ≤ 5/s parados; 24–30/s por 3 s ao surgir | < 0,5% |

- **Limites propostos:** ≤ 2% parada nos fundos calmos e ≤ 4% com chuva; ≤ 40 repinturas/s; ≤ 60 MB de imagem em
  memória para os fundos e cenários; nenhuma repintura da tela inteira por animação.
- **Corte, nesta ordem:** chuva a 5/s → lanternas de baixo dividem a chama → menos partículas. Um `modo_leve` força
  tudo isso.
- `MAGI_NO_VIVO=1` desliga a vida e mantém dia e noite.

## 5. Decisões para o Pedro (a recomendada primeiro)

- **D18 — Que enfeites de jogo fazer primeiro?**
  **(a)** um por jogo: bandeiras do Pokémon, quadro de contratos, cartaz de procurada, velas, neon e estandarte de
  LEGO; (b) só o Pokémon completo e depois os outros; (c) todas as ideias de uma vez.
- **D19 — Como mostrar os 6 Pokémon?**
  **(a)** seis bandeiras penduradas na viga, com desenho, nível e a bola; (b) seis Pokébolas na viga, que abrem de
  vez em quando; (c) os seis soltos pela varanda (precisa de seis vagas e de animação para cada um; não cabe hoje).
- **D20 — De onde vêm os desenhos dos Pokémon?**
  **(a)** você põe numa pasta fora do repo os ícones que quiser; (b) geramos no AI Studio só os da sua equipe, um
  por um, também fora do repo; (c) sem desenho, só bola e nível.
- **D21 — O HUD pode ler o save do Pokémon enquanto você joga?**
  **(a)** sim, só leitura, só o Pokémon aberto, com a tabela do formato fora do repo; (b) só quando o jogo fecha;
  (c) não, você escolhe a equipe num arquivo.
- **D22 — E os saves dos outros jogos?**
  **(a)** por enquanto não: usar o tempo da sessão e as conquistas da Steam que já estão no PC; (b) eu verifico um
  jogo por vez, com a sua autorização para cada um.
- **D23 — Como fazer o dia e a noite dos fundos?** (substitui a recomendação da D13)
  **(a)** três céus por fundo (dia, entardecer e noite), mesma silhueta, passando aos poucos de um para o outro;
  (b) dois (dia e noite), com o entardecer por código; (c) um só, recolorido por código (testado: ficou ruim).
- **D24 — Gerar as peças do cenário apagadas, com a luz à parte?**
  **(a)** sim, todas, inclusive a ruína de hoje refeita; (b) só nos temas novos, e a ruína fica sempre acesa.
- **D25 — Quanto a noite muda a Condessa?**
  **(a)** de leve: um pouco mais fria à noite, quente ao entardecer e perto do fogo, até 30% de véu na madrugada;
  (b) só o véu da madrugada; (c) nada, ela fica sempre com as cores de hoje.
- **D26 — Quando chove?**
  **(a)** sempre na megacidade, mais fraca de dia; (b) às vezes, por sorteio; (c) pela chuva de verdade da sua
  cidade (precisa de internet).
- **D27 — Quanto o HUD pode gastar?**
  **(a)** até 2% de um núcleo parado e 4% com chuva, cortando sozinho se passar; (b) tudo no máximo; (c) modo leve
  sempre que houver jogo aberto.
- **D28 — Por onde começar?**
  **(a)** 1º a ruína de hoje com dia, noite e luz de verdade (é a prova da técnica), 2º as bandeiras do Pokémon,
  3º os temas novos já com a luz separada; (b) as bandeiras primeiro, porque não dependem da luz; (c) os temas
  primeiro, parados.

Continuam abertas as D8–D12 e D14–D16 do [requirements.md](requirements.md). A D17 (primeiros temas) já tem a lista
escolhida; falta a ordem, que é a D28.

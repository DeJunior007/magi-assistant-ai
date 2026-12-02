# PROPOSTA — enfeites por jogo, luz e vida do cenário (2026-12-02)

> **PROPOSTA, não aprovada.** Só ideias: nenhum código, nenhuma arte e nenhuma geração foi feita. Os **temas** de cada
> camada já foram escolhidos pelo Pedro ([APROVACAO-2026-12-02.md](APROVACAO-2026-12-02.md)). O que está aqui é como
> os jogos entram por cima deles e como a luz passa a funcionar. Decisões novas: D18–D28 (§5).
>
> **Respostas do Pedro em 2026-12-02**, repassadas pelo orquestrador e anotadas no §5: D10, D11, D18 (em parte), D19,
> D21, D24 e D28. A D20 e as ideias do §2.2 vieram depois (APROVACAO-2026-12-02.md). O resto continua em aberto.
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

### 2.2 Ideias por jogo, com o que existe em cada um

Revisto em 2026-12-02, a pedido do Pedro: "sempre tentar pegar elementos que realmente existem no jogo, não só os
temas".

**Como ler:**

- **Nomes:** conferidos em buscas genéricas sobre os jogos (fontes no §2.5). Um **[nc]** marca o que não consegui
  confirmar; confere-se na referência antes de desenhar. Os nomes em português são tradução minha, salvo Carpeado.
- **Tamanho:** **G** = enfeite grande, **P** = pequeno. Só um de cada por vez (§2.4).
- **Entrada e saída**, quando a ideia não diz outra coisa: entra pela magia dela (≈ 3 s, com "tcham") e sai desfeito em
  ≈ 2 s. Nada aparece nem some seco.
- **Reação:** só gestos e expressões **que já existem**. "Olha a cidade" = `virar` → `idle-virada` → `desvirar`. As
  reações sentada no PC dependem da folha `pcsentada`, ainda em produção; sem ela, vale a reação em pé.
- **Dado:** hora, sessão (`gamerhud.session_minutes`) e conquistas (Steam local, `magi/core/steam_local.py`, que o HUD
  ainda não usa e que não conferi jogo a jogo). **Save, só no Pokémon.**
- **Custo** (estimado, a medir; % de um núcleo):
  - **c1** quase parado: ≤ 2 repinturas/s, < 0,1%;
  - **c2** animação pequena contínua: ≤ 5/s, < 0,3%;
  - **c3** evento no céu: 10/s por ≤ 20 s, 1–2% só enquanto passa. Todo c3 depende do plano entre o céu e o cenário
    (§4.3).
- **Arte:** personagens, marcas e letreiros são de terceiros. Ficam **sempre fora do repo** e são feitos **a partir de
  referência do jogo, nunca inventados**. Sem referência, a ideia espera.

#### Pokémon

- **P1. As 6 bandeiras da equipe** (G, E1) — **escolhida**. Detalhe no §3.
  - Anima: desenrolam uma a uma; balançam com o vento; a trocada sobe e a nova desce; "tcham" quando sobe de nível.
  - Reação: ela faz `orgulhosa` quando alguém sobe de nível; o Pikachu dá o `pulo`.
  - Dado: save. Custo: c2.
- **P2. O líder sai da Poké Bola** (P, E8): o primeiro da equipe espia a cidade por ≈ 20 s, a cada 15–30 min.
  - Anima: a bola quica e abre em luz branca; ele respira e olha; volta em luz vermelha e a bola rola para fora.
  - Reação: ela faz `acenar`; o Pikachu solta `faisca`; a gata faz `desconfiar`.
  - Dado: save (o 1º da equipe). Custo: c1, com c2 durante a visita.
- **P3. Torre Prisma e Z-A Royale** (G, E6; Legends: Z-A): a torre de Lumiose ao longe. À noite, a luz de uma zona de
  batalha sobe entre os prédios.
  - Anima: a torre acende de baixo para cima ao anoitecer; pisca devagar; "tcham" no topo; apaga de cima para baixo.
  - Reação: ela olha a cidade quando a torre acende.
  - Dado: hora. Custo: c1, com c3 ao acender.
- **P4. Cristal de Tera Raid** (G, E6; Scarlet/Violet): o facho de luz que sobe do cristal no horizonte, na cor do tipo
  do líder.
  - Anima: o cristal brota e o facho sobe; brilha por ≈ 15 s; estilhaça em "tcham" e os cacos viram partículas.
  - Reação: `expr2: surpresa`; o Pikachu dá o `pulo`.
  - Dado: sessão (a cada hora) e save (tipo). Custo: c3.
- **P5. Gimmighoul no baú** (P, E8; Scarlet/Violet): o baú pousado no corrimão. A Forma Errante foge e larga moedas.
  - Anima: o baú cai e assenta; a tampa abre uma fresta e fecha a cada 2–5 min; uma moeda a cada 30 min de jogo; sai
    correndo.
  - Reação: ela faz `expr2: piscadinha`; a gata faz `desconfiar` quando a tampa abre.
  - Dado: sessão. Custo: c1.
- **P6. Snorlax dormindo na ponte da Rota 12** (G, E6, abertura de baixo; Let's Go).
  - Anima: desce devagar e deita; a barriga sobe e desce; com 2 h de jogo toca a Poké Flauta, ele acorda ("tcham"), se
    espreguiça e vai embora.
  - Reação: ela faz `expr2: bocejo` olhando para ele, e `rindo` quando ele acorda; a gata dorme.
  - Dado: sessão. Custo: c2.

#### The Witcher 3

- **W1. Quadro de avisos com contratos de bruxo** (P, E3): um papel novo a cada 30 min.
  - Anima: a adaga crava e o papel treme; as pontas levantam com o vento; "tcham" = selo de cera no contrato cumprido; os
    papéis voam na saída.
  - Reação: ela faz `thinking` ao entrar papel novo; o medalhão vibra se o contrato é de monstro.
  - Dado: sessão; selo por conquista. Custo: c1.
- **W2. O Naglfar no céu** (G, E6): o navio da Caçada Selvagem e de Eredin, com a geada do Frio Branco na borda da
  abertura. Uma vez por noite, entre 0h e 4h.
  - Anima: a geada cresce na borda; o navio sai da névoa, cruza em ≈ 15 s e some nela; "tcham" = a geada quebra.
  - Reação: o medalhão vibra, o lobo faz `uivar`, a gata faz `desconfiar`, ela olha a cidade.
  - Dado: hora. Custo: c3.
- **W3. Troféus de monstro** (P, E2): os que o jogo tem, como grifo, katakan, forktail, fiend e chort. Um por conquista
  nova, no máximo 3.
  - Anima: o novo cai preso na corrente, quica e assenta ("tcham"); balançam; sobem na saída.
  - Reação: ela faz `orgulhosa`; o corvo pousa perto.
  - Dado: conquistas (qual monstro caiu exigiria save: fica por ordem fixa). Custo: c1.
- **W4. Partida de Gwent no quiosque** (P, E5): as fileiras de cartas e o placar em miniatura.
  - Anima: as cartas viram uma a uma; uma jogada a cada 20–40 s; "tcham" na rodada ganha; recolhem.
  - Reação: sentada, `pensar` e depois `comemorar` ou `bufar`; em pé, `expr2: pensando`.
  - Dado: nenhum do jogo; o resultado é sorteio. Custo: c1.
- **W5. Lugar de Poder** (P, E7): o glifo de um Sinal (Igni, Quen) aceso no piso; não ocupa vaga.
  - Anima: o risco corre como brasa até fechar o desenho; pulsa por 1 min; "tcham" = anel de luz raso; apaga em cinza.
  - Reação: o medalhão vibra quando ela passa por cima; os olhos do lobo brilham, se for noite.
  - Dado: sessão (a cada 2 h, um Sinal diferente). Custo: c2 enquanto aceso.
- **W6. Carpeado no lugar impossível** (P, E8): a égua do Geralt em cima do corrimão, como no bug que virou carta de
  Gwent. Raro (§2.3).
  - Anima: cai do alto já em pé; mastiga, parada; "tcham" = entorta de um jeito errado por um quadro e conserta; some
    quando ninguém está olhando, com a poeira de quem correu.
  - Reação: ela faz `confused` e depois `rindo`; o lobo levanta a cabeça, se a pose dele permitir.
  - Dado: sorteio. Custo: c1.

#### Red Dead Redemption 2

- **R1. Cartaz de procurada da Condessa** (P, E3): a recompensa sobe enquanto ele joga, como no sistema de procurado.
  - Anima: é pregado a marteladas; os números viram como placa de estação; um furo de bala por hora ("tcham"); é
    arrancado na saída.
  - Reação: `emburrada` no primeiro valor, baixo demais; `orgulhosa` quando passa de mil dólares.
  - Dado: sessão. Custo: c1.
- **R2. O trem do Leviticus Cornwall** (G, E6, abertura de baixo): ao entardecer, uma vez por hora cheia.
  - Anima: a fumaça chega antes; cruza em ≈ 20 s com as janelas acesas; "tcham" = jato de vapor; some no túnel.
  - Reação: ela olha a cidade; o Pikachu solta `faisca`.
  - Dado: hora. Custo: c3.
- **R3. Acampamento de Horseshoe Overlook** (G, E1): varal com lenço, ferradura e caneca, e o caldeirão do Pearson.
  - Anima: a corda estica e cada item é pendurado; balançam; o guisado fica pronto ao meio-dia ("tcham" de vapor), como
    no jogo; a corda recolhe.
  - Reação: ela faz `happy` quando o guisado fica pronto; a gata senta e olha.
  - Dado: hora; um item por conquista. Custo: c2.
- **R4. O balão do Arturo Bullard** (G, E6): da missão "Icarus and Friends", só de dia.
  - Anima: sobe atrás dos prédios, cruza em ≈ 20 s, com a chama acendendo 2 vezes ("tcham"); desce ao longe.
  - Reação: ela faz `acenar`.
  - Dado: hora e sessão (1 por dia). Custo: c3.
- **R5. O Bisão Branco lendário** (G, E6, abertura de baixo): no horizonte, ao amanhecer, com neblina.
  - Anima: a neblina abre; ele para, bufa vapor ("tcham"), encara e sai andando.
  - Reação: ela faz `expr2: surpresa` e olha a cidade; a gata faz `desconfiar`.
  - Dado: hora e conquistas (troca por urso Bharati, cervo ou alce lendário). Custo: c3.
- **R6. O retrato do Homem Estranho** (P, E3): da cabana de Bayall Edge. O quadro ganha um pedaço a cada dia em que ele
  joga, e só termina no 7º.
  - Anima: pinceladas surgem sozinhas; parado; "tcham" no último dia: por 1 s, a silhueta aparece refletida; o pano
    cobre o quadro na saída.
  - Reação: `expr2: pensando` nos primeiros dias, `alert` no último; a gata chia.
  - Dado: dias jogados, guardados pelo HUD (novo). Custo: c1.

#### Hogwarts Legacy (Sonserina)

Não foi marcada na pergunta. Entra porque ele pediu criatividade "para cada um dos jogos"; falta ele escolher.

- **S1. Ampulheta das esmeraldas** (P, E3): a dos pontos da Sonserina. No jogo ela é só decoração; aqui, conta.
  - Anima: monta de baixo para cima; uma esmeralda a cada 10 min; numa conquista cai um monte ("tcham"); esvazia.
  - Reação: ela faz `orgulhosa` na conquista.
  - Dado: sessão e conquistas. Custo: c1.
- **S2. A Lula Gigante do Lago Negro** (G, E6): as janelas do salão comunal da Sonserina dão para o lago. As aberturas
  ganham um verde de água e a lula passa.
  - Anima: a água sobe com luz ondulada; um tentáculo, depois o olho, em ≈ 15 s; "tcham" = a ventosa gruda na borda e
    solta; a água desce.
  - Reação: ela olha a cidade e faz `acenar`; a gata faz `desconfiar`.
  - Dado: hora (noite) e sessão (a cada 2 h). Custo: c3, o mais caro desta lista: medir antes.
- **S3. Estátua do Demiguise** (P, E8): a lua que ela segura só acende à noite; no jogo, só à noite dá para pegá-la.
  - Anima: aparece aos poucos, de transparente a sólida; os olhos mexem a cada 3–8 min; "tcham" quando a lua acende;
    volta a ficar invisível.
  - Reação: ela faz `expr2: piscadinha` quando a lua acende; a gata faz `desconfiar` quando a estátua mexe os olhos.
  - Dado: hora. Custo: c1.
- **S4. Chama de Flu da Ignatia Wildsmith** (P, E3): o meio-busto dela e o fogo verde da rede de viagem.
  - Anima: o busto encaixa; o fogo verde acende em "tcham" no começo do jogo e a cada hora; ela "comenta" em um balãozinho
    com três pontos; o fogo se recolhe.
  - Reação: `emburrada` na 3ª vez, porque os jogadores também reclamam dela.
  - Dado: sessão. Custo: c2.
- **S5. Páginas voadoras do Guia de Campo** (G, E1): uma página a cada 30 min, até 6.
  - Anima: entra voando pela abertura, rodeia a lanterna e se prende no varal ("tcham"); as pontas batem; saem em revoada.
  - Reação: ela faz `acenar` na hora em que a página vem: parece um Accio.
  - Dado: sessão; página dourada por conquista. Custo: c2.
- **S6. A hipogrifo Highwing** (G, E6): cruza no amanhecer e no entardecer.
  - Anima: um ponto cresce, plana em ≈ 12 s, uma pena cai na varanda ("tcham"), some nas nuvens.
  - Reação: ela faz `happy` e olha a cidade; o corvo voa, se estiver na tela.
  - Dado: hora. Custo: c3.

#### Cyberpunk 2077

- **C1. Nave do Trauma Team** (G, E6) — **escolhida**, no lugar da "caçada no céu": o AV Zetatech Atlus.
  - Anima: as luzes chegam antes do casco; desce, paira 5 s e vai embora em ≈ 18 s; "tcham" = o holofote varre o corrimão
    e o piso; some entre os prédios.
  - Reação: ela olha a cidade; a gata faz `desconfiar`.
  - Dado: sessão (1 a cada 60–90 min); numa conquista, passa na hora. Custo: c3.
- **C2. Invasão de netrunner** (P, E5) — **escolhida**: o Protocolo de Violação (Breach Protocol), com a matriz de
  códigos (1C, 55...), o cronômetro e os daemons Datamine à direita.
  - Anima: a tela falha; linha e coluna acendem e os códigos são escolhidos em ≈ 12 s; "tcham" = daemon carregado, com o
    glitch dela; a tela limpa de cima para baixo.
  - Reação: sentada, `teclar` e `comemorar`; em pé, `expr2: brava` e o glitch do acessório. 1 em cada 5 falha: `bufar`.
  - Dado: sessão (a cada 40–60 min). Custo: c2 por 15 s.
- **C3. Braindance no quiosque** (P, E5) — **escolhida**: o editor da Judy Alvarez, com as camadas visual, térmica e de
  áudio. Ela trabalha no Lizzie's Bar.
  - Anima: a cena abre em varredura; troca de camada a cada 10 s e a tela muda de cor; "tcham" = uma pista marcada;
    rebobina e fecha.
  - Reação: sentada, `ler` e `pensar`; em pé, `thinking`.
  - Dado: hora (das 14h às 22h). A camada térmica entra quando a GPU esquenta (`gpu_temp`, que o HUD já recebe). Custo: c2 por
    45 s.
- **C4. Bar da noite: o Afterlife** (G, E1) — **escolhida**: o letreiro e a prateleira da Claire Russell, das 22h às 5h.
  Os drinques têm nome de lenda: Johnny Silverhand e Jackie Welles.
  - Anima: o neon liga com falha; um tubo pisca; uma garrafa acende por hora de jogo ("tcham"); apaga letra por letra.
  - Reação: ela faz `happy` ao ligar e `bocejo` depois das 2h. À 1h, um copo aparece em E8 (P).
  - Dado: hora e sessão. Custo: c2.
- **C5. Delamain na tela** (P, E5): a IA dos táxis cumprimenta no começo do jogo e oferece corrida de madrugada.
  - Anima: o rosto se forma em linhas; mexe os olhos; "tcham" = corrida confirmada; desfaz em linhas.
  - Reação: ela faz `acenar`; de madrugada, `bocejo`.
  - Dado: abertura do jogo e hora. Custo: c1.
- **C6. Nibbles** (P, E8): o gato do Megaprédio H10, onde o V mora. **[nc]** na aparência: conferir na
  referência.
  - Anima: pula para o corrimão; balança o rabo, lambe a pata; "tcham" = encara quem olha; pula para fora.
  - Reação: a gata da casa faz `desconfiar`; a Condessa faz `rindo`.
  - Dado: sessão (1 por dia). Custo: c1.

#### LEGO

Muda por jogo da série. A **torre de LEGO** no chão já foi aprovada em `condessa-acessorios` e não se repete aqui.

- **L1. O estandarte montado peça a peça** (G, E4), com o símbolo do jogo aberto.
  - Anima: os tijolos caem e encaixam de baixo para cima ("tcham" no último); um bloco solto balança; desmonta na saída.
  - Reação: ela faz `happy`; a gata olha as peças caírem.
  - Dado: abrir e fechar o jogo. Custo: c1.
- **L2. Moedinhas (studs) com valor de verdade** (P, E7): prata 10, ouro 100, azul 1.000, roxa 10.000.
  - Anima: caem e quicam com brilho; a roxa é o "tcham"; são aspiradas em onda, para não acumular.
  - Reação: ela faz `pulinho` na roxa; o Pikachu dá o `pulo`.
  - Dado: sessão (prata por 5 min, ouro por 30, azul por hora, roxa por conquista). Custo: c2 ao cair.
- **L3. Os minikits** (G, E1): 10 vagas no LEGO Batman 2, 5 no The Skywalker Saga.
  - Anima: os recipientes descem no varal; cada peça cai no seu; completo, montam uma miniatura ("tcham"); sobem.
  - Reação: ela faz `orgulhosa` ao completar.
  - Dado: % de conquistas (os minikits de verdade exigem save). Custo: c1.
- **L4. O droide Gonk** (P, E8; The Skywalker Saga): anda devagar pelo corrimão. Raro: o Super Gonk.
  - Anima: entra andando, para, cai sentado e levanta ("tcham"); sai andando pelo outro lado.
  - Reação: ela faz `rindo`; a gata faz `desconfiar`.
  - Dado: sessão (a cada 45 min). Custo: c2 por 20 s.
- **L5. Barra de True Jedi** (P, E2; The Skywalker Saga): prata, azul e roxo, um Bloco Kyber em cada marca.
  - Anima: a barra encaixa; enche aos poucos; "tcham" em cada marca, com o bloco girando; desmonta em moedinhas.
  - Reação: `happy` nas duas primeiras, `orgulhosa` na última.
  - Dado: sessão (1, 2 e 3 h). Custo: c1.
- **L6. Bloco Vermelho** (P, E8; LEGO Batman: Legacy of the Dark Knight): um por conquista nova.
  - Anima: cai girando, quica e assenta; brilha; "tcham" = por 10 s as pétalas viram pecinhas; desmonta.
  - Reação: ela faz `expr2: surpresa`.
  - Dado: conquistas. Custo: c1.

**Saíram da versão anterior:** P3 antiga (céu do líder: a cor do tipo foi para a P4), W2 antiga (cavaleiros no céu: virou o
Naglfar), S2 e S3 antigas (velas e patrono: temas, sem elemento conferido no jogo), C1 a C3 antigas (neon genérico,
trânsito aéreo e ficha, que exigia save).

**Primeira leva recomendada**, só com o que ele escolheu: P1, L1, W1, R1 e C1 a C4. Da Sonserina, se ele quiser: S3, a mais
barata. Só a P1 lê save. W1, R1, L1, C2, C3 e C4 não dependem do plano novo do céu; a C1 depende.

### 2.3 Momentos raros

Surpresas para ele contar depois. Todas são eventos de até 20 s.

| jogo | surpresa | quando | o que acontece |
|---|---|---|---|
| Pokémon | **Floette**, a Flor Eterna do AZ (Legends: Z-A), em E8 | ao abrir, 1 vez por mês | pousa, a flor brilha e ela vai embora; o Pikachu olha |
| Pokémon | **Distorção espaço-temporal** (Legends: Arceus), em E6 | sorteio depois de 2 h | a cúpula roxa cresce e estoura; o Pikachu solta `faisca` |
| Witcher | **Carpeado** no corrimão (W6) | sorteio | ver W6 |
| Witcher | **Gaunter O'Dimm** (Hearts of Stone), em E3 | meia-noite em ponto, 1 vez por mês | uma palma e **tudo para por 4 s**: ela, pets, pétalas e fogo. Só ele se mexe. Textos e medidores continuam |
| RDR2 | **OVNI**, como em Hani's Bethel e no Monte Shann, em E6 | depois de 0h | luz verde, paira e some; a gata faz `desconfiar` |
| RDR2 | **"Gavin?"**, o grito do Nigel | sorteio | um balãozinho vem de fora da tela; ela faz `confused`. Ninguém responde, nunca |
| Hogwarts | **O olho da Lula** fica até ela acenar (S2) | 1 em 10 das S2 | ela faz `acenar` e só então a lula sai |
| Cyberpunk | **MaxTac** no lugar do Trauma Team, em E6 | 1 em 10 das C1 | AV com sirene; a tela do quiosque mostra 5 estrelas; ela faz `alert` |
| LEGO | **Stan Lee em Perigo** (LEGO Marvel Super Heroes), em E2 | 1 vez por semana | o bonequinho fica pendurado; um clique do Pedro o salva e cai um Bloco Dourado. Sem clique, ele sobe sozinho |

- **Limite:** no máximo **1 surpresa por sessão**, nunca nos primeiros 10 min. A mesma não se repete antes de 7 dias.
- **Registro:** o HUD guarda só o nome da surpresa e a data, num arquivo local fora do repo.
- Stan Lee é pessoa real: só o boneco do próprio jogo, por referência, e só se o Pedro quiser.

### 2.4 Como não poluir a tela

1. **No máximo um enfeite grande e um pequeno por vez.** G mora em E1, E4 ou E6; P, em E2, E3, E5, E7 ou E8.
2. **O fixo dá lugar ao evento.** Se um G passa no céu, o G fixo (bandeiras, letreiro, estandarte) recolhe antes, em
   ≈ 1 s, e volta depois. Com as bandeiras isso custa espaço de tela que é delas: por isso, no máximo 1 evento G por hora.
3. **O pequeno reveza.** Um P fica de 20 a 40 min e troca pelo próximo da lista do jogo, com a magia. Nunca dois ao
   mesmo tempo, e o copo da C4 conta como P.
4. **Espera a vez.** Nenhum evento começa com ela falando, andando, na escada, na visita ao PC ou com tema trocando. Espera
   até 5 min; passou disso, perde a vez.
5. **E5 é dela.** O que ela faz no PC tem prioridade: o enfeite da tela só entra com o PC livre, ou quando combina com a
   ação.
6. **Reação com medida.** Ela reage a 1 em cada 3 repetições e sempre à primeira do dia. Um pet só por evento, com a única
   exceção do W2.
7. **Nada na frente** dela, dos pets, dos textos, dos gráficos nem do balão. Nada pisca mais de 3 vezes por segundo em
   área grande.
8. **Dois jogos abertos:** vale o mesmo que escolhe o acessório. Nunca mistura enfeites de dois jogos.
9. **Botão de sossego:** "menos enfeites" na bandeja deixa só o G fixo.

### 2.5 Fontes dos nomes

Buscas genéricas sobre os jogos, sem dado nenhum do Pedro. Li o resumo da busca, não cada página inteira.

- **Pokémon:** [Hotel Z, AZ e Floette](https://bulbapedia.bulbagarden.net/wiki/Hotel_Z) ·
  [Lumiose](https://legends.pokemon.com/story-world/lumiose-city) ·
  [Z-A Royale](https://strategywiki.org/wiki/Pok%C3%A9mon_Legends:_Z-A/Battling_in_the_Z-A_Royale) ·
  [Tera Raid](https://bulbapedia.bulbagarden.net/wiki/Tera_Raid_Battle) ·
  [Gimmighoul](https://bulbapedia.bulbagarden.net/wiki/Gimmighoul_Coin) ·
  [Snorlax](https://gamerant.com/pokemon-lets-go-snorlax/) ·
  [distorção](https://bulbapedia.bulbagarden.net/wiki/Space-time%20distortion)
- **The Witcher 3:** [quadro de avisos](https://witcher-games.fandom.com/wiki/Notice_board) ·
  [Naglfar](https://witcher.fandom.com/wiki/Naglfar) ·
  [troféus](https://www.gamerguides.com/the-witcher-3-wild-hunt/database/horse-items-roach/trophy-1) ·
  [Lugares de Poder](https://witcher.gamepedia.com/Place_of_power) ·
  [Carpeado](https://criticalhits.com.br/games/the-witcher-3-como-fazer-carinho-no-carpeado/) ·
  [carta da Roach](https://gamerant.com/the-witcher-3-get-roach-gwent-card-guide/) ·
  [Gaunter O'Dimm](https://witcher.fandom.com/wiki/Gaunter_O%27Dimm)
- **RDR2:** [procurado](https://www.gamepressure.com/red-dead-redemption-2/wanted-system/z2b7e4) ·
  [Cornwall](https://www.wikipedia.org/wiki/Sadie_Adler) ·
  [guisado do Pearson](https://www.redbull.com/ie-en/red-dead-redemption-2-camp-locations-party) ·
  [balão](https://www.gtabase.com/red-dead-redemption-2/vehicles/hot-air-balloon) ·
  [animais lendários](https://gamesradar.com/red-dead-redemption-2-legendary-animals-guide) ·
  [Bayall Edge](https://reddead.fandom.com/wiki/Baygall_Edge) ·
  [OVNI](https://www.pcgamer.com/red-dead-redemption-2-rdr2-secrets-easter-eggs-ufo-vampire/) ·
  [Nigel e Gavin](https://www.gtabase.com/red-dead-redemption-2/characters/nigel-gavin-s-friend)
- **Hogwarts Legacy:** [ampulhetas](https://hogwartslegacy.wiki.fextralife.com/House+Point+Hourglasses) ·
  [Lula Gigante](https://digitaltrends.com/gaming/hogwarts-legacy-find-giant-squid) ·
  [Demiguise](https://hogwartslegacy.wiki.fextralife.com/Demiguise+Statues) ·
  [Chamas de Flu](https://hogwartslegacy.wiki.fextralife.com/Floo+Flames) ·
  [páginas do Guia](https://www.pcgamer.com/hogwarts-legacy-field-guide-pages/) ·
  [Highwing](https://www.pcgamer.com/hogwarts-legacy-flying-mount-highwing)
- **Cyberpunk 2077:** [Zetatech Atlus](https://gamesatlas.com/cyberpunk-2077/vehicles/zetatech-atlus) ·
  [Breach Protocol](https://primagames.com/tips/how-to-complete-breach-protocol-in-cyberpunk-2077) ·
  [editor de braindance](https://www.pcgamer.com/how-to-use-cyberpunk-2077-braindance-editor) ·
  [Judy e o Lizzie's Bar](https://www.powerpyx.com/cyberpunk-2077-the-information-walkthrough/) ·
  [Afterlife](https://cyberpunk.fandom.com/wiki/Afterlife) ·
  [drinque do Jackie](https://screenrant.com/cyberpunk-2077-jackie-welles-drink-update-1-5/) ·
  [Delamain](https://www.powerpyx.com/cyberpunk-2077-walkthrough-all-missions/) ·
  [Nibbles](https://cyberpunk.fandom.com/wiki/Nibbles) ·
  [MaxTac](https://progameguides.com/cyberpunk-2077/cyberpunk-2-0-police-system-explained/)
- **LEGO:** [studs](https://legogames.fandom.com/wiki/Stud) ·
  [minikits, 10 por fase](https://www.gamesradar.com/lego-batman-2-mini-kit-guide) ·
  [Kyber e True Jedi](https://gamesradar.com/lego-star-wars-skywalker-saga-kyber-bricks) ·
  [Gonk](https://www.brickfanatics.com/youtuber-reveals-lego-gnk-power-droid) ·
  [Blocos Vermelhos](https://www.videogameschronicle.com/guide/lego-batman-4-legacy-of-the-dark-knight-red-brick-locations/) ·
  [Stan Lee em Perigo](https://www.gamepressure.com/legomarvelsuperheroes/stan-lee-in-peril/z05ae5)

**Não confirmado, e por isso fora:** drinque do David Martinez, NetWatch e Blackwall, células de Zygarde, gramofone do
Dutch, Pirraça, Pelúcios e as velas do Salão Principal. Podem existir; só não achei nas buscas.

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
  > **Resposta (2026-12-02):** Pokémon (6 bandeiras), LEGO, Witcher, RDR2 e, no Cyberpunk, invasão de netrunner,
  > braindance no quiosque, nave do Trauma Team passando (no lugar da "caçada no céu") e bar da noite. Pediu mais
  > criatividade em cada jogo, com elementos que existem nele: é o §2.2 revisto. **Falta** escolher as ideias de LEGO,
  > Witcher e RDR2 e dizer se a Sonserina entra.
- **D19 — Como mostrar os 6 Pokémon?**
  **(a)** seis bandeiras penduradas na viga, com desenho, nível e a bola; (b) seis Pokébolas na viga, que abrem de
  vez em quando; (c) os seis soltos pela varanda (precisa de seis vagas e de animação para cada um; não cabe hoje).
  > **Resposta (2026-12-02):** (a), as seis bandeiras.
- **D20 — De onde vêm os desenhos dos Pokémon?**
  **(a)** você põe numa pasta fora do repo os ícones que quiser; (b) geramos no AI Studio só os da sua equipe, um
  por um, também fora do repo; (c) sem desenho, só bola e nível.
  > **Resposta (2026-12-02, depois desta proposta):** **direto da PokeAPI**, só os da equipe, uma vez cada, guardados
  > fora do repo. A pergunta avisava que o site vê o IP e o número do Pokémon. Abaixo, o que se sabia antes:
  > - A [PokeAPI](https://github.com/PokeAPI/sprites) guarda os desenhos num repositório à parte, com ícones por jogo
  >   (Scarlet/Violet, Legends: Z-A e Legends: Arceus, entre outros). O README diz que dá para baixar tudo.
  > - Não li a licença nem os limites de uso da API. Os desenhos são de Pokémon, de terceiros: **sempre fora do repo**.
  > - Pedir só os 6 da equipe contaria a equipe a um servidor de fora. **Recomendo (d):** baixar uma vez a pasta inteira
  >   de ícones, com a autorização dele, e depois o HUD lê só do disco, sem rede. Sobra a (a) para trocar algum à mão.
  > - Alternativa (e): a API a cada troca de equipe, com cache. Precisa de rede e revela os números das espécies.
- **D21 — O HUD pode ler o save do Pokémon enquanto você joga?**
  **(a)** sim, só leitura, só o Pokémon aberto, com a tabela do formato fora do repo; (b) só quando o jogo fecha;
  (c) não, você escolhe a equipe num arquivo.
  > **Resposta (2026-12-02):** (a), sim, só leitura.
- **D22 — E os saves dos outros jogos?**
  **(a)** por enquanto não: usar o tempo da sessão e as conquistas da Steam que já estão no PC; (b) eu verifico um
  jogo por vez, com a sua autorização para cada um.
- **D23 — Como fazer o dia e a noite dos fundos?** (substitui a recomendação da D13)
  **(a)** três céus por fundo (dia, entardecer e noite), mesma silhueta, passando aos poucos de um para o outro;
  (b) dois (dia e noite), com o entardecer por código; (c) um só, recolorido por código (testado: ficou ruim).
- **D24 — Gerar as peças do cenário apagadas, com a luz à parte?**
  **(a)** sim, todas, inclusive a ruína de hoje refeita; (b) só nos temas novos, e a ruína fica sempre acesa.
  > **Resposta (2026-12-02):** (a), sim em todos. A condição do §4.4 está cumprida, mas gerar a arte continua sendo um
  > pedido à parte.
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
  > **Resposta (2026-12-02):** (a), ruína → bandeiras → temas.

**Respostas a decisões do [requirements.md](requirements.md)** (lá o texto não foi mudado):

- **D10 — Animação da troca de tema.** Resposta (2026-12-02): **a partir da Condessa, como magia dela.**
- **D11 — Como pedir a troca.** Resposta (2026-12-02): **um menu na bandeja e pedir à Condessa.**

Continuam abertas a D22, a D23 e as D25–D27, acima, e a D8, a D9, a D12 e as D14–D16 do requirements.md. A D17
(primeiros temas) já tem a lista escolhida e a D28 deu a ordem geral; a ordem entre os temas não foi dita.

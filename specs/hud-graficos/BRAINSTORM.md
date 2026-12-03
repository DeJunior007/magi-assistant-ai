# Brainstorm: Ayanami no papel, Spotify vivo, molduras e gráficos (2026-12-02)

**São ideias para o Pedro aprovar.** Nada aqui está implementado. Pedido dele: imagem da Ayanami "tematizada por jogo, por
gênero também, tem a padrão, e a gente ir mudando"; Spotify, gráficos e molduras sem animação; ícone da música "duro e
quadradão". Medidas em [LEVANTAMENTO.md](LEVANTAMENTO.md).

**Como ler**

- **Custo:** `C` código (P até um dia de agente, M alguns, G projeto); `D` desenhos novos; `IA` imagens do AI Studio
  (cada folha 2×2 conta 1).
- **CPU:** % de um núcleo, em QHD, **repintando só a região**. Base medida (`paint` da região): capa 0,43 ms, player 0,49,
  papel 0,68, uma unidade 0,84, LOAD HISTORY 1,67. A conta é ms × quadros por segundo. "0 parada" = não repinta nada em
  repouso. Números estimados, a confirmar na implementação.
- **Distrai:** baixo, médio ou alto, com ele jogando ou trabalhando ao lado.
- **Nota:** de 0 a 10, minha.

## A. Ayanami no papel: quem aparece

A ordem é a dos acessórios (`specs/condessa-acessorios` §3.2): correção local → jogo específico → LEGO → gênero →
padrão. Usa o mesmo `Seletor` e o mesmo `Debounce` (5 s para entrar, 2,5 s para sair); sem a arte de um nível, desce para o
próximo. Nada de rede nova.

| # | ideia | por que combina | custo | CPU | distrai | nota |
|---|---|---|---|---|---|---|
| A1 | **Padrão: retrato a tinta.** O traço antigo (o `rei.png`) em tinta roxa no papel, 1:1 (21) | o papel é um cartaz colado na tábua: tinta é o que se espera | C P, D 0, IA 0 | 0 | baixo | 8 |
| A2 | **Padrão: a locutora.** Busto de frente, fone e microfone, desenhada na grade da arte, em 10 a 14 cores | ela é a rádio: o papel vira o cartaz do programa | C P, D 1, IA 1 | 0 | baixo | 10 |
| A3 | **Por jogo: roupa e pose do jogo aberto**, em cartaz. Ver as poses abaixo | casa com os acessórios: a Condessa muda e o cartaz muda junto | C M, D 6, IA 2 | 0 parada | baixo | 10 |
| A4 | **Por gênero:** 11 cartazes, um por gênero da tabela dos acessórios | todo jogo da Steam ganha um cartaz | C P (sobre A3), D 11, IA 3 | 0 parada | baixo | 9 |
| A5 | **Só o adereço muda:** o mesmo busto, com chapéu, visor ou cachecol por cima | a arte é barata e o rosto fica sempre igual | C M, D 17 pequenos, IA 1 a 2 | 0 | baixo | 7 |
| A6 | **Folha de rosto por hora:** manhã com café, noite com abajur, madrugada bocejando | o quarto já muda com a hora | C P, D 3, IA 1 | 0 | baixo | 6 |
| A7 | **Estados da rádio:** lendo (boca e olho em 3 quadros), coletando (lápis na orelha), parada | o brainstorm da rádio já pedia (nº 7 de lá) | C M, D 3 a 6, IA 1 | 0,4% só lendo (8 q/s) | médio | 7 |
| A8 | **Cartaz da notícia:** quando a manchete é de um jogo da biblioteca, o cartaz é o dele | liga a notícia ao desenho | C M, D 0 (usa A3/A4) | 0 | baixo | 6 |

**Poses propostas.** Roupa e objeto reconhecíveis, sem logotipo e sem rosto de personagem do jogo:

- **Cyberpunk 2077:** de perfil, jaqueta, visor holográfico ciano, fios no pescoço. Papel = pôster de show rasgado, com
  retícula ciano e rosa.
- **The Witcher 3:** de frente, capa e medalhão na mão. Papel = aviso de contrato, bordas queimadas, alfinete e lacre.
- **Red Dead Redemption 2:** chapéu baixo, lenço no rosto. Papel = cartaz de procurada, sépia e manchado.
- **Hogwarts Legacy (Sonserina):** cachecol verde e prata, varinha acesa. Papel = pergaminho com lacre verde.
- **LEGO:** ela em bonequinho, pega pela mão de peça. Papel = folha de instruções, com setas e números.
- **Pokémon (emulador):** boné e bola na mão. Papel = cartão de treinador.
- **Gêneros:** luta (faixa, punho), fps (fone e mira), party (chapéu cone), jrpg (laço e espada), cartas (leque de cartas),
  fazenda (chapéu de palha, cenoura), sobrevivência (lanterna na testa), narrativa (livro e LED), esporte (faixa e
  apito), rpg (tiara e mapa), aventura (óculos na testa, corda).

## B. Ayanami no papel: a moldura e a troca

| # | ideia | por que combina | custo | CPU | distrai | nota |
|---|---|---|---|---|---|---|
| B1 | **Folha arrancada:** a ponta solta, a folha vira e cai girando; a nova desce, o prego bate e faz "tcham" (losangos) | é um quadro de avisos | C M, D 0 a 3 | 1% por 1,2 s | médio | 10 |
| B2 | **Camada sobre camada:** as folhas antigas ficam por baixo, só as beiradas aparecendo (até 3) | conta o que ele jogou no dia | C M, D 0 | 0 | baixo | 8 |
| B3 | **Tinta que nasce:** o desenho aparece em blocos a partir do olho, como a magia da troca de tema | usa a linguagem que ele já aprovou | C P | 0,7% por 1 s | baixo | 8 |
| B4 | **Carimbo "NO AR":** bate torto no canto quando entra manchete nova; seca e fica | o card tem LIVE e pouca vida | C P, D 1 | 0,7% por 0,4 s | médio | 8 |
| B5 | **Selo da rádio:** um selo de cera com o gato do logo, que segura a folha | amarra com o logo e o estandarte | C P, D 1, IA 0 a 1 | 0 | baixo | 7 |
| B6 | **Papel por tema:** rasgado, pergaminho, retícula ou sépia, escolhido pela regra do jogo | a mesma moldura, matéria diferente | C P, D 4, IA 1 | 0 | baixo | 8 |
| B7 | **A ponta do papel balança** com o vento do santuário, 2 quadros, de tempos em tempos | o vento já existe (`vivo_tecnica.Vento`) | C P, D 1 a 2 | 0,1% em média | baixo | 7 |
| B8 | **Ao fechar o jogo:** 2,5 s depois (o `Debounce`), a folha do jogo fica mais 20 s com o carimbo "FIM DE JOGO"; depois volta a padrão com a troca B1 | dá um fecho, e o cartaz não some seco | C P (sobre B1) | 1% por 1,2 s | baixo | 9 |
| B9 | **Álbum:** clique no papel passa as folhas já vistas; botão direito fixa uma | "a gente ir mudando" | C M | 0 parada | baixo | 8 |
| B10 | **Pedir à Condessa:** "troca o cartaz da rádio", "põe a padrão" | é o caminho que ele aprovou para o tema (D11 das peças) | C M (tool nova) | 0 | baixo | 7 |

## C. Spotify e a capa

| # | ideia | por que combina | custo | CPU | distrai | nota |
|---|---|---|---|---|---|---|
| C1 | **Capa em cristal:** 44×44 células na paleta do quarto, chanfro, rebites, um brilho que cruza e o equalizador embaixo (17) | a foto vira parte da parede | C M, D 0 | 0,35% tocando (8 q/s), 0 parada | baixo | 10 |
| C2 | **Disco girando:** vinil com a capa no selo; o braço sobe na pausa e na troca (16) | o aparelho pintado é um toca-música antigo | C M, D 0 | 0,35% tocando | médio | 8 |
| C3 | **Tela de tubo:** linhas de varredura; na troca fecha numa linha e abre (18) | a moldura pintada **é** uma TV | C M, D 0 | 0,35% tocando | médio | 8 |
| C4 | **Fita cassete:** a capa é o adesivo e os carretéis giram conforme o progresso | o progresso vira objeto | C M, D 1 a 2 | 0,2% (4 q/s) | baixo | 7 |
| C5 | **Barra de progresso por célula:** anda de 4 em 4 px, com uma ponta que brilha ao andar | dado útil, quase parado | C P | 0,04% (1 q/s) | baixo | 9 |
| C6 | **Troca de faixa:** a capa troca bloco a bloco, o título sai e entra em colunas, e faz "tcham" | a regra "nada seco" | C P | 0,5% por 1 s | baixo | 10 |
| C7 | **Pausa:** escurece 35%, o equalizador deita, a nota apaga e **tudo para** | pausa tem de parecer pausa | C P | 0 depois de 0,4 s | baixo | 9 |
| C8 | **Sem música:** a Condessa em silhueta de disco vazio, ou um "ABRA O SPOTIFY" clicável | hoje sai "– –" e um quadrado apagado | C P, D 0 a 1 | 0 | baixo | 7 |
| C9 | **Equalizador de verdade:** pico do som pelo PipeWire | as barras seguem a música | C G, risco no áudio | 1 a 2% tocando | médio | 4 |
| C10 | **Cor da capa vaza:** a cor dominante tinge o fio da moldura do player em 4 degraus | cada música muda o canto do quarto | C P | 0,5% por 1 s | baixo | 8 |
| C11 | **Título longo rola uma vez**, espera 20 s e para; nunca em laço | evita o "…" sem chamar o olho | C P | 0,4% por 5 s | médio | 6 |
| C12 | **Botões vivos:** ▶ vira ⏸, afunda 2 px no clique, e a placa pintada fica por baixo | hoje o ▶ é pintura | C P, D 2 | 0 parada | baixo | 9 |

## D. Ícone da música

| # | ideia | por que combina | custo | CPU | distrai | nota |
|---|---|---|---|---|---|---|
| D1 | **Nota em células de 2 px**, em azul-gelo, que pula 2 px no compasso; apagada na pausa (16 a 18) | sai da fonte fina e entra na grade da arte | C P | 0,1% tocando | baixo | 9 |
| D2 | **Notinha que escapa:** uma a cada 8 s sobe e some, como as pétalas | o quarto já tem pétalas e vagalumes | C P | 0,3% por 2 s | médio | 6 |
| D3 | **Cristal de som:** uma joia que acende com a música, parente da joia da magia | amarra com o final da magia aprovado | C P, D 1, IA 0 a 1 | 0,1% tocando | baixo | 7 |

## E. Molduras vivas

| # | ideia | por que combina | custo | CPU | distrai | nota |
|---|---|---|---|---|---|---|
| E1 | **Luz que corre uma vez** na borda, na cor da unidade, ao abrir o HUD (19) | neon e pedra, sem arte nova | C M | 2% por 1,6 s, depois 0 | baixo | 9 |
| E2 | **Aviso na pedra:** no alerta, dois pulsos âmbar e depois um tom fixo (19) | a moldura vira o sinal, sem pop-up | C M | 2% por 1 s, depois 0 | médio, de propósito | 10 |
| E3 | **Musgo que respira:** 2 quadros nas pontas penduradas, com o vento | as plantas do santuário já pedem isso | C M, D 1 folha, IA 1 | 0,2% em média | baixo | 7 |
| E4 | **Orvalho:** um pixel claro aparece no musgo a cada 10 a 30 s e some | vida mínima | C P | 0,02% | baixo | 7 |
| E5 | **Runas nos rebites:** acendem conforme o uso da unidade (25, 50, 75 e 100%) | o dado vira enfeite da própria pedra | C M, D 4 pequenos | 0 parada | baixo | 8 |
| E6 | **Lanterna reflete:** as molduras perto das lanternas tremem com a chama | une a cena e os gráficos | C M | 2 a 3% sempre | médio | 3 |
| E7 | **Pétala pousa** na moldura e escorrega depois de um tempo | a sakura já solta pétalas | C M | 0,2% | baixo | 6 |
| E8 | **Vagalume visita** a caixa que mudou (faixa nova, notícia nova) | guia o olho sem piscar | C M | 0,5% por 2 s | médio | 7 |

## F. Gráficos vivos

| # | ideia | por que combina | custo | CPU | distrai | nota |
|---|---|---|---|---|---|---|
| F1 | **A linha entra** da esquerda ao abrir a tela, em blocos, 1,5 s (20) | abre a tela com cuidado | C P | 2% por 1,5 s | baixo | 8 |
| F2 | **Ponto novo empurra** o gráfico um passo, em 3 quadros, a cada 30 s | a série chega a cada 30 s: não há por que animar mais | C P | 0,02% em média | baixo | 8 |
| F3 | **Bandeira do pico:** marca o máximo da hora com valor e losango (20) | diz o que olhar | C P | 0 parada | baixo | 9 |
| F4 | **Número que rola** dígito a dígito, em até 0,3 s, só se mudou 3 ou mais | placar mecânico, combina com a pedra | C M | 0,3% por troca | médio se for a cada segundo | 7 |
| F5 | **Alerta com histerese:** entra em 80 °C por 5 s, sai em 75 °C por 10 s | não pisca na fronteira | C P | 0 | baixo | 9 |
| F6 | **Marca do jogo:** uma faixa no eixo de tempo enquanto o jogo esteve aberto | explica o morro da GPU | C M | 0 | baixo | 8 |
| F7 | **FPS com mini-histórico** de 60 pontos embaixo do número | o HUD já guarda `fps_series` | C P | 0,2% com jogo | baixo | 8 |
| F8 | **Modo jogo quieto:** com jogo em tela cheia, tudo acima congela no último quadro | respeita o jogo e a GPU | C P | reduz | baixo | 10 |

São **49 ideias**: 8 + 10 + 12 + 3 + 8 + 8.

## Minhas 10 preferidas, em ordem

1. **A2** a locutora como cartaz padrão. Conserta a queixa principal com um desenho só.
2. **C1 + C6** capa em cristal com troca de faixa. Tira o quadrado duro com código e nenhum desenho.
3. **F8** modo jogo quieto. Precisa existir antes de ligar qualquer animação.
4. **E2 + F5** aviso na pedra com histerese. Hoje a tela diz "normal" a 999 °C.
5. **A3** cartaz por jogo, na ordem dos acessórios.
6. **B1 + B8** a folha arrancada e o "fim de jogo".
7. **C5 + C7 + C12** progresso, pausa e botões de verdade.
8. **A4** cartaz por gênero.
9. **F3** bandeira do pico.
10. **E1** a luz que corre uma vez ao abrir.

Deixaria de fora por enquanto: C9 (mexe no áudio), E6 (repinta sempre) e F4 em valores que mudam a cada segundo.

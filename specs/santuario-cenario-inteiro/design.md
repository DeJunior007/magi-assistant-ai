# Design: cenário inteiro por tema

> **Status (2026-12-06): aprovado** (as decisões do Pedro estão na §10 e mandam sobre o texto onde forem
> diferentes; a D1 e a D2 trocam a "flutuação" da §3 pela areia). I1–I8 implementados; I9–I11 depois.
> Relacionados: [santuario-pecas](../santuario-pecas/design.md) (§12: camadas, troca, tema pelo
> jogo), [santuario-luz](../santuario-luz/design.md), [condessa-rotinas](../condessa-rotinas/design.md) e
> [santuario](../santuario/design.md) (pontos e vagas). As prévias ficam fora do repo, na pasta de aprovação do
> Pedro (`cenario-inteiro/01` e `02`). Coordenadas em **px QHD** (2560×1440), como em `santuario_pontos.py`.

## 0. Resumo

Hoje um tema de cenário só **retexturiza o quarto de sempre**: as 27 peças têm caixa e âncoras fixas
(`santuario_pecas.py`), e a Condessa, os pets e a luz usam a geometria desse quarto (`geometria.SANTUARIO`). A
cobertura de Night City é **outro lugar**: outras janelas, um mezanino, outra escada, outro piso. Além disso, não tem
nenhuma das 19 peças do quarto. Por isso a T1 a recusa ("cenário incompleto") e o HUD mostra o quarto com o céu
chapado.

A proposta tem três partes:

1. **Cenário inteiro.** Um tema pode declarar `[cenario] inteiro = true`. Nesse caso a `estrutura-inteira` dele (mais
   um `por-cima` e os elementos próprios) toma o lugar da pilha toda: nada das peças, do braseiro, da `frente-cima` nem
   dos mapas do quarto.
2. **Geometria por tema.** O mesmo `tema.toml` traz uma tabela `[geometria]`: pisos, limites, troca de andar, pontos,
   rotinas, pets, itens, ocupados, frente, balão e vagas. A geometria pode herdar a do quarto e mudar só o que precisa
   (Lumiose) ou vir do zero (a cobertura).
3. **Troca sem pulo.** Quando a geometria muda, ela continua sendo uma magia só, com tudo junto. A Condessa flutua na
   própria magia até a casa nova e pousa com o pulinho do final a+b. Os pets somem nas estrelas da magia e voltam
   andando pela borda.

O resto do santuário (fundo, `[[fundo.animado]]`, gráficos, fila do jogo, "só com o jogo", cadeira, roupa) fica como
está.

## 1. O que é um "cenário inteiro"

### 1.1 Dois tipos de cenário

| | cenário de peças (hoje) | cenário inteiro (novo) |
|---|---|---|
| arte | as 27 peças, ou a `estrutura-inteira` mais as peças | `estrutura-inteira` (2560×1440, alfa 0/255), `por-cima.png` (opcional) e as folhas dos elementos |
| forma | a do quarto (contrato de caixas e âncoras) | a da própria arte |
| frente dela | o recorte `FRENTE_CIMA` da pilha | o `por-cima` do tema, por piso |
| braseiro, lanternas, sakura, vagalumes, quiosque vivo | do quarto | só os elementos que o tema declara |
| geometria | a do quarto (`SANTUARIO`), ou a do quarto com ajustes do tema | a do tema (`[geometria]`) |
| luz | a de hoje (CPU com `luz` e os três céus; GPU só no quarto padrão) | §4 |
| conferência | contrato das peças (§4 e §12.3 do `santuario-pecas`) | §5 |

### 1.2 Camadas e ordem de pintura

```
fundo     céu + planos (longe, perto) + [[fundo.animado]] longe/perto/vidro      (a câmera do céu)
cenário   estrutura-inteira                                                      (a câmera do quarto)
          elementos "atras" do tema (lareira, telas do canto, LED que pisca)
          pets "frente" → a Condessa (e as folhas dela, como a do netrunner) → pets "cima"
          por-cima do piso em que cada um está (guarda-corpo de vidro do mezanino)
          elementos "frente" do tema · [[fundo.animado]] plano "frente"
gráficos  molduras + fita de LED · textos · balão
```

O `por-cima` é pintado como a `Frente` de hoje: cada um pinta, depois de si, o pedaço dele que cai sobre o próprio
retângulo (`condessa_pontos.pintar_frente`). A diferença é que o `por-cima` é um arquivo próprio, recortado à caixa
dele, e não um retângulo da pilha (D10). Na cobertura, um retângulo do mezanino pegaria a cama e o vaso, e eles
cobririam a Condessa.

### 1.3 O `tema.toml`

```toml
nome = "night-city"
herda = "base"

[cenario]
inteiro = true                 # a estrutura toma o lugar da pilha toda
fundo = "night-city"           # (D7) só monta com o fundo deste tema; sem ele, o quarto de sempre
# luz = "#rrggbb"              # só com os três céus, como hoje; sem a chave vale a luz pintada

[cenario.por_cima]             # piso → arquivo (alfa ⊆ o da estrutura, mesmas cores)
cima = "por-cima-cima.png"

[[cenario.luz]]                # as lâmpadas do tema, no lugar das 6 lanternas do quarto (§4)
nome = "spot-1"
x = 1040
y = 625
raio = 140
cor = "#9fe8ff"

[[cenario.elemento]]           # uma peça própria, animada pelo HUD
nome = "lareira"
plano = "atras"
folha = "elementos/lareira.png" # quadros na horizontal, com .json (tags acender, acesa, apagar)
caixa = [1590, 837, 150, 148]
quando = "noite"               # sempre | noite | rotina:<nome>
luz = "fogo"                   # entra no mapa de luz como a 7ª luz (o braseiro de hoje)

[geometria]
herda = ""                     # "" = do zero; "santuario" = o quarto com os ajustes abaixo
pisos = { baixo = 985, cima = 556 }
limites = { baixo = [900, 1830], cima = [880, 1760] }
troca = "teletransporte"       # escada | teletransporte | borda (D3)
borda_pets_x = 690
balao = [800, 180, 1380, 800]
casa = "casa"

[geometria.pontos]             # px QHD: [x dos pés, piso]
casa = [1450, "baixo"]
canto = [1161, "baixo"]
lareira = [1760, "baixo"]
varanda = [1300, "cima"]

[geometria.rotinas]            # rotina → ponto; "" = fora do sorteio neste cenário (D5)
pc = "canto"
cha = "lareira"
noite = "lareira"
onigiri = "casa"
parapeito = ""
petala = ""

[geometria.itens]              # item do cenário → ponto (o fogo do braseiro de hoje)
lareira = "lareira"

[geometria.ocupados]           # onde nenhum pet para: [x0, x1, [pisos]]
canto = [877, 1423, ["baixo"]]
lareira = [1638, 1740, ["baixo"]]
vaso = [1555, 1620, ["cima"]]

[geometria.pets.gata]          # ponto dela → onde a gata fica
casa = [1560, "baixo"]
canto = [1360, "baixo"]
lareira = [1470, "baixo"]
varanda = [1470, "cima"]

[[vaga]]                       # (formato do patch Lumiose) só se o tema tiver enfeites de vaga
nome = "varal"
caixa = [894, 616, 594, 84]
```

Os números acima são os da prévia `cenario-inteiro/01` e são **aproximados**: a I10 mede de novo na arte final. As
larguras dos sprites (`LARGURAS_SANTUARIO`, a folga das vagas) são das folhas e não do cenário, então **não** vão para
o tema.

### 1.4 Como convive com o resto

- **Fundo.** Os planos da cidade foram recortados para as janelas da cobertura, então um cenário inteiro diz com qual
  fundo monta (`[cenario] fundo`, D7). Com o fundo errado, o cenário inteiro não entra e fica o quarto de sempre, com
  um aviso no log.
- **`[[fundo.animado]]`.** Os planos `longe`, `perto` e `vidro` seguem como hoje, entre o céu e a estrutura, e a
  estrutura tampa o que fica fora das janelas. O plano `frente` (dentro do apartamento) só vale com o cenário do mesmo
  tema, porque depende da forma dele.
- **Gráficos.** São livres: as molduras não dependem do cenário. A conferência só confere a borda dos pets contra as
  molduras de hoje e as do próprio tema (§5).
- **Jogo, fila, "só com o jogo" e "tudo junto".** Nada muda: o tema entra na vez do `cenario` da fila, numa magia só.
  A geometria vai junto, dentro da mesma magia (§3).

### 1.5 O que hoje está preso ao quarto, e o que faz num cenário inteiro

| preso ao quarto | num cenário inteiro |
|---|---|
| as 27 peças e o contrato (`PECAS`, âncoras) | não se aplicam |
| `frente-cima.png` / `FRENTE_CIMA` | `[cenario.por_cima]` |
| braseiro e fogo (C3, `itens`) | `[[cenario.elemento]]` com `[geometria.itens]`; sem elemento, sem fogo |
| lanternas, quiosque vivo, sakura, vento (santuário-vivo) | só os elementos do tema |
| pétalas e vagalumes (`SAKURA_COPA`, `ZONAS_VAGALUME`) | desligados (um tema pode declarar zonas depois) |
| poleiros do corvo (medidos no `ambiente.webp`) | `[[geometria.poleiro]]`; sem poleiro, o corvo não entra |
| vagas das bandeiras e enfeites | `[[vaga]]` do tema; **sem vaga, o enfeite não aparece** (nunca na vaga do quarto) |
| mapas da luz (`mapa-profundidade`, `mapa-atras`, `mapa-quarto`) | os do tema, ou nenhum (§4) |
| `TELEPORTE_TEMAS = {"night-city"}` (por nome) | `[geometria] troca` |
| a cadeira (ponto `teclado`) | o `teclado` do tema; sem ele, sem cadeira (a visita ao PC usa o `pc` do tema) |
| acessórios dela (âncoras no corpo) | não mudam: as âncoras são dos quadros dela, não do cenário |

## 2. Geometria por tema

### 2.1 Onde mora e como herda

- **No `tema.toml`, ao lado da arte** (D8): só números em px QHD, lidos sem Qt. Um tema novo não pede código, e os
  números de uma arte de terceiros ficam fora do repo público, com ela. No repo continua só a geometria do quarto
  (`SANTUARIO`), e os testes usam temas sintéticos.
- **`herda = "santuario"`**: parte do quarto e troca só as chaves dadas. Uma chave com tabela vazia apaga
  (`itens = {}` tira o fogo). É o caso da Lumiose.
- **`herda = ""`**: do zero. As chaves obrigatórias são `pisos`, `limites`, `pontos.casa` e `troca`. Rotina, pet ou
  item sem entrada fica fora (§2.4 e §2.5).
- **Quem lê:** `santuario_pecas.resolver` monta a `Geometria` na thread da troca e a põe na `Montagem`
  (`Montagem.geometria`; `None` = o quarto). `Geometria.validar()` roda ali. Se falhar, o tema de cenário inteiro
  **não entra** e fica o quarto, com o log. A arte nova nunca aparece com a geometria velha, nem o contrário.
- **Família.** O diretor e o ator testam `geo.nome == "santuario"` para ligar a vida e as pontes. A geometria do tema
  guarda `nome = "santuario"` e ganha um campo `tema`, para não desligar a vida dela por engano.

### 2.2 Campos: o quarto e a cobertura

| campo | quarto (hoje) | cobertura (proposta, prévia 01) |
|---|---|---|
| pisos (y dos pés) | baixo 975, cima 565 | baixo ≈ 985, cima (mezanino) ≈ 556 |
| limites | 860–1840 / 860–1830 | 900–1830 / 880–1760 |
| troca de andar | `TrocaEscada` (pé 1912, topo, degrau 50) | `teletransporte`; sem a roupa do jogo, `borda` (D3) |
| casa | 1450 | 1450 (mesmo x: na troca ela só desce 10 px) |
| PC | `terminal` 1690, `teclado` 1587 (cadeira) | `canto` 1161 (o canto do netrunner; sem cadeira) |
| chá e noite | `braseiro` 1308 | `lareira` 1760 (a lareira A, onde hoje está o quiosque) |
| parapeito | 1000 | fora: o corrimão da janela fica 46 px mais alto que o do quarto, e a pose não casa |
| varanda (em cima) | 1250 (a pétala) | 1300, sem rotina na estreia (D5) |
| frente | `frente-cima.png` (790–2005 × 250–585) | `por-cima-cima.png`: guarda-corpo de vidro e borda da laje (≈ 770–1790 × 440–602) |
| ocupados | braseiro, quiosque, escada | canto 877–1423, lareira 1638–1740, vaso (cima) |
| borda dos pets | x 690, dois andares | x 690, dois andares (atrás dos painéis da esquerda) |
| balão | 800,180,1380,800 | o mesmo (a conferir na prévia) |

### 2.3 Troca de andar

- **`escada`** é a de hoje (`TrocaEscada`), para temas com a escada no mesmo lugar.
- **`teletransporte`** usa a areia de glitch que já existe (`glitch_areia`), agora pela geometria e não pelo nome do
  tema. A regra do Pedro de 2026-12-05 continua: **só com a roupa do jogo**. Sem a roupa (a roupa chega depois da magia
  do tema, pela fila, ou falhou), ela troca de andar pela **borda** (D3).
- **`borda`** é a `TrocaBastidor` dos pets aplicada a ela: anda até a borda esquerda, passa escondida atrás dos
  painéis e entra andando no outro andar.
- A escada desenhada na cobertura fica só como arte e como `ocupado`. Subir por ela pede folha nova (escada em
  diagonal), e isso está fora deste SDD.

### 2.4 Rotinas sem lugar (fallback)

Regra (D5): **num tema, a rotina sem ponto, ou com `""`, sai do sorteio**. Ela não "acontece onde ela está", porque
num lugar errado (tomar chá no meio do chão, a pétala sem sakura) pareceria defeito. O tema pode apontar outra rotina
para um ponto que tenha os quadros certos. No palco antigo (`pixel`) vale o de hoje: sem ponto, onde ela estiver.

| rotina | quarto | cobertura | sem lugar num tema |
|---|---|---|---|
| `pc` | `teclado` (com a cadeira) ou `terminal` | `canto`, só com a folha do netrunner; antes dela, fora | fora |
| `cha` | braseiro | lareira | fora |
| `noite` (dormir, vigília com jogo) | braseiro | lareira | **dorme sentada na casa**, sem fogo (dormir não pode sair do sorteio) |
| `parapeito` | 1000 | fora | fora |
| `petala` | varanda | fora | fora |
| `onigiri` | casa | casa | casa (sempre existe) |
| `olhar`, `gesto` | onde ela está | onde ela está | onde ela está (não pedem lugar) |

Hoje `rotinas_vida.parapeito` e `pc` leem `c.pontos["..."]` direto. A I2 troca isso por `Acao.cabe`: rotina sem
ponto, num tema, não cabe.

### 2.5 Pets

- **Pontos:** `[geometria.pets.<pet>]` (ponto dela → onde o pet fica), como `gata_pontos` e `pets_pontos` hoje.
  `gata_fica` também pode vir do tema.
- **Pet sem tabela no tema não entra naquele cenário.** Na troca, ele some na magia e não volta até o cenário mudar de
  novo (§3). Na prática, em Night City só a gata entra: o lobo e o corvo são do Witcher e o Pikachu é do emulador,
  então nenhum deles está ativo com o Cyberpunk.
- **Borda:** `borda_pets_x`, nos pisos que o tema tiver. Pets nunca usam a escada, nem com teletransporte (como hoje).
- **Poleiros do corvo:** `[[geometria.poleiro]]` (nome, grupo, x, y), conferidos na arte do tema pela mesma medida
  do `corvo_poleiros_medir.py`.

### 2.6 Vagas, itens e a cadeira

- `[[vaga]]`: o formato do patch Lumiose (nome e caixa). A geometria do tema expõe as vagas, e as bandeiras e os
  enfeites leem dali. Num tema sem vaga, nada aparece.
- `itens`: o fogo do braseiro é o item `braseiro` (e `fogueira`). Num tema, o item aponta para um elemento do tema (a
  lareira) ou sai.
- **Cadeira:** `assento.criar` já devolve `None` sem o ponto `teclado`. Na cobertura não há cadeira, porque o PC é a
  cadeira reclinada do canto, que vem na folha. A troca da cadeira embaixo dela, por jogo, continua onde houver
  `teclado`.

### 2.7 Quem recebe a geometria nova

Hoje a `Geometria` entra uma vez só, na criação (`condessa_ator.criar(geo=…)`). Quem precisa trocá-la no meio da vida:

- `CondessaAtor.trocar_geometria(geo)`: a posição, o diretor (`pontos_rotina`, `casa`, `escada`, a vida), os
  `elementos` (`condessa_pontos.criar`: itens, frente), o assento, o balão;
- os pets (`gata`, `pikachu`, `pets_witcher`), os poleiros do corvo e as bandeiras.

A troca é feita só no "pouso" da magia (§3), na linha da interface, com tudo já montado e validado na thread.

## 3. A troca com geometria nova: tudo junto, sem pulo

Só vale quando a geometria muda (quarto ↔ cobertura). Trocar só o fundo ou os gráficos, ou um cenário de peças com a
mesma geometria, continua como hoje. A linha do tempo está na prévia `cenario-inteiro/02`.

| fase | ela (D1 = A) | pets (D2 = A) | tela |
|---|---|---|---|
| 0. o pedido (a etapa `cenario` da fila) | termina o passo em curso, como numa conversa | ficam onde estão | a montagem nova carrega noutra thread (≈ 0,25 s) e a geometria é validada |
| 1. de pé (até 4 s) | sai do repouso: levanta, e a cadeira some com a animação dela; no meio do teletransporte, chega primeiro | — | — |
| 2. a magia (≈ 3 s) | a magia sai do peito dela, como hoje; ela sobe 2 células (6 px QHD) e desliza, com ease, até a casa nova | quando o anel de blocos chega num pet, ele some nas estrelas da própria magia | os blocos trocam em anéis: fundo, cenário, por-cima e gráficos juntos |
| 3. tcham | pousa no piso novo com o pulinho do final a+b | — | o clarão e as estrelas de hoje |
| 4. depois | a vida segue na geometria nova: o diretor recomeça o ritmo, e a roupa e a cadeira chegam depois, pela fila | entram **andando** pela borda até a vaga deles | os elementos do tema ligam com o próprio tcham (a lareira, se for noite) |

- **Dormindo** (vigília com jogo, de noite): ela não acorda. Flutua dormindo até o ponto da `noite` do cenário novo e
  continua dormindo. Sem esse ponto, acorda ao pousar na casa.
- **O jogo fecha no meio:** é o que já acontece hoje. A troca termina com o tcham, e a volta vem numa segunda magia,
  com a geometria do quarto.
- **A geometria nova não valida:** o tema de cenário inteiro não entra. Ficam o quarto e a troca só do que valeu
  (fundo e gráficos).
- **Custo do desenho:** a flutuação é a folha dela, deslocada em células inteiras. Não precisa de quadros novos e não
  repinta mais do que a magia já repinta.

## 4. Luz

| | quarto padrão | cenário de peças com `luz` | cenário inteiro |
|---|---|---|---|
| **CPU** (`santuario_luz`) | a de hoje | véu da hora + 6 lanternas do contrato + peças acesas | véu da hora recortado pelo alfa da estrutura, as lâmpadas do `[[cenario.luz]]` e os elementos com `luz`. Sem `luz` no tema, vale a luz pintada (Night City: só o céu da noite, então a arte fica como foi aprovada) |
| **GPU** (`santuario_gpu_luz.pode()`) | liga | **não liga** (`pilha is None` e `not m.luz`) | **básica** (D6): liga com `m.inteiro`. Duas profundidades (cenário e céu, como a santuário-luz já prevê sem mapa), as lâmpadas do tema no lugar das 6 lanternas, a sombra dela e dos pets no piso da geometria do tema, os planos do fundo |
| **GPU com mapas** | `mapa-profundidade`, `mapa-atras`, `mapa-quarto` | — | depois: os mapas do tema, feitos pelas ferramentas de hoje a partir da estrutura e dos pisos da geometria (a T8 da santuário-luz) |

- Na troca, a GPU sai em 0,5 s e a magia corre na pintura de sempre. Depois a GPU volta com o tema novo, e as texturas
  do tema antigo são soltas primeiro. É o caminho de hoje para o fundo.
- O Pedro usa `luz = "gpu"`. Sem a GPU básica, entrar em Night City desligaria o shader dele durante o jogo inteiro.

## 5. A T1 e a conferência num cenário inteiro

`santuario_pecas_tema.py` com `[cenario] inteiro = true` deixa de conferir as 19 peças e confere isto:

| o quê | como | falha / aviso |
|---|---|---|
| estrutura | 2560×1440, alfa 0/255 (o vidro translúcido só onde o tema declarar) | falha |
| vãos | os vãos saem do **próprio** alfa, e não do `ambiente.webp` | — |
| fundo nos vãos | o fundo declarado cobre, em cada coluna, do topo de cada vão até a borda de baixo dele, mais a folga da câmera (34 px). Isso substitui a regra de "o plano inteiro até a borda de baixo da tela" | falha |
| por-cima | alfa ⊆ o da estrutura, com as mesmas cores (é um recorte), recortado à caixa | falha |
| pisos | em cada piso, a linha dos pés pousa sobre a estrutura opaca em todo o limite (≥ 98% das colunas) | falha |
| pontos | dentro do limite do piso, fora de um `ocupado` (salvo `sobreposicoes_ok`), e `validar()` limpo (vagas Q1 com as larguras das folhas) | falha |
| borda dos pets | o pet inteiro escondido atrás das molduras (α ≥ 230) em x `borda_pets_x`, em cada piso, com as molduras de hoje e as do tema | aviso |
| elementos | a folha bate com a caixa, as tags existem e o ponto ligado existe | falha |
| luzes, vagas, poleiros | dentro da tela, sobre a estrutura opaca (o poleiro com a beira debaixo das patas) | aviso |
| `[[fundo.animado]]` plano `frente` | só com o cenário do mesmo tema | aviso |

- **`conferencia.json`:** grava o hash da estrutura, do por-cima, de cada folha e da tabela `[geometria]`
  normalizada. O HUD confere só os hashes, que é barato, como hoje.
- **A T1 guarda** o `[cenario]`, a `[geometria]` e os `[[vaga]]` do `tema.toml` ao refazer o tema, como já guarda o
  `[fundo]` e os animados (o mesmo cuidado do patch Lumiose).
- **Prévias** (`scratch/santuario-pecas/<tema>/`): a Condessa em cada ponto, nas poses da rotina dele; os pets nos
  pontos deles; o por-cima com ela no andar de cima; as vagas e as luzes desenhadas. Tudo isso o Pedro vê antes de
  instalar.

## 6. Custo

**Memória** (QHD; uma imagem da tela inteira em ARGB32 ocupa ≈ 14,7 MB):

| item | quarto em peças (hoje) | cenário inteiro |
|---|---|---|
| a pilha montada (um pixmap) | ≈ 14,7 MB | ≈ 14,7 MB (a estrutura): igual |
| frente | `frente-cima` 1215×335 ≈ 1,6 MB | por-cima recortado, ≈ 1020×162 ≈ 0,7 MB |
| braseiro e peças vivas | pequeno | elementos do tema: a lareira (16 quadros de ≈ 150×150) ≈ 1,5 MB |
| geometria | KB | KB |
| durante a troca | as duas montagens juntas (transitório) | igual |
| quadros da Condessa | ≤ 48 MB | **nada novo** neste SDD (a folha do netrunner tem a conta dela no SDD dela) |
| GPU | 85 MB de VRAM | básica ≈ a mesma (a estrutura toma o lugar do ambiente); com os mapas do tema, + ≈ 18 MB. Bem abaixo de 400 MB |
| GPU, uso | até 1,52% | básica ≤ o de hoje (menos leituras sem mapa). Medir na I8: teto de 2% |

**Tempo:**

- **A abertura não muda** (~1,4 s). O HUD sempre abre na escolha normal (a regra "só com o jogo"). Um tema de jogo
  chega só pela fila, depois da abertura. A geometria do quarto continua a constante de hoje.
- **A carga do tema** acontece na thread da troca: a estrutura (PNG de 3,8 MB, ≈ 70 ms para decodificar), mais o
  por-cima, os elementos e o `tema.toml`. A geometria é lida e validada em < 5 ms. A meta é ≤ 0,4 s, e o pior quadro
  da troca fica ≤ 40 ms (hoje 30–38 ms). A I3 e a I5 medem.

## 7. Plano

As tarefas se chamam **I1…** (de "inteiro") para não confundir com a ferramenta T1. Cada uma tem commit próprio e a
suíte com `nice`, e nenhuma reinicia o HUD sem o Pedro. A ordem é: Night City primeiro, depois a Lumiose.

| # | entrega | testes | depende |
|---|---|---|---|
| **I1** | `geometria_tema.py` (sem Qt): lê a `[geometria]`, herda do `santuario` ou começa do zero, cria os campos `tema` e `troca` (`Teletransporte(alternativa="borda")`) e roda `validar()` com os erros novos | `SANTUARIO` igual ao de hoje (regressão); tema sintético do zero e herdado; cada erro de validação; o hash normalizado | D5, D8 |
| **I2** | rotinas sem lugar: `Acao.cabe` sem `KeyError`, rotina `""` sai do sorteio, `noite` sem lugar na casa | o diretor com uma geometria sem `cha`, `parapeito` e `pc`: nada quebra, nada sai do lugar | I1 |
| **I3** | montagem: `[cenario] inteiro` no `resolver` (pilha = estrutura, sem peças, braseiro nem acesas), `por_cima` por piso, `fundo` travado (D7), `Montagem.geometria`; `santuario.py` pinta o por-cima | o resolver com tema sintético; o padrão intacto; fundo errado = o quarto; a carga medida | I1 |
| **I4** | a T1 e a conferência do §5, o `conferencia.json` com os hashes novos e as prévias | uma conferência por regra (a falha certa); a T1 guarda as tabelas | I3 |
| **I5** | a troca com geometria nova (§3): `trocar_geometria` no ator, nos pets, no assento, nos poleiros e nas bandeiras; a flutuação e o pouso; os pets somem e entram andando | relógio injetado: cada fase, dormindo, o jogo fechando no meio, a validação falhando; o pior quadro medido; **GIF para o Pedro** | I3, D1, D2 |
| **I6** | troca de andar pela geometria: `teletransporte` no lugar de `TELEPORTE_TEMAS`; sem a roupa, a `borda` | com e sem a roupa; os pets sempre pela borda | I1, D3 |
| **I7** | elementos e luz do tema na CPU: `[[cenario.elemento]]` (a lareira: acender, acesa e apagar com a noite, e o tcham) e `[[cenario.luz]]` no mapa de luz | a lareira liga e desliga com a noite; a luz recortada pelo alfa; o tema sem `luz` não muda | I3 |
| **I8** | GPU básica no cenário inteiro (`pode()`, lâmpadas e sombra pela geometria do tema) | fora da tela: ≤ 2% e ≤ 400 MB em três rodadas; a troca solta as texturas | I3, I7, D6 |
| **I9** | (depois) os mapas do tema para a GPU, pelas ferramentas de hoje | os mapas do tema; a sombra nos dois pisos | I8 |
| **I10** | **Night City:** a arte final do térreo (D4), os números medidos, o `tema.toml` com `[cenario]` e `[geometria]`, a instalação fora do repo pela T1 e a prévia no HUD real. O Pedro aprova | a conferência limpa; a prévia com ela em cada ponto e a troca em GIF | I1–I8, D4 |
| **I11** | **Lumiose:** `[geometria] herda = "santuario"` com `itens = {}` (sem fogo na mesa do chá) e as vagas `varal` e `corrimao`. Continua cenário de peças | a conferência; a prévia com ela no chá à noite, sem fogo | I1, I2, I4, D9 |

O netrunner (o SDD dele) entra depois da I10. Ele liga a rotina `pc` ao ponto `canto` com a folha dele, e não precisa
de outra geometria.

## 8. Riscos

- **Números que não casam com as poses.** Os quadros dela são os de hoje, e a pose sentada, o chá e o sono pedem o
  chão na altura certa. Por isso a conferência põe ela em cada ponto **na pose da rotina**, e o Pedro vê isso antes.
- **Mais um contrato para manter.** Cada tema inteiro traz a própria geometria. O `validar()`, os hashes e as prévias
  existem para isso não virar regressão silenciosa.
- **Flutuar pode parecer "voar".** São só 2 células e um deslize com ease, dentro da magia. Se o Pedro achar demais,
  a opção C da D1 (sumir e remontar) usa o mesmo gancho.
- **A cobertura muda (D4).** Se a estreia for com o quiosque, a geometria é medida duas vezes.

## 9. Decisões para o Pedro

Estão em ordem de importância. No AskUserQuestion (até 4 perguntas por vez): a 1ª rodada leva D1–D4, a 2ª D5–D8 e a
3ª D9–D10.

**D1. Como ela muda de lugar quando o cenário muda de forma (ex.: do quarto para a cobertura)?**

- **A (recomendada) · flutua e pousa.** A magia sai dela, ela sobe um pouquinho, desliza até a casa nova e pousa com o
  pulinho do final da magia. Funciona de qualquer lugar e com qualquer forma, e não pede desenho novo.
- B · ela anda até a casa antes, e todo cenário põe a casa no mesmo lugar. Só o chão sobe ou desce alguns pixels,
  escondido no pulinho. Prende o desenho de todo cenário novo.
- C · ela some na magia e remonta na casa nova, como o teletransporte. É simples, mas ela "sai de cena" no momento em
  que é a dona da magia.

**D2. E os pets?**

- **A (recomendada) · somem nas estrelas da magia e voltam andando pela borda.** A magia não espera ninguém, e eles
  chegam andando, como você pediu.
- B · ficam onde estão e dão um pulinho para o chão novo. Fica mais contínuo, mas não serve quando o lugar deles não
  existe no cenário novo (aí caem na A).
- C · saem andando antes, e a magia espera. A gata leva até ~15 s para atravessar o quarto, e a troca fica lenta.

**D3. Na cobertura, como ela troca de andar?**

- **A (recomendada) · teletransporte com a roupa do jogo; sem ela, pela borda como os pets.** Mantém a sua regra de
  2026-12-05 ("teletransporte só com a roupa") e cobre os segundos antes de a roupa chegar.
- B · teletransporte sempre em Night City, com qualquer roupa. É mais simples, mas volta atrás na regra.
- C · subir a escada da cobertura. Pede uma folha nova de escada em diagonal: muito desenho.

**D4. Com que térreo o Night City estreia?**

- **A (recomendada) · já com o canto do netrunner e a lareira A, sem o quiosque e o balcão.** Chá e noite na lareira.
  O PC fica fora até a folha do netrunner ser aprovada. A geometria é medida uma vez só.
- B · com a arte de hoje (quiosque e balcão). O PC fica no quiosque, com a cadeira do jogo, e chá e noite ficam sem
  lugar: ela dorme sentada na casa até o netrunner. Depois a arte e a geometria mudam de novo.
- C · esperar o netrunner inteiro (arte, folha e lareira) e instalar tudo de uma vez.

**D5. Num cenário em que uma rotina não tem lugar (o parapeito na cobertura, a pétala sem sakura), o que ela faz?**

- **A (recomendada) · a rotina sai do sorteio ali**, e o tema pode apontar outra rotina com quadros que já existem.
  Dormir nunca sai: sem lugar, ela dorme sentada na casa. Nada fica com cara de defeito.
- B · faz a rotina onde estiver. Fica estranho: o chá no meio do chão, pegar uma pétala que não existe.
- C · vai para a casa e faz lá. É quase a B, com o mesmo problema.

**D6. A luz em GPU no Night City, na estreia?**

- **A (recomendada) · GPU básica já:** as lâmpadas do tema, a sombra no chão e o céu em planos, sem os mapas do quarto.
  O seu shader não desliga durante o jogo.
- B · na estreia, só a luz da CPU (o shader desliga com o Cyberpunk aberto) e a GPU depois.
- C · esperar os mapas completos do tema para instalar.

**D7. O cenário inteiro pode aparecer com outro fundo?**

- **A (recomendada) · não: ele leva o fundo dele.** A cidade foi recortada para aquelas janelas, e outro fundo
  mostraria buracos ou o horizonte errado. Os gráficos continuam livres.
- B · sim, com qualquer fundo que passe na conferência dos vãos.
- C · livre, sem conferência.

**D8. Onde ficam os números de cada lugar (pisos, pontos, pets)?**

- **A (recomendada) · no arquivo do tema, junto da arte, fora do repo.** Um tema novo não pede código, e o repo
  público não guarda medidas de arte de terceiros.
- B · no código do HUD, como o quarto de hoje. Cada tema novo vira um commit.

**D9. Lumiose: cenário de peças com a geometria do quarto ajustada, ou cenário inteiro?**

- **A (recomendada) · peças + ajustes.** A Lumiose já passou na T1 na forma do quarto. Só precisa tirar o fogo da
  mesa do chá e ganhar as vagas (bandeiras e líder). É pouco código, e as rotinas de hoje servem todas.
- B · virar cenário inteiro já (uma mansarda com forma própria). Pede arte nova e geometria nova.
- C · esperar.

**D10. (técnica) O que fica na frente dela no andar de cima vem de onde?**

- **A (recomendada) · um arquivo próprio (`por-cima`), recortado da arte.** Na cobertura, o retângulo de hoje pegaria
  a cama e o vaso por cima dela.
- B · o retângulo da pilha, como hoje.

## 10. Decisões do Pedro (2026-12-06)

Valem por cima do texto acima onde forem diferentes.

| D | decisão |
|---|---|
| D1 | A troca usa a **mesma magia "tudo junto"** (a coluna A da prévia da troca de jogo). Se o lugar dela não existe no cenário novo, ela vai **em areia até o lugar**, dentro da magia: a areia na cor da magia (lilás) e a de glitch só com o Cyberpunk ativo. Se o lugar existe, ela fica. |
| D2 | Os pets **dissolvem em areia e remontam** no lugar deles no cenário novo: a cor da magia, e glitch só com o Cyberpunk ativo. O efeito `glitch_areia` serve para qualquer desenho. |
| D3 | Troca de andar na cobertura: **teletransporte com a roupa do Cyberpunk; sem ela, pela borda**. |
| D4 | O térreo de Night City **espera o netrunner**: o tema só estreia com o canto do netrunner pronto (e a lareira holo A no chá e na noite). |
| D5 | A rotina sem lugar **sai do sorteio**. Dormir nunca sai: sem lugar, ela dorme sentada na casa. |
| D6 | **GPU básica já** na estreia: lâmpadas do tema, sombra no piso e céu em planos. Tetos de 2% de GPU e 400 MB de VRAM. |
| D7 | Um cenário inteiro **leva o fundo dele**. |
| D8 | Os números da geometria ficam no `tema.toml`, **fora do repo** (técnica: a recomendada, porque o repo é público). |
| D9 | **Lumiose vira cenário inteiro já**, com arte nova inteira, como Night City. |
| D10 | O que fica na frente dela vem de um **arquivo `por-cima` próprio** (técnica: a recomendada). |

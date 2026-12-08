# Núcleo de animação: poucos quadros, muita força (2026-12-08)

Guia de consulta para o Claude ao planejar **qualquer** animação do HUD: bonecos, pets, o líder Pokémon, o
tcham, a magia dos acessórios, o santuário. Fica **por cima** de [REGRAS-ANIMACAO.md](REGRAS-ANIMACAO.md) (os 12
princípios, os números de partida e a ficha), sem trocar nada dele. As regras do Pedro continuam ganhando de
qualquer fonte.

Pedido do Pedro (2026-12-08): um "núcleo ou harness" para desenvolver animações com os truques da animação
limitada (Dragon Ball Z, sakuga) e dos jogos 2D (Dead Cells, Street Fighter III, Katana ZERO), "em bullets fácil
de pesquisar".

## Como usar este arquivo `#uso`

- Cada seção tem uma etiqueta. Para achar: `grep -n '#smear' specs/condessa-pets/NUCLEO-ANIMACAO.md`.
- Etiquetas: `#ideia` `#batida` `#modulacao` `#chaves` `#papeis` `#antecipacao` `#smear` `#impacto` `#hitstop`
  `#tremor` `#clarao` `#impact-frame` `#overshoot` `#cenario-corre` `#codigo` `#som` `#hud` `#receitas`
  `#evitar` `#conferencia` `#harness` `#fontes`.
- Receitas prontas: `grep -n '#receita-' specs/condessa-pets/NUCLEO-ANIMACAO.md`.
- O código: [hud/wired/anim_nucleo.py](../../hud/wired/anim_nucleo.py) (tempo, impacto, espaçamento e
  conferência, sem Qt) e [hud/tools/anim_check.py](../../hud/tools/anim_check.py) (confere folhas e tiros
  planejados). Testes: `tests/hud/test_anim_nucleo.py`.
- Ordem: planejar o tiro com papéis e ms → `anim_check --duracoes ... --papeis ...` → pedir a arte (AI Studio,
  com ref) → montar a folha → `anim_check folha.json` → GIF no quarto → ok do Pedro.

## 1. A ideia `#ideia`

- **O olho preenche o que falta.** Duas poses fortes, com o tempo certo entre elas, convencem mais que dez quadros
  moles. O DBZ fazia lutas "fluidas" a 8–12 desenhos por segundo por causa disso.
- **Força vem do contraste de tempo**, não da quantidade de quadros: segurar (preparo, impacto, pose final) e
  disparar (smear, passagem). Tudo com a mesma duração = robótico.
- **Truques de percepção fazem o trabalho dos quadros que faltam:** smear (o borrão desenhado), congelar no
  impacto (hitstop), clarão de 1 quadro, tremor, overshoot, cenário correndo atrás do boneco parado, som no
  quadro exato.
- **Em pixel art isso pesa ainda mais:** em resolução baixa, quadros demais viram mancha; poucas poses limpas
  leem melhor. "Liso não é bom: o que importa é a energia" (Slynyrd).
- No HUD isso também **economiza**: menos quadros = menos arte no AI Studio, menos memória (teto de 48 MB por
  quadros, ver a memória do teto) e menos repintura.

## 2. A batida do projeto `#batida`

- **Todas as folhas do HUD andam em múltiplos de 40 ms** (25 q/s). Conferido em 2026-12-08 na
  `condessa-sheet.json` e na fogueira: 40, 80, 120, 160… (só `virar`, `desvirar`, `comecar` e `parar` têm um
  quadro de 60 ms).
- Na nossa batida:
  - **em uns** = 40 ms (25 desenhos/s): smear, clarão, passagem rápida, tremor;
  - **em dois** = 80 ms (12,5/s): o padrão da ação;
  - **em três** = 120 ms (8,3/s): andar calmo, conversa, gestos; o "padrão anime";
  - **em quatro** = 160 ms ou mais: segurar, peso, coisa lenta.
- Equivalência com o cinema (24 q/s): em dois ≈ 83 ms, em três = 125 ms. A 60 q/s de jogo: 1 batida ≈ 2,4
  quadros.
- `anim_nucleo.BATIDA_MS`, `UNS`, `DOIS`, `TRES`, `QUATRO`; `na_batida(ms)` arredonda para a batida.

## 3. Modulação: trocar o ritmo dentro da cena `#modulacao`

- O anime não fica "em três" o tempo todo: **troca de uns para dois para três, às vezes 2–3 vezes no mesmo
  segundo** (animetudes). A troca é o que dá vida; um corte inteiro no mesmo ritmo "fica chato".
- Três jeitos de modular:
  - **ação a ação** (o mesmo boneco): o preparo em três, o golpe em uns, a volta em dois;
  - **sujeito a sujeito** (dois na tela): o que importa em uns, o resto em dois ou três. Ex.: o raio do Pikachu
    em uns enquanto a Condessa reage em dois; o Pokémon saindo da bola em uns, a sala parada;
  - **cena a cena**: o momento especial (tcham, chegada do líder) em uns entre cenas em dois.
- **Omissão (estilo Kanada/Imaishi):** tirar os meios de propósito para cada pose bater mais forte. Só em ação
  rápida e exagerada; nunca na respiração, no piscar ou no cabelo, que são suaves pela regra do Pedro.
- Coisa lenta e pesada (afundar, pedra, sono) em três ou quatro; coisa viva e importante em uns.

## 4. Poses-chave primeiro `#chaves`

- **A ação tem de se entender só com as chaves**, sem os meios. Se não lê com as chaves, meio nenhum salva
  (Slynyrd).
- As chaves são as poses **mais dramáticas** (o extremo do preparo, o contato, o fim do embalo), não as
  "bonitas do meio".
- **Cortar quadro aumenta a duração dos que ficam**, para a energia continuar igual: 8 quadros × 80 ms ≈ 4 × 160
  ms. Ordem de corte num ciclo de corrida: tira o recuo (parecido com o contato), depois o alto; fica contato
  e passagem. **6 quadros costumam ser o ponto bom** para correr/andar rápido.
- Meio demais deixa tudo mole. Um pixel solto num ciclo aparece muito: respeitar os blocos de cor.
- Já está na ordem de trabalho da REGRAS §5: mestre → extremos → meios → durações.

## 5. Papéis dos quadros `#papeis`

Todo quadro de uma ação tem um papel. Planejar o tiro **escrevendo o papel e os ms** antes de pedir arte.
Faixas de partida (`anim_nucleo.FAIXA_MS`, conferidas pelo `anim_check`):

| papel | o que é | ms | observação |
|---|---|---|---|
| `preparo` | antecipação: encolhe ao contrário | 80–240 | segura **mais** que o smear |
| `smear` | o borrão desenhado do caminho | 40–80 | 1 quadro; 2 só em ação violenta |
| `impacto` | o contato/auge, já na posição final | 40–320 | segura mais que o smear; até o teto do congelar |
| `segue` | follow-through: o embalo continua | 80–160 | segurar mais = parece mais pesado |
| `volta` | recuperação para o descanso | 80–160 | longa demais = "grudento" |
| `overshoot` | 1 px além do descanso, 1 quadro | 40–80 | o "snap" |
| `segura` | pose forte parada (susto, tcham, fim) | 160–2000 | |
| `meio` | in-between comum | 40–120 | |
| `chave` | pose-chave sem papel especial | 40–800 | |

- A pose ganha peso quando segura; a passagem ganha velocidade quando é curta. **O contraste entre a pausa e a
  explosão engana o olho.**
- Golpe de 5 quadros (o texto que o Pedro colou), já na batida: preparo 160 · smear 40 · impacto 80 · segue 80 ·
  volta 120. Total 480 ms.

## 6. Antecipação e recuperação `#antecipacao`

- **Antes de ação grande, 1–2 quadros ao contrário** (agacha antes de pular, puxa o braço antes de bater,
  encolhe antes de surgir). Segurar o preparo um pouco mais que o resto.
- **Preparo pesado é mais lento; o smear continua curto.** Arma ou bicho pesado = preparo e volta maiores,
  "os smears sempre poucos e rápidos" (Slynyrd).
- **Em jogo, preparo longo parece atraso e volta longa parece grudenta.** No HUD vale para a **resposta a um
  comando do Pedro** (voz, clique): a reação começa em ≤ 160 ms; o preparo longo fica para o que ela faz
  sozinha (rotinas, tcham, chegada).
- Combo (ações em sequência rápida): **sem quadros de descanso no meio**; cada golpe começa do fim do outro.
- Smear de preparo só funciona **na direção do movimento**; ao contrário, atrapalha.

## 7. Smear `#smear`

- **O que é:** um quadro de passagem desenhado deformado (esticado, multiplicado, borrado à mão) que o olho
  junta com o próximo e lê como velocidade. Parado, parece estranho; tocando, parece fluido.
- **Tipos** (Wikipedia, Prolific):
  - **alongado**: a forma esticada ao longo do caminho (virada rápida, bote, cabeça que vira);
  - **múltiplos**: a parte repetida 2–3 vezes ao longo do caminho (patas, mãos, rabo agitado). Lê melhor que o
    alongado em pixel art pequena;
  - **rastro/arco**: um arco sólido ou pontilhado seguindo a ponta (espada, pata, cauda, varinha);
  - **blob**: uma forma de cor abstrata que leva o olho pelo arco (magia, giro).
- **Quantos:** **1 quadro resolve.** 2 só quando a ação é violenta ou carregada. Mais que 2 seguidos = erro (A7).
- **Duração:** 40 ms (em uns); 80 ms no máximo (A6). Smear que segura vira desenho deformado parado.
- **Onde:** **entre duas chaves, nunca no quadro de impacto** e nunca no fim da ação (A8). Pode abrir o tiro
  quando a chave de antes é a pose de descanso de onde ele sai (o jab do Slynyrd). O impacto vem
  depois, **sem** o smear; dele sobra no máximo uma linha fina ou faísca que some.
- **Caminho:** segue o arco natural da pose inicial ao fim do embalo. A silhueta de fora ainda tem de parecer
  o boneco.
- **Cores:** 2 (base + realce), no máximo 3. Degradê de cor no smear dá suavidade sem quadro a mais.
- **Pixel art:** **nunca blur de software** nem reamostrar. Transparência = **pontilhado** (Bayer 4×4, como o
  `folhas.misturar` já faz), cada pixel inteiro de uma cor da paleta.
- **Quem faz o quê no projeto:**
  - smear **do corpo** (braço esticado, pata multiplicada, cabelo arrastado) é **quadro da folha**: vem do AI
    Studio com a ref, como toda arte (memória "arte sempre pelo AI Studio");
  - rastro **solto** (arco de corte, linhas de velocidade, poeira, faísca) pode ser **efeito por código**, como
    o clarão do líder e o rastro da Sandevistan já são. Se houver dúvida se conta como "arte nova", perguntar.
- Não usar smear em atuação sutil (rosto de perto, fala, piscar, respiração).

## 8. Impacto `#impacto`

O momento do contato junta quatro coisas **no mesmo quadro**: congelar, clarão, tremor e som. Quanto mais forte o
golpe, mais de cada uma, **com hierarquia**: se tudo congela igual, nada parece forte.

### 8.1 Congelar (hitstop) `#hitstop`

- **Os dois congelam, pelo mesmo tempo**: quem bate e quem apanha (Sakurai).
- **Duração pelo peso** (`anim_nucleo.hitstop_ms`), na nossa batida:

  | peso | 60 q/s (fonte) | aqui |
  |---|---|---|
  | leve | 2–4 quadros | 80 ms |
  | médio | ~6 | 120 ms |
  | pesado | 6–10 | 160 ms |
  | clímax | 12–18 | 280 ms |
  | **teto** | | **320 ms**, nenhum multiplicador passa |

- **Multiplicador por golpe:** elétrico **maior** (o choque do Pikachu!), projétil **menor**, a ponta da espada
  maior que a base.
- Congelar é **segurar o quadro de impacto**, não pausar o HUD inteiro: o resto da sala (fogo, nuvens, chuva)
  continua.
- Na folha, o hitstop pode estar **desenhado** (o quadro de impacto mais longo) ou ser **por código** (o ator
  segura o quadro por `hitstop_ms` e treme). Por código dá para variar o peso sem refazer a folha.

### 8.2 Tremor `#tremor`

- **Quem apanha treme forte; quem bate, bem menos** (`tremor_de_quem_bate` = ⅓).
- **No chão, treme na horizontal; no ar, na vertical** (no chão, na vertical o pé entraria no piso).
- **Começa grande e cai até zero ao longo do congelamento**, em degraus: amp × (n−k)/n (`anim_nucleo.tremor`).
- Troca de lado a cada batida (40 ms); sempre **pixel inteiro**. Amplitude de partida: leve 1 px · médio 2 ·
  pesado 3 · clímax 4 (`TREMOR_PX`, no tamanho do sprite antes de ampliar).
- **Tremor de tela** (das fontes de jogo): golpe leve 4–8 quadros a 60 q/s (~80–120 ms), curto e rápido;
  explosão 10–16 quadros (~160–280 ms), uma onda lenta e uma cauda rápida. Não empilhar tremores.
- **No HUD: o painel nunca treme.** É um HUD fixo na mesa do Pedro: treme o boneco, o objeto ou, no máximo, a
  camada do palco, e só no clímax. Enjoou = tirar a horizontal primeiro.

### 8.3 Clarão `#clarao`

- **1 quadro** (40 ms), 2 no máximo (`clarao_ativo` trava em 2). Mais que isso parece "atordoado", não impacto.
- A **silhueta inteira em branco puro** (ou a cor de luz do efeito) por cima do sprite, no quadro do contato.
  Já existe no projeto: o clarão do tcham (`acessorio_magia`, 3 quadros: é tcham, não golpe), o do líder
  (`santuario_lider.CLARAO`), o da Sandevistan (3 fases de 40 ms).
- Tinta diferente por material, se houver (metal, escudo, pelo).
- **Tela inteira só no clímax.** Inverter cor da tela é o mais forte de todos: usar uma vez por cena.
- Com shader de luz: o clarão tem luz própria (`paint_brilho`), dentro dos tetos de GPU da memória da luz.

### 8.4 Impact frame (o do anime) `#impact-frame`

- Quadro **monocromático ou de alto contraste** (preto e branco, cor invertida, linhas de ação fortes)
  escondido no meio da sequência; **pisca por uma fração de segundo** (1–2 quadros). Alguns animadores o
  seguram de propósito, como estilo.
- No HUD: 1 quadro da silhueta em preto e branco + linhas de ação no palco, **só no clímax** (o golpe final do
  Pikachu, o tcham de um item raro). Nunca em reação comum.
- Conta como **efeito por código** se for a silhueta recolorida (como o recolor da roupa); se tiver desenho
  novo (pose diferente, linhas desenhadas), é arte e vem do AI Studio.

## 9. Overshoot e amassar no fim `#overshoot`

- **Ao parar, passa do ponto e volta**: depois da volta, a pose de descanso **1 px para o lado contrário por 1
  quadro**, depois a pose certa. É o "snap" que tira o ar robótico (Slynyrd, em todo soco).
- Quanto mais rápido vinha, maior: 1 px é o padrão; 2 px só no que vinha muito rápido (`overshoot_px`).
- **Pouso e parada: amassar 1 quadro** (1–3% da altura, volume igual: REGRAS §2.2) e voltar.
- **Exagerar o alcance:** no auge do golpe, braço/arma/pata **um pouco mais comprido** que o normal. Fica solto
  e dá alcance.

## 10. O cenário corre, o boneco segura `#cenario-corre`

- Em vez de animar o boneco voando quadro a quadro, **o boneco quase parado** (2–3 quadros em loop) e **o fundo
  ou as linhas de velocidade passando em uns** atrás dele.
- No HUD: corvo voando entre poleiros, Pikachu correndo, Sandevistan, chegada de pet. As linhas de velocidade e
  a poeira são efeito por código (camada do palco), em pixel inteiro.
- Não mexer na câmera do santuário para isso sem SDD: o cenário inteiro tem regra própria
  (`santuario_camera`).

## 11. Animação por código `#codigo`

- **Movimento por código anda na batida das folhas**: `f(em_degraus(t, DOIS))`. Um quique liso a 60 q/s por
  baixo de um boneco que anda em dois parece colado errado.
  - Exceção: o que precisa ser suave pela regra do Pedro (respiração, cabelo, nuvens, luz) pode ser contínuo.
- **Espaçamento:** `entrar` (começa devagar), `sair` (termina devagar), `entrar_sair`; `posicao_px` arredonda
  **sempre para pixel inteiro** (REGRAS: nada de meio pixel).
- Quique (bola do líder, pouso): sobe com `sair`, desce com `entrar`, amassa 1 quadro no chão, cada quique
  mais baixo e mais curto.
- Tempo **em ms do relógio**, não em contagem de ticks (o HUD pode perder tick com jogo aberto).

## 12. Som no quadro certo `#som`

- **O começo do som cai no mesmo quadro do contato** (o início do congelamento). O som "faz" metade da fluidez.
- Golpe leve: som de 80–150 ms, ataque < 10 ms. Pesado: 30–60 ms de grave ou "pré" **antes** do contato.
- O corpo do som decai durante o congelamento.
- Conferir quadro a quadro: **primeiro contato, início do congelamento, pico do clarão, começo do som**. Se
  algum ficar a mais de 1 quadro dos outros: consertar a animação primeiro, depois o som, depois as partículas.
- No projeto: `sons_bichos`, a voz por sílaba da Condessa e os sons do tcham entram por aqui. Som novo vai para
  `pixel-art/aprovacao/<assunto>/` antes de instalar.

## 13. Adaptado ao HUD `#hud`

- **O HUD não é jogo de luta.** A maior parte do tempo é vida calma (respirar, piscar, cabelo, rotinas). Os
  truques de impacto são para **momentos**: tcham, chegada do líder, ataque/choque de Pokémon, susto (`alert`),
  pulinho, magia, glitch, conquista, fim de partida.
- **Calmo continua calmo:** nada de smear, congelar ou tremor em respirar, piscar, falar ou cabelo. Lá vale a
  REGRAS §4 (mechas em onda, piscar com meio-termo, peito antes do ombro).
- **Hierarquia de força no HUD** (do mais fraco ao mais forte): reação comum → pulinho/alert → tcham de item →
  chegada do líder → ataque Pokémon → clímax (vitória, item raro). Cada degrau pode usar o que o de baixo usa e
  mais um truque.
- **Tetos:** com jogo aberto, efeito é enfeite e respeita CPU/GPU/memória (quadros ≤ 48 MB, Condessa ≤ 4 GB de
  RAM, luz ≤ 2% de GPU). Congelar e tremer por código não custa nada; smear e impact frame na folha custam
  quadros, então contar.
- **Nada seco** (regra do Pedro): toda mudança visual é animada e termina em tcham; os truques deste arquivo
  servem para deixar o tcham **mais curto e mais forte**, não para pular a animação.
- **Itens do jogo só com o jogo ativo:** smear e impacto temáticos (raio do Pikachu, corte do Witcher) só
  quando aquele jogo está aberto.

## 14. Receitas `#receitas`

Pontos de partida na batida de 40 ms. Conferir com `anim_check --duracoes ... --papeis ...` antes de pedir arte.

### `#receita-golpe` corte ou patada (5 quadros)

- `preparo 160 · smear 40 · impacto 80 · segue 80 · volta 120` (+ `overshoot 40` opcional).
- Smear: arco de 2 cores no caminho da ponta; no impacto, sobra só uma linha fina.
- Acertou algo: congelar `hitstop_ms("leve")`, clarão 1 batida no alvo, tremor 1 px no alvo.

### `#receita-soco` soco/bote rápido (Slynyrd)

- `smear 40 · impacto 160 · segue 80 · volta 80 · overshoot 40`: começa **já no smear**, saindo do descanso (o
  preparo fica implícito no próprio smear), cabeça desce 1 px, tronco inclina 2–3 px.
- O impacto segura um pouco mais que o resto. Overshoot = a pose de descanso 1 px para trás.
- Golpe forte (cruzado): 2 quadros de preparo antes (carrega e puxa), mais tremor e efeito maior.

### `#receita-choque` ataque elétrico do Pikachu (clímax)

- `preparo 240` (bochechas faiscando, tremor crescente 0→1 px) · `smear 40` (raio em blob/arco) · **impact
  frame 40** (silhueta P&B + linhas) · `impacto` segurando `hitstop_ms("pesado", mult=1.5)` = 240 ms com
  tremor decaindo · `volta 120` · `overshoot 40`.
- Raio e faíscas em uns; a sala parada (modulação sujeito a sujeito). Som no quadro do impact frame.

### `#receita-pulo` pulinho

- `preparo 80–120` (agacha, amassa 1–3%) · saída `40` (estica) · alto `120–180` (segura, rabo/cabelo
  atrasados) · queda `40–80` · pouso `80` (amassa) · `overshoot 40`.
- Já existe: `pulinho` da Condessa (80, 80, 200, 40×13, 80, 80, 200). Poeira no pouso.

### `#receita-aparecer` surgir com tcham

- Preparo (brilho subindo ou encolher) em três → o surgir em uns → **clarão 1 batida** → pose `segura` 240+ →
  estrelinhas. Pets chegam andando ou voando (regra do Pedro), com o tcham no fim.
- Sair: o contrário, mais curto, **sem** tcham.

### `#receita-bola` Pokémon saindo da bola

- Bola cai (`entrar`) → quica 2× (amassa 1 quadro em cada, cada um mais baixo) → balança → abre → **clarão em
  uns** → Pokémon surge (pulinho + overshoot) → tcham. Já existe em `santuario_lider`: conferir os tempos com
  este arquivo ao mexer.

### `#receita-susto` alert/susto

- Sem preparo (o susto não avisa): **pose de susto direto**, 1 quadro esticado (smear alongado para cima) →
  `segura 320+` → volta lenta em dois/três. Cabelo e rabo chegam depois (atraso).

### `#receita-magia` feitiço/acessório

- Carregar = preparo longo (240–480) com brilho e tremor **crescendo** → soltar = smear/blob 40 + clarão 40 →
  efeito no alvo com congelar médio → pose `segura` → tcham.

## 15. Evitar `#evitar`

- Blur, desfoque, filtro, reamostrar, meio pixel. Transparência só por pontilhado.
- Tiro com todas as durações iguais (A3). Ciclo pode (andar, bocas).
- Smear longo (> 80 ms), smear em mais de 2 quadros seguidos, smear no quadro de impacto.
- Meio demais: animação mole. Pose fraca escondida atrás de quadros lisos.
- O mesmo congelamento em toda ação: a hierarquia some.
- Partícula em todo quadro; tremor empilhado; tremor no painel do HUD.
- Clarão de mais de 2 quadros; impact frame em reação comum.
- Preparo longo em resposta a comando; volta grudenta.
- Smear, tremor ou congelar em respirar, piscar, falar ou cabelo.
- Truque de impacto para disfarçar troca seca: a regra do tcham continua.
- Pintar por script o que é arte (corpo, pose, smear do corpo): vem do AI Studio com ref.

## 16. Conferência `#conferencia`

### 16.1 Automática (`anim_check`)

| regra | nível | o quê |
|---|---|---|
| A1 | erro | duração ≤ 0 ou sequência vazia |
| A2 | aviso | duração fora da batida de 40 ms |
| A3 | erro | tiro (não ciclo) de 3+ quadros com todas as durações iguais |
| A4 | aviso | ação rápida (mediana ≤ 120 ms) sem quadro que segure ≥ 2× a mediana |
| A5 | erro | número de papéis ≠ número de quadros |
| A6 | erro | smear > 80 ms |
| A7 | erro | mais de 2 smears seguidos |
| A8 | erro / aviso | smear no último quadro (erro) ou no primeiro (aviso: a chave antes é o descanso) |
| A9 | aviso | o impacto depois do smear segura menos que ele |
| A10 | aviso | o preparo antes do smear segura menos ou igual a ele |
| A11 | aviso | papel fora da faixa de ms (`FAIXA_MS`) |
| A12 | erro | papel desconhecido |

- Papéis numa folha: `meta.magi.animacao.papeis.<tag> = [...]`; ciclos: `meta.magi.animacao.ciclos`.
- Estado em 2026-12-08: as folhas da Condessa e da fogueira passam **sem erro**; os avisos são o quadro de 60 ms
  de `virar`/`desvirar`/`comecar`/`parar` e o A4 nesses três primeiros. Não mexer nelas só por isso.

### 16.2 Na prévia (soma à ficha da REGRAS §6)

- [ ] tiro planejado com papel e ms de cada quadro, e `anim_check` sem erro
- [ ] a ação lê só com as chaves
- [ ] ritmo modulado: o que importa em uns, o resto em dois ou três
- [ ] smear: 1 quadro (2 só violento), entre duas chaves, no arco, 2–3 cores, sem blur
- [ ] impacto: congelar + clarão + tremor + som no **mesmo** quadro, no peso certo da hierarquia
- [ ] overshoot de 1 px na parada; amassa no pouso
- [ ] calmo continua calmo (respirar, piscar, cabelo sem truque de impacto)
- [ ] dentro dos tetos com jogo aberto

## 17. O harness `#harness`

- `hud/wired/anim_nucleo.py`, sem Qt:
  - batida: `BATIDA_MS`, `UNS/DOIS/TRES/QUATRO`, `na_batida`, `em_degraus`;
  - papéis: `Papel`, `FAIXA_MS`, `SMEAR_MAX_MS`;
  - impacto: `Peso`, `hitstop_ms(peso, mult)`, `HITSTOP_TETO_MS`, `tremor(t, dur, amp, no_ar=)`,
    `tremor_de_quem_bate`, `TREMOR_PX`, `clarao_ativo`, `overshoot_px`;
  - espaçamento: `entrar`, `sair`, `entrar_sair`, `posicao_px`;
  - conferência: `conferir(duracoes, ciclo=, papeis=)` → `[Aviso]`, `erros(...)`.
- `hud/tools/anim_check.py`:
  - `.venv/bin/python hud/tools/anim_check.py FOLHA.json [--tag NOME]`
  - `.venv/bin/python hud/tools/anim_check.py --duracoes 160,40,80,80,120 --papeis preparo,smear,impacto,segue,volta`
  - sai com 1 se houver erro (serve para teste/CI).
- **Ainda não ligado em nenhum ator.** Quem mexer num efeito (líder, tcham, glitch, Pikachu) usa daqui em vez
  de inventar tempo novo; trocar os tempos de um efeito que já existe é mudança visual e passa pelo Pedro.

## 18. Fontes `#fontes`

Lidas em 2026-12-08:

- Slynyrd, [Pixelblog 8: Intro to Animation](https://www.slynyrd.com/blog/2018/8/19/pixelblog-8-intro-to-animation):
  chaves primeiro, cortar meios e aumentar a duração (8 × 80 ms ≈ 4 × 160 ms), 6 quadros como ponto bom.
- Slynyrd, [Pixelblog 9: Melee Attacks](https://www.slynyrd.com/blog/2018/9/8/pixelblog-9-melee-attacks):
  smear único, curto e no caminho; congelar; overshoot de 1 px; preparo pesado mais lento; exagerar o alcance.
- Slynyrd, [Pixelblog 53: Punches and Kicks](https://www.slynyrd.com/blog/2024/11/25/pixelblog-53-punches-and-kicks):
  smear → impacto → segue → volta → overshoot; combos sem descanso; smear de preparo só na direção do movimento.
- Sakurai, coluna da Famitsu sobre hitstop ([tradução da Source Gaming](https://sourcegaming.info/2015/11/11/thoughts-on-hitstop-sakurais-famitsu-column-vol-490-1/)):
  os dois congelam o mesmo tempo, peso × multiplicador, teto, tremor horizontal/vertical que decai.
- [GamineAI: hitstop, smear e impacto em pixel art](https://gamineai.com/blog/pixel-art-combat-fx-hitstop-smear-frames-impact-timing-2026):
  números de partida de congelar, clarão, tremor e som (blog único: tratar como ponto de partida).
- [Animetudes: modulação de quadros](https://animetudes.com/2020/05/17/animation-and-subjectivity-towards-a-theory-of-framerate-modulation/):
  uns/dois/três, os três tipos de modulação, omissão (Kanada/Imaishi).
- [Wikipedia: Smear frame](https://en.wikipedia.org/wiki/Smear_frame) e
  [Prolific: Smear Frames](https://prolificstudio.co/blog/smear-frames/): tipos de smear, 1–2 quadros, entre
  duas chaves.
- [Sakugabooru: glossário](https://blog.sakugabooru.com/glossary/): impact frame.
- O texto do Modo IA do Google que o Pedro colou (DBZ, pixel art, golpe de 5 quadros, jogos de referência).

Não abriram: [the-pixel.art](https://the-pixel.art/articles/pixel-art-animation-principles/) (429 de novo, como
em 2026-12-03), as páginas do wikidocs sobre hitstop e smear/obake (403), a recriação do "Art of Screenshake"
no itch (403) e os artigos do Game Developer sobre Dead Cells e screenshake (só índice). Quando abrirem,
conferir este arquivo contra eles.

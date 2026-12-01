# Design — Acessórios da Condessa

Implementa [requirements.md](requirements.md) (ideias aprovadas em 2026-11-29; D* abertas, aqui pela
recomendação; onde a aprovação divergir, vale ela). Coordenadas em **px QHD** (2560×1440) salvo
indicação; nas folhas, em px da grade da arte (antes da escala do ator).

## 1. Hoje

| peça | hoje | com acessórios |
|---|---|---|
| jogo da Steam | `gamerhud.steam_game()` → só o **nome** (do `appmanifest`) | `steam_app()` → `(appid, nome)`; `steam_game()` continua (chip) |
| emulador | `emulador.emulacao_atual()` → `Emulacao(emulador, pokemon, letsgo)` | igual; entra como `Jogo(fonte="emulador")` |
| cabeça por quadro | `condessa-cabeca.json`: `cabeca` (`frente`/`virada`/null) + `dy`, só para a boca (137/407) | `condessa-ancora.json`: vista + pontos da cabeça e do pescoço em **todos** os quadros e temas |
| camadas do ator | corpo → boca (`CamadaBoca`) | corpo → boca → **acessório** (ou acessório atrás da cabeça, quando o desenho pede) |
| pets | gata (`condessa_pontos.Gata`), Pikachu (`pikachu.py`, `MAGI_PIKACHU_DIR`) | + drone, corvo, coruja (pousados/flutuantes), lobo (chão), torre LEGO (item de chão) |

O que **não** muda: as folhas da Condessa, o `Player`, o `diretor`, as rotinas, a gata e o Pikachu
(só ganham a bandana e a convivência com o lobo).

## 2. Arquitetura

```
hud/gamerhud.py                steam_app() → (appid, nome); o ciclo do chip passa Jogo à integração
hud/wired/
  acessorio_regra.py   sem Qt  Jogo, Acessorio, TABELA (específicos, LEGO, gêneros), escolher(), Debounce
  acessorio_loja.py    sem Qt  cache appid → gêneros/tags; busca em thread; correções locais
  acessorio_camada.py  Qt      Ancoras (json), Desenhos (por vista), CamadaAcessorio.pintar()
  acessorio_magia.py   Qt      Magia(entrar|sair, cores): brilho, partículas, fade; caixa suja
  pets_jogo.py         Qt      PetPousado (corvo, coruja), PetFlutuante (drone), PetChao (lobo), TorreLego
  integration.py               set_jogo(jogo) → regra → ator.acessorio / pets (como set_emulacao)
hud/images/condessa/
  condessa-ancora.json         âncoras (gerado fora, pelos scripts de composição)
  acessorios/<id>/             só os gêneros genéricos (I9)
$MAGI_ACESSORIOS_DIR/          (padrão ~/.local/share/magi/acessorios) — fora do repo
  acessorios/<id>/             cyberpunk, witcher, rdr2, sonserina, lego
  pets/<id>/                   drone, corvo, coruja, lobo, torre-lego, gata-bandana
hud/tools/acessorios_check.py  prévias (jogo, hora, vista e rotina injetados)
```

A thread da interface só lê resultados prontos: a busca na loja roda num `threading.Thread` daemon e
entrega por fila, lida no tick (lição do `309df76`: nada de Qt fora da thread da interface).

## 3. Detecção e escolha

### 3.1 O jogo

`steam_app()` é o `steam_game()` de hoje devolvendo o appid junto (o laço no `/proc` é o mesmo; o
`228980`, Steamworks Common Redistributables, continua ignorado). O ciclo que hoje faz
`self.steam_game = steam_game()` e `self.emulacao = emulacao_atual()` monta:

```python
Jogo(fonte="steam", appid="1091500", nome="Cyberpunk 2077")
Jogo(fonte="minecraft", appid=None, nome="MINECRAFT")
Jogo(fonte="emulador", appid=None, nome="ryujinx", pokemon=True)
```

Com dois jogos (D2), a integração guarda quando cada um apareceu e passa o mais recente.

### 3.2 A regra (`acessorio_regra.escolher`)

1. **Correção local** (R5) do appid, se houver.
2. **Específico** por appid (o nome normalizado, sem acento e sem ®/™, é o plano B):

   | id | jogo | appid | acessório | pets |
   |---|---|---|---|---|
   | `cyberpunk` | Cyberpunk 2077 | 1091500 | visor holográfico + linha de implante | drone |
   | `witcher` | The Witcher 3 | 292030 | medalhão de lobo | corvo, lobo |
   | `rdr2` | Red Dead Redemption 2 | 1174180 | chapéu de cowboy + lenço | gata com bandana |
   | `sonserina` | Hogwarts Legacy | 990080 | cachecol verde e prata | coruja |

3. **LEGO:** `nome_normalizado.startswith("lego")` → `lego` (presilha + torre).
4. **Gênero**, pelo cache (§3.3). As tags vencem os gêneros; entre vários, ganha o **mais específico**,
   nesta ordem:

   | ordem | id | tags (SteamSpy) / gêneros (loja) | acessório |
   |---|---|---|---|
   | 1 | `luta` | Fighting, 2D Fighter, 3D Fighter | hachimaki |
   | 2 | `fps` | FPS | headset |
   | 3 | `party` | Party Game, Party | chapéu cone |
   | 4 | `jrpg` | JRPG | laço de fita |
   | 5 | `cartas` | Roguelike, Roguelite, Card Game, Deckbuilding, Card Battler | carta no cabelo |
   | 6 | `fazenda` | Farming Sim, Agriculture | chapéu de palha |
   | 7 | `sobrevivencia` | Survival, Open World Survival Craft | lanterna de cabeça |
   | 8 | `narrativa` | Story Rich, Visual Novel, Interactive Fiction | LED na têmpora |
   | 9 | `esporte` | gênero Sports, Racing | faixa de suor |
   | 10 | `rpg` | gênero RPG, tag Open World | tiara com gema |
   | 11 | `aventura` | gênero Action, Adventure | óculos de aviador |

   Exemplos que viram teste: Palworld → `sobrevivencia`; Stardew Valley → `fazenda`.
5. **Fixos sem loja** (D3): Minecraft → `sobrevivencia`; emulador Pokémon → específico `pokemon` (APROVACAO 2026-11-29; sem a arte dele, `jrpg`); outro emulador →
   `aventura`.
6. Senão, `None`.

Se a arte do escolhido não existir (`Desenhos.tem(id)` falso), desce para o próximo nível (D12).

`Debounce` (D10) recebe `(escolha, mono)` a cada ciclo e só devolve uma troca quando a escolha nova
fica 5 s (entrar) ou 15 s (sair para `None`) sem mudar; de um acessório para outro vale 5 s.

### 3.3 O cache da loja (`acessorio_loja`)

- Arquivo: `$XDG_CACHE_HOME/magi/steam-generos.json` (padrão `~/.cache/magi/`), fora do repo:
  `{"1091500": {"generos": ["Action", "RPG"], "tags": ["Open World", "Cyberpunk", …], "em": "2026-11-29"}}`.
  Só appid, gêneros e tags: nem nome, nem preço, nem descrição.
- Busca: `https://store.steampowered.com/api/appdetails?appids=N&filters=genres&l=english` e (D1)
  `https://steamspy.com/api.php?request=appdetails&appid=N` (só a chave `tags`). `urllib`, timeout 5 s,
  sem cookie, sem chave, User-Agent genérico. Uma busca por vez; o appid entra no cache inteiro ou não entra.
- Validade: 30 dias. Falha → `{"falhou": "<data>"}`, nova tentativa depois de 1 dia.
- Correções: `$XDG_CONFIG_HOME/magi/acessorios.toml` (opcional):
  `[appid]` `"413150" = "fazenda"` (forçar) e `desligar = ["730"]` (nunca acessório).
- `MAGI_NO_STEAM_LOJA=1`: só cache e correções.

## 4. Âncora e camada

### 4.1 A âncora por quadro

`condessa-ancora.json`, irmão da `condessa-cabeca.json` (que fica para a boca), gerado pelos scripts de
composição fora do repo (`~/Documentos/condessa-pet/pixel-art/`: `*_montar.py`, `bocas_camada.py`), que
já sabem onde puseram a peça da cabeça:

```json
{"folha": "condessa-sheet.json", "total": 407, "temas": {"escada": {...}, "comer": {...}},
 "quadros": [{"tag": "idle", "vista": "frente", "cabeca": [41, 12], "pescoco": [42, 38],
              "inclina": 0, "frente_da_cabeca": true}, …, null]}
```

- `vista` ∈ `frente`, `virada`, `costas`, `sentada`, `deitada` (as cinco do I6); `sentada` e `deitada` são
  as vistas da cabeça nessas poses (inclinação e escorço próprios), não do corpo.
- `cabeca`: o ponto de referência no topo da testa (onde a franja encontra a raiz do cabelo), em px da grade
  do quadro; `pescoco`: o meio da base do pescoço. `inclina` em passos de 15° (só `deitada` usa).
- `null`: sem âncora (quadros de transição, dissolve, rosto escondido). O acessório some nesses quadros.
- Os quadros espelhados (`folhas.espelhar`) herdam a âncora espelhada; os misturados (`misturar`), a do
  quadro mais forte.
- Para conferir o export, um teste compara o ponto `cabeca` com a faixa de cima da silhueta
  (`_faixa_de_cima`, `CABECA_FRACAO`): ele tem de cair dentro dela.

### 4.2 Os desenhos

Cada acessório é uma pasta com `acessorio.json` + uma folha pequena:

```json
{"id": "rdr2", "ponto": "cabeca", "cores": ["#e8b44a", "#fff3c4", "#c0392b"],
 "vistas": {"frente": {"img": [0, 0, 40, 22], "pivo": [20, 18], "z": "frente"},
            "costas": {"img": [40, 0, 40, 22], "pivo": [20, 18], "z": "frente"},
            "deitada": {"img": [...], "pivo": [...], "z": "frente", "dormindo": [...]}},
 "pescoco": {"frente": {...}}, "vivo": null}
```

- `ponto`: `cabeca` ou `pescoco`; um acessório pode ter os dois (chapéu + lenço) como duas peças.
- `z: atras`: desenhado **antes** do corpo (a aba do chapéu de costas, a parte de trás do cachecol); o
  ator ganha um passo de pintura antes do corpo para isso.
- `dormindo` (D5): a variante do chapéu sobre o rosto.
- `vivo`: `lanterna` (feixe + halo à noite), `led` (cor do humor), `vento` (3 níveis das pontas do
  hachimaki: calma, brisa, rajada), `vibra` (medalhão), `holo` (o visor cintila 2 quadros a cada 3–6 s).

### 4.3 A camada no ator

`CamadaAcessorio.pintar(p, i, dst, espelho)` roda no `CondessaAtor` logo depois da boca, com o índice do
quadro, a caixa do quadro e o espelho, como a `CamadaBoca`. Calcula `dst_peca = âncora + (−pivô)`, na
escala do quadro, e desenha sem suavizar (pixel art). A caixa suja do ator cresce pelo `bbox` da peça
(a união das vistas), calculado uma vez por acessório.

## 5. A magia

`Magia(tipo, cores, centro)` com relógio injetado; 1,0 s para entrar, 0,8 s para sair (o inverso):

| fase | t (entrar) | o que se vê |
|---|---|---|
| brilho | 0–0,25 s | estrela de 4 pontas na âncora, cresce de 1 a ~9 px e gira 45°, cor 1 → branco |
| faíscas | 0,1–0,7 s | 10–14 partículas de 1–2 px em espiral em volta da cabeça, subindo, nas 2–3 cores, piscando |
| surgir | 0,3–0,9 s | o acessório aparece por **pontilhado** (Bayer 4×4, 16 passos) + alfa; um contorno de 1 px na cor 1 some no fim |
| fecho | 0,9–1,0 s | um brilho de 1 px no ponto mais alto da peça |

A ordem para sair é a inversa (a peça se desfaz em pontilhado e as faíscas sobem e somem). Os pets entram
com a magia deles (§6), na mesma paleta. Nada de gesto: a rotina continua.

Cores (D11; os hex finais são acertados na arte, contra a paleta dela):

| acessório | cor 1 | cor 2 | às vezes |
|---|---|---|---|
| Cyberpunk | ciano ≈ #00f0ff | magenta ≈ #ff2a6d | — |
| Witcher | branco ≈ #f4f8ff | azul ≈ #5aa9ff | vermelho ≈ #e0402a (1 em 4, o "Igni") |
| RDR2 | dourado ≈ #e8b44a | creme ≈ #fff3c4 | vermelho do lenço ≈ #c0392b |
| Sonserina | verde ≈ #1a7a3a | prata ≈ #c8d0d4 | — |
| LEGO | vermelho, amarelo, azul, verde (uma por faísca) | — | — |
| gêneros | dourado ≈ #ffd36b | branco ≈ #fff8e0 | — |
| narrativa | dourado | a cor do humor (`cor_humor`) | — |

### 5.1 Magia v2 (M2; aprovada em 2026-11-30 à tarde com ~3 s)

**Regra (R8.1):** nada muda seco. A magia cobre a **peça**, o **visual** (a roupa do recolor, a Pokébola no
lugar do Pochita) e o que vier; a saída desfaz tudo ao contrário.

**Mais lenta e com mais quadros (Pedro, 30/11 à tarde: "tinha que durar tipo 3 segundos"):** entrar
**3,0 s**, sair **2,0 s**, a **30 quadros/s** (a M1 era 1,0 s / 0,8 s a 24). O pontilhado passa de 16 para
**64 passos** (Bayer 8×8).

| fase | t (entrar) | o que se vê |
|---|---|---|
| brilho | 0–0,6 s | a estrela de 4 pontas (igual, mais devagar) |
| faíscas | 0,25–2,0 s | as 14 faíscas em espiral, subindo |
| roupa | 0,6–1,7 s | **o visual surge por pontilhado**: em cada pixel que muda entre o quadro de antes e o de depois (casaco verde → azul, Pochita → Pokébola, cabelo vinho → prata), o de depois aparece no Bayer 8×8; os pixels que mudam ganham um contorno de 1 px na cor 1 enquanto surgem |
| peça | 1,0–2,25 s | o boné/medalhão surge por pontilhado, com o contorno (igual à M1) |
| **tcham** | 2,25–3,0 s | ver abaixo |

**O "tcham" (R8.2)**, em 0,75 s:
1. **Clarão (2 quadros):** tudo o que é novo (a peça e os pixels que mudaram na roupa) pisca **branco** e
   volta; é o "carregou".
2. **Estouro:** 8 faíscas saem do alto da cabeça em raio (as 4 retas e as 4 diagonais), rápidas, nas cores
   do acessório, perdendo o brilho até sumir (~10 px).
3. **Piscadas nos itens:** uma estrelinha de 4 pontas (braço 2) pisca no ponto mais alto de **cada item
   novo**: no topo do boné e na Pokébola (no botão dela), uma depois da outra (0,1 s de intervalo).

Sair: o inverso de roupa e peça, as faíscas subindo e sumindo, sem tcham. Uma troca no meio de outra
termina a anterior na hora (como na M1).

**Como (código):** o ator guarda o visual de antes e o de depois durante a magia; no quadro atual, monta
as duas versões (cache por quadro), acha os pixels que diferem e compõe pelo limiar do Bayer
(`acessorio_magia.pontilhar_visual(antes, depois, nivel)`); o resto da M1 (peça, faíscas, caixa suja)
continua. O "ponto do item" da Pokébola vem do `visual_pokebola` (a caixa onde a bola foi colada no
quadro).

## 6. Pets do jogo

**Por enquanto (Pedro, 2026-11-30): todo pet chega andando para a vista e sai andando, como o Pikachu
(`pikachu.py`)**; os voos, os poleiros e a torre crescendo da tabela abaixo ficam para depois. O Pedro tem
sprites de animação do Pikachu (em Downloads) para quando os pets forem refeitos.

Todos seguem o fluxo das folhas da Condessa e da gata (folhas 2×2 em 2K no Nano Banana a partir do
protótipo aprovado → grade e paleta → limpeza → peças rígidas → folha + json), lidos de
`$MAGI_ACESSORIOS_DIR/pets/<id>/` (`folha.png` + `folha.json` no formato das folhas de hoje).

| pet | tipo | onde | loops mínimos |
|---|---|---|---|
| drone | flutuante | segue a ~60 px atrás do ombro dela, com atraso e balanço de 2 px | flutuar, LED, entrar, sair |
| corvo | pousado | poleiros: lanterna do andar de baixo, estandarte, guarda-corpo de cima | pousado, piscar, bater asas, voar (chegar e sair) |
| coruja | pousada | guarda-corpo de cima; às vezes (a cada 3–8 min, ela parada) voa ao ombro dela e volta antes de ela andar | pousado, piscar, bater asas, voar (chegar e sair) |
| lobo | chão | andar de baixo, vagas próprias (D7), entra e sai pela borda esquerda | sentado, deitado, dormindo, andar, uivar, entrar pela borda; olhos noturnos |
| torre LEGO | item | vaga da D8; cresce 1 peça a cada ~10 min (máx. 8) | crescer (1 peça cai encaixando) |

- **Poleiros:** `santuario_pontos.POLEIROS` (nome → x, y, piso), medidos na arte; o corvo e a coruja
  nunca pousam no mesmo.
- **Ombro:** ponto `pescoco` + deslocamento por vista; só nas vistas `frente`/`virada` paradas.
- **O lobo:** o visual parte do medalhão da Escola do Lobo (focinho, orelhas e o rosnado do medalhão em
  corpo de lobo branco), no 3/4 da gata. Os olhos são uma **camada** (2 px âmbar + halo de 1 px) acesa pelo
  peso da noite (`vivo_tecnica.pesos(sky)["noite"] ≥ 0,5`, com 1 s de fade). Uiva raramente, só à noite e
  com ela longe. Entra na `Geometria` como mais um ocupante (`larguras["lobo"]`), e o `validar()` do
  `VAGAS.md` cobre ele.
- **A gata e o lobo (D6):** na chegada do lobo, `Gata.desconfiar()`; depois de 2–5 min, ela vai a uma vaga
  ao lado e deita. A bandana do RDR2 é uma camada na gata, com âncora da cabeça dela (mesmo formato da
  §4.1, folha da gata).

## 7. Arte

- **Identidade visual:** paleta por universo, com liberdade de cor e a identidade dela preservada;
  Cyberpunk (Rebecca/Edgerunners, glitch) e Witcher (olhos de bruxo no estilo dela) são exceções de
  estilo. Itens de franquia reconhecíveis. Ver [APROVACAO-2026-11-29.md](APROVACAO-2026-11-29.md).
- **R-ARTE:** cada acessório nasce no AI Studio sobre um recorte dela (do quarto), nas vistas do I6:
  uma folha 2×2 em 2K (frente, virada, costas, sentada) e uma segunda com `deitada` (e `dormindo`
  quando houver), editando a partir do protótipo aprovado. Depois: redução à grade e à paleta dela,
  limpeza, recorte da peça e medida do pivô.
- **Fora do repo:** Cyberpunk, Witcher, RDR2, Sonserina, LEGO, todos os pets e a bandana. No repo: os 11
  gêneros e o código. Os testes usam desenhos sintéticos (retângulos) quando a pasta de fora não existe.
- **Prévias:** `hud/tools/acessorios_check.py --jogo <id> --vista <v> --hora <hh:mm> [--magia t]` grava
  em `scratch/condessa-acessorios/<tarefa>/` (fora do commit).

## 8. Riscos

- **Âncoras nos temas:** as folhas dos temas (escada, comer, costas2…) vieram de scripts diferentes;
  algum pode não ter a peça da cabeça separada. Plano B: âncora medida à mão nos quadros-chave e
  interpolada, marcada `"estimada": true` no json.
- **Tags fracas:** um jogo sem tags no SteamSpy cai só nos gêneros (quase sempre `rpg` ou `aventura`).
  É aceitável; a correção local resolve os importantes.
- **O lobo:** é a folha mais cara (6 loops + olhos) e mexe nas vagas; fica para a última onda.

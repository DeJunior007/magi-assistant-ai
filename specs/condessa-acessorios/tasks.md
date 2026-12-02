# Tarefas — Acessórios da Condessa

> **Status (2026-11-29): ideias aprovadas pelo Pedro em 2026-11-29; protótipos no AI Studio aguardando
> aprovação.** ([requirements.md](requirements.md), [design.md](design.md)). As tarefas assumem as
> recomendações das D*; uma D trocada muda as tarefas marcadas com ela.

Cada tarefa é feita por **um agente** (≤ 60k planejado, teto 128k), salvo:
- as **F**, que são do Pedro;
- a etapa de **arte** das A* e P* (AI Studio, sempre pela R-ARTE), que eu faço.

**Portão:** nenhuma arte final (acessório ou pet) começa antes de o Pedro aprovar o protótipo dele na
pasta de aprovação fora do repo (F0). O código que não depende de arte (J1, J2, K1, C1, M1) pode
começar já, com desenhos sintéticos.

Cada tarefa:
- segue `.git/regras-rodada.txt` (commit com `-- <caminhos>`, nada de `uv sync`, não reiniciar o HUD
  nem o núcleo);
- nunca põe arte de jogo ou de marca no repo (vai para `$MAGI_ACESSORIOS_DIR`), nem SteamID, horas de
  jogo ou dado da conta;
- grava as prévias em `scratch/condessa-acessorios/<tarefa>/` (pelo `hud/tools/acessorios_check.py`);
- tem testes em `tests/hud/test_acessorios_*.py`, com relógio, hora e rede injetados;
- deixa a tela sem acessório idêntica à de hoje.

Formato: **Lê** · **Escreve** · **Depende de** · **Pronto**.

## Ondas

**0** F0 *Pedro* · J1, J2, K1 · **1** K2, C1, M1, V1 · **2** A1–A7 (arte → código), P1–P3 ·
**3** P4, A8 · **4** I1 · **5** F1 *Pedro* → D1 docs

```
F0 protótipos aprovados ──────────────┬── A1…A7 acessórios ──┬── A8 torre LEGO ─┐
J1 regra + jogo ── J2 cache da loja ──┤                      │                  │
K1 âncora da Condessa ── C1 camada ───┼── M1 magia ──────────┤                  ├── I1 ligar ── F1 ── D1
K2 âncora da gata ────────────────────┘                      ├── P1 drone       │
V1 vagas (lobo, torre, poleiros) ─────────────── P2 corvo, P3 coruja ── P4 lobo ┘
```

## Aprovação

- [ ] **F0 — Protótipos (Pedro).** Ele marca, na pasta de aprovação fora do repo (01–28), o protótipo
  aprovado de cada acessório e pet, e responde as D*. **Pronto:** cada A*/P* tem o número do protótipo
  aprovado anotado no bloco dela; as D* respondidas viram `APROVACAO-<data>.md`.

## Detecção

- [x] **J1 — Jogo e regra (sem Qt).** *Feito (2026-11-29):* `steam_app()` no gamerhud; `acessorio_regra.Seletor`
  (estado → `Escolha(acessorio, pets, cores)` com D2/D10); testes em `tests/hud/test_acessorios_jogo.py`.
  - **Lê:** `hud/gamerhud.py` (`steam_game`, `steam_game_name`, ciclo do chip), `hud/wired/emulador.py`.
  - **Escreve:** `hud/gamerhud.py` (`steam_app()`; `steam_game()` passa a usá-lo), `hud/wired/acessorio_regra.py`,
    `tests/hud/test_acessorios_regra.py`.
  - **O que faz:** `Jogo`, a tabela do design §3.2 (específicos por appid e nome, LEGO, gêneros na ordem,
    fixos sem loja da D3), `escolher(jogo, generos, tem_arte)` com a descida da D12, `Debounce` (D10) e a
    escolha entre dois jogos (D2).
  - **Pronto:** testes com os 4 específicos, um "LEGO® Star Wars", Palworld → `sobrevivencia`, Stardew →
    `fazenda`, emulador Pokémon → `jrpg`, sem arte → próximo nível, debounce de 5 s/15 s; o chip igual.
- [x] **J2 — Cache da loja.** *Depende de:* J1. *Feito (2026-11-29):* `acessorio_loja.Loja` (não ligada no HUD
  ainda; isso é a I1).
  - **Escreve:** `hud/wired/acessorio_loja.py`, `tests/hud/test_acessorios_loja.py`.
  - **O que faz:** design §3.3: cache em `~/.cache/magi/`, busca em thread (só appid; `appdetails` +
    SteamSpy pela D1), validade 30 dias, falha com nova tentativa em 1 dia, correções em
    `~/.config/magi/acessorios.toml`, `MAGI_NO_STEAM_LOJA=1`.
  - **Pronto:** testes com um `urlopen` falso (nenhum teste usa rede): a URL só tem o appid; o cache não
    guarda nome nem descrição; a thread da interface nunca bloqueia (fila).

## Âncoras e camada

- [x] **K1 — Âncora da cabeça nas folhas da Condessa.** *Feito (2026-11-29):* `hud/tools/condessa_ancora.py`
  (casamento por FFT de 8 moldes de cabeça; `roteiro` = molde + `dy` da `condessa-cabeca.json` nos 137
  quadros frente/virada, onde a medida erra 0 px; escada de costas pela marca do cabelo do script) →
  `condessa-ancora.json` (1092 quadros: 1030 com âncora, 62 `null` de transição); os scripts de fora
  não foram mexidos. Prévia em `scratch/condessa-acessorios/k1/`.
  - **Lê:** `~/Documentos/condessa-pet/pixel-art/` (`bocas_camada.py`, `*_montar.py`),
    `hud/images/condessa/condessa-cabeca.json`, `hud/wired/condessa_ator.py` (`_faixa_de_cima`).
  - **Escreve:** os scripts de composição (fora do repo) exportam `condessa-ancora.json`;
    `hud/images/condessa/condessa-ancora.json`; `tests/hud/test_acessorios_ancora.py`.
  - **O que faz:** design §4.1 para a folha principal e os temas: vista (frente, virada, costas, sentada,
    deitada), `cabeca`, `pescoco`, `inclina`, `null` sem âncora; plano B "estimada" nos temas sem a peça da
    cabeça separada.
  - **Pronto:** todos os quadros dos loops (`idle`, `idle-virada`, `andar`, `dormindo`) e das rotinas têm
    âncora ou `null` justificado; o ponto cai na faixa de cima da silhueta; prévia com uma cruz na âncora
    em cada quadro (folha de contato).
- [ ] **K2 — Âncora da cabeça da gata.** *Depende de:* K1 (formato).
  - **Lê:** `~/Documentos/condessa-pet/pixel-art/gato_fonte.py`, `gato_rig.py`, `condessa_pontos._folha_gato`.
  - **Escreve:** o export da âncora da gata (fora) e o json dela no repo; teste.
  - **Pronto:** a bandana do RDR2 tem onde prender em todos os quadros da gata.
- [x] **C1 — Camada de acessório no ator.** *Depende de:* K1. *Feito (2026-11-29):* `acessorio_camada`
  (`Ancoras` da `condessa-ancora.json` → quadros da montagem, espelho e dissolve; escala pela caixa do molde ÷
  a da vista: onigiri ×1,2; `Desenhos` de `$MAGI_ACESSORIOS_DIR` + `hud/images/acessorios`; `dormindo`, 2ª peça
  no pescoço). Ator: `definir_acessorio(id|None)`, `definir_visual(fn|None)` (recolor por quadro, cache),
  `tem_arte(id)` para o `Seletor`; `z atras/frente`, peças no `_desenho` e no retângulo sujo. Prévia em
  `scratch/condessa-acessorios/c1/` (`acessorios_check.py`, peça sintética).
  - **Escreve:** `hud/wired/acessorio_camada.py`, `hud/wired/condessa_ator.py` (passo antes e depois do
    corpo), `hud/tools/acessorios_check.py`, `tests/hud/test_acessorios_camada.py`.
  - **O que faz:** design §4.2–4.3: `Ancoras`, `Desenhos` (repo + `$MAGI_ACESSORIOS_DIR`), `z`, espelho,
    variante `dormindo` (D5), vista `costas` (D4), caixa suja; `MAGI_NO_ACESSORIOS`, `MAGI_ACESSORIO`.
  - **Pronto:** com um desenho sintético por vista, a peça fica na âncora (±1 px) em todos os quadros;
    some nos `null`; sem acessório nada muda (teste de pixels contra a tela de hoje).
- [x] **M1 — Efeito de magia.** *Depende de:* C1.
  - **Escreve:** `hud/wired/acessorio_magia.py`, `tests/hud/test_acessorios_magia.py`.
  - **O que faz:** design §5: brilho, faíscas, pontilhado Bayer + alfa, fecho; o inverso para sair; cores
    por acessório (D11); caixa suja só da magia; não toca na rotina.
  - **Pronto:** tira de quadros (t = 0…1 s) na prévia para 3 paletas (Witcher, Cyberpunk, gênero);
    custo ≤ 1,2 s de repintura limitada à caixa.
  - **Feito (2026-11-30):** `acessorio_magia.Magia` (linha do tempo, Bayer, faíscas, estrela, fecho) e
    `CondessaAtor.trocar_acessorio` (sai 0,8 s → troca acessório e visual → entra 1,0 s; 24 quadros/s só
    durante a magia; caixa suja com as faíscas); `Acessorios` troca por ela; `MAGI_NO_MAGIA=1` seca.
    Pokémon: vermelho, branco e 1 faísca em 4 amarela (aprovado). Prévia:
    `acessorios_check.py --jogo pokemon --magia pokemon witcher cyberpunk rpg --gif`.

- [x] **M2 — Magia v2: roupa e Pokébola animadas, mais lenta, com "tcham".** *Depende de:* M1, aprovação
  da §5.1 do design (**aprovada 30/11 à tarde**, com ~3 s).
  - **Escreve:** `hud/wired/acessorio_magia.py` (Bayer 8×8, tempos novos, `pontilhar_visual`, o tcham),
    `hud/wired/condessa_ator.py` (visual de antes/depois na magia, pontos dos itens), `hud/wired/visual_pokebola.py`
    (expor onde a bola foi colada), testes em `tests/hud/test_acessorios_magia.py`.
  - **O que faz:** design §5.1: R8.1 (nada seco: a roupa e a Pokébola surgem por pontilhado) e R8.2 (tcham:
    clarão, estouro de 8 faíscas, piscada em cada item novo); 3,0 s / 2,0 s a 30 quadros/s (Pedro: "uns 3 segundos").
  - **Pronto:** GIF `acessorios_check.py --jogo pokemon --magia pokemon --gif` com o casaco, a Pokébola e o
    boné surgindo e o tcham; o Pedro aprova vendo o GIF e no HUD.
- [~] **RC1 — Correção de cores dos quadros dela (prioridade do Pedro).** Roupa coerente em todas as
  animações: bota × meia-calça, bordado do vestido que some. Relatório por material contra o idle, depois a
  correção na arte (fora do repo) e a folha nova.
  - **Feito (2026-12-01): bota × meia na escada** (relatório `A/101`, proposta `A/102` aprovada): em
    `subir-escada`, nos ciclos e no `sair-escada` o marrom da bota a mais de 27 px da sola vira meia
    (`condessa_temas.meia_da_escada`, aplicada na importação e na folha gravada). **Falta:** o bordado do
    vestido que some.
- [~] **RQ1 — Quadros que perdem acessório ou textura.** A perna na escada; a âncora `null` em
  `escada:chegar-topo` e `escada:descer-escada` (30 quadros: o boné some); o boné na vista `deitada`.
  - **Feito (2026-12-01, Pokémon):** nenhum quadro sem âncora — `condessa_ancora.completar`: moldes em
    escalas 0,8–1,25 nos temas, o topo da escada por marcos do rosto (`ESCADA_TOPO`), interpolação entre
    vizinhos (anda com o rosto) e, no fim, o giro do vizinho; a âncora ganha `inclina` e a camada gira a peça
    em volta do pivô (`deitada` sem arte usa a `virada` girada). Pokébola no máximo do tamanho do idle
    (`LADO_MAX` 18). O Pochita desbotado do comer/chá/pétala (tons de pele) vira bola (`achar_palido`).
    **Luvas sem dedos** do protótipo 74 (esquecidas): `mascara_maos` + `luvas` no recolor do Pokémon.
  - **Falta:** a perna que some na escada (arte, junto com o RC1 dos quadros base); luvas nas poses em que
    a mão some na sombra (sentada na fogueira, segurando a escada).

- [ ] **V1 — Vagas novas.** *Depende de:* `VAGAS.md` aprovado (Q1).
  - **Escreve:** `specs/santuario/VAGAS.md` (seção dos acessórios), `hud/wired/santuario_pontos.py`
    (`POLEIROS`, vagas do lobo, torre LEGO como `ocupado`), testes de `validar()`.
  - **O que faz:** reserva as vagas da D7 (lobo só embaixo) e da D8 (torre à direita da casa, gata à
    esquerda dela enquanto a torre existe); mede os poleiros na arte.
  - **Pronto:** `validar()` sem conflito com o lobo e a torre em cada ponto; prévia `--pets` com as faixas.

## Acessórios (A*)

Cada A* tem duas etapas:
1. **Arte (eu):** a partir do protótipo aprovado em F0, folha 2×2 em 2K no Nano Banana sobre o recorte
   dela (frente, virada, costas, sentada) + uma folha com `deitada`/`dormindo`; redução à grade e à
   paleta dela, limpeza, recorte da peça, pivô medido. Gêneros vão para
   `hud/images/condessa/acessorios/<id>/`; o resto para `$MAGI_ACESSORIOS_DIR/acessorios/<id>/`.
2. **Código (agente):** o `acessorio.json`, o `vivo` (se houver), a prévia nas 5 vistas e um teste de
   que o desenho cabe no `bbox` declarado.

*Depende de:* F0, C1, M1 (todas).

- [ ] **A1 — Gêneros parados.** Tiara com gema (`rpg`), óculos de aviador na testa (`aventura`), chapéu de
  palha (`fazenda`), carta no cabelo (`cartas`), laço de fita (`jrpg`), faixa de suor (`esporte`), chapéu
  cone (`party`). Chapéus com a variante `dormindo` (D5).
- [ ] **A2 — Gêneros vivos.** Lanterna de cabeça (`sobrevivencia`: feixe e halo pelo peso da noite), LED na
  têmpora (`narrativa`: `cor_humor`), headset com microfone (`fps`), hachimaki (`luta`: 3 níveis das pontas
  pelo `Vento` do `vivo_tecnica`). **Pronto:** prévias de dia/noite, de cada humor e da rajada.
- [~] **A3 — Cyberpunk 2077.** *(02/12: `d047099`, glitch aprovado na `A/105`; sem visor, com as cores da Rebecca; faltam manchas de cor em poses.)* Visor holográfico neon (`holo`: cintila) + linha de implante no rosto
  (só `frente`/`virada`/`sentada`). Fora do repo.
- [x] **A4 — The Witcher 3 (SSS: é a W2; feita 2026-11-30, `3c7d762`, falta o Pedro aprovar 89–91).** Medalhão de lobo no pescoço (`vibra`: 0,6 s de tremor de 1 px + brilho fraco a
  cada 40–120 s e quando o lobo entra). Fora do repo.
- [~] **A5 — Red Dead Redemption 2.** *(02/12: frente aprovada na `A/108`; outras vistas em acabamento.)* Chapéu de cowboy (com `dormindo`) + lenço no pescoço; a bandana da gata
  (camada na âncora da K2). *Depende também de:* K2. Fora do repo.
- [~] **A6 — Hogwarts Legacy.** *(02/12: pontas curtas com o braço na frente, linha C da `A/109`; em acabamento.)* Cachecol da Sonserina, verde e prata, listrado, sem brasão (pescoço, com a
  parte de trás em `z: atras`). Fora do repo.
- [x] **A7 — LEGO.** *(02/12: aprovado na `A/110` e instalado.)* Presilha em forma de peça de montar. Fora do repo.
- [ ] **A8 — Torre LEGO.** *Depende de:* A7, V1. Item de chão na vaga da D8: cresce uma peça a cada ~10 min
  de jogo (máx. 8), cada peça cai e encaixa (3 quadros); some com a magia quando o jogo fecha. Fora do repo.

## The Witcher 3 — prioridade SSS (2026-11-30)

Acima de todo o resto, inclusive do Pokémon que falta (M2, RC1, RQ1): **W1** visual (recolor no repo) →
**W2** medalhão (A4) → **W3** animação com tcham (R8.1/R8.2; faz a M2 junto se ela não existir) → **W4**
corvo e lobo chegando andando. Detalhe no topo de `ESTADO-2026-11-30.md`.

- [x] **W1** visual do Witcher no repo (`2c473f3`; prévia `A/89`).
- [x] **W2** medalhão + `vibra` (`3c7d762`; prévias `A/90` zoom, `A/91` GIF do tremor).
- [x] **W3** animação com tcham (M2 junto, para Witcher e Pokémon): entrar 3,0 s, sair 2,0 s, 30 quadros/s; roupa,
  cabelo, olhos e Pokébola surgem por pontilhado (Bayer 8×8); tcham = clarão (sem o traço), estouro de 8 faíscas
  e estrelinha em cada item (medalhão, boné, Pokébola). Prévias `A/96`–`A/99`. O Pedro aprova no HUD.
- [x] **RC1 do Witcher** (`2007d04`; prévia `A/92`): mecha rosa, sombra do cabelo, mão, olho entreaberto.
- [x] **W4** corvo e lobo branco chegando andando (`e2e43a3`; folhas provisórias, prévias `A/93`–`A/95`).
  O lobo aparecendo chama `CondessaAtor.vibrar`. **Olhos noturnos (R11) feitos em 2026-12-01** (prévia `A/104`, mais forte a pedido do Pedro; antes `A/103`:
  dia, meia-noite, noite): com `pesos(sky)["noite"] ≥ 0,5` os olhos amarelos da folha acendem em âmbar com halo
  de 1 px, fade de 1 s; dormindo/uivando (olhos fechados) nada acende. Falta: folhas finais do Nano Banana
  (pernas no andar).

## Pokémon (prioridade, abaixo do Witcher)

Estado, correções em andamento e passos PK1–PK4: **`ESTADO-2026-11-30.md`** (ler primeiro).

## Pets (P*)

> **Movidos para `specs/condessa-pets/`** (2026-11-30), para outra sessão. O texto abaixo é o ponto de partida.

Cada P* tem três etapas, nesta ordem:
1. **Portão:** a aprovação do Pedro do protótipo do pet na pasta de aprovação fora do repo (F0).
2. **Arte (eu), o fluxo da Condessa e da gata:** folhas 2×2 em 2K com as poses no Nano Banana a partir do
   protótipo aprovado → redução à grade e à paleta → limpeza → peças rígidas → montagem da folha e do json,
   como em `~/Documentos/condessa-pet/pixel-art/` (`gato_fonte.py`, `pikachu_fonte.py`). Tudo em
   `$MAGI_ACESSORIOS_DIR/pets/<id>/`, fora do repo.
3. **Código (agente):** a classe em `hud/wired/pets_jogo.py`, a entrada e a saída com a magia (paleta do
   jogo), testes em `tests/hud/test_acessorios_pets.py` (rng e relógio fixos) e prévias.

*Depende de:* F0, M1.

- [ ] **P1 — Drone (Cyberpunk).** Flutuante. **Loops mínimos:** flutuar, LED, entrar, sair. Segue atrás do
  ombro dela com atraso; não atravessa molduras.
- [ ] **P2 — Corvo (Witcher).** Pousado. *Depende também de:* V1 (poleiros). **Loops mínimos:** pousado,
  piscar, bater asas, voar (chegar e sair). Troca de poleiro de vez em quando.
- [ ] **P3 — Coruja (Hogwarts Legacy).** Pousada no guarda-corpo de cima. *Depende também de:* V1, K1 (ombro).
  **Loops mínimos:** pousado, piscar, bater asas, voar (chegar e sair). Às vezes voa ao ombro dela (parada,
  `frente`/`virada`) e volta antes de ela andar.
- [ ] **P4 — Lobo branco (Witcher).** Pet de chão. *Depende também de:* V1, P2. **Loops mínimos:** sentado,
  deitado, dormindo, andar, uivar e entrar pela borda esquerda, com a **variante noturna dos olhos** (camada
  de olhos de bruxo acesa pelo peso da noite). Visual a partir do medalhão da Escola do Lobo. Só no andar de
  baixo (D7), chega logo depois do corvo (3–6 s, D9 revista em 01/12), convive com a gata pela D6. **Pronto:** `validar()` verde
  com ele em todos os pontos; prévias dia/noite; a gata desconfia na chegada.

## Ligar e fechar

- [ ] **I1 — Ligar no HUD.** *Depende de:* J2, C1, M1 e pelo menos A1.
  - **Escreve:** `hud/gamerhud.py` (passa o `Jogo` no ciclo do chip), `hud/wired/integration.py`
    (`set_jogo`, ao lado de `set_emulacao`), `tests/hud/test_acessorios_integracao.py`.
  - **O que faz:** jogo → `Debounce` → `escolher` → ator (acessório + magia) e pets; com o Pikachu do
    emulador ao mesmo tempo, os dois convivem pela D2.
  - **Pronto:** simulação com um `/proc` falso: abrir Cyberpunk → visor + drone em ≤ 10 s; fechar → somem
    com a magia em ≤ 20 s; sem a pasta de fora → gênero; `MAGI_NO_ACESSORIOS=1` → nada.
  - **Em parte (2026-11-30):** `acessorio_hud.Acessorios` + `WiredUI.set_jogo` (gamerhud passa `steam_app()`
    e a emulação); visuais por id (`pokemon` = casaco azul por `visual_recolor` + Pokébola no lugar do
    Pochita por `visual_pokebola`, sprite fora do repo). Falta: a magia na troca (M1), os pets da `Escolha`
    e o recolor da Rebecca/Witcher (máscaras de cabelo/olho/zonas do casaco).
- [ ] **F1 — Pedro no monitor.** Joga um específico, um LEGO e um de gênero; aprova a magia, as vistas e os
  pets.
- [ ] **D1 — Docs.** `hud/images/condessa/README.md` (âncora, acessórios, `MAGI_ACESSORIOS_DIR`) e o status
  deste SDD.

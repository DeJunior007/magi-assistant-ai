# Tarefas — Condessa pet

Implementa [requirements.md](requirements.md), [design.md](design.md) e [spec.md](spec.md). Cada tarefa é
feita por **um agente** (janela ≤ 128k tokens, planejado ≤ 60k), salvo as **F** (precisam do Pedro).
O orquestrador só lança uma tarefa quando todas as de *Depende de* estão no `main` (ou aprovadas, no
caso das F). Fases: **B** = modelo no Blender (por script, com renders), **W** = página three-vrm,
**H** = host do PC, **Y** = Ayanami/PC (pacote), **A** = Android, **F** = Pedro.

**Ondas** (cada onda roda junta; a seguinte começa quando a anterior está no `main`/aprovada):
**0** S spike ✔ (2e71b4c), B1 *em curso* · **1** F.B1 *Pedro*, B0, W1, W2, W3, H1, Y1 ·
**2** B2, B3, B4, B7, W4, H2 · **3** F.B2, F.B3, F.B4, F.B7 *Pedro*, A1 (com A4.2 do celular no `main`) ·
**4** B5 · **5** F.B5 *Pedro* · **6** B6 · **7** F.B6 *Pedro*, H3 · **8** F.P1, F.P2 *Pedro* ·
**9** F.P3 *Pedro* → D1 docs.

**Decisões:** D1–D13 do requirements (aprovação de 2026-10-29, spike, monitor secundário), padrões
DP1/DP3–DP5/DP7 e DSC1–DSC5 da spec. **O código (W/H/Y/A) não depende do modelo** (D4): roda com o VRM
de exemplo do spike (`VRM1_Constraint_Twist_Sample.vrm`, VRM Public License 1.0, baixado pelo
`spikes/condessa-pet/baixar.sh`) e um `pet.toml` de exemplo; o `condessa.vrm` real entra no F.B6.

## Regras para o agente

1. **Leia só o pacote da tarefa** (*Lê*); spec por `spec §` (`grep -n "^## \|^### " specs/condessa-pet/spec.md`).
   Siga `specs/DECISOES-2026-10-10.md` e `.git/regras-rodada.txt`.
2. **Orçamento planejado ≤ 60k**; teto 128k. Perto de **90k**: commit do verde e o resto em *Sobras*.
3. **Contratos primeiro:** protocolo (spec §2), `pet.toml` (§3), contrato do VRM (§4), `Saida` do
   cérebro (§5) e `JanelaPet` (§8.2) não mudam sem atualizar a spec no mesmo commit e anotar em *Sobras*.
4. **Só os arquivos do *Escreve*.** Precisou de outro? Pare e anote em *Sobras*.
5. **Arquivos grandes por trecho** (`grep -n` + `sed -n`): `hud/wired/portrait.py`,
   `hud/wired/reactions.py`, `hud/wired/reacoes/catalogo.py`, `hud/condessa_overlay.py`, `ayanami/retrato.py`,
   `specs/condessa-celular/spec.md`.
6. **Testes curtos:** `node --test tests/pet/*.mjs`; `uv run pytest -q -x tests/pet` (Qt `offscreen`,
   WebEngine e `JanelaPet` falsos; confira o código de saída); `uv run ruff check <seus arquivos>`.
   Host: também `/usr/bin/python3 -I -c "import …"` dos seus módulos (D12: roda no Python do sistema).
   Relógio e `rng` injetados; nada de `sleep` real > 50 ms; sem rede, sem tela real, sem Blender nos testes.
7. **Modelagem (B*)**: Blender **só** `~/.local/opt/blender-5.2.3/blender -b --factory-startup --python …`
   (nunca `/usr/bin/blender`, nada com `sudo`). Rede só para as URLs fixadas com sha256 no `comum.py`
   (VRM-base, add-on VRM). Saídas (`.blend`, `.vrm`, `.vrma`, texturas, renders) **só** em
   `~/.local/share/magi/condessa-pet/`; no repo vão scripts e `docs/condessa-pet/*.md`. Cada etapa termina
   gravando `renders/<etapa>-v<N>/folha.png` + `LEIAME.txt` e **para**: a etapa seguinte espera o F.
   As fichas de `concepts/condessa-pet/` (README) são a referência; abra só as da etapa.
8. **Proibições:** nada de arte/VRM/renders/segredos no repo; `qdbus`/`gdbus`/`dbus-send` para KWin
   ou KGlobalAccel; `ssh`/deploy no node 2; `uv sync`/`uv lock`; reiniciar `magi-core`/HUD; `git stash`,
   worktree, `--amend`, `rebase`, `push`. **Arquivos do HUD/tray do Pedro intocados** (`hud/alternar.py`,
   `hud/gamerhud-watch.py`, `hud/install.sh`, `hud/steam-mangohud.sh`, `hud/magi_tray.py`,
   `hud/system/autostart/*`, `tests/hud/*`) até ele commitar (gate da H3); `hud/condessa_overlay.py`,
   `hud/wired/*` e `hud/hud_bridge.py` só leitura/import.
9. **Uma tarefa = um commit** `<ID>: …` + `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`,
   sempre `git commit -m … -- <seus caminhos>`; no `tasks.md` só os seus hunks (`git add -p`).

Estimativa: `requirements.md` ~5k, `design.md` ~6k, `spec.md` ~9k (§2 ~1,2k, §3 ~1k, §4 ~0,8k, §5 ~1,5k,
§6–§7 ~1,2k, §8 ~1,2k, §9 ~1k, §10–§12 ~1k).

Formato: **Lê** · **Escreve** · **Depende de** · **Orçamento** · **Pronto** · **Paralelo**.

## Grafo

```
S spike ✔ ─────────────────────────────────────────────── H2 janela layer-shell ─┐
B1 base chibi (em curso) ── F.B1 ─┬─ B2 cabelo ── F.B2 ─┬─ B5 kigurumi ── F.B5 ─┐ │
                                  ├─ B3 rosto ─── F.B3 ─┤                       ├─ B6 montar+VRM ── F.B6 ─┐
                                  ├─ B4 roupa ─── F.B4 ─┘                       │                         │
                                  └─ B7 clipes ── F.B7 ─────────────────────────┘                         │
B0 verificador ───────────────────────────────────────────── B6                                           │
W1 página/motor ─┬─ W4 integração ─┬─ H3 instalar (gate HUD do Pedro) ──────────── F.P1 PC ──┐            │
W2 cérebro ──────┤                 │                                                          ├─ F.P3 ── D1
W3 rosto/roupa ──┘                 └─ A1 Android (+ A4.2 de condessa-celular, Y1) ── F.P2 ────┘
H1 host base ── H2 ─── H3          Y1 pacote Ayanami (+ P0.7 de ayanami-plataforma) ── A1, F.P2
                                   F.B6 ──────────────────────────────────────────── F.P1, F.P2
```

## Fase B — Modelo (Blender por script, renders para o Pedro)

- [x] **B1 Base chibi** *(em curso por agente separado, pedido do Pedro de 2026-10-29)* — Blender 5.2.3
  extraído em `~/.local/opt/blender-5.2.3/`, add-on VRM, VRM-base livre baixado com sha256, proporção
  chibi da ficha 04, renders. Registrada aqui para o grafo; segue o pedido dela. Ao terminar, confere
  com a spec §9 (nomes `comum.py`/`render.py`, `--saida`, folha) e anota diferenças em *Sobras*.
  - Lê: spec §4, §9; design §5; `concepts/condessa-pet/04-*`, `05-*`, README
  - Escreve: `tools/condessa_pet/blender/{comum.py,b1_base.py,render.py}`, `docs/condessa-pet/base.md`
  - Depende de: —
  - Pronto: `renders/b1-v<N>/folha.png` com a silhueta sobre a ficha 04; licença do base em `base.md` (R1.2).

- [ ] **B0 Verificador do VRM e testes dos scripts** — `verificar_vrm.py` (stdlib, lê o chunk JSON do
  GLB, spec §4), fixture `tests/pet/fixtures/minimo.vrm` (gerada por `tests/pet/gerar_minimo.py`, ≤ 8 KB),
  `test_verificar_vrm.py` e `test_blender_scripts.py` (CA-PET22: compila, `--saida`, sem caminhos fora).
  - Lê: spec §4, §9; `tools/condessa_pet/blender/comum.py` (só assinaturas)
  - Escreve: `tools/condessa_pet/blender/verificar_vrm.py`, `tests/pet/test_verificar_vrm.py`, `tests/pet/test_blender_scripts.py`, `tests/pet/gerar_minimo.py`, `tests/pet/fixtures/minimo.vrm`
  - Depende de: — (B1 só para o teste dos scripts; sem ela, o teste pula os ausentes)
  - Orçamento: ~35k
  - Pronto: CA-PET4, CA-PET22 verdes.
  - Paralelo: tudo da onda 1

- [ ] **B2 Cabelo** — `b2_cabelo.py`: franja reta, trança lateral, **maria-chiquinhas baixas e solto**
  (as duas, DP1), mechas azuis #4A7BD0 por baixo, castanho #3B2A24/#5A4036, 2 presilhas escuras;
  ossos de cabelo nomeados para SpringBone (`cabelo.*`); peça em `pecas/cabelo.blend`; folha com as 2 versões.
  - Lê: spec §4 (nós, springs), §9; design §5; `concepts/condessa-pet/01-*`, `04-*`, `05-*`; `comum.py`, `render.py`
  - Escreve: `tools/condessa_pet/blender/b2_cabelo.py`
  - Depende de: B1, F.B1
  - Orçamento: ~60k
  - Pronto: `renders/b2-v<N>/folha.png` (frente, 3/4, lado, costas × 2 versões); script reexecutável.
  - Paralelo: B3, B4, W4, H2

- [ ] **B3 Rosto e olhos** — `montar_olho.py` (Pillow: alinha íris 12, brilhos 13 sem a barra longa,
  cílios 14/15, fechado 16 → atlas 1024² com alfa); `b3_rosto.py`: malha de olho/pálpebra com
  *blendshapes* (aberto, semicerrado, quase fechado, fechado, feliz ^, piscadinha, surpresa), sobrancelhas
  (brava espelhada = triste), boca com `aa ih ou ee oh`, fechada, M/B/P de lábios fechados, sorriso com
  dentinho; olhos âmbar #C98A2E/#7A4A12; expressões custom da spec §4. Peça `pecas/rosto.blend`.
  - Lê: spec §4, §6 (nomes de expressão), §9; `concepts/condessa-pet/README.md`, `07-*`, `08-*`, `10-*`…`17-*`
  - Escreve: `tools/condessa_pet/blender/{b3_rosto.py,montar_olho.py}`, `tests/pet/test_montar_olho.py`
  - Depende de: B1, F.B1
  - Orçamento: ~60k
  - Pronto: CA-PET23 verde; folha com 14 expressões + 7 visemas em close.
  - Paralelo: B2, B4

- [ ] **B4 Roupa padrão** — `b4_roupa_padrao.py`: capa curta azul-escura #1E2A4A, vestido branco #F2F2F5,
  cinto, meias, botinhas (conceito C); pesos copiados do corpo; nós `roupa.padrao.*`; capa com ossos para
  SpringBone; `pecas/roupa_padrao.blend`.
  - Lê: spec §4, §9; `concepts/condessa-pet/01-*`, `04-*`, `05-*`
  - Escreve: `tools/condessa_pet/blender/b4_roupa_padrao.py`
  - Depende de: B1, F.B1
  - Orçamento: ~60k
  - Pronto: folha de 4 vistas + detalhe de capa e botas, sem a pele atravessando a roupa nas 4 vistas.
  - Paralelo: B2, B3

- [ ] **B5 Kigurumi de gato** — `b5_kigurumi.py`: macacão #1E2A4A com barriga creme #F4EADF, capuz
  levantado e abaixado (2 nós), orelhas, carinha dourada #D6C78F, cordão com estrela, rabo (SpringBone),
  pés de pata com unhas douradas, mangas cobrindo as mãos; maria-chiquinhas saindo pelos lados do capuz
  (usa o cabelo aprovado). `pecas/kigurumi.blend`.
  - Lê: spec §4, §7, §9; `concepts/condessa-pet/03-*`, `02-*` (opção B); `b2_cabelo.py` (só nomes dos nós)
  - Escreve: `tools/condessa_pet/blender/b5_kigurumi.py`
  - Depende de: F.B2 (cabelo escolhido)
  - Orçamento: ~60k
  - Pronto: folha com capuz levantado em 4 vistas, abaixado frente/costas, detalhes (pé, manga, rabo).
  - Paralelo: —

- [ ] **B6 Montagem e export VRM 1.0** — `b6_montar.py`: *append* das peças aprovadas, pesos (*data
  transfer*), SpringBones e colliders, expressões VRM (preset + custom), `lookAt`, meta com licença/autor
  do base, MToon, export `pacote/condessa.vrm`; gera `pacote/pet.toml` (spec §3) e `efeitos/*.png`
  (zz, notas, suor, brilho, puf, por script com Pillow); roda `verificar_vrm.py`. Copia os clipes da B7.
  - Lê: spec §3, §4, §9; design §5; os scripts B2–B5 (só nomes de nós e saídas)
  - Escreve: `tools/condessa_pet/blender/b6_montar.py`, `tools/condessa_pet/blender/efeitos.py`
  - Depende de: B0, F.B3, F.B4, F.B5, F.B7
  - Orçamento: ~60k
  - Pronto: CA-PET5 (verificador ok no real); folha das 2 roupas + `turntable.mp4` com springs; tamanhos dentro do RNF-P2.
  - Paralelo: —

- [ ] **B7 Clipes** — `b7_clipes.py`: os 15 clipes do `[clipes]` (idle, andar, sentar, pendurar,
  arrastada, cair, pousar, deitar, dormir, pensar, falar, acenar, espreguiçar, dança 1 e 2) por chaves
  nos ossos humanoides do esqueleto da B1, export `.vrma`; sem VRMA no add-on → plano do design R3 e *Sobras*.
  - Lê: spec §3 (`[clipes]`), §5 (o que cada lugar usa), §9; design §5
  - Escreve: `tools/condessa_pet/blender/b7_clipes.py`
  - Depende de: B1, F.B1
  - Orçamento: ~60k
  - Pronto: `renders/b7-v<N>/<clipe>-folha.png` (8 quadros) + `<clipe>.mp4` no corpo base; loops sem salto.
  - Paralelo: B2, B3, B4

## Fase W — Página three-vrm (`hud/pet/web/`)

- [ ] **W1 Página, motor e ponte** — `index.html`, `motor.js` (carrega VRM/VRMA e o `pet.toml` em JSON,
  mixer com *crossfade* 250 ms, expressões, springs, câmera ortográfica em px, canvas do tamanho da pose
  movido por CSS, fps alvo, projeção da caixa → `regiao` com 1×1 inicial), `ponte.js` (Qt `QWebChannel`,
  Android `condessaHost`, dev `?dev=1`), `efeitos.js`; vendor three 0.169.0 / three-vrm 3.1.0 /
  three-vrm-animation 3.1.0 por script com sha256 (como o `baixar.sh` do spike).
  - Lê: spec §1, §2, §3; design §2–§4; `spikes/condessa-pet/web/index.html`, `spikes/condessa-pet/baixar.sh`
  - Escreve: `hud/pet/web/{index.html,motor.js,ponte.js,efeitos.js}`, `hud/pet/web/baixar_vendor.sh`, `hud/pet/web/vendor/.gitignore` (ou o vendor, se o tamanho couber: decida e anote), `tests/pet/ponte.test.mjs`
  - Depende de: —
  - Orçamento: ~60k
  - Pronto: CA-PET2 verde; `?dev=1` com o VRM do spike abre num navegador local (o agente só confere carga sem erro via `node` nos puros; visual no F.P1).
  - Paralelo: W2, W3, H1, Y1, B0

- [ ] **W2 Cérebro** — `cerebro.js` puro (spec §5).
  - Lê: spec §2, §5; design §4; `hud/wired/overlay.py` (`grep -n "limiar_arraste" -A6`)
  - Escreve: `hud/pet/web/cerebro.js`, `tests/pet/cerebro.test.mjs`
  - Depende de: —
  - Orçamento: ~50k
  - Pronto: CA-PET6…CA-PET12 verdes.
  - Paralelo: W1, W3, H1

- [ ] **W3 Rosto e roupa** — `rosto.js` e `roupa.js` puros (spec §6, §7) + teste Python das constantes.
  - Lê: spec §3, §6, §7; `hud/wired/portrait.py` (`grep -n "MOUTH_LEVELS\|MOUTH_HOLD\|SHAPES_DEFAULT\|BLINK"`); `hud/wired/reacoes/contratos.py` (`Passo`, `EFEITO`)
  - Escreve: `hud/pet/web/{rosto.js,roupa.js}`, `tests/pet/rosto.test.mjs`, `tests/pet/roupa.test.mjs`, `tests/pet/test_rosto_constantes.py`
  - Depende de: —
  - Orçamento: ~50k
  - Pronto: CA-PET13…CA-PET17 verdes.
  - Paralelo: W1, W2, H1

- [ ] **W4 Integração na página** — liga cérebro/rosto/roupa ao motor: clipes por lugar, posição/escala/
  virada, expressões somadas (estado + reação + boca + piscada), visibilidade das roupas e "puf", efeitos
  presos à cabeça, olhar, `clique`/`menu`/arrasto pelos eventos de ponteiro, modo `celular`.
  - Lê: spec §2, §5–§7; design §4; assinaturas de `motor.js`, `cerebro.js`, `rosto.js`, `roupa.js`
  - Escreve: `hud/pet/web/{app.js,index.html}`, `tests/pet/app.test.mjs` (motor falso)
  - Depende de: W1, W2, W3
  - Orçamento: ~55k
  - Pronto: `app.test.mjs` verde (sequência de eventos → chamadas no motor falso); `node --test tests/pet` verde.
  - Paralelo: B2–B4, H2

## Fase H — Host do PC

- [ ] **H1 Host base** — `hud/pet/{config.py,ponte.py,pacote.py,servidor.py}`: config (spec §8.1),
  tradução `HudBridge` → mensagens (§2), `pet.toml` → JSON validado (§3), `http.server` 127.0.0.1:0 com
  2 raízes só leitura (DSC5); checagem de dependências do sistema (código 4, RNF-P7).
  - Lê: spec §2, §3, §8.1; design §1, §3; `hud/hud_bridge.py` (`grep -n "Signal(\|def "`), `hud/wired/overlay.py` (`grep -n "class Config" -A40`)
  - Escreve: `hud/pet/__init__.py`, `hud/pet/{config.py,ponte.py,pacote.py,servidor.py}`, `tests/pet/test_ponte_host.py`, `tests/pet/test_pacote.py`, `tests/pet/test_config_pet.py`, `tests/pet/test_servidor.py`
  - Depende de: —
  - Orçamento: ~55k
  - Pronto: CA-PET1, CA-PET3, CA-PET21 verdes; servidor recusa `..` e só escuta em 127.0.0.1; módulos importam no `/usr/bin/python3 -I`.
  - Paralelo: W1–W3, Y1

- [ ] **H2 Janela layer-shell e processo** — `hud/pet/janela.py` (`JanelaPet`, `escolher_tela`,
  `JanelaLayerShell`), `janela.qml` (do spike, `exclusionZone: 0`, `ScreenFromQWindow`), `hud/condessa_pet.py`
  (main: trava compartilhada, `HudBridge`, `Reactor` + `DETECTORES_OVERLAY` 1 Hz, `decidir_lugar`/
  `jogo_aberto`/`hud_aberto` 5 s, `relogio`, `QWebChannel`, menu, códigos 2/3/4, `screenAdded/Removed`).
  - Lê: spec §2, §8; design §3; `spikes/condessa-pet/pet_spike.py`, `spikes/condessa-pet/RESULTADO.md`; `hud/condessa_overlay.py` (`grep -n "def \|travar\|reactor\|LUGAR_MS\|LACO_MS"` + trechos)
  - Escreve: `hud/pet/janela.py`, `hud/pet/janela.qml`, `hud/condessa_pet.py`, `tests/pet/test_janela.py`, `tests/pet/test_condessa_pet.py`
  - Depende de: H1, W1
  - Orçamento: ~60k
  - Pronto: CA-PET18…CA-PET20 verdes (Qt `offscreen`, janela/página falsas; o QML só é carregado no F.P1).
  - Paralelo: W4, B2–B4

- [ ] **H3 Instalação e convivência com o overlay** — lançador `magi-pet` (`/usr/bin/python3 hud/condessa_pet.py`,
  código 3 → abre o overlay 2D), autostart, `[pet] ligado`, item no menu do tray ("Pet ↔ Overlay"), seção no
  `hud/README.md`. **Gate:** só depois que o Pedro commitar as mudanças dele do HUD/tray.
  - Lê: design §3 (coexistência); spec §8.1; `hud/install.sh` (`grep -n "overlay\|autostart"`), `hud/magi_tray.py` (`grep -n "def \|overlay"`)
  - Escreve: `hud/install.sh` (só o bloco do pet), `hud/system/autostart/condessa-pet.desktop`, `hud/magi_tray.py` (só o item), `hud/README.md` (só a seção), `tests/hud/test_pet_install.py`
  - Depende de: H2, W4, F.B6, commit do Pedro no HUD/tray
  - Orçamento: ~45k
  - Pronto: teste de instalação verde (diretórios temporários); `tests/hud` verde.
  - Paralelo: A1

## Fase Y — Pacote na Ayanami

- [ ] **Y1 Pet no `/v1/retrato`** — spec §10: tar com `pet/` (validação), `pet.zip` + manifesto no job,
  `GET /v1/retrato/pet`, `/versao.pet`, linha no `ESCOPO_DE_ROTA`; `magi/elo/retrato.py` inclui
  `~/.local/share/magi/condessa-pet/pacote/` como `pet/`.
  - Lê: spec §3, §10; `specs/condessa-celular/spec.md` §9.3 (por trecho); `ayanami/retrato.py` (`grep -n "def \|PERMITIDOS\|ORDEM"`), `ayanami/api/retrato.py`, `ayanami/api/auth.py` (`grep -n retrato`), `magi/elo/retrato.py` (`PASTAS`)
  - Escreve: `ayanami/retrato.py` (validação `pet/` e `pet.zip`), `ayanami/api/retrato.py` (rota nova e `/versao`), `ayanami/api/auth.py` (só a linha da rota), `magi/elo/retrato.py` (só `pet/`), `tests/ayanami/test_retrato_pet.py`, `tests/elo/test_retrato_pet.py`
  - Depende de: P0.7 (poda de `specs/ayanami-plataforma/`, mexe em `auth.py`) no `main`
  - Orçamento: ~55k
  - Pronto: CA-PET25, CA-PET26 verdes; `tests/ayanami` e `tests/elo` verdes; pacotes 2D iguais.
  - Paralelo: W1–W3, H1

## Fase A — Android (ajuste à tela A de `specs/condessa-celular/`)

- [ ] **A1 Pet 3D na tela A** — spec §11: `PetCache`, `PontePetAndroid`, `PetWebView`, `RetratoArea`
  (3D ou `Pintor`), `assets.srcDir` no Gradle do `:retrato`; uma linha em *Sobras* do
  `specs/condessa-celular/tasks.md` apontando para esta tarefa (o SDD de lá não é reescrito).
  - Lê: spec §2, §11; design §7; `specs/condessa-celular/spec.md` §2 (`RetratoFonte`), §3.2, §4.2 por trecho; `android/retrato/.../RetratoCache.kt` e `Pintor.kt` (assinaturas)
  - Escreve: `android/retrato/src/main/**/pet/*`, `android/retrato/src/test/**/pet/*`, `android/retrato/build.gradle.kts` (só `assets.srcDir`), a tela A só na troca `Pintor` → `RetratoArea`, `specs/condessa-celular/tasks.md` (só a linha em *Sobras*)
  - Depende de: A4.2 (condessa-celular), Y1, W4
  - Orçamento: ~60k
  - Pronto: CA-PET27…CA-PET29 verdes; `./gradlew --offline -q :retrato:testDebugUnitTest` verde.
  - Paralelo: H3

## Fase F — Precisa do Pedro

Em cada **F.B*n***, o Pedro abre `~/.local/share/magi/condessa-pet/renders/<etapa>-v<N>/folha.png` e responde:
**aprova** · **ajusta** (o que mudar; o agente da etapa gera `v<N+1>` com o mesmo script) · **volta aos
conceitos** (ele gera conceito novo no GPT, o README de `concepts/condessa-pet/` é atualizado e a etapa
reabre). O agente só anota a resposta e a versão aprovada em `docs/condessa-pet/aprovacoes.md`.

- [ ] **F.B1 Proporção e corpo base** — silhueta chibi sobre a ficha 04. Libera B2, B3, B4, B7.
- [ ] **F.B2 Cabelo** — escolhe **DP1** (maria-chiquinhas ou solto) e aprova franja/trança/mechas. Libera B5.
- [ ] **F.B3 Rosto e olhos** — olho Kana, pálpebras, sobrancelhas, bocas; pode retocar o atlas no Krita.
- [ ] **F.B4 Roupa padrão** — capa, vestido, botas.
- [ ] **F.B5 Kigurumi** — capuz, rabo, pés; maria-chiquinhas saindo do capuz.
- [ ] **F.B7 Clipes** — os 15 clipes no corpo base (dança e pendurar com atenção).
- [ ] **F.B6 Modelo montado** — 2 roupas, *turntable* com springs e os clipes no modelo final (página
  em `?dev=1` com o `condessa.vrm`). CA-PET5, CA-PET24. O envio à Ayanami fica no F.P2 (quem roda é o Pedro).
- [ ] **F.P1 Validação no PC** — Pedro instala (H3), liga o pet no monitor secundário; agente mede
  CA-PET30 (`ps`/`smem` da árvore do processo, 10 min por estado) e roda o roteiro CA-PET31 com ele;
  nota em `docs/spikes/condessa-pet-f1.md`. Depende de H3, F.B6.
- [ ] **F.P2 Celular** — Pedro envia o pacote (`magi ayanami retrato enviar`), atualiza o app; CA-PET32
  (bateria 10 min 3D × 2D). Depende de A1, Y1, F.B6. Nota em `docs/spikes/condessa-pet-f2.md`.
- [ ] **F.P3 Semana de uso** — nota do Pedro (incomoda? CPU? comportamento demais/de menos?), ajustes de
  pesos/intervalos no `pet.toml`/config. Depende de F.P1, F.P2.
- [ ] **D1 Documentação** — `docs/GUIA.md` (ligar o pet, trocar roupa, modo jogo, recaída 2D, refazer o
  modelo pelos scripts). Depende de F.P3. Orçamento ~25k.

## Cobertura dos critérios (CA-PET1..32)

| CA | Tarefa | CA | Tarefa |
| --- | --- | --- | --- |
| PET1, PET3, PET21 | H1 | PET13–PET17 | W3 |
| PET2 | W1 | PET18–PET20 | H2 |
| PET4, PET22 | B0 | PET23 | B3 |
| PET5 | B6 + F.B6 | PET24 | F.B1–F.B7 |
| PET6–PET12 | W2 | PET25, PET26 | Y1 |
| PET27–PET29 | A1 | PET30, PET31 | F.P1 |
| PET32 | F.P2 | (integração) | W4 (`app.test.mjs`) |

## Sobras

(agentes anotam aqui o que faltou no pacote ou ficou para depois)

- **B1 (2026-10-29):** base trocada pelo modelo chibi do Pedro ("Cute Anime Girl", fora do repo; ver
  `docs/condessa-pet/base.md`). Proporção já bate com a ficha 04 (silhueta na folha v3), sem ajuste de
  ossos. Ficou para depois: a pose de descanso do metarig é A (~25°), o VRM 1.0 pede T (B6 antes do
  export); `spine.005` fica como osso intermediário entre `neck` e `head`; as pernas do base são um
  pouco mais grossas e mais juntas que as da ficha (meias/botas da B4 escondem); olhos rosa e couro
  cabeludo do base ficam para B2/B3; não conferido se o add-on 4.10.2 exporta `.vrma` (B7). Pasta dos
  renders: `renders/b1-base-v<N>/` (o pacote dizia `b1-v<N>`). O add-on foi instalado primeiro em
  `~/.config/blender/5.2/extensions/user_default/vrm` (antes da regra do diretório portátil); essa
  pasta (criada por mim às 20:08) ficou lá: apagar à mão (`rm -rf ~/.config/blender`).

- **SDD (2026-10-29):** spike fechou a janela (D12, layer-shell) e o Pedro o monitor (D13, secundário);
  não há tarefa J1. Não conferidos aqui: se a B1 em curso usa os nomes `comum.py`/`render.py`/`--saida`
  da spec §9 (a B1 confere ao terminar); se o add-on VRM para Blender 5.2.3 exporta `.vrma` (B1/B7);
  se `exclusionZone: 0` + `ScreenFromQWindow` funcionam como o design supõe (H2/F.P1); se o núcleo já
  cala falas proativas em jogo (R2.5; H2 confere e anota). TV (DP5) sem app: fica para ideias-assistente #15.

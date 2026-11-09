# Tarefas — Ideias de assistente (vida prática, lazer, aprender, presença)

Implementa [requirements.md](requirements.md), [design.md](design.md) e [spec.md](spec.md), dentro do
aprovado em [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md) (**ele manda**, inclusive D2, D3 e D17 do
fim). Cada tarefa é feita por **um agente** com janela de **até 128k tokens** (teto duro), salvo as
marcadas **precisa do Pedro**. O orquestrador só lança uma tarefa quando todas as de *Depende de* estão
no `main`. Prefixo `I` (não colide com `A*`/`M*` do celular nem `P*` da plataforma): **I0** contratos,
**IN** núcleo, **IV** vida prática, **IL** lazer, **IA** aprender, **IP** presença, **IF** = precisa do
Pedro.

**Pré-requisitos:** plataforma **P0.7** (poda) no `main`; celular M1.1/M1.5/M1.6 e A6.1 (já no `main`).
Migrações daqui: **008–023** (spec §2, DSI1); 004–007 são da plataforma, 003 do celular.

**Dependências com outros SDDs (não duplicar, spec §15):** o que é do app (aba Compras, compartilhar,
sonda casa/fora, leitor de notificações, cofre/bandeja na gaveta, canal `alerta`, rosto no push,
widget, wallpaper) vira tarefa **no [condessa-celular](../condessa-celular/tasks.md)** (sugestão `A7.x`),
pedida pelo orquestrador quando a tarefa servidor daqui estiver no `main`; o que é de bom dia, diário,
aula, pesquisa e e-mail é emenda pedida à [ayanami-plataforma](../ayanami-plataforma/tasks.md); a roupa
por estado é do [condessa-pet](../condessa-pet/). Aqui fica só o lado servidor/PC e o contrato.

**Ondas** (cada onda roda junta; a seguinte começa quando a anterior está no `main`; ordem por valor,
design §9):
**1** I0.1 contratos · IF.1, IF.5 *Pedro* · **2** IN1.1 porteiro, IN1.2 sinais do PC · IF.12 (S6) ·
**3** IV1.1 clima/INMET · **4** IV2.1 desejos, IL1.1 radar Steam (**no `main` até 20/11**, Black Friday
27/11) · **5** IN2.1 caixa, IN2.3 voz/HUD da caixa · **6** IN2.2 busca, IV3.1 compras · **7** IN3.1
gatilhos/casa-fora, IN3.2 "quando eu…" · IF.2 · **8** IV4.1 agenda/datas, IP1.1 foco, IP1.2 rosto ·
IF.4 · **9** IV4.2 domingo, IP1.3 voz com humor, IL2.1 progresso, IL2.2 onde assistir/anti-spoiler ·
IF.6, IF.7, IF.10 · **10** IA1.1 FSRS, IN4.1 leitor de documento · **11** IA1.2 aula com FSRS, IA2.1
"guarda isso", IV5.1 gastos, IV5.2 rastreio · IF.3 · **12** IP2.1 como foi + cofre, IL3.1 agenda de
lazer/onde parei, IL3.2 backlog/conquistas/grátis · **13** IA3.1 YouTube, IA3.2 ler junto, IA3.3 estudo,
IV6.1 pausas/sono/dormir · **14** IL4.1 assistindo, IP3.1 modo rua, IP4.1 widget · **15** IL5.1
retrospectiva · IF.8 · **16** IV7.1 Tuya (depois do IF.9) · IF.11 (2 semanas depois da onda 2) · IF.13.

**Fase IL6 (biblioteca de jogos, PC)** roda fora dessas ondas, nas suas próprias (J1–J3; ver a fase).

Android Auto (RP.10) **saiu** (D17, 2026-10-29): sem tarefa; ver *Sobras*.

## Regras para o agente

1. **Leia só o pacote da tarefa** (*Lê*): spec por `spec §`, design por `design §`, requisitos por
   `R*`/`D*`. Spec por trecho (`grep -n "^## \|^### " specs/ideias-assistente/spec.md`). Siga
   `specs/DECISOES-2026-10-10.md` e `.git/regras-rodada.txt`.
2. **Orçamento planejado ≤ 60k tokens**; teto duro 128k. Perto de **90k**: pare, commite o verde e anote
   o resto em *Sobras*.
3. **Contratos primeiro:** depois da I0.1 existem as seções de config, escopos, `ESCOPO_DE_ROTA`, routers
   stub 501, `EventoTipo`, `IntentId` e módulos MCP stub da spec. As tarefas preenchem sem mudar
   assinatura (mudou? atualize a spec no mesmo commit e anote em *Sobras*).
4. **Só os arquivos do *Escreve*.** Compartilhados — `ayanami/fila.py`, `ayanami/config.py`,
   `deploy/ayanami/ayanami.example.toml`, `deploy/ayanami/env.example`, `ayanami/api/auth.py`,
   `ayanami/api/app.py`, `ayanami/mcp_tools/{notas,listas,lazer,revisao}.py`,
   `ayanami/workers/noite_ideias.py` (depois da IV3.1), `ayanami/workers/bom_dia.py` (`LINHAS`),
   `magi/common/contracts.py`, `magi/elo/mensagens.py`, `magi/core/intents.yaml`,
   `magi/core/actions/ideias.py`, `tests/ayanami/test_fila.py`, `ayanami/frases.yaml` — só as **suas**
   linhas e `git add -p` dos seus hunks.
5. **Arquivos grandes por trecho** (`grep -n` + `sed -n`): `ayanami/mcp_server.py`, `ayanami/config.py`,
   `ayanami/push.py`, `ayanami/workers/agente.py`, `magi/common/contracts.py`, `magi/core/turn.py`,
   `magi/core/intents.yaml`, `hud/wired/main_screen.py`, `specs/ayanami-central/spec.md`.
6. **Testes curtos:** `uv run pytest -q -x tests/ayanami tests/elo` (ou os da tarefa; confira o código de
   saída) e `uv run ruff check <seus arquivos>`. Relógio, rng, HTTP (`httpx.MockTransport` + fixtures em
   `tests/ayanami/fixtures/ideias/`), `subprocess` (Tesseract, `pw-dump`, `spectacle`, yt-dlp), Kokoro e
   `llm-local` **sempre injetados**; nada de `sleep` real acima de 50 ms.
7. **Nada ao vivo:** sem rede real (Open-Meteo, INMET, ITAD, Steam, TMDB, AniList, Correios, lojas,
   YouTube, Last.fm), sem node 2, sem TV real, sem LLM pago. Postgres só o **`ayanami-pg-teste`**
   (`deploy/ayanami/pg-teste.sh estado/subir`, marca `pg`), **nunca** o `magi-pg` (54329) nem o
   `ayanami-pg` de produção.
8. **Proibições:**
   - **repo público**: nenhum segredo, chave, URL iCal, SteamID, CEP, endereço, IP, nome do tailnet,
     e-mail, código de rastreio real nem notificação real de banco em commit, teste, fixture ou *Sobras*;
     exemplos com `exemplo.invalid`, CEP `00000-000`, SteamID `0`;
   - **nada dos produtos do Pedro nem do node 1** (MultiVideos, wedding, gold-crm, Vercel): nenhuma
     fonte, tool ou dado; nada que dirija Claude Code ou terminal por dentro da Condessa;
   - **nada de `ssh`, `scp`, `docker compose up/down`, `systemctl`, deploy real**; não reinicie o
     `magi-core` (produção) nem o HUD;
   - **sem `uv sync`/`uv lock`**: dependência nova (`trafilatura`, `icalendar`, `py-fsrs`,
     `howlongtobeatpy`, `youtube-transcript-api`, `pypdfium2`, `tinytuya`) → teste pula com
     `importorskip` e anote em *Sobras*;
   - nada de `qdbus`/`gdbus`/`dbus-send` para KGlobalAccel/KWin (atalho só por arquivo `.desktop`); nada
     de keylogger (só contagem de eventos);
   - **arquivos do HUD/tray do Pedro intocados** (`hud/alternar.py`, `hud/gamerhud-watch.py`,
     `hud/install.sh`, `hud/steam-mangohud.sh`, `hud/magi_tray.py`, `hud/system/autostart/*`, `tests/hud/*`);
   - `android/`, `ayanami/api/app_android.py`, `ayanami/api/retrato.py`, `spikes/condessa-pet/`: só leitura;
   - nada de `docker rm`, `DROP`/`TRUNCATE` fora do banco de teste; nada de `git stash`, worktree,
     `--amend`, `rebase`, `push`.
9. **Uma tarefa = um commit** no `main`: `git commit -m "<ID>: …" -- <seus caminhos>` (nunca `git commit`
   puro), linha final `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; confira `git diff --cached`.
10. **Não quebre o que existe:** `tests/ayanami`, `tests/elo`, `tests/core` verdes; tools antigas do MCP e
    da plataforma não mudam de nome nem de escopo; o monitor A4 de texto livre segue igual.

Estimativa: 1k tokens ≈ 3,5 KB de português ou 4 KB de código. Tamanhos: `requirements.md` ~10k,
`design.md` ~5k, `spec.md` ~12k (por §: ~0,5–1,5k).

Formato: **Lê** · **Escreve** · **Depende de** · **Orçamento** · **Pronto** · **Paralelo**.

## Grafo

```
plataforma P0.7 ── I0.1 contratos ─┬─ IN1.1 porteiro ─┬─ IN1.2 sinais PC ──────────── IF.12 (S6) · IF.11 (2 sem.)
                                   │                  ├─ IV1.1 clima/INMET (+IF.1)
                                   │                  ├─ IV2.1 desejos ─┬─ IV2.2 preços no PC (se S2)
                                   │                  ├─ IL1.1 radar Steam (+IF.5)
                                   │                  ├─ IN3.1 gatilhos/casa ── IN3.2 "quando eu" ── IL4.1, IP3.1
                                   │                  ├─ IV4.1 agenda/datas ── IV4.2 domingo
                                   │                  ├─ IP1.1 foco · IP1.2 rosto · IP1.3 voz (+IF.10)
                                   │                  └─ IV6.1 pausas/sono · IP4.1 widget
                                   ├─ IN2.1 caixa ─┬─ IN2.2 busca ── IA3.3 estudo (+ plataforma P3.6)
                                   │               ├─ IN2.3 voz/HUD
                                   │               ├─ IV3.1 compras (cria noite.ideias) ─┬─ IV5.1 gastos (+IF.3)
                                   │               ├─ IN4.1 leitor ── IA2.1 guarda tela  ├─ IP2.1 como foi/cofre (+P3.3)
                                   │               └─ IA1.1 FSRS ── IA1.2 aula (+P3.5)   ├─ IA3.1 YouTube
                                   │                              └─ IA3.2 ler junto     └─ IL5.1 retrospectiva (+IF.8)
                                   ├─ IL2.1 progresso (+IF.7) ─┬─ IL3.1 lazer/onde parei ── IL3.2 backlog/grátis
                                   │  IL2.2 onde assistir (+IF.6)┘
                                   └─ IV5.2 rastreio (+ plataforma P2.5 para o regex do e-mail)
IF.9 Tuya ── IV7.1 · tudo ── IF.13 validação
```

## Fase I0 — Contratos

- [x] **I0.1 Contratos** — config §1 (seções e padrões, segredos no `env.example` vazios); escopos
  `sinais`, `pessoal-escrever`, `gastos` em `ESCOPOS_PADRAO` e todas as linhas de `ESCOPO_DE_ROTA` da
  §3; routers stub 501 (`sinais`, `presenca`, `notas`, `compras`, `gastos`, `cofre`, `datas`) em
  `ROTEADORES`; `EventoTipo` da §3; módulos MCP stub `notas`, `listas`, `lazer`, `revisao` com `TOOLS`
  da §4 em `MODULOS`; `IntentId` da §13 (sem frases).
  - Lê: spec §1, §3, §4, §13 (só a coluna Intent), DSI2–DSI4, DSI11; `ayanami/api/auth.py` (`ESCOPOS_PADRAO`, `ESCOPO_DE_ROTA`), `ayanami/api/app.py` (`ROTEADORES`), `ayanami/mcp_tools/__init__.py`, `ayanami/mcp_tools/_base.py`, `magi/elo/mensagens.py` (`EventoTipo`), `magi/common/contracts.py` (`grep -n "class IntentId" -A80`)
  - Escreve: `ayanami/config.py` (só as seções novas), `deploy/ayanami/ayanami.example.toml`, `deploy/ayanami/env.example`, `ayanami/api/auth.py`, `ayanami/api/app.py`, `ayanami/api/{sinais,presenca,notas,compras,gastos,cofre,datas}.py` (stubs), `ayanami/mcp_tools/{__init__,notas,listas,lazer,revisao}.py`, `magi/elo/mensagens.py`, `magi/common/contracts.py` (só `IntentId`), `tests/ayanami/test_config_ideias.py`, `tests/ayanami/test_rotas_ideias.py`, `tests/ayanami/test_mcp_escopos.py` (seus casos), `tests/elo/test_mensagens.py` (seus casos)
  - Depende de: plataforma P0.7
  - Orçamento: ~50k
  - Pronto: CA-I1, CA-I4 (com stubs), CA-I6, CA-I7, CA-I8 verdes; `tests/ayanami`, `tests/elo`, `tests/core` verdes.
  - Paralelo: IF.1, IF.5

## Fase IN — Núcleo

- [ ] **IN1.1 Porteiro e presença (servidor)** — migração `008_porteiro.sql`; `ayanami/porteiro.py`
  (`entregar`, `decidir`, `mudar_estado`, regras 1–7 da §6); `POST /v1/sinais` (validação, guarda
  `Sinais`, sem casamento de gatilhos ainda), `GET /v1/presenca`; jobs `porteiro.varrer`, `ideias.reter`;
  push com `Urgency` por DSI6; SSE `presenca.estado`, `porteiro.entregar`, `porteiro.bandeja`.
  - Lê: spec §2 (linha 008 e retenção), §3 (sinais/presença), §5 (duas linhas), §6, DSI5–DSI6; design §4.5; RN.5, D11; `ayanami/push.py` (`grep -n "def "`), `ayanami/eventos.py`, `ayanami/fila.py` (`Def`)
  - Escreve: `ayanami/migrations/008_porteiro.sql`, `ayanami/porteiro.py`, `ayanami/api/sinais.py`, `ayanami/api/presenca.py`, `ayanami/workers/porteiro.py`, `ayanami/fila.py` (suas linhas), `tests/ayanami/test_porteiro.py`, `tests/ayanami/test_sinais.py`, `tests/ayanami/test_fila.py` (seus casos), `tests/ayanami/test_migrar.py` (seus casos)
  - Depende de: I0.1
  - Orçamento: ~60k
  - Pronto: CA-I2 (008), CA-I3 (porteiro_log), CA-I5, CA-I9 (suas linhas), CA-I11, CA-I12, CA-I13, CA-I15.
  - Paralelo: IN1.2

- [ ] **IN1.2 Sinais e entrega no PC** — `magi/elo/sinais.py` (PipeWire por `pw-dump`, `Inhibited` das
  notificações, contagem de teclas, janela, partida/loading das reações; só transições, debounce 2 s →
  `POST /v1/sinais`); consumidor do SSE `porteiro.entregar` → `ProactiveSink.deliver`, com checagem final
  (mic/call) e `POST /v1/porteiro/{id}/adiada` se recusar; liga no serviço do elo.
  - Lê: spec §3 (tipos de sinal), §6 (parágrafo do PC), DSI5; `magi/core/proactive/sink.py` (docstring + `deliver`), `magi/elo/` (`grep -n "def \|class " magi/elo/cliente*.py`), `magi/core/game_context.py` (`grep -n "def "`)
  - Escreve: `magi/elo/sinais.py`, `magi/elo/porteiro_pc.py`, `ayanami/api/presenca.py` (só a rota `adiada`), `tests/elo/test_sinais.py`, `tests/elo/test_porteiro_pc.py`
  - Depende de: I0.1
  - Orçamento: ~55k
  - Pronto: CA-I14; entrega recusada com mic ocupado volta como `adiada` (teste); `tests/core` verde.
  - Paralelo: IN1.1

- [ ] **IN2.1 Caixa de entrada (servidor)** — migração `012_notas.sql`; `ayanami/notas.py`
  (`pasta_por_regra`, original cifrado AES-GCM, teto D14); `POST/DELETE /v1/notas`; `notas.processar`
  (trafilatura com redator e envelope, defer de `docs.ocr` só se a IN4.1 estiver no `main`, senão marca
  `pronta` sem texto); embedding pelo worker existente; tool `nota_criar`; SSE `nota.pronta`.
  - Lê: spec §2 (012), §3 (notas), §4 (`nota_criar`), §7 (1º parágrafo), DSI8; RN.1, D14; `ayanami/redator.py` (`grep -n "def "`), `ayanami/workers/embeddings.py` (`grep -n "def "`)
  - Escreve: `ayanami/migrations/012_notas.sql`, `ayanami/notas.py`, `ayanami/api/notas.py`, `ayanami/workers/notas.py`, `ayanami/mcp_tools/notas.py` (`nota_criar`), `ayanami/fila.py` (sua linha), `tests/ayanami/test_notas.py`, `tests/ayanami/fixtures/ideias/paginas/`
  - Depende de: I0.1
  - Orçamento: ~55k
  - Pronto: CA-I2 (012), CA-I16, CA-I17.
  - Paralelo: IN2.3

- [ ] **IN2.2 Busca híbrida** — `ayanami/busca.py` (datas relativas, RRF k=60, fontes por
  `to_regclass`), `GET /v1/notas`, tool `memoria_buscar`.
  - Lê: spec §3 (`GET /v1/notas`), §4 (`memoria_buscar`), §7 (2º parágrafo), DSI10; design §4.2; RN.2
  - Escreve: `ayanami/busca.py`, `ayanami/api/notas.py` (só o GET), `ayanami/mcp_tools/notas.py` (`memoria_buscar`), `tests/ayanami/test_busca.py`, `tests/ayanami/fixtures/ideias/busca.json`
  - Depende de: IN2.1
  - Orçamento: ~45k
  - Pronto: CA-I18.
  - Paralelo: IV3.1

- [ ] **IN2.3 Caixa e busca pela voz e no HUD** — frases de `nota.criar` e `memoria.buscar` (§13);
  `magi/core/actions/ideias.py` (cria o arquivo: cliente `/v1/notas`; "guarda o que eu copiei" lê o
  clipboard via `wl-paste` injetado); lista da busca no HUD wired (§14); "resume o que tem" chama o
  modelo do turno com os 3 trechos no envelope.
  - Lê: spec §3 (notas), §13, §14 (lista da busca); `magi/core/intents.yaml` (cabeçalho + 1 intent), `magi/core/actions/__init__.py`, `hud/wired/` (`grep -n "class .*Screen" -r hud/wired`)
  - Escreve: `magi/core/intents.yaml` (suas frases), `magi/core/actions/ideias.py`, `hud/wired/busca.py`, `tests/core/test_intents_ideias.py`, `tests/core/test_acoes_ideias.py`
  - Depende de: I0.1 (rota pelo contrato; testa com Ayanami falsa)
  - Orçamento: ~50k
  - Pronto: CA-I48 (as suas intents); HUD renderiza a lista com dados falsos (teste de widget sem tela real).
  - Paralelo: IN2.1

- [ ] **IN3.1 Gatilhos, casa/fora, chegada e saída** — migração `014_gatilhos.sql`;
  `ayanami/gatilhos.py` (`casar`, histerese casa/fora), `POST /v1/sinais` passa a casar; tool
  `gatilho_criar`; saída única (RV.9) e chegada (RP.5) pela §9.10.
  - Lê: spec §2 (014), §4 (`gatilho_criar`), §8 (1º parágrafo), §9.10; design §4.3–§4.4; RN.3, RN.4, RV.9, RP.5, D2 (decidido); `magi/casa/` (`grep -n "def estado\|class " -r magi/casa | head`)
  - Escreve: `ayanami/migrations/014_gatilhos.sql`, `ayanami/gatilhos.py`, `ayanami/saida_chegada.py`, `ayanami/api/sinais.py` (casamento), `ayanami/mcp_tools/notas.py` (`gatilho_criar`), `tests/ayanami/test_gatilhos.py`, `tests/ayanami/test_saida_chegada.py`
  - Depende de: IN1.1
  - Orçamento: ~55k
  - Pronto: CA-I2 (014), CA-I19, CA-I20, CA-I31.
  - Paralelo: IN3.2

- [ ] **IN3.2 "Quando eu…" e logind no PC** — `magi/core/gatilhos.py:entender`; intent `gatilho.criar`;
  `pc_acordou`/`pc_bloqueou` pelo logind (`Lock`/`Unlock` da sessão, leitura de sinal) em `magi/elo/sinais.py`.
  - Lê: spec §8 (2º parágrafo), §13; RN.3, RN.4; `magi/elo/sinais.py`
  - Escreve: `magi/core/gatilhos.py`, `magi/core/intents.yaml` (sua frase), `magi/core/actions/ideias.py` (sua ação), `magi/elo/sinais.py` (logind), `tests/core/test_gatilhos_frase.py`, `tests/elo/test_sinais.py` (seus casos)
  - Depende de: IN1.2, IN2.3
  - Orçamento: ~45k
  - Pronto: CA-I21; CA-I48 (sua intent).
  - Paralelo: IN3.1

- [ ] **IN4.1 Leitor de documento e foto de documento** — migração `018_documentos.sql`;
  `ayanami/documentos.py` (§9.3), job `docs.ocr`, resposta de boleto com "te lembro?" (`lembrete_criar`),
  garantia/nota → `datas` (se a IV4.1 estiver no `main`; senão *Sobras*); Tesseract `por` no
  `worker-lento` (Dockerfile: só a linha do pacote).
  - Lê: spec §2 (018), §5 (`docs.ocr`), §9.3; design §4.6; RN.6, RA.3, D14
  - Escreve: `ayanami/migrations/018_documentos.sql`, `ayanami/documentos.py`, `ayanami/workers/documentos.py`, `ayanami/workers/notas.py` (defer), `ayanami/fila.py` (sua linha), `deploy/ayanami/Dockerfile` (só a linha do `tesseract-ocr-por`), `tests/ayanami/test_documentos.py`, `tests/ayanami/fixtures/ideias/ocr/`
  - Depende de: IN2.1
  - Orçamento: ~55k
  - Pronto: CA-I2 (018), CA-I25.
  - Paralelo: IA1.1

## Fase IV — Vida prática

- [ ] **IV1.1 Clima e alertas do INMET** — migração `009_clima.sql`; `ayanami/workers/clima.py`
  (Open-Meteo, INMET com ponto-no-polígono), `linha()` do bom dia (DSI12), tool `clima_hoje`, push `alerta`.
  - Lê: spec §2 (009), §5 (duas linhas), §9.1, DSI12; RV.1, D1, D11; `ayanami/workers/bom_dia.py` (`grep -n "LINHAS\|def "`, se existir)
  - Escreve: `ayanami/migrations/009_clima.sql`, `ayanami/workers/clima.py`, `ayanami/mcp_tools/listas.py` (`clima_hoje`), `ayanami/fila.py` (suas linhas), `ayanami/workers/bom_dia.py` (só registrar em `LINHAS`, se a P3.1 estiver no `main`), `tests/ayanami/test_clima.py`, `tests/ayanami/fixtures/ideias/clima/`
  - Depende de: IN1.1
  - Orçamento: ~50k
  - Pronto: CA-I2 (009), CA-I22, CA-I23.
  - Paralelo: IF.1

- [ ] **IV2.1 Desejos com preço-alvo** — migração `010_desejos.sql`; `ayanami/workers/desejos.py`
  (`ler_preco`, regras de aviso, falso desconto); desvio `params.tipo=preco` no `monitor.passo` (DSI9);
  tools `desejos_ver`, `desejo_criar`; frase "quero esse X até R$ N" e "me avisa quando voltar ao estoque".
  - Lê: spec §2 (010), §4 (desejos), §9.4, DSI9; RV.3, D19; `ayanami/workers/agente.py` (linhas 1–30 e `grep -n "def monitor" -A40`)
  - Escreve: `ayanami/migrations/010_desejos.sql`, `ayanami/workers/desejos.py`, `ayanami/workers/agente.py` (só o desvio), `ayanami/mcp_tools/listas.py` (desejos), `magi/core/intents.yaml` + `magi/core/actions/ideias.py` (suas), `tests/ayanami/test_desejos.py`, `tests/ayanami/fixtures/ideias/lojas/`
  - Depende de: IN1.1
  - Orçamento: ~55k
  - Pronto: CA-I2 (010), CA-I26; testes antigos do monitor verdes.
  - Paralelo: IL1.1

- [ ] **IV2.2 Preços lidos pelo PC (só se o S2 pedir, D19 b)** — `magi/elo/precos_pc.py` lê as lojas de
  `lojas_no_pc` e manda o preço à Ayanami (`fonte=pc`).
  - Lê: spec §9.4; `docs/spikes/ideias-s2.md`
  - Escreve: `magi/elo/precos_pc.py`, `ayanami/workers/desejos.py` (receber `pc`), `tests/elo/test_precos_pc.py`
  - Depende de: IV2.1, IF.5
  - Orçamento: ~35k
  - Pronto: loja de `lojas_no_pc` nunca é lida do node 2 (teste); CA-I26 verde.
  - Paralelo: qualquer

- [ ] **IV3.1 Lista de compras e `noite.ideias`** — migração `013_compras.sql`; `GET /v1/compras`,
  `POST /v1/compras/sincronizar` (§9.2), `compras.ritmo`; cria `ayanami/workers/noite_ideias.py` (§5.1,
  checkpoint, 09:55 UTC, A/B) com a etapa `compras_normalizar`; tools `compras_*`; intents `compras.*`.
  - Lê: spec §2 (013), §3 (compras), §4, §5 + §5.1, §9.2, §13; design §6; RV.2; plataforma spec §7 (`ceder`) e §10 (`tarefas_aprovadas`)
  - Escreve: `ayanami/migrations/013_compras.sql`, `ayanami/compras.py`, `ayanami/api/compras.py`, `ayanami/workers/noite_ideias.py`, `ayanami/workers/compras.py`, `ayanami/mcp_tools/listas.py` (compras), `ayanami/fila.py` (suas linhas), `magi/core/intents.yaml` + `magi/core/actions/ideias.py` (suas), `tests/ayanami/test_compras.py`, `tests/ayanami/test_noite_ideias.py`
  - Depende de: IN2.1, plataforma P2.3
  - Orçamento: ~60k
  - Pronto: CA-I2 (013), CA-I9, CA-I10, CA-I24. Pedido ao celular: aba Compras offline.
  - Paralelo: IN2.2

- [ ] **IV4.1 Agenda iCal, datas, feriados, validades, manutenção, garantias** — migração
  `015_datas.sql`; `ayanami/workers/agenda.py` (iCal, aviso 1 h), `ayanami/datas.py` (feriados BrasilAPI
  + `feriados_uf.toml` de exemplo, ponte, validades, `final_placa.toml`, manutenção "fiz"); `GET
  /v1/datas`; tool `agenda_ver`; intents `agenda.ver`, `manutencao.feita`; `linha()` do bom dia.
  - Lê: spec §2 (015), §3 (datas), §4 (`agenda_ver`), §5 (três linhas), §9.5; RV.4, RV.10, D1, D5
  - Escreve: `ayanami/migrations/015_datas.sql`, `ayanami/datas.py`, `ayanami/workers/agenda.py`, `ayanami/api/datas.py`, `ayanami/dados/{feriados_uf,final_placa}.toml`, `ayanami/mcp_tools/listas.py` (agenda), `ayanami/fila.py`, `ayanami/workers/bom_dia.py` (`LINHAS`), intents/ações suas, `tests/ayanami/test_agenda.py`, `tests/ayanami/test_datas.py`, `tests/ayanami/fixtures/ideias/ical/`
  - Depende de: IN1.1
  - Orçamento: ~60k
  - Pronto: CA-I2 (015), CA-I27.
  - Paralelo: IP1.1, IP1.2

- [ ] **IV4.2 Domingo em um minuto** — `domingo.semana` (§9.6): junta as `linha()` registradas, ≤ 700
  caracteres, Kokoro, entrega `resumo` canal `domingo`.
  - Lê: spec §5 (linha), §9.6, DSI12; RV.11
  - Escreve: `ayanami/workers/domingo.py`, `ayanami/fila.py` (sua linha), `tests/ayanami/test_domingo.py`
  - Depende de: IV4.1, plataforma P3.1
  - Orçamento: ~35k
  - Pronto: CA-I9 (linha); teste: sem nada a dizer → nada; com 3 fontes → texto ≤ 700 na ordem do molde.
  - Paralelo: onda 9

- [ ] **IV5.1 Gastos pelas notificações** — migração `019_gastos.sql`; `POST /v1/gastos`, `GET
  /v1/gastos/total`; categoria por `categorias.toml` + etapa `gastos_categorizar`; `gastos.mes`; intent
  `gastos.total` (regra local, nunca nuvem).
  - Lê: spec §2 (019), §3 (gastos), §5, §9.7, DSI4; RV.5, D4, RNF-I5
  - Escreve: `ayanami/migrations/019_gastos.sql`, `ayanami/gastos.py`, `ayanami/api/gastos.py`, `ayanami/dados/categorias.toml`, `ayanami/workers/noite_ideias.py` (sua etapa), `ayanami/fila.py`, intents/ações suas, `tests/ayanami/test_gastos.py`
  - Depende de: IV3.1
  - Orçamento: ~45k
  - Pronto: CA-I2 (019), CA-I28. Pedido ao celular: leitor de notificações (D3 aprovado) com regex do IF.3.
  - Paralelo: IV5.2

- [ ] **IV5.2 Rastreio de encomendas** — migração `020_encomendas.sql`; `ayanami/rastreio.py` (`Fonte`
  Correios do S4 + transportadoras), `rastreio.varrer`; tools `encomendas_*`; intent `encomendas.ver`;
  regex no `email.cabecalhos` (emenda à plataforma, só o hunk do regex) se a P2.5 estiver no `main`.
  - Lê: spec §2 (020), §4, §5, §9.8; RV.6, D20; `docs/spikes/ideias-s4.md` (se houver)
  - Escreve: `ayanami/migrations/020_encomendas.sql`, `ayanami/rastreio.py`, `ayanami/workers/rastreio.py`, `ayanami/mcp_tools/listas.py` (encomendas), `ayanami/fila.py`, `ayanami/workers/email.py` (só o regex), intents/ações suas, `tests/ayanami/test_rastreio.py`
  - Depende de: IN1.1 (+ plataforma P2.5 para o e-mail)
  - Orçamento: ~45k
  - Pronto: CA-I2 (020), CA-I29.
  - Paralelo: IV5.1

- [ ] **IV6.1 Pausas, água, sono e hora de dormir** — migração `022_sono.sql`; `magi/core/bem_estar.py`
  (§9.9) com intents `bem_estar.bebi`, `dormir.hoje_nao`; `sono.calcular` e `linha()` do bom dia.
  - Lê: spec §2 (022), §5, §9.9; RV.7, RV.8, RP.6; persona (tom do Conselho: `grep -n "pausa\|dormir" magi/core/phrases.yaml`)
  - Escreve: `ayanami/migrations/022_sono.sql`, `ayanami/workers/sono.py`, `magi/core/bem_estar.py`, `ayanami/fila.py`, `ayanami/workers/bom_dia.py` (`LINHAS`), intents/ações suas, `tests/ayanami/test_sono.py`, `tests/core/test_bem_estar.py`
  - Depende de: IN1.2
  - Orçamento: ~50k
  - Pronto: CA-I2 (022), CA-I30.
  - Paralelo: onda 13

- [ ] **IV7.1 Tomadas e luz Tuya** — `magi/casa/tuya.py` (tinytuya local, ao lado do `TvDriver`), cenas
  em `casa.toml`, "desliga tudo" = `danger`, aviso "ligado há muito" pelo porteiro.
  - Lê: spec §9.11; RV.12, D10; `magi/casa/` (`grep -n "class .*Driver" -r magi/casa`)
  - Escreve: `magi/casa/tuya.py`, `magi/casa/cenas.py`, `tests/casa/test_tuya.py`
  - Depende de: IF.9
  - Orçamento: ~45k
  - Pronto: com tinytuya falso: cena liga/desliga os certos; "desliga tudo" pede confirmação; nenhuma chamada de nuvem Tuya.
  - Paralelo: qualquer

## Fase IL — Lazer

- [ ] **IL1.1 Radar de promoção Steam** — migração `011_jogos_desejo.sql`; `ayanami/workers/steam_radar.py`
  (wishlist, ITAD BR em lotes, regras, véspera de liquidação por `liquidacoes_steam.toml`, lista local);
  tool `jogos_desejo_ver`; `linha()` do bom dia; frase "põe X na lista de jogos".
  - Lê: spec §2 (011), §4, §5 (`steam.radar`), §10 (1º item); RL.1, D6
  - Escreve: `ayanami/migrations/011_jogos_desejo.sql`, `ayanami/workers/steam_radar.py`, `ayanami/dados/liquidacoes_steam.toml`, `ayanami/mcp_tools/lazer.py` (sua tool), `ayanami/fila.py`, `ayanami/workers/bom_dia.py` (`LINHAS`), intents/ações suas, `tests/ayanami/test_steam_radar.py`, `tests/ayanami/fixtures/ideias/steam/`
  - Depende de: IN1.1
  - Orçamento: ~50k
  - Pronto: CA-I2 (011), CA-I32.
  - Paralelo: IV2.1

- [ ] **IL2.1 Progresso por voz** — migração `016_lazer.sql`; estende `magi/news/progress.py` (AniList
  `SaveMediaListEntry`, local `assistido`, sincroniza depois); tool `progresso_marcar`; intent
  `progresso.marcar`.
  - Lê: spec §2 (016), §4, §10 (3º item), §13; RL.3, D8; `magi/news/progress.py` (`grep -n "def "`)
  - Escreve: `ayanami/migrations/016_lazer.sql`, `magi/news/progress.py`, `ayanami/lazer.py`, `ayanami/mcp_tools/lazer.py` (sua tool), intents/ações suas, `tests/news/test_progress_ideias.py`, `tests/ayanami/test_lazer_progresso.py`
  - Depende de: I0.1
  - Orçamento: ~50k
  - Pronto: CA-I2 (016), CA-I34.
  - Paralelo: IL2.2

- [ ] **IL2.2 Onde assistir e anti-spoiler** — tool `onde_assistir` (TMDB BR, fonte JustWatch);
  `spoiler.py:filtrar_resposta` + janela de 3 semanas; intent `lazer.onde_assistir`.
  - Lê: spec §4 (`onde_assistir`), §10 (2º e 4º itens); RL.2, RL.7, D7; `magi/news/spoiler.py` (`grep -n "def "`)
  - Escreve: `ayanami/tmdb.py`, `ayanami/mcp_tools/lazer.py` (sua tool), `magi/news/spoiler.py`, intents/ações suas, `tests/ayanami/test_onde_assistir.py`, `tests/news/test_spoiler_ideias.py`, `tests/ayanami/fixtures/ideias/tmdb/`
  - Depende de: I0.1
  - Orçamento: ~50k
  - Pronto: CA-I33, CA-I35 (parte resposta).
  - Paralelo: IL2.1

- [ ] **IL3.1 Agenda de lazer e onde eu parei** — `lazer.semana` (AniList `airingSchedule`, TMDB
  `next_episode_to_air`, aviso de serviço assinado); tool `lazer_semana`, `onde_parei`; etapa
  `recap_jogo` no `noite.ideias`; `linha()` de quinta.
  - Lê: spec §4, §5, §5.1, §10 (5º item); RL.4, RL.5; `magi/core/steam_local.py` (`grep -n "def "`)
  - Escreve: `ayanami/workers/lazer.py`, `ayanami/mcp_tools/lazer.py` (suas), `ayanami/workers/noite_ideias.py` (sua etapa), `ayanami/fila.py`, `ayanami/workers/bom_dia.py` (`LINHAS`), intents/ações suas, `tests/ayanami/test_lazer_semana.py`
  - Depende de: IL2.1, IL2.2, IV3.1
  - Orçamento: ~55k
  - Pronto: CA-I35 (sinopse futura nunca sai), CA-I9 (linhas).
  - Paralelo: IL3.2, IP2.1

- [ ] **IL3.2 Backlog, conquistas e jogos grátis** — `lazer.hltb`, `lazer.conquistas`, `lazer.gratis`;
  tool `backlog`; fala de conquista no pós-batalha pelo porteiro.
  **Desde 2026-11-09 (D29):** a parte HLTB do RL.6 saiu para a IL6.3/IL6.6 (PC); aqui ficam conquistas e
  grátis, e a `backlog` passa a ler o `game_status` da IL6.2.
  - Lê: spec §4 (`backlog`), §5, §10 (5º item); RL.6, RL.9, RL.10; `magi/core/steam_tags.py` (`grep -n "def "`)
  - Escreve: `ayanami/workers/lazer_extra.py`, `ayanami/mcp_tools/lazer.py` (sua tool), `ayanami/fila.py`, intents/ações suas, `tests/ayanami/test_lazer_extra.py`
  - Depende de: IL3.1
  - Orçamento: ~45k
  - Pronto: CA-I36.
  - Paralelo: onda 12

- [ ] **IL4.1 Assistindo junto na TV** — `magi-casa` manda `tv(...)` (Roku ECP `query/media-player`,
  sessão Android TV); "vou ver o 8 de X" → `assistindo`; fim → pergunta "Marco o 8?" com confirmação.
  - Lê: spec §10 (7º item), §6; RL.8; `magi/casa/` (`grep -n "def \|class " -r magi/casa | head -40`)
  - Escreve: `magi/casa/tv_sessao.py`, `ayanami/porteiro.py` (só a regra de saída de `assistindo`), intents/ações suas, `tests/casa/test_tv_sessao.py`, `tests/ayanami/test_assistindo.py`
  - Depende de: IN3.2, IL2.1
  - Orçamento: ~45k
  - Pronto: CA-I37.
  - Paralelo: IP3.1

- [ ] **IL5.1 Retrospectiva do mês** — migração `023_retrospectiva.sql`; etapa `retrospectiva` (molde +
  Kokoro + Last.fm), card no HUD.
  - Lê: spec §2 (023), §5.1, §10 (último item), §14; RL.11, D9
  - Escreve: `ayanami/migrations/023_retrospectiva.sql`, `ayanami/workers/retrospectiva.py`, `ayanami/workers/noite_ideias.py` (sua etapa), `hud/wired/retrospectiva.py`, `tests/ayanami/test_retrospectiva.py`
  - Depende de: IL3.2, IF.8
  - Orçamento: ~45k
  - Pronto: CA-I2 (023), CA-I10 (etapa 6 só no dia 1); nada de trabalho no card (teste).
  - Paralelo: —

## Fase IL6 — Biblioteca de jogos (PC; brainstorm 5, aprovado em 2026-11-09)

Roda **à parte das ondas 1–16**: não depende do porteiro, da IL3.1 nem de rota `/v1`; só do `magi-core`.
Implementa RL.12–RL.21 e D21–D29 pela spec §17. Testes desta fase: `uv run pytest -q -x tests/games
tests/core tests/agent tests/memory` (confira o código de saída) e `uv run ruff check <seus arquivos>`.
Regras 1–10 acima valem, com estas trocas: fixtures em `tests/fixtures/games/` (VDF **gerado no teste**);
banco só com a marca `db` em schema temporário e `MAGI_DB_DSN=postgresql://ayanami:teste@127.0.0.1:54340/ayanami_teste` (o `ayanami-pg-teste`)
(nunca o `magi-pg` 54329); **nenhum id de conta Steam, SteamID ou caminho `/home/...` em código, teste ou
log**; sem `uv sync` (o `howlongtobeatpy` é import preguiçoso, DSJ7).

**Ondas da IL6:** **J1** IL6.0 · **J2** IL6.1, IL6.2, IL6.3, IL6.4, IL6.5 (paralelas) · **J3** IL6.6 ·
fechamento do orquestrador (dependência HLTB, suíte inteira, *Sobras*).

```
IL6.0 contratos ─┬─ IL6.1 biblioteca (appinfo v29, coleções, união) ─┐
                 ├─ IL6.2 repos, sessões e seed ──────────────────────┤
                 ├─ IL6.3 loja, ProtonDB, HLTB ───────────────────────┼─ IL6.6 serviço, tools, intents, montagem
                 ├─ IL6.4 pontuação e indicações ─────────────────────┤
                 └─ IL6.5 iniciativa (brecha, cota) ──────────────────┘
```

- [x] **IL6.0 Contratos da biblioteca de jogos** — `magi/games/__init__.py`, `magi/games/tipos.py` (todos os
  tipos e protocolos da §17.1), `magi/games/config.py` (`GamesConfig.de_raw`, §17.2), seção `[games]` no
  `config.example.toml`, `magi/memory/migrations/007_jogos.sql` (§17.3), `magi/games/seed.toml` (§17.5,
  lista completa do D28), `IntentId` novos (§17.9) e módulos stub com as assinaturas exatas das §17.4–17.9
  (`raise NotImplementedError`), para as tarefas paralelas preencherem sem conflito.
  - Lê: spec §17 inteira; D21–D29; `magi/core/steam_tags.py` e `magi/memory/migrations/006_*.sql` (padrão),
    `grep -n "class IntentId" -A5 magi/common/contracts.py`, `magi/memory/migrate.py` (cabeçalho)
  - Escreve: `magi/games/{__init__,tipos,config}.py`, stubs `magi/games/{appinfo,colecoes,biblioteca,sessoes,seed,protondb,loja,hltb,pontuacao,indicar,novos,iniciativa,servico}.py`, `magi/memory/game_status_repo.py` (stub), `magi/agent/tools/jogos.py` (stub), `magi/core/actions/jogos.py` (stub), `magi/games/seed.toml`, `magi/memory/migrations/007_jogos.sql`, `config.example.toml` (só `[games]`), `magi/common/contracts.py` (só os `IntentId`), `tests/games/__init__.py`, `tests/games/test_contratos.py` (tipos importam, config com padrões, migração aplica em schema temporário com marca `db`)
  - Depende de: —
  - Orçamento: ~35k
  - Pronto: `tests/games/test_contratos.py` e `tests/memory/test_migrate.py` verdes; `tests/core` verde.
  - Paralelo: —

- [x] **IL6.1 Biblioteca inteira** — `parse_binary_vdf(data, strings=None)` (DSJ4), `ler_appinfo` v29,
  `ler_colecoes`, `BibliotecaLocal` (união, recache por `mtime`, `achar`, queda sem `appinfo`).
  - Lê: spec §17.1, §17.4; RL.12, RL.13; `magi/core/steam_local.py`, `magi/core/catalog.py` (`grep -n "def "` e o `_score`), o pedido do Pedro (formato v29) está na §17.4
  - Escreve: `magi/core/steam_local.py` (só `parse_binary_vdf`), `magi/games/{appinfo,colecoes,biblioteca}.py`, `tests/games/test_appinfo.py`, `tests/games/test_biblioteca.py`, `tests/fixtures/games/` (construtor de VDF em `tests/games/vdf_fixture.py`)
  - Depende de: IL6.0
  - Orçamento: ~55k
  - Pronto: CA-I49, CA-I50; `tests/core/test_steam_local.py` segue verde.
  - Paralelo: IL6.2, IL6.3, IL6.4, IL6.5

- [x] **IL6.2 Repos, sessões e seed** — `Pg*`/`InMemory*` de status, sessões, iniciativa e indicações;
  `RegistroSessoes`; `aplicar_seed` e `pesos_tag`.
  - Lê: spec §17.1, §17.3, §17.5; RL.14, D23, D24, D28; `magi/memory/taste_repo.py` e `tests/memory/test_taste_repo.py` (padrão), `magi/memory/conn.py`
  - Escreve: `magi/memory/game_status_repo.py`, `magi/games/{sessoes,seed}.py`, `tests/memory/test_game_status_repo.py`, `tests/games/test_sessoes.py`, `tests/games/test_seed.py`
  - Depende de: IL6.0
  - Orçamento: ~50k
  - Pronto: CA-I51.
  - Paralelo: IL6.1, IL6.3, IL6.4, IL6.5

- [x] **IL6.3 Loja, ProtonDB e HLTB** — `SteamTags.aquecer`, `ProtonDb`, `LojaSteam` (info, buscar,
  preço BR), `HltbCache` com import preguiçoso.
  - Lê: spec §17.1, §17.6; RL.17, RL.18, RL.20, D27, D29; `magi/core/steam_tags.py`, `tests/core/test_game_context.py` (testes do `SteamTags` com `MockTransport`)
  - Escreve: `magi/core/steam_tags.py` (só `aquecer`), `magi/games/{protondb,loja,hltb}.py`, `tests/games/test_protondb.py`, `tests/games/test_loja.py`, `tests/games/test_hltb.py`, `tests/fixtures/games/http/`
  - Depende de: IL6.0
  - Orçamento: ~50k
  - Pronto: CA-I52; `tests/core/test_game_context.py` verde.
  - Paralelo: IL6.1, IL6.2, IL6.4, IL6.5

- [x] **IL6.4 Pontuação e indicações** — `favorito`, `ranking`, `parados`, `explicar`;
  `indicar_biblioteca`, `motivo`, `quanto_falta`, `cabe`; `montar_prompt` e `sugerir` (novos). Funções
  puras sobre os tipos da §17.1 (fakes de `FonteLoja`/`Pesquisa` no teste).
  - Lê: spec §17.1, §17.2, §17.7; RL.15–RL.20, RL.7 (só premissa); `magi/agent/tools/search.py` (`lookup`, `SearchResult`)
  - Escreve: `magi/games/{pontuacao,indicar,novos}.py`, `tests/games/test_pontuacao.py`, `tests/games/test_indicar.py`, `tests/games/test_novos.py`
  - Depende de: IL6.0
  - Orçamento: ~60k
  - Pronto: CA-I53, CA-I54, CA-I55.
  - Paralelo: IL6.1, IL6.2, IL6.3, IL6.5

- [x] **IL6.5 Iniciativa de jogo** — `IniciativaJogos` (brecha ao fechar e ao abrir a Steam, cota diária,
  pausa por jogo, pergunta de zerado com `FINAL_RE`, `ultimo`), com `ProactiveSink` falso.
  - Lê: spec §17.8; RL.21, D22, D26; `magi/core/proactive/sink.py` (docstring, `deliver`, `Offer`), `magi/core/proactive/music.py` (padrão de ouvinte do `GameWatcher`), `magi/core/game_context.py` (`GameEvent`, `RunningGame`)
  - Escreve: `magi/games/iniciativa.py`, `tests/games/test_iniciativa.py`
  - Depende de: IL6.0
  - Orçamento: ~45k
  - Pronto: CA-I56.
  - Paralelo: IL6.1, IL6.2, IL6.3, IL6.4

- [x] **IL6.6 Serviço, tools, intents e montagem** — `ServicoJogos` (§17.9), as 3 tools, ações e frases
  das intents, montagem no `assemble.py` (repos, seed, ouvintes, aquecimento, detecção da Steam aberta para
  o `on_steam_aberta`), teste de ponta a ponta com biblioteca de fixture.
  - Lê: spec §17.9 (e §17.1 para os tipos); RL.14, RL.19; `magi/agent/tools/steam.py`, `magi/agent/tools/memory.py` (`RememberTool`), `magi/core/actions/games.py` (padrão de handler), `magi/core/assemble.py` por trecho (`grep -n "SteamGameTool\|_game_watcher\|_wire_suggest\|open_postgres" magi/core/assemble.py`), `magi/core/intents.yaml` por trecho
  - Escreve: `magi/games/servico.py`, `magi/agent/tools/jogos.py`, `magi/core/actions/jogos.py`, `magi/core/intents.yaml` (só as frases da §17.9), `magi/core/assemble.py` (só a função `_wire_jogos` e a chamada dela), `tests/games/test_servico.py`, `tests/agent/test_jogos_tool.py`, `tests/core/test_intents_jogos.py`
  - Depende de: IL6.1, IL6.2, IL6.3, IL6.4, IL6.5
  - Orçamento: ~65k
  - Pronto: CA-I57, CA-I58; `tests/core` e `tests/agent` verdes; **não reiniciar o `magi-core` nem o HUD**.
  - Paralelo: —

## Fase IA — Aprender

- [ ] **IA1.1 Revisão espaçada FSRS** — migração `017_revisao.sql`; `ayanami/revisao.py` (py-fsrs, nota
  automática, teto 5/dia, `vencidos(n)`), oferta pelo porteiro, tools `revisao_*`, etapa `audio_cartoes`,
  cartão no HUD, intent `revisao.comecar`.
  - Lê: spec §2 (017), §4, §5.1, §11 (1º item), §14; RA.1, D12
  - Escreve: `ayanami/migrations/017_revisao.sql`, `ayanami/revisao.py`, `ayanami/mcp_tools/revisao.py`, `ayanami/workers/noite_ideias.py` (sua etapa), `hud/wired/revisao.py`, intents/ações suas, `tests/ayanami/test_revisao.py`
  - Depende de: IN2.1, IV3.1
  - Orçamento: ~55k
  - Pronto: CA-I2 (017), CA-I38.
  - Paralelo: IN4.1

- [ ] **IA1.2 Aula do dia usa o FSRS** — emenda de uma linha na plataforma (D12): o `noite.aula` pede
  `revisao.vencidos(n)` no lugar do SM-2; marcar a emenda no `specs/ayanami-plataforma/tasks.md` (Sobras).
  - Lê: spec §11 (1º item), §15; plataforma spec §9 (aula)
  - Escreve: `ayanami/workers/aula.py` (só a troca), `specs/ayanami-plataforma/tasks.md` (só a linha em Sobras), `tests/ayanami/test_aula.py` (seus casos)
  - Depende de: IA1.1, plataforma P3.5
  - Orçamento: ~30k
  - Pronto: aula com cartões vencidos de fixture usa os do FSRS; sem prática segue sem custo (CA-P21 da plataforma verde).
  - Paralelo: onda 11

- [ ] **IA2.1 "Guarda isso" da tela do PC** — `magi/elo/guarda_tela.py` (§11, 3º item) + atalho por
  `.desktop` de exemplo em `docs/` (não instala); intent `tela.guardar`.
  - Lê: spec §11 (3º item), §13; RA.4
  - Escreve: `magi/elo/guarda_tela.py`, `docs/ideias/guarda-tela.desktop.exemplo`, intents/ações suas, `tests/elo/test_guarda_tela.py`
  - Depende de: IN2.3, IN4.1
  - Orçamento: ~40k
  - Pronto: CA-I41.
  - Paralelo: IV5.1, IV5.2

- [ ] **IA3.1 Resumo de vídeo do YouTube** — `youtube.pedido` (de `notas.processar`), `magi/elo/youtube.py`
  no PC, `POST /v1/notas/{id}/transcricao`, etapa `youtube_amanha`, `youtube.agora` (nuvem com teto D13);
  intent `youtube.resumir`.
  - Lê: spec §3 (transcrição), §5, §5.1, §11 (2º item); RA.2, D13; `ayanami/workers/stt.py` (`grep -n "def "`), `ayanami/custos.py` (`grep -n "def "`)
  - Escreve: `magi/elo/youtube.py`, `ayanami/workers/youtube.py`, `ayanami/api/notas.py` (rota transcrição), `ayanami/workers/noite_ideias.py` (sua etapa), `ayanami/fila.py`, intents/ações suas, `tests/elo/test_youtube.py`, `tests/ayanami/test_youtube.py`
  - Depende de: IN2.1, IV3.1
  - Orçamento: ~55k
  - Pronto: CA-I39.
  - Paralelo: IA3.2, IA3.3

- [ ] **IA3.2 Ler junto** — tela nova do HUD wired (§14): abre PDF (`pypdfium2`)/artigo, seleção →
  Explain/Translate do LM sob pedido, "guarda o destaque" → nota, "quer 3 cartões?".
  - Lê: spec §11 (4º item), §14; RA.5; `magi/learning/` (`grep -rn "def explain\|def translate" magi/learning`)
  - Escreve: `hud/wired/ler_junto.py`, `magi/elo/ler_junto.py`, `tests/elo/test_ler_junto.py`
  - Depende de: IN2.3, IA1.1
  - Orçamento: ~55k
  - Pronto: com LM falso: explica/traduz só sob pedido; destaque vira nota `destaque`; 3 cartões criados.
  - Paralelo: IA3.1

- [ ] **IA3.3 Estudo dirigido** — `estudo_criar` → pesquisa sob pedido (plataforma P3.6) com molde de
  plano; lembrete diário pelo porteiro; sessão → ≤ 3 cartões; "pausa/cancela".
  - Lê: spec §4 (`estudo_criar`), §11 (5º item); RA.6; plataforma spec §9 (pesquisa)
  - Escreve: `ayanami/estudos.py`, `ayanami/mcp_tools/revisao.py` (sua tool), intents/ações suas, `tests/ayanami/test_estudos.py`
  - Depende de: IA1.1, IN2.2, plataforma P3.6
  - Orçamento: ~45k
  - Pronto: CA-I40.
  - Paralelo: IA3.1

## Fase IP — Presença

- [ ] **IP1.1 Modo foco com bandeja** — `POST/DELETE /v1/presenca/foco`, `dnd` → foco, intents `foco.*`,
  tela Bandeja no HUD.
  - Lê: spec §3 (foco), §12 (1º item), §14; RP.1
  - Escreve: `ayanami/api/presenca.py` (foco), `hud/wired/bandeja.py`, intents/ações suas, `tests/ayanami/test_foco.py`
  - Depende de: IN1.1, IN1.2
  - Orçamento: ~40k
  - Pronto: CA-I42.
  - Paralelo: IV4.1, IP1.2

- [ ] **IP1.2 Notificação com rosto** — campo `icone` no push (expressão atual do pacote do retrato;
  `agora` → `alerta`).
  - Lê: spec §12 (5º item); RP.7; `ayanami/push.py` (`grep -n "def \|payload"`), `ayanami/retrato.py` (`grep -n "def "`)
  - Escreve: `ayanami/push.py` (só o `icone`), `tests/ayanami/test_push_rosto.py`
  - Depende de: IN1.1
  - Orçamento: ~30k
  - Pronto: CA-I46. Pedido ao celular: ícone grande + "rosto neutro na tela bloqueada".
  - Paralelo: IP1.1

- [ ] **IP1.3 Voz com humor** — `ayanami/voz_humor.py:parametros`, uso no `ayanami-voz`, etapa
  `interjeicoes`.
  - Lê: spec §1 (`[voz_humor]`), §12 (2º item); RP.2, D18; `ayanami/workers/voz.py` (`grep -n "def "`)
  - Escreve: `ayanami/voz_humor.py`, `ayanami/workers/voz.py` (só os parâmetros), `ayanami/workers/noite_ideias.py` (sua etapa), `tests/ayanami/test_voz_humor.py`
  - Depende de: IV3.1
  - Orçamento: ~40k
  - Pronto: CA-I43; valores de exemplo até o IF.10.
  - Paralelo: onda 9

- [ ] **IP2.1 "E aí, como foi?" e cofre de afeto** — migração `021_cofre.sql`; etapa `como_foi_cofre`;
  `GET/POST/DELETE /v1/cofre`; intents `esquece`, `cofre.ver`; tela "o que você sabe de mim" no HUD;
  `nuvem_tools.py` só com o fato pedido (DSI4).
  - Lê: spec §2 (021), §3 (cofre), §5.1, §12 (3º e 4º itens), §14, DSI4; RP.3, RP.4; `ayanami/nuvem_tools.py` (`grep -n "def "`)
  - Escreve: `ayanami/migrations/021_cofre.sql`, `ayanami/cofre.py`, `ayanami/api/cofre.py`, `ayanami/workers/noite_ideias.py` (sua etapa), `ayanami/nuvem_tools.py` (só o fato do cofre), `hud/wired/cofre.py`, intents/ações suas, `tests/ayanami/test_cofre.py`
  - Depende de: IV3.1, plataforma P3.3
  - Orçamento: ~60k
  - Pronto: CA-I2 (021), CA-I44, CA-I45. Pedido ao celular: tela do cofre.
  - Paralelo: IL3.1

- [ ] **IP3.1 Modo rua** — `fone_bt(sim)` + fora → linha curta e estado `rua`; `chegou_casa` → `livre`.
  - Lê: spec §12 (último item), §6; RP.9
  - Escreve: `ayanami/rua.py`, `ayanami/api/sinais.py` (só o caso `fone_bt`), `tests/ayanami/test_rua.py`
  - Depende de: IN3.1
  - Orçamento: ~30k
  - Pronto: CA-I47.
  - Paralelo: IL4.1

- [ ] **IP4.1 Widget e papel de parede (servidor)** — `GET /v1/widget` (humor, estado, frase ≤ 60,
  versão do rosto).
  - Lê: spec §3 (widget), §12 (6º item); RP.8, D16
  - Escreve: `ayanami/api/presenca.py` (widget), `tests/ayanami/test_widget.py`
  - Depende de: IN1.1
  - Orçamento: ~25k
  - Pronto: CA-I4 (rota); frase ≤ 60. Pedido ao celular: widget 2×2 e wallpaper 2D (D16 a).
  - Paralelo: onda 14

## Fase IF — Precisa do Pedro

- [x] **IF.0 Decisões D2, D3, D17 (precisa do Pedro)** — feito em 2026-10-29 (fim da aprovação): D2 sonda
  do aparelho da casa sem localização; D3 permissões aprovadas; D17 sem Android Auto.

- [ ] **IF.1 Casa, feriados e S3 (D1) (precisa do Pedro)** — Pedro: CEP, UF, município no `ayanami.toml`
  real; aniversários, validades (CNH, final da placa) e manutenções por voz depois da IV4.1; agente mede o
  feed CAP do INMET (formato, polígonos, latência) com uma chamada do Pedro.
  - Lê: spec §1 (`[casa]`), §16 (S3)
  - Escreve: `docs/spikes/ideias-s3.md`, `specs/ideias-assistente/tasks.md` (marcar)
  - Depende de: I0.1
  - Orçamento: ~10k do agente + Pedro
  - Pronto: `[casa]` preenchido fora do repo; nota S3 fecha o formato da IV1.1.
  - Paralelo: IF.5

- [ ] **IF.2 Host da casa e S1 (D2) (precisa do Pedro)** — Pedro escolhe o aparelho sempre ligado (PC ou
  TV) para `host_sonda` e testa o app (tarefa do celular) fechado e em Doze por 3 dias.
  - Lê: spec §8, §16 (S1)
  - Escreve: `docs/spikes/ideias-s1.md`, `specs/ideias-assistente/tasks.md` (marcar)
  - Depende de: IN3.1 + a tarefa de sonda no condessa-celular
  - Orçamento: ~10k + Pedro
  - Pronto: ≥ 95% das chegadas/saídas certas em 3 dias, sem oscilação.
  - Paralelo: onda 7

- [ ] **IF.3 Bancos e S8 (D4) (precisa do Pedro)** — Pedro lista os apps de banco/cartão e passa 2–3
  notificações de exemplo de cada (fora do repo); o agente escreve os moldes de regex no app com
  exemplos **sintéticos**.
  - Lê: spec §9.7, §16 (S8)
  - Escreve: `docs/spikes/ideias-s8.md` (sem dado real), `specs/ideias-assistente/tasks.md`
  - Depende de: IV5.1
  - Orçamento: ~15k + Pedro
  - Pronto: cada banco com regex testado contra exemplo sintético equivalente.
  - Paralelo: onda 11

- [ ] **IF.4 Agenda Google (D5) (precisa do Pedro)** — URL iCal secreta (e a de aniversários) no `.env`;
  liga `[agenda]`.
  - Lê: spec §1, §9.5
  - Escreve: `specs/ideias-assistente/tasks.md` (marcar)
  - Depende de: IV4.1
  - Orçamento: ~5k + Pedro
  - Pronto: compromissos de amanhã aparecem no `agenda_ver`.
  - Paralelo: onda 8

- [ ] **IF.5 Steam, ITAD e S2 (D6, D19) (precisa do Pedro) — antes de 20/11** — SteamID64 e lista
  pública, chave ITAD no `.env`; links de 5 desejos; agente mede leitura de preço do node 2 e do PC nas 5
  lojas e decide se a IV2.2 é necessária.
  - Lê: spec §9.4, §10 (1º item), §16 (S2)
  - Escreve: `docs/spikes/ideias-s2.md`, `specs/ideias-assistente/tasks.md`
  - Depende de: I0.1 (S2 pode rodar antes da IV2.1)
  - Orçamento: ~20k + Pedro
  - Pronto: tabela loja × (node 2, PC) ok/bloqueado; `[steam]` e `[desejos]` ligados.
  - Paralelo: IF.1

- [ ] **IF.6 TMDB (D7) (precisa do Pedro)** — chave e serviços assinados no `.env`/toml.
  - Lê: spec §1 · Escreve: `specs/ideias-assistente/tasks.md` · Depende de: IL2.2 · Orçamento: ~5k + Pedro · Pronto: `onde_assistir` real responde 3 títulos · Paralelo: IF.7

- [ ] **IF.7 AniList OAuth (D8) (precisa do Pedro)** — autoriza uma vez; token no `.env`.
  - Lê: spec §1 · Escreve: `specs/ideias-assistente/tasks.md` · Depende de: IL2.1 · Orçamento: ~5k + Pedro · Pronto: "vi o N de X" grava na lista dele · Paralelo: IF.6

- [ ] **IF.8 Last.fm (D9) (precisa do Pedro)** — conta, liga Spotify → Last.fm (D9 a), chave no `.env`.
  - Lê: spec §1 · Escreve: `specs/ideias-assistente/tasks.md` · Depende de: — · Orçamento: ~5k + Pedro · Pronto: `user.getTopArtists` responde · Paralelo: qualquer

- [ ] **IF.9 Tuya (D10) (precisa do Pedro)** — comprar 2–3 tomadas/lâmpadas, conta de desenvolvedor,
  `local_key` no `.env` do PC.
  - Lê: spec §9.11 · Escreve: `specs/ideias-assistente/tasks.md` · Depende de: — · Orçamento: ~5k + Pedro · Pronto: aparelhos respondem na LAN · Paralelo: qualquer

- [ ] **IF.10 Voz com humor e S7 (D18) (precisa do Pedro)** — agente gera 5 amostras (mistura, speed,
  sussurro) no node 2; Pedro escolhe; valores vão para `[voz_humor]` real.
  - Lê: spec §12 (2º item), §16 (S7)
  - Escreve: `docs/spikes/ideias-s7.md`, `specs/ideias-assistente/tasks.md`
  - Depende de: IP1.3
  - Orçamento: ~15k + Pedro
  - Pronto: tabela escolhida; peso inglês ≤ 0,4.
  - Paralelo: onda 9

- [ ] **IF.11 Revisão do porteiro com o Conselho (D11, M1) (precisa do Pedro)** — 2 semanas de
  `porteiro_log`; zero proativa com mic/partida; Conselho revê cota e insistência (pausas, dormir).
  - Lê: spec §6, §16 (M1)
  - Escreve: `docs/spikes/ideias-m1.md`, `specs/ideias-assistente/tasks.md`
  - Depende de: IN1.1, IN1.2 + 2 semanas
  - Orçamento: ~15k + Pedro
  - Pronto: critério de sucesso 1; cota final gravada.
  - Paralelo: qualquer

- [ ] **IF.12 Spikes S4, S5, S6 (precisa do Pedro)** — S6 no PC (mic PipeWire, DND, tela cheia, teclas
  sem conteúdo) antes da IN1.2 fechar; S4 com 3 códigos reais; S5 com 10 fotos reais (fora do repo).
  - Lê: spec §16
  - Escreve: `docs/spikes/ideias-s4.md`, `docs/spikes/ideias-s5.md`, `docs/spikes/ideias-s6.md` (sem dado real)
  - Depende de: — (S6 na onda 2; S4 antes da IV5.2; S5 antes da IN4.1)
  - Orçamento: ~25k + Pedro
  - Pronto: cada nota fecha a escolha da spec correspondente.
  - Paralelo: qualquer

- [ ] **IF.13 Validação, medições e documentação (precisa do Pedro)** — M2–M7 da §16 em 20 dias de uso;
  seção "Assistente do dia a dia" em `docs/GUIA.md`.
  - Lê: spec §16; requirements (Critérios de sucesso)
  - Escreve: `docs/spikes/ideias-validacao.md`, `docs/GUIA.md` (sua seção), `specs/ideias-assistente/tasks.md`
  - Depende de: todas as I*
  - Orçamento: ~25k + Pedro
  - Pronto: critérios de sucesso 2–8 medidos.
  - Paralelo: —

## Cobertura dos critérios (CA-I1..I58)

| CA | Tarefa | CA | Tarefa |
| --- | --- | --- | --- |
| I1 | I0.1 | I25 | IN4.1 |
| I2 | cada tarefa com migração (a sua) | I26 | IV2.1 (+IV2.2) |
| I3 | IN1.1 (+ cada tabela com retenção) | I27 | IV4.1 |
| I4 | I0.1 + cada tarefa de rota | I28 | IV5.1 |
| I5 | IN1.1 | I29 | IV5.2 |
| I6, I7, I8 | I0.1 (+ cada tarefa de tool) | I30 | IV6.1 |
| I9 | cada tarefa com `Def` nova | I31 | IN3.1 |
| I10 | IV3.1 (+ cada etapa) | I32 | IL1.1 |
| I11, I12, I13, I15 | IN1.1 | I33 | IL2.2 |
| I14 | IN1.2 | I34 | IL2.1 |
| I16, I17 | IN2.1 | I35 | IL2.2 + IL3.1 |
| I18 | IN2.2 | I36 | IL3.2 |
| I19, I20 | IN3.1 | I37 | IL4.1 |
| I21 | IN3.2 | I38 | IA1.1 |
| I22, I23 | IV1.1 | I39 | IA3.1 |
| I24 | IV3.1 | I40 | IA3.3 |
| I41 | IA2.1 | I42 | IP1.1 |
| I43 | IP1.3 | I44, I45 | IP2.1 |
| I46 | IP1.2 | I47 | IP3.1 |
| I48 | IN2.3 + cada tarefa com intent | | |
| I49, I50 | IL6.1 | I51 | IL6.2 |
| I52 | IL6.3 | I53, I54, I55 | IL6.4 |
| I56 | IL6.5 | I57, I58 | IL6.6 |

Sem CA próprio (teste no *Pronto*): IV4.2 domingo, IA1.2 aula, IA3.2 ler junto, IL5.1 retrospectiva,
IV7.1 Tuya. Medições (spec §16): S1 → IF.2 · S2 → IF.5 · S3 → IF.1 · S4, S5, S6 → IF.12 · S7 → IF.10 ·
S8 → IF.3 · M1 → IF.11 · M2–M7 → IF.13.

## Sobras

- **I0.1 fechada pelo orquestrador (2026-11-05):** o patch das *Sobras* entrou (`EventoTipo`, `MODULOS`, `elo.schema.json`, `test_poda.py`, testes CA-I6/I7/I8). **CA-I7:** o Pedro decidiu em 2026-11-05 manter o token `mcp` padrão sem `pessoal-ler` (notas e diário fora do modelo pago); a spec foi emendada para "com `pessoal-ler` lista, padrão não lista", que é o que o teste cobre.

(agentes anotam aqui o que faltou no pacote ou ficou para depois)

- **IL6.0 (d730363):** além da spec: `chave_steam`/`chave_local`/`STATUS` em `tipos.py`; `SeedRepo` (StatusRepo + `seed_aplicado`/`marcar_seed`) para o `game_seed`; `ProtonDb.tier/get`; `client` como fábrica; `HltbCache.buscar` devolve `None` = sem resultado (grava) e levanta = falha (não grava); `JogosHandler` também atende `LAZER_BACKLOG`; `ServicoJogos.pesquisa` aceita `None`. Fora do *Escreve*: `tests/memory/test_migrate.py` (lista de versões e tabelas com a 007).
- **IL6.5 (8cc10c1):** `IniciativaJogos` ganhou `status: StatusRepo | None` (para não perguntar "zerou?" de jogo já zerado); §17.8 ajustada. Pausa de 14 dias por `repo.ultima(chave)` (qualquer tipo); parado em pausa não puxa outro; conquista de final vale só para a última sessão fechada. IL6.6: passar `status=`, `marcar_zerado` grava `zerado`/`fala`, repo em memória sem banco com aviso (DSJ8).
- **IL6.2 (31066ae):** `marcar` no Pg é um `INSERT … ON CONFLICT` com `COALESCE` e guarda contra inferido sobre fala; `recusar` grava linha nova (`recentes` inclui recusados); `no_dia` pelo fuso da máquina em Python; `atualizado_em = 0` vira agora; seed inválido vira `None` com log. A nota do `achar` é de 0 a 1 (o `_score` do catálogo é 0–100; avisado às IL6.1, IL6.3 e IL6.4).
- **IL6.3 (6b63bee):** `buscar` prefere o nome idêntico (normalizado) antes do 1º com nota ≥ 85, porque o `_score` dá 100 para "Hollow Knight" × "Hollow Knight: Silksong"; `Preco(0)` só com `is_free` ou gênero "Free to Play" no cache (com `filters=price_overview` a Steam manda `data: []` para grátis e sem preço); ProtonDB e HLTB devolvem o cache vencido em erro de rede; auxiliares de cache públicos no `protondb.py`; `aquecer` ganhou `dormir`.
- **IL6.1 (c44da7f):** no disco real: 199 games entre os 472 appids, `appinfo` em 0,07 s, `jogos()` em 0,47 s na 1ª chamada. Escolhas: na queda sem `appinfo` só entram os instalados (os com horas não instalados ficam fora, sem nome); parte Steam em cache até o `mtime` mudar ou 300 s (`TTL_STEAM`); instalado de outro tipo (tool, dlc) fica fora; `[[game.custom]]` sai `instalado=True`, `conhecidos` sai `False`; `local:` só das sessões, sem custom nem conhecido, não entra; tipo 10 lido como int64 com sinal.
- **IL6.4 (acb6c31):** `motivo` ganhou `infos=` opcional (para o molde "tem {tag1} e {tag2}, como {fav}"; spec §17.7 ajustada); `indicar_biblioteca` devolve todos os candidatos, sem corte (a IL6.6 decide a legenda); top só com pontuação > 0; co-op sem `InfoLoja` fica fora; `cabe` tira zerado, nao_curti e Ocultos; prompt de novos com até 150 nomes de "já tenho"; `parados` só tira zerado/nao_curti/largado com fonte `fala`; `quero_jogar` sem outro motivo cai em "está na sua biblioteca e você ainda não abriu".
- **IL6.6 (90cdf46):** "larguei (o jogo) {text}" empata com o `news.drop` e ficou só com a tool `jogos_marcar`; "quanto falta em {text}" pede confirmação (pena do roteador), por isso entrou "quanto falta do {text}"; "o que dá pra jogar em {amount} horas"; "o que cabe no feriado" = 12 h (`FERIADO_H`); `cabe` consulta no máximo 12 jogos no HLTB; "não curti esse jogo" cai em `jogos.recusar`; vigia da Steam aberta por `/proc` a cada 30 s. Fora do *Escreve*: `magi/core/phrases.yaml` (`SAY_*` novas no cache de frases) e, no `assemble.py`, o campo `Core.jogos` e `_wire_jogos_agent` (tools sobrevivem ao `revive`).
- **Fechamento da IL6 (orquestrador, 2026-11-09):** `howlongtobeatpy` no `pyproject.toml`/`uv.lock` (`uv add --no-sync` + `uv sync --inexact --extra ayanami --extra ayanami-ml`); `tests/ayanami/test_migrar.py` e `tests/learning/test_interview_store.py` deixaram de fixar "006" como a última migração do PC; a legenda não mostra indicação com nota 0 se houver outra e o aviso sai como "— lista aproximada (cache da Steam)". Teste no disco real (repos em memória, sem rede): 199 jogos, seed com 15 (6 zerados não estão na biblioteca Steam e viraram `local:`), favoritos com a conta certa (RDR2 14,1), parados e indicações com motivo. **Co-op e tags só ficam bons depois do `aquecer`** (~199 × 2 s, sem jogo aberto): antes disso só os instalados têm tags.
- **Biblioteca de jogos, v2 e depois (brainstorm 5 §3, fora da IL6):** "e aí, curtiu?" na 1ª sessão (8), "largou
  cedo" inferido (9), "hoje cabe quanto?" pela hora e média de sessão (11), humor (12), sequência chegando
  pela rádio (16), instalar por voz `steam://install` (24), "que jogador eu sou?" (26), tamanho no disco (4),
  horas do Ryujinx (5), lista de desejos local (17), quem é a galera (19), feriado pela agenda (23), estante
  com capas (25), retrospectiva (27), lembrete no bom dia de sábado (precisa do bom dia no PC).
- **IL2.1 (RL.3):** "larguei {text}" / "terminei {text}" deve tentar a `Biblioteca.achar` (IL6.1) antes do
  AniList, para não brigar com o `jogo.marcar`.

- **Android Auto (RP.10) fora do plano** (D17, 2026-10-29: o Pedro não tem carro com AA). Se voltar:
  tarefa no condessa-celular (`MessagingStyle`, resposta ditada → `/v1/turno`), sem nada novo na Ayanami.
- Dependências novas ainda fora do `pyproject.toml` (o Pedro adiciona no extra `ayanami`/`ayanami-ml`;
  agente não roda `uv lock`): `trafilatura` (já pedido pela plataforma), `icalendar`, `py-fsrs`,
  `youtube-transcript-api`, `pypdfium2`, `tinytuya`; pacote de sistema
  `tesseract-ocr-por` no `worker-lento` e no PC.
- Tarefas a pedir no **condessa-celular** (orquestrador cria lá quando o servidor daqui estiver no
  `main`): aba Compras offline (IV3.1), alvo de compartilhar (IN2.1), sonda casa/fora (IN3.1, D2), leitor
  de notificações (IV5.1, D3/D4), cofre e bandeja na gaveta (IP2.1, IP1.1), canal `alerta` e ícone com
  rosto (IV1.1, IP1.2), widget e wallpaper 2D (IP4.1, D16 a), botão de revisão (IA1.1).
- Emendas a pedir na **ayanami-plataforma**: `LINHAS` plugáveis no bom dia (DSI12, P3.1); aula com FSRS
  (IA1.2); regex de rastreio no `email.cabecalhos` (IV5.2); tipos novos do `llm-local` no A/B.
- Pedido ao **condessa-pet**: roupa/postura por `presenca.estado` (foco, dormindo, assistindo).
- Ideias "não perguntadas" da aprovação (assinaturas, remédio, L11–L13, L15–L17, A6–A8, A10, A11,
  A14–A16, P7, P10, P11, P15, P16) seguem fora; contas fixas (V★3) recusadas.
- **I0.1 incompleta (2026-11-05): `[ ]` de propósito.** Dois itens do pacote exigem arquivo fora do
  *Escreve*, então ficaram fora do commit para não deixar o `main` vermelho: (1) `EventoTipo` da §3
  (CA-I6) exige regenerar `ayanami/app/elo.schema.json` (`python -m magi.elo.schema`; o
  `tests/elo/test_mensagens.py::test_schema_deterministico_e_igual_ao_arquivo` compara o arquivo);
  (2) `MODULOS` += `notas`, `listas`, `lazer`, `revisao` (CA-I7, CA-I8) exige mudar
  `tests/ayanami/test_poda.py::test_roteadores_e_modulos_mcp`, que fixa a lista exata de 4 módulos. Os
  quatro módulos stub já existem com `TOOLS` e `DONOS`, só não estão em `MODULOS`. Falta: liberar esses
  dois arquivos no *Escreve* da I0.1 e aplicar `EventoTipo`, `MODULOS` e os casos em
  `tests/elo/test_mensagens.py` e `tests/ayanami/test_mcp_escopos.py`. **IN1.1 e toda tarefa de tool MCP
  dependem disso.**
- **CA-I7 contradiz o D13 revisto (precisa do Pedro).** O CA pede "token `mcp` padrão lista
  `memoria_buscar`", mas o padrão aprovado é `ler`, `tarefas`, `web`, sem `pessoal-ler`
  (`specs/ayanami-plataforma/requirements.md` D13; `test_poda` e `test_config_plataforma` fixam isso). O
  padrão não mudou: pôr `pessoal-ler` nele entregaria notas e diário ao modelo pago. Decisão: emendar o
  CA para "token com `pessoal-ler`" ou o Pedro liberar `pessoal-ler` no token `mcp`.
- Contrato da I0.1 além da tabela da §1: `ESCOPOS_MCP` += `pessoal-escrever` e tipo `"ints"` no
  `_converter` (`[tmdb] servicos`), ambos em `ayanami/config.py` fora das seções novas; a tabela de
  `[voz_humor]` se chama `humor`. Padrões que a §1 não fixa: `[casa]` nasce com `cep = "00000-000"`,
  `uf`/`municipio` vazios, `lat`/`lon` 0.0 (D1, IF.1) e `host_sonda = ""` = sonda desligada (D2, IF.2).
  `SEGREDOS_IDEIAS` não entra em `SEGREDOS_FRENTES`: segredo faltando não vira aviso a cada boot; a
  tarefa dona pula com log (DSI11).
- Tokens já pareados não ganham os escopos novos (`ESCOPOS_PADRAO` só vale no pareamento): ao ligar IN1.1
  no node 2, `ayanami dispositivos escopos <id> +sinais +pessoal-escrever` (e `+gastos` no celular).
- `IntentId.ESQUECE` (§13) colide na frase com `memory.forget`, que já atende "esquece isso" (R11.5): a
  IP2.1 precisa decidir qual fica antes de pôr a frase no `intents.yaml`.
- `tests/ayanami/test_fila.py::test_batendo_repete_pelo_relogio` falhou uma vez na suíte com outros agentes
  rodando (conta 200 `sleep(0)`) e passou 3 de 3 isolado: flaky preexistente, não tocado.

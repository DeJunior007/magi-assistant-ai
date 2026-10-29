# Tarefas — Ayanami plataforma (o node 2 inteiro como cérebro pessoal)

Implementa [requirements.md](requirements.md), [design.md](design.md) e [spec.md](spec.md), revistos em
2026-10-29 para o escopo aprovado em [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md) (**ele manda**).
Cada tarefa é feita por **um agente** com janela de **até 128k tokens** (teto duro), salvo as marcadas
**precisa do Pedro**. O orquestrador só lança uma tarefa quando todas as de *Depende de* estão no `main`.
Fases: **P0** base, **P1** monitoramento do node 2 e do PC, **P2** serviços pessoais, **P3** Condessa
noturna, **F** = precisa do Pedro. As frentes recusadas (CI, sessões, código, `sql_ler`/sandbox, Bugsink,
backup do node 1, Gatus, `ops_*`/incidentes, porta única, audiolivro, gateway, runner) **não têm
tarefa**; o que delas já entrou no código sai na **P0.7**.

**Pré-requisito:** a onda 1 do [condessa-celular](../condessa-celular/tasks.md) no `main` (M1.1, M1.2,
M1.5, M1.6). Migrações daqui: **004–007** (spec §3).

**Ondas** (cada onda roda junta; a seguinte começa quando a anterior está no `main`; design §7):
**1** P0.7 (P0.1–P0.5 já no `main`; F.1 feito pela aprovação) · **2** P1.1 Beszel + ping, F.2 *Pedro* ·
**3** P2.1 SearXNG, P2.2 Miniflux · **4** P2.3 `llm-local`, P2.4 bench/A-B, F.5 *Pedro* · **5** P3.1 bom
dia, F.4 *Pedro* · **6** P3.2 PC toca, P3.3 diário, P3.4 `learning_sync` · **7** P3.5 aula · **8** P3.6
pesquisa sob pedido · **9** P2.5 e-mail · **10** F.3 *Pedro* · **11** F.6 *Pedro*.

**Decisões:** D1–D14 decididas em 2026-10-29 (requirements, Decisões) e DSP1–DSP11 da spec. Tudo o que
depende de credencial nasce **desligado** no `ayanami.toml` e pula com aviso; o Pedro liga no F.

## Regras para o agente

1. **Leia só o pacote da tarefa** (campo *Lê*): spec por `spec §`, design por `design §`, requisitos por
   `R`/`RNF-P`/`D`. Spec por trecho (`grep -n "^## \|^### " specs/ayanami-plataforma/spec.md`). Siga
   `specs/DECISOES-2026-10-10.md` e `.git/regras-rodada.txt`.
2. **Orçamento planejado ≤ 50–60k tokens**; teto duro 128k. Perto de **90k**: pare, faça commit do que
   está verde e anote o resto em *Sobras*.
3. **Contratos primeiro:** depois da P0.7, `ayanami/mcp_tools/` tem só `web`, `rss`, `pessoal`, `email`
   (stubs) e os routers `bom_dia`/`learning` (stubs 501); a config e os `EventoTipo` já têm o que as
   tarefas precisam. As tarefas preenchem sem mudar assinatura (mudou? atualize a spec no mesmo commit e
   anote em *Sobras*).
4. **Só os arquivos do campo *Escreve*.** Compartilhados (`ayanami/fila.py`, `deploy/ayanami/compose.yml`,
   `deploy/ayanami/host/tailscale.sh`, `deploy/ayanami/host/preparar.sh`, `deploy/ayanami/env.example`,
   `ayanami/frases.yaml`, `docs/ayanami/runbook.md`, `ayanami/workers/bom_dia.py` depois da P3.1,
   `tests/ayanami/test_fila.py`): só as **suas** linhas/seção e `git add -p` só dos seus hunks.
5. **Arquivos grandes por trecho** (`grep -n` + `sed -n`): `ayanami/mcp_server.py`, `ayanami/push.py`,
   `ayanami/turnos.py`, `ayanami/config.py`, `ayanami/workers/agente.py`, `ayanami/workers/noticias.py`,
   `deploy/ayanami/vigia/vigia.py`, `magi/common/contracts.py`, `specs/ayanami-central/spec.md`.
6. **Testes curtos:** `uv run pytest -q -x tests/ayanami tests/deploy` (ou só os da tarefa; confira o
   código de saída) e `uv run ruff check <seus arquivos>`. Relógio, `rng`, HTTP (`httpx.MockTransport`),
   `subprocess`/`docker`/`imaplib` **sempre injetados**; nada de `sleep` real acima de 50 ms.
7. **Nada ao vivo nos testes:** sem rede real, node 2, IMAP, SearXNG, Miniflux, Beszel, healthchecks.io,
   `llama-server`, Kokoro real nem LLM pago. Postgres só o **`ayanami-pg-teste`** (marca `pg`), **nunca**
   o `magi-pg` (54329) nem o `ayanami-pg` de produção.
8. **Proibições:**
   - **repo público**: nenhum segredo, token real, senha, IP, nome do tailnet, e-mail real nem dump em
     commit, log, teste ou *Sobras*; exemplos com `exemplo.invalid` e `ayanami.exemplo.ts.net`;
   - **nada no node 1 nem nos produtos** (MultiVideos, wedding, gold-crm, Vercel): nem código que leia;
   - **nada de `ssh`, `scp`, `docker compose up/down`, `systemctl`, deploy real** no node 2 por agente;
     nada no Minecraft parado (`/opt/minecraft`);
   - **nenhum container com `docker.sock`** nem `privileged`; nenhuma porta fora de `127.0.0.1`;
   - **sem `uv sync`/`uv lock`** (dependência nova, como `trafilatura`: anote em *Sobras*); o
     `magi-core` está em produção: não reinicie nada;
   - **arquivos do HUD/tray do Pedro intocados** (`hud/alternar.py`, `hud/gamerhud-watch.py`,
     `hud/install.sh`, `hud/steam-mangohud.sh`, `hud/magi_tray.py`, `hud/system/autostart/*`, `tests/hud/*`);
   - **arquivos do condessa-celular** (`ayanami/api/app_android.py`, `ayanami/api/retrato.py`,
     `ayanami/retrato.py`, `deploy/ayanami/ntfy/`, `android/`): só leitura;
   - nada de `qdbus`/`gdbus`/`dbus-send` para KGlobalAccel/KWin; nada de `docker rm`, `DROP`/`TRUNCATE`
     fora do banco de teste; nada de `git stash`, worktree, `--amend`, `rebase`, `push`.
9. **Uma tarefa = um commit** no `main`, mensagem com o ID (`P1.1: beszel e ping`) e a linha final
   `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, sempre `git commit -m … -- <seus caminhos>`.
10. **Não quebre o que existe:** `tests/ayanami`, `tests/deploy`, `tests/elo` e os `.mjs` do PWA seguem
    verdes; as tools antigas do MCP (`noticias_*`, `tarefa_*`, `estado`, `servidor`, `tv_acao`,
    `memoria_gravar`) não mudam de nome nem de escopo.

Estimativa: 1k tokens ≈ 3,5 KB de português ou 4 KB de código. Tamanhos: `requirements.md` ~7k,
`design.md` ~5k, `spec.md` ~9k (por §: ~0,5–1k cada).

Formato: **Lê** · **Escreve** · **Depende de** · **Orçamento** · **Pronto** · **Paralelo**.

## Grafo

```
P0.1 ✓ P0.2 ✓ P0.3 ✓ P0.4 ✓ P0.5 ✓ ── P0.7 poda ─┬─ P1.1 beszel + ping ── F.2 deploy/contas (Pedro)
                                                 ├─ P2.1 searxng ─┬──────────────────────────┐
                                                 ├─ P2.2 miniflux ┴─ P3.1 bom dia ─┬─ P3.2 PC toca
                                                 ├─ P2.3 llm-local ─┬─ P3.3 diário ─┬─ P3.5 aula (só com prática)
                                                 │                  │  P3.4 learning_sync ┘
                                                 │                  ├─ P3.6 pesquisa sob pedido (+ P2.1, P3.1)
                                                 │                  └─ P2.5 e-mail (+ P3.1) ── F.3 (Pedro)
                                                 └─ P2.4 bench/A-B ── F.4 S1/A-B (Pedro)
                         F.5 feeds (Pedro, depois da P2.2) · tudo ── F.6 validação (Pedro)
```

## Fase P0 — Base (perfil, MCP único, redator, vigia, config)

> P0.1 e P0.3 foram aproveitados como estão. P0.2, P0.4 e P0.5 entraram com escopo **maior** que o
> aprovado (stubs, escopos, rotas, config, segredos e eventos das frentes recusadas; webhook do vigia
> para `/v1/ops/alerta`): o excesso sai na **P0.7**. Os textos abaixo são o registro do que foi feito
> (os CA, § e IDs citados neles são da numeração **antiga**, anterior a 2026-10-29).

- [x] **P0.1 Perfil "node 2 inteiro"** — `deploy/ayanami/compose.node2-inteiro.yml` com os limites dos
  serviços existentes da spec §1 (pg com `shared_buffers=768MB`, `worker-lento`/`migrar` em `2-7`,
  `ntfy` só `cpu_shares`); mesclador de compose em Python para testes (`tests/deploy/compose_mesclado.py`,
  dict merge à moda do Compose: `services.*` campo a campo, listas substituídas); cabeçalho explicando
  `COMPOSE_FILE`. O `compose.node2.yml` fica intocado.
  - Lê: spec §1, DSP1–DSP2; design §4.1; `deploy/ayanami/compose.yml` (serviços e âncoras), `deploy/ayanami/compose.node2.yml`, `tests/deploy/test_ayanami_compose.py` (`grep -n "def "`)
  - Escreve: `deploy/ayanami/compose.node2-inteiro.yml`, `tests/deploy/compose_mesclado.py`, `tests/deploy/test_compose_inteiro.py`
  - Depende de: celular M1.6
  - Orçamento: ~30k
  - Pronto: CA-P1 (com os serviços que existirem; cada serviço novo estende o teste), CA-P2, CA-Y29 verde.
  - Paralelo: P0.2, P0.3, P0.4, P0.5

- [x] **P0.2 Escopos, `tools/list` por token e registro de módulos** — `auth.py`: escopos novos em
  `ESCOPOS_PADRAO` (spec §4) e **todas** as linhas de `ESCOPO_DE_ROTA` da spec §6; `app.py`: routers
  novos em `ROTEADORES` (`sessoes_dev`, `ops`, `bom_dia`, `learning`, `audiolivro`) como stubs com
  `router` vazio "dono: <ID>"; `ayanami/mcp_tools/__init__.py` (`MODULOS`) + 9 stubs (`ci`, `sessoes`,
  `codigo`, `ops`, `web`, `rss`, `pessoal`, `prod`, `email`) com `TOOLS` da tabela e `registrar` vazio;
  `mcp_server.py`: itera `MODULOS`, `ESCOPO_DAS_TOOLS` unido, listagem filtrada por token (DSP4),
  auditoria `escopo= ms= bytes=` e `alvo=`/`q=` para `prod-ler`/`email-ler` (DSP5).
  - Lê: spec §4, §6 (só a tabela), DSP3–DSP5; `ayanami/mcp_server.py` (linhas 1–80, 150–230), `ayanami/api/auth.py` (linhas 30–100), `ayanami/api/app.py` (`ROTEADORES`), `ayanami/api/auditoria.py`, `tests/ayanami/test_mcp.py` (`grep -n "def "`)
  - Escreve: `ayanami/api/auth.py` (só `ESCOPOS_PADRAO`/`ESCOPO_DE_ROTA`), `ayanami/api/app.py` (só `ROTEADORES`), `ayanami/api/{sessoes_dev,ops,bom_dia,learning,audiolivro}.py` (stubs), `ayanami/mcp_tools/*.py` (stubs), `ayanami/mcp_server.py`, `tests/ayanami/test_mcp_escopos.py`
  - Depende de: celular M1.1
  - Orçamento: ~55k
  - Pronto: CA-P7, CA-P8, CA-P9 verdes; `tests/ayanami/test_mcp.py` e `tests/ayanami/api` verdes.
  - Paralelo: P0.1, P0.3, P0.4, P0.5

- [x] **P0.3 Redator** — `ayanami/redator.py` (`redigir`, `envelope`, regras da spec §5) e testes.
  - Lê: spec §5, DSP6; R0.8
  - Escreve: `ayanami/redator.py`, `tests/ayanami/test_redator.py`
  - Depende de: —
  - Orçamento: ~25k
  - Pronto: CA-P10 verde.
  - Paralelo: P0.1, P0.2, P0.4, P0.5

- [x] **P0.4 Vigia: limiares por serviço e webhook** — `vigia.py`: `mem:`/`oom:` por serviço (10 leituras
  > 90% do `mem_limit`), disco > 70%, POST a `/v1/ops/alerta?fonte=vigia` (bearer `OPS_WEBHOOK_TOKEN`
  do `.env`) nas causas novas e resoluções; Minecraft só com `VIGIA_MINECRAFT=1`.
  - Lê: spec §9 (parágrafo "Vigia"), DSP7; R0.10; `deploy/ayanami/vigia/vigia.py` (`grep -n "def \|class "` e as funções de causa), `tests/deploy/test_ayanami_vigia.py` (`grep -n "def "`)
  - Escreve: `deploy/ayanami/vigia/vigia.py`, `tests/deploy/test_ayanami_vigia.py` (só testes novos)
  - Depende de: —
  - Orçamento: ~40k
  - Pronto: CA-P21 verde; testes antigos do vigia verdes (os de Minecraft com `VIGIA_MINECRAFT=1`).
  - Paralelo: P0.1, P0.2, P0.3, P0.5
  - *Sobras (P0.4):* corpo do webhook do vigia (a spec §9 não fixava): JSON `{causa, tipo, alvo,
    estado: firing|resolved, texto, ts}` (`tipo`/`alvo` = causa partida no 1º `:`, sem `:` → alvo
    `node2`); a P2.3 normaliza por ele. Serviço/`mem_limit`/OOM vêm do `docker inspect` (rótulos
    `com.docker.compose.project=ayanami`, `VIGIA_PROJETO`); sem Minecraft o resumo leva
    `cpu.ayanami` com todos os núcleos e `minecraft: "desligado"`. A fixture `srv` dos testes antigos
    ganhou `VIGIA_MINECRAFT=1`.

- [x] **P0.5 Config, segredos, eventos e cessão** — seções novas da spec §2 em `config.py` e no
  `ayanami.example.toml`; nomes dos segredos no `env.example` e no `Segredos` (frente desligada sem
  segredo); `EventoTipo` novos (spec §9, último parágrafo) em `magi/elo/mensagens.py`; campo aditivo
  `urgencia` no payload do `push.enviar` (DSP9, sem mexer no resto do push); `ayanami/plataforma.py`
  (`na_janela`, `threads_lote`, `ceder`, spec §7).
  - Lê: spec §2, §7 (só "Cessão"), §9 (eventos), DSP8–DSP10; `ayanami/config.py` (`grep -n "class \|def "` e o carregador de uma seção), `deploy/ayanami/ayanami.example.toml`, `deploy/ayanami/env.example`, `magi/elo/mensagens.py` (`grep -n "EventoTipo" -A30`), `ayanami/push.py` (`grep -n "def enviar\|payload\|Urgency"`), `tests/ayanami/test_config.py` (`grep -n "def "`)
  - Escreve: `ayanami/config.py` (só seções novas, `[budget] teto_lote_usd`, padrão de `[mcp] escopos`), `deploy/ayanami/ayanami.example.toml` (idem), `deploy/ayanami/env.example` (só nomes novos), `magi/elo/mensagens.py` (só `EventoTipo`), `ayanami/push.py` (só `urgencia`), `ayanami/plataforma.py`, `tests/ayanami/test_config_plataforma.py`, `tests/ayanami/test_plataforma.py`
  - Depende de: celular M1.1, M1.2, M1.5
  - Orçamento: ~50k
  - Pronto: CA-P4, CA-P5, CA-P14 verdes; `tests/ayanami` e `tests/elo` verdes.
  - Paralelo: P0.1, P0.2, P0.3, P0.4


- [ ] **P0.6 Gateway de MCP de terceiros** — **recusada** (D14 "não", 2026-10-29). Sem tarefa.

- [x] **P0.7 Poda ao aprovado** — tira do código o que P0.2/P0.4/P0.5 criaram para as frentes recusadas,
  sem mexer no que fica (spec §2, §4, §5, §6 "Poda", §8 "Vigia"). Sai, por arquivo:
  - `ayanami/api/sessoes_dev.py`, `ayanami/api/ops.py`, `ayanami/api/audiolivro.py`: **apagar**;
    `ayanami/api/app.py`: tirar `"sessoes_dev"`, `"ops"`, `"audiolivro"` de `ROTEADORES` (ficam
    `bom_dia`, `learning`; trocar o "dono" dos dois stubs para P3.1/P3.3);
  - `ayanami/api/auth.py`: tirar de `ESCOPOS_PADRAO` `ops-ler` e `sessoes-escrever` (pc) e `ops-ler`
    (celular), o comentário de `prod-ler`, e de `ESCOPO_DE_ROTA` as linhas `POST /v1/sessoes-dev`,
    `POST /v1/ops/alerta` e as 4 de `/v1/audiolivro`;
  - `ayanami/mcp_tools/{ci,sessoes,codigo,ops,prod}.py`: **apagar**; `__init__.py`: `MODULOS = (web, rss,
    pessoal, email)`; `web.py`/`rss.py`/`pessoal.py`/`email.py`: só o "dono" do stub (P2.1/P2.2/P3.3/P2.5);
    `ayanami/mcp_server.py`: só referências a `prod-ler`/`dev-ler`/`codigo-ler`/`ops-ler`, se houver (o
    `alvo=`/`q=` fica para `email-ler`);
  - `ayanami/config.py`: dataclasses e campos `Ci`, `Sessoes`, `Codigo`, `Node1`, `Sandbox`, `Ops`,
    `Audiolivro`, `Gateway` e seus carregadores; `ping_ligado` passa a `[plataforma]`; `[mcp] escopos`
    padrão = `("ler","tarefas","web")` e lista de escopos válidos sem os recusados; `SEGREDOS_FRENTES`
    sem `ci`/`node1`/`sandbox`/`ops`; `SEGREDOS_SO_COMPOSE` mantém `HC_PING_URL`, `BESZEL_AGENTE_CHAVE`,
    `SEARXNG_SECRET`, `MINIFLUX_DB_SENHA`;
  - `deploy/ayanami/ayanami.example.toml` e `deploy/ayanami/env.example`: as mesmas seções/nomes
    (`GITHUB_PAT_RO`, `NODE1_SSH_KEY_FILE`, `SANDBOX_*`, `OPS_WEBHOOK_TOKEN`); de quebra, `[mcp] escopos`
    do exemplo e `tests/ayanami/test_config.py::test_exemplo_valido` juntos (Sobra da P0.5);
  - `magi/elo/mensagens.py`: `EventoTipo` `INCIDENTE_ABERTO`, `INCIDENTE_FECHADO`, `CI_VERMELHO`,
    `CI_VERDE`; `ayanami/app/elo.schema.json` regenerado pelo mesmo gerador que a P0.5 usou
    (`git show 650d7ff --stat` e o script citado no schema);
  - `ayanami/redator.py`: `ORIGENS = {"email","web","rss"}` (só a tupla);
  - `deploy/ayanami/vigia/vigia.py`: sai o webhook (`enviar_webhook`, `url_alerta`, `OPS_WEBHOOK_TOKEN`,
    `Estado.webhook` — `vigia.json` antigo com a chave carrega e ignora); causas novas **e resoluções**
    vão pelo Telegram que já existe; docstring sem `/v1/ops/alerta`;
  - `deploy/ayanami/compose.node2-inteiro.yml` (só o cabeçalho: sem `sandbox-db`/`runner`, soma ≤ 16 GiB)
    e `tests/deploy/test_compose_inteiro.py` (`LOTE = {"worker-lento","llm-local","migrar"}`,
    `OPCIONAIS = {"llm-local": "noite"}`, limite 16 GiB);
  - **audiolivro do lado da Ayanami** (o do PC já saiu no 2c621e3): stub `ayanami/api/audiolivro.py`,
    as 4 rotas em `ESCOPO_DE_ROTA`, `"audiolivro"` em `ROTEADORES`, `[audiolivro]` em `config.py` e no
    `ayanami.example.toml`, e o caso em `tests/ayanami/test_config_plataforma.py` (já cobertos acima;
    conferir que nenhum ficou);
  - **antes de commitar:** o config recusa seção desconhecida, então um `ayanami.toml` real com
    `[audiolivro]`, `[ci]`, `[sessoes]`, `[codigo]`, `[node1]`, `[sandbox]`, `[ops]` ou `[gateway]` quebraria
    o boot. O agente não acessa o node 2: confere `deploy/ayanami/ayanami.example.toml`, o que o deploy
    copia (`grep -rn "ayanami.toml" deploy/ .github/`) e pede ao orquestrador/Pedro a confirmação
    (`grep -n "^\[" /opt/ayanami/ayanami.toml` no node 2) antes do deploy; anota o resultado em *Sobras*.
    Se houver alguma dessas seções no real, a P0.7 a aceita e ignora com aviso por uma versão;
  - testes: `tests/ayanami/test_mcp_escopos.py`, `tests/ayanami/test_config_plataforma.py`,
    `tests/deploy/test_ayanami_vigia.py`, `tests/ayanami/test_redator.py` (só os casos de origem) seguem a
    poda; novo `tests/ayanami/test_poda.py` (CA-P11).
  - Lê: spec §2, §4, §5, §6, §8 (Vigia); `git show --stat 2f34a94 0055493 650d7ff`; os arquivos acima por `grep -n`
  - Escreve: os arquivos listados acima (apagar os 8 módulos/routers) e `tests/ayanami/test_poda.py`
  - Depende de: P0.1–P0.5 (no `main`)
  - Orçamento: ~55k
  - Pronto: CA-P7, CA-P8, CA-P9, CA-P10, CA-P11, CA-P1 (16 GiB), CA-P4, CA-P5, CA-P14 (parte Telegram)
    verdes; `tests/ayanami`, `tests/deploy`, `tests/elo` verdes; o magi-core precisa ser reiniciado pelo
    Pedro antes de a Ayanami emitir eventos novos (Sobra da P0.5, vale ainda).
  - Paralelo: — (onda própria; mexe em arquivos de quase todas as tarefas)

## Fase P1 — Monitoramento do node 2 e do PC

- [ ] **P1.1 Beszel (node 2 + PC) e ping externo** — `beszel` e `beszel-agent` no `compose.yml` (spec §1,
  §8), `tailscale serve` 8447, `deploy/pc/beszel-agent.service`, seção "Beszel" no runbook (alertas e
  notificação `telegram://` pela UI); `deploy/ayanami/host/ayanami-ping.{service,timer}` e a instalação
  no `preparar.sh`.
  - Lê: spec §1, §8 (Beszel, Ping); R2.6, R2.10, D10, D12; `deploy/ayanami/compose.yml` (um serviço), `deploy/ayanami/host/preparar.sh` (`grep -n "vigia"`), `tests/deploy/compose_mesclado.py`, `tests/deploy/test_units.py` (`grep -n "def "`)
  - Escreve: `deploy/ayanami/compose.yml` (só `beszel*` e volume), `deploy/ayanami/host/tailscale.sh` (só 8447), `deploy/ayanami/host/ayanami-ping.service`, `deploy/ayanami/host/ayanami-ping.timer`, `deploy/ayanami/host/preparar.sh` (só a instalação), `deploy/pc/beszel-agent.service`, `docs/ayanami/runbook.md` (seção "Beszel e ping"), `tests/deploy/test_compose_beszel.py`, `tests/deploy/test_ping_units.py`, `tests/deploy/test_compose_inteiro.py` (só as linhas do Beszel)
  - Depende de: P0.7
  - Orçamento: ~35k
  - Pronto: CA-P15, CA-P16 verdes; CA-P1/CA-P2 com o Beszel.
  - Paralelo: F.2

## Fase P2 — Serviços pessoais

- [ ] **P2.1 SearXNG e `web_buscar`** — `searxng` + `valkey` (spec §1, §11), `settings.yml`,
  `ayanami/web.py`, `mcp_tools/web.py`, motor padrão da `pesquisar` e do modo nuvem por injeção.
  - Lê: spec §1 (linhas), §4 (linha `web_buscar`), §11 (SearXNG); R4.1; `ayanami/nuvem_tools.py` (`grep -n "busca\|search"`), `ayanami/workers/agente.py` (`grep -n "busca\|search"`)
  - Escreve: `deploy/ayanami/compose.yml` (só `searxng`, `valkey`), `deploy/ayanami/searxng/settings.yml`, `deploy/ayanami/env.example` (só `SEARXNG_SECRET`, se faltar), `ayanami/web.py`, `ayanami/mcp_tools/web.py`, `ayanami/nuvem_tools.py` e `ayanami/workers/agente.py` (só a injeção do motor), `tests/ayanami/test_web.py`, `tests/deploy/test_compose_searxng.py`
  - Depende de: P0.7
  - Orçamento: ~45k
  - Pronto: CA-P29 verde; CA-P1 com os dois serviços; `test_agente.py`/`test_nuvem.py` verdes.
  - Paralelo: P2.2

- [ ] **P2.2 Miniflux e `rss_*`** — `miniflux` (spec §1, §11), `tailscale serve` 8448, `ayanami/rss.py`,
  `mcp_tools/rss.py`, fonte `miniflux` no coletor e `marcar_lido` no feedback, seção "Miniflux" no
  runbook (banco e papel `miniflux`, OPML).
  - Lê: spec §1 (linha), §4 (linhas `rss_*`), §11 (Miniflux); R4.2; `ayanami/workers/noticias.py` (`grep -n "def \|fonte"`), `ayanami/api/noticias.py` (`grep -n "feedback"`)
  - Escreve: `deploy/ayanami/compose.yml` (só `miniflux`), `deploy/ayanami/host/tailscale.sh` (só 8448), `ayanami/rss.py`, `ayanami/mcp_tools/rss.py`, `ayanami/workers/noticias.py` (só a fonte nova), `ayanami/api/noticias.py` (só o `marcar_lido`), `docs/ayanami/runbook.md` (seção "Miniflux"), `tests/ayanami/test_rss.py`, `tests/deploy/test_compose_miniflux.py`
  - Depende de: P0.7
  - Orçamento: ~50k
  - Pronto: CA-P30, CA-P31 verdes; `test_noticias.py` verde.
  - Paralelo: P2.1

- [ ] **P2.3 `llm-local`, janela e sub-teto "lote"** — serviço `llm-local` (perfil `noite`),
  `noite.sh` + `ayanami-noite.service` + timers, `preparar.sh` (só a instalação), `ayanami/llm_local.py`
  (`LlmLocal`, `Cadeia`, `Adiar`), `BudgetLote` em `custos.py`, `Def noite.lote_llm` (resumo de
  notícias pela `Cadeia`; pesquisas pedidas entram na P3.6).
  - Lê: spec §1 (linha), §7 (linha), §10; design §4.3; R0.3, R4.3, R4.5, D2–D4; `ayanami/custos.py` (linhas 1–130), `deploy/ayanami/vigia/ayanami-vigia.timer`, `deploy/ayanami/host/preparar.sh` (`grep -n "vigia\|ping"`), `ayanami/workers/noticias.py` (`grep -n "resum"`)
  - Escreve: `deploy/ayanami/compose.yml` (só `llm-local` e volume `ayanami-modelos`), `deploy/ayanami/host/noite.sh`, `deploy/ayanami/host/ayanami-noite.service`, `deploy/ayanami/host/ayanami-noite-subir.timer`, `deploy/ayanami/host/ayanami-noite-descer.timer`, `deploy/ayanami/host/preparar.sh` (só a instalação), `ayanami/llm_local.py`, `ayanami/custos.py` (só `BudgetLote`), `ayanami/workers/lote_llm.py`, `ayanami/fila.py` (só a linha), `tests/ayanami/test_llm_local.py`, `tests/ayanami/test_custos_lote.py`, `tests/deploy/test_noite.py`
  - Depende de: P0.7
  - Orçamento: ~60k
  - Pronto: CA-P3, CA-P24–CA-P27, CA-P34 (parte do import) verdes; `test_custos.py` verde.
  - Paralelo: P2.4, F.5

- [ ] **P2.4 Bench e A/B** — `scripts/ayanami/llm_bench.sh`, `scripts/ayanami/ab_llm.py`, 30 amostras
  sintéticas por tarefa (notícia, e-mail, diário, cenário da aula) em `tests/fixtures/ab/` (sem dado real
  do Pedro), formato da nota em `docs/spikes/ayanami-plataforma-ab.md` (preenchido no F.4).
  - Lê: spec §10 (Bench e A/B), §13 (S1, M8); R4.4
  - Escreve: `scripts/ayanami/llm_bench.sh`, `scripts/ayanami/ab_llm.py`, `tests/fixtures/ab/**`, `docs/spikes/ayanami-plataforma-ab.md`, `tests/ayanami/test_ab_llm.py`
  - Depende de: P0.7 (só pela ordem das ondas; não toca nada dela)
  - Orçamento: ~30k
  - Pronto: CA-P28 verde.
  - Paralelo: P2.3, F.5

- [ ] **P2.5 E-mail IMAP só leitura (D7b)** — migração `007_email.sql`; `ayanami/workers/email.py`
  (IMAP injetado, `readonly`, `BODY.PEEK`, comandos proibidos, classificação pela `Cadeia`, regra de
  boleto), `email.vencimentos`, `mcp_tools/email.py` (2 tools), 3 linhas `Def`, seção `vencimentos` no
  bom dia, mapeamento do evento `vencimento` no push.
  - Lê: spec §3 (linha 007), §4 (linhas), §7 (linhas), §12; R4.6, R4.7, D7b; `ayanami/llm_local.py` (`grep -n "class \|def "`), `ayanami/workers/bom_dia.py` (`grep -n "def \|secoes"`), `ayanami/push.py` (`grep -n "TIPO_DE_EVENTO"`)
  - Escreve: `ayanami/migrations/007_email.sql`, `ayanami/workers/email.py`, `ayanami/mcp_tools/email.py`, `ayanami/fila.py` (só as 3 linhas), `ayanami/workers/bom_dia.py` (só a seção `vencimentos`), `ayanami/push.py` (só a linha de `TIPO_DE_EVENTO`), `tests/ayanami/test_email.py`
  - Depende de: P2.3, P3.1 (e, pela numeração, 004–006 no `main`)
  - Orçamento: ~55k
  - Pronto: CA-P32, CA-P33 verdes; CA-P6 completo (004–007).
  - Paralelo: —

## Fase P3 — Condessa noturna

- [ ] **P3.1 Bom dia (molde)** — migração `004_bom_dia.sql`; `ayanami/workers/bom_dia.py` (spec §9:
  clima, notícias, servidor, aula/pesquisas/vencimentos **opcionais**, placar; `faltou` só do que devia
  estar), Kokoro pelo `ayanami-voz`, evento `bom_dia.pronto` (mapeado no push), primeira presença
  (`tocado`), router `ayanami/api/bom_dia.py` (troca o stub), `Def noite.bom_dia`, frases `bom_dia.*`.
  - Lê: spec §3 (linha 004), §6 (linhas bom dia), §7 (linha), §9 (Bom dia); R3.1, R3.6, R3.7; `ayanami/workers/voz.py` (`grep -n "def "`), `ayanami/turnos.py` (`grep -n "presen"`), `ayanami/hub.py` (`grep -n "presen\|def "`), `ayanami/frases.yaml` (`grep -n "^[a-z]"`), `ayanami/push.py` (`grep -n "TIPO_DE_EVENTO"`)
  - Escreve: `ayanami/migrations/004_bom_dia.sql`, `ayanami/workers/bom_dia.py`, `ayanami/api/bom_dia.py`, `ayanami/fila.py` (só a linha), `ayanami/frases.yaml` (só `bom_dia.*`), `ayanami/hub.py` (só o gancho de primeira presença), `ayanami/push.py` (só a linha de `TIPO_DE_EVENTO`), `tests/ayanami/test_bom_dia.py`, `tests/ayanami/api/test_bom_dia.py`
  - Depende de: P2.1, P2.2
  - Orçamento: ~60k
  - Pronto: CA-P17 (sem a frase do LLM), CA-P18, CA-P19 verdes.
  - Paralelo: F.4

- [ ] **P3.2 A Condessa do PC toca o bom dia** — no PC, ao receber `bom_dia.pronto` pelo elo, baixa
  `/v1/bom-dia/hoje` e o `.opus`, toca pela saída de voz atual e mostra o card no HUD (aviso existente);
  adia se houver jogo.
  - Lê: spec §9 (Bom dia, último trecho); `magi/elo/` (`grep -rn "EventoTipo\.\|def _on_evento\|evento"`), `magi/elo/mensagens.py` (EventoTipo)
  - Escreve: o handler de evento do elo no PC (arquivo apontado pelo grep, só o ramo novo) e `tests/elo/test_bom_dia_pc.py`
  - Depende de: P3.1
  - Orçamento: ~40k
  - Pronto: elo falso: evento → 1 download + 1 reprodução falsa; segundo evento no dia ignorado; jogo ativo adia.
  - Paralelo: P3.3, P3.4

- [ ] **P3.3 Diário** — migração `005_diario.sql` (`learning_obs`, `diario`); `ayanami/workers/diario.py`
  (`noite.diario`, semana no domingo, só `Cadeia` com `llm-local`), `ayanami/prompts/diario.md`, router
  `ayanami/api/learning.py` (`POST /v1/learning/obs`, troca o stub), `mcp_tools/pessoal.py`
  (`memoria_diario`), `Def noite.diario`. Deixa o gancho `houve_pratica(dia)` (spec §9) **pronto e testado**
  no fim do `noite.diario`, defer só se o `Def noite.aula` existir (a P3.5 cria).
  - Lê: spec §3 (linha 005), §4 (linha), §6 (linha), §7 (linha), §9 (Diário, Aula: só o `if`), §10 (Cadeia); R3.2, R3.3; `ayanami/llm_local.py` (`grep -n "def \|class "`), `ayanami/workers/embeddings.py` (`grep -n "def "`)
  - Escreve: `ayanami/migrations/005_diario.sql`, `ayanami/workers/diario.py`, `ayanami/prompts/diario.md`, `ayanami/api/learning.py`, `ayanami/mcp_tools/pessoal.py`, `ayanami/fila.py` (só a linha), `tests/ayanami/test_diario.py`, `tests/ayanami/api/test_learning_obs.py`
  - Depende de: P2.3
  - Orçamento: ~55k
  - Pronto: CA-P20, CA-P22 (parte da rota) verdes; `houve_pratica` com 2 casos (`pg`).
  - Paralelo: P3.2, P3.4

- [ ] **P3.4 `learning_sync` no PC** — `magi/elo/learning_sync.py` (lê `learning_*` do `magi-pg` só com
  `SELECT`, posta `/v1/learning/obs` com o token `pc`, idempotente por `uid`), timer de usuário
  `deploy/pc/magi-learning-sync.{service,timer}` (não em `hud/system/`).
  - Lê: spec §9 (Diário, último trecho), §6 (linha); `magi/learning/repo.py` (`grep -n "def \|class "`), `magi/elo/` (cliente HTTP com token: `grep -rln "Authorization"`)
  - Escreve: `magi/elo/learning_sync.py`, `deploy/pc/magi-learning-sync.service`, `deploy/pc/magi-learning-sync.timer`, `tests/elo/test_learning_sync.py`
  - Depende de: P3.3 (contrato da rota; pode começar com a rota da spec e Ayanami falsa)
  - Orçamento: ~35k
  - Pronto: CA-P22 (parte do PC) verde; nada toca o `magi-pg` real nos testes.
  - Paralelo: P3.2, P3.3

- [ ] **P3.5 Aula do dia (só com prática)** — migração `006_aula.sql`; `ayanami/workers/aula.py`
  (`noite.aula`: 5 frases, cenário pela `Cadeia`, SM-2, áudio Kokoro, evento `aula.pronta`),
  `ayanami/sm2.py`, `Def noite.aula` **sem cron**; liga o defer no `houve_pratica` da P3.3; seção `aula`
  do bom dia lê `aulas`.
  - Lê: spec §3 (linha 006), §7 (linha), §9 (Aula); R3.3; `ayanami/workers/diario.py` (`grep -n "houve_pratica\|defer"`), `ayanami/workers/bom_dia.py` (`grep -n "aula"`)
  - Escreve: `ayanami/migrations/006_aula.sql`, `ayanami/workers/aula.py`, `ayanami/sm2.py`, `ayanami/workers/diario.py` (só o defer), `ayanami/fila.py` (só a linha), `ayanami/workers/bom_dia.py` (só a leitura de `aulas`, se faltar), `tests/ayanami/test_aula.py`, `tests/ayanami/test_sm2.py`
  - Depende de: P3.3, P3.4 (as obs chegando), P3.1
  - Orçamento: ~50k
  - Pronto: CA-P21 verde (sem prática → zero chamadas a `Cadeia`/Kokoro/`BudgetLote`).
  - Paralelo: —

- [ ] **P3.6 Pesquisa sob pedido e humor no bom dia** — intent "prepare pra amanhã X" → tarefa
  `pesquisa` `modo=profundo`/`origem=pedido` (frases no catálogo de intents da ponte/nuvem que o grep
  apontar); `pesquisar` recusa `profundo` sem `origem="pedido"`; `agente.pesquisar_profundo`
  (`ayanami/workers/pesquisa_profunda.py`, `trafilatura`, `usd_max` no `BudgetLote`), o `noite.lote_llm`
  processa só as pendentes pedidas, evento `pesquisa.pronta`, seção `pesquisas` no bom dia; frase de
  humor do bom dia pela `Cadeia` (≤ 60 s).
  - Lê: spec §7 (linha), §9 (Pesquisa sob pedido; Bom dia, humor), §10 (Cadeia, BudgetLote); R3.4; `ayanami/workers/agente.py` (`grep -n "def \|pesquisar"` e o corpo de `pesquisar`), `ayanami/web.py`, `ayanami/workers/bom_dia.py` (`grep -n "def \|humor\|pesquis"`), intents (`grep -rn "pesquis" ayanami/*.yaml ayanami/turnos.py`)
  - Escreve: `ayanami/workers/agente.py` (só o modo profundo e a recusa), `ayanami/workers/pesquisa_profunda.py`, `ayanami/workers/lote_llm.py` (só as pendentes pedidas), `ayanami/workers/bom_dia.py` (só humor e pesquisas), o arquivo de intents/frases (só `pesquisa_amanha`), `ayanami/fila.py` (só a linha), `tests/ayanami/test_pesquisa_profunda.py`, `tests/ayanami/test_bom_dia_humor.py`
  - Depende de: P2.1, P2.3, P3.1
  - Orçamento: ~55k
  - Pronto: CA-P23 e a parte LLM do CA-P17 verdes; `test_agente.py` verde. `trafilatura` faltando → anote (Sobras).
  - Paralelo: —

## Fase F — Precisa do Pedro

- [x] **F.1 Decisões D1–D14 (precisa do Pedro)** — feito pela aprovação de 2026-10-29
  ([APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md)); gravado no requirements (Decisões) e na spec
  (§2, DSP7, DSP8) por esta revisão.

- [ ] **F.2 Deploy do perfil "node 2 inteiro", Beszel e ping (precisa do Pedro)** — Pedro: `COMPOSE_FILE`
  com o override, deploy pela CI, `tailscale serve` 8447/8448, alertas do Beszel na UI com notificação
  `telegram://`, agente Beszel no PC, conta healthchecks.io (`HC_PING_URL`, `[plataforma]
  ping_ligado=true`, instala `ayanami-ping.timer`); mede repouso 24 h (M1) e latência com/sem lote (M2).
  - Lê: spec §1, §8, §13 (M1, M2); runbook seção "Beszel e ping"
  - Escreve: `docs/spikes/ayanami-plataforma-m1-m2.md`, `specs/ayanami-plataforma/tasks.md` (marcar)
  - Depende de: P0.7, P1.1
  - Orçamento: ~15k do agente + Pedro
  - Pronto: M1 ≤ 2,5 GiB em repouso; CA-P1 confirmado no `docker compose config` real; um ping visto no healthchecks.io.
  - Paralelo: P2.1, P2.2

- [ ] **F.3 E-mail IMAP (D7b) (precisa do Pedro)** — Pedro gera a senha de app (2FA), escolhe as
  pastas, põe `IMAP_*` no `.env`, liga `[email]` e, se quiser, `email-ler` no token da Condessa; confere
  uma semana de classificação.
  - Lê: spec §12
  - Escreve: `specs/ayanami-plataforma/tasks.md` (marcar)
  - Depende de: P2.5, F.4
  - Orçamento: ~5k do agente + Pedro
  - Pronto: `email_importantes` real responde; nenhum corpo no banco (consulta do Pedro).
  - Paralelo: —

- [ ] **F.4 LLM local: S1 e A/B (D2) (precisa do Pedro)** — com a P2.3 no ar: Pedro baixa o Qwen3-4B
  para o volume `ayanami-modelos`, roda `llm_bench.sh` (S1) e o RTF do Kokoro em 4 vCPU; roda
  `ab_llm.py` com 30 amostras reais por tarefa (M8) e dá a nota; liga `[llm_local]` e põe as aprovadas em
  `tarefas_aprovadas`. O agente fecha a tabela do design §4.2 com os números.
  - Lê: spec §10, §13 (S1, M8); `docs/spikes/ayanami-plataforma-ab.md`
  - Escreve: `docs/spikes/ayanami-plataforma-s1.md`, `docs/spikes/ayanami-plataforma-ab.md`, `specs/ayanami-plataforma/design.md` (só a tabela §4.2), `specs/ayanami-plataforma/tasks.md` (marcar)
  - Depende de: P2.3, P2.4
  - Orçamento: ~20k do agente + Pedro
  - Pronto: S1 e M8 registrados; `tarefas_aprovadas` decidida.
  - Paralelo: P3.1

- [ ] **F.5 Feeds do Miniflux (precisa do Pedro)** — Pedro cria o banco e o papel `miniflux` (runbook) e
  manda o OPML ou os feeds iniciais; liga `[rss]`.
  - Lê: spec §11 (Miniflux); runbook seção "Miniflux"
  - Escreve: `specs/ayanami-plataforma/tasks.md` (marcar)
  - Depende de: P2.2, F.2
  - Orçamento: ~5k do agente + Pedro
  - Pronto: `rss_novidades` real responde; o coletor traz entradas `miniflux`.
  - Paralelo: P2.3, P2.4

- [ ] **F.6 Validação, medições e documentação (precisa do Pedro)** — 20 dias de uso: M2, M5–M7, M9 da
  spec §13 (latência, bom dia ≥ 95%, custo `lote`, portas, aula zero-token sem prática); o agente escreve
  a nota e a seção "Plataforma" do `docs/GUIA.md` (o que cada tool faz, como pedir uma pesquisa, onde ver
  Beszel/Miniflux).
  - Lê: requirements (Critérios de sucesso, revisão), spec §13; notas dos F anteriores
  - Escreve: `docs/spikes/ayanami-plataforma-validacao.md`, `docs/GUIA.md` (só a seção nova), `specs/ayanami-plataforma/tasks.md` (marcar)
  - Depende de: todas as P e F.2–F.5
  - Orçamento: ~25k do agente + Pedro
  - Pronto: critérios de sucesso 1, 2, 5, 6, 7 medidos e anotados (ou o desvio com plano).
  - Paralelo: —

## Cobertura dos critérios (CA-P1..P34)

| CA | Tarefa | CA | Tarefa |
| --- | --- | --- | --- |
| P1, P2 | P0.1 ✓ + P0.7 (16 GiB) + cada tarefa que cria serviço | P17 | P3.1 (molde) + P3.6 (humor, pesquisas) |
| P3 | P2.3 | P18, P19 | P3.1 |
| P4, P5 | P0.5 ✓ + P0.7 | P20 | P3.3 |
| P6 | P3.1, P3.3, P3.5, P2.5 (cada uma a sua; completo na P2.5) | P21 | P3.5 (+ `houve_pratica` na P3.3) |
| P7, P8, P9 | P0.2 ✓ + P0.7 | P22 | P3.3 (rota) + P3.4 (PC) |
| P10 | P0.3 ✓ + P0.7 (origens) | P23 | P3.6 |
| P11 | P0.7 | P24–P27 | P2.3 |
| P12 | cada tarefa com `Def` nova | P28 | P2.4 |
| P13 | P0.5 ✓ | P29 | P2.1 |
| P14 | P0.4 ✓ + P0.7 (Telegram, sem webhook) | P30, P31 | P2.2 |
| P15, P16 | P1.1 | P32, P33 | P2.5 |
| P34 | P2.3 (import) + cada tarefa nova em `ayanami/` mantém | | |

Medições ao vivo (spec §13): S1, M8 → F.4 · M1, M2 → F.2 · M2, M5–M7, M9 → F.6. Critérios de sucesso
(revistos): 1, 2 → F.2; todos → F.6.

## Sobras

(agentes anotam aqui o que faltou no pacote ou ficou para depois)

- Síntese: o celular (condessa-celular) não tem tela para o card do bom dia nem para o audiolivro; o
  player entra só no PWA (P3.5). Pedir uma tarefa A* no SDD condessa-celular quando a P3.1 estiver no `main`.
- O diário (P3.2) só enxerga o que passa pela Ayanami (turnos da nuvem e da ponte, tarefas, sessões dev,
  incidentes, `learning_obs`); conversas só do PC ficam de fora até haver sincronização (decidir depois).
- `sqlglot`, `tree-sitter-language-pack`, `trafilatura` e (opcional) `ebooklib` ainda não estão no
  `pyproject.toml`: o Pedro adiciona no extra `ayanami`/`ayanami-ml` antes da onda 6–9 (ninguém roda
  `uv lock` por agente).
- Digests das imagens novas (`@sha256:`) são fixados por cada tarefa de serviço com o valor do dia; sem
  rede no agente, deixar `@sha256:PREENCHER` falha o CA-P2 de propósito e vira item do F.2.
- P0.1: o CA-P2 ("nenhum serviço monta `docker.sock`") foi lido como "nenhum serviço **novo**": o
  `worker-agendado` segue com o socket da central (CA-Y29) até a P2.6 decidir; `migrar` (perfil `ops`)
  fica fora da exigência de `mem_limit`/`cpus`/`cpu_shares` do CA-P1 (a tabela §1 só dá o `cpuset`).
  Serviço novo: acrescente a linha em `ORCAMENTO`/`LOTE` de `tests/deploy/test_compose_inteiro.py`.
- P0.5: `[mcp] escopos` sem a chave vale o D13, mas o `ayanami.example.toml` segue com `["ler", "tarefas"]`
  porque `tests/ayanami/test_config.py::test_exemplo_valido` (fora do Escreve) confere isso; trocar os dois
  juntos numa limpeza (ou o Pedro no F.1). Os CA-P4/CA-P5 ficaram em `tests/ayanami/test_config_plataforma.py`.
- P0.5: segredos da plataforma (`SEGREDOS_FRENTES`) nunca entram em `faltando`; sem eles a frente vai para
  `Segredos.desligadas` (`frente_ligada("ci")`) com aviso só de nomes. `GATUS_URL_*` fica para a P2.1.
- P0.5: os `EventoTipo` novos (`incidente.aberto`… `vencimento`) não estão no `TIPO_DE_EVENTO` do push
  (sem tipo → não empurra): quem emite (P1.1, P2.3, P3.1–P3.3, P4.5) mapeia no mesmo commit. O PC antigo
  rejeita tipo desconhecido no decodificador do elo: o magi-core precisa ser reiniciado (Pedro) antes de a
  Ayanami emitir esses eventos.
- P0.5: `push.enviar(..., urgencia=)` sobrescreve o `Urgency` e põe `urgencia` no payload; o teste é só de
  unidade (`com_urgencia`); o caminho com `pg` fica para a P2.3 (CA-P22/P23).
- P0.2: o filtro do `tools/list` por token (DSP4) vale só para as tools dos módulos
  `ayanami/mcp_tools`; as antigas (`noticias_*`, `tarefa_*`, `tv_acao`, `memoria_gravar`) seguem listadas
  como antes, porque a CA-Y26 (`tests/ayanami/test_mcp.py`, fora do Escreve) espera `tarefa_criar` na lista
  de um token só `ler`. Filtrar tudo exige mudar a CA-Y26 e o DSP4 juntos (decisão do Pedro).
- P0.2: `/v1/ops/alerta` está em `ESCOPO_DE_ROTA` como `NENHUM` (sem token de dispositivo); o bearer
  `OPS_WEBHOOK_TOKEN` (DSP7) e a exceção do limite 60/min ficam na P2.3. Os routers stub usam `rota_stub`
  (501) em vez de `router` vazio, porque o teste da tabela exige rota para cada linha.
- P0.2: os stubs MCP não têm parâmetros (só `srv.chamar` → `nao_implementado`); cada dona põe a entrada
  da tabela §4 e chama `srv.chamar(..., recurso=<projeto|pasta>, livre=<sql|consulta>)` para o `alvo=`/`q=`.


- **Revisão 2026-10-29 (escopo aprovado):** as Sobras acima que citam `ci`, sessões, código, node 1,
  Gatus, incidentes, `sqlglot`/`tree-sitter-language-pack`/`ebooklib`, audiolivro ou `/v1/ops/alerta`
  ficaram **sem efeito** (frentes recusadas); o que delas está no código sai na P0.7. Continuam valendo:
  o diário só enxerga o que passa pela Ayanami; `trafilatura` falta no `pyproject.toml` (P3.6); digests
  `@sha256:` por tarefa; o magi-core precisa ser reiniciado pelo Pedro antes de a Ayanami emitir os
  `EventoTipo` novos; o filtro do `tools/list` por token só nas tools dos módulos (CA-Y26).
- **Para o orquestrador (não é tarefa de agente):** `pymupdf` ficou no `pyproject.toml` sem uso depois da
  remoção do modo audiolivro (2c621e3); tirar exige `uv lock` — fazer junto com a entrada da
  `trafilatura` (P3.6), numa só troca de lock.
- **Tarefa A\* no condessa-celular** (card do bom dia no app) segue pendente; o player de audiolivro saiu
  do plano.
- **P0.7 (2026-10-29):** o deploy não copia o `ayanami.toml` (só o `preparar.sh` avisa se faltar; o real é
  feito à mão a partir do exemplo), então o do node 2 pode ter `[ci]`/`[sessoes]`/`[codigo]`/`[node1]`/
  `[sandbox]`/`[ops]`/`[audiolivro]`/`[gateway]`. O config aceita e ignora essas seções com aviso
  (`config.SECOES_PODADAS`, uma versão; o `[ops] ping_ligado` antigo **não** migra: vai para
  `[plataforma]` à mão). **Orquestrador/Pedro:** conferir `grep -n "^\[" /opt/ayanami/ayanami.toml` no
  node 2 antes do deploy, tirar as seções podadas e, na versão seguinte, apagar `SECOES_PODADAS`. O vigia
  manda as resoluções pelo Telegram (`ativas` no `vigia.json`; a chave `webhook` antiga é ignorada). O
  `EventoTipo` perdeu `incidente.*`/`ci.*` (nada os emitia): o magi-core em produção não precisa reiniciar
  por isso, só pelos tipos novos (Sobra da P0.5).

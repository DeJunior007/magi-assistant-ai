# Requisitos — Ayanami plataforma (o node 2 inteiro como MCP/cérebro)

Fonte: pedido do Pedro de 2026-10-28 ("usar o máximo potencial da VPS como MCP/cérebro da Ayanami",
depois de derrubar o Minecraft) e os brainstorms em [brainstorm/](brainstorm/): contexto,
1 MCP de programação, 2 serviços pessoais, 3 infra/ops e 4 Condessa esperta. Este arquivo é o
**PRD**. A arquitetura está em [design.md](design.md). Contratos e tarefas virão em `spec.md`/`tasks.md`.
Constrói **sobre** o SDD [ayanami-central](../ayanami-central/requirements.md) (API, fila procrastinate,
workers, MCP em `/mcp/`, backups Y4.2, vigia, modo nuvem, SSE/Web Push) e sobre o ntfy do SDD
[condessa-celular](../condessa-celular/design.md) §6. Não repete o que já está lá.

Critérios em EARS, como na central:
- **X DEVE …**: vale sempre. **QUANDO** gatilho, **X DEVE** …: reação a um evento.
- **ENQUANTO** estado, **X DEVE** … · **SE** falha, **ENTÃO** … · **ONDE** opção ligada, …

Numeração: `R<frente>.<n>`, com frentes F0–F4. As decisões deste SDD são `D1…D14`. As da central
aparecem como "central D8", "central D11" etc.

> **Revisão 2026-10-29 (escopo aprovado).** O Pedro aprovou o escopo em
> [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md), que **manda** sobre este arquivo. Princípio: a
> Condessa e a Ayanami são **assistentes pessoais**; os produtos dele (MultiVideos, gold-crm, wedding,
> node 1, sites da Vercel) ficam fora — a assistente não monitora, não lê banco, não faz backup, não
> mexe neles. E não se programa mais "por dentro" da Condessa.
>
> - **Fica:** F0 base (perfil node 2 inteiro, janela, cessão, MCP único, redator, vigia), Beszel **só
>   node 2 + PC**, ping externo (healthchecks.io), F3 (bom dia, diário, aula **condicionada**, pesquisa
>   **só sob pedido**), F4 inteira (SearXNG, Miniflux, `llm-local` + bench/A-B, e-mail IMAP só leitura).
> - **Sai (recusado):** a F1 inteira (R1.1–R1.9: `ci_*`, sessões do Claude Code, `codigo_*`,
>   `sql_ler`/sandbox, Bugsink), R2.1–R2.5 e R2.7–R2.9 (backup do node 1, `sandbox-db`, Gatus,
>   `/v1/ops/alerta`, incidentes, `ops_*`), R3.5 (audiolivro — e o modo audiolivro sai também da
>   Condessa do PC, noutra tarefa), R0.9 (gateway D14) e a parte do runner da R0.4 (D9).
> - Onde o texto abaixo (Objetivo, Escopo, Duplicatas, Cenários) ainda citar CI, sessões, código,
>   node 1, Gatus, incidentes, Bugsink, runner, gateway ou audiolivro, **vale esta revisão**: está
>   fora. Os brainstorms ficam como registro.
> - Critérios de sucesso revistos: (1) repouso ≤ 2,5 GiB e soma dos `mem_limit` ≤ 16 GiB; (2) igual;
>   (3) e (4) **saem** (eram node 1/Gatus); (5) e (6) iguais; (7) nenhuma porta nova pública e nada
>   toca o node 1.

## Glossário

| Termo | Significado |
| --- | --- |
| Perfil "node 2 inteiro" | Novo override do Compose que substitui o perfil enxuto `compose.node2.yml` (Y1.0b: núcleos 6–7, ~6,4 GiB), feito para quando o node 2 era dividido com o Minecraft. |
| Janela noturna | Horário em que o lote pesado pode usar até 6 vCPU (padrão 00h–07h, D3). |
| Lote | Trabalho não urgente agendado na janela: LLM local, restore do sandbox, render de áudio, indexação de código. |
| `llm-local` | Container `llama-server` (llama.cpp) que sobe só na janela (D2). Reabre a central D8, opção (b). |
| `sandbox-db` | Postgres no node 2 que recebe a cópia **mascarada** dos bancos de produção do node 1. |
| Porta única só-leitura | Acesso do node 2 ao node 1 por usuário `ayanami-ro` com verbos em lista branca e papel Postgres `ayanami_ro` (D5). |
| Sessões dev | Diário das sessões do Claude Code (brainstorm 1, ideia 2). Tabela `sessoes_dev`, para não colidir com o **diário da Condessa** (tabela `diario`, F3). |
| Incidente | Um ou mais alertas agrupados pela Ayanami (deduplicados e correlacionados), com início, fim e resumo. |

## Problema

1. O node 2 está quase ocioso: a Ayanami usa ~320 MiB e ~3% de CPU de 8 vCPU e 23 GiB. O perfil
   enxuto ainda a confina aos núcleos 6–7, mas desde 2026-10-28 a VPS é toda dela.
2. **O node 1 (produção de clientes) não tem backup** nem alerta de disco/fila. Hoje o Pedro só
   descobre uma queda quando o cliente reclama.
3. O Claude Code gasta dezenas de milhares de tokens em `gh run view --log`, só enxerga o repo
   aberto, não lembra das sessões anteriores e não consulta produção sem SSH.
4. A Condessa é reativa. Nada é preparado enquanto o Pedro dorme: briefing, aula, pesquisa,
   audiolivro.
5. Busca web, notícias e resumo dependem de APIs pagas dentro do teto de US$ 5/mês.

## Objetivo

A Ayanami vira o **único endpoint MCP** do Pedro e o cérebro da Condessa, ocupando o node 2 com
orçamento explícito de RAM e CPU por serviço:
- **de dia**, responde rápido (voz, MCP, alertas) com núcleos reservados;
- **de madrugada**, usa a máquina inteira para o lote (backup e cópia de produção, LLM local, áudio,
  indexação) e deixa tudo pronto às 07h;
- sem nada público, só leitura no node 1 e custo novo de API ≤ US$ 1/mês (D4).

## Escopo

**Dentro** (cinco frentes):
- **F0 base:** perfil "node 2 inteiro", orçamento por serviço, prioridades de CPU, janela noturna,
  ntfy no perfil (o do condessa-celular), endpoint MCP único com escopos novos e auditoria, e
  gateway opcional para sub-servidores MCP de terceiros.
- **F1 dev/MCP:** `ci_*` (CI e deploys de todos os repos), sessões dev do Claude Code, `codigo_*`
  (busca semântica multi-repo sobre o espelho dos repos), `sql_ler` (cópia mascarada da produção),
  `prod_erros` (Bugsink, opcional).
- **F2 ops:** backup por pull do Postgres do node 1 com teste de restore, Gatus, Beszel, alerta
  inteligente (incidentes), "SRE de bolso" (`ops_*`) e ping externo (vigia do vigia).
- **F3 Condessa noturna:** bom dia pré-renderizado, diário da Condessa, aula do dia, pesquisa
  noturna e audiolivro pré-renderizado.
- **F4 serviços pessoais:** SearXNG, Miniflux, LLM local na janela noturna e e-mail IMAP só leitura.

**Fora de escopo** (registrado para não voltar sem decisão):
- torrent e *arr, Jellyfin. Home Assistant na VPS (se houver casa além das TVs, o HA fica em casa).
  Immich, por ora (disco e backup). n8n e Node-RED (a fila procrastinate já é o orquestrador).
- Paperless-ngx, Radicale, Audiobookshelf, Syncthing, Vaultwarden, Memos, Actual/Firefly, Karakeep,
  Changedetection: ficam para depois, sob demanda. O orçamento deixa folga para eles.
- Condessa Engine e revisor noturno com `claude -p` (são do SDD `condessa-engine`), `sandbox_executar`,
  Playwright headless, `docs_*`, `laravel_ops`.
- Logs centralizados (Loki, VictoriaLogs), Prometheus/VictoriaMetrics/Grafana, Uptime Kuma, status
  page pública, registry Zot, Trivy, SOPS e standby frio do MultiVideos: todos ficam fora desta rodada.
- **Qualquer escrita no node 1.** Nenhum verbo de escrita, nem "reiniciar worker".

## Duplicatas resolvidas entre os brainstorms

| Aparece em | Fica como | Por quê |
| --- | --- | --- |
| Gatus (2 #4, 3 #2), `site_*` (1 #10) | **Gatus** único, em F2 | YAML versionado, ~40 MiB |
| LLM local (2 #5, premissas do 4, central D8) | **`llm-local`** único (F4), consumido por F3 e F2 | um container, uma janela |
| SearXNG (2 #2), `web_*` (1 #19), busca da pesquisa (4 #4) | **SearXNG** (F4) | a pesquisa noturna o usa |
| Backup do node 1 (3 #1) e `sql_ler` (1 #4) | **um pull só por noite**: o mesmo dump vai ao restic e ao `sandbox-db` | o restore diário é o teste de restore |
| GlitchTip+Loki (1 #5) e Bugsink (3 #12) | **Bugsink** (opcional, D8) | 1 container, ~300 MiB |
| `ci_*` (1 #1), rastreador de deploys (3 #10), `ops.ci` (3 #5) | `ci_*` (F1) consumido por `ops_status` | uma coleta |
| Espelho Forgejo (1 #13) e espelho noturno (3 #7) | `git clone --mirror` num volume (F1), sem Forgejo | serve `codigo_*` e o backup |
| Beszel (3 #3), `metricas_*` (1 #18), VM+Grafana (3 #17) | **Beszel** (F2) | o mais leve |
| Vigia do node 1 (4 #17), SRE de bolso (3 #5) | `ops_*` + incidentes (F2) | — |
| ntfy (2 #1) | o do [condessa-celular §6](../condessa-celular/design.md) | não duplicar |
| "diário" (1 #2 e 4 #2) | `sessoes_dev` (F1) ≠ `diario` (F3) | nomes distintos |

## Usuários e cenários

- **Pedro programando:** "por que o CI do MultiVideos quebrou?" recebe 1–2k tokens com o step,
  o erro e o comando de reprodução. "Já fiz upload em chunks em outro projeto?" volta com trecho e
  caminho. "Quantos posts falharam ontem?" vira um `SELECT` na cópia mascarada, sem SSH.
- **Pedro fora do PC:** o celular recebe "gold-crm fora há 3 min, começou 2 min depois do deploy
  abc123". Quando o problema some, chega "voltou, 7 min fora".
- **Pedro acordando:** a Condessa toca o bom dia já renderizado: clima, duas notícias, servidores
  e backup ok, aula com 5 frases dele, a pesquisa de ontem pronta no card.
- **Condessa:** responde "o que a gente falou semana passada sobre X?" pelo diário. "Tá tudo de pé?"
  responde pelo `ops_status`.

## Critérios de sucesso

1. Em repouso, a plataforma inteira fica ≤ 3 GiB de RAM. A soma dos `mem_limit` fica ≤ 18 GiB e
   sobram ≥ 5 GiB de RAM física mais o swap (tabela de orçamento).
2. De dia, com lote rodando, a latência do `/v1/turno` e das tools MCP não piora mais de 20% contra a
   máquina parada (os núcleos 0–1 nunca recebem lote).
3. O banco de cada projeto do node 1 tem dump diário restaurado com sucesso, ou um alerta sai
   em ≤ 1 h.
4. Uma queda de site gera **um** incidente com resumo em ≤ 5 min, nunca dezenas de mensagens.
5. Às 07h o bom dia está renderizado em ≥ 95% dos dias, mesmo com o PC desligado.
6. O custo novo de API paga fica ≤ US$ 1/mês (sub-teto "lote", D4) e não toca os US$ 2 do modo nuvem.
7. Nenhuma porta nova fica pública (salvo D8). Nenhuma credencial do node 2 vai para o node 1.

## Requisitos funcionais

### R0 — F0 base: perfil, orçamento, janela, MCP único

**R0.1** A Ayanami DEVE ter um override de Compose "node 2 inteiro" (`compose.node2-inteiro.yml`)
que substitui o perfil enxuto. Cada serviço DEVE declarar `mem_limit`, `memswap_limit`, `cpus` e
`cpu_shares` conforme o orçamento consolidado (abaixo). A soma dos `mem_limit` DEVE ficar ≤ 18 GiB.

**R0.2** Os núcleos 0–1 DEVEM ficar livres de lote: todo serviço ou job de lote (`llm-local`, runner,
restore do `sandbox-db`, indexação, render de audiolivro) DEVE rodar com `cpuset` 2–7. Os serviços
interativos (`ayanami-api`, `worker-rapido`, `ayanami-voz` em tempo real, `ayanami-pg`) DEVEM ter
`cpu_shares` maior que qualquer serviço de lote.

**R0.3** ENQUANTO for janela noturna (D3), o lote PODE somar até 6 vCPU. FORA dela, o lote DEVE
somar ≤ 3 vCPU e DEVE ceder: QUANDO a fila `rapida` tiver trabalho pendente há mais de 2 s, os jobs
de lote longos DEVEM pausar entre etapas (checkpoint) até ela esvaziar.

**R0.4** O `llm-local` e o runner self-hosted (D9) DEVEM ser mutuamente exclusivos e subir/descer
por unidade systemd no host (`deploy/ayanami/host/`). Nenhum container da Ayanami DEVE montar
`docker.sock`.

**R0.5** O perfil DEVE incluir o container ntfy definido no [condessa-celular §6](../condessa-celular/design.md),
o mesmo serviço, sem segundo ntfy. A Ayanami DEVE publicar nele os avisos proativos deste SDD por
`push.enviar`, com prioridade por criticidade (R2.8).

**R0.6** Todas as tools novas DEVEM ficar no `/mcp/` existente (um endpoint, um token por
dispositivo). Cada tool DEVE exigir um escopo. Os escopos novos são `dev-ler`, `codigo-ler`,
`ops-ler`, `prod-ler`, `web`, `pessoal-ler` e `email-ler` (D13). `tools/list` DEVE mostrar só as
tools que o token pode chamar.

**R0.7** Toda chamada MCP DEVE ir à `auditoria` existente com dispositivo, tool, escopo, duração e
tamanho da resposta, **sem** o conteúdo. Respostas de `prod-ler` e `email-ler` DEVEM registrar o
projeto/pasta consultado.

**R0.8** Toda resposta de tool que carregue texto de terceiros (log de CI, log de produção, e-mail,
página web) DEVE passar por um redator de segredos (regras tipo gitleaks: tokens, chaves, senhas,
`APP_KEY`) e marcar o texto como dado não confiável.

**R0.9** ONDE D14 = (b), a Ayanami DEVE montar sub-servidores MCP de terceiros atrás do `/mcp/` com
prefixo (`gh_`, …), lista branca de tools no `ayanami.toml`, imagem fixada por digest, descrições
reescritas e nenhuma tool de escrita sem escopo explícito.

**R0.10** O vigia existente DEVE ganhar limiares por serviço do orçamento: QUANDO um serviço passar
de 90% do `mem_limit` por 10 min ou for morto por OOM, o vigia DEVE avisar pelo Telegram (R2.11).

### R1 — F1 dev/MCP — **recusada (2026-10-29)**

Toda a F1 sai (ideias 1–5 da aprovação). Não há `ci_*`, `sessoes_*`, `codigo_*`, `sql_*`, `prod_erros`,
espelhos git nem hook de sessão. O texto antigo está no histórico do git e nos brainstorms.

### R2 — F2 monitoramento do node 2 e do PC (reduzida em 2026-10-29)

R2.1–R2.5 e R2.7–R2.9 saem (node 1, backup/sandbox de produção, Gatus, `/v1/ops/alerta`,
incidentes, `ops_*`). Ficam:

**R2.6** O Beszel (hub no node 2) DEVE coletar métricas de host **só do node 2 e do PC** (agente sem
`docker.sock`). Os alertas (disco, RAM, load) são configurados pelo Pedro na UI e saem pelo bot do
Telegram (shoutrrr `telegram://`); não há webhook para a Ayanami.

**R2.10** O node 2 DEVE mandar, a cada 5 min, um ping ao healthchecks.io (conta do Pedro); sem
`HC_PING_URL`, sai 0 sem rede. É o "a Ayanami parou" visto de fora.

**R2.11** O vigia (R0.10) DEVE avisar as causas novas e as resoluções **pelo Telegram que já usa**;
o webhook para `/v1/ops/alerta` sai (P0.7).

### R3 — F3 Condessa noturna

**R3.1** Às 05h30 (cron na fila agendada), a Ayanami DEVE montar o **bom dia** com clima
(Open-Meteo), notícias que importam (Miniflux/coletor), a saúde do node 2 (o que o `servidor`/vigia
já sabem), a aula (R3.3) se houver, as pesquisas pedidas (R3.4) se houver, vencimentos do e-mail
(R4.7) e o placar da véspera. Texto por molde, com 1 frase de humor do `llm-local` ou, sem ele, da
API no sub-teto "lote". Áudio em Kokoro pronto até 06h. QUANDO houver a primeira presença do dia (PC
ou celular pela ponte de turno), a Condessa DEVE tocá-lo e mostrar o card.

**R3.2** Depois do fechamento das 04h, a Ayanami DEVE escrever o **diário da Condessa** do dia
(5–10 linhas em primeira pessoa mais tópicos, decisões e pendências, com embedding e5) na tabela
`diario`. No domingo DEVE consolidar a semana. A tool é `memoria_diario(dia|busca)`, no escopo
`pessoal-ler`. O diário DEVE ser gerado **só pelo `llm-local`**, salvo opt-in explícito (D2/D4).

**R3.3** A **aula do dia** SÓ DEVE ser gerada QUANDO o Pedro praticou no Learning Mode naquele dia:
uma checagem determinística (`if` sobre `learning_obs` do dia, sem LLM) roda antes; **sem prática, o
job da aula nem é enfileirado — zero token, zero Kokoro**. Com prática: 5 frases dele para reescrever,
1 cenário de roleplay que force o erro mais recorrente e a revisão SM-2 do vocabulário salvo, com o
áudio das frases-modelo pré-renderizado.

**R3.4** A pesquisa noturna SÓ DEVE rodar **sob pedido explícito** do Pedro ("prepare pra amanhã X
pra mim", pela Condessa ou pelo MCP), que cria `tarefa(tipo="pesquisa", modo="profundo",
prazo="amanha")`. **Nada automático:** nenhum job escolhe temas nem cria pesquisa sozinho. A pesquisa
usa o SearXNG (R4.1), extração local (trafilatura), resumo pelo `llm-local` na janela e entrega um
relatório de 1 tela mais 3 frases no bom dia. O orçamento pago é por tarefa.

**R3.5** — recusado (audiolivro; o Pedro assinou Audible).

**R3.6** Toda ação proativa de F3 DEVE registrar a causa ("por que agora") e respeitar o teto de
cenas (≤ 8/h) e o "nunca no meio do jogo" da persona.

**R3.7** SE o lote noturno não terminar uma etapa até 07h, ENTÃO o bom dia DEVE sair com o que
estiver pronto e citar o que faltou. Ele não deve atrasar.

### R4 — F4 serviços pessoais

**R4.1** O SearXNG DEVE rodar só no tailnet, com saída JSON, sem o motor do Google (IP de datacenter)
e com Brave, DuckDuckGo, Bing, Mojeek e Wikipedia. A tool é `web_buscar(q, tempo?)`, escopo `web`.
É o motor padrão da `pesquisar` e do modo nuvem.

**R4.2** O Miniflux DEVE usar um banco próprio no `ayanami-pg`. O worker de notícias DEVE consumir
`entries?status=unread` como fonte, migrando os coletores aos poucos.
Lido ou descartado na Condessa DEVE virar `mark read` no Miniflux. As tools são `rss_assinar(url)`
e `rss_novidades(tema?)`.

**R4.3** ONDE D2 ≠ (a), o `llm-local` DEVE subir só na janela noturna, por unidade systemd do host,
com o modelo da D2, API compatível com OpenAI, só no tailnet interno do Compose, `cpuset` 2–7
(até 6 threads). **Nunca** deve ser usado em tempo real de voz.

**R4.4** Antes de qualquer job trocar API paga pelo `llm-local`, DEVE haver um A/B em 30 amostras
contra o modelo atual por tipo de tarefa (resumo de notícia, classificação de e-mail, diário),
registrado na spec. O tempo de lote por noite DEVE ser medido com `llama-bench -t 6` no node 2.

**R4.5** SE o `llm-local` não estiver de pé, ENTÃO cada job DEVE cair, nesta ordem, em: molde
determinístico; API dentro do sub-teto "lote" (D4); adiar para a noite seguinte. Nada falha em silêncio.

**R4.6** ONDE D7 (b) estiver ligada, um worker DEVE ler IMAP **só leitura**: `BODY.PEEK`,
nunca enviar, mover nem apagar, só nas pastas que o Pedro escolher. DEVE classificar as mensagens
(importante / boleto / promo / ruído) pelo `llm-local` e guardar só remetente, assunto, resumo,
vencimento e embedding, **sem o corpo**. As tools são `email_buscar` e `email_importantes`, no
escopo `email-ler`. O corpo NÃO DEVE ir a API paga sem pedido explícito.

**R4.7** QUANDO um boleto ou vencimento detectado estiver a ≤ 1 dia, a Ayanami DEVE avisar por push
normal e no bom dia.

## Requisitos não funcionais

| Id | Tema | Requisito |
| RNF-P1 | Recursos | Orçamento consolidado abaixo: repouso ≤ 2,5 GiB e soma dos `mem_limit` ≤ 16 GiB. |
| RNF-P2 | Disco | Plataforma ≤ 40 GB dos 221 GB livres. Alerta em 70% do disco do node 2. |
| RNF-P3 | Custo | API nova ≤ US$ 1/mês (sub-teto "lote", D4), separado dos US$ 2 do modo nuvem. Nenhum serviço pago novo. |
| RNF-P4 | Rede | Tudo só no tailnet ou na rede interna do Compose. Nenhuma porta pública nova. |
| RNF-P5 | Produtos | Nada toca o node 1 nem os produtos do Pedro (nem leitura). |
| RNF-P6 | Privacidade pessoal | Diário e e-mail ficam só no node 2 e no backup cifrado. Por padrão o LLM é local. |
| RNF-P7 | Operação | Zero operação manual diária. Tudo pela CI/CD, pelo vigia e pelo ping. Imagens fixadas por versão ou digest. |
| RNF-P8 | Testes | O mesmo regime do repo: relógio e rng injetados, sem rede real, sem LLM pago. |
| RNF-P9 | Proibições | Nada de `docker.sock` em container. Nada em `magi-pg`. Sem deploy fora da CI. |


## Orçamento de recursos consolidado (node 2: 8 vCPU, 23 GiB, swap 8 GiB, 221 GB livres)

Refeito em 2026-10-29 para o escopo aprovado (sem `sandbox-db`, Gatus, Bugsink, runner, espelhos git
nem áudio de audiolivro). Estimativas a confirmar com `docker stats` e o vigia; o pico é o `mem_limit`.

| Serviço | Frente | RAM repouso | RAM pico (`mem_limit`) | CPU (`cpus`) | `cpu_shares` | `cpuset` | Disco |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `ayanami-pg` (pgvector, Miniflux, diário, e-mail) | F0 | 0,40 | 3,0 | 2 | 1024 | — | 10 GB |
| `ayanami-api` (+ MCP) | F0 | 0,20 | 1,0 | 1 | 1024 | — | — |
| `worker-rapido` | F0 | 0,10 | 0,5 | 1 | 1024 | — | — |
| `worker-agendado` (crons, pulls, IMAP) | F0 | 0,15 | 1,0 | 1,5 | 512 | — | — |
| `worker-lento` (e5, trafilatura, STT) | F0/F3 | 0,15 | 3,5 | 4 | 256 | 2–7 | 6 GB modelos |
| `ayanami-voz` (Kokoro: bom dia, aula) | F3 | 0,10 | 1,5 | 4 | 1024 | — | 1 GB áudio |
| `llm-local` (Qwen3-4B Q4, só na janela) | F4 | 0 | 3,5 | 6 | 128 | 2–7 | 3 GB |
| `searxng` + `valkey` | F4 | 0,25 | 0,5 | 1,25 | 512 | — | 0,2 GB |
| `miniflux` | F4 | 0,05 | 0,25 | 0,5 | 512 | — | (no pg) |
| `beszel` hub + agente local | F2 | 0,06 | 0,2 | 0,75 | 512 | — | 0,5 GB |
| `ntfy` (do condessa-celular) | F0 | 0,03 | 0,125 | 0,5 | 1024 | — | 0,1 GB |
| SO + Docker + Tailscale | — | 0,60 | 0,8 | — | — | — | logs 2 GB |
| **Total** | | **≈ 2,1 GiB** | **≈ 15,9 GiB** (15,1 de `mem_limit` + SO) | | | | **≈ 23 GB** |

Leitura: a soma dos `mem_limit` (≈ 15,1 GiB) deixa ≈ 7 GiB de RAM física livre mais 8 GiB de swap. O
lote da janela é sequencial (design §4): `llm-local` e `worker-lento` não picam juntos. Com um 8B
(D2 d), o `llm-local` vai a 6g e a soma a ≈ 17,6 GiB: ainda cabe, mas fica fora do padrão.

## Decisões (decididas em 2026-10-29 — [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md))

- **D1 — Perfil "node 2 inteiro".** **Decidido 2026-10-29: (a), trocar agora** (`compose.node2-inteiro.yml`);
  o Minecraft não volta (dados parados em `/opt/minecraft/data`).
- **D2 — LLM local.** **Decidido 2026-10-29: (b)** `llama-server` + **Qwen3-4B Q4_K_M** só na janela,
  com bench e A/B (R4.4) antes de qualquer tarefa trocar API pelo local.
- **D3 — Janela noturna.** **Decidido 2026-10-29: 00h–07h** (lote ≤ 6 vCPU; fora dela ≤ 3 vCPU).
- **D4 — Sub-teto "lote" de API.** **Decidido 2026-10-29: (a) US$ 1/mês**, separado dos US$ 2 do modo
  nuvem; local primeiro; diário e e-mail nunca vão à API sem opt-in.
- **D5 — Porta única no node 1.** **Decidido 2026-10-29: não** (produtos separados).
- **D6 — `sql_ler`/cópia mascarada.** **Decidido 2026-10-29: não.**
- **D7 — Credenciais externas.** (a) **B2 para o node 1: não** (decidido 2026-10-29; o B2 do backup
  da própria Ayanami segue na central Y4.2). (b) **E-mail IMAP: sim, decidido 2026-10-29** — o Pedro
  gera a senha de app (F.3).
- **D8 — Bugsink / rota pública.** **Decidido 2026-10-29: não.**
- **D9 — Runner self-hosted.** **Decidido 2026-10-29: não.**
- **D10 — Beszel no node 1.** **Decidido 2026-10-29: não** — Beszel só no node 2 e no PC.
- **D11 — Canal e silêncio.** **Decidido 2026-10-29: silêncio 23h–07h30** (o `[push] silencio_padrao`
  atual); avisos pelo push (ntfy) e pelo Telegram que o vigia já usa.
- **D12 — Ping externo.** **Decidido 2026-10-29: sim** (healthchecks.io; o Pedro cria a conta, F.2).
- **D13 — Escopos por token.** **Decidido 2026-10-29 (pela poda):** só sobram `web`, `pessoal-ler` e
  `email-ler`. Token `mcp`: `ler`, `tarefas`, `web`. Condessa (`pc`/`celular`): `web` e `pessoal-ler`.
  `email-ler` desligado em todos até o Pedro ligar (F.3). `dev-ler`, `codigo-ler`, `ops-ler`,
  `prod-ler` e `sessoes-escrever` deixam de existir (P0.7).
- **D14 — Gateway de MCP de terceiros.** **Decidido 2026-10-29: não.**

## O que precisa do Pedro (resumo)

1. Deploy do perfil "node 2 inteiro" pela CI (D1) e a medição de repouso.
2. Conta healthchecks.io (D12), alertas do Beszel na UI e agente no PC (R2.6), OPML/feeds do Miniflux.
3. Baixar o modelo, rodar o bench e o A/B (D2, R4.4) e escolher as `tarefas_aprovadas`.
4. Senha de app do e-mail e pastas (D7b).

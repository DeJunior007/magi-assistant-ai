# Spec — Ideias de assistente (vida prática, lazer, aprender, presença)

Contratos, números e tabelas. Implementa [requirements.md](requirements.md) (RN, RV, RL, RA, RP,
RNF-I*, D1–D29) segundo o [design.md](design.md) ("design §n"), dentro do aprovado em
[APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md) (**ele manda**, inclusive as decisões do fim: D2, D3,
D17). "plataforma §n" = [`specs/ayanami-plataforma/spec.md`](../ayanami-plataforma/spec.md); "celular §n" =
[`specs/condessa-celular/spec.md`](../condessa-celular/spec.md); "pet §n" =
[`specs/condessa-pet/spec.md`](../condessa-pet/spec.md); "Ayanami §n" = `specs/ayanami-central/spec.md`.
Escolhas que o design deixou abertas vêm marcadas **[DSIn]**. Critérios de aceite **CA-I1…CA-I58** no
fim de cada seção; todos rodam **sem rede real**: ASGI em memória, fontes externas com
`httpx.MockTransport` e fixtures em `tests/ayanami/fixtures/ideias/`, relógio e rng injetados,
`llm-local`/Kokoro/Tesseract falsos (subprocesso injetado), Postgres de teste `ayanami-pg-teste`
(marca `pg`). O que só o node 2, o PC ou o Pedro medem fica na §16.

**Decisões do Pedro (2026-10-29):** D2 = (a) sonda do aparelho da casa (PC ou TV), sem localização;
D3 = permissões novas do app aprovadas (cada uma pedida só quando a função for ligada); D17 = **sem
Android Auto** — a RP.10 sai do plano (fica no *Sobras* do tasks). As outras ★ seguem pendentes (F).

**Não duplica:** bom dia, diário, aula, pesquisa sob pedido, `llm-local`, SearXNG, Miniflux, e-mail e
as migrações **004–007** são da plataforma; app Android, telas, canais de notificação, ntfy e a
migração **003** são do celular; o chibi 3D é do pet. Aqui só o que **este** SDD acrescenta e o que ele
**pede** a cada um (§15).

## Sumário

1. Configuração e segredos
2. Banco (migrações 008–023)
3. Escopos, rotas HTTP e eventos
4. Tools MCP
5. Jobs procrastinate e madrugada
6. Porteiro e presença
7. Caixa de entrada e busca
8. Gatilhos e casa/fora
9. Vida prática (clima, compras, desejos, agenda, datas, gastos, rastreio, pausas/sono, Tuya)
10. Lazer
11. Aprender
12. Presença (foco, voz, como foi, cofre, chegada/saída, dormir, rosto, widget, rua)
13. Intents e frases do `magi-core`
14. Telas (HUD e app)
15. Dependências com outros SDDs
16. Spikes e medições ao vivo
17. Biblioteca de jogos (PC; RL.12–RL.21)

### Decisões desta spec

| # | Decisão |
| --- | --- |
| DSI1 | Migrações **008–023**, uma por tarefa, número fixo mesmo se a ordem das ondas mudar (o `migrar.py` aplica as pendentes por versão; um número mais baixo que chegue depois ainda aplica). Se outro SDD precisar de migração antes, usa **024+**. |
| DSI2 | O "`POST /v1/eventos`" do design vira **`POST /v1/sinais`**: `GET /v1/eventos` já é o SSE. Escopo novo `sinais` (pc, celular). |
| DSI3 | Módulos MCP novos `ayanami/mcp_tools/{notas,listas,lazer,revisao}.py` no padrão da plataforma DSP3 (`TOOLS` + `registrar`); escopo novo **`pessoal-escrever`** (RNF-I9) no padrão de `pc` e `celular`; no token `mcp` só por `ayanami dispositivos escopos <id> +pessoal-escrever`. |
| DSI4 | **Gastos, cofre, documentos e casa/fora não viram tool MCP** (o token `mcp` alimenta modelo pago). Saem só por rota `/v1` para o PC (regra local) e o app. O modo nuvem recebe do cofre só o fato pedido no turno, pelo `nuvem_tools.py`, nunca a lista. |
| DSI5 | O porteiro roda na Ayanami (`ayanami/porteiro.py`, função pura `decidir`). O PC manda **só transições** de sinal (debounce 2 s), não um poll a cada 2 s; a fala é entregue ao PC pelo SSE `porteiro.entregar` e o `ProactiveSink` do `magi-core` faz a última checagem local (mic/call). Se o PC recusar (`POST /v1/porteiro/{id}/adiada`), a entrega volta para a brecha seguinte. |
| DSI6 | Urgência → push: `agora` → `Urgency: high`; `brecha` → `normal`; `resumo` → `low` (plataforma DSP9). |
| DSI7 | Horas: BRT = UTC−3 fixo; crons em UTC com a hora local ao lado (plataforma DSP10). Jobs que usam `llm-local` só dentro da janela (03:00–10:00 UTC); pollers leves podem rodar de dia. |
| DSI8 | Texto de terceiros (página, PDF, OCR, legenda) usa o envelope da plataforma DSP6 com `origem` ∈ `pagina\|pdf\|ocr\|legenda\|nota_compartilhada`. |
| DSI9 | Desejos **estendem o monitor A4**: um `tarefas` de tipo `monitor` com `params.tipo = "preco"`, `params.alvo`, `params.url`; o `monitor.passo` desvia esse tipo para `ayanami/workers/desejos.py:ler_preco` (regra, **sem LLM**) e grava o histórico em `precos`. Monitores antigos (texto livre) não mudam. |
| DSI10 | Busca sem `VIEW`: `ayanami/busca.py` monta `UNION ALL` só das fontes cuja tabela existe (`to_regclass`), assim funciona antes do diário (005) e do e-mail (007) chegarem. |
| DSI11 | Tudo que depende de chave, URL ou hardware nasce **desligado** no `ayanami.toml` e pula com log; repo público: exemplos com `exemplo.invalid`, CEP `00000-000`, SteamID `0`. |
| DSI12 | Linhas do bom dia e do domingo: cada fonte expõe `linha(conn, dia, relogio) -> str \| None` registrada em `LINHAS` (bom dia da plataforma P3.1, emenda pedida em §15); `None` = nada a dizer. |

## 1. Configuração e segredos

Seções novas em `ayanami/config.py` e `deploy/ayanami/ayanami.example.toml` (todas com `ligado = false`
salvo o porteiro); segredos só no `.env` (plataforma P0.5), nunca impressos:

| Seção | Chaves (padrão) | Segredo no `.env` | D |
| --- | --- | --- | --- |
| `[porteiro]` | `ligado=true`, `cota_dia=6`, `intervalo_min=20`, `teclado_rajada_por_s=4`, `ocioso_brecha_s=90`, `retencao_log_dias=30` | — | D11 |
| `[casa]` | `cep`, `uf`, `municipio`, `lat`, `lon` (3 casas), `host_sonda` (`"tv"\|"pc"`), `histerese_s=180` | — | D1, D2 |
| `[clima]` | `ligado`, `chuva_pct=60`, `calor_c=33`, `frio_c=12`, `vento_kmh=40` | — | RV.1 |
| `[agenda]` | `ligado`, `aviso_min=60` | `ICAL_URL`, `ICAL_ANIVERSARIOS_URL` | D5 |
| `[desejos]` | `ligado`, `intervalo_h=6`, `lojas_no_pc=[]` | — | D19 |
| `[steam]` | `ligado`, `steamid` | `ITAD_CHAVE` | D6 |
| `[tmdb]` | `ligado`, `servicos=[]` (ids de provedor BR) | `TMDB_CHAVE` | D7 |
| `[anilist]` | `ligado` | `ANILIST_TOKEN` | D8 |
| `[lastfm]` | `ligado`, `usuario` | `LASTFM_CHAVE` | D9 |
| `[notas]` | `teto_originais_gb=5`, `aviso_pct=80`, `dir_originais="/dados/notas"` | `NOTAS_CHAVE_CIFRA` | D14 |
| `[revisao]` | `ligado`, `por_dia=5` | — | D12 |
| `[gastos]` | `ligado`, `retencao_meses=24` | — | D4 |
| `[rastreio]` | `ligado`, `intervalo_h=3`, `parado_dias=4` | — | D20 |
| `[voz_humor]` | `ligado`, tabela `humor → {mistura, speed, volume}` (valores do IF.10) | — | D18 |
| `[tuya]` | `ligado`, `dispositivos=[]` (id, nome, ip) | `TUYA_CHAVES` (json id→local_key) | D10 |

**Aceite.**
- **CA-I1** `test_config_ideias.py`: o `ayanami.example.toml` carrega com todas as seções; padrões da
  tabela; `[casa] lat/lon` com mais de 3 casas é arredondado na carga; nenhum segredo da tabela aparece
  no toml de exemplo nem no `repr` da config.

## 2. Banco (migrações 008–023)

Aditivas (`CREATE … IF NOT EXISTS`, sem `DROP`), embeddings `public.vector(384)` com HNSW
`vector_cosine_ops`, `tsvector` com `to_tsvector('portuguese', …)` gerado e índice GIN.

| Arquivo | Tarefa | Tabelas (colunas principais) |
| --- | --- | --- |
| `008_porteiro.sql` | IN1.1 | `porteiro_entregas` (id uuid, criado, texto ≤ 300, urgencia `agora\|brecha\|resumo`, origem, causa, expira, estado `pendente\|entregue\|bandeja\|descartada`, canal `fala\|push\|bom_dia\|domingo`, entregue timestamptz); `porteiro_log` (id bigserial, quando, entrega_id, decisao `agora\|brecha\|bandeja\|resumo\|descartar`, motivo ≤ 120); `presenca` (id bigserial, desde, ate, estado `livre\|foco\|assistindo\|dormindo\|rua`, causa) |
| `009_clima.sql` | IV1.1 | `clima_hora` (hora timestamptz PK, temp_c, chuva_pct, vento_kmh, codigo); `inmet_alertas` (id text PK do CAP, severidade `amarelo\|laranja\|vermelho`, evento, inicio, fim, cobre_casa bool, avisado timestamptz) |
| `010_desejos.sql` | IV2.1 | `precos` (tarefa_id FK `tarefas`, quando, preco numeric(12,2), em_estoque bool, ok bool, fonte `jsonld\|og\|pc`) |
| `011_jogos_desejo.sql` | IL1.1 | `jogos_desejo` (appid PK, titulo, posicao int, origem `steam\|local`, acesso_antecipado bool, preco, menor_hist, corte_pct, visto, avisado date) |
| `012_notas.sql` | IN2.1 | `notas` (id uuid, criado, origem `voz\|hud\|celular\|clipboard\|telegram\|tela\|youtube\|destaque\|documento`, tipo `texto\|link\|imagem\|pdf\|transcricao\|destaque`, titulo, texto, url, pasta, tags text[], original text, original_bytes bigint, nao_confiavel bool, lembrar bool, estado `nova\|pronta\|falhou`, embedding vector(384), tsv tsvector) |
| `013_compras.sql` | IV3.1 | `compras` (id uuid, nome, nome_norm, qtd text, criado, alterado, comprado timestamptz, apagado bool, origem); `compras_hist` (nome_norm, dia date); `compras_sugestao` (nome_norm PK, sugerido date) |
| `014_gatilhos.sql` | IN3.1 | `gatilhos` (id uuid, criado, tipo, parametro, texto, uma_vez bool, valido_ate, ativo bool, disparado timestamptz); `casa` (id bigserial, quando, em_casa bool, origem `celular\|pc`) |
| `015_datas.sql` | IV4.1 | `datas` (id uuid, tipo `aniversario\|feriado\|ponte\|validade\|manutencao\|garantia\|compromisso`, titulo, dia date, hora time, recorrencia `nenhuma\|anual\|dias:<n>`, aviso_dias int, fonte `voz\|ical\|brasilapi\|uf\|cofre\|documento`, uid_externo UNIQUE, nota_id FK `notas`, feito date, avisado date) |
| `016_lazer.sql` | IL2.1 | `assistido` (id bigserial, tmdb_id, tipo `serie\|filme`, titulo, temporada, episodio, quando, confirmado bool); `lazer_cache` (chave text PK `tmdb:…\|hltb:<appid>\|conq:<appid>\|recap:<obra>\|gratis:<loja>:<id>`, dados jsonb, valido_ate) |
| `017_revisao.sql` | IA1.1 | `cartoes` (id uuid, fonte `lm\|nota\|destaque\|estudo`, ref, frente, verso, fsrs jsonb, vence timestamptz, audio text, suspenso bool); `revisoes` (cartao_id, quando, nota smallint 1–4, acertou bool); `estudos` (id uuid, tema, semanas, hora time, plano jsonb, sessao int, estado `ativo\|pausado\|cancelado\|feito`) |
| `018_documentos.sql` | IN4.1 | `documentos` (nota_id PK FK `notas`, classe `boleto\|receita\|garantia\|nota_fiscal\|manual\|outro`, campos jsonb {datas, valores, linha_digitavel, chave_nfe, loja}, original_cifrado bool, guardar_ate date) |
| `019_gastos.sql` | IV5.1 | `gastos` (uid text PK, quando, valor numeric(12,2), loja, cartao, banco, categoria, categorizado bool) — **sem coluna de texto bruto** |
| `020_encomendas.sql` | IV5.2 | `encomendas` (codigo PK, transportadora, apelido, origem `email\|voz`, status, ultimo_evento, mudou, ativo bool, falhas int, avisado text) |
| `021_cofre.sql` | IP2.1 | `cofre` (id uuid, tipo `data\|gosto\|birra\|conquista\|fato`, texto, valor jsonb, estado `candidato\|confirmado\|recusado`, fonte, criado, confirmado); `eventos_futuros` (id uuid, dia date, texto, diario_dia, perguntado, respondido, apagado bool) |
| `022_sono.sql` | IV6.1 | `sono` (noite date PK, ultima, primeira, horas numeric(4,2)); `pausas` (dia date PK, sugeridas, ignoradas, copos) |
| `023_retrospectiva.sql` | IL5.1 | `retrospectivas` (mes date PK, card jsonb, audio text, causa) |

Retenção (job `ideias.reter`, §5): `porteiro_log` 30 dias; `casa`, `sono` 90 dias; `eventos_futuros`
30 dias depois de `dia`; `gastos` 24 meses; originais de garantia até `guardar_ate` (fim da garantia
+ 1 ano).

**Aceite.**
- **CA-I2** `test_migrar.py` estendido: as migrações presentes entre 008–023 aplicam em ordem sobre
  001–007 no `ayanami-pg-teste` (`pg`), também quando uma de número menor chega depois; 2ª aplicação não
  faz nada; `grep -Ei 'drop |truncate'` vazio; `019_gastos.sql` sem coluna `texto`/`bruto`/`corpo`;
  `014_gatilhos.sql` sem coluna de coordenada/SSID.
- **CA-I3** `ideias.reter` com relógio falso apaga só o que passou da retenção de cada tabela.

## 3. Escopos, rotas HTTP e eventos

`auth.py`: `ESCOPOS_PADRAO["pc"] += ("sinais", "pessoal-escrever")`, `["celular"] += ("sinais",
"pessoal-escrever", "gastos")`. Rotas novas (routers em `ayanami/api/<arquivo>.py`, registrados em
`ROTEADORES`; respostas JSON, erros `{erro}`):

| Rota | Escopo | Entrada → saída | Arquivo / tarefa |
| --- | --- | --- | --- |
| `POST /v1/sinais` | `sinais` | `{tipo, parametro?, quando}` → 202 `{gatilhos: n}` | `sinais.py` / IN1.1 (+IN3.1 casa) |
| `GET /v1/presenca` | `feed` | → `{estado, desde, ate?, causa, humor, bandeja: n}` | `presenca.py` / IN1.1 |
| `POST /v1/presenca/foco` · `DELETE …` | `sinais` | `{ate?: hh:mm \| minutos?: int}` → `{estado, ate}` | `presenca.py` / IP1.1 |
| `POST /v1/porteiro/{id}/adiada` | `sinais` | `{motivo}` → 204 | `presenca.py` / IN1.2 |
| `POST /v1/notas` | `pessoal-escrever` | JSON `{origem, tipo, texto?, url?, pasta?, lembrar?}` ou multipart (`arquivo` ≤ 20 MB) → 201 `{id, pasta, resposta}` | `notas.py` / IN2.1 |
| `GET /v1/notas` | `pessoal-ler` | `?q&de&ate&tipo&n=3` → `[{fonte, id, data, titulo, trecho}]` | `notas.py` / IN2.2 |
| `DELETE /v1/notas/{id}` | `pessoal-escrever` | → 204 (apaga o original) | `notas.py` / IN2.1 |
| `POST /v1/notas/{id}/transcricao` | `pessoal-escrever` | `{texto, fonte: legenda\|audio, idioma}` ou multipart áudio → 202 | `notas.py` / IA3.1 |
| `GET /v1/compras` · `POST /v1/compras/sincronizar` | `pessoal-ler` · `pessoal-escrever` | → `{itens, versao}` · `{versao_base, ops:[{op: por\|tirar\|marcar\|desmarcar, id, nome?, quando}]}` → `{itens, versao}` | `compras.py` / IV3.1 |
| `POST /v1/gastos` · `GET /v1/gastos/total` | `gastos` · `gastos` | `{uid, quando, valor, loja, cartao, banco}` → 201 (uid repetido → 200) · `?loja\|categoria&mes` → `{total, n}` | `gastos.py` / IV5.1 |
| `GET /v1/cofre` · `POST /v1/cofre/{id}` · `DELETE /v1/cofre/{id}` | `pessoal-ler` · `pessoal-escrever` | → `[{id, tipo, texto, estado}]` · `{sim: bool}` | `cofre.py` / IP2.1 |
| `GET /v1/datas` | `pessoal-ler` | `?de&ate&tipo` → `[{id, tipo, titulo, dia, hora}]` | `datas.py` / IV4.1 |
| `GET /v1/widget` | `feed` | → `{humor, estado, frase ≤ 60, rosto_versao, tocado}` | `presenca.py` / IP4.1 |

Tipos de `POST /v1/sinais`: `fim_partida`, `jogo_abriu(processo)`, `jogo_fechou`, `pc_acordou`,
`pc_bloqueou`, `casa(sim|nao)`, `mic(ocupado|livre)`, `partida(em_curso|loading|fim)`,
`teclado(rajada|parado)`, `afk(sim|nao)`, `dnd(sim|nao)`, `tv(tocando|pausa|parou, titulo?)`,
`fone_bt(sim|nao)`, `assunto(palavra)`. Tipo fora da lista → 422. Nenhum campo de texto livre além de
`processo`, `titulo` (≤ 80) e `palavra` (≤ 40).

`EventoTipo` novos em `magi/elo/mensagens.py` (SSE e push):

| Evento | Payload | Para |
| --- | --- | --- |
| `presenca.estado` | `{estado, desde, ate?, humor}` | HUD, pet, app (wallpaper/widget) |
| `porteiro.entregar` | `{id, texto, urgencia, causa, rosto}` | PC (`ProactiveSink`) |
| `porteiro.bandeja` | `{n, urgentes, itens:[{texto, causa}]}` | PC e push no fim do estado |
| `nota.pronta` | `{id, titulo, pasta}` | HUD, app |
| `compras.mudou` | `{versao}` | app (sincroniza) |
| `youtube.pedido` | `{nota_id, url, modo: amanha\|agora}` | PC |
| `cofre.candidato` | `{id, texto}` | HUD, app (sim/não) |
| `revisao.oferta` | `{n}` | HUD, app |
| `alerta.clima` | `{severidade, evento, fim}` | push (tipo `alerta`) |

**Aceite.**
- **CA-I4** `test_rotas_ideias.py`: cada rota da tabela exige o escopo dela (token sem → 403);
  `ESCOPO_DE_ROTA` cobre exatamente as rotas novas; `gastos` só no padrão `celular`.
- **CA-I5** `POST /v1/sinais` com tipo desconhecido → 422; com campo `lat`, `lon`, `ssid` ou `texto` →
  422 (RNF-I5); `titulo` > 80 truncado.
- **CA-I6** Cada `EventoTipo` da tabela existe e serializa ida e volta (`tests/elo`).

## 4. Tools MCP

Respostas ≤ 8k tokens; campos de terceiros no envelope (DSI8). Nenhuma tool de gastos, cofre,
documentos ou casa/fora (DSI4).

| Tool | Escopo | Entrada | Saída | Módulo / tarefa |
| --- | --- | --- | --- | --- |
| `memoria_buscar` | `pessoal-ler` | `q`, `de?`, `ate?`, `tipo?`, `n=3` | `[{fonte, id, data, titulo, trecho}]` | `notas` / IN2.2 |
| `nota_criar` | `pessoal-escrever` | `texto?`, `url?`, `pasta?`, `lembrar=false` | `{id, pasta}` | `notas` / IN2.1 |
| `gatilho_criar` | `pessoal-escrever` | `tipo`, `parametro?`, `texto`, `uma_vez=true` | `{id}` ou erro "quando o quê?" | `notas` / IN3.1 |
| `compras_ver` · `compras_editar` | `pessoal-ler` · `pessoal-escrever` | — · `por?: [str]`, `tirar?: [str]` | `[{nome, qtd}]` | `listas` / IV3.1 |
| `desejos_ver` · `desejo_criar` | `pessoal-ler` · `pessoal-escrever` | — · `url`, `alvo?`, `estoque=false` | `[{titulo, preco, alvo, menor_90d, loja, lido_ha_dias}]` · `{id}` | `listas` / IV2.1 |
| `jogos_desejo_ver` | `pessoal-ler` | `n=10` | `[{titulo, preco, menor_hist, corte_pct}]` | `lazer` / IL1.1 |
| `agenda_ver` | `pessoal-ler` | `de`, `ate` | `[{titulo, dia, hora, tipo}]` (iCal + `datas`) | `listas` / IV4.1 |
| `encomendas_ver` · `encomenda_criar` | `pessoal-ler` · `pessoal-escrever` | — · `codigo`, `apelido?` | `[{apelido, status, mudou}]` | `listas` / IV5.2 |
| `clima_hoje` | `pessoal-ler` | — | `{min, max, chuva_horas, alerta?}` | `listas` / IV1.1 |
| `onde_assistir` | `pessoal-ler` | `titulo` | `{titulo, ano, servicos:[{nome, assina}], fonte: "JustWatch via TMDB"}` ou `{ambiguo:[…]}` | `lazer` / IL2.2 |
| `progresso_marcar` | `pessoal-escrever` | `titulo`, `episodio?`, `temporada?`, `estado: visto\|terminei\|larguei` | `{gravado_em: anilist\|local}` ou `{ambiguo}` | `lazer` / IL2.1 |
| `onde_parei` | `pessoal-ler` | `titulo` | `{ultimo, ha_dias, sinopse_ate_visto?, proximo_saiu?, fonte}` | `lazer` / IL3.1 |
| `lazer_semana` · `backlog` | `pessoal-ler` | — · `titulo?`, `horas?` | `[{titulo, quando, numero}]` · `{falta_h, cabe:[…]}` | `lazer` / IL3.1, IL3.2 |
| `revisao_proxima` · `revisao_responder` | `pessoal-ler` · `pessoal-escrever` | `n=5` · `id`, `resposta?`, `nota?` | `[{id, frente}]` · `{acertou, nota, vence}` | `revisao` / IA1.1 |
| `estudo_criar` | `pessoal-escrever` | `tema`, `semanas`, `hora` | `{id, tarefa_id}` | `revisao` / IA3.3 |

**Aceite.**
- **CA-I7** `ESCOPO_DAS_TOOLS` contém exatamente as tools da tabela (+ as da plataforma);
  `MODULOS` += `notas`, `listas`, `lazer`, `revisao`; token `mcp` padrão (D13 revisto: `ler`, `tarefas`, `web`) **não** lista `memoria_buscar` nem
  `nota_criar` (o Pedro manteve notas e diário fora do modelo pago em 2026-11-05); token com `pessoal-ler`
  lista `memoria_buscar` e não lista `nota_criar`; nenhuma tool cujo nome contenha `gasto`, `cofre`, `documento` ou `casa`.
- **CA-I8** Tool de escrita sem `pessoal-escrever` → `is_error` "escopo: falta 'pessoal-escrever'" e
  linha em `auditoria` com `ok=false`.

## 5. Jobs procrastinate e madrugada

Linhas `Def` novas em `ayanami/fila.py` (cada tarefa só as suas):

| Def | Fila | Prazo | Tent. | Lock | Cron UTC (BRT) | Tarefa |
| --- | --- | --- | --- | --- | --- | --- |
| `porteiro.varrer` | agendada | 30 s | 1 | `porteiro` | `* * * * *`: expira, fim de estado → bandeja, brecha sem PC → push | IN1.1 |
| `ideias.reter` | agendada | 5 min | 2 | `reter` | `40 6 * * *` (03h40) | IN1.1 |
| `clima.previsao` | agendada | 2 min | 2 | `clima` | `5 * * * *` | IV1.1 |
| `clima.inmet` | agendada | 2 min | 2 | `inmet` | `*/10 * * * *` | IV1.1 |
| `desejos.ler` | rapida | 2 min | 2 | `monitor:<id>` | só pelo `monitores.varrer` existente (agenda ≥ 6 h) | IV2.1 |
| `steam.radar` | agendada | 10 min | 2 | `steam` | `0 8 * * *` (05h00, antes do bom dia) | IL1.1 |
| `notas.processar` | rapida | 60 s | 2 | `queueing_lock` nota | só defer do `POST /v1/notas` | IN2.1 |
| `noite.ideias` | lenta | 100 min | 1 | `llm` | `20 8 * * *` (05h20), etapas §5.1, para às 09:55 UTC | IV3.1 (cria), demais (etapas) |
| `compras.ritmo` | agendada | 2 min | 1 | `compras` | `50 7 * * *` (04h50) | IV3.1 |
| `agenda.ical` | agendada | 2 min | 2 | `ical` | `*/15 * * * *` | IV4.1 |
| `datas.avisar` | agendada | 2 min | 1 | `datas` | `0 11 * * *` (08h00) | IV4.1 |
| `datas.feriados` | agendada | 5 min | 3 | `datas` | `0 9 2 1 *` (2/jan 06h00) e ao ligar `[casa]` | IV4.1 |
| `domingo.semana` | agendada | 10 min | 1 | `domingo` | `0 23 * * 0` (domingo 20h00) | IV4.2 |
| `docs.ocr` | lenta | 5 min | 1 | `ocr` | só defer do `notas.processar` (imagem/PDF) | IN4.1 |
| `gastos.mes` | agendada | 5 min | 1 | `gastos` | `0 11 1 * *` (dia 1, 08h00) | IV5.1 |
| `rastreio.varrer` | agendada | 5 min | 2 | `rastreio` | `20 */3 * * *` | IV5.2 |
| `lazer.semana` | agendada | 5 min | 2 | `lazer` | `0 8 * * 4` (quinta 05h00) | IL3.1 |
| `lazer.hltb` · `lazer.conquistas` | agendada | 10 min | 2 | `lazer` | `0 9 3 * *` · `0 9 * * 1` | IL3.2 |
| `lazer.gratis` | agendada | 5 min | 2 | `lazer` | `30 16 * * 4` (quinta 13h30) | IL3.2 |
| `youtube.agora` | rapida | 3 min | 1 | `queueing_lock` nota | só defer com `modo=agora` (nuvem, D13) | IA3.1 |
| `sono.calcular` | agendada | 2 min | 1 | `sono` | `0 13 * * *` (10h00) | IV6.1 |
| `tuya.vigiar` | agendada | 1 min | 1 | `tuya` | `*/10 * * * *` só com `[tuya] ligado` (roda no PC/`magi-casa`, ver §9.9) | IV7.1 |

### 5.1 `noite.ideias` (design §6)

`ayanami/workers/noite_ideias.py`: `ETAPAS: list[Etapa]` em ordem; cada `Etapa(nome, pronta(conn,
dia) -> bool, rodar(conn, dia, ctx))` grava checkpoint em `tarefas` (`tipo='noite_ideias'`, `params.feitas`),
chama `ceder` (plataforma §7) entre itens e para ao passar de 09:55 UTC, deixando o resto para a noite
seguinte (plataforma R4.5). Ordem: 1 `como_foi_cofre` (IP2.1; `pronta` = diário do dia existe),
2 `audio_cartoes` + `interjeicoes` (IA1.1, IP1.3), 3 `compras_normalizar` (IV3.1) e
`gastos_categorizar` (IV5.1), 4 `youtube_amanha` (IA3.1), 5 `recap_jogo` (IL3.1), 6 `retrospectiva`
(IL5.1, só dia 1). Tipo novo do `llm-local` entra no A/B da plataforma R4.4 (`tarefas_aprovadas`)
antes de valer; sem aprovação a etapa usa molde/regra ou pula.

**Aceite.**
- **CA-I9** `test_fila.py`: cada `Def` da tabela com fila, lock e cron; todo job da `lenta` tem lock;
  nenhum job que usa `llm-local` tem cron fora de 03:00–10:00 UTC; `notas.processar`, `docs.ocr`,
  `youtube.agora` e `desejos.ler` sem cron.
- **CA-I10** `noite.ideias` com relógio falso: roda as etapas na ordem; ao bater 09:55 UTC salva
  checkpoint e na noite seguinte começa da etapa pendente; etapa com tipo fora de
  `tarefas_aprovadas` não chama o `llm-local`; nenhuma chamada ao cliente pago.

## 6. Porteiro e presença

`ayanami/porteiro.py`:

```
entregar(conn, texto, urgencia, origem, causa, expira=None) -> Entrega   # grava pendente e decide
decidir(entrega, Sinais, estado, cota_usada, ultima_fala, agora) -> Decisao(acao, motivo, canal)
mudar_estado(conn, estado, causa, ate=None) -> None                      # publica presenca.estado
```

`Sinais` = último valor de `mic`, `partida`, `teclado`, `afk`, `dnd`, `tv`, `pc_ligado` (vindo de
`/v1/sinais`, válido por 10 min). Regras de `decidir`, nesta ordem:

1. `expira < agora` → `descartar` ("expirou").
2. `agora` → `agora` (canal `fala` se `pc_ligado` e sem `mic=ocupado`, senão `push`); fora da cota. No
   silêncio de push (23h–07h30) só alerta INMET **vermelho** sai com som; laranja sai `Urgency: low`
   (D11).
3. `resumo` → `resumo` (canal `bom_dia`, ou `domingo` se a origem for semanal).
4. Estado `foco|assistindo|dormindo|rua` → `bandeja` ("segurei: <estado>").
5. `mic=ocupado` → `brecha` ("calei: mic em uso"); `partida=em_curso` → `brecha` ("calei: partida");
   `teclado=rajada` → `brecha` ("calei: teclado").
6. Cota (`cota_dia`, sem contar `agora` nem cenas sem fala) esgotada → `bandeja` ("cota").
   Menos de `intervalo_min` desde a última → `brecha` ("intervalo").
7. Senão `agora` se há brecha aberta (`partida=loading|fim`, `teclado=parado` ≥ 90 s, `afk=nao` depois de
   `sim`, troca de jogo para navegador), senão `brecha`.

Sem PC ligado, brecha = push respeitando o silêncio. `porteiro.varrer` reavalia as `brecha` a cada
minuto e, ao sair de `foco/assistindo/dormindo/rua`, manda `porteiro.bandeja` com "Enquanto você estava
<estado>: N coisas, U urgente(s)." O porteiro fica **na frente** do teto de cenas (plataforma R3.6) e do
ritmo da condessa-vida: o `ProactiveSink` do PC ainda aplica os dele.

No PC (IN1.2), `magi/elo/sinais.py`: lê PipeWire (`pw-dump` via subprocesso injetado: nó de captura
`Audio/Source` com link ativo de outro cliente), DND do Plasma (`org.freedesktop.Notifications`
`Inhibited`, só leitura de propriedade, sem KGlobalAccel/KWin), taxa de teclas (contagem de eventos do
`libinput` sem códigos de tecla) e nome da janela; reaproveita os sinais de partida/loading das reações.
Manda só transições, com debounce de 2 s.

**Aceite.**
- **CA-I11** `test_porteiro.py` (tabela de casos): cada regra 1–7 com o motivo exato; `agora` não conta
  na cota; 7ª `brecha` do dia vai para a bandeja; duas falas com < 20 min → a 2ª espera; laranja no
  silêncio sai com `Urgency: low`, vermelho com `high`.
- **CA-I12** Toda chamada a `entregar` grava 1 linha em `porteiro_log` com motivo; `porteiro_log` não
  tem coluna de conteúdo de janela além do nome (`pg`).
- **CA-I13** Fim de `foco` com 3 itens (1 `agora` já entregue, 2 na bandeja) → um `porteiro.bandeja`
  com `n=2`; `assistindo` com pausa > 10 min volta a `livre`.
- **CA-I14** `magi/elo/sinais.py` com `pw-dump`/`libinput`/D-Bus falsos: mic ocupado gera 1 transição;
  oscilação < 2 s não gera nada; nenhum código de tecla sai do processo (teste busca `KEY_` no payload).
- **CA-I15** Teste estático: nenhum módulo novo fora de `ayanami/porteiro.py` chama `push.enviar` ou
  publica fala proativa direto (`grep` de `push.enviar`/`deliver(` nos módulos deste SDD).

## 7. Caixa de entrada e busca

`POST /v1/notas` responde já com a pasta por **regra** (`ayanami/notas.py:pasta_por_regra`: "em
*<pasta>*" dito, domínio → pasta de `[notas] dominios`, palavra-chave → pasta), resposta curta
("Anotado. Coloquei em *carro*."). `notas.processar`: link → `trafilatura` (timeout 20 s, ≤ 200 KB de
texto, redator, `nao_confiavel=true`); imagem/PDF → `docs.ocr` (§9.3); YouTube → espera o PC
(`youtube.pedido`); tudo → embedding e5 `passage:` pelo worker de embeddings existente. Original:
nota fiscal/garantia sempre; o resto só com "guarda o original" (D14), cifrado com `NOTAS_CHAVE_CIFRA`
(AES-GCM); ≥ 80% do teto → aviso `resumo`; 100% → recusa o original e guarda só o texto.

`ayanami/busca.py`: `buscar(conn, q, de, ate, tipo, n, relogio)`: datas relativas por regra
(`hoje|ontem|semana passada|mês passado|em <mês>|há N dias`), top 20 vetorial (e5 `query:`) + top 20
`tsvector` `portuguese`, fusão RRF (k = 60), filtro de data antes. Fontes: `notas`, `diario`,
`emails` (só `assunto`+`resumo`), `tarefas` (título/resultado), `learning_obs` palavras, transcrições
e destaques (são notas). "Resume o que tem" → modelo do turno na nuvem com os 3 trechos no envelope
(D13), fora da busca.

**Aceite.**
- **CA-I16** `test_notas.py`: link com `MockTransport` vira título/texto, `nao_confiavel=true` e envelope
  ao sair; "anota em carro: trocar pneu" → pasta `carro` na resposta síncrona; resposta ≤ 60 caracteres.
- **CA-I17** Teto de originais: com 4,1 GB de 5 → aviso `resumo` uma vez; acima → original recusado,
  nota guardada; `DELETE` apaga o arquivo; original fica cifrado (bytes ≠ entrada).
- **CA-I18** `test_busca.py` (`pg`, embeddings falsos determinísticos): 30 consultas de fixture com o
  item certo no top 3 em ≥ 24; "semana passada" com relógio falso vira o intervalo seg–dom anterior;
  sem as tabelas `diario`/`emails` a busca funciona (DSI10); nenhuma chamada a LLM.

## 8. Gatilhos e casa/fora

`ayanami/gatilhos.py:casar(conn, sinal)`: busca `gatilhos` ativos do tipo (índice por `tipo`), casa
`parametro` (processo, termo, palavra; sem acento, minúsculo), entrega cada um pelo porteiro com
urgência `brecha` e causa `gatilho:<tipo>`; `uma_vez` desativa. `pc_acordou` = primeiro `pc_acordou` depois
das 07h ou `afk=nao` depois de ≥ 30 min. `rss(termo)` vem da regra do Miniflux (plataforma §11) como
sinal interno. Casa/fora (D2, decidido): o app manda `casa(sim|nao)`; a Ayanami aplica histerese
(`nao` só se 2 leituras `nao` em `histerese_s`; `sim` imediato); sinal ambíguo (app manda `casa(?)`) mantém
o último sem disparar. `chegou_casa`/`saiu_casa` saem da transição.

No PC (IN3.2), `magi/core/gatilhos.py:entender(frase) -> Gatilho | Pergunta`: "quando eu {terminar a
partida | abrir <jogo> | fechar o jogo | sentar no PC | chegar em casa | sair de casa}, (me) lembra
(de) <texto>", "na próxima vez que a gente falar de <x>", "quando sair vídeo de <x>". Fora disso →
`Pergunta("Quando o quê?")`, nunca lembrete por hora.

**Aceite.**
- **CA-I19** `test_gatilhos.py`: para cada tipo, um sinal de fixture dispara o gatilho certo e só ele
  (≥ 95% de 40 casos da fixture, critério 6); `uma_vez` não dispara 2 vezes; gatilho vencido não dispara.
- **CA-I20** Histerese casa/fora com relógio falso: `nao` isolado não muda; 2 `nao` em 3 min → `saiu_casa`
  uma vez; `sim` → `chegou_casa` na hora; `casa(?)` não muda nada.
- **CA-I21** `test_gatilhos_frase.py` (PC): 20 frases de fixture viram o tipo/parâmetro/texto
  certos; "quando chover me lembra" → `Pergunta`; nenhuma vira lembrete por hora.

## 9. Vida prática

**9.1 Clima (RV.1).** Open-Meteo `forecast?latitude&longitude&hourly=temperature_2m,
precipitation_probability,wind_speed_10m&timezone=America/Sao_Paulo`. `linha` do bom dia só se
`chuva_pct ≥ 60` em alguma hora de 07–22h, máx ≥ `calor_c`, mín ≤ `frio_c` ou vento ≥ `vento_kmh`:
"Chuva forte lá pelas 16h." INMET: feed RSS/CAP de avisos (formato fechado no spike S3), polígono
CAP × ponto da casa (ray casting próprio, sem lib nova); laranja/vermelho que cobre a casa →
`porteiro.entregar(urgencia=agora)` + push tipo `alerta` uma vez por `id`; amarelo → linha do bom dia;
feed fora → log + vigia, sem fala.

**9.2 Compras (RV.2).** Sincronização offline: o app guarda `versao` e manda `ops` com `quando`; o
servidor aplica em ordem de `quando` (último vence por item) e devolve a lista inteira e a `versao`
nova; `compras.mudou` no SSE. Item comprado vai para `compras_hist`. Ritmo: ≥ 3 compras e
`hoje − última ≥ média dos intervalos` → sugestão `resumo` uma vez por ciclo (`compras_sugestao`).
Normalização noturna (`llm-local`, etapa 3) só preenche `nome_norm`; sem aprovação A/B, `nome_norm` =
regra (minúsculo, sem marca da lista `marcas.txt`).

**9.3 Leitor de documento (RN.6, RA.3).** `ayanami/documentos.py`: escala de cinza + deskew (Pillow),
`tesseract -l por --psm 6` (subprocesso com `nice 10`, timeout 60 s), regex: datas `dd/mm(/aaaa)?`,
`R$ 1.234,56`, linha digitável 47/48 dígitos (com DV módulo 10/11 conferido), chave NF-e 44 dígitos;
QR da NF-e por `zbarimg` se instalado; classe por palavras-chave. Boleto → resposta "Boleto da X, R$ Y,
vence dia D. Te lembro dia D−2?" (o "sim" usa `lembrete_criar`); garantia/nota → `datas` tipo
`garantia` + original cifrado; receita → só nota. Nunca API paga.

**9.4 Desejos (RV.3).** `ler_preco(html)`: `JSON-LD` `Offer.price`/`availability`, senão
`og:price:amount`/`product:price:amount`; nada → `ok=false`. Aviso (molde, push tipo `monitor`, urgência
`brecha`) QUANDO `preco ≤ alvo`, QUANDO for o menor dos últimos 90 dias (≥ 7 leituras), ou QUANDO voltar ao
estoque; "falso desconto" QUANDO o preço subiu ≥ 10% nos 30 dias antes de cair. `ok=false` por ≥ 3 dias →
"não consegui ler a <loja> há N dias" no `desejos_ver`, sem aviso. Lojas em `lojas_no_pc` (D19 b) são
lidas pelo PC (`magi/elo/precos_pc.py`, IV2.2 se o S2 pedir).

**9.5 Agenda e datas (RV.4, RV.10).** iCal com `icalendar` (dependência nova → *Sobras*), `RRULE`
expandida por 60 dias, `uid_externo` = `UID`+ocorrência; aviso 1 h antes (`brecha`, `expira` no início);
"o que eu tenho sexta?" por `agenda_ver`. Feriados: BrasilAPI `/feriados/v1/{ano}` + `feriados_uf.toml`
(UF/município do Pedro, mantido por ele); ponte = feriado em terça/quinta. Validades: aviso 60 dias
antes; IPVA/licenciamento por tabela `final_placa.toml` (UF), sem número de documento. Manutenção:
`recorrencia=dias:N`, "fiz o filtro" → `feito=hoje` e próxima data. "O fone parou" → busca em `datas`
`garantia` + nota.

**9.6 Domingo em um minuto (RV.11).** `domingo.semana`: molde com as `linha()` registradas (compromissos,
datas, encomendas, clima, lazer, sono comparado), texto ≤ 700 caracteres, Kokoro pela fila do
`ayanami-voz`, entrega `resumo` com canal `domingo` (voz no PC se ligado + push `low`).

**9.7 Gastos (RV.5).** O app manda só `{uid, quando, valor, loja, cartao, banco}`; `uid` =
sha256(pacote + `postTime` + valor)[:16] (idempotente). Categoria por regra (`categorias.toml` loja →
categoria) e, sem regra, `llm-local` na etapa 3. "Quanto já foi de iFood esse mês?" → intent local →
`GET /v1/gastos/total`. Resumo dia 1 por molde, `resumo`.

**9.8 Rastreio (RV.6).** Códigos por regex `[A-Z]{2}\d{9}[A-Z]{2}` no worker de e-mail (plataforma §12,
emenda pedida) e por voz. Correios: endpoint do app (fixado no spike S4) atrás de
`ayanami/rastreio.py:Fonte`; ≤ 1 consulta/3 h por código. Avisa só `saiu para entrega`, `entregue`,
`parado ≥ 4 dias`; 3 falhas seguidas → `encomendas_ver` diz "não consigo rastrear os Correios agora".
Entregue há 7 dias → `ativo=false`.

**9.9 Pausas, água, sono, dormir (RV.7, RV.8, RP.6).** No PC (`magi/core/bem_estar.py`): 90 min sem
AFK → entrega `brecha` causa `pausa`; 2 ignoradas no dia → para até amanhã (`pausas.ignoradas`);
"bebi" soma copo. `sono.calcular`: última atividade (PC `pc_bloqueou`/AFK, celular) depois das 20h e
primeira depois das 04h → `sono`; ≥ 3 noites < 6 h na semana → linha do bom dia "acho que você dormiu
pouco essa semana". Dormir: depois de 00h30 com o PC ativo, uma entrega por noite (`brecha`, fala
presencial, fora do silêncio de push); "hoje não" desliga a noite.

**9.10 Saída e chegada (RV.9, RP.5).** `saiu_casa` → **uma** entrega `agora` canal `push` que junta TV
ligada (estado do `magi-casa`, botão "desligo?" = confirmação `danger`, central R5.3), chuva do dia e
gatilhos `saiu_casa`; nada a dizer → nada. `chegou_casa` ou `pc_acordou` depois de > 2 h → uma linha
`brecha` (o que vence hoje, bandeja).

**9.11 Tuya (RV.12, D10).** Driver `magi/casa/tuya.py` (tinytuya, local, ao lado do `TvDriver`), cenas em
`casa.toml`, "desliga tudo" = `danger`; aviso "ligado há > N h" pelo porteiro. Só com `[tuya] ligado`.

**Aceite.**
- **CA-I22** Clima: fixture Open-Meteo com 70% às 16h → linha "chuva … 16h"; dia neutro → `None`.
- **CA-I23** INMET: fixture com alerta laranja cujo polígono contém a casa → 1 entrega `agora` + 1 push
  `alerta`; 2ª leitura do mesmo id não repete; polígono que não contém → nada; amarelo → só linha do bom
  dia; feed 500 → zero entregas e 1 log. Aviso ≤ 15 min (critério 5) = cron 10 min + execução (teste do cron).
- **CA-I24** Compras: duas listas offline com ops cruzadas convergem para o mesmo estado (último
  `quando` vence); 3 compras de café a cada 21 dias → sugestão no 21º dia, uma vez.
- **CA-I25** Leitor: 6 imagens de fixture (texto já rasterizado, Tesseract falso devolvendo o OCR
  gravado) → classe, data, valor e linha digitável com DV válido; linha com DV errado é descartada.
- **CA-I26** Desejos: HTML com JSON-LD, só `og:price` e sem preço → 3 resultados; preço ≤ alvo → aviso;
  falso desconto detectado em série de fixture; 3 dias sem ler → frase "não consegui ler"; monitor
  antigo (texto livre) segue pelo caminho do LLM barato (não regride).
- **CA-I27** Agenda: fixture iCal com `RRULE` semanal e exceção → ocorrências certas em 60 dias; aviso
  1 h antes com `expira`; feriado em quinta → ponte na sexta.
- **CA-I28** Gastos: `POST` repetido com mesmo `uid` não duplica; payload com campo `texto` → 422;
  total por loja/mês certo; nenhum código de gastos importa o cliente da nuvem (teste estático).
- **CA-I29** Rastreio: sequência de fixtures → avisa só `saiu para entrega` e `entregue`; parado 4 dias
  → 1 aviso; 3 falhas → frase honesta.
- **CA-I30** Pausas/sono/dormir com relógio falso: 2 ignoradas → sem 3ª; sono de 3 noites < 6 h → linha
  com "acho que"; dormir fala 1 vez por noite e nunca com "hoje não".
- **CA-I31** Saída: TV ligada + chuva + 1 gatilho → **uma** entrega; nada → zero; "desligo?" gera
  confirmação `danger`.

## 10. Lazer

- **Radar Steam (RL.1):** `IWishlistService/GetWishlist` (SteamID público) → `jogos_desejo`; ITAD
  `games/prices/v3?country=BR` em lotes de 200; regra: novo menor histórico, ≥ 50% num dos 10 primeiros,
  saída de acesso antecipado → entrega `brecha` (molde comum com desejos) + linha do bom dia; véspera das
  liquidações (datas em `liquidacoes_steam.toml`) → "os 3 que mais caíram". Lista ilegível → avisa uma
  vez e passa a `origem=local` ("põe X na lista de jogos").
- **Onde assistir (RL.2):** TMDB `search/multi` + `watch/providers` `BR`; ≥ 2 candidatos com nota de
  popularidade próxima → `{ambiguo}`; destaca `[tmdb] servicos`; resposta cita "JustWatch". Item da lista
  chegando a serviço assinado → `resumo` (verificado no `lazer.semana`).
- **Progresso (RL.3):** estende `magi/news/progress.py`: anime/mangá → AniList `SaveMediaListEntry`
  (falhou → grava local e sincroniza no próximo `progresso.atualizar`); série/filme → `assistido`.
- **Anti-spoiler (RL.7):** estende `magi/news/spoiler.py` com `filtrar_resposta(texto, progresso)` e
  janela de 3 semanas para jogo recém-lançado da lista (regra + embeddings, sem LLM).
- **Agenda de lazer, onde parei, backlog, conquistas, grátis (RL.4–RL.6, RL.9, RL.10):** AniList
  `airingSchedule`, TMDB `next_episode_to_air`; só título e número. Onde parei usa a sinopse TMDB **até o
  episódio visto**, `LastPlayed`/horas do `steam_local` e recap do `lazer_cache` (etapa 5); diz a fonte.
  HLTB por `howlongtobeatpy` (dependência nova), cache mensal; falha → "não sei". Conquistas: pós-batalha
  e faltando ≤ 10% para 100%, cita a mais rara. Epic `freeGamesPromotions` + GOG; avisa só se está na
  lista ou bate com as tags (`steam_tags.py`).
- **Assistindo junto (RL.8):** `magi-casa` manda `tv(tocando|pausa|parou, titulo)` (Roku ECP
  `query/media-player`; Android TV pela sessão de mídia já lida); "vou ver o 8 de X" → `assistindo`; fim
  → "Acabou? Marco o 8?" (confirmação, nunca grava sozinho).
- **Retrospectiva (RL.11):** dia 1, molde + Kokoro na etapa 6; Last.fm `user.getTopArtists period=1month`;
  só lazer; card no HUD e no app.

**Aceite.**
- **CA-I32** Radar: fixtures wishlist + ITAD → avisa só os 3 casos da regra; wishlist 403 → 1 aviso e
  `origem=local`; nenhuma chamada fora dos hosts das fixtures.
- **CA-I33** `onde_assistir`: título único → serviços com `assina` e a fonte "JustWatch"; ambíguo →
  lista; chave ausente → "não sei agora".
- **CA-I34** Progresso: "vi o 8 de X" com AniList falso grava `progress=8`; AniList fora → grava local e
  sincroniza depois; série → `assistido`.
- **CA-I35** Anti-spoiler: resposta com trama do ep. 9 para quem viu o 8 → cortada e "pode contar?";
  sinopse de ep. futuro nunca sai em `lazer_semana`/`onde_parei`.
- **CA-I36** Backlog/conquistas/grátis com fixtures: HLTB fora → "não sei"; conquistas só com ≤ 10%
  faltando; grátis só se na lista ou com tag.
- **CA-I37** Assistindo: `tv(tocando)` → estado `assistindo`; `pausa` > 10 min → `livre`; fim gera
  pergunta e só grava com "sim".

## 11. Aprender

- **FSRS (RA.1, D12):** `py-fsrs` (dependência nova) com estado em `cartoes.fsrs`; fontes: palavras LM
  (LM-012, via `learning_obs`), notas `lembrar=true`, destaques, sessões de estudo. Oferta em momento
  ocioso (espera viva, PC sem jogo e ocioso, botão no app) pelo porteiro (`brecha`, causa `revisao`);
  teto `por_dia=5`. Nota automática: normaliza (minúsculo, sem acento/pontuação) e Levenshtein relativo
  ≤ 0,15 → Good, ≤ 0,35 → Hard, senão Again; "fácil" → Easy, "errei" → Again. Sem streak nem XP. A aula
  (plataforma R3.3) chama `revisao.vencidos(n)` no lugar do SM-2 (emenda pedida, §15).
- **YouTube (RA.2):** `youtube.pedido` ao PC; o PC (`magi/elo/youtube.py`) usa `youtube-transcript-api`,
  senão `yt-dlp --write-auto-subs --skip-download`, senão só o áudio → `POST /v1/notas/{id}/transcricao`;
  áudio → `stt.transcrever` existente na janela. Resumo "pra amanhã" na etapa 4 (`llm-local`, 5 tópicos com
  minutos + "vale ver inteiro?"); "agora" → `youtube.agora` na nuvem com teto US$ 0,02 (D13).
- **"Guarda isso" da tela (RA.4):** `magi/elo/guarda_tela.py`: atalho KDE (arquivo `.desktop` de atalho,
  sem KGlobalAccel por D-Bus) ou intent; navegador → a URL da aba (copiada por `Ctrl+L`/`Ctrl+C`
  simulado só nesse pedido; sem ler histórico), senão `spectacle -a -b -n -o` + Tesseract local →
  `POST /v1/notas origem=tela`. Sempre explícito.
- **Ler junto (RA.5):** tela nova do HUD (§14), PDF por `pypdfium2`/artigo por `trafilatura`;
  "explica"/"traduz" chamam as ferramentas Explain/Translate do LM sob pedido; "guarda o destaque" →
  nota `destaque`; no fim "quer 3 cartões disso?".
- **Estudo dirigido (RA.6):** `estudo_criar` → pesquisa sob pedido (plataforma R3.4) com molde de plano
  (sessões de 15 min); lembrete diário na `hora` pelo porteiro; cada sessão concluída gera ≤ 3 cartões;
  "pausa"/"cancela" mudam `estado`; uma sessão nunca é cobrada duas vezes (`estudos.sessao`).

**Aceite.**
- **CA-I38** FSRS com relógio falso: "casa" vs "casa." → Good; vs "caza" → Hard; vs "carro" → Again;
  "errei" sobrescreve; 6º cartão do dia não é oferecido; `vence` avança como o `py-fsrs` de referência.
- **CA-I39** YouTube: pedido com PC desligado fica `pendente`; transcrição chega → nota `transcricao`;
  `modo=amanha` não chama nuvem; `agora` debita do teto e respeita US$ 0,02.
- **CA-I40** Estudo: sessão marcada feita não volta; "cancela" para os lembretes; cada sessão gera ≤ 3
  cartões.
- **CA-I41** "Guarda isso": com `spectacle`/Tesseract falsos, OCR e título vão para `POST /v1/notas`;
  nenhum caminho de captura automática (teste estático: só chamado por intent/atalho).

## 12. Presença

- **Foco (RP.1):** "foco até as 16h"/"foco 1h" → `POST /v1/presenca/foco`; `dnd(sim)` do Plasma → foco
  sem prazo até `dnd(nao)`; fim → `porteiro.bandeja`. Estado vai ao retrato/pet (óculos, livro, sem cenas).
- **Voz com humor (RP.2, D18):** `ayanami/voz_humor.py:parametros(humor, momento, hora) -> {mistura,
  speed, volume}` da `[voz_humor]`; peso de voz inglesa ≤ 0,4 (valida na carga); madrugada (00h–06h) →
  sussurro (`volume −30%`). Interjeições sintetizadas uma vez (etapa 2) e em cache por `sha(texto+params)`.
- **Como foi (RP.3):** etapa 1: regex de data relativa no diário do dia → candidatos → `llm-local`
  confirma/extrai → `eventos_futuros`; depois de `dia`, uma entrega `brecha` "E aí, como foi o
  dentista?"; resposta → diário; ignorado → `perguntado` e morre; "esquece isso" → `apagado`.
- **Cofre (RP.4):** candidatos da etapa 1 → `cofre.candidato` (sim/não no HUD/app); só `confirmado`
  vale; tipo `data` → `datas` (`fonte=cofre`). Tela "o que você sabe de mim" lista e apaga.
- **Rosto na notificação (RP.7):** o push ganha `icone` = URL do WebP da expressão atual no pacote do
  retrato (celular §9.3); `agora` → expressão `alerta`; opção do app "rosto neutro na tela bloqueada".
- **Widget/wallpaper (RP.8, D16 a):** `GET /v1/widget` (poll 5 min) + `presenca.estado`; a
  implementação é do celular (§15).
- **Modo rua (RP.9):** `fone_bt(sim)` com `em_casa=nao` → linha curta `agora` ("três coisas hoje, a primeira
  às 15h") e estado `rua` (só `agora`, curto, Kokoro do cache); `chegou_casa` → `livre` + bandeja curta.

**Aceite.**
- **CA-I42** Foco: `POST foco minutos=60` → `foco` com `ate`; relógio passa → `livre` + bandeja;
  `dnd(sim)`/`dnd(nao)` idem sem prazo.
- **CA-I43** `parametros`: tabela de config com inglês 0,5 é recusada na carga; 02h → volume −30%.
- **CA-I44** Como foi: diário de fixture "amanhã tenho dentista" (llm falso) → 1 `eventos_futuros`;
  pergunta 1 vez depois da data; "esquece isso" apaga.
- **CA-I45** Cofre: candidato não aparece no modo nuvem nem em `memoria_buscar`; confirmado tipo `data`
  cria linha em `datas`; `DELETE` some de `GET /v1/cofre`.
- **CA-I46** Push com `icone` da expressão atual; `agora` usa `alerta`.
- **CA-I47** Rua: `fone_bt(sim)` + fora → 1 linha e estado `rua`; `brecha` vai à bandeja; `chegou_casa`
  → `livre`.

## 13. Intents e frases do `magi-core`

`IntentId` novos em `magi/common/contracts.py` (por trecho), frases em `magi/core/intents.yaml`, ações
em `magi/core/actions/ideias.py` chamando `/v1` (cliente do elo). Slots existentes (`{text}`,
`{query}`, `{game}`); números e horas extraídos dentro da ação por regra.

| Intent | Frases (amostra) | Tarefa |
| --- | --- | --- |
| `nota.criar` | "anota {text}", "guarda isso", "guarda o que eu copiei", "anota em {text}" | IN2.3 |
| `memoria.buscar` | "o que eu anotei sobre {query}", "lembra quando {query}", "resume o que tem" | IN2.3 |
| `gatilho.criar` | "quando eu {text}" (vai ao parser §8) | IN3.2 |
| `compras.por` · `compras.ver` · `compras.enviar` | "acabou o {text}", "põe {text} na lista" · "o que tem na lista" · "manda a lista pro celular" | IV3.1 |
| `foco.ligar` · `foco.desligar` | "foco até as {text}", "foco {text}" · "acabou o foco" | IP1.1 |
| `progresso.marcar` · `assistir.comecar` | "vi o {text}", "terminei {text}", "larguei {text}" · "vou ver o {text}" | IL2.1, IL4.1 |
| `lazer.onde_assistir` · `lazer.onde_parei` · `lazer.backlog` | "onde eu assisto {query}" · "onde eu parei em {query}" · "o que cabe no feriado" | IL2.2, IL3.1, IL3.2 |
| `agenda.ver` · `manutencao.feita` | "o que eu tenho {text}" · "fiz o {text}" | IV4.1 |
| `gastos.total` · `encomendas.ver` | "quanto já foi de {query} esse mês" · "chegou alguma coisa" | IV5.1, IV5.2 |
| `bem_estar.bebi` · `dormir.hoje_nao` | "bebi água", "bebi" · "hoje não" | IV6.1 |
| `revisao.comecar` · `youtube.resumir` · `tela.guardar` | "revisão rápida" · "resume esse vídeo", "resume esse vídeo agora" · "Condessa, guarda isso" | IA1.1, IA3.1, IA2.1 |
| `esquece` · `cofre.ver` | "esquece isso" · "o que você sabe de mim" | IP2.1 |

**Aceite.**
- **CA-I48** `tests/core/test_intents_ideias.py`: cada frase da tabela (e 3 variações por intent) cai no
  intent certo pelo roteador de regras, sem modelo; nenhuma frase nova colide com intent existente
  (rodar o teste de colisão do `intents.yaml`).

## 14. Telas

| Tela | Onde | Dono | Conteúdo |
| --- | --- | --- | --- |
| Lista da busca | HUD wired | IN2.3 | até 10 itens `fonte · data · título — trecho`; abrir nota |
| Bandeja | HUD wired | IP1.1 | "Enquanto você estava …" com itens e causa |
| Ler junto | HUD wired (tela nova) | IA3.2 | PDF/artigo, seleção → explica/traduz/destaque |
| Revisão | HUD wired (cartão) | IA1.1 | frente, escuta, resultado, "fácil/errei" |
| "O que você sabe de mim" | HUD wired | IP2.1 | lista do cofre por tipo, sim/não dos candidatos, apagar |
| Retrospectiva | HUD (card) | IL5.1 | horas por jogo, episódios, artistas, destaque |
| Compras (aba offline) · alvo de compartilhar · cofre · leitor de notificações (ajustes por banco) · sonda casa/fora · widget 2×2 · wallpaper · rosto no push · canal `alerta` | app | **condessa-celular** (§15) | contrato desta spec (§3, §12) |
| Roupa/postura por estado | pet | **condessa-pet** | consome `presenca.estado` |

## 15. Dependências com outros SDDs

| SDD | Usa (já previsto lá) | Pede (emenda/tarefa lá) | Bloqueia aqui |
| --- | --- | --- | --- |
| ayanami-plataforma | P0.7 (poda: `auth`, `app`, `mcp_tools`), redator P0.3, cessão P0.5, bom dia P3.1, diário P3.3 (005), aula P3.5, pesquisa P3.6, `llm-local`/A-B P2.3–P2.4, Miniflux P2.2, e-mail P2.5 (007) | bom dia com `LINHAS` plugáveis (DSI12); aula usa `revisao.vencidos` no lugar do SM-2 (D12); regex de rastreio no `email.cabecalhos`; tipos `noite_ideias`/etapas no A/B | I0.1 (P0.7); linhas do bom dia (P3.1); IP2.1 (P3.3); IA1.2 (P3.5); IA3.3 (P3.6); IV5.2 regex (P2.5) |
| condessa-celular | push `unifiedpush` M1.5, ntfy, canais A6.1, `Animador` A2.1, gaveta A4.3, Bluetooth A3.3 | tarefas novas lá (sugestão `A7.x`): aba Compras offline (§9.2), alvo de compartilhar → `POST /v1/notas`, sonda casa/fora (D2 decidido: `NetworkCallback`+`PendingIntent`, host da casa, sem localização), leitor de notificações com regex por banco (D3 aprovado, D4), cofre e bandeja na gaveta, canal `alerta`, ícone com rosto, widget e wallpaper 2D (D16 a), "rosto neutro na tela bloqueada" | IV3.1 só servidor; IF.2, IF.3 |
| condessa-pet | `presenca.estado` e humor (pet §2 protocolo) | roupa por estado: foco → óculos/livro, dormindo → pijama, assistindo → olhar a TV; nada de iniciativa no pet | — |
| ayanami-central | fila, `lembrete_criar`, monitor A4 (`monitor.passo`), casa/`danger`, push | desvio `params.tipo=preco` no `monitor.passo` (DSI9, feito aqui na IV2.1) | — |
| `magi-core` | `steam_local`, `progress.py`, `spoiler.py`, `ProactiveSink`, reações (sinais de partida), `intents.yaml` | extensões feitas aqui (IN1.2, IL2.1, IL2.2) | — |
| condessa-vida / Conselho | humor, ritmo | tom e insistência de pausas/dormir; revisão da cota em 2 semanas (IF.11) | IV6.1 (tom) |

## 16. Spikes e medições ao vivo

Não são CA de teste; cada um tem nota em `docs/spikes/ideias-<id>.md` escrita no F correspondente.

| Id | O que medir | Onde | Fecha |
| --- | --- | --- | --- |
| S1 | Sonda casa/fora com `NetworkCallback`+`PendingIntent`, app fechado e Doze, contra o host da casa (PC/TV) | celular + casa (IF.2) | D2, CA-I20 ao vivo |
| S2 | Preço por JSON-LD/`og:price` do node 2 e do PC em Kabum, Pichau, Amazon, Mercado Livre, Terabyte; wishlist + ITAD BR | node 2 + PC (IF.5) | D19, IV2.2 |
| S3 | Feed CAP do INMET: formato, polígonos, latência | node 2 (IF.1) | RV.1, critério 5 |
| S4 | Endpoint dos Correios com 3 códigos reais | node 2 (IF.12) | D20 |
| S5 | Tesseract `por` em 10 fotos reais (boleto, nota, garantia, receita) | node 2 (IF.12) | RN.6 |
| S6 | Mic PipeWire, DND do Plasma, tela cheia, taxa de teclas sem conteúdo no Nobara | PC (IF.12) | RN.5 |
| S7 | 5 amostras Kokoro (mistura + speed + sussurro) | node 2 + Pedro (IF.10) | D18 |
| S8 | Texto real das notificações dos bancos | celular + Pedro (IF.3) | D4 |
| M1 | 2 semanas de `porteiro_log`: zero proativa com mic/partida; nenhum dia > cota | node 2 (IF.11) | critério 1 |
| M2 | Custo pago do mês deste SDD ≤ US$ 0,50 (`costs` por origem) | node 2 (IF.13) | critério 2 |
| M3 | Repouso +≤ 0,2 GiB e disco +≤ 6 GB (`docker stats`, `du`) | node 2 (IF.13) | critério 3 |
| M4 | "Lembra quando": p50 ≤ 1 s e top 3 em ≥ 80% de 30 consultas reais | node 2 + Pedro (IF.13) | critério 4 |
| M5 | Alerta INMET real → aviso ≤ 15 min | node 2 (IF.13, quando houver) | critério 5 |
| M6 | Wallpaper < 2% de bateria/dia | celular (IF.13) | critério 8 |
| M7 | Janela noturna: `noite.ideias` termina antes de 09:55 UTC em ≥ 80% de 14 noites | node 2 (IF.13) | design §6 |

## 17. Biblioteca de jogos (RL.12–RL.21, D21–D29, design §12)

Roda **no PC** (`magi-core`). Não usa `ayanami/`, rota `/v1` nem MCP. Testes em `tests/games/`, fixtures em
`tests/fixtures/games/` (VDF binário **gerado pelo próprio teste** com um construtor pequeno, sem copiar
arquivo do disco dele), HTTP com `httpx.MockTransport`, relógio injetado (`agora: Callable[[], float]`),
nada lido de `~/.local` ou `~/.config` reais.

### Decisões desta seção

| # | Decisão |
| --- | --- |
| DSJ1 | Pacote novo `magi/games/`. Tipos e protocolos em `magi/games/tipos.py` (I0 desta fase, IL6.0); cada módulo tem um dono só. |
| DSJ2 | Chave do jogo: `steam:<appid>` ou `local:<slug>` (`slug` = `catalog.normalize(nome)` com espaço → `-`). Todas as tabelas usam essa chave. |
| DSJ3 | Migração **`magi/memory/migrations/007_jogos.sql`** (série do PC, separada das 008–023 do node 2). |
| DSJ4 | `parse_binary_vdf(data, strings=None)`: com `strings`, a chave é um `u32` índice na tabela (v29); sem, segue texto terminado em `\0` como hoje. Tipos aceitos: 0 mapa, 1 texto, 2 int32, 3 float, 7 uint64, 10 int64 (como uint64 com sinal), 8 e 0x0B fim. |
| DSJ5 | Seed por **nome** (`magi/games/seed.toml`), resolvido pela `Biblioteca.achar` no 1º boot com banco; o que não casar com nota ≥ 0,85 é gravado como `local:<slug>` com o nome dado. Marca `game_seed` impede rodar de novo. |
| DSJ6 | Frases de status em intent local (`jogo.marcar`), com `{text}` resolvido na ação pela biblioteca (o `{game}` do roteador só conhece os instalados). O resto ("o que eu jogo hoje?") tem intent local **e** tool do agente, os dois chamando o mesmo `ServicoJogos`. |
| DSJ7 | `howlongtobeatpy` é import preguiçoso: sem o pacote, `Hltb.duracao` devolve `None` ("não sei"). O orquestrador acrescenta a dependência no fim (sem agente rodar `uv sync`). |
| DSJ8 | A iniciativa conta a cota no banco (`game_iniciativa`), não em memória: reiniciar o `magi-core` não libera outra fala no dia. Sem banco, cota em memória e log de aviso. |

### 17.1 Tipos (`magi/games/tipos.py`)

```python
Status = Literal["zerado", "jogando", "largado", "nao_curti", "quero_jogar", "nunca_abri"]
Fonte = Literal["fala", "inferido"]
Origem = Literal["biblioteca", "parado", "novo"]

@dataclass(frozen=True, slots=True)
class Jogo:
    chave: str                      # DSJ2
    nome: str
    appid: int | None = None        # None fora da Steam
    instalado: bool = False
    minutos: int | None = None      # None = sem horas conhecidas; 0 = nunca abriu
    ultima_vez: float | None = None # epoch
    fonte_horas: Literal["steam", "sessoes"] | None = None
    favorito_steam: bool = False
    oculto_steam: bool = False
    desenvolvedores: tuple[str, ...] = ()
    franquias: tuple[str, ...] = ()
    conquistas: tuple[int, int] | None = None   # (feitas, total); None = sem conquistas

@dataclass(frozen=True, slots=True)
class StatusJogo:
    chave: str
    nome: str
    status: Status | None = None
    gosto: int | None = None        # −2..+2
    nota: int | None = None         # 1..5
    fonte: Fonte = "fala"
    atualizado_em: float = 0.0

@dataclass(frozen=True, slots=True)
class Duracao:                      # horas do HLTB
    principal: float | None = None
    extra: float | None = None
    completo: float | None = None

@dataclass(frozen=True, slots=True)
class Preco:
    centavos: int
    desconto_pct: int = 0
    moeda: str = "BRL"

@dataclass(frozen=True, slots=True)
class InfoLoja:
    appid: int
    tags: tuple[str, ...] = ()       # SteamSpy, mais votadas primeiro
    generos: tuple[str, ...] = ()
    categorias: tuple[str, ...] = () # "Online Co-op", "Shared/Split Screen Co-op", "LAN Co-op", …
    proton: str | None = None        # platinum|gold|silver|bronze|borked|native|None
    hltb: Duracao | None = None
    preco: Preco | None = None

@dataclass(frozen=True, slots=True)
class Parcela:
    rotulo: str                      # "horas (102 h)", "jogou há 3 dias", "conquistas 64%", "você disse que adora"
    valor: float

@dataclass(frozen=True, slots=True)
class Conta:
    chave: str
    total: float
    partes: tuple[Parcela, ...]

@dataclass(frozen=True, slots=True)
class Indicacao:
    nome: str
    origem: Origem
    motivo: str                      # uma frase, sem enredo
    chave: str | None = None         # None para jogo novo sem appid achado
    appid: int | None = None
    instalado: bool = False
    info: InfoLoja | None = None
    pontos: float = 0.0

@dataclass(frozen=True, slots=True)
class Pedido:
    tipo: Literal["hoje", "biblioteca", "novos", "coop"] = "hoje"
    parecido_com: str | None = None  # "tipo Red Dead"
    jogadores: int | None = None     # co-op
    horas: float | None = None       # "o que cabe em 10 h"

@dataclass(frozen=True, slots=True)
class Resposta:
    fala: str                        # ≤ [games] fala_max jogos, cada um com motivo
    legenda: str = ""                # lista completa para o HUD (ActionResult.full_text)
    ok: bool = True
```

Protocolos (mesmo arquivo; implementações nas tarefas donas):

| Protocolo | Métodos | Dono |
| --- | --- | --- |
| `Biblioteca` | `jogos() -> list[Jogo]` · `achar(nome, limite=3) -> list[tuple[Jogo, float]]` · `aproximada: bool` · `aviso: str` | IL6.1 |
| `StatusRepo` | `async get(chave) -> StatusJogo \| None` · `async todos() -> list[StatusJogo]` · `async marcar(s: StatusJogo) -> bool` (False = inferido sobre fala, nada gravado) | IL6.2 |
| `SessoesRepo` | `async somar(chave, nome, inicio, fim) -> None` · `async horas() -> dict[str, tuple[int, float]]` (minutos, última vez) | IL6.2 |
| `IniciativaRepo` | `async registrar(tipo, chave, quando) -> None` · `async no_dia(dia: date) -> int` · `async ultima(chave) -> float \| None` | IL6.2 |
| `IndicacoesRepo` | `async registrar(chaves_ou_nomes, quando) -> None` · `async recentes(desde) -> set[str]` · `async recusar(chave_ou_nome, quando) -> None` · `async recusas() -> dict[str, int]` | IL6.2 |
| `FonteLoja` | `async info(appid) -> InfoLoja \| None` (tags + categorias + proton) · `async buscar(nome) -> int \| None` · `async preco(appid) -> Preco \| None` · `get(appid) -> InfoLoja \| None` (só cache, sem rede) | IL6.3 |
| `Hltb` | `async duracao(nome, chave) -> Duracao \| None` · `get(chave) -> Duracao \| None` (só cache) | IL6.3 |
| `Pesquisa` | `async lookup(prompt) -> tuple[SearchResult \| None, bool]` (é o `SearchTool.lookup`) | existe |

### 17.2 Configuração (`config.example.toml`, seção nova `[games]`)

```toml
[games]
enabled             = true
parado_min_horas    = 3
parado_dias         = 30
recente_dias        = 60
top_favoritos       = 10
fala_max            = 3      # jogos na fala; o resto vai à legenda
novos_max           = 5
nao_repetir_dias    = 14
pausa_jogo_dias     = 14     # lembrete do mesmo jogo
cota_dia            = 1      # falas de jogo por dia (lembrete + pergunta, D26)
brecha_apos_fechar_s = 120
cache_dias          = 30     # tags da loja, ProtonDB, HLTB
aquecer_intervalo_s = 2.0    # ritmo do aquecimento das tags
peso_horas          = 1.0    # × ln(1 + horas)
bonus_recente       = 1.0
peso_conquistas     = 2.0    # × fração 0–1
peso_gosto          = 3.0    # × gosto falado (−2..+2); nao_curti sem gosto conta −2
peso_favorito_steam = 1.5
proton_esconde      = ["borked"]
proton_avisa_abaixo = "gold"
```

Leitura em `magi/games/config.py:GamesConfig.de_raw(config.raw)` (dataclass com esses campos e os
padrões acima; chave desconhecida é ignorada com log; `enabled = false` desliga tudo).

### 17.3 Banco (`007_jogos.sql`)

| Tabela | Colunas |
| --- | --- |
| `game_status` | `chave text PK`, `nome text not null`, `status text null check (in os 6)`, `gosto smallint null check (−2..2)`, `nota smallint null check (1..5)`, `fonte text not null check (fala, inferido)`, `atualizado_em timestamptz not null default now()` |
| `game_sessoes` | `id bigserial PK`, `chave text`, `nome text`, `inicio timestamptz`, `fim timestamptz`, `minutos int`; índice `(chave)` |
| `game_iniciativa` | `id bigserial PK`, `tipo text check (parado, zerado)`, `chave text`, `quando timestamptz`; índice `(quando)` |
| `game_indicacoes` | `id bigserial PK`, `chave text` (ou `nome:<slug>` para jogo novo sem appid), `quando timestamptz`, `recusada bool default false`; índice `(chave)` |
| `game_seed` | `versao int PK`, `aplicado_em timestamptz` |

Regra do `marcar` (CA-I51): linha com `fonte = 'fala'` só muda com outra fala. Campo `None` no `StatusJogo`
de entrada mantém o valor que já existe (fala "adoro X" não apaga o `zerado`).

### 17.4 Biblioteca (IL6.1)

- `magi/games/appinfo.py:ler_appinfo(path) -> dict[int, AppInfo]` com `AppInfo(appid, nome, tipo,
  desenvolvedores, franquias)`. Formato v29: magic `0x07564429` (`<IIq`: magic, universe, offset da tabela de
  strings); tabela = `u32` contagem + strings `\0`; por app: `appid u32` (0 encerra), `size u32`, 60 bytes de
  cabeçalho, KeyValues binário com chaves pela tabela (DSJ4). Campos: `appinfo.common.name`,
  `appinfo.common.type` (comparar sem caixa), `appinfo.common.associations` (`type` = `developer` /
  `franchise`, `name`). Outro magic → `AppinfoFormatError` com o magic em hex.
- `magi/games/colecoes.py:ler_colecoes(userdata_conta) -> Colecoes(favoritos: frozenset[int], ocultos:
  frozenset[int])`: lê o `cloud-storage-namespace-1.json` (lista de pares `[chave, {value, is_deleted}]`),
  chaves `user-collections.favorite` e `user-collections.hidden`, `value` é JSON com `added`. Arquivo
  ausente ou quebrado → coleções vazias.
- `magi/games/biblioteca.py:BibliotecaLocal(steam_root, steam: SteamLocal, custom: list[Game],
  conhecidos: Mapping[str, str], sessoes: Callable[[], Mapping[str, tuple[int, float]]], agora)`:
  `jogos()` une, nesta ordem: appids do `librarycache` com `AppInfo.tipo == "game"` → horas do
  `SteamLocal.playtime` → `instalado` pelos `appmanifest` (`catalog.scan_games`) → coleções → conquistas
  (`SteamLocal.achievements`, contadas) → jogos `[[game.custom]]` e `conhecidos` como `local:<slug>` com
  horas de `sessoes()`. Recache só se o `mtime` do `appinfo.vdf` mudar. `achar` usa o `normalize`/`_score` do
  `catalog.py` (sem duplicar a regra). `aproximada = True` sempre; `aviso` = "lista aproximada (cache da
  Steam)" ou, na queda do RL.12, "só os instalados e os que têm horas (não consegui ler o appinfo)".
- A conta (`userdata/<id>`) vem de `SteamLocal.account()`; **o id nunca vai para código, teste ou log.**

### 17.5 Status, sessões e seed (IL6.2)

- `magi/memory/game_status_repo.py`: `PgStatusRepo`, `PgSessoesRepo`, `PgIniciativaRepo`,
  `PgIndicacoesRepo` (conexão `SerialConn` do núcleo) e as versões `InMemory*` no mesmo arquivo, que passam
  nos mesmos testes (testes parametrizados; o Pg com a marca `db`, num schema temporário como o
  `test_taste_repo.py`, apontando `MAGI_DB_DSN` para o `ayanami-pg-teste`; sem banco, pula).
- `magi/games/sessoes.py:RegistroSessoes(repo, agora)`: ouvinte do `GameWatcher`; em `closed` de jogo
  **sem appid**, soma a sessão (`inicio = game.since`, `fim = event.at`), ignorando < 1 min.
- `magi/games/seed.py:aplicar_seed(repo, biblioteca, caminho=SEED_PATH, versao=1) -> int` (quantos
  gravou) e `pesos_tag(caminho) -> dict[str, float]`. `magi/games/seed.toml`:

```toml
versao = 1
[[jogo]]
nome = "Red Dead Redemption 2"   # status, gosto opcionais; fonte sempre "fala"
status = "zerado"
gosto = 2
# … Kingdom Come: Deliverance II, Ghost of Tsushima, Baldur's Gate 3, Clair Obscur: Expedition 33,
#   Metaphor: ReFantazio, Subnautica → status = "zerado"
# … Detroit: Become Human, Undertale, Inscryption, Slay the Princess, The Forest, REMATCH, Unturned,
#   Totally Accurate Battle Simulator → gosto = 1
[tags]   # peso de tag dos gêneros que ele disse que gosta (nomes das tags do SteamSpy)
"Open World" = 1.0
"Story Rich" = 1.0
"Choices Matter" = 1.0
"RPG" = 0.8
"JRPG" = 1.0
"Turn-Based Combat" = 1.0
"Survival" = 1.0
"Narrative" = 0.8
"Co-op" = 0.8
"Online Co-Op" = 0.8
```

### 17.6 Loja, ProtonDB e HLTB (IL6.3)

- `steam_tags.py`: `SteamTags(..., ttl_days=cfg.cache_dias)` (já aceita `ttl_days`; conferir) e
  `async aquecer(appids, intervalo_s, parar: Callable[[], bool])`: busca só os sem cache válido, um por vez,
  e para quando `parar()` (jogo aberto) for verdade.
- `magi/games/protondb.py:ProtonDb(path, client, agora, ttl_dias)`: `GET
  https://www.protondb.com/api/v1/reports/summaries/{appid}.json` → `tier` (ou `trendingTier` se `tier`
  faltar); 404 → `None` gravado como "sem relatório"; erro de rede → `None` sem gravar, nova tentativa em 1 h.
  Cache `~/.cache/magi/protondb.json`.
- `magi/games/loja.py:LojaSteam(tags: SteamTags, proton: ProtonDb, client, agora)` implementa `FonteLoja`:
  `info` junta `SteamAppInfo` + tier; `buscar(nome)` usa `GET store.steampowered.com/api/storesearch/?term=&l=portuguese&cc=br`
  e aceita o 1º item com `catalog._score ≥ 0,85` contra o nome; `preco(appid)` usa `appdetails?appids=&cc=br&filters=price_overview`
  (`final` em centavos, `discount_percent`; grátis → `Preco(0)`; sem preço → `None`). Preço não vai para cache
  (muda todo dia), só memória por 1 h.
- `magi/games/hltb.py:HltbCache(path, agora, ttl_dias, buscar=None)`: `buscar` padrão = `howlongtobeatpy`
  (`HowLongToBeat().async_search(nome)`, maior `similarity` ≥ 0,8, `main_story`, `main_extra`,
  `completionist`), import preguiçoso (DSJ7). Sem pacote, erro ou sem resultado → `None` (falha não é gravada;
  "sem resultado" é gravado). Cache `~/.cache/magi/hltb.json` por `chave`.

### 17.7 Pontuação e indicações (IL6.4, funções puras)

`magi/games/pontuacao.py`:
- `favorito(jogo, status, cfg, agora) -> Conta`: `peso_horas·ln(1 + h)` + `bonus_recente` se `ultima_vez`
  ≤ `recente_dias` + `peso_conquistas·feitas/total` + `peso_gosto·g` (g = `gosto` se fonte `fala`; `nao_curti`
  sem gosto = −2) + `peso_favorito_steam` se `favorito_steam`. Cada termo ≠ 0 vira `Parcela` com rótulo em PT.
- `ranking(jogos, status, cfg, agora) -> list[Conta]` (desc), sem Ocultos.
- `parados(jogos, status, cfg, agora) -> list[tuple[Jogo, Conta]]`: RL.16, ordenados pela pontuação.
- `explicar(conta) -> str`: "102 h (+4,6), jogou há 3 dias (+1), 64% das conquistas (+1,3), você disse que
  adora (+6): 12,9".

`magi/games/indicar.py`:
- `indicar_biblioteca(jogos, status, infos: Mapping[int, InfoLoja], duracoes: Mapping[str, Duracao], cfg,
  agora, pedido, recentes: set[str], recusas: Mapping[str, int], pesos_tag, parecido: Jogo | None) ->
  list[Indicacao]`:
  1. top = `ranking[:top_favoritos]` (ou só `parecido`, se o pedido for "tipo X");
  2. peso de cada tag = soma das pontuações normalizadas dos jogos do top que a têm + `pesos_tag` do seed;
  3. candidatos: `minutos` 0/None e status `None`/`nunca_abri`/`quero_jogar`; fora Ocultos, `nao_curti`,
     `recentes`, tier em `proton_esconde`;
  4. nota = Σ pesos das tags em comum + 1,5 por desenvolvedor em comum com o top + 2 por franquia em comum
     + 1 se `quero_jogar`; × 0,5 por recusa;
  5. `coop`: só com categoria de co-op/multijogador; `pedido.jogadores` > 2 exige "Online Co-op" ou "LAN Co-op";
  6. `pedido.horas`: só com `hltb.principal − horas jogadas ≤ horas`;
  7. variedade: no máximo 2 com a mesma 1ª tag entre os `fala_max` primeiros;
  8. no tipo `hoje`, o 1º parado (se houver) entra como 2º item, `origem = "parado"`.
- `motivo(ind, top, ...) -> str` (molde, uma frase, na ordem do que pesou mais): "é do mesmo estúdio do
  {fav}, que você jogou {h} h" · "é da série {franquia}" · "tem {tag1} e {tag2}, como {fav}" · parado: "você
  tem {h} h e parou há {tempo}" (+ ", a última conquista foi {x}" se houver). Aviso Proton abaixo de `gold`:
  ", mas no Linux roda {tier}". Nunca mais de uma frase. Keyword opcional `infos` (appid → `InfoLoja` do
  top): sem ele o molde das tags não entra (o `indicar_biblioteca` sempre passa).
- `quanto_falta(jogo, duracao) -> str` e `cabe(jogos, status, duracoes, horas) -> list[Jogo]` (RL.20).

`magi/games/novos.py`:
- `montar_prompt(top, zerados, nao_curti, tenho: Sequence[str], n) -> str`: pede `n` jogos **de PC** que ele
  não tem, formato uma linha por jogo `Nome | motivo curto`, só premissa, sem enredo; não manda horas
  exatas nem nada pessoal além dos nomes.
- `async sugerir(pesquisa, loja, biblioteca, status, cfg, ...) -> list[Indicacao]`: chama
  `pesquisa.lookup`, extrai as linhas `Nome | motivo`, tira as que casam (≥ 0,85) com a biblioteca ou o
  `game_status`, acha o appid (`loja.buscar`), tira de novo se o appid estiver na biblioteca, busca
  `preco` e `info`, tira `borked`, corta o motivo na 1ª frase, devolve ≤ `novos_max`. Pesquisa falhou →
  `[]` e o serviço diz "não consegui pesquisar agora".

### 17.8 Iniciativa (IL6.5)

`magi/games/iniciativa.py:IniciativaJogos(sink, repo: IniciativaRepo, cfg, agora, jogo_aberto: Callable[[],
bool], escolher_parado: Callable[[], Awaitable[tuple[Jogo, str] | None]], conquistas_novas:
Callable[[int, float, float], list[Achievement]], marcar_zerado: Callable[[Jogo], Awaitable[None]],
abrir: Callable[[Jogo], Awaitable[ActionResult]], status: StatusRepo | None = None, dormir=asyncio.sleep)`
(`status` entrou na IL6.5: é por ele que a pergunta de zerado confere se o jogo já está `zerado`; `None` = não confere):
- `async on_game(event)`: no `closed`, guarda o jogo e as conquistas novas da sessão (`appid`, `since`,
  `at`); espera `brecha_apos_fechar_s` (via `dormir`) e chama `tentar("fechou")`.
- `async on_steam_aberta()`: chamado pela montagem quando o processo `steam` aparece com o PC ligado há
  ≥ 10 min; chama `tentar("steam")`.
- `tentar`: sai se `jogo_aberto()` ou `sink.in_call`, ou se `repo.no_dia(hoje) ≥ cota_dia`. Prioridade:
  (1) pergunta de zerado, se alguma conquista nova casa `FINAL_RE` (`final|ending|epílogo|epilogue|credits|
  créditos|zer(ou|ar)|beat the game|finish(ed)? the (game|story)|complete(d)? the (game|story)`, sem caixa,
  em nome ou descrição) e o jogo não está `zerado` → "Vi a conquista {x} em {jogo}. Zerou? Marco como
  zerado?" com `Offer(accept = marcar_zerado)`; (2) senão, `escolher_parado()` que não teve lembrete há
  `pausa_jogo_dias` → "{jogo}: {gancho}. Bora voltar?" com `Offer(accept = abrir)`. Entrega
  `sink.deliver("jogo", fala, priority=Priority.VOICE, offer=...)` e registra no repo (conta para a cota
  mesmo se cair para legenda).
- O "esquece esse jogo" é a intent `jogo.marcar` (§17.9) sobre o último jogo lembrado
  (`IniciativaJogos.ultimo`).

### 17.9 Serviço, tools e intents (IL6.6)

`magi/games/servico.py:ServicoJogos(biblioteca, status, sessoes, indicacoes, loja, hltb, pesquisa, cfg,
agora, lembrar: Callable[[str], Awaitable[None]] | None, pesos_tag)`, todos os métodos `async` devolvendo
`Resposta`:
`indicar(pedido)`, `favoritos()`, `parados()`, `por_que(nome)`, `marcar(nome, status=None, gosto=None,
nota=None, motivo=None)`, `quanto_falta(nome)`, `cabe(horas)`, `recusar_ultima()`. Nome ambíguo
(2 candidatos com nota a menos de 0,05) → pergunta "Qual: A ou B?"; não achado → "Não achei {x} na sua
biblioteca". Toda resposta de lista termina a legenda com o `biblioteca.aviso`; a fala diz "lista aproximada"
só na 1ª resposta do dia. `marcar` com `motivo` chama `lembrar("{verbo} {jogo}: {motivo}")`.
`indicar` registra o que foi **falado** em `game_indicacoes`; "não" logo depois (intent `jogos.recusar`)
chama `recusar_ultima`.

Tools (`magi/agent/tools/jogos.py`, padrão do `steam.py`: `ToolSpec`, `danger = False`, fala curta,
`full_text` = legenda):

| Tool | Parâmetros | Chama |
| --- | --- | --- |
| `jogos_indicar` | `tipo` (`hoje`\|`biblioteca`\|`novos`\|`coop`), `parecido_com?`, `jogadores?`, `horas?` | `indicar` |
| `jogos_ver` | `o_que` (`favoritos`\|`parados`\|`por_que`\|`quanto_falta`\|`cabe`), `jogo?`, `horas?` | o método do mesmo nome |
| `jogos_marcar` | `jogo`, `status?`, `gosto?` (−2..2), `nota?` (1..5), `motivo?` | `marcar` |

`IntentId` novos (`magi/common/contracts.py`): `JOGO_MARCAR = "jogo.marcar"`, `JOGOS_INDICAR =
"jogos.indicar"`, `JOGOS_PARADOS = "jogos.parados"`, `JOGOS_FAVORITO = "jogos.favorito"`, `JOGOS_RECUSAR =
"jogos.recusar"`; o `LAZER_BACKLOG` já existente atende "quanto falta" e "o que cabe". Ações em
`magi/core/actions/jogos.py`. Frases (amostra; o teste de colisão manda):

| Intent | Frases |
| --- | --- |
| `jogo.marcar` | "já zerei {text}", "zerei {text}", "platinei {text}", "larguei o jogo {text}", "desisti de {text}", "não curti o jogo {text}", "odiei o jogo {text}", "adoro o jogo {text}", "esquece esse jogo" (slot constante `status=largado` e jogo = último lembrado) |
| `jogos.indicar` | "o que eu jogo hoje", "me indica um jogo", "me indica algo tipo {text}", "tenho o que de coop", "me indica um jogo pra comprar" (`tipo=novos`) |
| `jogos.parados` | "quais jogos eu larguei", "que jogo eu parei" |
| `jogos.favorito` | "qual meu jogo favorito", "quais meus jogos favoritos" |
| `jogos.recusar` | "esse não", "outro jogo" (só vale até 2 min depois de uma indicação; fora disso não concorre) |
| `lazer.backlog` | "quanto falta em {text}", "o que cabe no feriado", "o que da pra jogar em {text} horas" |

"Por quê?" logo depois de uma resposta de jogos vai à tool `jogos_ver(o_que=por_que)` pelo modelo do turno
(não há intent local: "por quê" sozinho é genérico demais).

Montagem (`magi/core/assemble.py`, só com `[games] enabled` e `core.steam`): cria `BibliotecaLocal`,
repos (Pg com banco, InMemory sem), `LojaSteam`, `HltbCache`, `ServicoJogos`; registra as 3 tools e o
handler de ações; assina `RegistroSessoes.on_game` e `IniciativaJogos.on_game` no `GameWatcher`; aplica o
seed; lança o `aquecer` em segundo plano (`core.tasks`).

**Aceite.**
- **CA-I49** `appinfo`: VDF v29 gerado no teste com 3 apps (game, dlc, tool) → só o game, com nome,
  desenvolvedor e franquia; `parse_binary_vdf` antigo segue passando nos testes do `steam_local`; magic
  errado → `AppinfoFormatError`.
- **CA-I50** Biblioteca: fixture com `librarycache`, `localconfig`, `appmanifest`, coleções e um
  `[[game.custom]]` → lista unida com `instalado`, horas, favorito/oculto e `local:<slug>` com horas das
  sessões; sem `appinfo` → queda com o `aviso` certo; `achar("red dead")` acha o não instalado.
- **CA-I51** Repos (InMemory e Pg, mesmo teste): inferido sobre fala → `False` e nada muda; fala sobre fala
  troca; campo `None` mantém; seed grava 1 vez (2ª chamada → 0), não casou → `local:<slug>`.
- **CA-I52** Fontes com `MockTransport`: tier do ProtonDB e cache; 404 gravado, erro não; `buscar` acha o
  appid com nota ≥ 0,85 e recusa nome diferente; `preco` lê `final` e `discount_percent`; HLTB sem pacote
  → `None`.
- **CA-I53** Pontuação: conta exata numa fixture (ln, bônus, conquistas, gosto, favorito Steam) e
  `explicar` com as parcelas; `parados` respeita 3 h / 30 dias da config e tira `zerado`, `nao_curti`,
  `largado` (fala) e Ocultos.
- **CA-I54** Indicação da biblioteca: só nunca abertos / `quero_jogar`; Oculto, `borked` e recente fora;
  recusa baixa; no máximo 2 com a mesma 1ª tag; `hoje` põe um parado em 2º; co-op e `horas` filtram;
  `motivo` tem uma frase e cita o favorito, o estúdio ou a série.
- **CA-I55** Novos: pesquisa falsa com 7 nomes (2 que ele tem, 1 zerado, 1 `borked`) → ≤ 5 sem esses,
  com preço; pesquisa falhou → `[]`; nada é gravado no `game_status`.
- **CA-I56** Iniciativa (relógio e `dormir` falsos): jogo aberto ou call → nada; 2 fechamentos no mesmo dia
  → 1 fala; mesmo jogo antes de 14 dias → não; conquista de final → pergunta, e o `accept` grava `zerado`
  com fonte `fala`.
- **CA-I57** Serviço e tools: "o que eu jogo hoje" → fala com ≤ 3 jogos e motivo, legenda com a lista e o
  aviso; "já zerei o Subnautica" → `zerado` + `lembrar` com o motivo quando houver; `por_que` mostra a
  conta; nome ambíguo pergunta.
- **CA-I58** Intents: cada frase da tabela e 3 variações caem no intent certo pelo roteador de regras;
  o teste de colisão do `intents.yaml` passa (inclui "não curti" da notícia e "esquece isso").

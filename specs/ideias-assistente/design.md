# Design — Ideias de assistente (vida prática, lazer, aprender, presença)

Requisitos em [requirements.md](requirements.md) (RN, RV, RL, RA, RP; D1–D29; orçamento). Este
documento diz **onde cada peça roda**, como o núcleo compartilhado se encaixa no que já existe, as
dependências com os outros SDDs, os dados e a privacidade, e a ordem de entrega por valor. Contratos
(tabelas com colunas, payloads, tools com parâmetros) ficam para a `spec.md`.

Vale [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md): só as ideias com **Sim**. Assistente pessoal,
nada dos produtos do Pedro, nada de programar por dentro dela, regra/`if`/IA local antes de API paga.

## 1. Princípios

1. **Núcleo primeiro, ideia depois.** Quase toda ideia aprovada é uma *fonte* ou um *consumidor* de
   quatro peças: caixa de entrada (`notas`), busca, gatilhos e porteiro. Elas vêm antes e não são
   reimplementadas por ideia.
2. **Uma fila, uma API, um MCP.** Tudo é job da fila procrastinate, rota `/v1` ou tool do `/mcp/`
   existentes (plataforma §1.1). Nenhum container novo no padrão.
3. **Regra → molde → `llm-local` → API sob pedido.** O caminho pago só existe onde o requisito o cita
   (D13). A cascata noturna é a da plataforma R4.5.
4. **Um juiz de iniciativa.** Nenhuma ideia fala ou empurra push sozinha: entrega ao porteiro com
   urgência e causa.
5. **Fonte frágil, falha visível.** Endpoints não oficiais (wishlist Steam, Correios, Epic, HLTB) têm
   intervalo mínimo, cache e mensagem honesta de "não consegui"; nunca chute.
6. **O celular manda fatos mínimos.** "Em casa: sim/não", campos extraídos de notificação, arquivo
   compartilhado. Nunca coordenada, SSID ou texto bruto de banco.

## 2. Arquitetura

```
 PC (magi-core + HUD)                 celular (app condessa-celular)          TV (magi-casa)
 ─ sinais: partida, loading, AFK,     ─ casa/fora (RN.4, D2)                  ─ Roku ECP / sessão de
   janela, mic PipeWire, teclado,     ─ compartilhar → caixa (RN.1)             mídia Android TV (RL.8)
   logind Lock/Unlock, DND Plasma     ─ leitor de notificações → gastos       ─ Tuya local (RV.12)
 ─ yt-dlp legenda (RA.2), OCR tela    ─ aba Compras offline, widget,
   (RA.4), clipboard, Ler junto         wallpaper, Android Auto
        │  eventos /v1 (token pc)            │  eventos /v1 (token celular)         │
        ▼                                    ▼                                      ▼
 ┌────────────────────────────── node 2 · Ayanami (tailnet) ─────────────────────────────────────┐
 │ ayanami-api  /v1/eventos ─▶ GATILHOS (RN.3) ─┐                                                 │
 │              /v1/notas   ─▶ CAIXA (RN.1) ─▶ fila: trafilatura · OCR (RN.6) · e5 ─▶ ÍNDICE     │
 │              /mcp/ memoria_buscar (RN.2) · onde_assistir · listas · progresso                  │
 │                                               ▼                                                 │
 │ worker-agendado: pollers (clima, INMET, iCal, ITAD, lojas, rastreio, Epic) ─▶ PORTEIRO (RN.5)  │
 │ janela 00h–07h: llm-local (normaliza, categoriza, "como foi", cofre, recap, YouTube)           │
 │                 ayanami-voz (cartões FSRS, retrospectiva, interjeições)                         │
 │ PORTEIRO ─▶ agora / brecha / bandeja / resumo ─▶ fala no PC · push ntfy (com rosto, RP.7)      │
 │                                              └─▶ bom dia (plataforma R3.1) · domingo (RV.11)   │
 │ ayanami-pg: notas, gatilhos, porteiro_log, bandeja, compras, desejos, datas, gastos,           │
 │             encomendas, assistido, cartoes, cofre, eventos_futuros, sono                         │
 └────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 3. Onde cada peça roda

| Peça | PC | Celular | Node 2 | TV |
| --- | --- | --- | --- | --- |
| Caixa de entrada (RN.1) | voz, HUD, clipboard | compartilhar | tabela, trafilatura, e5 | — |
| Busca (RN.2) | voz + lista no HUD | voz + lista | híbrida pgvector + tsvector | — |
| Gatilhos (RN.3) | parser "quando eu…", eventos | casa/fora | tabela + casamento | fim de mídia |
| Casa/fora (RN.4) | Lock/Unlock | sonda LAN (D2) | estado | (host de sonda) |
| Porteiro (RN.5) | sinais de brecha, fala | segura push no foco/rua | decisão, cota, log, bandeja | — |
| Leitor de documento (RN.6) | Tesseract (RA.4) | foto/compartilhar | Tesseract na fila lenta | — |
| Clima/INMET, iCal, rastreio, preços, Steam, Epic/GOG, TMDB, AniList | — | push | pollers | — |
| Compras (RV.2) | voz | aba offline | tabela + normalização noturna | voz pelo celular |
| Gastos (RV.5) | — | regex por banco | agregado, categoria noturna | — |
| Pausas/sono/dormir (RV.7, RV.8, RP.6) | AFK, partida, hora | última/primeira atividade | cálculo | — |
| Tuya (RV.12) | `magi-casa` driver | — | — | LAN |
| Assistindo (RL.8) | `magi-casa` detecta | voz | estado do porteiro | Roku/Android TV |
| FSRS (RA.1) | HUD, espera viva | botão | agendador + áudio noturno | — |
| YouTube (RA.2) | legenda/áudio (IP residencial) | compartilhar | resumo noturno, STT | — |
| Ler junto (RA.5) | tela nova no HUD | — | explica/traduz sob pedido | — |
| Voz com humor (RP.2) | toca | toca | Kokoro (mistura + speed) | — |
| Wallpaper/widget/AA (RP.8, RP.10) | — | app | humor/estado | — |

## 4. Núcleo compartilhado

### 4.1 Caixa de entrada (RN.1)
- `POST /v1/notas` (PC, celular, Telegram) recebe `{origem, tipo, texto?, url?, arquivo?}` e responde na
  hora com a pasta escolhida por **regra** (domínio → pasta; palavras-chave; "em *carro*" dito). O resto
  é assíncrono: link → `trafilatura` (título, texto); imagem/PDF → RN.6; tudo → embedding e5 `passage:`.
- Texto de terceiros passa pelo redator (plataforma R0.8) e entra marcado `nao_confiavel`; quando volta
  ao modelo do turno, vai como dado entre delimitadores, nunca como instrução.
- O compartilhar do Android é um `ACTION_SEND`/`SEND_MULTIPLE` no app (condessa-celular), que só faz
  upload; a classificação é no node 2.

### 4.2 Busca híbrida (RN.2)
- Uma visão de busca unifica as fontes (notas, diário, e-mail resumido, tarefas, palavras do LM,
  transcrições, destaques) com `fonte`, `id`, `data`, `titulo`, `trecho`, `embedding`, `tsv`.
- Ranking: fusão por posição recíproca (RRF) entre a lista vetorial (top 20) e a lexical `tsvector`
  `portuguese` (top 20), filtro de data por regra antes. Sem reranker no padrão.
- Saída padrão: até 3 itens, lidos como "título — trecho"; a lista completa vai para o HUD/celular. A
  síntese só com "resume o que tem" (D13).

### 4.3 Gatilhos (RN.3)
- Os eventos já existem ou são baratos: reações do `magi-core` (partida terminou, jogo abriu/fechou),
  logind, AFK, casa/fora, Miniflux (regra de filtro), turno da conversa (palavra-chave).
- O `magi-core` manda `POST /v1/eventos {tipo, parametro, quando}`; a Ayanami casa com `gatilhos`
  ativos (índice por tipo) e cria uma entrega no porteiro com urgência `brecha` e causa
  "gatilho: fim_partida".
- O parser do PC cobre "quando eu {terminar a partida | abrir X | fechar o jogo | sentar no PC |
  chegar em casa | sair de casa}", "na próxima vez que a gente falar de X" e "quando sair vídeo de X".
  Fora disso, a Condessa pergunta.

### 4.4 Casa/fora (RN.4, D2)
- Padrão (a): o app registra um `NetworkCallback` com `PendingIntent` (dispara com o app fechado) para
  redes Wi-Fi; na troca, testa por até 2 s um host fixo da casa escolhido pelo Pedro (a TV pela porta
  ECP, o `magi-casa` ou o roteador). Respondeu → `em_casa = sim`. Sem permissão de localização.
- Saída só com 2 leituras "não" em 3 min (evita oscilação do Wi-Fi). Chegada imediata.
- (b) SSID: mesma lógica, com `ACCESS_FINE_LOCATION` + `ACCESS_BACKGROUND_LOCATION`. Só se (a) falhar no
  spike S1.

### 4.5 Porteiro (RN.5)
Entrada: `entregar(texto, urgencia, origem, causa, expira?)`. Saída: `agora | brecha | bandeja |
resumo | descartar`, sempre gravada em `porteiro_log` com motivo.

```
 urgência agora ──────────────────────────────────────────────▶ fala/push já (rosto de alerta)
 urgência brecha ─▶ estado?  livre ─▶ cota ok? ─▶ espera brecha ─▶ fala no PC / push se fora
                            foco|assistindo|dormindo ─▶ bandeja ─▶ entrega no fim do estado
                            rua ─▶ bandeja (resumo curto ao chegar)
 urgência resumo ─▶ bom dia (05h30) / domingo 20h / bandeja
 expirou (ex.: lembrete de partida de ontem) ─▶ descartar + log
```

- Sinais de brecha vêm do PC (os que reações e `fifa-lances` já usam) a cada 2 s; só nome de janela,
  estado do mic (PipeWire: nó de captura com cliente ativo) e taxa de teclas, sem conteúdo.
- Sem PC ligado, "brecha" = push respeitando o silêncio (plataforma D11) e o estado do celular.
- O porteiro fica **na frente** do teto de cenas (plataforma R3.6) e do ritmo da condessa-vida: o que ele
  libera ainda passa por eles. Cenas sem fala com conteúdo (respirar, olhar) não contam na cota.
- Estado publicado no SSE (`presenca.estado`) para o retrato do HUD, o pet (roupa/postura: foco →
  óculos e livro; dormindo → pijama; assistindo → olhar para a TV) e o app (wallpaper, widget).

### 4.6 Leitor de documento (RN.6)
- Fila lenta no node 2: normaliza (escala de cinza, deskew simples), `tesseract -l por`, regex
  (datas, `R$`, linha digitável de 47/48 dígitos, chave NF-e de 44), QR da NF-e quando houver, classe
  por palavra-chave. ~5–15 s de 1 vCPU por foto, dentro do `mem_limit` do `worker-lento`.
- Resultado vira nota (RN.1) e, por classe: boleto → pergunta "te lembro?"; garantia/nota → `datas`
  (RV.10); receita → só nota.
- No PC (RA.4), o mesmo Tesseract local roda sobre a captura da janela e manda só o texto.

## 5. Fontes externas

| Fonte | Para | Intervalo | Chave | Se falhar |
| --- | --- | --- | --- | --- |
| Open-Meteo | RV.1 | 1 h | não | bom dia sem linha de clima |
| INMET CAP/RSS | RV.1 | 10 min | não | log/vigia, sem falar |
| BrasilAPI (CEP, feriados) | D1, RV.10 | 1×/ano | não | lista estática da UF |
| iCal secreto Google | RV.4 | 15 min | URL secreta (D5) | "não consegui ler a agenda" no bom dia |
| Lojas (JSON-LD/`og:price`) | RV.3 | ≥ 6 h por item | não | "não consegui ler há N dias"; D19 (b) |
| Correios (app) + transportadoras | RV.6 | 2–4 h por código ativo | não | "não consigo rastrear agora" |
| Steam wishlist + ITAD BR | RL.1 | 1×/dia | SteamID + chave ITAD (D6) | lista local por voz |
| TMDB | RL.2, RL.4, RL.5 | sob demanda + 1×/dia séries | chave (D7) | "não sei agora" |
| AniList | RL.3, RL.4 | já coletado + escrita | OAuth (D8) | grava local e sincroniza depois |
| HLTB (`howlongtobeatpy`) | RL.6 | 1×/mês por appid | não | "não sei" |
| Steam conquistas globais | RL.9 | 1×/semana por jogo ativo | não | não fala |
| Epic / GOG grátis | RL.10 | 1×/semana | não | não fala |
| Last.fm | RL.11 | 1×/mês (lote) | chave (D9) | retrospectiva sem música |
| YouTube (no PC) | RA.2 | sob pedido | não | yt-dlp reserva; espera o PC |

Todas as chaves vão para os segredos por frente (plataforma P0.5) e nunca são impressas.

## 6. Madrugada (encaixe na janela da plataforma §4.2)

Depois do que a plataforma já faz (bom dia pronto até 06h, diário depois das 04h), em ordem de
prioridade, cada etapa com checkpoint e cedendo à fila rápida (plataforma R0.3):

1. Extrair "como foi" e candidatos do cofre do diário do dia (RP.3, RP.4) — depende do diário.
2. Áudio dos cartões FSRS de amanhã e interjeições novas (RA.1, RP.2).
3. Normalizar compras e categorizar gastos (RV.2, RV.5).
4. Resumos de YouTube "pra amanhã" e transcrição de vídeo sem legenda (RA.2).
5. Recap de jogo para "onde eu parei" das obras paradas (RL.5).
6. Dia 1: retrospectiva do mês (RL.11) e resumo de gastos.

SE a janela acabar, o resto vai para a noite seguinte (plataforma R4.5); nenhum destes atrasa o bom
dia. Cada tipo novo de tarefa do `llm-local` entra no A/B da plataforma R4.4 antes de valer.

## 7. Dependências com outros SDDs

| SDD | O que este SDD **usa** | O que este SDD **pede** a ele |
| --- | --- | --- |
| [ayanami-plataforma](../ayanami-plataforma/requirements.md) | bom dia R3.1 (linhas novas: clima, agenda, datas, desejos, rastreio, lazer, sono), diário R3.2 (busca, "como foi", cofre), pesquisa sob pedido R3.4 (estudo dirigido), teto de cenas R3.6, SearXNG R4.1, Miniflux R4.2 (gatilho `rss`), `llm-local` R4.3–R4.5, e-mail R4.6/R4.7 (código de rastreio, resumos na busca), D4, D11, D13 | bom dia aceitar "linhas de fontes" plugáveis; aula R3.3 usar FSRS (D12); escopo `pessoal-escrever` (RNF-I9); tipos novos no A/B R4.4 |
| [condessa-celular](../condessa-celular/requirements.md) | notificações R7 + ntfy D5, gaveta R5, botão do fone D12, `Animador` do retrato | alvo de compartilhar, sonda casa/fora, leitor de notificações, aba Compras offline, widget, wallpaper, Android Auto; emenda à R10.5 (D3) |
| [condessa-pet](../condessa-pet/APROVACAO-2026-10-29.md) | presença visual 3D, roupas por contexto | consumir `presenca.estado` (foco, assistindo, dormindo) e humor; nada de lógica de iniciativa no pet |
| [ayanami-central](../ayanami-central/requirements.md) | fila, `lembrete_criar`, monitor de preço A4, casa R6/`danger` R5.3, push R9, MCP R5 | monitor A4 aceitar alvo e histórico de 90 dias (RV.3) |
| condessa-vida / persona / Conselho | humor, momentos, ritmo de cenas, tom | Conselho define insistência (pausas, dormir) e a cota do porteiro |
| learning-mode / espera-viva | palavras salvas LM-012, Explain/Translate, momento ocioso | — |
| `magi-core` (`steam_local`, `magi/news/`, Spotify, reações) | horas, conquistas, AniList, `progress.py`, `spoiler.py`, sinais de partida | estender `progress.py` (série/filme) e `spoiler.py` (respostas) |

## 8. Dados e privacidade

| Dado | Onde | Retenção | Cuidados |
| --- | --- | --- | --- |
| `notas` + originais | pg + volume | até apagar; originais ≤ 5 GB (D14) | redator, `nao_confiavel`, backup cifrado |
| `gastos` | pg | 24 meses | só campos extraídos; nunca API paga |
| Originais de nota fiscal/garantia | volume cifrado | até o fim da garantia + 1 ano | têm CPF |
| `cofre` | pg | até apagar | só confirmado; tela ver/apagar; modo nuvem só o fato pedido |
| `eventos_futuros` ("como foi") | pg | 30 dias depois da data | "esquece isso" apaga |
| Casa/fora, sono | pg | 90 dias | só booleano e horários |
| `porteiro_log` | pg | 30 dias | só nome de janela/motivo, sem conteúdo |
| Listas, desejos, `assistido`, `cartoes`, `datas`, `encomendas` | pg | até apagar | — |

Backup: o da central (Y4.2), cifrado. Nada disso sai do tailnet, salvo a coordenada arredondada ao
Open-Meteo e títulos de obra/jogo às APIs de lazer.

## 9. Ordem de entrega (por valor)

| Passo | Entrega | Requisitos | Depende de |
| --- | --- | --- | --- |
| 1 | Porteiro + estados + log (base de toda proativa) | RN.5 | plataforma P0.7 |
| 2 | Clima e INMET (alerta já; linha no bom dia quando houver) | RV.1 | 1; plataforma F3a para a linha |
| 3 | Desejos com preço-alvo + radar Steam (antes da Black Friday 27/11) | RV.3, RL.1 | 1; D6 |
| 4 | Caixa de entrada (voz, HUD, clipboard) + "lembra quando" | RN.1, RN.2 | plataforma F3b (diário) para indexá-lo |
| 5 | Lista de compras (voz + aba offline) | RV.2 | 4; app |
| 6 | Gatilhos no PC + casa/fora + chegada/saída + saindo de casa | RN.3, RN.4, RP.5, RV.9 | 1; spike S1; D2/D3 |
| 7 | Agenda iCal + datas/feriados/validades + domingo em um minuto | RV.4, RV.10, RV.11 | 1; D5, D1 |
| 8 | Modo foco, notificação com rosto, voz com humor | RP.1, RP.7, RP.2 | 1; D18 |
| 9 | Progresso por voz + onde assistir + anti-spoiler | RL.3, RL.2, RL.7 | D7, D8 |
| 10 | Revisão FSRS (e a aula passa a usá-la) | RA.1 | 4; plataforma F3c |
| 11 | Leitor de documento + foto de documento + garantias + "guarda isso" + compartilhar do app | RN.6, RA.3, RA.4 | 4; app |
| 12 | Gastos por notificação + rastreio | RV.5, RV.6 | app (D3, D4); plataforma F4c |
| 13 | "E aí, como foi?" + cofre de afeto com tela | RP.3, RP.4 | plataforma F3b, F4b |
| 14 | Agenda de lazer, onde eu parei, backlog, conquistas, jogos grátis | RL.4–RL.6, RL.9, RL.10 | 9 |
| 15 | YouTube, ler junto, estudo dirigido | RA.2, RA.5, RA.6 | 4, 10; plataforma F3d |
| 16 | Pausas e água, sono, hora de dormir | RV.7, RV.8, RP.6 | 1 |
| 17 | Assistindo junto na TV, modo rua | RL.8, RP.9 | 1, 6, 9 |
| 18 | Retrospectiva do mês + Last.fm | RL.11 | 9, 14; D9 |
| 19 | Widget e papel de parede vivo | RP.8 | app; D16 |
| 20 | Tuya (após a compra) e Android Auto (após confirmar o carro) | RV.12, RP.10 | D10, D17 |

## 10. Riscos

| Risco | Mitigação |
| --- | --- |
| Iniciativa vira spam | Porteiro único, cota, log com motivo, revisão com o Conselho em 2 semanas (D11) |
| Endpoints não oficiais quebram (wishlist, Correios, Epic, HLTB, YouTube) | Intervalo mínimo, cache, falha honesta, reserva (lista local, yt-dlp) |
| Lojas e YouTube bloqueiam IP de datacenter | D19 (b) e RA.2: leitura no PC residencial |
| Casa/fora oscila ou o Android mata o callback | Histerese de 3 min; spike S1 em Doze; estado anterior mantido |
| Dado financeiro/documento vaza | Regex no celular, texto bruto descartado, original cifrado, nunca API paga |
| Prompt injection por página, PDF ou nota | Redator, `nao_confiavel`, tools de escrita fora do alcance do conteúdo |
| Spoiler pela sinopse | Só o texto do episódio visto, cortado; "pode contar" |
| Janela noturna não comporta as tarefas novas | Ordem do §6, adiar para a noite seguinte; medir no S1 da plataforma |
| Mistura de voz estraga pronúncia pt-BR | Peso inglês ≤ 0,4; o Pedro escolhe (D18) |
| Wallpaper gasta bateria | 2D padrão, 0 fps com tela apagada, meta < 2%/dia (D16) |

## 11. Spikes antes de implementar

- **S1:** casa/fora pela sonda LAN com `NetworkCallback` + `PendingIntent` no celular do Pedro (app
  fechado, Doze), contra SSID (D2).
- **S2:** leitura de preço por `JSON-LD`/`og:price` do node 2 e do PC em Kabum, Pichau, Amazon, Mercado
  Livre, Terabyte; `IWishlistService` + ITAD `country=BR` com a conta dele.
- **S3:** feed CAP do INMET (formato, polígonos, latência) e teste de ponto no polígono.
- **S4:** endpoint de rastreio dos Correios com 3 códigos reais.
- **S5:** Tesseract `por` em 10 fotos (boleto, nota, garantia, receita) — acerto de data, valor e linha
  digitável.
- **S6:** sinais do porteiro no Nobara/KDE: mic em uso pelo PipeWire, Não Perturbe do Plasma, tela
  cheia, taxa de teclas sem keylogger (contagem de eventos, sem conteúdo).
- **S7:** 5 amostras Kokoro (mistura + `speed`) para o Pedro ouvir (D18).
- **S8:** texto real das notificações dos bancos do Pedro para os moldes de regex (D4).

## 12. Biblioteca de jogos (RL.12–RL.21, D21–D29)

Tudo no **PC**, dentro do `magi-core` (D21). Nenhuma peça no node 2 nesta onda.

```
 disco da Steam                         rede (sem chave, cache mensal)       magi-pg (007_jogos)
 ─ librarycache/<appid>                 ─ Store appdetails (tags, cc=br)     ─ game_status
 ─ appinfo.vdf v29 ── appinfo.py ─┐     ─ storesearch (nome → appid)         ─ game_sessoes
 ─ cloudstorage (coleções) ───────┤     ─ ProtonDB summaries                 ─ game_iniciativa
 ─ localconfig (horas) ───────────┼─▶ biblioteca.py ─▶ Jogo[]               ─ game_indicacoes
 ─ appmanifest (instalados) ──────┤          │          loja.py · protondb.py · hltb.py
 ─ [[game.custom]] + GameWatcher ─┘          ▼                │
                                   pontuacao.py (favorito, parado, conta) ◀┘
                                   indicar.py (biblioteca, co-op, HLTB) · novos.py (pesquisar → filtro)
                                             │
                     servico.py (ServicoJogos) ─┬─▶ tools jogos_indicar · jogos_ver · jogos_marcar
                                               ├─▶ intents locais (jogo.marcar, jogos.*)
                                               └─▶ iniciativa.py ─▶ ProactiveSink (brecha, 1/dia)
```

- **Leitura barata e local.** `appinfo.vdf` (~algumas dezenas de MB) é lido uma vez por boot e de novo só
  se o `mtime` mudar; o resultado fica em memória. Horas e coleções são relidas a cada pergunta (arquivos
  pequenos).
- **Chave estável.** Jogo da Steam = `steam:<appid>`; fora da Steam = `local:<slug do nome>` (o appid do
  `[[game.custom]]` muda com a ordem da config, então não serve de chave).
- **Rede só com cache.** Tags e categorias reaproveitam o `steam_tags.py` (TTL vira `[games] cache_dias`).
  O aquecimento da biblioteca inteira roda em segundo plano, 1 pedido a cada 2 s, sem jogo aberto. ProtonDB
  e HLTB têm cache próprio em `~/.cache/magi/`. Falha nunca vira dado inventado.
- **LLM só sob pedido.** Indicação da biblioteca, motivo, parado e conta são regra e molde. Só o "jogo
  novo pra comprar" chama a `pesquisar` (que já é sob pedido), e o resultado é filtrado no código.
- **Iniciativa.** Ouve os eventos do `GameWatcher`; a brecha e a cota diária ficam no magi-pg; a entrega é
  o `ProactiveSink.deliver(..., offer=...)`. Quando o porteiro (IN1.1) existir, a decisão passa a ele
  (D22) sem mudar o resto.
- **Ligação com o resto da spec.** RL.5 (onde eu parei) e RL.9 (caça às conquistas) continuam na IL3.1 e
  IL3.2 e vão ler o `game_status`. RL.3 ("larguei Z") da IL2.1 deve tentar primeiro a biblioteca antes de
  ir ao AniList.

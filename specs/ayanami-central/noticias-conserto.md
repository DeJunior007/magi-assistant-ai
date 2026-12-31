---
tema: noticias-conserto
projeto: magi-assistant-ai
tamanho: leve
atualizado: 2026-12-20
---
# Mini-SDD — notícias da Ayanami sem item nenhum

- **Contexto (lido em 2026-12-20):** no node2, `news_raw` tem 11.655 cruas e `news_items` tem 0. A coleta
  roda a cada 15 min, mas o agrupamento e a classificação são pulados: falta `[noticias.embedder]` no
  `ayanami.toml`; `magi.common.secrets.get_secret` só lê o keyring (o container não tem); e o
  `GEMINI_API_KEY` do `/opt/ayanami/.env` estava vazio. O PC recebe 0 itens e o HUD fica "pensando".
  O Reddit devolve 404/429 ao IP da VPS sem login.
- **Decisão:**
  - `get_secret`: nome todo em MAIÚSCULAS (`GEMINI_API_KEY`) é variável de ambiente; minúsculo
    (`gemini-1`, os do PC) segue no keyring.
  - `montar_config`: `embedding_model` e `dimensions` de `[noticias.embedder]` vão para `tasks.news`
    (o registry lê de lá); `dimensions` padrão = `[noticias] dim` (768).
  - Agrupamento só das cruas das últimas 72 h (a `WINDOW` que já existe): o backlog velho fica de fora e
    não vira "novidade" no feed.
  - node2: `GEMINI_API_KEY` = `GEMINI_API_KEY_10` do cofre; embeddings `gemini-embedding-001` (768) e
    classificação `gemini-3.5-flash-lite`, os dois testados com a chave em 2026-12-20; Reddit desligado em
    `[noticias] fontes`.
  - Embeddings não passam pelo [[dekasis-ia]] (ele só tem `/v1/gerar`); a chave é uma do mesmo pool.
- **Tarefa:** `magi/common/secrets.py`, `magi/news/repo.py`, `magi/common/contracts.py`, `magi/news/cluster.py`,
  `ayanami/workers/noticias.py`, testes; `/opt/ayanami/ayanami.toml` e `.env` no node2; deploy pelo CI.
- **Pronto quando:** depois do deploy, `news_items` > 0 no node2 e o `magi-news-sync` do PC traz itens.
- **Resultado:** no ar desde 20/12 (`04606f6`). Conferido em 30/12: 1.451 itens no node2, todos classificados e com embedding, nenhuma crua das últimas 72 h sem grupo; o PC recebeu 33 itens às 21:01.

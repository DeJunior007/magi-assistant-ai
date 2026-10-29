# Aprovação do Pedro — 2026-10-29

Respostas do Pedro, uma a uma, às ideias do brainstorm e às decisões D*. **Este arquivo manda**:
onde requirements/design/spec/tasks divergirem, vale o que está aqui.

Princípio dado por ele: **a Condessa e a Ayanami são assistentes pessoais.** Os produtos dele
(MultiVideos, gold-crm, wedding, node 1, sites da Vercel) são separados: a assistente não monitora,
não lê banco, não faz backup, não mexe neles. E **não vamos mais programar por dentro da Condessa**.

## Base

| Item | Decisão |
|---|---|
| D1 VPS inteira | **Sim, trocar agora** (perfil `compose.node2-inteiro.yml`) |
| App do celular (condessa-celular) | **Retomar** |
| Código já feito da plataforma (P0.1–P0.5) | **Guardar só o que serve ao aprovado**; o resto sai |
| D4 teto do lote noturno | **US$ 1/mês**, separado dos US$ 2 do modo nuvem |
| D11 silêncio | **23h–07h30** (o `[push] silencio_padrao` atual) |

## Ideias

| # | Ideia | Decisão |
|---|---|---|
| 1 | `ci_*` status do CI | **Não** |
| 2 | Sessões do Claude Code (`sessoes_dev`) | **Não** |
| 3 | Busca semântica multi-repo (`codigo_*`) | **Não** |
| 4 | `sql_ler` / sandbox mascarado | **Não** |
| 5 | Bugsink / erros de produção | **Não** (produtos separados) |
| 6 | Backup do Postgres do node 1 | **Não** |
| 7 | Gatus (sites/TLS) | **Não** |
| — | SRE de bolso, `ops_*` sobre o node 1, alerta de incidentes dos produtos | **Não** |
| 8 | Beszel | **Sim, só node 2 + PC** (sem node 1) |
| 9 | Ping externo healthchecks.io (a Ayanami parou) | **Sim** (Pedro cria a conta) |
| 12 | Bom dia da Condessa (05h30, gravado) | **Sim** |
| 13 | Diário da Condessa | **Sim** |
| 14 | Aula do dia do Learning Mode | **Sim, com condição**: só gera se ele praticou naquele dia (checagem determinística, `if`; sem prática → não roda, zero token) |
| 15 | Pesquisa noturna | **Sim, só sob pedido específico** ("prepare pra amanhã X pra mim"); nada automático |
| 16 | Audiolivro no servidor | **Não** — e **remover o modo audiolivro inteiro da Condessa** (assinou Audible) |
| 17 | SearXNG | **Sim** |
| 18 | Miniflux | **Sim** |
| 19 | IA local (llama.cpp + Qwen3-4B, janela 00h–07h, com bench/A-B antes) | **Sim** |
| 20 | E-mail IMAP só leitura | **Sim** (Pedro gera a senha de app) |
| — | D14 gateway MCP de terceiros, D9 runner self-hosted | **Não** |

## Remoções pedidas

- **Modo audiolivro** da Condessa (SDD `specs/audiolivro/`, código, intents/frases, testes).
- **Konsole embutido no HUD** (`hud/konsole_term.py`, `hud/wired/konsole_view.py` e o que só serve a
  eles). **Ficam**: as reações da Condessa ao Claude Code rodando num terminal de fora, o hook e o
  uso/limite do Claude no HUD. O autofix e o SDD condessa-engine não foram citados para remoção.

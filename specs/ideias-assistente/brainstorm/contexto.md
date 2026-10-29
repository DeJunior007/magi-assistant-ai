# Brainstorm 2026-10-29 — o que mais a Condessa/Ayanami podem fazer

## Quem é quem
- **Condessa**: a assistente com rosto (HUD no PC Nobara/KDE, overlay, app Android em construção,
  TVs Samsung/Roku/Android TV). Fala pt-BR, voz Kokoro, personalidade em `persona/condessa.md`.
- **Ayanami**: o cérebro invisível no node 2 (Contabo, 8 vCPU / 23 GiB / ~220 GB livres, sem GPU,
  só na tailnet). FastAPI + Postgres/pgvector + fila procrastinate, STT faster-whisper, TTS Kokoro,
  embeddings e5-small, MCP em `/mcp/`, push (Web Push + ntfy), Telegram (sem token ainda).
  Budget de API: US$ 5/mês (US$ 2 modo nuvem + US$ 1 lote noturno).

## Regras do Pedro (valem para toda ideia)
- **Assistente pessoal**, não ferramenta de trabalho: **nada** sobre os produtos dele (MultiVideos,
  gold-crm, wedding, node 1, sites na Vercel) — nem monitorar, nem ler banco, nem backup.
- **Não programamos por dentro da Condessa** (o Konsole embutido saiu; nada de Claude Code dirigido
  por ela).
- **Não gastar token à toa**: o que puder ser `if/else`, regra, agenda ou IA local, é. API paga só
  quando agrega, sob pedido explícito ou com condição clara.
- Ele assina Audible (o audiolivro da Condessa foi removido).
- Privado (tailnet), barato, sem operação manual recorrente.

## Já existe ou já foi aprovado (não repetir; pode propor extensões)
- Existe: Learning Mode e learning imersivo (inglês), espera viva, vida da Condessa (rotina,
  humor), reações (jogos, FIFA lances, atividade no PC), overlay, notícias, tarefas, pesquisa
  (`pesquisar`), controle de TV, pareamento do celular, Conselho da Condessa.
- Aprovado hoje: bom dia gravado às 05h30, diário das conversas, aula do dia (só se praticou),
  pesquisa noturna só sob pedido ("prepare pra amanhã X"), SearXNG, Miniflux (RSS), IA local
  Qwen3-4B na madrugada, resumo de e-mail IMAP só leitura, Beszel (node 2 + PC), ping externo.
- Recusado: CI/dev tools, busca de código, SQL de produção, backup/monitoramento do node 1,
  Gatus, Bugsink, audiolivro.

## Formato de cada ideia
Nome · o que a Condessa faz/diz (exemplo concreto) · por que vale para o Pedro · onde roda
(PC/celular/TV/node 2) · custo de API/mês · CPU/RAM se relevante · o que exige dele (conta, dado,
hardware) · esforço P/M/G · risco/privacidade. No fim, o top 5.

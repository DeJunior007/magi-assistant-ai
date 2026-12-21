---
tema: jogo-avulso-ia
projeto: magi-assistant-ai
tamanho: completo
modo: direto
estado: rascunho (bloqueado: pré-requisitos do Pedro)
atualizado: 2026-12-20
---
# PRD — gênero automático para jogo fora da Steam

## 1. Problema
O jogo avulso (fora da Steam) só ganha gênero pela correção à mão em `~/.config/magi/acessorios.toml`
(`[nome]`, ver `../jogo-avulso.md`). Jogo novo sem correção fica sem roupa, enfeite e tom.

## 2. Antes → depois
- Antes: jogo avulso sem correção → nenhum gênero.
- Depois: o HUD pergunta uma vez à Ayanami (node2), que pergunta ao [[dekasis-ia]] (Gemini, `app=ayanami`),
  e guarda a resposta no cache local. A correção à mão sempre vence.

## 3. Critérios de pronto
- CP1: jogo avulso sem correção recebe um id de `GENEROS` (ou nenhum) depois de no máximo 1 pedido por nome.
- CP2: o HUD nunca espera rede na thread da interface; falha vira "sem gênero" e tenta de novo depois de 1 dia.
- CP3: a correção `[nome]` vence a resposta da IA; `desligar` impede o pedido.
- CP4: a rota exige o token do PC; a ayanami-api só fala com o `ia-api` pela rede `ia`.

## 4. Fora do escopo
Busca na loja da Steam pelo nome; classificar jogo da Steam (já tem gêneros da loja).

## 5. Impacto
Uma chamada ao Gemini por jogo novo (teto `ayanami:50` por dia no dekasis-ia).

## 6. Decisões
- A Ayanami fica parada até o HUD pedir: só uma rota, sem worker nem agendamento (pedido do Pedro, 2026-12-20).
- O domínio (lista de gêneros, prompt) vem do consumidor: o HUD manda as opções; a rota monta o prompt.
- Escopo `conversa` do token do PC (todo token de PC já tem), sem escopo novo.

## Pré-requisitos (do Pedro)
1. ~~Parear o PC com a Ayanami~~ feito em 2026-12-20 (dispositivo `pc-2`, token em `~/.config/magi/ayanami.token`).
2. Token do dekasis-ia para o app `ayanami`: `openssl rand -base64 32 | ayanami chave definir IA_TOKEN_AYANAMI`.

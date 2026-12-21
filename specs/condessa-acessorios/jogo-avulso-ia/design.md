---
tema: jogo-avulso-ia
projeto: magi-assistant-ai
atualizado: 2026-12-20
---
# Design — gênero automático para jogo fora da Steam

## 0. Contrato
- `POST /v1/jogos/genero` na ayanami-api, `Authorization: Bearer <token do PC>`, escopo `conversa`.
  - Corpo: `{"nome": str 1..120, "opcoes": [str ^[a-z0-9-]{1,24}$], 1..20 itens}`.
  - 200 `{"genero": "<um item de opcoes>" | null}`. 503 `{"erro": "ia_indisponivel"}` (sem `IA_URL`/`IA_TOKEN`,
    ou o dekasis-ia falhou). 422 corpo inválido.
- A rota chama `POST {IA_URL}/v1/gerar` com `app="ayanami"`, `schema` = enum de `opcoes` + `null`,
  `temperatura=0`, `reserva=true`, timeout 30 s. Resposta fora das opções vira `null`.
- Segredos da ayanami-api: `IA_URL` (padrão `http://ia-api:8080`) e `IA_TOKEN` (vindo do cofre, `IA_TOKEN_AYANAMI`).
- HUD (`acessorio_loja.Loja`): para `Jogo("avulso")` sem correção, pede na thread de busca que já existe;
  cache `~/.cache/magi/avulso-generos.json` (nome compacto → `{"id", "data"}` ou `{"falhou", "data"}`),
  validade 90 dias, nova tentativa depois de 1 dia. A resposta vira uma "correção da IA":
  `correcao_nome` olha primeiro o toml, depois o cache. Só biblioteca padrão
  (`urllib`): o HUD roda no Python do sistema, sem `keyring` nem `httpx`; o token vem de
  `~/.config/magi/ayanami.token` ou do keyring quando importável.
- `EnfeitesDoJogo` e `JogoDasTelas` olham de novo o avulso sem gênero a cada `OLHAR_DE_NOVO_S`
  (hoje só o jogo com appid).

## 3. Arquitetura
HUD → (tailnet) ayanami-api → (rede docker `ia`) ia-api → Gemini.

## 4. Infra
- `deploy/ayanami/compose.node2.yml`: `ayanami-api` entra na rede externa `ia` (criada pela borda).
- dekasis-ia: `IA_TOKENS += ayanami:<sha256>` e `IA_TETOS += ayanami:50` em `/opt/dekasis-ia/.env`;
  reinício do `ia-api` (livre no node2).
- Deploy da ayanami-api pelo CI (`.github/workflows/ayanami.yml`, push no `main` em `ayanami/**`).

## 5. Segurança
Rota autenticada, entrada validada (pydantic), nada exposto fora da tailnet; o nome do jogo vai ao Gemini
pelo serviço do Pedro; o token nunca vai a log.

## 6. Descartadas
- Servidor novo só para isso (a ayanami-api já existe e fica parada).
- Chamar o Gemini direto do PC (a Condessa fica sem chave de Gemini por escolha do Pedro).

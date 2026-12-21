# Tasks — jogo-avulso-ia

Esperam os pré-requisitos do PRD e o PC sem jogo aberto (`ayanami carga estado`).

| Tarefa | Faz | Pode alterar | Testes |
|---|---|---|---|
| T01 | rota `POST /v1/jogos/genero` + `IA_URL`/`IA_TOKEN` nos segredos + rede `ia` no compose.node2 | `ayanami/api/jogos.py`, `ayanami/api/auth.py` (tabela), `ayanami/api/app.py` (registro), `ayanami/config.py`, `deploy/ayanami/compose.node2.yml`, `deploy/ayanami/env.example`, `tests/ayanami/api/test_jogos_api.py` | `pytest -q tests/ayanami` |
| T02 | cliente no HUD (thread da loja, cache, token por arquivo/keyring) + olhar de novo o avulso | `hud/wired/acessorio_loja.py`, `santuario_generos.py`, `santuario_telas.py`, `tests/hud/test_jogo_avulso*.py` | `pytest -q tests/hud/test_jogo_avulso*.py tests/hud/test_acessorios_loja.py` + import com `/usr/bin/python3` |
| T03 (orquestrador) | token no dekasis-ia e na ayanami, reinício, push, conferir deploy e um pedido real | node2 `.env`s | `curl` pela tailnet |

Status: T01 a T03 pendentes (2026-12-20).

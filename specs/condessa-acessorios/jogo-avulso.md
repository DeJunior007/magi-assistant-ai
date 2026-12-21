---
tema: jogo-avulso
projeto: magi-assistant-ai
tamanho: leve
atualizado: 2026-12-20
---
# Mini-SDD — jogo fora da Steam ganha gênero

- **Contexto:** jogo aberto fora da Steam (umu, Proton avulso, Heroic) aparece no chip pelo nome do CSV do
  MangoHud, mas a roupa, os enfeites por gênero e o tom das telas só recebem `steam_app()` (processo
  `SteamLaunch AppId=N`), Minecraft ou emulador. Sem appid não há `Jogo`, então não há gênero. Visto com
  o Silver Palace (`SilverPalaceClient-Win64-Shipping.exe` pelo `umu-run`) em 2026-12-20.
- **Decisão:**
  - Novo `Jogo("avulso", None, <nome do MangoHud>)`, só quando não há jogo da Steam nem emulador (o nome
    do MangoHud de um emulador é o do próprio emulador). Ele conta como jogo aberto para tudo (fila,
    Condessa no PC, roupa, enfeites, telas sem capturas).
  - O gênero dele vem de uma correção local por nome em `~/.config/magi/acessorios.toml`:
    `[nome]` com `silverpalace = "jrpg"`. A chave casa como prefixo do nome compacto (minúsculas, só
    letras e dígitos): `silverpalace` casa com `SILVERPALACECLIENT WIN64 SHIPPING`. Vale também `"desligar"`.
  - Sem correção, o avulso fica sem gênero (nada inventado). Busca na loja da Steam pelo nome ficou de
    fora: o nome do executável é ruim para busca e o Pedro decidiu o gênero do único caso.
  - Uma função só, `acessorio_regra.consultar(loja, jogo)`, devolve `(correcao, info)` para a roupa, os
    enfeites e as telas (antes cada um repetia o `if jogo.appid`).
  - O `gamerhud.py` não muda: a integração já recebe o nome no `poll` (`steam_game or fpsrc.name`) e o
    guarda; o `set_jogo` usa esse nome quando `steam` é None.
- **Tarefa:** `hud/wired/acessorio_regra.py`, `acessorio_loja.py`, `acessorio_hud.py`,
  `santuario_generos.py`, `santuario_telas.py`, `integration.py`; testes em `tests/hud/`.
- **Pronto quando:** com o Silver Palace aberto e o MangoHud gravando, a escolha da roupa, dos enfeites e
  do tom das telas é `jrpg`. Prova: testes novos + `pytest tests/hud` verde + checagem no HUD real na
  próxima vez que ele abrir.
- **Resultado (2026-12-20):** código pronto, sem commit ainda. Os 9 testes novos
  (`tests/hud/test_jogo_avulso.py`) passam e o import funciona no `/usr/bin/python3`. A suíte relacionada está
  pausada pelo `ayanami carga` (Silver Palace aberto); o commit sai quando ela ficar verde. Correção gravada em
  `~/.config/magi/acessorios.toml` (`silverpalace = "jrpg"`), e o arquivo real dá `jrpg`. O HUD em execução
  só pega a mudança no próximo reinício, sem jogo aberto. Classificação automática pela IA:
  `jogo-avulso-ia/` (bloqueada nos pré-requisitos).

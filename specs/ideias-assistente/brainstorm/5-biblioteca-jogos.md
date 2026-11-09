# Brainstorm 5 — Biblioteca de jogos, favoritos, jogos parados e indicações

Data: 2026-11-09 · Estado: **ideias para o Pedro aprovar** (nada implementado; o SDD vem depois).
Pedido: `~/Documentos/prompt-magi-jogos.md`. Estende a **IL3.2** (`backlog`) e os RL.5, RL.6 e RL.7;
os requisitos entram nesta spec, sem spec paralela.

O pedido já define o núcleo: biblioteca inteira pelo `appinfo.vdf`, `game_status` no magi-pg, pontuação
de favorito, jogo parado, indicações da biblioteca e novas, seed do que ele já contou. Este brainstorm
**não repete o núcleo**: traz o que falta em volta dele e as decisões que o SDD precisa.

## 1. Onde estamos

**Conferido no disco hoje:**

- `librarycache/`: 472 appids. Desses, **82 têm `Playtime`** no `localconfig.vdf`. Então uns 115 dos
  ~199 jogos nunca foram abertos: é aí que mora a indicação "da biblioteca".
- **25 apps** já passam na regra de jogo parado (≥ 3 h, 30 dias ou mais). Inclui zerados como RDR2,
  então o seed é que deixa a lista honesta.
- A Steam já guarda **coleções locais** em `userdata/1179434334/config/cloudstorage/cloud-storage-namespace-1.json`:
  **Favoritos (11 jogos)** e **Ocultos (8)**. São sinais que ele já deu, sem falar nada.
- `magi/core/steam_tags.py` já busca gênero e categorias na Store e tags no SteamSpy, com cache em disco
  (`ttl_days`). As categorias trazem "Online Co-op", "Multi-player" e "LAN Co-op". Basta ligar o TTL
  em 30 dias e rodar para a biblioteca inteira.
- O lado do PC já tem migrações em `magi/memory/migrations/` (a próxima é a `007`) e o padrão
  `Pg*Repo` / `InMemory*Repo`.
- O `ProactiveSink` (PC) já entrega fala só quando o satélite está livre e cai para legenda em call.

**O que limita:**

- **A IL3.2 depende de coisa que não existe.** Na spec `ideias-assistente` só a I0.1 está feita. A IL3.2
  depende da IL3.1, que depende da IL2.1, IL2.2 e IV3.1. O porteiro (IN1.1) também não existe.
- **A tool `backlog` foi pensada no servidor** (`ayanami/mcp_tools/lazer.py`, ainda stub), mas todos os
  dados deste pedido estão no disco do PC.
- O pedido junta duas coisas em `status`: o progresso (zerado, largado) e o gosto ("adoro"). RDR2 é
  zerado **e** favorito. Ver a decisão D3.
- Não achei dados do Ryujinx em `~/.config/Ryujinx/games` (só `~/Games/Switch/Pokemon Scarlet.xci`).
  Pode ser portátil ou flatpak.

## 2. Ideias complementares

Esforço: **P** até um dia de agente, **M** alguns, **G** é um projeto.

### Fontes: o que ela sabe sem perguntar

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 1 | **Coleções da Steam** | Ler Favoritos e Ocultos do `cloud-storage-namespace-1.json`. Favorito conta como "gosto" (abaixo da fala). Oculto nunca é indicado nem lembrado. | P |
| 2 | **Roda no Linux?** | ProtonDB (`/api/v1/reports/summaries/<appid>.json`, sem chave) em cache mensal. Indicação de jogo "borked" sai fora, e "bronze" vem com aviso. Ele está no Nobara, e indicar jogo que não roda é o pior erro possível. | P |
| 3 | **Preço sem chave** | Para jogo novo, o `appdetails` da Store com `cc=br` já traz o `price_overview` (preço e desconto). Dá o preço sem esperar o ITAD da IL1.1. | P |
| 4 | **Cabe no disco?** | Indicação da biblioteca diz o tamanho e o espaço livre: "uns 70 GB, você tem 120 livres". O tamanho vem do `appinfo` (depots), e isso precisa ser conferido. | P |
| 5 | **Horas fora da Steam** | Além da tabela de sessões do `GameWatcher`: o Ryujinx guarda `timespan_played` e `last_played` por jogo (ver se existe aqui). O que a tabela não cobre fica como "sem horas". | P |
| 6 | **HLTB junto** | O RL.6 já prevê o HowLongToBeat. Puxá-lo para esta onda, porque "o que eu jogo hoje?" sem duração é chute. Se falhar, ela diz que não sabe. | M |

### Status: aprender sem virar formulário

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 7 | **Perguntar em vez de inferir** | Pegou a conquista mais rara de história, ou a de "zerar" quando o jogo tem uma: "vi a conquista do final de Subnautica, marco zerado?". O sim grava com fonte `fala`. | P |
| 8 | **"E aí, curtiu?"** | Depois da 1ª sessão de mais de 1 h num jogo novo, ao fechar o jogo, uma pergunta. Usa a mesma cota de 1 por dia do lembrete. | P |
| 9 | **Largou cedo** | Jogo com menos de 2 h, aberto há mais de 60 dias e nunca mais: entra como candidato a `largado` com fonte `inferido` e pergunta na brecha, sem gravar sozinho. | P |
| 10 | **Correção por voz** | "Não, eu não zerei esse", "tira o Bayonetta da lista", "volta a me lembrar de X". Fala sempre sobrescreve, inclusive fala anterior. | P |

### Indicação: acertar mais

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 11 | **Hoje cabe quanto?** | "O que eu jogo hoje?" leva em conta a hora e o dia (sexta à noite ≠ terça 23h), a média das sessões dele e o HLTB (6). Num dia curto, não indica RPG de 100 h começando do zero. | M |
| 12 | **Humor** | "Tô cansado", "quero algo leve", "quero chorar" mudam o peso das tags (cozy, curto, narrativa). Sem humor dito, nada muda. | P |
| 13 | **Variedade nas 3** | As 3 faladas não podem ser 3 do mesmo gênero: no máximo 2 com a tag principal igual. | P |
| 14 | **Não repetir** | O que ela indicou não volta por 14 dias. "Não" para uma indicação baixa o peso dela, como os pulos da rádio. | P |
| 15 | **Retomar conta** | "O que eu jogo hoje?" também pode indicar um **jogo parado**, com o recap do RL.5 ("você parou depois de 'X', 2 semanas atrás"). O lembrete e a indicação viram a mesma coisa. | P |
| 16 | **Sequência chegando** | Quando a rádio pega notícia de sequência ou remake de um jogo zerado ("Kingdom Come 3 anunciado"), ela liga com o histórico dele. Se ele largou o 1, sugere terminar antes. | M |
| 17 | **"Põe na lista"** | Indicação nova pode ir para a lista de desejos local que a IL1.1 prevê. Enquanto a IL1.1 não sai, vira `quero_jogar` no `game_status`. | P |

### Co-op com a galera

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 18 | **Filtro de co-op** | Das categorias da Store, separar online, local e LAN, e o máximo de jogadores quando a Store informa. "Tenho o quê de co-op pra 4?" | P |
| 19 | **Quem é a galera** | Ele diz "o Fulano tem Valheim" e ela guarda no `remember`. Na indicação de co-op, sobe o que a galera também tem. Sem API de amigos. | M |

### Lembrete de jogo parado: a brecha certa

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 20 | **Onde é a brecha** | Três momentos, nessa ordem: ao abrir a Steam sem jogo rodando, 2 min depois de fechar um jogo (sem ser no meio de outro) ou no bom dia de sábado. Nunca com jogo aberto, call ou fullscreen. | P |
| 21 | **Lembrete com gancho** | O lembrete vem com o recap curto sem spoiler (última conquista, horas, há quanto tempo), em vez de só o nome. | P |
| 22 | **Pausa por jogo** | O mesmo jogo não volta antes de 14 dias. "Esquece esse" vira `largado` (fonte `fala`) e acaba ali. | P |
| 23 | **Feriado e fim de semana** | Se a agenda (IV4.1) disser feriado, o lembrete prefere jogo longo. Até a IV4.1 sair, olha só o dia da semana. | P, depois da IV4.1 |

### Ação e tela

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 24 | **Instalar daqui** | "Bora esse" num jogo não instalado abre `steam://install/<appid>` com confirmação (2 toques/voz), igual às ações perigosas. Instalado, abre o jogo. | P |
| 25 | **Estante na legenda** | A lista completa da resposta vai para a legenda do HUD (já está no pedido). Dá para ter um modo "estante" com capa do `librarycache` (as capas já estão no disco). | M |
| 26 | **"Que jogador eu sou?"** | Resposta divertida com as tags mais jogadas, os zerados do ano e um traço ("você zera RPG longo e larga roguelike"). Ela tem o tom certo para isso. | P |
| 27 | **Na retrospectiva** | A IL5.1 ganha "zerou 1 este mês, voltou para 2 parados". | P, depois da IL5.1 |

## 3. Como eu montaria

- **v1, o pedido mais o que evita erro:** núcleo do pedido + 1 (coleções), 2 (ProtonDB), 3 (preço),
  7 (perguntar zerado), 10 (correção), 13 (variedade), 14 (não repetir), 15 (parado entra na indicação),
  18 (co-op), 20, 21 e 22 (brecha e pausa).
- **v2, o que deixa ela esperta:** 6 (HLTB) + 11 (hoje cabe quanto), 8, 9, 12, 16, 24, 26.
- **Depois, conforme o uso:** 4, 5, 17, 19, 23, 25, 27.

Exemplo de resposta na v1 (os jogos indicados são só ilustração, não conferi se estão na biblioteca):

```
você: o que eu jogo hoje?
ela:  Três ideias. Ghost of Tsushima você zerou, então: Sekiro, na sua biblioteca e nunca aberto,
      é o mesmo clima de samurai. Outer Wilds, porque você curtiu o mistério do Subnautica.
      E The Forest, se a galera topar: são 30 h de vocês lá. A lista inteira está na tela.
      (lista aproximada: veio do cache da Steam)

legenda HUD:
  BIBLIOTECA  Sekiro (nunca aberto, gold no Proton, 25 GB)
              Outer Wilds (nunca aberto, platinum)
  CO-OP       The Forest (30 h, 4 jogadores online)
  PARADO      Cyberpunk 2077 (41 h, parado há 3 meses)
  NOVO        Ghost of Yōtei: R$ 249, sequência do Tsushima (você zerou)
```

## 4. Decisões para o Pedro

- **D1. Onde roda?** (a) Tudo no PC: módulo novo `magi/games/`, tabela no magi-pg pela `007`, tool em
  `magi/agent/tools/`. (b) No servidor, na `backlog` da `ayanami/mcp_tools/lazer.py`, com o PC mandando os
  dados. **Recomendo (a)**: os dados estão todos no disco do PC e a IL3.2 nem começou. A `backlog` do
  servidor vira depois um espelho de leitura para o celular.
- **D2. Porteiro.** O IN1.1 não existe. (a) Na v1, a brecha usa o que o PC já tem: `GameWatcher` (sem jogo),
  `ProactiveSink` (satélite livre, call vira legenda) e uma cota de 1 por dia em disco. Migra para o porteiro
  quando ele sair. (b) Esperar o IN1.1. **Recomendo (a).**
- **D3. Gosto separado do status.** O pedido põe "adoro" e "não curti" na mesma pontuação, mas só
  `nao_curti` é status. (a) Uma coluna `gosto` (-2 a +2, com a mesma regra de fonte) ao lado de `status`,
  porque RDR2 é `zerado` e `gosto = +2`. (b) Só `nota` de 1 a 5. **Recomendo (a)**: "adoro" não é nota.
- **D4. `nunca_abri` é guardado?** Com `Playtime = 0` isso se calcula. (a) Calcular e só gravar quando ele
  falar ("nunca joguei X"). (b) Gravar os ~115. **Recomendo (a)**, para a tabela guardar só o que é dele.
- **D5. Coleções da Steam:** Favoritos contam como `gosto = +1` (fonte `inferido`) e Ocultos saem de
  indicação e lembrete? **Recomendo sim nas duas.**
- **D6. Ela pode perguntar** (ideias 7, 8 e 9)? Se sim, entra na **mesma cota de 1 fala proativa de jogo
  por dia** do lembrete, ou cada tipo tem a sua? **Recomendo a mesma cota.**
- **D7. Linux:** jogo "borked" no ProtonDB some da indicação? **Recomendo sumir**, e os abaixo de "gold"
  saem com aviso.
- **D8. Seed do "gosto de":** os jogos citados (Detroit, Undertale, Inscryption, Slay the Princess,
  The Forest, REMATCH, Unturned, TABS) ganham `gosto = +1` com fonte `fala`, e os gêneros ("JRPG por turnos",
  "sobrevivência") viram peso de tag. Confere?
- **D9. HLTB nesta onda ou na v2?** **Recomendo v2.** O scraping do HLTB quebra fácil e a v1 se sustenta
  sem ele.

## 5. A conferir antes do SDD

- **`appinfo.vdf` v29:** o formato muda com atualização da Steam. O leitor deve falhar com mensagem clara
  e cair para "só os instalados mais os com `Playtime`", e não quebrar a tool.
- **Família e grátis:** ver se dá para separar Family Sharing e free-to-play adicionado (`librarycache`
  mistura). Se não der, fica o aviso de "lista aproximada" que o pedido já prevê.
- **Ryujinx:** achar onde ele guarda o tempo jogado aqui, ou deixar o Switch só com a tabela do `GameWatcher`.
- **Tamanho no `appinfo`:** ver se os depots trazem tamanho usável (ideia 4). Se não trouxerem, a ideia cai.
- **Ligar com a IL3.2:** os requisitos novos entram como RL.12+ e as tarefas como IL3.3+ sem depender da
  IL3.1. A `backlog` (IL3.2) continua com HLTB, conquistas e grátis, e passa a ler a tabela nova.

## 6. Divisão para agentes (prévia, para o SDD)

Paralelo depois de um contrato (dataclasses + migração `007` + chaves do `config.example.toml`):

1. Leitor do `appinfo.vdf` v29 + biblioteca unificada (Steam, coleções, `appmanifest`, `~/Games`, Minecraft).
2. Repo `game_status` (Pg + InMemory), seed e tabela de sessões fora da Steam.
3. Tags, categorias, ProtonDB e preço BR (cache mensal sobre o `steam_tags.py`).
4. Pontuação, jogo parado e indicações (biblioteca + novas filtradas no código), com o "por quê?".
5. Tool, frases de intent, fala curta, legenda do HUD e `remember` do motivo.
6. Brecha e cota diária (lembrete + perguntas) no `ProactiveSink`.

Integração e testes de ponta a ponta comigo no final.

## 7. Decisões do Pedro (2026-11-09)

"Muito bom", com uma troca: **D9 = HLTB já nesta onda**. As demais seguem a recomendação: D1 (a) tudo no
PC, D2 (a) brecha pelo `GameWatcher` e `ProactiveSink`, D3 (a) coluna `gosto`, D4 (a) `nunca_abri`
calculado, D5 sim nas duas, D6 cota única, D7 `borked` some, D8 seed como proposto.

Fica: **v1** = núcleo do pedido + 1, 2, 3, 6 (HLTB), 7, 10, 13, 14, 15, 18, 20, 21, 22. O resto segue no
*Sobras* do `tasks.md`. Nos requisitos as decisões viraram **D21–D29** e os requisitos **RL.12–RL.21**;
tarefas na fase **IL6** do `tasks.md`.

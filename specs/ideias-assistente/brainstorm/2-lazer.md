# Brainstorm 2 — Lazer: jogos, anime/mangá, séries/filmes, música e companhia

Lente: o que a Condessa faz pelo **tempo livre** do Pedro: o que jogar ou assistir, onde, quando
sai, onde ele parou, e como ela fica junto sem atrapalhar. Regras em [contexto.md](contexto.md).

**O que já existe e não se repete aqui** (as ideias abaixo estendem isto):
- `magi/core/steam_local.py`: horas e conquistas lidas do disco, gancho `achievements_idle` e a
  ferramenta `steam_game`. `steam_tags.py` busca o gênero no SteamSpy.
- `magi/news/`: coletores Steam News (jogos instalados), AniList (sequências e próximo episódio da
  lista dele) e RSS de anime e jogos. `progress.py` grava o progresso (AniList: episódios; Steam:
  horas) e `spoiler.py` filtra as notícias.
- Spotify: OAuth, gosto importado (`import_taste`), MPRIS, música proativa e sugestão por gênero do
  jogo. Reações a jogo, FIFA lances (dentro da partida), placar Condessa × Pedro e pós-batalha.

**Fatos de 2026 que mudam o desenho:**
- **Spotify (fev/2026):** app em modo dev exige dono Premium, 5 usuários, e vários endpoints de
  catálogo saíram (top tracks do artista, lançamentos, popularidade). Histórico longo de escuta não
  dá para tirar só do Spotify, por isso o Last.fm aparece abaixo.
- **Trakt:** desde meados de 2026, só conta VIP (US$ 60/ano) cria app de API. Fica de fora: séries
  e filmes usam TMDB e uma tabela local.
- **TMDB** `watch/providers` traz o "onde assistir" por país, com dados da JustWatch, e exige
  citar a JustWatch como fonte. Chave grátis. Não traz o link direto do título no serviço.
- **IsThereAnyDeal API:** chave grátis, `games/overview/v2` (preço atual, menor preço histórico e
  bundles) com `country=BR`, `games/lookup/v1` por appid da Steam, 1000 requisições a cada 5 min.
  Ler a waitlist do ITAD pede OAuth, mas a lista de desejos da Steam já resolve.
- **Lista de desejos da Steam:** `IWishlistService/GetWishlist/v1?steamid=` funciona para lista
  pública, mas a Valve não documenta esse endpoint. Ele pode mudar.
- **HowLongToBeat:** sem API oficial. A biblioteca `howlongtobeatpy` raspa o site e pode quebrar.
- **Calendário da Valve:** Winter Sale de 17/12/2026 a 04/01/2027; Next Fest de 22/02 a
  01/03/2027; Spring Sale de 18 a 25/03/2027.

---

## Ideias (ordem: valor ÷ esforço)

### 1. Radar de promoção da lista de desejos ★ TOP 1
- **O que faz:** uma vez por dia, cruza a lista de desejos da Steam com o ITAD (`country=BR`) e só
  fala quando há motivo claro: menor preço histórico, desconto de pelo menos 50% num jogo que está
  entre os 10 primeiros da lista, ou jogo que saiu do acesso antecipado. Ex.: *"Hades II no menor
  preço que já teve, R$ 47, até terça. Eu já teria comprado, mas a carteira é sua."* No bom dia
  entra uma linha só. Na véspera da Winter Sale: *"amanhã começa a liquidação, separei os 3 da sua
  lista que costumam cair mais."*
- **Por que vale:** ele não precisa abrir a Steam para caçar desconto e não perde o menor preço.
  Tudo é regra (`if` preço ≤ menor histórico), sem IA.
- **Onde:** node 2 (fila procrastinate, 1 vez ao dia) → push e bom dia.
- **API/mês:** US$ 0 (Steam e ITAD são grátis). **CPU/RAM:** desprezível.
- **Exige dele:** o SteamID64, a lista de desejos pública e uma chave grátis do ITAD.
- **Esforço:** P. **Risco:** o endpoint da lista de desejos não é documentado; se falhar, ela avisa
  e a lista vira uma tabela local que ele preenche por voz ("põe X na lista"). Nada é comprado
  sozinho.

### 2. "Onde eu assisto isso?" ★ TOP 2
- **O que faz:** responde por voz ou no celular, usando o TMDB `watch/providers` com `BR`. Ex.:
  *"Frieren está na Crunchyroll; o filme está no Prime para assinante e para alugar na Apple por
  R$ 14,90. Dados da JustWatch."* Com a ideia 5 ligada, avisa quando algo da lista dele chega a um
  serviço que ele assina.
- **Por que vale:** é a dúvida de lazer que mais se repete, e a resposta é exata, sem IA.
- **Onde:** ferramenta MCP no node 2; a resposta sai na Condessa (PC, TV ou celular).
- **API/mês:** US$ 0 (chave grátis do TMDB). Se for preciso entender o título, o roteador local
  resolve.
- **Exige dele:** a lista dos serviços que assina (uma vez, para destacar "você tem").
- **Esforço:** P. **Risco:** o catálogo da JustWatch atrasa alguns dias; a citação da fonte é
  obrigatória.

### 3. "Terminei o 8": progresso por voz ★ TOP 3
- **O que faz:** ele diz *"vi o 8 de Dandadan"*, *"terminei Duna 2"* ou *"larguei Wind Breaker"*,
  e ela grava. Anime e mangá vão para o AniList (mutation `SaveMediaListEntry`, OAuth uma vez).
  Séries e filmes vão para uma tabela local `assistido` (id do TMDB, temporada, episódio, data).
  Resposta curta: *"Marcado. Faltam 4. Esse 8 teve trilha boa, admito."*
- **Por que vale:** é a base do recap, do anti-spoiler, da agenda e da retrospectiva. Sem isso, o
  progresso de séries e filmes não existe (hoje só há AniList e horas da Steam).
- **Onde:** node 2 (MCP); entra por voz no PC, na TV e no celular.
- **API/mês:** US$ 0. **Exige dele:** autorizar o AniList uma vez.
- **Esforço:** P. **Risco:** baixo. Escreve só na lista dele, e nome ambíguo vira pergunta
  ("o anime ou o live-action?").

### 4. Agenda de lazer da semana ★ TOP 4
- **O que faz:** na quinta, numa linha do bom dia e no celular, junta o que sai até domingo:
  episódios (AniList `airingSchedule`, que já é coletado; TMDB `next_episode_to_air` das séries
  marcadas), jogos da lista de desejos com data de lançamento (`appdetails`) e capítulos de mangá
  (ideia 12). Ex.: *"Fim de semana: sexta 13h ep 5 de Frieren; sábado sai Silksong DLC (está na
  sua lista); domingo nada. Ótimo, sobra tempo para perder no FIFA."*
- **Por que vale:** ele planeja o tempo livre sem abrir quatro apps. Reaproveita os coletores.
- **Onde:** node 2 (agenda semanal) → bom dia e push.
- **API/mês:** US$ 0, texto montado por modelo de frase. **Exige dele:** nada além das ideias 1 e 3.
- **Esforço:** P/M. **Risco:** não mostra sinopse de episódio futuro (spoiler); só título da obra e
  número.

### 5. "Onde eu parei?": recap sem spoiler ★ TOP 5
- **O que faz:**
  - **Anime e série:** *"Você parou no 7 de Dandadan há 3 semanas. No 7: [resumo]. O 8 já saiu."*
    O resumo vem da sinopse pt-BR do TMDB **só até o episódio visto**.
  - **Jogo:** junta `LastPlayed`, horas, a última conquista e o diário das conversas. *"Elden Ring:
    parado há 40 dias, 62 h, última conquista 'Leyndell'. Você tinha falado que travou no Godfrey."*
- **Por que vale:** voltar a uma obra parada é o que mais faz desistir dela.
- **Onde:** node 2. Para jogos, o texto pode sair do Qwen3-4B de madrugada e ficar em cache por obra.
- **API/mês:** US$ 0 (TMDB mais IA local). **CPU:** alguns segundos do Qwen por obra, de madrugada.
- **Exige dele:** a ideia 3 ligada.
- **Esforço:** M. **Risco:** sinopse de episódio pode vazar o que vem depois. Por isso só entra o
  texto do próprio episódio visto, cortado no fim, e a resposta sempre diz de onde veio.

### 6. Backlog honesto (HowLongToBeat × horas)
- **O que faz:** *"Persona 5: você tem 31 h, a história principal dá uns 97 h. No seu ritmo (6 h
  por semana), termina em fevereiro."* Também responde *"o que cabe no feriado?"* com a lista de
  jogos instalados cuja história principal leva ≤ 10 h.
- **Por que vale:** decisão concreta e divertida; ela ranqueia o top 3 e defende o seu.
- **Onde:** node 2 (cache do HLTB por appid, renovado por mês).
- **API/mês:** US$ 0. **Exige dele:** nada.
- **Esforço:** P. **Risco:** o HLTB é raspado do site. Se quebrar, ela diz que não sabe e não chuta.

### 7. Anti-spoiler na boca dela
- **O que faz:** estende o `spoiler.py` das notícias para as respostas dela e para o `pesquisar`.
  Antes de falar de uma obra que está na lista dele, compara com o progresso. *"Isso acontece depois
  do ep 9, e você está no 7. Quer mesmo? Diga 'pode contar'."* Para jogo da lista de desejos que
  acabou de sair, aplica uma janela de 3 semanas que corta trama de notícia e de pesquisa.
- **Por que vale:** ela é quem mais sabe das obras, então é quem mais pode estragar uma.
- **Onde:** node 2 (filtro no pipeline de resposta). **API/mês:** US$ 0, regra mais embeddings.
- **Esforço:** P/M. **Risco:** falso positivo chato. Sempre oferece "pode contar".

### 8. Momento "assistindo junto" na TV
- **O que faz:** quando a TV toca algo (Roku ECP `query/media-player`, sessão de mídia do Android
  TV) ou quando ele diz *"vou ver o 8"*, ela entra no momento *assistindo*. Fica sem fala
  proativa, sem push e sem reação passiva, só olhando para a tela no overlay ou no celular. No fim
  ela diz: *"Acabou? Marco o 8?"* (liga na ideia 3). Se ele pausar por mais de 10 min, sai do modo.
- **Por que vale:** é companhia que não atrapalha, e o progresso se grava quase sozinho.
- **Onde:** PC (controle de TV que já existe), TV e celular.
- **API/mês:** US$ 0. **Exige dele:** nada novo.
- **Esforço:** M. **Risco:** Netflix e outros apps não expõem o título. O caminho seguro é a voz,
  e a detecção é bônus. Nada é gravado sem confirmação.

### 9. Last.fm como memória musical
- **O que faz:** grava em scrobble o que o MPRIS já vê (ou conecta o Spotify ao Last.fm) e passa a
  responder com histórico real: *"Ado: 214 execuções este ano, 5ª vez hoje, estou registrando."*
  Alimenta a mania de contar repetições e o placar com dados do ano todo.
- **Por que vale:** depois de fev/2026 o Spotify em modo dev não dá histórico longo. O Last.fm é
  grátis e guarda tudo.
- **Onde:** PC (scrobbler) e node 2 (leitura). **API/mês:** US$ 0, chave grátis.
- **Exige dele:** conta no Last.fm. **Esforço:** P. **Risco:** histórico de escuta numa conta de
  terceiro; o perfil pode ser privado.

### 10. Caça às conquistas ("quase platinou")
- **O que faz:** soma `GetGlobalAchievementPercentagesForApp` (público, sem chave) ao que o
  `steam_local` já lê. *"Faltam 3 para 100% em Hades. A mais rara é 'Pacto completo', 2,1% dos
  jogadores. Isso é vaidade, e eu aprovo."* Só fala quando ele está a ≤ 10% de completar, no
  pós-batalha.
- **Por que vale:** dá motivo para voltar a um jogo quase terminado, com o tom orgulhoso dela.
- **Onde:** PC (disco) e node 2 (porcentagens em cache). **API/mês:** US$ 0.
- **Esforço:** P. **Risco:** nenhum relevante.

### 11. Abertura nova do anime (AnimeThemes)
- **O que faz:** quando a temporada de um anime da lista dele começa, ela busca a OP/ED no
  AnimeThemes.moe (API aberta) e oferece: *"A abertura nova de X saiu. Quer ouvir? Spoiler: perde
  para a Ado."* Se a música for da Ado, ela faz a cena da rivalidade.
- **Por que vale:** junta anime e música, os dois gostos dele, num gancho que é a cara da persona.
- **Onde:** node 2 (busca) e PC (toca pelo Spotify ou abre o vídeo). **API/mês:** US$ 0.
- **Esforço:** P. **Risco:** vídeo de OP pode mostrar cena; ela oferece só o áudio pelo Spotify
  quando houver.

### 12. Capítulos de mangá
- **O que faz:** estende o coletor AniList para `type: MANGA` (lista dele) e usa a API do
  MangaUpdates para saber de capítulos novos. *"Saiu o 180 de Chainsaw Man. Você está no 176."*
- **Por que vale:** o coletor hoje só cobre anime.
- **Onde:** node 2. **API/mês:** US$ 0. **Exige dele:** a lista de mangá no AniList.
- **Esforço:** P/M. **Risco:** data de scan não oficial varia. Ela só cita lançamento oficial
  (MangaPlus) quando a fonte confirmar.

### 13. "O que eu faço hoje?" com critério
- **O que faz:** *"tô com 1h30 e cansado"* → regra local sobre tempo, cansaço (horário e sessão
  longa), backlog (6), episódios novos (4) e lista de desejos em promoção. *"Top 3: ep 8 de
  Dandadan (24 min), uma partida de FIFA, 1 h de Hades. Minha Favorita do Dia é o Hades e não
  discuto."*
- **Por que vale:** decide por ele sem gastar token. É um ranking, a mania dela.
- **Onde:** node 2 ou PC. **API/mês:** US$ 0; o Qwen local entra só se ele quiser conversar.
- **Esforço:** P, depois de 3, 4 e 6. **Risco:** nenhum.

### 14. Retrospectiva do mês ("Wrapped" dela)
- **O que faz:** no dia 1, áudio gravado de madrugada com horas por jogo, conquistas, episódios,
  top artistas (Last.fm), o placar do mês e o *"meu destaque: a semana em que você ouviu Arvo Pärt
  às 3h. Não comento."* Card no HUD e no celular.
- **Por que vale:** fecha o mês com a voz dela, e todos os números já existem.
- **Onde:** node 2 (lote noturno, texto por modelo e Kokoro). **API/mês:** US$ 0, ou cerca de
  US$ 0,02 se ele pedir texto do modelo da nuvem.
- **Esforço:** M. **Risco:** só lazer; trabalho nunca entra, como no placar.

### 15. Temporada de FIFA (entre partidas)
- **O que faz:** depois que o FIFA lances existir, ela acumula as partidas: sequência de vitórias,
  time mais usado, saldo do mês. *"4 vitórias seguidas com o PSG. Recorde da temporada. Fui eu que
  dei sorte."* Uma linha no pós-batalha, e no máximo uma fala por noite.
- **Por que vale:** o FIFA lances cobre só a partida. Isto dá história ao conjunto.
- **Onde:** PC (eventos `gol` e fim de jogo) e node 2 (tabela). **API/mês:** US$ 0.
- **Esforço:** P (depende do FIFA lances). **Risco:** a qualidade do OCR do placar.

### 16. Futebol de verdade (se ele tiver time)
- **O que faz:** com o time configurado, usa football-data.org ou API-Football (plano grátis) para
  avisar *"hoje 21h30 tem o seu time"* e, no fim, *"2×1, sofrido"*. Durante o jogo fica quieta; se
  ele disser que vai ver depois, nada de resultado (anti-spoiler, ideia 7).
- **Por que vale:** joga FIFA, provavelmente acompanha futebol. Falta confirmar.
- **Onde:** node 2. **API/mês:** US$ 0 (até 100 requisições por dia). **Exige dele:** dizer o time.
- **Esforço:** P. **Risco:** cobertura do Brasileirão no plano grátis varia; validar antes.

### 17. Clube do filme da Condessa
- **O que faz:** quando ele marca um filme como visto (3), ela lê os créditos no TMDB, como faz com
  música: *"Trilha do Hans Zimmer. Tese, não fórmula. O filme eu não vi, mas ouvi."* Ela entra no
  ranking pessoal (top 3 do ano) e pode discordar dele.
- **Por que vale:** dá personalidade ao lazer de filme, a parte onde ela tem menos voz hoje.
- **Onde:** node 2. **API/mês:** US$ 0 (TMDB e frases do `condessa-gosto`).
- **Esforço:** P/M; é assunto para o Conselho (gosto de cinema dela). **Risco:** nenhum.

### 18. Jogos grátis que valem a pena
- **O que faz:** uma vez por semana confere os grátis da Epic (endpoint público
  `freeGamesPromotions`) e da GOG. Só avisa se o jogo bate com as tags que ele joga ou se está na
  lista de desejos. *"A Epic dá X de graça até quinta, e está na sua lista."*
- **Por que vale:** jogo de graça sem ruído; o filtro por gosto corta 90% dos avisos.
- **Onde:** node 2. **API/mês:** US$ 0. **Exige dele:** nada.
- **Esforço:** P. **Risco:** endpoint não oficial da Epic; o resgate é sempre dele.

---

## Top 5 (valor alto, esforço P/M, US$ 0)

1. **Radar de promoção da lista de desejos:** Steam + ITAD com `country=BR`, só regra, avisa no
   menor preço histórico e antes da Winter Sale.
2. **"Onde eu assisto isso?":** TMDB/JustWatch para o Brasil, resposta exata por voz.
3. **"Terminei o 8":** progresso por voz no AniList e numa tabela local de séries e filmes. É a base
   das outras.
4. **Agenda de lazer da semana:** episódios, lançamentos da lista e capítulos numa linha da quinta.
5. **"Onde eu parei?":** recap sem spoiler com TMDB até o episódio visto, e de jogos com conquistas
   e diário pelo Qwen local.

Ordem sugerida: 3 → 2 → 1 → 4 → 5. Depois, 7 (anti-spoiler na fala) e 8 (assistindo junto), que
dependem de 3.

## Fontes (2026)
- [Spotify: guia de migração de fev/2026 (modo dev)](https://developer.spotify.com/documentation/web-api/tutorials/february-2026-migration-guide)
- [TMDB: watch providers](https://developer.themoviedb.org/reference/tv-season-watch-providers) ·
  [regiões](https://developer.themoviedb.org/reference/watch-providers-available-regions)
- [IsThereAnyDeal API docs](https://docs.isthereanydeal.com/)
- [Lista de desejos da Steam: endpoint não documentado (cobertura comunitária)](https://glama.ai/mcp/servers/@sharkusmanch/steam-mcp-server/blob/e244c222664beec01ae36fd4db40edaab37b22fa/API_COVERAGE.md)
- [howlongtobeatpy (PyPI)](https://pypi.org/project/howlongtobeatpy)
- [Trakt: limites e API só para VIP](https://wordpress.org/plugins/traktivity/) ·
  [AlternativeTo sobre os limites](https://alternativeto.net/news/2025/2/trakt-tv-has-set-stricter-limits-for-free-users-and-raised-vip-subscription-prices-by-100-/)
- [Calendário de eventos da Steam até 2027](https://www.digitalcitizen.life/valve-reveals-full-steam-sale-and-festival-schedule-through-july-2027/)

# Requisitos — Acessórios da Condessa pelo jogo rodando

> **Status (2026-11-29): ideias aprovadas; protótipos 01–28 aprovados com refações (v2 em andamento) e a
> regra de identidade visual — ver [APROVACAO-2026-11-29.md](APROVACAO-2026-11-29.md).** As I* abaixo são o que foi combinado com ele; as D* ainda estão abertas (cada uma com a
> recomendação). Os protótipos (01–28) estão numa pasta de aprovação fora do repo; nenhuma arte final é
> feita antes do "sim" dele lá.
>
> Arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md). Depende dos SDDs
> [`santuario`](../santuario/requirements.md) (pontos, vagas, R-ARTE) e
> [`santuario-vivo`](../santuario-vivo/requirements.md) (vento, hora do dia).

## Problema

O HUD já sabe o que o Pedro está jogando:

- o chip lê a Steam (`hud/gamerhud.py`: `steam_game()` acha o processo `reaper SteamLaunch AppId=N` e
  `steam_game_name()` lê o nome no `appmanifest_N.acf`), mais o Minecraft fora da Steam;
- `hud/wired/emulador.py` (`emulacao_atual()`) reconhece o emulador Nintendo e põe o Pikachu no palco.

Mas a Condessa não muda nada com isso: o jogo só aparece como texto no chip e, no caso do emulador,
como o Pikachu. Ela poderia "entrar no clima" do jogo, com um acessório que combina com ele e, em
alguns jogos, um pet do mundo dele. Hoje não há como pôr nada na cabeça dela: as folhas não dizem onde a
cabeça está em cada quadro (só a `condessa-cabeca.json` da boca, que cobre 137 de 407 quadros e só
`frente`/`virada`).

## Objetivo

Quando um jogo abre, a Condessa ganha, **por magia**, um acessório na cabeça ou no pescoço que combina com
ele (e às vezes um pet do jogo). Quando o jogo fecha, o acessório some com a mesma magia ao contrário. Ela
continua fazendo tudo o que faz hoje, com o acessório acompanhando a cabeça em cada quadro.

## Critérios de sucesso

1. Com Cyberpunk 2077, The Witcher 3, Red Dead Redemption 2 ou Hogwarts Legacy abertos, ela aparece com o
   acessório do jogo em ≤ 10 s; com um jogo LEGO, com a presilha; com qualquer outro jogo da Steam, com o
   acessório do gênero dele (se houver um); com nada aberto, sem acessório.
2. O acessório fica preso à cabeça em todos os quadros com âncora, sem tremer (erro ≤ 1 px da grade
   da arte) e na vista certa (frente, virada, costas, sentada, deitada).
3. A troca é sempre a magia (brilho, partículas, fade-in), nas cores do acessório, sem gesto de vestir.
4. O repo público não tem arte de jogo nem de marca: sem `MAGI_ACESSORIOS_DIR`, os jogos específicos e o
   LEGO caem no gênero (ou em nada), sem erro.
5. Nenhum dado pessoal sai da máquina nem entra no repo: a loja Steam só é consultada pelo appid.
6. Custo: parada, a camada de acessório não repinta nada; a magia dura ≤ 1,2 s e repinta só a caixa dela.

## Ideias aprovadas (I*) — 2026-11-29

- **I1 — O acessório segue o jogo rodando.** O que vale é o jogo aberto agora (o mesmo que o chip
  mostra, mais o emulador). Jogo fechado = ela tira o acessório.
- **I2 — A ordem da escolha.** Jogo específico → categoria LEGO (nome começa com "LEGO") → gênero (da loja
  Steam) → nada. O gênero sai de um cache local appid → gêneros/tags, buscado na API pública
  `store.steampowered.com/api/appdetails` **só com o appid**. Nunca SteamID, conta ou dado pessoal.
- **I3 — Os jogos específicos.**
  - **Cyberpunk 2077:** visor holográfico neon e uma linha de implante no rosto; pet **drone** flutuante.
  - **The Witcher 3:** medalhão de lobo no pescoço, que às vezes vibra; pets **corvo** (pousado) e **lobo
    branco**. O lobo usa o medalhão da Escola do Lobo como base do visual e tem **olhos de bruxo que
    brilham à noite**. É pet de chão (anda, senta, deita, entra pela borda esquerda como a gata), reserva
    vaga em [`VAGAS.md`](../santuario/VAGAS.md) e é o item mais caro do SDD.
  - **Red Dead Redemption 2:** chapéu de cowboy e lenço no pescoço; a gata ganha uma bandana.
  - **Hogwarts Legacy:** cachecol da **Sonserina** (verde e prata, listrado, sem brasão); pet **coruja**
    pousada no guarda-corpo, que às vezes voa até o ombro dela.
  - Palworld e Stardew Valley **não** têm específico: caem no gênero.
- **I4 — A categoria LEGO.** Uma presilha no cabelo em forma de peça de montar e uma torrinha de peças que
  cresce no chão perto da casa enquanto o jogo roda (reserva vaga).
- **I5 — Os gêneros.** RPG/mundo aberto: tiara com gema · ação/aventura: óculos de aviador na testa ·
  sobrevivência: lanterna de cabeça (acende à noite) · fazenda: chapéu de palha · roguelike/cartas: uma
  carta presa no cabelo · JRPG: laço de fita · esporte: faixa de suor · narrativa: LED na têmpora cuja
  cor segue o humor dela · party: chapéu cone de festa · FPS: headset com microfone · luta: faixa
  hachimaki com as pontas ao vento (o vento do `santuario-vivo`).
- **I6 — Só cabeça e pescoço.** O acessório mora na cabeça ou no pescoço, nunca nas mãos. Cada quadro da
  folha tem uma **âncora da cabeça** (e do pescoço), exportada pelos scripts que compõem a folha. Cada
  acessório tem **um desenho por vista**: frente, virada, costas, sentada, deitada.
- **I7 — Pets do jogo.** Pets novos preferem ser pousados ou flutuantes (3–4 loops cada); o lobo é a
  exceção, pet de chão com o repertório da gata.
- **I8 — A troca é magia.** O acessório aparece com um brilho bem feito, partículas e fade-in, nas cores
  dele (branco+azul, dourado, às vezes vermelho; tabela no [design §5](design.md)). Sem gesto de vestir.
  Sumir é a mesma magia ao contrário.
- **I9 — Arte.** Toda arte nova sai do AI Studio a partir dela ou do quarto (R-ARTE do `santuario`).
  **Arte de jogo ou de marca fica fora do repo público** e é carregada de fora, como o Pikachu
  (`MAGI_*_DIR`); só os acessórios de gênero, genéricos, podem entrar no repo.

## Decisões em aberto (D*) — com a recomendação

- **D1 — De onde vêm as tags finas.** A `appdetails` só traz os gêneros grossos da loja (RPG, Action,
  Adventure, Simulation, Sports, Racing, Casual…) e as categorias; sobrevivência, roguelike, JRPG,
  fazenda, narrativa, party, FPS e luta são **tags** de usuário, que ela não traz.
  *Recomendo* a `appdetails` (gêneros) + a API pública do SteamSpy (`request=appdetails&appid=N`, também só
  com o appid) para as tags, as duas no mesmo cache, mais um arquivo local de correções por appid (fora do
  repo). *Alternativas:* só `appdetails` (os 8 gêneros de tag nunca disparam sozinhos, só pela correção
  local); ou ler as tags do HTML da página da loja (frágil).
- **D2 — Dois jogos ao mesmo tempo** (Steam + emulador, ou dois da Steam). *Recomendo* o **mais recente**
  a abrir ganha; quando ele fecha, volta o outro (com a magia). Entre a Steam e o emulador Pokémon, o
  Pikachu continua no palco de qualquer jeito.
  *Alternativa:* a Steam sempre ganha do emulador.
- **D3 — Emulador e Minecraft.** Não têm gênero da loja. *Recomendo* uma tabela fixa pequena: emulador
  Pokémon → JRPG (laço); outro emulador Nintendo → ação/aventura (aviador); Minecraft → sobrevivência
  (lanterna). *Alternativa:* nada para os dois.
- **D4 — Na escada e de costas.** *Recomendo* que todo acessório tenha a vista `costas` (o chapéu por
  trás, o nó do lenço, a alça dos óculos, a parte de trás do headset) e apareça na escada e no terminal.
  *Alternativa:* ele some (fade de 150 ms, sem magia) nos quadros de costas e volta depois.
- **D5 — Acessório e pose deitada/dormindo.** *Recomendo:* os chapéus (cowboy, palha, cone) descem para o
  rosto quando ela dorme (o "chapéu sobre os olhos"); os do pescoço ficam; os da testa/têmpora (visor,
  aviador, headset, lanterna, LED) ficam na vista `deitada` com a luz apagada. *Alternativa:* todos ficam
  iguais na vista `deitada`, sem o gag do chapéu.
- **D6 — O lobo e a gata.** *Recomendo:* ela desconfia na chegada dele (o mesmo `gato:desconfiar` do
  Pikachu: arrepia, chia, senta) e, depois de 2–5 min com o lobo parado, deita a uma vaga dele (sem
  encostar). *Alternativa:* a gata sai pela borda esquerda enquanto o lobo está no palco.
- **D7 — O lobo e o andar de cima.** *Recomendo* que o lobo fique **só no andar de baixo**: quando ela sobe,
  ele deita no pé da escada (ou numa vaga livre) e a espera; a folha não precisa de escada.
  *Alternativa:* ele sobe com ela (mais uma folha, a escada do lobo).
- **D8 — Vaga da torre LEGO.** *Recomendo* a torre à direita da casa, no lugar da gata (~1530–1580 px QHD),
  com a gata indo para a esquerda dela (a alternativa já prevista em `VAGAS.md`) enquanto a torre existe.
  *Alternativa:* a torre no canto esquerdo do PARAPEITO (~870–910), longe da casa.
- **D9 — Pets do Witcher juntos?** *Recomendo* o corvo **sempre** e o lobo chegando 2–5 min depois de o
  jogo abrir (e saindo pela esquerda antes do sumiço do medalhão). *Alternativa:* um ou outro por sessão,
  sorteado.
  **Decidido (Pedro, 2026-12-01):** o lobo chega **logo depois do corvo** (3–6 s), não minutos depois.
- **D10 — Tempos da troca.** *Recomendo* o jogo aberto há ≥ 5 s para ganhar o acessório (pula launcher e
  atualização) e fechado há ≥ 2,5 s para tirar (D10, Pedro 2026-12-01: "2 a 3 s"; era 15 s).
- **D11 — Tabela de cores da magia** ([design §5](design.md)). *Recomendo* aprovar como está.
- **D12 — Sem a arte de fora.** Com o jogo específico aberto e sem `MAGI_ACESSORIOS_DIR` (ou sem a peça
  dele lá): *recomendo* cair no próximo nível (LEGO → gênero → nada), em silêncio, com uma linha no log.
  *Alternativa:* nada.

## Requisitos (EARS)

- **R1 — Jogo atual.** O HUD DEVE expor o jogo atual como `Jogo(fonte, appid, nome)` (`fonte` ∈ `steam`,
  `minecraft`, `emulador`), lido no mesmo ciclo do chip. QUANDO nada estiver aberto, DEVE ser `None`.
- **R2 — Escolha.** QUANDO o jogo atual mudar, o HUD DEVE escolher o acessório na ordem específico → LEGO →
  gênero → nada (I2), pela tabela do design, sem Qt e sem rede na thread da interface.
- **R3 — Debounce.** O acessório SÓ DEVE trocar quando a escolha nova durar os tempos da D10.
- **R4 — Cache de gêneros.** O HUD DEVE guardar gêneros/tags por appid num cache local fora do repo. SE o
  appid não estiver no cache, ENTÃO DEVE buscar em segundo plano (só appid, sem cookie nem chave) e, até a
  resposta, usar LEGO/nada. SE a busca falhar, ENTÃO DEVE gravar a falha e só tentar de novo depois de 1
  dia. Com `MAGI_NO_STEAM_LOJA=1`, NÃO DEVE acessar a rede.
- **R5 — Correções locais.** O HUD DEVE ler um arquivo opcional fora do repo que força ou desliga o
  acessório de um appid; ele ganha da tabela e do cache.
- **R6 — Âncora.** Cada quadro da folha da Condessa (e dos temas) DEVE ter, num json exportado pelos
  scripts de composição, a vista da cabeça e os pontos da cabeça e do pescoço (ou `null` = sem âncora).
  QUANDO o quadro não tiver âncora, o acessório NÃO DEVE ser desenhado nele.
- **R7 — Camada.** O ator DEVE desenhar o acessório da vista do quadro, preso à âncora, na frente ou atrás
  da cabeça conforme o desenho, com o mesmo espelho e o mesmo deslocamento do quadro.
- **R8 — Magia.** QUANDO o acessório entrar, o HUD DEVE tocar a magia (brilho → partículas → fade-in) nas
  cores dele; QUANDO sair, a mesma ao contrário. A magia NÃO DEVE interromper a rotina dela.
- **R8.1 — Nada seco (Pedro, 2026-11-30).** TODA alteração na aparência dela (peça, visual/recolor da
  roupa, troca do Pochita pela Pokébola, e as que vierem) DEVE ter animação para aparecer, mudar ou sair.
  A roupa e a Pokébola DEVEM surgir pela mesma magia da peça. Só a partida do HUD (o acessório já valendo
  ao abrir) e `MAGI_NO_MAGIA=1` trocam sem animação.
- **R8.2 — O "tcham".** QUANDO a entrada terminar, o HUD DEVE tocar um fecho visível (o "tcham") que deixe
  claro que o item foi carregado (design §5.1).
- **R9 — Arte de fora.** A arte dos jogos específicos e do LEGO (acessórios e pets) DEVE ser lida de
  `MAGI_ACESSORIOS_DIR`. SE faltar, ENTÃO vale a D12.
- **R10 — Pets.** QUANDO o acessório tiver pet, o HUD DEVE criar o pet (pousado, flutuante ou de chão) e
  retirá-lo, com a entrada/saída dele, quando o acessório sair. **Por enquanto (Pedro, 2026-11-30), todo pet
  chega andando para a vista e sai andando, como o Pikachu faz** (os voos e a torre crescendo ficam para
  depois). O pet de chão DEVE respeitar as vagas do
  `VAGAS.md` (`Geometria.validar()`).
- **R11 — Vivos.** A lanterna DEVE acender pelo peso da noite; o LED DEVE ter a cor de `cor_humor`; as
  pontas do hachimaki DEVEM seguir o `Vento` do `vivo_tecnica`; os olhos do lobo DEVEM brilhar pelo peso
  da noite; o medalhão DEVE vibrar de vez em quando.
- **R12 — Desligar.** Com `MAGI_NO_ACESSORIOS=1`, o HUD NÃO DEVE mostrar acessório nem pet de jogo.
  `MAGI_ACESSORIO=<id>` DEVE forçar um acessório (prévias e testes).

## Fora do escopo

- Acessórios nas mãos, roupas inteiras, troca de cabelo.
- Reagir ao que acontece dentro do jogo (fase, morte, conquista).
- Horas de jogo, conquistas, perfil ou qualquer dado da conta Steam.
- As telas `cartao` e `discreta` (a camada vale onde o ator aparece; outras telas, depois).

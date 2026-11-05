# Tarefas — Reações da Condessa

Implementa [design.md](design.md), [spec.md](spec.md) e [requirements.md](requirements.md). Cada
tarefa é feita por **um agente** com janela de **até 128k tokens** (teto duro). Várias rodam em
paralelo (campo *Paralelo*); o orquestrador (Pedro ou a sessão principal do Claude Code) só lança
uma tarefa quando todas as de *Depende de* estão no `main`.

## Regras para o agente

1. **Leia só o pacote da tarefa** (campo *Lê*). Design por `§`, spec por `spec §`, requisitos por
   `R`, acordo do Conselho por `acordo §` (`persona/conselho/atas/2026-10-08-reacoes/acordo.md`).
2. **Orçamento planejado ≤ 60k tokens**; o resto da janela de 128k é margem. Perto de 100k: pare,
   faça commit do que está verde e anote o que faltou no fim desta lista (seção *Sobras*).
3. **Contratos primeiro:** use `hud/wired/reacoes/contratos.py` e as assinaturas dos stubs; não
   leia o código de outras tarefas.
4. **Só os arquivos do campo *Escreve*.** Precisou de outro? Pare e anote em *Sobras*.
5. **Arquivos grandes por trecho** (`grep -n` + leitura por intervalo): nunca leia inteiros
   `hud/gamerhud.py`, `hud/wired/portrait.py`, `hud/wired/integration.py`, `hud/wired/data.py`.
6. **Testes curtos:** `uv run pytest -q -x tests/hud/<arquivo>` e `uv run ruff check <seus arquivos>`.
   Relógio e `rng` sempre injetados; nada de `sleep` real.
7. **Nada ao vivo nos testes:** sem `wpctl`, `dbus-monitor`, `dnf`, `git` do repositório real,
   `claude` ou Konsole de verdade (subprocesso é injetado/falso). Nunca `qdbus`/`gdbus` para
   KGlobalAccel/KWin.
8. **Uma tarefa = um commit** com o ID (`R1.2: detectores de música`), na branch `reacoes/<ID>`;
   merge no `main` pelo orquestrador.
9. **Reação condicionada não entra em `catalogo.ATIVAS`** sem o sinal dela pronto (R8).

Estimativa: 1k tokens ≈ 3,5 KB de português ou 4 KB de código. Tamanhos: `requirements.md` ~2,5k,
`design.md` ~2,5k, `spec.md` ~4k, `acordo.md` ~6k, `reacoes.md` ~5k, `reactions.py` ~7k.

Formato: **Lê** · **Escreve** · **Depende de** · **Orçamento** · **Pronto** · **Paralelo**.

## Grafo

```
R0.1 ─┬─ R0.2 ─┐
      ├─ R0.3  │
      └─ R0.4 ─┴─ R0.5 ─┬─ R1.1 ┬─ R1.2 ┬─ R1.3 ┬─ R1.4 ┬─ R1.5 ── (onda 1 pronta: 87 reações)
                        │       (paralelas entre si)
                        ├─ R2.A (dep R1.5)   ├─ R2.B ── R2.F
                        ├─ R2.C  ├─ R2.D  ├─ R2.E  ├─ R2.G      (paralelas entre si)
                        └─ R3.1 (arte, Pedro) ……… R3.2 (validação, no fim)
```

---

## Fase R0 — Motor

- [x] **R0.1 Contratos e esqueleto** — pacote `hud/wired/reacoes/` com `contratos.py` (spec §2:
  `EFEITO`, `Passo`, `Classe`, `Def`, `Disparo`), `__init__.py` com `DETECTORES` já listando todos
  os módulos do spec §5, e **stubs** de `det_tempo`, `det_musica`, `det_sistema`, `det_claude`,
  `det_entrada`, `det_conversa`, `det_volume`, `det_notif`, `det_extras`, `passivas`, `humor`,
  `atividade`, `governador`, `registro`, `catalogo` (assinaturas finais, corpo vazio). `Reaction`
  ganha `efeitos` e `corpo` (spec §2). *(R1, R5)*
  - Lê: design §2–§4, spec §1–§2, `hud/wired/reactions.py` linhas 1–95 (cabeçalho, `Reaction`, `REACTIONS`)
  - Escreve: `hud/wired/reacoes/*.py`, `hud/wired/reactions.py` (só a dataclass `Reaction`), `tests/hud/test_reacoes_contratos.py`
  - Depende de: —
  - Orçamento: ~35k
  - Pronto: testes dos contratos e todos de `tests/hud/test_wired_reactions.py` verdes; `ruff` limpo; cada stub tem docstring com a tarefa dona.
  - Paralelo: —

- [x] **R0.2 Governador e registro** — `governador.escolher(disparos, agora, ctx) -> Def|None` com
  todas as regras do spec §3 (cotas, cooldown, prioridade, fila, bloqueios, blush, lágrima, Ado,
  desligadas do Pedro) e `aplicar_bloqueios(def, ctx) -> tuple[Passo]` (C8/C11 → C9, tira `tear`
  fora de hora). `registro.gravar(...)` em `~/.local/state/magi/reacoes.jsonl` com giro de 5 MB
  (caminho injetável). *(R2, R3, R10, R11)*
  - Lê: `hud/wired/reacoes/contratos.py`, spec §3, requirements R2–R3, R10–R11
  - Escreve: `hud/wired/reacoes/governador.py`, `hud/wired/reacoes/registro.py`, `tests/hud/test_reacoes_governador.py`
  - Depende de: R0.1
  - Orçamento: ~50k
  - Pronto: CA-03 (24 h simuladas, relógio falso) e CA-07 verdes; um teste por linha da tabela do spec §3.
  - Paralelo: R0.3, R0.4

- [x] **R0.3 Retrato: efeitos, corpo e madrugada** — efeitos `zz`, `tear`, `vein`, `sparkle` no
  `_reaction_effect` (até 3 por passo, de `Reaction.efeitos`); extras `sway`, `tails`, `fone_on/off`,
  `braco:P*`, `iris:<olhar>` (asset ausente → ignora); `_reacting()` aceita `sleeping` de noite
  quando a reação vem marcada noturna (campo `noturna` na `Reaction`). *(R1.1, R6, design §6)*
  - Lê: design §6, spec §2, `hud/wired/portrait.py` por trecho: `grep -n "_reacting\|_resting\|_reaction_effect\|r.bob\|live:" ` e só esses intervalos; `docs/design/CONDESSA-RETRATO.md` §Montagem
  - Escreve: `hud/wired/portrait.py`, `hud/wired/reactions.py` (só o campo `noturna` em `Reaction`), `tests/hud/test_wired_portrait.py` (casos novos)
  - Depende de: R0.1
  - Orçamento: ~60k
  - Pronto: CA-06 verde; testes antigos do retrato sem mudar asserção; cada efeito novo desenha sem erro com e sem assets.
  - Paralelo: R0.2, R0.4

- [x] **R0.4 Catálogo** — as 110 `Def` em `catalogo.py`: 90 da planilha (49 e 68 marcadas
  `substituida=True`, fora de `ATIVAS`) e I1–I20, com passos/ms (de `reacoes.md` e acordo §2),
  classes (spec §3), `sinal` (spec §5), `cooldown_s`. As de variante (spec §1) entram como
  variante da chave atual, não `Def` nova. `ATIVAS` = sem sinal pendente. Script de checagem:
  conta 110 na lista e ≥ 80 em `ATIVAS`. *(R1, R5, R8)*
  - Lê: `hud/wired/reacoes/contratos.py`, spec §1, §3, §5, `persona/conselho/atas/2026-10-08-reacoes/reacoes.md`, acordo §1–§2
  - Escreve: `hud/wired/reacoes/catalogo.py`, `tests/hud/test_reacoes_catalogo.py`
  - Depende de: R0.1
  - Orçamento: ~60k
  - Pronto: CA-05 verde; teste confere 110 itens, 87 em `ATIVAS`, toda chave única, 1–4 passos, IDs de asset válidos (B1–B17, C1–C14, F1–F7, V1–V6, O1, D1–D9, E2–E3, P2–P13).
  - Paralelo: R0.2, R0.3

- [x] **R0.5 Ligação no Reactor** — `Reactor.observe` roda `DETECTORES` + passivas (a cada 10 s) →
  governador → toca a sequência; `active(now)` devolve o passo atual como `Reaction` de 1 rosto
  (com `efeitos`, `corpo`, `noturna`); `_music`/`_decide` passam a emitir `Disparo` em vez de
  `fire` direto; `ctx` montado uma vez por tick (design §4). Teste de desempenho CA-08. *(R1, R2, design §4)*
  - Lê: design §3–§4, spec §2–§3, `hud/wired/reacoes/{contratos,governador,catalogo,__init__}.py` (só assinaturas), `hud/wired/reactions.py` inteiro, `hud/wired/integration.py` linhas 300–330
  - Escreve: `hud/wired/reactions.py`, `tests/hud/test_wired_reactions.py` (casos novos), `tests/hud/test_reacoes_tick.py`
  - Depende de: R0.2, R0.3, R0.4
  - Orçamento: ~60k
  - Pronto: CA-01, CA-02, CA-08 verdes.
  - Paralelo: —

## Fase R1 — Detectores com sinais que já existem (onda 1: 87 reações)

Todas dependem de **R0.5** e rodam **em paralelo entre si** (cada uma só no próprio módulo).

- [x] **R1.1 Passivas e humor** — `humor.fatores(ctx)` (12 fatores, acordo §4) e
  `passivas.sortear(ctx, agora, rng)` para 1–4, 6–14, 16, 21–23 (spec §5); respirar/piscar
  contínuos não passam pelo sorteio. *(R4)*
  - Lê: `contratos.py`, spec §4–§5, acordo §1 (linhas 1–23) e §4
  - Escreve: `hud/wired/reacoes/humor.py`, `hud/wired/reacoes/passivas.py`, `tests/hud/test_reacoes_passivas.py`
  - Orçamento: ~50k
  - Pronto: CA-04 para estas linhas; 10 000 sorteios com fator "Pedro mal" nunca escolhem 8 ou 16; "Favorita do Dia" nunca favorece 12.

- [x] **R1.2 Música** — `det_musica.detectar` para 24–30, 32, 33, 78, 81, 83, 85, 89, I3, I7–I15
  (spec §5; listas `[listas]` do gosto; contagem de plays/pulos do `Reactor` via `ctx`). 33, I3,
  I13, I12 como variantes (spec §1).
  - Lê: `contratos.py`, spec §1, §5, acordo §1 (24–33, 78–89) e §2 (I3, I7–I15), `persona/condessa-gosto.toml` (`[listas]`, `[contexto]`), `hud/wired/reactions.py` linhas 136–272 (`Taste`, `Verdict`)
  - Escreve: `hud/wired/reacoes/det_musica.py`, `tests/hud/test_reacoes_musica.py`
  - Orçamento: ~60k
  - Pronto: CA-04 para estas linhas; Ado nunca recebe blush/love; 26 nunca dispara antes de 60 s.

- [x] **R1.3 Sistema** — `det_sistema.detectar` para 34–42 (sem 43), 44, 45, 48, 80, 84, I4, I5,
  I6, com histerese (hot 85 °C / alívio < 78 °C; rede: sem `net_ip` ≥ 10 s).
  - Lê: `contratos.py`, spec §1, §3, §5, acordo §1 (34–48, 80, 84) e §2 (I4–I6), `hud/wired/main_screen.py` linhas 100–160 (`Snapshot`)
  - Escreve: `hud/wired/reacoes/det_sistema.py`, `tests/hud/test_reacoes_sistema.py`
  - Orçamento: ~50k
  - Pronto: CA-04 para estas linhas; oscilação 84↔86 °C por 10 min gera no máximo 1 `hot`.

- [x] **R1.4 Tempo, tédio e atividade** — `atividade.py` (evento real, último uso, primeiro do dia;
  arquivo de estado injetável) e `det_tempo.detectar` para 17–20, 57–62, I1, I2, I16, I17, I19
  (data do 1º commit lida uma vez, com `git` injetado).
  - Lê: `contratos.py`, spec §3, §5 (parágrafo "Evento real"), acordo §1 (17–20, 57–63) e §2 (I1, I2, I16, I17, I19)
  - Escreve: `hud/wired/reacoes/atividade.py`, `hud/wired/reacoes/det_tempo.py`, `tests/hud/test_reacoes_tempo.py`
  - Orçamento: ~55k
  - Pronto: CA-04 para estas linhas; 18 nunca com jogo/Claude/música nota ≥ 1; 20/57/62 tocam mesmo com cota cheia (teste com governador real).

- [x] **R1.5 Claude Code, entrada e conversa existente** — `GitStatus` ganha `head` (hash curto);
  `det_claude` para 52, 53, 56, 75, 82, 90; `det_entrada` para 5, 64, 66; `det_conversa` para
  71–73 (listas `noticia_*`), 79 (humor ≤ 1), I18 (Magui `falando` → parada).
  - Lê: `contratos.py`, spec §5, acordo §1 (5, 52–56, 64, 66, 71–79, 82, 90) e §2 (I18), `hud/wired/data.py` por trecho (`class ClaudeView`, `class GitStatus`)
  - Escreve: `hud/wired/data.py` (só `GitStatus`), `hud/wired/reacoes/det_claude.py`, `hud/wired/reacoes/det_entrada.py`, `hud/wired/reacoes/det_conversa.py`, `tests/hud/test_reacoes_claude.py`, `tests/hud/test_reacoes_entrada_conversa.py`
  - Orçamento: ~60k
  - Pronto: CA-04 para estas linhas; 72/73 nunca com palavra de morte/desastre seguida de riso.

- [x] **R1.6 Integração da onda 1** — fechar as sobras de ligação deixadas por R1.1–R1.5:
  `Snapshot.git_head` preenchido com `GitStatus.head`; `Reactor.on_click` acrescenta `(now, alvo)` em
  `ctx["cliques"]` (últimos 30 s) e chama `atividade.evento`; `ctx["plays"]` (plays do dia da faixa
  atual, do `Reactor`) e `ctx["artista_novo"]` (artista nunca visto, do `_seen`) para 28 e 33; e o que
  mais a seção *Sobras* listar como "o `Reactor` precisa pôr no `ctx`", se couber no orçamento.
  - Lê: seção *Sobras* inteira, `hud/wired/reactions.py` (`Reactor`), `hud/wired/integration.py` (trecho que monta o `Snapshot`: `grep -n "Snapshot(\|git" `), `hud/wired/main_screen.py` linhas 100–160, docstrings dos `det_*.py`
  - Escreve: `hud/wired/reactions.py`, `hud/wired/integration.py`, `hud/wired/main_screen.py` (campo), os `det_*.py` só para trocar a dedução local pela chave nova do `ctx`, `tests/hud/test_reacoes_integracao.py`
  - Depende de: R1.1–R1.5
  - Orçamento: ~50k
  - Pronto: teste de ponta a ponta (`Reactor` real + `Snapshot` sintético) dispara 28, 33, 64, 66 e 75; `tests/hud` inteiro verde; marco onda 1 abaixo cumprido.
  - Paralelo: —

> **Marco onda 1:** depois de R1.1–R1.5, rodar `tests/hud` inteiro e o teste de contagem: ≥ 87
> reações em `ATIVAS` disparando. Atualizar `docs/PROXIMOS-PASSOS.md` §7.

## Fase R2 — Sinais novos (cada um destrava reações condicionadas)

Dependem de **R0.5** (e do detector dono, quando indicado); **paralelas entre si**. Cada uma move
suas reações para `ATIVAS` editando **só** a linha `sinal=` delas em `catalogo.py` (conflito de
merge trivial, resolvido pelo orquestrador).

- [x] **R2.A Retrato clicável e hover** — mouse tracking na área do rosto; gestos do spec §6 A;
  decisão D1 (padrão: PTT espera 250 ms); `Reactor.on_hover`; reações 15, 65, 67, 69, 70, 77 em
  `det_entrada`; 64 passa a valer também no retrato.
  - Lê: spec §6 A, requirements D1, `hud/gamerhud.py` por trecho (`mousePressEvent`…`wired_click`, ~1885–1935, e `clickable`), `hud/wired/main_screen.py` (`mascot_tick`), `det_entrada.py`
  - Escreve: `hud/gamerhud.py`, `hud/wired/integration.py` (só `on_hover`), `hud/wired/reactions.py` (só `on_hover`), `hud/wired/reacoes/det_entrada.py`, `catalogo.py` (linhas `sinal=`), `tests/hud/test_reacoes_retrato.py`
  - Depende de: R0.5, R1.5
  - Orçamento: ~60k
  - Pronto: teste com eventos Qt sintéticos (`QTest`) dispara cada gesto; clique simples ainda manda `push_to_talk`.

- [x] **R2.B Tag do turno (núcleo → HUD)** — classificador local `turn_tag` no núcleo (reusa as
  regras de palavras do `mood.py`), `TurnTagMsg` em `contracts.py`, envio pelo canal do HUD, campo
  `turn_tag` no `Snapshot`; reações 74, 76, 86, 87 em `det_conversa`.
  - Lê: spec §6 B, `magi/memory/mood.py` (docstring e regras de palavras), `magi/common/contracts.py` (`_HudMsg`, `MoodMsg`), `hud/wired/integration.py` (trecho que trata `MoodMsg`: `grep -n mood`), `det_conversa.py`
  - Escreve: `magi/memory/turn_tag.py`, `magi/common/contracts.py`, o ponto do núcleo que manda `MoodMsg` (achar com `grep -rn "MoodMsg(" magi`), `hud/wired/integration.py`, `hud/wired/main_screen.py` (campo), `hud/wired/reacoes/det_conversa.py`, `catalogo.py` (linhas `sinal=`), `tests/memory/test_turn_tag.py`, `tests/hud/test_reacoes_tag.py`
  - Depende de: R0.5, R1.5
  - Orçamento: ~60k
  - Pronto: frases de teste (elogio, zoeira, correção, neutra) classificadas certo; tag com > 10 s ignorada.

- [x] **R2.C Hooks do Claude Code** — `hud/tools/claude_hook.py`, leitura em `ClaudeStats`
  (`last_event`), reações 54, 55 em `det_claude`; trecho de `settings.json` documentado para o Pedro
  instalar (D2) em `docs/design/CONDESSA-REACOES.md`.
  - Lê: spec §6 C, `hud/wired/data.py` por trecho (`class ClaudeView`, `class ClaudeStats`), `det_claude.py`
  - Escreve: `hud/tools/claude_hook.py`, `hud/wired/data.py` (só `ClaudeView`/`ClaudeStats`), `hud/wired/reacoes/det_claude.py`, `catalogo.py`, `docs/design/CONDESSA-REACOES.md`, `tests/hud/test_claude_hook.py`
  - Depende de: R0.5, R1.5
  - Orçamento: ~40k
  - Pronto: hook falso grava linha; `ClaudeStats` lê só o novo; arquivo gira em 1 MB. **Não** editar `~/.claude/settings.json`.

- [x] **R2.D Volume do PipeWire** — thread de 1 s com `wpctl` (subprocesso injetado), campo
  `volume`; `det_volume` para 31 e a variante de pico do 26.
  - Lê: spec §6 D, `hud/wired/data.py` (um leitor existente como modelo: `class GitStatus`), `contratos.py`
  - Escreve: `hud/wired/data.py` (classe nova `Volume`), `hud/wired/integration.py` (ligar a thread e o campo), `hud/wired/main_screen.py` (campo), `hud/wired/reacoes/det_volume.py`, `catalogo.py`, `tests/hud/test_reacoes_volume.py`
  - Depende de: R0.5
  - Orçamento: ~40k
  - Pronto: saída falsa do `wpctl` (`Volume: 0.45`, `[MUTED]`, erro) parseada; salto ≥ 20 pp em ≤ 2 s dispara 31.

- [x] **R2.E Notificações (D-Bus, só escuta)** — leitor do `dbus-monitor` em thread (processo
  injetado), campo `notif`; `det_notif` para 46 (≤ 1/10 min) e 47 (urgência crítica).
  - Lê: spec §6 E, design §5 (proibição), `hud/wired/data.py` (modelo de leitor), `contratos.py`
  - Escreve: `hud/wired/data.py` (classe nova `Notificacoes`), `hud/wired/integration.py`, `hud/wired/main_screen.py` (campo), `hud/wired/reacoes/det_notif.py`, `catalogo.py`, `tests/hud/test_reacoes_notif.py`
  - Depende de: R0.5
  - Orçamento: ~45k
  - Pronto: texto gravado de `dbus-monitor` (fixture) parseado; processo morre com o HUD; nenhum `qdbus`/`gdbus` no código (teste com `grep`).

- [x] **R2.F Voz baixa** — tag `sussurro` no `turn_tag` a partir do `ToneMetadata`; reação 88.
  - Lê: spec §6 F, `magi/memory/turn_tag.py`, `grep -n "ToneMetadata" -r magi` (só a dataclass)
  - Escreve: `magi/memory/turn_tag.py`, `hud/wired/reacoes/det_conversa.py`, `catalogo.py`, `tests/memory/test_turn_tag.py`
  - Depende de: R2.B
  - Orçamento: ~30k
  - Pronto: tom abaixo do limiar → `sussurro`; 88 dispara com a tag.

- [x] **R2.G Sinais menores** — ventoinha (hwmon, raiz injetável), `needs-restarting` (6 h,
  subprocesso injetado), capturas (mtime), `[datas]` do gosto; `det_extras` para 43, 50, 51, 63.
  I20 fica para R3.1 (arte P13).
  - Lê: spec §6 Extras, `hud/wired/data.py` (modelo de leitor), `persona/condessa-gosto.toml` (`[datas]`), `contratos.py`
  - Escreve: `hud/wired/data.py` (classes novas `Ventoinha`, `Reinicio`, `Capturas`), `hud/wired/integration.py`, `hud/wired/main_screen.py` (campos), `hud/wired/reacoes/det_extras.py`, `catalogo.py`, `tests/hud/test_reacoes_extras.py`
  - Depende de: R0.5
  - Orçamento: ~55k
  - Pronto: hwmon falso em `tmp_path`; rc 0/1/erro do `dnf`; data do dia em `[datas]` dispara 63 uma vez.

> R2.D, R2.E e R2.G mexem em `data.py`, `integration.py` e `main_screen.py` só para **adicionar**
> classe/campo/linha nova; o orquestrador faz o merge em sequência (D → E → G) se houver conflito.

## Fase R3 — Arte e validação

- [x] **R3.1 Arte nova** (código; arte pendente do Pedro) — **Pedro gera** (aba Assets novos da planilha da ata): prio 0 D1/D2/D6/D8;
  prio 1 E3, B16, D7; prio 2 P9, P10, B17, P12, P13; prio 3 P11. Agente: `condessa_build.py`
  aceita os IDs novos; efeitos em código passam a usar o PNG quando existir; I20 entra em `ATIVAS`
  quando P13 existir.
  - Lê: `hud/tools/condessa_build.py` por trecho (constantes do topo e `main`), `docs/design/CONDESSA-RETRATO.md`
  - Escreve: `hud/tools/condessa_build.py`, `hud/wired/portrait.py` (só a troca código → PNG dos efeitos), `catalogo.py`, `tests/hud/test_condessa_build.py`
  - Depende de: R0.3, R0.4 (e a arte)
  - Orçamento: ~50k
  - Pronto: build com pasta de teste contendo os IDs novos gera os arquivos; ausência de cada um não quebra.

- [~] **R3.2 Validação de uma semana** (script pronto; falta a semana de uso do Pedro) — **precisa do Pedro.** Usar 7 dias; script
  `hud/tools/reacoes_relatorio.py` lê `reacoes.jsonl` e mostra por hora: ativas, passivas, furos
  de cota, top 10. Critérios de sucesso 3 e 4 do requirements. O que estiver poluindo volta ao
  Conselho (`/conselho`).
  - Lê: requirements (Critérios), spec §3, R10
  - Escreve: `hud/tools/reacoes_relatorio.py`, `tests/hud/test_reacoes_relatorio.py`, `docs/perf/reacoes.md`
  - Depende de: onda 1 completa (R1.1–R1.5)
  - Orçamento: ~30k
  - Pronto: relatório gerado com dados reais; CPU medida; nota do Pedro registrada.

## Fase R4 — Limpeza

- [x] **R4.1 Comentários de música por voz** — "Condessa, sem comentário de música" e "pode comentar música de novo" gravam `[falas] musica` em `~/.config/magi/condessa-gosto.toml`, preservando o resto do arquivo; o HUD respeita sem reiniciar (o `Taste` já relê pelo mtime).
  - Lê: `docs/PROXIMOS-PASSOS.md` §7, `hud/wired/reactions.py` (classe `Taste`, `_falar`), `magi/core/router.py` por trecho, `magi/core/actions/celular.py` (modelo)
  - Escreve: `magi/core/actions/falas.py`, `magi/core/intents.yaml`, `magi/common/contracts.py` (`IntentId`), `magi/core/router.py` (campo `exige`), `magi/core/assemble.py` (`default_handlers`), `magi/core/phrases.yaml`, `magi/core/i18n/en-gb.yaml`, `docs/PROXIMOS-PASSOS.md` §7, `tests/core/test_falas_musica.py`, `tests/hud/test_reacoes_falas_voz.py`
  - Depende de: —
  - Orçamento: ~40k
  - Pronto: frases roteadas sem colidir com mudo nem com intents de música; arquivo com outras seções e comentários sobrevive à gravação; o `Reactor` para de legendar música sem reiniciar.

## Sobras

(agentes anotam aqui o que faltou no pacote ou ficou para depois)

- R0.1: `Def` ganhou `variante` e `substituida` (citados em R0.4/spec §1, fora do bloco do spec §2). Stubs extras: `atividade.Atividade(caminho)` com `evento`/`parado_s`, `registro.gravar(d, disparo, agora, caminho)`, `catalogo.DEFS`/`ATIVAS`; R0.2/R1.4 podem ajustar.
- R0.2: `escolher` guarda o histórico num `governador.Estado` em `ctx["estado"]` (o chamador reusa o mesmo `ctx` entre ticks); demais chaves de `ctx` na docstring do módulo (`defs` aceita `chave` ou `(chave, variante)`, `hora`, `humor`, `jogo`, `claude`, `musica_nota`, `ado`, `desligadas`, `parada`). O disparo aprovado fica em `Estado.ultimo` para `registro.gravar`. Janelas de 1/h e 1/dia são móveis (3600 s / 86400 s); "I16 ≤ 1/noite" sai do 1/dia. Prioridade: classe de maior posto na Def (VOLTA/VITORIA/ZOEIRA etc. não têm posto próprio — use junto com PEDRO/SISTEMA no catálogo).
- R0.3: extras de corpo leem `extra/<ID>.png` no quadro das partes (`extra/E2.png` com recaída para `extra/fone.png`, `extra/E3.png`, `extra/P9.png`…); `condessa_build.py` ainda não gera E2/E3/P9–P13 (R3). `Reaction.efeitos` aceita nome ou ID D* (mapeado por `contratos.EFEITO`). `iris:<olhar>` só vale com a íris solta (O1). Na GPU (`renderer = "gl"`) os extras entram como camadas comuns, sem teste na GPU real.
- R0.4: `DEFS` usa a chave `chave` (sem variante) ou `(chave, variante)`, como o `_achar` do governador; `ATIVAS` guarda essas mesmas chaves; `TODAS` tem as 110 em ordem. Escolhas que ficam para revisão: 64 é o `led` base com a escalada inteira em 4 passos (as variantes `cutucada2`/`cutucada3` do spec §1 não viraram `Def` própria para manter as 110; o detector da R1.x pode recortar); a variante de pico do 26 (sinal D), a "árvore limpa" do 75 e a `happy` do 28 com Ado também não têm `Def` própria. I12 = `("musica_triste", "chopin")`. Classe do detector: entrada/conversa/claude → PEDRO, `posando_print` → PEDRO, 17–19/I16/I17 → PASSIVA+TEMPO; VOLTA (20, 57, 62) vem com PEDRO, VITORIA com SISTEMA/PEDRO. Passivas com `cooldown_s` 120 s (raras 1 h, diárias 1 dia, I17 2 h); só o 18 tem mood (`sleepy`). H3/H4 (franja, presilha) viraram nada/`sparkle`; F7 junto de B6/B7 ficou só F7. O1 = `iris:F1` (desvia) / `iris:B1` (volta).
- R0.5: **`ctx` dos detectores** (`(anterior, snap, ctx) -> list[Disparo]`; o mesmo `dict` (`Reactor.ctx`) reusado entre ticks, atualizado 1×/tick antes dos detectores; não guarde nada seu nele fora de chaves próprias): `defs` (dict `chave`/`(chave, variante)` → `Def`, só `ATIVAS`), `estado` (`governador.Estado`), `agora` (float, **`time.monotonic()`** do HUD — não é hora de parede), `relogio` (float, `clock()` de parede, epoch), `hora` (int 0–23), `madrugada` (bool, `[contexto] madrugada` do gosto), `humor` (int, **fixo 3** — falta o sinal do humor do Pedro; R1.1 decide de onde vem), `jogo` (bool), `claude` (bool, `snap.claude.running`), `musica_nota` (int −2..2; 0 sem faixa), `ado` (bool, artista reconhecido == "ado"), `faixa` (`(title, artist)` ou None), `faixa_desde` (float monotônico), `veredito` (`reactions.Verdict` ou None), `magui` (str, `snap.magui_state`), `parada` (bool: `magui == "sleeping"` e nenhuma reação no rosto; falso → governador só enche a fila), `atividade` (`atividade.Atividade`), `taste` (`reactions.Taste`; falas/gosto), `desligadas` (frozenset do `[reacoes] desligadas`). `passivas.sortear(ctx, agora, rng)` roda a cada 10 s (`PASSIVA_A_CADA`); `rng` = `Reactor.rng`. Detector que lança exceção é ignorado no tick. Injeção para testes: `Reactor(detectores=, sortear=, defs=, registro_file=, atividade=)`; `Reactor.tocar(d, disparo, now, passos)` toca uma sequência direto.
- R0.5: as 19 antigas seguem pelo `fire` (cooldown/prio/legenda próprios, CA-01); `_music`/`_decide` emitem `Disparo` em `Reactor._musica` e o `observe` os toca pelo `fire` no mesmo tick — **não** passam pelo governador (o cooldown de 600 s do catálogo para `music_love` etc. quebraria CA-01). As reações novas só começam com o rosto livre; uma antiga de `prio` ≥ a da sequência a substitui. `registro.gravar` recebe o relógio de parede. ~~**Pendente fora do meu *Escreve*:** `tests/hud/conftest.py` não isola `registro.REGISTRO_FILE` nem `atividade.ESTADO_FILE` (lidos na hora, dá para `monkeypatch`); quando os detectores R1.x dispararem nos testes antigos, o log iria para o `~` real.~~ (resolvido pelo orquestrador no `conftest.py`) `integration._react` não precisou mudar. CA-08: ~0,09 ms/tick com os stubs (teste trava em 2 ms).
- (orquestrador, pós-R0.5) `ctx["humor"]` agora vem de `snap.mood` (0..4 do núcleo; sem dado = 3). `conftest.py` isola `registro.REGISTRO_FILE` e `atividade.ESTADO_FILE`; `Atividade(caminho=None)` lê o `ESTADO_FILE` na hora.
- (orquestrador) As 19 reações antigas ainda tocam por `fire` direto, fora do governador: não contam no teto de 8/h. Revisar na validação (R3.2).
- R1.1: ~~fatores sem fonte no `ctx` ficam como chaves opcionais que o `Reactor` pode preencher (fora do meu *Escreve*): `pc_problema` (bool, PC com problema), `favorita_dia` (chave do artista; hoje só existe `Reactor.favorite_of_day()`), `fps_estavel` (bool, padrão verdadeiro: "desempenho em jogo" = jogo aberto ≥ 5 min).~~ (resolvido: o `Reactor._contexto` já preenche os três) Vitória recente vem de `Estado.ultimo` (com variante) e de `Estado.toques` só para `rede_voltou`/`ideia`/`cleanup` (os toques são por chave, sem variante); 35/37/53 que tocam pelo `fire` antigo não entram. Sessão longa = `atividade.parado_s(relogio)` < 30 min sem pausa por 3 h; Manhã = 1 h após toque do `bom_dia`. Sessão longa não favorece nenhuma passiva minha (sono 22h–05h é do det_tempo, 82/90 do det_claude): `humor.fatores` está pronto para eles. As passivas não saem no primeiro minuto do HUD (`AQUECIMENTO_S`, chave `_passivas_inicio` no `ctx`) — sem isso testes antigos de `test_wired_reactions` quebravam com uma passiva no t=0. Chance de passiva por sorteio de 10 s: 0,35 (metade em jogo); quem escolhe a favorecida de cada fator da tabela fui eu (acordo §4 só nomeia algumas). Vi uma vez `test_wired_portrait.py::test_partes_ouvindo_acorda_e_fica_atenta` falhar e não repetir (instável, fora do meu pacote).
- R1.2: os cliques do HUD (`on_click`: next/prev/playpause) e a contagem de plays/pulos do `Reactor` não estão no `ctx`; o `det_musica` infere tudo do `snap.track` e guarda o próprio estado em chaves `_musica_*` (lista na docstring). Pulo = troca de faixa com posição < duração − 3 s (sem posição: < 30 s de faixa); "botão" do 85 = play/pause alternado 3× em 10 s; 89 = direção da troca (voltou à faixa anterior da fila vista = prev). ~~Plays do dia (28) e artistas já ouvidos (33) são da sessão do HUD (o `Reactor._plays`/`_seen` persistido daria o certo — pôr `plays`/`artista_novo` no `ctx`).~~ (resolvido em R1.6) Pendentes de catálogo: 29 tem D7 em toda hora (acordo: lágrima só 22h–04h e 1×/dia) — falta uma `Def` sem D7 ou variante; 28 com Ado (variante `happy`) não tem `Def`, então 28 não dispara para a Ado. Filtro "Ado nunca blush/love" no próprio detector (corta `music_love`, `surpresa_boa` e qualquer `Def` com D1 ou fundo `love` quando `ctx["ado"]`). I13 exige gênero `trilha` + `jogo` + `fps_estavel` contínuo por 2 min na mesma faixa. I12 = Chopin/Marika Takeuchi 0h–4h (substitui o 29 nesse caso).
- R1.3: 34/36/42/44/45 continuam só no `fire` antigo; o `det_sistema` espelha `hot` (85/78 °C) e `fps_drop` (< 60% da média, 2 leituras) com os limiares de `reactions.py` (copiados, não importados) para as variantes 35, 37, I4, 84 e I6 — se o `Reactor` expuser no `ctx` os toques antigos (`hot_em`, `fps_quedas`), o espelho some. Escolhas sem número no acordo: 35 só depois de ≥ 60 s quente (pico curto não vira alívio; também mantém `test_hud_quente_noticia_e_faxina` verde); 37 = FPS ≥ 90% da média por 2 leituras após uma queda; 41 = `disk_pct` ≥ 90% (sai < 85%); 80 com histerese de saída < 80%; I5 1× por episódio (sai com RAM < 85% e swap parado); 38 só depois de ter visto `net_ip` nesta execução; 84 = esquentou de novo ou `fps_drop` ≤ 10 min após o 34, 1× por 34. 48 não sai com jogo aberto no 1º snapshot (o palco é do `game_on`; sem isso 2 testes antigos quebravam). I4 (`vergonha`) passa pelo governador enquanto o `fps_drop` antigo toca no mesmo tick pelo `fire`: com prio do antigo ≥ a da sequência, a vergonha pode ser engolida — revisar em R3.2 (talvez o `Reactor` pular o `fire` antigo quando houver a variante).
- R1.4: ~~o `Reactor` não chama `atividade.evento`; o `det_tempo` deduz os eventos reais do `snap` (faixa nova ou música voltando a tocar, Claude passou a rodar, Magui `listening`, jogo abriu) e registra com `ctx["relogio"]`. **Falta o clique no HUD** (`on_click`) como evento real — chamar `ctx["atividade"].evento(relogio, "clique")` no `Reactor`.~~ (resolvido em R1.6: o clique registra e o `det_tempo` decide a volta pelo `ctx["volta_clique"]`) `Atividade.evento` agora devolve `bool` (primeiro do dia ≥ 05h); `dia` no arquivo = data do último bom-dia. Escolhas sem número no acordo: "quieto" = Magui `sleeping` + Claude parado + sem música + sem jogo; sessão = ativo (evento < 30 min, Claude, música, jogo ou Magui fora de parada) sem buraco ≥ 30 min; 19 = sessão ≥ 2 h às 0h–4h; 58 = 12h–13h59; 60 = 3h–4h59 ativo; 61 só sem jogo (com jogo segue o `long_session` antigo do `fire`), 1×/sessão; I1 ignora buracos < 10 min do Claude; I2 = música parou há ≤ 30 min; I17 também não sai com jogo; só um retorno por evento (57 > 62 > 20). ~~I19: `det_tempo.GIT` roda `git log` do repositório real **uma vez por processo** quando o detector roda pelo `Reactor` nos testes antigos — o `conftest.py` (fora do meu *Escreve*) deveria fazer `monkeypatch.setattr(det_tempo, "GIT", lambda: None)`; nos meus testes vai `ctx["git"]` falso.~~ (resolvido no `conftest.py`)
- R1.5: `GitStatus.head` (hash curto) é **atributo**, fora do dict do `poll` (os testes de `test_wired_data.py` comparam o dict inteiro). ~~**Falta fora do meu *Escreve*:** `Snapshot.git_head` (`main_screen.py`) e quem monta o snapshot (`integration`) passar `GitStatus.head`; o `det_claude` lê `snap.git_head` ou `ctx["git_head"]` — sem isso o 75 não sai ao vivo. **Cliques:** o `Reactor.on_click` deve acrescentar `(now, alvo)` em `ctx["cliques"]` (podar > 10 s); sem a chave 64/66 não saem.~~ (resolvido em R1.6) 52 (`claude` base), o 1º clique do 64 (`led`) e a `news` seguem no `fire` antigo (não duplicados). 64 = 3º+ clique no LED em 5 s (escalada inteira); 66 = clique 1º/2º com música tocando (`track.playing`). 5 = faixa nova/manchete nova/FPS aparecendo (`fmt["card"]`); com jogo só o FPS (senão quebrava `test_favorita_do_pedro_e_jogando`). 90 = 15 min + CPU ≥ 70% por ≥ 30 s (no lugar do 56; se a CPU sobe depois, sai o 90 após o 56); 82 = transição para Claude+música, 1×/rodada. Notícias: ruim > absurda > boa, prefixo de palavra sem acento; palavra de `noticia_ruim` ou `det_conversa.GRAVES` (morte, desastre, tragédia, acidente…) força 72. 79 = humor ≥ 2 → ≤ 1 (o 1º valor só registra). I18 = `speaking` → nem `listening` nem `thinking`. Variante "árvore limpa" do 75 sem `Def` (não sai).
- R1.6: `Snapshot.git_head` (do `GitStatus.head`, só `str`), `ctx["cliques"]` (`(monotônico, alvo)` dos últimos 30 s, `CLIQUES_S`), `ctx["plays"]` (plays do dia da faixa atual) e `ctx["artista_novo"]` (fora do `_seen`, medido antes do `_remember`) ligados; `det_musica` usa os dois quando `ctx["faixa"]` é a faixa nova (conta local = recaída). Clique = evento real: `Reactor.on_click` chama `atividade.evento` e deixa `ctx["volta_clique"] = (primeiro_do_dia, parado_antes)`, que o `det_tempo` consome (senão o clique "roubaria" o 57/62). **Abertas:** 85/89 do `det_musica` ainda inferem o botão do player (os cliques `next`/`prev`/`playpause` já estão em `ctx["cliques"]`); espelho do R1.3 (`hot_em`, `fps_quedas`) não exposto; `test_wired_portrait.py::test_partes_ouvindo_acorda_e_fica_atenta` instável (falhou 1 em ~5 rodadas, fora do pacote).
- R2.A: D1 = (a). **Teste antigo fora do meu *Escreve* fica vermelho:** `test_reacoes_catalogo.py::test_87_ativas_e_ca05` trava `len(ATIVAS) == 87`; com 15/65/67/69/70/77 ativas são 93 (o orquestrador decide a nova conta — cada R2 a muda). Gestos no `gamerhud` (só no tema wired, fora da view learning e do Konsole expandido): o 2º clique que chega com o PTT ainda em espera (250 ms, `face_ptt_timer`) = duplo (sem conferir os 300 ms do spec: a espera é o limite); longo/arrasto decididos no `mouseRelease`/`mouseMove`; arrasto medido em px da base 1920 a partir de um press na metade de cima do `MASCOT_RECT` (o mesmo do `hit`, não o rect do `mascot_tick`, que vem None sem redesenho). `Reactor.on_hover` só grava `ctx["gestos"]`/`ctx["rosto_parado"]`; hover e gestos **não** chamam `atividade.evento` (só o PTT, via `on_click("face")`). 64 no retrato = cliques simples no rosto (cada um já um PTT) somam na rajada com o LED. O tema eva segue com PTT imediato.
- R2.B: tag só local (`magi/memory/turn_tag.py`, regras do `mood.py` + `_PRAISE` para elogio direto; "boa noite/tarde" não é elogio). Ordem correção > elogio > zoeira; `correcao` inclui o `_STOP_TEASE` ("para de zoar"). `MoodTracker.observe` manda `TurnTagMsg` (`{"t":"turn_tag","v":...}`) logo após o `MoodMsg`, só em turno com tag. **Fora do meu *Escreve*:** `magi/common/events.py` ganhou o decodificador `turn_tag` (sem ele `decode_hud` recusava e `tests/core/test_assemble.py::test_nao_eu_falei_refaz_o_turno` quebrava); `TurnTagMsg` entrou no `HudMessage`. **Falta ao vivo (fora do pacote):** `hud/hud_bridge.py` (`_MIN_DECODERS`/`_dispatch`/sinal `turnTag`) e o `gamerhud.py` ligar o sinal a `WiredUI.set_turn_tag(tag)` — hoje a linha chega e é ignorada, então 74/76/86/87 só saem em teste. Mapa: correcao → 86, zoeira → 76, elogio → 74, 2º elogio em ≤ 5 min → 87. `Snapshot.turn_tag = (tag, time.monotonic())`; cada tag reage 1× (consumo por hora de chegada) e > 10 s é ignorada.
- (orquestrador, pós-R2.B) Ponte ligada: `hud_bridge` decodifica `turn_tag` (sinal `turnTag`) e o `gamerhud.on_bridge_turn_tag` chama `wired.set_turn_tag`. 74/76/86/87 saem com o HUD rodando.
- R2.C: D2 respeitada (nada em `~/.claude/`); trecho do `settings.json` em `docs/design/CONDESSA-REACOES.md` — **falta o Pedro colar** para 54/55 saírem ao vivo. `ClaudeView.last_event = (epoch, ev, proj)`; `ClaudeStats.events()` roda no começo de cada `refresh` (a cada 15 s, então a reação chega com até ~15 s de atraso; o `det_claude` aceita evento com ≤ 120 s pelo `ctx["relogio"]`, 1× por evento). A 1ª leitura só marca o fim do arquivo (o passado não reage); se o `summary()` do uso falhar, o `last_event` ainda entra na `view`. `fail` via `PostToolUse` só grava quando a resposta indica erro (`is_error`, `error`, `exit_code` ≠ 0, `interrupted`, texto "Error…") — heurística; `PostToolUseFailure` (se existir na versão) grava sempre. `stop` é gravado mas não reage (53 continua pela transição). Os testes antigos com `ClaudeStats` real leem o `~/.cache/magi/claude-events.jsonl` só para marcar o fim (não reagem).
- R2.D: `data.Volume(run=, intervalo=1.0)` (thread daemon, `start`/`stop`, `parse` estático) → `WiredUI.volume` (kwarg novo `volume=`) → `Snapshot.volume = (pct 0–150, mudo)` ou None. 31 = subida ≥ 20 pp em ≤ 2 s sem mudo (desmutar não conta; 1 disparo por salto). **Variante de pico do 26 de fora:** `wpctl` não dá nível de sinal (RMS); precisaria de `pw-record`/monitor da saída — fica para depois. **Pendências fora do meu *Escreve*:** o `gamerhud.closeEvent` não chama `wired.volume.stop()` (a thread é daemon, morre com o processo); `tests/hud/conftest.py` ganhou `MAGI_NO_VOLUME=1`, mas `tests/learning/*` e `tests/core/test_hud_actions.py`/`test_assemble.py` só põem `MAGI_NO_CLAUDE_STATS` — se criarem `WiredUI` sem `volume=`, a thread roda o `wpctl` real (inofensivo, só leitura); o orquestrador pode pôr `os.environ.setdefault("MAGI_NO_VOLUME", "1")` neles.
- R2.E: `data.Notificacoes(spawn=, clock=)` (thread daemon, `start`/`stop`, `ler(linhas)`, `linha(l)`) → `WiredUI.notif` (kwarg novo `notif=`; `MAGI_NO_NOTIF=1` desliga) → `Snapshot.notif = (contador, urgência 0–2, monotônico)` ou None; `ultima` guarda app/título (não vai ao `Snapshot`). Uma notificação fecha no `int32` do `expire_timeout` (não espera a próxima mensagem). 46 = contador novo, ≤ 1/10 min no detector (além do cooldown do catálogo); 47 = urgência 2, sem esse limite; notificação com > 10 s de idade só é marcada. Morte do processo: `stop` (no `atexit`), `PR_SET_PDEATHSIG` (`preexec_fn`, criado na própria thread leitora) e SIGPIPE. **Fora do meu *Escreve*:** o `gamerhud.closeEvent` não chama `wired.notif.stop()` (o `atexit` cobre a saída normal). O teste de `grep` varre todo `hud/**/*.py`. O próprio Notify do HUD (se ele emitir notificações) também conta como 46.
- R2.F: o `ToneMetadata` tem nível (`energy_db`, RMS médio com voz em dBFS): `sussurro` = `energy_db < SUSSURRO_DB` (−42 dBFS, abaixo do `FLAT_DB` −35 do `mood.py`, sem exigir fala lenta) e `duration_ms > 0`. Limiar escolhido por mim, sem medida real do satélite — calibrar em R3.2. Ordem: correção > elogio > zoeira > sussurro (a palavra decide antes do tom). O núcleo já passava `ctx.tone` ao `classify` (nada mudou em `mood.py`/`turn.py`). 88 entrou em `ATIVAS` (só `sinal=` da linha). **Fora do meu *Escreve*:** `tests/hud/test_reacoes_tag.py` tinha duas asserções-marcador da R2.B ("sussurro → []  # 88 é da R2.F" e `"sussurro" not in ATIVAS`) que contradizem o *Pronto*; viraram `["sussurro"]` e `in ATIVAS`.
- R2.G: `data.Ventoinha(raiz=, intervalo=5, clock=)` (maior `fan*_input`; `atual = (rpm, média 5 min)`), `data.Reinicio(run=, intervalo=6 h)` (`dnf needs-restarting -r`, timeout 120 s; rc 1 → True, 0 → False, erro/outro → None) e `data.Capturas(pasta=, intervalo=2)` (maior mtime dos arquivos; pasta padrão via `xdg-user-dir PICTURES` resolvida na thread) — todos threads daemon com `start`/`stop`, kwargs novos `ventoinha=`/`reinicio=`/`capturas=` do `WiredUI`, desligados por `MAGI_NO_EXTRAS=1` → `Snapshot.fan`/`reinicio`/`captura`. 43 = rpm ≥ média × 1,3 e ≥ 300 rpm, 1×/episódio (rearma < média × 1,15); 50 = subida para True; 51 = mtime novo com ≤ 120 s de idade (1ª leitura só marca); 63 = `MM-DD` do `ctx["relogio"]` em `[datas]`, 1×/dia (a "data do 1º commit" é o I19 do `det_tempo`). Limiares escolhidos por mim — calibrar em R3.2. Ativas: 107. **Fora do meu *Escreve*:** no Nobara o `dnf` é o dnf5; se `needs-restarting -r` não existir lá, rc ≠ 0/1 vira None e o 50 nunca sai (conferir ao vivo). `gamerhud.closeEvent` não chama `stop` (threads daemon). I20 continua esperando P13 (R3.1).
- R3.1 (código; arte pendente do Pedro): `condessa_build.build_extras` gera `extra/<ID>.png` para D1–D9, E3 e P9–P13 (recorte pelo verde, ou só a diferença da A1 se a imagem for o busto inteiro — > 60% do busto); B16/B17 viram `eyes/B16.png`/`B17.png`; ID ausente avisa "falta X (opcional)" e apaga o PNG antigo. E2 continua só em `extra/fone.png`. `PartsPortrait._reaction_effect` desenha `extra/D*.png` (quadro de 1024, com o esmaecer) no lugar do desenho em código; os efeitos animados (notas, zz, lágrima) ficam estáticos quando há PNG. I20: `catalogo.ARTE = {"P13": "extra/P13.png"}` + `catalogo.ativas(tem=)`; `ATIVAS` checa a pasta do retrato (mesma regra do `portrait_dir`, replicada para não importar Qt) **uma vez na importação** — reabrir o HUD depois do build. Lista do que gerar em `docs/design/CONDESSA-RETRATO.md` ("Arte nova das reações"). Posições/escala dos D* e P* conferir com a arte real (R3.2).

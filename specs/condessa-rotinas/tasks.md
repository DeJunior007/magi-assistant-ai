# Tarefas — Rotinas da Condessa

> **Status (2026-12-02): aprovado** ([APROVACAO-2026-12-02.md](APROVACAO-2026-12-02.md),
> [requirements.md](requirements.md), [design.md](design.md)). A onda 2 espera a D10, a D11 e a D12.

Cada tarefa é de **um agente, até 128k tokens**, salvo as **F** (Pedro) e as folhas das **A** (AI Studio, com o
orquestrador; um agente de Chrome por vez). Cada tarefa:

- segue `.git/regras-rodada.txt` (commit com `-- <caminhos>`, sem `uv sync`, sem mexer em serviço);
- grava prévia em `scratch/condessa-rotinas/<tarefa>/` e **olha a imagem** antes de dizer que terminou;
- tem testes em `tests/hud/test_rotinas_*.py`, com relógio, hora e rng injetados;
- deixa a tela `"pixel"` e a rotina do PC de hoje funcionando enquanto a folha nova não entra (R14, R15).

**Portão:** nenhuma arte final antes do F0 e da folha aprovada. O código M* pode começar com desenho sintético.

`V/` = `~/Documentos/condessa-pet/pixel-art/aprovacao/vida/` · `P/` = `~/Documentos/condessa-pet/pixel-art/`

## Ondas

| onda | o que o Pedro vê | arte nova |
|---|---|---|
| **0** | ritmo de 1–3 min, a noite com jogo e, após a prévia, as quatro rotinas paradas | nenhuma |
| **1** | PC sentada, na cadeira de gato e nos assentos de jogo, com todas as ações | 3 folhas (12 poses), **já aprovadas** + assentos |
| **2a** | ler, desenhar, portátil | G1, G2 (8 poses) |
| **2b** | varrer, regar, lanternas | G3, G4 (8 poses) |
| **2c** | carinho na gata e bolinha do Pikachu | G5 (4 poses) |

As poses em pé (a) e de perfil (c) foram **canceladas** pelo Pedro, com as tarefas A1a, I1a, F1a, A1b, I1b e F1b. Os
nomes A1c, I1c e F1c ficam, para não trocar de número. A onda 2 só começa com a onda 1 aprovada no monitor.

```
F0 ─┬─ M1 ritmo e catálogo ─┬─ M4 visita ao PC ───────────┐
    ├─ M2 ponto e licença ──┘                             ├─ I1c ─ F1c ─ Z1
    ├─ M3 ferramentas ──── A1c limpeza e montagem ────────┤
    ├─ B1 assento (código) ── B2 arte do assento ─────────┘
    └─ X1 o x dela no PC (Pedro) ── A1c, I1c
A1c ── L2 tela (só depois da resposta da I4, com o GIF)
F1c ── M5 pontos da onda 2 ── A2a/I2a ── A2b/I2b ── A2c/I2c ── F2
```

M1, M2, M3, L2 e B1 mexem em módulos diferentes. A M1 e a M4 tocam o `diretor.py`, e as I* tocam o
`condessa_ator.py`: uma de cada vez.

## Aprovação

- [x] **F0 — Ideias e D* (Pedro).** *Feito (2026-12-02):* `APROVACAO-2026-12-02.md`. Sobram D10–D12 e a I4.
- [x] **F0b — Folhas do PC (Pedro).** *Feito (2026-12-02):* só a sentada (`V/16` a `V/18`).
- [ ] **X1 — O x dela no PC (Pedro).** Opções da pose sentada no santuário; ele escolhe. Depois, o ponto `teclado`, as
  vagas do design §2.3 e a largura acompanham (um agente).

## Onda 0 — motor, sem arte

- [x] **M1 — Ritmo, catálogo e noite com jogo (R1–R3, R7).**
  - *Feita (2026-12-02).* O Pedro viu `V/04` a `V/07` e ligou as quatro rotinas, só no santuário
    (`condessa_ator.rotinas_disponiveis`). A animação de comer vai ser refeita. Uma fala no meio do chá espera até
    ≈ 11 s e no do onigiri ≈ 7 s: a arte nova deve usar `Regra.corre` (design §3.4).
  - **Lê:** `hud/wired/diretor.py`, `condessa_estado.py`, `placa_momento.py`; design §1, §3.2.
  - **Escreve:** `hud/wired/rotinas_vida.py`, `hud/wired/diretor.py`, `condessa_estado.py` e
    `integration.py` (o sinal de jogo e a placa), `tests/hud/test_rotinas_ritmo.py`.
  - **O que faz:** `Acao` e o sorteio sem Qt; `ROTINA_S` (60, 180) contado do começo; sem repetir; fim no repouso
    com cochilo ou noite; a vigília da noite com jogo (design §3.8). **Não liga** as quatro rotinas (D6).
  - **Depende:** F0 (D5, D6, D7).
  - **Pronto:** 8 h simuladas passam na R1–R3; uma noite simulada com jogo passa na R3; um GIF por rotina
    desligada no santuário em `V/04`–`V/07`, para o Pedro ver o dissolve **antes** do commit que as liga.
- [ ] **M2 — Ponto `teclado` e "dar licença" (R12, D8).**
  - **Lê:** `geometria.py`, `santuario_pontos.py`, `condessa_pontos.py` (`Gata`), `pikachu.py`,
    `pets_witcher.py`, `specs/santuario/VAGAS.md`; design §2.
  - **Escreve:** os cinco módulos, `hud/tools/santuario_condessa_check.py`, `tests/hud/test_rotinas_vagas.py`,
    `test_geometria.py` e `test_santuario_vagas.py` (o ponto novo), uma linha no `VAGAS.md`.
  - **O que faz:** `teclado` (1596, **provisório** até a X1) com as vagas do §2.3 e larguras provisórias (80, 70); a licença; a gata que
    fica em 1791; o Pikachu que não segue ação curta. `terminal` continua existindo.
  - **Depende:** F0 (D8).
  - **Pronto:** `validar() == []`; em 2 h simuladas nenhum pet parado dentro da faixa dela; GIF da gata saindo.
- [ ] **M3 — Ferramentas prontas para folha nova (R10, D9).**
  - **Lê:** `condessa_ancora.py`, `condessa_frente.py`, `condessa_temas.py`, `acessorio_camada.py`,
    `acessorios_check.py`; design §3.7.
  - **Escreve:** esses cinco, `hud/tools/rotinas_check.py`, `tests/hud/test_rotinas_folhas.py`.
  - **O que faz:** vista `costas34` com reserva `costas`; peça sem vista some com pontilhado de 160 ms; importador
    de temas `pc*` que recusa cor fora da paleta; a prévia que toca qualquer ação no quarto, em 3×, com cada visual.
  - **Depende:** o agente que está em `condessa_temas.py` e nas folhas terminar e comitar.
  - **Pronto:** folha sintética atravessa as três ferramentas; as folhas e as âncoras de hoje saem idênticas.

## Onda 1 — PC

- [x] **M4 — Visita ao PC (I2, I3, R4–R6, R11).**
  - *Feita (2026-12-02), com folha e assento sintéticos.* Sem a `pcsentada` no repo, vale a digitação no `terminal`. O
    contrato das tags da folha está em `rotinas_vida.py` (design §3.4); a I1c só põe os arquivos e mede.
  - **Lê:** design §3.2–3.4, `condessa_ator.py` (`_regras_temas`, `_loop`), `sprites.py`.
  - **Escreve:** `rotinas_vida.py`, `diretor.py`, `condessa_ator.py` (regras do tema `pcsentada`,
    entrada espelhada, `atividade_pc`), `tests/hud/test_rotinas_pc.py`.
  - **O que faz:** chegar, a cadeira surge, sentar, 2–4 ações sem repetir, levantar, a cadeira some; a digitação em
    rajadas, a saída rápida e o passo `("licenca", ponto)`; tudo condicionado às folhas presentes.
  - **Depende:** M1, M2, B1 (o assento).
  - **Pronto:** com folhas sintéticas, fala pedida em cada quadro de cada ação → idle em ≤ 3,0 s; sem folhas, a
    rotina de hoje no `terminal`.
- [ ] **L2 — Tela do quiosque.** É a L2 do `specs/santuario-vivo/tasks.md`: gato piscando, scanline, "digitando" e
  brilho, agora lendo `ator.atividade_pc` (design §3.6), com as reações da I4.
  - **Lê:** `specs/santuario-vivo/design.md` §5, `santuario_pontos.QUIOSQUE_TELA`, `cenario_luzes.py`.
  - **Escreve:** `hud/wired/santuario_luzes.py` (só o quiosque), a linha dela no `condessa_pontos.criar` ou na
    `TelaSantuario`, `tests/hud/test_rotinas_tela.py`; marca a L2 nos dois `tasks.md`.
  - **Depende:** a resposta da I4, perguntada com o GIF dela no PC (A1c). **Não fazer antes.**
  - **Pronto:** GIF com rajada, Enter, comemorar e bufar; parada, ≤ 2 repinturas/s.
- [ ] **B1 — Assento, código (R8, R9, D2).**
  - **Lê:** `acessorio_magia.py`, `acessorio_hud.py`, `condessa_pontos.criar`; design §3.5.
  - **Escreve:** `hud/wired/assento.py`, o passo `("assento", bool)` no `diretor.py` e no ator,
    `tests/hud/test_rotinas_assento.py`.
  - **Depende:** F0 (D2). A ligação no diretor e no ator é da M4.
  - **Pronto:** assento sintético, com encosto na camada `frente`, surge em 2–3 s e some com "tcham"; troca de jogo com ela sentada é embaixo dela (R9, 2026-12-03); sem arte, a visita
    sai do sorteio e vale o PC de hoje.
- [ ] **B2 — Arte dos assentos (D1).**
  - **Lê:** `V/02-assentos-dela.jpg`, `V/03-assentos-por-jogo.jpg`.
  - **Escreve:** `hud/images/condessa/assentos/padrao/` (original, no repo); os de jogo em
    `~/.local/share/magi/acessorios/<id>/assento/` (**nunca** no repo).
  - **O que faz:** a cadeira de gato separada em `atras` e `frente` (encosto), na altura do contrato (65 px); os seis de jogo refeitos **no ângulo do quarto** e na mesma
    altura, com aprovação de cada um.
  - **Depende:** F0 (D1). **Pronto:** contato de todos com ela sentada (sintética até a A1c), aprovado.
- [ ] **A1c — Limpeza e montagem da sentada (`V/16` a `V/18`).** Sem o banco no quadro; sobre o `tres_quartos()` e na
  paleta da oficial (design §4.1, §5). **Lê:** `P/costas2_desenho.py`, `P/BRIEF-ONDA2.md`.
  - **Escreve:** `P/pcsentada_*.py`, `P/clipes/pcsentada.py`, `P/aseprite/pcsentada/`. **Depende:** X1, B2 (a
    altura). **Pronto:** ≈ 196 quadros (≈ 108 distintos) aprovados em GIF com a cadeira de gato.
- [ ] **I1c — Ligar a pose sentada.** `hud/images/condessa/pcsentada/`, `condessa-ancora.json`, `condessa-frente.*`,
  README das folhas, `LARGURAS_SANTUARIO["ela"]["teclado"]` medida, `tests/hud/test_rotinas_pcsentada.py`. Retira o ponto `terminal` e passa a âncora "digitar"
  das peças para o `teclado`. **Depende:** A1c, B1, B2, M3, M4.
  - **Pronto:** contato com todos os visuais e acessórios instalados, sem mancha; custo medido contra o §4.3; 2 h
    simuladas de visitas; `test_santuario_pecas*` verdes.
- [ ] **F1c — Monitor (Pedro).** A onda 1 inteira. Decide se a onda 2 começa e em que ordem.

## Onda 2 — fora do PC

- [ ] **M5 — Pontos e pets da onda 2 (R12, R13).** `varrer`, `regar-baixo`, `regar-cima`, `lanterna-meio`,
  `lanterna-cima` e `carinho`, com as vagas do §2.3; exceção de par com pet no `validar()`; os dois de cima são
  medidos aqui; no máximo uma ação de cima a cada 10 min.
  - **Escreve:** `geometria.py`, `santuario_pontos.py`, `rotinas_vida.py`, `tests/hud/test_rotinas_vagas.py`.
  - **Depende:** F1c (D11, D12). **Pronto:** `validar() == []` e prévia das faixas de cada ponto.
- [ ] **A2a + I2a — Ler, desenhar, portátil (G1, G2, D10).** Sentada no `braseiro`, sobre a `fogueira:sentada`.
  Nunca duas seguidas entre si nem com o chá. **Escreve:** `P/lazer_*.py`, `hud/images/condessa/lazer/`,
  `rotinas_vida.py`. **Depende:** M5. **Pronto:** ≈ 124 quadros aprovados; a saída ≤ 3,0 s com o objeto na mão.
- [ ] **A2b + I2b — Varrer, regar, lanternas (G3, G4, D11).** A vassoura dissolve só as pétalas da faixa dela (gancho
  em `santuario_particulas`); a lanterna depende da **L1** do `santuario-vivo`.
  **Escreve:** `P/cuidar_*.py`, `hud/images/condessa/cuidar/`, `rotinas_vida.py`, o gancho.
  **Depende:** M5, L1 (só a lanterna). **Pronto:** ≈ 86 quadros aprovados; sem a L1, varrer e regar saem sozinhos.
- [ ] **A2c + I2c — Carinho e bolinha (G5, D12).** A gata fica onde está, acordada e sentada, e responde (olhos
  fechados, cauda); a bolinha tem trajetória por código e o Pikachu usa o `pulo`.
  **Escreve:** `P/pets_acao_*.py`, `hud/images/condessa/brincar/`, `rotinas_vida.py`, `condessa_pontos.py`,
  `pikachu.py`. **Depende:** M5. **Pronto:** ≈ 74 quadros aprovados; pet que sai no meio não deixa a mão no ar.
- [ ] **F2 — Monitor (Pedro).** Um dia com tudo ligado.

## Fechamento

- [ ] **Z1 — Custo e docs.** Memória, carga, repinturas/s e CPU parado contra o §4.3; README das folhas com origem e
  SHA-256; estado final neste arquivo. **Depende:** F1c (e de novo depois da F2).

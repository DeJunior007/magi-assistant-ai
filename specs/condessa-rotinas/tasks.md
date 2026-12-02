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
| **1a** | PC em pé 3/4 de costas, no lugar certo, com todas as ações | F1–F3 + 1 célula da F10 (13 poses) |
| **1b** | + perfil | F4–F6 + 1 célula da F10 (13 poses) |
| **1c** | + sentada, na cadeira de gato e nos assentos de jogo | F7–F9 + 2 células da F10 (14 poses) + assentos |
| **2a** | ler, desenhar, portátil | G1, G2 (8 poses) |
| **2b** | varrer, regar, lanternas | G3, G4 (8 poses) |
| **2c** | carinho na gata e bolinha do Pikachu | G5 (4 poses) |

A 1a entrega sozinha a queixa do Pedro. A F10 é gerada com a 1a, porque a célula dos ombros é dela. A onda 2 só começa com a
onda 1 aprovada no monitor.

```
F0 ─┬─ M1 ritmo e catálogo ─┬─ M4 visita ao PC ───────────┐
    ├─ M2 ponto e licença ──┘                             ├─ I1a ─ F1a ─ I1b ─ F1b ─ I1c ─ F1c ─ Z1
    ├─ M3 ferramentas ──── A1a ─ A1b ─ A1c ───────────────┤
    ├─ L2 tela (só depois da resposta da I4, com o GIF) ──┤
    └─ B1 assento (código) ── B2 arte do assento ─────────┘ (1c)
F1c ── M5 pontos da onda 2 ── A2a/I2a ── A2b/I2b ── A2c/I2c ── F2
```

M1, M2, M3, L2 e B1 mexem em módulos diferentes. A M1 e a M4 tocam o `diretor.py`, e as I* tocam o
`condessa_ator.py`: uma de cada vez.

## Aprovação

- [x] **F0 — Ideias e D* (Pedro).** *Feito (2026-12-02):* `APROVACAO-2026-12-02.md`. Sobram D10–D12 e a I4.

## Onda 0 — motor, sem arte

- [ ] **M1 — Ritmo, catálogo e noite com jogo (R1–R3, R7).**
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
  - **O que faz:** `teclado` (1596) com as vagas do §2.3 e larguras provisórias (80, 70); a licença; a gata que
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

- [ ] **M4 — Visita ao PC (I2, I3, R4–R6, R11).**
  - **Lê:** design §3.2–3.4, `condessa_ator.py` (`_regras_temas`, `_loop`), `sprites.py`.
  - **Escreve:** `rotinas_vida.py`, `diretor.py`, `condessa_ator.py` (regras dos temas `pc34`, `pcperfil`,
    `pcsentada`, entrada espelhada, `atividade_pc`), `tests/hud/test_rotinas_pc.py`.
  - **O que faz:** a visita com 2–4 ações e uma pose, a digitação em rajadas, a saída rápida; tudo condicionado às
    folhas presentes.
  - **Depende:** M1, M2.
  - **Pronto:** com folhas sintéticas, fala pedida em cada quadro de cada ação → idle em ≤ 3,0 s; sem folhas, a
    rotina de hoje no `terminal`.
- [ ] **A1a — Arte em pé 3/4 de costas (F1–F3 e F10).** *Folhas: orquestrador no Chrome. Limpeza e montagem: agente.*
  - **Lê:** `V/01-pc-poses.jpg` (quadrante 1), `P/costas2_desenho.py`, `P/BRIEF-ONDA2.md`; design §4.1, §5.
  - **Escreve:** `P/fonte/poses/`, `P/pc34_*.py`, `P/clipes/pc34.py`, `P/aseprite/pc34/` (fora do repo); prévias
    em `V/`.
  - **Depende:** F0 (D3, D4).
  - **Pronto:** folhas aprovadas; depois ≈ 192 quadros (≈ 110 distintos) sobre o corpo do `tres_quartos()`, na
    paleta da oficial; GIF no quarto aprovado, com a mão na tecla.
- [ ] **I1a — Ligar a pose (a).**
  - **Escreve:** `hud/images/condessa/pc34/`, `condessa-ancora.json`, `condessa-frente.*`, README das folhas,
    `LARGURAS_SANTUARIO["ela"]["teclado"]` medida, `tests/hud/test_rotinas_pc34.py`.
  - **Depende:** A1a, M3, M4.
  - **Pronto:** contato com todos os visuais e acessórios instalados, sem mancha; custo medido contra o §4.3.
- [ ] **L2 — Tela do quiosque.** É a L2 do `specs/santuario-vivo/tasks.md`: gato piscando, scanline, "digitando" e
  brilho, agora lendo `ator.atividade_pc` (design §3.6), com as reações da I4.
  - **Lê:** `specs/santuario-vivo/design.md` §5, `santuario_pontos.QUIOSQUE_TELA`, `cenario_luzes.py`.
  - **Escreve:** `hud/wired/santuario_luzes.py` (só o quiosque), a linha dela no `condessa_pontos.criar` ou na
    `TelaSantuario`, `tests/hud/test_rotinas_tela.py`; marca a L2 nos dois `tasks.md`.
  - **Depende:** a resposta da I4, perguntada com o GIF da pose (a) (A1a). **Não fazer antes.**
  - **Pronto:** GIF com rajada, Enter, comemorar e bufar; parada, ≤ 2 repinturas/s.
- [ ] **F1a — Monitor (Pedro).** Um dia jogando com a pose (a): posição, mão, ritmo, tela.
- [ ] **A1b — Arte de perfil (F4–F6 e F10).** Como a A1a, com o corpo do `perfil()`, o Pochita certo, a caneca com cor
  fora das famílias dela e o rosto redesenhado na resolução real.
  - **Lê:** `V/01-pc-poses.jpg` (quadrante 4), `P/comer_*.py` (a caneca do chá). **Escreve:** `P/pcperfil_*.py`,
    `P/clipes/pcperfil.py`, `P/aseprite/pcperfil/`. **Depende:** F1a.
  - **Pronto:** ≈ 194 quadros (≈ 108 distintos) aprovados em GIF no quarto.
- [ ] **I1b — Ligar a pose (c).** Como a I1a, com `pcperfil/`, as máscaras de braço novas (teclado, queixo,
  caneca, bufar) e o Pochita/Pokébola. **Depende:** A1b, I1a. **Pronto:** contato aprovado; *F1b:* Pedro vê.
- [ ] **B1 — Assento, código (R8, R9, D2).**
  - **Lê:** `acessorio_magia.py`, `acessorio_hud.py`, `condessa_pontos.criar`; design §3.5.
  - **Escreve:** `hud/wired/assento.py`, o passo `("assento", bool)` no `diretor.py` e no ator,
    `tests/hud/test_rotinas_assento.py`.
  - **Depende:** F0 (D2), M4.
  - **Pronto:** assento sintético, com encosto na camada `frente`, surge em 2–3 s e some com "tcham"; troca de jogo com ela sentada espera; sem arte, a pose
    sentada sai do sorteio.
- [ ] **B2 — Arte dos assentos (D1).**
  - **Lê:** `V/02-assentos-dela.jpg`, `V/03-assentos-por-jogo.jpg`.
  - **Escreve:** `hud/images/condessa/assentos/padrao/` (original, no repo); os de jogo em
    `~/.local/share/magi/acessorios/<id>/assento/` (**nunca** no repo).
  - **O que faz:** a cadeira de gato separada em `atras` e `frente` (encosto), na altura do contrato (65 px); os seis de jogo refeitos **no ângulo do quarto** e na mesma
    altura, com aprovação de cada um.
  - **Depende:** F0 (D1). **Pronto:** contato de todos com ela sentada (sintética até a A1c), aprovado.
- [ ] **A1c — Arte sentada (F7–F9 e F10).** Como a A1a, sem o banco no quadro.
  - **Escreve:** `P/pcsentada_*.py`, `P/clipes/pcsentada.py`, `P/aseprite/pcsentada/`. **Depende:** F1b, B2 (a
    altura). **Pronto:** ≈ 196 quadros (≈ 108 distintos) aprovados em GIF com a cadeira de gato.
- [ ] **I1c — Ligar a pose (b).** Como a I1a, com `pcsentada/`. Retira o ponto `terminal` e passa a âncora "digitar"
  das peças para o `teclado`. **Depende:** A1c, B1, B2, I1b.
  - **Pronto:** as três poses em rodízio numa simulação de 2 h; `test_santuario_pecas*` verdes.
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

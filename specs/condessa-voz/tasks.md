# Tarefas: a voz sintetizada da Condessa

> **PROPOSTA.** Nenhuma começa antes de a pergunta dela ser respondida em [DECISOES.md](DECISOES.md). A chave `[voz] modo` nasce em `"ia"`:
> até a T6, nada muda para o Pedro.

Cada tarefa é pequena e deixa tudo funcionando. Testes sem áudio real e `ruff`; commit com `-- <caminhos>`; nenhum reinício sem o Pedro de acordo.

Formato: **Depende** · **Escreve** · **Pronto**.

```
T0 ─ T1 lista comum ─ T2 sintetizador ─ T3 speaker ─┬─ T4 HUD ─ T6 ligar ─ T9 limpeza
                                                    └─ T5 aula e Kokoro ──┘      (T8 celular: adiada)
A1 regra dos bichos ─ A2 som e ações      P1 converter ─ P2 tocar
```

- [x] **T0 — Amostras e SDD.** Primeira rodada ouvida pelo Pedro (2026-12-03).
- [x] **T0b — Segunda rodada.** Ouvida: o `20` agradou; lobo e miados recusados; ritmo decidido.
- [ ] **T0c — Terceira rodada.** Timbres `30` a `34`, `40-lobo-jogo` e `41-gata-jogo`: gerados. **Falta o Pedro ouvir** (D1, D6c).

## Voz

- [ ] **T1 — Lista comum.** · Depende: a frente do balão instalada (D2 e E1 respondidas) · Escreve: `magi/common/fala_texto.py` e o import no HUD (a API, com `forte`, já está fechada)
  - **Pronto:** um arquivo só; o HUD abre com o Python do sistema; os testes do balão passam sem mudança de ritmo.
- [ ] **T2 — Sintetizador.** · Depende: D1, T1 · Escreve: `magi/core/sintese/{altura,timbres}.py`, `tests/core/test_sintese.py`
  - **Pronto:** R3, R4, R6 e R9 medidos; R7 e R16 em 24 kHz, com o timbre escolhido; um WAV novo ouvido pelo Pedro antes de seguir.
- [ ] **T3 — Speaker e chave.** · Depende: T2 · Escreve: `sintese/speaker.py`, `VozRoteada`, `assemble._wire_voice`, `[voz]` no config de exemplo,
  `SpeechMsg.ritmo`, `audio-start.duck`
  - **Pronto:** `"ia"` sai idêntico a hoje; `"sintetizador"` fala, interrompe e manda `playback-done` com o satélite falso; R8, R10 e R12.
- [ ] **T4 — HUD no pulso.** · Depende: T3 · Escreve: `hud_bridge`, `speech_caption`, balão e boca
  - **Pronto:** R3 e R27 com relógio falso; overlay e painel da tela também; GIF aprovado.
- [ ] **T5 — Aula, idioma e Kokoro fora da memória.** · Depende: T3 (D3 respondida) · Escreve: `i18n` por contexto, `registry.warm`, descarregar o modelo
  - **Pronto:** com `pt-br` + `listen = "auto"`, a aula continua em inglês, com as frases fixas dela também; fora da aula o Kokoro não carrega;
    memória do núcleo medida antes e depois.
- [x] **T6 — Ligar no PC.** (ligada em 2026-12-03, D9 e D10; falta o `celular = "off"` na nuvem e o dia de uso) · Depende: T4, T5 (D4b, D5 e D8 respondidas) · Escreve: o config do Pedro, **com ele**, e o
  `celular = "off"` no PC e na nuvem (R19b)
  - Backup do config, as três linhas, reinício combinado, "tcham". **Pronto:** um dia de uso; a volta ensaiada; um turno do celular termina em texto, sem travar.
- [ ] **T7 — Mudo, volume, noite e jogo.** · Depende: T3 · Escreve: bandeja, intenções "fica muda" e "pode falar", R11, R13 a R15.
- [ ] **T8 — Som no celular. ADIADA (D5: off).** Só volta se o Pedro voltar a usar o celular, com a pergunta de qual voz.
- [ ] **T9 — Limpeza.** · Depende: T6 aprovada (D4b respondida) · remove o que não é da aula: cache de frases, frases semanais da nuvem e o
  caminho de voz de IA fora da aula. **Não toca** no modelo do Kokoro nem na aula.
  - **Pronto:** lista do que sai mostrada ao Pedro antes; a aula testada depois.

## Animais

- [ ] **A1 — A regra.** · Depende: nada (D6 respondida) · Escreve: `hud/wired/sons_bichos.py` e teste · **Pronto:** R21 a R24 com relógio falso.
- [ ] **A2 — Som e ações.** · Depende: A1 e, para o lobo e o miado, D6c · Escreve: WAV próprios no repo (são síntese nossa; gravação real, só com a licença ao
  lado), ganchos nos pets. Ronronar, corvo e coruja podem ir na frente
  - Medir a memória e a CPU do `QSoundEffect` no HUD. **Pronto:** ≤ 15 MB, zero CPU parado, aprovado de ouvido.

## Pokémon

- [ ] **P1 — Converter.** · O conjunto já está baixado (D7) · converter tudo para WAV, sem ler o save, com o `legacy` de reserva
  - **Pronto:** R25 e R26 testados; nada no repo.
- [ ] **P2 — Tocar.** · Depende: A1, P1 · **Pronto:** R25; o log não diz qual tocou.

## Fim

- [ ] **F1 — Documentos.** `docs/GUIA.md`, `config.example.toml` e o topo de `core/tts.py`.

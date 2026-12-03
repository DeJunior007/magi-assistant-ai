# Design: a voz sintetizada da Condessa

> **PROPOSTA (2026-12-03).** Implementa [requirements.md](requirements.md). Protótipos em `VOZ/amostras/`: `gerar.py` (primeira rodada),
> `gerar2.py` (timbres femininos), `gerar3.py` (do `20` ao estilo vocaloid pop), `gerar_bichos2.py` e `gerar_bichos3.py` (som de jogo).

## 1. Como é hoje (lido no código)

```
agente / frase fixa / aviso ─ i18n.tr_result ─ PhraseSpeaker ─ GuardedTts (Kokoro) ─ PCM 24 kHz ─ link.play
   ├─ satélite do PC: toca, abaixa Spotify e jogo, manda a boca (RMS a cada 50 ms) e `playback-done`
   └─ celular: RemoteLink → elo → ogg/opus
HUD: `subtitle` (texto inteiro), `speech` (frase, duração, índice), `mouth`
```

Três fatos que mudam o plano:

1. **O texto pode chegar em inglês:** com `[speech] language` em outro idioma, o agente e as frases fixas saem nele, e a transcrição vira `auto`.
2. **No PC não há reserva automática da OpenAI.** O `gpt-4o-mini-tts` é só o que o `config.example.toml` traz. A reserva automática
   existe na nuvem, e ao contrário: OpenAI primeiro, Kokoro depois (`ayanami/voz_nuvem.py`).
3. **O Kokoro é carregado a cada ativação** (`Registry.warm`) e não sai mais da memória.

## 2. Todo lugar que usa voz, e o que acontece

| onde | hoje | com o sintetizador |
|---|---|---|
| **Conversa no PC** · `turn.py` `_deliver`, `_early_speech` | frase a frase, enquanto o agente gera | igual, com o som novo |
| **Espera viva** · `core/espera.yaml`, `EarlySpeech.say_wait` | frase curta falada | igual; volta a ser em português |
| **Avisos** · `proactive/sink.py` (alertas, bateria, disco, custo, faxina, autofix, música, notícia bomba, eventos da Ayanami) | voz, fora de call | exclamação e texto; com jogo em tela cheia **o conteúdo não chega pelo ouvido** (a D4 escolheu "nada" da voz antiga) |
| **Falas de jogo** · `games/iniciativa.py` | voz com pergunta e escuta curta | igual; a pergunta precisa ser lida |
| **Notícias / rádio** · `agent/tools/news.py`, `proactive/news.py` | ela lê; a Ayanami não tem voz própria | vira leitura no balão; som até R10 |
| **Reações do HUD** · `wired/reactions.py` | só texto, em inglês se `language` começa com `en` | texto em pt-BR; sem som por padrão (E5) |
| **Aula (Learning)** · `learning/wiring.py` `speak_via` | voz em inglês, opcional por `speak_replies` | **continua com a voz de IA (D3)** |
| **Celular, PC ligado** · `elo/remote.py` | áudio do PC, em ogg | **sem som (D5: off)**; só texto |
| **Celular, PC desligado** · `ayanami/turnos.py` `_falar_nuvem` | OpenAI `marin`; Kokoro de reserva | **sem som (D5: off)**; a chave precisa chegar à nuvem |
| **Cache de frases** · `core/tts.py` `PhraseCache` | PCM em disco, até 64 MB | sem uso fora da aula; sai na T9 (D4b) |
| **Frases da nuvem** · `ayanami/workers/voz.py` | Kokoro semanal em ogg | para de gerar (D5) e sai na T9 (D4b) |
| **Bom dia em áudio** · `ayanami/api/bom_dia.py` | só um stub (501) | decidir quando for feito |
| **Painel da tela, overlay** · `turn_phase.py`, `condessa_overlay.py` | boca pelo RMS | mesma mensagem; §5 |
| **Microfone** · `core/stt.py`, `satellite/` | `gpt-transcribe` | **não muda (D8)** |

## 3. Idioma do texto

Muda numa chave, com dois cuidados:

- `[speech] language = "pt-br"` (exige reiniciar o núcleo). Com isso `agent/prompt.py` deixa de somar `LANGUAGE_LINE`, `i18n.tr`
  devolve o texto original, `news.py` pede o resumo em português e `reactions.py` usa as falas em pt-BR.
- **Cuidado 1:** sem `listen`, o padrão da transcrição volta a ser `"pt"` e a aula em inglês quebra. Gravar `listen = "auto"` junto.
- **Cuidado 2:** a persona da aula já manda responder em en-GB (`learning/prompts/persona.md`), mas as frases fixas da aula
  passam por `tr_result` e sairiam em português. `i18n` ganha um idioma **por contexto** (`contextvars`): a sessão de aula usa
  `en-gb`, o resto usa o do config.
- `persona/`, `phrases.yaml` e `espera.yaml` já são em português. Nada a traduzir.

## 4. A lista de instantes (da frente do balão, sem duplicar)

`fala_texto.pulsos(texto)` devolve uma tupla de `Pulso(t, letra, silaba, tom, forte)`. **A API está fechada** pela frente do balão.

- `t`: segundos desde o começo do texto, já com as pausas; `letra`: índice no texto; `silaba`: `""` na pausa.
- `tom`: `normal`, `pergunta`, `exclamação` ou `pausa`; `forte`: é a sílaba tônica da palavra.
- É pura, determinística e só usa a biblioteca padrão. **Verificado:** os arquivos `20` a `26` e `30` a `34` saem direto dela, com o `forte` dela. Os
  `01` a `07` usam um rascunho próprio, que não vai para o código.
- **Um arquivo só para HUD e núcleo.** Ele nasce em `hud/fala_texto.py`. Proposta: movê-lo para `magi/common/fala_texto.py`, e o HUD o importa como
  já faz em `wired/data.py` `_make_reader`. A alternativa é o núcleo carregar o de `hud/` pelo caminho. Decidir na T1.
- **Quem faz o quê:** a lista dá quando, qual sílaba e se é forte. O sintetizador dá a altura: posição no trecho, `forte`, sinal do fim e
  emoção. Só ele conhece semitons.
- **Ritmo:** 0,11 s por sílaba (9,1 por segundo), decidido (E1). O fator `ritmo` vai na mensagem, para a tela multiplicar a mesma lista; o
  padrão é 1,0, e só a emoção (R5) o muda.

### O timbre feminino (`gerar2.py`)

Subir só a altura dá voz de homem fino. O que muda do C para os novos:

| | C | B (não escolhido) | 20 a 25 |
|---|---|---|---|
| trato (multiplica as formantes) | 0,93 | 1,08 | 1,15 a 1,22 |
| altura mediana | 167 Hz | 272 Hz | 243 a 294 Hz |
| energia abaixo de 200 Hz | 18% | 1% | 0 a 3% |
| fim da frase calma | 117 Hz | 193 Hz | 188 a 228 Hz |
| vibrato | o tempo todo | o tempo todo, leve | só no fim do trecho |

A ironia desce menos que na primeira rodada, porque descer muito era parte do que soava masculino.

### Do 20 ao estilo vocaloid pop (`gerar3.py`)

Dois conjuntos de parâmetros, `VELUDO` (perto do `20`) e `VOCAL` (100%), e `entre(q)` para os passos. **Só características:** nenhuma amostra,
voicebank ou gravação, e nenhuma melodia. A altura sai da pontuação e das sílabas e só depois é encaixada numa escala maior.

| | 20 | 30 | 31 | 32 | 33 | 34 |
|---|---|---|---|---|---|---|
| altura mediana (Hz) | 243 | 271 | 302 | 334 | 379 | 304 |
| energia em 3 a 5 kHz (dB) | -22,4 | -19,2 | -14,5 | -10,3 | -7,0 | -16,5 |
| centro do espectro (Hz) | 519 | 608 | 754 | 1016 | 1432 | 743 |
| distância média para o 20 (dB) | 0 | 2,7 | 5,9 | 7,9 | 9,8 | 6,1 |

Do `VELUDO` ao `VOCAL`: trato de 1,15 a 1,30, ataque de 28 a 9 ms, portamento de 45 a 24 ms, anel de brilho, nasal leve, menos sopro. Contra o
"robozão": variação mínima de altura dentro da sílaba, vogal em todas as sílabas e vibrato só no fim do trecho. **31 e 34 estão próximos** (1,7 dB). A
CPU destes timbres não foi medida; medir na T2 contra o R7 e o R16.

## 5. O caminho do som

```
texto ─ VozRoteada.say(expression=…)
          ├─ aula (D3) ───────────→ PhraseSpeaker + Kokoro (como hoje)
          └─ resto ─→ SinteseSpeaker: pulsos → altura → PCM 24 kHz mono int16 ─ link.play (igual a hoje)
                         └─ on_sentence → speech {text, dur, i, ritmo}
```

- **`magi/core/sintese/`**: `altura.py` (pulsos + emoção → semitons), `timbres.py` (um por letra aprovada), `speaker.py` (o `Speaker`).
  Só numpy, que o núcleo já usa.
- **`VozRoteada`** entra em `assemble._wire_voice`, no lugar do `PhraseSpeaker`. O `Speaker` ganha `expression` opcional, detectado
  pela assinatura, como já se faz com `on_sentence`.
- **`SpeechMsg.ritmo`**: campo novo e opcional. Presente, o HUD usa `pulsos(text) × ritmo` a partir da chegada da mensagem, para
  letra, boca e balão. Ausente, vale o caminho de hoje. Mudam `contracts.py`, `events.py` e o decodificador mínimo de `hud_bridge.py`.
- **Boca pela lista, não pelo RMS.** O RMS chega a cada 50 ms e foi calibrado para voz humana (`MOUTH_FULL_RMS = 0.25`). O satélite continua
  mandando `mouth`, e o HUD o usa só sem `ritmo`.
- **`atraso_ms`** (padrão 0, até 400) atrasa a tela para fone Bluetooth. O `S1` mediu 35 ms informados, sem contar o Bluetooth.
- **Nada muda** em interrupção, `playback-done`, janela de continuação e call.

## 6. Pré-gerar ou sintetizar na hora

**Sintetizar por frase, na hora.** Guardar sílabas prontas em cache parece mais barato, mas corta o deslize de altura entre elas, que é o
que faz o B e o C parecerem fala, e cada altura, duração e emoção vira outra entrada.

| | CPU do protótipo, 44,1 kHz | observação |
|---|---|---|
| A, E | 0,2 a 0,3% de um núcleo | frase pronta em menos de 10 ms |
| F, D, B | 2%, 5% e 7% | 90 a 360 ms na primeira frase |
| C | 14% | 570 ms na primeira frase: **acima do R7** |
| **C em 24 kHz** | **6%** | a taxa do núcleo; perto de 0,2 s na frase de 3,7 s |

Medido com `process_time`, com uma suíte de testes rodando ao lado. Para dar folga ao R7: gerar por trecho entre pontuações e mandar o
primeiro logo. Os timbres D, E e A aceitam cache de notas, se um dia precisar. Os animais são WAV prontos, gerados uma vez.

## 7. Volume, jogo, música e noite

```toml
[voz]
modo = "ia"            # "sintetizador" | "ia" (padrão até a aprovação)
aula = "ia"            # D3
celular = "off"        # D5: sem voz no celular por enquanto
timbre = "34"          # D1, aberta: é a recomendada, não a escolhida
ritmo = 1.0            # multiplica o tempo da lista (E1: 1.0)
volume = 0.5
mudo = false
abaixar_musica = false # E3
atraso_ms = 0
[voz.animais]
mudo = false
por_hora = 4
```

- **Ducking:** o satélite baixa Spotify e jogo a 30% (`DUCK_LEVEL`) em toda fala. Para voz que precisa ser entendida, faz sentido; para
  som sem palavras, não. O `audio-start` ganha `duck: bool`; em `false`, o satélite não mexe nos volumes.
- **Jogo em tela cheia e madrugada:** R13 e R15, decididos no núcleo, com a mesma detecção de jogo que o overlay usa.
- **Mudo:** config, bandeja e "Condessa, fica muda / pode falar". Não é a "surda", que fecha o microfone.

## 8. Animais

- **Quem toca: o HUD**, porque é ele que sabe da ação na tela (`pets_witcher.py` já tem o `uivar`). `QSoundEffect`, do PySide6 do sistema: o
  import funciona, mas o custo de abrir não foi medido (T7). HUD fechado, nenhum som.
- **`hud/wired/sons_bichos.py`**: `pedir(animal, som, agora)` aplica R21 a R24 e devolve se pode. É puro e testável.

| animal | quando | arquivo |
|---|---|---|
| lobo | na ação de uivar | `40-lobo-jogo` ou gravação real (**D6c**) |
| gata | miado ao chegar ou no clique; ronronar quando deita perto dela | miado: `41-gata-jogo` ou gravação real (**D6c**); ronronar: o do `11-gata`, aprovado |
| corvo | ao chegar | `12`, aprovado |
| coruja | com o acessório da Sonserina, de noite (até as 23h), no máximo 1 por hora | `13`, aprovado |

- **Som de jogo (`gerar_bichos3.py`):** uivo em onda triangular ou em duas vozes, de 1,05 a 1,37 s, sem ruído de boca; miado de 0,23 a 0,33 s que
  termina subindo (1245 a 1318 Hz). A queda longa dos miados antigos foi o que pareceu lamento. É síntese nossa, então o WAV pode ir ao repo.
- **Gravação real:** candidatas CC0 ou de domínio público, com página, autor e licença, no `LEIA.md` das amostras. As primeiras:
  [uivo, betchkal, CC0](https://freesound.org/people/betchkal/sounds/500646/) e
  [miado, Tsester, CC0](https://commons.wikimedia.org/wiki/File:2015-11-24.νιαούρισμα.Νιάου.noise_reduced.flac). Nada baixado. Se uma for escolhida, guardar autor,
  página e licença ao lado do arquivo.
- A respiração do lobo saiu do plano: ele recusou o lobo inteiro.

**Risco:** som de bicho durante a escuta entra no microfone. Por isso o R23 cala também em `listening` e `thinking`.

## 9. Pokémon

- **Fonte:** o repositório público `PokeAPI/cries`, que a PokeAPI usa para os "cries". Arquivos `.ogg` nomeados pelo número, em
  `cries/pokemon/latest` e `legacy`. Li o README, a licença e a página do repositório. **Não consultei espécie.** A
  página de documentação da PokeAPI respondeu 404 à minha leitura, então a política de uso dela não foi conferida.
- **Sem revelar a equipe:** pedir `25.ogg` revela o 25. A saída é **baixar o conjunto inteiro de uma vez**, num único arquivo do
  GitHub (o repositório tem perto de 24 MB). O Pedro escolheu baixar (D7), e **o download já foi feito**, fora deste SDD. Está em
  `~/.local/share/magi/pokemon-gritos`: 1259 arquivos em `latest` e 649 em `legacy` (contagem de quem baixou). Ao `latest` faltam 3 números de
  1 a 1025; nesses o `legacy` serve de reserva. Daqui em diante a busca é só local. O que a rede vê: alguém baixou o repositório.
- **Conversão:** `QSoundEffect` só toca WAV; `ffmpeg` converte o conjunto inteiro na instalação, para o disco também não revelar a equipe.
- **Licença:** o repositório é CC0, mas o próprio arquivo de licença diz que o conteúdo dos áudios é copyright da The Pokémon Company, e o README
  diz que eles vieram de Showdown, Veekun e The Sounds Resource. Ou seja, **o CC0 não libera os sons**. Não há permissão escrita para
  redistribuir nem, claramente, para uso pessoal. O caminho proposto é uso privado, nunca no repositório, em release ou em vídeo
  público, como descrito na D7. Isto não é parecer jurídico.
- **Quando:** ao entrar na equipe e quando a bandeira dele aparece, dentro do R22. Sem arquivo, mudo.

## 10. Animação

- **Boca:** a vogal dá a abertura (`fala_texto.boca`, já feita), e a pausa fecha.
- **Balão:** 1 célula de pulso na sílaba forte, só na borda. A letra já nasce animada na frente do balão.
- **Interrompida:** o texto que falta corre em ≤ 200 ms e o som some em 10 ms.
- **Troca de voz:** "tcham" dos losangos da casa e uma frase curta.

## 11. Saída da voz de IA

| etapa | o que muda | como volta |
|---|---|---|
| 0 | código novo, chave em `"ia"` | nada mudou |
| 1 | `modo = "sintetizador"`, `language = "pt-br"`, `listen = "auto"` | três linhas do config e reiniciar o núcleo |
| 2 | `Registry.warm` deixa de carregar o Kokoro fora da aula; ele entra ao abrir a aula e sai ao fechar (D3) | a chave volta |
| 3 | `celular = "off"` no PC e na nuvem (D5) | chave própria, enquanto a etapa 4 não vier |
| 4 | **apagar o resto da voz antiga (D4b):** cache de frases, frases semanais da nuvem e o caminho de voz de IA fora da aula. O modelo (354 MB) fica, para a aula | git |

**O Kokoro fica só para a aula, e o resto sai.** A etapa 4 vem logo depois de a nova voz ser aprovada em uso, sem prazo de guarda: antes disso ela ficaria
muda. Essa ordem é leitura nossa do "já" da D4. O caminho da OpenAI na nuvem (`_falar_nuvem`) só fica desligado na etapa 3; se ele também
sai do código, confirmar com o Pedro na T9. Este SDD não apagou nada.

### O que se ganha (medido só com leitura)

- **Memória:** o modelo fica carregado no núcleo mesmo sem ela falar. Sozinho, o Kokoro mediu cerca de 580 MB em
  `docs/perf/ayanami-s1.md`. O ganho fora da aula é dessa ordem; o valor exato, só na T5.
- **Disco:** até 64 MB do cache de frases. O modelo (354 MB) fica, por causa da aula.
- **Latência:** o Kokoro gera a frase inteira antes de tocar, a 0,28 a 0,40 do tempo real (mesmo documento, 4 e 2 threads). Uma frase de 3,7 s
  dá 1,0 a 1,5 s, **por conta**, não medido. O C em 24 kHz: perto de 0,2 s.
- **Custo:** no PC, zero hoje e zero depois. Na nuvem do celular, perto de US$ 0,015 por minuto falado (estimativa do config).

## 12. Testes

Sem abrir áudio: instante de cada ataque contra `pulsos` (R3), altura por autocorrelação (R4), bytes iguais (R6), salto e pontas (R9), a regra dos
animais com relógio falso (R22, R23), e um teste que falha se `magi/core/sintese` ou `sons_bichos` importar rede ou ler o save (R26).

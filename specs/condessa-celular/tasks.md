# Tarefas — Condessa no celular (app Android nativo)

Implementa [requirements.md](requirements.md), [design.md](design.md) e [spec.md](spec.md). Cada tarefa é
feita por **um agente** com janela de **até 128k tokens** (teto duro), salvo as marcadas **precisa do
Pedro**. O orquestrador (Pedro ou a sessão principal) só lança uma tarefa quando todas as de *Depende de*
estão no `main`. Fases: **M** = mudanças na Ayanami e no PC (Python), **A** = app Android (`android/`),
**F** = precisa do Pedro (celular, keystore, arte, node 2).

**Ondas** (cada onda roda junta; a seguinte começa quando a anterior está no `main`):
**1** A0.1, M1.1, M1.2, M1.5, M1.6, M1.7 · **2** A0.2, M1.3, M1.4 · **3** A0.3, A1.1, A2.1, A3.1 ·
**4** A1.2, A2.2, A3.2, A5.1, A6.1 · **5** A3.3, A4.1 · **6** A4.2 · **7** A4.3, A4.4 ·
**8** F.1 *Pedro*, F.2 *Pedro*, F.3 *Pedro* · **9** F.4 *Pedro* → F.5.

**Decisões:** valem os padrões D1a–D12a do requirements e as DSC1–DSC10 da spec. Versões marcadas
**(S0)** na spec §1 são fixadas pela A0.2, que corrige a tabela da spec no mesmo commit. Desde
2026-10-28 o node 2 inteiro é da Ayanami (o ntfy não precisa caber no perfil enxuto).

## Regras para o agente

1. **Leia só o pacote da tarefa** (campo *Lê*): spec por `spec §`, design por `design §`, requisitos por
   `R`/`RNF-C`/`D`. Leia a spec por trecho (`grep -n "^## \|^### " specs/condessa-celular/spec.md`).
   Siga também `specs/DECISOES-2026-10-10.md` e as regras da rodada em `.git/regras-rodada.txt`.
2. **Orçamento planejado ≤ 50–60k tokens**; teto duro 128k. Perto de **90k**: pare, faça commit do que
   está verde e anote o resto em *Sobras*.
3. **Contratos primeiro:** as interfaces da spec §2 nascem como stubs na A0.2 (docstring/KDoc
   "dono: <ID>"); as tarefas seguintes preenchem sem mudar assinatura (mudou? atualize a spec §2 no
   mesmo commit e anote em *Sobras*). Não leia o código de outras tarefas além das assinaturas.
4. **Só os arquivos do campo *Escreve*.** Precisou de outro? Pare e anote em *Sobras*. O
   `AndroidManifest.xml` do `:app` e o `libs.versions.toml` são da A0.2: dependência ou componente
   faltando → anote em *Sobras* (a A0.2 já declara tudo o que a spec lista).
5. **Arquivos grandes por trecho** (`grep -n` + `sed -n`): `hud/wired/portrait.py`, `magi/core/turn.py`,
   `magi/common/contracts.py`, `ayanami/turnos.py`, `ayanami/push.py`, `specs/ayanami-central/spec.md`.
6. **Testes curtos.** Python: `uv run pytest -q -x tests/<área>` (confira o código de saída) e `uv run
   ruff check <seus arquivos>`. Android: `cd android && ./gradlew --offline -q :<módulo>:test` (ou
   `:app:testDebugUnitTest`) só dos módulos tocados. Relógio, `rng`, rede e microfone **sempre
   injetados**; nada de `sleep`/`Thread.sleep` real acima de 50 ms.
7. **Nada ao vivo nos testes:** sem celular, emulador, rede real, TV, LLM pago nem modelo ONNX real
   (detector falso; o ORT só é exercitado no F.3). Ayanami falsa = `AyanamiFalsa` (`MockWebServer`,
   spec §13); Python com ASGI em memória e, marcado `pg`, só o `ayanami-pg-teste`
   (`deploy/ayanami/pg-teste.sh`), nunca o `magi-pg` (54329).
8. **Proibições** (código, script, teste e comando do agente):
   - **repo público**: nenhum segredo, token `ayn_…`, keystore, senha, IP, nome do tailnet, arte do
     retrato, `.onnx` do Pedro nem APK em commit, log, teste ou *Sobras*; exemplos com
     `ayanami.exemplo.ts.net` e chaves falsas fixas;
   - **nada no node 1** (MultiVideos, wedding, gold-crm) e nada no Minecraft parado do node 2
     (`/opt/minecraft`);
   - **nada de `ssh`, `scp`, `adb install`, deploy real** no node 2 ou no celular por agente: a infra é
     código; aplica o Pedro nas tarefas F;
   - **sem `uv sync`/`uv lock`** (faltou pacote: `uv sync --extra ayanami --extra ayanami-ml` e avise);
     o `magi-core` está em produção: não reinicie nada;
   - **arquivos do HUD/tray do Pedro intocados** (`hud/alternar.py`, `hud/gamerhud-watch.py`,
     `hud/install.sh`, `hud/steam-mangohud.sh`, `hud/magi_tray.py`, `hud/system/autostart/*`,
     `tests/hud/*`) e `ayanami/workers/backup.py`, `tests/ayanami/test_backup_jobs.py` (mudança local
     do Pedro); `hud/wired/portrait.py` só leitura;
   - nada de `qdbus`/`gdbus`/`dbus-send` para KGlobalAccel/KWin; nada de `docker compose down`,
     `DROP`, `TRUNCATE`; nada de `git stash`, worktree, `--amend`, `rebase`, `push`.
9. **Toolchain Android no usuário**: SDK em `~/Android/Sdk` (já existe: `platforms/android-36.1`,
   `build-tools/36.1.0`, `37.0.0`; **sem** `cmdline-tools`); JDK 21 do Android Studio em `/opt/android-studio/jbr` (o `/usr/lib/jvm/java-21-openjdk` está vazio)
   (o padrão do sistema é o 25). Nada com `sudo`, nada em `/opt` ou `/usr`. `android/local.properties`
   nunca vai a commit. Rodar o Gradle com `JAVA_HOME=/opt/android-studio/jbr`.
10. **Uma tarefa = um commit** no `main`, mensagem com o ID (`A2.1: animador do retrato`) e a linha
    final `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`, sempre `git commit -m … --
    <seus caminhos>` (nunca `git commit` puro; no `tasks.md` só os seus hunks com `git add -p`).
11. **RNF-C7:** o PWA não muda; `node --test 'tests/ayanami/pwa/*.mjs'` e `tests/ayanami` seguem verdes.

Estimativa: 1k tokens ≈ 3,5 KB de português ou 4 KB de código. Tamanhos: `requirements.md` ~6k,
`design.md` ~8k, `spec.md` ~14k (por §: §1 ~1,5k, §2 ~2k, §3 ~2,5k, §4 ~2k, §5 ~2k, §6–§8 ~2k, §9 ~2,5k,
§10–§13 ~2k).

Formato: **Lê** · **Escreve** · **Depende de** · **Orçamento** · **Pronto** · **Paralelo**.

## Grafo

```
M1.1 escopos+/v1/app ─┬─ M1.3 retrato (rotas+job) ── M1.4 magi-retrato (PC) ─┐
                      │                                                      ├─ F.3 arte + S1/S2/S4 (Pedro)
M1.2 ogg + turno.ouvido ───────────────────────────────────────────────────┐ │
M1.5 push unifiedpush ─┬──────────────────────────────── F.2 ntfy + S3 (Pedro)│
M1.6 ntfy compose ─────┘                                       ▲            │ │
M1.7 ci-deploy "app" ──┐                                       │            │ │
A0.1 toolchain ── A0.2 esqueleto ─┬─ A0.3 CI android (+M1.7) ──┼── F.1 1ª instalação/keystore/S0 (Pedro)
                                  ├─ A1.1 rede/api ─┬─ A1.2 SSE+conectividade ─┐  │
                                  │                 ├─ A2.2 cache+pintor ◀─ A2.1 animador
                                  │                 ├─ A5.1 atualizador ─────────── F.1
                                  │                 └─ A6.1 push ──────────────── F.2
                                  ├─ A3.1 voz lógica ── A3.2 voz Android ─┬─ A3.3 BT
                                  │                                       │
                                  └─ A4.1 máquina+orquestrador (+A1.2, A3.2) ── A4.2 tela A (+A2.2)
                                                       A4.2 ─┬─ A4.3 gaveta/TV ─┐
                                                             └─ A4.4 ajustes/parear ─ F.1
                                           tudo + F.1–F.3 ── F.4 validação (Pedro) ── F.5 docs
```

## Fase M — Ayanami e PC (Python)

- [x] **M1.1 Escopos, rotas `/v1/app/*` e `/saude`** — `auth.py`: `ESCOPOS_PADRAO` (`retrato` no
  celular, `retrato-enviar` no pc) e as 6 linhas novas do `ESCOPO_DE_ROTA` (spec §9.1, DSC4);
  `app.py`: `"app_android"` e `"retrato"` em `ROTEADORES` (só a tupla); `ayanami/api/app_android.py`
  (§9.2: `versao.json` validado, APK com `Range`/`If-Range`/`ETag`/`416`, limite 6/h fora do 60/min);
  `ayanami/api/retrato.py` como stub com `router` vazio ("dono: M1.3"); `[app] dir` em `config.py` e
  no `ayanami.example.toml`; `/saude` com `app.versao` e `retrato.versao` (lê `/dados/app/versao.json`
  e `/dados/retrato/atual`).
  - Lê: spec §7 (formato `versao.json`), §9.1, §9.2, §9.3 (só a linha do `/saude`); `ayanami/api/auth.py` (linhas 37–95, 265–295), `ayanami/api/app.py` (`ROTEADORES`), `ayanami/api/limites.py` (assinaturas), `ayanami/api/saude.py`, `ayanami/api/backup.py` (padrão de arquivo grande), `ayanami/config.py` (`grep -n "push\|class "`)
  - Escreve: `ayanami/api/auth.py` (só `ESCOPOS_PADRAO`/`ESCOPO_DE_ROTA`), `ayanami/api/app.py` (só `ROTEADORES`), `ayanami/api/app_android.py`, `ayanami/api/retrato.py` (stub), `ayanami/api/limites.py` (só a isenção/limite por hora), `ayanami/api/saude.py`, `ayanami/config.py` (só `[app]`), `deploy/ayanami/ayanami.example.toml` (só `[app]`), `tests/ayanami/api/test_app_android.py`, `tests/ayanami/api/test_auth.py` (só as linhas novas, se a tabela for enumerada lá)
  - Depende de: —
  - Orçamento: ~50k
  - Pronto: CA-M27 (parte de escopos), CA-M28 e CA-Y9 verdes; `tests/ayanami` verde.
  - Paralelo: M1.2, M1.5, M1.6, M1.7, A0.1 (cuidado: Y6.5b mexe no lifespan do `app.py`; aqui só a tupla)

- [x] **M1.2 Turno com Ogg Opus e SSE `turno.ouvido`** — spec §9.4 e §9.5 (DSC5): `MIME_AUDIO` aceita
  `audio/ogg`; `Conversor.audio_para_pcm` com alias `webm_para_pcm`; `TurnoFim.ouvido` no elo e no
  `schema.py`; a ponte do PC preenche `ouvido`; `turnos.py` publica `turno.ouvido` (nuvem/long-poll
  após o STT; PC antes do `turno.texto`). Fixture `tests/ayanami/fixtures/turno.ogg` (≤ 4 KB, seno
  gerado por `ffmpeg` uma vez; o teste não chama `ffmpeg`).
  - Lê: spec §5.3 (tabela SSE), §9.4, §9.5; Ayanami spec §1.2 (só `TurnoFim`) por trecho; `ayanami/api/turno.py`; `ayanami/turnos.py` (linhas 50–120, 290–460); `magi/elo/mensagens.py` (`TurnoFim`), `magi/elo/schema.py` (`grep -n turno_fim`), `magi/elo/ponte.py` (linhas 40–190)
  - Escreve: `ayanami/api/turno.py`, `ayanami/turnos.py` (só conversor, `_fechar`/STT e publicação), `magi/elo/mensagens.py` (só `TurnoFim.ouvido`), `magi/elo/schema.py` (só o campo), `magi/elo/ponte.py` (só `ouvido`), `tests/ayanami/test_turno_ogg.py`, `tests/ayanami/fixtures/turno.ogg`, `tests/elo/test_ponte.py` (só o caso `ouvido`)
  - Depende de: —
  - Orçamento: ~55k
  - Pronto: CA-M32, CA-M33 verdes; `tests/elo`, `tests/ayanami` e `node --test 'tests/ayanami/pwa/*.mjs'` verdes. O `magi-core` só pega a mudança da ponte quando o Pedro reiniciar (anotar na mensagem do commit).
  - Paralelo: M1.1, M1.5, M1.6, M1.7, A0.1

- [x] **M1.3 Retrato na Ayanami** — `PUT /v1/retrato`, `GET /v1/retrato/{versao,pacote,modelos}` (spec
  §9.3) no `ayanami/api/retrato.py`; `ayanami/retrato.py` (`ORDEM_PINTURA`, validação do tar com filtro
  `data`, geração 512/768 WebP + manifesto §4.1, `modelos.zip`, ponteiro `atual`, mantém 2 versões);
  job `retrato.gerar` (fila `lenta`, lock `retrato`) em `ayanami/workers/retrato.py` + uma linha `Def`
  em `ayanami/fila.py`; auditoria; evento `operacao` na falha. Confere WebP no Pillow (sem `uv sync`).
  - Lê: spec §4.1, §9.3; design §7, §7.1; `ayanami/api/backup.py` (upload em streaming e sha256), `ayanami/fila.py` (linhas 100–160), `ayanami/workers/` (um worker pequeno como modelo), `hud/wired/portrait.py` (`grep -n "PARTS_ORDER\|_tip\|lock_\|bangs\|clip"`)
  - Escreve: `ayanami/retrato.py`, `ayanami/api/retrato.py`, `ayanami/workers/retrato.py`, `ayanami/fila.py` (só a linha `Def`), `tests/ayanami/test_retrato.py`, `tests/ayanami/api/test_retrato_api.py`
  - Depende de: M1.1 (escopos, stub da rota)
  - Orçamento: ~60k
  - Pronto: CA-M27 (parte retrato), CA-M29, CA-M30, CA-M31 verdes (arte sintética gerada no teste; nunca a do Pedro).
  - Paralelo: A0.2, M1.4

- [x] **M1.4 `magi-retrato` no PC** — spec §12 (DSC8): `magi/elo/retrato.py` (`enviar`, `estado`;
  tar só com caminhos permitidos; `zstd`; `PUT` com `X-Sha256`; credenciais do `magi-backup`) e a linha
  `magi-retrato` no `[project.scripts]`.
  - Lê: spec §12; `magi/elo/backup.py` (cliente HTTP, credenciais, `dormir`; por trecho), `magi/satellite/wake.py` (`grep -n "wake_\|WakeSettings"`)
  - Escreve: `magi/elo/retrato.py`, `pyproject.toml` (só a linha do script), `tests/elo/test_retrato_cli.py`
  - Depende de: M1.1 (contrato da rota; o teste usa servidor falso)
  - Orçamento: ~35k
  - Pronto: CA-M38 verde; `uv run magi-retrato --help` funciona (sem `uv sync`: `uv run python -m magi.elo.retrato --help` se o script ainda não estiver instalado).
  - Paralelo: A0.2, M1.3

- [x] **M1.5 Push `unifiedpush` no servidor** — spec §9.6: migração `003_push_tipo.sql`;
  `Assinar.tipo` com checagem de `[push] ntfy_hosts` (`422 endpoint_proibido`); `Assinatura.tipo` e TTL
  mínimo 60 s no envio; `ntfy_hosts` em `config.py` e no exemplo.
  - Lê: spec §6 (só o corpo do `assinar`), §9.6; `ayanami/api/push.py`; `ayanami/push.py` (linhas 270–360, 560–600); `ayanami/migrations/001_base.sql` (`push_assinaturas`); `ayanami/migrar.py` (assinaturas)
  - Escreve: `ayanami/migrations/003_push_tipo.sql`, `ayanami/api/push.py`, `ayanami/push.py` (só `Assinatura`, leitura e TTL), `ayanami/config.py` (só `[push] ntfy_hosts`), `deploy/ayanami/ayanami.example.toml` (só `ntfy_hosts`), `tests/ayanami/test_push_unifiedpush.py`
  - Depende de: —
  - Orçamento: ~45k
  - Pronto: CA-M34 verde (`pg`); `tests/ayanami/test_push.py` e `tests/ayanami/api/test_push_api.py` verdes sem mudar asserção.
  - Paralelo: M1.1 (os dois tocam `config.py` e o exemplo em seções diferentes: commit com `git add -p`), M1.2, M1.6, M1.7, A0.1

- [x] **M1.6 ntfy no Compose** — spec §10 (DSC6): serviço `ntfy` no `compose.yml`, `deploy/ayanami/ntfy/
  server.yml` (placeholder, sem host real), porta 8443 no `tailscale.sh`, `NTFY_BASE_URL` no
  `env.example`, seção "ntfy" no fim do runbook (ACL `up*`, usuário `celular`, liberar o app ntfy da
  otimização de bateria).
  - Lê: spec §10; `deploy/ayanami/compose.yml` (cabeçalho e um serviço), `deploy/ayanami/compose.node2.yml` (cabeçalho), `deploy/ayanami/host/tailscale.sh`, `tests/deploy/` (`grep -ln compose`), `docs/ayanami/runbook.md` (`grep -n "^#"`)
  - Escreve: `deploy/ayanami/compose.yml` (só o serviço `ntfy` e os volumes), `deploy/ayanami/ntfy/server.yml`, `deploy/ayanami/host/tailscale.sh` (só a linha 8443), `deploy/ayanami/env.example` (só `NTFY_BASE_URL`), `docs/ayanami/runbook.md` (só a seção nova, no fim), `tests/deploy/test_compose_ntfy.py`
  - Depende de: —
  - Orçamento: ~30k
  - Pronto: CA-M35 e o teste estático do compose existente (CA-Y29) verdes.
  - Paralelo: M1.1, M1.2, M1.5, M1.7, A0.1

- [x] **M1.7 Verbo `app` no `ci-deploy.sh`** — spec §11 (DSC7): `app <vc> <sha> <b64url>` com APK no
  stdin, validação em python3, `mv` atômico, 3 APKs, `flock` próprio; `deploy`/`saude` intactos.
  - Lê: spec §7 (`versao.json`), §11 (último item); `deploy/ayanami/host/ci-deploy.sh`; `tests/deploy/` (`grep -ln ci-deploy`)
  - Escreve: `deploy/ayanami/host/ci-deploy.sh`, `tests/deploy/test_ci_deploy_app.py`
  - Depende de: —
  - Orçamento: ~35k
  - Pronto: CA-M36 verde; testes existentes do `ci-deploy.sh` verdes.
  - Paralelo: M1.1, M1.2, M1.5, M1.6, A0.1

## Fase A — App Android (`android/`)

- [x] **A0.1 Toolchain no usuário** — confere JDK 21 (`/usr/lib/jvm/java-21-openjdk`) e o SDK em
  `~/Android/Sdk`; baixa as *command-line tools* do site oficial para `~/Android/Sdk/cmdline-tools/latest`
  (sem `sudo`; confere o sha256 publicado), `sdkmanager --licenses` (só se já aceitas pelo Android
  Studio; senão anota para o Pedro) e instala `platforms;android-36` e `build-tools;36.0.0` se o AGP
  pedir; documenta variáveis (`ANDROID_HOME`, `JAVA_HOME`) e comandos; `.gitignore` com
  `android/local.properties`, `android/**/build/`, `android/.gradle/`, `*.jks`, `*.keystore`, `*.apk`.
  - Lê: spec §1 (cabeçalho, DSC2), regra 9
  - Escreve: `docs/android/toolchain.md`, `.gitignore` (só as linhas Android)
  - Depende de: —
  - Orçamento: ~20k
  - Pronto: `~/Android/Sdk/cmdline-tools/latest/bin/sdkmanager --list_installed` mostra plataforma 36 e build-tools; nada fora de `~`; doc com os comandos que rodaram.
  - Paralelo: M1.x

- [x] **A0.2 Esqueleto Gradle e versões (S0 no PC)** — projeto `android/` da spec §1 com os 4
  módulos, wrapper, `libs.versions.toml` com as versões **(S0)** conferidas no Maven (grava a exata e
  corrige a tabela da spec §1), `AndroidManifest.xml` completo (permissões R10.5, `allowBackup=false`,
  `dataExtractionRules`, `network_security_config`, `VOICE_COMMAND`, serviços `SessaoMidia`/`ReceptorPush`/
  `EscutaService` (L, desabilitado), `FileProvider` não), fontes OFL + licenças, ícone próprio
  geométrico, `App`/`Grafo`/`MainActivity` mínimos, **stubs de todas as interfaces e tipos da spec §2**
  ("dono: <ID>"), signingConfig por env, `splits.abi`, R8 com regras.
  - Lê: spec §1, §2, §8.1 (cabeçalho); design §2, §10; requirements R10.5, RNF-C1–C2
  - Escreve: `android/**` exceto `src/main/kotlin/**/{logica,android}/*` de outros donos (aqui só stubs), `specs/condessa-celular/spec.md` (só a tabela de versões da §1)
  - Depende de: A0.1
  - Orçamento: ~60k
  - Pronto: CA-M1 e CA-M2 verdes; `./gradlew :app:assembleDebug` gera APK ≤ 8 MB (anota o tamanho).
  - Paralelo: M1.3, M1.4

- [x] **A0.3 CI do APK** — `.github/workflows/android.yml` da spec §11 (testar em PR/main; publicar em
  tag com keystore de secret, `apksigner`, teto 25 MB, `versao.json`, envio pelo verbo `app`).
  - Lê: spec §11; `.github/workflows/ayanami.yml` (job `deploy`, linhas 100–140)
  - Escreve: `.github/workflows/android.yml`, `tests/deploy/test_android_workflow.py`
  - Depende de: A0.2, M1.7
  - Orçamento: ~30k
  - Pronto: CA-M37 verde; `actionlint` se instalado (senão anota).
  - Paralelo: A1.1, A2.1, A3.1

- [x] **A1.1 Cliente da Ayanami** — `ApiAyanami` (OkHttp + kotlinx.serialization) implementando
  `ClienteAyanami`, `Modelos` (corpos da Ayanami §2.2 e spec §9), `ErroAyanami` com frases pt-BR,
  interceptor de host/HTTPS, `Cofre` (Keystore AES-GCM), `AyanamiFalsa` em `testFixtures`.
  - Lê: spec §2 (`ClienteAyanami`, `ErroAyanami`), §8.1, §9.2–§9.3 (corpos), §13; Ayanami spec §2.2 (tabela de rotas) por trecho
  - Escreve: `android/rede/src/main/**/{logica/Modelos.kt,android/ApiAyanami.kt,android/Cofre.kt}`, `android/rede/src/testFixtures/**`, `android/rede/src/test/**` (testes destes)
  - Depende de: A0.2
  - Orçamento: ~60k
  - Pronto: CA-M4, CA-M25, CA-M39 verdes.
  - Paralelo: A0.3, A2.1, A3.1

- [x] **A1.2 SSE e conectividade** — `ParserSse`, `SseCliente` (`FonteEventos`, `Last-Event-ID`,
  1→30 s, vigia de `ping` 45 s), `Conectividade` (`classificar` puro + `NetworkCallback`, DNS do host,
  `/saude` 4 s, a cada 30 s com a tela visível).
  - Lê: spec §3.3, §5.3; requirements R9.1–R9.4
  - Escreve: `android/rede/src/main/**/{logica/ParserSse.kt,logica/Diagnostico.kt,android/SseCliente.kt,android/Conectividade.kt}`, testes deles
  - Depende de: A1.1
  - Orçamento: ~45k
  - Pronto: CA-M17 e CA-M7 (parte `classificar`) verdes.
  - Paralelo: A2.2, A3.2, A5.1, A6.1

- [x] **A2.1 Animador do retrato (puro)** — `PortraitToml` (subconjunto: `[states]`, `[speech]`,
  `breath_*`, `blink`), `Manifesto`, `Animador` (spec §4.3) e `scripts/retrato_sequencia.py` (roda o
  `portrait.py` em modo puro com o LCG do `java.util.Random`) + fixture `tests/fixtures/retrato/sequencia.json`.
  - Lê: spec §4.1 (manifesto), §4.3; design §3, §7.1; `hud/wired/portrait.py` por trecho (`grep -n "def eye_frame\|def mouth\|def breath\|_eye_target\|BLINK\|MOUTH\|class PartsPortrait"`)
  - Escreve: `android/retrato/src/main/**/logica/*`, `android/retrato/src/test/**`, `scripts/retrato_sequencia.py`, `tests/fixtures/retrato/sequencia.json`
  - Depende de: A0.2
  - Orçamento: ~55k
  - Pronto: CA-M10, CA-M11, CA-M13 (parte `fpsAlvo`) verdes; o script não importa Qt (lê constantes com `ast` ou replica as funções puras e diz isso no cabeçalho).
  - Paralelo: A0.3, A1.1, A3.1

- [x] **A2.2 Cache e pintura do retrato** — `RetratoCache` (spec §4.2: lado, `Range`, sha, zip seguro,
  troca e limpeza, 4G pergunta; mesmo fluxo para `modelos.zip`) e `Pintor` (Compose, `drawWithCache`,
  `withFrameNanos`, para fora de `STARTED`, placeholder rosa R1.5, fundo estático).
  - Lê: spec §4.1–§4.3, §2 (`RetratoFonte`); design §7.1
  - Escreve: `android/retrato/src/main/**/android/*`, testes deles
  - Depende de: A1.1, A2.1
  - Orçamento: ~55k
  - Pronto: CA-M12 e CA-M13 (parte invalidação) verdes.
  - Paralelo: A1.2, A3.2, A5.1, A6.1

- [x] **A3.1 Voz: lógica pura** — `PortaoEnergia`, `WakeSpotter` (porta de `magi/satellite/wake.py`),
  `VadEnergia`, regras de gravação (400 ms, 15 s, 5 s, 800 ms), `OggOpusEscritor` (DSC10) e o teste
  Python cruzado `tests/ayanami/test_ogg_android.py` (lê `android/voz/src/test/resources/ogg/escrito.ogg`
  gerado pelo teste Kotlin; pula sem `ffprobe`).
  - Lê: spec §5.1, §5.2; `magi/satellite/wake.py` (linhas 30–200); `tests/satellite/` (`grep -ln WakeSpotter`, só os casos)
  - Escreve: `android/voz/src/main/**/logica/*`, `android/voz/src/test/**`, `tests/ayanami/test_ogg_android.py`
  - Depende de: A0.2
  - Orçamento: ~55k
  - Pronto: CA-M14, CA-M15, CA-M16 verdes.
  - Paralelo: A0.3, A1.1, A2.1

- [x] **A3.2 Voz: Android** — `Gravador` (`AudioRecord`), `CodificadorOpus` (`MediaCodec` → escritor),
  `WakeWordOnnx` (ORT 1 thread, modelos do `modelos.zip`), `Tocador` (ExoPlayer + `OkHttpDataSource` +
  `AmplitudeProcessor` com atraso de saída), `Bip`, `PipelineVoz` real; microfone só nos 3 casos do R2.5.
  - Lê: spec §2 (`PipelineVoz`), §5.1–§5.3; design §3.1, §4
  - Escreve: `android/voz/src/main/**/android/{Gravador,CodificadorOpus,WakeWordOnnx,Tocador,AmplitudeProcessor,Bip,PipelineVozReal}.kt`, testes deles
  - Depende de: A3.1, A1.1 (cabeçalho de auth)
  - Orçamento: ~60k
  - Pronto: teste JVM do `AmplitudeProcessor` (RMS/normalização/atraso com PCM sintético) e CA-M19 (parte "microfone só nos 3 casos") verdes; `:voz:assembleRelease` com R8 sem aviso de classe do ORT.
  - Paralelo: A1.2, A2.2, A5.1, A6.1

- [x] **A3.3 Bluetooth** — `SessaoMidia` (Media3, FGS `mediaPlayback`, 10 min), `onMediaButtonEvent`,
  `VOICE_COMMAND` na `MainActivity` (só o tratamento do `Intent`), `RotaAudio` (SCO/`setCommunicationDevice`,
  ajuste de saída).
  - Lê: spec §5.4; design §5
  - Escreve: `android/voz/src/main/**/android/{SessaoMidia,RotaAudio}.kt`, `android/app/src/main/**/MainActivity.kt` (só `AcaoInicial` do `Intent`), testes deles
  - Depende de: A3.2
  - Orçamento: ~45k
  - Pronto: CA-M19 verde.
  - Paralelo: A4.1

- [x] **A4.1 Máquina da Condessa e orquestrador** — `MaquinaCondessa` (spec §2, regras), `Orquestrador`
  (liga `PipelineVoz`, `ClienteAyanami`, `FonteEventos` à máquina; dedupe por `id`; medições do design §11
  no anel de 200), histórico do dia não (A4.4).
  - Lê: spec §2, §5.3; design §3, §11
  - Escreve: `android/app/src/main/**/estado/*`, `android/app/src/test/**/estado/*`
  - Depende de: A1.2, A3.2
  - Orçamento: ~55k
  - Pronto: CA-M3 e CA-M18 verdes.
  - Paralelo: A3.3

- [x] **A4.2 Tela A** — tema (§3.1), tela A (§3.2: retrato, topo, faixa, legenda, onda, pílulas, base,
  teclado), faixas da §3.3, `FilaTexto`, `NavHost` com as rotas da §3.4 (telas da gaveta como stubs
  "dono: A4.3/A4.4"), paisagem.
  - Lê: spec §3.1–§3.4; brief (tela A); requirements R1.4, R3.2–R3.4, R9
  - Escreve: `android/app/src/main/**/ui/{tema,telaa}/*`, `android/app/src/main/**/ui/Navegacao.kt`, `android/app/src/main/**/MainActivity.kt` (só `setContent`), testes deles
  - Depende de: A4.1, A2.2
  - Orçamento: ~60k
  - Pronto: CA-M5, CA-M6 e CA-M7 (parte fila) verdes.
  - Paralelo: —

- [x] **A4.3 Gaveta, TV, notícias, tarefas, servidor, confirma** — §3.4 (gaveta e telas), R4, R5.2–R5.4,
  R3.5 (2 toques), `RotaDeUrl`, volume físico na TV.
  - Lê: spec §3.3 (linhas TV), §3.4; requirements R3.5, R4, R5.1–R5.4; Ayanami spec §2.2 (linhas casa/feed/tarefas/servidor)
  - Escreve: `android/app/src/main/**/ui/{gaveta,tv,noticias,tarefas,servidor,confirma}/*`, `android/app/src/main/**/ui/RotaDeUrl.kt`, testes deles
  - Depende de: A4.2
  - Orçamento: ~60k
  - Pronto: CA-M8 e CA-M9 verdes.
  - Paralelo: A4.4

- [x] **A4.4 Ajustes, parear, histórico e diagnóstico** — R5.5 (tabela §8.2, sincroniza preferências),
  R6 (parear com endereço digitado, 401 → parear), R3.7 (histórico + `TrabalhoMeiaNoite`), tela
  Diagnóstico (7 toques), "baixar a arte de novo", "procurar atualização" (chama o `Atualizador`), "sair".
  - Lê: spec §3.4 (Parear, Diagnóstico), §8.2; requirements R3.7, R5.5, R6
  - Escreve: `android/app/src/main/**/ui/{ajustes,parear,diagnostico}/*`, `android/app/src/main/**/estado/Historico.kt`, testes deles
  - Depende de: A4.2, A5.1
  - Orçamento: ~55k
  - Pronto: CA-M26 verde; Compose UI do parear (código errado → frase; sucesso → token no `Cofre` falso).
  - Paralelo: A4.3

- [x] **A5.1 Atualizador** — `VerificaApk` (puro), `Atualizador` (`:rede`), `Instalador` e `TrabalhoVersao`
  (`:app/update`), permissão de instalar, espera `DORMINDO`, bloqueio por `minimo`.
  - Lê: spec §2 (`Atualizador`, `VerificaApk`), §7; design §8
  - Escreve: `android/rede/src/main/**/{logica/VerificaApk.kt,android/Atualizador.kt}`, `android/app/src/main/**/update/*`, testes deles
  - Depende de: A1.1
  - Orçamento: ~50k
  - Pronto: CA-M23 e CA-M24 verdes.
  - Paralelo: A1.2, A2.2, A3.2, A6.1

- [x] **A6.1 Notificações** — `ReceptorPush` (connector UnifiedPush), `DecifradorWebPush` (RFC 8291 com
  `javax.crypto`), `Canais`, `TrabalhoAvisos` (recaída sem distribuidor), `scripts/gerar_vetor_webpush.py`
  (chaves falsas fixas, `pywebpush` só local) + fixture.
  - Lê: spec §6; design §6; Ayanami spec §15 (payload) por trecho
  - Escreve: `android/app/src/main/**/push/*`, `android/app/src/test/**/push/*`, `android/app/src/test/resources/webpush/*`, `scripts/gerar_vetor_webpush.py`
  - Depende de: A1.1
  - Orçamento: ~55k
  - Pronto: CA-M20, CA-M21, CA-M22 verdes.
  - Paralelo: A1.2, A2.2, A3.2, A5.1

## Fase F — Precisa do Pedro

- [ ] **F.1 Keystore, 1ª instalação e S0 no celular (precisa do Pedro)** — Pedro: modelo/versão do
  Android (fecha D2), aprova e gera o keystore (`keytool -genkeypair -alias condessa -keyalg RSA
  -keysize 4096 -validity 10000`, guardado fora do repo com cópia de segurança), cria os 4 secrets
  `ANDROID_*`, aplica o `ci-deploy.sh` novo no node 2 (runbook), deploy da M1.1, tag `android-v0.1.0`,
  baixa o APK pelo navegador com o Tailscale, permite "instalar apps desconhecidos", pareia; tag
  `android-v0.1.1` → mede a 1ª atualização (um toque) e a 2ª (silenciosa?). O agente escreve a nota.
  - Lê: spec §7, §11, §14; `docs/android/toolchain.md`
  - Escreve: `docs/spikes/condessa-celular-s0.md`, `specs/condessa-celular/tasks.md` (marcar e *Sobras*)
  - Depende de: A0.3, A4.4, A5.1, M1.1, M1.7
  - Orçamento: ~20k do agente + Pedro
  - Pronto: CA-M40.
  - Paralelo: F.2, F.3

- [ ] **F.2 ntfy no node 2 e S3 (precisa do Pedro)** — deploy com o serviço `ntfy`, `tailscale serve`
  8443, ACL do runbook, `[push] ntfy_hosts` no `ayanami.toml` real, app ntfy no celular com o servidor
  próprio e usuário `celular`, otimização de bateria desligada para ntfy e Condessa; 10 pushes com a tela
  desligada; consumo em 2 h.
  - Lê: spec §6, §10; runbook seção "ntfy"
  - Escreve: `docs/spikes/condessa-celular-s3.md`, `specs/condessa-celular/tasks.md` (marcar)
  - Depende de: M1.5, M1.6, A6.1, F.1
  - Orçamento: ~15k do agente + Pedro
  - Pronto: CA-M42 (ou decisão do Pedro pela recaída).
  - Paralelo: F.3

- [ ] **F.3 Arte, voz e S1/S2/S4 no celular (precisa do Pedro)** — Pedro roda `magi-retrato enviar`
  (envia a arte e os `.onnx`); app baixa; mede wake word (10 gravações vs PC, ms/bloco, 20 "Condessa" a
  1 m), botão do fone (MediaSession × VOICE_COMMAND, SCO limpo), fps/memória da tela A em 768 e 512.
  - Lê: spec §4, §5, §14; design §12
  - Escreve: `docs/spikes/condessa-celular-s1-s2-s4.md`, `specs/condessa-celular/tasks.md` (marcar e *Sobras*)
  - Depende de: M1.2, M1.3, M1.4, A3.3, A4.2, F.1
  - Orçamento: ~20k do agente + Pedro
  - Pronto: CA-M41, CA-M43 (falhas viram tarefas novas no fim deste arquivo).
  - Paralelo: F.2

- [ ] **F.4 Validação e semana de uso (precisa do Pedro)** — critérios de sucesso 1–8 (latência S5 em
  Wi-Fi/4G e modo PC/nuvem, fps, boca filmada a 120 fps, bateria, wake word, tamanho do APK,
  atualização em ≤ 24 h, uma semana sem voltar ao PWA).
  - Lê: requirements *Critérios de sucesso*; design §11; notas S0–S4
  - Escreve: `docs/spikes/condessa-celular-validacao.md`, `specs/condessa-celular/tasks.md`
  - Depende de: F.1, F.2, F.3 e todas as M*/A*
  - Orçamento: ~25k do agente + uma semana do Pedro
  - Pronto: CA-M44.
  - Paralelo: —

- [ ] **F.5 Documentação** — `docs/GUIA.md` (instalar o app, parear, ntfy, Tailscale, "como parear a
  TV", atualizar), `README.md` (seção curta do app), `docs/PROXIMOS-PASSOS.md` (fase L: olhar, reações,
  wake word em segundo plano, widgets). Só o que a F.4 confirmou.
  - Lê: `README.md`, `docs/GUIA.md`, `docs/PROXIMOS-PASSOS.md` por trecho; notas das F.1–F.4
  - Escreve: `README.md`, `docs/GUIA.md`, `docs/PROXIMOS-PASSOS.md` (só as seções do app)
  - Depende de: F.4
  - Orçamento: ~30k
  - Pronto: os comandos citados existem (`magi-retrato --help`); links internos válidos.
  - Paralelo: —

---

## Cobertura dos critérios (CA-M1..M44)

| CA | Tarefa | CA | Tarefa |
| --- | --- | --- | --- |
| M1, M2 | A0.2 | M23, M24 | A5.1 |
| M3, M18 | A4.1 | M25, M4, M39 | A1.1 |
| M5, M6 | A4.2 | M26 | A4.4 |
| M7 | A1.2 (`classificar`) + A4.2 (fila) | M27 | M1.1 (+ M1.3 retrato) |
| M8, M9 | A4.3 | M28 | M1.1 |
| M10, M11 | A2.1 | M29–M31 | M1.3 |
| M12 | A2.2 | M32, M33 | M1.2 |
| M13 | A2.1 (`fpsAlvo`) + A2.2 (invalidação) | M34 | M1.5 |
| M14–M16 | A3.1 | M35 | M1.6 |
| M17 | A1.2 | M36 | M1.7 |
| M19 | A3.3 (+ A3.2 microfone) | M37 | A0.3 |
| M20–M22 | A6.1 | M38 | M1.4 |
| M40 | F.1 | M41, M43 | F.3 |
| M42 | F.2 | M44 | F.4 |

Critérios de sucesso 1–8 (ao vivo): F.3 (2, 3, 5), F.1 (6, 7), F.4 (todos).

## Sobras

(agentes anotam aqui o que faltou no pacote ou ficou para depois)

- **M1.2:** `ayanami/app/elo.schema.json` (fora do *Escreve*) regenerado com `python -m magi.elo.schema`
  por causa do campo `TurnoFim.ouvido` (o `test_schema_deterministico_e_igual_ao_arquivo` compara);
  `magi/elo/schema.py` não precisou mudar (gera dos dataclasses). O `magi-core` só preenche `ouvido`
  depois que o Pedro reiniciar.

- **M1.1**: `ayanami/api/retrato.py` nasce com as 4 rotas do `ESCOPO_DE_ROTA` como `rota_stub` (501,
  "dono: M1.3") e não com `router` vazio — o `test_rotas_da_app_batem_com_a_tabela` exige rota para
  cada linha. Fora do *Escreve*: `ayanami/api/auditoria.py` ganhou `"app"` e `"retrato"` em `TIPOS`
  (sem isso `registrar(tipo="app")` levanta). Para a M1.3: os downloads do retrato chamam
  `ctx.limites.por_download(request, disp, etag)` (o 60/min já os isenta) e podem usar
  `app_android.servir_arquivo` (ETag/Range/If-Range/416); `/saude` lê `<dados>/retrato/atual`
  (arquivo com a versão ou link para a pasta). No `tests/ayanami` completo, falhas só de trabalho em
  curso de outras tarefas (`test_turno_ogg` da M1.2; `NTFY_BASE_URL` no `env.example` vs `test_config`).

- **M1.6** (fora do *Escreve*, necessários para o "Pronto"): `compose.node2.yml` ganhou `ntfy`
  (cpuset 6,7, 0.25 CPU, 64m sem swap; soma do perfil 6592 MiB) para o perfil enxuto;
  `tests/deploy/test_ayanami_compose.py` (CA-Y29 com `ntfy`: porta, limites, sem `.env`, volumes) e
  `tests/deploy/test_ayanami_host.py` (serve 8443 e idempotência) ajustados. O `[push] ntfy_hosts` do
  exemplo é da M1.5; o runbook (§10, passo 1) manda pôr o host real no `ayanami.toml` do node 2.

- **A0.1** (Pedro): `/usr/lib/jvm/java-21-openjdk` está vazio (só `man/`; pacote do JDK 21 não
  instalado). Até reinstalar (`sudo dnf install java-21-openjdk-devel`, se o F44 tiver), o Gradle usa
  `JAVA_HOME=/opt/android-studio/jbr` (JBR 21.0.10); a regra 9 e a A0.2 devem ler esse caminho.
  Licenças: só `android-sdk-license` aceita; as outras 7 ficam para o Pedro (`sdkmanager --licenses`).
- **A0.2**: CA-M1 e CA-M2 verdes no PC (`JAVA_HOME=/opt/android-studio/jbr`, `--offline`). Tamanhos: release
  `arm64-v8a` sem assinatura **13,0 MB** (≤ 25 MB do RNF-C2, com `jniLibs.useLegacyPackaging = true`:
  o `libonnxruntime.so` tem 28 MB e vai comprimido); debug **95,6 MB** (4 ABIs × onnxruntime + dex sem
  R8) — o "≤ 8 MB" do *Pronto* é inatingível com o onnxruntime 1.27.0 completo; o critério real é o
  release. Compose BOM **2026.06.01** (não a 2026.09.00 do D1a/design §2): a 2026.09.00 exige
  `compileSdk 37` + AGP ≥ 9.1.0 (spec §1 corrigida; o design §2 ainda diz 2026.09.00 — atualizar quem
  dona o design). Contratos que mudaram de módulo para não fazer ciclo (`:app` depende dos outros):
  `Gatilho` em `:voz` (`voz.logica`), `Conexao` em `:rede` (`rede.logica.Diagnostico`); `PipelineVoz`/
  `EventoVoz` em `voz/android/PipelineVoz.kt`; `ErroAyanami`/`ClienteAyanami`/`VersaoApp` em
  `rede/logica/Modelos.kt`; `EstadoUpdate` e `Atualizador` em `rede/android/Atualizador.kt`; `Cofre` é
  interface (`ler`/`gravar`/`apagar`). Modelos (`Saude`, `Card`…) nascem classes vazias (A1.1 preenche).
  CA-M2 ignora `br.com.dekasis.condessa.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` (permissão de
  assinatura do androidx.core para o próprio app); `RECEIVE_BOOT_COMPLETED` do WorkManager sai com
  `tools:node="remove"`. `EscutaService` (L) em `app/…/escuta/`. `splits.abi` só liga quando a tarefa
  pedida contém "Release". Fontes: Rajdhani SemiBold e JetBrains Mono (variável) do `google/fonts`,
  Inter 400/600 do pacote `rsms-inter-fonts` do sistema, licenças OFL em `assets/licencas/`. Regra 9
  ainda cita `/usr/lib/jvm/java-21-openjdk` (fora do meu Escreve).
- **A0.3**: CA-M37 verde (`tests/deploy/test_android_workflow.py`, 9 testes); `actionlint` não
  instalado no PC (não rodou; os `run:` passaram em `bash -n` e o gerador do `versao.json` foi exercitado
  com valores falsos). Actions fixadas por SHA nas majors atuais (checkout v7.0.1, setup-java v6.1.0,
  gradle/actions/setup-gradle v6.4.1, android-actions/setup-android v4.0.4), não as v4/v3 citadas na
  spec §11. SDK no CI: `platforms;android-36` + `build-tools;36.0.0` (padrão do AGP 9.0.x; o PC tem
  36.1.0) — se o AGP pedir outro, trocar `ANDROID_BUILD_TOOLS` no topo do workflow. APK achado por
  `find …/apk/release -name '*-release.apk'` (exige exatamente 1, o split `arm64-v8a`). `notas` = corpo
  da tag anotada, cortado em 1500 caracteres (base64url ≤ 4096 do verbo `app`). Workflow não disparado.
  Pedro cria no F.1 (environment `android-release`): `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_SENHA`,
  `ANDROID_KEY_ALIAS`, `ANDROID_KEY_SENHA`; já existem/reaproveita `AYANAMI_HOST`, `AYANAMI_USER`,
  `AYANAMI_SSH_KEY`; opcionais `AYANAMI_KNOWN_HOSTS` (secret) e `ANDROID_MINIMO` (variável).
- **A3.1**: CA-M14/15/16 verdes (`:voz:test`, 19 testes) e `tests/ayanami/test_ogg_android.py` (2 testes:
  páginas/CRC/`OpusHead` em Python puro + `ffprobe`). Fixture `escrito.ogg` = 958 B; o teste Kotlin a
  escreve se faltar e senão exige igualdade byte a byte (apagar para regenerar). A spec CA-M14 cita
  `tests/ayanami/test_turno_ogg.py`; o teste cruzado ficou em `test_ogg_android.py` (nome da tarefa).
  Contratos novos em `voz.logica` para a A3.2: `DetectorWake` (`processar(ShortArray): Float`,
  `reiniciar()`) que o `WakeWordOnnx` implementa; `WakeSpotter(detector, limiar, paciencia, recargaMs,
  ligado, portao)` com `alimentar(bloco, agoraMs): Deteccao?` (`limiar` mutável: `LIMIAR_FALANDO` 0,9);
  `RegrasGravacao(gatilho, inicioMs)` com `bloco`/`soltar`/`cancelar`/`aproveitar()`;
  `OggOpusEscritor(serial, preSkip)` com `escrever(pacote, amostras16k): Boolean` (false = teto 1 MiB) e
  `fechar()`; `preSkipDoCsd1` lê o `csd-1` como atraso em ns (LE). Decisão: com `SEGURAR` não valem o
  fim por silêncio nem o "5 s sem fala" (só soltar ou 15 s); valem para WAKE/BOTAO_BT/VOICE_COMMAND.
- **A2.1**: CA-M10, CA-M11 e CA-M13 (parte `fpsAlvo`) verdes (`:retrato:test`, 10 testes). Contrato:
  `Animador` ganhou o 3º parâmetro `hora: () -> Int` com padrão `LocalTime.now().hour` (as chamadas
  `Animador(cfg, rng)` da spec §2 seguem valendo; a spec §2 não foi editada — fora do *Escreve*).
  `Quadro.dyRespiracao` é em px da **base 1024** (o `Pintor` da A2.2 multiplica por `lado/1024`).
  Novos em `logica/`: `Cadencia` (para o `Pintor`: ritmo do `fpsAlvo` + "quadro igual não
  invalida"), `JsonMini` (o `:retrato` não tem kotlinx.serialization), `Camada`/`Recorte`;
  `Manifesto` manteve `versao`/`arquivos` (= `sha256`) e ganhou `lado`, `base`, `camadas`, `olhos`,
  `bocas` e `Manifesto.ler()`/`caminhoSeguro()` (recusa `..`, `/`, `\`, `:`). Noite = 23h–7h da
  spec/design (o HUD usa `NIGHT_HOURS = (22, 7)`). Fora do MVP (não portado): olhar/sacada/reações/
  `shapes`/repouso; o `rng` só sorteia a piscada. Sem `[states.idle]` no TOML, `IDLE` usa B1/C1.
  `scripts/retrato_sequencia.py` lê as constantes com `ast` e replica as funções puras (sem Qt).
- **A1.1**: CA-M4, CA-M25 (parte `Cofre` + interceptor) e CA-M39 verdes em `:rede:test` (14 testes JVM).
  Fora do *Escreve* (dentro de `android/rede/**`): `rede/build.gradle.kts` liga `testFixtures { enable
  = true }` + `testFixturesApi(mockwebserver3, okhttp)` (consumidores: `testImplementation(testFixtures(
  project(":rede")))`). `AyanamiFalsa`/`RelogioFalso` em `rede.teste`; `fun interface Relogio` foi para
  `Modelos.kt`. Contratos novos sem mudar assinatura: `Cofre.doAparelho(context)` + `CofreArquivo(arquivo,
  chave)` (chave injetada; o teste usa AES JVM em vez de Robolectric — o Keystore não roda no
  Robolectric e o android-all não está no cache offline), `ApiAyanami(cofre, cliente, PoliticaHost, io)`
  com `avisos: SharedFlow<AvisoSessao>` (`IrParaParear` no 401), `cabecalhos()` e `http` (o ExoPlayer
  usa o mesmo cliente com a guarda), `JsonAyanami`, `ErroAyanami.frase(status, codigo)`. `/saude` 503
  devolve `Saude(ok=false)`; `casaAcao` 202 → `AcaoResultado(ok=false, precisaConfirmar, confirma)`;
  `assinarPush` manda `tipo: "unifiedpush"`; `servidor()` = `GET /v1/servidor`. Falha de I/O vira
  `SemConexao(AYANAMI_FORA)` sempre: a A1.2 (`Diagnostico`) refina SEM_REDE/SEM_TAILSCALE. A varredura
  de log do CA-M25 depende do CA-M18 (ainda não existe). Downloads sem `If-Range` (sem ETag
  guardado): `206` anexa, `200` reescreve.

- **A2.2**: CA-M12 (parte `RetratoCache`) e CA-M13 (parte invalidação) verdes (`:retrato:test`, 27
  testes). O `:retrato` não depende do `:rede` (`build.gradle.kts` fora do *Escreve*): o cache fala com a
  porta `OrigemRetrato` (`versao(): VersaoRemota?`, `baixarPacote(lado, destino, aPartirDe)`,
  `baixarModelos(destino)`) em `retrato/android/RetratoCache.kt`; o `:app` (A4.x) adapta o
  `ClienteAyanami` (`RetratoVersao.pacotes` tem chave texto → `Int`). Teste com Ayanami falsa em memória
  (não a `AyanamiFalsa` do `:rede`). Ponteiro = arquivo `retrato/atual` (e `modelos/atual`) com escrita
  atômica, não DataStore (o `:retrato` não tem DataStore). `RetratoCache(raiz = noBackupFilesDir, origem,
  redeMedida, io)`; a tela põe `alturaUtilPx`; 4G sem `permitirMovel` → não baixa, devolve ATUAL/SEM_ARTE e
  põe os bytes em `perguntaMovel` (frase em `RetratoCache.fraseMovel`); o "sim" chama `atualizar(true)`.
  Modelos: `atualizarModelos(permitirMovel)`/`modelosAtuais()` (pasta `modelos/<sha>/`, confere
  `modelos.json`; sem `Range`). Corte de rede guarda `tmp.zip` + `tmp.alvo` (versão+sha) e retoma; alvo
  diferente recomeça do zero. Zip: recusa `..`/absoluto/`\`/`:`/repetido e > 256 MiB extraídos.
  `Pintor(pacote, animador, estado, nivel, modifier)` (Compose, sem teste visual: sem Robolectric no cache
  offline); o laço está no `MotorQuadros` (puro, testado). Silhueta rosa sem rótulo (o rótulo é da tela A).
  `ImageDecoder` sem `setTargetSize` (o pacote já vem no lado da tela).

- **A1.2**: CA-M17 e CA-M7 (parte `classificar`) verdes em `:rede:test` (+21 testes JVM: `ParserSseTest`,
  `SseClienteTest`, `ConectividadeTest`). Contratos: `Diagnostico` (objeto puro: `classificar(rede, vpn,
  dns, saude)`, `refinar(erro, atual)` troca o `SemConexao(AYANAMI_FORA)` da `ApiAyanami` por
  SEM_REDE/SEM_TAILSCALE, `faixa(c)` com os textos da §3.3); `Conectividade(sondas, cliente, host,
  dormir)` com `estado: StateFlow<Conexao>`, `verificar()`, `vigiar()` (30 s; quem coleta cancela ao
  sair da tela A), `registrar(cm, escopo)` (`registerDefaultNetworkCallback`), `refinar(erro)`,
  `Conectividade.classificar` e `doAparelho(context, cliente, cofre)`; `interface Sondas` +
  `SondasAndroid` (`allNetworks`: VALIDATED/`TRANSPORT_VPN`; DNS 4 s). Sem rede/VPN/DNS nem chama o
  `/saude`. `SseCliente(http, url, cabecalhos, dormir, vigiaMs, io)` + `SseCliente.daApi(api, cofre)`:
  OkHttp puro + `ParserSse` (o `okhttp-sse` do `build.gradle.kts` ficou sem uso); vigia = read timeout
  45 s; `ping` não é emitido; `retry:` lido mas ignorado (vale a escada 1→30 s, zerada depois de uma
  conexão que entregou alguma linha); 401 encerra o fluxo com `NaoAutorizado` **sem** apagar o cofre
  (a próxima chamada da `ApiAyanami` apaga e emite `IrParaParear`). A parte `FilaTexto` do CA-M7 é de
  quem dona a fila (A4.x).

- **A3.2**: `:voz:test` verde (39 testes; 20 novos: `AmplitudeProcessorTest` 5 — PCM intacto, RMS em dB
  piso −50/pico móvel 1,5 s, atraso pela posição —, `PipelineVozRealTest` 7 = CA-M19 parte "microfone só
  nos 3 casos" com `Microfone` falso contando aberturas, `JanelaWakeTest` 3, `CodificadorOpusTest` 4,
  `BipTest` 1). **Não rodei** `:voz:assembleRelease`/R8 (rodada: só `:voz:test`); o AAR do onnxruntime
  1.27.0 não traz `proguard.txt` e `voz/consumer-rules.pro` está vazio → falta `-keep class
  ai.onnxruntime.** { *; }` (JNI) no `consumer-rules.pro` (A0.2, fora do *Escreve*). **`csd-1`**: a doc
  do `MediaCodec` define `csd-1` = pre-skip em ns (u64 ordem nativa = LE) para o *decodificador*; o
  codificador C2 do AOSP (`C2SoftOpusEnc`) entrega a configuração num buffer `CODEC_CONFIG` com
  `AOPUSHDR`+u64+`OpusHead`, `AOPUSDLY`+8+ns, `AOPUSPRL`+8+ns — `CodificadorOpus.preSkipDaConfig` lê os
  dois (e `OpusHead` puro); a A3.1 (`preSkipDoCsd1`) vale para o `AOPUSDLY`. Conferir ao vivo no F.3.
  Amostras por pacote pelo TOC (RFC 6716), não fixas em 320. Bip: `ToneGenerator` não escolhe 880 Hz →
  seno num `AudioTrack` estático. Contratos novos (o `:app` monta): `Microfone` (`Gravador`),
  `CodificadorTurno` (`CodificadorOpus(serial)`), `SaidaFala`+`Ouvinte` (`Tocador(context, http:
  Call.Factory = ApiAyanami.http, escopo Main)`), `Bipe`, `RedesWake`/`JanelaWake` (núcleo puro do
  `WakeWordOnnx`; `WakeWordOnnx.abrir(dir)` = `null` sem os 3 `.onnx`); `PipelineVozReal(microfone,
  saida, bip, novoCodificador, detector: () -> DetectorWake?, escopo, io, relogio)` + `semModelos` +
  `liberar()`. Semântica: `FimDeFala` = silêncio/15 s (orquestrador manda `Soltar`), `Cancelado` = 5 s
  sem fala ou codificador indisponível; `soltar`/`cancelar` do app não geram evento; `pararFala` não
  emite `AudioAcabou`; depois do `WakeDetectado` os blocos ficam guardados até 2 s esperando
  `gravarTurno(WAKE)` (senão o microfone solta). A `rota` de `gravarTurno` é ignorada (A3.3 liga o
  fone antes). Atraso de saída = posição do ExoPlayer (que já usa `AudioTrack.getTimestamp`), PTS
  contado do `flush` (item único, sem busca). `JanelaWake`: buffer de embeddings começa em zeros (o
  openWakeWord usa ruído aleatório) — irrelevante com aquecimento de 5 pedaços e patience 3.

- **M1.3** (fora do *Escreve*, necessários para o "Pronto"): `ayanami/api/limites.py` ganhou
  `"/v1/retrato": 200 * MIB` em `CORPO_POR_ROTA` (sem isso o `LimiteCorpo` corta em 256 KiB);
  `tests/ayanami/test_fila.py` e `tests/ayanami/test_embeddings.py` contam 18/19 tarefas e a linha
  `retrato.gerar` na tabela. Pendências: (1) a imagem da Ayanami não tem `zstandard` (só vem pelo
  `langsmith` no venv do PC) nem o binário `zstd`; `ayanami/retrato.py` tenta `zstandard` e cai no
  `zstd -dc` — falta pôr um dos dois no extra `ayanami` (`pyproject.toml`) ou no `apt` do
  `Dockerfile` antes do F (Pillow com WebP: ok). (2) Sem `EventoTipo` próprio, a falha do job grava
  `BACKUP_FALHOU` com título "Retrato falhou" (push `operacao`); um `retrato_falhou` pede
  `magi/elo/mensagens.py` + `push.py`. (3) `GET /v1/retrato/versao` dá `404` também enquanto a 1ª
  versão gera (o `409 gerando` fica no `pacote`/`modelos`). O restic só sobe `entrada/pc/<data>` e
  `entrada/ayanami/<data>`: `/dados/retrato` fica fora do backup, como a spec pede.
- **A6.1**: CA-M20, CA-M21 e CA-M22 verdes em JVM puro (`:app:testDebugUnitTest --tests '*push*'`, 14
  testes): o `android-all` do Robolectric e o `work-testing` não estão no cache offline, então o
  CA-M21 roda no núcleo `RoteadorPush` (payload → `Aviso`, `Notificador` falso, LRU) e o CA-M22 na
  decisão `RecaidaAvisos.ajustar` + o `PeriodicWorkRequest` real (30 min, `CONNECTED`), sem
  `WorkManagerTestInitHelper`. Vetores em `app/src/test/resources/webpush/` (`rfc8291.json`, conferido
  pelo script com `cryptography`; `pywebpush.json`, par falso derivado de rótulo público). Para a A4.x
  (fora do *Escreve*): chamar `Push.iniciar(ctx)` depois de pareado (registra no distribuidor ou agenda
  a recaída) e pôr `Push.cofre`/`Push.api` com as instâncias do `Grafo` (sem isso o push monta
  `Cofre.doAparelho` + `ApiAyanami` próprios); o toque na notificação abre a `MainActivity` com
  `Push.EXTRA_URL` (a `RotaDeUrl` lê dali); o SSE deve chamar `DedupeAvisos.global.marcar(id)` para o
  dedupe push×SSE. O `ClienteAyanami` não tem `desassinarPush`: o `onUnregistered` faz o `DELETE
  /v1/push/assinar` pelo `ApiAyanami.http` + `cabecalhos()` (vale pôr o verbo no contrato). O
  connector 3.x também gera chaves próprias e entrega `decrypted=true` só se a mensagem for para elas;
  o app assina com as suas (spec §6) e decifra quando `decrypted=false`. `urgencia` (DSP9) vai no
  cabeçalho `Urgency`; extras do payload são ignorados. `ChavesPush` guarda `d.p256dh.auth` (base64url)
  no `Cofre` sob `push_privada`. Recaída: 1ª execução só grava a marca (não despeja o histórico).

- **A5.1**: CA-M23 e CA-M24 verdes em JVM (`:rede:test`, `AtualizadorTest` 8 testes; `:rede` todo 43) +
  `:app:testDebugUnitTest` `UpdateAppTest` 5. Sem Robolectric (sem `android-all` no cache offline): o
  CA-M24 roda no `AtualizadorReal(cliente, dir, plataforma: PlataformaApk, instalacao: PortaInstalacao,
  dormindo: Flow<Boolean>, log)` (`:rede`) com `AyanamiFalsa` e disco temporário. Contrato:
  `VerificaApk.confere` ganhou o 7º parâmetro `versionCodeApk: Long` com padrão `v.versionCode` (o
  VERSAO precisa do lido do arquivo; a chamada da spec §2 continua valendo, spec não editada); ordem
  SHA → PACOTE → CERT → VERSAO; hex aceita maiúsculas e `AB:CD`. Novos em `Atualizador.kt`: `InfoApk`,
  `PlataformaApk`, `PortaInstalacao`, `ApkRecusado(motivo)` (log `update_recusado:<motivo>`) e
  `AtualizadorReal.bloqueio: StateFlow<Boolean>`; versão recusada fica em `cacheDir/update/recusada` e só
  a próxima é tentada; corte de rede retoma por `Range` até 3 vezes. `:app/update/`: `PlataformaPm`
  (`signingInfo.apkContentsSigners`, recaída `GET_SIGNATURES`), `Instalador` (sessão `MODE_FULL_INSTALL`,
  receptor **dinâmico** `RECEIVER_NOT_EXPORTED` — manifesto intocado —, `PENDING_USER_ACTION` →
  notificação no canal `update` dos `Canais` da A6.1), `PermissaoInstalar` (PODE/PEDIR/RECUSADA, "já
  pedi" em SharedPreferences `update`, `EXPLICACAO`/`FAIXA_AJUSTES`), `TrabalhoVersao` (6 h `CONNECTED`
  `agendar`/`agora`) e `UpdateApp` (`estado: StateFlow<EstadoUpdate>`, `ciclo`, `atualizador(ctx)` com
  `ApiAyanami` própria). **Para a A4.x** (fora do *Escreve*): chamar `TrabalhoVersao.agendar(this)` no
  `App.onCreate` e `TrabalhoVersao.agora(ctx)` ao abrir e em "Procurar atualização"; levar
  `UpdateApp.atualizador(ctx).bloqueio` ao `UiEstado.bloqueioUpdate`; mostrar o pedido/faixa de
  `PermissaoInstalar`; trocar a `ApiAyanami` do `UpdateApp` pela do `Grafo`. Instalação real só no F.1.

- **A4.1**: CA-M3 e CA-M18 verdes em `:app:testDebugUnitTest` (`MaquinaCondessaTest` 10, tabela de 23
  transições; `OrquestradorTest` 19). **CA-M18 em JVM puro**, não Robolectric nem `AyanamiFalsa`: o
  android-all não está no cache offline e o `:app` não tem `testFixtures(project(":rede"))`
  (`app/build.gradle.kts`, fora do *Escreve*). Usa `ClienteAyanami`/`FonteEventos`/`PipelineVoz` falsos; o
  multipart `audio/ogg` segue coberto no `ApiAyanamiTest`, e a varredura do CA-M25 é sobre o `AnelMedicoes`.
  **Contrato:** `Evento` ganhou `MudouConexao(conexao)` e `Bloqueio(ligado)` (sem eles nada liga `conexao` e
  `bloqueioUpdate` pela "única porta"); spec §2 não editada (fora do *Escreve*). **Para ligar (A4.2,
  `Grafo` fora do *Escreve*):** `Orquestrador(maquina, voz, cliente, fonte, medicoes, escopo, cabecalhos,
  vozEmTexto, rota, refinar, relogio, tiqueMs)` com `escopo` em `Dispatchers.Main.immediate`; chamar
  `iniciar()`, `aoVisivel()`/`aoFundo()`, `acordar`/`soltar`/`cancelar`/`enviarTexto` (`false` = vai à
  `FilaTexto`); levar `Conectividade.estado` e `Atualizador.bloqueio` à máquina; `outros` entrega `confirma`,
  `estado` e `evento` sem repetidos; `voz.ligarEscuta` e `nivelSaida` ficam com a tela. **Decisões:** `Soltar`
  sai quando `gravarTurno` devolve (< 400 ms vira `Cancelar` sem passar por `PENSANDO`); `t_soltar` é a hora
  do `soltar()`/`FimDeFala`. Áudio: modo PC pede no 1º `turno.texto` (ou no fim, se `ok`); nuvem só no fim com
  `audio=true`. `Evento.Fim.audio` = "o player foi chamado". `turno.*` antes do `202` fica guardado e é
  reprocessado. `erro` do `TurnoFim` é código e não vai à tela: sem texto, legenda "Ela não respondeu". Com
  `Fim` visto e áudio que não começa, `PENSANDO` dorme aos 50 s do `Aceito` guardando a legenda. Sem `Fim`,
  os 50 s valem também em `FALANDO` (para o player). `AnelMedicoes` é só em memória (zera com o processo);
  `linhas()` e `percentis(marco)` em ms desde `t_soltar` para a tela Diagnóstico.

- **A3.3**: CA-M19 verde em JVM, **sem Robolectric** (`android-all` fora do cache offline, como A5.1/A6.1):
  `SessaoMidiaTest` 11 no núcleo `ControleSessao` (botão + prazo de 10 min), `RotaAudioTest` 9 com
  `PlataformaRota` falsa, `AcaoInicialTest` 6 (decisão + manifesto mesclado). A cola Android (serviço,
  callback, `Intent`, `AudioManager`, receptor do SCO, flags de bloqueio) **só compila, nunca rodou**:
  conferir no F. Pendências:
  (1) **Permissão, decisão do Pedro:** `MODIFY_AUDIO_SETTINGS` não está no R10.5/CA-M2 e, de memória do
  `AudioService` (os stubs do SDK não dizem; não confirmei), `startBluetoothSco` e `setSpeakerphoneOn`
  a exigem e, sem ela, retornam sem fazer nada. Efeito na API 29–30: o SCO estoura os 2 s e o turno fica
  no microfone do aparelho. Manifesto e CA-M2 ficam fora do *Escreve*; vale conferir também o
  `setCommunicationDevice` no F.
  (2) **Desvio da spec §5.4:** em vez de `ForwardingPlayer` do `Tocador` (o `ExoPlayer` é privado e o
  `Tocador.kt` está fora do *Escreve*), a sessão usa o `PlayerSessao` (`SimpleBasePlayer`), que só espelha
  `FALANDO` ao sistema; spec não editada. O Android entrega o botão à última sessão que tocou: antes da
  1ª fala do processo o botão pode não chegar (conferir no F).
  (3) **Sempre alto-falante com A2DP:** `setCommunicationDevice(alto-falante)` vale para comunicação; a
  fala em `USAGE_ASSISTANT` pode seguir no fone. Falta `ExoPlayer.setPreferredAudioDevice` no `Tocador`.
  Também sem `audio.mode = MODE_IN_COMMUNICATION` (a spec não pede): conferir no F se o SCO roteia o
  `AudioRecord` e a fala sem ele.
  (4) **Botão com o app em segundo plano:** nos 10 min depois de fechar, `Acordar(BOTAO_BT)` chega, mas
  o Android 14+ pode entregar silêncio ao `AudioRecord` sem FGS `microphone` (o `EscutaService` está
  desligado): decidir no F entre abrir a Activity ou ignorar.
  **Para a A4.x** (fora do *Escreve*): `SessaoMidia.controle.porta = PortaBotao` (`acordar` → `tratar(Acordar)`,
  `pararFala` → `PipelineVoz.pararFala`); `controle.marcarFalando(estado == FALANDO)` a cada mudança;
  `SessaoMidia.abrir(ctx)` em `ON_START` e `SessaoMidia.fechar()` em `ON_STOP`; `RotaAudio(ctx).ligar()`
  antes do `gravarTurno` (passa o resultado) e `soltar()` depois da fala, com `ajuste` vindo de
  `saida_audio`; a tela observa `MainActivity.acaoInicial` → `Acordar(VOICE_COMMAND)` +
  `consumirAcaoInicial()`. Sair de cena (`onStop`) desliga `setShowWhenLocked`/`setTurnScreenOn`, para o
  app não ficar exposto sobre o bloqueio.

- **A4.2**: CA-M7 (fila) verde; **CA-M5 e CA-M6 só na parte JVM, sem Compose UI test** (`android-all` fora do
  cache offline): `ModeloTelaATest` 13 (rótulos 4×3, faixas pela `MaquinaCondessa` real, botões ≥ 48 dp por
  tabela, gesto, onda, idle), `ControleTelaATest` 21 (fila, rota, escuta, conexão, bloqueio). **Só compila,
  nunca rodou:** todo o Compose (`TelaA`, `TelaAConectada`, `Navegacao`, paisagem, legenda com fonte 1,3×), o
  `Intent` do Tailscale (`startActivity` no pacote; teste só confere a constante), o gesto no `pointerInput`
  e toda a montagem real do `Grafo`. **Fora do *Escreve* (autorizado):** `Grafo.kt` (monta tudo; `ligar()`
  liga `PortaBotao` e `saida_audio`; `Push.cofre/api`; DataStore `prefs` é `internal` aqui) e `App.kt`
  (`TrabalhoVersao.agendar`). **Decisões:** `ControleTelaA` vive no `Grafo` (o botão do fone chega sem tela);
  `RotaAudio.ligar` é `suspend` e o `rota` do `Orquestrador` não: a rota sobe antes do `acordar` e o wake
  (que o `Orquestrador` trata sozinho) a sobe com o turno aberto, então **o 1º trecho de um turno por wake sai
  no microfone do aparelho**. `/saude` vem de um decorador `SaudeVista` sobre o cliente (R3.4); fora de turno ele
  manda no topo. Voz fora com `Conexao != OK`: o motivo vai à dica da base. `RECORD_AUDIO` é pedido aqui (ninguém
  pedia). Gaveta mínima (`Navegacao.kt`) para as rotas ficarem alcançáveis. Pendências:
  (1) **Botão BT com o app fechado não recebe resposta:** o `Orquestrador` só abre o SSE entre `aoVisivel`
  e `aoFundo`, então o turno aberto pelo fone em segundo plano estoura os 50 s ("Ela não respondeu"). Soma à
  pendência (4) da A3.3; decidir no F.
  (2) **Fila:** item drenado cujo `POST` falha não volta à fila (o `Orquestrador` já devolveu `true` e a
  frase vai à legenda). Só em memória: some com o processo.
  (3) **A4.3:** `Orquestrador.outros` (`confirma`) sem ninguém ouvindo; `noticias` da pílula fixo em 0;
  `Gaveta` e stubs; `RotaDeUrl` e o `EXTRA_URL` do push.
  (4) **A4.4:** ao parear, chamar `grafo.controle.aoVisivel()` (com a tela aberta sem token, SSE e `/saude` não
  sobem) e navegar para `telaA`; `saida_audio` lido como `alto_falante`/`auto` (a spec só diz `auto`: gravar
  `alto_falante`); `RetratoCache.perguntaMovel` e "Baixar a arte" sem tela; pedido/faixa de `PermissaoInstalar`
  (o botão "Atualizar" só chama `TrabalhoVersao.agora`).
  (5) **A5.1:** `UpdateApp` segue com `ApiAyanami` própria (não é preciso para o bloqueio, troca em
  `TrabalhoVersao.kt`). `Tocador` e `WakeWordOnnx.abrir` sobem na thread principal (ExoPlayer ao montar o
  `Grafo`; sessões ONNX no `ligarEscuta`): medir no F.
  (6) **Lint, CI vermelho:** `:app:lintDebug` falha só em `update/Instalador.kt:39` (`setRequestUpdateOwnership`
  pede `ENFORCE_UPDATE_OWNERSHIP`), da A5.1 e anterior a esta tarefa; `android.yml` roda `lintDebug`, então o
  CI do APK cai aí até alguém resolver (fora do *Escreve*). Resolvido em 2026-12-22: a chamada saiu. Sem erro de lint nos arquivos desta tarefa.

- **A4.3**: CA-M8 e CA-M9 verdes em JVM puro, **sem Compose UI test** (`android-all` fora do cache offline):
  `ControleTvTest` 11 (CA-M8 com Ayanami falsa que conta `casaAcao`; teclas de volume; vol ± a 200 ms em tempo
  virtual), `RotaDeUrlTest` 5 (CA-M9), `ControleConfirmaTest` 7, `ControleNoticiasTest` 3, `ControleTarefasTest` 4,
  `ControleServidorTest` 2. **Só compila, nunca rodou:** todo o Compose (`GavetaCondessa`, `TelaTv`, `TelaNoticias`,
  `TelaTarefas`/`TelaTarefa`, `TelaServidor`, `TelaConfirma`, `Moldura`), o `onPreviewKeyEvent` das teclas de volume
  (a `TelaTv` pede foco; conferir no F se o volume chega ao Compose antes do `AudioManager`), o segurar no
  `pointerInput` e o `OuvirDestinos` (SSE `confirma`/`estado` pelo `Orquestrador.outros`; `Push.EXTRA_URL` lido do
  `intent` e do `addOnNewIntentListener`, sem mexer na `MainActivity`). `Navegacao.kt`: só as linhas da A4.3 (sai a
  linha dos stubs A4.3 e a `Gaveta` privada; entram `TelasGaveta`, `telasDaGaveta`, `OuvirDestinos`).
  **Decisões:** controles das telas em `TelasGaveta`, lembrado na raiz (não no `Grafo`, fora do *Escreve*); a TV
  segue os botões do PWA (`ayanami/pwa/telas/tv.js`: `tv.channel`/`tv.key`/`tv.text` por `args`, desligar manda
  `confirmed=true` só no 2º toque, outro botão no meio desarma), `tv` = id; "Recusar" no cartão manda
  `{"resposta":false}`; o push manda `/app/#/feed` (não `#/noticias`): o `RotaDeUrl` aceita os dois; última
  visita do feed em `filesDir/cache/feed-visita.txt` (a §8.2 não tem chave para ela). Pendências (fora do
  *Escreve*):
  (1) **Pílula "Notícias · N"** segue em 0: `TelaAConectada` não passa `noticias`. Ligar com
  `TelasGaveta.noticias.contarNovos()` ao abrir (precisa de um `StateFlow` no `Grafo` ou de `TelasGaveta` lá).
  (2) **Pílula "TV da sala"** não usa a pref `tv_padrao` (o `Grafo.tvs` é só nomes) e a `TelaTv` também não a
  recebe (`carregar(tvPadrao)` aceita; o `Grafo` guarda o DataStore `internal` sem expor `tv_padrao`).
  (3) **Detalhe da tarefa** vem da lista: o `ClienteAyanami` não tem `GET /v1/tarefas/{id}` (`:rede`).
  (4) **`/saude` sem `ultimo_backup`**: o `Saude` do `:rede` não tem o campo, então a tela Servidor mostra fila,
  online e `ok`, sem o último backup do R5.4.
  (5) **Confirma aberto pelo push** só tem o id: sem a descrição (o SSE não estava aberto), o cartão diz
  "A Condessa pede a sua confirmação." até alguém guardar a descrição do aviso.

- **A4.4**: CA-M26 verde em JVM puro (`HistoricoTest` 5, relógio e fuso falsos); parear testado **na lógica, sem
  Compose UI test** (`android-all` fora do cache offline): `ControleParearTest` 5 sobre a `ApiAyanami` real com
  interceptor no lugar da rede e `Cofre` em memória (código errado → "Código errado ou expirado.", código limpo,
  sem token; sucesso → token e base no cofre falso; campos inválidos e host fora do tailnet não chamam a rede;
  401 apaga o token e emite `IrParaParear`); `ControleAjustesTest` 9 (tabela §8.2, sincroniza só as 5 chaves,
  falha de rede fica `pendente` e vai junto na próxima mudança, silêncio `HH:MM-HH:MM` ou vazio, sair vai a
  Parear mesmo com a Ayanami fora, 7 toques com ≤ 1 s entre eles, linha de versão, Diagnóstico p50/p90).
  `:app:testDebugUnitTest` 110 verde numa cópia com HEAD + esta tarefa (no working tree compartilhado o `:app`
  não compilava por causa do `ui/tv/TelaTv.kt` da A4.3 em andamento: `FlowRow` sem resolver). **Só compila,
  nunca rodou:** `TelaAjustesConectada`, `TelaParear(Conectada)`, `TelaDiagnostico`, `LojaDataStore`,
  `TrabalhoMeiaNoite` (periódico de 24 h a partir da meia-noite + 1 min, `KEEP`) e a ligação no `Grafo`.
  **Fora do *Escreve* (autorizado, só as minhas linhas):** `Grafo.kt` (`medicoes` exposto e passado ao
  `Orquestrador`; `historico` que limpa ao montar e agenda o `TrabalhoMeiaNoite`; `ligar()` acompanha a
  `maquina.estado` em `Dispatchers.IO`; `perguntaMovel`; `baixarArte()`) e `Navegacao.kt` (as 3 rotas da A4.4
  no lugar dos stubs; `stubs` virou `mapOf<String, String>(` porque, com a A4.3 tirando a linha dela, o mapa
  vazio não infere tipo). Commit por índice temporário (o `Navegacao.kt` tem hunks da A4.3 no working tree).
  **Decisões:** histórico = fala do Pedro quando aparece nova + legenda dela quando volta a `DORMINDO` (entra
  também "Ela não respondeu…"); só gravado, sem tela de leitura (R3.7 não pede). Ao parear:
  `controle.aoVisivel()`, `TrabalhoVersao.agora` e `telaA` limpando a pilha; ao sair: `aoFundo()` e Parear.
  `saida_audio` grava `auto`/`alto_falante`. Base pareada fica no `Cofre` (§8.1, como a A1.1 fez), não no
  DataStore; o `nome` vai ao DataStore no pareamento e nos Ajustes é só leitura ("muda ao parear de novo").
  "Escuta em segundo plano" (L) aparece desligada. Pendências:
  (1) **"Baixar a arte de novo"** chama `RetratoCache.atualizar(permitirMovel = true)` + modelos: baixa se há
  versão nova (também pelo 4G), mas não força baixar de novo a mesma versão (`RetratoCache` fora do *Escreve*);
  a `perguntaMovel` só aparece como frase nos Ajustes, sem faixa na tela A.
  (2) **Preferências pendentes** só em memória: se o processo morrer antes do reenvio, a Ayanami fica com o
  valor antigo até a próxima mudança. Não há `GET` de preferências para puxar o que está na Ayanami.
  (3) A 1ª linha de versão nos Ajustes mostra `PermissaoInstalar.FAIXA_AJUSTES` + "Permitir instalar"
  (`marcarPedido` e `intentAjustes`); o `UpdateApp` segue com `ApiAyanami` própria (pendência (5) da A4.2).

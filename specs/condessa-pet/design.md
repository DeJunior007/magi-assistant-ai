# Design — Condessa pet

Implementa [requirements.md](requirements.md). Contratos e números em [spec.md](spec.md) ("spec §n").

## 1. O que se aproveita

| Já existe | Uso no pet |
| --- | --- |
| `hud/hud_bridge.py` (`HudBridge`: `stateChanged`, `mouth`, `speech`, `mood`, `turnTag`, `connectedChanged`) | O host do PC é mais um cliente do socket, como o overlay. |
| `hud/wired/overlay.py`: `decidir_lugar`, `jogo_aberto`, `hud_aberto`, `snapshot_leve`, `DETECTORES_OVERLAY`, `Gestos` | Lugar (HUD/jogo), reações a 1 Hz, clique × arraste. Só leitura/import. |
| `hud/wired/reacoes/contratos.py` (`Passo`: `eyes`, `mouth`, `look`, `efeitos`, `corpo`) | Reações viram mensagens `reacao` para a página; o `pet.toml` traduz IDs. |
| `hud/wired/portrait.py`: `MOUTH_LEVELS` (0,18/0,72), `MOUTH_HOLD` 70 ms, `SHAPES_DEFAULT`, piscada | Mesmos números no `rosto.js` (cópia com teste de igualdade, spec §6). |
| `hud/condessa_overlay.py` (processo próprio, trava, menu, `Reactor` a 1 Hz) | Molde do `hud/condessa_pet.py`; o pet **não** importa a janela do overlay. |
| Ayanami `/v1/retrato*` (M1.3) e `magi/elo/retrato.py` (M1.4) | Ganha a pasta `pet/` e o `pet.zip` (§6). |
| Android `:retrato` (`RetratoCache`, `Pintor`, `Animador`), `AmplitudeProcessor` (A3.2) | `PetCache` reaproveita o fluxo do cache; nível de saída alimenta a boca. |
| `spikes/condessa-pet/` (`pet_spike.py`, `web/index.html`, `baixar.sh`; three 0.169.0 + three-vrm 3.1.0 baixados com sha256) | Base da janela (QML) e da página; `baixar.sh` vira o vendor da página. |

## 2. Arquitetura

```
             socket hud.sock                         QWebChannel "ponte"
magi-core ──────────────▶ hud/condessa_pet.py ◀────────────────────────▶ hud/pet/web/index.html
 (estado, mouth,          (host PC: HudBridge,     JSON spec §2            ├─ motor.js   (three-vrm, mixer, fps, canvas)
  speech, mood)            Reactor 1 Hz, jogo,                              ├─ cerebro.js (postura/lugar)   ┐ puros,
                           música, config, janela)                          ├─ rosto.js   (expressões/boca)  │ node --test
                                   │ setMask(região)                        ├─ roupa.js   (regras de troca)  ┘
                                   ▼                                        └─ ponte.js   (Qt | Android | dev)
                        JanelaLayerShell (QML org.kde.layershell, /usr/bin/python3; plano B: janela Qt)
Android tela A ── WebView (assets = hud/pet/web) ── PontePetAndroid (addJavascriptInterface + evaluateJavascript)
modelo: ~/.local/share/magi/condessa-pet/pacote/{condessa.vrm, clipes/*.vrma, pet.toml, efeitos/*.png}
```

**Uma base de animação para os três** (PC, celular, TV): toda a lógica de pet mora na página em JS
puro; os hosts só mandam eventos e aplicam o que a página pede (região de entrada, menu, reação ao
clique). O `pet.toml` chega à página já em JSON (o host converte; a página não lê TOML).

## 3. Janela no PC — *layer-shell* (D12, pelo spike)

O spike (`spikes/condessa-pet/RESULTADO.md`, commit 2e71b4c) mediu e fixou:

- **Janela:** `Window` QML com `org.kde.layershell` (`layer: LayerOverlay`, âncoras nas 4 bordas,
  `keyboardInteractivity: None`, `activateOnShow: false`, `scope: "condessa-pet"`, `color: "transparent"`,
  `flags: Frameless | WindowDoesNotAcceptFocus`) com um `WebEngineView` QtQuick de fundo transparente.
  Sem foco, fora da barra de tarefas, **por cima de tela cheia** (camada *overlay*), sem regra do KWin
  nem D-Bus. `exclusionZone`: o spike usou `-1` (monitor inteiro); o pet usa **`0`** para a superfície
  ser a área útil e o rodapé cair em cima do painel **[a H2 confere; não funcionando, volta a `-1` e o
  rodapé vem de `rodape_px` na config]**.
- **Processo próprio no `/usr/bin/python3`** (PySide6 6.11.2 do sistema = Qt do sistema). O PySide6 do
  `uv` (pip) **não** carrega o layer-shell (`Qt_6.11_PRIVATE_API`). Logo o host importa só stdlib,
  PySide6 e módulos do `hud/` sem dependências do `.venv` (`hud_bridge`, `wired.overlay`,
  `wired.reacoes.*`); a H1 confere cada import no Python do sistema e anota em *Sobras* o que precisar
  de recaída. Fala com o `magi-core` pelo `hud.sock` (o mesmo `HudBridge` do overlay, `QLocalSocket`).
- **Página por HTTP local:** módulos ES por `file://` são bloqueados pelo Chromium; o host serve
  `hud/pet/web/` e o pacote do modelo por `http.server` em `127.0.0.1`, porta 0, só leitura, só essas duas
  raízes. `QtWebEngineQuick.initialize()` antes do `QGuiApplication`.
- **Região de entrada:** `rootObject.setMask(QRegion)` → `wl_surface.set_input_region`. **1×1 logo após
  carregar** (senão a superfície engole os cliques do monitor) e depois os retângulos que o JS manda a
  cada ~100 ms com folga de 6 px; até 4 retângulos (cabeça, tronco, pernas) em vez de uma caixa.
- **Monitor (D13: o secundário):** `escolher_tela(telas, primario, cfg.tela)` (pura) devolve o
  primeiro não primário (ou `cfg.tela` se ligada; um monitor só → o primário); `QWindow.setScreen(tela)`
  antes do `show()` com `LayerShell.Window.screenConfiguration: ScreenFromQWindow`. `screenAdded`/
  `screenRemoved` refazem a escolha (fecha e reabre a superfície). O spike não testou a escolha
  explícita (o compositor pôs no DP-1): a H2 confere no F.P1.
- **Desempenho (spike, superfície 2560×1440 com canvas do mesmo tamanho):** 60 fps = 23–29% de 1
  núcleo; 30 fps = 15%; ~565 MB PSS (quase tudo Chromium). Para cortar: o `<canvas>` WebGL tem o
  tamanho da caixa da pose (≈ 2× a altura do pet), movido por `transform` CSS; fps pelo cérebro (60
  movendo/falando, 30 parada, 15 jogo, 8 dormindo, 0 escondida = `WebEngineView.visible=false`).
  Superfície pequena movida por `margins` fica como otimização L (não medida).

**Plano B (documentado, não implementado no MVP):** janela comum `Frameless | StaysOnTop |
DoesNotAcceptFocus | Tool` com o mesmo `WebEngineView`; renderiza igual, mas o KWin escolhe monitor e
posição (precisaria de regra por `kwriteconfig6`, como o overlay O4.2) e não passa por cima de tela
cheia (modo jogo cairia no monitor oposto ou sumiria). Usar só se uma atualização do Fedora quebrar o
layer-shell no PySide6 do sistema.

Interface `JanelaPet` (spec §8.2): `mostrar(tela)`, `esconder()`, `aplicar_regiao(rects)`, `area()`,
`pagina()`. Só `JanelaLayerShell` no MVP; o resto do host não conhece o QML.

**Coexistência com o overlay:** `[pet] ligado` no `condessa-pet.toml`; com o pet ligado o overlay
não abre (trava compartilhada `$XDG_RUNTIME_DIR/magi/retrato-desktop.lock`), e vice-versa (RNF-P6).

## 4. Cérebro, rosto e roupa (JS puro)

- **`cerebro.js`**: máquina de lugares `CHAO` (em pé/andando no rodapé), `SENTADA`, `PENDURADA`,
  `DEITADA`, `ARRASTADA`, `CAINDO`, `CANTO_JOGO`, `DANCANDO`, `ESCONDIDA`. Entra: tempo, `rng`,
  eventos (`estado`, `jogo`, `musica`, `noite`, `ponteiro`, `area`). Sai: `{lugar, clipe, x, y,
  escala, olhar, fps}`. Física de queda simples (gravidade, 1 quique). Micro-ações sorteadas.
- **`rosto.js`**: estado/humor/reação → pesos de expressão; piscada; lip-sync (DP3 a: nível →
  abertura, sílaba → formato da banda, como o `shapes` do HUD); *saccades*; olhar para o ponteiro
  quando perto. Mapas vêm do `pet.toml`.
- **`roupa.js`**: contexto (hora, dormindo, jogo, data, escolha manual) → roupa; troca só em fronteira
  de contexto e nunca no meio de fala.
- **`motor.js`** aplica: `AnimationMixer` com *crossfade* 250 ms entre clipes; `vrm.expressionManager`;
  `vrm.lookAt`; `vrm.springBoneManager` (o balanço ao soltar vem de graça); visibilidade dos nós de
  roupa; efeitos D* como *sprites* presos à cabeça; projeta a caixa do modelo e manda `regiao` (≤ 10 Hz,
  só quando muda > 4 px).

## 5. Pipeline do modelo (Blender por script)

```
tools/condessa_pet/blender/        (scripts no repo; saídas fora do repo)
  comum.py           caminhos, Blender 5.2.3, add-on VRM, render padrão (câmeras, luz, fundo neutro)
  b1_base.py         baixa VRM-base (URL+sha), importa, chibi (cabeça ×, membros −), renders      [em curso]
  b2_cabelo.py       franja reta, trança lateral, maria-chiquinhas|solto, mechas azuis, presilhas
  b3_rosto.py        montar_olho.py (Pillow) → atlas; pálpebras/sobrancelhas/boca com blendshapes; dentinho
  b4_roupa_padrao.py capa curta, vestido, cinto, meias, botinhas
  b5_kigurumi.py     macacão, capuz (levantado/abaixado), orelhas, carinha, cordão+estrela, rabo, pés, mangas
  b6_montar.py       junta peças, pesos (data transfer), SpringBones/colliders, expressões VRM, lookAt, meta → .vrm + pet.toml
  b7_clipes.py       clipes por chaves nos ossos humanoides → .vrma; quadros-chave + vídeo
  render.py          renders e folha de contato (frente, 3/4, lado, costas, closes)
  verificar_vrm.py   lê o JSON do glTF (sem Blender) e confere o contrato da spec §4
~/.local/share/magi/condessa-pet/
  base/ pecas/<etapa>.blend  renders/<etapa>-v<n>/{*.png, folha.png, *.mp4}  pacote/{condessa.vrm, clipes/, pet.toml, efeitos/}
```

- **Peças em `.blend` próprios** (B2–B5 rodam em paralelo sem pisar um no outro); a B6 só faz *append*.
  Todas as peças usam o esqueleto da B1 (nomes humanoides fixos) e se encaixam pelos ossos.
- **Chibi por script:** escala dos ossos da cabeça e encurtamento de membros no *rest pose*, aplicando
  o *armature* às malhas. Malha com *shape keys* não aceita "aplicar modificador": o `comum.py` aplica
  forma por forma (técnica do SKkeeper) — risco R2.
- **Aprovação:** cada etapa grava `renders/<etapa>-v<n>/folha.png` e para. O Pedro responde no F:
  **aprova**, **ajusta** (o agente gera `v<n+1>` a partir do mesmo script) ou **volta aos conceitos**
  (ele gera conceito novo no GPT, atualiza `concepts/condessa-pet/README.md`, e a etapa reabre).
- **Texturas:** cores chapadas da paleta + *toon* MToon; o Pedro pode repintar no Krita os PNG em
  `pacote-src/texturas/` e a B6 reempacota sem remodelar.
- **Clipes:** chibi tem membros curtos e rígidos, então chaves por script em poucos ossos funcionam;
  animações prontas (Mixamo) quebram em proporção chibi e ficam fora. Andar/respirar podem ter camada
  procedural na página (balanço senoidal) por cima do clipe.

## 6. Pacote na Ayanami (decisão)

**`/v1/retrato` passa a levar o pet, de forma aditiva.** O tar do `magi-retrato` ganha `pet/`
(o `pacote/` acima). O job `retrato.gerar` valida e monta `pet.zip` (STORED; o `.vrm` já é binário
compacto) junto com os pacotes 2D, sem reprocessar o VRM. Rota nova `GET /v1/retrato/pet` (mesmo
escopo `retrato`, `ETag`/`Range`) e `/v1/retrato/versao` ganha `"pet":{"sha256","bytes"}|null`.
Motivos: uma só versão/ponteiro e um só comando no PC; o 2D segue como recaída e para o PWA; o motor
JS **não** viaja no pacote (vai no APK, é código), só a arte.

## 7. Android (ajuste ao `specs/condessa-celular/`, sem reescrevê-lo)

- Dependência: tela A pronta (**A4.2** de condessa-celular) e `RetratoCache` (A2.2).
- Ajuste: a área do retrato da tela A vira `RetratoArea`: `PetWebView` (Compose `AndroidView` com
  WebView transparente, `assets` = `hud/pet/web` copiado pelo Gradle) quando `PetCache.atual()` existe;
  senão o `Pintor` 2D (R5.2). `MaquinaCondessa` (A4.1) já dá o estado e o `AmplitudeProcessor` o nível.
- Ponte: `addJavascriptInterface(PontePetAndroid, "condessaHost")` + `evaluateJavascript("pet.receber(json)")`;
  arquivos do pacote servidos por `WebViewAssetLoader` (`https://appassets.androidplatform.net/pet/…`),
  sem `file://`. Modo `celular` no cérebro: sem andar, sem arrastar, sem dança (R5.3).
- O SDD do celular recebe só uma linha em *Sobras* (pela tarefa A1 daqui) apontando para este.

## 8. Testes

- JS puro: `node --test tests/pet/*.mjs` (relógio e `rng` injetados; mesmo padrão do PWA).
- Python: `tests/pet/` com Qt `offscreen`, `JanelaPet` falsa e página falsa (ponte em memória).
- Blender: `verificar_vrm.py` roda em pytest contra um `.glb` mínimo sintético; o modelo real só no F.
- Ao vivo (F): CPU/RAM, jogo em tela cheia, arrastar, celular.

## 9. Riscos

| # | Risco | Mitigação |
| --- | --- | --- |
| R1 | Qualidade do modelo por script (cabelo, roupa com cara de "primitivas") | Etapas pequenas com renders; voltar aos conceitos; retoque de textura pelo Pedro; base VRM boa. |
| R2 | Aplicar chibi em malha com *shape keys* | Aplicar por forma (SKkeeper) no `comum.py`; ou chibi só por escala de ossos no *pose* (fallback). |
| R3 | Add-on VRM no Blender 5.2.3 (versão nova) e export `.vrma` | B1 fixa a versão do add-on que funciona; sem VRMA → clipes em glTF de animação e conversão na página. |
| R4 | Licença do VRM-base | Só base com modificação permitida (VRM 1.0 `meta.modification`); registrada; arquivo fora do repo. |
| R5 | Clique físico através da máscara e escolha de monitor não testados no spike | H2 testa com o Pedro no F.P1; `exclusionZone` −1 de recaída; plano B. |
| R6 | Peso medido no spike: ~565 MB PSS e 15% de 1 núcleo a 30 fps | Canvas do tamanho da pose, fps por estado, `visible=false` escondida e em jogo competitivo; RNF-P1 no F.P1. |
| R7 | PySide6 do sistema × Qt do sistema após atualização | Processo próprio no Python do sistema; checagem na partida com mensagem clara; plano B. |
| R9 | Módulos do `hud/` que o host importa puxarem dependência do `.venv` | H1 importa no `/usr/bin/python3` em teste; recaída local para o que faltar. |
| R8 | Escopo de comportamentos sem fim | MVP travado em R2; resto vai para L. |

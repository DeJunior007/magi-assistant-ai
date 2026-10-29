# Spec — Condessa pet

Contratos, números e tabelas. Implementa [requirements.md](requirements.md) segundo o [design.md](design.md).
Escolhas que o design deixou abertas: **[DSCn]**. Critérios **CA-PET1…CA-PET32** no fim de cada seção;
rodam sem tela, sem Blender e sem celular (exceto os marcados **(F)**, que vão para a §12).

## Sumário

1. Arquivos · 2. Protocolo host ↔ página · 3. `pet.toml` · 4. Contrato do modelo VRM · 5. Cérebro ·
6. Rosto e voz · 7. Roupas · 8. Host PC e janela · 9. Pipeline Blender · 10. Pacote na Ayanami ·
11. Android · 12. Validação ao vivo

### Decisões desta spec

- **DSC1** A página fala JSON por uma única função de cada lado: `pet.receber(msg)` e `host.enviar(msg)`.
- **DSC2** Versões da página = as do spike: three **0.169.0**, `@pixiv/three-vrm` **3.1.0**,
  `@pixiv/three-vrm-animation` **3.1.0**, vendorizadas em `hud/pet/web/vendor/` (sem CDN, sem npm no build).
- **DSC3** Config do usuário em `~/.config/magi/condessa-pet.toml`; dados do modelo em
  `~/.local/share/magi/condessa-pet/pacote/` (`MAGI_PET_DIR` sobrescreve, para testes).
- **DSC4** Janela = *layer-shell* (D12, spike 2e71b4c), monitor = secundário (D13). Plano B (janela Qt
  comum) só documentado no design §3.
- **DSC5** Página e pacote servidos por `http.server` em `127.0.0.1:0` (ES modules não carregam por
  `file://`); o host passa a URL ao QML.

## 1. Arquivos

```
hud/pet/web/index.html, motor.js, cerebro.js, rosto.js, roupa.js, ponte.js, efeitos.js, vendor/*
hud/pet/__init__.py, config.py, ponte.py (tradução HUD → mensagens), janela.py (JanelaPet, escolher_tela, JanelaLayerShell), janela.qml, servidor.py (http 127.0.0.1:0), pacote.py
hud/condessa_pet.py                   # processo do pet (main)
tools/condessa_pet/blender/*.py       # §9 (b1_base.py e comum.py já existem pela B1)
docs/condessa-pet/base.md             # licença do VRM-base
tests/pet/*.mjs (node), tests/pet/test_*.py (pytest), tests/pet/fixtures/minimo.vrm (glb sintético ≤ 8 KB)
```

## 2. Protocolo host ↔ página

Host → página (`pet.receber`):

| `t` | Campos | Origem PC | Origem Android |
| --- | --- | --- | --- |
| `config` | `pet` (o `pet.toml` em JSON), `modo` `"desktop"\|"celular"`, `base` (URL do pacote), `semente` | partida | partida |
| `area` | `w`, `h`, `dpr`, `rodape` (px do fundo útil) | `JanelaPet.area()` | tamanho da view |
| `estado` | `v` ∈ `sleeping listening thinking speaking happy confused alert` | `stateChanged` | `MaquinaCondessa` |
| `boca` | `v` 0..1 | `mouth` | `AmplitudeProcessor` |
| `silaba` | `i` int ≥ 0 | `speech.i` | — |
| `humor` | `v` 0..4 | `mood` | — |
| `reacao` | `chave`, `passos:[{ms,eyes,mouth,look,efeitos,corpo}]` | `Reactor` (1 Hz) | — |
| `jogo` | `v` bool, `canto` `"inf_dir"\|"inf_esq"\|"sup_dir"\|"sup_esq"` | `decidir_lugar`/`jogo_aberto` | — |
| `musica` | `v` bool | `det_musica` | — |
| `relogio` | `hora` 0–23, `data` `"MM-DD"` | a cada minuto | a cada minuto |
| `roupa` | `v` id \| `null` (manual / volta ao automático) | menu | ajustes |
| `visivel` | `v` bool | `Lugar.visivel` | ciclo de vida |

Página → host (`host.enviar`):

| `t` | Campos | Uso |
| --- | --- | --- |
| `pronto` | `versao` (sha do modelo), `fps` | host para de mostrar "carregando" |
| `regiao` | `rects:[[x,y,w,h]]` em px lógicos (≤ 4, ≤ 10 Hz) | `JanelaPet.aplicar_regiao` |
| `clique` | `x`, `y`, `alto` bool | `Reactor.on_click` |
| `menu` | `x`, `y` | host abre o `QMenu` (Esconder 1 h, Roupa ▸, Overlay 2D, Sair) |
| `erro` | `codigo` `"sem_modelo"\|"webgl"\|"clipe"`, `detalhe` | log; `sem_modelo`/`webgl` → host cai no overlay 2D (R5.2/RNF-P6) |

Transporte: PC = `QWebChannel` com objeto `ponte` (`Signal paraPagina(str)`, `Slot daPagina(str)`);
Android = `condessaHost.enviar(str)` + `evaluateJavascript`; `ponte.js` detecta e, sem host, usa a
ponte de desenvolvimento (`?dev=1`, eventos por teclado). Mensagem inválida → ignorada com `console.warn`.

**Aceite.** **CA-PET1** `ponte.py`: sequência de sinais do `HudBridge` falso → mensagens exatas da tabela
(valores fora da faixa grampeados como `hud_bridge`). **CA-PET2** `ponte.js`: mensagem desconhecida ou
sem `t` não lança; `regiao` limitada a 10 Hz com relógio falso.

## 3. `pet.toml` (vai junto do modelo)

```toml
v = 1
modelo = "condessa.vrm"
altura_px = 240                     # altura em pé no desktop (escala 1)
[estados]                           # estado do HUD → expressões (peso 0..1) + clipe de corpo
sleeping  = { expr = { sono = 1.0 }, clipe = "dormir" }
listening = { expr = { atenta = 0.6 } }
thinking  = { expr = { pensando = 1.0 }, clipe = "pensar", olhar = "cima" }
speaking  = { expr = {}, clipe = "falar" }
happy     = { expr = { happy = 1.0 } }
confused  = { expr = { confusa = 1.0 } }
alert     = { expr = { surprised = 0.8 } }
[olhos]   # IDs do HUD (B*/F*) → expressão; ausente = ignora
B1 = {}  B13 = { pensando = 1.0 }  B14 = { sono = 1.0 }  B15 = { blink = 1.0 }
[bocas]   C1 = {}  C7 = { ou = 0.4 }
[efeitos] D1 = "suor"  D3 = "zz"  D6 = "notas"  D9 = "brilho"     # sprite em efeitos/<nome>.png
[clipes]  # nome lógico → arquivo; loop
idle = "clipes/idle.vrma"  andar = "clipes/andar.vrma"  sentar = "clipes/sentar.vrma"
pendurar = "clipes/pendurar.vrma"  arrastada = "clipes/arrastada.vrma"  cair = "clipes/cair.vrma"
pousar = "clipes/pousar.vrma"  deitar = "clipes/deitar.vrma"  dormir = "clipes/dormir.vrma"
pensar = "clipes/pensar.vrma"  falar = "clipes/falar.vrma"  acenar = "clipes/acenar.vrma"
espreguicar = "clipes/espreguicar.vrma"  danca1 = "clipes/danca1.vrma"  danca2 = "clipes/danca2.vrma"
[roupas.padrao]   nos = ["roupa.padrao."]
[roupas.kigurumi] nos = ["roupa.kigurumi."]  capuz = ["roupa.kigurumi.capuz_levantado", "roupa.kigurumi.capuz_abaixado"]
[roupas.datas]    # "MM-DD" = roupa (MVP vazio)
```

O host lê com `tomllib`, valida (`pacote.py`) e manda em JSON. Clipe ausente → o cérebro usa `idle`;
expressão ausente no VRM → ignorada (D4).

**Aceite.** **CA-PET3** `pacote.py`: exemplo acima válido; `v` ≠ 1, `modelo` fora da pasta (`..`) ou
clipe com caminho absoluto → erro; sem `[roupas.padrao]` → erro.

## 4. Contrato do modelo VRM

| Item | Exigência |
| --- | --- |
| Formato | VRM **1.0** (`VRMC_vrm`), glTF binário; `meta.licenseUrl`, `meta.authors`, `meta.modification` ≠ `"prohibited"` |
| Ossos humanoides | os obrigatórios do VRM 1.0 + `leftUpperLeg…Foot`, `leftHand/rightHand`, `head`, `neck`, `chest` |
| Expressões preset | `blink blinkLeft blinkRight aa ih ou ee oh happy angry sad relaxed surprised` |
| Expressões custom | `semicerrado sono pensando confusa atenta felizFechado piscadinha` (olho ^ e piscadinha = forma da pálpebra, D10) |
| Nós | `corpo.*`, `cabelo.*`, `rosto.*`, `roupa.<id>.*` (um nó de topo por peça; visibilidade por roupa) |
| SpringBone | cadeias `cabelo.*` (franja, laterais, trança, maria-chiquinhas), `roupa.padrao.capa`, `roupa.kigurumi.rabo`, `roupa.kigurumi.cordao`; colliders na cabeça, peito, braços |
| `lookAt` | tipo `bone` ou `expression` |
| Limites | ≤ 40k triângulos, texturas ≤ 2048², materiais MToon ≤ 16, arquivo ≤ 20 MB |

`verificar_vrm.py <arquivo>` lê o chunk JSON do GLB (só stdlib) e devolve a lista de faltas; código
de saída 0 = ok. Os clipes `.vrma` (`VRMC_vrm_animation`) só podem animar ossos humanoides e
`expressions` custom/preset existentes.

**Aceite.** **CA-PET4** `verificar_vrm.py` com `minimo.vrm` sintético: ok; tirar `aa` → falta
`expressao:aa`; 41k triângulos declarados → falta `limite:triangulos`; `meta.modification="prohibited"`
→ falta `licenca`. **CA-PET5** (F) o `condessa.vrm` real passa no verificador (B6).

## 5. Cérebro (`cerebro.js`)

`criarCerebro({rng, agora, pet, modo})` → `{ evento(msg), tique(t) → Saida }`;
`Saida = {lugar, clipe, x, y, escala, virada:"esq"|"dir", olhar:{x,y}|null, fps}`.

| Lugar | Entra quando | Clipe | Sai |
| --- | --- | --- | --- |
| `CHAO` | padrão; após `pousar` | `idle` (andando: `andar`, 80 px/s) | micro-ação, arrasto, jogo, música, noite |
| `SENTADA` | micro-ação | `sentar` | micro-ação, fala não tira (só troca rosto) |
| `PENDURADA` | micro-ação (sobe pela lateral, 120 px/s) ou solta a ≤ 80 px do topo | `pendurar` | micro-ação (cai → `CAINDO`), arrasto |
| `DEITADA` | micro-ação ou noite (23h–7h) | `deitar` / `dormir` (dormindo) | acordar → `espreguicar` → `CHAO` |
| `ARRASTADA` | `press` + mover > `limiar_arraste` (o mesmo do `Gestos`) | `arrastada` | `release` |
| `CAINDO` | soltar ou despencar do topo | `cair`; g = 2400 px/s², quique com 0,3 da velocidade, 1 vez | toca o rodapé → `pousar` → `CHAO` |
| `CANTO_JOGO` | `jogo v=true` | `sentar`, escala 0,6, canto do `jogo.canto` | `jogo v=false` → anda de volta |
| `DANCANDO` | `musica` (R2.6) e `CHAO`/`SENTADA`, fora de fala | `danca1`/`danca2` alternados | 8–16 s, fala, arrasto |
| `ESCONDIDA` | `visivel v=false` | — (fps 0) | `visivel v=true` |

- **Micro-ação:** próximo sorteio em `uniform(30, 120)` s; bloqueada em `listening/thinking/speaking`
  e por 10 s depois do fim da fala; pesos: andar 40, sentar 25, olhar em volta 15, pendurar 10, deitar 10.
- **Bordas:** rodapé = `area.rodape`; topo = 0; laterais com margem 16 px; pet nunca sai da área.
- **fps:** 60 em `ARRASTADA/CAINDO/andando/DANCANDO` ou falando; 30 parada; 15 `CANTO_JOGO`; 8 dormindo; 0 `ESCONDIDA`.
- **Modo `celular`:** só `CHAO` centralizada (em pé) e `DEITADA` dormindo; sem micro-ação de andar,
  sem arrasto, sem dança.
- **Música:** dança ao virar `true` e depois a cada `uniform(120, 300)` s enquanto `true`.

**Aceite.** **CA-PET6** com `rng` semeado e relógio falso, 10 min ociosa geram micro-ações só nos
intervalos 30–120 s e nenhuma durante `speaking`. **CA-PET7** arrasto: `press`+`move`>limiar →
`ARRASTADA`; `release` em y=500 → `CAINDO` → toca o rodapé em t = √(2Δy/g) ± 1 quadro, 1 quique, `CHAO`;
`release` em y ≤ 80 → `PENDURADA`. **CA-PET8** `jogo` → `CANTO_JOGO` (escala 0,6, fps 15, sem micro-ação)
e volta. **CA-PET9** música: dança em ≤ 1 tique, dura 8–16 s, não dança em `CANTO_JOGO` nem falando.
**CA-PET10** 23h → `DEITADA`/`dormir`; 7h → `espreguicar` → `CHAO`. **CA-PET11** nenhuma `Saida` fora da área.
**CA-PET12** modo `celular`: nunca `ARRASTADA`, `DANCANDO` nem `x` diferente do centro.

## 6. Rosto e voz (`rosto.js`)

`criarRosto({rng, pet})` → `{ evento(msg), tique(t) → {pesos:{expr:peso}, efeitos:[nome], olhar} }`.

- Estado → `[estados].expr`; humor 0..4 soma `happy` 0/0/0,15/0,3/0,45 (enfeite, não passa de 1).
- **Piscada:** próxima em `uniform(2, 6)` s, dura 120 ms (`blink` 0→1→0), 10% dupla; não pisca dormindo.
- **Boca (DP3 a):** abertura = 0 se `v < 0,18`; senão banda `low` (< 0,72) ou `high`. Formato
  por sílaba: a cada `silaba` nova, próximo da lista da banda (`low: [ou, ee]`, `mid: [aa, ih]`,
  `high: [aa, oh]`), peso = `min(1, v/0,72)`; cada formato ≥ 70 ms (`MOUTH_HOLD`). Fim da fala → 0 em 120 ms.
  `MOUTH_LEVELS`/`MOUTH_HOLD` iguais aos do `hud/wired/portrait.py` (teste Python compara com `ast`).
- **Reação:** percorre `passos` pelos `ms`; `eyes`/`mouth` pelos mapas `[olhos]`/`[bocas]`, `efeitos`
  por `[efeitos]` (até 3), `corpo` `bob`/`sway` → camada procedural; `braco:*`, `fone_*`, `iris:*` ignorados no MVP.
- **Olhar:** *saccade* de ±3° a cada `uniform(1,5; 4)` s em idle; ponteiro sobre ela → olha o ponteiro.

**Aceite.** **CA-PET13** piscadas com semente fixa em 60 s: intervalos 2–6 s, ~10% duplas, nenhuma dormindo.
**CA-PET14** série sintética de `boca`/`silaba`: nenhum formato < 70 ms, `v < 0,18` → boca fechada,
limiares exatos. **CA-PET15** reação com `B13`, `C7`, `D3`, `fone_on` → `pensando`, `ou 0,4`, efeito `zz`,
nada para `fone_on`, sem exceção; ID desconhecido ignorado. **CA-PET16** `test_rosto_constantes.py`:
`MOUTH_LEVELS`/`MOUTH_HOLD` do `rosto.js` = os do `portrait.py`.

## 7. Roupas (`roupa.js`)

`roupaAuto({hora, data, dormindo, jogo, manual, pet})`: `manual` (até mudar o contexto) > `[roupas.datas][data]`
> noite (23h–7h) ou dormindo → `kigurumi` > jogo → `padrao` > `padrao`. Troca só fora de fala;
"puf" = sprite `efeitos/puf.png` 400 ms e troca de visibilidade no meio. Kigurumi: capuz levantado
dormindo/deitada, abaixado acordada.

**Aceite.** **CA-PET17** tabela de casos (22h59 padrão, 23h kigurumi, 7h padrão, jogo de noite = kigurumi
só se dormindo, data mapeada vence, manual vale até a próxima fronteira, nada troca falando).

## 8. Host PC e janela

### 8.1 `hud/condessa_pet.py`

Processo próprio, trava `retrato-desktop.lock` (§design 3); `HudBridge` → `ponte.traduzir`; `Reactor`
+ `DETECTORES_OVERLAY` a 1 Hz (como o overlay); `decidir_lugar` + `jogo_aberto` + `hud_aberto` a cada
5 s; `relogio` a cada minuto; menu nativo no `menu`; `erro sem_modelo|webgl` → sai com código 3 e
o lançador abre o overlay 2D. Roda em `/usr/bin/python3`; na partida confere `PySide6.QtWebEngineQuick`,
o QML `org.kde.layershell` e a versão do Qt (falta → mensagem com o pacote do Fedora e código 4).
Config `condessa-pet.toml`: `ligado`, `tela` (vazio = secundário, D13), `altura_px`, `em_jogo`
(`canto|oposto|esconde`), `canto`, `anda_sozinha`, `danca`, `roupa_auto`, `com_hud`.

### 8.2 `JanelaPet` e `JanelaLayerShell` [DSC4]

```python
class JanelaPet(Protocol):
    def mostrar(self, tela: str | None) -> None: ...
    def esconder(self) -> None: ...
    def aplicar_regiao(self, rects: list[tuple[int, int, int, int]]) -> None: ...  # após show(); vazio = 1×1
    def area(self) -> QRect: ...           # tamanho da superfície (= área útil com exclusionZone 0)
    def pagina(self) -> Any: ...           # para o QWebChannel

def escolher_tela(telas: Sequence[str], primario: str | None, fixa: str | None) -> str | None:
    """D13: `fixa` se ligada e presente; senão o 1º não primário; senão o primário."""
```

`JanelaLayerShell`: QML do spike (design §3) com `exclusionZone: 0`, `screenConfiguration:
ScreenFromQWindow`; `setMask(QRegion(0,0,1,1))` logo após o `show()`; `aplicar_regiao` junta até 4
rects (+6 px de folga) num `QRegion`; `screenAdded/Removed` → `escolher_tela` de novo.

**Aceite.** **CA-PET18** host com `JanelaPet` e página falsas (`escolher_tela`: 2 monitores → o não primário; 1 → primário; `fixa` ausente → regra; tirar o secundário → primário): `regiao` → `aplicar_regiao` com os rects,
nenhuma chamada antes do `show`; `Lugar(visivel=False)` → `visivel false` + `esconder`. **CA-PET19**
trava: segunda instância (pet ou overlay) sai com código 2. **CA-PET20** `erro webgl` → código 3.
**CA-PET21** config inválida → padrões + aviso (como `overlay.Config.ler`).

## 9. Pipeline Blender

- Blender: `~/.local/opt/blender-5.2.3/blender` (o `comum.py` recusa outro: `bpy.app.version == (5, 2, 3)`).
- Add-on VRM (`VRM Add-on for Blender`, MIT): versão fixada pela B1 em `comum.py` (URL + sha256),
  instalado em diretório de usuário do Blender extraído, nunca em `~/.config/blender` do sistema.
- Cada script: `blender -b --factory-startup --python tools/condessa_pet/blender/<etapa>.py -- --saida <dir> [--v N]`;
  reexecutável; sementes fixas; grava `renders/<etapa>-v<N>/` e `LEIAME.txt` (o que mudou, o que conferir).
- **Renders:** Eevee, 1024², fundo cinza #2A2A30, luz de 3 pontos fixa; câmeras frente/3-4/lado/costas
  + closes da etapa; `folha.png` 2×N com rótulo; clipes: 8 quadros-chave em folha + `<clipe>.mp4` 2 s.
- Etapas e o que a folha mostra:

| Etapa | Peças | Closes extras |
| --- | --- | --- |
| B1 base | corpo base chibi (ficha 04), esqueleto | silhueta sobre a ficha 04 (sobreposição 50%) |
| B2 cabelo | franja, trança, maria-chiquinhas **e** solto (DP1), mechas #4A7BD0, presilhas | costas e lado do cabelo |
| B3 rosto | olho em camadas (atlas), pálpebras, sobrancelhas, boca, dentinho | 14 expressões + 7 visemas |
| B4 roupa padrão | capa, vestido, cinto, meias, botinhas | detalhe da capa e botas |
| B5 kigurumi | macacão, capuz ×2, orelhas, carinha #D6C78F, cordão, rabo, pés, mangas | capuz levantado com maria-chiquinhas saindo |
| B6 montagem | tudo + springs + expressões + export | 2 roupas lado a lado, *turntable* mp4 com springs |
| B7 clipes | os 15 do `[clipes]` | folha por clipe + mp4 |

**Aceite.** **CA-PET22** `test_blender_scripts.py` (sem Blender): todos os scripts compilam
(`py_compile`), têm `--saida` e não escrevem fora dela nem em `~/.config` (busca textual por caminhos).
**CA-PET23** `montar_olho.py` (Pillow, pytest) com imagens sintéticas: alinha as camadas pelo centro da
íris, apaga componentes fora do círculo da íris na camada de brilhos, atlas 1024² com alfa. **CA-PET24**
(F) folhas aprovadas F.B1–F.B7.

## 10. Pacote na Ayanami (aditivo a `specs/condessa-celular/` spec §9.3)

- Tar do `magi-retrato`: aceita `pet/` (`condessa.vrm`, `pet.toml`, `clipes/*.vrma`, `efeitos/*.png`);
  `magi/elo/retrato.py` lê de `~/.local/share/magi/condessa-pet/pacote/` se existir.
- Job `retrato.gerar`: valida `pet.toml` (mesmas regras do `pacote.py`, cópia em `ayanami/retrato.py`)
  e gera `pet.zip` STORED com `manifesto.json` `{"v":1,"versao","sha256":{arq:sha}}`; teto 30 MB → `pet_grande`.
- `GET /v1/retrato/pet` (escopo `retrato`): `200/206`, `ETag`, `Range`, `404 sem_pet`, `409 gerando`.
- `/v1/retrato/versao` ganha `"pet":{"sha256","bytes"}|null`. Pacotes 512/768 inalterados.

**Aceite.** **CA-PET25** tar com `pet/` sintético → `pet.zip` com manifesto e shas; `pet/../x` ou link
→ `422 tar_invalido`; sem `pet/` → `"pet":null` e pacotes 2D iguais. **CA-PET26** rota com `Range` e escopo.

## 11. Android

- `android/retrato/.../pet/`: `PetCache` (fluxo do `RetratoCache` para `pet.zip`), `PontePetAndroid`,
  `PetWebView` (Compose `AndroidView`, fundo transparente, `WebViewAssetLoader`: `/web/` = assets,
  `/pacote/` = pasta do `PetCache`), `RetratoArea` (3D se `PetCache.atual()` e WebGL ok, senão `Pintor`).
- Gradle do `:retrato`: `assets.srcDir("../../hud/pet/web")` (só esse acréscimo).
- Mensagens: `config{modo:"celular"}`, `estado`, `boca` (nível de saída a ≥ 30 Hz), `relogio`, `visivel`
  (para em `< STARTED`), `roupa` dos ajustes.

**Aceite.** **CA-PET27** Robolectric: sem pacote → `Pintor`; com pacote → `PetWebView`; `erro webgl` →
volta ao `Pintor`. **CA-PET28** `PontePetAndroid`: `EstadoRetrato` → `estado` com os nomes do `[states]`;
JSON escapado. **CA-PET29** `PetCache` com Ayanami falsa: baixa, confere sha, troca versão (como CA-M12).

## 12. Validação ao vivo (F)

| CA | O quê | Meta |
| --- | --- | --- |
| CA-PET30 | PC 10 min parada / andando / dormindo (F.P1) | parada ≤ 10% de 1 núcleo (aceite ≤ 15%), PSS ≤ 650 MB, sem crescer em 1 h |
| CA-PET31 | no monitor secundário; jogo em tela cheia (Vulkan exclusivo também), arrastar/soltar, clique físico através fora da silhueta, menu, rodapé em cima do painel | funciona; sem foco roubado |
| CA-PET32 | celular: tela A em 3D, boca na voz, recaída 2D, bateria 10 min (F.P2) | ≤ +20% de consumo sobre o 2D |

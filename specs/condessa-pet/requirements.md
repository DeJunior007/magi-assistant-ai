# Requisitos — Condessa pet (chibi 3D VRM no desktop, celular e TV)

Fonte: [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md) (**manda**), [brainstorm.md](brainstorm.md) e as
fichas em `concepts/condessa-pet/` (README). Arquitetura em [design.md](design.md), contratos e
critérios **CA-PET*** em [spec.md](spec.md), execução em [tasks.md](tasks.md). Critérios em EARS:
**O pet DEVE …** (sempre) · **QUANDO** gatilho · **ENQUANTO** estado · **SE** falha, **ENTÃO** … ·
**ONDE** opção ligada.

## Glossário

| Termo | Significado |
| --- | --- |
| **Pet** | A Condessa chibi 3D andando pela tela do PC (e a mesma figura na tela A do celular). |
| **Modelo** | Um `.vrm` (VRM 1.0) feito por Claude por script no Blender 5.2.3, com peças separadas. Fica fora do repo (`~/.local/share/magi/condessa-pet/`). |
| **Clipe** | Animação `.vrma` (VRM Animation) feita por script: andar, sentar, pendurar, dançar… |
| **`pet.toml`** | Dados que viajam com o modelo: mapa estado/reação → expressão, roupas → nós, clipes, escala. Trocar o `.vrm` muda só ele. |
| **Página** | `hud/pet/web/`: three.js + `@pixiv/three-vrm` (MIT). A mesma no PC (QtWebEngine) e no Android (WebView). |
| **Host** | Quem embrulha a página: `hud/condessa_pet.py` no PC, a tela A no app. |
| **Cérebro** | Módulos JS puros da página que decidem postura, lugar, roupa e rosto. |
| **Etapa B*n*** | Etapa de modelagem por script; termina em renders que o Pedro aprova (F). |

## Problema

O overlay atual (`hud/condessa_overlay.py`) é um retrato 2D de meio corpo num cartão: não anda, não
senta, não troca de roupa, e a arte foi fatiada de uma pintura única (peças com buraco atrás). O
Pedro quer uma companheira de desktop no estilo da Capri AI, chibi 3D, com roupas trocáveis, que
apareça igual no celular e na TV.

## Objetivo

Uma Condessa **chibi 3D VRM** (visual aprovado: roupa de maga do conceito C, cabelo castanho do B/D
com trança e mechas azuis, olhos âmbar no estilo Arima Kana, pijama kigurumi de gato), que no PC
**anda pelas bordas, pendura no topo, senta no rodapé, pode ser arrastada e cai, vai para um canto
calada em jogo e dança com música**, reage aos estados/reações/voz que o HUD já tem, troca de roupa
sozinha, e é a **mesma página** no celular (e na TV quando houver app de TV).

## Decisões já tomadas (aprovação de 2026-10-29)

| ID | Decisão |
| --- | --- |
| D1 | **Chibi 3D VRM** (estilo Capri). Live2D, Inochi2D, DragonBones e Spine **fora**. |
| D2 | **Claude faz o modelo, solo, por script** no **Blender 5.2.3** de `~/Documentos/condessa-pet/blender/blender-5.2.3-linux-x64.tar.xz`, extraído em `~/.local/opt/blender-5.2.3/` (sem sudo), headless (`blender -b --python …`), partindo de um **VRM-base de licença livre**; peças separadas (corpo base, cabelo, roupas, rosto); expressões por *blendshape*; exporta VRM. |
| D3 | O Pedro revisa **por renders** e pode retocar texturas (IA/Krita). Pode mandar **voltar aos conceitos**. |
| D4 | **O código não depende do modelo**: trocar o `.vrm` (e o `pet.toml` que o acompanha) não muda código. |
| D5 | Arte 2D atual = só referência. |
| D6 | **Spike de 1 dia da janela layer-shell** antes de tudo (em curso: `spikes/condessa-pet/`). |
| D7 | Comportamentos do MVP: andar pelas bordas, pendurar no topo, sentar no rodapé; arrastar e soltar (cai); **modo jogo** num canto por cima do jogo, calada até ser chamada; **dançar com música**. |
| D8 | Roupas do MVP: **padrão + pijama (kigurumi de gato B)**, com **troca automática** por contexto (noite, jogo, datas). |
| D9 | Celular/TV **já com o 3D no MVP** (mesma página three-vrm em WebView). |
| D10 | Visual: fichas `concepts/condessa-pet/01`, `03`, `04` (forma), `05` (peças; proporção do corpo vale a da 04), olho `10` + íris `12` + brilhos `13` + cílios `14`/`15` + fechado `16`/`17`; abertura/forma das pálpebras é **malha/blendshape**, não imagem; paleta do README; 2 presilhas escuras e o dentinho no sorriso. |
| D11 | A modelagem **já começou** (etapa B1, agente separado, scripts em `tools/condessa_pet/blender/`). |
| D12 | **Janela no PC = *layer-shell*** (resultado do spike, `spikes/condessa-pet/RESULTADO.md`, commit 2e71b4c): QML `org.kde.layershell` + `WebEngineView` QtQuick transparente, camada *overlay*, processo separado no **Python do sistema** (o PySide6 do `uv` não carrega o layer-shell: ABI privada do Qt), região de entrada vinda do JS (~100 ms, 1×1 até a 1ª caixa), 30/60 fps, three 0.169.0 + three-vrm 3.1.0 locais. Janela Qt comum + regra do KWin = **plano B** documentado. |
| D13 | **Monitor do pet = o secundário** (o que não é o `QGuiApplication.primaryScreen()`; com 3+, o primeiro não primário pela ordem de `screens()`; com um só monitor, o primário). `tela = "<nome>"` na config sobrescreve. O modo jogo fica no mesmo monitor, no canto (a camada *overlay* passa por cima do jogo). |

## Decisões em aberto (padrão até o Pedro dizer)

- **DP1 — Cabelo.** (a) maria-chiquinhas baixas + trança; (b) solto + trança. **Padrão (a)**: a ficha
  03 aprovada mostra as maria-chiquinhas saindo do capuz. A B2 gera as duas em render; ele escolhe no F.B2.
- **DP2 — Janela no PC.** Fechada pelo spike: virou **D12** (layer-shell; plano B = janela Qt + regra do KWin).
- **DP3 — Lip-sync.** (a) nível da boca (`mouth`) + troca de formato por sílaba (`speech.i`), como o
  `shapes` do HUD; (b) visemas pelos fonemas do Kokoro (`pred_dur`). **Padrão (a)** no MVP; (b) é L.
- **DP4 — Dança.** (a) 2 *loops* em andamento fixo; (b) andamento pelo BPM. **Padrão (a)** (o MPRIS não dá BPM).
- **DP5 — TV.** Não há app de TV hoje. **Padrão:** a página roda em qualquer WebView Android; a TV ganha o
  3D quando existir o app/`DreamService` (ideias-assistente #15). O MVP entrega e testa no celular.
- **DP6 — Monitor.** Fechada pelo Pedro: virou **D13** (monitor secundário).
- **DP7 — Comentar a tela sozinha.** **Padrão: não** (só quando pedido, como hoje).

## Escopo

| Fase | Entra |
| --- | --- |
| **MVP** | Modelo VRM chibi com roupa padrão e kigurumi, rosto com expressões e visemas; clipes de §R2; página three-vrm; pet no PC (layer-shell, D12, no monitor secundário, D13); integração com estados/reações/voz/humor do HUD; troca de roupa automática; pacote do pet na Ayanami; tela A do celular em 3D. |
| **Depois (L)** | Visemas por fonema (DP3 b); mais roupas (gamer, festiva); 3 ângulos de olhar com cursor perto; sentar em janelas (exige KWin script = D-Bus, **proibido**); pet flutuante no celular (`SYSTEM_ALERT_WINDOW`); TV (`DreamService`). |
| **Fora** | Live2D/Inochi2D/DragonBones/Spine; Godot; D-Bus no KWin; arte/VRM no repo público. |

## Requisitos funcionais

### R1 — Modelo (pipeline por script)

- R1.1 O modelo DEVE ser gerado por scripts versionados em `tools/condessa_pet/blender/` rodando no
  Blender 5.2.3 headless; cada etapa é reexecutável do zero e determinística (mesma entrada → mesmo arquivo).
- R1.2 O modelo DEVE partir de um VRM-base cuja licença permita **modificação e uso pessoal**
  (registrada com URL, autor e termos em `docs/condessa-pet/base.md`); o arquivo-base é baixado por
  URL fixa com sha256, nunca commitado.
- R1.3 O modelo DEVE ter proporção chibi da ficha 04 (≈ 2,5–3 cabeças) e **peças separadas**: corpo
  base, cabelo, rosto (olhos, sobrancelhas, boca), roupa padrão (capa, vestido, cinto, meias, botas),
  kigurumi (macacão, capuz levantado/abaixado, rabo, pés, mangas).
- R1.4 QUANDO uma etapa termina, o script DEVE gerar **renders** (frente, 3/4, lado, costas e os
  closes da etapa) e uma **folha de contato** para o Pedro aprovar; a etapa seguinte que depende dela
  só começa com a aprovação (F).
- R1.5 O olho DEVE ser montado em camadas a partir dos conceitos aprovados (íris 12, brilhos 13 sem a
  barra longa, cílios 14/15, fechado 16) por script; abertura, semicerrado, fechado, feliz ^ e
  piscadinha DEVEM ser *blendshapes* da malha da pálpebra.
- R1.6 O modelo DEVE ter as expressões VRM 1.0 de §spec 4 (piscadas, `aa ih ou ee oh`, emoções e as
  customizadas do mapa de estados) e SpringBones em cabelo, trança, capa, rabo e cordão.
- R1.7 O modelo DEVE passar no verificador (`verificar_vrm.py`): ossos humanoides, expressões
  exigidas, nós de roupa pelo padrão de nomes, limites de triângulos/texturas/tamanho.
- R1.8 Os clipes (`.vrma`) DEVEM ser gerados por script sobre o esqueleto humanoide, com renders de
  quadros-chave e um vídeo curto por clipe para aprovação.

### R2 — Comportamento no PC

- R2.1 ENQUANTO ociosa, o pet DEVE fazer uma micro-ação a cada 30–120 s (andar ao longo do rodapé,
  sentar, olhar em volta, subir e pendurar no topo, deitar), nunca durante escuta, pensamento ou fala.
- R2.2 O pet DEVE ficar no monitor secundário (D13) e usar só as bordas da área útil dele (rodapé = em cima do painel, topo, laterais).
- R2.2a QUANDO o monitor secundário é desligado ou desconectado, o pet DEVE ir ao primário; QUANDO volta, DEVE voltar a ele.
- R2.3 QUANDO o Pedro aperta e arrasta o pet, ela DEVE seguir o ponteiro em pose "arrastada" (susto,
  pernas balançando); QUANDO solta, DEVE cair com gravidade, quicar e pousar no rodapé; SE solta a
  ≤ 80 px do topo, ENTÃO DEVE pendurar.
- R2.4 Um clique sem arrastar DEVE manter o comportamento de hoje (reação do `Reactor`, nunca liga a escuta).
- R2.5 QUANDO há jogo aberto (`jogo_aberto`), o pet DEVE ir ao canto configurado, em escala menor
  (≈ 0,6), quieto, sem micro-ações, a ≤ 15 fps, e NÃO DEVE disparar falas próprias até ser chamada;
  ONDE `em_jogo = "esconde"`, DEVE sumir.
- R2.6 QUANDO há música tocando (detector `det_musica`) e ela está ociosa e fora do modo jogo, o pet
  DEVE dançar 8–16 s ao começar a música e de novo a cada 2–5 min enquanto tocar.
- R2.7 ENTRE 23h e 7h (ou no estado `sleeping` de noite), o pet DEVE deitar e dormir (zz).
- R2.8 QUANDO o HUD principal está aberto, o pet DEVE seguir a regra D2 do overlay (`com_hud`).
- R2.9 O pet DEVE receber clique só na silhueta (região de entrada = caixa da pose), deixando passar o resto.

### R3 — Rosto, voz e reações

- R3.1 O pet DEVE mostrar os estados do HUD (`sleeping listening thinking speaking happy confused alert`)
  pelas expressões do `pet.toml`.
- R3.2 ENQUANTO falando, a boca DEVE seguir o nível `mouth` (0..1) e trocar de formato por sílaba
  (`speech.i`), com pesos `aa/ih/ou/ee/oh` e cada formato no ar ≥ 70 ms.
- R3.3 O pet DEVE piscar a cada 2–6 s (10% piscada dupla) e fazer *saccades* pequenas em *idle*.
- R3.4 QUANDO o `Reactor` dispara uma reação, o pet DEVE traduzir os `Passo` (olhos B*/F*, boca C*/V*,
  efeitos D*, `corpo`) pelo mapa do `pet.toml`; ID sem mapa é ignorado sem erro.
- R3.5 O pet DEVE olhar para o ponteiro só quando ele estiver sobre ela (limite do Wayland).

### R4 — Roupas

- R4.1 O pet DEVE ter `padrao` e `kigurumi`; ONDE `roupa_auto` ligado: noite (23h–7h) ou dormindo →
  `kigurumi`; dia → `padrao`; jogo → `padrao`; datas pela tabela `[roupas.datas]` do `pet.toml`.
- R4.2 QUANDO troca de roupa, o pet DEVE tocar o "puf" de fumaça e trocar a visibilidade dos nós.
- R4.3 O Pedro DEVE poder trocar à mão pelo menu; a escolha manual vale até a próxima mudança de contexto.

### R5 — Celular e TV

- R5.1 A tela A do app (`specs/condessa-celular/`) DEVE mostrar o pet 3D na área do retrato quando o
  pacote do pet estiver baixado, com os mesmos estados, boca pelo nível de saída e roupa automática.
- R5.2 SE o pacote do pet não existir ou a WebView falhar, ENTÃO a tela A DEVE cair no retrato 2D atual.
- R5.3 No celular o pet NÃO anda pelas bordas: fica em pé/sentada centralizada; arrastar e dançar ficam fora.

### R6 — Pacote na Ayanami

- R6.1 O PC DEVE enviar o modelo, os clipes e o `pet.toml` pelo mesmo `magi ayanami retrato enviar`
  (pasta `pet/` no tar); a Ayanami DEVE servir `pet.zip` versionado com sha256, como o pacote 2D.
- R6.2 O pacote 2D DEVE continuar sendo gerado e servido (recaída e PWA).

## Requisitos não funcionais

- RNF-P1 **Desempenho PC** (base do spike: superfície inteira a 30 fps = 15% de 1 núcleo, ~565 MB PSS,
  quase tudo do Chromium): parada ≤ 10% de 1 núcleo (meta; aceite ≤ 15%), PSS ≤ 650 MB (página + host),
  sem crescer em 1 h; 30 fps parada, 60 em movimento/fala, 15 em jogo, 8 dormindo, 0 escondida.
- RNF-P2 **Modelo:** ≤ 40k triângulos, texturas ≤ 2048², `.vrm` ≤ 20 MB, `pet.zip` ≤ 30 MB.
- RNF-P3 **Wayland sem D-Bus no KWin** (regra do projeto); a opção layer-shell não precisa de regra
  do KWin; só o plano B usaria `kwriteconfig6`.
- RNF-P7 **Dependências do sistema** (não do `uv`): `python3-pyside6`, `layer-shell-qt`, `qt6-qtwebengine`
  (Fedora 44: 6.11.2 / 6.7.4 / 6.11.2). O host confere na partida e diz o que falta.
- RNF-P4 **Repo público:** scripts e página no repo; `.vrm`, `.vrma`, `.blend`, renders e texturas
  derivadas fora (`~/.local/share/magi/condessa-pet/`).
- RNF-P5 **Testável sem tela:** cérebro e rosto são JS puros (`node --test`), host com `QT_QPA_PLATFORM=offscreen`
  e WebEngine falso; relógio e `rng` injetados.
- RNF-P6 **Recaída:** o overlay 2D atual continua instalável; só um dos dois roda por vez.

## O que precisa do Pedro

1. Aprovar os renders de cada etapa (F.B1–F.B7) ou mandar voltar aos conceitos.
2. DP1 (cabelo) no F.B2; confirmar ou trocar os padrões DP3–DP5 e DP7.
3. Validar ao vivo no PC (F.P1: CPU/RAM, jogo, arrastar) e no celular (F.P2), e uma semana de uso (F.P3).
4. Commitar suas mudanças do HUD/tray antes da H3 (instalação mexe em `hud/install.sh`/autostart).

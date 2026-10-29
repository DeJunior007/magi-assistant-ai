# Spike — janela do pet no KDE Plasma 6 Wayland (2026-10-29)

Aprovação: `specs/condessa-pet/APROVACAO-2026-10-29.md`; contexto: `specs/condessa-pet/brainstorm.md` §6.
Máquina: Nobara (Fedora 44), Plasma 6 Wayland, 2 monitores (DP-2 3440×1440 embaixo, DP-1 2560×1440
em cima), Radeon (radv). PySide6 6.11.2 do sistema (`/usr/bin/python3`), `layer-shell-qt` 6.7.4,
`qt6-qtwebengine` 6.11.2.

Arquivos: `pet_spike.py` (janela + ponte da máscara), `web/index.html` (three 0.169.0 +
@pixiv/three-vrm 3.1.0, canvas transparente, câmera ortográfica em px), `baixar.sh` (baixa libs e
VRM com sha256). `web/vendor/` e `web/models/` ficam fora do git (.gitignore): o VRM de exemplo
`VRM1_Constraint_Twist_Sample.vrm` (pixiv, VRM Public License 1.0, `allowRedistribution: true`,
modificação permitida, crédito desnecessário) poderia ser commitado, mas tem 10 MB.

Rodar: `bash baixar.sh && /usr/bin/python3 pet_spike.py layer 10` (`plain` = janela comum;
`PET_FPS=30` limita o FPS). Fecha sozinho depois dos segundos dados.

## O que funcionou

| Item | Resultado | Como foi verificado |
|---|---|---|
| Superfície layer-shell, camada overlay, monitor inteiro | **sim** | `WAYLAND_DEBUG=1`: `get_layer_surface(..., 3 /*overlay*/, "condessa-pet")`, `set_anchor(15)`, `set_exclusive_zone(-1)`, `configure(2560, 1440)` |
| Sem pegar foco | **sim** | `set_keyboard_interactivity(0)`; nenhum `wl_keyboard.enter` para a superfície; não aparece na barra de tarefas |
| Transparência + WebEngine sob layer-shell | **sim** | screenshot (`spectacle -b -n -f`): HUD/desktop visíveis atrás, borda do VRM limpa (MToon), sem halo |
| Clicar através fora do personagem | **sim (protocolo)** | `QWindow.setMask(QRegion)` vira `wl_surface.set_input_region(add(2185,1108,147,324))`; antes do 1º BBOX a região é 1×1. Não testei clique físico (sem ydotool), mas é o mesmo mecanismo que o overlay atual usa |
| Por cima de janela em tela cheia | **sim** | janela Qt `showFullScreen()` magenta no DP-1 + pet: o pet aparece por cima (screenshot) |
| VRM 1.0 com three-vrm no QtQuick `WebEngineView` | **sim** | `VRM_OK`, 60 FPS estável (52 no 1º segundo, carregando), spring bones e expressão `blink` |
| PySide6 do `uv` (pip 6.11.2) com layer-shell | **não** | sem `QML_IMPORT_PATH`: módulo não instalado; com `/usr/lib64/qt6/qml`: `libQt6Gui.so.6: version 'Qt_6.11_PRIVATE_API' not found (required by libLayerShellQtInterface.so.6)` — o Qt do pip não exporta a API privada versionada. QtWebEngineQuick do pip carrega, o problema é só o layer-shell |
| Alternativa janela comum (`plain`: Frameless + StaysOnTop + DoesNotAcceptFocus + Tool) | funciona, mas pior | renderiza transparente igual, porém o KWin escolheu o monitor (foi parar no DP-2, o de baixo) e a posição; sem regra do KWin não dá para garantir monitor, posição nem ficar sobre tela cheia. Não criei regra (`kwriteconfig6`) porque o layer-shell já resolveu |

## Números (árvore do processo: python + QtWebEngineProcess ×4; média de 8 s; pet parado com idle)

| Modo | FPS | CPU (% de 1 núcleo) | PSS total | RSS somado | GPU busy (base ≈ 12%) |
|---|---|---|---|---|---|
| layer, 60 FPS | 60,0 | 23–29% | 566 MB | 868 MB | 16–19% |
| layer, 30 FPS (`PET_FPS=30`) | 30,0 | 15% | 564 MB | 863 MB | 15% |
| plain, 60 FPS | 60,0 | 26% | — | 868 MB | 13% |

Superfície de 2560×1440 inteira com canvas WebGL do mesmo tamanho (a maior parte transparente).
A memória é quase toda do Chromium (~560 MB PSS) — é o preço do WebEngine.

## Código mínimo que funcionou

```qml
import QtQuick
import QtWebEngine
import org.kde.layershell 1.0 as LayerShell
Window {
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    LayerShell.Window.scope: "condessa-pet"
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom
                             | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.exclusionZone: -1
    LayerShell.Window.activateOnShow: false
    width: Screen.width; height: Screen.height
    visible: true
    WebEngineView { anchors.fill: parent; backgroundColor: "transparent"; url: petUrl
        onJavaScriptConsoleMessage: function(l, msg) { ponte.console(msg) } }
}
```

Python (sistema): `QtWebEngineQuick.initialize()` antes do `QGuiApplication`; `QQmlApplicationEngine.loadData`;
`rootObjects()[0].setMask(QRegion(QRect(0,0,1,1)))` logo após carregar e depois `setMask(bbox)`.
Página servida por `http.server` em 127.0.0.1 (porta 0): módulos ES por `file://` são bloqueados pelo
Chromium. JS: `WebGLRenderer({alpha: true, premultipliedAlpha: true})` + `setClearColor(0, 0)`;
`html, body { background: transparent }`.

## Recomendação para o SDD

1. **Janela = layer-shell overlay pelo QML `org.kde.layershell` + `WebEngineView` QtQuick**; nada de
   regra do KWin nem D-Bus. A alternativa `plain` fica só como plano B documentado.
2. **O processo do pet roda no `/usr/bin/python3` (PySide6 do sistema)**, separado do `.venv` do uv;
   fala com o magi-core por HTTP/SSE local. Não tentar layer-shell no PySide6 do pip (ABI privada).
   Dependências do sistema a listar: `python3-pyside6`, `layer-shell-qt`, `qt6-qtwebengine`.
3. **Monitor**: o compositor escolheu o DP-1 (2560×1440). O SDD precisa decidir o monitor
   (`LayerShell.Window.screen`/`wantsToBeOnActiveScreen` ou `screenConfiguration`) — não testado aqui.
4. **Máscara de entrada** vinda do JS (bbox projetado da cena, `console.log`/`QWebChannel`), com
   **1×1 até o primeiro bbox** (senão a superfície do monitor inteiro engole cliques no início).
   Para pet que anda: atualizar a cada ~100 ms; bbox com folga de alguns px. Considerar silhueta
   (vários retângulos) em vez de uma caixa só.
5. **FPS**: 30 no ocioso (≈15% de 1 núcleo), 60 só em animação/fala; pausar render quando nada muda
   (ou quando houver jogo em tela cheia, ligado ao modo gamer do HUD). Avaliar superfície menor
   (só a área do pet, movida por `margins`) para cortar GPU/compositor — não medido aqui.
6. **Memória**: ~560 MB PSS do Chromium é o maior custo; aceitável no PC, mas registrar no SDD.
   Libs JS empacotadas localmente com versão fixa (three 0.169.0, three-vrm 3.1.0), sem CDN em runtime.

## Não testado / sobras

- Clique físico através da máscara (só confirmado no protocolo).
- Escolha explícita do monitor e superfície pequena movida por `margins`.
- Comportamento com HDR/VRR, escala fracionária e jogo Vulkan em tela cheia exclusiva (testei com janela Qt `showFullScreen`).

# pet2d: palco 2D da Condessa (protótipo da fase 6)

O palco em pixel art que fica no centro vazio do HUD (DP-1, 2560×1440), com a Condessa
animada em pé na ponte. É QPainter puro, sem WebEngine. Roda no **Python do sistema**
(`/usr/bin/python3`: PySide6 6.11 + layer-shell-qt), porque o PySide6 do `uv` não carrega o
layer-shell (ver `spikes/condessa-pet/RESULTADO.md`).

| arquivo | o que faz |
|---|---|
| `sprites.py` | reexporta `hud/wired/sprites.py` (o player foi para o HUD em 2026-11-09): lê a folha do Aseprite e toca as tags com as regras de encadeamento em `REGRAS` (sem Qt) |
| `balao.py` | balão no estilo do mockup, com o texto revelado 1 caractere por vez (`len/dur` quando a fala traz a duração) |
| `palco.py` | cena (fundo+frente estáticos, sombra, Condessa e balão; repinta só o que mudou), janela layer-shell ou comum, `--demo`, `--png`, escuta do socket do HUD e comando local |
| `preparar.py` | chroma key da camada da frente e recorte das camadas no retângulo do palco (`assets/`) |
| `test_sprites.py` | testes do player |

## Como rodar

```bash
cd ~/Documentos/magi-assistant-ai
/usr/bin/python3 hud/pet2d/palco.py --demo                # layer-shell no DP-1; demo sozinha
/usr/bin/python3 hud/pet2d/palco.py --demo --segundos 20  # fecha sozinho
/usr/bin/python3 hud/pet2d/palco.py --demo --janela       # janela comum (o KWin escolhe onde)
/usr/bin/python3 hud/pet2d/palco.py                       # ouve o socket do HUD (só leitura)
/usr/bin/python3 hud/pet2d/palco.py --cmd olhar           # comando ao palco aberto
/usr/bin/python3 hud/pet2d/palco.py --cmd "falar 3 Oi, Pedro."   # 3 = duração em s (opcional)
/usr/bin/python3 hud/pet2d/palco.py --png /tmp/quadros    # quadros da demo em PNG, sem janela
.venv/bin/python -m pytest hud/pet2d/test_sprites.py
```

Comandos (`--cmd` ou uma linha no socket `$XDG_RUNTIME_DIR/magi-pet2d.sock`): `olhar`,
`frente`, `piscar [dupla]`, `falar [dur] texto`, `calar`, `tocar <tag> [uma]` e `sair`.
Clicar nela alterna entre olhar para o lado e olhar para a frente.

Opções: `--rect x,y,w,h` (padrão: proporção do mockup → `747,164,1335,826`), `--escala N`
(inteira, padrão 1), `--camada overlay|top`, `--tela DP-1`, `--folha <json>`, `--sem-hud`.
Variáveis: `PET2D_FOLHA`, `PET2D_TELA` e `PET2D_NOVA_UI` (a pasta das imagens de origem).

Na primeira vez (ou quando o `--rect` muda), o palco roda o `preparar.py`, que leva ≈1,3 s e
lê as imagens de `PET2D_NOVA_UI` (sem ela, `~/Downloads/nova-ui/`). O resultado fica em `assets/` (2,2 MB). Se as camadas
forem ficar no repositório, é só commitar `assets/` e ninguém mais depende de `Downloads`.

## Como funciona

- **Player**: `tocar(tag)` toca qualquer tag (em loop ou uma vez). `pedir(transição)` põe a
  transição numa fila, e ela só entra quando o loop chega ao quadro 7 da tag (contando do 0:
  é a pose parada de 640 ms; o último quadro da piscada é idêntico a ele, conferido pixel a
  pixel). A transição devolve no quadro 7 do loop de destino. Se o pedido chega durante a
  pose 7, entra na hora. `ir_para("idle-virada")` acha sozinho a transição certa. Tag nova
  (falar, dormir, pulinho) não precisa de código; uma regra nova é uma linha em `REGRAS`.
  `ESTADO_TAG` (por exemplo `sleeping → dormir`) só vale quando a tag existir na folha.
- **Piscada**: a cada 3–6 s, sorteado, com 25% de chance de ser dupla. Só pisca no `idle`,
  porque a folha não tem piscada virada.
- **Camada da frente**: o JPEG não tem alfa e o fundo é um roxo quase preto e liso (≈ #110a21,
  com desvio de cerca de 1 nível). Um corte global apagaria sombras e rejuntes, que têm a mesma
  cor. Por isso só fica transparente o que está **ligado à borda da imagem** depois de uma
  erosão de 7 px: as frestas finas não conectam as regiões, então a porta e as janelas escuras
  continuam opacas, e o vão sob a ponte some (lá se vê a cidade). O alfa sobe em rampa pela
  distância de cor, e a cor é "desmisturada" do fundo, para não ficar halo nem a lanterna
  perder o brilho. Foi conferido sobre magenta (`preparar.py --chroma-teste x.png`) e sobre a
  cidade.
- **Janela**: superfície layer-shell (camada overlay) no DP-1, ancorada em cima à esquerda com
  margens, do tamanho do palco, sem teclado (`keyboard_interactivity 0`). A região de entrada é
  a **silhueta** da Condessa (a união dos quadros), então qualquer clique fora dela atravessa.
  Conferido com `WAYLAND_DEBUG`: `get_layer_surface(wl_output DP-1, 3)`, `set_anchor(5)`,
  `set_margin(164,0,0,747)` e `set_input_region` com 319 retângulos da silhueta.
- **Laço**: não há FPS fixo. O timer acorda no próximo instante em que algo muda (troca de
  quadro, próxima letra, piscada, passo da demo) e só a área do sprite ou do balão é repintada.
- **Socket do HUD**: cliente **só leitura** de `$XDG_RUNTIME_DIR/magi/hud.sock`. O núcleo
  (`HudServer.send`) manda cada linha para todos os clientes, então um cliente a mais não muda
  nada para o HUD, e este nunca escreve. Mapeamento atual: `speech` → balão (com `dur`);
  `state thinking` → olha para o lado; os outros estados → frente. Testei com um servidor
  falso. Com o núcleo de verdade ele conectou e ficou ouvindo.

## Números medidos (2026-11-09, DP-1, Radeon RX 9060 XT)

Processo único: python + Qt Quick, sem processos filhos. A CPU (todas as threads) é medida
depois de 2 s de aquecimento.

| modo | duração | CPU (% de 1 núcleo) | repinturas/s | PSS | RSS | GPU busy (base 11%) |
|---|---|---|---|---|---|---|
| layer-shell, parado (idle + piscadas) | 30 s | **1,3%** | 6,1 | **92 MB** | 205 MB | 13% |
| layer-shell, `--demo` (olhar + 2 falas) | 30 s | **2,2%** | 10,1 | 93 MB | 207 MB | 12% |
| janela comum + HUD falso (fala) | 9 s | 2,8% | 12,6 | 91 MB | 205 MB | — |
| *spike WebEngine/VRM, 30 FPS (referência)* | 8 s | 15% | 30 | 564 MB | 863 MB | 15% |

Comparado com o spike, gasta cerca de 6 vezes menos memória e 7 a 10 vezes menos CPU. A GPU
fica no ruído. O RSS é quase todo de bibliotecas compartilhadas (Qt Quick, Mesa); o PSS é o
número que conta.

## Limitações

- O HUD atual ainda tem o layout antigo, com a CAM 01 e o LOAD HISTORY no centro. O palco fica
  **por cima** deles, porque o centro vazio só existe no mockup novo.
- Na camada overlay o palco fica por cima de **qualquer** janela no DP-1, até um jogo em tela
  cheia. Falta esconder o palco quando o HUD some (Meta+M / modo gamer). `--camada top` deixa
  janelas em tela cheia por cima.
- `--janela`: o KWin escolhe o monitor e a posição (no teste caiu no DP-2, atrás do Konsole).
- Escala 1: a Condessa fica com cerca de 228 px de altura, uns 80% do tamanho no mockup. A
  escala 2 dá 456 px, grande demais. Os "pixels" das camadas geradas por IA são mais grossos que
  os do sprite; se ficar estranho, a saída é redesenhar o palco numa grade de pixels de verdade.
- O mapeamento de eventos é mínimo: `mouth` é ignorado até existir a tag `falar`. O retângulo do
  palco é fixo e não acompanha mudanças de layout do HUD.
- O clique físico através da silhueta não foi testado à mão; só foi conferido no protocolo,
  como no spike.

## Proposta de integração com o `gamerhud.py` (não implementada)

**A. Palco dentro do HUD.** O `HUD(QWidget)` cria a `Cena` e liga `cena.sujo` em
`self.update(r.translated(origem))`. No `paintEvent`, se o clip encosta no palco, ele faz
`resetTransform()` (o HUD pinta na base 1920 escalada, e pixel art precisa de pixel do
dispositivo, em escala inteira), `translate(origem)` e `cena.desenhar(p, agora, area)`. O
`HudBridge` que já existe alimenta `cena.evento_hud`, e o timer da cena vira mais um
`QTimer` do HUD.

- Prós: um processo e um layout só (o retângulo sai do mesmo lugar que as caixas, sem número
  duplicado); o palco aparece e some junto com o HUD (Meta+M, modo gamer) e não cobre outras
  janelas; o clique entra no `hit_test` de sempre; não precisa de socket a mais nem de
  layer-shell; o `paintEvent` com `update(rect)` já é o padrão do HUD.
- Contras: mexe no `gamerhud.py` (2732 linhas, com mudanças do Pedro pendentes); um erro no
  palco derruba o HUD; a Condessa fica presa no retângulo; repinturas grandes do HUD (cortina a
  60 FPS, `self.update()` cheio) redesenham o palco junto (barato: um `drawImage` de 1335×826).

**B. Janela própria por cima (este protótipo).**

- Prós: isolada (se cair, o HUD segue) e já funciona; tem cadência própria; abre caminho para
  ela sair do palco e andar pela área de trabalho no futuro (layer-shell, monitor inteiro e
  máscara); não toca no HUD.
- Contras: o retângulo fica duplicado e precisa ser sincronizado com o layout do HUD; é preciso
  sincronizar mostrar/esconder (Meta+M, modo gamer, tela cheia) por socket; na camada overlay
  ela cobre tudo no DP-1; são mais ≈90 MB de PSS e um segundo cliente do socket; e são dois
  processos para o autostart e o `install.sh`.

**Recomendação:** **A** para o palco, que é uma peça do layout do HUD e precisa aparecer,
sumir e se alinhar com ele. A `Cena` já desenha em qualquer `QPainter` (`desenhar(p, agora,
area)`), sem depender da janela. **B** fica guardado para quando a Condessa "sair" do palco
(pet livre pela área de trabalho), aproveitando o layer-shell deste protótipo.

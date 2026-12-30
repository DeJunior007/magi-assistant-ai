# Arte da identidade da Ayanami: os pedidos (D14, D15, D16)

O código já espera as peças (`hud/wired/ayanami_pecas.py`). Cada PNG vai, já recortado e sem o magenta, para
`<MAGI_SANTUARIO_DIR>/ayanami/<nome>.png`. Uma peça só aparece com a imagem **e** o dado de verdade; faltando um dos
dois, nada muda. Os lugares no papel (212×191 px em QHD) são provisórios: conferir quando a arte chegar, porque
alguns cartazes por jogo têm objeto do lado esquerdo.

| Arquivo | Tamanho final | Dado de que depende | O dado chega no HUD? |
|---|---|---|---|
| `lacre.png` | 40×40 px | como assinatura: haver estação no ar | sim (o dial) |
| | | como "notícia confirmada": um campo no card | não: o `CardMsg` só tem nível, título, link e fonte |
| `chave.png`, `chave-alerta.png` | 16×32 px | a lista do que ela vigia e o estado de cada item | não: um site caído chega como card solto, sem a lista e sem o "voltou" |
| `lanterna.png`, `lanterna-acesa.png` | 36×56 px | o começo e o fim do lote no node | não |

Quando o dado chegar, é só preencher `cartaz.pecas.chaves = (False, True, …)` e `cartaz.pecas.plantao = True/False`.

**Dúvida para o Pedro.** O D14 diz que o vermelho dela fica só no lacre e no olho; o D15 pede a chave vermelha no
alerta. O pedido abaixo segue o D15, por ser o mais específico.

## Dá para recortar dos cartazes prontos?

- **Lacre:** não. Nenhum cartaz (o de sempre, os 17 por jogo e as folhas da maid-cavaleira) tem um lacre.
- **Tiara:** não como ícone. A corrente e as pontas se misturam com a franja, a asa esquerda está quase toda escondida e
  no papel ela tem uma tinta só. A folha `02-folha-pose1-limpa.jpg` serve de **referência** para o pedido do lacre.

## Pedidos (AI Studio)

Anexar em todos: `02-folha-pose1-limpa.jpg` (a tiara e o traço). Gerar grande, em célula visível, e reduzir por vizinho
mais próximo até o tamanho final.

### 1. Lacre (`lacre.png`)

> Pixel art game prop, a single round red wax seal, seen straight from the front, flat to the viewer. Pressed into the
> wax: the winged tiara from the reference image, simplified to read at tiny size. Irregular wax rim, deep crimson
> with one small highlight. Same pixel art style and dark outline as the reference. Designed on a 20x20 pixel grid,
> final size 40x40 px. Centered, nothing else in the image, no text, no shadow on the background. Solid flat magenta
> background #FF00FF.

### 2. Chaves (`chave.png` e `chave-alerta.png`)

> Pixel art game prop sheet, two versions of the same small old castle key side by side, hanging vertically by its
> ring, bow at the top and teeth at the bottom, seen straight from the front. Left: cold silver-blue steel. Right:
> the identical key, same shape and same position, in glowing alert red. Same pixel art style and dark outline as the
> reference. Each key designed on an 8x16 pixel grid, final size 16x32 px each. Wide empty gap between them, no text,
> no shadow on the background. Solid flat magenta background #FF00FF.

### 3. Lanterna de plantão (`lanterna.png` e `lanterna-acesa.png`)

> Pixel art game prop sheet, two versions of the same small night-watch lantern side by side, hanging from a hook by
> its handle, seen straight from the front. Dark steel frame with silver-blue edges and tiny wings on the cap. Left:
> unlit, dark glass. Right: the identical lantern, same shape and same position, lit with a pale cold-white flame,
> light only inside the glass. Same pixel art style and dark outline as the reference. Each lantern designed on an
> 18x28 pixel grid, final size 36x56 px each. Wide empty gap between them, no text, no glow or shadow on the
> background. Solid flat magenta background #FF00FF.

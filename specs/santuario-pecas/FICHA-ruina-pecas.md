# Ficha — peças da ruína a gerar (1ª da ordem D28)

Para a próxima rodada de arte no AI Studio. **Nada foi gerado ainda nesta ficha.** Vale a D24: toda peça vem
**apagada** e em luz neutra; quem acende é o HUD (`hud/wired/santuario_luz.py`).

- **Saída:** `~/Documentos/condessa-pet/pixel-art/fonte/santuario/pecas-v2/ruina/<camada>/<arquivo>.png`, RGBA, alfa 0 ou
  255, **no tamanho exato da caixa** (ou um múltiplo com a mesma proporção).
- **Referência:** o recorte do `ambiente.webp` na caixa + 48 px, ampliado 2× sem suavizar. Os que já existem estão em
  `pecas-v2/fontes/ref-*.png`. Guardar também o prompt e a saída bruta lá (`prompt-ruina-*.txt`, `bruta-ruina-*`).
- **As brutas de hoje** (`bruta-base-estrutura.jpg`) foram feitas acesas: servem de referência, não de peça.
- **Depois:** `santuario_pecas_tema.py <pasta>/ruina --nome ruina --luz '#ffb060'` (confere); com `--instalar`, instala
  fora do repo. Só vai para a tela quando o Pedro escolher no menu.

## Textos comuns

**A — começo de toda peça:**

> Use this pixel art crop only as a reference for shape, proportions, angle and pixel size. Draw ONE object only,
> complete and isolated, same front view, same proportions, same outline. Neutral overcast daylight, white diffuse
> light, every lamp OFF, no colored light painted on any surface, no glow, no cast shadow. Same pixel art style with the
> same fine pixel size, dark outline, crisp hard edges.

**B — fim de toda peça:**

> Background: one flat pure green (#00FF00) everywhere, also inside every gap and hole. No sky, no floor, no wall, no
> characters, no text, no blur, no gradient. Centered, upright, not tilted, filling about 85% of the image.

O verde serve só de máscara. A planta é verde: nas peças com folha, trocar `#00FF00` por **magenta puro `#FF00FF`**.

## Cenário (pasta `cenario/`)

Caixa em px QHD (x, y, largura, altura).

| ordem | arquivo | caixa | referência | meio do prompt (entre A e B) | o que não pode mudar |
|---|---|---|---|---|---|
| 1 | `estrutura.png` | 0, 0, 2560, 1440 | `ref-estrutura.png` | ver o texto próprio abaixo | piso y 925–999, viga y 542–585, as 3 aberturas |
| 2 | `escada.png` | 1850, 565, 128, 423 | `ref-escada.png` | The wooden ladder: two straight rails and the SAME NINE rungs at the same relative heights, solid and unbroken. | degraus y 617, 663, 694, 730, 755, 795, 843, 892, 944 |
| 3 | `guarda-corpo-cima.png` | 790, 440, 1215, 102 | `ref-guarda-corpo-cima.png` | The long wooden balcony railing: top rail, evenly spaced turned balusters with clear gaps between them, same number of balusters. | topo y 449; quanto de grade cobre (± 5%) |
| 4 | `guarda-corpo-baixo.png` | 790, 861, 1060, 65 | `ref-guarda-corpo-baixo.png` | The low wooden railing seen behind the floor: top rail and short balusters. | topo y 862, pé y 925 |
| 5 | `quiosque.png` | 1630, 769, 115, 216 | `ref-quiosque.png` | The computer kiosk with keyboard and monitor: screen turned OFF, dark glass, no icon. | tela (1651, 769, 71, 53), teclado y 834–860, pé y 984 |
| 6 | `lanterna-cima-esq.png` | 951, 177, 82, 183 | `ref-lanterna-cima-esq.png` | The hanging iron lantern with its chain up to the top, UNLIT: dark empty glass, no flame. | gancho (992, 177), vidro (971, 296, 42, 44) |
| 7 | `lanterna-cima-dir.png` | 1510, 183, 72, 179 | recortar | the same lantern design as the first, UNLIT | gancho (1546, 183), vidro (1530, 298, 32, 44) |
| 8 | `lanterna-poste-esq.png` | 793, 614, 79, 156 | recortar | The wall lantern hanging from a small bracket, UNLIT | gancho (823, 614), vidro (813, 691, 39, 59) |
| 9 | `lanterna-poste-meio.png` | 1471, 614, 76, 135 | recortar | same wall lantern, UNLIT | gancho (1508, 614), vidro (1491, 696, 36, 33) |
| 10 | `lanterna-poste-dir.png` | 1804, 616, 62, 140 | recortar | same wall lantern, UNLIT, drawn whole | gancho (1832, 616), vidro (1824, 708, 22, 28) |
| 11 | `lanterna-parede-dir.png` | 2002, 628, 76, 129 | recortar | same wall lantern, UNLIT | gancho (2037, 628), vidro (2022, 696, 36, 41) |
| 12 | `vaso-cima-esq.png` | 796, 335, 107, 114 | `ref-vaso-cima-esq.png` | One terracotta pot with a broad-leaf plant. | pé (849, 427) |
| 13 | `vaso-cima-meio.png` | 1583, 406, 97, 78 | recortar | One small leafy plant, only the part above the railing. | pé (1631, 452) |
| 14 | `vaso-cima-dir.png` | 1847, 255, 137, 197 | recortar | One tall plant in a terracotta pot. | pé (1915, 408) |
| 15 | `vaso-baixo-esq.png` | 859, 758, 94, 175 | `ref-vaso-baixo-esq.png` | One terracotta pot with a spiky plant. | pé (906, 864) |
| 16 | `vaso-baixo-dir.png` | 1757, 796, 97, 165 | recortar | One terracotta pot with a bushy plant. | pé (1805, 908) |
| 17 | `vasinhos.png` | 793, 488, 1087, 57 | recortar, um de cada vez | Two small pots, one at the far left and one at the far right; nothing between them. | (793, 488, 65, 51) e (1855, 490, 25, 55) |
| 18 | `correntes.png` | 1064, 177, 424, 99 | recortar | Two pairs of iron chains hanging from small ceiling brackets. | descem até y 276, atrás da placa |
| 19 | `estandarte.png` | 1592, 186, 118, 185 | recortar | The hanging cloth banner with the cat emblem, neutral magenta cloth. | barra em y 186 |
| 20 | `sakura.png` | 600, 152, 397, 177 | recortar | The cherry blossom branch with pink flowers, entering from the left. | copa (782, 172, 208, 116) |
| 21 | `flores.png` | 2387, 1000, 173, 390 | recortar | The flowering bush: pink and purple flower clusters, leaves. | os 4 cachos e a planta florida |
| 22 | `braseiro.png` | 1096, 893, 126, 96 | o `braseiro.png` de hoje | The round iron and wood brazier with cold dark coals, NO fire, no embers. | borda da frente y 917, chama (1161, 921) |
| opc. | `escada-lateral.png` | 2310, 500, 135, 670 | recortar | The wall ladder on the right. | — |
| opc. | `trepadeiras.png` | 0, 130, 2557, 1310 | — | fica para depois (D7) | — |

**Vidro aceso (opcional, por lanterna):** com a apagada aprovada, na mesma conversa: *"Same image, change ONLY the glass: lit
from inside with a warm flame. Do not move anything."* → `lanterna-<nome>-acesa.png`, mesma caixa. Só o vidro é usado. Sem
ela, o HUD pinta o vidro por código.

**Texto próprio da `estrutura` (no lugar de A e B):**

> Edit this pixel art image. Keep the exact same canvas size, composition, perspective and pixel positions; do not move,
> rescale or restyle anything that stays. The flat green areas are empty openings: keep them flat pure green (#00FF00).
> Show ONLY the empty bare architecture of this two-level balcony: stone and brick walls, wooden ceiling, wooden posts and
> diagonal braces, the thick beam of the upper floor, the plank floor of the lower level with its stone front edge, and
> the stone foundation. REMOVE every object: plants, pots, vines, moss, flowers, pink tree, lanterns, chains, ropes,
> banner, computer, both ladders and both railings. Where an object was in front of an opening, fill with the same
> green; where it was in front of wall, post or floor, repaint the same material continuing behind it. RELIGHT the whole
> scene as neutral overcast daylight: white diffuse light, no orange light on planks, posts or walls, no glow, no light
> pools. Same pixel art, same fine pixel size, crisp edges. No text, no characters.

## Fundo (pasta `fundo/`), 2560×1440 cada, opaco

Referência: o `ceu.webp` de hoje. **A mesma silhueta nos três**; sem sol, lua, estrela grande, nuvem, chuva nem pássaro (são
peças vivas). Só x 823–1910, y 169–867 aparece.

| arquivo | prompt |
|---|---|
| `ceu.png` (noite) | Edit this pixel art image. Keep the exact same skyline and pixel positions. REMOVE the moon and the clouds and continue the night sky gradient behind them. Same purple night palette, a few lit windows. No text. |
| `ceu-tarde.png` | Edit this pixel art image. Keep the exact same skyline and pixel positions. Change ONLY the light: dusk, orange and pink horizon fading to purple above, buildings as dark purple silhouettes, the first windows lit. No sun, no clouds, no text. |
| `ceu-dia.png` | Edit this pixel art image. Keep the exact same skyline and pixel positions. Change ONLY the light: clear day, light lavender-blue sky, buildings pale with soft haze, windows not lit. No sun, no clouds, no text. |

As duas de baixo partem da `ceu.png` **já aprovada**, não do `ceu.webp`.

## Gráficos

A ruína usa as molduras de hoje: não há peça a gerar.

## Ordem sugerida e conferência

1. `estrutura` (se a luz laranja não sair, parar e mostrar ao Pedro) → `lanterna-cima-esq` apagada → `guarda-corpo-cima` e
   `escada`. São as quatro que provam a técnica.
2. O resto do cenário, depois os três céus.
3. O que olhar em cada peça: grade de pixel igual à do quarto, sem laranja pintado, sem franja de verde ou magenta, sem
   pixel translúcido. A T1 confere caixa, âncoras, buracos e aberturas; **não** confere cor, franja nem costura de cor.

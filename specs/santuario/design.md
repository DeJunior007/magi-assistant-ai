# Design — Santuário

Implementa [requirements.md](requirements.md). Coordenadas em **px QHD** (2560×1440, a tela do DP-1)
salvo indicação; a grade do mockup (1672×941, × F = 1920/1672) continua valendo para os textos.
Números marcados com ≈ foram medidos nas camadas em 2026-11-26 (alfa do `2-ambiente.png`) e são
refinados na tarefa **M1**.

## 1. Hoje (o que muda)

| peça | hoje (palco pixel) | no santuário |
|---|---|---|
| fundo | `palco/fundo.webp` + `frente.webp`, recorte do centro, véus | `1-ceu` + `2-ambiente` + `3-molduras`, tela inteira |
| cards | desenhados por código (`main_screen`, `kit`, `theme.PX_*`) | molduras da arte; só textos, barras e gráficos por código |
| céu vivo | `cenario_ceu` com máscaras da arte antiga (lua, janelas, sakura) | mesmo sistema, máscaras novas + sol/lua como peças (I2) |
| luzes | `cenario_luzes`: 1 lanterna, tela do PC | 6 lanternas, tela do terminal (I7) |
| vento | `cenario_vento`: estandarte, 2 plantas | estandarte do gato, plantas dos dois andares |
| partículas | `cenario_particulas`: pétalas das sakuras, vagalumes | pétalas da árvore rosa (canto de cima à esquerda), vagalumes |
| Condessa | pontos `casa/fogueira/parapeito/pc`, pisos `ponte/deck`, troca no bastidor | pontos novos (§3), pisos `baixo/cima`, troca pela escada |
| balão | fixo (`palco.BALAO`) | acima dela, preso à área livre (I5) |

O que **não** muda: o player (`sprites.py`), as regras de encadeamento, o `diretor` (só a tabela de
pontos e o passo "trocar de andar"), as folhas da Condessa e da gata, o `Typewriter`, os dados.

## 2. Arquitetura

```
hud/wired/
  santuario.py          camadas (carregar, graduar pela hora, cache por tamanho/hora) — o "palco" novo
  santuario_layout.py   caixas internas + tabela de textos (vinda do layout.js do artefato) — sem Qt
  santuario_pontos.py   pisos, limites, escada, pontos e pontos da gata — sem Qt (só números)
  tela_santuario.py     a tela: desenha camadas, textos, gráficos, balão; hit_test; liga ator/elementos
hud/images/santuario/
  ceu.webp, ambiente.webp, molduras.webp (+ mascaras/*.png, luzes/, vento/, astros/)
hud/fonts/
  MAGIPixel.ttf, Jersey10-Regular.ttf, DotGothic16-Regular.ttf (+ OFL)
```

- A `tela_santuario` segue o mesmo protocolo do `MainScreen` (o `gamerhud` escolhe uma ou outra pela
  chave `[hud] tela`, D1), com `scene_tick`, `paint`, `hit_test` e os grupos de repintura.
- O ator (`condessa_ator`) e os elementos (`condessa_pontos`, `pikachu`, cenário) já desenham em
  qualquer `QPainter`. Eles passam a ler a geometria de um **módulo de pontos** injetado
  (`condessa_pontos` hoje, `santuario_pontos` no santuário) em vez de constantes do palco antigo.
  É a mudança mais delicada: ver tarefa **C1**.
- As camadas ficam no tamanho do monitor (D3), reamostradas uma vez por `hud/tools/santuario_camadas.py`
  (cópia do `santuario_camadas.py` de `condessa-pet/pixel-art`, mais a exportação para webp e as máscaras).

## 3. Geometria (≈, QHD)

```
y  175 ─── teto de cima ──────────────────────────────────────────────
   202–447 abertura de cima (céu; sol/lua passam aqui)   lanternas penduradas até y ≈ 360
   447–540 guarda-corpo de cima
   ≈545 ── PISO DE CIMA  x ≈ 800 … 2000 ──────────────┐ topo da escada x ≈ 1860–1980
   ≈617 ── viga entre os andares                       │
   654–861 abertura de baixo (cidade)                   │ escada
   861–950 guarda-corpo de baixo                        │
   ≈975 ── PISO DE BAIXO x ≈ 870 … 1860 ───────────────┘ pé da escada
  1023+    painéis LOAD HISTORY / UNIT SPEC (molduras)
```

| ponto | piso | x ≈ | o que ela faz |
|---|---|---|---|
| `casa` | baixo | 1300 | idle, gestos, fala |
| `terminal` | baixo | 1690 (quiosque 1630–1745) | rotina `pc`: de costas, digitando (`costas2`) |
| `parapeito` | baixo | 930 | debruçada para a esquerda (`terreno`, D5) |
| `escada-pe` / `escada-topo` | baixo / cima | 1920 | `escada:*` (D9) |
| `varanda` | cima | 1250 | chá, pétala, olhar a lua (virada) |
| `braseiro` | cima | 1550 | noite: sentar, cochilar, dormir (folha `fogueira`, D4) |

Gata: ao lado dela, do lado de dentro do piso (`GATA_PONTOS` novo). Pikachu: chega pela escada.
Balão: centro x na cabeça dela, base 20 px acima da cabeça, preso a `x 800…2180`, `y 180…` (I5).

## 4. Parallax, céu vivo, sol e lua

Foram para o SDD `specs/santuario-vivo/` (aprovação de 2026-11-27). Aqui só fica o contrato: o
`santuario.py` expõe o deslocamento do plano do ambiente `(dx, dy)`, e o ator, os pets e as peças do
plano dela somam esse deslocamento. As molduras e os textos ficam parados.

## 5. Textos (D7, D8)

`santuario_layout.TEXTOS` = lista de `(x, y, tamanho, fonte, chave, cor, alinhamento)`, na grade do
mockup, gerada a partir do `layout.js` (caixas no comentário dele). As chaves apontam para os mesmos
dados do `main_screen` (`data.py`). Gráficos (LOAD HISTORY, sparkline da rede) e barras do MAGI SYSTEM
reaproveitam o desenho do `main_screen`, com as caixas novas. Conferência:
`hud/tools/santuario_check.py` renderiza 1672×941 e 2560×1440 e falha se algum texto sai da caixa.

## 6. Ordem e paralelismo

Ver [tasks.md](tasks.md). A tela nova vira o padrão já na I1 (aprovação, D1); a `"pixel"` fica de reserva.

## 7. Riscos

- **Constantes do palco antigo espalhadas** (`palco.CROP_SRC`, `arte_base`, `PONTOS`, faixas fixas no
  `cenario_*`): injetar a geometria (C1) antes de mexer nos pontos, com os testes atuais verdes.
- **Escada**: a folha `escada` ainda não foi importada (`hud/tools/condessa_temas.py`) nem calibrada
  (`ref`/`apoio` contra o idle 7). Se a perna escorregar no degrau, o ajuste é na folha (F).
- **Parapeito**: o braço da folha `terreno` foi feito para o pilar de pedra; o corrimão de madeira pode
  ficar em outra altura (D5).
- **Escala 0,93** das camadas: os "pixels" da arte ficam com 5,33 px; sol/lua/itens têm que cair na mesma
  grade (como os `cenario/itens` hoje).
- **Papel da rádio** (personagem de terceiros): fora do repo (D6).

# Santuário — a tela principal do HUD

A varanda de dois andares ("Painel Cyberpunk na Varanda Noturna") é a tela padrão desde 2026-11-27
(`[hud] tela = "santuario"`, ou `MAGI_HUD_TELA`). Este documento é o mapa: o que está em cada camada, quem
anima o quê e onde mexer. O detalhe fica nas docstrings dos módulos e nos SDDs:

| SDD | Assunto |
| --- | --- |
| `specs/santuario/` | as camadas, os textos em MAGI Pixel, a Condessa e os pets no quarto novo |
| `specs/santuario-vivo/` | céu por hora, câmera e parallax, vento, pétalas, vagalumes, braseiro vivo |
| `specs/santuario-pecas/` | o quarto em peças trocáveis e os temas (molduras, fita de LED, troca animada) |
| `specs/santuario-luz/` | a luz com shaders na GPU (lanternas, sombras, reflexos, chuva, sol e lua) |
| `specs/santuario-cenario-inteiro/` | cenários inteiros de jogo (Night City, Lumiose) |
| `specs/santuario-telas/` | as telas dos computadores (quiosque, netrunner, terminal da Lumiose) |

Tudo é medido em **px QHD** (2560×1440). O código antigo do palco usa a **base 1920**; a conversão é
`santuario_pontos.base()` (× 0,75) e `BASE_K`.

## Camadas e planos

1. **céu** (`ceu.webp`): anda mais que o quarto no parallax.
2. **ambiente** (`ambiente.webp`): o quarto. Anda pouco (plano `"ambiente"`).
3. **elementos do palco**: ela, os pets, os itens e tudo o que é vivo. Cada elemento declara o `plano` e a
   `camada` (`"fundo"`, `"frente"`, ela, `"cima"`).
4. **molduras** (`molduras.webp`, com alfa): as caixas dos textos e o card da rádio. Ficam paradas
   (plano `"molduras"`).
5. **textos, barras e gráficos** (`santuario_textos` sobre a tabela `santuario_layout`).
6. **balão** de fala e cartões.

A ordem exata e o parallax estão na docstring de `hud/wired/tela_santuario.py`. A câmera é
`santuario_camera` (segue ela e o mouse; um passo da câmera repinta a tela inteira uma vez).

## Duas pinturas: GPU e CPU

- **GPU** (`[hud] luz = "gpu"`, o que roda hoje): `santuario_gpu_luz.LuzGpu` pinta o quarto iluminado
  (`REC` = 690, 150, 1420×870) fora da tela, com OpenGL 3.3 (`santuario_gpu`, `santuario_gpu_shaders`), e
  cola o quadro no lugar do fundo e da cena. Os elementos do palco são pintados nas camadas dela:
  `"ela"` (recebe a luz do quarto) ou `"vivo"` (luz própria: a chama, as fagulhas, as pétalas, os
  vagalumes, as telas; `TelaSantuario._tem_luz_propria`, ou `luz_propria = True` no elemento). Os sujos do
  palco dentro do `REC` viram o próximo quadro da GPU; **os de fora** (o canto, o musgo) continuam pedindo
  a repintura deles. Tetos: 2% de GPU e 400 MB de VRAM; `santuario_gpu_vigia` desce o fps ou desliga.
- **CPU** (`"cpu"`, ou a GPU caída): a pintura de sempre, com a chuva de `santuario_chuva_cpu` e as nuvens
  de `santuario_nuvens`.

Os mapas que a GPU lê (`mapa-profundidade`, `mapa-atras`, `mapa-quarto`, `mapa-vento`) ficam em
`hud/images/santuario/`; a origem de cada um está no `README.md` de lá.

## O que é vivo

| O quê | Onde | Notas |
| --- | --- | --- |
| céu e ambiente pela hora, véu da madrugada | `santuario_ceu`, `santuario_gpu_horas` | receitas por hora na GPU |
| sol, lua (fase real) e sombras | `santuario_astros` | |
| chuva, reflexos no piso, trovoada | `santuario_clima`, shaders | `MAGI_CHUVA=0.7` força chuva (ou `0.7,trovoada`) |
| nuvens pela cobertura real | `santuario_nuvens` | |
| vento: estandarte, 6 lanternas, 5 vasos, sakura, 3 fios da viga | `santuario_vento` (GPU) | máscara `mapa-vento.png`; 16 peças no máximo (`N_MAX`) |
| vento: flores do canto de baixo à direita | `santuario_vento_canto` (CPU) | fora do `REC`; cache de blocos por peça |
| vento: musgo das molduras | `santuario_vento_musgo` (CPU) | depois das molduras; parado em calma |
| pétalas e vagalumes | `santuario_particulas` | ~10 repinturas/s por pétala viva |
| braseiro: chama, fagulhas, fumaça | `condessa_pontos.Braseiro`, `santuario_brasas` | só com o fogo aceso |
| telas dos computadores | `santuario_telas` | capturas do jogo aberto; folhas de gênero em `~/.local/share/magi/santuario/telas/` |
| bandeiras Pokémon, líder, enfeites por gênero | `santuario_bandeiras`, `santuario_lider`, `santuario_enfeites` | |
| cenário inteiro (Night City, Lumiose) | `santuario_elementos`, `santuario_animados`, `santuario_neon`, `santuario_voos` | |
| troca de tema e magia | `santuario_troca`, `santuario_finais`, `santuario_mudanca` | nada muda seco |

O vento é um só por tela (`vivo_tecnica.Vento`, V6): calma com balanço leve e rajadas a cada 20–60 s, que
chegam antes do lado esquerdo. Elemento que precisa dele e nasce fora da tela declara `quer_vento` e
recebe o da tela no `scene_tick`.

## Mexendo na arte ou nas caixas

A arte nova vem do AI Studio com a referência do quarto; o código só recorta, limpa e mede. Mudou a arte ou
uma caixa medida, rode de novo a ferramenta do que depende dela (todas com `.venv/bin/python -I`, que tem o
scipy):

| Mudou | Rodar |
| --- | --- |
| a arte inteira do quarto | `hud/tools/santuario_camadas.py`, depois `santuario_recortes.py` |
| o ambiente (profundidade, sombras) | `hud/tools/santuario_profundidade.py`, `santuario_assar_luz.py` |
| uma peça do vento, uma caixa de musgo, um fio | `hud/tools/santuario_vento_mascara.py [--previa PASTA]` |
| o braseiro | `hud/tools/santuario_braseiro.py` |
| as molduras | `hud/tools/santuario_molduras_consertos.py` |
| a `[geometria]` de um tema | `hud/tools/santuario_pecas_tema.py` (sem `--instalar` primeiro; reconfere o hash) |

Os testes conferem que cada mapa é o que a ferramenta faz da arte de hoje.

## Custo

Orçamento do `specs/santuario-vivo/design.md` §9: com a tela parada, ≤ 2% de um núcleo; de dia ≤ 15
repinturas parciais/s, à noite ≤ 40. Medir com `hud/tools/santuario_tela_check.py` (pintura da CPU, fora da
tela) e, de verdade, a CPU do processo do HUD aberto. A medida de 2026-12-10 está em
`specs/santuario-vivo/tasks.md` (F0).

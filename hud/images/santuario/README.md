# Imagens do santuário

Tudo em px QHD (2560×1440), 1:1 com a tela. A arte vem do AI Studio (Nano Banana) a partir de um recorte do
quarto (R-ARTE do `specs/santuario`); as ferramentas só recortam, limpam e medem. As fontes (jpg do AI
Studio, máscaras verdes, prompts) ficam fora do repo, em `~/Documentos/condessa-pet/pixel-art/fonte/`.

| Arquivo | O que é | Feito por |
| --- | --- | --- |
| `ceu.webp` | o céu (uma cidade, um horizonte, lua e estrelas) | `hud/tools/santuario_camadas.py` |
| `ambiente.webp` | o quarto, com alfa nas aberturas do céu | `santuario_camadas.py`, recorte refeito por `santuario_recortes.py` |
| `molduras.webp` | as caixas dos textos e o card da rádio, com alfa | `santuario_camadas.py`, consertos de `santuario_molduras_consertos.py` |
| `frente-cima.png` | o guarda-corpo de cima, que passa na frente de quem está no andar de cima | `santuario_recortes.py` |
| `braseiro.png`, `braseiro-frente.png` | a bacia do braseiro e a borda da frente dela (tampa a base da chama) | `santuario_braseiro.py` (AI Studio, prompts 56 e 57) |
| `mapa-profundidade.png`, `mapa-atras.png` | a profundidade do quarto para a luz na GPU | `santuario_profundidade.py` |
| `mapa-quarto.png` | o que é parado, assado: sombras sem sol e lua, contato | `santuario_assar_luz.py` |
| `mapa-vento.png` | dona de cada px no recorte da GPU (o índice + 1 da peça em `santuario_vento.objetos()`) | `santuario_vento_mascara.py` |
| `mapa-vento-canto.png` | o mesmo, para as flores do canto (`santuario_vento.CANTO`) | `santuario_vento_mascara.py` |
| `mapa-vento-musgo.png` | o mesmo, para os tufos de musgo das molduras (a tela inteira) | `santuario_vento_mascara.py` |

Os mapas dependem da arte: mudou o `ambiente.webp` ou as `molduras.webp`, rode de novo as ferramentas dos
mapas (todas com `.venv/bin/python -I`). Os testes acusam um mapa que não bate mais com a arte.

O papel preso no card da rádio é arte de terceiros e **não está aqui**: o HUD o lê de
`~/.local/share/magi/santuario/papel.png`. As folhas das telas dos computadores e os temas de jogo também
ficam em `~/.local/share/magi/santuario/`.

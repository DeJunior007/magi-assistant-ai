# Scripts Blender da Condessa pet

Rodam só no Blender 5.2.3 extraído (`~/.local/opt/blender-5.2.3/blender -b --factory-startup --python <script> -- --saida <dir> [--v N]`).
O arquivo-base (modelo "Cute Anime Girl") é do Pedro, de uso pessoal, e fica fora do repo; versões, licença
e como rodar estão em [`docs/condessa-pet/base.md`](../../../docs/condessa-pet/base.md).

- `comum.py` — checagem de versão, add-on VRM fixado (URL + sha256), argumentos, pastas de saída.
- `b1_base.py` — B1: bonecão zero (corpo + rosto), roupa/cabelo na coleção `referencia`, ossos humanoides do VRM.
- `render.py` — folha de renders (frente, 3/4, lado, costas, contornos sobre a ficha 04, rosto x ficha 01, larguras).
- `alvo_silhueta.py` — B1 v5: máscaras-alvo das fichas neutras 18/19 (fora do Blender: Pillow + numpy).
- `b1_ajuste.py` — B1 v5: ajuste por fatias da silhueta (braços, alturas, Δx/Δy por linha, cabeça pela 19), IoU e folha.
- `b1_v6.py` — B1 v6: corpo por fatias (v5) e cabeça original só com transformações suaves (escala global, orelhas pelo centro), mãos abertas, materiais toon originais.

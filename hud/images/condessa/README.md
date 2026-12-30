# Folha da Condessa (pixel art)

`condessa-sheet.png` + `condessa-sheet.json`: cópia da exportação do Aseprite em
`~/Documentos/condessa-pet/pixel-art/sprites/` (projeto `aseprite/condessa-idle.aseprite`, montado por
`para_aseprite.py`/`aseprite/montar.lua`; roteiro e aprovações em `PLANO.md` e `clipes/*.py` de lá),
copiada em 2026-11-09 para o HUD não depender de um caminho fora do repositório.

- Formato: json-array, layout "packed" (o recorte de cada quadro vem de `frames[i].frame`), quadros
  158×260 sem trim, durações em ms, 22 tags em `meta.frameTags`.
- `condessa-bocas.{png,json}` + `condessa-cabeca.json` (2026-11-10, mesma origem): a boca da fala como
  camada (5 níveis × frente/virada, com `pos`) e, para cada quadro da folha, a cabeça (`frente`, `virada`
  ou `null` = sem boca) e o `dy` dela. O ator cola a boca sobre o quadro atual durante a fala.
- Quem usa: `hud/wired/condessa_ator.py` (desenho; os clipes vêm do diretor, `hud/wired/diretor.py`);
  as regras de encadeamento estão em `hud/wired/sprites.py` (`REGRAS`) e são conferidas
  pixel a pixel em `tests/hud/test_condessa_ator.py`.
- Para atualizar: exporte de novo do Aseprite, copie os dois arquivos para cá e rode
  `.venv/bin/python -m pytest tests/hud/test_condessa_ator.py`
  (se mudar a ordem/duração dos quadros, as exceções de `REGRAS` podem precisar de ajuste).

SHA-256 das cópias:

    7c788c40f93b382e5a05a1cd411046b3aa31b128597c13c664bed3f7d7a23165  condessa-sheet.png
    9b4582e695f5e9ea9eb1f833e666ad2214082e081781b9cd30ae58f64b6b04b7  condessa-sheet.json
    f900e683dc9d96b92c9b480b45fe64224b9a9abb0193391788602a66f7243c0c  condessa-bocas.json
    e43b62e0857070c632987011ef5ab4a4c714f253ad46120fc82ff94c5b5276d3  condessa-bocas.png
    800e32615141fb581e53b6a73af26426531964d8ec7870bf03a657948a3b4922  condessa-cabeca.json

## Temas da onda 2 e a gata (2026-11-11)

Pastas `fogueira/`, `costas2/`, `terreno/`, `comer/`, `expr2/` (Condessa) e `gato/` (a gata Ayanami):
cópias das exportações em `~/Documentos/condessa-pet/pixel-art/aseprite/<tema>/`, feitas por

    .venv/bin/python hud/tools/condessa_temas.py

(re-copiável: rode de novo quando a arte de lá mudar; ele reescreve tudo aqui e imprime os pontos de
encaixe calibrados). Cada tema vira `<tema>-sheet.png` + `<tema>-sheet.json` no formato json-array do
Aseprite (o mesmo da folha oficial), com:

- quadros copiados pixel a pixel (nada reamostrado; quadros idênticos dividem o recorte), as tags com os
  nomes originais (o ator põe `tema:` na frente) e o ms de cada quadro;
- `frames[i].ref`: o **ponto de encaixe** do quadro no canvas dele (x do corpo, linha do chão), o ponto que
  o ator cola na posição dela no palco. Calibrado contra a folha oficial (ref (79, 255) no idle 7): o
  `sentar[0]` da fogueira é o idle-virada 7; o `virar-costas[0]` é a `piscada[0]`; o fim das expressões é
  o idle 6. Terreno e comer não têm quadro em comum com a oficial: alinha a cabeça e o chão (o ator passa
  por um dissolve pontilhado curto nessas entradas);
- `meta.magi`: posição do fogo e da luz da fogueira e do pilar do parapeito relativas ao ref, repousos,
  origem e SHA-256 dos arquivos de origem.

Não entram: o andar da gata e o `andar2` (vão ser refeitos) e `ayanami/` (carinho/colo, reprovado). A
`escada/` entrou na C4 do santuário (abaixo). Quem usa: `hud/wired/condessa_ator.py` (folha montada: `hud/wired/folhas.py`),
`hud/wired/condessa_pontos.py` (pontos, fogueira, parapeito, gata) e as rotinas de `hud/wired/diretor.py`.
Conferência: `tests/hud/test_condessa_pontos.py` e `hud/tools/condessa_pontos_check.py` (prévias e custo).

`cenario/itens.{png,json}` (2026-11-12): a fogueira (base, chama de 8 quadros com faíscas, luz) e o pedestal
do parapeito **no padrão do palco**: 1 px = 1 célula da arte (480 na largura), paleta tirada do próprio
cenário (pedras da torre, madeira da cerca, vidro da lanterna, contorno escuro), pé de sombra de 1 célula.
Feitos por `.venv/bin/python hud/tools/condessa_cenario_estilo.py` (rode depois do `condessa_temas.py`);
o HUD cola cada célula nas bordas da grade do fundo e gradua pela hora como a camada da frente.

## Escada (santuário C4, 2026-11-27)

`escada/escada-sheet.{png,json}`: a folha `~/Documentos/condessa-pet/pixel-art/aseprite/escada/`
(`escada-sheet.png` + `escada.json`, roteiro em `clipes/escada.py` de lá), importada pelo mesmo
`hud/tools/condessa_temas.py` (re-copiável). Tags: `subir-escada`, `subir-escada-ciclo`, `chegar-topo`,
`descer-escada`, `descer-escada-ciclo`, `sair-escada`. O `ref` de origem é um ponto do **mundo** (o pé da
escada, o degrau do começo da volta, o topo da beirada); aqui ele vira o ponto de encaixe do HUD:

- `subir-escada[0]` e o último do `sair-escada` são quadros do loop `costas` do costas2 (calibrado contra a
  `piscada` oficial = idle 7 em pé no chão): `dc` = (+30, 0), ela fica 30 px à direita do centro da escada;
- o último do `chegar-topo` (em pé lá em cima, virada) casa a cabeça e o chão com o idle-virada 7 (não há
  quadro idêntico; o ator passa por um dissolve curto): `dt` = (−22, 0). O `descer-escada` começa nele;
- nos ciclos (e no quadro de escalar do começo do `chegar-topo`/fim do `descer-escada`) o ref fica na linha
  do **apoio** e `meta.magi.quadros[i]` = [grupo, degrau, apoio x, apoio y]: o ator cola o apoio no degrau
  j da escada do quarto (o pé não escorrega) e acerta o passo para o apoio do escalar cair 203 px
  (`beirada_px`) abaixo do piso de cima (~52 px QHD por degrau, 2 voltas no QHD).

Quem usa: `condessa_ator` (`escada:subir<n>`/`escada:descer<n>`, regras `manual`), `geometria.TrocaEscada`.
Conferência: `tests/hud/test_santuario_escada.py` e `hud/tools/santuario_condessa_check.py --escada`.

SHA-256 (origem → cópia):

    f1000f4272dcfbcd276d1ab5955d418643fe81d70c3350886d62b053527124d9  origem escada.json
    4e429260e451dc46dd211458d80da8a77b410c8acc2da16410084a5dabffb07a  origem escada-sheet.png
    1d8cd610b4603239eda299cdc09c4a47b7e4ae6f14e188920582b5017f97bb66  escada/escada-sheet.json
    f482cdf2ce0f31959f12a3b89a35014a8b00c4259a5948a96b537bc51ed028ce  escada/escada-sheet.png

## Cores do idle (RC1, 2026-12-02)

Nas folhas da onda 2 o `condessa_temas.py` troca, quadro a quadro, as cores que fugiam do idle (`CORES`: sombra
azulada do vestido, cadarços, meia-calça marrom, manchas e verde do casaco, debrum esticado da escada, Pochita
desbotado, meia do costas2). Só cor: alfa, refs e durações não mudam. O cadarço da escada fica como veio. Boa parte
das regras usa caixas no canvas do tema: se a arte de origem mudar de lugar, refaça as caixas. Testes:
`tests/hud/test_cores_rc1.py`. Depois de regravar, rode também o `condessa_frente.py`.

## Braços na frente (2026-12-02)

`condessa-frente.{png,json}`: por quadro, as máscaras do que passa na frente dos acessórios. `quadros`: o peito
(mão no queixo, braços cruzados, onigiri, caneca, joelhos, o rosto deitado) e `ofuda` (o brinco), nas peças do ponto
`pescoco`; `maos` (punhos erguidos), nas da `cabeca`; `simbolos` (pontinhos, "z", brilhos), nas duas. Se as folhas
mudarem (cores inclusive), rode de novo e confira a prévia:

    .venv/bin/python hud/tools/condessa_frente.py --previa scratch/frente

## Sentada no PC (`pcsentada/`, 2026-12-03)

Arte própria dela sentada de costas no quiosque (redução C das folhas aprovadas, cor acertada com a dela em pé), com o
contrato do M4 (`hud/wired/rotinas_vida.py`): `entrar`, `em-pe`, `sentar`, `sentada`, `levantar`, `sair`, `teclar` e
`espreguicar`; `meta.magi.assento_dx` é do ponto `teclado` ao centro do tampo. Montada por
`~/Documentos/condessa-pet/pixel-art/pcsentada/v5/folha5.py`; não passa pelo `condessa_temas.py`.

- O `entrar` e o `sair` são o giro da `costas2` **já espelhado na folha**: a âncora traz `"espelho": true` e a
  `acessorio_camada` vira a peça e as máscaras.
- A âncora vem de fora (`pcsentada/v5/ancora5.py` e `retomada-2026-12-03/sentada/scripts/ancora6.py`); o
  `condessa_ancora.py` a conserva.
- Ela tem quase-pretos que nenhuma outra folha tem: `visual_recolor.IGUAIS` os liga aos tons oficiais.

Conferência: `tests/hud/test_rotinas_pcsentada.py`.

    ce1fc25f30a90d5864bf2fb3f7b49e7f7cc5b588c40c9b885f946b9bdba564c6  pcsentada/pcsentada-sheet.png
    3637380870581a9db213a9180973fe2bd63e0cfa8916b13dc19aa931877d8e23  pcsentada/pcsentada-sheet.json

## O onigiri novo (`comer2/`, V/46)

`comer2/comer2-sheet.{png,json}` + `comer2-sheet-frente.png`: de frente, do idle 7 ao idle 7, 117 quadros (10,5 s), sem
dissolve. Vem de `~/Documentos/condessa-pet/pixel-art/aseprite/comer2/`. A máscara da frente e o roteiro da cabeça
(`meta.magi.roteiro`) vêm com a folha: a âncora e a `condessa-frente` não são medidas nela. Na ordem:

    .venv/bin/python hud/tools/condessa_temas.py --so-comer2
    .venv/bin/python hud/tools/condessa_ancora.py --so-tema comer2
    .venv/bin/python hud/tools/condessa_frente.py

Com a folha, a rotina `onigiri` usa a tag `comer2:comer-onigiri`; sem ela, a `comer:onigiri` de antes. O chá continua
na `comer/`. Conferência: `tests/hud/test_comer2.py`.

## O andar g8 (`andar3/`, 2026-12-08)

`andar3/andar3-sheet.{png,json}`: o andar da IA aprovado pelo Pedro, no lugar do `andar` da folha oficial (que
repetia 4 poses). É o **g8** (o caminho A): os próprios quadros do vídeo de IA dela andando, 18 quadros a 15 fps
(o trecho 21→49, escala ½, paleta do g7, sem nada pintado). Vem de
`~/Documentos/condessa-pet/pixel-art/fonte/sandevistan-andar/g8/quadros-g8/` (já alinhados, a sola na linha 255 e o
olho nas cores do olho oficial), copiados pixel a pixel por `hud/tools/condessa_andar3.py` (re-copiável; `--perfil g7`
refaz o anterior, 16 quadros). Só cor: o rosa da íris que a IA pôs no selo do brinco vira o vermelho do brinco, e o
olho fica tom a tom nas cores do olho oficial (as sementes `2a2e70`/`f29aa8` do recolor, o cílio `140e1b`); o olho
da Rebecca e o do Witcher aparecem nos 18 quadros (na íris alta do quadro 10, a máscara do olho junta as duas
caixas, `visual_recolor.OLHO_EMENDA`). A tag `andar` começa na passagem (as botas juntas, o `ciclo-3`); o `ref` é
(79, 256): a sola fica 1 px abaixo da do idle. `meta.magi.avanco` (px do sprite por quadro: 8 e 7 alternados no
andar, 135 px por volta de 1,2 s, o pé de apoio medido no vídeo) e `meta.magi.emenda` dizem ao `condessa_ator` como
andar e como emendar: o `comecar` e o `parar` oficiais só com os quadros de pés parados (o 389, o passo antigo,
sai) e um dissolve pontilhado de 3 quadros até a passagem e dela de volta (a cabeça do g8 fica a 1–2 px da do
idle). Na ordem:

    .venv/bin/python hud/tools/condessa_andar3.py
    .venv/bin/python hud/tools/condessa_ancora.py --so-tema andar3
    .venv/bin/python hud/tools/condessa_frente.py

Sem a pasta, o andar antigo volta sozinho. Conferência: `tests/hud/test_andar3.py`.

    09a4ebcb3b091c31255edab311292c295ca034497d8cd3936972fd76e273cb1e  andar3/andar3-sheet.png
    1ba207c66a19c0e3c96cbf6bfe04ee2a8c20932b1deee9f6f4e9fc863a2acd89  andar3/andar3-sheet.json

## Cabelo solto (2026-12-30)

`<folha>-cabelo.{png,json}`, ao lado de cada folha dela: as variantes do cabelo de cada quadro, um passo a cada
~80 ms (a onda e o atraso das pontas). Feitas por

    .venv/bin/python hud/tools/condessa_cabelo.py

(`--contato DIR` e `--gifs DIR` só mostram). **Mudou uma folha dela? Rode de novo**: a irmã com outro número de
quadros é ignorada (o cabelo volta a ficar parado) e o `tests/hud/test_cabelo_solto.py` acusa.

- A PNG não é arte: é um mapa com paleta, em que cada código diz de onde o pixel vem no próprio quadro (0 = fica
  como é, 255 = transparente; o resto em `hud/wired/cabelo_solto.py`). As cores dela só servem para olhar.
- No json, `mapas` = `[x, y, w, h na PNG, x, y no canvas do quadro]` e `tags` = os mapas de cada quadro da tag, na
  ordem do tempo (-1 = o quadro como é). `erguer` (fogueira) é o `deitar` ao contrário, que o ator monta.
- Fica de fora a `dormindo-sentada`, que tem o cabelo ao vento próprio (`cabelo-dormindo-sheet`).
- Índices, durações, âncoras e bocas não mudam. A força por tag e as emendas estão no `AJUSTE` e no `PONTAS` da
  ferramenta.

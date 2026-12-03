# Design: roupas da Condessa

> **PROPOSTA (2026-12-02).** Implementa [requirements.md](requirements.md) pelas opções recomendadas em
> [DECISOES.md](DECISOES.md). Onde a resposta do Pedro divergir, vale ela.

## 1. O que existe hoje e serve

| peça | o que faz | serve para roupa? |
|---|---|---|
| `acessorio_regra.Seletor` | jogo aberto → id (correção local, específico, LEGO, gênero, fixos), com espera de 5 s e 2,5 s | sim, é a fonte do jogo |
| `acessorio_camada` + `condessa-ancora.json` | prende um PNG por vista no ponto `cabeca` ou `pescoco`, com espelho, escala e giro | só para peça **rígida**: gorro, gola, cachecol |
| `condessa-frente.{png,json}` | máscara do que passa na frente da peça (braço, mãos, brinco, símbolos) | sim, mas falta o canal das **mechas** (§3.3) |
| `visual_recolor` | troca as cores por material, quadro a quadro; cerca de 29 ms por quadro no visual do Witcher (medida de 30/11) | é a base, mas não sabe o que é vestido, meia nem bota (§2.2) |
| `acessorio_magia` (M2) | 3,0 s para entrar, 2,0 s para sair, pontilhado Bayer e "tcham" | sim, sem mudança: já anima peça e recoloração juntas |
| `CondessaAtor.trocar_acessorio(id, visual, mono)` | **um** id e **um** visual por vez | precisa aceitar a roupa como terceiro item (§3.4) |

## 2. O que foi medido

Script `roupas/scripts/medir.py` (na pasta de arte, fora do repo) sobre as folhas **instaladas** às 23h de 02/12: 1092
quadros, 756 recortes diferentes. As candidatas não instaladas ficam de fora: a sentada no PC (134 quadros, 92 recortes) e o
comer novo (117 quadros, que **substituem** os 103 de hoje). As duas aumentam a conta.

### 2.1 Quadros e desenhos do corpo, por vista

"Vista" é a da cabeça, na `condessa-ancora.json`. "Desenhos do corpo" é quantas figuras diferentes existem abaixo do
pescoço, sem o cabelo, deixando a peça andar ±2 px. Com tolerância de 1%, é quase idêntico; com 3%, muda um detalhe
(Pochita balançando, um dedo); com 10%, é a mesma pose com diferenças que **aparecem**. O agrupamento é guloso: leia como
estimativa, não como mínimo exato.

| vista | quadros | recortes | corpo 1% | corpo 3% | corpo 10% | com braço na frente |
|---|---:|---:|---:|---:|---:|---:|
| frente | 664 | 472 | 73 | 51 | 26 | 154 |
| virada | 152 | 110 | 39 | 34 | 29 | 31 |
| costas | 77 | 36 | 19 | 16 | 8 | 0 |
| sentada | 148 | 94 | 24 | 20 | 17 | 138 |
| deitada | 51 | 44 | 5 | 5 | 5 | 51 |
| **total** | **1092** | **756** | **160** | **126** | **85** | **374** |

- Por folha (3%): oficial 31, expressões 22, fogueira 31, comer 12, costas 12, escada 9, parapeito e pétala 9.
- As tags de fala e a maioria das expressões usam **os mesmos 2 corpos** do idle. O custo está em braço levantado
  (`piscadinha` 10, `pensando` 11, `rindo` 10), andar (8), sentar e levantar (10 e 8), deitar (8) e acordar (10).
- O **cabelo encosta ou passa por cima da roupa nos 1092 quadros**. Nenhuma peça de corpo funciona sem a máscara das mechas.

### 2.2 O que a recoloração de hoje alcança

Quadro 0 do idle (17 609 px opacos), contra uma máscara feita à mão:

| zona | px à mão | o recolor de hoje sabe achar? |
|---|---:|---|
| casaco | 2161 | **só 1037 (48%)**: ele acha o verde claro e perde a sombra |
| borda, emblema e borboletas | 472 | 267 |
| vestido | 2129 | não: branco e cinza também são brinco, olho e presilha |
| meia-calça | 785 | não |
| bota | 967 | não, e parte da bota tem cor de cabelo |

A causa é uma cor só: `011213` (2084 px) é ao mesmo tempo sombra do casaco (1077 px), meia esquerda (266 px) e contorno do
cabelo. Trocar **por cor** só funciona para roupa **escura** (Witcher, Rebecca, Pokémon), porque o erro fica escondido.
Amarelo, branco ou xadrez precisa saber **onde** é o casaco.

### 2.3 Quantos desenhos cada tipo de roupa pede

| tipo | o que muda | por recoloração | com desenho próprio |
|---|---|---|---|
| **casaco no corte de hoje** (chuva, frio, neon, xadrez) | cor, borda, estampa miúda | **0 por roupa**, depois do mapa de zonas | – |
| **capa de chuva nova** (reta, até o joelho) | silhueta inteira | não dá | **126** (3%); 85 aceitando diferenças visíveis; 160 no rigor |
| **pijama no corte de hoje** | cor, estrelas, meia listrada | **0** | – |
| **kigurumi só dormindo** (entra já sentada na fogueira, sai antes de levantar) | silhueta | não dá | **22 a 38** de corpo (3%; intervalo, não contagem exata: 22 só ali, e até 38 se nada se repetir entre as tags), mais o capuz: 2 vistas e as variantes dormindo |
| **kigurumi o dia todo** | silhueta | não dá | 126, mais o capuz |
| **vestido de tema** (haori, vestido longo, sem casaco) | silhueta | não dá | 126, e ainda o braço que hoje está sob a manga |
| **bota ou meia de formato novo** | do joelho para baixo | a cor, sim | 83 a 96 |
| **poncho curto ou gola** | ombros | a cor, sim | 5 a 12 como peça rígida (o cachecol usa 5 PNG; o Red Dead 2, com chapéu e lenço, 12); 142 para acompanhar cada ombro |
| **gorro, capuz, presilha** | cabeça | – | 5 vistas e a variante dormindo (os instalados têm de 3 a 5) |

"Desenho" é um desenho do corpo. Ele cobre vários quadros, mas cada um precisa ser feito, limpo e conferido.

**Cota do AI Studio:** em 02/12 foram salvas 35 imagens, das 12h07 às 18h22, e a cota acabou nessa hora. O limite real não
foi conferido (as não salvas também contam). Com folha 2×2 (4 desenhos) e 2 tentativas por folha:

- kigurumi dormindo: 6 a 10 folhas, 12 a 20 imagens, cerca de meio dia de cota;
- uma roupa de corpo inteiro: 32 folhas, cerca de 64 imagens, perto de 2 dias de cota **só para uma roupa**;
- as cinco da prévia: **zero**.

## 3. Como entra

### 3.1 Três níveis de roupa

1. **Cor** (`zonas`): paletas, bordas e estampas sobre o corpo de hoje. É o padrão.
2. **Peça**: PNG rígido na cabeça ou no pescoço, pelo `acessorio_camada` que já existe.
3. **Corpo**: PNG por desenho de corpo, com lista das tags cobertas. Só para o que valer a pena (o kigurumi).

### 3.2 O mapa de zonas (custo único, tarefa Z1)

`hud/images/condessa/condessa-zonas.{png,json}`: para cada recorte, uma imagem em que cada pixel diz a **zona**. São elas:
casaco, forro e barra de trás, borda, emblema, vestido, barra do vestido, cinto, meia, bota, pele, mão, cabelo, Pochita, brinco
e presilha, contorno, objeto na mão.

- Pinta-se à mão **um** quadro por vista e o resto é propagado: um corpo quase igual herda o mapa deslocado, e o que sobra
  (no máximo 160 desenhos) sai de uma regra mais revisão a olho na folha de contato.
- **Não é arte**: a cor do sprite não muda. É a mesma classe de arquivo da `condessa-frente`.
- Amarra pelo SHA-256 da folha. Folha nova sem mapa = sem roupa naquele tema (nunca roupa errada).
- Troca também o recolor de hoje de "29 ms por quadro" para uma tabela (zona, tom) → cor. Meta ≤ 2 ms, a medir. Os visuais
  do Witcher, da Rebecca e do Pokémon **não** migram nesta onda: estão aprovados pixel a pixel.

**Estampa** (estrela, xadrez): presa ao desenho do corpo, não à tela, senão "nada" quando ela se mexe. Entre corpos
diferentes a estampa salta. Por isso ela é miúda e some nas poses de transição, se aparecer. É o maior risco de aparência e
tem prévia própria (V1).

### 3.3 Camadas, de trás para a frente

peça `atras` → corpo (já com as cores da roupa) → peça de corpo → **mechas da frente** → peça do pescoço → brinco → boca → peça
da cabeça → mãos e símbolos.

O canal novo `mechas` da `condessa-frente` sai do mapa de zonas: cabelo que encosta no corpo, mais 1 px de contorno. Só é
preciso nos níveis 2 (gola larga) e 3.

### 3.4 Código (nada foi feito)

```
hud/wired/roupa_regra.py    sem Qt  Contexto(pedido, jogo, dormindo, clima, hora, tema) → id; espera; motivo no log
hud/wired/roupa_clima.py    sem Qt  lê o clima.json; a busca fica numa thread, como a acessorio_loja
hud/wired/roupa_zonas.py    Qt      mapa de zonas + paleta → fn(QImage) -> QImage (a mesma assinatura do visual)
hud/images/condessa/roupas/<id>.json        paleta, estampa, vistas e tags cobertas (roupa própria)
$MAGI_ACESSORIOS_DIR/roupas/<id>/           roupa de franquia e arte de terceiros
```

- O ator ganha `definir_roupa(fn)`. A ordem é roupa → visual do jogo → troca do Pochita. Com visual de jogo específico, a
  roupa é `None` (D3), e hoje fica igual ao que era.
- O cache de quadros (48) passa a ter a roupa na chave.
- O HUD roda sem scipy: só numpy e PySide6.

## 4. De onde vêm o clima e a hora

**O que existe:** hora, sim (`sky.py`, `santuario_luz.hora_em`, `diretor.NOITE_DORMIR`). **Clima, não:** nenhum código do
HUD, do `magi` ou da `ayanami` lê previsão. O SDD `ideias-assistente` (RV.1, tarefa IV1.1) planeja um worker do
Open-Meteo na Ayanami, e ele não foi feito. O `alerta.clima` é só um nome reservado na lista de mensagens.

**Proposta:** um contrato de arquivo, `~/.cache/magi/clima.json`:

```json
{"em": "2026-12-03T14:00:00-03:00", "temp_c": 19.5, "chuva": "nao|fraca|forte", "vento_kmh": 12, "fonte": "open-meteo"}
```

- **Agora:** uma thread do HUD busca a cada 30 min no Open-Meteo (sem cadastro e sem chave, segundo os SDDs; **conferir os
  termos antes de fazer**), só com a coordenada de 1 casa do `config.toml`. Sem a chave no config, não busca nada.
- **Depois:** quando o worker da Ayanami existir, ele vira a fonte e a busca do HUD sai. A roupa não percebe.
- **Alternativas:** o boletim do aeroporto mais próximo (METAR), que manda só o código do aeroporto, mas não verifiquei o
  serviço; ou nenhuma rede, só o mês e a hora.
- **Limites:** os mesmos nomes do `ideias-assistente`, `frio_c = 12` e `calor_c = 33`. Para roupa são extremos: proponho
  `roupa_frio_c = 16` e `roupa_calor_c = 30` (D6). Sai da faixa com 2 °C de folga, para não ficar trocando.

## 5. Prioridade e convivência

1. **Pedido dele** (menu da bandeja ou voz, mais tarde), até ele desfazer ou virar o dia.
2. **Jogo específico**: o visual e o acessório de hoje. Roupa: só a do próprio jogo (I11, I12).
3. **Dormir**: pijama. Entra quando ela **chega na fogueira**, sai quando levanta de manhã. Nas acordadas curtas com jogo
   aberto ela continua de pijama.
4. **Gênero do jogo** (I9, I10), na ordem do `acessorio_regra`.
5. **Clima**: chuva antes de frio, frio antes de calor.
6. **Tema do cenário** (o da camada `cenario`).
7. **A roupa de sempre.**

Por que o clima ganha do tema: o tema dura semanas e a chuva passa. Quando a chuva acaba, a roupa do tema volta.

**Com os acessórios instalados:**

| id | hoje | com a roupa |
|---|---|---|
| `pokemon` | casaco azul, luvas, Pokébola, boné | igual, sem roupa por cima |
| `witcher` | couro, cabelo prata, olhos, medalhão | igual |
| `cyberpunk` | cores da Rebecca e glitch | igual; a troca continua sendo o glitch |
| `rdr2` | chapéu e lenço, **casaco verde** | pode ganhar I11 |
| `sonserina` | cachecol, **casaco verde** | pode ganhar I12; o cachecol fica por cima |
| `lego` | presilha | combina com a roupa do clima (D4) |
| gêneros | sem arte instalada ainda | roupa e acessório do gênero entram juntos |

- Cabeça e pescoço são **do acessório**. A roupa com capuz ou gola tem a versão baixada.
- O brinco, a presilha e o Pochita ficam em toda roupa, no mínimo à vista.
- O **assento** do PC não muda com a roupa.

## 6. A troca animada

- É a M2 sem código novo de efeito: brilho, faíscas, pontilhado nos pixels que mudam, "tcham". Roupa e acessório na mesma
  troca = **uma** magia.
- Cores por motivo: chuva = azul e branco; frio = branco e azul-claro; calor = dourado; dormir = azul-noite e dourado;
  tema = as duas cores do tema.
- Se o tema do santuário muda junto, a roupa dela muda no **despertar** do final novo (joia e despertar), não antes.
- Ela não para o que está fazendo. Enquanto fala, ou em uma tag que a roupa não cobre, a troca espera (até 30 s; passou
  disso, tenta no próximo repouso).

## 7. Luz (hoje e no shader)

- **Hoje:** a figura já passa por véu e luz depois de montada. A roupa entra antes, no mesmo quadro.
- **Shader:** a textura `ela` do protótipo é a figura pintada pelo ator. A roupa vai junto, sem textura nova.
- **Relevo:** no protótipo a normal dela vem da silhueta. Se um dia vier do desenho, tem de sair do sprite **sem**
  estampa, senão xadrez e estrela viram relevo.
- **Roupa clara:** amarelo, branco e linho estouram perto da lanterna com o bloom. Toda roupa passa por 4 prévias: dia, tarde,
  noite e junto da lanterna.
- **Neon (I13):** a borda é máscara **emissiva**, acesa pelo peso da noite, como os olhos do lobo. Nada de halo pintado.
- **VRAM:** níveis 1 e 2 não criam textura. O nível 3 é lido por quadro. O teto de 400 MB não muda.

## 8. Testes

- Regra: tabela de casos (jogo + chuva + noite + tema), espera, arquivo velho, sem arquivo, sem arte.
- Zonas: cobertura de 100% dos pixels opacos; SHA da folha; corpo igual = mapa igual; nenhuma zona de roupa no rosto.
- Pixels: `MAGI_NO_ROUPAS=1` idêntico a hoje nos 1092 quadros; os três visuais de jogo idênticos a hoje.
- Contato: uma folha por roupa com 1 quadro de cada desenho de corpo, para olhar antes de mostrar ao Pedro.
- Import com o Python do sistema (`test_imports_do_sistema`).

## 9. Riscos

- **Estampa que salta** entre poses (§3.2). Saída: só cor lisa e borda.
- **Mapa de zonas errado** em pose difícil (sentada, deitar, escada). Saída: revisão por folha de contato; a tag fica fora da
  roupa até acertar, com o custo de ela não trocar enquanto a tag está em cena.
- **As folhas novas** (comer, sentada no PC, desenhos do meio) entram depois: cada uma precisa do mapa. Fazer o mapa **depois**
  delas evita trabalho em dobro.
- **A troca do cabelo** refaz mechas, zonas e âncoras. Ver [PLANO-CABELO.md](PLANO-CABELO.md): o mapa do **corpo** se
  aproveita, o do cabelo não.

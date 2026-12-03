# Plano: trocar o cabelo inteiro da Condessa, um dia

> **PROPOSTA (2026-12-02). Nada começa por aqui.** Decisão do Pedro em 02/12: o cabelo **fica o de hoje** por enquanto, a arte
> nova da sentada e do comer segue com ele, e a troca precisa ser bem planejada, "que vai ter que refazer tudo".
> Este arquivo é o plano para quando ele quiser.

## 1. Inventário medido

Folhas instaladas em 02/12 (`roupas/scripts/medir.py`, fora do repo). Cabelo visível em **1092 de 1092 quadros**.
"Desenhos de cabelo" = quantas formas diferentes, presas na cabeça e podendo andar ±2 px; 1% é quase idêntico, 3%
muda um detalhe, 10% é a mesma pose com diferenças visíveis. São estimativas de um agrupamento guloso.

| vista | quadros | recortes | cabelo na figura | desenhos 1% | 3% | 10% |
|---|---:|---:|---:|---:|---:|---:|
| frente | 664 | 472 | 35% | 98 | 52 | 21 |
| virada | 152 | 110 | 36% | 34 | 27 | 19 |
| costas | 77 | 36 | **71%** | 18 | 18 | 9 |
| sentada | 148 | 94 | 39% | 30 | 29 | 17 |
| deitada | 51 | 44 | 41% | 5 | 5 | 5 |
| **total** | **1092** | **756** | | **185** | **131** | **71** |

Os "cerca de 800 desenhos" ditos antes são os **756 recortes** que teriam de ser remontados. Formas de cabelo a **desenhar**
são bem menos: 131 a 185.

**Por folha e tag** (quadros / desenhos de cabelo a 3% que a tag usa; o total da folha não conta repetido):

| folha | quadros | desenhos novos (3%) | tags |
|---|---:|---:|---|
| oficial | 407 | 32 | idle 18/4 · piscada 4/1 · virar 4/2 · idle-virada 18/4 · desvirar 4/2 · bocas 10/2 · falar 39/4 · adormecer 21/6 · dormindo 44/5 · acordar 15/3 · pulinho 19/3 · happy 23/6 · confused 23/5 · alert 22/6 · thinking 25/4 · listening 20/4 · acenar 29/6 · orgulhosa 22/8 · emburrada 23/6 · comecar 7/4 · andar 8/2 · parar 9/4 |
| expr2 | 236 | 14 | surpresa 26/5 · rindo 28/10 · envergonhada 30/5 · triste 29/5 · bocejo 32/10 · brava 29/6 · piscadinha 33/10 · pensando 29/10 |
| fogueira | 176 | 37 | sentar 14/10 · sentada 8/4 · cochilar 15/7 · adormecer-sentada 12/10 · dormindo-sentada 41/2 · deitar 10/9 · dormindo-deitada 41/2 · virar-dormindo 9/5 · acordar 16/12 · levantar 10/7 |
| comer | 103 | 13 | comer-onigiri 46/9 · comer-mastigar 16/3 · tomar-cha 18/3 · cha-segurar 23/3 |
| costas2 | 57 | 11 | virar-costas 11/8 · costas 7/6 · comecar-digitar 7/1 · digitando 14/1 · parar-digitar 8/1 · desvirar-costas 10/7 |
| escada | 57 | 12 | subir-escada 7/4 · ciclo 6/2 · chegar-topo 15/6 · descer-escada 15/6 · ciclo 6/2 · sair-escada 8/6 |
| terreno | 56 | 12 | parapeito-chegar 7/4 · parapeito 7/4 · parapeito-sair 8/3 · petala 34/6 |

Ainda não instaladas, e somam: sentada no PC (134 quadros, 92 recortes) e comer novo (117 quadros, no lugar dos 103).

**O que ninguém desenhou:** o corpo atrás do cabelo. De costas, 71% da figura é cabelo; não existem as costas do casaco.
Cabelo **mais curto ou preso** obriga a desenhar essa roupa em todas as vistas. Cabelo do **mesmo volume ou maior** esconde
o que já estava escondido. É o que mais muda o preço.

## 2. O que depende do cabelo

| o quê | onde | o que acontece na troca |
|---|---|---|
| âncoras da cabeça e do pescoço | `condessa-ancora.json`, `hud/tools/condessa_ancora.py` (8 moldes de cabeça, com o cabelo dentro) | moldes novos, medir os 1092 de novo; a escada de costas usa a marca do cabelo |
| máscara da frente | `condessa-frente.{png,json}` | refazer `maos`, `ofuda` e a parte da mão no rosto |
| recoloração | `visual_recolor` (rampa de 6 tons, máscara por tamanho ≥ 300 px, mecha clara `c02d81`), `visual_limpeza`, `visual_olho` | Witcher (prata) e Rebecca (menta) conferidos de novo em todas as poses; tons novos quebram as regras da RC1 |
| acessórios da cabeça | boné, chapéu do Red Dead 2, presilha LEGO; e os gêneros aprovados que faltam | outra raiz ou outro volume = outro encaixe; o chapéu usa `esconde` e a queda sobre os olhos |
| cachecol, lenço e medalhão | `pescoco` | as mechas da frente mudam o que aparece |
| presilhas e brinco dela | desenhados no sprite; `D4` das rotinas os espelha | decidir se ficam; a presilha mora numa mecha |
| balanço | `rig.py`: 4 fios com dobra; folhas de tema à parte | fios novos, com as provas de fresta de novo |
| boca da fala | `condessa-cabeca.json` | o `dy` fica; conferir a mecha sobre a boca |
| roupas | `condessa-zonas` (se existir) | o mapa do corpo fica, o das mechas é refeito |
| testes | `test_acessorios_*` (ancora, camada, frente, queda, glitch, magia…), `test_visual_*`, `test_cores_rc1`, `test_condessa_ator` e `test_condessa_pontos` | os que fixam pixels ou SHA precisam de valores novos |
| fora do sprite | retrato da fala (`portrait.py`), logo, gata e a ficha 3D | decidir se ela muda em todo lugar |

## 3. Três caminhos

Contas com a cota observada em 02/12: 35 imagens salvas até acabar (limite real não conferido); folha 2×2 com 4
desenhos e 2 tentativas por folha.

| | A. Penteado por cima | B. Refazer por folhas no AI Studio | C. Rig de mechas |
|---|---|---|---|
| o que é | trança, coque, laço, orelhinhas, franja nova **por cima** do cabelo de hoje, como acessório | cada forma de cabelo redesenhada na figura, a partir do sprite oficial, e colada no corpo de hoje | cabelo novo em peças rígidas (cabeça e fios) por vista, montado por código em todos os quadros |
| desenhos | 5 a 12 por penteado | **131** (a 3%) a **185** | cerca de 8 cabeças (os moldes de hoje), 4 a 8 fios em cada uma das 5 vistas: **30 a 50 peças**, mais os 37 da fogueira que não cabem no rig: **70 a 90** |
| folhas e imagens | 2 a 3 folhas, 4 a 6 imagens | 33 a 47 folhas, **66 a 94 imagens**, 2 a 3 dias de cota | 18 a 23 folhas, 35 a 45 imagens, 1 a 2 dias |
| corpo atrás | não mexe | só se encurtar: some 85 a 126 corpos parciais | idem |
| trabalho à mão | pouco | muito: a sentada no PC precisou de 5 versões para **12** desenhos | médio: scripts e provas do `rig.py` já existem |
| coerência entre quadros | alta | **baixa**: cada imagem inventa o fio; é o "cabelo derretendo" que ele recusou em 09/11 | alta: só translação de pixel inteiro |
| limite | **não tira nem encurta** o cabelo, só acrescenta | qualquer penteado | penteado que balança em poucos pontos |
| volta atrás | desligar | trocar a folha | trocar a folha |

**Recomendação:** **A** para variar (festa, datas, jogos); **C** para troca de verdade, com o AI Studio só para a cabeça de cada
vista e para as poses da fogueira; **B** só nas poses que o rig não alcançar. O `main` e o `expr2` são 643 dos 1092 quadros (59%)
e pedem só 46 dos 131 desenhos: é onde o rig rende mais.

Só trocar a **cor** do cabelo não é nada disso: já existe (Witcher, Rebecca), com 0 desenho.

## 4. Ordem em ondas

Cada onda para num ponto de aprovação. O HUD só troca na última.

| onda | o quê | custo | o Pedro aprova |
|---|---|---|---|
| **H0** | 3 a 4 penteados em **uma** pose (idle), a partir do sprite oficial, com a referência que ele escolher | 2 a 4 imagens | qual penteado, comprimento e cor (C1, C2) |
| **H1** | a ficha: frente, virada, costas, sentada e deitada no estilo do sprite | 2 a 4 folhas | as 5 vistas. **Último ponto barato de desistir** |
| **H2** | redução à grade, rig das mechas e o GIF do `idle` e do `andar` | 1 agente, pouca cota | balanço e limpeza |
| **H3** | `main` e `expr2` montados (643 quadros) numa folha **candidata**, fora do repo | 2 agentes | folha de contato e GIFs |
| **H4** | costas2, escada, terreno e comer (273 quadros) | 2 agentes, 1 dia de cota | folha de contato |
| **H5** | fogueira (176 quadros, 37 desenhos) e sentada no PC | 2 agentes, 1 dia de cota | os GIFs de sentar, dormir e acordar |
| **H6** | âncoras, frente, zonas, recoloração, acessórios e testes contra a candidata | 2 agentes, sem cota | Witcher, Rebecca, boné, chapéu e cachecol nas 5 vistas |
| **H7** | instalar tudo de uma vez, com cópia de segurança, e a troca com a magia dela | 1 agente | no monitor |

## 5. Duas versões convivendo durante a troca

- A versão nova mora **fora do repo**, em `candidata-cabelo/`, com a mesma árvore de `hud/images/condessa/` (folhas, jsons,
  âncoras, frente). Nada se mistura: ou a árvore inteira é a velha, ou é a nova.
- Um seletor só de desenvolvimento (proposta: `MAGI_CONDESSA_DIR`, que **não existe hoje**) aponta o ator para a árvore nova
  nas prévias. O HUD dele continua com a velha até a H7.
- **Nunca** ligar por tema (oficial com cabelo novo e fogueira com o velho): ela trocaria de cabelo ao sentar.
- Se quiser usar antes de acabar, as tags sem arte nova **saem do sorteio** das rotinas. A H5 pronta é o mínimo, porque ela dorme
  toda noite.
- Os nomes das tags, os refs, as durações e o tamanho dos canvas **não mudam**. Assim o diretor, as rotinas e os pontos do
  santuário não são tocados. Cabelo que não cabe no canvas de 158 px é critério de reprovação na H1.
- Manter a folha velha depois da H7 permite voltar atrás, ou virar um "penteado" a escolher. Cada arte nova passaria a ser feita
  **duas vezes**: recomendo só como volta, não como opção.

## 6. Riscos

- **Estilo:** o AI Studio desenha fora da grade; a redução custou 5 versões na sentada. Por isso a H2 vem antes de
  qualquer volume.
- **Corpo que aparece** com cabelo curto: dobra ou mais o trabalho. Perguntar o comprimento primeiro.
- **Identidade:** o cabelo é 35% da figura de frente e 71% de costas. Pode deixar de parecer ela. Saída: 1 semana com o GIF
  da H2 antes da H3.
- **Cota** disputada com os pets, o santuário e a sentada.
- **Acessórios já aprovados** que deixam de encaixar: contar com refazer boné e chapéu (4 a 12 PNG cada).
- **Folhas novas no meio:** arte que nasce depois da H1 já deve nascer com o cabelo novo, ou a conta não fecha.

## 7. O que NÃO desenhar antes da decisão

1. **Roupa de corpo inteiro** (capa reta, haori, vestido novo): as mechas e o corpo escondido mudam com o cabelo.
2. **Capuz e kigurumi** com mecha à mostra, e penteados por cima para muitos jogos.
3. **Chapéus e peças de cabeça** dos gêneros que faltam, além dos que ele priorizar: cada um encaixa na raiz de hoje.
4. **Costas do LEGO e da Sonserina** e ações novas com muitas poses (os outros `expr`, deitadas novas).
5. **Retoque de mecha** quadro a quadro nas folhas de hoje, fora de defeito que ele aponte.

Pode seguir sem perder nada: o comer novo e a sentada (decisão dele, de 02/12), as roupas **de cor**, o mapa de zonas do
corpo, o shader, os pets, o santuário.

## 8. Perguntas (a primeira opção é a recomendada)

- **C1. O que ele tem em mente?** (a) **mandar 1 a 3 referências e dizer o comprimento**; (b) deixar a H0 propor quatro.
- **C2. Comprimento e volume:** (a) **igual ou maior que hoje** (o corpo não muda); (b) mais curto ou preso (soma o corpo
  de trás).
- **C3. Caminho:** (a) **C, rig de mechas**, com B só na fogueira; (b) B em tudo; (c) só A, penteados por cima.
- **C4. Quando:** (a) **depois dos finais da magia, da sentada, do comer e do shader**; (b) H0 já, por 2 a 4 imagens, só para
  ele ver; (c) não trocar.

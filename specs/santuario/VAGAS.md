# Vagas do santuário: cada um no seu lugar

> **Status (2026-11-29): proposta, aguardando a aprovação do Pedro.** Nada do HUD mudou ainda.
> O pedido dele: "os itens e pets estão ficando um em cima do outro, cada coisa tem que ter seu
> quadrante".

Coordenadas em **px QHD** (2560×1440), como em `hud/wired/santuario_pontos.py`. As faixas são do
sprite opaco (o *bbox* do alfa), medidas com o quadro parado de cada ponto.

## O problema (medido)

Com a Condessa, a gata e o Pikachu parados em cada ponto, e os dois itens fixos do andar de baixo
(o braseiro em 1096–1222 e o quiosque em 1630–1745):

| ponto | o que se sobrepõe |
|---|---|
| `casa` | o Pikachu (1150–1220) fica **atrás do braseiro** (70 px) |
| `parapeito` | a gata (1119–1178) fica **embaixo do braseiro** (59 px); ela encosta nele (1 px) |
| `escada-pe` | o Pikachu (1620–1690) fica **em cima do quiosque** (60 px) |
| `terminal` | ela × quiosque: **intencional** (ela digita nele) |
| `braseiro`, `varanda`, `escada-topo` | nada |

Larguras: ela ~132 px em pé (~142 debruçada no parapeito), a gata ~60 sentada (~73 dormindo), o
Pikachu ~70.

Isso aconteceu porque os pontos dos pets foram escolhidos antes do braseiro existir (A3/C3), e nada
confere a sobreposição: o `Geometria.validar()` só olha os limites do piso.

## O mapa (quadrantes por andar)

Cada andar é dividido em faixas com nome. Um item fixo é dono da sua faixa: ali **nenhum pet para**;
ela só para quando o ponto é o próprio item (o terminal, o braseiro).

**Andar de baixo** (ela anda em 860–1840; os pets podem ir até a borda esquerda, 760):

```
 760 ─ borda dos pets (atrás dos painéis)
 860 ┬ PARAPEITO      860–1090   ela debruçada no corrimão; vaso do poste no fundo (~870)
1090 ┼ BRASEIRO      1090–1390   item: bacia 1096–1222 (só ela, sentada à direita)
1390 ┼ CASA          1390–1620   idle, gestos, fala, onigiri
1620 ┼ TERMINAL      1620–1750   item: quiosque 1630–1745 (só ela, digitando)
1750 ┼ ESCADA        1750–2010   vaso grande da direita; pé da escada (ela de costas, 1876–2008)
2010 ┘
```

**Andar de cima** (ela anda em 860–1830; atrás do guarda-corpo):

```
 860 ┬ VARANDA        860–1500   chá, pétala, olhar a lua
1500 ┼ ESCADA-TOPO   1500–2010   topo da escada
2010 ┘
```

## A proposta (x do centro, px QHD)

Em **negrito**, o que muda.

| ponto | ela | gata | Pikachu | faixas (ela / gata / Pikachu) |
|---|---|---|---|---|
| `casa` | **1450** (era 1300) | **1560** (era 1420) | **1330** (era 1180) | 1384–1516 / 1529–1588 / 1300–1370 |
| `parapeito` | **1000** (era 1010) | **890** (era 1150) | **1290** (era 1260) | 945–1087 / 859–918 / 1260–1330 |
| `braseiro` | 1308 | 1440 | 1000 | 1265–1390 / 1402–1475 / 970–1040 |
| `terminal` | 1690 | 1560 | 1450 | 1624–1756 / 1529–1588 / 1450–1520 |
| `escada-pe` | 1942 | **1785** (era 1780) | **1560** (era 1650) | 1876–2008 / 1754–1813 / 1530–1600 |
| `varanda` | 1250 | 1120 | 1380 | 1184–1316 / 1089–1148 / 1350–1420 |
| `escada-topo` | 1890 | 1760 | 1630 | 1824–1956 / 1729–1788 / 1600–1670 |

Com essa tabela, nenhum ponto tem sobreposição além da intencional do terminal. As prévias foram
conferidas a olho:

- no parapeito, em 1000, as mãos dela continuam no corrimão (em 930 caíam no vaso, ver C2);
- a gata em 890 senta inteira na frente do vaso do poste, longe das molduras (x < 771);
- no pé da escada, o Pikachu fica antes do quiosque e a gata na frente do vaso grande.

As prévias estão em:

- `scratch/santuario-vivo/vagas_antes.png`;
- `scratch/santuario-vivo/vagas_depois.png` (um painel por ponto, com o veredito no topo).

## Decisões para o Pedro (com a recomendação)

- **V1 — A casa sai do lado do braseiro.** *Recomendo **1450**.* Hoje a casa (1300) e o braseiro
  (1308) são quase o mesmo lugar: de dia ela fica parada ao lado da bacia apagada, e os pets não têm
  para onde ir sem cair no braseiro. Em 1450 a casa ganha o quadrante dela, entre o braseiro e o
  quiosque. O Pikachu fica entre o braseiro e ela, e a gata do outro lado.
  *Alternativa:* manter a casa em 1300 e pôr os dois pets à direita dela (gata 1420, Pikachu 1520).
  Funciona, mas a casa continua grudada no braseiro.
- **V2 — A gata no parapeito.** *Recomendo **à esquerda dela, em 890**.* Fica ao pé dela, olhando a
  cidade junto, na frente do vaso do poste.
  *Alternativa:* à direita do braseiro (~1265), longe dela, com o Pikachu ainda mais à direita (~1360).
- **V3 — O Pikachu no pé da escada.** *Recomendo **1560**,* antes do quiosque. Não sobra espaço entre o
  quiosque e a escada para os dois pets.
- **V4 — Folga mínima.** *Recomendo 8 px* entre dois ocupantes no mesmo ponto. Com 0, ela no parapeito
  (1010) encostava na bacia.

## Para não voltar a acontecer (tarefas, depois da aprovação)

- [x] **Q1 — Vagas na geometria (sem Qt).** *Feito (2026-11-29):* `larguras`, `ocupados` (braseiro,
  quiosque, escada nos dois andares), `sobreposicoes_ok` (também ela × escada no pé e no topo) e `folga`;
  `faixa()`/`vaga_livre()`. Ela: a postura parada do ponto (a pétala e a xícara ficam de fora: o braço passa
  por cima dos pets, que estão atrás dela). Os pets: a pose parada mais larga (gata dormindo −38/+35,
  Pikachu deitado −30/+57). O palco antigo segue sem larguras (o `validar()` dele não confere vagas).
  - `Geometria` ganha `larguras`: ocupante → (esquerda, direita) em base 1920, a partir do centro e da
    pose mais larga do ponto. Os valores saem das folhas por um tool e ficam como números, como os
    pontos.
  - `Geometria` ganha `ocupados`: item → faixa x e piso. No santuário: o braseiro, o quiosque e a escada.
  - Ganha também `sobreposicoes_ok`: as exceções declaradas, `("terminal", "ela", "quiosque")` e
    `("braseiro", "ela", "braseiro")` se ela encostar.
  - `validar()` passa a falhar quando, em algum ponto, ela, a gata, o Pikachu e os itens daquele piso
    se sobrepõem, ou ficam a menos de `folga` (V4), fora das exceções.
  - O palco antigo ganha as larguras dele: a fogueira e o pilar viram itens, para valer lá também.
- [x] **Q2 — A tabela nova.** *Feito (2026-11-29):* como aprovado, mais três acertos de poucos px para a
  folga de 8 valer com os pets deitados: gata na casa 1562 e no pé da escada 1791, Pikachu na casa 1315; o
  Pikachu do terminal em 1450 (o da tabela). `--vagas` (e no fim do `--pets` e do `--braseiro`) desenha as
  faixas em `scratch/santuario-vagas/`. `santuario_pontos.PONTOS`/`GATA_PONTOS` e `geometria.PIKACHU_SANTUARIO`
  com os valores aprovados (V1–V3), mais as prévias `santuario_condessa_check.py`.
  - O `--pets` e o `--braseiro` passam a desenhar as faixas e acusar sobreposição, como o script desta
    proposta.
- [x] **Q3 — Pets param só em vaga livre.** *Feito (2026-11-29):* `Pikachu._livre` (o ponto dela, o
  espiar e a entrada) e `Gata._livre` passam por `Geometria.vaga_livre` (itens do piso, ela, e a gata
  parada para o Pikachu). No caminho, gata e Pikachu passam na frente ou atrás dos
  itens (como hoje). Quando a rota termina, ou quando o Pikachu espia ou pula fora do ponto dela:
  - se o x cair na faixa de um item ou em cima de outro ocupante, ele anda até a borda livre mais
    próxima da faixa;
  - mesma regra para os pontos de espiar (`ESPIA`) e de entrada pela borda.
- [x] **Q4 — Testes.** *Feito (2026-11-29):* `tests/hud/test_santuario_vagas.py` (o Pikachu das folhas
  medidas só pelo `--vagas`: a folha dele fica fora do repo). Em `tests/hud/test_santuario_vagas.py`:
  - `SANTUARIO.validar() == []`;
  - uma geometria com o Pikachu de propósito em cima do braseiro dá erro;
  - um Pikachu e uma gata simulados (rng fixo) nunca terminam parados dentro de uma faixa de item;
  - com Qt, ao lado do `test_santuario_pets`, as faixas medidas das folhas cabem nas `larguras`
    declaradas.
- **Regra para o SDD `santuario-vivo`:** todo item novo que fica no chão vira uma entrada em
  `ocupados`, e o `validar()` pega o conflito antes da prévia. Exemplos: um vaso que balança, ou um
  lampião de chão.

## Ponto `teclado` (2026-12-02, `condessa-rotinas` M2)

`teclado`: ela **1596** (1516–1666, larguras provisórias 80/70), gata **1791**, Pikachu 1450, lobo 1430, corvo 1050;
ela × quiosque de propósito. O `terminal` continua em uso até a folha nova. Antes de ela ir a um ponto, o pet que
está em cima dele dá licença (`condessa_pontos.Licenca`); a gata só volta de 1791 com ela há 5 min em casa.

## Aprovação (2026-11-29)

O Pedro aprovou V1–V4 pela recomendação ("o resto perfeito, aprovado"): casa em 1450, gata à esquerda
no parapeito (890), Pikachu em 1560 no pé da escada, folga mínima de 8 px. Q1–Q4 liberadas.

# Design — Santuário vivo

Implementa [requirements.md](requirements.md) (**aguardando aprovação**; onde a aprovação divergir, vale
ela). Coordenadas em **px QHD** (2560×1440, o DP-1) salvo indicação; `santuario_pontos.base(v)` converte
para a base 1920 do painter. Números com ≈ são da prévia de 2026-11-29 e são medidos na **M0**.

## 1. Hoje

| peça | hoje | no santuário vivo |
|---|---|---|
| céu | `ceu.webp` fixo, noturno, com a lua pintada | céu limpo (sem a lua, R-ARTE) graduado por hora; janelas acesas/apagadas da própria arte (I1) |
| sol e lua | — | peças no plano do céu, arco na `ABERTURA_CIMA`, lua com fase real (I2, I3) |
| estrelas, nuvens | pintadas, paradas | estrelas piscando + cadente rara (I4); nuvens da arte do AI Studio (I5) |
| ambiente | `ambiente.webp` fixo | graduado por hora, com o véu da noite embutido no cache (I12) |
| lanternas, quiosque | pintadas | `santuario_luzes`: chama, vidro, halo; tela do quiosque (I6, I7) |
| estandarte, vasos, flores | pintados | `santuario_vento`: peças rígidas + *clean plate* (I8, I13) |
| pétalas, vagalumes | — | `santuario_particulas` (I9, I10) |
| braseiro | chama + luz (C3) | + fagulhas e fumaça (I11); a luz passa a ler por causa do véu |
| deslocamento | `(0, 0)`; a cena não soma | parallax de janela (I14, D1–D3), cena e retângulos transladados |

O que **não** muda: as folhas da Condessa e dos pets, o `diretor`, a `Geometria`, os textos e o layout, a
tela `"pixel"` e os módulos `cenario_*` que ela usa.

## 2. Arquitetura

```
hud/wired/
  vivo_tecnica.py          sem Qt e sem caminho fixo (D5): pesos dos looks (de cenario_ceu.pesos), Vento/Rajada
                           (de cenario_vento), passo fixo das partículas, fase da lua, arco do sol/lua
  santuario_ceu.py         graduar("ceu"|"ambiente", sky) com cache; Janelas, Astro (sol/lua), Estrelas,
                           Cadente, Nuvem — elementos do plano do céu
  santuario_luzes.py       Lanterna ×6, TelaQuiosque — elementos do plano do ambiente
  santuario_vento.py       Objeto(estandarte, 5 vasos) no ambiente; Flores/Musgo nas molduras
  santuario_particulas.py  Petala (vagas), Vagalume (zonas)
  santuario_camera.py      a câmera (D2): alvo (Condessa / mouse) → deslocamento inteiro, com prazo
  santuario.py             (muda) FRACAO_CEU, folga do céu, paint_fundo com o graduado da hora
  tela_santuario.py        (muda) Palco(elementos=…), planos, véu nela e nos pets, translação dos sujos
hud/images/santuario/
  ceu-limpo.webp           o céu sem a lua (R-ARTE, A1)
  astros/                  lua.png (do próprio céu), sol.png (A2), mascaras de janelas e estrelas
  nuvens/                  nuvem-1..3.png (A3)
  luzes/                   por lanterna: chama-*.png, vidro.png, halo.png; quiosque: tela.png, olhos.png
  vento/                   <objeto>_pecas.png + clean plates (A4)
hud/tools/
  santuario_vivo_preparar.py  gera tudo acima a partir das fontes do AI Studio e das camadas
  santuario_vivo_check.py     prévias por hora e por peça em scratch/santuario-vivo/, e as medidas de custo
```

- Cada peça é um `palco.Elemento` (`tick → (mudou, prazo)`, `rects`, `paint`), igual aos do palco
  antigo e ao `Braseiro`. A `TelaSantuario` passa a criar o `Palco(elementos=santuario_vivo.criar(...))`.
- Cada elemento declara o **plano** em que está: `"ceu"`, `"ambiente"` ou `"molduras"`. O plano diz qual
  deslocamento ele soma (§4) e onde entra na ordem (§3).
- **D5:** só o que é técnica sai dos `cenario_*` para o `vivo_tecnica.py`, e os `cenario_*` passam a
  importar de lá, sem mudar o comportamento (os testes da tela `"pixel"` ficam verdes). As medidas, os
  caminhos e as caixas ficam nos módulos novos.

## 3. Ordem de pintura (de trás para a frente)

```
1. céu graduado (cache por tamanho × sky.key)                         plano céu
2. janelas, estrelas, cadente, sol/lua, nuvens                         plano céu
3. ambiente graduado + véu da noite embutido (cache)                   plano ambiente
4. vento (peças), vidro das lanternas apagadas, tela do quiosque       plano ambiente
5. pets "frente" → Condessa → pets "cima", cada um com o véu (§5)      plano ambiente
6. braseiro (bacia, chama, fagulhas, fumaça) e frente de cima          plano ambiente
7. luzes somadas: halos das lanternas, luz do braseiro, brilho da tela  plano ambiente (Screen/Plus)
8. pétalas e vagalumes                                                 plano ambiente
9. molduras + flores/musgo (vento)                                     plano molduras (parado)
10. textos, gráficos, balão                                            parado
```

As luzes (7) vêm depois do véu, que está em 3 e 5. Assim a luz "acende" sobre o quarto escurecido: é o
que faltou na C3. As pétalas (8) passam na frente dela; as que pousam são desenhadas em 8 e somem em
degraus.

## 4. Parallax e câmera (I14, D1–D3)

**Planos.** Seja `(dx, dy)` o deslocamento do ambiente em px do dispositivo:

- o plano do ambiente soma `(dx, dy)`;
- o plano do céu soma `round(FRACAO_CEU · (dx, dy))`, com `FRACAO_CEU = 3.6` (D1);
- as molduras e os textos não somam nada.

A amplitude é de ±0,125% da largura no ambiente (≈ ±3 px em QHD, ±2 em 1080p, ±5 em 4K) e de ≈ ±12 px no
céu. O céu ganha **folga**: a camada é preparada com borda estendida, ≈ 16 px QHD de cada lado (o
"scale 1,03" da prévia, mas sem reamostrar). As bordas do ambiente ficam escondidas sob as molduras; a M0
mede se ±3 px cabem e, se não, reduz a amplitude.

**Câmera (`santuario_camera`, D2 = c + a).**

- O alvo vem da Condessa: o x do corpo dela entre os limites do piso vira um valor de −1 a +1, e o
  ambiente vai para o lado contrário, `dx = −a · u`.
- Com o mouse dentro da janela do HUD (eventos de hover do widget), o alvo é o mouse, como na prévia. Dois
  segundos depois que ele sai, o alvo volta para ela.
- O valor real persegue o alvo com uma mola amortecida e vira **um inteiro com histerese**, a mesma técnica
  do vento. O `tick` só diz "mudou" quando o inteiro muda e devolve o prazo do próximo passo previsto.
  Passos de 1 px, no máximo 10 por segundo (D3).

**Translação da cena (sobra T3).** O painter da cena recebe `translate(dx, dy)` (em px do dispositivo,
convertido à base). Os `rects()` dos elementos ficam no plano deles, e a `TelaSantuario` os translada
pelo deslocamento do plano antes de mandar ao widget. Quando o deslocamento muda, a tela repinta inteira
uma vez e o retângulo sujo é a tela toda. O hit-test (o clique "face" na silhueta) e o balão
(`ator.balao_rect`) também somam o deslocamento: o balão fica preso a ela, mas dentro da área livre, que
é parada.

**Custo.** Cada passo da câmera é uma repintura da tela inteira (camadas em cache, coladas 1:1). Hoje uma
pintura leva 0,39 ms em QHD com repintura parcial; a M0 mede a tela inteira e fixa o teto de passos por
segundo. Parada, a câmera não gera nenhum passo.

## 5. Hora do dia, véu e luzes

- **Looks (I1).** `vivo_tecnica.pesos(sky)` (os 5 looks do `cenario_ceu`). O céu é graduado como no palco
  antigo: o perfil por linha é trocado pelo degradê do look e a textura da arte fica por cima. Os prédios
  clareiam com névoa de horizonte. As janelas usam uma máscara medida no `ceu-limpo` pelo brilho (amarelo
  e rosa sobre o prédio). A versão apagada é a cor do prédio em volta (mediana do anel), e acendem pela
  ordem fixa até a fração `sky.lights`.
- **Ambiente.** De dia fica um pouco mais claro e quente (ganho e soma por canal, proporcional); na hora
  azul, mais frio; à noite, como veio; de madrugada, com o **véu** (I12, D8: ≤ 30% de `#140c29` em
  SourceAtop, só onde o ambiente é opaco). Tudo isso entra no cache por `sky.key`.
- **Véu nela e nos pets.** Os quadros são tingidos com a mesma cor e opacidade, em SourceAtop, num cache
  pequeno por `(quadro, sky.key)`. Assim ela não fica clara sobre um quarto escuro.
- **Lanternas (I6).** São 6 instâncias da mesma classe, cada uma com a sua caixa (vidro, chama, halo)
  medida na M0:
  - a chama tem 3–4 desenhos tirados dos próprios pixels quentes da lanterna da arte (a rampa de cor do
    vidro), em degraus de 0..2;
  - o halo são anéis em degraus, sem gradiente contínuo, somados com `CompositionMode_Plus`;
  - de dia o vidro é apagado (o vidro escurecido da arte) e não repinta nada;
  - cada lanterna acende num minuto sorteado (fixo por dia) entre 18h15 e 19h15 e apaga entre 5h30 e 6h30.
- **Tela do quiosque (I7).** Olhos e scanline como no `cenario_luzes`, no retalho da tela medido. O
  "digitando" lê `ator.rotina == "pc"` (ou o ponto `terminal` com a folha `costas2`).
- **Braseiro (I11).** O `Braseiro` da C3 ganha fagulhas (1–3 pontos de 2 px QHD subindo 30–60 px com
  zigue-zague, cada uma por ~1 s, a cada 1–4 s) e fumaça (2–3 fiapos semitransparentes que sobem e somem
  em degraus, só com o fogo aceso). Os `rects` crescem para cima só enquanto há fagulha ou fumaça viva.

## 6. Sol e lua (I2, I3, D6, D7)

- **Arco.** `vivo_tecnica.arco(t, ini, fim)`. `x` vai de 950 a 1870 linearmente; `y = 447 − (447 − 230) ·
  sin(π · f)`, com `f` a fração entre o nascer e o pôr: o sol de 6h00 a 18h30, a lua de 18h30 a 6h00 (D6).
  A posição é arredondada a px QHD e só muda de pixel a cada poucos minutos, então o custo é quase zero.
- **Atrás do quarto.** Os astros estão no plano do céu, então o próprio ambiente (o guarda-corpo, a placa,
  as lanternas, o estandarte) os cobre. Nascer e pôr ficam "atrás do guarda-corpo" sem código a mais.
- **Lua.** O disco sai do céu original (`ceu.webp`, recorte em volta de ~(1440, 200)) com alfa pela máscara
  verde, e o céu limpo vem da A1. A fase é `idade = (dias desde 2000-01-06 18:14 UTC) mod 29,530589`. O
  terminador é uma elipse de semieixo `r · |cos(2π · idade / P)|`, do lado certo, quantizada em 8 degraus
  de fase, e a parte escura fica com o tom do céu noturno a 85%. O halo respira em 2–3 degraus,
  proporcional à fração iluminada. Na lua nova aparece só um contorno fraco.
- **Sol.** Arte da A2. Fica sem halo forte; de dia o look do céu já clareia. No amanhecer e no pôr do sol,
  o disco fica mais quente e mais baixo.
- **De dia, sem lua** (D7). **Estrelas:** a máscara das estrelas da arte (pontos claros isolados no céu
  limpo), 6–10 delas piscando em 2–3 degraus, só com `sky.moon > 0`. **Cadente:** uma linha de 3–6 px
  com rastro em degraus atravessa a abertura de cima em ~0,6 s, a cada 20–40 min de noite (sorteio com
  `rng` injetável).

## 7. Vento, flores, pétalas e vagalumes

- **Vento (I8, I13).** `Vento`/`Rajada` do `vivo_tecnica`, com uma instância só por tela. Os objetos são o
  estandarte e os 5 vasos no plano do ambiente, e as flores e o musgo no plano das molduras. As peças são
  rotuladas por objeto (`<objeto>_pecas.png`). O *clean plate* (o que fica atrás quando a peça sai) vem
  do AI Studio (A4, "o mesmo recorte sem a planta"), alinhado pela máscara verde, como as camadas. Os
  deslocamentos são de 1–2 px QHD por nível, só na horizontal, com a ponta atrasada em relação à base.
- **Pétalas (I9).** É a simulação do `cenario_particulas` em passos fixos de 0,1 s, com as medidas novas:
  - a copa da sakura fica em ≈ 780–990 × 175–260;
  - os pousos são o chão de baixo (y 925–1005, x 967–1780, fora das vagas ocupadas) e o corrimão de cima
    (y ≈ 440);
  - elas somem atrás dos painéis (`x < BORDA_ESQ`) e do balão;
  - são desenhos de 2–4 px QHD com as cores da sakura da arte, até 6 vivas, mais numa rajada.
- **Vagalumes (I10).** Até 4, cada um numa zona: o vaso de baixo à esquerda, o guarda-corpo de baixo, o vaso
  de baixo à direita e a copa da sakura. O núcleo tem 2 px QHD e o halo é um losango em 2 degraus somado.
  Acendem quando `sky.lights` passa do limiar de cada um.

## 8. Vagas (D9)

O mapa de vagas fica em [`specs/santuario/VAGAS.md`](../santuario/VAGAS.md) (escrito em paralelo com este
SDD): quem ocupa o chão (ela, a gata, o Pikachu, o braseiro, o quiosque…) tem um intervalo x por piso, e
um teste impede sobreposição. Peça nova que fica no chão entra lá. Partícula em trânsito não entra, e o
pouso de pétala só usa o chão fora das vagas ocupadas.

## 9. Custo

- O céu e o ambiente graduados ficam em cache por `(tamanho, sky.key)`: o `sky.STEP_MIN = 5` regradua
  no máximo uma vez a cada 5 min (estimado em < 150 ms em numpy para as duas camadas QHD, numa thread fora
  da interface, como a coleta da HUD).
- Cada elemento repinta só o retângulo dele, com o prazo no próximo evento. Mais pesados: a chama de 6
  lanternas, a ~7 trocas/s cada, em caixas de ~30×30 px. Por isso as lanternas atrás de uma moldura ou fora
  do quarto não animam.
- **Orçamento-alvo**, conferido na tarefa F0:
  - à noite, ≤ 40 repinturas parciais/s com tudo vivo;
  - de dia, ≤ 15/s;
  - CPU ≤ 2% de um núcleo parado, ≤ 5% com a câmera andando.

  Se passar, a primeira coisa a cortar é o número de lanternas com chama independente: as de baixo passam
  a dividir o mesmo degrau.

## 10. Riscos

- **Clean plates do AI Studio**: o modelo desloca e estica a imagem alguns px. Por isso o realinhamento é
  por blocos, como nas camadas (`santuario_camadas.py`), e as cores vêm do mestre.
- **Céu limpo (A1)**: tirar a lua pode mudar a textura do céu em volta. Por isso a diferença fica restrita a
  um raio em volta do disco, e o resto é o céu original.
- **Parallax e bordas**: o ambiente tem a borda na beira da tela e nas aberturas das molduras; se ±3 px
  mostrarem a borda, a amplitude cai (M0).
- **Véu nela**: um cache por `(quadro, hora)` a mais. A folha tem centenas de quadros, então o cache é
  pequeno (LRU) e só existe com véu > 0.
- **Graduar o ambiente** muda as cores dos recortes colados por cima (`frente-cima.png`, `braseiro.png`),
  então eles passam pelo mesmo graduador e pelo mesmo véu.
- **Sobreposição com o balão**: as partículas não desenham sob o balão (como no palco antigo).

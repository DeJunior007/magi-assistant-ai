# Requisitos — Santuário em peças: o mesmo quarto, em camadas trocáveis

> **Status (2026-12-02, noite):** o Pedro aprovou as três camadas (D5), a magia (D10), o menu e o pedido a ela (D11), a
> luz (D24) e a ordem (D28): [APROVACAO](APROVACAO-2026-12-02.md). D8, D9, D12, D14, D15 e D16 **não foram perguntadas**:
> seguem a recomendação. A tela padrão não muda até ele ver a pilha nova no monitor.
>
> Arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md). Origem: pedido do Pedro em
> 2026-11-29, segurando as animações do SDD [`specs/santuario-vivo`](../santuario-vivo/requirements.md):
> "o ambiente o mesmo, mas ponte/escada, pc, piso, lanternas e tal divididos em layers para podermos
> trocar; tem que ser igual, mesma proporção; tipo trocar a textura se quiser algo mais futurista etc."

## Problema

O santuário (SDD `specs/santuario`) tem três camadas QHD 2560×1440 em `hud/images/santuario/`:

- `ceu.webp`, opaco;
- `ambiente.webp`, que é **a varanda inteira numa camada só**, com alfa nas aberturas;
- `molduras.webp`, parada.

Por cima do ambiente vão três recortes: `frente-cima.png` (o retângulo `FRENTE_CIMA` do ambiente, colado na
frente de quem está no andar de cima), `braseiro.png` e `braseiro-frente.png`.

Isso traz três limites:

- **Nada se troca.** Para mudar o material da escada, das lanternas ou do piso (um quarto "futurista"), é
  preciso refazer o ambiente inteiro, e a geometria de que a Condessa e os pets dependem pode mudar sem
  ninguém ver: a linha dos pés, os degraus da escada, o guarda-corpo que a cobre lá em cima, o quiosque
  onde ela digita, as vagas do chão (`specs/santuario/VAGAS.md`).
- **Não há "fundo limpo".** Para animar uma peça é preciso saber o que fica atrás dela. O santuário-vivo
  pedia isso peça a peça (os *clean plates* da A4 dele, e as caixas das lanternas e da tela).
- **Nada confere a proporção.** Uma arte nova do AI Studio sai deslocada e esticada alguns px. Hoje só a
  prévia, a olho, mostra se ela ainda casa com a Condessa.

## Objetivo

O ambiente vira uma pilha de **peças** (estrutura, pisos, viga, guarda-corpos, escada, quiosque,
lanternas, vasos, estandarte, correntes, sakura, flores, braseiro…). Cada peça vem completa por baixo das
que ficam na frente dela.

- **Na base, a tela não muda.** A pilha de peças do tema base, montada, é o `ambiente.webp` de hoje,
  pixel a pixel.
- **Cada peça tem um contrato.** Ele diz a caixa, as âncoras funcionais e a silhueta.
- **Um tema é uma pasta.** Ela traz as peças com os mesmos nomes, e o que faltar vem do tema base.
- **A conferência é automática.** Uma ferramenta diz se o tema cabe no contrato: "mesma proporção" vira um
  teste, não um olhar.

O primeiro tema alternativo ("futurista") é a prova de que a troca funciona sem mexer na Condessa.

## As três camadas (2026-12-02; D5 aprovada)

| camada | o que é | arquivos do tema | tamanho | de onde vem hoje |
|---|---|---|---|---|
| **fundo** | céu e cidade, atrás das aberturas | `ceu` | 2560×1440, opaco | `ceu.webp` |
| **cenário** | a varanda, em peças (tabela abaixo) | as 27 peças | cada uma na caixa dela | `ambiente.webp` |
| **gráficos** | molduras, placa, musgo, o que os cards usam | `molduras`, `placa`, `musgo` | `molduras` 2560×1440; as outras na caixa | `molduras.webp` |

- Cada camada tem o tema dela. Trocar uma não mexe nas outras, nem na geometria da Condessa, dos pets e dos
  textos.
- As dimensões e as âncoras são fixas. Um arquivo com outro tamanho é recusado, com aviso no log, e a camada
  usa a reserva.
- **Padrão e reserva:** os três `.webp` de hoje. No cenário, se faltar uma peça da pilha, a tela usa o
  `ambiente.webp` inteiro, nunca uma pilha furada.
- **As peças são geradas inteiras**, uma a uma, a partir do quarto atual como referência e na mesma caixa. Cada
  uma vem completa por baixo das da frente, então não precisa de remendo.
- **Entrada da arte** (fora do repo):
  `~/Documentos/condessa-pet/pixel-art/fonte/santuario/pecas-v2/<tema>/<camada>/<peca>.png`, com alfa, já na caixa
  da peça. `<camada>` é `fundo`, `cenario` ou `graficos`.

## Inventário das peças (px QHD; ≈ = a E0 mede)

A ordem é a de pintura, de trás para a frente. Na coluna "plano", "atrás" quer dizer atrás da Condessa e
dos pets, e "frente" quer dizer na frente deles.

| # | peça | onde (x, y, w, h ou faixa) | plano | modo (D3) | fundo limpo atrás dela |
|---|---|---|---|---|---|
| 1 | `paredes`: pedra das paredes da esquerda e da direita, alcova, fundação | ≈ tudo fora das aberturas | atrás | travada | — (é o fundo) |
| 2 | `madeira`: colunas, vigas de madeira, teto, mãos-francesas | colunas em ≈ 830, 1510, 1830; teto y ≈ 140–200 | atrás | travada | só onde cobre as aberturas (alfa 0) |
| 3 | `escada-lateral`: a escada decorativa da direita, atrás do card da rádio | ≈ 2310–2440 × 500–1170 | atrás | travada | — |
| 4 | `piso-baixo`: tábuas e a borda da frente | tábuas y 925–1005, x ≈ 760–2050 | atrás | travada | — |
| 5 | `guarda-corpo-baixo` | `GUARDA_CORPO_BAIXO` (790, 861, 1060, 64) | atrás | livre (± oclusão) | aberturas (alfa 0) e pilares |
| 6 | `escada`: trilhos e degraus | trilhos 1852–1867 / 1957–1975, y 569–986 | atrás (o topo entra na frente pela `FRENTE_CIMA`) | travada | — |
| 7 | `viga-cima`: a viga de pedra do andar de cima | y 540–585, x ≈ 790–2005 | **frente** | travada | — |
| 8 | `guarda-corpo-cima` | y 440–540, x ≈ 790–2005 | **frente** | livre (± oclusão) | aberturas (alfa 0) |
| 9 | `vasinhos`: os dois vasos meio escondidos pela grade | ≈ 785–870 × 480–545 e 1855–1880 × 490–545 | frente (dentro da `FRENTE_CIMA`) | livre | guarda-corpo-cima |
| 10 | `correntes`: os suportes e as correntes que descem do teto | ≈ 1060–1470 × 170–255 | atrás | livre | aberturas (alfa 0) |
| 11 | `estandarte` | `ESTANDARTE_CAIXA` (1592, 186, 118, 185) | atrás | livre | abertura + viga do teto |
| 12–17 | `lanterna-<nome>` ×6: cima-esq, cima-dir, poste-esq, poste-meio, poste-dir, parede-dir | `LANTERNAS[nome]["halo"]` | atrás | livre | abertura (alfa 0), coluna ou parede |
| 18–22 | `vaso-<nome>` ×5: cima-esq, cima-meio, cima-dir, baixo-esq, baixo-dir | `VASOS[nome]["folhas"]` + o vaso até o `pe` | atrás | livre | guarda-corpo, parede, piso |
| 23 | `quiosque` | `QUIOSQUE` (1630, 800, 115, 184) + `QUIOSQUE_TELA` (1651, 769, 71, 53) | atrás | travada no pé e na tela, livre no resto | guarda-corpo-baixo, piso, abertura |
| 24 | `sakura`: copa e galhos | `SAKURA_COPA` (782, 172, 208, 116), continua sob as molduras | atrás | livre | parede, abertura |
| 25 | `trepadeiras` (D7): heras das paredes e das vigas | muitas, ≈ medidas na E0 | atrás | livre | paredes, madeira |
| 26 | `flores`: cachos do canto e a planta florida | `FLORES`, `PLANTA_FLORIDA` (2387–2560 × 1000–1440) | atrás | livre | paredes |
| 27 | `braseiro` + `braseiro-frente` (já existem) | `BRASEIRO_XY` (1096, 893), 126×96 | **frente** (elemento da C3) | travada na borda e na chama | — (o quarto não tinha braseiro) |
| M1 | `placa`: a placa de madeira pendurada (camada das molduras) | `PLACA` (1022, 255, 475, 85) | molduras (parada) | travada (leva o texto) | molduras alfa 0 (o ambiente aparece) |
| M2 | `musgo`: os tufos nas bordas das molduras | `MUSGO` (11 caixas) | molduras | livre | moldura |

Fora da lista:

- **O céu e o resto das molduras** continuam camadas inteiras (D5).
- **A `FRENTE_CIMA`** deixa de ser um arquivo e passa a ser derivada: é o mesmo retângulo (790–2005 ×
  430–585), recortado da pilha montada do tema. Hoje é o recorte do `ambiente.webp`; amanhã é o do quarto
  trocado. Por isso a regra do que cobre a Condessa lá em cima não muda.

## Ideias para aprovar (I*)

- **I1 — (cancelada em 2026-12-02: os recortes ficaram ruins; as peças são geradas inteiras.)** Nenhuma arte nova na base: um mapa de rótulos (um índice
  de peça por pixel QHD, `rotulos.png`) divide o `ambiente.webp`, e cada peça é o ambiente onde o rótulo é
  dela. As máscaras vêm do AI Studio pela máscara verde ("tudo menos a escada em #00FF00"), realinhadas
  por blocos, como nas camadas e no braseiro. Como os rótulos são uma partição, a pilha montada é o
  ambiente de hoje, byte a byte.
- **I2 — (o resultado fica, o remendo sai: a peça gerada já vem completa por baixo.)** Cada peça é guardada **completa por baixo** das que estão
  na frente dela: a parede continua atrás da lanterna, o guarda-corpo atrás do vaso. O que falta vem do
  AI Studio ("tire o vaso e repinte o que está atrás", realinhado por blocos). Na base, a peça da frente
  cobre esse remendo inteiro, então a tela não muda; num tema com silhueta menor, ou numa peça animada,
  aparece o fundo certo. Na frente das aberturas o fundo limpo é só alfa 0, sem arte.
- **I3 — Contrato por peça.** Cada peça tem:
  - a **caixa**;
  - as **âncoras funcionais**: a escada tem os trilhos e o y de cada degrau; o piso tem a linha dos pés e
    as bordas; a viga e o guarda-corpo de cima têm a faixa que cobre a Condessa; o quiosque tem a caixa
    da tela, o pé e o ponto onde ela digita; a lanterna tem o gancho, o vidro e o centro da chama; o vaso
    tem o pé (pivô do vento); o estandarte tem a barra de cima; o braseiro tem a borda e a chama;
  - a **silhueta** da base.

  O contrato fica em números, no `santuario_pontos.py` (seção "peças").
- **I4 — Conferência automática.** `hud/tools/santuario_pecas_check.py --tema <t>` mede cada peça do tema
  contra o contrato e dá OK, AVISO ou FALHA. Ele grava prévias com a Condessa em cada ponto, nos quadros
  da subida da escada e nas vagas. O HUD só aceita uma peça de tema conferida; se ela falhar, usa a da
  base e avisa no log.
- **I5 — Silhueta travada nas peças funcionais.** Nas peças de que ela depende para andar (piso, viga,
  escada, paredes, madeira; o pé e a tela do quiosque), o tema troca **só a textura**: a arte nova é
  recortada pela silhueta da base, e os buracos dentro dela são preenchidos pela cor vizinha. Nas
  decorativas a silhueta é livre, dentro de uma tolerância (D3).
- **I6 — Temas com fallback.** Um tema mora em `hud/images/santuario/temas/<tema>/` (ou fora do repo, se
  tiver arte de terceiros), com os mesmos nomes de peça e um `tema.toml`. A config tem `[hud]
  santuario_tema` e uma tabela de troca por peça ou grupo. Uma peça que falta vem do tema base (D2).
- **I7 — Tema "futurista" de prova.** Metal escovado, frisos de neon ciano e magenta, vidro fosco. Ele
  começa pelas peças que mais testam o contrato: a escada (degraus), o guarda-corpo de cima (oclusão), as
  6 lanternas (chama) e o quiosque (tela e pé). O resto vem da base (D4).
- **I8 — O santuário-vivo em cima das peças.** As peças animadas (lanternas, quiosque, estandarte, vasos,
  flores, sakura) saem da pilha parada e viram elementos do palco. O fundo limpo delas já está na peça de
  trás, e as caixas dos elementos são as âncoras do contrato. A vivo A4 deixa de existir (D6).

## Critérios de sucesso

1. **Padrão igual.** Com a configuração padrão, a tela é a de hoje (os três `.webp`, o `frente-cima.png`). A
   pilha nova **não** precisa ser igual ao `ambiente.webp` pixel a pixel: ela obedece ao **contrato** (caixa,
   âncoras, silhueta, cobertura, nenhum buraco fora das aberturas e nenhuma abertura tampada) e à **costura**
   (nenhuma fresta nem pixel translúcido entre peças vizinhas).
2. **Fundo limpo.** Para cada peça com fundo limpo, a prévia "sem a peça" não mostra buraco: não há pixel
   transparente fora das aberturas, e a costura com a vizinhança fica abaixo do limiar de diferença.
3. **Contrato.** O tema base passa 100% na conferência. Uma peça adulterada falha na âncora certa: um
   degrau 5 px abaixo, uma tela 4 px à direita ou a viga com furo.
4. **Tema.** Com `santuario_cenario = "futurista"`, ela anda, sobe a escada (pés nos degraus, ± 2 px),
   some atrás do guarda-corpo de cima e digita no quiosque igual à base. As vagas não mudam. As peças que o
   tema não traz vêm do tema de que ele herda.
5. **Custo.** Parada, a tela repinta o mesmo que hoje (11,2/s, 0,39 ms em QHD). A pilha é montada uma vez
   por tema e tamanho, em ≤ 100 ms (medido na F0).
6. **R-ARTE.** Nenhuma peça nem fundo limpo foi desenhado do zero. Cada arte nova tem o recorte do quarto,
   o prompt e a saída guardados em `~/Documentos/condessa-pet/pixel-art/fonte/santuario/`.

## Decisões para aprovar (D*) — com a recomendação

- **D1 — Granularidade.** Há três opções:
  - *grossa* (~10 peças): estrutura, pisos, guarda-corpos, escada, quiosque, "lanternas" e "vasos" juntos,
    "decoração";
  - *média* (a tabela acima: 27 no ambiente e 2 nas molduras);
  - *fina* (~40): cada coluna, cada viga, cada degrau.

  **Recomendo a média.** Ela tem tudo o que o Pedro citou e tudo o que o santuário-vivo anima, cada
  lanterna e cada vaso separados (o vivo anima um por um) e a estrutura dividida por **material** (pedra ×
  madeira), que é o que um tema troca. A fina multiplica as máscaras e as costuras sem ganho visível.
- **D2 — Troca por peça ou só o tema inteiro.** **Recomendo o tema inteiro na config, mais uma tabela
  opcional de troca por peça ou grupo** (`lanternas`, `vasos`, `estrutura`…). O fallback já faz a mistura
  de graça, e o Pedro pode testar "só as lanternas futuristas". A conferência avisa quando a mistura junta
  materiais de temas diferentes em peças que se tocam, mas não bloqueia.
- **D3 — Silhueta travada ou livre.** **Recomendo travada** em `paredes`, `madeira`, `escada-lateral`,
  `piso-baixo`, `viga-cima`, `escada`, no pé e na tela do `quiosque`, na `placa` e na borda e na chama do
  `braseiro`. Nessas o tema só troca a textura, e as âncoras batem por construção. Nas outras peças a
  silhueta é **livre com tolerância**: ela cabe na caixa + 4 px, tem IoU ≥ 0,85 com a base e as âncoras
  ficam a ± 2 px. *(Alternativa: tudo livre com tolerância, o que dá mais liberdade de forma e mais
  risco de a escada não casar com a subida.)*
- **D4 — Primeiro tema alternativo.** **Recomendo o "futurista" parcial como prova:** escada,
  guarda-corpo de cima, 6 lanternas e quiosque, numa sessão de Chrome. Se o Pedro gostar, vem o tema
  completo (paredes, madeira, piso, viga, guarda-corpo de baixo, vasos…) numa segunda sessão. *(Alternativa:
  o tema completo de uma vez, o que dá umas 25 conversas no AI Studio antes de saber se o look agrada.)*
- **D5 — O céu e as molduras viram temas?** **PROPOSTA de 2026-12-02: sim, já, uma camada cada** (tabela das três
  camadas). O texto de antes fica como registro: *recomendo que ainda não.* O céu está sendo refeito pelo
  santuário-vivo (céu por hora, sol, lua, janelas medidas no próprio `ceu.webp`), e um céu por tema
  obriga a medir tudo de novo. As molduras carregam as caixas dos textos (`santuario_layout`). As pastas
  de tema aceitam um `ceu.webp` ou um `molduras.webp` inteiro (o fallback serve), mas sem ferramenta nem
  conferência por enquanto. A `placa` e o `musgo`, que o Pedro citou, viram peças das molduras já agora.
- **D6 — O santuário-vivo espera tudo ou só as peças que ele anima.** **Recomendo que ele espere só o que
  anima o ambiente**, como o Pedro pediu:
  - **L1** (lanternas), **L2** (tela do quiosque) e **C1** (céu e ambiente por hora) esperam a R3 deste
    SDD (a base em peças na tela);
  - **W1** e **W2** (vento) esperam também a R2 (os fundos limpos);
  - a **vivo A4** sai, porque é a A2 + R2 daqui.

  O resto do vivo **pode voltar quando o Pedro liberar, em paralelo**, porque não toca nas peças: V0/V1
  (parallax), as artes e tarefas do céu (A1–A3, C2–C5), P1/P2 (pétalas, vagalumes) e L3 (braseiro vivo).
  *(Alternativa: o vivo espera este SDD inteiro, o que é mais simples de coordenar e mais lento.)*
- **D7 — Trepadeiras já na base ou depois.** **Recomendo depois**, numa fase própria (a A5). O fundo limpo
  delas é a maior área de parede a repintar, e espalhada. Até lá elas ficam dentro de `paredes` e
  `madeira`, e um tema de paredes as retexturiza junto (no futurista, viram cabos).

## Decisões novas (2026-12-02), a recomendação primeiro

- **D8 — Tema incompleto do cenário. NÃO PERGUNTADA: segue a recomendação.** **Recomendo que ele só entre sobre uma pilha completa** (o tema
  diz `herda = "<tema completo>"`); sem ela, vale o `ambiente.webp` inteiro. *(Alternativa: colar a peça nova por
  cima do `ambiente.webp`; a peça antiga aparece nas beiradas, o mesmo defeito dos recortes.)*
- **D9 — Config. NÃO PERGUNTADA: segue a recomendação.** **Recomendo uma chave por camada** (`santuario_fundo`, `santuario_cenario`,
  `santuario_graficos`) e o `santuario_tema` como atalho das três. *(Alternativa: só as três chaves.)*
- **D10 — Animação da troca. DECIDIDA: a partir da Condessa, como magia dela.** **Recomendo uma varredura de blocos da esquerda para a direita** (≈ 1,5 s)
  com a frente acesa e o "tcham" no fim: um brilho curto e estrelas de pixel. *(Alternativas: de cima para baixo,
  ou a partir da Condessa, como se fosse magia dela.)*
- **D11 — Troca em tempo real. DECIDIDA: menu na bandeja e pedir à Condessa.** **Recomendo salvar o `config.toml` e o HUD trocar sozinho**, com a
  animação. *(Alternativas: um item na bandeja; um comando de voz da Condessa.)*
- **D12 — Gráficos: folha inteira ou card a card. NÃO PERGUNTADA: segue a recomendação.** **Recomendo a `molduras` inteira** (2560×1440), com
  a `placa` e o `musgo` separados e opcionais. Os textos e as caixas já casam com essa folha. *(Alternativa: cada
  card uma peça; dá mais troca e mais costura.)*
- **D13 — Fundo × céu por hora do santuário-vivo. DECIDIDA pela D24: três céus.** **Recomendo um `ceu` parado por tema agora**, e a C1 do
  vivo gradua o céu do tema quando voltar. *(Alternativa: cada tema traz quatro céus: manhã, tarde, noite e
  madrugada.)*
- **D14 — De onde vem a silhueta de referência. NÃO PERGUNTADA: segue a recomendação.** **Recomendo que a primeira pilha seja conferida pelos
  números do contrato e pelo alfa do `ambiente.webp`** (aberturas e partes sólidas, com folga de 4 px). Depois de
  aprovada, ela vira a referência de silhueta dos outros temas. *(Alternativa: cada tema só pelos números, com
  mais liberdade e mais risco.)*
- **D15 — Quando a pilha nova vira o padrão. NÃO PERGUNTADA: segue a recomendação.** **Recomendo só depois de ele ver no monitor**; o
  `ambiente.webp` fica no repo como reserva. *(Alternativa: o `ambiente.webp` fica padrão para sempre e a pilha é
  só mais um tema.)*

- **D16 — A estrutura numa peça só. NÃO PERGUNTADA: segue a recomendação.** **Recomendo uma peça inteira para a varanda vazia** (paredes,
  madeira, piso e viga juntos), com os objetos separados por cima: menos costura. *(Alternativa: paredes, madeira,
  piso e viga cada um na sua peça; dá para trocar só o piso, com mais emenda.)* A escada lateral, quase toda atrás
  do card da rádio, seria opcional.
- **D17 — Os primeiros temas. DECIDIDA: ver APROVACAO.** **Recomendo o quarto de hoje refeito em peças e depois o "futurista"**
  (metal escovado escuro, neon ciano e magenta, vidro fosco), que já estava na D4. *(Alternativas: só o quarto de hoje
  por enquanto; ou outro tema no lugar do futurista, à escolha do Pedro.)*

## Requisitos (EARS)

- **S1 — Padrão igual.** Com a config padrão, a tela DEVE ser igual à de hoje. Um teste DEVE conferir isso.
- **S2 — Três camadas.** Fundo, cenário e gráficos DEVEM ter temas independentes. Trocar uma NÃO DEVE mudar os
  pixels das outras nem a geometria.
- **S3 — Pilha sem buraco.** A pilha montada DEVE ser opaca onde o `ambiente.webp` é opaco e transparente nas
  aberturas dele (folga de 4 px nas beiradas), sem pixel translúcido nas partes sólidas. Cada peça DEVE vir
  completa por baixo das da frente.
- **S4 — Contrato.** Toda peça DEVE ter caixa, âncoras e modo (travada ou livre) no `santuario_pontos.py`.
  A Condessa, os pets, a `Geometria` e o `VAGAS.md` NÃO DEVEM mudar por causa de um tema.
- **S5 — Conferência.** QUANDO um tema for carregado, o HUD DEVE aceitar só as peças dele que passaram na
  conferência (o `conferencia.json` com o hash da peça) e DEVE usar a da base, com um aviso no log, nas
  outras.
- **S6 — Reserva.** QUANDO uma peça faltar no tema, ela DEVE vir do tema de que ele herda. QUANDO a pilha do
  cenário ficar incompleta, o HUD DEVE usar o `ambiente.webp`; sem o céu ou as molduras do tema, os `.webp` de
  hoje. QUANDO um arquivo tiver outra dimensão, o HUD DEVE recusá-lo com aviso no log.
- **S7 — Plano.** As peças `viga-cima`, `guarda-corpo-cima` e `vasinhos` DEVEM cobrir a Condessa no andar
  de cima pelo mesmo retângulo `FRENTE_CIMA` de hoje. O `braseiro` DEVE continuar na frente dela.
- **S8 — Custo.** A pilha parada DEVE ser montada uma vez por `(tema, tamanho)` (e regraduada por hora
  quando o santuário-vivo voltar). Parada, a tela NÃO DEVE repintar mais do que hoje.
- **S9 — Arte (R-ARTE).** Toda peça de tema e todo fundo limpo DEVE partir de um recorte do quarto, com o
  prompt e a saída guardados fora do repo. O verde DEVE servir só de máscara. Arte de terceiros NÃO DEVE
  entrar no repo.
- **S10 — Config.** Os temas DEVEM vir de `[hud] santuario_fundo`, `santuario_cenario` e `santuario_graficos`, com
  `santuario_tema` (ou `MAGI_SANTUARIO_TEMA`) como atalho e padrão `"base"`. A troca por peça ou grupo DEVE vir de
  `[hud.santuario_pecas]`. Um nome desconhecido DEVE cair na base, com aviso.
- **S11 — Troca animada.** Toda troca de tema com o HUD aberto DEVE ser animada e terminar com um "tcham". A
  arte DEVE ser lida fora da linha do desenho, para não travar o HUD.

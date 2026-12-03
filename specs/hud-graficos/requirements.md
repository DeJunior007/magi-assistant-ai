# Requisitos (PRD): gráficos, letras e cores da tela principal

> **Status (2026-12-02): PROPOSTA.** Nada foi aprovado nem instalado. As decisões abertas estão em
> [DECISOES.md](DECISOES.md); as medidas, em [LEVANTAMENTO.md](LEVANTAMENTO.md); as ideias, em
> [BRAINSTORM.md](BRAINSTORM.md). Arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md). As imagens são os
> arquivos `NN-…` de `ARTE/aprovacao/graficos/`.

## O que o Pedro disse

- "ir arrumando as letras nos gráficos e tal; hoje a maioria dos quadros está com espaço mal utilizado"
- "o melchior balthasar casper era pra ser um de cada cor mas tá tudo na mesma, eles na real parece que tá tudo num tom
  roxo; óbvio que o intuito é usar a maior parte das cores frias ou pastéis pra não distrair durante uso de outras
  atividades"
- "contraste das letras, posicionamento fora de enquadramento como o relógio"
- "a imagem da ayanami tá horrível, borrada […] seria legal se fosse uma imagem tematizada da ayanami por jogo, por gênero
  também, tem a padrão, e a gente ir mudando"
- "o spotify não tem animação nenhuma, o quadrão dele; os gráficos e molduras também não têm animação; o ícone da música tá
  feio do jeito que tá, ficando duro e quadradão sem um efeito e tal pra combinar com o ambiente"

O que está além destas frases é leitura ou proposta nossa.

## Problema

1. **Não se lê de longe.** 102 de 126 textos têm maiúscula de 9 px.
2. **As caixas estão vazias e as letras, pequenas.** NOW PLAYING usa 4% da área; a rádio, 7%; o UNIT SPEC, 9%.
3. **As três unidades parecem a mesma.** As molduras têm quase o mesmo matiz, e a cor do MELCHIOR é a dos rótulos.
4. **A cor não quer dizer nada, e às vezes engana.** "正常 NORMAL" é texto fixo: aparece igual com 999 °C.
5. **Há textos fora do enquadramento:** o relógio em cima do poste e quase na borda da tela, a rádio em cima da moldura, o
   SYSTEM ACTIVITY encostado na pedra.
6. **Nada se mexe.** A capa é um quadrado colado; valores, faixas e estados mudam secos.
7. **O cartaz da Ayanami é um rosto em negativo,** e só reamostrar não resolve.

## Objetivos

- Ler qualquer número da tela a 70 cm, num relance.
- Reconhecer MELCHIOR, BALTHASAR e CASPER pela cor, inclusive com daltonismo.
- Cor quente só quando há algo errado. O resto é frio ou pastel.
- Movimento curto, com motivo, que para. Com jogo em tela cheia, nada se mexe.
- O cartaz da rádio nítido e trocando com o jogo.

## Não-objetivos

- Trocar o cenário, o céu, a Condessa ou o tema dos gráficos (metal com neon, madeira e latão, vidro fosco): é o
  `specs/santuario-pecas`. Este SDD vale para a moldura de hoje e deixa a paleta pronta para os temas.
- Mudar o que a rádio coleta ou fala (`specs/radio-ayanami`).
- Outras telas (`"pixel"`, espera, learning, overlay).
- Ler o som do PC para o equalizador.
- Arte de terceiros no repositório.

## Requisitos (EARS)

### Letras

- **R1 — Tamanho.** Em 2560×1440, todo texto DEVE sair em 26 px ou mais. SE o valor não couber, ENTÃO ele DEVE descer para
  13 px e, só depois, ser cortado com "…". Com os dados comuns, NENHUM texto DEVE sair em 13 px nem cortado.
- **R2 — Grade da fonte.** Todo texto DEVE estar em MAGI Pixel, em múltiplo inteiro de 13 px.
- **R3 — Contraste.** Contra os pixels reais de baixo, no percentil 5: ≥ 4,5:1 em todo texto; ≥ 7:1 na mediana para valores e
  rótulos de 26 px; ≥ 7:1 no percentil 5 para o que descer a 13 px. *Os nomes coloridos das unidades ficam no limite de
  4,5:1.*
- **R4 — Japonês.** Texto em japonês DEVE sair em 26 px ou mais, e só em título, dia da semana e estado. Cada glifo usado DEVE
  ser conferido ampliado (hoje 続 e 縦 encostam).
- **R5 — Hierarquia.** Título, valor e rótulo DEVEM ter três cores diferentes (`ti`, `tx` e `mu`), para valer também em
  1920×1080, onde 1 e 2 pontos viram os dois 13 px.

### Espaço e enquadramento

- **R6 — Dentro do miolo.** Nenhuma tinta DEVE sair da caixa nem encostar em outra, com dados comuns, extremos e vazios, em
  1920×1080, 2560×1440 e 3840×2160.
- **R7 — Folga.** Do texto à borda pintada (não à caixa): ≥ 12 px nos lados e ≥ 6 px em cima e embaixo.
- **R8 — Ocupação** (retângulos de tinta ÷ caixa), com dados comuns: ≥ 24% nas caixas de dados (unidades, SYSTEM ACTIVITY,
  NETWORK, UNIT SPEC), ≥ 18% nos nomes, na rádio e no cabeçalho, ≥ 15% no player (sem contar a capa) e ≥ 10% no rodapé.
  Nenhuma acima de 65%.
- **R9 — Passo.** As linhas de dados DEVEM ter o mesmo passo dentro da caixa, e as três unidades, o mesmo passo entre si.
- **R10 — Relógio.** A hora, os segundos e a data DEVEM ficar num só enquadramento, a ≥ 20 px da borda da tela, sem cruzar
  peça pintada. Os segundos DEVEM ficar a ≤ 16 px da hora, na mesma linha de base.
- **R11 — Só o que tem dado.** Linha que o HUD não preenche NÃO DEVE aparecer. Dado que o HUD já mede e cabe (FPS mínimo, médio
  e máximo; ↑ da rede) DEVE aparecer.

### Cor

- **R12 — Três unidades.** As cores DEVEM estar a ≥ 15 entre si (OKLab × 100), a ≥ 10 com protanopia, deuteranopia e
  tritanopia simuladas, e a ≥ 9 da cor dos rótulos. A cor média das molduras: ≥ 8 entre si.
- **R13 — Uma cor, um sentido.** A cor da unidade DEVE ser a mesma no nome, na barra, na legenda e na linha do LOAD HISTORY, e
  NÃO DEVE indicar estado.
- **R14 — Estado de verdade.** Cada unidade DEVE ter "normal", "alerta" e "perigo" calculados dos dados, com histerese. Normal é
  calmo; alerta é âmbar; perigo é coral. O estado NÃO DEVE depender só da cor: muda também o texto.
- **R15 — Discrição.** Fora de alerta, a cor quente DEVE ficar só onde já está: madeira, lanternas e rosa-pastel dos títulos.

### Movimento

- **R16 — Nada seco.** Toda mudança de estado, faixa, cartaz e paleta DEVE ser animada e terminar com o "tcham" (losangos da
  casa). Valor que muda a cada segundo NÃO DEVE ter tcham.
- **R17 — Para.** Sem novidade, NENHUMA caixa DEVE repintar além do relógio. O player só se mexe enquanto toca.
- **R18 — Jogo quieto.** Com jogo em tela cheia, ou com `[hud] graficos_animados = false`, as animações DEVEM ir direto ao
  estado final.
- **R19 — Custo.** Cada animação DEVE repintar só a região dela. Em QHD: ≤ 0,5% de um núcleo tocando música, ≤ 3% por no máximo
  2 s numa transição, e parada igual à de hoje (≈ 11 repinturas/s e ≈ 0,3 ms por pintura, medido na T3 do santuário). Sem GPU.
- **R20 — Discreta.** No máximo 10 quadros/s, sem piscar a tela inteira, sem laço infinito fora do player. Um alerta pulsa 2
  vezes e fica fixo.

### Spotify

- **R21 — Capa.** A capa DEVE sair reduzida à grade da arte, na paleta do quarto e dentro de uma moldura com chanfro. SE não
  houver capa, ENTÃO DEVE sair um desenho próprio, nunca o quadrado vazio.
- **R22 — Faixa.** Título (até 2 linhas), artista, barra de progresso e tempos DEVEM aparecer. A troca de faixa DEVE ser
  animada em ≤ 1 s.
- **R23 — Pausa.** Na pausa, tudo DEVE parar em ≤ 0,5 s e ficar visivelmente pausado.
- **R24 — Botões e ícone.** O botão do meio DEVE mostrar ⏸ tocando e ▶ pausado. O ícone da música DEVE ser desenhado na grade da
  arte.

### Cartaz da Ayanami

- **R25 — Nitidez.** Cada cartaz DEVE estar na grade de 2 px QHD, com ≤ 24 cores e ≥ 70% dos pixels iguais ao vizinho da direita
  (o de hoje: 19 785 cores e 4%). O rosto DEVE estar claro e reconhecível, conferido pelo Pedro.
- **R26 — Escolha.** A ordem DEVE ser a dos acessórios: correção local → jogo → LEGO → gênero → padrão, com o mesmo debounce.
  SE faltar a arte de um nível, ENTÃO DEVE cair no próximo, sem erro.
- **R27 — Troca.** A troca DEVE ser animada em ≤ 1,5 s. Ao fechar o jogo, o cartaz dele DEVE ficar por um tempo curto antes de
  voltar ao padrão.
- **R28 — Fora do repo.** Todo cartaz DEVE ser carregado de `MAGI_SANTUARIO_DIR`. Sem a pasta, a tela DEVE mostrar o papel liso
  do repo, como hoje.

A prévia de hoje ainda não cumpre R3, R7, R8, R10 (opção B), R14 e R25 em alguns pontos: a lista medida está no fim do
[LEVANTAMENTO.md](LEVANTAMENTO.md).

## Critérios de sucesso

1. `graficos_proto.py medir` (e depois o teste da T1) passa em R1, R3, R6, R7, R8, R12 e R25 com a tela nova.
2. Numa foto da tela a 70 cm, o Pedro lê todos os números sem chegar perto.
3. Mostrando só as três molduras sem texto, ele diz qual é qual.
4. Com um jogo em tela cheia, o custo do HUD não sobe em relação a hoje.
5. Ele aprova cada imagem e GIF antes de instalar.

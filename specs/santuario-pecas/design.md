# Design — Santuário em peças

Implementa [requirements.md](requirements.md). **Mudado em 2026-12-02**
([pedido e aprovações](APROVACAO-2026-12-02.md)): o §12 vale por cima do resto e os §6 e §7 (recortes e
remendos) ficam só como registro. Coordenadas em **px QHD** (2560×1440, o DP-1). Números com ≈ são da prévia de
2026-11-29 e são medidos na **E0**. O ambiente **não tem grade de célula**: os traços têm 2–3 px e as
bordas só são coerentes em 1 px QHD, então tudo aqui é 1:1 em QHD, como o `frente-cima.png` e o braseiro.

## 1. Hoje → depois

| | hoje | depois |
|---|---|---|
| ambiente | `ambiente.webp`, uma camada | `pecas/<peça>.png` (base) + `rotulos.png`; o `ambiente.webp` fica como referência do teste e como fallback |
| frente de cima | `frente-cima.png`, recorte fixo | o recorte `FRENTE_CIMA` da pilha montada do tema (o arquivo fica como referência) |
| braseiro | `braseiro.png`, `braseiro-frente.png` | os mesmos, por tema (peça 27) |
| molduras | `molduras.webp` | `molduras.webp` sem a placa e o musgo + `pecas/placa.png`, `pecas/musgo.png` |
| céu | `ceu.webp` | igual (D5) |
| medidas | `santuario_pontos.py` | + seção "peças": caixas, âncoras, modo, ordem |
| troca | — | `temas/<tema>/` + `[hud] santuario_tema` + `[hud.santuario_pecas]` |

O que **não** muda:

- as folhas da Condessa e dos pets;
- a `Geometria` (pisos, `TrocaEscada`, degrau), os `PONTOS` e o `VAGAS.md`;
- os textos e o layout;
- a tela `"pixel"`.

## 2. Arquitetura

```
hud/wired/
  santuario_pontos.py      (muda, E0) seção "peças": PECAS_ORDEM, caixas, âncoras, modo, ESCADA_DEGRAUS…
  santuario_pecas.py       sem Qt (E1): a lista das peças (nome, ordem, plano, grupo, modo, vivo), os temas
                           (procura, herança, fallback), a leitura da config, o conferencia.json
  santuario.py             (muda, R3) paint_fundo usa a pilha do tema (cache por tema × tamanho); frente()
                           devolve o recorte FRENTE_CIMA da pilha; fallback ambiente.webp
hud/images/santuario/
  rotulos.png              8 bits, um índice de peça por pixel QHD (a partição do ambiente)
  pecas/<peça>.png         as peças base, RGBA, recortadas à bbox; pecas.json com o canto de cada uma
  temas/<tema>/            tema.toml, <peça>.png com o mesmo nome, conferencia.json
hud/tools/
  santuario_pecas_preparar.py  máscaras verdes → rotulos.png → pecas/ (R1); fundos limpos → peças de trás (R2)
  santuario_pecas_check.py     a conferência (X1) e as prévias em scratch/santuario-pecas/
  santuario_pecas_tema.py      a saída do AI Studio → temas/<tema>/<peça>.png (T1)
```

- As fontes (os recortes mandados, as saídas do AI Studio, os prompts) ficam em
  `~/Documentos/condessa-pet/pixel-art/fonte/santuario/pecas/`, fora do repo, como as das camadas. A
  numeração dos prompts continua a partir do **70**; a faixa 58–69 fica para as A* do santuário-vivo.
- As ferramentas usam numpy, PIL e scipy, rodam com `.venv/bin/python -I` e não usam Qt. O HUD só lê
  PNG e monta a pilha com o `QPainter`.

## 3. Ordem de pintura e planos

```
céu (ceu.webp, igual)                                                     plano céu
── ambiente: a pilha do tema, montada uma vez (cache) ──────────────────  plano ambiente
 1 paredes · 2 madeira · 3 escada-lateral · 4 piso-baixo · 5 guarda-corpo-baixo · 6 escada
 7 viga-cima · 8 guarda-corpo-cima · 9 vasinhos · 10 correntes · 11 estandarte · 12–17 lanternas
 18–22 vasos · 23 quiosque · 24 sakura · 25 trepadeiras (D7) · 26 flores
── os pets "frente" → a Condessa → os pets "cima" ──────────────────────  plano ambiente
── frente: o recorte FRENTE_CIMA da mesma pilha (790–2005 × 430–585) ────  plano ambiente
── braseiro + braseiro-frente (elemento C3, do tema) ────────────────────  plano ambiente
── molduras (sem a placa e o musgo) · placa · musgo ─────────────────────  plano molduras (parado)
── textos, balão ─────────────────────────────────────────────────────── parado
```

- **"Atrás" e "frente".** Na pilha, o que importa é a ordem (1–26). O que cobre a Condessa continua sendo
  o retângulo `FRENTE_CIMA` recortado da pilha, como hoje. Com isso o comportamento lá em cima fica
  idêntico: ela aparece entre as grades onde atrás é abertura, e o topo da escada a cobre quando ela entra
  pelo alçapão. As peças 7–9 são as que o retângulo pega. Num tema, elas precisam cobrir a mesma faixa
  (§4).
- **As peças animadas** (lanternas, quiosque, estandarte, vasos, flores, sakura) saem da pilha parada
  quando o santuário-vivo as anima. A pilha é montada sem elas (o fundo limpo aparece) e cada uma vira um
  elemento no mesmo lugar da ordem: as lanternas, os vasos e a tela pintam antes da Condessa, como hoje.

## 4. O contrato de troca ("mesma proporção")

Cada peça tem, no `santuario_pontos.py` (só números):

- `caixa`: o (x, y, w, h) da base. A peça do tema é gravada com essa caixa.
- `ancoras`: os pontos, linhas e caixas funcionais (tabela abaixo).
- `modo`: `travada` ou `livre` (D3).

A conferência (`santuario_pecas_check.py`) lê o alfa e a luz da peça do tema e mede:

| peça | âncora | como mede | tolerância |
|---|---|---|---|
| `escada` | trilhos x 1852–1867 / 1957–1975 | colunas com alfa ≥ 90% entre y 569–986 | ± 2 px |
| | degraus `ESCADA_DEGRAUS` (o y de cada um, passo ≈ 50, do pé 986 ao topo 569) | picos do perfil de alfa por linha entre os trilhos | ± 2 px cada |
| `piso-baixo` | linha dos pés 975; borda de trás 925; borda da frente 1005 | faixa y 930–1000 opaca em `LIMITES["baixo"]` (860–1840) | ≥ 99%; bordas ± 3 px |
| `viga-cima` | faixa 545–585 | opaca em `LIMITES["cima"]` (860–1830) | 100% |
| `guarda-corpo-cima` | topo 440, base 540 | cobertura do alfa por coluna, dentro da `FRENTE_CIMA` | topo ± 3 px; cobertura ± 5% da base |
| `guarda-corpo-baixo` | topo 861, pé 925 | topo do alfa em x 860–1840 | ± 3 px |
| `quiosque` | tela `QUIOSQUE_TELA` (1651, 769, 71, 53); pé y ≈ 984; ponto de digitar (`PONTOS["terminal"]`, x 1690; a altura na E0) | a tela opaca e o pé apoiado no piso | caixa da tela ± 2 px, ≥ 98% opaca; pé ± 2 px |
| `lanterna-*` | gancho (E0); vidro `LANTERNAS[n]["vidro"]`; chama `LANTERNAS[n]["chama"]` | o topo do alfa; o centróide dos 10% mais claros | ± 2 px; chama dentro do vidro |
| `vaso-*` | pé `VASOS[n]["pe"]`; folhas `VASOS[n]["folhas"]` | a boca do vaso; a bbox das folhas | pé ± 2 px; folhas dentro da caixa + 4 |
| `estandarte` | barra de cima y ≈ 186; caixa `ESTANDARTE_CAIXA` | o topo do alfa | ± 2 px |
| `correntes` | as pontas de baixo encostam na `placa` (y ≈ 255) | o alfa da última linha | ± 2 px, sobreposição ≥ 3 px (para o parallax) |
| `sakura` | a copa `SAKURA_COPA` (as pétalas nascem nela) | a bbox do rosa | ± 4 px |
| `braseiro` | `BRASEIRO_XY`, `BRASEIRO_TAM`, `BRASEIRO_BORDA_Y`, `BRASEIRO_CHAMA` | a bbox e a borda | ± 2 px |
| `placa` | `PLACA` (o texto do momento cabe nela) | a bbox | ± 2 px |
| todas | silhueta | `travada`: o alfa é o da base (igual); `livre`: cabe na caixa + 4 px e tem IoU ≥ 0,85 | — |
| todas | luz (aviso, não falha) | a luminância média dentro de ± 30% da base, para a cena noturna continuar lendo | — |

Além da tabela, a conferência:

- grava a prévia `scratch/santuario-pecas/<tema>/`:
  - a base e o tema lado a lado, com as âncoras desenhadas;
  - a Condessa em cada `PONTO` e nos quadros da subida (`TrocaEscada`);
  - a gata e o Pikachu nos pontos deles, e o mapa de vagas por cima;
- grava `temas/<tema>/conferencia.json`, com o resultado e o hash de cada peça.

O HUD (S5) só confere o hash e a caixa, que é barato. Uma peça sem conferência, ou com FALHA, cai na base.

**Silhueta travada** (I5): a ferramenta do tema recorta a arte nova pelo alfa da base. Um pixel opaco na
base que saiu transparente na arte nova recebe a cor do vizinho mais próximo da arte nova. Assim, nas
peças de que ela depende, as âncoras batem por construção e a conferência só confirma.

## 5. Temas e config

```toml
[hud]
santuario_tema = "futurista"      # padrão "base"; MAGI_SANTUARIO_TEMA também vale

[hud.santuario_pecas]             # opcional (D2): troca por peça ou grupo, por cima do tema
lanternas = "futurista"           # grupo: as 6 lanternas
escada = "base"
```

- **Grupos**:
  - `estrutura` = paredes, madeira, escada-lateral;
  - `pisos` = piso-baixo, viga-cima;
  - `guarda-corpos` = os dois;
  - `lanternas`, `vasos` (inclui os vasinhos), `decoracao` = correntes, estandarte, sakura, trepadeiras,
    flores;
  - `molduras` = placa, musgo.
- **Procura de um tema**: primeiro `MAGI_SANTUARIO_DIR/temas/<tema>/` (padrão
  `~/.local/share/magi/santuario/temas/`, fora do repo, para arte de terceiros, como o papel da rádio),
  depois `hud/images/santuario/temas/<tema>/`.
- **`tema.toml`**: `nome`, `herda` (padrão `"base"`; um tema pode herdar de outro), `descricao` e a origem
  (os números dos prompts). A cadeia de uma peça é: a troca por peça → o tema → `herda` → … → `base`.
- **A base é um tema como os outros**, só que mora em `pecas/`. Um tema não traz `rotulos.png`: a
  partição é da base, e o tema só troca o conteúdo das peças.
- **Arte do Pedro × de terceiros.** Um tema gerado no AI Studio a partir do quarto é derivado da arte do
  Pedro e pode ir para o repo (como as camadas). Um tema com arte de outra pessoa (um pack comprado, um
  personagem) fica só fora do repo.
- **Trocar em tempo de execução**: ver o §12.4.

## 6. (cancelado em 2026-12-02) Como as peças base saem do ambiente (R1)

1. **Máscaras (A1).** Para cada peça (ou grupo de peças vizinhas que não se tocam), o recorte do quarto
   (caixa + 48 px, ampliado 2× sem suavizar) vai ao AI Studio numa conversa nova, com o pedido: "pinte de
   #00FF00 puro tudo o que não for <a peça>". Como nas camadas:
   - o verde serve **só de máscara**;
   - o realinhamento é por blocos (`melhor_desvio` do `santuario_camadas.py`), porque o modelo desloca
     alguns px por região;
   - a volta ao QHD é ÷2.

   As peças em frente às aberturas (lanternas de cima, estandarte, correntes, grades de cima) quase não
   precisam disso: o alfa do ambiente já as separa, e a máscara só corta o que encosta na madeira.
2. **Rótulos.** A ferramenta junta as máscaras num `rotulos.png`:
   - onde duas máscaras disputam um pixel, ganha a peça da frente (a de maior ordem);
   - o pixel sem máscara fica com `paredes` ou `madeira`, a que for maior entre as vizinhas;
   - as máscaras valem só dentro da caixa da peça, dilatada 2 px;
   - fora da zona visível (molduras com α ≥ 230), tudo fica com a estrutura.
3. **Peças.** Cada peça é o `ambiente.webp` onde o rótulo é dela, recortada à bbox. O canto vai em
   `pecas.json`.
4. **Teste de equivalência** (`tests/hud/test_santuario_pecas_base.py`):
   - a pilha montada em numpy é igual ao `ambiente.webp`, byte a byte (a partição garante isso, e o teste
     prova);
   - o recorte `FRENTE_CIMA` da pilha é igual ao `frente-cima.png`;
   - molduras + placa + musgo dão o `molduras.webp`;
   - no Qt, a `TelaSantuario` no tema base dá a mesma imagem de hoje (≤ 1 por canal).
5. **Costura.** Uma máscara errada não aparece na base, porque a pilha é igual de qualquer jeito. Ela só
   aparece num tema: sobra uma franja da base numa peça trocada. Por isso a prévia da R1 pinta cada peça
   de uma cor chapada, e o Pedro olha os cortes antes da A3.

## 7. (cancelado em 2026-12-02) Fundos limpos (R2)

A peça de trás é guardada completa por baixo da da frente (I2). Só precisam de arte nova os pixels em que a
peça da frente cobre algo sólido, na zona visível:

| peça da frente | atrás dela | precisa de AI Studio? |
|---|---|---|
| lanternas de cima, estandarte, correntes, grades de cima, a parte das lanternas de poste em frente à cidade | abertura | não: alfa 0 |
| lanterna `parede-dir`, as partes das lanternas de poste sobre a coluna | parede, madeira | sim |
| vasos (5), vasinhos | guarda-corpo, parede, piso | sim |
| quiosque | guarda-corpo-baixo, piso (e cidade: alfa 0) | sim |
| sakura | parede, abertura | sim (só a parte visível) |
| flores | paredes | sim |
| trepadeiras (D7) | paredes, madeira | sim, a maior área (fase própria) |
| escada, pisos, viga, paredes, madeira (travadas) | — | não: a silhueta não muda, nada aparece atrás |

Como se faz:

1. **A2.** O recorte do quarto (caixa + 48 px, 2×) vai ao AI Studio com: "remova <a peça> e repinte o que
   está atrás dela (a mesma parede, o mesmo guarda-corpo, o mesmo chão continuando), no mesmo pixel art;
   não mude mais nada". Numa segunda conversa, quando a peça encosta numa abertura: "pinte de #00FF00 o céu
   e a cidade".
2. **Realinhar.** A saída é realinhada por blocos contra o recorte original. Como fora da peça nada mudou,
   o alinhamento é firme.
3. **Remendo.** O remendo é a máscara da peça dilatada 2 px. As cores vêm da saída da A2. O pixel que caiu
   no verde da abertura fica com alfa 0.
4. **De quem é cada pixel do remendo.** Ele vai para a peça de trás certa por propagação do rótulo vizinho,
   só entre as peças de ordem menor (a parede continua parede, o guarda-corpo continua guarda-corpo).
   Quando a propagação errar, uma máscara verde da peça de trás corrige.
5. **Teste.**
   - A base continua igual (S1): o remendo fica todo debaixo de pixels opacos da peça da frente. Onde a
     peça da frente é translúcida, o remendo é alfa 0 (S2).
   - A prévia `sem-<peça>.png` monta a pilha sem a peça, e o teste confere que não ficou nenhum pixel
     transparente fora das aberturas.

## 8. Como um tema novo é gerado (A3, T1)

1. **O pedido.** O recorte da peça no quarto (caixa + 48 px, 2×) vai ao AI Studio com: "retexture só
   <a peça>: <material>. Mesma forma, mesmo contorno, mesmo tamanho e posição; o mesmo pixel art (traços de
   2–3 px), a mesma luz noturna e a paleta roxa; não mude mais nada". Para o futurista, o material é
   "metal escovado escuro, frisos de neon ciano e magenta, vidro fosco". O Pedro ajusta o texto na A3.
2. **A máscara.** Numa conversa nova, a saída vai com "pinte de #00FF00 tudo o que não for <a peça>".
3. **`santuario_pecas_tema.py`:**
   - realinha por blocos contra o recorte base, usando a vizinhança que não mudou;
   - aplica a máscara verde e pega as cores da saída do passo 1;
   - volta ao QHD (÷2) e recorta à caixa;
   - aplica o modo: na `travada`, recorta pelo alfa da base e fecha os buracos; na `livre`, mantém o alfa
     da máscara;
   - grava `temas/<tema>/<peça>.png` e o `tema.toml`, guarda os números dos prompts e roda a conferência.
4. **Se falhar.** Se a peça falhar numa âncora livre, ou ela é refeita (um prompt mais firme: "keep the
   rungs at exactly the same height") ou passa a ser travada. A ferramenta não estica nem desloca a arte
   para "consertar" a âncora: isso esconderia uma forma errada.

## 9. Custo

- **Montagem.** A pilha é montada uma vez por `(tema, tamanho)`, ao abrir o HUD ou trocar de tema: 3
  peças grandes + ~26 pequenas, com `drawImage` num QImage QHD. Estimo ≤ 100 ms, e a F0 mede. As peças
  são liberadas depois, menos as animadas.
- **Memória.** Fica igual: a pilha toma o lugar do `ambiente.webp` no cache, e o recorte da frente é o
  mesmo de hoje.
- **Parada**, a tela repinta o mesmo que hoje, porque a pilha é um pixmap só, como o ambiente. Com o
  santuário-vivo, a regradução por hora (C1) passa a ser sobre a pilha (a chave do cache ganha o tema).
  As peças vivas repintam só a caixa delas.
- **Disco.**
  - As peças base ocupam ≈ o `ambiente.webp` (são uma partição) mais os remendos (estimo +10%), e o
    `ambiente.webp` fica como referência.
  - Um tema parcial (a prova) ocupa ≈ 0,5 MB. Um tema completo, ≈ 4 MB.
  - O repo é público, e o tamanho entra na D4: temas pesados podem morar fora.

## 10. O que muda no santuário-vivo (D6)

O vivo fica **em espera** pelo pedido do Pedro, e a parte dele que anima o ambiente passa a ser montada
sobre as peças:

| tarefa do vivo | o que muda |
|---|---|
| **A4** (clean plates do vento) | **sai**: vira a A2 + R2 daqui (os fundos limpos de todas as peças, não só as do vento) |
| **W1/W2** (estandarte, vasos, flores) | usam as peças `estandarte`, `vaso-*` e `flores` e a pilha sem elas. Não precisam mais de `<objeto>_pecas.png` com fundo próprio, só da divisão interna "folhas × vaso" para o balanço. Esperam a R2. |
| **L1** (lanternas) | a caixa, o gancho, o vidro e a chama vêm do contrato, e a lanterna pintada é a do tema. A versão apagada sai do próprio vidro (escurecido), em qualquer tema. Espera a R3. |
| **L2** (tela do quiosque) | pinta em `QUIOSQUE_TELA`, que o contrato trava, e funciona em qualquer tema. Espera a R3. |
| **C1** (céu e ambiente por hora) | o `graduar("ambiente")` recebe a pilha do tema em vez de ler o `ambiente.webp`, e a chave do cache ganha o tema. Os recortes (frente, braseiro) também. Espera a R3. |
| **P1** (pétalas) | usa a âncora `SAKURA_COPA` (o mesmo número); não depende |
| V0/V1, A1–A3, C2–C5, P2, L3 | não dependem; voltam quando o Pedro liberar |

O arquivo parcial **`hud/wired/santuario_ceu.py`**, da C1 interrompida, fica **guardado como está, sem
commit e sem uso** (nada o importa) até a C1 voltar. Quando voltar, a C1 troca só a entrada do ambiente.

## 11. Riscos

- **O modelo muda a forma.** O AI Studio estica e desloca alguns px. Por isso as peças funcionais são
  travadas (D3), as outras passam na conferência e o realinhamento é por blocos, usando a vizinhança que
  não mudou.
- **Franjas nos cortes.** Uma máscara curta deixa uma borda da base numa peça trocada. A prévia em cores
  chapadas (R1) e a dilatação de 2 px resolvem antes do primeiro tema.
- **Luz que não casa.** Uma peça futurista "acesa" demais destoa da noite. O prompt pede a mesma luz e a
  conferência avisa pela luminância. Quando o vivo voltar, a regradução e o véu passam por cima de tudo
  igual.
- **A placa nas molduras e as correntes no ambiente.** Com o parallax do vivo, as correntes andam e a
  placa não. A conferência exige que as correntes entrem ≥ 3 px atrás da placa, para não abrir fresta.
- **A frente de cima num tema.** Se um guarda-corpo livre for vazado demais, ela aparece mais lá em cima.
  A cobertura fica em ± 5% da base, e a prévia com ela no `varanda` e no `escada-topo` mostra o resultado.
- **Tamanho do repo.** Ver §9. Um tema completo vai ao repo só se o Pedro quiser.
- **Mistura de temas por peça** (D2). Juntar a escada de metal com o piso de madeira pode ficar estranho. É
  escolha do Pedro, e a conferência só avisa.
- **Trabalho de AI Studio.** São umas 20 máscaras (A1) e uns 12 fundos (A2), e cada uma é uma conversa. Dá
  para agrupar as peças vizinhas que não se tocam num recorte só, e as das aberturas quase não pedem nada.

## 12. Três camadas, peças geradas e troca animada (D5, D10, D11 e D24 aprovadas em 2026-12-02)

### 12.1 Camadas e arquivos

- Um tema continua uma pasta só, plana: `temas/<tema>/{tema.toml, conferencia.json, <peça>.png}`. Ela pode trazer
  peças de uma, duas ou três camadas. A config diz qual tema vale em cada camada.
- Novas "peças" de tela inteira, 2560×1440: `ceu` (fundo), `molduras-inteira` (gráficos) e `estrutura-inteira`
  (cenário, D16). Na pasta da arte os arquivos se chamam `ceu.png`, `molduras.png` e `estrutura.png`; `molduras` e
  `estrutura` já são nomes de grupo na config.
- Um tema só tem PNG. Os `.webp` de hoje são o tema `base`.
- Sem `molduras` do tema, o `musgo` dele é ignorado (o antigo apareceria por baixo); a `placa` é travada e vale.

### 12.2 Montagem (`santuario.py`)

- `resolver(cfg)` → `Montagem`: o arquivo do céu, a lista da pilha e a lista dos gráficos, ou `None` = o `.webp` de
  hoje. Tudo `None` é a tela padrão, pelo caminho de código de hoje.
- A pilha é pintada na ordem das peças. `trepadeiras` (D7) e `escada-lateral` (D16) são opcionais e o `braseiro` é elemento, não entra na pilha.
- A **frente derivada** é o retângulo `FRENTE_CIMA` da pilha montada. Com o `ambiente.webp`, vale o
  `frente-cima.png`.

### 12.3 Contrato das peças geradas

Não há peça base para comparar, então a primeira pilha é medida em duas partes:

- **peça a peça, pelos números** (E0): o tamanho é o da caixa; há uma borda na linha de cada âncora (± tolerância);
  as caixas funcionais (tela, trilhos, vidro, faixa da viga) estão cobertas; a chama fica no vidro;
- **a pilha inteira, pelo alfa do `ambiente.webp`**, com folga de 4 px nas beiradas: nenhum buraco, nenhuma
  abertura tampada e nenhum pixel translúcido nas partes sólidas (costura).

Depois da D14, a pilha aprovada vira a pasta de referência (`--base`) e os temas seguintes passam pela
conferência relativa do §4 (silhueta travada ou IoU, âncoras, cobertura, luz).

### 12.4 Troca animada

1. Um `threading.Thread` lê e monta as imagens do tema novo no tamanho da tela (`QImage`).
2. A linha do desenho só converte em `QPixmap` e troca **blocos** de 40 px QHD, em anéis a partir do peito dela (a
   `origem`), com um sorteio fixo na borda. Só as camadas que mudaram trocam. A frente de cima troca junto.
3. Começa com estrelas em volta dela. Os blocos recém-trocados ficam acesos por alguns passos. No fim vem o "tcham": um
   clarão curto e estrelas de pixel.
4. Cada passo repinta só o quadrado que mudou. Medido em QHD, com o tema sintético (45 passos de 50 ms): pior quadro
   ≈ 30 a 38 ms, média ≈ 14 ms; a carga (≈ 0,25 s) é em outra thread e prende o desenho no máximo 0,1 ms. A tela inteira
   parada custa 10–12 ms.

O gatilho é a escolha gravada: `santuario_pecas.gravar_escolha(camada, tema)` escreve
`~/.local/state/magi/santuario-temas.json` (`{"fundo": …, "cenario": …, "graficos": …}`) e o HUD aberto olha o arquivo a cada
2 s. Ordem de quem vale: `MAGI_SANTUARIO_TEMA` → escolha gravada → `config.toml` → `base`.

**Tudo junto** (Pedro, 2026-12-03, depois de ver `aprovacao/troca-jogo/05`): quando mais de uma camada muda, elas
trocam de uma vez, numa magia só, com o tcham (`TelaSantuario.ir_para`). Vale também para o "muda tudo" do menu ou da
Condessa: as três gravações que caem dentro dos 2 s da vigia viram uma troca só; as que chegam com uma magia em
andamento vêm juntas numa segunda magia. A cascata (uma camada por vez) saiu.

**Tema pelo jogo** (decisões do Pedro, 2026-12-03; `santuario_jogo.py`): "entra ao abrir, volta ao fechar". Usa o
mesmo detector e o mesmo debounce do acessório dela (5 s para entrar, 2,5 s para sair). O jogo declara o tema **fora do
repo**, em `<MAGI_SANTUARIO_DIR>/jogos/<id>/santuario.toml` (`tema = "…"` e, se quiser, `fundo`, `cenario`, `graficos`);
o `<id>` é o appid da Steam ou o id específico do acessório. O tema do jogo entra por cima da escolha só nas camadas em
que monta alguma coisa; ao fechar, volta à escolha. Nada é gravado na escolha.

- **Dois jogos:** vale o último a abrir entre os que têm tema ("fica o tema do A"). O jogo sem tema que abre por cima
  não muda nada; fechou o que tem tema, volta à escolha.
- **Troca à mão:** "não é pra dar pra trocar uma camada só, por enquanto". Enquanto o tema do jogo vale, o HUD grava
  `santuario-jogo.json` ao lado da escolha, com o pid dele. O menu da bandeja desabilita as camadas ("tema do jogo
  ativo") e a Condessa responde que o tema do jogo está ativo. Se a escolha mudar mesmo assim, ela espera o jogo fechar.
- **Fecha no meio:** a troca em andamento termina, com o tcham, e a volta vem logo depois, numa segunda magia.
- **Sem a arte:** nada muda, um aviso no log. Com `MAGI_SANTUARIO_TEMA`, nada.
- **Sem chave** para desligar: para um jogo não trocar, basta não ter o `santuario.toml` dele.
- **Só com o jogo** (Pedro, 2026-12-05): o tema de um jogo, e os que herdam dele (`santuario_jogo.temas_de_jogo`), só
  vale com aquele jogo ativo. Ele some do menu da bandeja e do pedido à Condessa (ela diz que é tema de jogo). Na
  escolha gravada e no `config.toml`, ele é pulado (`ler_config(fora=…)`): a camada cai para o nível de baixo (escolha →
  `config.toml` → base). O HUD já abre na escolha normal. Se um jogo ganha o tema com ele escolhido à mão, ele sai com a
  magia (o HUD relê os temas de jogo a cada 30 s, `JOGOS_S`). A escolha gravada não é apagada: sem o `santuario.toml`,
  ele volta a ser um tema comum.
- **Fila do jogo** (início calmo, 2026-12-04; `fila_jogo.py`): o tema é a etapa `cenario`, a primeira da fila. O
  debounce de 5 s anda junto com a espera, mas o tema só chega na tela depois da abertura e dos 10 s da fila
  (`WiredUI._pedir_tema_jogo`); até lá o cenário fica como está, inclusive o tema de um jogo que já valia quando outro
  abre por cima e a fila recomeça. A roupa espera a magia do tema acabar. Voltar à escolha (o jogo com tema fechou) não
  espera a fila.

### 12.5 Luz e hora (`santuario_luz.py`)

- Só para tema que traz a luz: os três céus no fundo (`ceu-dia`, `ceu-tarde`, `ceu`) e `luz = "#rrggbb"` no `tema.toml` do
  cenário. No tema padrão nada muda, e o fundo em cache deixou de depender da hora (eram 57 repinturas inúteis por dia;
  agora só os vivos repintam).
- `hora_em(now)`: mistura de dois céus em 16 avos, véu do cenário, véu dela e 6 níveis de lanterna (0–8), uma a uma.
- O véu e as lanternas formam um mapa de luz que **multiplica** o cenário, recortado pelo alfa (não vaza para o vão); um
  brilho fraco por cima. A chama treme em 3 degraus, 4/s, só na caixa do vidro.
- Ela, os pets e os itens são pintados numa camada que recebe o mesmo mapa, com o véu dela. O fogo, as pétalas e os
  vagalumes pintam direto.
- Um degrau de hora é montado em outra thread e entra de uma vez (≈ 20 ms). Um salto grande vem com a magia.

### 12.6 Pedir à Condessa

- **Entrada:** a ferramenta `santuario_tema(camada, tema)` do agente (`magi/agent/tools/santuario.py`), por texto ou voz, com `camada` em `fundo|cenario|graficos`. Ela
  grava o mesmo `santuario-temas.json` (troca atômica: arquivo temporário + `os.replace`, mantendo as outras camadas). O HUD
  faz o resto, com a magia. Não precisa de socket nem de evento.
- **Quais temas existem:** as pastas com `tema.toml` em `~/.local/share/magi/santuario/temas/` e em
  `hud/images/santuario/temas/`, mais `base` ("o de sempre"). Nome que não existe: ela diz os que há.
- **Com o HUD fechado** a escolha fica gravada, e a fala dela diz que vale quando abrir.
- **Sem o nome do tema** ela só diz quais há. O nome vale sem acento nem maiúscula, e basta o começo quando só um casa.
- **Para o turno dela:** a ferramenta grava e a fala vem em seguida; a magia começa até 2 s depois de gravar. Para a fala
  vir sempre antes, o turno precisaria de um gancho "depois de falar", que o núcleo não tem.

### 12.7 Molduras por tema: vidro, fita de LED e bordas (2026-12-04, tema `night-city`)

- **Peças:** `molduras-inteira` (o vidro e o metal, com a fita apagada) e a nova `molduras-led` (só a luz, com alfa),
  ambas na camada `graficos`, 2560×1440. A fita só vale com as molduras do mesmo tema (`Montagem.led`). Os temas sem
  fita, e a `base`, ficam como hoje.
- **T1:** as molduras guardam o vidro translúcido (alfa ≥ 128; abaixo vira 0) e a fita guarda o alfa inteiro. A
  conferência deixou de exigir o recorte exato das de hoje: nada (nem o brilho da fita) pode tampar as aberturas do
  `molduras.webp`, e as caixas de texto (`santuario_layout.CAIXAS`) têm de ficar cobertas. Entre uma caixa e outra
  o cenário pode aparecer.
- **Geometria (`santuario_molduras.py`, sem Qt):** a tabela `NIGHT_CITY` (caixa por fora, material, espessura,
  fita) é a fonte da verdade; a arte, gerada fora do repo, só pinta por cima dela. `bordas(tema, escala)` dá os lados
  de cada moldura com o `uso` (cima: apoiar e sentar; baixo: pendurar; lados: encostar) para a brincadeira da
  Condessa com as molduras (quarta parede), que ainda não existe.
- **Fita na tela (`TelaSantuario`):** pintada por cima das molduras. Liga ao abrir o HUD com o tema e no fim da troca
  que traz as molduras novas: o tubo engasga duas vezes, acende e dá o "tcham" (um clarão somado). Na troca que tira
  o tema, ela desliga piscando antes de os blocos começarem. Fora disso, **pulso** leve (6 degraus em 6 s, de 0,8 a
  1), só no canal da fita do metal (`Moldura.canal`, 4 px QHD sobre o metal opaco): o neon do vidro, o gato e o livro
  ficam no cheio. O canal repinta pelo caminho curto (moldura + fita, sem fundo, cena nem textos), a não ser que o
  balão ou os cartões estejam por cima.
- **Quieto:** com jogo aberto ou `graficos_animados = false`, a fita fica no cheio e não repinta.
- **Custo** (QHD, desenho por software, a Condessa parada em casa, sem as pétalas, 20 s, o menor de 5 rodadas):
  hoje 2,3 ms/s; com as molduras do tema e sem fita, 2,4; com a fita pulsando, 3,5 (a fita: 10 repinturas/s,
  0,9 ms/s, ≈ 0,09% de um núcleo); com jogo aberto, 2,6 (sem custo da fita). A fita ocupa mais uma imagem da tela
  inteira na memória (≈ 15 MB em QHD).

### 12.8 Cores do texto, das barras e dos gráficos por tema (2026-12-04, tema `night-city`)

- **Como a cor é escolhida:** cada texto, barra e gráfico do `santuario_layout` guarda uma *chave* da `PALETA` (`tx`
  valor, `mu` rótulo, `ti` título, `vi`/`gr`/`bl` as unidades, `pk` enfeite, `ok`/`alerta`/`perigo` estado, `cr`/`dr`
  a madeira, `fundo` trilho, `grade`). Quem pinta (`santuario_textos`) pede o hex a `santuario_layout.cor(chave,
  caixa, papel)`, com o papel de quem pede: `texto`, `barra` (e o trilho) ou `linha` (o gráfico, a grade, e as
  legendas ■ e setas ↓ ↑, que levam a cor da linha).
- **Tema:** `cores_do_tema(paleta, madeira, papeis, quente)` resolve de uma vez a tabela `(papel, na madeira?) →
  chave → hex`; `definir_cores` a põe em uso. A pintura é a mesma para todos os temas: só a tabela muda. Sem tabela
  (os temas de hoje e a `base`), `cor` lê a `PALETA` e a `MADEIRA` como antes: o lilás, o verde e o azul-gelo ficam.
- **`night-city`** (`santuario_molduras.CORES`, a paleta da pesquisa em um lugar só): rótulo `#b5534e`, título e
  nome das unidades `#ff5e56`, valor `#5ef6ff`, NORMAL/ONLINE `#1ed676`, aviso, LIVE e 80°+ `#f2b636`. Toda barra em
  ciano sobre o trilho `#1e5a5e` (também a grade); a barra da leitura da unidade (TEMP da CPU e da GPU, RAM) fica
  amarela quando o estado sobe (`quente`: só neste tema). Linhas: CPU ciano, GPU ciano médio `#5a9ea2`, RAM vermelho
  médio `#ca363a` (as três do LOAD HISTORY continuam diferentes); na rede, ↓ vermelho médio e ↑ ciano médio. A rádio é
  de vidro: sem a troca da madeira.
- **Faixa de título** (arte, fora do repo): vermelho bem escuro `#3e161a` com contorno `#7a2626`, opaca, no miolo do
  MAGI SYSTEM, SYSTEM ACTIVITY, NETWORK, LOAD HISTORY, UNIT SPEC e PILOTS. Sai do mesmo gerador das molduras.
- **Troca:** abrir o HUD com o tema já põe as cores dele. Na troca de tema que muda as molduras, as cores vão das de
  antes às novas em `CORES_DEGRAUS` (6) degraus durante a varredura dos blocos (`misturar`, cor a cor); cada degrau
  repinta as caixas de texto. O "tcham" da troca cai por cima das novas. Se a troca falhar, voltam as de antes.
- **Custo:** nenhum fora da troca (a tabela é resolvida uma vez; a pintura pede um dicionário). Na troca, 7
  repinturas das caixas. Medido com as molduras v2 (mesma máquina, com outros testes rodando): fita 0,9 ms/s, 10
  repinturas/s, como na §12.7.

### 12.9 O celular de capa laranja: barras de vida e a cara viva (2026-12-09, tema `capa-laranja`)

- **Onde entra:** um tema só de gráficos (`temas/capa-laranja/`, com `molduras-inteira` e `molduras-led`), pedido
  pela camada `graficos` do `santuario.toml` do jogo (`tema = "lumiose"`, `graficos = "capa-laranja"`): o cenário
  continua o do jogo. O nome da pasta é neutro (é a chave das tabelas do repo).
- **Geometria:** `CAPA_LARANJA`, as caixas do `NIGHT_CITY` sem a fita no topo: capa de 10 px no lugar do metal e o
  celular de 8 px no player e na rádio.
- **Cores (§12.8, `CORES["capa-laranja"]`):** título e nome das unidades `#ff8a40`, rótulo `#c98a64`, valor
  `#8ae4ff`, segundos/LIVE/upload `#ffd84a`. As barras são as de vida dos jogos: toda barra verde `#60d868` sobre
  `#22303e`; a da leitura quente fica amarela `#f8c030` no 80°+/88%+ e vermelha `#f85838` no 90°+/95%+ (o papel
  `barra` troca `alerta` por `perigo`; o texto do estado fica amarelo). Linhas: CPU `#6fd6ff`, GPU `#ffd84a`, RAM e
  ↓ `#f0503c`. Sem a troca da madeira.
- **Detalhe vivo (`Vivo`, `VIVOS`):** canais próprios do tema, no lugar do pulso: a cara (2266..2362 × 196..242, no
  topo do NOW PLAYING) e os dois bracinhos (2068..2092 e 2530..2544 × 350..410). A luz traz a cara de olhos abertos;
  a moldura, por baixo, de olhos fechados. A **piscada** (o canal a 0 por 0,12 s; às vezes dupla) vem a cada 5–9 s;
  o **raio** (o canal acima de 1, o clarão do "tcham") a cada 40–90 s. A agenda é sorteada e só anda para a frente.
  `com_jogo`: anda também com jogo aberto (Pedro); com `graficos_animados = false`, para no cheio.
- **Entrada:** a mesma da fita (§12.7): no fim da troca, ou ao abrir o HUD com o tema, "o celular liga": os olhos
  fechados, o engasgo, os olhos abertos e o clarão. A saída apaga piscando.
- **T1:** nos canais vivos, a moldura não pode ser meio transparente e a luz só fica em cima de moldura opaca
  (`conferir_canais_vivos`): a piscada repinta pelo caminho curto, por cima do que já estava.
- **Custo** (QHD, por software, a Condessa parada em casa, sem os elementos do palco, 120 s depois do "tcham", o
  menor de 5 rodadas; a máquina estava com carga ~22, então os ms são ruidosos): a cara repinta 1,3 vezes por
  segundo (três canais pequenos por evento), 0,15 ms/s (≈ 0,015% de um núcleo); com jogo aberto, 1,45 repinturas/s e
  0,17 ms/s. O pulso da NC: 10 repinturas/s e 0,9 ms/s.

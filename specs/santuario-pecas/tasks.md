# Tarefas — Santuário em peças

> **Status (2026-12-02, noite): aprovado em parte, código retomado** ([APROVACAO](APROVACAO-2026-12-02.md)). A1, A2, R1 e
> R2 saem; no lugar entram a G1 (a ficha é a [FICHA-ruina-pecas.md](FICHA-ruina-pecas.md)) e a G2.
>
> - **R3 e T1: código e testes prontos, sem commit, sem ver no monitor** (`santuario_luz.py`, `santuario_troca.py`,
>   `santuario_pecas_tema.py`, `test_santuario_camadas_tema.py` e as mudanças nos que já existiam).
> - **Falta:** a arte (G1), a G2, o pedido à Condessa no magi-core (design §12.6), a máscara emissiva (telas e neon), a
>   luz nova do braseiro e o plano vivo entre o céu e o cenário (chuva, astros, nuvens).

Cada tarefa:

- grava as prévias dela em `scratch/santuario-pecas/<tarefa>/`;
- tem testes em `tests/hud/test_santuario_pecas_*.py`;
- deixa a tela `"pixel"` e os testes de hoje verdes;
- termina num commit `git commit -m … -- <caminhos>`, sem `uv sync` e sem reiniciar o `magi-core`;
- reinicia só o HUD.

As tarefas **A*** são artes do AI Studio (R-ARTE): eu rodo no Chrome do Pedro, com ele ligado, mandando o
recorte do quarto e guardando recorte, prompt e saída em
`~/Documentos/condessa-pet/pixel-art/fonte/santuario/pecas/` (prompts a partir do 70). Nenhuma peça é
desenhada do zero, e o verde serve só de máscara.

Enquanto este SDD corre, o santuário-vivo fica em espera (design §10, D6). O `hud/wired/santuario_ceu.py`
parcial da C1 dele fica guardado, sem commit e sem uso.

## Fase 0 — contrato e medidas

- [x] **E0 — Medir as peças.** Ampliar o `hud/tools/santuario_vivo_medir.py` (ou criar o
  `santuario_pecas_medir.py`):
  - a caixa de cada peça da tabela do requirements;
  - o y de cada degrau da escada (`ESCADA_DEGRAUS`) e o pé do quiosque;
  - o ponto onde ela digita no quiosque: o `PONTOS["terminal"]` (x 1690) e a altura das mãos no quadro da
    rotina `pc`;
  - o gancho de cada lanterna, as bordas dos pisos e da viga, e a escada lateral e os vasinhos;
  - a zona visível (molduras com α < 230, dilatada pela folga do parallax).

  Tudo vai para o `santuario_pontos.py`, seção "peças", só números.
  - **Prévia:** `e0/caixas.png`, com as caixas e as âncoras de todas as peças sobre o quarto.
  - **Feito (2026-11-29):** `hud/tools/santuario_pecas_medir.py` (novo; o `santuario_vivo_medir.py` ficou
    como está) → `hud/wired/santuario_pecas_medidas.py` (os números foram para um arquivo próprio para não
    colidir com quem mexia em `PONTOS` no `santuario_pontos.py`, que só é lido). Degraus 617, 663, 694, 730,
    755, 795, 843, 892, 944 (passo irregular); pé do quiosque 984; mãos no `pc` y ≈ 844; ganchos das 6
    lanternas; guarda-corpo de cima 449–542, de baixo topo 862; borda da frente do piso 999; aberturas,
    correntes, fundo dos vasos, vasinhos, sakura, zona visível. Madeira, escada lateral, ganchos de parede e
    fundos dos vasos ≈ (prévia ×3; a R1 refina). Prévia em `scratch/santuario-pecas/e0/`.
- [x] **E1 — `santuario_pecas.py` (sem Qt).** O módulo tem:
  - a lista das peças (nome, ordem, plano, grupo, modo, se é viva);
  - a procura dos temas (fora do repo, depois o repo), a herança e o fallback;
  - a leitura de `[hud] santuario_tema`, `[hud.santuario_pecas]` e `MAGI_SANTUARIO_TEMA`;
  - a leitura do `conferencia.json`.
  - **Teste:** as cadeias de fallback (peça → grupo → tema → herda → base); um nome desconhecido cai na
    base; um tema sem conferência não entra.
  - **Depende de:** E0 só para os números (a estrutura pode começar junto).
  - **Feito (2026-11-29):** `hud/wired/santuario_pecas.py`: `PECAS` (27) + `PECAS_MOLDURAS` (placa, musgo),
    `Peca`/`Ancora` com tolerância, `GRUPOS`, `PILHA_PARADA`, `NA_FRENTE_CIMA`; `carregar_tema`,
    `cadeia_temas`, `cadeia_peca`, `escolher`, `montar` (conferência: resultado ok/aviso, caixa e sha256);
    `ler_config`. Testes em `tests/hud/test_santuario_pecas.py`.
- [x] **X1 — Conferência (`santuario_pecas_check.py`).** Implementa as medidas do design §4 e grava o
  `conferencia.json` e as prévias com a Condessa nos pontos, nos quadros da subida e com as vagas.
  - **Teste:** peças adulteradas a partir da base (um degrau 5 px abaixo, a tela 4 px à direita, um furo
    na viga, um guarda-corpo vazado) falham na âncora certa.
  - **Depende de:** E0, E1. Fecha com a base passando 100% (depois da R1).
  - **Feito (2026-11-29):** silhueta (travada = alfa igual; livre/mista = IoU ≥ 0,85 e bbox da base + 4),
    âncoras medidas na base e na candidata pelo mesmo método (bordas por perfil, alinhamento das caixas nas
    travadas/mistas, chama, gancho), cobertura por blocos do guarda-corpo de cima, luz como aviso;
    `conferencia.json` com sha256 e caixa. Testado com recortes do `ambiente.webp` (a base real é a R1).
    A prévia é só base × tema com as âncoras: a Condessa nos pontos/subida/vagas fica para a T1.

## Fase 1 — artes da base (A*, com o Pedro no Chrome)

- [-] **(cancelada em 2026-12-02) A1 — Máscaras das peças.** Uma conversa por peça, ou por grupo de peças vizinhas que não se
  tocam, com o recorte (caixa + 48 px, 2×) e o pedido "tudo menos <a peça> em #00FF00". Dá umas 20 conversas.
  As das aberturas (lanternas de cima, estandarte, correntes, grades) só se o alfa não bastar. As
  trepadeiras ficam para a A5 (D7).
- [-] **(cancelada em 2026-12-02) A2 — Fundos limpos.** Para as peças com fundo sólido (design §7: a lanterna da parede, as partes
  das de poste sobre a coluna, os vasos, os vasinhos, o quiosque, a sakura, as flores), o pedido é "remova
  <a peça> e repinte o que está atrás". Quando a peça encosta numa abertura, vai também a máscara verde do
  céu e da cidade. Dá uns 12 recortes.

A1 e A2 cabem numa sessão de Chrome, assim que as D* forem aprovadas. A A3 também pode ir na mesma sessão:
ela só precisa dos recortes do quarto, não das peças prontas.

## Fase 1b — peças geradas inteiras (2026-12-02, no lugar de A1, A2, R1 e R2)

- [ ] **G1 — Gerar as peças, uma a uma** (outra instância do Chrome; outro agente). A referência é o quarto
  atual. Cada peça vem inteira, com alfa, na caixa dela, em
  `fonte/santuario/pecas-v2/<tema>/<camada>/<peca>.png`, com o prompt guardado ao lado.
- [ ] **G2 — Conferir e montar a pilha nova.** T1 em cada peça, a conferência da pilha (design §12.3) e a prévia
  ao lado do `ambiente.webp`. **O Pedro aprova antes de qualquer peça virar padrão (D15).**
  - **Depende de:** G1, T1.

## Fase 2 — a base em peças

- [-] **(cancelada em 2026-12-02) R1 — Rótulos e peças base.** O `santuario_pecas_preparar.py` faz:
  - máscaras da A1 → `rotulos.png` (a da frente ganha a disputa, o resto fica com a estrutura);
  - `rotulos.png` → `pecas/<peça>.png` + `pecas.json`;
  - recorta a `placa` e o `musgo` das molduras.
  - **Teste (S1, S2):**
    - a pilha montada em numpy é igual ao `ambiente.webp`;
    - o recorte `FRENTE_CIMA` dela é igual ao `frente-cima.png`;
    - molduras + placa + musgo dão o `molduras.webp`;
    - todo pixel tem um rótulo só.
  - **Prévia:** `r1/rotulos.png`, com cada peça numa cor chapada (o Pedro olha os cortes, design §6.5).
  - **Depende de:** A1, E1.
- [-] **(cancelada em 2026-12-02) R2 — Fundos limpos nas peças de trás.** Os remendos da A2, realinhados, vão para as peças de trás
  por propagação de rótulo (design §7).
  - **Teste:** a base continua igual (S1); onde a peça da frente é translúcida, o remendo é alfa 0; a
    pilha sem cada peça não tem pixel transparente fora das aberturas.
  - **Prévia:** `r2/sem-<peça>.png` para cada peça e um mosaico.
  - **Depende de:** A2, R1.
- [ ] **R3 — O HUD lê as peças e as três camadas (design §12.1, §12.2, §12.4).** Vale o S1 novo ("padrão igual"),
  não mais a pilha igual ao `ambiente.webp`, e não depende mais da R1. O `santuario.py` passa a:
  - montar a pilha do tema (cache por tema × tamanho);
  - servir o recorte da frente a partir dela (`frente()`), no lugar do `frente-cima.png`, para o ator e a
    gata;
  - carregar o braseiro do tema;
  - pintar a placa e o musgo sobre as molduras;
  - cair no `ambiente.webp` se faltarem as peças.

  O `config.example.toml` ganha `santuario_tema` e a tabela `[hud.santuario_pecas]`, comentados.
  - **Teste:**
    - a `TelaSantuario` no tema base é igual à de hoje (≤ 1 por canal), pelo `santuario_tela_check.py`;
    - o `santuario_condessa_check.py` continua passando;
    - sem a pasta `pecas/`, tudo funciona como hoje.
  - **Depende de:** R1 (a R2 pode entrar antes ou depois: com ela, só a pilha muda por baixo, e a tela
    não).

## Fase 3 — temas

- [ ] **T1 — Ferramenta de tema (`santuario_pecas_tema.py`).** Leva a saída do AI Studio à peça do tema:
  realinha, aplica a máscara verde, volta ao QHD, aplica o modo travada ou livre, grava o `tema.toml` e
  roda o X1 (design §8).
  - **Teste:** um "tema" feito da própria base, deslocada 3 px e reescalada 2%, cai na conferência nas
    peças livres e sai alinhado nas travadas.
  - **Depende de:** X1, R1.
- [ ] **A3 — Tema futurista, prova (D4).** No AI Studio: escada, guarda-corpo de cima, as 6 lanternas e o
  quiosque. Para cada um, o pedido de retextura e depois o da máscara verde. O Pedro aprova o material na
  primeira peça antes das outras.
- [ ] **T2 — Tema futurista montado.** Fica em `hud/images/santuario/temas/futurista/`, conferido.
  - **Prévias:** `t2/base-x-futurista.png`, `t2/subida.gif` (ela subindo a escada de metal) e
    `t2/frente-cima.png` (ela no andar de cima, atrás do guarda-corpo novo).
  - **Teste:** a conferência passa; a tela com `santuario_tema = "futurista"` sobe sem aviso; trocar só
    `lanternas` pela tabela também funciona.
  - **Depende de:** A3, T1, R3.
- [ ] **A4 (opcional, se o Pedro gostar da prova) — Tema futurista completo.** Paredes, madeira, piso,
  viga, guarda-corpo de baixo, vasos, estandarte, correntes, placa e braseiro, pelo mesmo caminho; depois
  uma T2 de novo.
- [ ] **A5 + R4 — Trepadeiras (D7).** A máscara das heras e o fundo limpo das paredes e da madeira atrás
  delas (a maior área). Depois a peça `trepadeiras` entra na partição, e o teste S1 continua valendo.

## Fechamento

- [ ] **F0 — Custo.** Usar o `santuario_tela_check.py` na base e no futurista e medir:
  - a montagem da pilha (≤ 100 ms);
  - as repinturas paradas e o tempo por pintura, iguais aos de hoje (11,2/s, 0,39 ms);
  - o tamanho em disco de `pecas/` e de cada tema.
- [ ] **F1 (Pedro) — Monitor.** O HUD na base (igual a hoje?) e no futurista, com ela andando, subindo a
  escada e digitando no quiosque.
- [ ] **DOC — Docs.** Uma seção "peças e temas" no `docs/design/santuario/README.md` (que a D1 do SDD `santuario` cria; se
  ainda não existir, ele é criado aqui): como fazer um tema
  novo, do recorte à conferência.
- [ ] **Z1 — Reabrir o santuário-vivo.** Atualizar o `specs/santuario-vivo/tasks.md` pelo design §10:
  - a A4 sai;
  - W1/W2 apontam para as peças e para a R2;
  - L1, L2 e C1 apontam para a R3 e para o contrato.

  É só texto; a C1 retoma o `santuario_ceu.py` guardado.
  - **Depende de:** R3 (e R2 para os W*).

## Ordem sugerida e paralelismo

> De 2026-12-02 em diante: R3 e T1 em paralelo com a G1; depois G2 → aprovação → T2 → F0 → F1. O desenho abaixo é o
> de antes.

```
E0 ─┬─ E1 ── X1 ──┬── T1 ── T2 ── F0 → F1 → DOC
    │             │          ↑
A1 ─┴──────── R1 ─┼── R3 ────┤
A2 ───────────── R2          │
A3 ──────────────────────────┘
R3 (+R2) ── Z1 ── o santuário-vivo volta (L1, L2, C1, W1, W2)
A4, A5+R4: depois da F1, se o Pedro quiser
```

- **Em paralelo, logo depois da aprovação:**
  - E0 e o esqueleto da E1, em agentes diferentes;
  - a sessão de Chrome com A1, A2 e A3 (as A* não dependem de código).
- **Depois:**
  - X1 e R1 correm em paralelo: uma mexe em `santuario_pecas_check.py`, a outra em
    `santuario_pecas_preparar.py` e `hud/images/santuario/`;
  - R2, R3 e T1 também, depois da R1.
- **Quem toca o quê:**
  - o `santuario.py` só pela R3;
  - o `santuario_pontos.py` só pela E0;
  - nenhuma tarefa daqui toca o `tela_santuario.py`, a não ser a R3, se o recorte da frente precisar de um
    gancho;
  - nenhuma toca o `santuario_ceu.py`.
- **O santuário-vivo:** V0/V1, as tarefas do céu (A1–A3, C2–C5), P1, P2 e L3 podem correr em paralelo com
  este SDD se o Pedro liberar (D6).

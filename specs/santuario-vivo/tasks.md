# Tarefas — Santuário vivo

> **Status (2026-11-29): aprovado (D1, D2, D8 pelo Pedro; o resto pela recomendação). Ver [APROVACAO-2026-11-29.md](APROVACAO-2026-11-29.md).** ([requirements.md](requirements.md),
> [design.md](design.md)). As tarefas abaixo assumem as recomendações das D*; uma D trocada muda as tarefas
> marcadas com ela.

Cada tarefa:

- grava as prévias dela em `scratch/santuario-vivo/<tarefa>/` (pelo `hud/tools/santuario_vivo_check.py`,
  com hora e relógio injetados);
- tem testes em `tests/hud/test_santuario_vivo_*.py`;
- deixa a tela `"pixel"` com os testes de hoje verdes;
- termina num commit `git commit -m … -- <caminhos>`, sem `uv sync` e sem reiniciar o `magi-core`;
- reinicia só o HUD.

As tarefas **A*** são artes do AI Studio (R-ARTE, D4): eu rodo no Chrome do Pedro, com ele ligado,
mandando o recorte do quarto e guardando recorte, prompt e saída em
`~/Documentos/condessa-pet/pixel-art/fonte/santuario/` (prompts a partir do 58).

## Fase 0 — medidas e contrato

- [x] **M0 — Medir o que se mexe.** Usar o `hud/tools/santuario_medir.py`, ampliado:
  - medir em px QHD as caixas das 6 lanternas (vidro, chama, halo), da tela do quiosque, do estandarte,
    dos 5 vasos, da copa da sakura, das flores e do musgo das molduras e da lua (centro, raio);
  - medir a folga do parallax: até quantos px o ambiente anda sem mostrar a borda sob as molduras;
  - medir o custo de uma repintura da tela inteira em QHD;
  - gravar em `santuario_pontos.py` (seção "vivo"), sem Qt.
  - **Prévia:** `m0/caixas.png`, com todas as caixas desenhadas sobre o quarto.
  - Feito (2026-11-29): `hud/tools/santuario_vivo_medir.py` → seção "vivo" do `santuario_pontos.py`. O
    ambiente só anda ±1 px em x (duas janelas das molduras tocam a beira da tela; em y, +80/−49): para ±3
    ele precisa de 2 px de borda estendida nas laterais (`FOLGA_AMBIENTE_BORDA`). O céu não precisa de
    folga (aparece só em x 823–1910 × y 169–867). Tela inteira em QHD: ≈ 4,0 ms parada, ≈ 4,8 ms deslocada.
    As flores do canto são do ambiente, não das molduras.
- [x] **V0 — Planos e translação (sobra T3).** Fazer o contrato do §4 do design, sem câmera:
  - os elementos declaram o plano;
  - a `TelaSantuario` translada o painter da cena e os retângulos sujos;
  - o hit-test e o balão somam o deslocamento;
  - `FRACAO_CEU = 3.6` (D1), com a folga do céu feita pelo `santuario_camadas.py`.
  - **Teste:** com `definir_deslocamento(3, 0)`, a cena com ela, os pets e o braseiro é pixel a pixel a
    de `(0, 0)` transladada; as molduras são iguais; o clique na silhueta acerta.
  - **Depende de:** M0.
  - Feito (2026-11-29): `FRACAO_CEU = 3.6`; o ambiente com 2 px de borda estendida (`ambiente_estendido`,
    `FOLGA_AMBIENTE_BORDA` na escala) cobre ±3. Elementos com `plano` (padrão "ambiente"); a cena, os
    `scene_rects`/sujos, o `MASCOT_RECT` e o balão (preso à `BALAO_AREA`) somam o deslocamento; deslocamento
    novo refaz o fundo e repinta a tela inteira. Passo ≈ 20 ms × 12 ms parado (tela inteira QHD, com textos).
    `tests/hud/test_santuario_vivo_parallax.py`; prévia `scratch/santuario-vivo/v0/`.
- [x] **V1 — Câmera (D2, D3).** O `santuario_camera`: o alvo pela Condessa, o mouse sobre o HUD tomando o
  lugar dela, a mola com passo inteiro e histerese, e o prazo do próximo passo.
  - **Teste:** parada, nenhum passo; numa travessia dela pelo andar, ≤ 7 passos de 1 px; com o mouse, a
    câmera segue e volta 2 s depois que ele sai.
  - **Prévia:** `v1/travessia.gif`.
  - **Depende de:** V0.
  - Feito (2026-11-29): `santuario_camera.py` (sem Qt): mola criticamente amortecida (ω 2,5) em forma
    fechada, inteiro com histerese 0,2, ≤ 10 passos/s, `prazo` = próximo passo previsto (`inf` parada).
    Amplitude ±3 x / ±2 y em QHD na escala, dentro da folga (borda + `FOLGA_PARALLAX`). A `TelaSantuario`
    chama no `scene_tick` (passo = tela inteira) e tem `ponteiro()`; o `gamerhud.face_move` repassa
    hover/saída. Travessia: 6 passos; lógica ≈ 0,1 ms/quadro andando, 0,01 parada.
    `tests/hud/test_santuario_vivo_camera.py`.

## Fase 1 — técnica comum

- [x] **K1 — `vivo_tecnica.py` (D5).** Tirar dos `cenario_*`, sem mudar o comportamento:
  - `pesos(sky)`;
  - `Vento`/`Rajada` e os níveis com histerese;
  - o passo fixo das partículas;
  - mais o que é novo: `fase_lua(data)` e `arco(t, ini, fim)`.
  - Os `cenario_*` passam a importar daqui.
  - **Teste:** os testes de hoje do palco antigo, verdes; a fase da lua contra 6 datas de referência
    (± 1 dia), com as luas cheias e novas de 2026 e 2027.
  - Pode correr junto com a M0.
  - Feito (2026-11-29): `pesos`, `Vento`/`Rajada`/`_niveis_brutos`/`_cadeia`, `faixa_passos`/`simular`;
    novos `fase_lua`, `degrau_fase`, `fracao_iluminada`, `arco`. Sem Qt ao importar; os `cenario_*`
    reexportam os nomes. `tests/hud/test_santuario_vivo_tecnica.py` (lua com erro ≤ 0,9 dia).

## Fase 2 — artes (R-ARTE, com o Pedro no Chrome)

- [ ] **A1 — Céu sem a lua.** O recorte da abertura de cima vai ao AI Studio, com o pedido de "o mesmo céu
  sem a lua". O céu volta, e a lua, pela máscara verde, vira `astros/lua.png`. O céu limpo é usado só num
  raio em volta do disco.
  - **Prévia:** `a1/ceu_limpo.png`, lado a lado com o original.
- [ ] **A2 — Sol.** O mesmo recorte, com o pedido de "um sol baixo no lugar da lua, no mesmo estilo".
  Depois, a máscara verde e `astros/sol.png`, 1:1 em QHD.
- [ ] **A3 — Nuvens.** O recorte da abertura de cima com "2–3 nuvens finas atravessando". A máscara verde
  separa as nuvens, que viram `nuvens/nuvem-1..3.png`.
- [ ] **A4 — Clean plates do vento.** Para o estandarte e cada vaso: o recorte com "o mesmo lugar sem o
  estandarte/planta". O realinhamento é por blocos (como o `santuario_camadas.py`), e as peças são
  rotuladas.
- [ ] **A5 (opcional, se o Pedro quiser) — Chama nova do braseiro.** O recorte do braseiro aceso, 1:1 em
  QHD, no lugar da chama da fogueira antiga (sobra C3).

As artes podem ser feitas todas numa sessão de Chrome; cada uma desbloqueia uma tarefa abaixo.

## Fase 3 — céu, sol e lua

- [ ] **C1 — Céu e ambiente por hora (I1, I12, D8).** O `santuario_ceu.graduar` do céu e do ambiente,
  com o véu da madrugada embutido no ambiente e o cache por `sky.key`; regraduado numa thread fora da
  interface. Os recortes (`frente-cima`, `braseiro`) passam pelo mesmo graduador. Ela e os pets ganham o
  véu (cache por quadro).
  - **Prévias:** `c1/horas.png`, com 0h, 5h30, 7h, 13h, 18h30, 19h30 e 23h lado a lado.
  - **Teste:** à noite (sem véu), o graduado é igual à camada; o véu não toca o céu nem as molduras.
  - **Depende de:** K1.
- [ ] **C2 — Janelas da cidade (I1).** A máscara medida no céu, as variantes acesa e apagada da própria
  arte e a troca de uma janela por vez em 2 degraus.
  - **Teste:** a fração acesa segue `sky.lights`; só repinta o bloco da janela.
  - **Depende de:** C1.
- [ ] **C3 — Sol e lua (I2, I3, D6, D7).** As peças `Astro` no arco da abertura de cima, a fase real com o
  terminador em 8 degraus e o halo da lua.
  - **Prévias:** `c3/arco_sol.png` e `c3/arco_lua.png` (de hora em hora); `c3/fases.png` com as 8 fases.
  - **Teste:** fora da abertura não pinta; ao meio-dia o sol está no alto; à meia-noite com lua cheia, a
    lua está inteira; com lua nova, só o contorno.
  - **Depende de:** A1, A2, K1.
- [ ] **C4 — Estrelas e cadente (I4).** A máscara das estrelas e o pisca em degraus; a cadente rara, com
  `rng` injetável.
  - **Teste:** de dia nada repinta.
  - **Depende de:** A1.
- [ ] **C5 — Nuvens (I5).** Atravessam devagar, entram e saem em degraus de opacidade e passam por cima
  dos astros.
  - **Depende de:** A3, C1.

## Fase 4 — luzes

- [ ] **L1 — Lanternas (I6).** Seis lanternas: chama em degraus, vidro aceso ou apagado, halo somado depois
  do véu, e o acender escalonado ao anoitecer.
  - **Prévias:** `l1/noite.png` e `l1/dia.png`; `l1/chama_quadros.png`.
  - **Teste:** de dia, sem repintura; à noite, cada lanterna repinta só a caixa dela; o halo cai depois do
    véu.
  - **Depende de:** M0, C1.
- [ ] **L2 — Tela do quiosque (I7).** Gato piscando, scanline, o "digitando" na rotina `pc`, brilho por
  hora.
  - **Depende de:** M0.
- [x] **L3 — Braseiro vivo (I11).** Fagulhas e fumaça no `Braseiro` da C3; a luz dele lida depois do véu.
  - **Prévia:** `l3/noite.png`, lado a lado com a de hoje (`scratch/santuario-c3/noite_1.png`).
  - **Depende de:** C1 (e A5, se houver).
  - *Feito (2026-12-10):* `santuario_brasas`, criado logo depois do `Braseiro` (`condessa_pontos`), na mesma
    camada: as **fagulhas** (até 5, a cada 0,7–2,6 s, às vezes duas; sobem freando, zigue-zague, esfriam em 3
    degraus; luz própria, na camada que brilha da GPU) e a **fumaça** (3 fiapos, um tufo a cada ~0,35 s que
    sobe, cresce e some em 4 degraus de opacidade; recebe a luz do quarto). Partículas em px QHD como as
    pétalas, sem arte nova; o vento da tela (V6) as deita. Só com o fogo aceso; apagado, nada repinta.
    Prévia em `condessa-pet/pixel-art/aprovacao/braseiro/01-fagulhas-e-fumaca-noite.mp4`.

## Fase 5 — vento e partículas

- [x] **W1 — Estandarte e vasos (I8).** `santuario_vento` com as peças da A4, no plano do ambiente.
  - **Prévia:** `w1/rajada.gif`.
  - **Teste:** parado entre níveis, não repinta; as peças nunca se separam mais de 1 nível.
  - **Depende de:** A4, K1.
  - *Feito (2026-12-10, pedido do Pedro: "ta ventando forte e não mexe"), sem a A4:* na GPU, o passe `vento`
    desloca só os px de cada peça (`hud/images/santuario/mapa-vento.png`, feito da arte por
    `hud/tools/santuario_vento_mascara.py`) e tapa o buraco com o fundo do lado de onde ela saiu (1 a 4 px).
    Entram também as **6 lanternas** (pêndulo: a haste entorta, o corpo anda inteiro). O vento é o da tela
    (V6), 12 degraus/s; a chuva forte sopra mais. Custo: +0,17 ms por quadro na GPU. `[hud] luz_vento =
    false` desliga. Na pintura de CPU (`luz = "cpu"`) nada balança. Prévias em
    `condessa-pet/pixel-art/aprovacao/vento-santuario/`.
- [x] **W2 — Flores e musgo (I13).** O mesmo vento, no plano das molduras (fora do parallax).
  - **Depende de:** W1.
  - *Feito (2026-12-10):* a sakura (GPU) e as flores do canto (CPU, `santuario_vento_canto`) vieram antes
    (be7dc2b). Agora: os **3 fios** que pendem da viga do piso de cima (trepadeira da esquerda, trepadeira
    fina, glicínia) entram como peças `pano` da GPU (16 de 16 vetores) e **9 tufos de musgo** das molduras
    balançam na CPU (`santuario_vento_musgo`, pintado logo depois das molduras, máscara
    `mapa-vento-musgo.png`). O musgo fica parado em calma e anda 1–2 px nas rajadas (custo ~5 ms por degrau
    durante a rajada, nada em calma). Corrigido: com a GPU cobrindo o quarto, os sujos de fora dela (o canto,
    o musgo) eram descartados e as flores do canto só andavam quando a câmera repintava a tela; agora
    repintam, com um cache de blocos por peça (~1,2% de um núcleo em calma). Prévia em
    `condessa-pet/pixel-art/aprovacao/vento-santuario/05-fios-da-viga-e-musgo-das-molduras.mp4`.
- [x] **P1 — Pétalas (I9).** Nascem na copa da sakura, pousam fora das vagas ocupadas (VAGAS.md) e somem
  atrás dos painéis e do balão.
  - **Teste:** nenhuma célula sobre as molduras.
  - **Depende de:** M0, K1.
  - *Feito (2026-11-29):* `santuario_particulas` (até 6 vivas, 9 na rajada; "pixel" de 3/2 px QHD; cores da
    copa; pousam no corrimão de cima e no chão fora dos itens, dela e dos pets; somem nas molduras, α ≥ 230,
    e sob o balão), ligado na `TelaSantuario` com o vento da tela (`self.vento`). Custo: 10 repinturas/s
    com pétala viva (~400 px², ~0,8 ms cada); sem pétala, nada. Prévia `scratch/santuario-vivo/p1/`.
- [x] **P2 — Vagalumes (I10).** As 4 zonas e o limiar por `sky.lights`.
  - **Depende de:** P1.
  - *Feito (2026-11-29):* `santuario_particulas` (`Vagalumes`, `VagaVagalume`; o `criar` já os devolve depois
    das pétalas, sem mexer na `TelaSantuario`): zonas vaso baixo-esq, guarda-corpo de baixo, vaso baixo-dir e
    varanda de cima (sakura/vaso), "pixel" de 3 px QHD, limiares e degraus do palco antigo, ≤ 3 à vista,
    escondidos nas molduras e sob o balão. Custo: à noite ~5 repinturas/s (~140 px² base 1920 cada); de dia
    nada (prazo de 2 s). Prévia `scratch/santuario-vivo/p2/noite.png`.

## Fechamento

- [ ] **F0 — Custo.** Usar o `santuario_tela_check.py` com tudo ligado:
  - medir repinturas por segundo e ms por pintura à noite, de dia e com a câmera andando;
  - medir a CPU do HUD parado por 5 min;
  - meta: ≤ 2% parado (design §9). Se passar, cortar conforme o §9.
  - **Depende de:** tudo acima.
  - **Medida de 2026-12-10, antes de qualquer corte** (o F0 só fecha depois de cortar):
    - **Fora da tela** (`santuario_tela_check.py`, pintura na CPU, quarto parado):
      - QHD: 102,7 repinturas/s, 0,55 ms cada (≈ 5,6% de um núcleo).
      - 1080: 86,2 repinturas/s, 0,48 ms cada.
    - **Repinturas por segundo, por elemento:**

      | Elemento | Repinturas/s |
      |---|---|
      | pétalas (Vaga) | 70 |
      | Canto | 7,6 |
      | gata | 7,2 |
      | Condessa | 6,2 |
      | musgo | 2,4 (0 na calma) |
      | telas | 2,2 |

      As pétalas, sozinhas, passam do teto de 15/s de dia e de 40/s à noite.
    - **Canto:** depois do cache de 64 estados por peça (W2), as flores custam ≈ 1,2% de um núcleo.
    - **HUD de verdade, sem chuva forçada:** 23,5% de um núcleo em 5 min. Com `MAGI_CHUVA=0.7` foram 27% em 30 s.
      - Quase tudo roda na thread principal, a do Qt. Essa conta inclui o resto do HUD (painéis, gráficos,
        envio da GPU), então não é só o santuário.
      - Ainda assim passa muito da meta de 2%.
    - **Ordem de corte proposta no §9:** primeiro as chamas independentes das lanternas, depois a taxa das
      pétalas.
    - **Perfil (o Pedro pediu "medir antes", 2026-12-10).** Amostrador só de stdlib na thread principal, a
      cada 5 ms por 180 s, com `MAGI_CHUVA=0.7`. O processo gastou 22,6% de um núcleo.
      - **≈ 82% das amostras** estão no laço do Qt (`app.exec`). Esse tempo é a espera mais a parte C++ fora
        do Python, umas 4 a 5 pontos de CPU.
      - **≈ 18% estão em código Python**, e o santuário é ≈ 17 deles:

        | Onde | % |
        |---|---|
        | `scene_tick` | 8,8 |
        | ↳ luz da GPU: `santuario_gpu_luz.tick` (`_quadro`, `_pintar_camadas`) | 5,2 |
        | ↳ `palco.tick` | 2,9 |
        | `paint` | 7,8 |
        | ↳ textos e gráficos do HUD (`santuario_textos.desenhar`) | 2,6 |
        | ↳ geradores de rects (`no_plano`, `groups`) | ≈ 2 |
        | ↳ `santuario_gpu.receber` | 1,4 |
        | ↳ `stat` do papel | 1,1 |
    - **Corte sem mudar a tela (411be92):**
      - o `vivo_tecnica.pesos` guarda o último `Sky` congelado; o lobo perguntava por tick, 2,2%;
      - o `stat` do papel vale 1 s.

      Os dois somem do perfil e o `palco.tick` cai de 2,9 para 1,5. O total, porém, ficou em 22,7%: a variação
      de uma rodada para outra (a Condessa, a chuva) engole o ganho.
    - **O que falta pesa de verdade e muda a tela:**
      - o quadro da luz da GPU (≈ 5%, depende do fps do degrau);
      - as pétalas;
      - os textos repintados a cada quadro.

      Tudo isso fica com o Pedro.
    - **Cortes que o Pedro escolheu** (prévias em `condessa-pet/pixel-art/aprovacao/custo/`):

      | Commit | Corte | Efeito |
      |---|---|---|
      | 0d83af5 | textos em camada por caixa | igual pixel a pixel; pintura inteira de 12,2 para 6,1 ms |
      | 70719c1 | luz da GPU a 10 quadros/s | a Condessa e os pets no quarto também vão a 10 |
      | 70719c1 | pétalas na metade (até 3, 5 na rajada) | 55 → 37 repinturas parciais/s |

      O clarão da trovoada passou a subir em 1,0 s, para o degrau entre quadros seguir abaixo de 0,15.
    - **CPU do HUD com chuva, 180 s cada:**

      | Momento | CPU (% de um núcleo) |
      |---|---|
      | antes | 22,6 |
      | depois dos textos | 21,6 |
      | depois de tudo | 19,7 |

      Continua longe dos 2%. A meta de repinturas (≤ 40/s à noite) não fecha só com as pétalas: os outros
      elementos já somam uns 29/s.
- [ ] **F1 (Pedro) — Monitor.** Olhar o HUD numa noite e num dia: o véu (D8), a câmera (D2), a amplitude
  do parallax e as lanternas.
- [x] **D1 — Docs.** Uma seção "vivo" no `docs/design/santuario/README.md` (feito pela D1 do SDD
  santuário), mais o README das imagens novas, com a origem R-ARTE de cada uma.
  - *Feito (2026-12-10):* `docs/design/santuario/README.md` (camadas e planos, GPU e CPU, a tabela do que é
    vivo, as ferramentas por arte que muda, o custo) e `hud/images/santuario/README.md` (origem de cada
    imagem e mapa). Cobre também a D1 do SDD `santuario`.

## Ordem sugerida e paralelismo

```
M0 ─┬─ V0 ── V1
    ├─ L1, L2, P1 ── P2
K1 ─┼─ C1 ─┬─ C2
    │      ├─ L3
    │      └─ C5 (A3)
    ├─ C3 (A1, A2), C4 (A1)
    └─ W1 (A4) ── W2
A1–A5: uma sessão de Chrome com o Pedro, assim que as D* forem aprovadas
F0 → F1 → D1
```

M0 e K1 correm em paralelo. Depois delas, V*, L*, P* e C1 podem ir para agentes diferentes, porque mexem
em módulos diferentes. A `tela_santuario.py` é tocada só pela V0 e pela C1, em sequência.

# Tarefas — Santuário

Implementa [requirements.md](requirements.md), [design.md](design.md) e a
[aprovação de 2026-11-27](APROVACAO-2026-11-27.md). Cada tarefa é feita por **um agente** (≤ 60k
planejado, teto 128k), salvo:
- as **F**, que são do Pedro;
- as **A** e a **M1** (arte no AI Studio, sempre com recorte do quarto, R-ARTE, e medidas na arte), que eu faço.

Regras de rodada: `.git/regras-rodada.txt`:
- commit com `-- <caminhos>`;
- nada de `uv sync`;
- não reiniciar o HUD nem o núcleo;
- arte de terceiros fora do repo.

A animação do cenário (parallax, céu dia/noite, sol/lua, nuvens, lampiões, vagalumes, sakura, plantas)
**não entra aqui**: vai para o SDD `specs/santuario-vivo/`, escrito depois deste.

Formato: **Lê** · **Escreve** · **Depende de** · **Pronto**.

## Ondas

**0** F0, T1, C1 (agentes) · M1, A3 (eu) · **1** T2, C2 · **2** T3, C4, C5 · **3** C3 · **4** I1 ·
**5** F1 *Pedro* → D1 docs

```
F0 MAGI Pixel + japonês ── T2 textos ──┐
T1 camadas no repo ────────────────────┼── T3 tela ─────────────────────────┐
M1 medidas ──┬─────────────────────────┘                                    │
C1 geometria ┴── C2 pontos ──┬── C4 escada ── C3 braseiro + noite ──────────┼── I1 ligar (padrão) ── F1 ── D1
A3 braseiro ─────────────────┼───────────────────┘                          │
                             └── C5 pets nas bordas, balão, placa ──────────┘
```

## Fonte e camadas

- [x] **F0 — MAGI Pixel no repo (D7).** *(feito em 2026-11-27)*
  - **Lê:** `~/Documentos/condessa-pet/pixel-art/fonte_magi_pixel.py`, `hud/wired/fonts.py`.
  - **Escreve:** `hud/tools/fonte_magi_pixel.py`, `hud/fonts/MAGIPixel.ttf`, `hud/tools/glifos_hud.py`, teste de cobertura.
  - **O que faz:** traz o gerador para o repo. `glifos_hud.py` lista todo caractere que a tela principal pode mostrar (código + dados: dias da semana, estados, rótulos). A fonte ganha os ~100 glifos japoneses dessa lista, numa grade maior desenhada para casar com a altura das maiúsculas. A base pode ser o bitmap da DotGothic16 (OFL), redesenhado na nossa grade. Os dígitos do relógio usam a própria fonte.
  - **Pronto:** o teste de cobertura passa (nenhum caractere da lista sem glifo) e há uma prévia dos glifos em 13/26/39 px.
- [x] **T1 — Camadas no repo (D6, S2).** *(feito em 2026-11-27)*
  - **Lê:** `~/Documentos/condessa-pet/pixel-art/santuario_camadas.py`, `hud/wired/palco.py` (como cacheia).
  - **Escreve:** `hud/tools/santuario_camadas.py`, `hud/images/santuario/{ceu,ambiente,molduras}.webp`, `hud/wired/santuario.py`.
  - **O que faz:** as molduras vão com o papel da rádio **em branco**. O papel com a personagem é exportado para `~/.local/share/magi/santuario/papel.png` (`MAGI_SANTUARIO_DIR`) e colado por cima se existir. `santuario.py` carrega e cacheia as camadas por tamanho e tem o deslocamento do plano do ambiente `(dx, dy)` (0 por enquanto).
  - **Pronto:** a composição bate com `previa.png`, e o papel aparece só com o arquivo de fora.
- [x] **T2 — Textos (D7, D8).** *(feito em 2026-11-27)*
  - **Lê:** `layout.js` do artefato (copiado para `specs/santuario/layout.js` por mim), `main_screen.py` (de onde vêm os dados).
  - **Escreve:** `hud/wired/santuario_layout.py`, `hud/tools/santuario_check.py`.
  - **O que faz:** monta a tabela de textos, barras e gráficos com as caixas internas medidas. As cores vêm da paleta da arte (amostradas nas molduras) e as posições ficam na grade da arte.
  - **Pronto:** `santuario_check.py` não acha texto fora da caixa em 1920×1080, 2560×1440 e 3840×2160, com os valores mais longos possíveis.
  - **Feito:** `santuario_layout.py` (sem Qt: `CAIXAS`, `TEXTOS`, `BARRAS`, `GRAFICOS`, `RADIO_*`, `PALETA` amostrada nas molduras com a origem de cada cor; tamanhos em pontos: 1 = rótulos e valores, 2 = títulos/nomes, 3 = 汎用監視システム, FPS e segundos, 6 = hora), `santuario_textos.py` (`desenhar(p, s, dados, caixas=None)` em px de tela, corte "…", troca de caractere sem glifo, `dados_exemplo()`/`dados_extremos()`), `hud/tools/santuario_check.py` (→ `scratch/santuario-t2/`; mede a tinta pintada) e `tests/hud/test_santuario_textos.py`. Fora do layout.js: o "● システム監視中" saiu (caía na pedra, fora da placa) e a segunda manchete da rádio desceu para baixo da ponta do papel.
- [x] **T3 — Tela.** *(feito em 2026-11-27)*
  - **Escreve:** `hud/wired/tela_santuario.py` e o gancho no `gamerhud`/`WiredUI` pela chave `[hud] tela` (padrão `"santuario"`, D1).
  - **O que faz:** desenha as camadas, os textos, os gráficos e os botões (LED, LEARNING, player) e faz o hit_test. O palco recebe o ator e os elementos, como o `MainScreen`.
  - **Depende de:** T1, T2.
  - **Feito:** `hud/wired/tela_santuario.py`: `TelaSantuario(MainScreen)` (dados, typewriter, rolagem da fala, cartões LAST SESSION/pareamento herdados). Pinta, na região: fundo em cache por tamanho → elementos do ator (gata, Pikachu; nenhum do cenário antigo) e ela, recortados a `QUARTO` → molduras → `santuario_textos.desenhar` das caixas que tocam a região → balão → cartões. Grupos: `scene`, um por caixa (`cx:<nome>`, chave = os valores pintados), `talk` (balão no lugar atual e no anterior). Balão (só com fala ou ouvindo/pensando: a placa já mostra o estado) em `ator.balao_rect` com `balao_tam` da tela (480 px de largura em QHD, altura das fontes), MAGI Pixel em px de tela (26 px de fala em QHD), pontinha para a cabeça, histerese de 12 px. Placa com `placa_momento.dados_placa` (`santuario_textos` aceita `dados["placa"]`). Hit-test: `MASCOT_RECT` = a silhueta do quadro atual dela ("face"), player/LED/LEARNING nos botões pintados das molduras, `card:cpu|gpu|ram` nas unidades. Chave `[hud] tela` (`MAGI_HUD_TELA` sobrepõe; sem camadas cai na `"pixel"` com aviso), `WiredUI(tela=…)` com o ator em `geometria.SANTUARIO`; `config.example.toml`. Os testes antigos fixam `MAGI_HUD_TELA=pixel` (conftest). Prévia e custo: `hud/tools/santuario_tela_check.py` → `scratch/santuario-t3/`; parada, ~11 repinturas/s (o idle dela + o relógio), ~0,3 ms por paint. Testes: `tests/hud/test_tela_santuario.py`.

## Medidas e arte (eu)

- **M1 — Medidas.** ✔ feito em 2026-11-27. Achado: no andar de cima o chão não aparece; ela fica **atrás** do guarda-corpo, e `frente-cima.png` vai por cima dela. Medir por script na arte:
  - pisos e limites de cada piso;
  - escada (degraus, trilhos, pé, topo);
  - quiosque, guarda-corpos e corrimão de baixo (altura do braço);
  - placa de madeira;
  - bordas por onde os pets saem e entram (esquerda nos dois andares, chegada pelo andar de cima).

  Também confiro onde o "chão" do andar de cima fica visível.
  - **Escreve:** `hud/wired/santuario_pontos.py` (só números + docstring), `hud/tools/santuario_medir.py`.
  - **Pronto:** prévia com tudo marcado e a Condessa colada em cada ponto.
- [x] **A3 — Braseiro (D4, R-ARTE).** Recorte do andar de cima com o lugar do braseiro → AI Studio → redução à grade e à paleta. A chama usa os 8 quadros e a luz da fogueira atual.
  - **Escreve:** `hud/images/santuario/itens.{png,json}`.
  - **Feito (2026-11-29), com mudança:**
    - O braseiro foi para o andar de baixo (aprovação, "Depois").
    - O recorte `ref-braseiro.png` foi ao AI Studio com o prompt 56, que gerou `09-braseiro.jpg`. Numa conversa nova, o prompt 57 gerou a máscara verde, `10-braseiro-verde.jpg`.
    - `hud/tools/santuario_braseiro.py` grava `hud/images/santuario/braseiro.png`: 126×96 px QHD, com a sombra (alfa 0,60). O canto fica em `santuario_pontos.BRASEIRO_XY`.
    - **Sem redução à grade.** O `ambiente.webp` não tem célula: as bordas só são coerentes em 1 px QHD e os traços têm 2–3 px. Na célula de 5,33 px o braseiro virava um borrão, então ele fica 1:1 com as camadas, como o `frente-cima.png`.
    - Prévia em `scratch/santuario-a3/previa.png`. Com ela em x 1240 a capa cobre a borda direita da bacia: a C3 leva o ponto `braseiro` para uns 1270.
    - A chama e a luz ficam para a C3.

## A Condessa e os pets

- [x] **C1 — Geometria injetável.** O ator, os pontos, a gata e o Pikachu passam a ler pisos, pontos, limites e bordas de um módulo passado na criação (hoje `condessa_pontos`). O palco antigo não muda.
  - **Pronto:** os testes `tests/hud/test_condessa_*`, os do Pikachu e os da gata estão verdes, sem diferença de pixel no palco antigo.
  - **Feito (2026-11-27):** `hud/wired/geometria.py` (`Geometria` congelada, sem Qt: `pisos`, `limites`, `pontos`, `casa`, `rotinas`, `gata_pontos`, `pikachu_pontos`, `troca` = `TrocaBastidor` | `TrocaEscada` (só a declaração: C4), `bordas`, `itens`, `arte`, `grade`; `rota()`, `celula_do_ponto()`, `validar()`) e `PALCO_PIXEL`. Ator, `Itens`/`Fogueira`/`Peca`/`Gata`, `Diretor` e `Pikachu` recebem `geo=`; `PONTOS`, `PISOS`, `BASTIDOR`… ficam como apelidos. Render determinístico antes/depois (13 quadros + 6465 repinturas das rotinas, com a troca pelo bastidor) idêntico no numpy; `tests/hud/test_geometria.py`.
- [x] **C2 — Pontos do santuário.**
  - **Pisos:** `baixo` e `cima`.
  - **Pontos:** `casa`, `terminal` (de costas, `costas2`), `parapeito` (guarda-corpo de madeira, sem o pilar, D5), `varanda`, `escada-pe` e `escada-topo`.
  - Também a tabela de rotinas → pontos e as prévias de cada rotina.
  - **Depende de:** C1, M1.
  - **Feito (2026-11-27):** `geometria.SANTUARIO` (números da M1 na base 1920; `TrocaEscada("escada-pe", "escada-topo")`, só os dados; bordas `"esquerda"` dos pets nos dois pisos, `Borda.pisos` novo; grade de 4 px na base = 5,33 QHD; `itens={}`). Ajustes vistos nas prévias, em `AJUSTES_SANTUARIO`: parapeito de x 930 → 1010 QHD (em 930 os braços caíam no vaso do poste), gata 1150; o limite x de cada piso vai até a escada. Rotinas: `pc`→terminal, `parapeito`, `petala`→varanda, `onigiri`→casa, `cha`/`noite`→braseiro (o diretor agora leva pétala e onigiri ao ponto, se a geometria tiver um; o palco antigo não muda). **Pendente com o Pedro:** braseiro em baixo ou em cima: só `geometria.BRASEIRO_SANTUARIO`. `Geometria.frentes` (piso → `Frente`): o ator e a gata pintam, depois de si, só o pedaço de `frente-cima.png` sobre o retângulo deles (reamostrado como as camadas; atrás dela no mesmo piso, a gata deixa o pedaço sob ela para ela, sem pintar a borda semitransparente duas vezes). Prévias e conferência: `hud/tools/santuario_condessa_check.py` → `scratch/santuario-c2/`.
- [x] **C4 — Escada (D9).** Importar a folha `escada` (`hud/tools/condessa_temas.py`) e calibrar `ref`/`apoio` contra o idle 7. No diretor, o passo "trocar de andar": ir ao pé → `subir-escada` → ciclo → `chegar-topo`, e o inverso. Uma interrupção espera o lance terminar.
  - **Depende de:** C2.
  - **Pronto:** prévia subindo e descendo sem o pé escorregar e teste do diretor.
  - **Feito (2026-11-27):** `hud/images/condessa/escada/` (README: `dc` = +30 pelo loop `costas` do costas2, `dt` = −22 pela cabeça do idle-virada 7; nos ciclos o ref fica na linha do apoio). Ator: `escada:subir<n>`/`escada:descer<n>` (n voltas; regras `manual`, fora do `caminho`), o lance = virar-costas → subir → chegar-topo → dissolve → desvirar (e o inverso); o apoio cai no degrau j, passo acertado para o escalar ficar 203 px abaixo do piso de cima (QHD: 2 voltas, 51,75 px; 1920×1080 e 4K: 1 volta, ~70 px QHD). Na escada a frente de cima vai por cima dela (`TrocaEscada.frente`). `escada-pe` 1942 e `escada-topo` 1890 QHD (centro da escada da folha em `ESCADA_X`). `Geometria.rota` devolve pé → topo → alvo. Diretor: interrupção no meio de uma ida → `("interromper",)`: o ator termina o lance (subindo, até `saida_x` 1720, fora de trás do vaso) e para; a fala espera o `ocupado`. Prévias: `santuario_condessa_check.py --escada` → `scratch/santuario-c4/`; testes em `tests/hud/test_santuario_escada.py`.
- [x] **C5 — Pets, balão e placa.**
  - Gata e Pikachu nos dois andares. Eles saem pela esquerda e entram pela esquerda ou pelo andar de cima (D9, S3). Substitui o dissolve da gata e a entrada do Pikachu pelo rádio.
  - O balão acompanha a cabeça dela, preso à área livre (I5).
  - A placa de madeira mostra o momento (I6, em MAGI Pixel).
  - **Depende de:** C2.
  - **Feito (2026-11-27):** `Geometria.rota_pet` (borda `"esquerda"`: sai até a borda, troca de piso escondido lá, entra; nunca a escada) e `geometria.BORDA_PETS_X` = `BORDA_ESQ` − 70 QHD (na `BORDA_ESQ` o sprite ainda aparecia). Gata: no mesmo andar segue o dissolve; quando ela troca de andar (parada lá `GATA_TROCA_S`), levanta, anda (`gato-andar`, que serviu) até a borda, some e entra andando (o espelho) pela borda do outro andar até o lugar dela. Pikachu: aceita `"esquerda"`; entra no andar dela (70%) ou aparece em cima/embaixo no outro, espia (`ESPIA`), pula e vai até ela pela borda (o "chegou"/a gata desconfiar só no andar dela); segue e sai pela esquerda; recebe a frente de cima; `pikachu_pontos` da escada à esquerda da gata. Balão (I5): `geometria.balao_rect` (sem Qt) e `Geometria.balao`/`balao_folga`; o ator expõe `cabeca_rect()` (faixa de cima da silhueta, `CABECA_FRACAO`) e `balao_rect` (`palco.BALAO` no palco antigo; na escada, o último fixo; `balao_tam` a tela pode trocar). Placa (I6): `hud/wired/placa_momento.py` (`momento_placa(estado, momento)`, `dados_placa(snap, condessa=)` → `{"momento": …}`). Prévias: `santuario_condessa_check.py --pets` → `scratch/santuario-c5/`; testes em `tests/hud/test_santuario_pets.py` (Pikachu com folha sintética).
- [x] **C3 — Braseiro e a noite.** À noite a rotina vai ao `braseiro` no andar de cima (D4), passando pela escada, com o elemento do braseiro e a luz nela. De manhã ela desce.
  - **Depende de:** A3, C4.
  - **Feito (2026-11-29), com mudança:**
    - O braseiro fica embaixo, então a noite não passa pela escada.
    - O ponto `braseiro` foi para x 1308 QHD. Ela senta à direita do fogo, a ~147 px dele, onde a folha `fogueira` põe o fogo. A gata fica em 1440 e o Pikachu em 1000, do outro lado do fogo.
    - O elemento `condessa_pontos.Braseiro` (camada "cima") é pintado **depois dela**. Os pés dele (y ≈ 986) ficam mais perto de nós que os dela (975): passando, ela vai por trás da bacia. Antes, com a bacia colada no ambiente, ela parecia estar de pé dentro do braseiro.
    - Ordem do desenho:
      - a luz da fogueira (*screen*), que cai nela e nos pets e por isso dispensa a `LuzNela`;
      - a bacia (`braseiro.png`, sempre);
      - a chama (os 8 quadros da fogueira na grade, centrada no carvão, `BRASEIRO_CHAMA`);
      - a faixa da frente da bacia (`braseiro-frente.png`, de `BRASEIRO_BORDA_Y`), por cima da base da chama.
    - O `Itens` ganhou `cantos` (a chama e a luz em outro lugar; `braseiro_cantos`).
    - Prévias: `santuario_condessa_check.py --braseiro` → `scratch/santuario-c3/`. Testes: `tests/hud/test_santuario_braseiro.py`. O custo parado não mudou (11,2 repinturas/s).

## Fechamento

- **I1 — Ligar como padrão (D1).** O HUD sobe no santuário com a Condessa, os pets e o braseiro. Medir o custo com o `condessa_check.py` adaptado.
  - **Depende de:** T3, C3, C4, C5.
- **F1 (Pedro):** ver no monitor e apontar o que ajustar nos pontos.
- **D1 — Docs:** `docs/design/santuario/README.md` (como o `PIXEL.md`), mais o README das imagens e da fonte.
  - *Feito (2026-12-10)* junto com a D1 do `santuario-vivo`; a fonte MAGI Pixel continua documentada no
    `condessa-pet/pixel-art/fonte_magi_pixel.py`.

## Sobras

- **T2 → T3:** em 1080p o ponto vira `floor(pontos × 0,75)`: títulos de 2 pontos saem em 13 px, iguais aos rótulos (some a hierarquia; o japonês ao lado do SYSTEM ACTIVITY corta). Saída possível: itens que "seguem" o anterior (x depois do fim do título) e 26 px nos títulos. Em 4K, 1 ponto vira 26 px e 3 viram 65.
- **T2 → data.py:** MAC e PING da caixa NETWORK (`net_mac`, `net_ping`) e a série de upload da sparkline (`net_series_up`) não vêm do `data.py`: saem "– –" / só a linha do download. O UNIT SPEC mostra 5 linhas (o `main_screen` mostra até 6). O chip (ACTIVE/SPEAKING…) é só texto, sem o selo do mockup.

- **C2 → C5:** `pikachu.Pikachu` só aceita borda `"bastidor"`: no santuário (`"esquerda"`) ele fica desligado até a C5; os `pikachu_pontos` do santuário são provisórios. A gata ainda some e volta pelo dissolve.
- **C2 → T3/santuário-vivo:** o ator, a gata e a frente de cima ainda não somam `santuario.deslocamento()` (é 0 por enquanto).
- **C4 → Pedro:** em 1920×1080 (e 4K) ela é 4/3 maior em relação ao quarto: 1 volta só, passo de ~70 px QHD (não casa com os degraus do quarto) e o centro da escada dela fica ~6 px à esquerda do do quarto. O `chegar-topo` (ajoelhada na beirada) fica quase todo atrás do guarda-corpo/viga; a passagem pela viga parece o alçapão. Os degraus do quarto não são regulares no alto (755, 695, 663…): o pé segue um passo uniforme, ~20 px abaixo dos degraus pintados no meio do lance.
- **C4 → C3/C5:** a gata não acompanha a troca de andar (continua no dissolve, C5); `pikachu_pontos` de `escada-pe`/`escada-topo` ficaram nos x antigos.
- **C5 → T3:** a tela desenha o balão em `ator.balao_rect` (e repinta quando ele muda: ele segue a cabeça andando) e a placa com `placa_momento.dados_placa(snap, condessa=<estado comum>)["momento"]`; o tamanho do balão no santuário é o do palco antigo até a T3 trocar `ator.balao_tam`. Na varanda o balão vai para o lado e cobre o estandarte.
- **C5 → Pedro:** no andar de cima a gata (e o Pikachu) ficam quase todos atrás do guarda-corpo (só a cabeça entre as grades), como ela sentada lá em cima. O andar da gata (`gato-andar`) foi usado como está; o espelho para entrar pela esquerda vira o rosto dela. Quando o Pikachu aparece no outro andar, ele espia e desce pela borda (sorteio 30%).
- **C2 → Pedro:** em 1920×1080 ela fica com k = 1 (4/3 maior em relação ao quarto que no QHD) e, na varanda, a cabeça passa por trás da placa de madeira; no braseiro de cima, sentada/deitada, ela quase some atrás do guarda-corpo (pesa para o braseiro em baixo).
- **T3 → santuário-vivo:** a cena ainda não soma `santuario.deslocamento()` (ela, os pets e os retângulos sujos); com deslocamento ≠ 0 é preciso transladar a cena e os retângulos juntos.
- **T3 → Pedro/I1:** sem o medidor de humor (régua e hover das causas) no santuário: não há lugar nas molduras; o botão play/pause é o pintado (não troca para pausa tocando) e a capa entra por cima do disco pintado. Em 1080p a fala sai em 13 px (os 2 pontos viram 1); na varanda (e em 1080p) o balão vai para o lado e cobre a ponta da placa. O papel da rádio aparece nas prévias porque o tool lê o `MAGI_SANTUARIO_DIR` real (só em `scratch/`).
- **C3 → santuário-vivo / Pedro:**
  - A luz do braseiro quase não aparece: o céu do santuário ainda não escurece à noite, e a luz da fogueira foi feita para o palco antigo, mais escuro.
  - A chama usa a célula de 5,33 px da fogueira e fica mais grossa que o quarto, como os sprites dela. Se o Pedro quiser, uma chama nova sai do AI Studio (R-ARTE).
- **T3 → testes:** `test_state_chip::test_gamerhud_chip_segue_a_fase` falha com um jogo aberto no PC (o chip fica "Active": o `gamerhud` lê o Steam real), fora da T3.

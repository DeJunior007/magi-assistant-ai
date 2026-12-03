# Tarefas: gráficos, letras e cores da tela principal

> Feitas em 2026-12-03 com a D1 = A, a D3 = 26 px e a D7 = alternar por música; o resto é
> **PROPOSTA** e nenhuma começa antes de a pergunta dela ser respondida em [DECISOES.md](DECISOES.md).

Cada tarefa é pequena e independente, e deixa a tela funcionando sozinha. Valem as regras da rodada: prévia em
`ARTE/aprovacao/graficos/`, testes em `tests/hud/`, `ruff`, o import com o Python do sistema (sem scipy), commit com
`-- <caminhos>`, nenhum reinício sem o Pedro de acordo.

Formato: **Depende** · **Escreve** · **Pronto**.

```
T0 ── T1 ─┬─ T2 paleta ─┬─ A1 molduras das unidades
          │             └─ T5 estado ── V2 aviso na pedra
          ├─ T3 letras e caixas ─┬─ T4 dados que faltam
          │                      └─ A2 placa e chapas · A3 relógio
          └─ V0 base das animações ─┬─ V1 gráfico vivo
                                    ├─ P1 capa ── P2 troca e pausa ── P3 botões e ícone
                                    └─ C1 cartaz fixo ── C2 por jogo ── C3 troca animada
```

## Base

- [x] **T0 — Levantamento, prévias e PRD.** `hud/tools/graficos_proto.py`, este SDD e as imagens 01 a 21 (2026-12-02).
- [x] **T1 — A medida vira teste.** · Depende: nada · Escreve: `tests/hud/test_graficos_medidas.py`
  - Leva `contraste`, `dist` e `ocupacao` do protótipo para um módulo que o teste importa. Cada R que a tela de hoje não cumpre
    entra como `xfail` com o número do item (G1, G3…).
  - **Pronto:** passa hoje; tirar um `xfail` é o critério das tarefas seguintes. Sem arte de terceiros (`MAGI_SANTUARIO_DIR` vazia).

## Cor e letra

- [x] **T2 — Paleta.** · Depende: D1, T1 · Escreve: `santuario_layout.PALETA`, `santuario_textos`
  - **Pronto:** R12 e R13 passam nos textos e nas barras; `vi`, `gr` e `bl` só aparecem nas unidades e nas séries delas.
- [x] **T3 — Letras e caixas.** (2026-12-03; o relógio espera a D2) · Depende: D2, D3, T1 · Escreve: `santuario_layout` (`CAIXAS`, `TEXTOS`, `BARRAS`, `GRAFICOS`,
  `desce`), `santuario_textos` (`bloco`, `radio`, `grafico`)
  - Uma subtarefa e um commit por caixa: a) unidades; b) SYSTEM ACTIVITY; c) NETWORK; d) LOAD HISTORY; e) UNIT SPEC e PILOTS;
    f) NOW PLAYING; g) RÁDIO; h) cabeçalho, centro, LEARNING, LED e placa; i) rodapé.
  - **Pronto (cada uma):** R1, R3, R6, R7 e R8 da caixa passam nos três tamanhos; o recorte bate com a imagem aprovada.
- [ ] **T4 — Dados que faltam.** · Depende: T3 · Escreve: `integration.py`, `main_screen.Snapshot`
  - `net_series_up` chega à tela; FPS mínimo, médio e máximo aparecem. MAC e PING só se a D11 pedir.
  - **Pronto:** teste com a série do ↑ pintada; nenhuma linha sempre "– –".
- [ ] **T5 — Estado de verdade.** · Depende: D6, T1 · Escreve: `hud/wired/santuario_estado.py`, `santuario_textos`
  - **Pronto:** testes de subida, descida e histerese; com 999 °C a tela não diz "normal"; sem dado, o estado some.
- [ ] **T6 — Glifos.** · Depende: D3 · Escreve: `hud/tools/fonte_magi_pixel.py`, `hud/fonts/MAGIPixel.ttf`
  - Redesenha 続, 縦, 履 e 曜; alarga o ponto entre números; cria os kanji de alerta (注意) e ⏸, que faltam.
  - **Pronto:** prévia em 26 e 39 px aprovada; teste de cobertura verde.

## Arte das molduras

- [x] **A1 — Molduras das unidades.** (ferramenta e as duas versões; a camada só entra com a escolha do Pedro) · Depende: D1, T2 · Escreve: ferramenta que grava a cópia; `molduras.webp` só depois da
  aprovação, com a antiga guardada
  - **Pronto:** R12 nas molduras; fora das três caixas, nenhum pixel muda.
- [ ] **A2 — Placa do NETWORK e chapas da rádio.** · Depende: D4 (1 imagem de cota) · Escreve: idem
  - **Pronto:** pior trecho ≥ 4,5:1 (R3); a hera continua por cima.
- [ ] **A3 — Relógio.** · Depende: D2 · Escreve: `CAIXAS["relogio"]` e, na opção A, a moldura
  - **Pronto:** R10.

## Movimento

- [ ] **V0 — Base das animações.** · Depende: D8, T1 · Escreve: `hud/wired/santuario_vida.py`
  - `rects`, `prazo`, `paint`; o "jogo quieto" (R18); a chave `[hud] graficos_animados`; o tcham reaproveitado.
  - **Pronto:** parada, 0 repintura a mais em 20 s de relógio falso; com jogo, todas pulam para o fim.
- [ ] **V1 — Gráfico vivo.** · Depende: D8, V0, T3d · Entrada, passo de 30 s, pico.
  - **Pronto:** ≤ 3% de um núcleo por ≤ 2 s; GIF aprovado.
- [ ] **V2 — Aviso na pedra.** · Depende: D6, V0, T5 · **Pronto:** dois pulsos e para; a volta sem tcham.
- [ ] **V3 — Luz que corre.** · Depende: D8, V0, A1 · Só ao abrir a tela. **Pronto:** 1,6 s e zero depois.

## Spotify

- [x] **P1 — Capa na grade.** · Depende: D7, V0 · Escreve: `hud/wired/santuario_player.py`, sai o `_capa`
  - **Pronto:** R21 com capa, sem capa e com capa transparente; redução fora da linha do desenho; teste sem rede.
- [x] **P2 — Tocando, troca e pausa.** · Depende: P1 · **Pronto:** R22 e R23; ≤ 0,5% tocando; pausado, zero.
- [ ] **P3 — Botões e ícone.** · Depende: D9, P1, T6 · **Pronto:** R24; o clique continua igual.

## Cartaz da Ayanami

- [ ] **C1 — Cartaz padrão nítido.** · Depende: D5 · Escreve: só `MAGI_SANTUARIO_DIR` (fora do repo) e o teste de nitidez
  - **Pronto:** R25 e R28; hoje já dá para trocar o `papel.png` sem mexer em código.
- [ ] **C2 — Por jogo e gênero.** · Depende: D10, C1 · Escreve: leitura de `cartazes/<id>.png`, ligada ao `Seletor`
  - **Pronto:** R26 com arte, sem arte e com arte faltando num nível; nenhuma arte no repo.
- [ ] **C3 — Troca animada e fim de jogo.** · Depende: D10, V0, C2 · **Pronto:** R27; GIF aprovado.
- [ ] **C4 — Os desenhos.** *Arte, com a cota do AI Studio.* · Depende: D5, D10
  - Ordem: padrão → jogos → gêneros. Cada folha passa pelo Pedro antes de entrar em `MAGI_SANTUARIO_DIR`.

## Fim

- [ ] **F1 — Pedro no monitor.** Um dia de uso, com jogo e sem jogo.
- [ ] **F2 — Documentos.** Atualiza `specs/santuario/design.md` §5 e o topo do `santuario_layout.py`.

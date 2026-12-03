# Decisões para o Pedro: gráficos, letras e cores

**Respondidas: D1, D2, D3, D5, D6, D7, D10 e D11** (no fim do arquivo). As outras seguem em aberto. Uma pergunta por vez, com a imagem. A primeira opção é a recomendada. As imagens estão em
`ARTE/aprovacao/graficos/`. As perguntas estão em ordem de importância dentro de cada grupo.

## Do primeiro pedido (letras, espaço e cores)

### D1 — As cores de MELCHIOR, BALTHASAR e CASPER · imagens `02` e `03`

1. **A, brejo e gelo** (recomendada): lilás, verde e azul-gelo. A maior distância (18,7) e a única que também separa bem as
   molduras.
2. **C, névoa:** lilás claro, sálvia e azul-aço. A mais discreta; as molduras ficam mais parecidas (6,6).
3. **B, aurora:** rosa claro, turquesa e lilás-azulado. A mais viva; as molduras do MELCHIOR e do CASPER ficam próximas (5,3).
4. Outra ideia de cores.

### D2 — O relógio · imagem `04`

1. **A, moldura própria** (recomendada): igual à do LEARNING, feita a partir dela. Cobre um pedaço da hera.
2. **B, sem moldura:** data à esquerda do poste pintado e hora à direita. Não mexe na arte. Os segundos
   ficam a cerca de 16 px da borda da tela, abaixo dos 20 do R10: falta ajustar.

### D3 — O tamanho das letras e o japonês · imagens `05` a `08`, `12` e `13`

1. **26 px em tudo; japonês só em títulos, dia e estado** (recomendada).
2. 26 px nos valores e 13 px nos rótulos. Cabe o japonês nos rótulos, mas pequeno.
3. Como a 1, sem japonês nenhum fora do título e do dia.

### D4 — A tela inteira: instalar caixa por caixa ou de uma vez? · imagens `13` e `14`

1. **Caixa por caixa** (recomendada): ele vê cada uma no monitor, e a arte nova da placa do NETWORK (1 imagem de cota) entra por
   último.
2. Tudo de uma vez, depois de pronto.

### D6 — O estado das unidades · imagens `14` e `19`

Hoje "正常 NORMAL" é fixo. Os limites propostos: alerta em 80 °C ou memória em 88%; perigo em 90 °C ou memória em 95%.

1. **Estado de verdade, com esses limites** (recomendada).
2. Estado de verdade, com outros limites (ele diz quais).
3. Tirar o estado da tela.

Na prévia, alerta e perigo escrevem o mesmo 異常 e só mudam de cor. Os kanji próprios (注意) faltam na fonte (T6).

### D11 — MAC e PING no NETWORK · imagem `06`

1. **Tirar os dois** (recomendada): o HUD não mede nenhum, e as linhas são sempre "– –".
2. Medir o PING do gateway a cada 30 s e mostrar. Precisa de código novo.

## Do segundo pedido (Ayanami, Spotify e movimento)

### D5 — O cartaz padrão da Ayanami · imagem `21`

Só reamostrar a imagem de hoje não resolve.

1. **Locutora nova, desenhada para o cartaz** (recomendada): 1 folha do AI Studio, com 4 opções para ele escolher. Enquanto ela não
   vem, usar o traço a tinta da 2.
2. **O traço antigo a tinta** (quadro 5 da imagem): sem cota; ainda precisa ser levado à grade (46% de pixels iguais
   ao vizinho, e o R25 pede 70%).
3. **A locutora descartada em novembro**, reduzida (quadro 6): sem cota, mas é um quadro roxo colado no papel
   e também não cumpre o R25 (54%).
4. Deixar como está.

### D7 — O quadro do Spotify · imagens `16`, `17` e `18`

1. **B, capa em pixel com equalizador** (recomendada): a menos chamativa, e a capa continua reconhecível.
2. **A, disco girando:** a mais bonita parada; gira o tempo todo enquanto toca.
3. **C, tela de tubo:** combina com a moldura, que é uma TV; a capa fica mais escura.
4. Alternar entre elas por música.

### D8 — Quanto movimento nos gráficos e nas molduras · imagens `19` e `20`

1. **Só com motivo** (recomendada): ao abrir, quando muda o estado, no ponto novo e no pico. O resto parado.
2. Como a 1, mais vida mínima: orvalho e musgo com o vento (≈ 0,2% de CPU, estimativa não medida; sem prévia).
3. Só alertas.

**Com jogo em tela cheia, tudo para** nas três opções (R18).

### D10 — Ayanami por jogo e por gênero · BRAINSTORM A3 a A5 e B1 a B10

1. **Cartaz inteiro por jogo, depois por gênero, com a folha arrancada na troca** (recomendada): 2 folhas para os 6 específicos e
   3 para os 11 gêneros.
2. O mesmo busto, com o adereço trocado: 1 a 2 folhas, menos variedade.
3. Só os jogos específicos; os gêneros ficam com a padrão.

### D9 — O ícone da música e os botões · imagens `16` a `18`

As imagens mostram só a nota. **O botão trocando entre ▶ e ⏸ não tem prévia:** nos GIFs ele fica sempre em ▶.

1. **Nota em células que pula de leve, e botão ▶/⏸ que muda** (recomendada).
2. Só a nota nova.
3. Cristal de som, parente da joia da magia (BRAINSTORM D3).

### D12 — O `hud/images/rei.png` no repositório público

É um desenho de personagem de terceiros, e já está nos commits antigos. Ele é usado pela tela `"pixel"`.

1. **Tirar do repo e ler de fora** (recomendada), como o papel. Não apaga o histórico do git.
2. Deixar.

## Não vou perguntar (seguem a recomendação e são fáceis de desfazer)

- Título em rosa-pastel, trilho mais claro, grade pontilhada e barra de 3 células.
- FPS com mínimo, média e máximo no SYSTEM ACTIVITY; tirar dali a taxa de rede repetida.
- A chave `[hud] graficos_animados`, ligada por padrão.
- O equalizador é falso: não lê o som.

## Respondidas pelo Pedro (2026-12-03, de manhã)

- **D1: A, brejo e gelo** (lilás, verde e azul-gelo). A ressalva da moldura verde do BALTHASAR, forte na `13`, foi dita a ele na pergunta.
- **D3: 26 px em tudo**; japonês só em títulos, dia e estado.
- **D7: alternar por música** entre a capa em pixel com equalizador, o disco girando e a tela de tubo.
- **D2: moldura própria** para o relógio.
- **D5: a B2**, sem cor, com o cabelo no meio-tom. A anterior sai.
- **D6: estado de verdade**, calmo, sem cara de alerta: CPU e GPU só pela temperatura (80 e 90 °C), CASPER só pela RAM (88 e 95%). A
  palavra é **só o limite** (80°+, 90°+, 88%+, 95%+), em creme e âmbar.
- **D10:** por jogo e por gênero fica **para depois**, junto com os cenários por jogo; a Ayanami não repete a roupa da Condessa.
- **D11: tirar MAC e PING.** No lugar, o estado da Steam e o TOTAL desde que o PC ligou; upload em rosa.
- **UNIT SPEC:** a C, com minigráficos.
- Continuam em aberto: D4, D8, D9 e D12.

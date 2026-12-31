# Leva 3: pedidos do Pedro em 2026-12-31 (10:49 e 10:56)

**Entendi:** a luz por gênero tem de dar para ver; subir a escada varia com o tema (em cartas/roguelike ela joga uma carta lá
para cima e aparece onde a carta caiu, como o Gambit); ela não pode mais se apoiar no nada; quando ela pergunta algo, tem de
ter botão de resposta, e o "sim" tem de acontecer de verdade. **Tamanho:** leve. **Modo:** direto.

## Contrato
- **Luz (feita pelo orquestrador):** `santuario_luz_genero`, ganho 3.
- **E1, subida por tema:** tabela id do gênero → jeito de subir; sem entrada, a escada de hoje. Primeira entrada: `cartas`.
  Ela joga a carta com um gesto que já existe, a carta voa girando com rastro até o piso de cima, ela some em cartas e aparece
  onde a carta caiu. Descer: o mesmo ao contrário. Só no quarto padrão. A carta é recorte de arte aprovada, nunca pintada por
  código. A escada normal continua aparecendo às vezes (sorteio), e qualquer falha cai nela.
- **E2, apoio:** no quarto padrão, a rotina `parapeito` deixa de usar `terreno:parapeito` (de lado, mãos no ar, o corrimão
  passa atrás). Ela olha a cidade de costas (`costas2`), num trecho de corrimão livre, sem vaso, braseiro nem enfeite instalado
  atrás ou na frente. Night City e outros temas não mudam. Pose nova de costas com os braços no corrimão: fila da arte.
- **P1, pergunta com botão:** toda `Offer` do núcleo aparece no HUD com a pergunta e botões ("Quero", "Agora não"), também com
  jogo aberto, sem roubar o foco do jogo. Não responder não custa nada e some sozinha. Voz e botão valem ao mesmo tempo; o
  primeiro ganha, e o outro se cala.
- **P2, o "sim" acontece:** sem login do Spotify, o "Quero" abre o Spotify se preciso e dá play no que ele ouvia por último
  (MPRIS, sem conta nem chave). Ela só diz que tocou depois de conferir que está tocando; se não deu, diz a verdade.

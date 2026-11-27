# Aprovação do Pedro — 2026-11-27

Respostas às decisões D1–D9 (a numeração dele seguiu a das D*). As ideias I1–I8 entraram todas; as de
animação do cenário (I1, I2, I7) vão para um **SDD separado de animações**, feito depois deste.

| D | o Pedro disse | o que vale |
|---|---|---|
| D1 | "já a nova pra vc ir arrumando onde a condessa fica" | a tela nova vira o **padrão já**; a `"pixel"` fica só como reserva na chave `[hud] tela` |
| D2 | "com parallax e tudo, nuvens mexendo, lampiões, vagalumes, dia e noite, sakura caindo, flores, plantas mexendo… faça um SDD só para animações depois" | **com parallax**. Tudo o que é animação do cenário (parallax, céu dia/noite, sol/lua, nuvens, lampiões, vagalumes, sakura, plantas, flores) vai para o SDD `santuario-vivo`. Aqui fica só o contrato: o ambiente tem um deslocamento `(dx, dy)` e a Condessa, os pets e as peças do plano dela andam junto |
| D3 | "veja se ela vai ficar proporcional ao resto do quarto assim" | conferido em 2026-11-27 (abaixo): **k = 1 fica proporcional** |
| D4 | "pode ser, só lembre que nada você faz do zero de arte, sempre pegar referência dando o quarto e mostrando o ângulo pro Google AI Studio gerar a ref primária" | braseiro aprovado. **Regra de arte (R-ARTE):** nenhuma arte nova do zero; toda geração manda ao AI Studio um recorte do quarto mostrando o lugar e o ângulo, e a saída é a referência primária a ser reduzida à grade |
| D5 | "pode ser, mas segue a regra do 4" | parapeito no guarda-corpo de madeira; se precisar de arte nova, R-ARTE |
| D6 | "entra tudo e os dois pets" | tudo entra no santuário, com a **gata e o Pikachu**. A arte de terceiros (o papel da Rei na rádio, o Pikachu) continua carregada de fora do repo público, como hoje; na tela aparece igual |
| D7 | "tudo MAGI Pixel para ficar mais simples" | **MAGI Pixel em tudo**, relógio e japonês inclusive. A fonte ganha os ~100 glifos japoneses que o HUD usa (lista fechada tirada do código) e o relógio usa os dígitos dela |
| D8 | "não pode sair das caixas de texto, deve ficar alinhado e sentimento de ser dele mesmo" | texto **nunca** sai da caixa, alinhado à grade da arte e com as cores da paleta dela, para parecer pintado na moldura |
| D9 | "sempre pela escada; só os pets que saem pela esquerda e entram lá em cima e pela esquerda também" | a Condessa troca de andar **sempre** pela escada. Os pets (gata e Pikachu) podem sair pela **esquerda** e entrar pelo **andar de cima** ou pela **esquerda** |

## Proporção (D3), 2026-11-27

O quadro idle 7 da folha oficial (k = 1, 229 px), colado em casa (1300, 975), no terminal (1690, 975) e
na varanda de cima (1250, 545), com a gata sentada ao lado. Resultado:

- o vão de cada andar tem ~358 px: ela ocupa ~64% dele, o que dá uma pessoa de ~1,55 m num pé-direito de
  ~2,4 m;
- o guarda-corpo de baixo bate na cintura dela; o quiosque fica um pouco mais baixo que ela; vasos,
  degraus e lanternas ficam na mesma escala.

Ponto de atenção (não é proporção): o pixel do sprite (1 px) é mais fino que a célula da arte (5,33 px).
Isso já acontecia no palco antigo e foi aceito.

## Depois (2026-11-27)

- O Pedro autorizou baixar o `fonttools` (num venv fora do repo, `~/Documentos/condessa-pet/pixel-art/venv-fonte`) e a DotGothic16 (OFL, sem nome reservado, em `~/Documentos/condessa-pet/pixel-art/fonte/dotgothic16/`), que serve de base para os glifos japoneses da MAGI Pixel.
- **Braseiro no andar de baixo.** O Pedro disse "veja o que fica melhor". No andar de cima, sentada ou deitada, ela some atrás do guarda-corpo (prévia `rotina_noite` da C2). O braseiro fica no piso de baixo, perto da casa (x ≈ 1180 QHD; o lugar exato é calibrado na C3). O andar de cima fica com as rotinas em pé.

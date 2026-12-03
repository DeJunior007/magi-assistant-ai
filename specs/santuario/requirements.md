# Requisitos — Santuário: o fundo novo do HUD (varanda de dois andares)

> **Status (2026-11-27): aprovado com mudanças. Ver [APROVACAO-2026-11-27.md](APROVACAO-2026-11-27.md);
> onde ela diverge das D* abaixo, vale a aprovação.** Resumo:
> - a tela nova é o padrão já;
> - tem parallax;
> - a animação do cenário (I1, I2, I7) vai para o SDD `santuario-vivo`;
> - tudo em MAGI Pixel, inclusive o relógio e o japonês;
> - toda arte nova parte de um recorte do quarto (R-ARTE);
> - os pets saem e entram pela esquerda e pelo andar de cima.
>
> Arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md).

## Problema

A tela principal (Meta+M) usa o palco "pixel edition" de 2026-11-09 (`docs/design/nova-ui/PIXEL.md`):
um recorte de cenário (ponte, deck com o PC, cidade) no centro, com os cards desenhados por código
(`hud/wired/main_screen.py` + `kit.py`). O Pedro escolheu um cenário novo, a **"Painel Cyberpunk na
Varanda Noturna"**, que já vem com as molduras dos painéis desenhadas na arte. Ele foi separado em
camadas QHD em `~/Documentos/condessa-pet/pixel-art/fonte/santuario/camadas/`:

| camada | o que tem | se mexe? |
|---|---|---|
| `1-ceu.png` | céu + **uma** cidade (prompt 55, `08-ceu-unico.jpg`), lua, estrelas | vivo (hora do dia) |
| `2-ambiente.png` | a varanda de dois andares, escada, terminal, plantas, lanternas, estandarte; as aberturas transparentes | vivo (luzes, vento) |
| `3-molduras.png` | molduras dos painéis, logo do gato, card de madeira da rádio com o papel | parado |

Todo texto saiu da arte; o HUD desenha com fontes. A comparação de fontes e o layout dos textos
foram aprovados no artefato https://claude.ai/artifact/Mj2kZ7M1fruc8xq4B5CHfn (v8).

Tudo o que a Condessa faz hoje foi calibrado no cenário antigo: os pontos (`casa`, `fogueira`,
`parapeito`, `pc`), os pisos (`ponte`, `deck`), o "bastidor" atrás do RÁDIO onde ela troca de piso,
a fogueira, o pilar do parapeito, a gata, o Pikachu, as luzes (lanterna, tela do PC), o vento
(estandarte, plantas), as pétalas e o céu vivo (máscaras da lua, das janelas e das sakuras). Nada disso
cai no lugar certo no cenário novo.

## Objetivo

A tela principal passa a ser o santuário: céu vivo com **sol e lua andando pela hora**, a varanda
com as luzes e o vento dela, as molduras paradas com os textos em MAGI Pixel (relógio em Jersey 10),
e a Condessa morando nos **dois andares**, subindo e descendo pela **escada** que agora aparece na arte.

## Critérios de sucesso

1. Em 2560×1440 a tela bate com a prévia do artefato (camadas + textos) com os dados reais.
2. Nenhum texto sai da caixa dele (conferência automática por caixa, como a simulação em PIL).
3. O céu mostra uma cidade só. O sol e a lua aparecem pela abertura de cima e andam com a hora.
4. A Condessa faz todas as rotinas de hoje (pc, parapeito, pétala, onigiri, chá, noite/fogueira,
   gestos, fala, sono) nos pontos novos, com os pés no piso, sem atravessar parede nem painel.
5. Ela sobe e desce a escada com a folha `escada` (subir, ciclo, chegar ao topo, descer, sair).
6. Custo parecido com o palco atual: repinta só o que muda; CPU parada ≤ 2% de um núcleo.
7. O layout antigo continua disponível até o Pedro aprovar o novo no monitor (chave de troca).

## Ideias para aprovar (I*)

- **I1 — Céu vivo novo.** O `1-ceu` vira a base de um céu que muda com a hora (o mesmo sistema de
  looks do `cenario_ceu`: noite, hora azul, amanhecer, dia, pôr do sol), com as janelas da cidade
  acendendo e apagando e nuvens finas passando.
- **I2 — Sol e lua como peças.** A lua sai da arte (céu limpo) e vira uma peça desenhada pelo HUD,
  junto com um **sol** em pixel art. Os dois andam num arco pela abertura de cima conforme a hora
  real (lua à noite, sol de dia, os dois baixos no amanhecer/pôr do sol). A lua mostra a **fase real**
  do dia (crescente, cheia, minguante…). Estrelas piscando de leve à noite e, raramente, uma estrela
  cadente.
- **I3 — Dois andares de verdade.** O piso de baixo é a "casa" dela; o andar de cima vira o lugar da
  noite (onde ela dorme) e de algumas rotinas. A escada da direita liga os dois, com a animação de
  subir/descer que já existe (`aseprite/escada/`). Acaba o "bastidor" atrás do card da rádio.
- **I4 — Pontos novos.** Casa (meio do piso de baixo), terminal (o quiosque com o gato no piso de
  baixo: ela digita de costas para a tela), parapeito (debruçada no guarda-corpo de baixo, olhando a
  cidade), varanda de cima (chá, pétala, olhar a lua), braseiro (ver D4) e o pé da escada.
- **I5 — Balão acompanha a Condessa.** O balão de fala sai do lugar fixo e fica acima da cabeça dela,
  dentro das aberturas, preso às bordas da área livre (nunca por cima dos painéis).
- **I6 — Placa de madeira do andar de cima.** A placa vazia pendurada no teto de cima mostra, em MAGI
  Pixel, o momento dela ("PILOTANDO", "DORMINDO", "OUVINDO"…), que hoje fica no cabeçalho do balão. **Saiu em 2026-12-03** (decisão do Pedro): a placa e as
  correntes dela não existem mais no quarto; o momento vai dentro do balão.
- **I7 — Cenário vivo remedido.** Lanternas (6: 2 em cima, 3 embaixo, 1 na parede direita) com a chama
  tremendo e halo; a tela do terminal com o gato piscando e o terminal digitando quando ela usa;
  estandarte e plantas no vento; pétalas da árvore rosa do canto de cima à esquerda; vagalumes à noite.
- **I8 — A gata e o Pikachu no santuário.** A gata senta ao lado da Condessa em cada ponto (e no
  guarda-corpo de cima à noite). O Pikachu entra pela escada (ou pela borda direita do piso de baixo).

## Decisões para aprovar (D*) — com a recomendação

- **D1 — Tela nova ao lado da antiga.** Um módulo novo (`tela_santuario`) com chave
  `[hud] tela = "santuario" | "pixel"` em `config.toml`; o padrão continua `"pixel"` até o Pedro ver
  no monitor e aprovar. *(Alternativa: reescrever o `main_screen.py` no lugar — mais arriscado.)*
- **D2 — Sem parallax no HUD.** O parallax do artefato era só para a prévia: no HUD as camadas ficam
  paradas (pixel art + custo). O que se mexe é o céu (hora), sol/lua, luzes, vento e a Condessa.
- **D3 — Escala.** As camadas são reamostradas uma vez para a tela (2752 → 2560: 0,93) e guardadas no
  tamanho do monitor; a Condessa continua em escala inteira k = 1 (229 px em QHD). O vão de cada
  andar tem ~360 px de altura: ela cabe nos dois.
- **D4 — Fogueira vira braseiro.** Fogo no chão de madeira da varanda não faz sentido: a fogueira vira
  um **braseiro de ferro** no andar de cima (arte nova no padrão dos `cenario/itens`, gerada a partir
  da fogueira), com a mesma folha dela sentada/cochilando/dormindo ao lado. *(Alternativa: manter a
  fogueira no piso de baixo.)*
- **D5 — Parapeito sem o pilar de pedra.** O guarda-corpo do santuário é de madeira: o `Peca` do pilar
  sai e ela se debruça no próprio guarda-corpo de baixo, na ponta esquerda, olhando para a esquerda.
  A folha `terreno` (parapeito-chegar/parapeito/parapeito-sair) é reaproveitada; se a altura do braço
  não casar com o corrimão, o ajuste é na arte (tarefa F).
- **D6 — Molduras no repo, papel da rádio fora.** `3-molduras` entra no repo com o papel do card em
  branco; o papel com a personagem fica fora (`MAGI_SANTUARIO_DIR`, como o Pikachu) e é colado por cima
  se existir. As demais camadas (céu, ambiente) são arte do Pedro e entram no repo em webp.
- **D7 — Fontes.** MAGI Pixel (nossa, `hud/fonts/MAGIPixel.ttf`) em tudo, Jersey 10 no relógio,
  DotGothic16 no japonês (ambas OFL, entram com a licença). Tamanhos em múltiplos de 13 px na tela
  para a MAGI Pixel ficar nítida.
- **D8 — Layout dos textos vem do artefato.** As caixas internas medidas (`layout.js`) viram uma tabela
  Python única (`santuario_layout.py`), na grade 1672×941 do mockup como o resto do HUD (× F).
- **D9 — A troca de andar é sempre pela escada.** Rotina que muda de andar = ir ao pé da escada →
  `subir-escada` → ciclo → `chegar-topo` (ou o inverso). Interrupção (fala, estado) no meio da escada:
  ela termina o lance antes de reagir (a fala espera ≤ ~2 s; a boca não sai na escada).

## Requisitos (EARS)

- **S1 — Camadas.** A tela DEVE desenhar céu → ambiente → peças vivas → Condessa/gata/Pikachu →
  molduras → textos, nessa ordem, em pixels do dispositivo. SE uma camada não existir, ENTÃO DEVE cair
  na tela `"pixel"` com um aviso no log.
- **S2 — Plano do ambiente.** A tela DEVE expor um deslocamento `(dx, dy)` do plano do ambiente
  (o parallax, no SDD `santuario-vivo`). A Condessa, os pets e as peças do plano dela DEVEM somar esse
  deslocamento; as molduras e os textos NÃO.
- **S3 — Pets nas bordas (D9).** Os pets DEVEM poder sair pela esquerda e entrar pela esquerda ou pelo
  andar de cima. A Condessa NÃO DEVE sair do quarto.
- **S10 — Arte (R-ARTE).** Toda arte nova DEVE ser gerada a partir de um recorte do quarto que mostre o
  lugar e o ângulo, e reduzida à grade da arte (5,33 px em QHD) com a paleta do quarto.
- **S4 — Textos (D7, D8).** Todo texto DEVE estar em MAGI Pixel, alinhado à grade da arte e com as cores
  da paleta dela. Cada valor DEVE caber na caixa dele; SE não couber, ENTÃO DEVE ser cortado com "…"
  (nunca encolher a fonte fora dos múltiplos de 13 px). Um glifo que falte na MAGI Pixel DEVE aparecer
  no teste de cobertura, não na tela.
- **S5 — Pontos e pisos.** A Condessa DEVE andar só dentro dos limites do piso em que está e trocar de
  piso só pela escada (D9).
- **S6 — Rotinas.** Todas as rotinas do `diretor` DEVEM ter um ponto no santuário; a da noite DEVE ir
  ao andar de cima (D4).
- **S7 — Clique.** O clique na silhueta dela DEVE continuar sendo o "face" (push-to-talk); o clique nos
  controles do player e no botão LED/LEARNING DEVE ir para as caixas novas.
- **S8 — Custo.** Parada, a tela NÃO DEVE repintar mais que as peças que mudam; CPU ≤ 2% de um núcleo.
- **S9 — Troca.** A chave `[hud] tela` DEVE trocar entre as telas sem reiniciar o núcleo (só o HUD).

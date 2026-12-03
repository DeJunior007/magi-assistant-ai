# Requisitos: roupas da Condessa (clima e hora, jogo aberto, tema do cenário)

> **Status (2026-12-02): PROPOSTA.** Nada foi implementado e nenhuma arte final foi feita. O que o Pedro decidiu está em
> "Já decidido". Todo o resto (D1 a D12 e as ideias I1 a I16) espera o "sim" dele, em [DECISOES.md](DECISOES.md).
>
> Como fazer: [design.md](design.md). Ordem e custo: [tasks.md](tasks.md). O cabelo tem plano próprio:
> [PLANO-CABELO.md](PLANO-CABELO.md). Depende de [`condessa-acessorios`](../condessa-acessorios/design.md).

## Problema

O visual dela só muda com o jogo aberto, e só em dois jeitos: um **acessório** preso na cabeça ou no pescoço (Pokémon,
Witcher, Red Dead 2, Sonserina, LEGO) e um **visual**, que troca as cores do corpo (Pokémon, Witcher, Cyberpunk). O SDD
dos acessórios deixou "roupas inteiras" fora do escopo. Chove, esfria, anoitece, o santuário muda de tema, e ela
continua com o casaco verde.

## Já decidido (Pedro, 2026-12-02)

- As roupas mudam por **clima e hora**, por **jogo aberto** e por **tema do cenário**.
- Entram **como camada por cima**, igual aos acessórios.
- **Ideias e prévias passam por ele antes da arte final.**
- O **cabelo fica o de hoje**. A troca de cabelo é outro plano.
- Valem as regras antigas: toda mudança visual é animada e termina com o "tcham"; arte nunca do zero; arte de terceiros fora
  do repositório.

## Objetivo

Ela veste a roupa que combina com o momento, sem perder a identidade (rosto, cabelo, brinco, Pochita), em **todas** as
animações que ela já tem, sem refazer as folhas.

## Critérios de sucesso

1. Com uma roupa vestida, nenhum dos 1092 quadros mostra pedaço da roupa antiga, buraco ou mancha de cor.
2. A troca é sempre a magia da M2 (entrar 3,0 s, sair 2,0 s, com o "tcham"), sem interromper o que ela está fazendo.
3. Com um jogo específico aberto, o visual do jogo continua **igual ao de hoje**.
4. Sem rede, sem a cidade configurada ou com o serviço fora do ar, ela fica com a roupa da hora, sem erro na tela.
5. O repositório não ganha arte de terceiros, cidade, coordenada nem hábito do Pedro.
6. Sem roupa vestida, a tela é idêntica à de hoje (teste de pixels).

## Requisitos (EARS)

- **R1. Uma roupa por vez.** O HUD DEVE ter no máximo uma roupa vestida, escolhida por uma função sem Qt e sem rede, a partir
  de: pedido do Pedro, jogo, clima, hora e tema.
- **R2. Prioridade.** A ordem DEVE ser a da D3. Recomendada: pedido dele → jogo específico → dormir → gênero do jogo → clima
  → tema → a roupa de sempre. SE faltar a arte de uma roupa, ENTÃO DEVE valer a próxima da ordem.
- **R3. Jogo.** O jogo vem do mesmo `Seletor` dos acessórios (específico antes de gênero). O HUD NÃO DEVE ter outra
  detecção de jogo.
- **R4. Hora.** A hora vem do relógio do HUD e da noite que já existe (`diretor.NOITE_DORMIR`, 20h às 6h).
- **R5. Clima.** O clima vem de **um arquivo local** (design §4). O HUD NÃO DEVE acessar a rede na thread da interface.
  QUANDO o dado tiver mais de 3 h, DEVE valer como "sem clima".
- **R6. Privacidade.** A cidade fica só no `config.toml` do Pedro. Nada de localização por IP. Para fora vai, no máximo,
  a coordenada do centro da cidade com 1 casa decimal (cerca de 11 km), sem nome, sem conta e sem chave.
- **R7. Calma.** A roupa por clima SÓ DEVE trocar quando a condição durar 15 min, e no máximo uma vez por hora. Por jogo,
  valem os tempos de hoje (5 s e 2,5 s). Duas mudanças juntas DEVEM virar **uma** magia só.
- **R8. Animada.** Toda troca DEVE usar a magia M2 com o "tcham". Só a partida do HUD e `MAGI_NO_MAGIA=1` trocam secas.
- **R9. Todos os quadros.** Cada roupa DEVE dizer quais vistas e tags cobre. Uma roupa incompleta NÃO DEVE entrar em cena
  durante uma animação que ela não cobre, nem sumir no meio de uma.
- **R10. Acessório ganha.** QUANDO o acessório do jogo e a roupa disputarem cabeça ou pescoço, a peça da roupa naquele
  lugar DEVE ficar de fora (capuz baixado, sem cachecol).
- **R11. Na frente.** Mechas do cabelo, mãos, objetos na mão, brinco e símbolos DEVEM passar na frente da roupa.
- **R12. Luz.** A roupa DEVE fazer parte da figura que recebe a luz (véu da hora hoje, shader depois). Luz pintada NÃO DEVE
  existir na arte; neon e lanterna usam máscara emissiva própria.
- **R13. Arte de fora.** Roupa de franquia vem de `$MAGI_ACESSORIOS_DIR`. No repositório, só roupa própria dela.
- **R14. Desligar e fixar.** `MAGI_NO_ROUPAS=1` desliga; `MAGI_ROUPA=<id>` fixa uma (prévias e testes).

## As ideias (I*)

**Custo** em desenhos novos, pelas medidas do [design §2](design.md#2-o-que-foi-medido):

- **cor** = só recoloração: 0 desenho por roupa, depois do mapa de zonas (custo único, tarefa Z1).
- **peça** = presa na cabeça ou no pescoço, como um acessório: 5 vistas mais a variante dormindo.
- **corpo** = muda a silhueta: um desenho por pose do corpo.

A coluna **fonte** diz de onde sai a arte. "Oficial" é o sprite dela de hoje.
"Ficha 10/2026" são as fichas do SDD `condessa-pet` (29/10): a capa azul e o **kigurumi de gato** (opção B) foram aprovados por ele; os pijamas A, C e D são opções que ele **não** escolheu. As fichas têm outro
cabelo: só a roupa serve.

| # | quando | roupa | como | desenhos | fonte |
|---|---|---|---|---|---|
| **I1** | chuva | casaco amarelo, borda clara, galocha vermelha | cor | **0** | oficial; prévia 60 nº 1 |
| I2 | chuva forte | I1 com **capuz** levantado (cabelo para dentro) | cor + peça | 6 | peça própria a partir da gola oficial |
| **I3** | frio | casaco azul com **pelúcia** na borda, vestido de tricô, meia grossa, bota forrada | cor | **0** | oficial; prévia 60 nº 2 |
| I4 | muito frio | I3 com gorro **ou** cachecol próprio (liso, vinho) | cor + peça | 6 a 12 | peça própria; **não** recolorir o cachecol da Sonserina |
| I5 | calor | casaco claro de linho, sem meia-calça, bota clara | cor | **0** | oficial; testei e não convenceu (a bota pesada fica): só no texto |
| I6 | calor forte | vestido sem casaco, sandália | corpo | 126 | peça própria; a mais cara das de clima |
| **I7** | dormir | **pijama**: azul-noite com estrelas, meia listrada | cor | **0** | cores do kigurumi da ficha 10/2026 (a meia listrada vem da opção D); prévia 60 nº 3 |
| I8 | dormir | **kigurumi de gato** com capuz de orelhas, só nas poses da fogueira | corpo (sentada e deitada) | 24 a 28 | ficha 10/2026 (aprovada por ele) |
| **I9** | jogo de fazenda | casaco xadrez e vestido jeans, com o chapéu de palha já aprovado | cor | **0** | oficial; prévia 60 nº 4 |
| I10 | RPG, mundo aberto | capa de maga azul com borda dourada, junto da tiara | cor | **0** | cores da capa azul da ficha 10/2026 |
| I11 | Red Dead 2 | poncho de ombros, com o chapéu e o lenço já instalados | peça de ombros | 5 a 12 | poncho do jogo; **fora do repo** |
| I12 | Hogwarts Legacy | casaco preto com forro verde, junto do cachecol | cor | **0** | uniforme do jogo, só cor; **fora do repo** |
| **I13** | tema futurista | grafite com bordas neon que acendem à noite | cor + máscara emissiva | **0** | oficial; prévia 60 nº 5 |
| I14 | tema templo japonês | haori curto sobre o vestido, com a capinha virando gola | corpo | 126 | peça própria |
| I15 | tema castelo gótico, estufa, ruína | três paletas: vinho e preto; verde-folha e creme; musgo e couro | cor | **0** | oficial |
| I16 | datas (junina, Natal, aniversário) | a paleta do dia mais uma peça de cabeça | cor + peça | 6 cada | peça própria |

**Começo recomendado:** I1, I3, I7, I9 e I13, as cinco da prévia. Dependem só do mapa de zonas.

## Fora do escopo

- Trocar o cabelo ([PLANO-CABELO.md](PLANO-CABELO.md)).
- Molhar a roupa, pegadas, neve nela (é do shader e do cenário).
- Escolher roupa por humor, e guarda-roupa com tela de escolha. O pedido por voz fica para depois da primeira onda.
- As telas `cartao` e `discreta`.

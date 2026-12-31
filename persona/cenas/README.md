# Como escrever uma cena

Um arquivo `.toml` por cena; o nome do arquivo é o id. Cada `[passo]` é uma tela, e o primeiro é o começo.
`saidas.toml` não é cena: são as despedidas e os convites.

```toml
jeitos = "normal rainha"             # quando aparece; sem isto, em qualquer jeito
pede   = "viu-o-trono !vendeu-o-trono"   # marcas que precisa ter / não ter
repete = 60                          # volta depois de 60 dias; sem isto, nunca

[inicio]
fala   = ["Medi o parapeito. Dá um trono. @orgulhosa", "[rainha] O parapeito foi promovido a trono. @orgulhosa"]
opcoes = [
  "Fica bem em você -> elogio  +confianca +rainha #aprovou-o-trono",
  "Isso é uma janela -> janela +provocacao #negou-o-trono",
]
[elogio]
fala  = "Eu sei. Mas pode repetir, para constar em ata. @envergonhada"
segue = "fecho"
[janela]
fala  = "Janela é o que fica atrás do trono. Detalhe técnico. @emburrada"
segue = "fecho"
[fecho]
fala = "Decidido: visita senta no chão, você ganha almofada. @piscadinha"
```

(O exemplo é curto de propósito; uma cena de verdade tem de 4 a 6 passos.)

## A linha

| Onde | Escreve | Vale |
|---|---|---|
| na frente de fala ou opção | `[rainha viu-x !fez-y confianca>=60]` | só aparece se tudo isso for verdade (dois jeitos: um ou outro) |
| no fim da fala | `@gesto` | o gesto dela; `gesto = "x"` no passo vale para as falas sem `@` |
| no fim da opção | `-> passo` | para onde vai (obrigatório) |
| depois do passo | `+confianca` `-confianca` `+provocacao` `++provocacao` | um ponto por sinal |
| depois do passo | `+rainha` `+experimento` `+trilha` | um ponto, para um jeito só |
| depois do passo | `#marca` | deixa a marca (minúscula, sem acento, com hífen) |

`fala` pode ser um texto ou uma lista. Das que servem, sai a **mais específica**; no empate, uma sorteada. Deixe
sempre uma sem condição.

## O passo

- `opcoes`: até 3, com até 40 letras. A saída ("Tchau", "Agora não") entra sozinha, por último, em toda tela.
- `segue = "passo"`: ela só continua (aparece um "..."). É como os caminhos se juntam depois da reação.
- sem `opcoes` nem `segue`: a cena acaba ali, e ele sai quando quiser.
- `despede = true` num último passo: é ela quem se despede e a caixa fecha. Em 1 de cada 6 cenas, no máximo.

## A cena

- `jeitos`: `normal`, `rainha`, `experimento`, `trilha`.
- `pede`: as mesmas condições, menos o jeito.
- `depois = 2`: só com 2 dias ou mais desde a última conversa.
- `hora = "9-18"`: das 9h às 17h59. `"22-2"` atravessa a meia-noite.
- `repete = 30`: dias até poder voltar. Sem isto, nunca volta depois de vista.
- `convite`: o balão dela chamando para esta cena, uma fala ou lista, com até 70 letras.
- `id`: só se o nome do arquivo não servir.

## Conferir, simular, jogar

Na raiz do repositório:

```sh
export PYTHONPATH=hud
python3 -m wired.companhia.dialogo conferir           # --estrito: aviso também reprova
python3 -m wired.companhia.dialogo simular
python3 -m wired.companhia.dialogo jogar meu-trono --jeito rainha --marca viu-o-trono
```

**Erro** (não pode entrar): fala com mais de 110 letras, passo que ninguém alcança, caminho que não termina, passo
que pode ficar sem opção, marca pedida que ninguém dá, cena sem nenhuma marca, duas opções do mesmo passo com a mesma
resposta, fala repetida em qualquer arquivo, e mais de 25% das falas abrindo com frase de até 3 palavras.

**Aviso** (olhe): fala que começa igual a outra, duas primeiras palavras repetidas nas últimas 40 falas, caminho que
não deixa marca, caminho com menos de 4 ou mais de 6 passos (os `segue` não contam).

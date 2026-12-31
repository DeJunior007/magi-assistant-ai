# As falas da Condessa

Cada arquivo é um grupo; cada chave é um assunto, com o id da ideia (`c3`, `v1`). Quem sorteia é
`hud/wired/companhia/baralho.py`: a fala que saiu descansa 30 dias, e sem fala livre ela faz só o gesto.

```toml
[c1]
nome = "Um, três e dez cliques"       # para gente ler
gesto = "emburrada"                   # o gesto de todas
gestos = { um = "virar" }             # menos o destas listas
numeros = ["tres"]                    # listas que podem ter número escrito (é o gatilho, ou é piada)
um = ["Oi. Pois não?"]
tres = ["Três. Eu contei."]
"tres@rainha" = ["..."]               # só com ela no jeito rainha
"tres@madrugada+!pos_saida" = ["..."] # de madrugada, e não logo depois de ele encerrar a conversa
```

Toda lista é uma **variante**: a situação que o código mediu. A lista `padrao` sai quando ninguém pede variante,
ou quando pedem uma que a chave não tem. Lote novo é arquivo novo (`clique-2.toml`): a chave repetida soma.

## Condições, depois do `@`
- Jeito: `rainha`, `experimento`, `trilha`. Sem jeito, serve a qualquer um; no tom normal só saem essas.
- Humor dela: `radiante`, `contente`, `neutra`, `emburrada`.
- Situação: `madrugada` (22h às 4h), `pedro_mal`, `pos_saida` (ele disse tchau, agora não, ou fechou).
- `+` junta (dois jeitos ou dois humores: qualquer um deles), `!` nega.
- Fala que faz beicinho com a volta dele leva `!pos_saida`. Sair não custa nada: nada de cobrança.

## Campos
- **Ela nunca diz número que não leu.** Número da hora é campo: `"PC em ordem há {minutos} minutos."`
- Campo que faltar, a fala não sai. Nome no plural (`{minutos}`, `{horas}`) só sai de 2 para cima.
- Quem chama manda o valor pronto para ler: `"12,5"`, `"21h45"`, `"o dentista"` (com artigo).
- Campo novo entra em `CAMPOS`, em `hud/wired/companhia/falas.py`.

`repete = true` é para aviso e resposta que não podem sair mudos: sem fala livre, volta a mais antiga.

## Escrever um lote
- Até 70 letras, sem travessão, sem frase de assistente.
- No máximo 25% abrindo com frase de até 3 palavras: a mesma batida cansa mais que a mesma frase.
- Repositório público: nada de cliente, aniversário, pessoa ou conversa real.
- Mudar palavra cria outra fala (a memória da antiga não vale para ela). Vírgula, acento e ordem, não.

```
python -m hud.wired.companhia.falas conferir persona/falas/clique-2.toml
python -m hud.wired.companhia.falas estoque --estado <estado>.json --registro <registro>.jsonl
```
No estoque, `gira` quer dizer que as falas voltam do descanso antes de acabar.

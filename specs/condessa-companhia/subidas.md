# Subidas por gênero (2026-12-31)

**Pedido:** "os outros gêneros quero animações tão criativas quanto [a carta do Gambit], pode escaralhar". E o apoio de costas é
"meio nada, devia ser outra coisa". **Tamanho:** completo. **Modo:** direto.

## O que não muda
- Ela nunca é redesenhada: só os quadros que já existem, movidos, recortados, pontilhados ou espelhados. Nada de girar o corpo dela.
- As peças são os enfeites aprovados do PC (`subidas.base.arte`), recortados, girados ou escalados com vizinho mais próximo. Código só faz
  faísca, poeira, clarão, contorno e pontilhado de poucos px, com cores tiradas da própria peça. Nada de arte no git (repo público).
- Descer tem a versão dela (ao contrário ou outra piada). 2,5 a 4,5 s. Conversa ou clique interrompe (`volta_ate`). Escada em 25% das vezes.
- Uma leitura só: em 1 s dá para entender o que está acontecendo. O exagero é no gesto, não na quantidade de coisa na tela.
- Sem clarão que pisca mais de 3 vezes por segundo.

## As cenas
| gênero | subir | descer |
|---|---|---|
| jrpg | o cristal de save desce do céu, fecha nela, gira e se parte; os cacos sobem, viram o cristal lá em cima e ela sai dele | o cristal desce com ela dentro, como elevador de luz |
| rpg | ela joga o d20, que cresce quicando. **20 natural** (1 em 4): coluna de luz e subida de rainha. Resto: o dado a pega por baixo e a arremessa, ela cai de pé, surpresa | o dado rola pela beirada com ela correndo em cima |
| witcher | as runas da pedra acendem, abre um portal; ela torce o nariz e entra; sai lá em cima a um metro do chão, cai e fica tonta (ele odeia portais) | outro portal, e ela cai sentada |
| sonserina | pó de flu: chama verde a engole de baixo para cima e a cospe lá em cima, com fuligem e um espirro (surpresa) | a mesma chama, e o demiguise aparece um instante no lugar dela |
| lego | ela se desmonta em bloquinhos (mosaico dela mesma), eles voam e se remontam dos pés à cabeça; o último encaixa com um pulinho | uma torre some peça por peça embaixo dela |
| luta | carrega, faíscas; gancho giratório para cima com rastro de fogo e a placa K.O. acende no alto | cai de voadora com onda de poeira |
| fps | pulo de foguete: explosão embaixo, ela sobe na fumaça e cai mirando; o alvo levanta com furo no meio | desliza de rapel, com poeira na chegada |
| esporte | a bola quica com ela em cima, cada vez mais alto, até passar do guarda-corpo; troféu | matada: ela desce com a bola e ela rola para fora |
| party | os balões a levantam devagar; lá em cima estouram um a um e ela cai no último; confete | desce com um balão só, de guarda-chuva |
| rdr2 | a placa de WANTED desce pelas cordas na frente dela, a foto do gato vira **ela** (recorte pixelado do rosto), a placa é puxada para cima e, quando sai da frente, ela está lá | a placa cai com tudo e ela sai de trás, limpando a poeira |
| fazenda | um bando de galinhas junta embaixo dela e bate asa até lá em cima, com pena voando. Às vezes (1 em 3): troca com o espantalho, como o tronco dos ninjas | pula nas galinhas e elas planam |
| sobrevivencia | o lampião pisca e apaga; a cada escuro ela está mais perto da borda; no último, já está lá em cima, atrás, parada | igual, e o último escuro mostra só os olhos |
| narrativa | um livro gigante abre no chão, ela afunda na página entre letras; outro abre lá em cima e ela levanta como livro pop-up | vira página: ela some na dobra de cima e sai na de baixo |
| aventura | ela tira o ídolo do lugar, o chão treme e o pedestal sobe como elevador de templo, com pedra e poeira | a armadilha: o pedestal desce de uma vez e o cabelo dela fica para trás |

## O lugar do apoio
A rotina `parapeito` do quarto padrão vira **carinho na gata**: ela vai até a gata, se agacha (os quadros agachados da `terreno:petala`, sem a
pétala à vista), a mão faz carinho e a gata reage com o que a folha dela já tem. Sem gata no quarto, a rotina não entra no sorteio.

## Contrato
- Um módulo por gênero: `hud/wired/subidas/<genero>.py`, com `criar(ctx, t0) -> Cena | None` (`None` sem a arte). Teste em `tests/hud/test_subida_<genero>.py`.
- `base.py`, `__init__.py` e `condessa_ator.py` são do orquestrador; precisou mudar, peça no relatório. A linha em `SUBIDAS` entra na junção.
- Prévia por gênero em `condessa-pet/pixel-art/aprovacao/subidas/<genero>/`: `subida.gif`, `descida.gif` e `quadros.png`.

## Resultado (2026-12-31)

As 15 ligadas em `SUBIDAS` (0,75); a sobrevivência só com as lanternas do quarto acesas (`SO_DE_NOITE`). Pedido do
Pedro ao ver os GIFs: **nada de objeto clonado**. O enfeite que a cena usa, se está no quarto, vai antes para o
bolso dela num fio de areia, some do lugar e volta no fim (`subidas/bolso.py`; cada cena diz `usa` e `leva`; bicho
vem sozinho, sem bolso). Com um pet no enfeite, ela vai pela escada. As peças de luta, fps, esporte e party ficam em
`~/.local/share/magi/santuario/subidas/<gênero>/`.

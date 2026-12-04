# condessa-pets: o voo do corvo, os giros e o andar por quadro no HUD (2026-12-03)

> **Estado:** proposta, para depois da arte. Nada aqui foi implementado e nenhuma prévia foi aprovada. Nasce da reprovação da
> onda 0 (`ANDAR-2026-12-02.md`, seção 9). Guias, pedidos e montador: `ARTE/fonte/pets-andar/LEIA.md` (fora do repo).

> **2026-12-03, manhã:** o Pedro aprovou as prévias do lobo e da gata (35, 37 a 42). As seções 2, 3 e 5 estão no código para
> os dois (`pet_vivo.Marcha`; seção 9), com G1 (b), G2 (a) e G4 (a) **provisórias**, sem resposta dele.

> **2026-12-03, depois:** ele aprovou montar a folha do corvo (prévias 47 e 48). A seção 4 está no código (seção 10), com G3 (a)
> **provisória**, sem resposta dele. Na prévia 53 ele aprovou a animação e recusou o lugar: nada de corvo no chão. Daí os poleiros (seção 11).

## 1. Por que a P/36 funciona

Medido nas 8 células e no próprio GIF aprovado (px do sprite):

- **As quatro patas são quatro desenhos por fase**, na ordem TP, DP, TL, DL, cada uma 2 fases (25%) depois da anterior. Nenhuma perna
  muda menos de ~32% de um quadro para o outro. Na folha da onda 0 o lobo muda de 8% a 11%, e isso é só o corpo a subir 1 px.
- **O pé de apoio recua no desenho ~6,4 px por fase**, sempre perto disso (5,5 a 8,0). Por isso ele não patina. Na onda 0 ele recua
  0 e o corpo anda 15.
- **O corpo tem três atrasos.** O quadril desce no apoio duplo de trás, o ombro faz o contrário e a cabeça segue o ombro uma
  fase depois. É 1 px, mas cada parte numa hora.
- **As pernas de longe são mais escuras**: dá para ler quem cruza quem.

A onda 0 mexeu no tempo, na rampa e no espelho. Nenhum dos quatro pontos acima é tempo.

## 2. Andar por quadro (lobo, gata, Pikachu)

A entrada já existe (`pet_vivo.Passadas`, seção 8.1 do ANDAR). Falta:

| # | mudança | onde |
|---|---|---|
| A1 | a folha nova traz `meta.magi.avanco`, um valor por quadro, **medido** pelo montador (não um número igual para todos) | geradores das folhas |
| A2 | `avanco` também nas tags de **partir** e **parar**: hoje `_passear` não anda fora do loop (`p.tag not in self._loops_andar`) | `pet_vivo.Passeio` |
| A3 | partir → o ciclo entra na **fase 8** (`partir-2` acaba onde ela começa); parar sai só do quadro 0, pela tag de parar | regras de `pikachu._folha` e `_folha_gato` |
| A4 | com `avanco` o `Passeio` já não usa a rampa: quem acelera passa a ser a tag de partir | conferir, sem mudança prevista |
| A5 | o balanço vem **desenhado na folha**; `respirar` continua só nas poses paradas | nada a fazer no HUD |

Lobo consertado: 8 quadros de 100 ms, 50 px por volta, 63 px/s na tela (47 na base 1920), contra 127 de hoje. É passo de lobo
andando. Se ele achar lento, 80 ms dão 78 px/s sem patinar. A velocidade sai de px por volta ÷ tempo: só muda com o ms.

**Sem vaivém:** o ciclo toca sempre para a frente, 1 a 8 e de novo 1, nunca de ida e volta. Vale também para as asas: subir não é
descer ao contrário (na subida a ponta dobra para trás). Só deitar/levantar e sentar/erguer usam os mesmos desenhos na ordem
inversa.

## 3. Os giros

Cinco desenhos entre um lado e o outro: 30°, 60°, de frente, 120° e 150°. Todos são quadros opacos: **some o dissolve entre
`andar` e `andar-d`** e o espelho deixa de aparecer no meio do caminho.

| tag | quadros | ms | quando |
|---|---|---|---|
| `<pre>-virar` | 30, 60, frente, (frente com a pata no ar,) 120, 150 | 80–100 cada, ~450 ao todo | parado ou andando à esquerda → direita |
| `<pre>-virar-e` | os mesmos, de 150 a 30 | idem | direita → esquerda |

- **Sem cota para 120° e 150°:** usar os desenhos de 60° e 30° virados. É o mesmo ângulo do outro lado, e não um corte: cada um aparece
  inteiro, na ordem do giro. Como ele falou contra espelho no meio do caminho, isso vai **mostrado e dito** a ele. Os pedidos 13
  e 14 trazem os desenhos próprios.
- **O x não anda** durante o giro. O `ref` de cada quadro fica no meio do corpo, para o bicho girar no lugar. O `desvio_do_corpo` de
  hoje só cobre o quadro espelhado: os `ref` dos quadros do giro saem do gerador da folha.
- **Andando:** acaba a volta (quadro 0), para, vira e parte. O alvo que muda **durante** o giro espera o giro acabar, para ele não ficar indo e
  voltando. Um alvo a menos de uma volta de distância não faz virar: ele fica onde está.
- **Chegada:** se o alvo fica à direita, o bicho chega, vira para a esquerda (a pose parada de hoje) e só então toca o pulo ou o piscar.
- **Licença:** virar e partir custam ~0,65 s a mais no pior caso. Medir de novo o "dar licença" (teto de 8 s).
- **Gata:** o espelho de hoje troca a presilha de lado quando ela anda para a direita. O giro a deixa do lado em que ela aparece no
  destino, então em algum quadro ela troca. Para acabar com isso, seria preciso um andar para a direita com a presilha certa
  (a cabeça colada por código). Decisão dele.

## 4. O corvo voa

`cv-andar` acaba. As tags novas:

| tag | quadros | ms | repete |
|---|---|---|---|
| `cv-decolar` | agacha, salta | 110, 80 | não |
| `cv-bater` | 6 (topo, descendo, meio, embaixo, dobrando, subindo) | 60–70 | sim |
| `cv-planar` | 2 | 260 | sim |
| `cv-pousar` | freia, toca o chão | 100 | não |
| `cv-virar` | como nos outros | 80 | não |

**O caminho** é uma curva de Bézier cúbica entre dois pontos (x, y), e não uma linha no chão:

- o 1º controle sai para cima e para a frente; o 2º chega pelo alto, com a descida mais suave;
- altura do arco: 18% da distância, entre 40 e 160 px da base, sem passar do teto da cena;
- velocidade por comprimento de arco: 1,0 s até a cheia (~220 px/s da base), freando nos últimos 25%;
- **sobe ou acelera → bate. Desce ou sobra velocidade → plana.** Pelo menos 1 batida inteira antes de planar, e a troca só no fim do
  ciclo (quadro 6) ou no topo, para a asa não pular;
- a cada batida o corpo sobe ~3 px na descida da asa e cai na subida. Já vem desenhado na folha: o caminho não repete isso;
- até 24 px de distância no chão ele não decola: dá dois passinhos. **Falta arte** para isso; enquanto não houver, ele fica onde está.

**Vir e ir embora:** entra voando pela borda do lado dele, no alto, e sai do mesmo jeito. Isso substitui a D7 ("agora só o pulinho") do ANDAR e muda a R10 do condessa-acessorios ("todos
chegam andando") só para ele: a reprovação já pede o voo, mas a chegada pelo ar **ainda não foi perguntada**.

**O que muda no código** (arquivos de `hud/wired`, para o agente que implementar):

| # | mudança | onde |
|---|---|---|
| V1 | classe `Voo` (curva, comprimento de arco, qual tag tocar), sem Qt e testada sozinha | `pet_vivo.py` |
| V2 | `Corvo` deixa de usar `Passadas`/`NO_AR`; ganha `y` próprio durante o voo. Hoje o y é só o do piso | `pets_witcher.py`, `Pikachu.disp` |
| V3 | o `ref` dos quadros no ar é o meio do corpo, e o dos quadros no chão são os pés. No salto e no pouso, casar os dois | gerador da folha |
| V4 | `rects()` cobre o retângulo de antes e o de agora, com as asas (~60×75 px): no ar ele muda todo tick | `pikachu.rects` |
| V5 | no ar ele fica na **frente** dela e dos pets; no chão volta à camada de hoje | `camada` |
| V6 | na troca de andar voa direto, sem a passagem escondida atrás dos cards | `_rota_ate`, só o corvo |
| V7 | no ar não ocupa lugar no chão: `_outros` e a licença olham só o ponto de pouso | `pets_witcher.py`, `ComLicenca` |
| V8 | a sombra no chão encolhe com a altura (opcional) | `paint` |

**Testes:** o x e o y não pulam mais que a velocidade × o tick; ele sempre termina em `cv-em-pe` no ponto exato; a tag só troca nos quadros
permitidos; pedido de licença no ar muda só o pouso; parar (medalhão sumiu) no meio do voo o faz sair voando, sem cortar.

## 5. Deitar e levantar (lobo)

Dois desenhos entre cada par de poses. Nas folhas de hoje todas as poses se prendem pelo focinho, e por isso o corpo escorrega ao
sentar. Nos guias novos as patas da frente ficam plantadas ao sentar, e as de trás ao deitar. O lobo sentado entra **12 px** à
direita do enquadramento de hoje e o deitado, **9 px** à esquerda. No HUD isso é mudar o `ref` dessas poses e refazer as larguras
dos lugares (`LARGURAS_SANTUARIO`).

## 6. Pikachu (só plano)

Arte de terceiros: guia, folha e sprite ficam fora do repo. Os guias sairiam pelo mesmo programa (sprite oficial dele, 8 px por px), com
um rig próprio: perna curta, duas posturas. Cinco folhas, depois do corvo e com o plano aprovado:

1. corrida, fases 1 a 4 (mãos tocam, encolhe, impulso, no ar)
2. corrida, fases 5 a 8 (a outra mão na frente: hoje é sempre a mesma)
3. de pé → quatro patas (2), quatro patas → de pé (2)
4. giro nas quatro patas (30°, 60°, de frente, de frente de pé)
5. sentar (2) e deitar (2)

O risco maior é a folha 3: as duas posturas têm alturas muito diferentes. Vale o manequim, com a cabeça oficial colada.

**Revisto em 2026-12-04, pela régua nova (nada gerado).** Vagas e escala conferidas em imagem: nada a mudar (84 px em pé,
1:1 como a gata e ela). O que ainda falha na régua: o andar desliza (4 quadros, sem `avanco`), as trocas de pose e o giro são
dissolve, e andando nada mexe. Rabo, orelha, pelo e piscar saem sem arte nova pela `vida` (folha à parte, fora do repo). Ordem
proposta: 1 e 2 juntas (o andar dele aparece em toda chegada e saída), 4 (ele vira ao parar em toda chegada), 3, 5. Antes da
primeira geração faltam o rig dele no programa dos guias e as decisões do Pedro (tamanho, corrida ou trote, velocidade).
A gata desconfiada passou a usar os desenhos da própria folha (levantar, sentar) e um arrepio feito dos quadros dela:
`meta.magi.desconfiar` na folha extra (`condessa_pontos._folha_gato`).

## A vida da folha (2026-12-03)

> **2026-12-03, depois:** só a folha da gata, com a vida, é a que vale. A do lobo será redesenhada: até lá ele fica com a folha de 4
> quadros e anda pelo passeio de antes. O código da `Marcha` para o lobo já está pronto para a folha nova.

O Pedro achou o corpo travado ao andar: sem rabo, orelha, pelo nem piscada. `pet_vivo.Vida` mexe nisso por código
sobre os quadros que já existem, só com px inteiros, e não toca nas patas, no x nem no ritmo. Ela só existe se a folha trouxer
`meta.magi.vida`; sem isso o pet fica como era (`Parado`: respirar e piscar nas poses de 1 quadro).

- `pecas`: `{canal, caixa [x0, y0, x1, y1], linhas (1: as linhas andam na horizontal; 0: as colunas, na vertical), amp (px),
  de (1: a base parada é a última linha ou coluna), fase}`. Canais: `rabo`, `orelha`, `pelo`, `vento`, `passo` (ombro e anca),
  `cabeca`, `respiro`, `pendulo`. Rabo com `amp` negativa só levanta (o que está no chão).
- `quadros`: por quadro, `"peça dx dy,..."` (a caixa anda com a cabeça ou o rabo daquele desenho).
- `olhos` (opcional): `"dx dy"` (cola a `palpebra`), `"auto"`, `"fechado"` ou `""`.
- Andando, a onda (8 passos) é presa ao quadro do ciclo; parado, 1 passo a cada 0,4 s. A piscada é de 3 a 6 s; nos pets sem `vida`, segue de 3 a 7 s (`Parado`).
- O quadro precisa de margem para o que mexe. Folha nova (o corvo, por exemplo) pode trazer a sua; o gerador da do lobo, da gata e
  do Pikachu fica com a arte, fora do repositório.

## 7. Decisões para ele (a recomendação vem primeiro)

- **G1. A segunda metade do giro:** (a) desenhos próprios nos dois (2 folhas a mais); (b) os 3/4 virados, já na primeira versão.
- **G2. Velocidade do lobo:** (a) 100 ms por fase, como a P/36; (b) 80 ms.
- **G3. O corvo chega e sai voando:** (a) sim; (b) chega andando e só voa entre pontos (precisa de arte de andar).
- **G4. A presilha da gata ao andar para a direita:** (a) deixar como hoje; (b) corrigir com a cabeça colada.

## 8. Não verificado

- Nenhuma folha nova foi gerada. A qualidade dos giros, do deitar e das asas é aposta: o método provado é pintar pernas sobre o corpo
  real. No giro, no deitar e no voo, o corpo também é manequim.
- Os tempos, a altura do arco e a velocidade do voo são proposta, sem prévia em cena.
- Os arquivos do HUD foram lidos, e nada foi rodado com as folhas novas.

## 9. Como ficou no código (lobo e gata)

A folha que traz `<pre>-em-pe`, `-partir`, `-andar`, `-parar` e `-virar`, com `meta.magi.avanco` para o partir, o andar e o parar, anda
pela `Marcha`. Faltando um deles, vale o passeio da onda 0, sem mudança (o Pikachu está aí).

- **Partir** acaba na fase 8 (já dentro da tag) e o ciclo entra na 1. **Parar** começa na fase 1 e acaba em pé. O x só anda na troca de
  quadro, também nessas duas tags. O `meta.magi.eixo` é a distância do `ref` ao meio do corpo: o giro e o espelho são em volta dele.
- **Passos esticados:** o caminho é partir + n voltas + parar, e os passos esticam para acabar no ponto. Quem entra pela borda começa até
  uma volta antes dela, escondido, e não estica nada; quem sai por ela também não.
- **Alvo perto:** a menos de uma volta, quem só segue a Condessa fica onde está; a licença vai assim mesmo, com passos curtos.
- **Sentar e deitar** do lobo são as tags `lb-sentar` e `lb-deitar` (a volta é ao contrário). Quem está sentado levanta antes de partir.
  Parado, sentado, deitado e dormindo usam o mesmo corpo dos desenhos do meio. Os da gata são `gato-sentar`, `-levantar`, `-deitar` e
  `-erguer`, com dois desenhos próprios no meio.
  Do deitado ao sono é a tag `lb-adormecer`, pelo mesmo caminho. O tiro que está em `meta.magi.desenhados` (`lb-uivar`) não leva dissolve.
- `LARGURAS_SANTUARIO["lobo"]` segue em 30 à esquerda: é a da folha instalada. A folha de 8 fases do lobo pedia 39 (deitado), e o lobo
  vai ser redesenhado.

## 10. Como ficou no código (corvo)

A folha que traz `cv-virar`, `cv-decolar`, `cv-bater`, `cv-planar`, `cv-planar-pisca` e `cv-pousar` (e o `meta.magi.eixo`) voa. Faltando um
deles, o corvo segue nos pulinhos do `cv-andar`, sem mudança.

- **V1** ficou em `corvo_voo.py`, e não em `pet_vivo.py`. O voo é planejado inteiro na partida, em trechos que tocam até o fim, e a curva
  dura exatamente a soma deles. O y e o giro estão em `pets_witcher.Corvo`; no `pikachu.py` entrou só o gancho `_ler_folha`.
- **V3** saiu sem conta no HUD: o `ref` é o chão embaixo dele também no ar, porque o desenho do voo já está ~45 px acima. O código soma
  só a altura da curva, que é 0 ao decolar e ao pousar.
- **Sobe e desce com a batida:** o desenho sobe 2 px, e não ~3. A folha soma mais 2 no `ref` (`meta.magi.sobe`): 4 px por batida.
- **Piscar:** parado, a cada 3 a 7 s (`Parado`), com o desenho do `cv-piscar`; no ar, uma vez por voo, no primeiro planeio.
- **V5:** no ar ele fica na frente de todos (no palco antigo; no santuário, ver a seção 11).
- **V6, com uma exceção:** se o caminho seria quase reto para cima (x menor que metade do y), ele sai voando pela borda e volta por ela no
  outro andar, como os outros pets. Subir reto parecia um elevador.
- **V7:** no ar, `aqui()` é `None`; a licença olha só o pouso. Um alvo novo no meio do voo vale no fim do trecho, se estiver à frente
  (80 px da base ou mais); se não, ele pousa, vira e vai. A saída pelo medalhão segue a mesma regra.
- **V8** (sombra) não foi feita. O andar a pé até 24 px também não: sem desenho, ele fica onde está.

## 11. Os poleiros do corvo (2026-12-03)

Pedido do Pedro ao ver a 53: ele não fica no chão. Vale no santuário, com a folha que voa; a folha velha e o palco antigo seguem como eram.

- **Onde:** 15 pontos em `wired/corvo_poleiros.py`, um lugar só, em px QHD: 9 no corrimão de cima (um na peça de madeira), 5 no guarda-corpo
  de baixo e o topo do terminal. `hud/tools/corvo_poleiros_medir.py` mede a beira debaixo das patas no `ambiente.webp`; um teste usa a mesma conta.
- **Camada:** o `piso` dele é sempre `"baixo"`, e a regra é a de sempre: com ela embaixo ele fica (e voa) atrás dela; com ela em cima, na frente
  da grade e dela. No palco antigo vale a V5.
- **Quem sai da frente é ele:** na hora, se ela pede licença para um ponto em cima do poleiro ou se está na varanda; 4 s depois, se ela só parou
  ali. Passar na frente do de baixo não espanta. Com ela lá em cima, do corrimão só valem 980 e 1060, e ele não cruza a frente do rosto dela.
  Ele não ocupa vaga no chão e nunca segura a saída dela.
- **Troca:** 45 a 120 s em cada um, por sorteio do grupo e depois do poleiro, sem repetir os dois últimos, sem subir reto e sem ficar atrás do
  balão (o maior que ele pode ser, com ela falando ou não).
- **Parado:** além de respirar e piscar, a cada 9 a 24 s ele olha para nós (`cv-olhar`) ou arruma a pena das costas (`cv-arrumar`). São colagens
  da arte aprovada, em tags opcionais da folha.

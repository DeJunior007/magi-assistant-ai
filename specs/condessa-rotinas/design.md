# Design — Rotinas da Condessa

Implementa [requirements.md](requirements.md) com as decisões de [APROVACAO-2026-12-02.md](APROVACAO-2026-12-02.md),
que vale sobre este arquivo onde divergir.
Coordenadas em **px QHD** (2560×1440), salvo indicação. As linhas citadas são as do commit `a8f2c32`.
"Medido" quer dizer conferido para este SDD; "estimado" é conta.

## 1. Como é hoje

| peça | onde | o que faz |
|---|---|---|
| ritmo | `hud/wired/diretor.py:124` | `ROTINA_S = (180, 420)`, contado do **fim** da anterior (`_fim_rotina`, `:682`) |
| pesos | `diretor.py:132` | `ROTINAS_DIA`: pc 3, parapeito 2, pétala 2, chá 2, onigiri 1 |
| sorteio | `diretor.py:517` | `_escolher_rotina`: noite, voltar, filtros de hora e de alcance, sem repetir a última |
| PC | `diretor.py:577` | `_rotina_pc`: vai, vira de costas, 1–3× (digita 20–60 s, para 3–8 s), desvira, volta para casa |
| passos | `diretor.py:616` | `_passo_rotina`: `("ir", ponto)`, `("t", tag, loop)`, `("ficar", faixa, extras[, "dia"])` |
| interrupção | `diretor.py:325`, `:507` | `_tick_rotinas` cancela e pede `("loop", "idle")`; o ator encadeia as transições |
| corte com pressa | `condessa_ator.py:671`, `sprites.py:144` | só corta uma transição num quadro idêntico ao do loop de destino |
| rotinas desligadas | `condessa_ator.py:133-136`, `:543` | `ROTINAS_COM_DISSOLVE` = parapeito, pétala, onigiri e chá, fora sem `MAGI_CONDESSA_PONTES=1` |
| rotina → ponto | `geometria.py:432` | `ROTINAS_SANTUARIO`: pc → `terminal`, chá e noite → `braseiro`, pétala → `varanda`… |
| pontos | `santuario_pontos.py:60` | `PONTOS`; `terminal` = 1690. Gata em `:72`, Pikachu em `geometria.py:460`, lobo e corvo em `:482` |
| vagas | `geometria.py:470`, `:491`, `:497`, `:501` | larguras, itens do chão, exceções e folga de 8 px; `_erros_vagas` em `:261` |
| quiosque | `santuario_pontos.py:87`, `:123` | caixa 1630–1745, pé em y 984; vidro da tela 1651–1722 × 769–822 |
| pintura | `tela_santuario.py:411-442` | fundo (com o quiosque) → elementos "fundo"/"frente" → **ela** → elementos "cima" → molduras |

Três consequências:

- **Só o PC roda de dia.** Com as quatro desligadas sobra uma rotina, e a regra de não repetir só age com mais
  de uma (`diretor.py:545`). É por isso que ela parece sempre fazer a mesma coisa.
- **Quem tampa o quiosque é o ponto, não a pintura.** Ela é pintada depois do cenário. Em 1690, com 145 px de
  largura, cobre a tela e o teclado.
- **Interromper hoje pode demorar.** O `virar-dormindo` e o `cochilar` duram ≈ 5,5 s e o onigiri 6,6 s, sem
  corte no meio. As ações novas nascem com o limite da R5.

## 2. O lugar novo

### 2.1 O ponto `teclado`

Medido na arte do ambiente: o teclado fica em x 1622–1717 × y 834–860, com a borda da mesa em x ≈ 1612. A coluna
começa em 1643 e o pé em ≈ 1623. No grid (escala 2,69: ela tem 616 px ali e 229 no HUD), o quadrante 3 (sentada)
tem o centro dos pés a ≈ 50 px da coluna: x ≈ 1593, com a mão em ≈ (1670, 845).

**Ponto `teclado` = (1596, "baixo"), provisório.** O Pedro achou as folhas em pé "muito à esquerda", e o x **volta a
ser aberto**: outro agente monta opções da pose sentada no santuário e ele escolhe. Mudou o x, mudam junto o ponto,
as vagas do §2.3 e a largura medida. O ajuste fino (±8 px) é no `ref` do quadro.

`terminal` (1690) fica até a onda 1 terminar: sem a folha nova, a rotina `pc` de hoje continua (R14). Depois ele
sai, e a âncora "digitar" do contrato de peças (`santuario_pecas.py:273`, com `MAOS_PC` de
`santuario_pecas_medidas.py:36`) passa para o `teclado`.

### 2.2 Ordem de pintura

```
cenário (quiosque) → pets e assento "atras" → ela (corpo, mãos) → assento "frente" → braseiro, pétalas → molduras
```

- A mão sobre o teclado sai de graça: ela é pintada depois do quiosque. **Não é preciso recortar o quiosque.**
  Com o `santuario-pecas` nada muda: a peça 23 (`quiosque`) também fica atrás dela.
- A L2 pinta a tela na camada "frente" (antes dela). O brilho lilás não passa por cima do cabelo.
- Sentada, ela tem uma perna entre o banco e a coluna. Ela faz parte do corpo, então o tampo e os pés do assento ficam
  atrás; o **encosto de gato** (D1) vai no "frente", por cima do cabelo e das peças de costas dos acessórios.
- A caneca no PC: na mão, faz parte do quadro. Pousada na mesa, é um elemento pequeno que surge com a magia
  antes da ação e some depois dela.

### 2.3 Vagas (medido com `Geometria.validar()`)

**Contas para x = 1596; refazer quando o Pedro escolher o x.** Larguras usadas: ela no `teclado` (80, 70). Os números finais saem das folhas, pelo
`santuario_condessa_check.py --vagas`.

| ponto | ela | gata | Pikachu | lobo | corvo | resultado |
|---|---|---|---|---|---|---|
| `teclado`, com os pets de hoje | 1596 | 1560 | 1450 | 1430 | 1050 | **falha**: ela × gata, a faixa dela cobre a da gata inteira |
| `teclado` (D8) | 1596 | **1791** | 1450 | 1430 | 1050 | ok |
| `varrer` (onda 2) | 1470 | 1582 | 1290 | 1262 | 1050 | ok |
| `regar-baixo` (onda 2) | 980 | 1268 | 1341 | 1341 | 1500 | ok |
| `lanterna-meio` (onda 2) | 1553 | 1444 | 1315 | 1290 | 1050 | ok |
| `carinho` (onda 2) | 1500 | 1562 | 1315 | 1270 | 1050 | só ela × gata, que é de propósito |

Pontos só com x diferente: `ator.lugar` (`condessa_ator.py:581`) acha o ponto pelo x, e dois iguais no mesmo
piso se confundem. Por isso a vassoura é em 1470, e não na casa (1450).

### 2.4 Conflitos

| conflito | por quê | solução |
|---|---|---|
| **a gata parada onde ela chega** | da casa, a gata está em 1562 (1524–1597) e ela para em 1596. A gata só se muda quando está a > 293 px por 45 s (`GATA_LONGE`, `condessa_pontos.py:79`, `:739`): ficaria embaixo dela | regra nova "dar licença": **antes** de ela partir, o pet cuja faixa cai na dela levanta e vai para a vaga do ponto. Vale para gata, Pikachu e lobo; as exceções declaradas (o carinho) ficam de fora |
| a gata é mais lenta | 60 px/s: 1562 → 1791 leva ≈ 4,5 s com o levantar; a Condessa chega em 2–3 s | passo `("licenca", ponto)`: ela espera em casa até a gata passar, no máximo 8 s; SE não der, sorteia outra ação |
| a gata só sabe sair pela borda | `Gata._mover` (`condessa_pontos.py:673`) anda até a borda esquerda ou entra por ela; não há passeio de um x a outro no mesmo piso | a licença usa `andar` e `andar-d`, que já existem, com destino qualquer (cruza na frente do quiosque) |
| vaivém da gata a cada visita | pelo `GATA_LONGE`, 45 s depois de a Condessa voltar para casa a gata voltaria (341 px) | em 1791 ela **fica**, e só volta para 1562 com a Condessa há ≥ 5 min em casa, ou para o carinho |
| exceção ela × gata no carinho | `_erros_vagas` só aceita exceção com **item** do chão (`geometria.py:285`) | aceitar também um pet no par |
| Pikachu a reboque | ele segue após 4 s parada (`pikachu.py:52`): com ação a cada 1–3 min, andaria o tempo todo | só segue se a vaga de hoje conflitar ou se ela estiver lá há ≥ 20 s |
| vaso da esquerda × gata | no `parapeito` a gata senta em 890, na frente do vaso (906) | `regar-baixo` tem tabela própria: gata em 1268 |
| **vaso da direita (1805)** | regar exige ficar na frente do quiosque (≈ 1730) ou na escada | fora. Rega só o `baixo-esq` e o `cima-meio` |
| chá, leitura e portátil | os três usam `braseiro` (1308), sentada | mesma pose e mesma vaga; nunca dois seguidos |
| sentar no andar de cima | o chão não aparece; sentada ela some atrás do guarda-corpo | nenhuma ação sentada lá em cima |
| escada | cada ida e volta leva ≈ 20 s (estimado) e os pets vão junto | no máximo uma ação de cima a cada 10 min |
| **cochilo da tarde** | `condessa_estado` sorteia cochilos (13h–18h), a placa vira DORMINDO e ela segue digitando | R7: a ação acaba no próximo repouso |
| lanternas | acendem entre 18h15 e 19h15 (L1 do `santuario-vivo`, não feita) e ela dorme às 20h | janela 18h15–19h15; depende da L1 |
| pétalas varridas | pousam por sorteio, fora das vagas ocupadas (P1, feita) | a vassoura só dissolve as que já estão na faixa dela |

**A noite:** ela dorme das 20h às 6h (`condessa_estado.NOITE`). Com jogo aberto, acorda às vezes (§3.8). Sem jogo,
quem olha à noite vê a fogueira, como hoje.

## 3. O motor

### 3.1 Módulos

```
hud/wired/rotinas_vida.py      sem Qt  catálogo de ações e sorteio; devolve listas de passos
hud/wired/assento.py           Qt      o banco: arte, magia curta, camadas atrás e frente
hud/wired/diretor.py                   liga o catálogo em _escolher_rotina; passos ("assento", bool) e ("licenca", ponto); ritmo
hud/wired/condessa_ator.py             TEMAS + regras dos temas novos; atividade_pc; pedido "assento"
hud/wired/geometria.py, santuario_pontos.py   ponto teclado (e os da onda 2)
hud/wired/condessa_pontos.py, pikachu.py, pets_witcher.py   "dar licença"
hud/images/condessa/pcsentada/         as folhas da onda 1
hud/tools/rotinas_check.py             prévias: GIF por ação no quarto, contato, tempos de saída
```

### 3.2 Ação

```python
@dataclass(frozen=True)
class Acao:
    nome: str            # "teclar", "cafe"…
    peso: Callable       # (humor, hora) → peso (D7)
    passos: Callable     # (rng) → passos que saem do repouso e voltam a ele
```

Uma visita ao PC é: `ir teclado` → virar de costas → a cadeira surge → sentar → 2 a 4 ações sem repetir, com repouso
entre elas → levantar → a cadeira some → `ir casa`. Só há uma pose, então não há sorteio de pose. A primeira é sempre `teclar`. Cada começo de ação reinicia o relógio de 60–180 s (R1); se a ação for mais
curta, ela espera no repouso sentada, respirando e olhando a tela.

No santuário vale `RITMO_S` (60, 180), contado do **começo**; a tela `"pixel"` fica com `ROTINA_S` (R15). Depois de uma conversa, `VOLTAR_S` (20–45 s) continua. Os
gestos ociosos (`GESTO_ROTINAS_S`) só saem em casa.

**Digitar (I3)** não tem loop longo: `teclar` é uma lista de rajadas sorteadas, em que cada rajada é um número de
voltas de um loop de 4 desenhos de mão (mão 1, mão 2, as duas embaixo, as duas em cima), com pausas no repouso e
o Enter no fim.

### 3.3 Entrar e sair (nada seco)

Ela chega andando para a direita e o `parar~` termina no idle de frente. Daí:

```
idle 7 → frente, olhos fechados → [espelho] virada fechada → virada → perfil → 3/4 DE COSTAS
3/4 de costas → a cadeira surge (2–3 s) → sentar → REPOUSO SENTADA
```

São os quadros do `virar-costas` (`costas2`, 0 a 7) **espelhados**, com a troca de lado atrás dos olhos fechados,
como o `comecar~` (`condessa_ator.py:248-263`). Não pedem arte nova. A saída é o `desvirar-costas` espelhado. O
espelho troca presilha e brinco de lado (D4).

O perfil e o 3/4 de costas são só **passagem**, com ela em pé. Para os encaixes serem exatos, o tronco e o cabelo saem
do `tres_quartos()` de `costas2_desenho.py` (fora do repo). **Das folhas vêm braços, mãos e pernas sentadas**,
limpos e colados como peças rígidas. É a lição dos acessórios: o corpo dela nas folhas sai distorcido.

### 3.4 Interrupção

O caminho é o de hoje (`_tick_rotinas` → `("loop", "idle")`), com estas regras:

- **gesto inteiro, sem dividir em entrada + loop + saída:** com pressa, a transição com `Regra.corre` corre (nenhum
  quadro passa de 40 ms nas ações, 50 ms ao sentar e levantar) e a ação se desfaz pelo lado mais curto, quadro a
  quadro. Nada é pulado. O diretor não espera o `ocupado` para pedir a saída no PC;
- tags da folha: `entrar` (idle → `em-pe`), `em-pe` (loop), `sentar`, `sentada` (loop), `levantar`, `sair` e as ações
  `teclar`, `enter`, `ler`, `queixo`, `cocar`, `comemorar`, `bufar`, `espreguicar`, `cafe` (saem da `sentada` e voltam).
  `meta.magi.assento_dx` = do ponto ao centro do tampo;
- pior caso medido, em todos os quadros, com o tamanho do roteiro da arte e duração média por quadro: 2,99 s (no começo
  do `sentar`), 2,89 s em `teclar` e 2,79 s em `cafe`. Tag mais longa que isso estoura a R6;
- o banco e a caneca se desfazem sozinhos quando ela deixa a pose, sem atrasar a fala;
- a fala já espera ela chegar à frente (a boca só existe de frente e virada).

### 3.5 O assento (I5)

```
hud/images/condessa/assentos/padrao/{assento.json, atras.png[, frente.png]}   só desenho original
$MAGI_ACESSORIOS_DIR/<id>/assento/{…}                                          por jogo, fora do repo
```

`assento.json`: `pivo` (centro do tampo), `altura` e `apoio_dos_pes`. **Contrato:** tampo a **65 px** do chão e
≈ 59 px de largura (medido no quadrante 3). Todo assento é desenhado para essa altura, e assim as folhas dela
servem a todos. O assento não pode estar no quadro do corpo: o recolor trocaria a madeira e o couro, que têm tons da
pele e da bota. A magia é a `acessorio_magia`, com a
entrada de 2 a 3 s e o "tcham" (D2); o encosto surge junto, antes de ela sentar, e some depois de ela levantar.

**Troca embaixo dela (R9, 2026-12-03).** Com o assento inteiro e pedido (ela sentada ou de pé ao lado), a troca
não passa pelo vazio: em 1,9 s o velho pisca branco (0,4 s) e, de 0,3 a 1,7 s, cada pixel dele que sai dá lugar ao
do novo, no mesmo pontilhado Bayer alinhado no pivo (que cai no mesmo ponto da tela em todo assento); o contorno
do novo, a estrela no tampo e as faíscas acompanham, e no fim vem o "tcham" (0,7 s). Total 2,6 s. Ela pode sentar
no meio da troca. Uma troca nova no meio espera esta acabar e vem logo depois. A sombra (luz em GPU) passa do velho
para o novo na metade. Com o assento ainda surgindo ou sumindo, vale o de antes: volta a zero e o novo surge.

### 3.6 Tela do quiosque (L2 do `santuario-vivo`)

O design de lá lê `ator.rotina == "pc"`, mas `rotina` só existe no `diretor` (`diretor.py:305`), e "estar na
rotina" inclui o tempo andando. O ator passa a expor:

```python
atividade_pc: str | None   # None, "repouso", "teclando", "enter", "lendo", "comemora", "bufa"
```

Vem da tag em curso, então a tela e a mão batem no mesmo quadro. A L2 fica em `santuario_luzes`, com esta troca e
as reações da I4. A L2 pode ser feita antes: com a folha antiga, `costas2:digitando` → `"teclando"`.

### 3.7 Acessórios, visuais e máscaras

- **Âncora** (`hud/tools/condessa_ancora.py`: `TEMAS`, `VISTAS`, `MOLDES` e `PERMITIDAS`): entram os temas novos, a vista `costas34` (D9)
  com molde próprio e as tags novas. Hoje o 3/4 de costas é gravado
  como `costas` em escala 1,1, por quadro-chave: servia para 80 ms, não para minutos.
- **Reserva** (`acessorio_camada.py:64`): `RESERVA` ganha `costas34 → costas`. Sem nenhuma das duas, some com o
  pontilhado (R10). Hoje a peça sem vista some **seca**; a correção vale também para a vista `costas` de hoje.
- **Arte instalada hoje** (medido): `pokemon` tem costas; `lego` e `witcher` não. RDR2 e Sonserina estão em
  acabamento (`condessa-acessorios/ESTADO-2026-11-30.md`). O medalhão de costas não aparece, e está certo.
- **Braços** (`hud/tools/condessa_frente.py`): no PC nada novo, porque em 3/4 de costas o braço não cruza o
  peito. Na onda 2: livro, caderno, portátil e vassoura.
- **Recolor** (`hud/wired/visual_recolor.py`): por cor e por componente. As folhas novas têm de chegar na paleta
  exata da oficial, para não criar mais exceções por quadro em `condessa_temas.py` (`corrigir_cores`, sendo
  mexido agora por outro agente). Casos a olhar: mão fechada, caneca (cor fora das famílias dela) e mecha solta.
- **Pochita / Pokébola** (`visual_pokebola.py`): não aparece sentada de costas; só na passagem pelo perfil, cujos
  quadros já existem.

### 3.8 A noite com jogo aberto (R3)

- **Quem decide:** `rotinas_vida.Vigilia` (sem Qt; rng e relógio injetados), dentro do diretor. Conta 25–45 min de
  sono com jogo aberto, acorda, sorteia a duração (4–8 min) e uma ou duas ações, e manda dormir.
- **Acordar e dormir** são a saída e a entrada da `_rotina_noite`: `noite_dormir` fica falso na vigília. O
  `fogueira:acordar` já tem o espreguiçar, e por isso **com jogo aberto ela dorme sentada**. Se o jogo abrir com ela
  deitada, ela se ergue e boceja em pé. A volta usa a rotina da noite: ela senta e fica acordada junto do fogo até a hora sorteada (4–8 min).
- **Enquanto o catálogo é curto** (menos de três ações, só o PC ligado), entram duas ações de reserva com movimentos
  que já existem, `olhar` e `gesto`, para não repetir o PC. Na vigília a primeira ação é sempre de verdade.
- **Sinal de jogo:** `WiredUI.set_jogo` (o dos acessórios) → `acessorio_regra.jogos_do_estado`, com o `Debounce`
  deles (5 s para entrar, 2,5 s para sair). O diretor só lê `diretor.jogo()`.
- **Estado comum:** na vigília o `condessa_estado` publica `acordada`; o overlay e o Modo Discreto acompanham.
- **Placa:** com o estado em sono e ela ainda acordada no palco (digitando, andando, sentando), a tela recebe
  `acordada`. DORMINDO só com o loop de sono.
- **Jogo fechado** ou **6h** com ela acordada: no primeiro caso a ação acaba no repouso e ela volta; no segundo, o dia
  começa.

## 4. Arte e quadros

### 4.1 Onda 1: 12 poses de origem em 3 folhas 2×2 (2K), geradas e aprovadas

Só a pose sentada (D3). As folhas em pé e de perfil (`V/10` a `V/15`) foram reprovadas e não entram.

| folha | as quatro células | vira |
|---|---|---|
| `V/16` | mão no teclado · a outra mão adiantada · Enter (braço alto) · erguida do banco | repouso, teclar, Enter, sentar e levantar |
| `V/17` | mão no queixo · punho no alto · braços a meio · espreguiça, braços no alto | ler e pensar, comemorar, espreguiçar |
| `V/18` | gole · caneca na mesa · bufa, ombros caídos · coça a cabeça | café, bufar, coçar |

- O banco de madeira das folhas é só o apoio do contrato: é apagado na limpeza, e o assento é peça à parte (§3.5).
- **Não há célula "inclinada para a tela"**: ler é o repouso mais a mão no queixo, com a cabeça deslocada em peça
  rígida. Se não ler bem no GIF, falta uma célula.
- Sentar e levantar têm **uma** célula de meio ("erguida do banco"). Se o passo do 3/4 em pé até ela saltar, falta outra.

Quadros estimados (total / distintos), pela média das folhas de hoje:

| parte | `pcsentada` |
|---|---|
| entrar e sair (sentar, levantar) | 22/13 |
| repouso (3 s, respira) | 8/7 |
| teclar (começar, loop, parar) | 26/11 |
| Enter | 8/4 |
| ler | 18/10 |
| mão no queixo | 18/9 |
| coçar a cabeça | 16/9 |
| comemorar | 16/10 |
| bufar | 14/8 |
| espreguiçar | 22/12 |
| café | 28/15 |
| **total** | **196 / 108** |

### 4.2 Onda 2: 20 poses de origem em 5 folhas

| folha | o que é | quadros (total / distintos) |
|---|---|---|
| G1 | sentada: livro · vira a página · caderno · riscando | ler 44/20, desenhar 36/18 |
| G2 | sentada: portátil · aperta · vibra · frustrada | 44/20 |
| G3 | varrer 1 · 2 · 3 · apoiada na vassoura | 36/20 |
| G4 | regador · regando · ergue o acendedor · acende | regar 26/15, lanterna 24/14 |
| G5 | agacha · mão na gata · joga a bolinha · pega a bolinha | carinho 40/22, bolinha 34/20 |

**Onda 2: ≈ 284 quadros, ≈ 149 distintos.** G1 e G2 usam a `fogueira:sentada`, o `sentar` e o `levantar` que já
existem (corpo e transição prontos). G3 a G5 partem da `idle-virada`, com ponte desenhada e não dissolve. Objetos
(livro, portátil, vassoura, regador, acendedor, bolinha) são originais e surgem com a magia curta.

### 4.3 Custo

Medido hoje: 1635 quadros montados, **814 distintos**, 9,9 MB comprimidos na memória (≈ 12,2 KB cada), carga em
1,7 s (≈ 2,1 ms por distinto) e ≈ 3,4 KB por distinto nas PNGs das folhas.

| | distintos | memória | carga do HUD | repo (PNG) |
|---|---|---|---|---|
| hoje | 814 | 9,9 MB | 1,7 s | ≈ 2,5 MB |
| + onda 1 | ≈ 108 | + 1,3 MB | + 0,2 s | + 0,4 MB |
| + onda 2 | ≈ 149 | + 1,8 MB | + 0,3 s | + 0,5 MB |
| **as duas** | **≈ 1070** | **≈ 13 MB** | **≈ 2,2 s** | **≈ 3,4 MB** |

- **Quadros decodificados:** o teto continua `CACHE_QUADROS` = 48 (≈ 8 MB). Uma ação usa até 20 distintos.
- **Pintura:** teclar repinta ≈ 10×/s, só o retângulo dela, como o `digitando` de hoje. No repouso, ≈ 3×/s.
- **Recolor:** ≈ 29 ms no primeiro uso de um quadro, com cache de 48. Ação longa não pode alternar mais de 48
  distintos, senão recalcula a cada volta.
- **Tempo:** cada visita ao PC dura 3–6 min, e a ida da casa ao teclado (146 px até 1596) ≈ 2–3 s.

## 5. Fluxo da arte (cada folha)

1. Prompt com a referência oficial dela (a pose do corpo certo), o recorte do quarto (R-ARTE) e o quadrante do
   grid aprovado. "Another 2×2 sheet of this SAME character" na mesma conversa.
2. Folha em `V/`, com o sprite oficial ao lado na mesma escala. **O Pedro aprova** (um assunto por pergunta).
3. Limpeza: medir a grade, reduzir sem reamostrar depois, paleta da oficial por material e rosto refeito na
   resolução real (`BRIEF-ONDA2.md`).
4. Montagem em peças rígidas sobre o corpo oficial, roteiro em múltiplos de 40 ms, sobra de movimento no cabelo.
5. `condessa_temas.py` → `condessa_ancora.py` → `condessa_frente.py` → contato com todos os visuais.
6. GIF no quarto, 3×. **O Pedro aprova** antes de ligar.

## 6. Testes

- **Sem Qt:** 8 h de dia com rng fixo: intervalos da R1, nenhuma repetição (R2); noites com e sem jogo (R3); fim no
  cochilo (R7), sorteio que encolhe sem folha ou sem pet (R13, R14).
- **Encaixe:** cada ação começa e termina no quadro do repouso, pixel a pixel.
- **Interrupção:** em cada quadro de cada ação, um pedido de fala leva ao idle em ≤ 3,0 s (R6).
- **Geometria:** `SANTUARIO.validar() == []`; um ator simulado nunca para com um pet dentro da faixa dele.
- **Mão no teclado:** o pixel de pele mais à direita dos quadros de teclar cai na caixa da R4.
- **Assento:** nenhum pixel dele muda com o visual ligado; a troca de jogo com ela sentada é embaixo dela, sem
  buraco no tampo em nenhum quadro, e ela não levanta (R9).
- **Folhas:** toda cor está na paleta da oficial ou na lista de objetos; todo quadro tem âncora ou motivo.

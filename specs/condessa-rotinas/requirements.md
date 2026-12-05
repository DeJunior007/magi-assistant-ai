# Requisitos — Rotinas da Condessa: a vida dela enquanto o Pedro joga

> **Status (2026-12-02): aprovado pelo Pedro** ([APROVACAO-2026-12-02.md](APROVACAO-2026-12-02.md)). Abertas
> o x dela no PC (R4), a D10, a D11, a D12 e a ordem da onda 2 (antes da onda 2) e a I4 (com o GIF dela no PC).
>
> Arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md). `V/` =
> `~/Documentos/condessa-pet/pixel-art/aprovacao/vida/` (fora do repo).

## Pedido

Pedro, 2026-12-02: "prioridade é ela de costas fazendo coisas no pc, como vê não tem nada a ver essa animação
dela, então precisamos de gama maior de ações para ela fazer enquanto eu jogo, que não dependem de minha
interação e sim dão vida a ela".

## Problema

- **No PC ela tampa o PC.** O ponto `terminal` é x 1690, o meio do quiosque (1630–1745). De costas retas, ela
  cobre a tela e o teclado, e as mãos aparecem no ar, uma de cada lado do cabelo.
- **O PC é a única rotina de dia.** O código conhece cinco (PC, parapeito, pétala, onigiri e chá), mas as
  outras quatro entram por dissolve e estão desligadas desde novembro (`MAGI_CONDESSA_PONTES`). Na prática ela
  fica parada em casa e, a cada 3–7 min, vai digitar do mesmo jeito.
- **Digitar é um loop só:** 1,44 s repetido por 20–60 s. Ela não lê, não erra, não comemora e não descansa.

## Objetivo

Quem olha o monitor no meio do jogo vê a Condessa **ocupada com a vida dela**: trabalha sentada no
quiosque, e depois lê, joga, cuida do santuário e brinca com os pets. Nada disso espera o Pedro.

## Critérios de sucesso

1. Em 30 min de dia sem conversa, começam de 10 a 30 ações, e nunca a mesma duas vezes seguidas.
2. Sentada no PC, a tela do quiosque fica à vista e as mãos caem nas teclas. Conferido em prévia 3×.
3. Nenhuma troca de pose é seca: todo par de quadros vizinhos vem de uma tag desenhada ou de uma transição.
4. Uma fala ou mudança de estado a traz de frente em até **3,0 s**, de qualquer ação nova.
5. Com cada acessório e cada visual instalado, as poses novas continuam certas (contato aprovado pelo Pedro).
6. O HUD parado continua com CPU ≤ 2% de um núcleo.

## Decidido (Pedro, 2026-12-02)

- **No PC, só a pose sentada**, 3/4 de costas, à esquerda do quiosque (quadrante 3 de `V/01-pc-poses.jpg`, folhas
  `V/16` a `V/18`). Vendo as folhas, o Pedro reprovou a pose em pé ("tão muito à esquerda") e a de perfil ("cancela
  isso"): "só vale a pena manter essa". Isso substitui "1, 3 e 4 variando"; `V/10` a `V/15` são só registro.
- **Posição (aberta):** nem torta nem afastada demais do quiosque, com a mão em cima do teclado.
- **O banco** é "algo que ela usaria" e muda por jogo, como os acessórios: a cadeira de gato (D1).
- **Ações no PC:** digitar de verdade (rajadas, pausa, Enter); ler e pensar (inclina, mão no queixo, coça a
  cabeça); comemorar ou bufar; espreguiçar e café. **Todas
  na pose sentada.**
- **Fora do PC:** ler e desenhar; jogar num portátil; cuidar do santuário (varrer pétalas, regar vasos, acender
  lanternas); brincar com os pets (carinho na gata; bolinha para o Pikachu, se ele estiver no palco).
- **Ritmo:** uma ação nova a cada 1 a 3 min de dia.
- **Noite: "só acorda às vezes".** Ela dorme às 20h na fogueira. Com um **jogo aberto**, a cada 25–45 min acorda por
  4–8 min, espreguiça, faz uma ou duas ações e volta a dormir. Sem jogo, a noite é a de hoje.
- **Pets mais fluidos:** baixa prioridade, em [`condessa-pets`](../condessa-pets/README.md).

## Regras permanentes

- Mudança visual sempre animada, nada seco (inclusive banco, caneca, livro e vassoura).
- Toda ação tem entrada, meio e saída pelos repousos. A interrupção sai com segurança.
- Arte do AI Studio em folhas 2×2 de 2K, com a **referência oficial dela** anexada. O Pedro aprova a folha
  antes da arte final.
- Consistência com o sprite oficial: mesma escala, mesma paleta, pixel 1:1.
- Arte de terceiros (assento de jogo com marca) fora do repo, em `~/.local/share/magi/`. O repo é público e
  não leva dado pessoal.
- Folha nova passa por `condessa_ancora.py`, `condessa_frente.py` e `visual_recolor.py` antes de ser ligada.

## Ideias para aprovar (I*)

- **I1 — O lugar certo no quiosque.** Ela senta à esquerda dele (hoje para em 1690, na frente), com a mão no
  teclado e a tela livre. O x está **em aberto**: 1596 é só o provisório e pode ser esquerdo demais; o Pedro escolhe
  no santuário.
- **I2 — Uma visita, sentada.** Ela chega, a cadeira surge, ela senta, faz 2 a 4 ações sem repetir, levanta e a
  cadeira some.
- **I3 — Digitar de verdade.** Rajadas de 2–6 s, pausas de 1–4 s olhando a tela e um Enter com o braço subindo
  no fim. Às vezes ela para, apaga e recomeça. Os tempos são sorteados; os desenhos são poucos.
- **I4 — A tela acompanha** (*em aberto: perguntar com o GIF dela no PC*). Rajada: linhas sobem. Enter: pisca. Comemorar: o gato sorri. Bufar: a tela
  falha. É a L2 do `santuario-vivo`, agora visível porque ela não tampa mais a tela.
- **I5 — O banco como peça.** O assento é uma imagem separada do corpo (atrás e, se tiver encosto, na frente).
  Trocar de jogo troca só o assento. O padrão (D1) tem encosto, então usa as duas camadas.
- **I6 — Rotinas paradas de volta.** Ligar as quatro que já têm arte, depois da prévia (D6).
- **I7 — Sentada com algo na mão (onda 2).** Livro, caderno ou portátil, na `fogueira:sentada` que já existe,
  ao lado do braseiro apagado.
- **I8 — Dona do santuário (onda 2).** Varre as pétalas que pousaram, rega o vaso da esquerda e um vaso de cima,
  e ergue o acendedor até a lanterna ao anoitecer.
- **I9 — Com os pets (onda 2).** Agacha e faz carinho na gata, que não precisa sair do lugar. Joga uma bolinha
  para o Pikachu, que usa o pulo que já tem.

## Decisões (D*)

**Decididas (Pedro, 2026-12-02):**

- **D1 — Banco padrão:** a **cadeira gamer com encosto de gato** (quadrante 4 de `V/02-assentos-dela.jpg`). O
  encosto passa **na frente** do cabelo. Os seis assentos de jogo de `V/03-assentos-por-jogo.jpg` estão aprovados
  como desenho; a versão no ângulo do quarto e na altura do contrato volta para ele ver.
- **D2 — Como aparece:** com magia, animação de **2 a 3 s** e o "tcham"; some animado depois que ela levanta.
- **D3 — Ações no PC:** os quatro grupos, **só na pose sentada**: 12 poses de origem em 3 folhas (`V/16` a `V/18`,
  aprovadas).
- **D4 — Presilha e brinco virada para a direita:** à vista, espelhados.
- **D5 — Visita ao PC:** 2 a 4 ações, 3 a 6 min, sem repetir a última ação.
- **D6 — Rotinas desligadas:** as **quatro**, inclusive o onigiri, ligadas só **depois** de ele ver a prévia do
  dissolve.
- **D7 — Comemorar ou bufar:** sorteio pelo humor dela, sem depender do jogo do Pedro.
- **D8 — Gata com ela no PC:** 1791, à direita do quiosque, sem vaivém; sai antes de a Condessa chegar.
- **D9 — Acessório em 3/4 de costas** (técnica, não perguntada, reversível): vista nova `costas34`, com a peça de
  `costas` de reserva.

**Abertas, com a recomendação (perguntar antes da onda 2):**

- **D10 — O portátil.** **Recomendo um aparelho original** (roxo, com o gato na tampa), que pode ficar no repo.
  *Alternativa:* um console real, fora do repo.
- **D11 — Lanternas.** **Recomendo que o relógio mande**: cada lanterna acende no minuto dela; se a Condessa estiver
  livre, vai até lá e parece que foi ela. *Alternativa:* só acendem quando ela vai.
- **D12 — Bolinha do Pikachu.** **Recomendo bolinha genérica e o pulo que ele já tem**, sem arte nova dele.
  *Alternativa:* quadros novos dele pegando a bola, junto com a revisão dos pets.

## Requisitos (EARS)

- **R1 — Ritmo.** ENQUANTO for dia, ela estiver acordada e o núcleo parado, o diretor DEVE começar uma ação nova
  60–180 s depois do começo da anterior; SE a anterior ainda durar, ENTÃO logo que ela acabar.
- **R2 — Sem repetir.** O sorteio NÃO DEVE repetir a última ação, SE houver outra.
- **R3 — Noite.** ENQUANTO for hora de dormir e não houver jogo aberto, DEVE valer só a rotina da fogueira de hoje.
  - **R3.1 — Com jogo aberto:** depois de 25–45 min dormindo, ela DEVE acordar, espreguiçar-se, fazer uma ou duas
    ações e voltar a dormir na fogueira, 4–8 min depois de ter acordado.
  - **R3.2 — Jogo fechado com ela acordada:** ela DEVE acabar a ação no próximo repouso e voltar a dormir.
  - **R3.3 — Sinal:** "jogo aberto" DEVE ser o mesmo sinal dos acessórios (Steam, Minecraft ou emulador).
- **R4 — Lugar no PC.** Sentada no PC, a mão que digita DEVE cair no teclado (x 1622–1717, y 834–860 px QHD) e
  `QUIOSQUE_TELA` DEVE ficar ≥ 95% visível, fora os gestos de passagem. O x do ponto é o que o Pedro escolher.
- **R5 — Entrada, meio e saída.** Toda ação DEVE sair de um repouso e voltar a um repouso. Nenhum trecho sem
  ponto de corte DEVE passar de 1,2 s; gesto longo vira entrada + loop + saída.
- **R6 — Interrupção.** QUANDO vier fala, estado, expressão ou gesto pedido, ela DEVE soltar o objeto (animado),
  levantar e chegar ao idle de frente em ≤ 3,0 s.
- **R7 — Cochilo e anoitecer.** QUANDO o estado comum virar `cochilando` ou `dormindo`, a ação DEVE acabar no
  próximo repouso. A placa DEVE seguir o que ela faz no palco: nunca
  DORMINDO com ela acordada.
- **R8 — Assento.** O assento DEVE ser desenhado separado do corpo, sem passar pelo recolor, e aparecer e sumir
  com animação de 2–3 s (D2). SE o do jogo faltar, ENTÃO vale o padrão; SE o padrão faltar, ENTÃO
  a visita sai do sorteio e vale o PC de hoje (R14).
- **R9 — Troca embaixo dela.** QUANDO o assento mudar com ela sentada (troca de jogo e, no futuro, de tema), ela
  NÃO DEVE levantar: o velho DEVE sair e o novo entrar no mesmo lugar, ao mesmo tempo, animados e com o "tcham",
  em 2–3 s, sem nenhum quadro vazio embaixo dela (o Pedro, 2026-12-03; antes a troca esperava ela levantar).
- **R10 — Acessórios e visuais.** Todo quadro novo DEVE ter âncora (ou `null` justificado) e máscara de braços
  onde eles cruzam o peito. O recolor DEVE sair sem mancha. QUANDO um acessório não tiver peça na vista, ele
  DEVE sumir e voltar com transição (pontilhado de 160 ms), nunca seco.
- **R11 — Tela do quiosque.** O ator DEVE expor o que ela faz no PC (`atividade_pc`), para a L2 ler.
- **R12 — Vagas.** Todo ponto novo DEVE entrar na geometria com a gata, o Pikachu e os pets de jogo, e
  `SANTUARIO.validar()` DEVE dar `[]`. QUANDO ela for para um ponto em que um pet está, ele DEVE sair **antes** de ela
  chegar.
- **R13 — Pets disponíveis.** A ação com pet SÓ DEVE ser sorteada com ele no mesmo piso, parado na vaga e
  acordado. SE ele sair no meio, ENTÃO ela DEVE terminar pelo repouso.
- **R14 — Sem arte.** SE a folha de uma ação faltar, ENTÃO ela sai do sorteio. Sem nenhuma folha nova, o PC
  DEVE funcionar como hoje, no ponto antigo.
- **R15 — Palco antigo.** A tela `"pixel"` DEVE continuar com as rotinas e os pontos de hoje.

## Fora do escopo

- Eixo Z na locomoção (andar para o fundo ou para a frente).
- Reagir ao que acontece dentro do jogo do Pedro.
- Falas novas nas ações; carinho no colo (a arte `ayanami/` foi reprovada).
- Andar da gata e dos outros pets: `specs/condessa-pets`.

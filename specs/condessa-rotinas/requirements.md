# Requisitos — Rotinas da Condessa: a vida dela enquanto o Pedro joga

> **Status (2026-12-02): proposta, esperando a aprovação do Pedro.** As decisões dele já tomadas estão na
> seção "Decidido"; as D* estão abertas, com recomendação. Nada de código nem de arte final antes disso.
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

Quem olha o monitor no meio do jogo vê a Condessa **ocupada com a vida dela**: trabalha no quiosque de três
jeitos, e depois lê, joga, cuida do santuário e brinca com os pets. Nada disso espera o Pedro.

## Critérios de sucesso

1. Em 30 min de dia sem conversa, começam de 10 a 30 ações, e nunca a mesma duas vezes seguidas.
2. Em toda pose do PC a tela do quiosque fica à vista e as mãos caem nas teclas. Conferido em prévia 3×.
3. Nenhuma troca de pose é seca: todo par de quadros vizinhos vem de uma tag desenhada ou de uma transição.
4. Uma fala ou mudança de estado a traz de frente em até **3,0 s**, de qualquer ação nova.
5. Com cada acessório e cada visual instalado, as poses novas continuam certas (contato aprovado pelo Pedro).
6. O HUD parado continua com CPU ≤ 2% de um núcleo.

## Decidido (Pedro, 2026-12-02)

- **PC em três poses, variando.** Grid `V/01-pc-poses.jpg` aprovado **como direção**:
  - **(a)** em pé, 3/4 de costas, à esquerda do quiosque e virada para a tela (quadrante 1);
  - **(b)** sentada, 3/4 de costas (quadrante 3);
  - **(c)** em pé, de perfil para a direita (quadrante 4).
  - O quadrante 2 (costas retas) está fora.
- **Corrigir a posição:** nem torta nem afastada demais do quiosque, com a mão em cima do teclado.
- **O banco** é "algo que ela usaria" e muda por jogo, como os acessórios. Qual é ele: D1.
- **Ações no PC:** digitar de verdade (rajadas, pausa, Enter); ler e pensar (inclina, mão no queixo, coça a
  cabeça); comemorar ou bufar; espreguiçar e café.
- **Fora do PC:** ler e desenhar; jogar num portátil; cuidar do santuário (varrer pétalas, regar vasos, acender
  lanternas); brincar com os pets (carinho na gata; bolinha para o Pikachu, se ele estiver no palco).
- **Ritmo:** uma ação nova a cada 1 a 3 min de dia. De noite ela continua dormindo na fogueira.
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

- **I1 — O lugar certo no quiosque.** Ela para à esquerda, em **x ≈ 1596** (hoje 1690), com a mão no teclado e
  a tela livre. O corpo 3/4 de costas que já existe (espelhado) foi testado ali e encaixa.
- **I2 — Três poses, uma por visita.** Ela vai ao quiosque, sorteia a pose (sem repetir a última), faz 2 a 4
  ações e sai. Não troca de pose no meio da visita.
- **I3 — Digitar de verdade.** Rajadas de 2–6 s, pausas de 1–4 s olhando a tela e um Enter com o braço subindo
  no fim. Às vezes ela para, apaga e recomeça. Os tempos são sorteados; os desenhos são poucos.
- **I4 — A tela acompanha.** Rajada: linhas sobem. Enter: pisca. Comemorar: o gato sorri. Bufar: a tela
  falha. É a L2 do `santuario-vivo`, agora visível porque ela não tampa mais a tela.
- **I5 — O banco como peça.** O assento é uma imagem separada do corpo (atrás e, se tiver encosto, na frente).
  Trocar de jogo troca só o assento.
- **I6 — Rotinas paradas de volta.** Ligar as que já têm arte, para a onda 1 não ter só o PC (D6).
- **I7 — Sentada com algo na mão (onda 2).** Livro, caderno ou portátil, na `fogueira:sentada` que já existe,
  ao lado do braseiro apagado.
- **I8 — Dona do santuário (onda 2).** Varre as pétalas que pousaram, rega o vaso da esquerda e um vaso de cima,
  e ergue o acendedor até a lanterna ao anoitecer.
- **I9 — Com os pets (onda 2).** Agacha e faz carinho na gata, que não precisa sair do lugar. Joga uma bolinha
  para o Pikachu, que usa o pulo que já tem.

## Decisões em aberto (D*) — com a recomendação

- **D1 — O banco padrão.** As opções saíram em `V/02-assentos-dela.jpg`: (1) pufe de veludo com pés de gato;
  (2) amplificador; (3) livros com almofada; (4) cadeira com encosto de gato.
  **Recomendo o (1), o pufe**: é o mais "Condessa", combina com o quarto e não tem encosto tampando o cabelo.
  As de jogo (`V/03-assentos-por-jogo.jpg`) são decisão separada e precisam ser **refeitas no ângulo do
  quarto**: vieram em isométrico. *Alternativa:* os livros (3), que pedem o mesmo trabalho.
- **D2 — Como o banco aparece.** **Recomendo surgir com uma magia curta** (≈ 1 s, com o "tcham") quando ela
  chega, e se desfazer depois que ela levanta. Não ocupa vaga fora do uso.
  *Alternativa:* banco fixo ao lado do quiosque (vira item do chão e aparece atrás dela nas poses em pé).
- **D3 — Que ação em que pose.** Quatro grupos em três poses dariam ≈ 40 poses de origem.
  **Recomendo digitar nas três e cada outra ação na pose em que fica melhor: 24 poses** (tabela no design §4).
  *Alternativa:* tudo em todas (≈ 40 poses, 10 folhas).
- **D4 — Virada para a direita: presilha e brinco.** Eles ficam do lado esquerdo dela; virada para a direita,
  esse lado é o escondido. **Recomendo manter à vista (espelhada)**: é o que o grid aprovado mostra e o que o
  andar para a direita já faz, com a troca atrás dos olhos fechados. *Alternativa:* sem presilha nem brinco
  nessas poses (correto, mas ela perde a cara dela e destoa do andar).
- **D5 — Duração da visita ao PC.** **Recomendo 2 a 4 ações, em 3–6 min**; cada ação conta no ritmo de 1–3 min.
  *Alternativa:* visitas de uma ação só, com ela indo e voltando o tempo todo.
- **D6 — As quatro rotinas desligadas.** **Recomendo ligar parapeito, pétala e chá** depois de o Pedro ver a
  prévia do dissolve, e **deixar o onigiri fora**: a cabeça dele é ≈ 1,2× maior e o salto aparece.
  *Alternativa:* tudo desligado até haver quadros de ponte (na onda 1 ela só teria o PC).
- **D7 — O que decide comemorar ou bufar.** **Recomendo sorteio dela** (a partida dela na tela): humor alto
  comemora mais, humor baixo bufa mais. *Alternativa:* imitar o jogo do Pedro (ele pediu que não dependa dele).
- **D8 — A gata quando ela está no PC.** Em 1560 elas ficariam uma em cima da outra. **Recomendo 1791**, à
  direita do quiosque, na frente do vaso grande: já é a vaga dela no pé da escada. Ela vai uma vez e fica lá
  enquanto a Condessa estiver entre a casa e o PC, para não andar a cada visita.
  *Alternativa:* à esquerda (≈ 1470), empurrando o Pikachu para perto do braseiro.
- **D9 — Acessório em 3/4 de costas.** **Recomendo uma vista nova `costas34`**, com a peça de `costas` como
  reserva: um desenho a mais por acessório, feito aos poucos. *Alternativa:* só a peça de `costas` (o boné reto
  numa cabeça virada, agora por minutos e não por 80 ms).
- **D10 — O portátil (onda 2).** **Recomendo um aparelho original** (roxo, com o gato na tampa), que pode ficar
  no repo. *Alternativa:* um console real, fora do repo.
- **D11 — Lanternas (onda 2).** **Recomendo que o relógio mande**: cada lanterna acende no minuto dela; se a
  Condessa estiver livre, vai até lá e parece que foi ela. *Alternativa:* só acendem quando ela vai (ficariam
  apagadas numa conversa longa).
- **D12 — Bolinha do Pikachu (onda 2).** **Recomendo bolinha genérica e o pulo que ele já tem**, sem arte nova
  dele. *Alternativa:* quadros novos dele pegando a bola, junto com a revisão dos pets.

## Requisitos (EARS)

- **R1 — Ritmo.** ENQUANTO for dia, ela estiver acordada e o núcleo parado, o diretor DEVE começar uma ação nova
  60–180 s depois do começo da anterior; SE a anterior ainda durar, ENTÃO logo que ela acabar.
- **R2 — Sem repetir.** O sorteio NÃO DEVE repetir a última ação nem a última pose do PC, SE houver outra.
- **R3 — Noite.** ENQUANTO for hora de dormir, DEVE valer só a rotina da fogueira de hoje.
- **R4 — Lugar no PC.** Nas poses do PC, a mão que digita DEVE cair no teclado (x 1622–1717, y 834–860 px QHD) e
  `QUIOSQUE_TELA` DEVE ficar ≥ 95% visível, fora os gestos de passagem.
- **R5 — Entrada, meio e saída.** Toda ação DEVE sair de um repouso e voltar a um repouso. Nenhum trecho sem
  ponto de corte DEVE passar de 1,2 s; gesto longo vira entrada + loop + saída.
- **R6 — Interrupção.** QUANDO vier fala, estado, expressão ou gesto pedido, ela DEVE soltar o objeto (animado),
  levantar se preciso e chegar ao idle de frente em ≤ 3,0 s.
- **R7 — Cochilo e anoitecer.** QUANDO o estado comum virar `cochilando` ou `dormindo`, a ação DEVE acabar no
  próximo repouso. A placa NÃO DEVE dizer DORMINDO enquanto ela digita.
- **R8 — Assento.** O assento DEVE ser desenhado separado do corpo, sem passar pelo recolor, e aparecer e sumir
  com animação. SE o do jogo faltar, ENTÃO vale o padrão; SE o padrão faltar, ENTÃO a pose sentada sai do sorteio.
- **R9 — Troca de jogo sentada.** QUANDO o jogo mudar com ela sentada, o assento SÓ DEVE trocar depois que ela
  levantar.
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

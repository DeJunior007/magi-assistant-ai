# Requisitos — Ideias de assistente (vida prática, lazer, aprender, presença)

Fonte: [APROVACAO-2026-10-29.md](APROVACAO-2026-10-29.md), **que manda** (só entram as ideias marcadas
**Sim**), e os detalhes dos brainstorms em [brainstorm/](brainstorm/): [contexto](brainstorm/contexto.md),
[1 vida prática](brainstorm/1-vida-pratica.md), [2 lazer](brainstorm/2-lazer.md),
[3 aprender e lembrar](brainstorm/3-aprender-lembrar.md), [4 presença](brainstorm/4-presenca.md) e
[5 biblioteca de jogos](brainstorm/5-biblioteca-jogos.md) (aprovado à parte em 2026-11-09). Este
arquivo é o **PRD**. A arquitetura está em [design.md](design.md). Contratos e tarefas virão em
`spec.md`/`tasks.md`.

Constrói **sobre** três SDDs e não repete o que está neles:
- [ayanami-plataforma](../ayanami-plataforma/requirements.md) (revisado em 2026-10-29): bom dia
  (R3.1), diário (R3.2), aula condicionada (R3.3), pesquisa só sob pedido (R3.4), teto de cenas (R3.6),
  SearXNG (R4.1), Miniflux (R4.2), `llm-local` + A/B + queda em cascata (R4.3–R4.5), e-mail IMAP só
  leitura e vencimentos (R4.6–R4.7), sub-teto "lote" US$ 1 (D4), silêncio 23h–07h30 (D11), escopos (D13).
- [condessa-celular](../condessa-celular/requirements.md): app Android (notificações R7 + ntfy D5,
  gaveta R5, permissões R10.5, "Depois": widget). Aqui só se diz **o que** o app passa a fazer; a
  forma de fazer fica com aquele SDD.
- [condessa-pet](../condessa-pet/APROVACAO-2026-10-29.md): a presença visual (chibi 3D, roupas por
  contexto, modo jogo no canto). Este SDD publica **estados** (foco, assistindo, dormindo, rua) e
  **humor**; quem desenha é o retrato do HUD, o pet e o app.

E sobre o que já existe na [ayanami-central](../ayanami-central/requirements.md) (fila, lembretes por
hora `lembrete_criar`, monitor de preço A4, casa e TVs R6, notificações R9, MCP R5), no
[learning-mode](../learning-mode/) (palavras salvas LM-012, observações), na
[condessa-vida](../condessa-vida/requirements.md) (humor, momentos, ritmo de cenas), na
[espera-viva](../espera-viva/) e no `magi-core` (`steam_local`, `magi/news/` com AniList,
`progress.py` e `spoiler.py`, Spotify, reações a jogo).

Critérios em EARS, como na plataforma:
- **X DEVE …**: vale sempre. **QUANDO** gatilho, **X DEVE** …: reação a um evento.
- **ENQUANTO** estado, **X DEVE** … · **SE** falha, **ENTÃO** … · **ONDE** opção ligada, …

Numeração: `R<frente>.<n>` com as frentes **N** (núcleo compartilhado), **V** (vida prática), **L**
(lazer), **A** (aprender) e **P** (presença) — p.ex. `RN.3`, `RL.7`. As decisões deste SDD são
`D1…D29` (D21–D29: biblioteca de jogos); as da plataforma aparecem como "plataforma D4" e as do celular como "celular D5". Sugestão
para o `tasks.md`: prefixar as tarefas com `I` (`IN1.1`, `IV2.1`…), para não colidir com as tarefas
`A1.x`–`A6.x` do condessa-celular.

## Regras de fundo (valem para todo requisito)

1. **Assistente pessoal.** Nada sobre os produtos do Pedro (MultiVideos, gold-crm, wedding, node 1,
   sites na Vercel): nem monitorar, nem ler, nem guardar. Nenhuma fonte deste SDD aponta para eles.
2. **Não se programa por dentro da Condessa.** Nenhuma ideia daqui dirige Claude Code ou terminal.
3. **Não gastar token à toa.** Ordem obrigatória: regra/`if` → molde determinístico → `llm-local` na
   janela → API paga **só** sob pedido explícito ou condição escrita no requisito. Frases curtas
   ("acabou o café", "vi o 8 de Dandadan", "bebi água") são resolvidas pelo roteador local de regras
   do `magi-core`; o ambíguo cai no modelo do turno que já seria pago.
4. **Privado e barato.** Tudo no tailnet, nenhum serviço pago novo, nenhuma porta pública, sem
   operação manual recorrente.

## Glossário

| Termo | Significado |
| --- | --- |
| Caixa de entrada | Tabela única `notas` da Ayanami onde cai tudo que o Pedro anota, guarda ou compartilha (RN.1). |
| Gatilho | Lembrete preso a um **acontecimento** ("quando eu terminar a partida") em vez de uma hora (RN.3). |
| Casa/fora | Sinal booleano do celular "em casa: sim/não", sem coordenada (RN.4). |
| Porteiro | Ponto único que decide **se e quando** a Condessa fala ou notifica por iniciativa própria (RN.5). |
| Urgência | `agora` (rompe brecha), `brecha` (espera a próxima brecha) ou `resumo` (vai para o bom dia, o domingo ou a bandeja). |
| Brecha | Momento em que interromper é aceitável: loading, fim de partida, teclado parado > 90 s, volta do ocioso, troca de janela de jogo para navegador. |
| Bandeja | Fila do que o porteiro segurou durante foco, assistindo ou silêncio, entregue de uma vez no fim. |
| Proativa | Fala ou push que a Condessa inicia sem o Pedro ter pedido naquele turno. |
| Leitor de documento | Pipeline de OCR (Tesseract `por`) + regex que transforma imagem em texto, datas e valores (RN.6). |
| Datas | Tabela única de datas futuras e recorrentes: aniversários, feriados, validades, manutenções, compromissos do iCal. |
| Cartão | Item de revisão espaçada com estado FSRS (RA.1). |

## Problema

1. A Condessa sabe muito do PC e quase nada da vida dele: tempo, agenda, compras, encomendas,
   gastos, validades. Tudo isso hoje é app separado ou memória dele.
2. Não existe um lugar para jogar as coisas ("anota", "guarda", compartilhar), nem um jeito de achá-las
   depois.
3. Lembrete por hora toca na hora errada (no meio da partida, na rua).
4. O lazer (o que jogar, onde assistir, onde parou, promoções) se espalha por quatro apps.
5. A iniciativa dela não tem um juiz único: cada recurso proativo novo arrisca virar spam ou falar no
   meio do jogo ou da call.

## Objetivo

A Condessa vira a assistente pessoal do dia a dia **sem custo novo relevante**: um núcleo
compartilhado (caixa de entrada, busca, gatilhos por contexto, porteiro) sobre o qual as ideias
aprovadas de vida prática, lazer, aprender e presença se apoiam, quase todas por regra e com dados
públicos ou locais.

## Escopo

**Dentro** (ideias com **Sim** na aprovação):
- **N núcleo:** caixa de entrada única (A★1), "lembra quando" (A★2), lembrete por contexto (V★2 =
  A★4), sinal casa/fora, porteiro da fala (P★1), leitor de documento (base de A9, V15, A12).
- **V vida prática:** clima + INMET (V★1), lista de compras com ritmo (V★4), desejos com preço-alvo
  (V★5), agenda Google por iCal (V6), gastos pelas notificações do banco (V7), rastreio (V8), pausas e
  água (V9) e sono estimado (V10), manutenção/validades (V11) e garantias pela câmera (V15), saindo de
  casa (V12), datas/feriados/ponte (V14) e domingo em um minuto (V17), tomadas e luz Tuya (V18).
- **L lazer:** radar de promoção Steam (L★1), onde assistir (L★2), progresso por voz (L★3), agenda de
  lazer (L★4), onde eu parei (L★5), backlog honesto (L6), anti-spoiler (L7), assistindo junto na TV
  (L8), caça às conquistas (L10), jogos grátis (L18), retrospectiva do mês com Last.fm (L14 + L9).
- **A aprender:** revisão espaçada FSRS (A★3), resumo de YouTube (A★5), foto de documento (A9),
  "guarda isso" da tela (A12), ler junto PDF/artigo (A13), estudo dirigido (A17).
- **P presença:** modo foco com bandeja (P★2), voz com humor (P★3), "e aí, como foi?" (P★4), cofre de
  afeto (P★5), chegada e saída (P6), hora de dormir com tato (P8), notificação com rosto (P9), papel de
  parede vivo (P12) e widget (P13), modo rua (P14), Android Auto por conversa (P17).

**Fora** (registrado para não voltar sem decisão):
- Recusado: contas fixas e vencimentos (V★3). O vencimento de boleto do e-mail continua sendo o da
  plataforma R4.7; nada de calendário de contas recorrentes.
- Não perguntado, fica para depois: assinaturas (V13), remédio com estoque (V16), Last.fm além da
  retrospectiva (L9 isolado), abertura de anime, mangá, "o que faço hoje", temporada FIFA, futebol,
  clube do filme (L11–L13, L15–L17), memória explícita, erro recorrente, caça-frases, perguntas sem
  LLM, domingo do segundo cérebro, shadowing, destaques, Kiwix (A6–A8, A10, A11, A14–A16), mão
  levantada, datas dela, retrospectiva de domingo, protetor de tela da TV, continuidade entre telas
  (P7, P10, P11, P15, P16).
- Serviços novos (Memos, Karakeep, Readeck, Paperless, Mealie, Grocy, Home Assistant,
  changedetection.io, Trakt): ficam como plano B. Entra só se o nativo provar que não basta.
- Escrever na agenda Google (OAuth), Open Finance (Pluggy), agregador pago de rastreio, compra
  automática de qualquer coisa.

## Duplicatas resolvidas entre os brainstorms

| Aparece em | Fica como | Por quê |
| --- | --- | --- |
| Lembrete por contexto (V★2, A★4) | **RN.3** gatilhos | a aprovação diz "mesma peça" |
| Casa/fora em V★2, V12, A★4, P6, P14 | **RN.4** um sinal só | uma permissão, uma sonda |
| Sono estimado (V10) e hora de dormir (P8) | **RV.8** (o cálculo) + **RP.6** (a fala) | mesmos horários, uma tabela |
| Aniversários (V14), datas do cofre (P★5), validades (V11), iCal (V6) | tabela **`datas`** única (RV.10) | um agendador de avisos por data |
| Garantias pela câmera (V15), foto de documento (A9), "guarda isso" (A12) | **RN.6** leitor de documento | um OCR, um pipeline |
| Saindo de casa (V12) e saída (P6) | **uma** notificação de saída (RV.9), disparada pelo RP.5 | nada de dois avisos no mesmo minuto |
| Modo foco (P★2), assistindo (L8), modo rua (P14), dormir | **estados do porteiro** (RN.5) | um juiz de iniciativa |
| Desejos com preço-alvo (V★5) e monitor de preço da central (A4) | **estende** o monitor da central | sem segundo monitor |
| Radar Steam (L★1) e desejos (V★5) | fontes distintas, **um molde** de aviso e uma resposta "o que tem na lista?" | Steam/ITAD ≠ lojas |
| Revisão FSRS (A★3) e revisão SM-2 da aula (plataforma R3.3) | **FSRS único** (D12): a aula consome os cartões vencidos | um agendador de revisão |
| "Lembra quando" (A★2) e `memoria_diario` (plataforma R3.2) | `memoria_buscar` cobre o diário; `memoria_diario` fica | busca única, tool antiga intacta |
| Progresso (L★3) e anti-spoiler (L7) vs `progress.py`/`spoiler.py` | **estendem** os módulos de `magi/news/` | já gravam AniList e horas |
| Widget (P13) e "widgets" do celular (Depois) | o conteúdo é daqui; a implementação é do condessa-celular | — |
| Domingo em um minuto (V17) e consolidação semanal do diário (R3.2) | domingo 20h usa o molde; o diário semanal fica como está | um fala, o outro registra |

## Usuários e cenários

- **De manhã:** o bom dia (plataforma R3.1) ganha linhas só quando há o que dizer: "chuva forte às
  16h", "dentista às 14h", "aniversário da sua mãe amanhã", "Hades II no menor preço", "a encomenda
  da Kabum sai para entrega hoje".
- **Jogando:** ele diz "quando eu terminar a partida, me lembra do Lucas". Ela espera o placar. Um
  alerta laranja do INMET também espera a brecha; um vermelho não.
- **No mercado:** abre a aba Compras no celular, offline, com o que ele disse em casa ("acabou o café").
- **Na rua:** compartilha um link ou uma foto de boleto com a Condessa. À noite pergunta "o que eu
  anotei sobre o pneu?" e recebe o trecho, sem LLM.
- **No sofá:** "vou ver o 8 de Dandadan". Ela fica quieta; no fim, "acabou? Marco o 8?".
- **Domingo 20h:** a semana em um minuto, por voz e push.

## Critérios de sucesso

1. Em 2 semanas de registro do porteiro: **zero** proativa com microfone em uso ou no meio de
   partida, e nenhum dia acima da cota (D11), salvo urgência `agora`.
2. API paga nova **≤ US$ 0,30/mês** esperado e **≤ US$ 0,50/mês** no teto, sempre sob pedido (D13);
   nenhum job automático deste SDD chama API paga fora da queda em cascata da plataforma R4.5.
3. Node 2: repouso **+≤ 0,2 GiB**, nenhum `mem_limit` novo além dos da plataforma; disco **+≤ 6 GB**
   (a plataforma fica ≤ 30 GB dos 40 GB do RNF-P2). Nenhum container novo no padrão.
4. "Lembra quando": p50 ≤ 1 s sem LLM; o certo está no top 3 em ≥ 80% de 30 consultas reais.
5. Alerta INMET laranja/vermelho que cubra a casa vira aviso em ≤ 15 min da publicação.
6. Lembrete por contexto dispara no evento certo em ≥ 95% dos casos de teste (fim de partida, PC
   acordou, chegou em casa).
7. Nada toca os produtos do Pedro nem o node 1; dado financeiro, documentos e cofre nunca vão a API
   paga.
8. Papel de parede vivo gasta < 2% de bateria por dia (medido no celular dele).
9. Biblioteca de jogos: nenhuma indicação de jogo que ele já tem, zerou ou não curtiu, nem de jogo
   `borked` no Proton; no máximo 1 fala de jogo por dia, nunca com jogo aberto.

## Requisitos funcionais

### RN — Núcleo compartilhado

**RN.1 Caixa de entrada.** A Ayanami DEVE guardar numa tabela única `notas` tudo que entrar por: voz
("anota: …", "guarda isso"), texto no HUD, **compartilhar do Android** (link, texto, foto, PDF), área
de transferência do PC ("guarda o que eu copiei") e Telegram (QUANDO houver token). Cada nota DEVE
ter origem, tipo, texto, tags por **regra** (domínio, palavra-chave, pasta dita pelo Pedro), embedding
e5-small e, se houver, o original em disco com teto (D14). QUANDO for link, a fila DEVE baixar título
e texto legível (`trafilatura`) sem LLM. A resposta da Condessa DEVE ser curta ("Anotado. Coloquei em
*carro*."). O texto de terceiros (página, PDF) DEVE passar pelo redator e ser marcado como não
confiável (plataforma R0.8).

**RN.2 "Lembra quando…".** A tool `memoria_buscar(q, de?, ate?, tipo?)`, escopo `pessoal-ler`, DEVE
fazer busca híbrida (pgvector e5 `query:` + `tsvector` português) sobre notas, diário (plataforma
R3.2), resumos de e-mail (R4.6, **sem o corpo**), tarefas, palavras salvas do LM, transcrições de
vídeo (RA.2) e destaques (RA.5). Datas relativas ("semana passada") DEVEM virar intervalo por regra. A
resposta **padrão não usa LLM**: título e trecho dos 1–3 melhores, em voz e em lista no HUD/celular.
A síntese em frase SÓ DEVE sair QUANDO o Pedro pedir ("resume o que tem"), pela nuvem (D13).

**RN.3 Gatilhos por contexto.** A Ayanami DEVE guardar lembretes com gatilho em vez de hora, numa
tabela `gatilhos` (tipo, parâmetro, texto, validade, uma vez/sempre). Tipos do padrão:
`fim_partida`, `jogo_abriu(processo)`, `jogo_fechou`, `pc_acordou` (primeiro login ou primeira
atividade depois das 07h, ou volta do AFK), `chegou_casa`, `saiu_casa`, `rss(feed|termo)` (regra no
Miniflux, plataforma R4.2) e `assunto(palavra)` (casamento de palavra-chave na conversa). QUANDO o
evento chegar, a Ayanami DEVE entregar o lembrete pelo porteiro (RN.5) com urgência `brecha`. A frase
"quando eu + verbo …" DEVE ser entendida por parser de regras no `magi-core`; só a frase que já chegou
pela nuvem pode ser entendida pelo modelo do turno. SE o tipo não for reconhecido, ENTÃO a Condessa
DEVE perguntar ("quando o quê?") em vez de criar um lembrete por hora.

**RN.4 Casa/fora.** O app Android DEVE informar à Ayanami só `em_casa: sim|não` e o horário da troca,
**nunca coordenada nem SSID**. O método é a D2 (padrão: sonda de rede local sem permissão de
localização). O PC DEVE informar `pc_acordou`/`pc_bloqueou` (logind Unlock/Lock) pelo mesmo canal de
eventos. SE o sinal ficar ambíguo (rede sem resposta), ENTÃO o estado DEVE continuar o último
conhecido, sem disparar gatilho.

**RN.5 Porteiro da fala.** Toda proativa (fala no PC, cena com fala, push) DEVE passar por um único
porteiro, que recebe `(texto, urgência, origem, causa)` e decide **agora / próxima brecha / bandeja /
descartar**, registrando a decisão e o motivo ("calei: mic em uso"). Regras do padrão (D11):
- cota de **6 proativas por dia** e **≥ 20 min** entre duas; `agora` não conta na cota;
- NÃO DEVE falar ENQUANTO o microfone estiver em uso por outro app (PipeWire), houver jogo em tela
  cheia no meio da partida ou teclado em rajada;
- estados que seguram tudo menos `agora`: **foco** (RP.1), **assistindo** (RL.8), **silêncio**
  (plataforma D11, 23h–07h30, para push) e **dormindo**;
- no estado **rua** (RP.9) só passa `agora`, curto;
- o porteiro DEVE ler só o nome da janela, o estado do microfone e do teclado (sem conteúdo);
- o porteiro DEVE respeitar o teto de cenas e o "nunca no meio do jogo" já existentes (plataforma
  R3.6, condessa-vida) — ele não os substitui, fica na frente deles.
O porteiro DEVE publicar o estado atual (`livre|foco|assistindo|dormindo|rua`) para o retrato, o pet
e o app.

**RN.6 Leitor de documento.** A Ayanami DEVE ter um pipeline único de OCR (Tesseract 5, `por`) na fila
lenta: imagem → texto → regex de data, valor, linha digitável, chave/QR da NF-e → classe por
palavra-chave (boleto, receita, garantia, nota fiscal, manual, outro). É usado por RA.3, RV.10 (garantias)
e, no PC, por RA.4 (Tesseract local). Nunca vai a API paga, salvo pedido explícito daquela foto.

### RV — Vida prática

**RV.1 Clima e alertas.** Um worker DEVE ler a previsão do Open-Meteo de hora em hora para a casa (D1)
e o feed CAP do INMET a cada 10 min, com teste de ponto no polígono. O bom dia DEVE ganhar uma linha de
clima **só** QUANDO houver algo que muda o dia (chuva ≥ 60%, calor ou frio fora da faixa, vento forte).
QUANDO um alerta **laranja ou vermelho** cobrir a casa, a Ayanami DEVE mandar push urgente e entregar
pelo porteiro com urgência `agora`; amarelo DEVE ir para o bom dia. SE o feed cair, ENTÃO DEVE avisar
só no log/vigia, sem falar ao Pedro.

**RV.2 Lista de compras.** "Acabou o café", "põe X na lista", "o que tem na lista?" e "manda a lista
pro celular" DEVEM funcionar por regra no PC, celular e TV. A lista e o histórico DEVEM ficar no node 2;
a aba **Compras** do app DEVE funcionar offline com check. O `llm-local` PODE normalizar itens de
madrugada ("pó de café Pilão" → café). QUANDO um item tiver ≥ 3 compras e o intervalo médio vencer, a
Condessa PODE sugerir uma vez ("café costuma acabar a cada 3 semanas, ponho?"), urgência `resumo`.

**RV.3 Desejos com preço-alvo.** Estende o monitor de preço da central (A4). "Quero esse monitor até
R$ 2.500" (link dito ou compartilhado) e "me avisa quando voltar ao estoque" DEVEM criar um desejo com
alvo. O worker DEVE ler `JSON-LD`/`og:price` por HTTP simples a cada ≥ 6 h, guardar o histórico e avisar
QUANDO o preço ≤ alvo ou for o menor em 90 dias, dizendo também o falso desconto (subiu e "caiu").
SE a loja bloquear (D19), ENTÃO DEVE mostrar "não consegui ler há N dias", sem inventar. Nada é
comprado sozinho. Prioridade de entrega: antes da Black Friday (27/11/2026).

**RV.4 Agenda Google (só leitura).** ONDE a URL iCal secreta estiver configurada (D5), a Ayanami DEVE
lê-la a cada 15 min e: pôr os compromissos do dia no bom dia, avisar 1 h antes (urgência `brecha`,
com push se ele estiver fora) e responder "o que eu tenho sexta?". A URL é segredo da frente.

**RV.5 Gastos pelas notificações do banco.** ONDE o Pedro ligar (D3, D4), o app DEVE ler só as
notificações dos apps de banco/cartão escolhidos, extrair valor, loja e cartão por **regex por banco**
no próprio celular e mandar só esses campos à Ayanami; o texto bruto NÃO DEVE sair do celular. Pix
recebido e saldo ficam fora por padrão. O `llm-local` categoriza de madrugada. No dia 1, um resumo
(urgência `resumo`); por voz, "quanto já foi de iFood esse mês?". Nunca vai a API paga.

**RV.6 Rastreio de encomendas.** A Ayanami DEVE pegar códigos de rastreio do e-mail (regex no worker
da plataforma R4.6) e os ditados, consultar Correios (endpoint do app, não oficial) e páginas públicas
de transportadoras em intervalo espaçado, e avisar **só** mudanças que importam (saiu para entrega,
entregue, parado ≥ 4 dias). Responde "chegou alguma coisa?". SE a fonte falhar, ENTÃO DEVE dizer
"não consigo rastrear os Correios agora". Agregador pago fica fora (D20).

**RV.7 Pausas e água.** No PC, depois de ~90 min sem AFK, a Condessa DEVE esperar a brecha (fim de
partida ou loading) para sugerir pausa; "bebi" conta copos. QUANDO ele ignorar 2 vezes no dia, ela
DEVE parar até o dia seguinte. Tom e insistência pelo Conselho (persona).

**RV.8 Sono estimado.** A Ayanami DEVE estimar o sono pela última atividade da noite e a primeira da
manhã (PC e celular), guardando só os dois horários. Só QUANDO houver padrão (≥ 3 noites < 6 h na
semana) entra no bom dia, sempre com "acho que". A fala da noite é a RP.6.

**RV.9 Saindo de casa.** QUANDO `saiu_casa` (RN.4), o celular DEVE receber **uma** notificação que
junta: TV ligada (estado do `magi-casa`, com "desligo?" como `danger` que exige confirmação, central
R5.3), chuva do dia (RV.1) e gatilhos `saiu_casa` (RN.3). Sem nada a dizer, nada é mandado.

**RV.10 Datas, validades, manutenção e garantias.** Uma tabela única `datas` DEVE guardar: aniversários
(ditados, do cofre RP.4 ou do iCal de aniversários), feriados nacionais (BrasilAPI) e estaduais/
municipais da UF (lista anual), "pontes", validades de documento (aviso 60 dias antes; IPVA e
licenciamento por regra do final da placa e UF, sem número de documento), manutenções com intervalo
que se reagendam com "fiz" (filtro, ar-condicionado, revisão) e garantias de notas fotografadas
(RN.6). "O fone parou" DEVE responder com loja, data, prazo e a nota.

**RV.11 Domingo em um minuto.** Domingo às 20h, a Ayanami DEVE montar por **molde** a semana que vem
(compromissos, datas, encomendas, clima, lazer da semana, sono comparado) e entregar por voz Kokoro e
push, urgência `resumo` com hora fixa.

**RV.12 Tomadas e luz (Tuya).** ONDE houver dispositivos comprados (D10), o `magi-casa` DEVE ganhar um
driver local (tinytuya, sem nuvem depois da `local_key`) ao lado do `TvDriver`, com cenas ("modo
filme", "desliga tudo, vou dormir") e aviso de aparelho ligado há muito tempo. Desligar é `danger`.

### RL — Lazer

**RL.1 Radar de promoção Steam.** Uma vez por dia a Ayanami DEVE cruzar a lista de desejos Steam
(D6) com o IsThereAnyDeal (`country=BR`) e avisar **só** por regra: menor preço histórico, ≥ 50% num dos
10 primeiros da lista, ou saída do acesso antecipado; no bom dia, uma linha; na véspera das liquidações
da Valve, os 3 que costumam cair mais. SE a lista não puder ser lida, ENTÃO DEVE avisar e passar a usar
uma lista local ("põe X na lista").

**RL.2 Onde assistir.** A tool `onde_assistir(titulo)` DEVE responder pelo TMDB `watch/providers`
(`BR`), destacar os serviços que ele assina (D7) e **citar a JustWatch** como fonte. Título ambíguo vira
pergunta. QUANDO algo da lista dele chegar a um serviço que ele assina, aviso `resumo`.

**RL.3 Progresso por voz.** "Vi o 8 de X", "terminei Y", "larguei Z" DEVEM gravar: anime/mangá no
AniList (`SaveMediaListEntry`, OAuth uma vez, D8) e séries/filmes na tabela local `assistido` (id TMDB,
temporada, episódio, data), estendendo `magi/news/progress.py`. Nome ambíguo vira pergunta.

**RL.4 Agenda de lazer.** Na quinta, uma linha no bom dia e push com o que sai até domingo: episódios
(AniList `airingSchedule`, TMDB `next_episode_to_air` das séries marcadas), jogos da lista de desejos
com data. Só título e número; nunca sinopse de episódio futuro.

**RL.5 Onde eu parei.** Para anime/série: o último visto, há quanto tempo, a sinopse pt-BR do TMDB
**só até o episódio visto** e se o próximo já saiu. Para jogo: `LastPlayed`, horas, última conquista e o
que ele falou no diário; o texto do jogo PODE ser gerado pelo `llm-local` de madrugada e ficar em cache
por obra. A resposta DEVE dizer de onde veio.

**RL.6 Backlog honesto.** Com o HowLongToBeat (cache por appid, renovado por mês) e as horas do
`steam_local`, responder "quanto falta em X no meu ritmo?" e "o que cabe no feriado?". SE o HLTB
quebrar, ENTÃO dizer que não sabe.

**RL.7 Anti-spoiler.** Estende `spoiler.py` às respostas dela e ao `pesquisar`: antes de falar de obra
da lista, comparar com o progresso (RL.3) e pedir "pode contar"; para jogo recém-lançado da lista,
janela de 3 semanas sem trama em notícia e pesquisa. Regra + embeddings, sem LLM extra.

**RL.8 Assistindo junto.** QUANDO a TV tocar algo (Roku ECP, sessão de mídia do Android TV) ou ele
disser "vou ver o 8", o porteiro DEVE entrar em **assistindo** (sem proativa, sem push, sem reação
passiva; só `agora` passa). No fim, "acabou? Marco o 8?" (RL.3), nunca gravado sem confirmação. Pausa
> 10 min sai do modo.

**RL.9 Caça às conquistas.** Com `GetGlobalAchievementPercentagesForApp` em cache e o `steam_local`,
falar **só** no pós-batalha QUANDO faltar ≤ 10% para 100%, citando a mais rara.

**RL.10 Jogos grátis.** Uma vez por semana, Epic (`freeGamesPromotions`) e GOG; avisar **só** se o jogo
estiver na lista de desejos ou bater com as tags que ele joga. O resgate é sempre dele.

**RL.11 Retrospectiva do mês.** No dia 1, áudio gravado na madrugada (molde + Kokoro) com horas por
jogo, conquistas, episódios, top artistas do Last.fm (D9), placar do mês e um "destaque" dela; card no
HUD e no celular. Só lazer; trabalho nunca entra. Texto da nuvem só se ele pedir.

### RL — Biblioteca de jogos (brainstorm 5, aprovado em 2026-11-09)

Fonte: [brainstorm/5-biblioteca-jogos.md](brainstorm/5-biblioteca-jogos.md) §7 e o pedido do Pedro
(`~/Documentos/prompt-magi-jogos.md`). Estende a IL3.2 e o RL.6. Roda **no PC** (D21): os dados estão no
disco dele. Decisões D21–D29.

**RL.12 Biblioteca inteira.** O `magi-core` DEVE conhecer todos os jogos da conta, não só os instalados:
os appids de `appcache/librarycache/` cruzados com o `appcache/appinfo.vdf` (formato v29, `type == "game"`,
nome, desenvolvedor e franquia de `common.associations`), mais os instalados (`appmanifest_*.acf`), os
jogos fora da Steam do `[[game.custom]]` e os que o `GameWatcher` reconhece (Minecraft e afins). Toda
resposta sobre a biblioteca DEVE avisar que a lista é **aproximada**: o cache pode ter jogo de Family
Sharing ou grátis adicionado, e pode faltar jogo que a Steam nunca carregou. SE o `appinfo.vdf` não puder
ser lido (formato novo, arquivo ausente), ENTÃO a biblioteca DEVE cair para "instalados + os com horas" e
dizer isso, sem quebrar a resposta.

**RL.13 Sinais que ele já deu.** A coleção **Favoritos** da Steam (lida do
`userdata/<conta>/config/cloudstorage/cloud-storage-namespace-1.json`) DEVE contar como gosto inferido na
pontuação; a coleção **Ocultos** DEVE ficar fora de toda indicação e lembrete (D25). As horas e a última vez
vêm do `localconfig.vdf` (`SteamLocal.playtime`); jogo fora da Steam soma o tempo de sessão visto pelo
`GameWatcher` numa tabela própria.

**RL.14 Status e gosto.** Cada jogo PODE ter, no magi-pg, `status` (`zerado`, `jogando`, `largado`,
`nao_curti`, `quero_jogar`, `nunca_abri`), `gosto` (−2 a +2), `nota` (1 a 5), `fonte` (`fala` ou
`inferido`) e `atualizado_em` (D23). **A fala manda:** "já zerei X" grava `zerado` com fonte `fala`, e nada
inferido sobrescreve fala; fala nova sobrescreve fala antiga ("não, eu não zerei esse"). Quando ele der um
motivo, ele também DEVE ir para o `remember` ("largou Bayonetta: achou o combate confuso"). `nunca_abri`
não é gravado em massa: sai das horas zeradas e só é guardado quando ele fala (D24). O que ele já contou
entra como seed com fonte `fala` (D28).

**RL.15 Favoritos com conta aberta.** A pontuação DEVE ser `log(1 + horas)` + bônus se jogou nos últimos
60 dias + fração de conquistas + peso grande do `gosto` falado (negativo para `nao_curti`) + peso menor
para a coleção Favoritos. Os pesos ficam no `config.example.toml`. QUANDO ele perguntar "por quê?", ela
DEVE mostrar as parcelas da conta.

**RL.16 Jogo parado.** É parado o jogo com **≥ 3 h**, `LastPlayed` há **≥ 30 dias**, fora dos Ocultos e com
status diferente de `zerado`, `nao_curti` e `largado` dito por ele. Os limites ficam no
`config.example.toml`. "Quais jogos eu larguei?" lista os parados por pontuação.

**RL.17 Indicação da biblioteca.** "O que eu jogo hoje?" e "me indica algo tipo X" DEVEM indicar os jogos
`nunca_abri` ou `quero_jogar` com mais tags em comum com o top 10 de favoritos (ou com X), desempatando por
mesmo estúdio, mesma franquia ou o que ele falou. Regras fixas:
- jogo que o ProtonDB marca como `borked` não é indicado; abaixo de `gold` vem com aviso (D27);
- entre as faladas, no máximo 2 com a mesma tag principal;
- o que ela indicou não volta por 14 dias, e "não" para uma indicação baixa o peso dela;
- um jogo parado PODE ocupar uma das vagas, com o gancho de onde ele parou (RL.5, sem spoiler);
- "tenho o quê de co-op pra 4?" filtra pelas categorias da loja (online, local, LAN).

**RL.18 Indicação nova.** "Me indica um jogo pra comprar" DEVE mandar à tool `pesquisar` (sob pedido) o top
de favoritos, os zerados, os `nao_curti` e o que ele já tem, pedindo até 5 sugestões. Depois disso, **o código
DEVE filtrar** tudo que já está na biblioteca ou no `game_status`, achar o appid na loja e trazer o preço em
reais (`appdetails` com `cc=br`, sem chave) e a nota do ProtonDB. SE a pesquisa falhar, ENTÃO ela diz que não
conseguiu pesquisar agora e não inventa nada.

**RL.19 Fala e tela.** Na fala vão **no máximo 3 jogos, cada um com o motivo em uma frase** ("é do mesmo
estúdio do Detroit, que você jogou 16 h"). A lista completa vai para a legenda do HUD, como no
`steam_game`. Motivo da biblioteca é molde, sem LLM. Nunca citar enredo além da premissa (RL.7). Gênero ou
tag que a loja não trouxe é "não sei", nunca inventado.

**RL.20 Duração (HLTB) já nesta onda (D29).** O HowLongToBeat, com cache mensal por jogo, DEVE responder
"quanto falta em X no meu ritmo?" e "o que cabe em N horas / no feriado?", e cada indicação PODE levar a
duração da história principal. SE o HLTB falhar, ENTÃO ela diz que não sabe a duração. Isso cumpre a parte
HLTB do RL.6; a IL3.2 fica com conquistas e jogos grátis.

**RL.21 Iniciativa de jogo.** Fora de pedido, ela PODE falar de jogo só numa **brecha**: 2 min depois de
fechar um jogo (sem outro aberto) ou ao abrir a Steam com o PC já em uso, nunca com jogo aberto ou em call.
**No máximo uma fala de jogo por dia**, somando lembrete de jogo parado e pergunta de status (D26). Tipos:
- **lembrete de parado**, com o gancho (horas, há quanto tempo, última conquista); o mesmo jogo não volta
  antes de 14 dias; "esquece esse jogo" vira `largado` com fonte `fala`;
- **pergunta de zerado**: QUANDO ele pegar na sessão uma conquista de final ("vi a conquista do final de
  Subnautica, marco zerado?"); só o "sim" grava, com fonte `fala`.
Até o porteiro (IN1.1) existir, a brecha usa o `GameWatcher` e o `ProactiveSink` do PC (D22).

### RA — Aprender

**RA.1 Revisão espaçada por voz (FSRS).** A Ayanami DEVE manter cartões com `py-fsrs` no Postgres, de
quatro fontes: palavras salvas do LM (LM-012), notas marcadas "me faz lembrar disso", destaques (RA.5)
e sessões do estudo dirigido (RA.6). Em momento ocioso (D12) a Condessa DEVE oferecer "revisão rápida,
5 cartões?"; a resposta por voz é comparada por regra (normalização + Levenshtein) e a nota
Again/Hard/Good sai sozinha ("fácil"/"errei" sobrescrevem). Áudio dos cartões pré-renderizado em
Kokoro de madrugada. Teto padrão de 5 por dia; sem streak nem XP (decisão do LM). A aula do dia
(plataforma R3.3) DEVE usar estes cartões no lugar do SM-2 (D12).

**RA.2 Resumo de vídeo do YouTube.** "Resume esse vídeo" (link compartilhado ou copiado) DEVE criar
um pedido. **A legenda DEVE ser baixada no PC** (IP residencial; yt-dlp ou `youtube-transcript-api`);
com o PC desligado, o pedido espera. Sem legenda, o PC baixa só o áudio e o faster-whisper transcreve
no node 2 na janela. Resumo em 5 tópicos com minutos + "vale ver inteiro?": por padrão **"pra amanhã"**
pelo `llm-local`; **"agora"** pela nuvem só QUANDO ele disser (D13). A transcrição entra na caixa (RN.1).

**RA.3 Foto de documento.** Foto compartilhada (boleto, receita, garantia, manual) DEVE passar pelo
RN.6 e virar resposta com prazo ("Boleto da Enel, R$ 189,40, vence dia 5. Te lembro dia 3?"); o "sim"
usa o `lembrete_criar` existente. Original guardado conforme D14.

**RA.4 "Guarda isso" da tela do PC.** Atalho do KDE ou "Condessa, guarda isso" DEVE capturar a janela
ativa: no navegador, a URL; senão, OCR local (Tesseract no PC, ~1 s) + título da janela, para a caixa
(RN.1). A captura é **sempre explícita**, nunca automática.

**RA.5 Ler junto.** Uma tela de leitura no HUD (tema wired) DEVE abrir PDF/artigo; sobre o trecho
selecionado: "explica", "traduz" (ferramentas Explain/Translate do LM, também para pt-BR) e "guarda o
destaque" (vai para RN.1). No fim, "quer 3 cartões disso?" (RA.1). Explicação e tradução só sob pedido.

**RA.6 Estudo dirigido.** "Quero aprender X em N semanas" DEVE criar uma pesquisa sob pedido
(plataforma R3.4) que devolve um plano de sessões de 15 min com fontes do SearXNG/Miniflux; a Condessa
lembra no horário escolhido e cada sessão gera cartões. "Pausa"/"cancela" por voz; nunca cobra duas
vezes a mesma sessão.

### RP — Presença

**RP.1 Modo foco com bandeja.** "Foco até as 16h"/"foco 1h", ou o Não Perturbe do Plasma ligado,
DEVEM pôr o porteiro em **foco**: tudo menos `agora` vai para a bandeja, no PC e no push do celular. No
fim: "Enquanto você estava focado: 2 coisas, uma urgente." O estado vai ao retrato/pet (óculos, livro,
sem cenas).

**RP.2 Voz com humor.** Uma tabela DEVE ligar humor/momento (condessa-vida) a mistura de vozes e
`speed` do Kokoro (radiante, emburrada, madrugada quase sussurro com volume −30%, comemoração), com peso
da voz inglesa ≤ 0,4. O redator ajusta pontuação. Interjeições ("hmpf", "hã?", risadinha) sintetizadas
uma vez e em cache. Valores finais escolhidos pelo Pedro em 5 amostras (D18).

**RP.3 "E aí, como foi?"** De madrugada, o `llm-local` (com regex de data antes) DEVE extrair do diário
eventos futuros que ele citou ("amanhã tenho dentista"). Depois da data, numa brecha, a Condessa
pergunta **uma vez**; resposta vai ao diário; ignorado, o assunto morre. "Esquece isso" apaga.

**RP.4 Cofre de afeto.** A Ayanami DEVE guardar fatos tipados (datas, gostos, birras, conquistas) **só
com confirmação** ("Anotei que o aniversário da sua mãe é 14/11. Confere?", sim/não na tela). Candidatos
saem do `llm-local` de madrugada; datas vão para `datas` (RV.10). DEVE haver a tela **"o que você sabe
de mim"** no HUD e no app, com ver e apagar. Nada sai para API paga; o modo nuvem recebe só o fato
pedido no turno.

**RP.5 Chegada e saída.** QUANDO o PC for desbloqueado depois de > 2 h ou `chegou_casa`, uma linha de
chegada pelo porteiro (o que vence hoje, novidade). QUANDO `saiu_casa`, a notificação de saída do RV.9;
QUANDO o PC bloquear à noite, nada além do que estiver pendente para amanhã, se houver.

**RP.6 Hora de dormir com tato.** Depois de 00h30, com o Pedro ativo no PC, **uma** frase por noite
pelo porteiro, sem insistir; no dia seguinte, registro sem sermão (usa RV.8). "Hoje não" desliga a
noite. Não rompe o silêncio de push (é fala presencial no PC).

**RP.7 Notificação com rosto.** Todo push dela (ntfy/Web Push) DEVE levar o ícone grande da expressão
atual (WebP do retrato) e frase no tom dela; `agora` usa o rosto de alerta. Opção "rosto neutro na tela
bloqueada".

**RP.8 Papel de parede vivo e widget.** No app: um `WallpaperService` com o rosto animado (D16), humor
sincronizado (push ou poll de 5 min), 8 fps parado e 0 fps com tela apagada, opção "só na tela
inicial"; e um widget 2×2 com rosto por humor, frase do momento e botão "falar" que abre a escuta.

**RP.9 Modo rua.** QUANDO o fone BT conectar com `em_casa = não`, uma linha curta ("três coisas hoje, a
primeira às 15h"); depois, o porteiro em **rua** deixa passar só `agora`, curto, em Kokoro do cache. O
botão do fone abre a conversa (celular D12).

**RP.10 Android Auto por conversa.** ONDE o Pedro confirmar o carro (D17), o app DEVE publicar as falas
como conversa `MessagingStyle`; a resposta ditada vai à Ayanami como turno e volta como mensagem. A voz
no carro é a do Google (aceito).

## Requisitos não funcionais

| Id | Tema | Requisito |
| --- | --- | --- |
| RNF-I1 | Recursos | Sem container novo no padrão. Pollers no `worker-agendado`; OCR, normalização e transcrição no `worker-lento`/janela, dentro dos `mem_limit` da plataforma. Repouso +≤ 0,2 GiB. |
| RNF-I2 | Disco | +≤ 6 GB no node 2 (originais de notas com teto, D14; áudio de cartões e retrospectiva em rotação). |
| RNF-I3 | Custo | Nenhum serviço pago. API nova só sob pedido (D13), esperado ≤ US$ 0,30/mês. Jobs de lote seguem a cascata da plataforma R4.5 (local → molde → sub-teto "lote" → adiar). |
| RNF-I4 | Rede externa | Cada fonte com intervalo mínimo e falha visível (sem inventar). Nada de raspar com navegador headless no padrão. Chaves só nos segredos por frente (plataforma P0.5). |
| RNF-I5 | Privacidade | Gastos, documentos, cofre e casa/fora ficam só no node 2 e no backup cifrado; nunca em API paga; originais de documento cifrados em repouso. O celular nunca manda coordenada, SSID nem texto bruto de notificação. |
| RNF-I6 | Iniciativa | Toda proativa passa pelo porteiro (RN.5) e registra a causa. Nada fala no meio de partida ou com mic em uso. |
| RNF-I7 | Produtos | Nenhuma fonte, tool ou dado dos produtos do Pedro ou do node 1. |
| RNF-I8 | Testes | Regime do repo: relógio e rng injetados, sem rede real (fontes com fixtures), sem LLM pago, nada em `~/.local`/`~/.config` reais. |
| RNF-I9 | Escopos MCP | Tools novas em `pessoal-ler` (busca, listas, lazer) e escopo novo `pessoal-escrever` para as que gravam (notas, progresso AniList, listas); `email-ler` intacto. |

## Orçamento de recursos e de API

**Node 2** (soma ao orçamento consolidado da plataforma; nenhum `mem_limit` novo):

| Peça | Onde | RAM repouso | Pico | CPU | Disco |
| --- | --- | --- | --- | --- | --- |
| Pollers (Open-Meteo 1 h, INMET 10 min, iCal 15 min, ITAD 1/dia, lojas ≥ 6 h, rastreio, Epic/GOG 1/sem., TMDB/AniList sob demanda) | `worker-agendado` | +0,05 GiB | +0,1 | < 0,1 vCPU média | — |
| Caixa, busca, gatilhos, porteiro, listas, FSRS | `ayanami-api` / `worker-rapido` | +0,05 | +0,1 | desprezível | tabelas < 0,5 GB/ano |
| OCR Tesseract `por` | `worker-lento` | 0 | +0,2 | 1 vCPU × 5–15 s/foto | 0,1 GB imagem |
| Originais de notas (fotos/PDF) | volume | — | — | — | ≤ 5 GB (D14) |
| Áudio: cartões FSRS, retrospectiva, interjeições | `ayanami-voz` (janela) | 0 | (já previsto) | minutos/noite | ≤ 0,3 GB em rotação |
| `llm-local` extra (normalizar compras, categorizar gastos, "como foi", cofre, recap de jogo, YouTube "pra amanhã") | janela 00h–07h | 0 | (já previsto) | ≈ 20–40 min/noite a medir | — |
| **Total novo** | | **≈ +0,1 GiB** | **≈ +0,4 GiB** dentro dos limites | | **≈ +5,5 GB** |

**PC:** porteiro (polling 2 s de KDE/PipeWire/teclado, desprezível), Tesseract local (RA.4), yt-dlp
(RA.2), driver Tuya (RV.12), scrobbler opcional (D9). **Celular:** sonda casa/fora, leitor de
notificações, wallpaper (< 2%/dia), widget.

**API paga (toda sob pedido, D13):**

| Uso | Custo unitário | Uso esperado/mês | Total |
| --- | --- | --- | --- |
| YouTube "agora" | ~US$ 0,01 | ~10 | ~US$ 0,10 |
| Ler junto (explica/traduz) | ~US$ 0,001 | ~50 | ~US$ 0,05 |
| Estudo dirigido (plano) | ~US$ 0,05 | ~1 | ~US$ 0,05 |
| "Resume o que tem" (busca) | ~US$ 0,002 | ~20 | ~US$ 0,04 |
| Retrospectiva com texto da nuvem | ~US$ 0,02 | 0–1 | ~US$ 0,02 |
| **Total** | | | **≈ US$ 0,26/mês** (teto US$ 0,50) |

Todo o resto é US$ 0 (regra, molde, fontes públicas, `llm-local`).

## Decisões (padrão sensato; as marcadas ★ precisam do Pedro)

- **D1 ★ Onde é a casa.** CEP de casa uma vez → coordenada pela BrasilAPI, guardada com 3 casas
  decimais (~100 m). Só a coordenada vai ao Open-Meteo. *Precisa do Pedro: o CEP e a UF/município
  (feriados).*
- **D2 ★ Sinal casa/fora.** (a) **padrão:** sonda da rede local sem permissão de localização — na troca
  de rede, o app testa um host da casa (o PC/`magi-casa` ou a TV na LAN) e responde sim/não; (b) SSID,
  que exige localização em primeiro e segundo plano. *Precisa do Pedro: aceitar (a) e dizer qual host
  da casa fica sempre ligado (TV/roteador), ou optar por (b).* Spike S1.
- **D3 ★ Permissões novas do app** (emenda ao celular R10.5): acesso a notificações (RV.5), serviço de
  papel de parede (RP.8), widget, alvo de compartilhar, foto pelo seletor do sistema (sem `CAMERA`),
  conversa do Android Auto. Cada uma só quando a função estiver ligada. *Precisa do Pedro: aprovar a
  emenda.*
- **D4 ★ Bancos e cartões** dos moldes de regex (RV.5). Pix recebido e saldo fora. *Precisa do Pedro:
  a lista de apps e 2–3 notificações de exemplo de cada.*
- **D5 ★ Agenda Google.** Leitura pela URL iCal secreta (sem OAuth); escrita fica fora. *Precisa do
  Pedro: confirmar que usa a agenda Google e colar a URL secreta (e a do calendário de aniversários,
  se quiser).*
- **D6 ★ Steam.** SteamID64 + lista de desejos pública + chave grátis do IsThereAnyDeal. *Precisa do
  Pedro: os três.*
- **D7 ★ TMDB.** Chave grátis + a lista de serviços que ele assina. *Precisa do Pedro.*
- **D8 ★ AniList.** Autorizar o OAuth uma vez (escrita só na lista dele). *Precisa do Pedro.*
- **D9 ★ Last.fm.** (a) **padrão:** ligar o Spotify direto ao Last.fm (zero código; o scrobbler MPRIS
  do PC só para o que não for Spotify); (b) scrobbler próprio para tudo. *Precisa do Pedro: conta e
  chave grátis.*
- **D10 ★ Tuya.** tinytuya local no `magi-casa`, sem Home Assistant. *Precisa do Pedro: comprar 2–3
  tomadas/lâmpadas (~R$ 50–80 cada) e criar a conta de desenvolvedor Tuya para tirar a `local_key`.*
  Fica por último na entrega.
- **D11 Porteiro.** Cota 6/dia, 20 min entre falas, `agora` fora da cota. No silêncio (plataforma D11)
  o push segura tudo, **salvo alerta INMET vermelho**; laranja no silêncio vai sem som. Revisar com o
  Conselho depois de 2 semanas de registro.
- **D12 Revisão FSRS.** Momentos: espera viva, PC ligado sem jogo e ocioso, botão no celular; 5 cartões
  por dia. O FSRS substitui o SM-2 na aula da plataforma R3.3 (uma emenda de uma linha naquele SDD).
- **D13 API sob pedido.** Os usos pagos da tabela acima debitam do teto do **modo nuvem** (US$ 2), pois
  são interativos; teto por pedido US$ 0,02 e por mês US$ 0,50 para este SDD. O sub-teto "lote" (US$ 1)
  só recebe a queda em cascata de jobs noturnos (plataforma R4.5).
- **D14 Originais.** Nota fiscal e garantia guardam o original (cifrado, é o ponto delas); boleto,
  receita e capturas de tela guardam só o texto, salvo "guarda o original". Teto de 5 GB para originais;
  aviso a 80%.
- **D15 Segundo cérebro nativo.** Tabelas da Ayanami; Karakeep/Readeck só como plano B se ele quiser
  app de leitura próprio.
- **D16 Papel de parede.** (a) **padrão:** rosto 2D com o `Animador` do app (barato em bateria); (b) o
  chibi 3D do pet em WebView (mais caro; só depois do MVP do pet e de medir bateria).
- **D17 ★ Android Auto.** Só se o Pedro tiver carro com AA; exige "fontes desconhecidas" no modo dev
  do AA (app fora da Play Store). *Precisa do Pedro: confirmar o carro.* Fica por último.
- **D18 ★ Voz com humor.** *Precisa do Pedro: ouvir 5 amostras e escolher* (inclui o sussurro da
  madrugada).
- **D19 Lojas que bloqueiam IP de datacenter** (Amazon, Mercado Livre). (a) **padrão:** HTTP leve do
  node 2 com falha visível; (b) se o spike S2 mostrar bloqueio, a leitura dessas lojas passa ao PC (IP
  residencial), como a legenda do YouTube.
- **D20 Rastreio.** Endpoint do app dos Correios + páginas públicas; agregador pago (TrackingMore) fica
  fora.

- **D21 Biblioteca de jogos no PC** (Pedro, 2026-11-09). Módulo `magi/games/`, tabelas no magi-pg
  (migração `magi/memory/migrations/007_jogos.sql`), tools no agente local. A `backlog` do servidor
  (`ayanami/mcp_tools/lazer.py`) vira depois um espelho de leitura para o celular.
- **D22 Brecha sem porteiro.** Até a IN1.1, a iniciativa de jogo usa `GameWatcher` + `ProactiveSink` e uma
  cota própria no magi-pg; quando o porteiro sair, passa a pedir a ele.
- **D23 Gosto separado do status.** Coluna `gosto` (−2 a +2) ao lado de `status`: RDR2 é `zerado` e
  `gosto = +2`.
- **D24 `nunca_abri` calculado.** Sai de `Playtime = 0`; só é gravado quando ele fala.
- **D25 Coleções da Steam.** Favoritos = gosto inferido (peso menor que a fala); Ocultos fora de indicação e
  lembrete.
- **D26 Cota única.** Lembrete de parado e pergunta de status somam **1 fala de jogo por dia**.
- **D27 Linux.** ProtonDB `borked` some da indicação; abaixo de `gold` vem com aviso.
- **D28 Seed do que ele já contou.** Zerados (RDR2 favorito, KCD2, Ghost of Tsushima, BG3, Clair Obscur,
  Metaphor, Subnautica) com fonte `fala`; os jogos citados em "gosto de" ganham `gosto = +1`; os gêneros
  viram peso de tag.
- **D29 HLTB nesta onda** (Pedro, 2026-11-09: "o d9 já entra agora").

## O que precisa do Pedro (resumo)

1. **Contas e chaves (grátis):** IsThereAnyDeal + SteamID64 com lista pública (D6), TMDB + serviços
   assinados (D7), AniList OAuth (D8), Last.fm (D9), URL iCal secreta da agenda Google (D5).
2. **Dados uma vez:** CEP/UF/município (D1); aniversários e datas importantes; validades (CNH, final da
   placa e UF) e manutenções da casa (RV.10); links da lista de desejos (RV.3).
3. **App:** aprovar as permissões novas (D3), escolher casa/fora (D2) e os bancos/cartões com exemplos
   (D4).
4. **Escolhas:** amostras de voz (D18); confirmar carro com Android Auto (D17).
5. **Hardware:** tomadas/lâmpadas Tuya e conta de desenvolvedor (D10), quando quiser.

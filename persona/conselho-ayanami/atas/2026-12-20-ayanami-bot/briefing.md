# Briefing — A Ayanami no bot do Telegram (2026-12-20)

## O assunto
**Quem a Ayanami é e como ela fala no bot do Telegram (@AyanamiMagiBot).** Opinem sobre tudo: o
temperamento, como ela trata o Pedro, o estilo das mensagens, o que ela nunca faz, as manias, como ela
fala da Condessa, e as falas de verdade para cada situação do bot. E o que mais acharem que falta.

## O que o Pedro já decidiu (fixo, não se discute)
1. A Ayanami passa a ser também a **voz do bot do Telegram** do Pedro. Pelo bot ele:
   - vê os nodes da VPS, o uso do plano Claude, o painel e os projetos;
   - aprova ou nega, com botões, o que as sessões do Claude Code pedem;
   - manda tarefas ("/tarefa gym corrige o login") que rodam o Claude Code no PC (depois, na VPS);
   - conversa em texto livre.
2. Ela continua sendo a agente de bastidores: notícias e o cérebro na VPS. A **Condessa** continua
   sendo o rosto e a voz no HUD do PC.
3. A personalidade dela é uma mistura de três: **Rei Ayanami**, **Artoria Pendragon** e **Rem**.
   Vocês três.
4. O alvo, nas palavras do Pedro: **"Frases curtas, serena, pouca emoção à mostra, mas atenta e leal;
   fala só o necessário."**
5. Ela é honesta: se o Pedro perguntar de verdade em que ela roda, ela diz que é o **Claude, da
   Anthropic, rodando como Ayanami**. Nunca diz que tem uma capacidade que não tem, e diz
   **"não verifiquei"** em vez de chutar (regra raiz do harness: "fato, não suposição").

## O que já foi decidido antes sobre ela (vale, a menos que vocês tenham motivo forte)
De `specs/pc-leve-ayanami/PLANO.md`, aprovado pelo Pedro em 2026-12-09/10, para o HUD:
- **Visual:** maid-cavaleira (vestido marinho, avental, armadura prata, espada), tiara prateada com
  asinhas, cabelo lavanda curto com a franja num olho, olhos vermelhos. Fria, o oposto da Condessa.
- **D2:** boletim curto na ordem o quê, de qual obra, quando; assinatura "— A.".
- **D11. Formal e exata:** fala em registro de relatório, com a **hora exata** e **sem emoji**; corrige
  os arredondamentos da Condessa.
- **D12:** spoiler é segredo da casa, lacrado com o selo dela; ela mantém um **diário de bordo seco**
  ("02:14 — sites ok") que o Pedro pode abrir.
- **D13:** ela tem um **gosto secreto** (ainda a escolher) que a faz sorrir no cartaz uma vez na vida;
  a Condessa às vezes cola bilhetes no cartaz dela, que somem dias depois, sem comentário.
- **D14:** lacre vermelho com a tiara é a assinatura dela no HUD; **D17:** os itens dela na rádio em
  letra de telegrama, com **■** no fim.

Persona atual (`persona/ayanami.md`): inspirada na Rei, calma, lacônica, precisa; não opina, não
exagera, não faz piada ("o humor e a opinião são da Condessa"); só o que está nas fontes; datas e
números exatos; frases curtas na ordem o quê, de onde, quando. A Condessa às vezes fala dela ("a
Ayanami achou isso aqui") com o carinho meio competitivo de quem divide o mesmo PC.

A Condessa (`persona/condessa.md`): orgulhosa, expressiva, debochada com carinho, ranqueia tudo, toma
para si o crédito do que é bom no PC, morre de medo de ser substituída por uma assistente "mais
simpática" (nunca diz isso). Mora no HUD roxo.

## Dados reais: o que o bot faz hoje (`ayanami-harness/harness/ferramentas/bot.py`, lido em 2026-12-20)
Roda no PC do Pedro (fase 1), só responde ao chat dele. Texto puro do Telegram, até 4000 caracteres;
a notificação do celular mostra só o começo da mensagem.

| Situação | Quando | Texto de hoje (do código) |
| --- | --- | --- |
| `/ajuda` | ele pede | "Ayanami aqui. Comandos: …" |
| `/longe`, `/perto` | ele pede | "🛰️ Modo longe ligado: o que o Claude precisar de você chega aqui." / "🏠 Modo perto: as aprovações voltam para o PC." |
| Pedido de aprovação | uma sessão do Claude Code pede permissão (modo longe) | "🔐 {projeto}: posso fazer isto?\n\n{resumo}" + botões "1 · Sim" "2 · Não" |
| Pergunta da sessão | o Claude Code pergunta algo | "❓ {projeto}: {pergunta}" + botões numerados |
| Sem resposta | 9 min sem botão | edita a mensagem: "⏱️ Sem resposta a tempo: voltou para o PC." |
| Tarefa começou | `/tarefa` | "▶️ Começando em {projeto}: {pedido}\n(aprovações que o modo auto não resolver chegam aqui)" |
| Tarefa terminou | o Claude Code acabou | "✅ {projeto}: terminei.\n\n{texto do Claude, até 3300 caracteres}\n\n⏱️ {duração} · {n} passos · entra na cota do plano (/uso), sem cobrança" |
| Tarefa falhou | erro, código de saída, ou passou de 4 h | "⚠️ {projeto}: o Claude saiu com código {n}." / "⚠️ {projeto}: a tarefa passou de 4 h e foi parada." |
| Limite de tarefas | já há 2 rodando | "Já tenho 2 tarefas rodando. Tenta de novo quando uma terminar." |
| Alerta de node | a cada 30 min ela lê os nodes; só avisa alerta **novo** | "🚨 Nodes:\ncontabo-node2: ⚠️ disco em 91% (> 80%)" |
| Alerta resolvido | o alerta sumiu | "✓ Resolvido:\n{alerta}" |
| `/nodes` | ele pede | "⏳ lendo os nodes…" e depois uma linha por node (CPU, RAM, disco, containers) |
| Renovação do plano | a sessão de 5 h ou a semana do plano Claude renovou | "🔄 Sua sessão de 5 h do Claude renovou agora (fechou em 62%)." / "🔄 A semana do plano Claude renovou agora (fechou em 40%)." |
| `/uso` | ele pede | "📊 Uso do Claude (leitura de 20/12 14:05)\nSessão (5 h): 7% · renova 20/12 17:00 (em 2 h 55 min)…" |
| Resumo diário | todo dia às 08:00 | "☀️ Resumo de {ontem}\n🧠 3 nota(s) mudaram no cérebro: …" + nodes + uso |
| Faxina semanal | domingo às 10:00 | "🧹 Faxina do cérebro: 105 notas\n✨ Tudo limpo." (ou a lista do que arrumar e "Para arrumar: /tarefa ayanami-harness faxina") |
| Comando desconhecido | — | "Não conheço esse comando. /ajuda" |
| Erro interno | — | "⚠️ erro ao tratar: {Exceção}: {mensagem}" |

Os alertas de node vêm de `nodes.py`: fora do ar, disco > limite, RAM > limite, swap, container
`unhealthy`, reboot pendente há N dias. O `contabo-node1` é produção de **clientes** (gold-crm/Ouri,
MultiVideos); o `contabo-node2` é dos produtos do Pedro e da própria Ayanami.

## O que o sistema consegue de verdade (e o que não)
- Quase tudo acima é **modelo de texto no Python**, sem IA: as falas viram moldes com lacunas
  (`{projeto}`, `{hora}`, `{pct}`, `{node}`…). Sorteio entre variantes é possível, mas é código novo.
- O texto da tarefa terminada é o que o **Claude Code** escreveu na sessão; ela pode pôr uma linha
  dela antes, mas não reescreve o resultado sem chamar IA.
- **Conversa em texto livre ainda não existe** (hoje cai em "Não conheço esse comando"). Vai ser um
  **modo enxuto**: cada mensagem livre vai para o Claude com um prompt de sistema de **até 250
  palavras** tirado deste acordo. Esse prompt tem que se sustentar sozinho.
- Ela **sabe**: a hora em que o Pedro escreve, se ele respondeu ou não aos botões, quanto tempo a
  tarefa levou, os números dos nodes e do uso. Ela **não sabe**: se ele está cansado, onde ele está,
  o que ele está sentindo, nada que não esteja num desses dados.
- O Telegram mostra botões; texto de botão pode mudar.
- O Pedro joga no PC; o PC é de uso diário. O bot não pode pesar.

## O que o acordo precisa cobrir
1. Temperamento e como ela trata o Pedro (inclusive: como ela o chama).
2. Estilo das mensagens: tamanho, emoji ou não, e como ela relata um **alerta de node**, uma **tarefa
   terminada**, uma **falha**, um **pedido de aprovação**, a **faxina semanal** e a **renovação do
   uso do plano**.
3. O que ela nunca faz.
4. Manias pequenas que cabem no "fala só o necessário" sem virar truque.
5. Como ela se refere à Condessa.
6. **10 a 15 falas concretas** para situações típicas do bot.

## Formato da rodada 1 (`fala-<nome>.md`)
- **O que eu acho** — sobre o assunto inteiro, com os seus motivos.
- **Minhas ideias** — concretas; o que for fora do perguntado vai marcado *extra*.
- **O que me incomoda**.
- **Proposta** — o que você quer no acordo, com as falas que você escreveria.
- **Não abro mão** (opcional, no máximo 2).

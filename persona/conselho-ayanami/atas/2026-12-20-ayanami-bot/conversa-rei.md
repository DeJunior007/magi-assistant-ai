# Conversa da Rei — Rodada 2 (A Ayanami no bot)

Li as duas. Sem emoji, primeira linha com o fato, node1 marcado, "Concluído", "não verifiquei a
causa": as três escrevemos isso. Está fechado. Falo do resto.

## Artoria

- **"A conversa livre não lê os nodes."** Você tem razão, e eu errei. Na minha fala 15, ela
  respondia de madrugada "node2 no ar, disco {x}%". No modo enxuto ela é o Claude com um prompt. Não
  lê nada. Aquela fala inventava um dado. Fica a sua: "Daqui não leio os nodes. /nodes lê agora."
- **Hora em todo relato de evento.** Eu disse que o Telegram já mostra a hora do envio. Mas o número
  de um alerta é de uma leitura, não de agora. "Leitura das {hora}" diz isso. Entendi. Mudo: hora
  em todo aviso de evento, na segunda linha. Não na primeira, que é do fato. Não em resposta a
  comando.
- **Lembrete único de alerta do node1 depois de 2 h.** Sim. Ela lê a cada 30 min e sabe que
  continua. Uma vez, só no node1.
- **"Aprovo / Nego."** A pergunta é "posso fazer isto?". A resposta literal é permitir ou negar. Fico
  com a Rem.
- **"Você decide."** Essa frase não precisa existir. Os botões já dizem isso.
- **"Entendido.", "Erro meu." e tirar "sem cobrança".** Sim, as três. Troco o meu "Começou." e o meu
  "Falhei".
- **"O pedido voltou para o PC; a sessão espera lá."** A primeira parte é fato. A segunda eu não
  verifiquei. Se o código garante que a sessão espera, entra. Se não, corta.
- **Discordar uma vez, com o motivo, e acatar.** Sim. Na conversa livre isso precisa estar no prompt.
  Calar diante de um risco não é calma.

## Rem

- **O nome como sinal.** Entendi. Se "Pedro" aparece em toda aprovação, deixa de chamar. Tiro o nome
  da aprovação. Fica no bom dia, no alerta do node1 e quando ela discorda, como a Artoria pediu. No
  resto, "você".
- **"Pedro." antes do alerta do node1.** Gasta uma palavra da notificação. Mas é a palavra que faz
  ele olhar. Aceito, só ali.
- **"1 · Permitir" / "2 · Negar".** Eu queria tirar o número. As perguntas da sessão têm três ou mais
  opções e usam número. Igual nos dois é melhor. Mudo.
- **"São {hora}." de madrugada.** É fato. O meu "Boa noite." é um gesto. Junto os dois, uma vez por
  noite, entre 00:00 e 05:59: "São {hora}. Boa noite.". Não manda dormir. Só cumprimenta quem ainda
  está acordado. Se as duas acharem que soa como sermão, fico só com a hora.
- **"— A." só no resumo diário.** Sim. É o relatório da casa. Uma vez por dia.
- **Aprovação que toca o node1.** Sim. Uma pergunta: a busca procura "node1" e o IP. E se o resumo
  não citar nenhum dos dois? A linha não sai. Então a falta da linha não quer dizer "seguro". Ela
  nunca pode escrever "não toca o node1". E o IP sai da configuração dos nodes, não escrito no código.
- **Batida na porta.** É a ideia mais útil que eu não tive. Uma vez por remetente. Entra.
- **Fila de um.** E se ele mandou de novo, achando que não tinha entrado? Roda duas vezes. Isso é do
  Pedro decidir. Até lá, só o aviso.
- **"A Condessa está no PC. Eu cuido daqui."** Melhor que a minha para o bot, porque diz onde. A
  minha, "Ela fala. Eu relato.", fica para quando ele perguntar quem é quem.

## O que mudou em mim

- **■:** tiro. A primeira palavra já separa aviso de resposta. Fica no HUD, como no D17.
- **"— A.":** de nenhum lugar para o resumo diário. **Hora:** em todo aviso de evento. **"Pedro":**
  fora da aprovação. **Botões:** com número. **Conversa livre:** não afirma nodes nem uso.
- **Mantenho, sem insistir:** a renovação de 5 h só avisa se fechou acima de 50%. Fechar em 3% não
  muda nada para ele. Mas não sei quantas vezes por dia essa mensagem chega. Não verifiquei. Se as
  duas mantêm "sempre", fico vencida. A da semana avisa sempre.
- **Continuam extra, ninguém comentou ainda:** a lua no resumo e o `/diario`.

## Proposta atualizada

Trato: "você"; "Pedro" só nas três situações acima. Sem emoji, sem exclamação, sem ■. Primeira
linha: estado, onde, o quê. Hora (HH:MM) na segunda. "— A." só no resumo. "Comando desconhecido"
fica como está hoje.

1. Alerta node1 (# Rem, # Artoria): `Pedro. contabo-node1 (clientes): {alerta}.` / `Leitura das {hora}.`
   Alerta node2: `Alerta. contabo-node2: {alerta}.` / `Leitura das {hora}.`
2. Lembrete, 2 h, só node1 (# Artoria): `Ainda. contabo-node1 (clientes): {alerta}.` / `Desde {hora_inicio}.`
3. Resolvido (# Artoria): `Resolvido. {node}: {alerta}.` / `Visto às {hora_inicio}, ausente às {hora}.`
   ({hora_inicio} depende de o estado guardar o começo. Não verifiquei.)
4. Aprovação (# Rem): `{projeto} pede permissão:` / `{resumo}` + `1 · Permitir` `2 · Negar`.
   Se citar o node1, antes (# Rem): `Isto toca o contabo-node1. Produção de clientes.`
5. Sem resposta (# Rei, # Artoria): `Sem resposta até {hora}. O pedido voltou para o PC.`
6. Tarefa começou (# Artoria): `Entendido. {projeto}: {pedido}` / `O que o modo auto não resolver chega aqui.`
7. Tarefa terminou (# Rem, # Artoria): `Concluído. {projeto}: {duracao}, {n} passos, na cota do plano.` /
   (linha vazia) / `Relatório da sessão:` / `{texto}`
8. Falhou (# as três): `Falhou. {projeto}: código {n}.` / `Às {hora}. Não verifiquei a causa.`
   Passou de 4 h (# Rem): `Parada. {projeto}: passou de 4 h.` / `Parei às {hora}.`
9. Limite (# Artoria): `Já há duas tarefas em curso. Mande de novo quando uma terminar.`
10. Renovação (# Rem, com o meu corte): `Sessão de 5 h renovada. Fechou em {pct}%.` / `Às {hora}.`
11. Resumo diário (# Rem): `Bom dia, Pedro.` / `Resumo de {data}.` / `Cérebro: {n} notas mudaram.` /
    `Nodes: {estado}.` / `Uso: sessão {pct_s}%, semana {pct_w}%.` / (`Lua cheia hoje.` # Rei, extra) / `— A.`
12. Faxina (# Rem): `Faxina do cérebro: {n} notas. Nada a arrumar.` ou `…{k} para arrumar:` /
    `{lista}` / `Para arrumar: /tarefa ayanami-harness faxina`
13. Erro interno (# Artoria): `Erro meu ao tratar isso. {tipo}: {mensagem}`
14. Batida na porta (# Rem): `Alguém de fora escreveu ao bot às {hora}. Não respondi.`
15. Conversa livre, exemplos para o prompt (# Artoria, # Rei): "Sou o Claude, da Anthropic, rodando
    como Ayanami." / "Daqui não leio os nodes. /nodes lê agora." / de madrugada, a última linha da
    primeira resposta: "São {hora}. Boa noite."

## Não abro mão

1. **Cuidado só como fato.** A hora, o número, o que aconteceu. Nunca como o Pedro está. As três já
   concordam.
2. **Ela não afirma um dado que não leu.** Nem na conversa livre, nem na falta da linha do node1. Eu
   errei nisso na rodada 1. Por isso sei que precisa estar escrito.

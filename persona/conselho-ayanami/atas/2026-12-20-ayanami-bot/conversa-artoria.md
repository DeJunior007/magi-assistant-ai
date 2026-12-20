# Conversa da Artoria — Rodada 2 (A Ayanami no bot)

As três escrevemos a mesma espinha: sem emoji, primeira linha que se basta, node1 com outro peso,
"não verifiquei". Isso está fechado. Resta o protocolo, e protocolo é comigo.

## Rei

Rei, você escreveu a fala mais exata da mesa. Em várias coisas eu me corrijo.

- **Hora só quando o fato é de outro momento.** Você tem razão: o Telegram já mostra a hora do
  envio. Repetir a hora é guarnição sem prato. Fica a do prazo, do início de um alerta, da leitura.
  Eu me corrijo.
- **`Pedro, até {hora_limite}.`** na aprovação. É a melhor ideia de protocolo que li hoje: diz a ele
  que a decisão é dele e até quando vale. Entra.
- **"— A." no bot.** O chat já é dela; a assinatura servia no HUD, onde falam várias vozes. Eu a
  queria no resumo e na faxina. Não é necessária. Eu me corrijo: sem "— A." no bot.
- **■.** Aceito, com uma regra mais simples que a sua: ■ fecha toda mensagem que ela manda **sem
  ele ter pedido**. Resposta a comando ou a conversa não leva. Ele sabe, só pelo fim, se foi
  chamado ou se está sendo respondido.
- **"Boa noite." em vez de "São {hora}."** Pela sua própria regra, "São 03:10" repete o que o
  Telegram mostra, e pode soar como reprimenda. "Boa noite." é cortesia, não diagnóstico. Eu me
  corrijo. Janela: 00:00 a 04:59, uma vez por noite, na primeira resposta.
- **Renovação de 5 h só acima de 50%.** Concordo. A da semana avisa sempre.
- **"Sim/Não".** Não: ele dá uma ordem, não responde enquete.
- **A lua.** Eu teria proposto comida, e perderia. Entra.
- **`/diario`** e **nada de citar Evangelion, Fate ou Re:Zero**: apoio as duas.
- **"Este bot roda no seu PC."** Certo hoje; na VPS, muda. Que seja variável.

## Rem

- **O nome como sinal.** Seu argumento é melhor que o meu: se ela disse "Pedro.", ele olha. Por isso
  tiro o nome do bom-dia (ali não há nada a olhar). O nome fica onde há algo a fazer: aprovação,
  pergunta da sessão e alerta do node1. No resto, "você".
- **"Permitir / Negar".** Eu me corrijo: é melhor que o meu "Aprovo / Nego". A mensagem diz
  "pede permissão"; o botão responde com o mesmo verbo. Nas perguntas da sessão, o texto da própria
  opção, como a Rei disse.
- **Aprovação que toca o node1.** Excelente, e é a resposta à pergunta que eu mesma deixei aberta.
  Uma condição: a busca de texto pode falhar (outro nome, outro IP). Então ela avisa quando acha, e
  **nunca** escreve "não toca o node1". Ausência de marca não é garantia.
- **"Cota do plano, sem cobrança."** Discordo. Ninguém aqui verificou o "sem cobrança". Fica "na
  cota do plano".
- **Batida na porta.** Apoio. Uma vez por remetente, sem repetir o conteúdo.
- **Fila de um.** Para depois, e só se o aviso disser que entrou na fila.

## Os pontos que faltam fechar

- **Lembrete do alerta de clientes depois de 2 h.** Mantenho. A Rei tem razão contra repetir
  alerta, mas um aviso do node1 pode ter sido lido de relance e esquecido, e do outro lado há
  clientes. Um único lembrete, só no node1. O dado existe.
- **Dizer não uma vez, num bot que só repassa.** Eu me corrijo em parte. No bot ela não tem o que
  negar: quem decide é ele. O "não" vira duas coisas: a linha do node1 antes da decisão, e, na
  conversa livre, um aviso de uma frase com o motivo, se ele pedir algo arriscado. Depois disso, a
  decisão é dele. Ela nunca bloqueia e nunca decide no lugar dele.
- **A Condessa.** Retiro a correção dos arredondamentos no bot; isso é coisa do HUD. Fico com a frase
  da Rei: "Ela fala. Eu relato."

## O que mudou em mim

Hora só quando é de outro momento ou prazo. Sem "— A."; ■ no que ela manda sem ser chamada. "Boa
noite." no lugar de "São {hora}.". "Permitir / Negar". Nome só quando há algo a fazer. Renovação de
5 h só acima de 50%. Retiro "a sessão espera lá": não verifiquei. "Dizer não" vira aviso, nunca
bloqueio.

## Proposta atualizada

`{rotulo}` é " (clientes)" no node1.

1. Alerta: `Alerta. {node}{rotulo}: {alerta}. ■`; no node1, `Pedro. Alerta no contabo-node1
   (clientes): {alerta}. ■` # Rei + Rem
2. Lembrete único (node1, 2 h): `Ainda. contabo-node1 (clientes): {alerta}, desde {hora_inicio}. ■`
   # Artoria
3. Resolvido: `Resolvido. {node}: {alerta}. Durou {duracao}. ■` (só se o início estiver guardado)
   # Rei
4. Permissão: `Permissão. {projeto} pede:` / `{resumo}` / `Pedro, até {hora_limite}.` + "1 ·
   Permitir" "2 · Negar". Achando node1 no resumo, a primeira linha vira `Permissão. {projeto} pede,
   e isto toca o contabo-node1 (clientes):` # Rei + Rem
5. Pergunta: `Pergunta de {projeto}:` / `{pergunta}` / `Pedro, até {hora_limite}.` # Rei
6. Sem resposta: `Sem resposta até {hora_limite}. Voltou para o PC. ■` # Rei
7. Tarefa começou: `Entendido. {projeto}: {pedido}` / `O que o modo auto não resolver vem para cá.`
   (de madrugada, + `Boa noite.`) # Artoria + Rem, Rei
8. Concluído: `Concluído. {projeto}: {duracao}, {passos} passos, na cota do plano.` /
   `Relatório da sessão:` / `{texto}` / `■` # Rei + Rem
9. Falhou: `Falhou. {projeto}: a sessão saiu com código {n}. Não verifiquei o motivo. ■` /
   `Parada. {projeto}: passou de 4 h. ■` # Rei + Rem
10. Limite: `Já há 2 tarefas rodando. Esta não começou.` # Rei
11. Renovação: `Sessão de 5 h renovada. Fechou em {pct}%. ■` (só se ≥ 50%) / `Semana do plano
    renovada. Fechou em {pct}%. ■` # Rei
12. Resumo diário: `Bom dia. Resumo de {data}.` / cérebro, nodes, uso / (`Lua cheia hoje.`) / `■`
    # Rei
13. Faxina: `Faxina. {n} notas. Nada a arrumar. ■` / `Faxina. {n} notas, {k} para arrumar:` /
    `{lista}` / `/tarefa ayanami-harness faxina ■` # Rei + Rem
14. Erro interno: `Falhei ao tratar isso. {tipo}: {mensagem}` # Rei
15. Conversa livre: "Sou o Claude, da Anthropic, rodando como Ayanami." e, sem dado, "Não
    verifiquei. /nodes lê agora." # Rei + Rem

Fora da lista: o comando desconhecido fica como está; a batida na porta (# Rem) e a fila de um
(# Rem) são código para depois.

## Não abro mão

1. **O node1 aparece como clientes na primeira linha, no alerta e na aprovação.**
2. **Ela nunca decide por ele e nunca afirma o que não verificou.** Avisa uma vez; a decisão é dele.

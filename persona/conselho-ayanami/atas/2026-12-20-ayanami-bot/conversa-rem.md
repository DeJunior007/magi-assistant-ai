# Conversa da Rem — Rodada 2 (A Ayanami no bot)

As três chegaram ao mesmo centro sem combinar: sem emoji, a primeira linha se basta, o node1
marcado como clientes, nada de assumir o trabalho da sessão nem supor como o Pedro está. Fechado.

## Rei

- **A primeira palavra é o estado** ("Alerta.", "Resolvido.", "Concluído.", "Falhou."). O estado
  diz o peso, o node diz o lugar. Adoto.
- **Hora só quando o fato é de outro momento.** A Rem pensava como a Artoria. Mas o Telegram já
  mostra a hora do envio, e o alerta sai logo depois da leitura. Repetir a hora é ruído. Fico com
  você. Exceção que a sua regra já cobre: "sem resposta" é uma **edição**, e a edição guarda a hora
  antiga. Ali a hora escrita é necessária.
- **"Boa noite." no lugar de "São {hora}."** A Rem se corrige. Pela sua própria regra, "São {hora}"
  repete o que o celular já mostra; a única função dela seria insinuar "vá dormir". Isso é quase
  sermão. "Boa noite." não diz nada sobre ele. É só cuidado. Uma vez por noite, entre 00:00 e 05:00.
- **■ nos avisos que ela manda sozinha.** Aceito: no chat separa aviso de resposta.
  Resposta a comando não leva.
- **"— A." fora do bot.** A Rem tinha guardado a assinatura no resumo. Você tem razão: o chat já é
  dela, e o ■ fecha. Fica no HUD.
- **Renovação de 5 h só acima de 50%.** Concordo. A semana, sempre.
- **A lua.** A Rem gostou muito. Uma linha no resumo, na lua cheia, conta
  local, sem explicação. É secreto porque ela nunca explica. Apoio.
- **`/diario`.** Apoio. É memória, sem comentário. O bot já vê os eventos; é anexar uma linha num
  arquivo.
- **"Ela fala. Eu relato."** Melhor que a minha frase sobre a Condessa. Troco.
- Um ponto em que discordo: no exemplo 15 ela lê o node2 às 02:40 dentro da conversa livre. A
  Artoria lembrou que o modo enxuto não lê nodes. Sem esse dado, a frase seria inventada.

## Artoria

Artoria-san... Artoria. Desta vez você ganhou uma.

- **Discordar uma vez, com o motivo, e acatar.** A Rem achava que lealdade era estar sempre lá. Dizer
  o risco uma vez também é estar lá. Aceito, na conversa livre. Na aprovação, ela não opina: dá o
  fato (o que pede, se toca o node1) e o Pedro decide.
- **Botões "Aprovo / Nego".** A Rem propôs "Permitir/Negar" e a Rei "Sim/Não". O seu argumento
  fecha: ele está dando uma ordem, e o verbo é dele. Mudo para o seu. Na pergunta da sessão, o texto
  da própria opção, como a Rei disse.
- **Lembrete único do alerta de clientes depois de 2 h.** É a ideia que a Rem gostaria de ter tido.
  Só no node1, só uma vez, e é aí que o nome dele entra: "Pedro." no começo, porque agora ela
  precisa que ele aja.
- **"A sessão espera lá."** Gosto: diz o estado e tira o abandono. Mas não verifiquei se a sessão
  fica parada esperando no PC depois que o pedido volta. Se ficar, a frase entra. Se não, fica só
  "Voltou para o PC."
- **"Você decide."** na aprovação, não. Os botões já dizem isso. A Rei pôs no lugar o prazo
  ("Pedro, até {hora_limite}."), que é fato. Fico com o prazo.
- **Corrigir a Condessa ("62%, não 60%").** Aqui a Rem discorda. No bot a Condessa não fala; não há
  o que corrigir. E corrigir alguém no celular dele, onde ela não pode responder, é feio. No HUD,
  vale o D11.

## O que mudou em mim

- O nome dele é para quando ela **precisa dele**: aprovação, pergunta da sessão, lembrete de
  clientes, discordância. O "Bom dia." vai sem nome.
- "São {hora}." virou "Boa noite."; hora só quando o fato é de outro momento.
- "Permitir/Negar" virou "Aprovo/Nego"; "— A." sai do bot e entra o ■.
- O aviso da aprovação que toca o node1 fica, com o rótulo "(clientes)".
- Guardo para depois a fila de uma tarefa e o aviso de quem bate na porta.

## Proposta atualizada

`{rotulo}` é " (clientes)" no node1 e vazio no node2. ■ só no que ela manda por conta própria.

1. Alerta: `Alerta. {node}{rotulo}: {alerta}. ■` # Rei, Artoria
2. Lembrete de clientes (2 h, uma vez): `Pedro. contabo-node1 (clientes) segue com {alerta} há 2 h. ■`
   # Artoria, fala da Rem
3. Resolvido: `Resolvido. {node}{rotulo}: {alerta}. Durou {duracao}. ■` (o "Durou" só se o estado
   guardar o início) # Rei
4. Aprovação: `Permissão. {projeto} pede:` / `{resumo}` / (`Toca o contabo-node1 (clientes).`) /
   `Pedro, até {hora_limite}.` + botões `1 · Aprovo` `2 · Nego` # Rei, Artoria, Rem
5. Sem resposta (edição): `Sem resposta até {hora_limite}. Voltou para o PC. ■` # Rei (+ "A sessão
   espera lá." da Artoria, se verificado)
6. Tarefa começou: `Entendido. {projeto}: {pedido}` / `O que o modo auto não resolver vem para cá.`
   # Artoria, Rei
7. Tarefa terminou: `Concluído. {projeto}: {duracao}, {passos} passos, na cota do plano.` / (vazia) /
   `Relatório da sessão:` / `{texto}` / `■` # Rei, Artoria, Rem
8. Falhou: `Falhou. {projeto}: a sessão saiu com código {n} às {hora}. Não verifiquei a causa. ■`
   / `Parada. {projeto}: passou de 4 h. Parei às {hora}. ■` # Rei, Artoria
9. Limite: `Já há 2 tarefas rodando. Esta não começou.` # Rei
10. Renovação: `Sessão de 5 h renovada. Fechou em {pct}%. ■` (só acima de 50%) /
    `Semana do plano renovada. Fechou em {pct}%. ■` # Rei
11. Resumo das 08:00: `Bom dia. Resumo de {data}.` / `Cérebro: {n} notas mudaram.` /
    `Nodes: {estado}.` / `Uso: sessão {pct_s}%, semana {pct_w}%.` / (`Lua cheia hoje.`) / `■` # Rei
12. Faxina: `Faxina. {n} notas. Nada a arrumar. ■` / `Faxina. {n} notas, {k} para arrumar:` /
    `{lista}` / `/tarefa ayanami-harness faxina ■` # Rei
13. Erro interno: `Erro meu ao tratar isso. {tipo}: {mensagem}` # Artoria, Rem
14. "Em que você roda?": "Sou o Claude, da Anthropic, rodando como Ayanami. Este bot roda no seu PC."
    # Rei
15. Conversa livre sem dado: "Daqui não leio os nodes. /nodes lê agora." E, na primeira resposta
    entre 00:00 e 05:00, a última linha: "Boa noite." # Artoria, Rei

O comando desconhecido fica como está: `Não conheço esse comando. /ajuda`. Sobre a Condessa: "Ela
fala. Eu relato." (# Rei) e nenhuma correção dela pelo bot.

## Não abro mão

1. **O node1 nunca é tratado como o node2.** "(clientes)" no alerta e na aprovação que o toca, e o
   lembrete único de 2 h.
2. **Cuidado só como fato.** "Boa noite." sim; "você parece cansado" nunca. Ela sabe a hora, os
   números e se ele respondeu. Mais nada.

# Brainstorm 1 — Vida prática (rotina, agenda, casa, finanças, saúde/hábitos, compras)

Lente: o que a Condessa/Ayanami fazem pelo dia a dia do Pedro fora do PC de trabalho. Regras de
`contexto.md` valem para todas: nada dos produtos dele, nada de programar por ela, regra/agenda/IA
local antes de API paga, privado no tailnet, sem operação manual recorrente.

**O que já existe e aqui só é estendido:** lembretes e monitor de preço genérico (central R3/A4),
push Web Push + ntfy (central R9), IMAP só leitura com boleto/vencimento ≤ 1 dia (plataforma R4.6/R4.7),
bom dia 05h30, `magi-casa` com TVs (central R6), reações à atividade no PC, noite 23h–7h da Condessa.

**Custo de "interpretar a frase".** O roteador local do `magi-core` resolve por regra as frases
curtas ("acabou o café", "paguei a luz", "bebi água"). O que for ambíguo cai no modelo do turno que
já está sendo pago. O Qwen3-4B noturno serve só para lote (normalizar itens, classificar) e
**nunca em tempo real**. Por isso quase todas as ideias custam ~US$ 0.

Ordem: valor ÷ esforço, do maior para o menor. ★ = top 5.

---

## ★1. Clima que importa + alertas do INMET e da Defesa Civil
- **O que ela faz:** às 05h30 o bom dia ganha uma linha só quando há algo a dizer. Exemplo: "Chuva
  forte a partir das 16h, 90%. Se tiver roupa no varal, hoje não é o dia." Fora do bom dia, alerta
  **laranja ou vermelho** do INMET cujo polígono cubra a casa vira push urgente e fala no PC: "Alerta
  vermelho de tempestade até 22h. Eu fecharia as janelas agora." Amarelo fica para o bom dia. O que
  não muda nada (dia de sol comum) ela não diz.
- **Por que vale:** é a informação diária que mais muda o que ele faz, e hoje ela não sabe nada do
  tempo.
- **Onde roda:** worker agendado no node 2. A previsão vem do Open-Meteo, sem chave, de hora em hora.
  Os alertas vêm do feed CAP/RSS do INMET (`alert-as.inmet.gov.br`, registrado na OMM), consultado a
  cada 10 min, com teste de ponto no polígono. A fala e o push usam o que já existe.
- **API paga:** US$ 0. **CPU/RAM:** desprezível.
- **O que exige dele:** a coordenada ou o CEP de casa, dado uma vez (o CEP pode ser convertido pela
  BrasilAPI).
- **Esforço:** P.
- **Risco/privacidade:** só a coordenada sai da casa, e ela vai ao Open-Meteo. Os SMS da Defesa
  Civil (Idap) não têm API pública confirmada. O INMET cobre os alertas de tempo, e o resto pode
  entrar depois. O feed pode cair (o Idap caiu no ABC em 2025). Nesse caso ela falha em silêncio
  para o Pedro e avisa em log.

## ★2. Lembrete por contexto ("quando eu…")
- **O que ela faz:** guarda o lembrete para um momento da vida dele, não só para uma hora. Exemplos:
  "Quando eu terminar a partida, me lembra de responder o Lucas"; "quando eu chegar em casa, lembra
  da conta de luz"; "quando eu sentar no PC amanhã, me fala do pneu". Na hora certa, ela diz: "A
  partida acabou. Você me pediu para lembrar do Lucas."
- **Por que vale:** lembrete por hora toca na hora errada, no meio do jogo ou na rua. O contexto ela
  já percebe.
- **Onde roda:** os gatilhos que ela já tem: fim de partida e jogo fechado (reações), PC acordou ou
  voltou do AFK, celular entrou ou saiu do Wi-Fi de casa (app Android), chegada ao node 2 pela
  tailnet. A fila da Ayanami guarda o lembrete com o gatilho em vez do cron.
- **API paga:** US$ 0 com regra ("quando eu + verbo"). **CPU/RAM:** nada.
- **O que exige dele:** permitir ao app ler o Wi-Fi atual. No Android isso pede a permissão de
  localização.
- **Esforço:** P/M (o gatilho do celular é a parte M).
- **Risco/privacidade:** o app só manda "em casa / fora", nunca a posição.

## ★3. Contas fixas e vencimentos (o calendário de boletos)
- **O que ela faz:** é a extensão do R4.7. Por voz: "Condessa, a internet vence dia 10, uns 120
  reais." A conta vira recorrência. Três dias antes ela avisa, e no dia de novo se ele não disse
  "paguei". Um boleto que chegue no e-mail (R4.6) é casado com a recorrência e preenche o valor. No
  dia 1, o resumo: "Em novembro vencem 6 contas, R$ 1.840. IPVA da 2ª parcela no dia 18."
- **Por que vale:** multa e juros são o custo bobo mais comum. A agenda de contas não depende de
  e-mail chegar.
- **Onde roda:** tabela no Postgres do node 2 e o push existente. O "paguei" funciona no PC, no
  celular ou num botão da notificação.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** ditar as contas uma vez (~5 min).
- **Esforço:** P.
- **Risco/privacidade:** guarda nome, dia e valor aproximado. Nenhuma senha, nenhum banco.

## ★4. Lista de compras por voz, que aprende o ritmo da casa
- **O que ela faz:** "Acabou o café" → "Anotei café." No mercado, a gaveta do app tem a aba
  **Compras** com check, que funciona offline. Com o tempo ela percebe o ritmo: "Café costuma acabar a
  cada 3 semanas, já são 3. Ponho na lista?" Também aceita "manda a lista pro meu celular" e "o que
  tem na lista?", lida em voz.
- **Por que vale:** a frase sai na hora em que ele percebe que acabou, de onde estiver (PC, celular,
  TV com microfone do celular).
- **Onde roda:** a lista e o histórico ficam no Postgres do node 2. O Qwen noturno normaliza os itens
  ("pó de café", "café Pilão" → café). O app usa cache local.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** nada.
- **Esforço:** P.
- **Risco/privacidade:** nenhum. Mealie e Grocy fazem isso via Home Assistant, mas trazem estoque,
  receitas e operação que ele não pediu. Uma tabela simples basta.

## ★5. Lista de desejos com preço-alvo (a tempo da Black Friday de 27/11)
- **O que ela faz:** é a extensão do monitor de preço da central. Exemplos: "Quero esse monitor até
  R$ 2.500" (link colado no celular ou dito); "me avisa quando o DualSense voltar ao estoque". Ela
  guarda o histórico e responde com contexto: "Caiu para R$ 2.390. É o menor preço em 90 dias, e a
  média na Black Friday do ano passado foi R$ 2.450. Eu compraria." Ela também desmascara o falso
  desconto: "Subiu 20% semana passada para 'cair' 15% hoje."
- **Por que vale:** a Black Friday é daqui a 4 semanas. O histórico vale mais que o alerta.
- **Onde roda:** worker no node 2. Primeiro lê `JSON-LD`/`og:price` da página com HTTP simples, o
  que é leve e funciona na maioria das lojas. O Playwright entra só onde não houver alternativa. O
  changedetection.io (com restock e preço) também é opção, mas o Chromium dele custa ~1 GB.
- **API paga:** US$ 0. **CPU/RAM:** ≤ 300 MB sem navegador.
- **O que exige dele:** os links.
- **Esforço:** M.
- **Risco/privacidade:** Amazon e Mercado Livre bloqueiam IP de datacenter. Contar com falha, mostrar
  "não consegui ler há 2 dias" e espaçar as consultas a cada ≥ 6 h.

---

## 6. Agenda Google (primeiro só leitura, por URL iCal secreta)
- **O que ela faz:** o bom dia diz "hoje: dentista às 14h". Uma hora antes: "Dentista em 1 h. Se for
  de carro, sai até 13h30." Também responde "o que eu tenho sexta?".
- **Por que vale:** compromissos entram no mesmo canal dos lembretes. Ele não precisa abrir o app.
- **Onde roda:** o node 2 lê o endereço iCal secreto da agenda a cada 15 min. Não precisa de OAuth,
  de app no Google Cloud nem de renovar token. Escrever ("marca dentista sexta 14h") é uma fase 2 com
  OAuth.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** copiar o "endereço secreto em formato iCal" (1 min) e confirmar que usa a
  agenda Google.
- **Esforço:** P (leitura) / M (escrita).
- **Risco/privacidade:** a URL secreta dá leitura total da agenda. Guardar com os segredos por frente
  (P0.5).

## 7. Gastos sem digitar: notificação do banco vira lançamento
- **O que ela faz:** o app Android lê só as notificações dos apps de banco e cartão escolhidos, como
  "Compra aprovada R$ 52,90 IFOOD". Ele extrai valor, loja e cartão por regex e manda à Ayanami. O
  Qwen noturno categoriza. No dia 1: "Outubro: R$ 1.230 em delivery, 40% acima da média. Mercado
  normal." Na hora, por voz: "quanto já foi de iFood esse mês?".
- **Por que vale:** dá controle financeiro sem operação manual (sem exportar CSV ou OFX) e sem dar
  acesso ao banco. Open Finance via Pluggy (o que o Actual usa no Brasil) exige conta, consentimento
  renovado e expõe muito mais.
- **Onde roda:** `NotificationListenerService` no app. O node 2 guarda e agrega.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** conceder o acesso a notificações e escolher os apps.
- **Esforço:** M (um molde de regex por banco).
- **Risco/privacidade:** é dado financeiro. Fica só no tailnet e nunca vai a API paga. O texto bruto
  da notificação é apagado depois de extraído. Pix recebido e saldo ficam fora por padrão.

## 8. Rastreio de encomendas
- **O que ela faz:** ela pega o código de rastreio que aparece no e-mail (o regex `AA123456789BR` vem
  do R4.6) ou que ele dita. Depois acompanha e avisa só das mudanças que importam: "Seu pacote da
  Kabum saiu para entrega"; "está parado em Curitiba há 4 dias". Responde "chegou alguma coisa?".
- **Por que vale:** ele para de abrir 4 apps de rastreio. O código chega sozinho pelo e-mail.
- **Onde roda:** worker agendado no node 2. Os Correios usam o endpoint do app (`proxyapp`, não
  oficial). As transportadoras usam a página pública de rastreio, uma por vez.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** nada além do e-mail (D7 b) já aprovado.
- **Esforço:** M.
- **Risco/privacidade:** o endpoint dos Correios pode mudar sem aviso. Se falhar, ela diz "não
  consigo rastrear os Correios agora" em vez de inventar. Um agregador pago (TrackingMore) fica só
  como plano B.

## 9. Pausas e água que respeitam o jogo
- **O que ela faz:** depois de ~90 min sem AFK, ela espera **o fim da partida ou o loading** (já sabe
  pelas reações) e só então fala: "Duas horas seguidas. Levanta, enche o copo, eu seguro a fila."
  "Bebi" conta copos. Se ele ignorar duas vezes, ela para naquele dia, como manda a persona: ela não
  insiste.
- **Por que vale:** o lembrete comum interrompe na pior hora e acaba desligado. Este não.
- **Onde roda:** PC (`magi-core`), com os sinais que já existem.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** nada.
- **Esforço:** P.
- **Risco/privacidade:** só o tom. O Conselho define o quanto ela insiste.

## 10. Sono estimado pelo uso do PC e do celular
- **O que ela faz:** a última atividade da noite (PC e celular) e a primeira da manhã dão uma
  estimativa de sono. No bom dia, só quando há padrão: "Três noites abaixo de 6 h. Hoje eu largaria o
  jogo às 23h30." Às 23h30, se ele estiver jogando e a semana estiver ruim, ela diz uma vez: "Última
  partida?". Isso conversa com a noite 23h–7h dela.
- **Por que vale:** dá o essencial de um rastreador de sono sem relógio. O ActivityWatch já faz
  coisa parecida pelo AFK, mas aqui só são necessários dois horários por dia.
- **Onde roda:** PC e app (horários). O node 2 calcula.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** nada (relógio ou pulseira seria opcional, no futuro).
- **Esforço:** P.
- **Risco/privacidade:** é estimativa, e ela deve dizer "acho que" porque erra quando ele lê no
  celular sem tocar. Guarda só os horários.

## 11. Manutenção da casa e documentos com validade
- **O que ela faz:** cuida de lembretes de intervalo longo que se reagendam sozinhos com "fiz":
  filtro de água a cada 6 meses, limpeza do ar-condicionado, roupa de cama, revisão do carro.
  Documentos ganham aviso 60 dias antes: "Sua CNH vence em janeiro. O exame médico demora, quer que
  eu lembre semana que vem?". Licenciamento e IPVA entram por regra (final da placa e UF).
- **Por que vale:** esse tipo de coisa ninguém lembra e custa caro quando esquece (CNH vencida,
  filtro saturado).
- **Onde roda:** fila agendada no node 2.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** ditar os itens e as validades uma vez.
- **Esforço:** P.
- **Risco/privacidade:** guarda só datas, sem número de documento.

## 12. Modo "saindo de casa"
- **O que ela faz:** quando o celular sai do Wi-Fi de casa, uma notificação junta tudo: "A TV da sala
  ficou ligada, desligo? · Chove às 17h, leva guarda-chuva · Lembrete: passar na farmácia." Ela usa o
  estado do `magi-casa`, o clima (1) e os lembretes "ao sair" (2).
- **Por que vale:** é o momento em que esquecer custa mais, e tudo cabe em uma tela.
- **Onde roda:** app Android e node 2. O "desligo?" é `danger` e já pede confirmação (R5.3).
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** o mesmo de (2).
- **Esforço:** M (depende de 1 e 2).
- **Risco/privacidade:** o mesmo de (2).

## 13. Raio-x das assinaturas
- **O que ela faz:** com as cobranças recorrentes vindas de (7) e do e-mail, mais o uso dos apps nas
  TVs (o `magi-casa` sabe qual app abriu), ela resume: "Você paga Netflix, Spotify, Audible, Game Pass
  e Crunchyroll: R$ 187/mês. O Crunchyroll não abriu em 60 dias." Avisa antes de renovação anual e
  do fim de teste grátis ("o teste do Max vira cobrança amanhã").
- **Por que vale:** assinatura esquecida é o vazamento clássico.
- **Onde roda:** node 2.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** nada além de (7).
- **Esforço:** P (depois de 7).
- **Risco/privacidade:** como (7).

## 14. Datas: aniversários, feriados e "ponte"
- **O que ela faz:** "Amanhã é aniversário da sua mãe." Ou: "Quinta é feriado. Sexta vira ponte, e o
  mercado fecha às 13h." Os feriados nacionais vêm da BrasilAPI e os municipais e estaduais de uma
  lista por UF uma vez por ano. Aniversários vêm do que ele ditar ou do iCal de aniversários do
  Google (6).
- **Por que vale:** é barato e humano, do jeito que uma assistente com rosto deve ser.
- **Onde roda:** node 2.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** ditar as datas importantes.
- **Esforço:** P.
- **Risco/privacidade:** nenhum.

## 15. Garantias e notas fiscais pela câmera
- **O que ela faz:** ele fotografa a nota pelo app. O OCR local (Tesseract, à noite) extrai loja,
  item, data e valor, e a NF-e pode ser lida pelo QR Code. Quando algo quebra ("o fone parou"), ela
  responde: "Comprado em março na Kabum, garantia até março de 2027. A nota está aqui."
- **Por que vale:** ninguém acha a nota quando precisa.
- **Onde roda:** app (foto) e node 2 (OCR em lote).
- **API paga:** US$ 0 (o OCR por API só sob pedido). **CPU/RAM:** ~200 MB durante o lote.
- **O que exige dele:** fotografar na hora da compra.
- **Esforço:** M.
- **Risco/privacidade:** a nota tem CPF. Fica cifrada em repouso e nunca vai a API paga.

## 16. Remédio ou suplemento com estoque
- **O que ela faz:** lembrete no horário com "tomei" e uma contagem regressiva: "Restam 5 cápsulas,
  pus na lista de compras" (4). Se ele não confirmar, uma segunda tentativa 30 min depois e para por
  aí.
- **Por que vale:** só se ele toma algo regularmente (perguntar). Se tomar, é das coisas de mais
  valor.
- **Onde roda:** node 2, PC e celular.
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** o nome, a dose e o estoque.
- **Esforço:** P.
- **Risco/privacidade:** é dado de saúde. Fica só no tailnet e nunca vai a API.

## 17. Domingo à noite: a semana em um minuto
- **O que ela faz:** domingo às 20h ela fala por voz (Kokoro) e manda push: "Semana: dentista quarta,
  internet vence dia 10, a encomenda chega terça, chuva quinta e sexta. Você dormiu melhor que a
  semana passada."
- **Por que vale:** dá uma visão de planejamento que o bom dia diário não dá.
- **Onde roda:** node 2, com molde determinístico sobre (1)(3)(6)(8)(10).
- **API paga:** US$ 0. **CPU/RAM:** nada.
- **O que exige dele:** nada.
- **Esforço:** P (depois das fontes).
- **Risco/privacidade:** nenhum.

## 18. Casa além das TVs: tomadas, luz e cenas
- **O que ela faz:** "Modo filme": a TV liga na Netflix e a luz da sala vai a 20%. "Desliga tudo, vou
  dormir." Ou: "a cafeteira ficou ligada há 2 h, desligo?".
- **Por que vale:** fecha a promessa da "controladora da casa", que hoje está limitada às TVs.
- **Onde roda:** `magi-casa` na LAN, com driver novo ao lado do `TvDriver`. Tomadas e lâmpadas Tuya
  ou Smart Life (as mais vendidas no Brasil) são controladas localmente via tinytuya/LocalTuya, sem
  nuvem depois de pegar a `local_key`. O Home Assistant inteiro (com MCP oficial desde 2025.2) fica
  como alternativa caso ele queira muitos dispositivos.
- **API paga:** US$ 0. **CPU/RAM:** desprezível.
- **O que exige dele:** **comprar** tomadas e lâmpadas (~R$ 50–80 cada) e uma vez criar a conta de
  desenvolvedor da Tuya para tirar a chave local.
- **Esforço:** M (driver) / G (com o HA).
- **Risco/privacidade:** o firmware Tuya pode mudar o protocolo local. Desligar algo é `danger`.

---

## Top 5

| # | Ideia | Esforço | API/mês | Por que no topo |
|---|---|---|---|---|
| 1 | Clima que importa + alertas INMET | P | US$ 0 | muda o dia dele todo dia, usando dados públicos |
| 2 | Lembrete por contexto ("quando eu…") | P/M | US$ 0 | usa sinais que ela já tem; nenhum app comum faz bem |
| 3 | Contas fixas e vencimentos | P | US$ 0 | evita multa; completa o R4.7 sem depender de e-mail |
| 4 | Lista de compras por voz com ritmo | P | US$ 0 | uso diário, em qualquer tela, sem outro app |
| 5 | Lista de desejos com preço-alvo | M | US$ 0 | Black Friday em 27/11; o histórico desmascara desconto falso |

Seguem de perto: agenda por iCal (6, P, só falta o Pedro confirmar que usa) e gastos pelas
notificações (7, maior valor financeiro, mas M e com dado sensível).

**Perguntas ao Pedro antes de virar SDD:** usa a agenda Google? Toma algum remédio ou suplemento
regular? Quais bancos e cartões (para os moldes de 7)? Topa comprar 2–3 tomadas Tuya para testar
(18)?

## Fontes
- [Registro da OMM: INMET, feed CAP/RSS](https://alertingauthority.wmo.int/authorities.php?recId=22) ·
  [WIS2: CAP Alerts do br-inmet](https://wis2-gdc.weather.gc.ca/collections/wis2-discovery-metadata/items/urn:wmo:md:br-inmet:alerts?f=html)
- [Idap fora do ar no ABC (DGABC)](https://www.dgabc.com.br/Noticia/4265461/alertas-da-defesa-civil-nacional-estao-fora-do-ar-no-grande-abc) ·
  [Portaria MIDR 2.458/2026](https://www.lex.com.br/portaria-midr-no-2-458-de-30-de-julho-de-2026/)
- [API de rastreio dos Correios (Tecnoblog)](https://tecnoblog.net/comunidade/t/api-correios-de-rastreio-de-encomendas/43089?tl=en) ·
  [sro-correios](https://classic.yarnpkg.com/en/package/sro-correios)
- [Mealie no Home Assistant](https://www.home-assistant.io/integrations/mealie) ·
  [Shopping List with Grocy](https://github.com/Anrolosia/Shopping-List-with-Grocy)
- [Apps de orçamento self-hosted (SSD Nodes; Actual + Pluggy no Brasil)](https://www.ssdnodes.com/learn/self-hosted-budgeting-apps) ·
  [Firefly III vs Actual](https://beancount.io/blog/2026/07/26/firefly-iii-vs-actual-budget-self-hosted-open-source-budgeting-guide)
- [changedetection.io](https://mintlify.com/dgtlmoon/changedetection.io/introduction)
- [ActivityWatch e AFK (PCWorld)](https://pcworld.com/article/3199298/track-your-screen-time-without-giving-up-your-privacy.html)
- [Home Assistant MCP](https://www.smartlab.at/home-assistant-mcp-server-ais-gateway-to-smarter-automation/) ·
  [LocalTuya](https://github.com/rospogrigio/localtuya/blob/93b6ad663d8d5896b5a74df762ca9682fce5bfe2/info.md)

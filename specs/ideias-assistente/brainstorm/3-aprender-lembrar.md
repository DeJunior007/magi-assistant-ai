# Brainstorm 3 — Aprender e lembrar

Lente: idiomas além do que o Learning Mode já faz, segundo cérebro (notas, links, PDFs, fotos de
documentos), leitura e estudo, memória pessoal e perguntas do dia a dia. Regras em
[contexto.md](contexto.md).

**O que já existe e não se repete aqui:** Learning Mode (Improve/Explain/Translate/Vocabulary,
observações, palavras salvas em LM-012) e o learning imersivo (entrevista pela vaga, roleplay).
`lembrete_criar` por **hora** já existe (`ayanami/nuvem_tools.py`), assim como `memoria_diario`. O
brainstorm 2 da plataforma já propôs **Memos, Karakeep/Readeck e Paperless-ngx** como serviços
separados, e eles ficaram "para depois, sob demanda" (`ayanami-plataforma/requirements.md`). Este
documento parte de outra premissa: **o segundo cérebro mora nas tabelas que a Ayanami já tem**
(Postgres + pgvector + e5-small + fila). Não entra serviço novo até o nativo provar que não basta.
A revisão espaçada das palavras salvas aparece como FUTURE no LM (§12) e aqui vira proposta.

**O que a pesquisa trouxe de 2026:**
- **FSRS:** `py-fsrs` (MIT, pip `fsrs`) dá o agendador de revisão do Anki moderno em poucas linhas.
  O `fsrs-optimizer` ajusta os pesos pelo histórico do próprio Pedro.
- **YouTube:** o `youtube-transcript-api` e o yt-dlp pegam a legenda (inclusive a automática) sem
  navegador. O YouTube **bloqueia IPs de provedores de nuvem**, e a Contabo cai nessa regra. Por
  isso a legenda é baixada no **PC** (IP residencial). O node 2 só resume.
- **OCR em CPU:** o Tesseract 5 é o mais leve e rápido para texto impresso limpo (`por`). O
  PaddleOCR acerta mais, mas é pesado sem GPU. Para foto de boleto ou receita, o Tesseract com regex
  de data e valor basta.
- **Karakeep:** tem app Android com share intent, tags por IA via Ollama/OpenAI-compat e imagem MCP
  oficial. Fica como **plano B** se a caixa de entrada nativa (ideia 1) ficar pequena.
- **Lembrete por lugar:** não há receita pronta e confiável no Android sem Home Assistant ou
  Tasker. O sinal mais barato é **"o celular entrou no Wi-Fi de casa"**, que o próprio app lê.

---

## Ranking (valor ÷ esforço) — ★ = top 5

| # | Ideia | Esforço | API/mês |
| --- | --- | --- | --- |
| 1 ★ | Caixa de entrada única: "anota", "guarda" e compartilhar | M | US$ 0 |
| 2 ★ | "Lembra quando…": busca em tudo que é do Pedro | M | US$ 0–0,10 |
| 3 ★ | Revisão espaçada por voz (FSRS) | M | US$ 0 |
| 4 ★ | "Me lembra disso quando…": lembrete por contexto | M | US$ 0 |
| 5 ★ | Resumo de vídeo do YouTube pela legenda | P–M | US$ 0–0,20 |
| 6 | Memória explícita: "guarda que…" / "onde eu guardei…" | P | US$ 0 |
| 7 | Erro recorrente da semana (inglês) | P | US$ 0 |
| 8 | Caça-frases: "salva essa frase" de vídeo, artigo ou jogo | P | US$ 0 |
| 9 | Foto de documento vira texto e prazo | M | US$ 0 |
| 10 | Perguntas rápidas sem LLM (roteador de regras) | P–M | economiza |
| 11 | Domingo do segundo cérebro + "há um ano" | P | US$ 0 |
| 12 | "Guarda isso" da tela do PC | P | US$ 0 |
| 13 | Ler junto: PDF/artigo com a Condessa | M | US$ 0–0,30 |
| 14 | Shadowing: repetir frase e ver o que o STT não pegou | M | US$ 0 |
| 15 | Destaques que voltam (citação no bom dia) | P | US$ 0 |
| 16 | Wikipédia offline (Kiwix) para perguntas de fato | M | US$ 0 |
| 17 | Estudo dirigido: "quero aprender X em 4 semanas" | M–G | ~US$ 0,05/plano |

---

## 1. ★ Caixa de entrada única: "anota", "guarda" e compartilhar

- **O que faz:** tudo entra num lugar só, a tabela `notas` da Ayanami. Pode chegar por voz ("Condessa,
  anota: o pneu é 185/65 R15"), por texto no HUD, pelo **compartilhar do Android** (link, texto,
  foto, PDF), pelo Telegram quando houver token e pela área de transferência no PC ("guarda o que eu
  copiei"). A Condessa responde curto: "Anotado. Coloquei em *carro*."
- **Por que vale:** hoje não existe nenhum lugar para jogar as coisas. Esta é a base das ideias 2,
  3, 6, 9, 11, 12 e 15. Sem serviço novo, ela substitui Memos e Karakeep no começo.
- **Como:** o link é baixado pela fila (título e texto legível com `trafilatura`). A foto entra
  pela ideia 9. As tags saem de regras (domínio, palavras-chave, a pasta que o Pedro disser) e
  recebem embedding e5-small. O original vai para o disco, com tamanho limitado.
- **Onde roda:** captura no celular, no PC e no HUD. O processamento fica no node 2.
- **Recursos:** quase nada (um embedding custa ~50 ms de CPU). O disco depende das fotos e PDFs.
- **Exige dele:** o share target no app Android, que está em construção (A1.x), e o hábito.
- **Esforço:** M. **Risco:** dado pessoal. Fica no Postgres, que já tem backup, e só na tailnet.
- **Plano B:** se ele quiser ler depois com app próprio, Karakeep (~1 GiB) ou Readeck (~50 MiB)
  passam a receber os links. A Ayanami só indexa.

## 2. ★ "Lembra quando…": busca em tudo que é do Pedro

- **O que faz:** "Condessa, o que eu anotei sobre o pneu?", "qual era aquele vídeo de Godot que eu
  salvei?", "o que a gente conversou sobre a viagem semana passada?". A busca cobre notas, salvos,
  o diário das conversas (aprovado), os resumos de e-mail (aprovado), as tarefas e as palavras
  salvas do LM.
- **Como:** busca híbrida, com pgvector (e5-small, prefixo `query:`) mais `tsvector` em português,
  e filtro de data por regra ("semana passada" vira intervalo). A resposta **padrão não usa LLM**:
  a Condessa lê o título e o trecho dos 1 a 3 melhores resultados e mostra a lista no HUD ou no
  celular. A síntese em frase só sai se ele pedir ("resume o que tem"), pela nuvem.
- **Por que vale:** é o que transforma "guardar" em "lembrar", e é barato.
- **Onde roda:** node 2. Vira a tool MCP `memoria_buscar` com escopo `pessoal-ler`.
- **Custo:** US$ 0 por padrão. A síntese sob pedido custa ~US$ 0,002 cada.
- **Esforço:** M. **Risco:** o e-mail entra no índice só como resumo, nunca o corpo inteiro.

## 3. ★ Revisão espaçada por voz (FSRS)

- **O que faz:** usa um momento ocioso (espera viva, PC ligado e sem jogo, ou um botão no
  celular). A Condessa pergunta: "Revisão rápida, 5 cartões?" e diz em inglês uma frase com lacuna
  tirada do que ele mesmo falou ou salvou: "I've been meaning to ___ that for ages (adiar)". Ele
  responde por voz, o STT transcreve, uma regra compara (normalização + Levenshtein) e a nota
  Again/Hard/Good sai automática. Ele também pode dizer "fácil" ou "errei".
- **Fontes dos cartões:** palavras salvas (LM-012), frases do caça-frases (8), erros recorrentes
  (7) e qualquer nota marcada "me faz lembrar disso" (fatos, nomes, números).
- **Por que vale:** fecha o buraco que o LM deixou como FUTURE. Ele não quer curso, e isto é
  revisão do que é dele, em 2 minutos e sem tela obrigatória.
- **Como:** `py-fsrs` guarda o estado do cartão no Postgres. O áudio é o Kokoro `bf_isabella`,
  pré-renderizado de madrugada. Sem streak nem XP (decisão já tomada no LM).
- **Onde roda:** PC (HUD) e celular. O agendamento fica no node 2.
- **Custo:** US$ 0. **Esforço:** M. **Risco:** nenhum. O teto padrão é 5 cartões por dia, para não
  virar obrigação.

## 4. ★ "Me lembra disso quando…": lembrete por contexto

- **O que faz:** o lembrete dispara por um **acontecimento**, não por hora:
  - "quando eu abrir o Minecraft, me lembra de fazer backup do mundo": o detector de atividade do
    PC (reações) já sabe o processo;
  - "quando eu sentar no PC amanhã": no primeiro login, ou na primeira atividade depois das 7h;
  - "quando eu chegar em casa": o app vê que o celular entrou no Wi-Fi de casa (SSID salvo no
    pareamento);
  - "quando sair vídeo novo do canal X" ou "quando aparecer post sobre Y": a regra fica no Miniflux
    (aprovado);
  - "na próxima vez que a gente falar de viagem": casamento de palavra-chave na conversa.
- **Por que vale:** a maior parte do "esqueci" acontece porque a hora certa é um contexto e não um
  horário. Tudo isso é `if/else` sobre eventos que já existem.
- **Como:** a tabela `gatilhos` guarda tipo, parâmetro e texto. O LLM só entra para entender a
  frase quando ela chega pela nuvem. Pelo HUD, um parser de regras cobre os 5 tipos acima.
- **Onde roda:** os eventos vêm do PC e do celular, a regra fica no node 2 e o aviso sai pelo HUD
  ou por push.
- **Custo:** US$ 0. **Esforço:** M. **Exige dele:** dizer qual é o Wi-Fi de casa. **Risco:** a
  regra do Wi-Fi não registra localização, só "em casa: sim/não".

## 5. ★ Resumo de vídeo do YouTube pela legenda

- **O que faz:** ele compartilha o vídeo do celular ou diz "resume esse vídeo" com o link copiado
  no PC. O resultado vem em 5 tópicos com os minutos ("aos 12:40 ele mostra o shader"), mais a
  resposta a "vale ver inteiro?". Também responde perguntas: "em que parte ele fala de colisão?".
  Se for em inglês, oferece "salvar frases" (ideia 8).
- **Como:** **a legenda é baixada no PC** (yt-dlp ou `youtube-transcript-api`), porque o YouTube
  bloqueia IP de nuvem. Se o PC estiver desligado, o pedido espera na fila. Se o vídeo não tiver
  legenda, o PC baixa só o áudio e o faster-whisper transcreve no node 2, na janela noturna. O
  resumo pode sair de dois jeitos:
  - **"pra amanhã"**: Qwen3-4B na madrugada (já aprovado), custo zero;
  - **"agora"**: nuvem, com um vídeo de 20 min ≈ 5k tokens ≈ US$ 0,005–0,01.

  A transcrição entra no segundo cérebro (1 e 2).
- **Por que vale:** ele economiza o tempo de vídeos longos, e o resumo vira algo pesquisável depois.
- **Custo:** US$ 0–0,20/mês. **Esforço:** P–M. **Risco:** a biblioteca depende da API interna do
  YouTube e quebra de vez em quando. O yt-dlp é o reserva.

---

## 6. Memória explícita: "guarda que…" / "onde eu guardei…"

- **O que faz:** "guarda que o passaporte está na gaveta azul do quarto", e depois "onde está o
  passaporte?" recebe "Na gaveta azul do quarto, você me disse em 3 de agosto." Serve também para
  "qual é o número do meu calçado / a placa do carro / o tamanho do filtro do ar".
  "O que você sabe de mim?" lista os fatos, e "esquece isso" apaga.
- **Por que vale:** é a pergunta do dia a dia mais comum, e a resposta é uma consulta, não IA.
- **Como:** são notas do tipo `fato`, com chave curta e versão (o fato novo substitui o antigo e o
  histórico fica). Uma tela no HUD permite ver e editar.
- **Custo:** US$ 0. **Esforço:** P (sobre a 1). **Risco:** a regra **recusa senhas e documentos
  completos** e manda para o Vaultwarden, se ele vier um dia.

## 7. Erro recorrente da semana (inglês)

- **O que faz:** no domingo, ou no começo da aula do dia, a Condessa diz uma frase: "Esta semana
  você disse *I have went* três vezes. O certo é *I have gone*. Quer treinar dois exemplos?" É uma
  extensão do MEM-001, que o LM deixou FUTURE: as observações já gravam `rule_key` (MEM-002).
- **Como:** um `GROUP BY rule_key` nas observações dos últimos 7 dias. O exemplo sai do próprio
  texto dele. O erro vira cartão FSRS (3).
- **Custo:** US$ 0. **Esforço:** P. **Risco:** o tom precisa seguir a persona do Learning, sem
  "correção explícita" no meio da conversa. Só aparece neste momento separado.

## 8. Caça-frases: "salva essa frase" de vídeo, artigo ou jogo

- **O que faz:** quando ele está vendo um vídeo resumido (5), lendo um artigo do Miniflux ou jogando
  em inglês, basta dizer "salva essa frase". A frase vai com o contexto (fonte e minuto) e vira
  cartão com áudio da Isabella. No PC também funciona selecionando o texto e usando um atalho.
- **Por que vale:** o vocabulário passa a vir da vida real dele, não de uma lista, e o inglês avança
  fora do Learning Mode.
- **Custo:** US$ 0 (o significado sai pelo Vocabulary do LM só se ele pedir). **Esforço:** P.

## 9. Foto de documento vira texto e prazo

- **O que faz:** ele tira foto do boleto, da receita médica, da garantia ou do manual e compartilha
  com a Condessa. A resposta é algo como "Boleto da Enel, R$ 189,40, vence dia 5. Te lembro dia 3?"
  ou "Garantia da geladeira até mar/2027, guardei."
- **Como:** Tesseract `por` no node 2, pela fila. Regex de data, valor e linha digitável extraem os
  dados. Classificação por palavra-chave (boleto, receita, garantia, nota fiscal). A pergunta "te
  lembro?" usa o `lembrete_criar` que já existe. É a versão leve do Paperless, sem o serviço.
- **Recursos:** ~1 vCPU por 5–15 s por foto e ~100 MB de imagem do Tesseract.
- **Custo:** US$ 0. **Esforço:** M. **Exige dele:** nada além de fotografar.
- **Risco:** documento pessoal. O original só fica guardado se ele disser "guarda o original"; senão
  fica só o texto.

## 10. Perguntas rápidas sem LLM (roteador de regras)

- **O que faz:** responde por regra, antes de chamar qualquer modelo: "quanto é 18% de 340",
  "quantos dias até 15 de dezembro", "que horas são em Tóquio", "é feriado sexta?", "converte 30
  libras pra quilo", "quanto tá o dólar" (de uma API pública grátis com cache), "como escreve
  *exceção*", "sinônimo de *rápido*" (dicionário offline).
- **Por que vale:** são respostas mais rápidas, e cada uma dessas perguntas deixa de gastar o
  budget de US$ 2 da nuvem.
- **Como:** um pequeno parser de intenções em pt-BR, com feriados nacionais calculados (`holidays`)
  e o dicionário pt-BR do Wiktionary (dump local, alguns MB).
- **Custo:** negativo (economiza). **Esforço:** P–M.

## 11. Domingo do segundo cérebro + "há um ano"

- **O que faz:** no domingo, junto do bom dia ou de um push: "Você guardou 9 coisas esta semana e
  abriu 2. Três são sobre Godot. Quer que eu resuma os vídeos à noite?" De vez em quando também
  aparece: "Há um ano você anotou: *ideia de fase com gelo*."
- **Como:** um template sobre contagens SQL. O LLM só entra se ele aceitar o resumo, e aí é o Qwen
  noturno.
- **Custo:** US$ 0. **Esforço:** P. **Risco:** virar ruído. No máximo 1 por semana, e ele pode
  desligar.

## 12. "Guarda isso" da tela do PC

- **O que faz:** um atalho do KDE (ou "Condessa, guarda isso") captura a janela ativa. Se for o
  navegador, guarda a URL. Se não, faz OCR local da captura e manda para a caixa de entrada (1)
  com o título da janela. Exemplo: um erro de jogo, uma receita num site ou uma tabela de build.
- **Onde roda:** PC (Tesseract local, ~1 s). **Custo:** US$ 0. **Esforço:** P.
- **Risco:** a tela pode ter dado sensível. A captura é sempre explícita, nunca automática.

## 13. Ler junto: PDF/artigo com a Condessa

- **O que faz:** ele abre um PDF ou artigo numa tela de leitura do HUD (o mesmo tema wired) e
  seleciona um trecho. Pode pedir "explica", "traduz" (as ferramentas Explain/Translate do LM,
  agora também para conteúdo em pt-BR) ou "guarda o destaque". No fim: "quer 3 cartões disso?" (3).
- **Por que vale:** dá para estudar algo técnico ou ler um livro em inglês com apoio, e os destaques
  alimentam as ideias 2 e 15.
- **Custo:** só sob pedido, ~US$ 0,001 por explicação. **Esforço:** M (a tela é nova; as
  ferramentas já existem).

## 14. Shadowing: repetir frase e ver o que o STT não pegou

- **O que faz:** a Condessa fala uma frase (das dele ou do caça-frases), ele repete e o HUD mostra
  as palavras que o faster-whisper **não reconheceu** ou reconheceu com baixa confiança
  (`word_timestamps` + probabilidade). Exemplo: "*thoroughly* saiu como *throw*. De novo?"
- **Por que vale:** é treino de pronúncia sem curso e sem API.
- **Custo:** US$ 0. **Esforço:** M. **Risco:** o STT não avalia pronúncia de verdade, e isso
  precisa estar escrito na tela ("o reconhecedor não entendeu", não "você errou").

## 15. Destaques que voltam

- **O que faz:** 1 destaque por dia (do "ler junto", de notas marcadas ou de um `My Clippings.txt`
  do Kindle, se ele tiver) aparece no bom dia gravado das 05h30 ou num canto do overlay.
- **Custo:** US$ 0. **Esforço:** P. **Exige dele:** ter destaques. Audible não exporta marcadores
  por API, então fica de fora.

## 16. Wikipédia offline (Kiwix) para perguntas de fato

- **O que faz:** "quem foi Tiradentes?" ou "qual a capital do Cazaquistão?". A Condessa lê o primeiro
  parágrafo do artigo da Wikipédia offline e responde sem API. Ele pode pedir "mais" para o próximo.
- **Como:** `kiwix-serve` com o ZIM sem imagens da pt.wikipedia (ordem de 10–15 GB; conferir o
  arquivo atual), com busca pela API dele. Atualização trimestral por um job da fila, sem trabalho
  manual.
- **Recursos:** ~100–200 MiB de RAM, disco dentro dos ~220 GB livres. **Custo:** US$ 0.
- **Esforço:** M. **Risco:** a informação pode estar até 3 meses defasada. Para notícias, vale o
  SearXNG.

## 17. Estudo dirigido: "quero aprender X em 4 semanas"

- **O que faz:** "quero entender o básico de investimentos em 4 semanas". A pesquisa noturna sob
  pedido (aprovada) monta um plano de sessões de 15 min, com fontes do SearXNG e do Miniflux. A
  Condessa lembra no horário que ele escolher, e cada sessão gera cartões (3).
- **Por que vale:** dá estrutura de estudo para temas que **não são** inglês. Lá ele recusou
  roteiro; aqui o roteiro é opcional e quem pede é ele.
- **Custo:** ~US$ 0,05 por plano (1 chamada da nuvem). **Esforço:** M–G. **Risco:** virar
  obrigação. Ele pausa ou cancela por voz, e a Condessa nunca cobra duas vezes.

---

## Top 5 (resumo)

1. **Caixa de entrada única**: voz, compartilhar e área de transferência caem em `notas` no
   pgvector, sem serviço novo. É a base de quase tudo.
2. **"Lembra quando…"**: busca híbrida em notas, diário, e-mails e salvos. Responde com trechos e
   sem LLM por padrão.
3. **Revisão FSRS por voz**: 5 cartões em momentos ociosos, tirados do que ele falou e salvou. Fecha
   o FUTURE do LM.
4. **Lembrete por contexto**: dispara ao abrir um jogo, sentar no PC, chegar no Wi-Fi de casa ou
   sair vídeo novo, tudo por regra.
5. **Resumo de YouTube pela legenda**: a legenda é baixada no PC (a nuvem é bloqueada) e o resumo
   sai pelo Qwen noturno ou, se for urgente, pela nuvem (~US$ 0,01 por vídeo).

## Perguntas para o Pedro

- Segundo cérebro nativo na Ayanami (recomendado) ou já adotar Karakeep/Memos com apps próprios?
- Revisão por voz: em que momentos ela pode aparecer (espera viva, só no celular, só quando ele
  pedir)?
- Lembrete por Wi-Fi de casa: tudo bem o app saber "em casa: sim/não"?
- Foto de documento: guardar o original ou só o texto extraído?

## Fontes

- [py-fsrs (PyPI)](https://pypi.org/project/fsrs) · [FSRS-Optimizer](https://pypi.org/project/FSRS-Optimizer/5.2.2)
- [youtube-transcript-api (bloqueio de IP de nuvem)](https://github.com/jdepoix/youtube-transcript-api) ·
  [5 métodos em 2026 (Supadata)](https://supadata.ai/blog/how-to-get-youtube-video-transcript)
- [Melhores OCR locais 2026 (pt)](https://pasqualepillitteri.it/pt/news/25575/melhores-ocr-locais-pc-servidor) ·
  [Reducto: modelos de OCR](https://reducto.ai/guides/best-ocr-models-accuracy-speed-cost) ·
  [Codesota: OCR em Python](https://codesota.com/ocr/best-for-python)
- [Karakeep README/MCP](https://glama.ai/mcp/servers/@karakeep-app/karakeep/blob/85e63aecb315e0dc9777567a9787298f06a2bc5e/README.md)
- [Memos](https://pkg.go.dev/github.com/usememos/memos@v0.29.1) · [MoeMemos (F-Droid)](https://f-droid.org/bo/packages/me.mudkip.moememos)
- [Home Assistant Locative (geofence por webhook)](https://www.home-assistant.io/integrations/locative/)

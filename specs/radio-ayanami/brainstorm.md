# Brainstorm — Rádio Ayanami no Gamer HUD

Data: 2026-11-05 · Estado: **ideias para o Pedro aprovar** (nada implementado; sem SDD ainda).
Pedido: o card do Claude Code saiu e a rádio ganhou a coluna inteira (310 × 478 no mockup, antes
310 × 128). Agora é decidir o que a rádio vira nesse espaço.

## 1. Onde estamos

**Já existe e dá para aproveitar:**

- Coleta a cada 2 h: 15 fontes RSS e de páginas, mais Steam, AniList, Reddit e scraping.
- Agrupa a mesma notícia de várias fontes, classifica (obra, tipo, bomba/alta/normal) e esconde spoiler.
- Por voz: "novidades", "conta mais dessa", "não curti", "mais assim", "para de seguir X".
- Cada notícia já guarda obra, tipo, nível, número de fontes, resumo e se é boato (só fonte fraca).
- Ducking: o Spotify e o jogo já abaixam enquanto ela fala.
- Kokoro local já baixado em `~/.cache/magi/kokoro` (voz mais robótica, sem custo).

**O que limita hoje:**

- **O painel só mostra o que já foi falado.** Sem dizer "novidades", ele fica vazio mesmo com notícia
  na fila. Com o card grande, esse é o problema mais visível.
- A lista fica só na memória do HUD (8 itens) e some quando ele reinicia.
- O card não tem clique nenhum.
- Só a manchete chega ao HUD: nada de obra, nível, fonte ou fila.
- Quem fala é a Condessa. A Ayanami não tem voz própria.

## 2. Ideias

Esforço: **P** até um dia de agente, **M** alguns, **G** é um projeto.

### Painel: o que aparece

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 1 | **Fila na tela** | Mostra o que ainda não foi contado, com "12 NA FILA", sem precisar pedir. Sobrevive a reinício. É a base das outras. | P |
| 2 | **Etiquetas** | Ponto de nível (bomba, alta), obra e tipo (JOGO, ANIME, PATCH) e "BOATO" quando só fonte fraca deu. | P |
| 3 | **No ar** | A notícia que está sendo lida fica em destaque, com onda sonora pela voz e "3/12". | P |
| 4 | **Estado da coleta** | "Próxima coleta 22:00", "15 fontes" e aviso quando uma fonte falhou. | P |
| 5 | **Abas** | TUDO, JOGOS, ANIME, PC, trocadas por clique. | M |
| 6 | **Contagem regressiva** | Faixa fixa "Faltam 12 dias: Persona". Encosta na IL3.1 (agenda de lazer) das ideias de assistente. | M |
| 7 | **Rei com estados** | Rei muda no ar, na coleta e parada. A imagem atual tem só 148 × 126 px e precisa de arte nova. | M + arte |

### Controle: como mexer

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 8 | **Botões no card** | Tocar, pular e parar, iguais aos do Now Playing. | P |
| 9 | **Clique na notícia** | Clique conta aquela; botão direito dá "menos disso" (usa o aprendizado que já existe). | P |
| 10 | **Voz para rádio** | "Pula", "repete", "salva essa", "de onde veio isso?". | P |

### Programação: o que ela toca

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 11 | **Boletim de N minutos** | "Rádio, 5 minutos": junta por assunto e lê seguido, sem "quer ouvir outra?" a cada item. | M |
| 12 | **O que eu perdi** | Ao voltar depois de dias fora, um resumo curto do período. | P |
| 13 | **Especial da obra** | "O que tem de Persona?", usando a busca que já existe. | P |
| 14 | **Antes de jogar** | Abriu o jogo e saiu patch: uma frase sobre o que mudou. | M |
| 15 | **Depois da partida** | Em jogo ela fica quieta e o painel acumula. Ao fechar o jogo: "chegaram 4, quer ouvir?". | P |
| 16 | **Boletim com hora marcada** | Ao ligar o PC ou no fim do dia. Conferir antes para não duplicar o bom dia da plataforma. | P |
| 17 | **Rádio contínua** | Música e notícia intercaladas, como rádio de verdade, usando o ducking. | G |

### Voz: quem fala

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 18 | **Voz própria da Rei** | Ayanami lê com o Kokoro local. O tom robótico combina com ela e o custo é zero. | M |
| 19 | **Dupla no ar** | Rei lê seca e a Condessa solta um comentário curto depois. Separa os papéis que a persona já define: fato é da Rei, opinião é da Condessa. Precisa do Conselho. | M, depois da 18 |
| 20 | **Vinheta** | Som curto na abertura e outro para bomba. | P + áudio |

### Curadoria: o que entra

| # | Ideia | O que é | Esforço |
| --- | --- | --- | --- |
| 21 | **Aprender com os pulos** | Pular várias vezes a mesma obra baixa o peso dela, sem precisar dizer "não curti". | P |
| 22 | **Fontes visíveis** | "3 fontes" no card e "as fontes divergem" quando for o caso. | P |
| 23 | **Fontes novas** | Tecnologia, IA, canais do YouTube. A lista fica com você. | P cada |

## 3. Como eu montaria

- **Rádio v1, para o espaço novo fazer sentido:** 1, 2, 3, 4, 8, 10, 15.
  Com isso o painel fica cheio sozinho, dá para controlar sem falar e respeita o jogo.
- **Rádio v2, o que dá personalidade:** 18, 19, 11, 20.
- **Depois, conforme o uso:** o resto. 17 (contínua) e 7 (arte) são as mais caras.

```
RÁDIO AYANAMI // 放送            [Rei]
● NO AR  3/12   ▮▮▯▮▮▯▮
Persona 6 ganha data de lançamento
para março de 2027
─────────────────────────────
12 NA FILA               ▶  ⏭  ■
● BOMBA  JOGO   Monster Hunter…
○ ALTA   ANIME  Frieren: 2ª temporada…
○        PATCH  Steam Next Fest…
○        PC     AMD lança driver…
○ BOATO  JOGO   Silksong tem DLC…
─────────────────────────────
PRÓXIMA COLETA 22:00 · 15 FONTES
```

## 4. Decisões para o Pedro

- **D1. Ela toca sozinha?** (a) só quando pedir ou clicar, e o painel avisa em silêncio; (b) boletim com
  hora marcada; (c) rádio ligada direto. **Recomendo (a)**, com a 15 como única fala oferecida.
- **D2. Quem lê?** (a) a Condessa, como hoje; (b) a Rei com Kokoro; (c) a dupla. **Recomendo (a) na v1 e
  testar (b)** com 5 amostras de áudio antes de decidir a v2.
- **D3. O clique na notícia:** (a) conta em voz alta; (b) abre a matéria no navegador. **Recomendo (a)**,
  com "de onde veio isso?" para o link.
- **D4. Arte nova da Rei:** vale pedir agora? **Recomendo deixar para depois da v1**, porque a imagem atual
  segura o layout.
- **D5. Assuntos:** continua só jogo e anime, ou entra tecnologia e IA? É decisão de gosto, sem padrão.

## 5. A conferir antes do SDD

- Onde a coleta roda hoje: o timer `magi-ayanami` está ativo no PC, e a Ayanami central prevê levar a
  coleta ao node 2 com o PC como recaída. A fila na tela (1) precisa funcionar nos dois casos.
- Se a v1 pede evento novo do núcleo para o HUD: hoje o HUD só recebe cartões de notícia já contada.
- Sobreposição com o bom dia da plataforma (16) e a agenda de lazer (6).

## 6. Decisões do Pedro (2026-11-05)

- **D1 (toca sozinha?):** só quando ele pede ou clica; o painel mostra a fila em silêncio. A única fala
  oferecida é ao fechar o jogo ("chegaram 4, quer ouvir?", ideia 15).
- **D2 (quem lê?):** **dupla no ar** (ideia 19), na **v2**. A v1 sai com a voz da Condessa; antes da v2, 5
  amostras da Rei no Kokoro para ele ouvir e o Conselho para o tom dos comentários da Condessa.
- **D3 (clique na notícia):** conta em voz alta; o link sai com "de onde veio isso?".
- **D4 (arte da Rei):** **agora**, em paralelo com a v1: Pedro gera a arte (lista abaixo) e a v1 já sai com a
  Rei mudando de estado (ideia 7 sobe para a v1).
- **D5 (assuntos):** continua **jogos e anime**; nada de tecnologia ou IA (ideia 23 fica de fora por ora).

Fica então: **v1** = 1, 2, 3, 4, 7, 8, 10, 15 (+ o clique da 9 contando em voz alta);
**v2** = 18 e 19 (dupla), 11, 20.

### Arte da Rei para o painel (a gerar pelo Pedro)

Mesma moldura da imagem atual (`hud/images/rei.png`), fundo transparente ou preto (o painel usa o modo
*Lighten*), cerca de **300 × 250 px** (o dobro da atual, para ficar nítida no monitor 2560 × 1440):

| Estado | Quando aparece | Pose sugerida |
| --- | --- | --- |
| `parada` | nada tocando, fila vazia ou em espera | olhar neutro, de frente (a atual serve de base) |
| `no_ar` | a rádio está lendo | fone ou microfone, boca entreaberta, olhar de lado |
| `coletando` | a coleta de 2 h está rodando | olhando para baixo, como quem lê uma tela |
| `bomba` | chegou notícia de nível bomba | olhos um pouco mais abertos, leve surpresa contida |

# Requisitos — Santuário vivo: as animações do cenário

> **Status (2026-11-29): aprovado.** D1, D2 e D8 pelo Pedro ("sim"); as outras D* e as I* pela
> recomendação. Ver [APROVACAO-2026-11-29.md](APROVACAO-2026-11-29.md).
>
> Arquitetura em [design.md](design.md), tarefas em [tasks.md](tasks.md). Origem: aprovação D2 do SDD
> [`specs/santuario`](../santuario/APROVACAO-2026-11-27.md): "com parallax e tudo, nuvens mexendo,
> lampiões, vagalumes, dia e noite, sakura caindo, flores, plantas mexendo… faça um SDD só para animações".

## Problema

O santuário (SDD `specs/santuario`, T1–C5) já é a tela padrão do HUD, com a Condessa, a gata, o Pikachu e
o braseiro. Mas o cenário está **parado**:

- o céu é uma foto noturna fixa (`ceu.webp`), com a lua pintada no lugar; não há dia, pôr do sol, sol nem
  fase da lua;
- as 6 lanternas, o estandarte, as plantas, a sakura e a tela do quiosque não se mexem;
- o `TelaSantuario` cria o palco com `elementos=[]`: os módulos vivos do palco antigo (`cenario_ceu`,
  `cenario_luzes`, `cenario_vento`, `cenario_particulas`) foram medidos na arte antiga e não servem aqui;
- não há parallax: `santuario.deslocamento()` existe (gancho da T1), mas fica em `(0, 0)` e a cena (ela, os
  pets, os retângulos sujos) ainda não soma esse deslocamento (sobra T3);
- a luz do braseiro quase não aparece à noite, porque a arte já é noturna e clara (sobra C3).

## Objetivo

O quarto respira com a hora real: o céu passa por noite, hora azul, amanhecer, dia e pôr do sol; o sol e a
lua (com a fase real) cruzam a abertura de cima; as lanternas acendem ao anoitecer; o vento mexe o
estandarte e as plantas; caem pétalas da sakura; à noite aparecem vagalumes e o braseiro ilumina o
chão; a câmera tem um parallax leve, de janela. Tudo isso sem pesar: parado, o HUD gasta o mesmo que hoje.

## Inventário (px QHD, ≈ medido na prévia de 2026-11-29; a M0 refina)

| peça | onde | camada | hoje |
|---|---|---|---|
| céu de cima | abertura `ABERTURA_CIMA` 917–1897 × 202–447 | céu | parado, lua pintada em ~(1440, 200) |
| cidade | abertura `ABERTURA_BAIXO` 967–1780 × 654–861 | céu | parada, janelas fixas |
| lanternas de cima (2) | `LANTERNAS_CIMA` (995, 300), (1545, 300) | ambiente | paradas |
| lanternas de baixo (3) | postes ≈ (830, 700), (1510, 700), (1830, 710) | ambiente | paradas |
| lanterna da parede | ≈ (2040, 700), à direita da escada | ambiente | parada |
| estandarte do gato | `ESTANDARTE` (1600, 200, 100, 155) | ambiente | parado |
| plantas (5 vasos) | cima esq. ≈ (850, 370); cima meio ≈ (1636, 440); cima dir., alta ≈ (1920, 320); baixo esq. ≈ (895, 840); baixo dir. ≈ (1800, 840), ao lado do quiosque | ambiente | paradas |
| sakura | canto de cima à esquerda ≈ 780–990 × 175–260 | ambiente | parada |
| tela do quiosque | `QUIOSQUE` (1630, 800, 115, 184); tela com o gato ≈ 1660–1740 × 760–830 | ambiente | parada |
| braseiro | `BRASEIRO_XY` (1096, 893), 126×96; chama em `BRASEIRO_CHAMA` | elemento "cima" (C3) | chama e luz à noite |
| flores e musgo | canto de baixo à direita ≈ 2400–2560 × 1100–1440; musgo nas bordas das molduras | molduras | paradas |

## Critérios de sucesso

1. A tela muda com a hora real: às 13h é dia, às 18h30 é pôr do sol, às 23h é noite funda, às 5h30 é a
   madrugada clareando. Conferido por prévias em horas fixas (relógio injetado).
2. O sol e a lua aparecem só na abertura de cima e andam com a hora. A lua mostra a fase do dia, igual à de
   uma tabela de referência (± 1 dia).
3. À noite as 6 lanternas e o braseiro iluminam o que está em volta, e essa luz é visível na prévia ao lado
   de uma prévia de dia (sobra C3 resolvida).
4. Com o parallax, a Condessa, os pets, o braseiro e as peças vivas do ambiente andam colados ao chão
   (diferença zero contra a referência sem parallax, transladada). As molduras e os textos não se mexem.
5. Parada (sem ela andar e sem mexer o mouse), a CPU continua ≤ 2% de um núcleo; a média de repinturas por
   segundo e o tempo por pintura ficam perto dos de hoje (11,2/s e 0,39 ms em QHD), medidos pelo
   `santuario_tela_check.py`.
6. Nenhuma arte nova foi desenhada do zero (R-ARTE): cada uma tem o recorte do quarto, o prompt e a saída
   guardados em `~/Documentos/condessa-pet/pixel-art/fonte/santuario/`.

## Ideias para aprovar (I*)

- **I1 — Céu vivo por hora.** O `ceu.webp` vira a base de um céu que muda com a hora, com os cinco looks do
  `cenario_ceu` (noite, hora azul, amanhecer, dia, pôr do sol) pesados pelo `sky.sky_at`. O degradê do céu
  troca de cor, os prédios clareiam de dia sem perder a silhueta e as janelas da cidade acendem e apagam uma
  a uma pela fração `sky.lights`. Acesa e apagada saem da própria arte (as janelas apagadas viram a cor do
  prédio em volta), sem desenho novo.
- **I2 — Sol e lua como peças.** A lua sai da arte e o céu fica limpo atrás dela; as duas viram peças que
  andam num arco **dentro da abertura de cima**. Nascem e se põem atrás do guarda-corpo de cima
  (y ≈ 447), sobem até o alto da abertura (y ≈ 230) e cruzam de um lado ao outro (x ≈ 950 → 1870). O sol
  vai das 6h às 18h30; a lua, das 18h30 às 6h. Nos cruzamentos, um sai enquanto o outro entra.
- **I3 — Fase real da lua.** A fase sai da data local, por uma conta do mês sinódico (29,53 dias a partir
  de uma lua nova de referência), sem rede. A sombra é desenhada por código sobre o disco da própria lua da
  arte (o terminador em elipse, em 8 degraus), então não há arte nova. Na lua nova aparece só um contorno
  fraco.
- **I4 — Estrelas e estrela cadente.** À noite, algumas estrelas da arte piscam devagar (2–3 degraus de
  brilho, cada uma no seu ritmo). Raramente (uma vez a cada 20–40 min de noite) passa uma estrela cadente
  pela abertura de cima.
- **I5 — Nuvens.** Duas ou três nuvens finas atravessam a abertura de cima e a faixa de céu da cidade, bem
  devagar (minutos para cruzar), mais claras de dia e roxas à noite. Passam por cima do sol e da lua. A arte
  sai do AI Studio (R-ARTE).
- **I6 — Lanternas.** Cada uma das 6 tem uma chama tremendo em degraus, o vidro aceso e um halo quente na
  parede e no chão, no estilo do `cenario_luzes`. Ficam acesas à noite e de madrugada, fracas no amanhecer
  e no pôr do sol e apagadas de dia. Cada lanterna acende no seu minuto ao anoitecer, para não acenderem
  todas juntas.
- **I7 — Tela do quiosque.** O gato da tela pisca a cada 4–10 s e uma scanline desce devagar. Quando ela
  está na rotina `pc`, a tela "digita": linhas sobem e o cursor pisca. Um brilho lilás fica em volta, mais
  forte à noite.
- **I8 — Vento.** O estandarte e os 5 vasos balançam com o vento comum do `cenario_vento`: calma, uma
  rajada a cada 20–60 s, vindo da esquerda. Cada peça tem o seu atraso, só translação, sem esticar.
- **I9 — Pétalas da sakura.** Pétalas nascem na copa do canto de cima à esquerda e caem com zigue-zague,
  levadas para a direita. Algumas pousam no chão de baixo e somem; outras passam na frente dela. Nas rajadas
  caem mais.
- **I10 — Vagalumes.** À noite, 3 ou 4 vagalumes, cada um na sua zona: perto dos vasos de baixo, do
  guarda-corpo de baixo e da sakura. Flutuam e acendem e apagam em degraus, nunca por cima dos painéis.
- **I11 — Braseiro vivo.** À noite, fagulhas sobem do carvão de vez em quando e uma fumaça leve sai em 2–3
  fiapos que somem no alto. Isso fica no elemento `Braseiro`, pintado depois dela.
- **I12 — Véu da noite.** De madrugada (≈ 22h–5h) um véu escuro e frio cai sobre o ambiente, sem pegar o
  céu nem as molduras. É isso que faz as luzes (lanternas, braseiro, tela do quiosque) aparecerem: sem o véu,
  a arte já é clara e a luz some (sobra C3). As luzes são somadas depois do véu.
- **I13 — Flores e musgo.** As flores do canto de baixo à direita e alguns fios de musgo das molduras
  balançam de leve, com o mesmo vento da I8. Isso é na camada das molduras, então fica fora do parallax.
- **I14 — Parallax de janela.** O ambiente anda pouco, o céu anda mais e as molduras ficam paradas, como a
  prévia do artefato: céu ±0,45% e ampliado 1,03; ambiente ±0,125% (em QHD, céu ≈ ±12 px e ambiente
  ≈ ±3 px na horizontal). O que move a câmera é a **D2**.

## Decisões para aprovar (D*) — com a recomendação

- **D1 — Fração do céu.** Hoje `santuario.FRACAO_CEU = 0.5`: o céu anda metade do ambiente. Isso é o
  contrário da prévia aprovada, onde o céu anda ≈ 3,6× o ambiente (o efeito de janela).
  **Recomendo `FRACAO_CEU = 3.6`, com o céu ampliado (folga) para a borda não aparecer.**
  *(Alternativa: manter 0,5, o que dá um efeito de "céu pintado na parede".)*
- **D2 — O que move a câmera.** Há três opções:
  - (a) **o mouse sobre o HUD**: só funciona com o cursor dentro da janela do HUD, porque no Wayland não há
    posição global do cursor fora dela. O Pedro quase nunca põe o mouse no monitor do HUD;
  - (b) **respiração**: uma deriva lenta e automática (≈ ±3 px no ambiente, período de 40–70 s, numa curva
    que não repete);
  - (c) **seguir a Condessa de leve**: a câmera se inclina para o lado em que ela está, com atraso. Só se
    mexe quando ela anda (≈ 6 passos de 1 px numa travessia do andar).

  **Recomendo (c) + (a):** a câmera segue a Condessa e, com o mouse sobre o HUD, o mouse manda e ela volta
  para a Condessa 2 s depois que o mouse sai. Sem a (b), parado não custa nada.
- **D3 — Passo do parallax.** **Recomendo só passos inteiros de pixel do dispositivo, no máximo 1 px por
  passo e ≤ 10 passos por segundo.** Cada passo repinta a tela inteira (as camadas são coladas 1:1, sem
  reamostrar, então não borra).
  *(Alternativa: subpixel suave, que borra a arte e custa uma reamostragem por quadro.)*
- **D4 — Arte nova 1:1 em QHD (R-ARTE).** O sol, o céu limpo atrás da lua, as nuvens, os *clean plates* do
  vento e a chama nova opcional do braseiro: todos vêm de um recorte do quarto mandado ao AI Studio, com
  a máscara verde para separar, e ficam **1:1 em QHD, sem reduzir à célula de 5,33 px**. O ambiente não tem
  grade (traço de 2–3 px; lição da A3). As animações andam em px QHD inteiros (escalados pelo vizinho mais
  próximo em 1080p e 4K).
  **Recomendo assim.**
- **D5 — Reaproveitar ou reescrever os módulos do palco antigo.** Os `cenario_*` trazem a técnica pronta:
  looks do céu, chama em degraus, vento por níveis com histerese, partículas em passos fixos. Mas estão
  presos à arte antiga (`palco.PALCO_DIR`, caixas fixas, célula de 4 px na base).
  **Recomendo extrair o que é técnica (pesos dos looks, `Vento`/`Rajada`, a simulação das partículas) para
  funções sem caminho fixo, e fazer módulos novos `santuario_ceu`, `santuario_luzes`, `santuario_vento` e
  `santuario_particulas` com as medidas do santuário.** A tela `"pixel"` continua usando os antigos sem
  mudar nada.
- **D6 — Horas do sol e da lua.** O sol e a lua usam horários fixos do `sky.py` (o sol das 6h às 18h30),
  não o nascer e o pôr reais de Brasília.
  **Recomendo os fixos,** porque batem com os looks do céu.
  *(Alternativa: a conta astronômica pela latitude, que é uma função a mais e muda poucos minutos ao longo
  do ano.)*
- **D7 — A lua de dia.** **Recomendo que a lua não apareça de dia** (fica simples).
  *(Alternativa: a lua aparece clara e fraca nas fases em que sobe de dia.)*
- **D8 — Véu da noite: quanto escurece.** **Recomendo no máximo 30% de um roxo-azulado escuro**, para o
  quarto continuar legível e a Condessa com as cores dela. Ela e os pets ficam **debaixo** do véu (estão no
  quarto) e as luzes são somadas por cima. O Pedro confere no monitor (F1).
- **D9 — Vagas no chão.** **Recomendo que toda peça nova que ocupe o chão** (um vaso novo, um pouso de
  pétalas que fica) **reserve uma vaga no mapa de vagas** do santuário (`specs/santuario/VAGAS.md`, escrito
  em paralelo), para não cair em cima dela, dos pets ou dos itens. Partículas que passam (pétalas no ar,
  vagalumes, fagulhas) não reservam vaga.

## Requisitos (EARS)

- **V1 — Hora.** Toda peça viva DEVE reagir só à hora (`sky.Sky`) e ao que a Condessa faz quando a peça é
  dela (a tela do quiosque na rotina `pc`, o braseiro). Ela NÃO DEVE reagir ao estado do MAGI nem à música.
- **V2 — Céu.** QUANDO a hora mudar de degrau (`sky.STEP_MIN`), o céu DEVE ser regraduado uma vez e guardado
  em cache por tamanho e hora. O sol e a lua DEVEM aparecer só dentro da `ABERTURA_CIMA`, atrás do ambiente
  (camada do céu).
- **V3 — Lua.** A fase DEVE ser calculada pela data local, sem rede. A sombra DEVE ser desenhada sobre o
  disco da arte, em degraus, sem suavizar fora do disco.
- **V4 — Luzes.** ENQUANTO for noite ou madrugada, as lanternas DEVEM ficar acesas, com a chama em degraus.
  ENQUANTO for dia, NÃO DEVEM repintar nada.
- **V5 — Véu.** O véu da noite DEVE ficar entre o ambiente (e quem anda nele) e as luzes. NÃO DEVE cobrir o
  céu nem as molduras.
- **V6 — Vento e partículas.** O vento DEVE ser um só para o estandarte, os vasos, as flores e as pétalas.
  As peças rígidas DEVEM andar em px QHD inteiros, sem reamostrar. As partículas NÃO DEVEM ser desenhadas
  por cima dos painéis nem do balão.
- **V7 — Parallax.** O deslocamento DEVE ser inteiro em px do dispositivo. QUANDO ele mudar, a tela DEVE
  repintar inteira uma vez. A Condessa, os pets, o braseiro e as peças vivas do ambiente DEVEM somar o
  deslocamento do ambiente; o céu, o sol, a lua e as nuvens, o do céu (`FRACAO_CEU`); as molduras, os textos,
  o balão e as flores das molduras, nenhum. Os retângulos sujos DEVEM ser transladados junto (sobra T3). SE
  o deslocamento descobrir a borda de uma camada, ENTÃO essa borda DEVE estar escondida sob as molduras
  (folga medida na M0).
- **V8 — Custo.** Cada peça DEVE repintar só o retângulo dela e só quando o que ela mostra muda, com o prazo
  no próximo evento previsto. Parado, o HUD NÃO DEVE passar de 2% de um núcleo.
- **V9 — Arte (R-ARTE, D4).** Toda arte nova DEVE partir de um recorte do quarto que mostre o lugar e o
  ângulo, ir ao AI Studio e ser separada pela máscara verde, com as cores da saída. DEVE ficar 1:1 em QHD.
- **V10 — Falhas.** SE faltar a imagem de uma peça, ENTÃO a peça NÃO DEVE ser criada (log de aviso) e o
  resto DEVE seguir. A tela `"pixel"` NÃO DEVE mudar.
- **V11 — Vagas (D9).** Toda peça nova que ocupe o chão DEVE ter vaga no mapa de vagas e passar no teste de
  sobreposição dele.

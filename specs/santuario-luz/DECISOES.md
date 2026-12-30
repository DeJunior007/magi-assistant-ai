# Decisões para o Pedro: luz em shader e profundidade

Uma pergunta por vez, com a imagem. A primeira opção é a recomendada. Imagens em `ARTE/aprovacao/shader/`
(`ARTE` = `~/Documentos/condessa-pet/pixel-art`).

| # | pergunta | opções | imagem |
|---|---|---|---|
| S1 | Qual estilo de luz? | **1. Pixel em degraus** (recomendado: a luz fica na grade da arte e não parece filtro) · 2. Suave · 3. Suave só na névoa e no brilho, pixel no resto | `06-camera-pixel.gif` e `07-camera-suave.gif` |
| S2 | A profundidade está na medida? | **1. Assim** (recomendado: 34 px entre o céu e a frente) · 2. Metade · 3. Mais forte (a arte de hoje começa a mostrar emenda) | `08-profundidade-antes-depois.gif` e `09-camera-extremos.png` |
| S3 | As cores de cada hora estão boas? | **1. Aprovar as quatro** · 2. Ajustar uma (dizer qual) · 3. Só noite e tarde por enquanto. **E a noite:** a atual ou a variante com mais contraste? | `02` a `05`, `-antes-depois.png`, e `11-noite-variante.png` |
| S4 | O céu de dia e de tarde: o shader troca a cor do céu de hoje. Vale até a arte nova? | **1. Sim, até os três céus ficarem prontos** (recomendado) · 2. Não: dia e tarde só com arte nova · 3. Definitivo assim | `02-dia-antes-depois.png`, `03-tarde-antes-depois.png` |
| S5 | Quando chove? | **1. De vez em quando, por sorteio** (recomendado: não usa internet) · 2. Pelo clima da sua cidade (precisa de um serviço de fora, que receberia a cidade) · 3. Só quando você pedir a ela | `05-chuva-antes-depois.png` |
| S6 | Como entra no HUD primeiro? | **1. Pintar na GPU e trazer a imagem de volta** (recomendado: mexe pouco e volta fácil) · 2. Trocar a janela para OpenGL já (menos CPU, risco maior) | tabela da seção 2 do `design.md` |
| S7 | Com jogo aberto e a placa cheia? | **1. Baixa sozinho de 15 para 10 quadros e depois tira raios e brilho** (recomendado) · 2. Sempre 15 quadros, sem baixar · 3. Com jogo, a pintura de hoje | tabela da seção 3 do `design.md` |
| S8 | Os painéis (MAGI SYSTEM, rádio, placa) mudam de cor com a hora? | **1. Não, ficam como hoje** (recomendado: texto sempre legível) · 2. Um tom bem leve na moldura, nunca no texto | `02-dia-antes-depois.png` |
| S9 | Que arte refazer primeiro para ganhar profundidade? | **1. As peças apagadas da ruína, já na ficha** (recomendado: destrava o dia) · 2. A frente escura perto da câmera · 3. O piso e o teto em perspectiva | seção 8 do `design.md` (só texto: nada foi gerado) |

**S2, atenção:** você não marcou "mais camadas no parallax". Aqui não há camada nova: é a mesma arte, com cada ponto andando
conforme a distância. A "frente perto da câmera" da S9 seria uma peça nova, por isso é pergunta.

**Conflito com a D3 do santuário-vivo** (câmera em passos de 1 px, no máximo 10 por segundo): com a GPU o passo não
repinta mais a tela na CPU, então a câmera poderia andar no ritmo da luz. Vale se a S6 for aprovada.

## Respondidas pelo Pedro (2026-12-03, de manhã)

- **S1: suave.** (A recomendada era pixel em degraus; vale a resposta dele.)
- **S2: assim**, 34 px entre o céu e a frente.
- **S3: aprovadas as quatro horas, e a noite é a variante com mais contraste** (`11-noite-variante.png`).
- **S6: pintar na GPU e trazer a imagem de volta.**
- Continuam em aberto: S4, S8 e S9 (a S5 e a S7 foram respondidas, abaixo). Com jogo aberto ainda não foi medido.

## Provisório na integração (T1 a T5b, 2026-12-03)

O Pedro ainda não respondeu estas; o código usa a opção recomendada e cada uma é trocável:

- **S4:** o shader recolore o céu de hoje (`luz_ceu = "shader"`); `"noite"` deixa a luz da noite o dia todo.
- **S8:** os painéis não mudam. **S9:** nenhuma arte nova.

## S5 respondida pelo Pedro (2026-12-03): quando chove

Nas palavras dele, sem o nome da cidade: "por clima da cidade […] se for facil ou por sorteio, dai nublado ja chove".

E depois, sobre a receita única de chuva: "chuva a dependner da intesidade do clima e do horario do dia".

Às 11:20, depois das prévias 21, ele respondeu "Instalar assim", com a luz ainda desligada. As três respostas:

- a grade 21 (hora por intensidade) vale como está;
- só nublado fica quase sem gotas;
- o clarão da trovoada vem a cada 30 a 100 s.

Segue sem conferir: a chamada de rede de verdade, o custo na placa e o efeito com jogo aberto (T10).

Como ficou no código (`santuario_clima.py` e `santuario_gpu_horas.py`):

- **Lugar:** só uma coordenada no `config.toml` de cada um (`[hud] clima`). A cidade não entra no repositório, em teste nem em log.
- **Quando:** Open-Meteo de 30 em 30 min, só a coordenada com 2 casas. Começa com precipitação, código de chuva, garoa, pancada ou
  trovoada, ou 70% de nuvens. Para com duas leituras seguidas secas e com menos de 55% de nuvens.
- **Intensidade, contínua de 0 a 1:** o maior entre os mm/h (0,2 = 0,15; 1 = 0,28; 2,5 = 0,42; 10 = 0,75; 30 = 1) e o código (garoa 0,15
  a 0,30; fraca 0,35; moderada 0,60; forte 0,85). Só nublado é 0,08: céu fechado e quase sem gotas. Ela manda nas gotas, no piso
  molhado e no escuro do céu.
- **Hora:** a chuva tem receita própria de dia, de tarde e de noite, misturada pela hora. A de noite é a da S3 com o quarto quase na luz
  da noite variante (antes a chuva clareava o quarto).
- **Trovoada** (códigos 95, 96 e 99): céu mais pesado e um clarão suave a cada 30 a 100 s. Cresce em 0,9 s, some em 2,6 s, nunca
  pisca duas vezes. `clima_clarao = false` desliga.
- **Sorteio** (sem a chave, ou 3 h sem resposta): 20 a 45 min de chuva, 3 a 8 h de descanso, uma força por chuva: nublado 25%,
  garoa 20%, fraca 25%, moderada 15%, forte 10%, trovoada 5%.
- **Transição:** chega em cerca de 1 min (céu, gotas, piso) e sai em quase 2 (gotas, céu, piso). Entre níveis anda direto, sem salto.

## S7 respondida pelo Pedro (2026-12-03), por enquanto: com jogo aberto

Nas palavras dele: "vamos testar com the witcher depois, por enquanto vmaos manter os quadros".

- O padrão passou a `luz_jogo = "igual"`: com jogo aberto a luz não baixa os quadros nem os efeitos.
- `luz_jogo = "baixa"` liga a escada também com jogo (15 → 10 → sem raios e brilho → sem relevo → CPU), para o teste; `"cpu"`
  usa a pintura de hoje com jogo aberto.
- **Sem jogo aberto a escada continua**, por causa dos tetos dele (2% e 400 MB). Um jogo que o HUD não reconhece conta como sem jogo.
- O disjuntor e a volta à pintura de hoje por erro (inclusive a placa 3 s sem entregar um quadro) valem em todos os modos.
- O teste com The Witcher é com ele, depois; aí se decide. Com jogo aberto nada foi medido.

## Fundos novos (2026-12-03): recusados na primeira tentativa

Os quatro fundos (megacidade, montanhas, floresta, espaço; prévia `santuario/22`) foram recusados pelo Pedro: parece tudo no mesmo plano, o
2.5D não é bem usado, e a profundidade e as sombras não servem. O shader passou a aceitar tema de fundo (design, 9.1), mas isso não conserta a
arte. Depois do protótipo (prévias 23 e 24) ele respondeu "é esse caminho mesmo, pode ate tirar o paralax por enquanto focar nisso". A megacidade
vai ser gerada em três planos (design, 9.2).

## Profundidade (2026-12-03)

Feita como o protótipo (design, §10), atrás de `luz_profundidade` (desligada). A câmera ficou parada por padrão, nos dois caminhos, com
`[hud] camera` para religar; o código do paralaxe ficou. O que é parado é feito uma vez por hora numa textura. Nada foi instalado: o Pedro
aprova pelas prévias `santuario/25` em diante.

**Instalada e ligada em 2026-12-03, 16:41** (98f3b65). Pedro: "Instalar e ligar", pelas prévias `santuario/26` a `31` e `33`. No PC ficou
`[hud] luz = "gpu"` e `luz_profundidade = true`. Medido só o processo do HUD, sem jogo, 30 s, com cada cliente da placa contado uma vez:
1,06% de GPU e 111 MB de VRAM, dentro do teto de 2% e 400 MB. Ficam para o cenário novo: a sombra dela no piso e a da escada, mais
fortes.

**Painéis e cenário (2026-12-03).** Os mockups A e B (o quarto mais alto) foram recusados: "nenhuma tem q colcoar as coisas mais em baixo
sem uamentar o tamanho do toda pe ne manter so embaixo e os as esquerda ai passsar os medido pra baixo dai / obvio depois de decidido
vbmao refazer o cenario". Depois ele corrigiu a leitura: "1 eu errei, era pra deixar as coisas no lado direito" e "nao eh pra gerar nada pavilhao nem nada era so
pra mudar de lugar as coisas e graficos o cenario igual so depois dos graficos layout aprovados q vamos gerar uma nova ref no google ai
studio do zero". Então:
- A música e a rádio ficam à direita.
- Saem o NETWORK e o LOAD HISTORY, e os medidores descem.
- O cenário fica igual até o layout ser aprovado.
- A distribuição exata espera um exemplo que o Pedro vai mandar.

## Sem interruptor automático: o gato é o botão (2026-12-29)

O Pedro notou que a luz não aparecia em jogo nenhum. Lido no HUD aberto: a escada tinha desligado a luz no primeiro dia, com a placa em
1,22% e 129 MB, só porque o p95 do quadro (17,9 ms) passou do teto de 12 ms. Nas palavras dele: "se tiver tem q tirar aquela interurpdor
automatico e deixa rum manual deixa escondido no gato no canto superiror esquerdo dai clica por 2 segundos dai ele pisca e desaticva opu
ativa". Então:

- **A escada saiu** (e com ela o `luz_jogo = "baixa"`). A vigia só mede; a medida fora do teto vai uma vez para o log e não muda nada.
- **O gato do canto** (`santuario_gato.py`): segurar 2 s liga ou desliga. Uma piscada lenta = desligou; duas rápidas e uma estrelinha =
  ligou. A escolha fica gravada (`hud-luz-desligada`, ao lado da marca do disjuntor) e vale ao reabrir.
- **Ficaram** o disjuntor (o HUD que morreu com a luz ligada abre na CPU) e a volta à CPU por erro de GL. O gato passa por cima dos dois.
- **Placa ocupada** (3 s sem entregar o quadro): a luz sai, descansa 10 s e tenta de novo. Antes morria até reabrir o HUD.
- Quadros fixos em 10 por segundo.

## A luz muda um pouco por gênero (2026-12-30, `quarto-vivo` Q6)

- **O que muda:** só a cor das lanternas e do ambiente, pela tabela `LUZES` de `santuario_luz_genero.py` (id → tom da lanterna, tom do
  ambiente, força). A luminância de cada luz e a força das lanternas são as da hora: a noite segue noite.
- **Quando:** quarto padrão com o jogo aberto; entra, sai e troca em 2,5 s. Com um tema na placa (de jogo ou só de fundo) não entra nada.
- **De onde vem o gênero:** do `pedir_telas`, não do `pedir_enfeites`. O segundo só tem id com a pasta de enfeites instalada, e a luz tem de
  valer sem ela. É o mesmo ciclo, a mesma loja e a mesma vez na fila.
- **Custo:** nenhum passe nem textura a mais. Medido (chuva, 10 q/s, 8 s, duas vezes): antes 1,43% e 1,51% de GPU; com gênero 1,50% e 1,46%;
  trocando sem parar 1,49% e 1,49%. VRAM 107 MB nos três.
- **Sem GPU:** o quarto fica como está. Na CPU a luz dele é pintada na arte e nem a hora muda; um véu por cima seria outro visual.

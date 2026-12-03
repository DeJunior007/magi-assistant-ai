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
- Continuam em aberto: S4, S5, S7, S8 e S9. Com jogo aberto ainda não foi medido.

## Provisório na integração (T1 a T5b, 2026-12-03)

O Pedro ainda não respondeu estas; o código usa a opção recomendada e cada uma é trocável:

- **S4:** o shader recolore o céu de hoje (`luz_ceu = "shader"`); `"noite"` deixa a luz da noite o dia todo.
- **S5:** nada liga a chuva. A receita e a transição existem (`LuzGpu.chuva`, 0 a 1).
- **S7:** `luz_jogo = "baixa"` (15 → 10 → sem raios e brilho → sem relevo → CPU); `"igual"` nunca baixa; `"cpu"` usa a pintura de
  hoje com jogo aberto.
- **S8:** os painéis não mudam. **S9:** nenhuma arte nova.

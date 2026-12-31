# Roupa de calor da Condessa (2026-12-31)

**Pedido:** a roupa muda com a temperatura, só no visual padrão. No calor ela tira o casaco: o vestido branco é regata, e
o dourado dos detalhes vira pulseira, adorno de ombro e afins, com referência de anime. Frio e morno usam a roupa de hoje.
Só duas variações. Jogo ou tema que troca o visual dela continua mandando.

**Estado:** primeira folha recusada (2026-12-31): a IA trocou o vestido por outro. Refazer pela arte original na próxima cota.
Nada no código ainda.

## Regra que a recusa deixou
**Ela só tira o casaco. O vestido é o que ela já está usando, igual:** comprimento curto, pregas, barra dourada dupla, cinto,
Pochita, meia e bota. Nada disso é redesenhado.
- **Referência obrigatória:** `condessa-pet/pixel-art/fonte/base-34.jpg` (a arte grande de onde saiu o HUD), uma por imagem,
  nunca a miniatura repetida. Costas: `fonte/costas.jpg`. Virada: `fonte/olhando-esq.jpg`.
- **O que o casaco escondia** segue a ficha antiga dela (`concepts/condessa-pet/05-pecas-separadas.jpg`, vestido): regata de gola
  alta, com debrum dourado na gola e nas cavas.
- **Na montagem, da imagem nova só entra o que o casaco cobria** (peito, ombros, braços, adornos e o cabelo atrás).
  Cabeça, cabelo, saia, cinto, Pochita, pernas e botas continuam sendo os pixels originais.

## Decidido
- **Quando:** a temperatura de fora que o HUD já lê (`santuario_clima.tempo()`). Calor a partir de 28 °C, volta abaixo de 26 °C,
  firme por 15 min e no máximo uma troca por hora. Sem leitura, a roupa de sempre.
- **Quem manda:** jogo ou tema com visual próprio → calor → a de sempre. Dormindo, ela não troca: espera acordar.
- **A troca:** a magia que já existe (`acessorio_magia`), em dourado.
- **As peças são originais**, no espírito de anime de fantasia; nada copiado de personagem pronto.
- **Discreta:** gola fechada, alça larga, meia e bota como hoje.
- **Só entra completa.** Com pose faltando ela trocaria de roupa ao andar ou sentar.

## Tamanho (medido em 2026-12-02, `design.md` §2)
Silhueta nova = cerca de 126 desenhos de corpo. A cabeça, o cabelo e o rosto são reaproveitados. Em folha 2×2, umas 32 folhas;
com repetição, cerca de 64 imagens, e a cota de hoje dá perto de 12 por dia.

## Ordem
1. Conceito na arte original: borboletas douradas primeiro (as mesmas do casaco), depois uma ou duas variações só de adorno → **ele escolhe**.
2. Mestre da escolhida em 4 vistas (frente, virada, costas, sentada) → **ele aprova**.
3. Os corpos parados primeiro (idle, fala e a maioria das expressões usam só 2), depois braços, andar, sentar e PC, escada, dormir.
4. Montagem: corpo novo sob a cabeça e o cabelo de hoje, com a máscara das mechas. Prévia em movimento.
5. Código: a regra da temperatura, a folha alternativa por quadro, a troca; testes; HUD.

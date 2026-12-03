# Requisitos: luz em shader e profundidade do santuário

> **Status (2026-12-03): proposta.** Protótipo pronto, nada ligado ao HUD. O que o Pedro já decidiu está no fim de
> [APROVACAO-2026-12-02.md](../santuario-pecas/APROVACAO-2026-12-02.md); o que falta está em [DECISOES.md](DECISOES.md).
> Arquitetura e medidas em [design.md](design.md), tarefas em [tasks.md](tasks.md).

## Problema

- A luz do quarto está pintada na arte: dia, tarde e noite são iguais, e nada reage a ela.
- A sensação de profundidade é pequena. Hoje o ambiente anda ±3 px e o céu ±11 px: são dois planos, e tudo dentro do
  quarto (grade do fundo, vaso, quiosque, borda da frente) anda junto.
- A Condessa e os pets não recebem a luz da cena no tema padrão.

## Objetivo

O quarto de hoje com luz como a dos mods de shader do Stardew Valley e profundidade de verdade, na placa de vídeo, sem
mudar a arte instalada.

## Requisitos

| id | o que | vem de |
|---|---|---|
| L1 | Sombra e luz dinâmica: as seis lanternas, a luz de fora pelos vãos, sombra do que está na frente no que está atrás | Pedro, 02/12 |
| L2 | Cor e brilho (bloom) por hora | Pedro, 02/12 |
| L3 | Raios da lua ou do sol, poeira, névoa por distância | Pedro, 02/12 |
| L4 | Reflexo e água: piso molhado com poças na chuva | Pedro, 02/12 |
| L5 | GPU sempre ligada, com **teto de 2% de GPU e 400 MB de VRAM** | Pedro, 02/12 |
| L6 | Dois estilos prontos para comparar: pixel em degraus e suave | Pedro, 02/12 |
| L7 | Iluminação completa nela e nos pets, **sem perder a leitura**: cabelo e roupa reconhecíveis à noite | Pedro, 02/12 |
| L8 | Quarto de hoje primeiro; a luz nova não escurece de novo o que já é escuro na arte | Pedro, 02/12 |
| L9 | Profundidade maior: mapa de profundidade, luz e névoa por distância, desfoque leve do fundo. **Sem** novas camadas de parallax | Pedro, 02/12 |
| L10 | Nenhum buraco nem rasgo em nenhuma posição da câmera | esta proposta |
| L11 | Se a GPU falhar, o HUD volta sozinho para a pintura de hoje, sem sumir nada da tela | esta proposta |
| L12 | Toda mudança de hora, de estilo e de GPU para CPU é animada | regra do Pedro |
| L13 | O HUD não ganha dependência: PySide6 e numpy, sem scipy | regra do projeto |
| L14 | Painéis, textos, balão e cartões continuam iguais e nítidos: a luz não passa por eles | esta proposta |

## Fora desta proposta

- Arte nova. A seção 8 do [design.md](design.md) diz o que refazer e traz os pedidos prontos; **nada foi gerado**.
- Vulkan, HDR e qualquer mudança no monitor do jogo.
- O fogo do braseiro como sétima luz está no plano (T6), mas não no protótipo.

# Aprovação do Pedro — ideias de assistente (2026-10-29)

Respostas dele, uma a uma, aos brainstorms em `brainstorm/1-vida-pratica.md`, `2-lazer.md`,
`3-aprender-lembrar.md` e `4-presenca.md`. **Este arquivo manda.** Regras de fundo continuam as de
`brainstorm/contexto.md` (assistente pessoal; nada dos produtos dele; não programar por dentro dela;
não gastar token à toa — regra/if/IA local primeiro). Combina com o aprovado em
`specs/ayanami-plataforma/APROVACAO-2026-10-29.md` (bom dia, diário, aula, pesquisa sob pedido,
SearXNG, Miniflux, IA local, e-mail, Beszel, ping).

## Vida prática (1-vida-pratica.md)
| Ideia | Decisão |
|---|---|
| ★1 Clima + alertas do INMET (push urgente laranja/vermelho) | **Sim** |
| ★2 Lembrete por contexto ("quando eu…") | **Sim** |
| ★3 Contas fixas e vencimentos | **Não** |
| ★4 Lista de compras por voz (com sugestão de ritmo) | **Sim** |
| ★5 Lista de desejos com preço-alvo | **Sim** |
| 6 Agenda Google (iCal só leitura) | **Sim** |
| 7 Gastos pelas notificações do banco (app Android) | **Sim** |
| 8 Rastreio de encomendas | **Sim** |
| 9 Pausas e água que respeitam o jogo · 10 Sono estimado | **Sim** |
| 11 Manutenção da casa e documentos com validade · 15 Garantias/notas pela câmera | **Sim** |
| 12 Modo "saindo de casa" | **Sim** |
| 13 Raio-x das assinaturas | não perguntado — fica para depois |
| 14 Datas, aniversários, feriados, ponte · 17 Domingo: a semana em um minuto | **Sim** |
| 16 Remédio/suplemento com estoque | não perguntado — fica para depois |
| 18 Casa além das TVs (tomadas/luz Tuya) | **Sim** (exige comprar hardware) |

## Lazer (2-lazer.md)
| Ideia | Decisão |
|---|---|
| ★1 Radar de promoção da wishlist Steam (IsThereAnyDeal BR) | **Sim** |
| ★2 "Onde eu assisto isso?" (TMDB/JustWatch) | **Sim** |
| ★3 "Terminei o 8" (progresso por voz; AniList + lista local) | **Sim** |
| ★4 Agenda de lazer da semana | **Sim** |
| ★5 "Onde eu parei?" (anime/série e jogos) | **Sim** |
| 6 Backlog honesto · 7 Anti-spoiler | **Sim** |
| 8 Assistindo junto na TV | **Sim** |
| 10 Caça às conquistas · 18 Jogos grátis que valem | **Sim** |
| 14 Retrospectiva do mês (com 9 Last.fm) | **Sim** |
| 11, 12, 13, 15, 16, 17 | não perguntados — ficam para depois |

## Aprender e lembrar (3-aprender-lembrar.md)
| Ideia | Decisão |
|---|---|
| ★1 Caixa de entrada única (anota/guarda/compartilhar) | **Sim** |
| ★2 "Lembra quando…" (busca híbrida, sem LLM pago) | **Sim** |
| ★3 Revisão espaçada por voz (FSRS) — do que ele fala/salva e do inglês | **Sim** |
| ★4 Lembrete por contexto | **Sim** (mesma peça do vida-prática ★2) |
| ★5 Resumo de vídeo do YouTube pela legenda | **Sim** (madrugada grátis ou na hora ~US$ 0,01) |
| 9 Foto de documento vira texto e prazo | **Sim** |
| 12 "Guarda isso" da tela do PC | **Sim** |
| 13 Ler junto PDF/artigo | **Sim** |
| 17 Estudo dirigido ("aprender X em 4 semanas") | **Sim** |
| 6, 7, 8, 10, 11, 14, 15, 16 | não perguntados — ficam para depois |

## Presença (4-presenca.md)
| Ideia | Decisão |
|---|---|
| ★1 Porteiro da fala (cota ~6/dia, brechas, cala com microfone) | **Sim** |
| ★2 Modo foco com bandeja | **Sim** |
| ★3 Voz com humor no Kokoro (inclui sussurro de madrugada) | **Sim** |
| ★4 "E aí, como foi?" | **Sim** |
| ★5 Cofre de afeto (com tela de ver/apagar) | **Sim** |
| 6 Chegada e saída · 8 Hora de dormir com tato | **Sim** |
| 9 Notificação com rosto | **Sim** |
| 12 Papel de parede vivo · 13 Widget | **Sim** |
| 14 Modo rua (fone) · 17 Android Auto por conversa | **Sim** |
| 7, 10, 11, 15, 16 | não perguntados — ficam para depois |

## Decisões do design (2026-10-29, perguntas ao Pedro)
- **D2 casa/fora:** pelo **aparelho da casa**. O celular testa na rede local se enxerga um
  aparelho que fica sempre ligado (o PC ou a TV), sem permissão de localização.
- **D3 permissões novas do app:** **aprovadas todas**: leitura de notificações (gastos),
  papel de parede e "guarda isso". O app pede cada uma só quando a função for ligada.
- **D17 Android Auto:** **não tem carro com Android Auto**, então a frente sai do plano por
  enquanto.

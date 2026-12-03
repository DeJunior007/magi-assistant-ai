# Tarefas: roupas da Condessa

> **PROPOSTA (2026-12-02). Nenhuma tarefa está liberada.** A única etapa aberta é a F0, do Pedro. Depois dela, cada onda
> termina num ponto de aprovação dele. Números em [design §2](design.md#2-o-que-foi-medido).

**0** F0 *Pedro* → **1** V1 → *Pedro* → **2** Z1, R1, K1 → **3** A1 → *Pedro* → **4** I1 → F1 *Pedro* → **5** A2, A3

- [ ] **F0. Ideias e decisões (Pedro).** Prévia `60-roupas-ideias.png`; respostas da [DECISOES.md](DECISOES.md) viram
  `APROVACAO-<data>.md`. **Pronto:** lista das ideias que seguem, e D1 a D6 respondidas.

## Onda 1: ver antes de gastar

- [ ] **V1. A roupa em movimento.** *Depende de:* F0. Fora do repo: o mapa de zonas de **4 tags** (`idle`, `andar`, `costas`,
  `dormindo-sentada`) e um GIF de cada roupa aprovada no quarto, de dia e de noite. 8 + 2 + 1 + 2 = cerca de 13 desenhos de
  corpo a mapear. **Pronto:** ele vê se a estampa salta e se a roupa clara estoura. 1 agente. 0 de cota.

**Ponto de aprovação 1.** Se a estampa não convencer, seguem só as de cor lisa.

## Onda 2: a base

- [ ] **Z1. Mapa de zonas completo.** *Depende de:* V1 aprovada **e** das folhas novas (comer, sentada no PC) instaladas.
  `hud/tools/condessa_zonas.py` → `condessa-zonas.{png,json}`; 126 a 160 desenhos de corpo revisados, mais os das folhas
  novas. **Pronto:** testes do design §8 e folha de contato por tema. 2 agentes. 0 de cota. É a maior tarefa.
- [ ] **R1. Regra e clima.** *Depende de:* F0. `roupa_regra.py`, `roupa_clima.py`, testes com relógio e rede falsos. Conferir
  os termos da fonte do clima antes. **Pronto:** a tabela de prioridade em testes. 1 agente. Não muda a tela.
- [ ] **K1. A roupa no ator.** *Depende de:* Z1 (o formato basta). `roupa_zonas.py`, `definir_roupa`, uma magia só para roupa e
  acessório. **Pronto:** sem roupa, idêntico a hoje; ≤ 2 ms por quadro novo. 1 agente.

## Onda 3: as roupas de cor

- [ ] **A1. As cinco primeiras** (I1, I3, I7, I9, I13, ou as que ele escolher). *Depende de:* Z1, K1. Paletas, estampa,
  máscara emissiva da I13. **Pronto:** folha de contato de cada uma em todas as poses e o GIF da troca com "tcham". 1
  agente. 0 de cota.

**Ponto de aprovação 2:** ele vê as folhas de contato e os GIFs. Só o que ele aprovar é ligado.

## Onda 4: ligar

- [ ] **I1. Ligar no HUD**, desligado por padrão até ele dizer que sim. *Depende de:* A1, R1.
- [ ] **F1. Pedro no monitor:** um dia com clima, um jogo, uma noite, uma troca de tema.

## Onda 5: o que pede desenho (cada uma aprovada à parte)

- [ ] **A2. Kigurumi só dormindo (I8).** 22 a 38 desenhos de corpo, mais o capuz. 6 a 10 folhas, 12 a 20 imagens. Protótipo de
  1 pose → aprovação → o resto. Esperar a decisão do cabelo se ele for trocar logo: o capuz esconde parte das mechas.
- [ ] **A3. Peças de cabeça e gola** (I2, I4, I11, I16): 5 a 12 desenhos cada, 2 a 3 folhas, 4 a 6 imagens.
- [ ] **A4. Roupa de corpo inteiro** (I6, I14): 126 desenhos, 32 folhas, cerca de 64 imagens por roupa. **Recomendo não
  fazer** antes da decisão do cabelo.

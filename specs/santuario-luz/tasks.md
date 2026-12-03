# Tarefas: luz em shader e profundidade

> Só começam depois das respostas de [DECISOES.md](DECISOES.md). Uma por vez, cada uma com commit próprio e sem reiniciar o HUD sem
> o Pedro. Testes de GPU: curtos, fora da tela e sem jogo aberto.

- [x] **P0. Protótipo** fora do HUD: mapa, cinco passes, dois estilos, quatro horas, medida por processo, prévias 01 a 09.
- [x] **T1. Mapas do quarto de hoje.** Revisar os dois PNG com o Pedro, instalar em `hud/images/santuario/`. Teste dos mapas.
  Depende de S2. Feita em 2026-12-03 com os mapas do protótipo, sem mudança.
- [x] **T2. `santuario_gpu.py` fora da tela.** Passes do protótipo, texturas com retângulo sujo, leitura por PBO medida contra a
  síncrona, `fechar()` limpo. Aceite: 15 quadros, câmera andando, ≤ 2% e ≤ 400 MB em três rodadas. Depende de S1 e S6.
  Feita: 85 MB e até 1,52% a 15 quadros (design, "Medido no HUD").
- [x] **T3. Horas.** Receitas e mistura por minuto a partir de `hora_em`, sem Qt. Transição de 2 s no salto. Depende de S3 e S4.
  Feita. A S4 está provisória (o shader recolore o céu; `luz_ceu`).
- [x] **T4. Vigia, escada e disjuntor**, com relógio e medidas injetados nos testes. Depende de S7.
  Feita. S7, por enquanto: `luz_jogo = "igual"`; decide-se no teste com jogo (T10).
- [x] **T5. Na `TelaSantuario`**, atrás da chave `[hud] luz`, com padrão `"cpu"`. Aceite: em `"cpu"`, pixel a pixel igual a
  hoje; em `"gpu"`, clique, balão, escada e andar de cima certos. Desligar `santuario_luz.aplicar` e `iluminar` com a GPU.
  Feita. Balão, área de clique (com a câmera no extremo), escada e varanda conferidos em imagem, não com o mouse de verdade.
- [x] **T5b. Sombra por quadro:** a altura da sola vem do quadro atual (andar, pulo, sentar) e dos pets. Prévia antes de ligar.
  Feita: `13-sombra-na-sola.gif`. Dos pets, só a gata foi vista.
- [ ] **T6. O que brilha:** camada de luz própria e braseiro como sétima luz. Pikachu, pets e acessórios conferidos.
  Quase: a camada e o braseiro existem e foram vistos; falta conferir Pikachu, lobo, corvo e acessórios.
- [ ] **T7. Câmera nova:** amplitude da S2, no ritmo da luz. Rever a D3 do `santuario-vivo`.
  Quase: já anda assim com a GPU; falta o Pedro ver e rever a D3.
- [ ] **T8. Troca de tema:** mapa novo bloco a bloco na varredura; sem mapa, duas profundidades.
  Parte: **tema de fundo** já vale com a luz (design, 9.1), e a magia corre na pintura de sempre, com a luz fora. Falta o tema de
  cenário e medir na placa.
- [x] **T9. Clima** (S5) com transição animada.
  Feita sem rede de verdade e sem a placa: falta conferir a chamada e medir a transição na GPU.
- [ ] **T10. Medida com jogo**, com o Pedro olhando: quadros do jogo com e sem, p95 do HUD, fila da leitura de volta, log do
  amdgpu. Só depois disto a chave passa a `"gpu"` por padrão.
- [ ] **T11. Arte** da seção 8 do design, na ordem da S9.
- [ ] **T12. (se precisar)** `QOpenGLWidget` no lugar da leitura de volta.

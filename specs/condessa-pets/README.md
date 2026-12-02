# condessa-pets — pets dos jogos e animações de transição

> **Estado:** rascunho de escopo (2026-11-30). O SDD completo (requirements, design, tasks) será escrito
> **em outra sessão**. Nada aqui foi aprovado como D* ainda. O Pedro aprova as ideias antes do código.

Os pets saíram de `specs/condessa-acessorios/` (seção P*) e passaram para cá, a pedido do Pedro, por dois
motivos: a sessão dos acessórios ficou longa, e os pets precisam de uma frente própria de **animação**.

## Escopo

1. **Pets dos jogos.** As decisões já tomadas continuam valendo: `specs/condessa-acessorios/requirements.md`
   (I7, R10, D7, D9) e `APROVACAO-2026-11-29.md` (protótipos aprovados).
   - **Cyberpunk 2077:** drone **Bombus** (LED amarelo; não é abelha) e **Capri** (Edgerunners 2),
     pequena e em pixel art, com glitch.
   - **The Witcher 3:** **corvo** (pousado) e **lobo branco**. O lobo é baseado no medalhão da Escola do
     Lobo, com olhos de bruxo que brilham à noite. É pet de chão e só fica no andar de baixo.
   - **Hogwarts Legacy:** **Edwiges** (pousada; às vezes vai ao ombro dela).
   - **Pokémon:** o **Pikachu**, que já existe (`hud/wired/pikachu.py`), entra no mesmo pacote de revisão
     das animações.
2. **Animações de transição** (pedido do Pedro, 2026-11-30). Todo pet precisa de quadros **entre** os
   estados, para não pular de uma pose a outra. Exemplos:
   - sentar ↔ deitar ↔ dormir;
   - andar → parar;
   - pousado → levantar voo → pousar;
   - entrar e sair (com a magia M1);
   - virar de lado.
3. **Revisão da gata.** Segundo o Pedro, ela "está fulera" nas transições. Entra aqui também, com o mesmo
   padrão de transições.

4. **Andar mais fluido, em todos** (pedido do Pedro, 2026-12-02; **baixa prioridade**): "pegar todos os pets até
   o gato e revisar suas animações, principalmente de andar, para ter mais fases, pois hoje tá tudo muito
   travado".
   - **Quais:** a gata, o Pikachu, o lobo e o corvo (os dois do Witcher usam folhas provisórias), e os que vierem.
   - **Medida de hoje:** o `gato-andar` tem **4 quadros de 160 ms** (`hud/images/condessa/gato/gato-sheet.json`),
     com 2 para começar e 3 para parar.
   - **Ponto de partida:** 8 fases no andar (o ciclo da Condessa tem 8), o passo casado com a velocidade para a
     pata não escorregar, e começar, parar e virar desenhados. O número final é decisão do SDD dos pets.
   - **Ordem:** depois da onda 1 de [`condessa-rotinas`](../condessa-rotinas/requirements.md), que faz a gata e o
     Pikachu saírem do caminho dela e deixa o andar deles mais à vista.

## Como a arte é feita (já combinado)

- **Portão:** a arte final de um pet só começa depois que o Pedro aprova o protótipo dele na pasta
  `~/Documentos/condessa-pet/pixel-art/aprovacao/acessorios/`.
- As **bases dos sprites** (poses e quadros-chave, incluindo os de transição) são geradas no **Google AI
  Studio (Nano Banana)**, em folhas 2×2 de 2K, a partir do protótipo aprovado. O prompt leva **sempre a
  imagem de referência real e o nome do personagem**.
- Depois vêm a redução à grade e à paleta, a limpeza, as peças rígidas e a montagem da folha + json, como em
  `~/Documentos/condessa-pet/pixel-art/` (`gato_fonte.py`, `pikachu_fonte.py`).
- As referências ficam em `~/Documentos/condessa-pet/pixel-art/fonte/ref/` (capri, bombus, edwiges…).
- Arte de terceiros fica fora do repo, em `$MAGI_ACESSORIOS_DIR/pets/<id>/`.

## Para a próxima sessão

- Escrever requirements/design/tasks: o catálogo de estados e transições por tipo de pet (chão, pousado,
  flutuante), o número de quadros por transição, a máquina de estados comum e as vagas (`geometria.py`).
- Decidir a ordem (sugestão: a gata e o Pikachu primeiro, porque já estão no HUD; depois Witcher, Cyberpunk
  e Hogwarts).

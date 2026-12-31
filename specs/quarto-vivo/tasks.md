# Tarefas

| id | tarefa | depende | status |
|---|---|---|---|
| T0 | esconder os 15 conjuntos atuais | | feita (guardados, não apagados) |
| T1 | tirar o Learning Mode | | feita |
| T2 | HUD que dorme quando está coberto | | feita (cochilo de 5 min em `[hud] cochilo_min`); falta ver na sessão de verdade |
| T3 | luz por gênero e LED da narrativa | | feita; o LED acende com `"vivo": "led"` no acessorio.json, depois de reiniciar o HUD |
| T4 | cabelo solto em toda animação | | feita no HUD e no overlay (`cabelo_solto.py`; folha trocada = rodar `hud/tools/condessa_cabelo.py` de novo) |
| T5 | recortar objeto e sombra da foto do quarto | | feita: `no-quarto/{recortar,montar}.py` (fora do repo) |
| T6 | os 15 conjuntos (com Carpeado, Naglfar, trem e True Jedi) | T5, cota | 11 de 15 (narrativa, witcher, rdr2, fazenda, sobrevivencia, aventura, sonserina, lego, rpg, jrpg, cartas); faltam luta, fps, esporte e party, com pedidos em `no-quarto/pedidos/PENDENTES.md` |
| T7 | folhas: escada (piloto), digitar em pé, digitar sentada, sentar, brava, acenar, pulinho | T4, cota | |
| T8 | folhas: Pikachu andando, corvo voando e pousando | cota | |
| T9 | ela usa os enfeites; pets reagem; chegam pela mão dela | T6 | |
| T10 | torre LEGO que cresce | T6 | |
| T11 | identidade da Ayanami no HUD (D1, D11, D17) | | feita; lacre, chaves e lanterna esperam arte (`arte-identidade.md`), e chaves e lanterna também o estado vindo do servidor |
| T12 | vapor e tráfego em Night City | cota | |
| T13 | overlay mostra o que ela fala (revê a D5 de `condessa-overlay`: antes era "sem balão") | | feita: caixa ao lado do cartão; falta ver com voz de verdade |
| T14 | overlay com luz de verdade e animação nova | T4 para o cabelo | feita, com cabelo solto e boca na fala; falta ver no desktop |
| T15 | overlay saindo da tela no login | | feita: a regra do KWin guardava a posição do tamanho antigo (220 px) e o cartão tem 576 |

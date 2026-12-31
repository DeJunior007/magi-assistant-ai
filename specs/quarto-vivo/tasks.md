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
| T9 | ela usa os enfeites; pets reagem; chegam pela mão dela | T6 (11 de 15 bastam para começar) | dividida em T9a e T9b |
| T10 | torre LEGO que cresce | T6 | |
| T11 | identidade da Ayanami no HUD (D1, D11, D17) | | feita; lacre, chaves e lanterna esperam arte (`arte-identidade.md`), e chaves e lanterna também o estado vindo do servidor |
| T12 | vapor e tráfego em Night City | cota | |
| T13 | overlay mostra o que ela fala (revê a D5 de `condessa-overlay`: antes era "sem balão") | | feita: caixa ao lado do cartão; falta ver com voz de verdade |
| T14 | overlay com luz de verdade e animação nova | T4 para o cabelo | feita, com cabelo solto e boca na fala; falta ver no desktop |
| T15 | overlay saindo da tela no login | | feita: a regra do KWin guardava a posição do tamanho antigo (220 px) e o cartão tem 576 |

## Segunda rodada (2026-12-30, noite): "dá uma caçada na otimização" e o que está aberto e não gasta cota

| id | tarefa | arquivos | pronto quando |
|---|---|---|---|
| O1 | caçar CPU no santuário (o HUD gasta 16 a 21% de um núcleo parado, sem jogo) | `tela_santuario.py`, `santuario_gpu*.py`, `santuario_particulas.py` e elementos do quarto, menos enfeites, pets e ela | os 3 maiores gastos medidos e cortados, sem mudar pixel |
| O2 | overlay parado de volta a até 3% e falando até 8% | `condessa_overlay.py`, `overlay_*.py`, `cartao_*.py`, `tela_cartao.py` | medida antes e depois |
| O3 | o resto do HUD e do PC: abertura, memória, timers, processos, painéis fora do santuário | `gamerhud.py`, painéis fora do santuário, serviços `magi-*` (só leitura) | lista medida; cortes seguros feitos |
| T9a | o enfeite chega pela mão dela, e ela usa os enfeites | `santuario_enfeites.py`, `enfeites_uso.py` (novo), `rotinas_vida.py`, `diretor.py` | testes e GIF, com as poses que já existem |
| T9b | os pets reagem aos enfeites | `enfeites_pets.py` (novo), `pet_vivo.py`, `pikachu_rotina.py`, `pets_witcher.py` | testes e GIF |
| T10 | torre LEGO que cresce com o tempo de jogo | `santuario_generos.py`, `enfeites_niveis.py` (novo), montador fora do repo | níveis recortados da torre aprovada; teste |
| N1 | notícias zeradas no PC | `magi/news/`, `magi/common/secrets.py`, `deploy/` | **feito, sem código:** já estava resolvido desde 20/12 (`04606f6`); a nota de estado é que estava velha |
| N2 | ela não dorme mais no chão: ninho com guardiões, que muda por cenário (pedido de 30/12) | `santuario_ninho.py` (novo), `rotinas_vida.py`, `diretor.py`, `condessa_ator.py` | ela sobe e desce do ninho sem pulo; santuário com fadinhas; Night City na cama dela; Lumiose com um bichão de pelúcia |
| A1 | cartaz da Ayanami por jogo: ela redesenhada inteira, sem corpo colado na cabeça de sempre (pedido de 30/12) | arte fora do repo | 17 cartazes novos; onde a interface muda (Cyberpunk, Pokémon), tela de neon e tela de celular no lugar do pergaminho |
| A2 | a cara do celular no Pokémon: sai a aba mal feita, entra o Plugue, espírito elétrico original | arte fora do repo, `santuario_molduras.py` (canais) | encaixe conferido ampliado, piscada e faísca |

**Contrato entre T9a, T9b e T10.** `santuario_enfeites.Enfeite` (dona: T9a) ganha `tocar(tag, mono) -> bool` (toca uma vez uma tag da
folha, se existir e ele estiver parado no lugar) e `ocupado_por: str | None` (`"ela"`, `"pet"` ou ninguém). Quem usa lê
`tela.enfeites.elementos` (cada um com `.d.nome`, `.d.vaga`, `.d.plano`, `.caixa(mono)` em px QHD e `.p.folha.tags`). T9b e T10 escrevem
contra esse contrato com um dublê nos testes. Os ganchos em `tela_santuario.py` vão no relatório: quem liga é o orquestrador.


**Fechamento da segunda rodada (30/12).** Prontas e testadas: O1, O2, O3, T9a, T9b, T10 e N2 (santuário e Night City; as
fadinhas entraram na mesma noite). O1 mediu −31% de instruções com o quarto parado e −39% com a luz da GPU;
O2 mediu 5,5 → 3,6% parado (a meta era 3%), 9,0 → 7,2% falando e zero com a janela escondida, com a máquina cheia.
A1: prontos cyberpunk (tela de neon), pokemon (tela do celular) e witcher; faltam 14. A2: o Plugue está no celular, de
olhos abertos; falta a arte de olhos fechados para ele piscar. À espera de cota: isso, o ninho de Lumiose e os enfeites
de luta, fps, esporte e party.
Ainda não vistos no quarto de verdade: os pets reagindo e a torre subindo de nível durante um jogo.

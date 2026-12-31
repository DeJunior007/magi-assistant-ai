# Design e contrato da rodada

Pacote novo: `hud/wired/companhia/` (puro, sem Qt, testável com relógio e `rng` de fora). Desenho com Qt fica fora dele.

| Peça | Arquivo | Dono |
|---|---|---|
| Reação no corpo, filtros, bom dia, presença, nomes, placar | `reactions.py`, `reacoes/*`, `diretor.py`, `condessa_estado.py`, `integration.py`, trecho do nome do jogo em `gamerhud.py` | A1 |
| Clique nela | `companhia/cliques.py`, `companhia/alvos.py`; mouse em `gamerhud.py`; `tela_santuario.py` (acerto e cursor) | A2 |
| Baralho, teto, falas | `companhia/baralho.py`, `companhia/teto.py`, `persona/falas/*.toml` | A3 |
| Motor da conversa e vínculo | `companhia/dialogo/{cena,motor,vinculo}.py`, `persona/cenas/*.toml` | A4 |
| Caixa da conversa | `santuario_dialogo.py` | A5 |
| Lei da voz, reações novas, roteiro | `persona/` | Conselho |

## Portas (assinaturas que os outros podem supor)

```python
# A1, em WiredUI
gesto(nome: str, causa: str, *, prio: int = 1) -> bool   # pede um gesto ao corpo; False = não cabe agora
dizer(texto: str, *, prio: int = 2, secs: float | None = None) -> bool

# A3
Baralho(pasta, estado_file, clock=time.time, rng=None)
  .tirar(chave, variante=None, jeito=None, **fmt) -> Carta | None   # Carta(id, texto, gesto)
  .cortar(id) / .descansar(chave, segundos)
Teto(estado_file, clock).pode(tipo, situacao) -> bool ; .anotar(tipo, id, saiu: bool, motivo)

# A4
Conversa(cena, vinculo, baralho=None, clock, rng)
  .abrir() -> Tela ; .escolher(i) -> Tela ; .sair(motivo) -> Tela | None ; .tick(agora) -> Tela | None
Tela(texto, opcoes: tuple[str, ...], gesto, jeito, fim: bool)
motivo de saída: "tchau" | "agora_nao" | "fechou" | "ignorou" | "interrompida"
Vinculo(estado_file, clock): .marcas, .confianca, .provocacao, .jeito() -> "rainha" | "experimento" | "trilha"

# A5
CaixaDialogo(): .mostrar(tela, mono) ; .fechar(mono) ; .avancar(mono) -> bool ; .prazo(mono) -> float
  .acerto(pos) -> int | "fechar" | None ; .sobre(pos) ; .area() -> QRect ; .pintar(p)
```

Enquanto a peça do outro não existe, use um dublê no teste. Gancho em arquivo de outro dono vai no relatório.

## Regras do corpo
- Falar, ouvir e estado do núcleo ganham de tudo. Clique dele ganha de reação. Reação ganha de rotina só se for
  importante; a comum espera a rotina terminar ou some em 8 s.
- Dormindo, reação não levanta ela. Clique tem as respostas próprias do sono.
- Gesto só se a folha existir (`ator.rotinas_disponiveis()`): sem folha, cai para um gesto vizinho, nunca erro.
- Um gesto de reação a cada 25 s; resposta a clique não espera isso.

## A conversa
- Cena curta: 4 a 6 passos, caminhos que se separam e se juntam, marcas que ficam. Nada de árvore pura.
- Toda tela tem saída. A saída é a última opção, sempre visível, e fechar por fora vale o mesmo.
- Sair **nunca** baixa confiança, nunca gera cobrança, nunca pede "tem certeza?". Ela pode lembrar com graça, uma vez.
- (Conselho, 2026-12-31) Interrompida, fechada ou ignorada por 90 s: sem fala. O lugar fica guardado 7 dias e só ele retoma.
- (Conselho) O jeito: 1 ponto por opção escolhida, até 3 por jeito por dia, teto 8, meia-vida de 2 dias; entra com 4 e 2 de vantagem, sai
  abaixo de 1,5; troca na virada da noite. `Vinculo.jeito()` é `None` no normal. Aviso sério, pergunta do Claude e comando saem no tom normal.
- Convite dela: balão que se pode ignorar; no máximo 1 por dia; nunca em jogo, chamada, foco ou noite.

## Dados pessoais
Repo público. Nada de data de aniversário, cliente, caminho de casa ou conversa real no código, no teste ou na fala.
Estado em `~/.local/state/magi/`; preferência pessoal em `~/.config/magi/`.

# Design

## Enfeites dentro do quarto
- **Entrada:** a foto do quarto vazio (1200×896, px QHD 870..2070 × 130..1026). **Saída da IA:** o mesmo quarto com até 4 objetos.
- **Recorte:** alinhar, diferença com o quarto vazio, um componente por objeto; a sombra vira preto com alfa. Fora dos objetos nada é aproveitado.
- **Lugares:** móvel no piso; coisa leve no corrimão; pano na viga ou na pedra. Livres: a escada (x 1850..1990), o braseiro, o computador
  e a passagem dela. As `VAGAS` ganham as caixas novas; o formato do `enfeites.toml` não muda.
- **Movimento:** as mesmas funções do `quatro-por-folha/montar.py`, sobre o recorte.

## Cabelo
- Ferramenta fora do tempo real: lê as folhas, acha o cabelo, aplica atraso e onda (zero na raiz, máximo na ponta) e grava folhas do mesmo
  tamanho e com os mesmos quadros. Custo zero no HUD e na memória. Nenhum pixel é pintado: só muda de lugar.
- Laço fecha sem pulo. O que está na frente do cabelo (mão, objeto, presilha, brinco) fica parado.

## Código em paralelo
Três frentes com arquivos disjuntos, uma worktree cada: T1 Learning Mode, T2 sono do HUD, T3 luz por gênero e LED.
`hud/gamerhud.py` é da T2; a T1 lista no relatório o que tirar dele. `tela_santuario.py` é da T1; a T3 lista o gancho de que precisa.

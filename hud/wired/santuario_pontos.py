"""Medidas do santuário (M1, 2026-11-27): onde a Condessa e os pets ficam no quarto novo. Só números.

Medido por ``hud/tools/santuario_medir.py`` nas camadas de ``hud/images/santuario/`` (2560×1440, o
monitor DP-1; os valores estão em **px QHD**, ``base(v)`` converte para a base 1920 do HUD). Conferido
na prévia com o quadro idle 7 da folha oficial colado em cada ponto (k = 1, 229 px de altura).

O quarto tem dois andares abertos para a cidade:

- **piso de baixo**: chão de tábuas visível de y ≈ 925 (pé do guarda-corpo, ao fundo) até y ≈ 1005 (borda
  da frente); o guarda-corpo de baixo fica **atrás** dela (topo em y ≈ 861). Os pés ficam em ``PISO_BAIXO``.
- **piso de cima**: o chão **não aparece**. O guarda-corpo de cima (y 440–540) e a viga de pedra
  (y 540–585) ficam **na frente** dela: lá em cima ela aparece da cintura para cima e entre as grades.
  Quem está no andar de cima é desenhado antes de ``FRENTE_CIMA`` (o recorte do ambiente com o
  guarda-corpo e a viga, ``images/santuario/frente-cima.png``, colado em ``FRENTE_CIMA_XY``). Os pés
  ficam escondidos atrás da viga, em ``PISO_CIMA``.
- **escada**: na direita, entre os dois pisos; trilhos em x 1852–1867 e 1957–1975, degraus a cada ~50 px,
  do chão de baixo (y ≈ 986) até a viga (y ≈ 569). Subindo, ela passa por trás da viga (``FRENTE_CIMA``):
  parece entrar pelo alçapão.
- **esquerda**: x < ``BORDA_ESQ`` fica atrás da coluna de painéis (MAGI SYSTEM, molduras): é por onde os
  pets saem e entram nos dois andares (aprovação 2026-11-27, D9). A Condessa não sai do quarto.

As molduras (parada, por cima de tudo) cobrem x < 771 e y > ~1020 no meio da tela.

Parallax (SDD ``santuario-vivo``): tudo daqui está no plano do ambiente e soma o mesmo deslocamento.
"""

from __future__ import annotations

QHD = (2560, 1440)
BASE_K = 1920 / 2560  # base 1920 por px QHD


def base(v: float) -> float:
    """px QHD → base 1920."""
    return v * BASE_K


# ---------------------------------------------------------------- pisos (y dos pés) e limites x

PISO_BAIXO = 975  # pés no meio das tábuas (o quiosque apoia em ~984)
PISO_CIMA = 565  # pés atrás da viga (escondidos); topo do guarda-corpo de cima em 440
PISOS = {"baixo": PISO_BAIXO, "cima": PISO_CIMA}

#: limites do x do corpo dela (centro) em cada piso: parede/painéis à esquerda, escada/parede à direita
LIMITES = {"baixo": (860, 1840), "cima": (860, 1830)}
#: daqui para a esquerda o corpo some atrás dos painéis (molduras): saída e entrada dos pets
BORDA_ESQ = 760

# ---------------------------------------------------------------- escada

ESCADA_X = 1912  # centro dos degraus (entre os trilhos 1852–1867 e 1957–1975)
ESCADA_TRILHOS = ((1852, 1867), (1957, 1975))
ESCADA_PE = 986  # fim dos trilhos no chão de baixo
ESCADA_TOPO = 569  # começo dos trilhos na viga
ESCADA_DEGRAU = 50  # passo vertical dos degraus (≈)

# ---------------------------------------------------------------- pontos: nome → (x do corpo, piso)

PONTOS = {
    "casa": (1300, "baixo"),
    "terminal": (1690, "baixo"),  # quiosque x 1630–1745, base em ~984; ela digita de costas para nós
    "parapeito": (930, "baixo"),  # ponta esquerda do guarda-corpo de baixo (poste com vaso em ~870)
    "escada-pe": (ESCADA_X, "baixo"),
    "escada-topo": (ESCADA_X, "cima"),
    "varanda": (1250, "cima"),  # olhar a lua, chá, pétala
    "braseiro": (1308, "baixo"),  # noite e chá (D4: embaixo); à direita do fogo, olhando para ele (C3)
}
#: onde a gata fica quando a Condessa está em cada ponto (x, piso): ao lado, sem encostar no corpo
GATA_PONTOS = {
    "casa": (1420, "baixo"),
    "terminal": (1560, "baixo"),
    "parapeito": (1060, "baixo"),
    "escada-pe": (1780, "baixo"),
    "escada-topo": (1760, "cima"),
    "varanda": (1120, "cima"),
    "braseiro": (1440, "baixo"),
}

# ---------------------------------------------------------------- recortes e caixas (x, y, w, h)

FRENTE_CIMA_XY = (790, 430)  # canto do recorte ``frente-cima.png`` (x 790–2005, y 430–585)
FRENTE_CIMA_TAM = (1215, 155)
GUARDA_CORPO_BAIXO = (790, 861, 1060, 64)  # atrás dela; topo em 861, pé em ~925
QUIOSQUE = (1630, 800, 115, 184)  # o terminal com o gato (tela no alto)
#: o braseiro (A3, ``images/santuario/braseiro.png``, sombra incluída): canto e tamanho; pés em ~986
BRASEIRO_XY = (1096, 893)
BRASEIRO_TAM = (126, 96)
#: (C3) a chama: centro x do carvão e a base dela (escondida 4 px atrás da borda da frente da bacia)
BRASEIRO_CHAMA = (1161, 921)
#: (C3) a borda da frente da bacia: daqui para baixo o braseiro é pintado de novo por cima da chama
BRASEIRO_BORDA_Y = 917
PLACA = (1022, 255, 475, 85)  # placa de madeira pendurada (camada das molduras): o momento dela (I6)
LANTERNAS_CIMA = ((995, 300), (1545, 300))  # centros (para o SDD de animação)
ESTANDARTE = (1600, 200, 100, 155)
ABERTURA_CIMA = (917, 202, 980, 245)  # céu: 917–1897 × 202–447
ABERTURA_BAIXO = (967, 654, 813, 207)  # cidade: 967–1780 × 654–861

# ---------------------------------------------------------------- balão (I5)

#: área livre onde o balão pode ficar (não cobre os painéis): x, y, w, h
BALAO_AREA = (800, 180, 1380, 800)
BALAO_FOLGA = 20  # px entre o topo da cabeça e a base do balão

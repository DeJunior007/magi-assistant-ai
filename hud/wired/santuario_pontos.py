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
  guarda-corpo e a viga, ``images/santuario/frente-cima.png``, colado em ``FRENTE_PADRAO_XY``). Os pés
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

#: (vagas, V1, 2026-11-29) a casa sai do lado do braseiro: entre ele e o quiosque (ver ``specs/santuario/VAGAS.md``)
PONTOS = {
    "casa": (1450, "baixo"),
    "terminal": (1690, "baixo"),  # quiosque x 1630–1745, base em ~984; ela digita de costas para nós
    #: (condessa-rotinas, M2) à esquerda do quiosque, para as poses novas do PC (R4: a mão cai no teclado, x
    #: 1622–1717 × y 834–860). O ``terminal`` continua em uso até a folha nova existir (R14)
    "teclado": (1587, "baixo"),
    "parapeito": (930, "baixo"),  # ponta esquerda do guarda-corpo de baixo (poste com vaso em ~870)
    "escada-pe": (ESCADA_X, "baixo"),
    "escada-topo": (ESCADA_X, "cima"),
    "varanda": (1250, "cima"),  # olhar a lua, chá, pétala
    "braseiro": (1308, "baixo"),  # noite e chá (D4: embaixo); à direita do fogo, olhando para ele (C3)
}
#: onde a gata fica quando a Condessa está em cada ponto (x, piso): ao lado, sem encostar no corpo nem nos
#: itens (vagas, V1–V3): na casa à direita dela; no parapeito à esquerda, na frente do vaso do poste. Na casa
#: 1562 e no pé da escada 1791 (2 e 6 px além da proposta): dormindo ela vai 38 px à esquerda (folga de 8)
GATA_PONTOS = {
    "casa": (1562, "baixo"),
    "terminal": (1560, "baixo"),
    "teclado": (1791, "baixo"),  # (D8) à direita do quiosque: em 1562 ela ficaria embaixo da Condessa
    "parapeito": (890, "baixo"),
    "escada-pe": (1791, "baixo"),
    "escada-topo": (1760, "cima"),
    "varanda": (1120, "cima"),
    "braseiro": (1442, "baixo"),  # (cabelo dormindo) a rajada leva o cabelo dela até 88 px à direita
}

# ---------------------------------------------------------------- recortes e caixas (x, y, w, h)

FRENTE_CIMA_XY = (790, 430)  # o guarda-corpo e a viga de cima (x 790–2005, y 430–585)
FRENTE_CIMA_TAM = (1215, 155)
#: ``frente-cima.png``, o do cenário padrão, é mais alto: pega também as plantas encostadas na grade
#: (x 790–2005, y 250–585). Nos temas o recorte sai da pilha, na caixa ``FRENTE_CIMA_*``
FRENTE_PADRAO_XY = (790, 250)
FRENTE_PADRAO_TAM = (1215, 335)
GUARDA_CORPO_BAIXO = (790, 861, 1060, 64)  # atrás dela; topo em 861, pé em ~925
QUIOSQUE = (1630, 800, 115, 184)  # o terminal com o gato (tela no alto)
#: o braseiro (A3, ``images/santuario/braseiro.png``, sombra incluída): canto e tamanho; pés em ~986
BRASEIRO_XY = (1096, 893)
BRASEIRO_TAM = (126, 96)
#: (C3) a chama: centro x do carvão e a base dela (escondida 4 px atrás da borda da frente da bacia)
BRASEIRO_CHAMA = (1161, 921)
#: (C3) a borda da frente da bacia: daqui para baixo o braseiro é pintado de novo por cima da chama
BRASEIRO_BORDA_Y = 917
LANTERNAS_CIMA = ((995, 300), (1545, 300))  # centros (para o SDD de animação)
ESTANDARTE = (1600, 200, 100, 155)
ABERTURA_CIMA = (917, 202, 980, 245)  # céu: 917–1897 × 202–447
ABERTURA_BAIXO = (967, 654, 813, 207)  # cidade: 967–1780 × 654–861

# ---------------------------------------------------------------- balão (I5)

#: área livre onde o balão pode ficar (não cobre os painéis): x, y, w, h
BALAO_AREA = (800, 180, 1380, 800)
BALAO_FOLGA = 20  # px entre o topo da cabeça e a base do balão

# ---- vivo (M0, santuario-vivo)
# Medido por ``hud/tools/santuario_vivo_medir.py`` nos pixels das camadas (2026-11-29), px QHD. Caixas em
# (x, y, w, h); pontos em (x, y). Tudo no plano do ambiente, menos a lua (plano do céu) e o MUSGO (molduras).

#: lanternas acesas: ``vidro`` = caixa dos painéis quentes (sem os filetes do chapéu e da base), ``chama`` =
#: centróide dos 10% mais claros, ``halo`` = vidro + 20 px de cada lado (proposta). Nenhuma fica sob as
#: molduras; a ``poste-dir`` tem a metade direita escondida pelo trilho da escada (no próprio ambiente).
LANTERNAS = {
    "cima-esq": {"vidro": (971, 296, 42, 44), "chama": (992, 320), "halo": (951, 276, 82, 84)},
    "cima-dir": {"vidro": (1530, 298, 32, 44), "chama": (1543, 321), "halo": (1510, 278, 72, 84)},
    "poste-esq": {"vidro": (813, 691, 39, 59), "chama": (823, 712), "halo": (793, 671, 79, 99)},
    "poste-meio": {"vidro": (1491, 696, 36, 33), "chama": (1508, 713), "halo": (1471, 676, 76, 73)},
    "poste-dir": {"vidro": (1824, 708, 22, 28), "chama": (1832, 724), "halo": (1804, 688, 62, 68)},
    "parede-dir": {"vidro": (2022, 696, 36, 41), "chama": (2037, 718), "halo": (2002, 676, 76, 81)},
}
#: o vidro roxo da tela do quiosque (o gato), sem a moldura do monitor; acima do ``QUIOSQUE`` (y 800)
QUIOSQUE_TELA = (1651, 769, 71, 53)
#: o pano magenta do estandarte do gato (o ``ESTANDARTE`` de cima é a caixa antiga, aproximada)
ESTANDARTE_CAIXA = (1592, 186, 118, 185)
#: vasos: ``folhas`` = o que balança (+3 px), ``pe`` = (x do meio, y da boca do vaso), o pivô. O
#: ``cima-meio`` fica atrás do guarda-corpo de cima: o pé dele é o topo do guarda-corpo. Há mais dois
#: vasinhos fora da lista (≈ 785–870 × 480–545 e ≈ 1855–1880 × 490–545), meio escondidos pela grade.
VASOS = {
    "cima-esq": {"folhas": (796, 335, 107, 88), "pe": (849, 427)},
    "cima-meio": {"folhas": (1583, 406, 97, 78), "pe": (1631, 452)},
    "cima-dir": {"folhas": (1847, 255, 137, 197), "pe": (1915, 408)},
    "baixo-esq": {"folhas": (859, 758, 94, 95), "pe": (906, 864)},
    "baixo-dir": {"folhas": (1757, 796, 97, 109), "pe": (1805, 908)},
}
#: a parte visível da copa rosa da sakura (fora das molduras; ela continua por baixo dos painéis)
SAKURA_COPA = (782, 172, 208, 116)
#: o canto de baixo à direita é do **ambiente** (a moldura é transparente ali): cachos rosa/roxos e a
#: planta florida acima deles (folhas e botões)
FLORES = ((2387, 1350, 58, 40), (2434, 1300, 32, 26), (2458, 1282, 102, 106), (2472, 1089, 88, 79))
PLANTA_FLORIDA = (2466, 1000, 94, 108)
#: tufos de musgo verde na camada das molduras (≥ 150 px, agrupados a 6 px)
MUSGO = (
    (0, 145, 189, 73),
    (54, 988, 113, 13),
    (278, 235, 118, 24),
    (514, 757, 48, 43),
    (637, 0, 219, 56),
    (671, 1020, 48, 15),
    (1355, 1318, 94, 10),
    (1996, 1024, 93, 14),
    (2015, 141, 45, 21),
    (2031, 0, 124, 73),
    (2218, 144, 78, 41),
)
#: a lua no céu: centro e raio do disco, e o raio até onde vai o brilho em volta
LUA = {"centro": (1505, 223), "raio": 114, "brilho": 180}

#: até quantos px o ambiente anda sem mostrar, fora das molduras (α < 230), pixel de fora da camada. O
#: x é curto porque duas janelas das molduras tocam a beira da tela (esq. x 1, y 1276–1383; dir. x 2558,
#: y 163–719); o +y é ≥ 80 (o teto da busca). Com ``FOLGA_AMBIENTE_BORDA`` px de borda estendida
#: (replicando a beira, como o céu) nas laterais, ±3 cabe.
FOLGA_PARALLAX = {"+x": 1, "-x": 1, "+y": 80, "-y": 49}
FOLGA_AMBIENTE_BORDA = 2
#: o céu só aparece em x 823–1910 × y 169–867 (com o ambiente em ±3): com FRACAO_CEU = 3.6 ele anda ±11 e
#: não precisa de folga nenhuma nas bordas (margem de 169 px em cima, mais nos outros lados)
FOLGA_CEU = {"esq": 0, "dir": 0, "topo": 0, "base": 0}
CEU_MARGEM = {"esq": 823, "dir": 649, "topo": 169, "base": 572}
#: repintura da tela inteira em QHD (céu + ambiente + molduras, 1:1, QImage ARGB32 offscreen, mediana de
#: 60, 3 rodadas): parada / com deslocamento (≠ (0, 0): soma o preenchimento de reserva; 4,5–5,1)
CUSTO_TELA_MS = {"parado": 4.0, "deslocado": 4.8}

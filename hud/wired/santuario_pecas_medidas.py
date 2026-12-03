"""Medidas das peças do santuário (E0 do SDD ``santuario-pecas``, 2026-11-29). Só números, px QHD 1:1.

Medido por ``hud/tools/santuario_pecas_medir.py`` nos pixels de ``hud/images/santuario/`` (o ambiente não
tem grade de célula; os traços têm 2–3 px). Caixas em (x, y, w, h); pontos em (x, y). O que já estava
medido (pisos, escada, lanternas, vasos, quiosque, estandarte, sakura, flores, musgo, braseiro) fica
no ``santuario_pontos.py`` e é só lido daqui; este arquivo traz o que faltava para a tabela das peças.
``≈`` = lido na prévia ampliada (sem medida de cor que pegue limpo); a R1 refina com a partição.
"""

from __future__ import annotations

#: onde o ambiente é alfa 0 (o céu aparece): o vão de cima e as duas metades do de baixo (o poste do meio
#: divide), só os componentes ≥ 5000 px
ABERTURAS = ((827, 177, 1080, 269), (898, 657, 595, 203), (1540, 657, 286, 203))

#: o y de cada degrau da escada (a 1ª linha clara da travessa, onde o pé apoia), de cima para baixo. O passo
#: não é regular (31–52 px, o desenho é à mão); o pé dos trilhos é ``ESCADA_PE`` (986), o topo ``ESCADA_TOPO``
ESCADA_DEGRAUS = (617, 663, 694, 730, 755, 795, 843, 892, 944)

#: piso de baixo: a última linha com ≥ 50% de tábua (a borda da frente; o spec dizia ≈ 1005) e o x das tábuas
PISO_BAIXO_FRENTE = 999
PISO_BAIXO_FUNDO = 925  # o pé do guarda-corpo de baixo (a borda de trás das tábuas)
PISO_BAIXO_X = (789, 2083)

#: guarda-corpo de cima: o topo do corrimão (1ª linha ≥ 90% opaca abaixo do vão) e o fim dos vãos das grades
GUARDA_CIMA_TOPO = 449
GUARDA_CIMA_BASE = 542
#: guarda-corpo de baixo: o topo do corrimão, logo abaixo do vão de baixo
GUARDA_BAIXO_TOPO = 862
#: a viga de pedra de cima: da base das grades à linha do piso de cima (o ``FRENTE_CIMA`` acaba em 585)
VIGA_CIMA = (542, 585)

#: o pé do quiosque (última linha da base escura) e a altura das mãos dela digitando (quadro
#: ``costas2:digitando`` no ``PONTOS["terminal"]``: esq. 1615–1630 × 838–849, dir. 1744–1776 × 825–854)
QUIOSQUE_PE = 984
MAOS_PC = ((1620, 842), (1756, 846))

#: a placa de madeira que ficava pendurada na varanda de cima (saiu em 2026-12-03) e as correntes dela, que
#: tocavam a viga em y 177: só para os temas que ainda trazem essas peças (``santuario_pecas.APOSENTADAS``)
PLACA_ANTIGA = (1022, 255, 475, 85)
CORRENTES = ((1064, 177, 161, 99), (1226, 177, 262, 99))

#: o gancho de cada lanterna: onde a haste encontra o teto ou o suporte. As de cima pelo alfa (a viga), as
#: outras ≈ na prévia ×3
LANTERNA_GANCHO = {
    "cima-esq": (992, 177),
    "cima-dir": (1546, 183),
    "poste-esq": (823, 614),
    "poste-meio": (1508, 614),
    "poste-dir": (1832, 616),
    "parede-dir": (2037, 628),
}

#: ≈ o fundo de cada vaso (a base do vaso, abaixo da boca ``VASOS[n]["pe"]``), lido na prévia ×3: a máscara
#: de terracota vaza no corrimão e nas tábuas. O ``cima-meio`` fica atrás do guarda-corpo: o fundo é a boca
VASO_FUNDO = {"cima-esq": 448, "cima-meio": 452, "cima-dir": 447, "baixo-esq": 932, "baixo-dir": 960}

#: os dois vasinhos meio escondidos pela grade de cima (o da esquerda medido pelo verde; o da direita ≈,
#: quase todo atrás do poste)
VASINHOS = ((793, 488, 65, 51), (1855, 490, 25, 55))

#: a sakura inteira no ambiente (copa rosa e galhos, inclusive a parte sob as molduras)
SAKURA = (600, 152, 397, 177)
#: o verde das heras no ambiente visível (é a tela quase toda: a R1 separa as trepadeiras pela máscara)
TREPADEIRAS = (0, 130, 2557, 1310)
#: ≈ a escada decorativa da direita (trilhos de 2310 a 2445), atrás do card da rádio
ESCADA_LATERAL = (2310, 500, 135, 670)
#: ≈ a madeira: o teto (y 0–200), as colunas (≈ 830, 1510, 1830) e as mãos-francesas, até o piso
MADEIRA = (775, 0, 1240, 990)

#: o ambiente que pode aparecer: molduras com α < 230, dilatado pela ``FOLGA_PARALLAX`` (bbox)
ZONA_VISIVEL = (0, 112, 2560, 1328)

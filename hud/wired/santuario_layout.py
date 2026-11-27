"""Santuário (SDD specs/santuario, T2): a tabela de tudo o que é texto, barra e gráfico da tela nova.

Sem Qt: só números. Quem pinta é ``santuario_textos.desenhar``.

**Coordenadas** no quadro do mockup 1672×941 (o do ``specs/santuario/layout.js``, aprovado pelo Pedro),
que cobre a tela inteira: em QHD, × 2560/1672 na largura e × 1440/941 na altura. ``y`` de um texto é o
**centro** da linha (como no ``layout.js``); ``x`` é a borda esquerda, o centro ou a borda direita,
conforme ``alinha`` ("l", "c", "r"). As âncoras ``x`` caem na grade da arte (480 células na largura:
4 px na base 1920, 5,33 px em QHD) e tudo é arredondado ao pixel de tela.

**Caixas** (``CAIXAS``): o miolo de cada moldura, medido na camada ``molduras.webp`` (comentário do topo
do ``layout.js``), já com uma folga de ~1 célula para dentro da borda pintada. Nada sai da caixa: os
valores que não cabem são cortados com "…" no ``ate`` do item (ou na borda da caixa).

**Tamanho** em *pontos* da MAGI Pixel: o texto sai com ``13 × pontos`` px de tela em QHD (um ponto da
fonte = ``pontos`` px; nítida só em múltiplos de 13). Em outras telas: ``pontos × largura/2560``
arredondado para baixo abaixo do QHD (nada cresce além do proporcional) e para o mais perto acima
dele, nunca menos de 1. Escolhas: 1 ponto (13 px, maiúscula de 9 px) para rótulos e valores, que é o
mais perto dos 10–11 do mockup; 2 pontos (26 px) para títulos das caixas, nomes das unidades e o
japonês de destaque; 3 pontos (39 px) para o título japonês, o FPS e os segundos; 6 pontos (78 px)
para a hora. 13 px com ponto de 1 px fica fino perto da célula da arte (5,33 px), mas o miolo das
caixas não comporta 26 px nas linhas de dados (o UNIT SPEC tem 5 linhas em 23 px de passo).

**Cores** (``PALETA``): só da própria arte, amostradas em ``molduras.webp`` (QHD; posição no mockup):

- ``tx`` #f8f0f8: o branco-lilás dos ícones pintados (livro do LEARNING em 1112,48; setas do player;
  olhos do gato do topo). Texto principal sobre a pedra.
- ``mu`` #b080c0: o lilás claro do aro das molduras (placa do LEARNING, 1076,12). Rótulos e japonês
  de apoio.
- ``pk`` #e070c0: o rosa do gato do topo (65,42) e dos losangos (588,40). Destaques, LIVE, upload.
- ``vi`` #b080d0: o lilás do aro do player (1441,133). MELCHIOR e a linha da CPU.
- ``gr`` #b0b070: o musgo claro das molduras (375,668): é o "verde" da arte (ela não tem verde vivo).
  Estados bons (正常, SIGNAL OK, conectado) e a GPU.
- ``bl`` #7070d0: o azul do aro do CASPER (#4848b8, 20,420) um passo mais claro (a arte não tem azul
  claro; puro ele some no fundo). CASPER e a RAM.
- ``cr`` #f0c0a0: o creme quente dos brilhos da pedra e da madeira (312,375). Texto principal sobre a
  madeira (placa da Condessa, card da rádio): lá ``tx`` vira ``cr``.
- ``dr`` #d0b090: o dourado claro das mesmas pedras (243,375). Rótulos sobre a madeira (``mu`` → ``dr``).
- ``fundo`` #281858 e ``grade`` #382868: os roxos do disco pintado no player (1420,230): trilho das
  barras e linhas de grade dos gráficos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

MOCK_W, MOCK_H = 1672, 941
QHD_W = 2560
GRADE_W = 480  # células da arte na largura da tela
PX_PONTO = 13  # a MAGI Pixel tem 13 pontos por em: nítida em múltiplos de 13 px

PALETA = {
    "tx": "#f8f0f8", "mu": "#b080c0", "pk": "#e070c0", "vi": "#b080d0", "gr": "#b0b070",
    "bl": "#7070d0", "cr": "#f0c0a0", "dr": "#d0b090", "fundo": "#281858", "grade": "#382868",
}
NA_COR = "mu"  # valor sem dado ("– –") sai na cor de rótulo
MADEIRA = {"tx": "cr", "mu": "dr"}  # troca de cor nas caixas de madeira


@dataclass(frozen=True)
class Caixa:
    nome: str
    x0: float
    y0: float
    x1: float
    y1: float
    madeira: bool = False


@dataclass(frozen=True)
class Texto:
    caixa: str
    x: float
    y: float
    pontos: int
    fixo: str = ""  # texto fixo; vazio = vem de ``chave``
    chave: str | None = None  # dado (resolvido por ``santuario_textos.valor``)
    cor: str = "tx"
    alinha: str = "l"
    ate: float | None = None  # o outro lado do corte com "…" (x do mockup): direita no "l", esquerda no
    # "r"; None = a borda da caixa


@dataclass(frozen=True)
class Barra:
    caixa: str
    x: float
    y: float  # centro
    w: float
    chave: str  # fração 0..1
    cor: str
    celulas: int = 2  # altura em células da arte
    minimo: float = 0.0  # fração mínima pintada (como o ``Math.max(v, .08)`` do layout.js)


@dataclass(frozen=True)
class Grafico:
    caixa: str
    x: float
    y: float
    w: float
    h: float
    series: tuple[tuple[str, str], ...]  # (chave, cor), a de trás primeiro
    grade: int  # nº de faixas da grade (linhas = grade + 1)


CAIXAS = {c.nome: c for c in (
    Caixa("cabecalho", 108, 8, 578, 96),
    Caixa("centro", 622, 22, 1043, 86),
    Caixa("learning", 1136, 22, 1312, 82),  # o livro pintado fica em 1095–1130
    Caixa("relogio", 1322, 9, 1668, 97),
    Caixa("placa", 695, 177, 954, 203, madeira=True),
    Caixa("magi", 22, 137, 148, 175),
    Caixa("led", 324, 140, 469, 169),
    Caixa("melchior-nome", 28, 193, 162, 263), Caixa("melchior", 172, 193, 460, 263),
    Caixa("balthasar-nome", 28, 292, 162, 368), Caixa("balthasar", 175, 292, 461, 368),
    Caixa("casper-nome", 29, 386, 162, 468), Caixa("casper", 174, 386, 467, 468),
    Caixa("atividade", 41, 511, 461, 634),
    Caixa("rede-titulo", 34, 684, 470, 708),
    Caixa("rede", 43, 715, 461, 851),
    Caixa("historico", 512, 684, 1024, 849),
    Caixa("spec", 1072, 680, 1402, 868),
    Caixa("player", 1367, 140, 1642, 289),
    Caixa("radio", 1364, 395, 1653, 589, madeira=True),
    Caixa("rodape", 70, 910, 1668, 940),
    Caixa("rodape-meio", 310, 910, 1460, 940),  # o log de eventos, entre os textos fixos do rodapé
)}

# ------------------------------------------------------------------ textos fixos e dados

_T: list[Texto] = [
    # cabeçalho
    Texto("cabecalho", 127, 38, 3, "汎用監視システム"),
    Texto("cabecalho", 127, 74, 1, "MAGI GAMER // GENERAL PURPOSE MONITORING SYSTEM", cor="mu"),
    Texto("centro", 832, 43, 2, "私は、ここにいる。", alinha="c"),
    Texto("centro", 832, 69, 1, "// I AM HERE. · NODE 01 ONLINE", cor="mu", alinha="c"),
    Texto("learning", 1145, 42, 2, chave="learning"),
    Texto("learning", 1214, 43, 1, "学習", cor="mu"),
    Texto("learning", 1145, 66, 1, chave="learning_sub", cor="mu"),
    Texto("relogio", 1490, 40, 2, chave="dia_jp", alinha="r"),
    Texto("relogio", 1490, 67, 1, chave="data", cor="mu", alinha="r"),
    Texto("relogio", 1500, 54, 6, chave="hora"),
    Texto("relogio", 1662, 63, 3, chave="segundos", cor="pk", alinha="r"),
    # placa da Condessa (madeira)
    Texto("placa", 706, 190, 2, "CONDESSA", cor="pk"),
    Texto("placa", 776, 191, 1, chave="momento", cor="mu", ate=900),
    Texto("placa", 946, 191, 1, chave="chip", cor="gr", alinha="r"),
    # MAGI SYSTEM
    Texto("magi", 36, 155, 2, "MAGI SYSTEM"),
    Texto("led", 396, 155, 1, chave="led", cor="mu", alinha="c"),
    # unidades: nome e papel
    Texto("melchior-nome", 37, 218, 2, "MELCHIOR", cor="vi"),
    Texto("melchior-nome", 37, 244, 1, "CPU", cor="mu"),
    Texto("balthasar-nome", 37, 318, 2, "BALTHASAR", cor="gr"),
    Texto("balthasar-nome", 37, 344, 1, "GPU", cor="mu"),
    Texto("casper-nome", 37, 415, 2, "CASPER", cor="bl"),
    Texto("casper-nome", 37, 441, 1, "MEMORY", cor="mu"),
    # SYSTEM ACTIVITY
    Texto("atividade", 52, 524, 2, "SYSTEM ACTIVITY"),
    Texto("atividade", 178, 525, 1, "システム動作状況", cor="mu", ate=262),
    Texto("atividade", 52, 548, 1, "FPS", cor="mu"),
    Texto("atividade", 52, 573, 3, chave="fps", ate=262),
    Texto("atividade", 52, 597, 1, chave="taxas", ate=262),
    Texto("atividade", 52, 620, 2, chave="sinal", cor="gr"),
    Texto("atividade", 130, 621, 1, chave="sinal_jp", cor="mu", ate=262),
    Texto("atividade", 270, 548, 1, "MAGI 自己 · USO PRÓPRIO", cor="mu"),
    # NETWORK (título na placa de cima)
    Texto("rede-titulo", 40, 696, 2, "NETWORK"),
    Texto("rede-titulo", 112, 697, 1, "ネットワーク接続", cor="mu"),
    Texto("rede-titulo", 458, 697, 1, chave="rede_estado", cor="gr", alinha="r"),
    Texto("rede", 270, 735, 1, chave="rede_down", cor="gr"),
    Texto("rede", 455, 735, 1, chave="rede_up", cor="pk", alinha="r"),
    # LOAD HISTORY
    Texto("historico", 522, 698, 2, "LOAD HISTORY"),
    Texto("historico", 624, 699, 1, "負荷履歴", cor="mu"),
    Texto("historico", 880, 698, 1, "■ CPU", cor="vi"),
    Texto("historico", 933, 698, 1, "■ GPU", cor="gr"),
    Texto("historico", 986, 698, 1, "■ RAM", cor="bl"),
    Texto("historico", 522, 718, 1, "100%", cor="mu"),
    Texto("historico", 522, 770, 1, "50%", cor="mu"),
    Texto("historico", 522, 822, 1, "0%", cor="mu"),
    # UNIT SPEC + PILOTS
    Texto("spec", 1082, 694, 2, "UNIT SPEC"),
    Texto("spec", 1160, 695, 1, "動作情報", cor="mu"),
    Texto("spec", 1082, 801, 2, "PILOTS"),
    Texto("spec", 1136, 802, 1, "操縦者", cor="mu"),
    # NOW PLAYING
    Texto("player", 1380, 157, 2, "NOW PLAYING"),
    Texto("player", 1632, 158, 1, chave="spotify", cor="gr", alinha="r"),
    Texto("player", 1488, 200, 1, chave="musica", ate=1632),
    Texto("player", 1488, 220, 1, chave="artista", cor="mu", ate=1632),
    Texto("player", 1488, 240, 1, chave="tempo", cor="mu", ate=1632),
    # RÁDIO AYANAMI (madeira): as manchetes saem em ``RADIO``
    Texto("radio", 1378, 414, 2, "RÁDIO AYANAMI"),
    Texto("radio", 1640, 414, 1, chave="live", cor="pk", alinha="r"),
    Texto("radio", 1378, 450, 1, "◆ ÚLTIMAS", cor="pk"),
    # rodapé
    Texto("rodape", 84, 924, 2, "MAGI"),
    Texto("rodape", 128, 925, 1, "// MULTI AGENT GUIDANCE INTERFACE", cor="mu"),
    Texto("rodape-meio", 885, 925, 1, chave="eventos", cor="mu", alinha="c"),
    Texto("rodape", 1640, 925, 1, "META+M · CONDESSA · PIXEL EDITION", cor="mu", alinha="r"),
]

# rede: rótulo + valor (MAC e PING ainda não vêm do data.py: saem "– –")
for _i, (_rot, _ch) in enumerate((("IP", "net_ip"), ("GATEWAY", "net_gateway"), ("DNS", "net_dns"),
                                  ("MAC", "net_mac"), ("PING", "net_ping"))):
    _y = 735 + 20 * _i
    _T += [Texto("rede", 54, _y, 1, _rot, cor="mu"), Texto("rede", 118, _y, 1, chave=_ch, ate=262)]

# eixo x do LOAD HISTORY (``history_axis``: até 5 marcas), centradas, presas à caixa
for _i in range(5):
    _T.append(Texto("historico", 0, 839, 1, chave=f"eixo.{_i}", cor="mu", alinha="c"))

# UNIT SPEC: até 5 linhas (``specs[:5]``)
for _i in range(5):
    _y = 714 + 15 * _i
    _T += [Texto("spec", 1082, _y, 1, chave=f"spec.{_i}.k", cor="mu", ate=1126),
           Texto("spec", 1130, _y, 1, chave=f"spec.{_i}.v", ate=1392)]

# PILOTS: 2 linhas; a bateria (direita) vem antes para o nome cortar nela
for _i, _y in enumerate((826, 848)):
    _T += [Texto("spec", 1082, _y, 1, f"{_i + 1:02d}", cor="mu"),
           Texto("spec", 1392, _y, 1, chave=f"piloto.{_i}.bateria", cor="gr", alinha="r",
                 ate=1360),
           Texto("spec", 1106, _y, 1, chave=f"piloto.{_i}.nome", ate=1356)]

# unidades MAGI: 3 linhas de (rótulo, barra, valor) e o 正常 / NORMAL, como o STATS do layout.js
UNIDADES = (("melchior", 193, 263, "vi"), ("balthasar", 292, 366, "gr"), ("casper", 386, 466, "bl"))
_B: list[Barra] = []
for _u, (_nome, _y0, _y1, _cor) in enumerate(UNIDADES):
    _passo = (_y1 - _y0) / 3.6
    for _j in range(3):
        _y = _y0 + _passo * (0.9 + _j)
        _T += [Texto(_nome, 184, _y, 1, chave=f"unidade.{_u}.{_j}.k", cor="mu", ate=262),
               Texto(_nome, 398, _y, 1, chave=f"unidade.{_u}.{_j}.v", alinha="r", ate=334)]
        _B.append(Barra(_nome, 266, _y, 64, f"unidade.{_u}.{_j}.barra", _cor, minimo=0.08))
    _m = (_y0 + _y1) / 2
    _T += [Texto(_nome, 432, _m - 9, 2, "正常", cor="gr", alinha="c"),
           Texto(_nome, 432, _m + 13, 1, "NORMAL", cor="gr", alinha="c")]

# MAGI 自己 · USO PRÓPRIO: 4 linhas
for _i, _rot in enumerate(("CPU", "GPU", "RAM", "VRAM")):
    _y = 568 + 19 * _i
    _T += [Texto("atividade", 270, _y, 1, _rot, cor="mu"),
           Texto("atividade", 455, _y, 1, chave=f"proprio.{_i}.v", alinha="r", ate=410)]
    _B.append(Barra("atividade", 315, _y, 92, f"proprio.{_i}.barra", "vi", celulas=2, minimo=0.04))

# RÁDIO: a manchete nova em 3 linhas na coluna à esquerda do papel; a segunda em 2 linhas por baixo
# dele, na largura toda. Sem notícia: o recado do layout.js.
RADIO_NOVA = dict(x=1378, ate=1492, y=(472, 488, 504, 520))  # hora + 3 linhas
RADIO_SEGUNDA = dict(x=1378, ate=1640, y=(560, 576))  # abaixo da ponta enrolada do papel
RADIO_VAZIO = (Texto("radio", 1378, 472, 1, "NENHUMA"), Texto("radio", 1378, 488, 1, "NOTÍCIA AINDA"),
               Texto("radio", 1378, 560, 1, "DIGA", cor="mu"),
               Texto("radio", 1378, 576, 1, '"NOVIDADES"', cor="mu"))

TEXTOS: tuple[Texto, ...] = tuple(_T)
BARRAS: tuple[Barra, ...] = tuple(_B)
GRAFICOS: tuple[Grafico, ...] = (
    # LOAD HISTORY: RAM atrás, GPU, CPU na frente (cores do layout.js trocadas pelas da arte)
    Grafico("historico", 556, 718, 452, 104, (("history.ram", "bl"), ("history.gpu", "gr"),
                                              ("history.cpu", "vi")), 2),
    # rede: a sparkline no lado direito da caixa (↓ em musgo, ↑ em rosa)
    Grafico("rede", 270, 752, 185, 84, (("net_series", "gr"), ("net_series_up", "pk")), 1),
)


def cor(nome: str, caixa: Caixa) -> str:
    """Hex da cor ``nome`` (chave de ``PALETA`` ou "#rrggbb"), com a troca da madeira."""
    if nome.startswith("#"):
        return nome
    if caixa.madeira:
        nome = MADEIRA.get(nome, nome)
    return PALETA[nome]


def fator(largura: int) -> float:
    return largura / QHD_W


def px_fonte(pontos: int, largura: int) -> int:
    """Tamanho da fonte em px de tela: múltiplo de 13 (``pontos`` em QHD)."""
    k = pontos * fator(largura)
    m = int(k + 1e-6) if largura < QHD_W else int(k + 0.5)
    return PX_PONTO * max(1, m)


def tela_x(x: float, largura: int) -> float:
    return x * largura / MOCK_W


def tela_y(y: float, altura: int) -> float:
    return y * altura / MOCK_H


def grade_x(x: float, largura: int) -> int:
    """``x`` do mockup na grade da arte (borda de célula), em px de tela inteiros."""
    return round(round(x * GRADE_W / MOCK_W) * largura / GRADE_W)


def caixa_tela(c: Caixa, largura: int, altura: int) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) da caixa em px de tela (x1/y1 exclusivos), arredondados para dentro."""
    return (math.ceil(tela_x(c.x0, largura)), math.ceil(tela_y(c.y0, altura)),
            math.floor(tela_x(c.x1, largura)), math.floor(tela_y(c.y1, altura)))

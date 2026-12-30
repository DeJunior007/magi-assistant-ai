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
dele, nunca menos de 1. Escolha do Pedro (SDD ``hud-graficos``, D3): **2 pontos (26 px) em tudo**, com o
japonês só em título, dia e estado; 3 pontos (39 px) nos nomes das unidades, no título japonês e nos
segundos; 6 pontos (78 px) na hora e no FPS. O que não cabe desce até ``PONTOS_MIN`` e, só então, é cortado
com "…". Com ``PONTOS_MIN = 1``, o que não couber em 26 px sai inteiro em 13 px em vez de cortado.

**Cores** (``PALETA``): a paleta "brejo e gelo" (D1), fria e pastel; quente só no que já é quente na arte e no
que está ruim. As medidas (contraste, distância, daltonismo) estão no ``specs/hud-graficos`` e em
``tests/hud/test_graficos_medidas.py``.

- ``vi`` lilás, ``gr`` verde-brejo e ``bl`` azul-gelo são **só** do MELCHIOR (CPU), do BALTHASAR (GPU) e do
  CASPER (memória): nome, barra, legenda e linha do LOAD HISTORY. Exceção: o download na rede usa ``bl``.
- ``tx`` valor; ``mu`` rótulo (lavanda, longe do lilás do MELCHIOR); ``ti`` título das caixas.
- ``pk`` rosa-pastel: segundos, LIVE, progresso, upload (enfeite, nunca estado).
- ``ok`` estado bom (calmo, a cor dos rótulos); ``alerta`` âmbar e ``perigo`` coral, só para o que está ruim.
- ``cr`` e ``dr``: valor e rótulo sobre a madeira (card da rádio).
- ``ayt``, ``ay``, ``aym`` e ``ayp``: a prata-azulada da Ayanami (título, texto, rótulo e ponteiro da
  rádio).
- ``fundo`` o trilho das barras e ``grade`` as linhas dos gráficos.

**Cores por tema** (§12.8 do ``specs/santuario-pecas``): um tema pode trocar a paleta sem mudar a pintura.
``cores_do_tema`` resolve, para cada papel (``texto``, ``barra``, ``linha``) e para dentro ou fora da madeira,
a cor de cada chave; ``definir_cores`` põe a tabela em uso e ``cor`` a consulta. Sem tema, vale a paleta acima
(lida na hora, como sempre). ``misturar`` dá o meio do caminho entre duas tabelas: a troca de tema anima as
cores com ela.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

MOCK_W, MOCK_H = 1672, 941
QHD_W, QHD_H = 2560, 1440
GRADE_W = 480  # células da arte na largura da tela
PONTOS_MIN = 2  # o menor tamanho a que um texto desce para não ser cortado
PX_PONTO = 13  # a MAGI Pixel tem 13 pontos por em: nítida em múltiplos de 13 px

PALETA = {
    "tx": "#f4f2fb", "mu": "#b8b4d8", "ti": "#f0b8dc", "pk": "#f0a0d0",
    "vi": "#c690db", "gr": "#68be83", "bl": "#a2dbff",
    "ok": "#b8b4d8", "alerta": "#f4c078", "perigo": "#ff9a8c",
    "cr": "#ffe2c4", "dr": "#ecc8a4", "fundo": "#352c6c", "grade": "#443c80",
    "ayt": "#cde1f5", "ay": "#d6e6f7", "aym": "#c2d3e6", "ayp": "#eef5fd",
}
#: a prata-azulada da Ayanami (D1): num tema com paleta própria, o que é dela fica na cor que o tema dá a estas
AYANAMI = {"ayt": "ti", "ay": "tx", "aym": "mu", "ayp": "pk"}
NA_COR = "mu"  # valor sem dado ("– –") sai na cor de rótulo
MADEIRA = {"tx": "cr", "mu": "dr", "ok": "dr"}  # troca de cor nas caixas de madeira
PAPEIS = ("texto", "barra", "linha")  # quem pede a cor: o texto, a barra (e trilho) ou o gráfico (e grade)
MARCAS_DE_LINHA = ("■", "↓", "↑")  # textos que levam a cor da linha do gráfico (legendas e setas)


@dataclass(frozen=True)
class Cores:
    """As cores de um tema já resolvidas: ``tabelas[(papel, na madeira?)][chave]`` → "#rrggbb". ``quente``
    (0 a 1): quanto a barra da leitura da unidade (temperatura, RAM) pega a cor do estado quando ele sobe."""

    tabelas: dict[tuple[str, bool], dict[str, str]]
    quente: float = 0.0


_TEMA: Cores | None = None  # None: a paleta de sempre (``PALETA`` e ``MADEIRA`` lidas na hora)


def cores_do_tema(paleta: dict[str, str] | None = None, madeira: dict[str, str] | None = None,
                  papeis: dict[str, dict[str, str]] | None = None, quente: float = 0.0) -> Cores:
    """A tabela de um tema: ``paleta`` troca as cores de ``PALETA`` que ele quiser; ``madeira`` troca a de
    ``MADEIRA`` (None = a de sempre; {} = o tema não tem madeira); ``papeis[papel]`` troca uma chave por outra
    só naquele papel (ex.: o nome da unidade na cor do título, a barra sempre na cor do valor)."""
    pal = {**PALETA, **(paleta or {})}
    mad = MADEIRA if madeira is None else madeira
    tabs = {}
    for papel in PAPEIS:
        troca = (papeis or {}).get(papel, {})
        for na_madeira in (False, True):
            def resolve(k: str, troca=troca, na_madeira=na_madeira) -> str:
                if paleta and k in AYANAMI and k not in paleta:
                    k = AYANAMI[k]
                k = troca.get(k, k)
                return pal[mad.get(k, k) if na_madeira else k]
            tabs[papel, na_madeira] = {k: resolve(k) for k in pal}
    return Cores(tabs, quente)


def definir_cores(c: Cores | None) -> None:
    """Põe ``c`` em uso (None = a paleta de sempre)."""
    global _TEMA
    _TEMA = c


def cores_definidas() -> Cores | None:
    """A tabela em uso (``None`` = a paleta de sempre)."""
    return _TEMA


def cores_agora() -> Cores:
    return _TEMA if _TEMA is not None else cores_do_tema()


def misturar_hex(a: str, b: str, f: float) -> str:
    ca, cb = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(ca, cb, strict=True))


def misturar(a: Cores, b: Cores, f: float) -> Cores:
    """O caminho de ``a`` (f = 0) a ``b`` (f = 1), cor a cor."""
    f = max(0.0, min(1.0, f))
    if f <= 0:
        return a
    if f >= 1:
        return b
    return Cores({k: {n: misturar_hex(ta[n], b.tabelas[k][n], f) for n in ta} for k, ta in a.tabelas.items()},
                 a.quente + (b.quente - a.quente) * f)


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
    grade: int  # nº de faixas da grade (linhas = grade + 1); 0 = sem grade própria


@dataclass(frozen=True)
class Linha:
    """Uma linha da grade, com a cara da dos gráficos: cheia (2 px) ou pontilhada na célula da arte (1 px)."""

    caixa: str
    x: float
    y: float
    comp: float  # comprimento (para baixo na vertical)
    cheia: bool = True
    vertical: bool = False


def qx(px: float) -> float:
    """``x`` em px QHD no quadro do mockup."""
    return px * MOCK_W / QHD_W


def qy(px: float) -> float:
    return px * MOCK_H / QHD_H


# ------------------------------------------------------------------ as tabelas
#
# Uma seção por caixa (ou grupo de caixas): as caixas, os textos, as barras e os gráficos dela, juntos, para
# mexer numa caixa sem tocar nas outras.



def _cx(nome: str, x0: float, y0: float, x1: float, y1: float, madeira: bool = False) -> Caixa:
    """Uma caixa em px QHD (a tabela guarda no quadro do mockup)."""
    return Caixa(nome, qx(x0), qy(y0), qx(x1), qy(y1), madeira)


def _t(caixa: str, x: float, y: float, pontos: int, fixo: str = "", chave: str | None = None, cor: str = "tx",
       alinha: str = "l", ate: float | None = None) -> Texto:
    """Um texto em px QHD."""
    lim = None if ate is None else qx(ate)
    return Texto(caixa, qx(x), qy(y), pontos, fixo, chave, cor, alinha, lim)


def _l(caixa: str, x: float, y: float, ate: float, cheia: bool = True, vertical: bool = False) -> Linha:
    """Uma linha em px QHD, de ``x`` a ``ate`` (na vertical, de ``y`` a ``ate``)."""
    comp = qy(ate - y) if vertical else qx(ate - x)
    return Linha(caixa, qx(x), qy(y), comp, cheia, vertical)


_C: list[Caixa] = []
_T: list[Texto] = []
_B: list[Barra] = []
_G: list[Grafico] = []
_L: list[Linha] = []


# ====================================================================
# relógio
# ====================================================================

# dentro da moldura própria dele (arte em molduras.webp, 2046..2540 × 15..143; D2, opção A, de 2026-12-03)
_C += [_cx("relogio", 2080, 36, 2508, 122)]
_T += [
    _t("relogio", 2260, 60, 2, chave="dia_jp", alinha="r"),
    _t("relogio", 2260, 98, 2, chave="data", cor="mu", alinha="r"),
    _t("relogio", 2282, 79, 6, chave="hora"),
    _t("relogio", 2488, 92, 3, chave="segundos", cor="pk", alinha="r"),
]


# ====================================================================
# unidades: MELCHIOR (CPU), BALTHASAR (GPU) e CASPER (memória)
# ====================================================================

_C += [
    _cx("melchior-nome", 46, 296, 240, 410), _cx("melchior", 264, 298, 708, 408),
    _cx("balthasar-nome", 46, 450, 240, 566), _cx("balthasar", 264, 450, 706, 562),
    _cx("casper-nome", 46, 596, 240, 716), _cx("casper", 264, 594, 708, 714),
]
# 3 linhas de (rótulo, barra, valor), com o mesmo passo nas três, e o estado na coluna da direita (D6)
UNIDADES = (("melchior", 353, "CPU", "vi"), ("balthasar", 505, "GPU", "gr"), ("casper", 655, "MEMÓRIA", "bl"))
for _u, (_nome, _y0, _papel, _cor) in enumerate(UNIDADES):
    _T += [_t(f"{_nome}-nome", 58, _y0 - 20, 3, _nome.upper(), cor=_cor),
           _t(f"{_nome}-nome", 58, _y0 + 24, 2, _papel),
           _t(_nome, 662, _y0 - 16, 2, chave=f"estado.{_u}.k", cor="ok", alinha="c"),
           _t(_nome, 662, _y0 + 18, 2, chave=f"estado.{_u}.v", cor="ok", alinha="c")]
    for _j in range(3):
        _y = _y0 + 33 * (_j - 1)
        _T += [_t(_nome, 278, _y, 2, chave=f"rotulo.{_u}.{_j}", cor="mu"),
               _t(_nome, 612, _y, 2, chave=f"unidade.{_u}.{_j}.v", alinha="r", ate=464)]
        _B.append(Barra(_nome, qx(346), qy(_y), qx(112), f"unidade.{_u}.{_j}.barra", _cor, 3, .02))


# ====================================================================
# SYSTEM ACTIVITY (o FPS e o uso da própria MAGI)
# ====================================================================

_C += [_cx("atividade", 72, 784, 692, 966)]
_T += [
    _t("atividade", 92, 808, 2, "SYSTEM ACTIVITY", cor="ti"),
    _t("atividade", 90, 882, 6, chave="fps", ate=242),
    _t("atividade", 92, 945, 2, chave="sinal", cor="ok"),
    _t("atividade", 250, 846, 2, "FPS", cor="mu"),
    _t("atividade", 418, 808, 2, "USO DA MAGI", cor="ti"),
]
for _i, _ch in enumerate(("fps_min", "fps_avg", "fps_max")):
    _T.append(_t("atividade", 250, 879 + 33 * _i, 2, chave=_ch, cor="mu"))
for _i, _rot in enumerate(("CPU", "GPU", "RAM", "VRAM")):
    _y = 846 + 33 * _i
    _T += [_t("atividade", 418, _y, 2, _rot, cor="mu"),
           _t("atividade", 682, _y, 2, chave=f"proprio.{_i}.v", alinha="r", ate=600)]
    _B.append(Barra("atividade", qx(480), qy(_y), qx(112), f"proprio.{_i}.barra", "mu", 3, .02))


# ====================================================================
# NETWORK (o título fica na placa de cima)
# ====================================================================

_C += [Caixa("rede-titulo", 34, 684, 470, 708), _cx("rede", 80, 1096, 698, 1298)]
# A energia do PC (``energia``; frente "energia", lugar A escolhido em 2026-12-06): uma 6.ª linha no fim do NETWORK
# (as outras sobem: passo de 32 em vez de 39). Nas colunas da caixa: agora e os ampères na dos valores, a média na
# do gráfico e, à direita, o kWh desde que ligou alternando com o "DESDE" (e o custo, com tarifa): os três não cabem.
_y0, _passo = 1120, 32
_ult = _y0 + 4 * _passo  # a linha do "60 S" e do pico (a 5.ª)
_T += [
    _t("rede-titulo", 62, 1066, 2, "NETWORK", cor="ti"),
    _t("rede-titulo", 394, 1066, 2, chave="rede_estado", ate=520),  # no vão liso da placa (a arte é da D4)
    _t("rede", 410, _y0, 2, "↓", cor="bl"),  # a seta leva a cor da linha do gráfico
    _t("rede", 430, _y0, 2, chave="net_down", ate=545),
    _t("rede", 556, _y0, 2, "↑", cor="pk"),
    _t("rede", 576, _y0, 2, chave="net_up", ate=692),
    _t("rede", 410, _ult, 2, "60 S", cor="mu"),
    _t("rede", 684, _ult, 2, chave="pico_rede", cor="mu", alinha="r"),
]
for _i, (_rot, _ch) in enumerate((("IP", "net_ip"), ("GATEWAY", "net_gateway"), ("DNS", "net_dns"),
                                  ("STEAM", "steam"), ("TOTAL", "net_total"))):
    _y = _y0 + _passo * _i
    _T += [_t("rede", 92, _y, 2, _rot, cor="mu"), _t("rede", 188, _y, 2, chave=_ch, ate=392)]
_y = _y0 + 5 * _passo  # a 6.ª linha: ENERGIA ~161 W · 1,3 A   MÉD 136 W   0,04 KWH (alternando com DESDE 08:03)
_T += [_t("rede", 92, _y, 2, chave="energia.rot", cor="mu", ate=180),
       _t("rede", 188, _y, 2, chave="energia.agora", ate=400),
       _t("rede", 410, _y, 2, chave="energia.media", cor="mu", ate=540),
       _t("rede", 684, _y, 2, chave="energia.fim", alinha="r", ate=548)]
# os últimos 60 s no lado direito da caixa: ↑ em rosa atrás, ↓ em azul-gelo na frente, na mesma escala
_gy0, _gy1 = _y0 + 20, _ult - 16
_G += [Grafico("rede", qx(410), qy(_gy0), qx(274), qy(_gy1 - _gy0),
               (("net_series_up", "pk"), ("net_series", "bl")), 2)]


# ====================================================================
# LOAD HISTORY
# ====================================================================

_C += [_cx("historico", 790, 1044, 1560, 1294)]
_T += [
    _t("historico", 804, 1066, 2, "LOAD HISTORY", cor="ti"),
    _t("historico", 964, 1068, 2, "負荷履歴", cor="mu"),
    _t("historico", 804, 1100, 2, "100%", cor="mu"),
    _t("historico", 804, 1172, 2, "50%", cor="mu"),
    _t("historico", 804, 1244, 2, "0%", cor="mu"),
]
for _i, (_n, _cor) in enumerate((("cpu", "vi"), ("gpu", "gr"), ("ram", "bl"))):  # a legenda
    _T += [_t("historico", 1195 + 122.67 * _i, 1066, 2, "■", cor=_cor),
           _t("historico", 1216 + 122.67 * _i, 1066, 2, chave=f"agora.{_n}")]
# eixo x (``history_axis``: até 5 marcas), centradas, presas à caixa
for _i in range(5):
    _T.append(_t("historico", 0, 1277, 2, chave=f"eixo.{_i}", cor="mu", alinha="c"))
# RAM atrás, GPU, CPU na frente
_G += [Grafico("historico", qx(864), qy(1100), qx(676), qy(146),
               (("history.ram", "bl"), ("history.gpu", "gr"), ("history.cpu", "vi")), 4)]


# ====================================================================
# UNIT SPEC e PILOTS
# ====================================================================

# As linhas seguem as do LOAD HISTORY (100% em 1100, depois de 36 em 36 px) e vão de ponta a ponta: três peças
# com o minigráfico dos últimos 60 min, o título dos controles e os dois controles
_C += [_cx("spec", 1650, 1042, 2130, 1328)]
_T += [
    _t("spec", 1662, 1066, 2, "UNIT SPEC", cor="ti"),
    _t("spec", 1782, 1067, 2, "動作情報", cor="mu"),
    _t("spec", 2112, 1066, 2, chave="spec_so", cor="mu", alinha="r", ate=1906),
    _t("spec", 1662, 1227, 2, "PILOTS", cor="ti"),
    _t("spec", 1746, 1228, 2, "操縦者", cor="mu"),
]
for _i, (_rot, _cor) in enumerate((("CPU", "vi"), ("GPU", "gr"), ("RAM", "bl"))):
    _y = 1119 + 36 * _i
    _T += [_t("spec", 1662, _y, 2, _rot, cor="mu"), _t("spec", 1716, _y, 2, chave=f"spec_{_rot}", ate=1950)]
    _G.append(Grafico("spec", qx(1966), qy(_y - 14), qx(152), qy(28),
                      ((f"history.{_rot.lower()}", _cor),), 0))
for _i, _y in enumerate((1263, 1299)):
    _T += [_t("spec", 1662, _y, 2, chave=f"piloto.{_i}.conn", cor="mu", ate=1708),
           _t("spec", 1716, _y, 2, chave=f"piloto.{_i}.nome", ate=1950),
           _t("spec", 2118, _y, 2, chave=f"piloto.{_i}.bateria", alinha="r", ate=2044)]
    _B.append(Barra("spec", qx(1966), qy(_y), qx(72), f"piloto.{_i}.barra", "mu", 3))
_L += [_l("spec", 1662, 1100 + 36 * _i, 2118, cheia=_i in (0, 3, 4)) for _i in range(6)]


# ====================================================================
# NOW PLAYING
# ====================================================================

_C += [_cx("player", 2106, 222, 2504, 430)]
_T += [
    _t("player", 2114, 241, 2, "NOW PLAYING", cor="ti"),
    _t("player", 2496, 241, 2, chave="spotify", cor="ok", alinha="r"),
]
# (px QHD) a faixa (``_Tela.player``): o ``x`` e o ``ate`` do texto, as linhas do título, o ``y`` do artista
# (com o título em 1 e em 2 linhas), o da barra de progresso e o dos tempos
PLAYER = dict(x=2268, ate=2496, titulo=(296, 324), artista=(330, 354), barra=380, tempos=412)


# ====================================================================
# RÁDIO AYANAMI (madeira)
# ====================================================================

RADIO_FREQUENCIA = "88.0"  # a estação da Ayanami (D17)
_C += [_cx("radio", 2122, 608, 2520, 896, True)]
_T += [_t("radio", 2134, 637, 2, "RÁDIO AYANAMI", cor="ayt"),
       _t("radio", 2484, 637, 2, RADIO_FREQUENCIA, cor="aym", alinha="r")]
# (px QHD, 2026-12-09) o dial de sintonia (``radio_dial``; prévia S1 aprovada): a página na coluna à esquerda do
# papel (6 linhas) e a escala com as estações embaixo, na largura toda. O ❚❚ (mouse em cima) ao lado do título.
RADIO_COL = (2134, 2290)  # x e ``ate`` da coluna da página
RADIO_LINHAS = (674, 701, 732, 763, 794, 825)  # 31 px entre as do telegrama: o Ç de uma não toca o Í da outra
RADIO_ESTATICA = (2126, 660, 2298, 840)  # x0, y0, x1, y1 do chiado
RADIO_ESCALA = (2134, 2494, 851)  # x0, x1 e y da linha da escala
RADIO_ROTULO_Y = 876
RADIO_ESTACOES = ((2134, "l", 2176), (2321, "c", 2321), (2494, "r", 2450))  # x do rótulo, alinhamento, x do ponteiro
RADIO_PONTEIRO_CURTO = 8  # o quanto o ponteiro encolhe na ponta dos ESTUDOS
RADIO_PAUSA = (2494, 628, 2507, 646)


# ====================================================================
# cabeçalho, centro, CLIMA, MAGI SYSTEM e LED
# ====================================================================

# (2026-12-06) a moldura à direita do centro é do clima (``santuario_clima_topo``): o ícone no lugar do livro
# (que sai da arte), a condição e a temperatura em cima, a chuva embaixo.
_C += [
    _cx("cabecalho", 166, 12, 880, 148),
    Caixa("centro", 622, 22, 1043, 86),
    _cx("clima", 1658, 34, 2009, 126),  # o ícone em 1669–1728 (``santuario_clima_topo.ICONE_X``)
    Caixa("magi", 22, 137, 148, 175),
    Caixa("led", 324, 140, 469, 169),
]
_T += [
    _t("cabecalho", 194, 56, 3, "汎用監視システム"),
    _t("cabecalho", 194, 112, 2, "MAGI GAMER // GENERAL PURPOSE MONITORING SYSTEM", cor="mu"),
    _t("centro", 1274, 60, 2, "私は、ここにいる。", alinha="c"),
    _t("centro", 1274, 104, 2, "I AM HERE. · NODE 01 ONLINE", cor="mu", alinha="c"),
    _t("clima", 1754, 62, 2, chave="clima.cond", cor="ti", ate=1930),
    _t("clima", 1996, 62, 2, chave="clima.temp", alinha="r", ate=1940),
    _t("clima", 1754, 100, 2, chave="clima.linha", cor="mu"),
    _t("magi", 56, 237, 2, "MAGI SYSTEM", cor="ti"),
    _t("led", 522, 239, 2, chave="led_luz", cor="mu"),  # só a bolinha leva a cor do LED: ela pode ser escura
    _t("led", 548, 239, 2, chave="led", cor="mu"),
]


# ====================================================================
# rodapé
# ====================================================================

RODAPE_DIREITA = "META+M · CONDESSA · PIXEL EDITION"

_C += [
    Caixa("rodape", 70, 910, 1668, 940),
    _cx("rodape-meio", 600, 1394, 2100, 1438),  # o log de eventos, entre os textos fixos do rodapé
]
_T += [
    _t("rodape", 128, 1416, 2, "MAGI"),
    _t("rodape", 190, 1416, 2, "// MULTI AGENT GUIDANCE INTERFACE", cor="mu"),
    _t("rodape-meio", 1350, 1416, 2, chave="eventos", alinha="c"),
    _t("rodape", 2512, 1416, 2, RODAPE_DIREITA, cor="mu", alinha="r"),
]


# ====================================================================

CAIXAS: dict[str, Caixa] = {c.nome: c for c in _C}
TEXTOS: tuple[Texto, ...] = tuple(_T)
BARRAS: tuple[Barra, ...] = tuple(_B)
GRAFICOS: tuple[Grafico, ...] = tuple(_G)
LINHAS: tuple[Linha, ...] = tuple(_L)


def cor(nome: str, caixa: Caixa | None = None, papel: str = "texto") -> str:
    """Hex da cor ``nome`` (chave de ``PALETA`` ou "#rrggbb") pedida por ``papel``, com a troca da madeira
    e a do tema (``definir_cores``)."""
    if nome.startswith("#"):
        return nome
    madeira = caixa is not None and caixa.madeira
    if _TEMA is not None:
        return _TEMA.tabelas[papel, madeira][nome]
    if madeira:
        nome = MADEIRA.get(nome, nome)
    return PALETA[nome]


def cor_quente(base: str, estado: str, caixa: Caixa | None = None) -> str:
    """A barra da leitura da unidade quando o estado subiu: ``base`` puxada para a cor de ``estado`` no tanto
    que o tema pede (``Cores.quente``)."""
    q = _TEMA.quente if _TEMA is not None else 0.0
    a = cor(base, caixa, "barra")
    return a if q <= 0 else misturar_hex(a, cor(estado, caixa, "barra"), q)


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

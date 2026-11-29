"""A geometria do "quarto" da Condessa: pisos, pontos, troca de piso, bordas dos pets e itens presos a pontos.

Sem Qt (só números). Quem anda e desenha no palco (``condessa_ator``, os elementos de ``condessa_pontos``,
o ``pikachu`` e as rotinas do ``diretor``) recebe uma ``Geometria`` na criação (o padrão é
``PALCO_PIXEL``, o palco antigo), em vez de ler constantes globais. O santuário é ``SANTUARIO`` (C2, a
partir das medidas da M1 em ``santuario_pontos``), com a escada (``TrocaEscada``, C4).

Coordenadas na **base 1920** do HUD (x dos pés, y do piso). ``Conversao`` leva um pixel da arte guardada
(u, v) à base e volta. ``Grade`` é a célula da arte onde os itens do cenário (fogueira, pilar) são colados.

``PALCO_PIXEL`` é calculada, na primeira leitura, com as mesmas fórmulas de sempre a partir de
``palco`` (que importa Qt); por isso o módulo em si continua sem Qt (``diretor`` usa só ``ROTINAS_PIXEL``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from types import MappingProxyType

from . import santuario_pontos as sp

Ponto = tuple[float, str]  # (x dos pés na base 1920, piso)


@dataclass(frozen=True)
class Conversao:
    """Pixel (u, v) da arte guardada ↔ base 1920: ``x = x0 + u·k``, ``y = y0 + v·k``."""

    x0: float
    y0: float
    k: float

    def arte_base(self, u: float, v: float) -> tuple[float, float]:
        return self.x0 + u * self.k, self.y0 + v * self.k

    def base_arte(self, x: float, y: float) -> tuple[float, float]:
        return (x - self.x0) / self.k, (y - self.y0) / self.k


@dataclass(frozen=True)
class Grade:
    """A grade da arte na base 1920: a célula (i, j) começa em ``(x0 + i·cel, y0 + j·cel)``."""

    x0: float
    y0: float
    cel: float

    def x(self, i: int) -> float:
        return self.x0 + i * self.cel

    def y(self, j: int) -> float:
        return self.y0 + j * self.cel


@dataclass(frozen=True)
class TrocaBastidor:
    """Troca de piso escondida: anda até ``x`` no piso em que está, passa (sem aparecer) para o mesmo
    ``x`` no outro piso e segue. Só vale se os pontos ``x`` de todos os pisos estão cobertos (atrás dos
    cards: ``CondessaAtor.cobertura``)."""

    x: float
    coberta: bool = True  # exige a cobertura (o ator confere com a silhueta dela)


@dataclass(frozen=True)
class TrocaEscada:
    """Troca de piso pela escada (D9, tarefa C4): ``pe`` e ``topo`` são nomes de pontos (onde ela fica em
    pé, de costas para a escada embaixo e virada lá em cima; o ator sobe e desce com a folha ``escada``).

    - ``frente``: o piso cuja ``Frente`` vai por cima dela na escada (a viga e o guarda-corpo de cima: ela
      parece entrar pelo alçapão);
    - ``degrau``: o passo nominal dos degraus do quarto (base 1920); o ator escolhe quantas voltas do ciclo
      cabem e acerta o passo para o apoio cair no topo;
    - ``saida_x``: subindo, se a conversa interrompe a ida, ela ainda anda até aqui (base 1920) no andar de
      cima antes de parar (o ``topo`` fica atrás do vaso grande da direita)."""

    pe: str
    topo: str
    frente: str = ""
    degrau: float = 37.5
    saida_x: float | None = None


@dataclass(frozen=True)
class Borda:
    """Por onde um pet entra e sai do quarto.

    - ``"bastidor"``: entra andando de ``x`` (escondido atrás de um card, no piso do alvo) e sai andando
      até ``x`` no piso em que está (o Pikachu: o card do rádio);
    - ``"dissolve"``: some e reaparece no próprio lugar (a gata);
    - ``"esquerda"``: sai andando até ``x`` (atrás dos painéis da esquerda) e entra andando de lá, num dos
      ``pisos`` (o santuário, D9, C5): para trocar de andar o pet nunca usa a escada, sai por aqui e entra
      por aqui no outro andar (``Geometria.rota_pet``).

    ``pisos``: os pisos em que a borda vale (vazio = qualquer um)."""

    tipo: str
    x: float | None = None
    nome: str = ""
    pisos: tuple[str, ...] = ()


@dataclass(frozen=True)
class Frente:
    """O que fica **na frente** de quem está num piso (no santuário, o guarda-corpo e a viga de cima): a
    imagem ``imagem`` (relativa a ``hud/images``), com o canto em ``(x, y)`` na base 1920 e ``k`` = base
    1920 por pixel dela (a escala das camadas). Quem está no piso pinta, depois de si, o pedaço dela que
    cai sobre o próprio retângulo (``condessa_pontos.pintar_frente``)."""

    imagem: str
    x: float
    y: float
    k: float


def _congelar(d: Mapping) -> Mapping:
    return MappingProxyType(dict(d))


@dataclass(frozen=True)
class Geometria:
    """O quarto. Ver o docstring do módulo.

    - ``pisos``: nome → y do piso (base 1920);
    - ``limites``: piso → (x mínimo, x máximo) por onde ela pode andar;
    - ``pontos``: nome → (x, piso); ``casa`` é o ponto de partida e de volta;
    - ``rotinas``: rotina do diretor → ponto aonde ela vai (as que não estão aqui ficam onde ela está);
    - ``gata_pontos`` / ``pikachu_pontos``: onde cada pet fica quando ela está em cada ponto;
    - ``troca``: como mudar de piso (``TrocaBastidor`` ou ``TrocaEscada``);
    - ``bordas``: pet → ``Borda``;
    - ``itens``: item do cenário → ponto em que ele fica preso (a fogueira, o pilar do parapeito);
    - ``arte``/``grade``: conversão arte ↔ base e a grade dos itens;
    - ``frentes``: piso → ``Frente`` pintada por cima de quem está nele (vazio = nada na frente);
    - ``balao``: a área livre (x, y, w, h, base 1920) onde o balão de fala acompanha a cabeça dela, com
      ``balao_folga`` entre a cabeça e o balão (``balao_rect``, I5); ``None`` = o balão fixo do palco antigo
      (``palco.BALAO``)."""

    pisos: Mapping[str, float]
    limites: Mapping[str, tuple[float, float]]
    pontos: Mapping[str, Ponto]
    casa: str
    rotinas: Mapping[str, str]
    gata_pontos: Mapping[str, Ponto]
    pikachu_pontos: Mapping[str, Ponto]
    troca: TrocaBastidor | TrocaEscada
    bordas: Mapping[str, Borda]
    itens: Mapping[str, str]
    arte: Conversao
    grade: Grade
    nome: str = field(default="", compare=False)
    frentes: Mapping[str, Frente] = field(default_factory=dict)
    balao: tuple[float, float, float, float] | None = None
    balao_folga: float = 0.0

    def __post_init__(self) -> None:
        for campo in ("pisos", "limites", "pontos", "rotinas", "gata_pontos", "pikachu_pontos", "bordas",
                      "itens", "frentes"):
            object.__setattr__(self, campo, _congelar(getattr(self, campo)))

    # -- leituras
    @property
    def piso_casa(self) -> str:
        return self.pontos[self.casa][1]

    def ponto_da_rotina(self, rotina: str) -> str | None:
        return self.rotinas.get(rotina)

    def celula_do_ponto(self, ponto: str) -> tuple[int, int]:
        """(coluna, linha) da célula da grade onde fica o ponto: a coluna mais perto do x dele e a linha
        que contém o chão."""
        x, piso = self.pontos[ponto]
        g = self.grade
        return round((x - g.x0) / g.cel), int((self.pisos[piso] - g.y0) // g.cel)

    def rota(self, piso_de: str, alvo: Ponto) -> list[Ponto]:
        """Os pontos (x, piso) a percorrer, saindo de ``piso_de``, até ``alvo``. Mudar de piso = dois
        pontos seguidos em pisos diferentes: a passagem escondida (mesmo x, ``TrocaBastidor``) ou o pé e o
        topo da escada (``TrocaEscada``: o ator sobe/desce entre eles)."""
        x, piso = alvo
        if piso == piso_de:
            return [alvo]
        t = self.troca
        if isinstance(t, TrocaBastidor):
            return [(t.x, piso_de), (t.x, piso), alvo]
        pe, topo = self.pontos[t.pe], self.pontos[t.topo]
        de, para = (pe, topo) if pe[1] == piso_de else (topo, pe)
        if de[1] != piso_de or para[1] != piso:
            raise ValueError(f"escada não liga {piso_de!r} a {piso!r}")
        return [de, para, alvo]

    def rota_pet(self, pet: str, piso_de: str, alvo: Ponto) -> list[Ponto]:
        """Como ``rota``, para um pet: com a borda ``"esquerda"`` ele nunca usa a escada (D9): sai andando até
        a borda no piso em que está, passa (atrás dos painéis, sem aparecer) para a borda do outro piso e
        entra andando até ``alvo``. Nas outras bordas, a rota dela (no palco antigo, pelo bastidor)."""
        b = self.bordas.get(pet)
        x, piso = alvo
        if b is None or b.tipo != "esquerda" or piso == piso_de or b.x is None:
            return self.rota(piso_de, alvo)
        return [(b.x, piso_de), (b.x, piso), alvo]

    def validar(self) -> list[str]:
        """Problemas da geometria (vazia = ok): pisos, limites e pontos que não batem."""
        erros = []
        if self.casa not in self.pontos:
            erros.append(f"casa {self.casa!r} não é ponto")
        for tabela in ("pontos", "gata_pontos", "pikachu_pontos"):
            for nome, (x, piso) in getattr(self, tabela).items():
                if piso not in self.pisos:
                    erros.append(f"{tabela}[{nome}]: piso {piso!r}")
                    continue
                lo, hi = self.limites[piso]
                if not lo <= x <= hi:
                    erros.append(f"{tabela}[{nome}]: x {x:.1f} fora de {lo:.1f}..{hi:.1f}")
        for r, p in self.rotinas.items():
            if p not in self.pontos:
                erros.append(f"rotina {r}: ponto {p!r}")
        for it, p in self.itens.items():
            if p not in self.pontos:
                erros.append(f"item {it}: ponto {p!r}")
        if set(self.limites) != set(self.pisos):
            erros.append(f"limites {sorted(self.limites)} ≠ pisos {sorted(self.pisos)}")
        t = self.troca
        if isinstance(t, TrocaEscada):
            pe, topo = self.pontos.get(t.pe), self.pontos.get(t.topo)
            if pe is None or topo is None:
                erros.append(f"escada: pontos {t.pe!r}/{t.topo!r}")
            elif pe[1] == topo[1]:
                erros.append(f"escada: pé e topo no mesmo piso {pe[1]!r}")
            if t.frente and t.frente not in self.pisos:
                erros.append(f"escada: frente do piso {t.frente!r}")
        for pet, b in self.bordas.items():
            for piso in b.pisos:
                if piso not in self.pisos:
                    erros.append(f"borda {pet}: piso {piso!r}")
        for piso in self.frentes:
            if piso not in self.pisos:
                erros.append(f"frente: piso {piso!r}")
        return erros


#: rotina do diretor → ponto, no palco antigo (o chá é sentada no lugar da fogueira)
ROTINAS_PIXEL: Mapping[str, str] = MappingProxyType(
    {"noite": "fogueira", "cha": "fogueira", "pc": "pc", "parapeito": "parapeito"})
CASA_PIXEL = "casa"


@lru_cache(maxsize=1)
def _palco_pixel() -> Geometria:
    """O palco antigo (``palco``: camadas 1854×1223 na escala do monitor 2), com as fórmulas de sempre."""
    from . import palco

    r = palco.camada_rect()
    arte = Conversao(r.x(), r.y(), palco.LAYER_K / palco.STORE_SCALE)

    def ux(u: float) -> float:
        return arte.arte_base(u, 0)[0]

    # pés dela (o pé do antigo espaço do retrato, mockup 1672×941) na base 1920
    b_pes = (palco.B_ATOR[0] + palco.B_ATOR[2] / 2, palco.B_ATOR[1] + palco.B_ATOR[3])
    x_casa, piso_ponte = b_pes[0] * palco.F, b_pes[1] * palco.F
    pisos = {"ponte": piso_ponte, "deck": arte.arte_base(0, 382)[1]}
    # atrás dos cards da direita (RÁDIO na ponte, NOW PLAYING no deck)
    bastidor = ux(1520)
    # da borda esquerda do palco (``palco.PALCO``) até o bastidor
    x_palco = palco.PALCO.x()
    return Geometria(
        nome="pixel",
        pisos=pisos,
        limites={p: (x_palco, bastidor) for p in pisos},
        pontos={"casa": (x_casa, "ponte"), "fogueira": (ux(1010), "ponte"), "parapeito": (ux(447), "ponte"),
                "pc": (ux(1140), "deck")},
        casa=CASA_PIXEL,
        rotinas=ROTINAS_PIXEL,
        gata_pontos={"casa": (ux(792), "ponte"), "fogueira": (ux(1150), "ponte"),
                     "parapeito": (ux(600), "ponte"), "pc": (ux(1000), "deck")},
        pikachu_pontos={"casa": (945.0, "ponte"), "fogueira": (1490.0, "ponte"),
                        "parapeito": (1065.0, "ponte"), "pc": (1480.0, "deck")},
        troca=TrocaBastidor(bastidor),
        bordas={"pikachu": Borda("bastidor", bastidor, "rádio"), "gata": Borda("dissolve")},
        itens={"fogueira": "fogueira", "parapeito_tampo": "parapeito", "parapeito_pilar": "parapeito"},
        arte=arte,
        # 480 células na largura da arte (a mesma de ``cenario_ceu``: 4 px em 1920, 5,33 em 2560)
        grade=Grade(0.0, palco.LAYER_TOP, palco.SRC_SIZE[0] / 480 * palco.LAYER_K),
    )


# ---------------------------------------------------------------- o santuário (C2)

def _santuario() -> Geometria:
    """O santuário (SDD ``specs/santuario``): as medidas da M1 (``santuario_pontos``, px QHD) na base 1920."""
    b = sp.base

    def ponto(xp: tuple[float, str]) -> Ponto:
        return b(xp[0]), xp[1]

    pontos = {n: ponto(v) for n, v in {**sp.PONTOS, **AJUSTES_SANTUARIO}.items()}
    gata = {n: ponto(v) for n, v in {**sp.GATA_PONTOS, **AJUSTES_GATA_SANTUARIO}.items()}
    pk = {n: ponto(v) for n, v in PIKACHU_SANTUARIO.items()}
    (xb, pb), gb = BRASEIRO_SANTUARIO
    pontos["braseiro"], gata["braseiro"] = ponto((xb, pb)), ponto(gb)
    fx, fy = sp.FRENTE_CIMA_XY
    esq = b(BORDA_PETS_X)
    return Geometria(
        nome="santuario",
        pisos={n: b(y) for n, y in sp.PISOS.items()},
        # a escada fica à direita do limite de andar: os pontos dela (pé e topo) entram no limite
        limites={n: (b(lo), max(b(hi), *(x for x, p in pontos.values() if p == n)))
                 for n, (lo, hi) in sp.LIMITES.items()},
        pontos=pontos,
        casa="casa",
        rotinas=ROTINAS_SANTUARIO,
        gata_pontos=gata,
        pikachu_pontos=pk,
        troca=TrocaEscada("escada-pe", "escada-topo", frente="cima", degrau=b(sp.ESCADA_DEGRAU),
                          saida_x=b(ESCADA_SAIDA_X)),
        # os pets saem pela esquerda (atrás dos painéis) nos dois andares e entram por lá (D9; o uso é a C5)
        bordas={"pikachu": Borda("esquerda", esq, "painéis", ("baixo", "cima")),
                "gata": Borda("esquerda", esq, "painéis", ("baixo", "cima"))},
        itens={"braseiro": "braseiro"},  # o fogo do braseiro (C3), preso ao ponto dela
        # as camadas do santuário estão em px QHD; a célula da arte é ~5,33 px QHD = 4 na base
        arte=Conversao(0.0, 0.0, sp.BASE_K),
        grade=Grade(0.0, 0.0, sp.QHD[0] / 480 * sp.BASE_K),
        frentes={"cima": Frente("santuario/frente-cima.png", b(fx), b(fy), sp.BASE_K)},
        balao=(b(sp.BALAO_AREA[0]), b(sp.BALAO_AREA[1]), b(sp.BALAO_AREA[2]), b(sp.BALAO_AREA[3])),
        balao_folga=b(sp.BALAO_FOLGA),
    )


#: rotina do diretor → ponto, no santuário (D4, D5). ``onigiri`` em casa; ``petala`` na varanda de cima
ROTINAS_SANTUARIO: Mapping[str, str] = MappingProxyType(
    {"pc": "terminal", "parapeito": "parapeito", "petala": "varanda", "onigiri": "casa",
     "cha": "braseiro", "noite": "braseiro"})

#: ajustes da C2 às medidas da M1 (px QHD), vistos nas prévias (``hud/tools/santuario_condessa_check.py``):
#: no parapeito em x 930 os braços dela caíam no vaso do poste; em 1010 caem no corrimão de madeira (D5)
#: (C4) o pé e o topo da escada: onde ela fica em pé antes/depois da escada, tirados da folha ``escada``
#: (``meta.magi``: ``dc`` = +30, de costas 30 px à direita do centro da escada; ``dt`` = −22, em pé lá em
#: cima 22 px à esquerda dele) com k = 1 no QHD: assim o centro da escada da folha cai em ``ESCADA_X``
AJUSTES_SANTUARIO: Mapping[str, tuple[float, str]] = MappingProxyType({
    "parapeito": (1010, "baixo"), "escada-pe": (sp.ESCADA_X + 30, "baixo"),
    "escada-topo": (sp.ESCADA_X - 22, "cima")})
#: (C4) subindo, ela sai de trás do vaso grande da direita (px QHD) antes de parar, se interrompida
ESCADA_SAIDA_X = 1720
AJUSTES_GATA_SANTUARIO: Mapping[str, tuple[float, str]] = MappingProxyType({"parapeito": (1150, "baixo")})

#: o braseiro: (ponto dela, ponto da gata ao lado), x em px QHD e piso.
#: Decidido (Pedro, 2026-11-27): andar de baixo, perto da casa (lá em cima ela sumia atrás do guarda-corpo).
#: (C3) ela senta à direita do fogo, olhando para ele, onde a folha ``fogueira`` põe o fogo; a gata depois.
BRASEIRO_SANTUARIO: tuple[tuple[float, str], tuple[float, str]] = (sp.PONTOS["braseiro"],
                                                                   sp.GATA_PONTOS["braseiro"])

#: onde o Pikachu fica (px QHD) quando ela está em cada ponto: do outro lado da gata. (C5) no pé e no topo
#: da escada (ela em 1942/1890, a gata em 1780/1760), à esquerda da gata
PIKACHU_SANTUARIO: Mapping[str, tuple[float, str]] = MappingProxyType({
    "casa": (1180, "baixo"), "terminal": (1480, "baixo"), "parapeito": (1260, "baixo"),
    "escada-pe": (1650, "baixo"), "escada-topo": (1630, "cima"), "varanda": (1380, "cima"),
    "braseiro": (1000, "baixo")})  # (C3) do outro lado do fogo: à direita ficam ela e a gata

#: (C5) o x (px QHD) da borda esquerda dos pets: ``BORDA_ESQ`` é onde o **corpo** começa a sumir atrás dos
#: painéis; o pet anda até aqui, com o sprite inteiro já atrás deles (conferido nas prévias da C5)
BORDA_PETS_X = sp.BORDA_ESQ - 70


def balao_rect(cabeca: tuple[float, float, float, float], tam: tuple[float, float],
               area: tuple[float, float, float, float], folga: float) -> tuple[float, float, float, float]:
    """O retângulo do balão de fala (x, y, w, h, base 1920) a partir do retângulo da cabeça dela (I5).

    Centrado na cabeça, com a base ``folga`` acima do topo dela, preso a ``area`` na horizontal. Se não cabe
    acima (o andar de cima: a cabeça fica perto do teto), vai para o lado, na altura da cabeça: à direita
    se cabe, senão à esquerda; preso à área."""
    cx, cy, cw, ch = cabeca
    w, h = tam
    ax, ay, aw, ah = area

    def preso(v: float, lo: float, hi: float) -> float:
        return max(lo, min(v, hi))

    y = cy - folga - h
    if y >= ay:
        return preso(cx + cw / 2 - w / 2, ax, ax + aw - w), y, w, h
    y = preso(cy + ch / 2 - h / 2, ay, ay + ah - h)
    x = cx + cw + folga
    if x + w > ax + aw:
        x = max(ax, cx - folga - w)
    return x, y, w, h


def __getattr__(nome: str):
    if nome == "PALCO_PIXEL":
        return _palco_pixel()
    raise AttributeError(nome)


#: o santuário (só números: sem Qt)
SANTUARIO: Geometria = _santuario()

# PALCO_PIXEL: via __getattr__ (preguiçosa, importa palco)
__all__ = ["BORDA_PETS_X", "BRASEIRO_SANTUARIO",
           "CASA_PIXEL", "PIKACHU_SANTUARIO", "ROTINAS_PIXEL", "ROTINAS_SANTUARIO",
           "SANTUARIO", "Borda", "Conversao", "Frente", "Geometria", "Grade", "Ponto", "TrocaBastidor",
           "TrocaEscada", "balao_rect"]

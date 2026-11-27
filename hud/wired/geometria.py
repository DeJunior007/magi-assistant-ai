"""A geometria do "quarto" da Condessa: pisos, pontos, troca de piso, bordas dos pets e itens presos a pontos.

Sem Qt (só números). Quem anda e desenha no palco (``condessa_ator``, os elementos de ``condessa_pontos``,
o ``pikachu`` e as rotinas do ``diretor``) recebe uma ``Geometria`` na criação (o padrão é
``PALCO_PIXEL``, o palco antigo), em vez de ler constantes globais. O santuário (``santuario_pontos``)
vai dar outra instância (C2); a escada (``TrocaEscada``) é a C4.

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
    """Troca de piso pela escada (D9, tarefa C4): ``pe`` e ``topo`` são nomes de pontos. Ainda não
    implementada: ``Geometria.rota`` recusa."""

    pe: str
    topo: str


@dataclass(frozen=True)
class Borda:
    """Por onde um pet entra e sai do quarto.

    - ``"bastidor"``: entra andando de ``x`` (escondido atrás de um card, no piso do alvo) e sai andando
      até ``x`` no piso em que está (o Pikachu: o card do rádio);
    - ``"dissolve"``: some e reaparece no próprio lugar (a gata)."""

    tipo: str
    x: float | None = None
    nome: str = ""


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
    - ``arte``/``grade``: conversão arte ↔ base e a grade dos itens."""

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

    def __post_init__(self) -> None:
        for campo in ("pisos", "limites", "pontos", "rotinas", "gata_pontos", "pikachu_pontos", "bordas",
                      "itens"):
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
        pontos seguidos com o mesmo x e pisos diferentes (a passagem escondida)."""
        x, piso = alvo
        if piso == piso_de:
            return [alvo]
        t = self.troca
        if isinstance(t, TrocaBastidor):
            return [(t.x, piso_de), (t.x, piso), alvo]
        raise NotImplementedError("troca de piso pela escada: tarefa C4")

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


def __getattr__(nome: str):
    if nome == "PALCO_PIXEL":
        return _palco_pixel()
    raise AttributeError(nome)


# PALCO_PIXEL: via __getattr__ (preguiçosa, importa palco)
__all__ = ["CASA_PIXEL", "ROTINAS_PIXEL", "Borda", "Conversao", "Geometria", "Grade", "Ponto",
           "TrocaBastidor", "TrocaEscada"]

"""Os poleiros do corvo (Pedro, 2026-12-03: no santuário ele não fica no chão). Só números, sem Qt.

Cada um é um ponto da arte do ambiente, em px QHD: ``x`` é o do ``ref`` do corvo e ``y`` a linha logo abaixo
das patas, que cobrem a beira e mais um px. ``hud/tools/corvo_poleiros_medir.py`` mede a beira debaixo das
patas e confere esta tabela: mudou o ``ambiente.webp``, é rodar de novo.

Fora da tabela, de propósito: o braseiro, a placa e as correntes dela, a escada, os vasos (têm planta em cima)
e os lampiões (têm o gancho em cima). Perto das plantas há folga para elas balançarem.

``cruza`` diz se ela está no lugar de um poleiro. No andar de cima ele fica na frente dela (o corrimão está na
frente): com ela lá, só vale o pedaço por onde ela não passa.
"""

from __future__ import annotations

from dataclasses import dataclass

from .geometria import Geometria, balao_rect
from .santuario_pontos import base

#: (px QHD) o corvo em pé em volta do ``ref`` (esquerda, direita, alto), e onde ficam as patas (colunas)
CORPO = (16, 26, 37)
PATAS = (-4, 11)
FOLGA = 8
#: (px QHD) o maior balão de fala e o vão entre ele e a cabeça: a conta é a mesma com ela calada, para ele não
#: voar a cada frase
BALAO_TAM, BALAO_VAO = (540, 150), 40
Caixa = tuple[float, float, float, float]   # (x, y, w, h) na base 1920


@dataclass(frozen=True)
class Poleiro:
    nome: str
    grupo: str      # "corrimao" (o de cima), "guarda-corpo" (o de baixo) ou "terminal"
    x: float        # px QHD
    y: float

    @property
    def ponto(self) -> tuple[float, float]:
        """(x, y) na base 1920."""
        return base(self.x), base(self.y)

    def caixa(self) -> tuple[float, float, float, float]:
        """O corvo pousado aqui (x0, y0, x1, y1), na base 1920."""
        e, d, h = CORPO
        return base(self.x - e), base(self.y - h), base(self.x + d), base(self.y)


CORRIMAO_Y, PECA_Y, GUARDA_CORPO_Y, TERMINAL_Y = 451, 437, 864, 759

POLEIROS: dict[str, tuple[Poleiro, ...]] = {
    "santuario": (
        *(Poleiro(f"corrimao-{x}", "corrimao", x, CORRIMAO_Y) for x in (980, 1060)),
        Poleiro("peca", "corrimao", 1160, PECA_Y),     # a peça de madeira em cima do corrimão
        *(Poleiro(f"corrimao-{x}", "corrimao", x, CORRIMAO_Y)
          for x in (1250, 1350, 1450, 1540, 1740, 1790)),
        *(Poleiro(f"guarda-corpo-{x}", "guarda-corpo", x, GUARDA_CORPO_Y)
          for x in (990, 1040, 1290, 1400, 1580)),
        Poleiro("terminal", "terminal", 1690, TERMINAL_Y),   # 10 px acima do vidro da tela
    ),
}
def da_geometria(geo: Geometria) -> tuple[Poleiro, ...]:
    """Os poleiros do cenário: os do tema (``[[geometria.poleiro]]``; vazio = sem corvo nos poleiros) ou, sem
    a tabela, os da geometria pelo nome (o quarto)."""
    if geo.poleiros is not None:
        return tuple(Poleiro(n, g, x, y) for n, g, x, y in geo.poleiros)
    return POLEIROS.get(geo.nome, ())


#: (ponto dela, poleiro): as faixas se cruzam, mas ela, sentada ali, não chega a ele (0 px em todas as poses)
PODE = frozenset({("teclado", "terminal")})


def cruza(p: Poleiro, geo: Geometria, x: float, piso: str, ponto: str | None) -> bool:
    """Ela em (``x``, ``piso``), parada no ``ponto`` (``None``: andando), fica no lugar do poleiro."""
    x0, _, x1, _ = p.caixa()
    f = base(FOLGA)
    lo, hi = geo.faixa("ela", x, ponto)
    if p.grupo == "corrimao":
        if piso != "cima":
            return False
        # da varanda à escada é o caminho dela lá em cima
        lo = min([lo, *(geo.faixa("ela", px, n)[0] for n, (px, pp) in geo.pontos.items() if pp == "cima")])
        return x1 + f > lo
    return piso == "baixo" and (ponto, p.nome) not in PODE and x0 - f < hi and x1 + f > lo


def no_ponto(p: Poleiro, geo: Geometria, ponto: str | None) -> bool:
    """Como ``cruza``, com ela no ``ponto`` (a licença); ``None``: nenhum."""
    return ponto in geo.pontos and cruza(p, geo, *geo.pontos[ponto], ponto)


def balao(geo: Geometria, cabeca: Caixa) -> Caixa | None:
    """Até onde o balão dela vai, com a cabeça ali: em cima ou, sem espaço, do lado."""
    if geo.balao is None:
        return None
    return balao_rect(cabeca, (base(BALAO_TAM[0]), base(BALAO_TAM[1])), geo.balao, base(BALAO_VAO))


def tapado(p: Poleiro, balao: Caixa | None) -> bool:
    """O balão (a tela o pinta por cima) passa na frente dele."""
    if balao is None:
        return False
    x0, y0, x1, y1 = p.caixa()
    bx, by, bw, bh = balao
    return min(x1, bx + bw) - max(x0, bx) > 4 and min(y1, by + bh) - max(y0, by) > 4


def coberto(p: Poleiro, caixas) -> bool:
    """Há um enfeite do jogo no poleiro (``caixas``: x0, y0, x1, y1 em px QHD): ali ele pousaria em cima."""
    e, d, h = CORPO
    return any(p.x - e < x1 and p.x + d > x0 and p.y - h < y1 and p.y > y0 for x0, y0, x1, y1 in caixas)


__all__ = ["CORPO", "FOLGA", "PATAS", "PODE", "POLEIROS", "Poleiro", "balao", "coberto", "cruza",
           "da_geometria", "no_ponto", "tapado"]

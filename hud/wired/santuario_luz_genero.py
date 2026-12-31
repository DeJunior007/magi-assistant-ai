"""A luz do quarto padrão muda um pouco com o gênero do jogo aberto (SDD ``quarto-vivo``, Q6). Sem Qt.

``LUZES`` é a tabela: o id do ``acessorio_regra`` → o tom das lanternas, o tom do ambiente e a força. Quem usa é
a ``santuario_gpu_luz.LuzGpu``: a cada quadro, ``LuzGenero.para(id, mono)`` e ``LuzGenero.aplicar(receita, mono)``.

- **a hora manda**: só a cor anda. A luminância de cada luz e a força das lanternas são as da receita, então a
  noite segue noite e lanterna apagada segue apagada;
- **nada muda seco**: entrar, sair e trocar de gênero levam ``TRANSICAO_S``, suave nas pontas, a partir de onde
  a cor está;
- **tema de jogo** (``cyberpunk``, ``pokemon``) não está na tabela: a luz é a dele.
"""

from __future__ import annotations

from dataclasses import dataclass

TRANSICAO_S = 2.5
#: quanto do tom do ambiente chega em cada luz: o quarto inteiro, metade no piso e pouco nela (a pele e o cabelo)
PESO = {"amb": 1.0, "piso": 0.9, "ela": 0.35}
#: (Pedro, 2026-12-31: "não acho que esteja vendo a mudança") quanto o tom do ambiente é exagerado: com 1 a tela
#: mudava 4 níveis em 255 de dia e 2 à noite, e ninguém via; com 3, perto de 11 e 5
GANHO = 3.0
PISO_COR = -0.75  # o desvio nunca apaga um canal inteiro
FORCA_LANTERNA = 1.7  # idem para a cor das lanternas (o resultado para em 1)
_LUM = (0.2126, 0.7152, 0.0722)
_NADA = (0.0,) * 7


@dataclass(frozen=True)
class Tom:
    """``lanterna`` e ``ambiente``: só a cor conta (o brilho não). ``forca``: 0 = a luz de sempre, 1 = o tom puro."""

    lanterna: str
    ambiente: str
    forca: float


LUZES: dict[str, Tom] = {
    # gêneros
    "luta": Tom("#ff6a30", "#ffc8b8", 0.60),           # ringue: brasa
    "fps": Tom("#e0d090", "#c8dcc0", 0.60),            # campo: pálida, ambiente oliva
    "party": Tom("#ff80b0", "#ffc8ec", 0.55),          # festa: rosada
    "jrpg": Tom("#b098ff", "#ccc8ff", 0.50),           # cristal: lilás
    "cartas": Tom("#ff9040", "#dcc0ff", 0.60),         # mesa de vela, canto roxo
    "fazenda": Tom("#ffd030", "#ffeca8", 0.80),        # fim de colheita: dourada
    "sobrevivencia": Tom("#8fc4e8", "#b8dcec", 0.60),  # terror e sobrevivência: fria
    "narrativa": Tom("#ffb090", "#ecc8f0", 0.55),      # abajur
    "esporte": Tom("#f4ecd8", "#c8e4ff", 0.60),        # refletor: branca
    "rpg": Tom("#ffb830", "#d4ecb8", 0.60),            # taverna e mata
    "aventura": Tom("#ffc050", "#b8ece4", 0.60),       # tocha, ar de mar
    # específicos
    "witcher": Tom("#c8d8e8", "#c4d4ec", 0.60),        # prata
    "rdr2": Tom("#ffa820", "#ffd49c", 0.70),           # pôr do sol no deserto
    "sonserina": Tom("#80e090", "#a8ecb8", 0.65),      # masmorra: verde
    "lego": Tom("#ffe040", "#ffecc8", 0.70),           # amarelo de bloco
}


def _rgb(cor: str) -> tuple[float, ...]:
    return tuple(int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5))


def lum(c) -> float:
    return sum(p * v for p, v in zip(_LUM, c, strict=True))


def _vetor(id_: str | None) -> tuple[float, ...]:
    """(força, tom da lanterna × força, desvio do ambiente × força): tudo linear, então a mistura também é."""
    t = LUZES.get(id_ or "")
    if t is None:
        return _NADA
    la, am = _rgb(t.lanterna), _rgb(t.ambiente)
    ll, lm = lum(la), lum(am)
    k = min(1.0, t.forca * FORCA_LANTERNA)
    return (k, *(k * v / ll for v in la), *(max(PISO_COR, GANHO * t.forca * (v / lm - 1)) for v in am))


class LuzGenero:
    """A cor de agora entre o gênero de antes e o pedido. O relógio é o de quem chama."""

    def __init__(self) -> None:
        self.id: str | None = None
        self._de = self._para = _NADA
        self._t0 = 0.0

    def agora(self, mono: float) -> tuple[float, ...]:
        t = min(1.0, max(0.0, (mono - self._t0) / TRANSICAO_S))
        if t >= 1 or self._de == self._para:
            return self._para
        t = t * t * (3 - 2 * t)
        return tuple(a + (b - a) * t for a, b in zip(self._de, self._para, strict=True))

    def para(self, id_: str | None, mono: float) -> None:
        """O gênero do jogo aberto (``None`` = fechou). Um id fora da tabela é a luz de sempre."""
        id_ = id_ if id_ in LUZES else None
        if id_ != self.id:
            self._de, self._para = self.agora(mono), _vetor(id_)
            self.id, self._t0 = id_, mono

    def aplicar(self, receita: dict, mono: float) -> dict:
        """A receita com o tom por cima; sem gênero, a mesma (o mesmo objeto)."""
        v = self.agora(mono)
        if v == _NADA:
            return receita
        k, tom, desvio = v[0], v[1:4], v[4:]
        brilho = lum(receita["lamp"])
        out = dict(receita, lamp=tuple(c * (1 - k) + brilho * n for c, n in zip(receita["lamp"], tom, strict=True)))
        for nome, peso in PESO.items():
            cor = receita[nome]
            nova = tuple(c * (1 + peso * d) for c, d in zip(cor, desvio, strict=True))
            f = lum(cor) / lum(nova)
            out[nome] = tuple(c * f for c in nova)
        return out


def genero_da_tela(tela) -> str | None:
    """O gênero do jogo aberto para a luz, ou ``None``: fora do quarto padrão com o jogo pedindo tema.

    Vem do ``pedir_telas`` (o mesmo ciclo, a mesma loja e a mesma vez na fila dos enfeites). O id do
    ``pedir_enfeites`` não serve aqui: ele só existe com a pasta de enfeites do gênero instalada."""
    if getattr(tela, "_jogo", None):
        return None
    jogo = getattr(getattr(tela, "telas", None), "jogo", None)
    return jogo[1] if jogo else None


__all__ = ["LUZES", "LuzGenero", "PESO", "TRANSICAO_S", "Tom", "genero_da_tela", "lum"]

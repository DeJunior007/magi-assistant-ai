"""Levar a Condessa pela mão (Pedro, 2026-12-31): segurar o clique na mão dela e ir puxando. Ela anda atrás do
mouse no piso em que está, muda de piso quando o mouse fica no outro, comenta o caminho e, solta perto de um
lugar do quarto, faz o que se faz ali (o PC, a gata, o braseiro, a varanda).

Puro: o ator (``condessa_ator.CondessaAtor.levar``) e o diretor vêm de fora; ``x`` e ``y`` são do mouse na base
1920. Cada método devolve a chave da fala (``cliques.FALAS``) ou ``None``.
"""

from __future__ import annotations

import math

ATRAS = 26.0  # ela vai este tanto atrás do mouse: a mão esticada
PERTO = 95.0  # solta a esta distância de um lugar, ela vai para ele
OUTRO_PISO_S = 0.6  # o mouse parado no outro piso por este tempo: ela sobe ou desce
PUXAO = 420.0  # o mouse longe assim dela: "devagar"
FALA_S = 7.0  # entre duas falas do passeio
SEGURA_S = 12.0  # nenhuma rotina sorteada enquanto ele segura a mão
#: a rotina de cada lugar, na ordem em que vale quando duas dividem o ponto, e a fala da chegada
LUGARES = (("pc", "leva-pc"), ("parapeito", "leva-gata"), ("cha", "leva-fogo"), ("petala", "leva-varanda"),
           ("onigiri", "leva-casa"))


class Passeio:
    def __init__(self, ator, diretor) -> None:
        self.ator, self.d = ator, diretor
        self.x = self.y = 0.0
        self._piso_desde: tuple[str, float] | None = None
        self._disse: dict[str, float] = {}
        self._fala_em = -math.inf
        self.andou = False

    @classmethod
    def pode(cls, ator, diretor) -> bool:
        """Ela dá a mão? De pé, livre e acordada: do PC, da comida e do sono ninguém a arranca."""
        return (ator is not None and diretor is not None and hasattr(ator, "levar")
                and bool(getattr(diretor, "livre", False)) and not ator.andando)  # piscando, dá; ela já vem

    def comecar(self, x: float, y: float) -> str:
        self.x, self.y = x, y
        self.d.segurar(SEGURA_S)
        return "leva"

    def _dizer(self, chave: str, mono: float) -> str | None:
        """Cada comentário uma vez por passeio, e nunca um em cima do outro."""
        if chave in self._disse or mono - self._fala_em < FALA_S:
            return None
        self._disse[chave] = self._fala_em = mono
        return chave

    def _piso_do_mouse(self) -> str:
        """O piso em que o mouse está: o de chão mais perto abaixo do ponteiro (ela fica em pé nele)."""
        pisos = self.ator.geo.pisos
        abaixo = {p: y for p, y in pisos.items() if y >= self.y - 12}
        return min(abaixo, key=abaixo.__getitem__) if abaixo else max(pisos, key=pisos.__getitem__)

    def passo(self, x: float, y: float, mono: float) -> str | None:
        """De tempos em tempos com a mão segura."""
        if self._fala_em == -math.inf:
            self._fala_em = mono  # a do começo acabou de sair
        self.x, self.y = x, y
        self.d.segurar(SEGURA_S)
        a = self.ator
        piso = self._piso_do_mouse()
        if piso != a.posicao[1]:
            if self._piso_desde is None or self._piso_desde[0] != piso:
                self._piso_desde = piso, mono
            elif mono - self._piso_desde[1] >= OUTRO_PISO_S and not a.ocupado:
                pontos = {n: p for n, p in a.geo.pontos.items() if p[1] == piso and n in a.alcanca()}
                if pontos and a.ir(min(pontos, key=lambda n: abs(pontos[n][0] - x))):
                    self.andou = True
                    return self._dizer("leva-piso", mono)
            return None
        self._piso_desde = None
        longe = x - a.posicao[0]
        alvo = x - math.copysign(ATRAS, longe) if abs(longe) > ATRAS else a.posicao[0]
        lo, hi = a.geo.limites.get(piso, (-math.inf, math.inf))
        if a.levar(min(hi, max(lo, alvo))):
            self.andou = True
        if not lo - 60 <= x <= hi + 60 and not a.andando:
            return self._dizer("leva-parede", mono)
        if abs(longe) > PUXAO:
            return self._dizer("leva-puxa", mono)
        return None

    def soltar(self) -> str | None:
        """Soltou a mão: perto de um lugar, ela fica por lá; senão, agradece e volta para casa sozinha."""
        a, d = self.ator, self.d
        if a.andando:
            a.levar(a.posicao[0])  # para no fim do passo
        if not self.andou:
            return None
        x, piso = a.posicao
        melhor = None
        for nome, fala in LUGARES:
            ponto = d.pontos_rotina.get(nome)
            if nome not in d.rotinas or ponto not in a.geo.pontos or nome == "petala" and not d.dia:
                continue
            px, pp = a.geo.pontos[ponto]
            dist = abs(px - x)
            if pp == piso and dist <= PERTO and (melhor is None or dist < melhor[0] - 1):
                melhor = dist, nome, fala
        if melhor is not None and d.iniciar_rotina(melhor[1]):
            return melhor[2]
        d.voltar_depois()
        return "leva-solta"


__all__ = ["LUGARES", "Passeio"]

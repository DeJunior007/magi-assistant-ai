"""A geometria do "quarto" da Condessa: pisos, pontos, troca de piso, bordas dos pets e itens presos a pontos.

Sem Qt (só números). Quem anda e desenha no palco (``condessa_ator``, os elementos de ``condessa_pontos``,
o ``pikachu`` e as rotinas do ``diretor``) recebe uma ``Geometria`` na criação (o padrão é
``PALCO_PIXEL``, o palco antigo), em vez de ler constantes globais. O santuário é ``SANTUARIO`` (C2, a
partir das medidas da M1 em ``santuario_pontos``), com a escada (``TrocaEscada``, C4). Um cenário inteiro
pode trocar de piso por uma escada de degraus da arte (``TrocaDegraus``, I10b).

Coordenadas na **base 1920** do HUD (x dos pés, y do piso). ``Conversao`` leva um pixel da arte guardada
(u, v) à base e volta. ``Grade`` é a célula da arte onde os itens do cenário (fogueira, pilar) são colados.

``PALCO_PIXEL`` é calculada, na primeira leitura, com as mesmas fórmulas de sempre a partir de
``palco`` (que importa Qt); por isso o módulo em si continua sem Qt (``diretor`` usa só ``ROTINAS_PIXEL``).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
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
class TrocaDegraus:
    """(cenário inteiro, I10b) Troca de piso por uma escada de **degraus** desenhada na arte (Night City): ela
    (e a gata) sobe andando, degrau a degrau, em vez de escalar (a ``TrocaEscada`` do quarto) ou de passar
    escondida pela borda.

    - ``pe``/``topo``: onde ela fica no chão de baixo e no de cima, ao pé e no alto da escada (base 1920);
    - ``passos``: o (x, y) dos pés em cada degrau, de baixo para cima (base 1920; y = o topo do degrau).
      Ela anda do ``pe`` ao ``topo`` passando por eles: o x vai reto entre os degraus e o y sobe no começo
      de cada passo e assenta no degrau (``ponto``)."""

    pe: Ponto
    topo: Ponto
    passos: tuple[tuple[float, float], ...] = ()

    def trilha(self, pisos: Mapping[str, float], sobe: bool) -> tuple[tuple[float, float], ...]:
        """Os pontos (x, y) do caminho, do chão de onde sai ao chão aonde chega."""
        t = ((self.pe[0], pisos[self.pe[1]]), *self.passos, (self.topo[0], pisos[self.topo[1]]))
        return t if sobe else t[::-1]


#: (I10b) quanto de cada passo de um degrau ao outro é a subida do pé (o resto é o pé já assentado)
DEGRAU_SUBIDA = 0.55


def ponto_na_trilha(trilha: tuple[tuple[float, float], ...], f: float) -> tuple[float, float]:
    """(I10b) Onde os pés estão na fração ``f`` (0–1) do caminho de ``TrocaDegraus.trilha``: cada trecho entre
    dois degraus leva o mesmo tempo; o x anda reto e o y muda só no começo do trecho (``DEGRAU_SUBIDA``,
    suavizado), para o pé assentar no degrau em vez de deslizar pela diagonal."""
    n = len(trilha) - 1
    if n <= 0:
        return trilha[0]
    u = min(max(f, 0.0), 1.0) * n
    i = min(int(u), n - 1)
    t = u - i
    (x0, y0), (x1, y1) = trilha[i], trilha[i + 1]
    a = min(1.0, t / DEGRAU_SUBIDA)
    a = a * a * (3 - 2 * a)
    return x0 + (x1 - x0) * t, y0 + (y1 - y0) * a


@dataclass(frozen=True)
class Teletransporte:
    """(cenário inteiro, I1/I6) Troca de piso pelo teletransporte em areia (``glitch_areia``), só com a roupa
    do jogo do tema ativa (Pedro, 2026-12-05; D3 do ``santuario-cenario-inteiro``). Sem a roupa, a
    ``alternativa``: pela borda, como os pets (``TrocaBastidor`` no x da borda deles, sem conferir os cards,
    porque a borda do tema já é conferida pela T1). A ``rota`` é sempre a da alternativa: o ator decide, a
    cada ida, se teletransporta."""

    alternativa: TrocaBastidor | TrocaDegraus
    #: (I10b) a chance, a cada ida, de ela escolher a areia (com a roupa); 1 = sempre (o I6)
    chance: float = 1.0


@dataclass(frozen=True)
class Borda:
    """Por onde um pet entra e sai do quarto.

    - ``"bastidor"``: entra andando de ``x`` (escondido atrás de um card, no piso do alvo) e sai andando
      até ``x`` no piso em que está (o Pikachu: o card do rádio);
    - ``"dissolve"``: some e reaparece no próprio lugar (a gata);
    - ``"esquerda"``: sai andando até ``x`` (atrás dos painéis da esquerda) e entra andando de lá, num dos
      ``pisos`` (o santuário, D9, C5): para trocar de andar o pet nunca usa a escada, sai por aqui e entra
      por aqui no outro andar (``Geometria.rota_pet``);
    - ``"degraus"`` (I10b): troca de andar pela escada de degraus do cenário (``TrocaDegraus``, em
      ``Geometria.troca``), andando como ela; ``x`` fica ``None``.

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
      (``palco.BALAO``);
    - ``larguras`` (vagas, Q1): ocupante (``"ela"``, ``"gata"``, ``"pikachu"``) → {ponto: (esquerda, direita)},
      quanto o sprite opaco vai para cada lado do x dele na pose mais larga do ponto; ``"*"`` vale para os
      pontos sem entrada (e é a largura do pet parado fora dos pontos). Vazio = sem conferir vagas;
    - ``ocupados``: item fixo no chão → (x esquerdo, x direito, pisos): a faixa dele, onde nenhum pet para;
    - ``sobreposicoes_ok``: as exceções declaradas (ponto, ocupante, item), como ela digitando no quiosque;
      o par também pode ser ela e um pet, ``(ponto, "ela", pet)`` (o carinho: o pet não dá licença ali);
    - ``folga``: o vão mínimo entre dois ocupantes (e itens) no mesmo ponto (V4);
    - ``pets_pontos``: pet do jogo (``"lobo"``, ``"corvo"``, W4) → {ponto dela: (x, piso) dele}; sem a
      tabela, o pet usa a do Pikachu (``pontos_do_pet``);
    - ``gata_fica`` (condessa-rotinas, D8): o ponto cuja vaga a gata não larga logo que a Condessa volta para
      casa (``condessa_pontos.GATA_VOLTA_S``); ``None`` = nenhum."""

    pisos: Mapping[str, float]
    limites: Mapping[str, tuple[float, float]]
    pontos: Mapping[str, Ponto]
    casa: str
    rotinas: Mapping[str, str]
    gata_pontos: Mapping[str, Ponto]
    pikachu_pontos: Mapping[str, Ponto]
    troca: TrocaBastidor | TrocaEscada | Teletransporte
    bordas: Mapping[str, Borda]
    itens: Mapping[str, str]
    arte: Conversao
    grade: Grade
    nome: str = field(default="", compare=False)
    frentes: Mapping[str, Frente] = field(default_factory=dict)
    balao: tuple[float, float, float, float] | None = None
    balao_folga: float = 0.0
    larguras: Mapping[str, Mapping[str, tuple[float, float]]] = field(default_factory=dict)
    ocupados: Mapping[str, tuple[float, float, tuple[str, ...]]] = field(default_factory=dict)
    sobreposicoes_ok: frozenset[tuple[str, str, str]] = frozenset()
    folga: float = 0.0
    pets_pontos: Mapping[str, Mapping[str, Ponto]] = field(default_factory=dict)
    gata_fica: str | None = None
    #: (cenário inteiro) o tema de onde a geometria veio (``geometria_tema``); vazio = a do código. O ``nome``
    #: continua ``"santuario"`` num tema, para a vida dela não desligar por engano
    tema: str = field(default="", compare=False)
    #: (cenário inteiro) as vagas dos enfeites (``[[vaga]]`` do tema): nome → (x, y, w, h) na base 1920
    vagas: Mapping[str, tuple[float, float, float, float]] = field(default_factory=dict)
    #: (cenário inteiro) o que uma vaga diz além da caixa (a do líder: ``escala`` e ``virar``):
    #: nome → {chave: valor}
    vagas_opcoes: Mapping[str, Mapping[str, object]] = field(default_factory=dict, compare=False)
    #: (cenário inteiro) os poleiros do corvo (``[[geometria.poleiro]]``): (nome, grupo, x, y) em **px QHD**,
    #: como ``corvo_poleiros.Poleiro``; ``None`` = os medidos no quarto (``corvo_poleiros.POLEIROS``)
    poleiros: tuple[tuple[str, str, float, float], ...] | None = None
    #: (o ninho dela, ``santuario_ninho``) a geometria antes do ``com_ninho``; as duas são **iguais** para
    #: quem compara: o ninho não é outro cenário
    sem_ninho: Geometria | None = field(default=None, compare=False, repr=False)

    def __eq__(self, outra: object) -> bool:
        if not isinstance(outra, Geometria):
            return NotImplemented
        a, b = self.sem_ninho or self, outra.sem_ninho or outra
        return a is b or all(getattr(a, c.name) == getattr(b, c.name) for c in fields(Geometria) if c.compare)

    def com_ninho(self, x: float, piso: str, faixa: tuple[float, float] | None, ocupado: bool) -> Geometria:
        """A mesma geometria com o ponto ``"ninho"`` (a noite vai para lá), a vaga de cada pet fora dele e,
        com ``ocupado``, a ``faixa`` dele entre os itens do chão. ``faixa`` ``None``: só o lugar dela."""
        noite = self.rotinas.get("noite", self.casa)
        while any(p == piso and abs(x - px) < 0.5 for px, p in self.pontos.values()):
            x += 1.0   # dois pontos no mesmo x: ela não saberia em qual está
        dela = self.larguras.get("ela", {})
        esq, dir_ = dela.get("*", (0.0, 0.0))
        if faixa is not None:
            esq, dir_ = max(esq, x - faixa[0]), max(dir_, faixa[1] - x)
        ela = x - esq, x + dir_
        larguras = {**self.larguras, "ela": {**dela, "ninho": (esq, dir_)}} if self.larguras else {}
        ok = self.sobreposicoes_ok | {("ninho", "ela", n) for n, lo, hi in self.faixas_ocupadas(piso)
                                      if lo - self.folga < ela[1] and hi + self.folga > ela[0]}
        ocupados = dict(self.ocupados)
        if ocupado and faixa is not None:
            ocupados["ninho"] = (*faixa, (piso,))
            ok |= {("ninho", "ela", "ninho")}
        nova = replace(self, pontos={**self.pontos, "ninho": (x, piso)}, sem_ninho=self,
                       rotinas={**self.rotinas, "noite": "ninho"}, larguras=larguras, ocupados=ocupados,
                       sobreposicoes_ok=ok)
        parados: list[tuple[str, float, float]] = []

        def vaga(pet: str, tabela: Mapping[str, Ponto]) -> Mapping[str, Ponto]:
            if noite not in tabela:
                return tabela
            px, pp = tabela[noite]
            if pp == piso and pet in self.larguras:
                outros = [ela, *((lo, hi) for q, lo, hi in parados if {q, pet} & {"pikachu"} == set()
                                 or "gata" in (q, pet))]
                px = nova.vaga_livre(pet, px, pp, tuple(outros))
                parados.append((pet, *self.faixa(pet, px)))
            return {**tabela, "ninho": (px, pp)}

        return replace(nova, gata_pontos=vaga("gata", self.gata_pontos),
                       pikachu_pontos=vaga("pikachu", self.pikachu_pontos),
                       pets_pontos={p: vaga(p, t) for p, t in self.pets_pontos.items()})

    def __post_init__(self) -> None:
        for campo in ("pisos", "limites", "pontos", "rotinas", "gata_pontos", "pikachu_pontos", "bordas",
                      "itens", "frentes", "ocupados", "vagas"):
            object.__setattr__(self, campo, _congelar(getattr(self, campo)))
        object.__setattr__(self, "larguras",
                           _congelar({n: _congelar(v) for n, v in self.larguras.items()}))
        object.__setattr__(self, "sobreposicoes_ok", frozenset(self.sobreposicoes_ok))
        object.__setattr__(self, "pets_pontos",
                           _congelar({n: _congelar(v) for n, v in self.pets_pontos.items()}))
        object.__setattr__(self, "vagas_opcoes",
                           _congelar({n: _congelar(v) for n, v in self.vagas_opcoes.items()}))

    # -- leituras
    @property
    def do_tema(self) -> bool:
        """(cenário inteiro, D5) A geometria veio de um tema: rotina sem ponto sai do sorteio."""
        return bool(self.tema)

    @property
    def piso_casa(self) -> str:
        return self.pontos[self.casa][1]

    def pontos_do_pet(self, pet: str) -> Mapping[str, Ponto]:
        """Onde o pet ``pet`` fica em cada ponto dela (a tabela dele, ou a do Pikachu)."""
        return self.pets_pontos.get(pet) or self.pikachu_pontos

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
        t = self.troca_a_pe
        if isinstance(t, TrocaBastidor):
            return [(t.x, piso_de), (t.x, piso), alvo]
        if isinstance(t, TrocaDegraus):
            de, para = (t.pe, t.topo) if t.pe[1] == piso_de else (t.topo, t.pe)
            if de[1] != piso_de or para[1] != piso:
                raise ValueError(f"degraus não ligam {piso_de!r} a {piso!r}")
            return [de, para, alvo]
        pe, topo = self.pontos[t.pe], self.pontos[t.topo]
        de, para = (pe, topo) if pe[1] == piso_de else (topo, pe)
        if de[1] != piso_de or para[1] != piso:
            raise ValueError(f"escada não liga {piso_de!r} a {piso!r}")
        return [de, para, alvo]

    @property
    def troca_a_pe(self) -> object:
        """A troca de piso sem a areia: a do teletransporte é a alternativa dele."""
        t = self.troca
        return t.alternativa if isinstance(t, Teletransporte) else t

    @property
    def degraus(self) -> TrocaDegraus | None:
        """(I10b) A escada de degraus do cenário, se a troca (a pé) é por ela."""
        t = self.troca_a_pe
        return t if isinstance(t, TrocaDegraus) else None

    def rota_pet(self, pet: str, piso_de: str, alvo: Ponto) -> list[Ponto]:
        """Como ``rota``, para um pet: com a borda ``"esquerda"`` ele nunca usa a escada (D9): sai andando até
        a borda no piso em que está, passa (atrás dos painéis, sem aparecer) para a borda do outro piso e
        entra andando até ``alvo``. Nas outras bordas, a rota dela (no palco antigo, pelo bastidor)."""
        b = self.bordas.get(pet)
        x, piso = alvo
        if b is None or b.tipo != "esquerda" or piso == piso_de or b.x is None:
            return self.rota(piso_de, alvo)
        return [(b.x, piso_de), (b.x, piso), alvo]

    # -- vagas (Q1, Q3)
    def faixa(self, ocupante: str, x: float, ponto: str | None = None) -> tuple[float, float]:
        """A faixa x (base 1920) do sprite opaco de ``ocupante`` com o centro em ``x``: a largura do
        ``ponto`` (ou a ``"*"``); sem largura declarada, a faixa é o próprio x."""
        lg = self.larguras.get(ocupante, {})
        esq, dir_ = lg.get(ponto or "*", lg.get("*", (0.0, 0.0)))
        return x - esq, x + dir_

    def conflita(self, pet: str, x: float, piso: str, ponto: str) -> bool:
        """(condessa-rotinas, R12) O ``pet`` parado em (``x``, ``piso``) fica em cima dela no ``ponto``: as
        faixas se sobrepõem de verdade (a ``folga`` é só para escolher a vaga; por poucos px ninguém levanta).
        Sempre falso sem ``larguras`` (o palco antigo) e nas exceções declaradas ``(ponto, "ela", pet)``."""
        if pet not in self.larguras or ponto not in self.pontos:
            return False
        if (ponto, "ela", pet) in self.sobreposicoes_ok:
            return False
        x_dela, piso_dela = self.pontos[ponto]
        if piso != piso_dela:
            return False
        a0, a1 = self.faixa("ela", x_dela, ponto)
        b0, b1 = self.faixa(pet, x)
        return max(b0 - a1, a0 - b1) < -1e-6

    def faixas_ocupadas(self, piso: str) -> list[tuple[str, float, float]]:
        """Os itens fixos do ``piso``: (nome, x esquerdo, x direito)."""
        return [(n, lo, hi) for n, (lo, hi, ps) in self.ocupados.items() if piso in ps]

    def vaga_livre(self, ocupante: str, x: float, piso: str,
                   outros: tuple[tuple[float, float], ...] = ()) -> float:
        """O x mais perto de ``x`` onde ``ocupante`` (um pet) para sem ficar em cima de um item do ``piso``
        nem dos ``outros`` (faixas de quem já está parado ali), com ``folga``: se ``x`` cai numa faixa, a
        borda livre mais próxima dela (dentro dos limites do piso). Sem larguras, ``x`` mesmo."""
        if ocupante not in self.larguras:
            return x
        esq, dir_ = self.larguras[ocupante].get("*", (0.0, 0.0))
        f = self.folga
        proibido = sorted((lo - f - dir_, hi + f + esq)
                          for lo, hi in [(lo, hi) for _, lo, hi in self.faixas_ocupadas(piso)] + list(outros))
        juntos: list[list[float]] = []
        for lo, hi in proibido:
            if juntos and lo <= juntos[-1][1]:
                juntos[-1][1] = max(juntos[-1][1], hi)
            else:
                juntos.append([lo, hi])
        lim_lo, lim_hi = self.limites.get(piso, (float("-inf"), float("inf")))
        for lo, hi in juntos:
            if lo < x < hi:
                bordas = [v for v in (lo, hi) if lim_lo <= v <= lim_hi]
                return min(bordas, key=lambda v: abs(v - x)) if bordas else x
        return x

    def _erros_vagas(self) -> list[str]:
        """Q1: em cada ponto, ela, a gata, o Pikachu e os itens do piso não se sobrepõem (nem ficam a menos
        de ``folga``), fora das exceções declaradas."""
        erros: list[str] = []
        if not self.larguras:
            return erros
        for ponto, (x, piso) in self.pontos.items():
            quem = [("ela", *self.faixa("ela", x, ponto), piso)]
            for pet, tabela in (("gata", self.gata_pontos), ("pikachu", self.pikachu_pontos),
                                *self.pets_pontos.items()):
                if pet in self.larguras and ponto in tabela:
                    px, pp = tabela[ponto]
                    quem.append((pet, *self.faixa(pet, px, ponto), pp))
            itens = [(n, lo, hi, p) for n, (lo, hi, ps) in self.ocupados.items() for p in ps]
            for i, (n1, a0, a1, p1) in enumerate(quem):
                for n2, b0, b1, p2 in quem[i + 1:] + itens:
                    if p1 != p2 or (ponto, n1, n2) in self.sobreposicoes_ok:
                        continue
                    if {n1, n2} & {"pikachu"} and {n1, n2} & set(self.pets_pontos):
                        continue   # o Pikachu (emulador) e os pets do jogo não ficam no palco juntos
                    vao = max(b0 - a1, a0 - b1)
                    if vao < self.folga - 1e-6:
                        erros.append(f"vaga {ponto}: {n1} × {n2} (vão {vao:.1f} < folga {self.folga:.1f})")
        pets = {"gata", "pikachu", *self.pets_pontos} & set(self.larguras)
        for ok in self.sobreposicoes_ok:
            item_ou_pet = ok[2] in self.ocupados or (ok[1] == "ela" and ok[2] in pets)
            if ok[0] not in self.pontos or not item_ou_pet:
                erros.append(f"sobreposição ok {ok}: ponto, item ou pet")
        for n, (lo, hi, ps) in self.ocupados.items():
            if lo >= hi or any(p not in self.pisos for p in ps):
                erros.append(f"ocupado {n}: faixa {lo:.1f}..{hi:.1f} ou pisos {ps}")
        return erros

    def validar(self) -> list[str]:
        """Problemas da geometria (vazia = ok): pisos, limites e pontos que não batem, e as vagas (Q1)."""
        erros = self._erros_vagas()
        if self.casa not in self.pontos:
            erros.append(f"casa {self.casa!r} não é ponto")
        tabelas = [(t, getattr(self, t)) for t in ("pontos", "gata_pontos", "pikachu_pontos")]
        tabelas += [(f"pets_pontos[{pet}]", tab) for pet, tab in self.pets_pontos.items()]
        for tabela, valores in tabelas:
            for nome, (x, piso) in valores.items():
                if piso not in self.pisos or piso not in self.limites:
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
        if self.gata_fica is not None and self.gata_fica not in self.gata_pontos:
            erros.append(f"gata_fica: ponto {self.gata_fica!r}")
        t = self.troca
        if isinstance(t, TrocaEscada):
            pe, topo = self.pontos.get(t.pe), self.pontos.get(t.topo)
            if pe is None or topo is None:
                erros.append(f"escada: pontos {t.pe!r}/{t.topo!r}")
            elif pe[1] == topo[1]:
                erros.append(f"escada: pé e topo no mesmo piso {pe[1]!r}")
            if t.frente and t.frente not in self.pisos:
                erros.append(f"escada: frente do piso {t.frente!r}")
        if isinstance(t, Teletransporte) and isinstance(t.alternativa, TrocaBastidor) and len(self.pisos) > 1:
            lo = min(v[0] for v in self.limites.values())
            if t.alternativa.x > lo:
                erros.append(f"teletransporte: a borda {t.alternativa.x:.1f} dentro do limite {lo:.1f}")
        d = self.degraus
        if d is not None:
            if d.pe[1] not in self.pisos or d.topo[1] not in self.pisos or d.pe[1] == d.topo[1]:
                erros.append(f"degraus: pé {d.pe[1]!r} e topo {d.topo[1]!r}")
            elif not all(self.pisos[d.topo[1]] <= y <= self.pisos[d.pe[1]] for _x, y in d.passos):
                erros.append("degraus: um degrau fora dos pisos")
            elif any(b[1] > a[1] for a, b in zip(d.passos, d.passos[1:], strict=False)):
                erros.append("degraus: os degraus não sobem")
        for pet, b in self.bordas.items():
            if b.tipo == "degraus" and d is None:
                erros.append(f"borda {pet}: degraus sem a troca pelos degraus")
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
        bordas={"pikachu": Borda("bastidor", bastidor, "rádio"), "gata": Borda("dissolve"),
                "lobo": Borda("bastidor", bastidor, "rádio"), "corvo": Borda("bastidor", bastidor, "rádio")},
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
    fx, fy = sp.FRENTE_PADRAO_XY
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
                "gata": Borda("esquerda", esq, "painéis", ("baixo", "cima")),
                # (W4, D7) o lobo só no andar de baixo; o corvo nos dois
                "lobo": Borda("esquerda", esq, "painéis", ("baixo",)),
                "corvo": Borda("esquerda", esq, "painéis", ("baixo", "cima"))},
        itens={"braseiro": "braseiro"},  # o fogo do braseiro (C3), preso ao ponto dela
        # as camadas do santuário estão em px QHD; a célula da arte é ~5,33 px QHD = 4 na base
        arte=Conversao(0.0, 0.0, sp.BASE_K),
        grade=Grade(0.0, 0.0, sp.QHD[0] / 480 * sp.BASE_K),
        frentes={"cima": Frente("santuario/frente-cima.png", b(fx), b(fy), sp.BASE_K)},
        balao=(b(sp.BALAO_AREA[0]), b(sp.BALAO_AREA[1]), b(sp.BALAO_AREA[2]), b(sp.BALAO_AREA[3])),
        balao_folga=b(sp.BALAO_FOLGA),
        larguras={n: {p: (b(e), b(d)) for p, (e, d) in v.items()} for n, v in LARGURAS_SANTUARIO.items()},
        ocupados={n: (b(lo), b(hi), ps) for n, (lo, hi, ps) in OCUPADOS_SANTUARIO.items()},
        sobreposicoes_ok=SOBREPOSICOES_OK_SANTUARIO,
        folga=b(FOLGA_VAGAS),
        pets_pontos={pet: {n: ponto(v) for n, v in tab.items()} for pet, tab in PETS_SANTUARIO.items()},
        gata_fica="teclado",
    )


#: rotina do diretor → ponto, no santuário (D4, D5). ``onigiri`` em casa; ``petala`` na varanda de cima
ROTINAS_SANTUARIO: Mapping[str, str] = MappingProxyType(
    {"pc": "terminal", "parapeito": "carinho", "petala": "varanda", "onigiri": "casa",
     "cha": "braseiro", "noite": "braseiro"})

#: ajustes da C2 às medidas da M1 (px QHD), vistos nas prévias (``hud/tools/santuario_condessa_check.py``):
#: no parapeito em x 930 os braços dela caíam no vaso do poste; em 1010 caem no corrimão de madeira (D5);
#: (vagas, 2026-11-29) em 1000, com as mãos ainda no corrimão e 8 px longe da bacia do braseiro
#: (C4) o pé e o topo da escada: onde ela fica em pé antes/depois da escada, tirados da folha ``escada``
#: (``meta.magi``: ``dc`` = +30, de costas 30 px à direita do centro da escada; ``dt`` = −22, em pé lá em
#: cima 22 px à esquerda dele) com k = 1 no QHD: assim o centro da escada da folha cai em ``ESCADA_X``
#: (2026-12-31, Pedro: "meio nada, ela parada de costas; devia ser outra coisa") o ``carinho`` tomou o lugar
#: do ``parapeito`` no quarto padrão: ela se agacha à direita da gata e faz carinho nela (``carinho.DX`` px
#: do sprite entre as duas). O ``parapeito`` (debruçada de lado) fica para o tema que põe o seu
#: (``geometria_tema``)
AJUSTES_SANTUARIO: Mapping[str, tuple[float, str]] = MappingProxyType({
    "parapeito": (1000, "baixo"), "carinho": (1560, "baixo"), "escada-pe": (sp.ESCADA_X + 30, "baixo"),
    "escada-topo": (sp.ESCADA_X - 22, "cima")})
#: (C4) subindo, ela sai de trás do vaso grande da direita (px QHD) antes de parar, se interrompida
ESCADA_SAIDA_X = 1720
#: (vagas, V2) a gata do parapeito voltou para ``GATA_PONTOS`` (à esquerda dela, 890): nada a ajustar
#: no ``carinho`` ela fica embaixo da mão da Condessa (``condessa_pontos.Gata`` acerta o px pela escala)
AJUSTES_GATA_SANTUARIO: Mapping[str, tuple[float, str]] = MappingProxyType({"carinho": (1485, "baixo")})

#: o braseiro: (ponto dela, ponto da gata ao lado), x em px QHD e piso.
#: Decidido (Pedro, 2026-11-27): andar de baixo, perto da casa (lá em cima ela sumia atrás do guarda-corpo).
#: (C3) ela senta à direita do fogo, olhando para ele, onde a folha ``fogueira`` põe o fogo; a gata depois.
BRASEIRO_SANTUARIO: tuple[tuple[float, str], tuple[float, str]] = (sp.PONTOS["braseiro"],
                                                                   sp.GATA_PONTOS["braseiro"])

#: onde o Pikachu fica (px QHD) quando ela está em cada ponto: do outro lado da gata. (C5) no topo da escada
#: (ela em 1890, a gata em 1760), à esquerda da gata. (vagas, V1–V3) na casa entre o braseiro e ela; no
#: parapeito à direita do braseiro; no pé da escada antes do quiosque (entre ele e a escada não cabem dois).
#: Na casa 1315 (não 1330) e no terminal 1450: deitado ele vai 57 px à direita e precisa dos 8 px de folga
PIKACHU_SANTUARIO: Mapping[str, tuple[float, str]] = MappingProxyType({
    "casa": (1315, "baixo"), "terminal": (1450, "baixo"), "teclado": (1430, "baixo"),
    "parapeito": (1290, "baixo"), "carinho": (1315, "baixo"), "escada-pe": (1560, "baixo"),
    "escada-topo": (1630, "cima"), "varanda": (1380, "cima"),
    "braseiro": (1000, "baixo")})  # (C3) do outro lado do fogo: à direita ficam ela e a gata

#: (vagas, Q1) quanto o sprite opaco vai para a esquerda e para a direita do x de cada um (px QHD), na pose
#: mais larga do ponto (ela: a postura parada, sem os gestos de passagem; os pets: as poses paradas, pois
#: deitam e dormem em qualquer ponto); ``"*"`` nos outros pontos (e para o pet parado fora deles). Medido nas folhas por
#: ``hud/tools/santuario_condessa_check.py --vagas`` (ela: as rotinas do ponto e o idle; a gata sentada,
#: deitada e dormindo; o Pikachu nas quatro poses paradas)
LARGURAS_SANTUARIO: Mapping[str, Mapping[str, tuple[float, float]]] = MappingProxyType({
    "ela": {"*": (66, 66), "parapeito": (55, 87), "terminal": (77, 68), "braseiro": (91, 88),
            "carinho": (76, 98),  # agachada, com a mão na gata
            "teclado": (92, 118)},  # medido na folha ``pcsentada`` (sentada, teclar e espreguicar)
    "gata": {"*": (38, 35)},  # dormindo (sentada: 31/28)
    "pikachu": {"*": (30, 57)},  # deitado (em pé: 30/40)
    # (W4) os pets do Witcher, folhas provisórias dos protótipos: o lobo andando (deitado: 30/60), o corvo
    "lobo": {"*": (30, 77)},
    "corvo": {"*": (16, 28)},
})
#: (W4) onde os pets do Witcher ficam (px QHD) quando ela está em cada ponto. O lobo só embaixo (D7): com
#: ela lá em cima, ele deita no pé da escada (antes do quiosque). O corvo fica do lado esquerdo do braseiro
#: (pousado perto do fogo) e sobe com ela, longe da gata; no parapeito (ela entre a gata e o braseiro) ele espera
#: lá em cima. Nunca no palco junto com o Pikachu
PETS_SANTUARIO: Mapping[str, Mapping[str, tuple[float, str]]] = MappingProxyType({
    "lobo": {"casa": (1270, "baixo"), "terminal": (1430, "baixo"), "teclado": (1410, "baixo"),
             "parapeito": (1290, "baixo"), "carinho": (1270, "baixo"), "escada-pe": (1530, "baixo"),
             "escada-topo": (1530, "baixo"), "varanda": (1530, "baixo"),
             "braseiro": (990, "baixo")},
    "corvo": {"casa": (1050, "baixo"), "terminal": (1050, "baixo"), "teclado": (1050, "baixo"),
              "parapeito": (990, "cima"), "carinho": (1050, "baixo"), "escada-pe": (1050, "baixo"),
              "escada-topo": (1500, "cima"), "varanda": (990, "cima"),
              "braseiro": (910, "baixo")},
})
#: (vagas, Q1) os itens fixos no chão (px QHD): x esquerdo, x direito e pisos. Nenhum pet para ali
OCUPADOS_SANTUARIO: Mapping[str, tuple[float, float, tuple[str, ...]]] = MappingProxyType({
    "braseiro": (sp.BRASEIRO_XY[0], sp.BRASEIRO_XY[0] + sp.BRASEIRO_TAM[0], ("baixo",)),
    "quiosque": (sp.QUIOSQUE[0], sp.QUIOSQUE[0] + sp.QUIOSQUE[2], ("baixo",)),
    "escada": (sp.ESCADA_TRILHOS[0][0], sp.ESCADA_TRILHOS[1][1], ("baixo", "cima")),
})
#: (vagas) as sobreposições de propósito: ela digitando no quiosque (e agachada ao lado dele: a ponta do
#: cabelo), com a mão na gata, sentada junto do braseiro, na escada
SOBREPOSICOES_OK_SANTUARIO = frozenset({
    ("terminal", "ela", "quiosque"), ("teclado", "ela", "quiosque"), ("carinho", "ela", "quiosque"),
    ("carinho", "ela", "gata"),
    ("braseiro", "ela", "braseiro"),
    ("escada-pe", "ela", "escada"), ("escada-topo", "ela", "escada")})
#: (V4) o vão mínimo entre dois ocupantes do mesmo ponto (px QHD)
FOLGA_VAGAS = 8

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
__all__ = ["BORDA_PETS_X", "BRASEIRO_SANTUARIO", "FOLGA_VAGAS", "LARGURAS_SANTUARIO", "OCUPADOS_SANTUARIO",
           "SOBREPOSICOES_OK_SANTUARIO", "CASA_PIXEL", "PIKACHU_SANTUARIO", "ROTINAS_PIXEL", "ROTINAS_SANTUARIO",
           "SANTUARIO", "DEGRAU_SUBIDA", "Borda", "Conversao", "Frente", "Geometria", "Grade", "Ponto",
           "Teletransporte", "TrocaBastidor", "TrocaDegraus", "TrocaEscada", "balao_rect", "ponto_na_trilha"]

"""Os pets reagem aos enfeites do jogo aberto (quarto vivo 2). Sem Qt: a tabela, a regra e as mãos nos pets.

A tela chama ``Reacoes.passo`` a cada ``scene_tick``, com os enfeites e os elementos do palco. Cada pet nota
**uma vez** cada enfeite que chegou: levanta, vai até perto (se há caminho), olha, senta, deita ou dorme, e
volta. Entre uma reação e outra ele descansa (``DESCANSO_S``); com tudo já visto, só muito de vez em quando
(``DE_NOVO_S``) ele procura outra vez um de que gosta. O que faz com cada um está em ``ENFEITES``:

- ``olhar``: senta perto; ``deitar``: senta e deita; ``calor``: deita e dorme (lareira, lampião, vela);
- ``brincar``: encosta a pata e o enfeite se mexe (a ``tag``), uma ou duas vezes;
- ``susto``: como o ``olhar``, e quando a ``tag`` toca ele leva um susto leve, se afasta e volta.

Só o que está no chão e encostado nele é tocado. O pet não troca de andar por um enfeite, não passa pelo
braseiro nem por ela, e a escada fica livre. Quem manda continua a ser o cérebro de cada pet: um pedido de
licença, ela noutro lugar ou a saída dele soltam a reação na hora. Aqui só se usam os desenhos que ele já tem.

Contrato com ``santuario_enfeites.Enfeite`` (tudo opcional): ``tocar(tag, mono) -> bool`` e ``ocupado_por``.
As contas são em px QHD; os pets andam na base 1920.
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass

from . import corvo_poleiros as po

log = logging.getLogger(__name__)

K = 4 / 3                       # px QHD por unidade da base 1920
OLHA_S = 0.4                    # de quanto em quanto tempo a regra pensa (não acorda a tela para isso)
NOTA_S = (3.0, 9.0)             # do enfeite chegar até um pet notar
VENCE_S = 600.0                 # um enfeite que está ali há tudo isso já não é novidade
DESCANSO_S = (70.0, 200.0)      # entre duas reações do mesmo pet
DE_NOVO_S = (600.0, 1500.0)     # com tudo visto: procura de novo um de que gosta
ATENCAO_S = (1.2, 2.6)          # nota: ergue a cabeça antes de ir
FICA_S = {"olhar": (18.0, 40.0), "susto": (25.0, 50.0), "brincar": (20.0, 40.0), "deitar": (60.0, 150.0),
          "calor": (150.0, 400.0)}
POSES = {"deitar": "deitado", "calor": "dormindo"}   # onde acaba; os outros ficam sentados
GOSTA = ("calor", "deitar", "brincar")   # o que ele procura de novo, muito depois
ACOMODA_S = 8.0                 # sentado olhando, antes de deitar
TOCA_S = (3.0, 7.0)             # sentado perto, até encostar a pata
SUSTO_S = (6.0, 12.0)           # afastado, até voltar
SUSTO_MAX_S = 600.0             # o mesmo enfeite não assusta o mesmo pet de novo antes disto
RECUA = 90.0                    # (px QHD) quanto se afasta no susto
FOLGA = 6.0                     # entre ele e o enfeite
ENCOSTA = 45.0                  # até aqui a pata alcança
SEM_NADA_S = 3.0                # nada ao alcance: de quanto em quanto tempo olha de novo
PERTO = 150.0                   # até aqui ele está "perto": olha de onde está, se não há vaga melhor
ANDA_MIN = 30.0                 # menos que isto não vale levantar
ANDANDO_MAX_S = 40.0            # não chegou nesse tempo: desiste
ESCADA_X = 1850.0


@dataclass(frozen=True)
class Gesto:
    tipo: str = "olhar"
    tag: str | None = None


ENFEITES: dict[str, Gesto] = {
    # narrativa
    "maquina-de-escrever": Gesto("susto", "datilografa"), "gramofone": Gesto("deitar"),
    "diario-e-pena": Gesto("brincar", "escreve"), "livros": Gesto("deitar"),
    # witcher
    "gwent": Gesto(), "trofeu-grifo": Gesto("susto", "balanca"), "quadro-de-avisos": Gesto(),
    "lugar-de-poder": Gesto("susto", "sinal"),
    # rdr2
    "sela": Gesto("deitar"), "wanted": Gesto(), "varal-de-roupas": Gesto("susto", "rajada"),
    "bisao-branco": Gesto("susto", "cabeca"),
    # fazenda
    "galinha": Gesto("susto", "ajeita"), "espantalho": Gesto(), "canteiro": Gesto("deitar"),
    "regador-e-horta": Gesto(),
    # sobrevivencia
    "lampiao": Gesto("calor"), "barraca": Gesto("deitar"), "mochila": Gesto("deitar"),
    "machado": Gesto("susto", "treme"),
    # aventura
    "bau": Gesto("susto", "tampa"), "bussola-e-corda": Gesto("brincar", "norte"), "idolo": Gesto(),
    "mapa-do-tesouro": Gesto(),
    # sonserina
    "lareira-de-flu": Gesto("calor"), "demiguise": Gesto("susto", "some"), "ampulheta": Gesto(),
    "janela-do-lago": Gesto("deitar"),
    # lego
    "gonk": Gesto("susto", "anda"), "torre": Gesto("brincar", "encaixa"),
    "pote-de-pecas": Gesto("brincar", "carrinho"), "estandarte": Gesto(),
    # rpg
    "dado-de-vinte": Gesto("brincar", "vinte"), "grimorio": Gesto(), "espada-e-escudo": Gesto(),
    "mapa-do-reino": Gesto(),
    # jrpg
    "pintinho-e-cachecol": Gesto("brincar", "pulo"), "cristal-de-save": Gesto("calor"),
    "bau-azul": Gesto("susto", "mexe"), "pocoes": Gesto(),
    # cartas
    "vela-e-caveira": Gesto("calor"), "mesa-de-cartas": Gesto("deitar"), "carta-coringa": Gesto(),
    "mapa-de-caminhos": Gesto(),
}
#: (pet, enfeite) → o que muda para ele; o corvo só olha (de um poleiro)
DO_PET: dict[tuple[str, str], Gesto] = {
    ("lobo", "bisao-branco"): Gesto("deitar"),
    ("lobo", "lugar-de-poder"): Gesto("deitar"),
    ("lobo", "trofeu-grifo"): Gesto(),
    ("pikachu", "galinha"): Gesto(),
    ("pikachu", "bau-azul"): Gesto("brincar", "mexe"),
}


def gesto(pet: str, e) -> Gesto:
    """O que o ``pet`` faz com o enfeite. Fora da tabela: o que tem luz esquenta; o resto, ele olha."""
    nome = e.d.nome
    g = DO_PET.get((pet, nome)) or ENFEITES.get(nome)
    if g is None:
        g = Gesto("calor") if getattr(e.d, "luz", None) else Gesto()
    return Gesto() if pet == "corvo" and g.tipo != "susto" else g


def piso_da_vaga(vaga: str) -> str | None:
    if vaga.startswith(("chao", "varal")):
        return "baixo"
    return "cima" if vaga.startswith(("corrimao", "teto")) else None


Faixa = tuple[float, float]


def cruza(a: Faixa, b: Faixa) -> bool:
    return a[0] < b[1] and a[1] > b[0]


def caminho_livre(x: float, para: float, corpo: Faixa, barreiras: list[Faixa]) -> bool:
    """Andando de ``x`` a ``para`` o corpo não passa por nenhuma barreira (a que já o toca,
    se ele está saindo dela, não conta)."""
    faixa = min(x, para) - corpo[0], max(x, para) + corpo[1]
    aqui = x - corpo[0], x + corpo[1]
    return not any(cruza(faixa, b) and not (cruza(aqui, b) and abs(para - sum(b) / 2) > abs(x - sum(b) / 2))
                   for b in barreiras)


def vao(x: float, corpo: Faixa, caixa: Faixa) -> float:
    """Quanto falta entre o pet em ``x`` e o enfeite (0 = encostado ou na frente dele)."""
    return max(0.0, caixa[0] - (x + corpo[1]), (x - corpo[0]) - caixa[1])


def vaga(x: float, corpo: Faixa, caixa: Faixa, limites: Faixa, ocupadas: list[Faixa],
         barreiras: list[Faixa]) -> float | None:
    """Onde ele para perto do enfeite: à direita dele primeiro (parado, o pet olha para a esquerda), senão à
    esquerda; empurrado por quem já está ali, sem sair de ``PERTO``. ``None``: não há lugar ou caminho."""
    e, d = corpo
    for lado in (1, -1):
        alvo = caixa[1] + FOLGA + e if lado > 0 else caixa[0] - FOLGA - d
        for _ in range(len(ocupadas) + 1):
            batem = [o for o in ocupadas if cruza((alvo - e, alvo + d), o)]
            if not batem:
                break
            alvo = max(o[1] for o in batem) + e + 0.5 if lado > 0 else min(o[0] for o in batem) - d - 0.5
        if (limites[0] <= alvo <= limites[1] and alvo + d <= ESCADA_X and vao(alvo, corpo, caixa) <= PERTO
                and not any(cruza((alvo - e, alvo + d), o) for o in ocupadas)
                and caminho_livre(x, alvo, corpo, barreiras)):
            return alvo
    return None


# ---------------------------------------------------------------- as mãos: o que a regra pede a cada pet


class Mao:
    """Um pet de chão visto pela regra: onde está, se está livre, andar, mudar de pose, levar um susto."""

    ORDEM = ("em-pe", "sentado", "deitado", "dormindo")

    def __init__(self, pet) -> None:
        self.pet, self.nome = pet, pet.NOME
        self._quer_x: float | None = None
        self._quer: str | None = None

    @property
    def x(self) -> float:
        return self.pet.x * K

    @property
    def piso(self) -> str:
        return self.pet.piso

    @property
    def corpo(self) -> Faixa:
        a, b = self.pet.geo.faixa(self.nome, 0.0)
        return -a * K, b * K

    def lugar_dela(self):
        return self.pet.ator.lugar

    def _barreiras(self) -> list[Faixa]:
        geo = self.pet.geo
        fogo = [(lo, hi) for n, lo, hi in geo.faixas_ocupadas(self.piso) if n == "braseiro"]
        x, piso = self.pet.ator.posicao
        if piso == self.piso:
            fogo.append(geo.faixa("ela", x, self.pet.ator.lugar))
        return [(a * K, b * K) for a, b in fogo]

    def vaga(self, caixa: Faixa, outros: list[Faixa]) -> float | None:
        geo = self.pet.geo
        barreiras = self._barreiras()
        ocupadas = [(lo * K, hi * K) for _, lo, hi in geo.faixas_ocupadas(self.piso)] + barreiras + outros
        lim = geo.limites[self.piso]
        return vaga(self.x, self.corpo, caixa, (lim[0] * K, lim[1] * K), ocupadas, barreiras)

    def pode_ir(self, x: float, outros: list[Faixa]) -> bool:
        """Dá para andar até ``x`` e parar ali."""
        geo, (e, d) = self.pet.geo, self.corpo
        lim, barreiras = geo.limites[self.piso], self._barreiras()
        ocupadas = [(lo * K, hi * K) for _, lo, hi in geo.faixas_ocupadas(self.piso)] + barreiras + outros
        return (lim[0] * K <= x <= lim[1] * K and x + d <= ESCADA_X
                and not any(cruza((x - e, x + d), o) for o in ocupadas)
                and caminho_livre(self.x, x, self.corpo, barreiras))

    # -- os pets no molde do Pikachu (ele e o lobo)
    @property
    def pose(self) -> str:
        return self.pet.pose

    def solto(self) -> bool:
        """O cérebro do pet precisa dele (licença, saída, fora de cena): a regra larga."""
        p = self.pet
        espiando = self.nome == "pikachu" and not p._chegou_cb   # noutro andar, ainda a caminho dela
        return not p.visivel or p._saindo or p._lic_ponto is not None or espiando

    def parado(self) -> bool:
        p = self.pet
        return self._quer_x is None and not p._rota and not p.player.ocupado() and p._tiro is None

    def ir(self, x: float, mono: float) -> None:
        self._quer_x, self._quer = x / K, None

    def por(self, pose: str, mono: float) -> None:
        self._quer = pose

    def passo(self, mono: float) -> None:
        """Anda um passo do que foi pedido: levanta ou deita uma pose por vez."""
        p, ms = self.pet, mono * 1000.0
        if p._rota or p.player.ocupado() or p._tiro is not None:
            return
        if self._quer_x is not None:
            if p._levantar(mono, ms):
                x, self._quer_x = self._quer_x, None
                p._andar([(x, p.piso)], ms)
        elif self._quer is not None:
            i, j = self.ORDEM.index(p.pose), self.ORDEM.index(self._quer)
            if i == j:
                self._quer = None
            else:
                p._para(self.ORDEM[i + (1 if j > i else -1)], ms)

    def segurar(self, mono: float) -> None:
        """Enquanto a reação dura, ele não muda de pose sozinho nem volta para perto dela."""
        self.pet._prox = max(self.pet._prox, mono + 6.0)
        self.pet._ponto_desde = max(self.pet._ponto_desde, mono - 1.0)

    def soltar(self, mono: float) -> None:
        self._quer_x = self._quer = None

    def susto(self, mono: float) -> bool:
        if not self.parado() or self.pose == "dormindo":
            return False
        if self.nome == "pikachu":
            self.pet._one_shot("pk:faisca", mono * 1000.0)
        else:
            self.por("em-pe", mono)   # o lobo só se põe de pé
        return True

    def brincar(self, mono: float) -> None:
        if self.nome == "pikachu" and self.parado():
            self.pet._one_shot("pk:pulo", mono * 1000.0)

    def casa(self) -> float | None:
        alvo = self.pet._alvo()
        return alvo[0] * K if alvo[1] == self.piso else None


class MaoGata(Mao):
    @property
    def pose(self) -> str:
        nome = self.pet.estado.split(":")[-1]
        return "em-pe" if nome == "em-pe-l" else nome

    def solto(self) -> bool:
        p = self.pet
        return p.parada() is None or p._lic_ponto is not None

    def parado(self) -> bool:
        p = self.pet
        return (p._alvo_x is None and p._andar_ate is None and not p.player.ocupado()
                and p.estado not in ("gato:em-pe", "gato:em-pe-l"))

    def ir(self, x: float, mono: float) -> None:
        self._quer = None
        self.pet._andar_ate = x / K
        self.pet._ir("gato:em-pe-l", pressa=True)

    def passo(self, mono: float) -> None:
        if self._quer is not None and self.parado():
            quer, self._quer = self._quer, None
            if self.pose != quer:
                self.pet._ir(f"gato:{quer}")

    def segurar(self, mono: float) -> None:
        if self.parado():             # de pé, é o cérebro dela que a senta
            self.pet._prox = max(self.pet._prox, mono + 6.0)
        self.pet._longe_desde = None

    def soltar(self, mono: float) -> None:
        self._quer = None

    def susto(self, mono: float) -> bool:
        """Arrepia e chia; sem esse desenho (é de uma folha à parte), só se afasta."""
        if not self.parado() or self.pose != "sentado":
            return False
        self.pet.desconfiar()
        return True

    def brincar(self, mono: float) -> None:
        """Não há desenho de patada: sentada, encosta nele."""

    def casa(self) -> float | None:
        gp, lugar = self.pet.geo.gata_pontos, self.pet.ator.lugar
        if lugar not in gp or gp[lugar][1] != self.piso:
            return None
        return self.pet._livre(gp[lugar])[0] * K


class MaoCorvo(Mao):
    """O corvo dos poleiros: voa para o mais perto do enfeite e olha; no susto, voa para outro."""

    @property
    def piso(self) -> str:
        p = self.pet._poleiros.get(self.pet._onde)
        return "cima" if p is not None and p.grupo == "corrimao" else "baixo"

    @property
    def pose(self) -> str:
        return "sentado"

    def solto(self) -> bool:
        p = self.pet
        return not p.visivel or p._saindo or p._lic_ponto is not None or p._onde not in p._poleiros

    def parado(self) -> bool:
        return self.pet._voo is None and not self.pet._rota and not self.pet.player.ocupado()

    def vaga(self, caixa: Faixa, outros: list[Faixa]) -> float | None:
        p = self.pet
        aqui = p._poleiros[p._onde]
        livres = [q for q in p._poleiros.values() if q.grupo == aqui.grupo and p._livre_dela(q, None)
                  and not po.coberto(q, p.enfeites) and vao(q.x, self.corpo, caixa) <= PERTO
                  and (q is aqui or not p._passa_por_ela(q.nome) and abs(q.ponto[0] - p.x) >= p._perto)]
        return min(livres, key=lambda q: (vao(q.x, self.corpo, caixa), q.x < caixa[0])).x if livres else None

    def pode_ir(self, x: float, outros: list[Faixa]) -> bool:
        return False                  # (o recuo e a volta são do cérebro dele)

    def ir(self, x: float, mono: float) -> None:
        p = self.pet
        grupo = p._poleiros[p._onde].grupo
        alvo = next(q for q in p._poleiros.values() if q.grupo == grupo and q.x == x)
        p._andar([p._alvo_em(alvo)], mono * 1000.0)

    def por(self, pose: str, mono: float) -> None:
        if "cv:olhar" in self.pet.folha.tags and self.parado():
            self.pet._one_shot("cv:olhar", mono * 1000.0)

    def passo(self, mono: float) -> None:
        pass

    def segurar(self, mono: float) -> None:
        self.pet._troca_em = max(self.pet._troca_em, mono + 6.0)

    def susto(self, mono: float) -> bool:
        if not self.parado():
            return False
        self.pet._andar([self.pet._escolher(None)], mono * 1000.0)
        return True

    def casa(self) -> float | None:
        return None


def mao(pet) -> Mao | None:
    """A mão do pet; ``None`` para o que não é pet (ou o corvo sem poleiros)."""
    nome = getattr(pet, "NOME", None)
    if nome == "corvo":
        return MaoCorvo(pet) if getattr(pet, "_poleiros", None) else None
    tipo = {"gata": MaoGata, "lobo": Mao, "pikachu": Mao}.get(nome)
    return None if tipo is None else tipo(pet)


# ---------------------------------------------------------------- a regra


class _Reacao:
    def __init__(self, e, g: Gesto, mono: float, ate: float, lugar) -> None:
        self.e, self.g, self.lugar = e, g, lugar
        self.fase, self.ate = "nota", ate    # nota → vai → fica (→ recua → susto → vai) → volta → chega
        self.longe: float | None = None      # (susto) para onde se afasta
        self.desde = mono
        self.acomoda = self.toca = math.inf
        self.toques = 0


class _Pet:
    def __init__(self, m) -> None:
        self.m = m
        self.vistos: set[int] = set()
        self.livre_em = 0.0
        self.sustos: dict[str, float] = {}
        self.r: _Reacao | None = None


def _tocando(e) -> str | None:
    """A tag que o enfeite toca agora (``None``: parado, ou não dá para saber)."""
    vez = getattr(e, "_vez", None)
    return vez[0] if vez else None


class Reacoes:
    """A regra. ``passo(mono, enfeites, elementos)`` a cada ``scene_tick``; ``mao`` faz a ponte."""

    def __init__(self, rng: random.Random | None = None, mao=mao) -> None:
        self.rng, self._mao = rng or random.Random(), mao
        self.pets: dict[int, _Pet] = {}
        self._chegou: dict[int, tuple[object, float, float]] = {}   # id → (enfeite, quando, quando notar)
        self._pensa = -math.inf

    def passo(self, mono: float, enfeites, elementos) -> None:
        if 0 <= mono - self._pensa < OLHA_S or (not enfeites and not self._chegou and not self.pets):
            return
        self._pensa = mono
        self._ver_pets(elementos)
        self._ver_enfeites(mono, enfeites)
        for p in self.pets.values():
            if p.r is not None:
                self._seguir(p, mono)
            elif enfeites and mono >= p.livre_em and p.m.parado() and not p.m.solto():
                self._notar(p, mono)
        if not enfeites and not any(p.r for p in self.pets.values()):
            self.pets.clear()         # jogo fechado e todos de volta: nada a fazer até o próximo

    # -- quem está no quarto
    def _ver_pets(self, elementos) -> None:
        agora = {id(e): e for e in elementos if getattr(e, "NOME", None)}
        for i in [i for i in self.pets if i not in agora]:
            self._largar(self.pets.pop(i), 0.0)
        for i, e in agora.items():
            if i not in self.pets and (m := self._mao(e)) is not None:
                self.pets[i] = _Pet(m)

    def _ver_enfeites(self, mono: float, enfeites) -> None:
        agora = {id(e) for e in enfeites}
        if agora == self._chegou.keys():
            return
        self._chegou = {i: v for i, v in self._chegou.items() if i in agora}
        for e in enfeites:
            if id(e) not in self._chegou:
                self._chegou[id(e)] = (e, mono, mono + self.rng.uniform(*NOTA_S))
        for p in self.pets.values():
            p.vistos &= agora
            corvo = getattr(p.m, "pet", None)
            if hasattr(corvo, "enfeites"):   # ele não pousa em cima de um enfeite
                corvo.enfeites = tuple(c for e in enfeites if (c := self._caixa(e, mono)) is not None)

    def _presente(self, e) -> bool:
        return id(e) in self._chegou

    @staticmethod
    def _caixa(e, mono: float) -> tuple[float, float, float, float] | None:
        c = e.caixa(mono)
        return None if c is None else (c.x(), c.y(), c.x() + c.width(), c.y() + c.height())

    def _dono(self, e) -> str | None:
        """Quem está com o enfeite: ``"ela"``, ``"pet"`` ou ninguém."""
        if any(p.r is not None and p.r.e is e for p in self.pets.values()):
            return "pet"
        return getattr(e, "ocupado_por", None)

    @staticmethod
    def _ocupar(e, quem: str | None) -> None:
        if hasattr(e, "ocupado_por") and e.ocupado_por in (None, "pet"):
            e.ocupado_por = quem

    def _outros(self, p: _Pet) -> list[Faixa]:
        out = []
        for q in self.pets.values():
            parada = getattr(getattr(q.m, "pet", None), "parada", lambda: None)()
            if q is not p and parada is not None and parada[1] == p.m.piso:
                e, d = q.m.corpo
                out.append((parada[0] * K - e, parada[0] * K + d))
        return out

    # -- a reação
    def _notar(self, p: _Pet, mono: float) -> None:
        if p.m.pose == "dormindo":
            return
        novos = [(e, q) for i, (e, chegou, q) in self._chegou.items()
                 if i not in p.vistos and mono - chegou < VENCE_S]
        cands = [e for e, q in novos if mono >= q] if novos else [
            e for e, _, _ in self._chegou.values() if gesto(p.m.nome, e).tipo in GOSTA]
        perto = []
        for e in cands:
            c = self._caixa(e, mono)
            if c is None or piso_da_vaga(e.d.vaga) != p.m.piso or self._dono(e) is not None:
                continue
            caixa, alvo = (c[0], c[2]), None
            alvo = p.m.vaga(caixa, self._outros(p))
            if alvo is not None or vao(p.m.x, p.m.corpo, caixa) <= PERTO:
                perto.append((vao(p.m.x, p.m.corpo, caixa), len(perto), e))
        if not perto:                 # nada ao alcance agora: ela pode sair da frente depois
            p.livre_em = mono + SEM_NADA_S
            return
        e = min(perto)[2]
        p.vistos.add(id(e))
        p.r = _Reacao(e, gesto(p.m.nome, e), mono, mono + self.rng.uniform(*ATENCAO_S), p.m.lugar_dela())
        self._ocupar(e, "pet")
        p.m.segurar(mono)
        if p.m.pose == "deitado":
            p.m.por("sentado", mono)  # ergue a cabeça
        log.info("enfeites: %s notou %s (%s)", p.m.nome, e.d.nome, p.r.g.tipo)

    def _largar(self, p: _Pet, mono: float) -> None:
        r, p.r = p.r, None
        if r is None:
            return
        self._ocupar(r.e, None)
        p.m.soltar(mono)
        novidade = any(i not in p.vistos for i in self._chegou)
        p.livre_em = mono + self.rng.uniform(*(DESCANSO_S if novidade else DE_NOVO_S))

    def _seguir(self, p: _Pet, mono: float) -> None:
        r, m = p.r, p.m
        lugar = m.lugar_dela()
        if m.solto() or (lugar is not None and r.lugar is not None and lugar != r.lugar):
            self._largar(p, mono)     # ela precisa do lugar, ou foi para outro: o cérebro dele decide
            return
        m.segurar(mono)
        m.passo(mono)
        dela = getattr(r.e, "ocupado_por", None) == "ela"
        if r.fase not in ("volta", "chega") and (dela or not self._presente(r.e)):
            self._ocupar(r.e, None)
            r.fase, r.ate = "volta", mono + self.rng.uniform(2.0, 5.0)   # sumiu (ou é dela): olha e volta
            return
        if r.fase in ("vai", "chega"):
            if m.parado():
                if r.fase == "vai":
                    self._chegar(p, mono)
                else:
                    self._largar(p, mono)
            elif mono - r.desde > ANDANDO_MAX_S:
                self._largar(p, mono)
            return
        if r.fase == "recua":
            if m.parado():            # acabou de se arrepiar: sai de perto
                r.fase = "susto"
                if m.pode_ir(r.longe, self._outros(p)):
                    m.ir(r.longe, mono)
            return
        if r.fase == "fica" and self._ficar(p, mono):
            return
        if mono < r.ate or not m.parado():
            return
        if r.fase in ("nota", "susto"):
            self._ir(p, mono)
        elif r.fase == "fica":
            r.fase, r.ate = "volta", mono
        else:
            casa = m.casa()
            if casa is not None and abs(casa - m.x) >= ANDA_MIN and m.pose != "dormindo" and m.pode_ir(
                    casa, self._outros(p)):
                m.ir(casa, mono)      # solta quando ele parar
                r.fase, r.desde = "chega", mono
            else:
                self._largar(p, mono)

    def _ir(self, p: _Pet, mono: float) -> None:
        r, m = p.r, p.m
        c = self._caixa(r.e, mono)
        alvo = None if c is None else m.vaga((c[0], c[2]), self._outros(p))
        r.fase, r.desde = "vai", mono
        if alvo is not None and abs(alvo - m.x) >= ANDA_MIN:
            m.ir(alvo, mono)

    def _chegar(self, p: _Pet, mono: float) -> None:
        r, c = p.r, self._caixa(p.r.e, mono)
        p.m.por("sentado", mono)
        if c is None or not self._alcanca(p.m, r.e, c):
            self._ocupar(r.e, None)   # só olha: o enfeite segue a vida dele (e pode assustar)
        r.fase, r.ate = "fica", mono + self.rng.uniform(*FICA_S[r.g.tipo])
        r.acomoda = mono + ACOMODA_S if r.g.tipo in POSES else math.inf
        r.toca = mono + self.rng.uniform(*TOCA_S) if r.g.tag else math.inf

    @staticmethod
    def _alcanca(m, e, c) -> bool:
        return (m.nome != "corvo" and e.d.vaga.startswith("chao")
                and vao(m.x, m.corpo, (c[0], c[2])) <= ENCOSTA)

    def _ficar(self, p: _Pet, mono: float) -> bool:
        """Perto dele: deita, encosta a pata, leva o susto. ``True``: mudou de fase."""
        r, m = p.r, p.m
        if mono >= r.acomoda and m.parado():
            r.acomoda = math.inf
            m.por(POSES[r.g.tipo], mono)
        c = self._caixa(r.e, mono)
        if c is None or not m.parado():
            return False
        if mono >= r.toca:            # só o que está no chão, ao alcance da pata
            r.toca = math.inf
            tocar = getattr(r.e, "tocar", None)
            if tocar is not None and self._alcanca(m, r.e, c) and tocar(r.g.tag, mono):
                r.toques += 1
                if r.g.tipo == "brincar":
                    m.brincar(mono)
                    if r.toques < 2:
                        r.toca = mono + 2 * self.rng.uniform(*TOCA_S)
        if r.g.tipo == "susto" and _tocando(r.e) == r.g.tag:
            return self._assustar(p, mono, c)
        return False

    def _assustar(self, p: _Pet, mono: float, c) -> bool:
        r, m = p.r, p.m
        nome = r.e.d.nome
        if mono - p.sustos.get(nome, -math.inf) < SUSTO_MAX_S or not m.susto(mono):
            return False
        p.sustos[nome] = mono
        r.longe = m.x + math.copysign(RECUA, m.x - (c[0] + c[2]) / 2)
        r.fase, r.ate = "recua", mono + self.rng.uniform(*SUSTO_S)
        return True


__all__ = ["DO_PET", "ENFEITES", "Gesto", "Mao", "MaoCorvo", "MaoGata", "Reacoes", "caminho_livre", "gesto",
           "mao", "piso_da_vaga", "vaga", "vao"]

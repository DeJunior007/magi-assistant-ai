"""Ela e os enfeites do gênero (quarto-vivo, T9a): de onde ela alcança cada um, o que ela faz com ele e como
eles chegam pela mão dela. Sem Qt; relógio e sorteio entram de fora.

**Quem chama:** o ``santuario_enfeites.Gerente`` (dono dos enfeites) põe um ``Convivio`` no ``diretor`` dela
(``Diretor.enfeites``) e anda a ``Chegada``; o diretor sorteia o uso como qualquer ação (``rotinas_vida``).

**Onde ela fica** (``PONTO_DA_VAGA``): sempre num ponto que a geometria já tem, à **direita** do enfeite e sem
ficar em cima dele: a arte dela só vira e só estende a mão para a esquerda. O que não tem um ponto assim
(o corrimão da direita, o pano, a pedra depois da escada, o céu) entra sozinho e ela não usa; um ponto novo na
geometria com o nome daqui basta para ligar.

**O que ela faz** (``USOS``): o ``jeito`` (só poses que existem) e as ``tags`` do enfeite que respondem:

- ``olhar``: vira para ele e fica olhando, e ele toca a tag;
- ``mao``: estende a mão (o mesmo gesto da chegada) e ele responde;
- ``sentar``: senta junto do braseiro, virada para ele (o gramofone do outro lado do fogo).

``pose``: uma pose que ainda não existe. Quando a folha chegar com o loop ``<pose>`` e as transições
``<pose>-entrar`` (do idle) e ``<pose>-sair`` (para o idle), e o ator anunciar ``<pose>`` em
``rotinas_disponiveis``, ela passa a valer no lugar do ``jeito``, sem mudar nada aqui.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

# ---------------------------------------------------------------- a tabela

#: vaga → o ponto (``Geometria.pontos``) de onde ela alcança. ``varanda-dir`` ainda não existe na geometria
PONTO_DA_VAGA: Mapping[str, str] = {
    "corrimao-esq": "varanda", "teto": "varanda", "chao-meio": "teclado", "chao-esq": "braseiro",
    "varal": "casa", "corrimao-dir": "varanda-dir", "pano": "varanda-dir",
}

#: a mão erguida para a esquerda: o gesto com que o enfeite chega e com que ela mexe nele (o 1º que existir)
GESTOS_MAO = ("expr2:piscadinha", "acenar")
MAO_S = 0.35          # do começo do gesto até a mão estar no alto
ESPERA_TAG_S = 3.0    # o enfeite ainda tocando outra coisa: ela espera isto e desiste

USO_DESCANSO_S = 12 * 60.0   # o mesmo enfeite
ENTRE_USOS_S = 4 * 60.0      # dois usos quaisquer


@dataclass(frozen=True)
class Uso:
    tags: tuple[str, ...] = ()      # as do enfeite, em ordem de preferência; vazio = ele só é olhado
    jeito: str = "olhar"            # olhar | mao | sentar
    vezes: tuple[int, int] = (1, 1)
    depois: str | None = None       # a expressão dela no fim (pulada se a folha não tiver)
    pose: str | None = None         # a pose que ainda vai chegar (ver o módulo)


PENSA, RI, SUSTO, PALMAS, ORGULHO = ("expr2:pensando", "expr2:rindo", "expr2:surpresa", "happy", "orgulhosa")

USOS: Mapping[str, Uso] = {
    # narrativa
    "livros": Uso(("pagina",), vezes=(2, 3), depois=PENSA),
    "maquina-de-escrever": Uso(("datilografa",), vezes=(2, 4), depois=ORGULHO, pose="enfeite:datilografar"),
    "diario-e-pena": Uso(("escreve",), vezes=(2, 3), depois=PENSA),
    "gramofone": Uso(("notas",), "sentar", (3, 5)),
    # witcher
    "gwent": Uso(("reflexo",), depois=PENSA),
    "trofeu-grifo": Uso(("balanca",), "mao", depois=ORGULHO),
    "quadro-de-avisos": Uso(("vento",), depois=PENSA),
    "lugar-de-poder": Uso(("sinal",), "mao", (1, 2), PALMAS),
    # rdr2
    "sela": Uso(("reflexo",)),
    "wanted": Uso(("vento",), depois=SUSTO),
    "varal-de-roupas": Uso(("rajada",), "mao"),
    "bisao-branco": Uso(("cabeca",), "mao", depois=PALMAS),
    # fazenda
    "regador-e-horta": Uso(("reflexo",)),
    "galinha": Uso(("olha", "ajeita"), "mao", depois=RI),
    "espantalho": Uso(("vento",), "mao", depois=RI),
    "canteiro": Uso(("cresce",), "mao", depois=PALMAS),
    # sobrevivencia
    "mochila": Uso(("reflexo",), depois=PENSA),
    "lampiao": Uso(),
    "machado": Uso(("treme", "reflexo"), depois=SUSTO),
    "barraca": Uso(("vento",), vezes=(1, 2)),
    # aventura
    "bussola-e-corda": Uso(("norte",), depois=PENSA),
    "mapa-do-tesouro": Uso(("vento",), depois=PENSA),
    "idolo": Uso(("reflexo",), depois=SUSTO),
    "bau": Uso(("ouro", "tampa"), "mao", (2, 2), SUSTO),
    # sonserina
    "ampulheta": Uso(depois=PENSA),
    "janela-do-lago": Uso(),
    "demiguise": Uso(("some", "cabeca"), depois=SUSTO),
    "lareira-de-flu": Uso(),
    # lego
    "pote-de-pecas": Uso(("carrinho", "reflexo"), "mao", depois=PALMAS),
    "estandarte": Uso(("vento",), depois=ORGULHO),
    "torre": Uso(("encaixa",), "mao", depois=ORGULHO),
    "gonk": Uso(("anda",), "mao", depois=RI),
    # rpg
    "grimorio": Uso(("onda",), "mao", (1, 2)),
    "mapa-do-reino": Uso(("vento",), depois=PENSA),
    "dado-de-vinte": Uso(("vinte",), "mao", depois="pulinho"),
    "espada-e-escudo": Uso(("reflexo",), depois=ORGULHO),
    # jrpg
    "pintinho-e-cachecol": Uso(("pulo",), "mao", depois=PALMAS),
    "pocoes": Uso(),
    "cristal-de-save": Uso(("brilho",), "mao", depois=PALMAS),
    "bau-azul": Uso(("mexe", "reflexo"), "mao", depois=SUSTO),
    # cartas
    "vela-e-caveira": Uso(("olhos",), depois=SUSTO),
    "mapa-de-caminhos": Uso(("vento",), depois=PENSA),
    "carta-coringa": Uso(("reflexo",), "mao"),
    "mesa-de-cartas": Uso(("reflexo",), depois=PENSA),
}


def uso_de(nome: str, vezes: Iterable[str] = ()) -> Uso:
    """O uso do enfeite ``nome``; um que a tabela não conhece é olhado e toca as tags do ``enfeites.toml``."""
    return USOS.get(nome) or Uso(tuple(vezes))


# ---------------------------------------------------------------- os passos (``rotinas_vida``)


def gesto_da_mao(disponiveis) -> str:
    return next((g for g in GESTOS_MAO if _tem(g, disponiveis)), GESTOS_MAO[-1])


def _tem(tag: str, disponiveis) -> bool:
    return not tag.startswith("expr2:") or "expr2" in disponiveis


@dataclass(frozen=True)
class Candidato:
    """Um enfeite que ela pode usar agora; ``passos(c)``: a ação inteira, da ida à volta."""

    nome: str
    ponto: str
    uso: Uso
    convivio: Convivio = field(repr=False, compare=False)
    alvo: object = field(repr=False, compare=False)

    def passos(self, c) -> list:
        e, cv, u, rng = self.alvo, self.convivio, self.uso, c.rng
        tags = [t for t in u.tags if t in e.p.folha.tags]
        seq = [tags[i % len(tags)] for i in range(rng.randint(*u.vezes))] if tags else []
        toca = [("faz", lambda agora, t=t: cv.tocar(e, t, agora), "fim", ESPERA_TAG_S) for t in seq]
        out = [("ir", self.ponto), ("bloco", "casa"), ("faz", lambda agora: cv.pegar(e, agora), "casa", 0.0)]
        if u.pose and u.pose in c.disponiveis:
            out += [("t", u.pose + "-entrar", u.pose)]
            for t in toca or [None]:
                out += [("ficar", (2.0, 5.0), [])] + ([t] if t else [])
            out += [("ficar", (2.0, 4.0), []), ("marca", "fim"), ("t", u.pose + "-sair", "idle")]
        elif u.jeito == "sentar" and "fogueira" in c.disponiveis:
            out += [("t", "virar", "idle-virada"), ("t", "fogueira:sentar", "fogueira:sentada"),
                    ("ficar", (2.0, 4.0), [])]
            for t in toca:
                out += [t, ("ficar", (5.0, 12.0), [])]
            out += [("marca", "fim"), ("t", "fogueira:levantar", "idle-virada"), ("ficar", (0.8, 1.6), []),
                    ("t", "desvirar", "idle")]
        elif u.jeito == "mao":
            g = gesto_da_mao(c.disponiveis)
            for t in toca or [None]:
                out += ([t] if t else []) + [("t", g, "idle"), ("ficar", (0.6, 1.5), [])]
            out += [("marca", "fim")]
        else:
            out += [("t", "virar", "idle-virada"), ("ficar", (1.5, 3.0), [])]
            for t in toca:
                out += [t, ("ficar", (2.5, 4.5), [])]
            out += [("ficar", (1.0, 2.5), []), ("marca", "fim"), ("t", "desvirar", "idle")]
        out += [("bloco", "casa")]   # o enfeite saiu no meio: sem comentário, ela volta
        if u.depois and _tem(u.depois, c.disponiveis):
            out += [("t", u.depois, "idle"), ("ficar", (0.5, 1.5), [])]
        return out + [("marca", "casa"), ("faz", lambda agora: cv.largar(), None, 0.0), ("ir", c.casa)]


# ---------------------------------------------------------------- o uso: quem está livre, o descanso


class Convivio:
    """Os enfeites à vista, na visão dela. ``vivos()``: os ``santuario_enfeites.Enfeite`` de agora."""

    def __init__(self, vivos: Callable[[], Iterable] = tuple) -> None:
        self.vivos = vivos
        self.em_uso = None
        self._usado: dict[str, float] = {}
        self._ultimo = -math.inf

    def candidatos(self, agora: float, alcanca) -> tuple[Candidato, ...]:
        if agora - self._ultimo < ENTRE_USOS_S:
            return ()
        out = []
        for e in self.vivos():
            nome, ponto = e.d.nome, PONTO_DA_VAGA.get(e.d.vaga)
            if ponto is None or ponto not in alcanca or not e.no_lugar(agora) or e.ocupado_por is not None:
                continue
            if agora - self._usado.get(nome, -math.inf) >= USO_DESCANSO_S:
                out.append(Candidato(nome, ponto, uso_de(nome, (v.tag for v in e.d.vezes)), self, e))
        return tuple(out)

    def pegar(self, e, agora: float) -> bool:
        """Ela chegou: o enfeite é dela até ``largar`` (falso: saiu, ou um pet chegou antes)."""
        if not e.no_lugar(agora) or e.ocupado_por is not None:
            return False
        e.ocupado_por, self.em_uso = "ela", e
        self._usado[e.d.nome] = self._ultimo = agora
        return True

    def tocar(self, e, tag: str, agora: float) -> bool | None:
        """``None``: espere (ele ainda toca outra coisa)."""
        if not e.no_lugar(agora):
            return False
        return True if e.tocar(tag, agora) else None

    def largar(self) -> bool:
        if self.em_uso is not None and self.em_uso.ocupado_por == "ela":
            self.em_uso.ocupado_por = None
        self.em_uso = None
        return True

    def saiu(self, agora: float) -> bool:
        """O enfeite que ela está usando foi embora (o jogo fechou): a ação acaba no próximo repouso."""
        return self.em_uso is not None and not self.em_uso.no_lugar(agora)


# ---------------------------------------------------------------- a chegada pela mão dela

TETO_S = 45.0       # do pedido até o último: passou disto, o que falta entra sozinho
PRIMEIRO_S = 12.0   # e se nem o primeiro chegou até aqui, entram todos


def ordem(itens: list[tuple[object, str]], pontos: Mapping[str, tuple[float, str]], x: float, piso: str,
          escada: float) -> list[tuple[object, str]]:
    """(item, ponto) na ordem da volta dela: primeiro o andar em que está. Tendo de trocar de andar, começa
    pelo mais longe da escada e acaba junto dela; senão, pelo mais perto. No outro, do lado da escada."""
    dois = len({pontos[p][1] for _, p in itens}) > 1

    def chave(ip):
        px, pp = pontos[ip[1]]
        if pp != piso:
            return 1, abs(px - escada)
        return 0, -abs(px - escada) if dois else abs(px - x)

    return sorted(itens, key=chave)


class Chegada:
    """Os enfeites que esperam a mão dela. ``passo`` devolve os que entram agora, como ``[(item, atraso)]``.

    ``dela``: o ``Diretor`` (``pode_receber``, ``receber``, ``recebendo``). Se ela não pode, se a ida foi
    cortada (fala, aviso, expressão) ou se passou do teto, o que falta entra sozinho, como sempre foi."""

    def __init__(self, itens: list[tuple[object, str]], mono: float) -> None:
        self.falta = list(itens)      # (item, vaga)
        self.t0 = mono
        self._chamados: list = []
        self._primeiro = False

    def comecar(self, dela) -> bool:
        """Pede a ela. ``False``: ela não pode, ou não alcança nenhum."""
        if dela is None or not dela.pode_receber():
            return False
        ao_alcance = [(i, PONTO_DA_VAGA.get(v)) for i, v in self.falta]
        ao_alcance = [(i, p) for i, p in ao_alcance if p is not None and dela.alcanca_ponto(p)]
        if not ao_alcance:
            return False
        fila = dela.na_ordem(ao_alcance)
        dela.receber([(p, lambda agora, i=i: self._chamar(i, agora)) for i, p in fila])
        dela_ = {id(i) for i, _ in fila}
        self._chamados += [(i, 0.0) for i, _ in self.falta if id(i) not in dela_]   # os que ela não alcança
        self._tirar(self._chamados)
        return True

    def _tirar(self, itens) -> None:
        fora = {id(i) for i, _ in itens}
        self.falta = [f for f in self.falta if id(f[0]) not in fora]

    def _chamar(self, item, agora: float) -> bool:
        """(o passo ``faz`` dela, com o gesto logo depois) ``False``: ele já entrou sozinho."""
        if not any(f[0] is item for f in self.falta):
            return False
        self._chamados.append((item, MAO_S))
        self._primeiro = True
        self._tirar([(item, 0.0)])
        return True

    def passo(self, mono: float, dela) -> list[tuple[object, float | None]]:
        """``None`` no atraso: entra na fila de sempre (um depois do outro)."""
        out, self._chamados = self._chamados, []
        out = [(i, a or None) for i, a in out]
        espera = mono - self.t0
        if self.falta and (dela is None or not dela.recebendo or espera >= TETO_S
                           or not self._primeiro and espera >= PRIMEIRO_S):
            out += [(i, None) for i, _ in self.falta]
            self.falta = []
        return out

    @property
    def acabou(self) -> bool:
        return not self.falta and not self._chamados


def passos_da_chegada(fila: list[tuple[str, Callable]], casa: str, gesto: str) -> list:
    """A volta dela: em cada ponto, a mão sobe e o enfeite aparece."""
    out: list = []
    for ponto, chamar in fila:
        out += [("ir", ponto), ("faz", chamar, "fim", 0.0), ("t", gesto, "idle"), ("ficar", (0.2, 0.5), [])]
    return out + [("marca", "fim"), ("ir", casa)]


__all__ = ["Candidato", "Chegada", "Convivio", "GESTOS_MAO", "PONTO_DA_VAGA", "USOS", "Uso", "gesto_da_mao",
           "ordem", "passos_da_chegada", "uso_de"]

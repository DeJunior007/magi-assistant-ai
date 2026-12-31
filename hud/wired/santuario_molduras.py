"""Molduras por tema (SDD ``santuario-pecas``, design §12.7): a geometria das bordas e a fita de LED. Sem Qt.

O tema ``night-city`` (a cobertura de vidro) traz molduras de **metal escovado com fita de LED** em cima,
embaixo e à esquerda, e de **vidro fino com borda neon** à direita (Spotify e rádio). A arte é desenhada fora
do repo a partir desta tabela (``MOLDURAS``): a tabela é a fonte da verdade das caixas, e a arte só pinta por
cima dela.

- ``molduras(tema)``: as molduras do tema (vazio nos temas sem tabela, como a ``base``).
- ``bordas(tema, escala)``: os quatro lados de cada moldura, em px (QHD com ``escala = 1``; ``escala =
  largura / 2560`` para outra tela). É o gancho da **quarta parede**: a borda de ``cima`` é onde ela pode
  pisar e sentar, a de ``baixo`` é onde pode se pendurar, e as dos lados são onde pode se encostar. A
  brincadeira dela ainda não existe; só a geometria.
- ``cores(tema)``: as cores do texto, das barras e dos gráficos do tema (§12.8), para
  ``santuario_layout.definir_cores``; ``None`` nos temas sem tabela.
- ``vivo(tema)``: o **detalhe vivo** do tema (``Vivo``), ou ``None``: os canais próprios dele (a cara e os
  bracinhos do celular) e quando eles piscam e dão o raio. Nos temas com ele, o pulso da fita dá lugar à
  piscada e ao raio, e (``com_jogo``) eles andam também com jogo aberto.
- ``Fita``: o estado da fita de LED na tela (o **pulso** leve, o **ligar** com o "tcham" e o
  **desligar**). Quem pinta é a ``TelaSantuario``: a camada ``molduras-led`` do tema por cima das molduras.
  No ligar e no desligar a luz toda segue a sequência (``nivel_base``) e repintam os retângulos dela
  (``faixas``). No **pulso** só o canal da fita do metal muda (``canais``: um risco de 4 px QHD em cima de
  cada moldura, todo sobre o metal opaco), um degrau a cada ``PULSO_S``; o neon do vidro, o gato e o livro
  ficam no nível cheio. Como embaixo do canal só há a moldura, a tela o repinta pelo caminho curto (moldura +
  fita). Com jogo aberto (ou com ``[hud] graficos_animados = false``) o pulso para no nível cheio e não
  repinta nada.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace

LADOS = ("cima", "baixo", "esq", "dir")
#: o que ela pode fazer em cada lado (a brincadeira vem depois)
USO = {"cima": "apoiar", "baixo": "pendurar", "esq": "encostar", "dir": "encostar"}
METAL, VIDRO = "metal", "vidro"
CAPA, CELULAR = "capa", "celular"  # o tema do celular de capa laranja: a capa (no lugar do metal) e o celular


@dataclass(frozen=True)
class Moldura:
    """Uma moldura: a caixa por fora (px QHD; ``x1``/``y1`` exclusivos), o material, a espessura da borda
    (px QHD) e se a fita de LED corre na borda de cima."""

    nome: str
    x0: int
    y0: int
    x1: int
    y1: int
    material: str
    espessura: int
    fita: bool = False
    faixa: bool = False  # de ponta a ponta da tela, rente à beira de baixo (o rodapé): só a borda de cima

    @property
    def canal(self) -> tuple[int, int, int, int] | None:
        """O risco aceso da fita (px QHD, ``x1``/``y1`` exclusivos): as duas linhas de luz, em cima do metal
        opaco
        da borda de cima. ``None`` sem fita."""
        if not self.fita:
            return None
        margem = 4 if self.faixa else self.espessura
        return self.x0 + margem - 2, self.y0 + 2, self.x1 - margem + 2, self.y0 + 6

    @property
    def miolo(self) -> tuple[int, int, int, int]:
        """A caixa por dentro da borda (onde ficam os textos)."""
        e = self.espessura
        if self.faixa:
            return self.x0, self.y0 + e, self.x1, self.y1
        return self.x0 + e, self.y0 + e, self.x1 - e, self.y1 - e


@dataclass(frozen=True)
class Borda:
    """Um lado de uma moldura: o retângulo da borda (``x0, y0, x1, y1``, exclusivos), o material e o que ela
    pode
    fazer ali (``uso``). ``linha`` é a reta em que ela se apoia: o topo da borda de cima, a base da de baixo,
    a face de fora dos lados."""

    moldura: str
    lado: str
    x0: float
    y0: float
    x1: float
    y1: float
    material: str

    @property
    def uso(self) -> str:
        return USO[self.lado]

    @property
    def linha(self) -> float:
        return {"cima": self.y0, "baixo": self.y1, "esq": self.x0, "dir": self.x1}[self.lado]


_M, _V = 10, 6  # espessura do metal e do vidro (px QHD): "soft otimizado", as bordas finas
#: as caixas por fora: as mesmas medidas do HUD de hoje (nada encolhe), dentro do recorte das molduras de hoje
#: (o cenário da cobertura foi feito para elas) e com o brilho da fita sem passar para as aberturas
NIGHT_CITY: tuple[Moldura, ...] = (
    Moldura("cabecalho", 12, 6, 924, 148, METAL, _M, True),
    Moldura("centro", 938, 6, 1612, 148, METAL, _M, True),
    Moldura("clima", 1626, 6, 2030, 148, METAL, _M, True),
    Moldura("relogio", 2044, 6, 2548, 148, METAL, _M, True),
    Moldura("magi", 16, 188, 742, 278, METAL, _M, True),
    Moldura("melchior", 16, 284, 742, 422, METAL, _M),
    Moldura("balthasar", 16, 432, 742, 576, METAL, _M),
    Moldura("casper", 16, 584, 742, 728, METAL, _M),
    Moldura("atividade", 16, 750, 742, 1000, METAL, _M, True),
    Moldura("rede", 16, 1030, 742, 1316, METAL, _M, True),
    Moldura("historico", 762, 1030, 1598, 1332, METAL, _M, True),
    Moldura("spec", 1624, 1030, 2162, 1346, METAL, _M, True),
    Moldura("rodape", 0, 1386, 2560, 1440, METAL, _M, True, faixa=True),
    Moldura("player", 2092, 206, 2532, 560, VIDRO, _V),
    Moldura("radio", 2104, 600, 2536, 912, VIDRO, _V),
)
_CAPA, _CELULAR = 10, 8  # espessura da capa e da borda do celular (px QHD)
#: o celular de capa laranja (Pedro, 2026-12-09: o tema dos jogos de monstrinho, paleta A, a cara no topo
#: do NOW PLAYING): as mesmas caixas do night-city, sem a fita no topo (a luz é só a da cara, dos bracinhos e
#: o fio da tela); o player e a rádio são o celular
CAPA_LARANJA: tuple[Moldura, ...] = tuple(
    replace(m, fita=False, material=CELULAR if m.material == VIDRO else CAPA,
            espessura=_CELULAR if m.material == VIDRO else _CAPA)
    for m in NIGHT_CITY
)
#: tema → as molduras dele (os temas que não estão aqui ficam sem geometria)
MOLDURAS: dict[str, tuple[Moldura, ...]] = {"night-city": NIGHT_CITY, "capa-laranja": CAPA_LARANJA}


def molduras(tema: str | None) -> tuple[Moldura, ...]:
    return MOLDURAS.get(tema or "", ())


def bordas(tema: str | None, escala: float = 1.0) -> tuple[Borda, ...]:
    """Os lados de todas as molduras do tema, em px QHD vezes ``escala``. O rodapé encosta na beira de baixo
    da
    tela: ele só tem a borda de cima."""
    out = []
    for m in molduras(tema):
        e = m.espessura
        lados = {
            "cima": (m.x0, m.y0, m.x1, m.y0 + e),
            "baixo": (m.x0, m.y1 - e, m.x1, m.y1),
            "esq": (m.x0, m.y0, m.x0 + e, m.y1),
            "dir": (m.x1 - e, m.y0, m.x1, m.y1),
        }
        for lado in ("cima",) if m.faixa else LADOS:
            x0, y0, x1, y1 = lados[lado]
            out.append(Borda(m.nome, lado, x0 * escala, y0 * escala, x1 * escala, y1 * escala, m.material))
    return tuple(out)


def canais(tema: str | None, largura: int = 2560) -> tuple[tuple[int, int, int, int], ...]:
    """Os canais das fitas do tema numa tela de ``largura`` px: (x, y, w, h), arredondados para fora. Com o
    detalhe vivo, os canais dele também (a cara e os bracinhos)."""
    import math

    f = largura / 2560
    out = []
    v = vivo(tema)
    for c in [m.canal for m in molduras(tema)] + list(v.canais if v is not None else ()):
        if c is not None:
            x0, y0 = math.floor(c[0] * f), math.floor(c[1] * f)
            out.append((x0, y0, math.ceil(c[2] * f) - x0, math.ceil(c[3] * f) - y0))
    return tuple(out)


def tema_das_molduras(montagem) -> str | None:
    """O tema das molduras da ``santuario_pecas.Montagem`` (o nome da pasta da arte); ``None`` = as de
    hoje."""
    a = getattr(montagem, "molduras", None)
    return a.caminho.parent.name if a is not None else None


# ------------------------------------------------------- as cores do texto, das barras e dos gráficos
#
# (§12.8) As cores "como o jogo" do tema (paleta da pesquisa, aprovada pelo Pedro em 2026-12-04): rótulo e
# título em vermelho, valor em ciano, aviso em amarelo, NORMAL/ONLINE em verde (pouco). Barras: trilho ciano
# apagado e preenchimento ciano; a leitura quente (80°+, RAM 88%+) em amarelo. No LOAD HISTORY as três linhas
# precisam ser diferentes: CPU ciano, GPU ciano médio e RAM vermelho médio. Os outros temas ficam com a paleta
# de hoje (lilás, verde-brejo e azul-gelo).
_VERMELHO, _CIANO, _AMARELO, _VERDE = "#ff5e56", "#5ef6ff", "#f2b636", "#1ed676"
_APAGADO, _CIANO_MEDIO, _VERMELHO_MEDIO, _CIANO_APAGADO = "#b5534e", "#5a9ea2", "#ca363a", "#1e5a5e"
CORES: dict[str, dict] = {
    "night-city": dict(
        paleta={
            "tx": _CIANO, "mu": _APAGADO, "ti": _VERMELHO, "pk": _AMARELO,
            "vi": _CIANO, "gr": _CIANO_MEDIO, "bl": _VERMELHO_MEDIO,
            "ok": _VERDE, "alerta": _AMARELO, "perigo": _VERMELHO,
            "cr": _AMARELO, "dr": _APAGADO, "fundo": _CIANO_APAGADO, "grade": _CIANO_APAGADO,
        },
        madeira={},  # a rádio é de vidro aqui: sem a troca da madeira
        papeis={
            "texto": {"vi": "ti", "gr": "ti", "bl": "ti"},  # MELCHIOR, BALTHASAR e CASPER em vermelho
            "barra": {"vi": "tx", "gr": "tx", "bl": "tx", "mu": "tx", "pk": "tx"},  # toda barra em ciano
            "linha": {"pk": "gr"},  # o upload da rede em ciano médio (o download é a cor da RAM)
        },
        quente=1.0,
    ),
}

# O celular de capa laranja (paleta A, Pedro 2026-12-09): a capa dá o título e o rótulo; a tela é a de um
# celular: valor no azul elétrico dos olhos, segundos/LIVE/upload no amarelo do raio, e as barras como a barra
# de vida dos jogos (verde; amarela no 80°+/88%+; vermelha no 90°+/95%+). No LOAD HISTORY, azul, amarelo e
# vermelho, que não mudam com a capa.
_LARANJA, _LARANJA_APAGADO, _AZUL, _RAIO = "#ff8a40", "#c98a64", "#8ae4ff", "#ffd84a"
_VIDA_VERDE, _VIDA_AMARELA, _VIDA_VERMELHA = "#60d868", "#f8c030", "#f85838"
CORES["capa-laranja"] = dict(
    paleta={
        "tx": _AZUL, "mu": _LARANJA_APAGADO, "ti": _LARANJA, "pk": _RAIO,
        "vi": "#6fd6ff", "gr": _RAIO, "bl": "#f0503c",
        "ok": _VIDA_VERDE, "alerta": _VIDA_AMARELA, "perigo": _VIDA_VERMELHA,
        "cr": _VIDA_AMARELA, "dr": _LARANJA_APAGADO, "fundo": "#22303e", "grade": "#2a3c50",
    },
    madeira={},  # a rádio é o celular: sem a troca da madeira
    papeis={
        "texto": {"vi": "ti", "gr": "ti", "bl": "ti"},  # MELCHIOR, BALTHASAR e CASPER na cor da capa
        # toda barra é a de vida (verde); a quente vai ao amarelo e, no 90°+/95%+, ao vermelho
        "barra": {"vi": "ok", "gr": "ok", "bl": "ok", "mu": "ok", "pk": "ok", "alerta": "perigo"},
    },
    quente=1.0,
)


def cores(tema: str | None):
    """A tabela de cores (``santuario_layout.Cores``) do tema; ``None`` = a paleta de hoje."""
    from . import santuario_layout as L

    c = CORES.get(tema or "")
    return None if c is None else L.cores_do_tema(**c)


# ---------------------------------------------------------------- o detalhe vivo (a cara do celular)

#: a piscada (o canal some e aparecem os olhos fechados da camada de baixo), a dupla e o raio (o clarão do
#: "tcham" nos olhos e nos bracinhos): (nível, segundos)
PISCA = ((0.0, 0.12),)
PISCA_DUPLA = ((0.0, 0.1), (1.0, 0.14), (0.0, 0.1))
RAIO = ((1.35, 0.05), (1.7, 0.05), (1.1, 0.05), (1.6, 0.05), (1.25, 0.06))


@dataclass(frozen=True)
class Vivo:
    """O detalhe vivo de um tema: os canais (px QHD, ``x0, y0, x1, y1`` exclusivos; tudo neles em cima de
    moldura opaca, que a T1 confere), a piscada a cada ``piscar`` s (às vezes dupla) e o raio a cada ``raio``
    s. ``com_jogo``: anda também com jogo aberto (Pedro, 2026-12-09)."""

    canais: tuple[tuple[int, int, int, int], ...]
    piscar: tuple[float, float] = (5.0, 9.0)
    dupla: float = 0.25
    raio: tuple[float, float] = (40.0, 90.0)
    com_jogo: bool = True
    sobe: tuple[int, int, int, int] | None = None  # onde o personagem passa da borda, por cima do cenário


#: a cara no topo do NOW PLAYING (entre os textos, dentro do recorte das molduras de hoje) e os dois bracinhos
#: dos lados do player (o da direita é fino: o recorte de hoje acaba em 2544)
VIVOS: dict[str, Vivo] = {
    "capa-laranja": Vivo(canais=((2266, 196, 2362, 242), (2068, 350, 2092, 410), (2530, 350, 2544, 410)),
                         sobe=(2256, 154, 2394, 206)),   # o Plugue espia por cima do NOW PLAYING
}


def vivo(tema: str | None) -> Vivo | None:
    return VIVOS.get(tema or "")


# ---------------------------------------------------------------- a fita de LED

PULSO_S = 1.0  # um degrau do pulso por segundo: os canais repintam 1 vez/s (medido: ~0,06% de um núcleo)
#: o pulso, um degrau por ``PULSO_S``: respira devagar (6 s), sem nunca apagar
PULSO = (1.0, 0.94, 0.86, 0.8, 0.86, 0.94)
#: o ligar: o tubo engasga duas vezes, acende, e o "tcham" é o clarão no fim (> 1 = mais forte que o cheio)
LIGAR = (0.0, 0.0, 0.7, 0.0, 0.0, 0.0, 0.45, 0.85, 0.2, 0.0, 1.0, 1.0, 1.0, 1.35, 1.6, 1.35, 1.15, 1.0)
LIGAR_S = 0.06
DESLIGAR = (0.6, 0.9, 0.3, 0.0)
DESLIGAR_S = 0.06


class Fita:
    """O nível da fita no tempo (``mono``, em segundos). ``ligar``/``desligar`` começam uma sequência; fora
    delas
    vale o pulso (ou o nível cheio, se ``quieto``). ``tick`` diz se o nível mudou desde a última vez."""

    def __init__(self) -> None:
        self._seq: tuple[tuple[float, ...], float, float] | None = None  # (níveis, passo, começo)
        self._aceso = False
        self._visto: tuple[float, float] | None = None  # (base, canal) da última vez
        self.vivo: Vivo | None = None  # o detalhe vivo do tema: no lugar do pulso
        self._rng = random.Random()
        self._agenda: list[float] | None = None  # [a próxima piscada, o próximo raio]
        self._ev: tuple[tuple[tuple[float, float], ...], float] | None = None  # (a piscada ou o raio, começo)

    def definir_vivo(self, v: Vivo | None, rng: random.Random | None = None) -> None:
        """O detalhe vivo do tema das molduras de agora (``None``: o pulso). Trocar recomeça a agenda."""
        if v != self.vivo:
            self.vivo, self._agenda, self._ev = v, None, None
        if rng is not None:
            self._rng = rng

    def _no_vivo(self, mono: float) -> tuple[float, float]:
        """(o nível do canal, quando ele muda) com o detalhe vivo: cheio, e de vez em quando a piscada ou o
        raio. A agenda só anda para a frente: perguntar de novo no mesmo ``mono`` dá a mesma resposta."""
        v, r = self.vivo, self._rng
        if self._agenda is None:
            self._agenda = [mono + r.uniform(*v.piscar), mono + r.uniform(*v.raio)]
        if self._ev is not None:
            niveis, t = self._ev
            if mono < t:
                return 1.0, t
            for n, d in niveis:
                t += d
                if mono < t:
                    return n, t
            self._ev = None
        pisca, raio = self._agenda
        if mono >= raio or mono >= pisca:
            ev = RAIO if mono >= raio else (PISCA_DUPLA if r.random() < v.dupla else PISCA)
            fim = mono + sum(d for _, d in ev)
            self._ev = (ev, mono)
            if ev is RAIO:
                self._agenda = [max(pisca, fim + 0.5), fim + r.uniform(*v.raio)]
            else:
                self._agenda = [fim + r.uniform(*v.piscar), max(raio, fim + 0.5)]
            return self._no_vivo(mono)
        return 1.0, min(pisca, raio)

    @property
    def acesa(self) -> bool:
        return self._aceso

    def ligar(self, mono: float) -> None:
        self._seq, self._aceso = (LIGAR, LIGAR_S, mono), True
        self._agenda = self._ev = None  # a piscada começa a contar depois do "tcham"

    def desligar(self, mono: float) -> None:
        if self._aceso:
            self._seq, self._aceso = (DESLIGAR, DESLIGAR_S, mono), False

    def apagar(self) -> None:
        """Sem animação (abrir o HUD, ou um tema sem fita)."""
        self._seq, self._aceso = None, False

    def _na_sequencia(self, mono: float) -> tuple[float, float] | None:
        if self._seq is None:
            return None
        niveis, passo, t0 = self._seq
        i = int((mono - t0) / passo) if mono >= t0 else 0
        if i >= len(niveis):
            self._seq = None
            return None
        return niveis[i], t0 + (i + 1) * passo

    def nivel_base(self, mono: float) -> float:
        """O nível da luz toda (o neon, o gato, o brilho da fita): a sequência, ou cheio quando acesa."""
        seq = self._na_sequencia(mono)
        if seq is not None:
            return seq[0]
        return 1.0 if self._aceso else 0.0

    def nivel(self, mono: float, quieto: bool = False) -> float:
        """O nível do canal da fita: a sequência, ou o pulso quando acesa (cheio se ``quieto``)."""
        seq = self._na_sequencia(mono)
        if seq is not None:
            return seq[0]
        if not self._aceso:
            return 0.0
        if quieto:
            return 1.0
        if self.vivo is not None:
            return self._no_vivo(mono)[0]
        return PULSO[int(mono / PULSO_S) % len(PULSO)]

    def prazo(self, mono: float, quieto: bool = False) -> float:
        """Quando o nível pode mudar de novo."""
        seq = self._na_sequencia(mono)
        if seq is not None:
            return seq[1]
        if not self._aceso or quieto:
            return float("inf")
        if self.vivo is not None:
            return self._no_vivo(mono)[1]
        return (int(mono / PULSO_S) + 1) * PULSO_S

    def tick(self, mono: float, quieto: bool = False) -> tuple[str | None, float]:
        """(o que repinta: ``"tudo"`` se a luz toda mudou, ``"canais"`` se só o pulso, ``None``; o próximo
        prazo)."""
        agora = (self.nivel_base(mono), self.nivel(mono, quieto))
        antes, self._visto = self._visto, agora
        if antes is None or antes[0] != agora[0]:
            sujo = "tudo" if antes is not None or agora != (0.0, 0.0) else None
        else:
            sujo = "canais" if antes[1] != agora[1] else None
        return sujo, self.prazo(mono, quieto)


def faixas(alfa, bloco: int = 40, folga: int = 2) -> list[tuple[int, int, int, int]]:
    """Os retângulos (x, y, w, h, px da imagem) que cobrem os pixels com alfa de ``alfa`` (um ``numpy`` 2D):
    colunas de ``bloco`` px, cada uma com as faixas de linhas acesas (mais ``folga``), e as vizinhas iguais
    juntas. É o que a tela repinta a cada degrau da fita: bem mais justo que a caixa inteira."""
    import numpy as np

    h, w = alfa.shape
    vivo = np.asarray(alfa) > 0
    out: list[list[int]] = []
    abertos: dict[tuple[int, int], list[int]] = {}
    for x in range(0, w, bloco):
        linhas = vivo[:, x:x + bloco].any(axis=1)
        if not linhas.any():
            abertos = {}
            continue
        d = np.diff(np.concatenate(([0], linhas.astype(np.int8), [0])))
        ini, fim = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        novos = {}
        for a, b in zip(ini, fim, strict=True):
            a, b = max(0, int(a) - folga), min(h, int(b) + folga)
            bw = min(bloco, w - x)
            r = abertos.get((a, b))
            if r is not None and r[0] + r[2] == x:
                r[2] += bw
            else:
                r = [x, a, bw, b - a]
                out.append(r)
            novos[(a, b)] = r
        abertos = novos
    return [(max(0, r[0] - folga), r[1], min(w, r[0] + r[2] + folga) - max(0, r[0] - folga), r[3]) for r in
    out]


__all__ = ["CAPA", "CAPA_LARANJA", "CELULAR", "CORES", "DESLIGAR", "LIGAR", "LADOS", "METAL", "MOLDURAS",
           "NIGHT_CITY", "PISCA", "PISCA_DUPLA", "PULSO", "PULSO_S", "RAIO", "USO", "VIDRO", "VIVOS", "Borda",
           "Fita", "Moldura", "Vivo", "bordas", "canais", "cores", "faixas", "molduras", "tema_das_molduras",
           "vivo"]

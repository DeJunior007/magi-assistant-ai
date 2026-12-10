"""RÁDIO AYANAMI com o dial de sintonia (aprovado pelo Pedro em 2026-12-09, prévia S1 em
``condessa-pet/pixel-art/aprovacao/radio-estudos/11-S1-dial.gif``).

Sem Qt: só o tempo e o estado. Quem pinta é ``santuario_textos._Tela.radio``.

- Três estações numa escala embaixo do quadro: ESTUDOS, ACADEMIA e NOTÍCIAS. Só fica **no ar** a estação
  que tem o que mostrar: a ACADEMIA com o ``/ayanami/hoje`` do assist-gym (``gym_hoje``), as NOTÍCIAS com
  manchete e os ESTUDOS quando o assist-learn tiver o resumo para o HUD (ainda não tem). Fora do ar, o
  nome fica apagado na escala e o ponteiro não para nela.
- A página troca sozinha a cada ``TROCA_S``. O mouse em cima pausa (e mostra o ❚❚ ao lado do título), e a
  roda do mouse passa de página na mão.
- A troca: o ponteiro desliza com um leve impulso no fim; a página sai tremendo na estática, o chiado
  dura ~150 ms, a nova entra por baixo da estática que limpa e termina no "tcham" (clarão de 40 ms e
  faíscas em volta do título).
- ``quieto`` (jogo aberto, animação desligada): a troca é seca, sem ponteiro andando nem estática.
"""

from __future__ import annotations

import math
from typing import NamedTuple

ESTACOES = ("estudos", "academia", "noticias")
ROTULOS = {"estudos": "ESTUDOS", "academia": "ACADEMIA", "noticias": "NOTÍCIAS"}

TROCA_S = 12.0  # a página troca sozinha
RETOMA_S = 4.0  # depois do mouse sair, a próxima troca espera pelo menos isso
TROCA_DUR = 0.6  # o ponteiro andando (com a estática no meio)
SAI_ATE = 0.35  # fração da troca: até aqui a página velha some
CHIADO_ATE = 0.6  # daqui em diante a nova entra (o chiado é de 0,35 a 0,6: 150 ms)
TCHAM_DUR = 0.32  # o clarão e as faíscas depois da troca
CLARAO_S = 0.04  # a batida de 40 ms do clarão (``NUCLEO-ANIMACAO``)
QUADRO_S = 1 / 30  # o passo da animação
IMPULSO = 0.12  # o quanto o ponteiro passa do ponto antes de voltar


class Visual(NamedTuple):
    """O que a rádio mostra agora (hashável: vai na chave de repintura da caixa)."""

    atual: str | None  # a estação no ar (ou entrando); None = nenhuma no ar
    sai: str | None  # a que está saindo (só durante a troca)
    agulha: float  # o ponteiro, em índice de ``ESTACOES`` (0 a 2, fracionado no meio da troca)
    alfa_sai: float
    alfa_entra: float
    desvio: int  # deslocamento da página em px QHD (a velha sai para a esquerda, a nova vem da direita)
    estatica: float  # 0 a 1
    semente: int  # o desenho da estática (muda a cada quadro)
    clarao: float  # 0 a 1: o título da página acende
    faiscas: float | None  # 0 a 1: o progresso das faíscas; None = sem
    pausado: bool
    no_ar: tuple[str, ...]


def ease(t: float, impulso: float = IMPULSO) -> float:
    """Vai e volta suave, passando um pouco do ponto no fim (a "carta girando com impulso" do gym)."""
    t = max(0.0, min(1.0, t))
    base = 0.5 - 0.5 * math.cos(math.pi * t)
    return base + impulso * math.sin(math.pi * t) * max(0.0, t - 0.6) / 0.4


class Dial:
    """O estado do dial. ``tick`` a cada passo da cena; ``roda`` na roda do mouse; ``mostra`` na pintura."""

    def __init__(self) -> None:
        self.atual: str | None = None
        self.no_ar: tuple[str, ...] = ()
        self.pausado = False
        self._de: str | None = None  # a troca em andamento: de onde, quando começou e se é seca
        self._t0 = -math.inf
        self._fim_troca = -math.inf  # quando o tcham termina
        self._proxima = math.inf
        self._visto: Visual | None = None

    # ------------------------------------------------------------ o que muda o estado

    def _trocar(self, para: str, mono: float, quieto: bool) -> None:
        if para == self.atual:
            return
        self._de = None if quieto or self.atual is None else self.atual
        self.atual = para
        self._t0 = mono
        self._fim_troca = mono if quieto else mono + (TROCA_DUR if self._de else 0.0) + TCHAM_DUR
        self._proxima = mono + TROCA_S

    def _vizinha(self, passo: int) -> str | None:
        if not self.no_ar:
            return None
        if self.atual not in self.no_ar:
            return self.no_ar[0]
        i = self.no_ar.index(self.atual)
        return self.no_ar[(i + passo) % len(self.no_ar)]

    def roda(self, passos: float, mono: float, quieto: bool = False) -> bool:
        """A roda do mouse em cima da rádio: para baixo vai à próxima, para cima volta. True se trocou."""
        if not passos or len(self.no_ar) < 2 or self.trocando(mono):
            return False
        alvo = self._vizinha(-1 if passos > 0 else 1)
        if alvo is None or alvo == self.atual:
            return False
        self._trocar(alvo, mono, quieto)
        return True

    def tick(self, no_ar: tuple[str, ...], mono: float, pausado: bool = False,
             quieto: bool = False) -> tuple[bool, float]:
        """(repintar a caixa?, o próximo prazo)."""
        no_ar = tuple(e for e in ESTACOES if e in no_ar)
        self.no_ar = no_ar
        if pausado != self.pausado:
            self.pausado = pausado
            if not pausado:
                self._proxima = max(self._proxima, mono + RETOMA_S)
        if self.atual not in no_ar:  # a estação saiu do ar (ou é a primeira vez)
            if no_ar:
                self._trocar(no_ar[0], mono, quieto)
            else:
                self.atual, self._de, self._proxima = None, None, math.inf
        elif self.pausado:
            self._proxima = max(self._proxima, mono + RETOMA_S)
        elif len(no_ar) > 1 and mono >= self._proxima and not self.trocando(mono):
            self._trocar(self._vizinha(1) or no_ar[0], mono, quieto)
        if len(no_ar) < 2:
            self._proxima = math.inf
        vis = self.mostra(mono)
        sujo = vis != self._visto
        self._visto = vis
        if mono < self._fim_troca:
            prazo = mono + QUADRO_S
        else:
            prazo = self._proxima
        return sujo, prazo

    def trocando(self, mono: float) -> bool:
        return mono < self._fim_troca

    # ------------------------------------------------------------ o que a pintura lê

    def mostra(self, mono: float) -> Visual:
        def idx(e: str | None) -> int:
            return ESTACOES.index(e) if e in ESTACOES else 0

        if self.atual is None:
            return Visual(None, None, 0.0, 0.0, 0.0, 0, 0.0, 0, 0.0, None, self.pausado, self.no_ar)
        alvo = float(idx(self.atual))
        dt = mono - self._t0
        semente = int(max(0.0, dt) / 0.05)
        if self._de is not None and 0 <= dt < TROCA_DUR:  # o ponteiro andando
            t = dt / TROCA_DUR
            de = float(idx(self._de))
            agulha = de + (alvo - de) * ease(t)
            if t < SAI_ATE:
                k = t / SAI_ATE
                return Visual(self.atual, self._de, agulha, 1 - k, 0.0, -round(6 * k), k, semente, 0.0, None,
                              self.pausado, self.no_ar)
            if t < CHIADO_ATE:
                return Visual(self.atual, None, agulha, 0.0, 0.0, 0, 1.0, semente, 0.0, None, self.pausado,
                              self.no_ar)
            k = (t - CHIADO_ATE) / (1 - CHIADO_ATE)
            return Visual(self.atual, None, agulha, 0.0, k, round(6 * (1 - k)), 1 - k, semente, 0.0, None,
                          self.pausado, self.no_ar)
        depois = dt - (TROCA_DUR if self._de is not None else 0.0)
        if 0 <= depois < TCHAM_DUR and mono < self._fim_troca:  # o tcham
            k = depois / TCHAM_DUR
            clarao = 1.0 if depois < CLARAO_S else max(0.0, 0.4 * (1 - (depois - CLARAO_S) / 0.12))
            return Visual(self.atual, None, alvo, 0.0, 1.0, 0, 0.0, 0, clarao, k, self.pausado, self.no_ar)
        return Visual(self.atual, None, alvo, 0.0, 1.0, 0, 0.0, 0, 0.0, None, self.pausado, self.no_ar)


# ---------------------------------------------------------------- o conteúdo das páginas
#
# Cada página é uma tupla de até 6 linhas (as alturas de ``santuario_layout.RADIO_LINHAS``): (texto, cor) ou
# ("@anilhas", (feitos, planejados)). As cores são as chaves da paleta (na madeira, ``tx`` vira ``cr`` e
# ``mu`` vira ``dr``).


def linha_comida(c) -> str:
    """``1240/2200 KCAL`` (ou ``1240 KCAL`` sem meta): cabe na coluna como o ``SEMANA 3 DE 8``."""
    return f"{c.kcal}/{c.meta_kcal} KCAL" if c.meta_kcal else f"{c.kcal} KCAL"


def pagina_academia(h) -> tuple:
    """A ACADEMIA a partir do ``gym_hoje.Hoje``. Sem peso, medidas nem PAR-Q (a API nem manda).

    A terceira linha é o próximo exercício enquanto há treino por fazer; depois (ou no descanso), a comida
    de hoje contra a meta quando o gym manda (AL12), senão a semana do ciclo."""
    descanso = h.dia == "R"
    hoje = "HOJE · FEITO" if h.feito and not descanso else "HOJE"
    if descanso:
        dia = "DESCANSO"
    else:
        dia = f"TREINO {h.dia}" + (f" · {h.titulo}" if h.titulo else "")
    comida = getattr(h, "comida", None)
    if h.proximo and not h.feito and not descanso:
        terceira = (h.proximo, "tx")
    elif comida is not None:
        terceira = (linha_comida(comida), "mu")
    else:
        terceira = (f"SEMANA {h.ciclo_semana} DE 8", "mu")
    return (("ACADEMIA", "tx"), (hoje, "mu"), (dia, "tx"), terceira,
            ("@anilhas", (h.feitos, h.planejados)), (f"SEQUÊNCIA {h.sequencia}", "mu"))


def pagina_noticias(news) -> tuple:
    """A manchete mais nova (a hora no título e o texto em até 5 linhas)."""
    hhmm, ttl = news[0]
    return ((f"NOTÍCIAS {hhmm}", "tx"), ("@bloco", ttl))


def paginas(gym=None, news=()) -> dict[str, tuple]:
    """As páginas das estações no ar (a chave é a estação)."""
    out: dict[str, tuple] = {}
    if gym is not None:
        out["academia"] = pagina_academia(gym)
    if news:
        out["noticias"] = pagina_noticias(news)
    return out


def parado(no_ar: tuple[str, ...]) -> Visual:
    """A rádio parada na primeira estação no ar (sem a animação: as telas de conferência e os testes)."""
    no_ar = tuple(e for e in ESTACOES if e in no_ar)
    if not no_ar:
        return Visual(None, None, 0.0, 0.0, 0.0, 0, 0.0, 0, 0.0, None, False, ())
    agulha = float(ESTACOES.index(no_ar[0]))
    return Visual(no_ar[0], None, agulha, 0.0, 1.0, 0, 0.0, 0, 0.0, None, False, no_ar)

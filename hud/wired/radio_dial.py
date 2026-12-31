"""RÁDIO AYANAMI com o dial de sintonia (aprovado pelo Pedro em 2026-12-09, prévia S1 em
``condessa-pet/pixel-art/aprovacao/radio-estudos/11-S1-dial.gif``).

Sem Qt: só o tempo e o estado. Quem pinta é ``santuario_textos._Tela.radio``.

- Três estações numa escala embaixo do quadro: ESTUDOS, ACADEMIA e NOTÍCIAS. Só fica **no ar** a estação
  que tem o que mostrar: os ESTUDOS com o ``/ayanami/hoje`` do assist-learn (``learn_hoje``), a ACADEMIA
  com o do assist-gym (``gym_hoje``) e as NOTÍCIAS com manchete. Fora do ar, o nome fica apagado na escala e
  a troca sozinha pula ela; a roda do mouse para em todas, e a fora do ar diz o que falta (``fora_do_ar``;
  Pedro, 2026-12-31: com uma estação só no ar, a roda parecia travada).
- A página troca sozinha a cada ``TROCA_S``. O mouse em cima pausa (e mostra o ❚❚ ao lado do título), e a
  roda do mouse passa de página na mão.
- A troca: o ponteiro desliza com um leve impulso no fim; a página sai tremendo na estática, o chiado
  dura ~150 ms, a nova entra por baixo da estática que limpa e termina no "tcham" (clarão de 40 ms e
  faíscas em volta do título). Vale também quando muda só o texto da estação no ar (o ponteiro fica parado) e
  quando a última estação sai do ar.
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
    antiga: tuple | None = None  # a página que sai (o conteúdo dela pode já não existir mais)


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
        self._mao_ate = -math.inf  # até quando fica na estação fora do ar que a roda escolheu
        self._visto: Visual | None = None
        self._pags: dict[str, tuple] = {}  # as páginas do último passo
        self._antiga: tuple | None = None  # a página que está saindo

    # ------------------------------------------------------------ o que muda o estado

    def _trocar(self, para: str | None, mono: float, quieto: bool) -> None:
        """Vai para ``para`` (``None``: nenhuma no ar). A mesma estação: só a página dela mudou."""
        self._antiga = self._pags.get(self.atual or "")
        self._de = None if quieto or self.atual is None else self.atual
        self.atual = para
        self._t0 = mono
        self._fim_troca = mono if quieto else mono + (TROCA_DUR if self._de else 0.0) + TCHAM_DUR
        self._proxima = mono + TROCA_S if para is not None else math.inf

    def _vizinha(self, passo: int) -> str | None:
        if not self.no_ar:
            return None
        if self.atual not in self.no_ar:
            return self.no_ar[0]
        i = self.no_ar.index(self.atual)
        return self.no_ar[(i + passo) % len(self.no_ar)]

    def _andando(self, mono: float) -> bool:
        """O ponteiro ainda não chegou (o tcham do fim não segura a roda)."""
        return self._de is not None and mono < self._t0 + TROCA_DUR

    def roda(self, passos: float, mono: float, quieto: bool = False) -> bool:
        """A roda do mouse em cima da rádio: para baixo vai à próxima, para cima volta, passando também pelas
        fora do ar. True se trocou."""
        if not passos or self._andando(mono):
            return False
        i = ESTACOES.index(self.atual) if self.atual in ESTACOES else (0 if passos > 0 else -1)
        alvo = ESTACOES[(i + (-1 if passos > 0 else 1)) % len(ESTACOES)]
        self._trocar(alvo, mono, quieto)
        self._mao_ate = mono + TROCA_S
        return True

    def tick(self, no_ar: tuple[str, ...], mono: float, pausado: bool = False,
             quieto: bool = False, pags: dict[str, tuple] | None = None) -> tuple[bool, float]:
        """(repintar a caixa?, o próximo prazo). ``pags``: as páginas de agora, para o texto novo da estação
        no ar também entrar pela estática."""
        pags = pags or {}
        no_ar = tuple(e for e in ESTACOES if e in no_ar)
        self.no_ar = no_ar
        if pausado != self.pausado:
            self.pausado = pausado
            if not pausado:
                self._proxima = max(self._proxima, mono + RETOMA_S)
        if pausado and self._mao_ate > -math.inf:
            self._mao_ate = max(self._mao_ate, mono + RETOMA_S)
        na_mao = self.atual is not None and self.atual not in no_ar and mono < self._mao_ate
        if self.atual not in no_ar and not na_mao:  # a estação saiu do ar (ou é a primeira vez)
            if no_ar:
                self._trocar(no_ar[0], mono, quieto)
            elif self.atual is not None:
                self._trocar(None, mono, quieto)
        elif (not self.trocando(mono) and self.atual in self._pags and self.atual in pags
              and self._pags[self.atual] != pags[self.atual]):
            self._trocar(self.atual, mono, quieto)
        elif self.pausado:
            self._proxima = max(self._proxima, mono + RETOMA_S)
        elif len(no_ar) > 1 and not na_mao and mono >= self._proxima and not self.trocando(mono):
            self._trocar(self._vizinha(1) or no_ar[0], mono, quieto)
        if len(no_ar) < 2:
            self._proxima = math.inf
        elif self._proxima == math.inf:  # chegou a segunda estação: a troca sozinha começa a contar
            self._proxima = mono + TROCA_S
        self._pags = dict(pags)
        vis = self.mostra(mono)
        sujo = vis != self._visto
        self._visto = vis
        if mono < self._fim_troca:
            prazo = mono + QUADRO_S
        else:
            prazo = min(self._proxima, self._mao_ate) if na_mao else self._proxima
        return sujo, prazo

    def trocando(self, mono: float) -> bool:
        return mono < self._fim_troca

    # ------------------------------------------------------------ o que a pintura lê

    def mostra(self, mono: float) -> Visual:
        def idx(e: str | None) -> int:
            return ESTACOES.index(e) if e in ESTACOES else 0

        dt = mono - self._t0
        saindo = self._de is not None and 0 <= dt < TROCA_DUR
        if self.atual is None and not saindo:
            return Visual(None, None, 0.0, 0.0, 1.0, 0, 0.0, 0, 0.0, None, self.pausado, self.no_ar)
        alvo = float(idx(self.atual or self._de))
        semente = int(max(0.0, dt) / 0.05)
        if saindo:  # o ponteiro andando
            t = dt / TROCA_DUR
            de = float(idx(self._de))
            agulha = de + (alvo - de) * ease(t)
            if t < SAI_ATE:
                k = t / SAI_ATE
                return Visual(self.atual, self._de, agulha, 1 - k, 0.0, -round(6 * k), k, semente, 0.0, None,
                              self.pausado, self.no_ar, self._antiga)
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
# Cada página é uma tupla de até 6 linhas (as alturas de ``santuario_layout.RADIO_LINHAS``): (texto, cor),
# ("@bloco", texto corrido) ou ("@anilhas", (feitos, planejados)). As cores são as chaves da paleta. A
# primeira linha é o título (a letra do dial); o resto é o telegrama da Ayanami (``ayanami_marca``), com o ■
# no fim.
# O texto é de relatório (D11): a hora exata, sem emoji. A manchete sai como veio.

VAZIO = (("", "ay"), ("@bloco", "Nenhuma estação no ar"))


LINHAS = 6  # as de ``santuario_layout.RADIO_LINHAS``, com a do título


def linhas_erros(n: int) -> list[tuple[str, str]]:
    """Os erros do ENEM que voltam hoje. De 10 em diante a frase não cabe numa linha: vira duas."""
    if n <= 0:
        return []
    if n == 1:
        return [("1 ERRO VOLTA", "ay")]
    return [(f"{n} ERROS VOLTAM", "ay")] if n < 10 else [(f"{n} ERROS", "ay"), ("VOLTAM", "ay")]


def pagina_estudos(h, lida_em=None, sinal: bool = True, hoje=None) -> tuple:
    """Os ESTUDOS a partir do ``learn_hoje.Hoje``: o próximo bloco (matéria, título e minutos) ou o dia feito,
    e a sequência. ``lida_em``, ``sinal`` e ``hoje``: como na ACADEMIA.

    Os erros que voltam entram quando sobra linha: com o dia feito, ou num bloco sem título."""
    de_hoje = lida_em is None or hoje is None or lida_em.date() == hoje
    titulo = "ESTUDOS" if lida_em is None else f"ESTUDOS {lida_em:%H:%M}"
    if h.proximo is not None:
        p = h.proximo
        meio = [("PRÓXIMO" if de_hoje else f"PRÓXIMO {lida_em:%d/%m}", "aym"), (p.materia, "ay")]
        if p.titulo and p.titulo.casefold() != p.materia.casefold():
            meio.append((p.titulo, "ay"))
        meio.append((f"{p.minutos} MIN", "ay"))
    elif h.total:
        meio = [("HOJE FEITO" if de_hoje else f"FEITO {lida_em:%d/%m}", "ay")]
    else:  # sem plano para o dia: não há o que dizer que foi feito
        meio = [("SEM BLOCO HOJE" if de_hoje else f"NADA {lida_em:%d/%m}", "ay")]
    erros = linhas_erros(h.erros_hoje)
    if len(meio) + len(erros) + 2 <= LINHAS:
        meio += erros
    fim = f"SEQUÊNCIA {h.sequencia}" if sinal else "SEM SINAL"
    return ((titulo, "ay"), *meio, (fim, "aym"))


def linha_comida(c) -> str:
    """``1240/2200 KCAL`` (ou ``1240 KCAL`` sem meta): cabe na coluna como o ``SEMANA 3 DE 8``."""
    return f"{c.kcal}/{c.meta_kcal} KCAL" if c.meta_kcal else f"{c.kcal} KCAL"


def pagina_academia(h, lida_em=None, sinal: bool = True, hoje=None) -> tuple:
    """A ACADEMIA a partir do ``gym_hoje.Hoje``. Sem peso, medidas nem PAR-Q (a API nem manda).

    ``lida_em``: a hora da leitura, no título. Se ela não é de ``hoje`` (uma data), a data toma o lugar do
    "HOJE". Sem ``sinal`` a página diz isso na última linha e continua com o que foi lido.

    A linha do meio é o próximo exercício enquanto há treino por fazer; depois (ou no descanso), a comida
    de hoje contra a meta quando o gym manda (AL12), senão a semana do ciclo."""
    descanso = h.dia == "R"
    de_hoje = lida_em is None or hoje is None or lida_em.date() == hoje
    quando = "HOJE" if de_hoje else f"{lida_em:%d/%m}"
    titulo = "ACADEMIA" if lida_em is None else f"ACADEMIA {lida_em:%H:%M}"
    if descanso:
        dia = [(f"DESCANSO {quando}", "ay")]
    else:
        if not h.feito:
            dia = [(f"TREINO {h.dia} {quando}", "ay")]
        else:
            dia = [(f"TREINO {h.dia} FEITO" if de_hoje else f"{h.dia} FEITO {quando}", "ay")]
        if h.titulo:
            dia.append((h.titulo, "ay"))
    comida = getattr(h, "comida", None)
    if h.proximo and not h.feito and not descanso:
        meio = (h.proximo, "ay")
    elif comida is not None:
        meio = (linha_comida(comida), "aym")
    else:
        meio = (f"SEMANA {h.ciclo_semana} DE 8", "aym")
    fim = f"SEQUÊNCIA {h.sequencia}" if sinal else "SEM SINAL"
    return ((titulo, "ay"), *dia, meio, ("@anilhas", (h.feitos, h.planejados)), (fim, "aym"))


def pagina_noticias(news) -> tuple:
    """A manchete mais nova (a hora no título e o texto em até 5 linhas)."""
    hhmm, ttl = news[0]
    return ((f"NOTÍCIAS {hhmm}", "ay"), ("@bloco", ttl))


def paginas(gym=None, news=(), hoje=None, learn=None) -> dict[str, tuple]:
    """As páginas das estações no ar (a chave é a estação). ``gym`` e ``learn``: a ``leitor_hoje.Leitura`` (ou
    só o ``Hoje``, sem a hora)."""
    out: dict[str, tuple] = {}
    for estacao, lida, pagina in (("estudos", learn, pagina_estudos), ("academia", gym, pagina_academia)):
        if lida is not None:
            partes = (lida.hoje, lida.lida_em, lida.sinal) if hasattr(lida, "lida_em") else (lida,)
            out[estacao] = pagina(*partes, hoje=hoje)
    if news:
        out["noticias"] = pagina_noticias(news)
    return out


def fora_do_ar(estacao: str, ligada: bool = True) -> tuple:
    """A página de uma estação sem conteúdo: o que falta. ``ligada``: tem o token (ESTUDOS e ACADEMIA)."""
    if estacao == "noticias":
        meio = "Nenhuma manchete por enquanto"
    else:
        meio = "Sem sinal, tentando de novo" if ligada else "Falta ligar com o código do app"
    return ((ROTULOS[estacao], "ay"), ("@bloco", meio))


def parado(no_ar: tuple[str, ...]) -> Visual:
    """A rádio parada na primeira estação no ar (sem a animação: as telas de conferência e os testes)."""
    no_ar = tuple(e for e in ESTACOES if e in no_ar)
    if not no_ar:
        return Visual(None, None, 0.0, 0.0, 1.0, 0, 0.0, 0, 0.0, None, False, ())
    agulha = float(ESTACOES.index(no_ar[0]))
    return Visual(no_ar[0], None, agulha, 0.0, 1.0, 0, 0.0, 0, 0.0, None, False, no_ar)

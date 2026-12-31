"""Diretor de comportamento da Condessa do palco: decide **qual clipe** ela toca a cada momento. Sem Qt.

(Não confundir com ``reacoes/diretor.py``, o diretor das cenas de texto.)

Quem desenha e toca as tags da folha (``condessa-sheet.json``) é o ator do palco; aqui só se decide
o que pedir. O tempo vem de fora, em **segundos** (``time.monotonic()``), e o sorteio vem do ``rng``:
com a mesma semente e os mesmos eventos, a mesma sequência de pedidos (testável).

Uso (quem liga os sinais da ponte, ``hud_bridge``)::

    d = Diretor(rng=random.Random())
    bridge.state → d.estado(nome)      # sleeping, listening, thinking, speaking, happy, confused, alert
    bridge.mouth → d.boca(v)           # amplitude 0–1 (~20/s enquanto ela fala)
    início/fim da fala → d.fala(True/False)
    bridge.mood  → d.humor(v)          # termômetro 0 (pega leve) .. 4 (pode zoar)
    a cada quadro: for p in d.tick(agora, ocupado=ator.ocupado, cabeca=ator.cabeca): ator.aplicar(p)

Pedidos (tuplas):

- ``("tocar", tag)``: one-shot ou transição (``piscada``, ``happy``, ``virar``, ``adormecer``…);
- ``("loop", tag)``: troca o loop de base (``idle``, ``idle-virada``, ``dormindo``). Uma transição
  vem **sempre** seguida do loop de destino na mesma lista (``virar`` → ``idle-virada``,
  ``desvirar``/``acordar`` → ``idle``, ``adormecer`` → ``dormindo``): o ator toca a transição e, ao
  fim dela, segue no loop novo;
- ``("boca", nivel)``: pose de fala com a boca 0..4 (o ator escolhe frente/virada pela cabeça);
- ``("boca_fim",)``: a fala acabou, volta a respirar no loop de base.

Prioridades (a de cima ganha):

1. **fala** — enquanto ``fala(True)``, só sai ``("boca", n)`` quando o nível muda (``nivel_boca``)
   e nada de gesto; uma expressão pendente é descartada (a fala ganha). Dormindo, ela acorda antes.
2. **estado** — ``sleeping`` é a *parada* do núcleo (o estado de sempre entre conversas, ver
   ``integration.IDLE_STATES``): ela cochila (``adormecer`` → ``dormindo``) depois de
   ``dormir_apos`` segundos parada (0 = na hora; ``None`` = nunca) e ao sair dele ``acordar`` →
   ``idle``. ``happy``/``confused``/``alert``/``thinking``/``listening`` tocam a tag de mesmo nome
   uma vez ao entrar no estado (se a cabeça está virada, desvira antes). ``speaking`` não tem tag:
   a boca vem pela fala. Depois vêm os gestos pedidos de fora (``comemorar``/``emburrar``).
3. **gesto ocioso** — acordada, na parada e sem nada pendente, a cada 40–120 s (sem repetir o
   anterior): ``acenar``, ``orgulhosa`` ou olhar para o lado (``virar`` → ``idle-virada`` por 3–6 s
   → ``desvirar`` → ``idle``). Nunca menos de ``respiro`` (25 s, a regra "25 s entre duas
   expressões" da persona) depois de uma expressão, gesto ou fala: orgulhosa e expressiva, nunca
   agitada. ``pulinho``, ``emburrada`` e ``andar`` nunca saem sozinhos.
4. **piscada** — acordada, de frente e livre, a cada 3–6 s (25% dupla); sem piscada até
   ``folga_piscada`` depois de uma transição (``virar``/``desvirar``/expressões já piscam).

Enquanto o ator está ``ocupado`` (tocando one-shot/transição) não sai pedido nenhum (nem boca):

- o que é *estado* (fala, dormir/acordar, a expressão do estado atual) **espera** e sai no primeiro
  tick livre — só a expressão mais recente vale (``listening`` → ``thinking`` com ela ocupada toca
  só ``thinking``; uma expressão de um estado que já acabou é descartada);
- gesto pedido de fora (``comemorar``/``emburrar``) espera numa vaga só: o pedido novo substitui o
  antigo; um gesto que não sai em ``validade_gesto`` segundos (fala longa, expressões) é descartado
  — comemoração atrasada não é comemoração;
- gesto ocioso e piscada não esperam: o relógio deles é que é sorteado de novo.

Assim a boca pode esperar o one-shot em curso acabar: no máximo uma expressão (~2,8 s) ou o
``acordar`` (~1,5 s). Cortar no meio daria tranco no desenho; quem quiser a boca na hora corta do
lado do ator.

Depois de pedir um one-shot o diretor se considera ocupado por ``guarda`` segundos, mesmo que o
ator ainda diga ``ocupado=False`` (ator que só aplica o pedido no próximo quadro): nunca sai um
pedido em cima do outro.

``comemorar()`` (vitória pequena = final de Copa, persona): ``pulinho``, a não ser com o humor
baixo (termômetro ≤ ``humor_contido``, "pega leve"): aí ``orgulhosa``, que comemora sem pular.

``pedir(nome, causa, prio)`` (condessa-companhia b1): qualquer gesto de ``companhia.corpo.GESTOS``. O comum
(``prio`` 1) não corta a rotina: espera ela acabar por ``validade_gesto`` e some; o importante (2) e o clique
dele cortam. Uma vaga só, um gesto de reação a cada ``ENTRE_REACOES_S`` (o clique não espera); falando ou
dormindo, nada, a não ser ``virar-dormindo`` e ``acordar`` por clique (``_pedir_no_sono``).
``mostrou`` guarda as causas dos gestos que chegaram ao corpo.

**Rotinas** (2026-11-11; só com ``rotinas=`` não vazio, o que o ator passa conforme as folhas
carregadas: ``CondessaAtor.rotinas_disponiveis()``; sem isso o diretor é o de antes). A hora do dia vem
de ``hora()`` (minutos desde a meia-noite, hora local; ``fogo_aceso``/``noite``/``dia``/``tarde``):

- **noite** (``NOITE_DORMIR``): parada em casa, ela anda até a fogueira, vira, senta, cochila de vez em
  quando, às vezes toma chá, adormece sentada ou deita; dorme até de manhã (``virar-dormindo`` de vez em
  quando, deitada); de manhã acorda, levanta, desvira e volta para casa. A fogueira acende em
  ``FOGO`` (``fogo_aceso``, o elemento ``condessa_pontos.Fogueira`` lê);
- **dia**, a cada ``rotina_s`` (sem repetir a anterior): computador (de costas, digitando um tempo),
  parapeito (debruçada; no santuário, o carinho na gata), pétala (de dia), onigiri, chá (à tarde, sentada
  no lugar da fogueira);
- **gestos**: com as expressões novas (``expr2``) o rodízio dos gestos ociosos ganha ``GESTOS_EXPR2`` e
  passa a sair a cada ``GESTO_ROTINAS_S`` (4–6 min); as reações usam as novas quando fazem sentido
  (``REACOES_EXPR2``: comemorar → rindo, emburrar → brava, thinking → pensando, alert → surpresa);
- tudo entra e sai pelos repousos: cada passo é uma transição com o loop de destino; os passos esperam
  o ator livre (``ocupado``) e, nos ``("ir", ponto)``, o ``lugar`` dele chegar no ponto;
- **interrupção**: estado fora da parada, fala, expressão ou gesto pedido cancelam a rotina; fora do
  idle ela volta à frente primeiro (``("loop", "idle")``: o ator encadeia as transições, com pressa) e
  só então a boca/expressão sai. Depois da conversa ela volta para casa (ou para a fogueira, de noite).
  Com a escada (``geo.troca`` = ``TrocaEscada``, o santuário, D9), uma interrupção no meio de uma ida sai
  com ``("interromper",)``: o ator termina o lance em curso (a escada inteira; subindo, até sair de trás
  do vaso) e para no piso em que chegou; a fala espera o ``ocupado`` (no máximo o fim do lance) e a
  rotina de volta para casa passa pela escada de novo, se precisar.

**Santuário** (``vida``; M1 do SDD ``condessa-rotinas``, só com ``geo.nome == "santuario"``): as ações saem do
catálogo ``rotinas_vida.ACOES``, uma a cada ``rotinas_vida.RITMO_S`` contado do **começo**, sem repetir a
última. Com o cochilo ou a hora de dormir, a ação acaba no próximo repouso (passos ``bloco``/``marca``). De
noite com um jogo aberto (``jogo()``), ela acorda de vez em quando (``rotinas_vida.Vigilia``; ``em_vigilia``).
O palco antigo (``"pixel"``) segue com o ritmo e o sorteio de antes.

**Enfeites do gênero** (T9a, ``enfeites_uso``; só no santuário): ``enfeites`` (o ``Convivio`` que o gerente
dos enfeites põe aqui) dá a ação ``enfeite`` ao sorteio, e ``receber`` começa a ``chegada``: ela vai de ponto
em ponto e cada enfeite aparece com a mão dela no alto. As duas são cortadas como qualquer rotina.
Pedidos novos: ``("ir", ponto)`` e ``("tocar", tag, False)`` (sem pressa: passo de rotina).
"""

from __future__ import annotations

import random
from collections import deque

from . import enfeites_uso as eu
from . import rotinas_vida as rv
from .companhia import corpo as cc
from .geometria import CASA_PIXEL, ROTINAS_PIXEL, TrocaEscada

Pedido = tuple  # ("tocar", tag) | ("loop", tag) | ("boca", nivel) | ("boca_fim",)

ESTADOS = frozenset({"sleeping", "listening", "thinking", "speaking", "happy", "confused", "alert"})
REACOES = frozenset({"happy", "confused", "alert", "thinking", "listening"})  # tag de mesmo nome
PARADA = "sleeping"  # o núcleo fica neste estado entre conversas
GESTOS_OCIOSOS = ("acenar", "orgulhosa", "olhar")

PISCADA_S = (3.0, 6.0)
PISCADA_DUPLA = 0.25
FOLGA_PISCADA_S = 1.5
GESTO_S = (40.0, 120.0)
OLHAR_S = (3.0, 6.0)
RESPIRO_S = 25.0
#: parada há mais que isso, ela cochila. O núcleo fica em ``sleeping`` entre todas as conversas:
#: com 0 ela dormiria logo depois de cada resposta.
DORMIR_APOS_S: float | None = 180.0
GUARDA_S = 0.2
VALIDADE_GESTO_S = 8.0
ENTRE_REACOES_S = 25.0  # entre dois gestos de reação (o clique dele não espera)
HUMOR_CONTIDO = 1  # termômetro ≤ isto: comemora sem pular

# ---- rotinas (com os temas da onda 2)
FOGO = (19 * 60 + 15, 6 * 60 + 30)  # fogueira acesa (minutos do dia: de, até)
NOITE_DORMIR = (20 * 60, 6 * 60)  # ela vai dormir na fogueira (= condessa_estado.NOITE, a fonte comum)
DIA = (6 * 60 + 30, 18 * 60)  # pétala
TARDE = (14 * 60, 6 * 60)  # chá (tarde e noite)
ROTINA_S = (180.0, 420.0)  # entre duas rotinas de dia
GESTO_ROTINAS_S = (240.0, 360.0)  # 1 gesto ocioso a cada 4–6 min (com as expressões novas)
NOITE_ESPERA_S = (20.0, 60.0)  # parada esse tempo à noite: vai para a fogueira
VOLTAR_S = (20.0, 45.0)  # depois de uma conversa fora de casa: volta
GESTOS_EXPR2 = ("expr2:rindo", "expr2:envergonhada", "expr2:bocejo", "expr2:piscadinha", "expr2:pensando")
REACOES_EXPR2 = {"pulinho": "expr2:rindo", "emburrada": "expr2:brava", "thinking": "expr2:pensando",
                 "alert": "expr2:surpresa"}
#: rotina → pesos do sorteio
ROTINAS_DIA = {"pc": 3, "parapeito": 2, "petala": 2, "onigiri": 1, "cha": 2}
LOOPS_FRENTE = ("idle", "idle-virada")


def _hora_local() -> float:
    from datetime import datetime
    n = datetime.now()
    return n.hour * 60 + n.minute + n.second / 60


def _entre(m: float, faixa: tuple[int, int]) -> bool:
    a, b = faixa
    return a <= m < b if a < b else (m >= a or m < b)


def nivel_boca(v: float) -> int:
    """Amplitude 0–1 → abertura da boca 0–4 (quadros de ``bocas``)."""
    if v < 0.1:
        return 0
    if v < 0.3:
        return 1
    if v < 0.55:
        return 2
    if v < 0.8:
        return 3
    return 4


class Diretor:
    """Recebe os eventos do HUD e, a cada ``tick``, devolve os pedidos para o ator."""

    def __init__(self, rng: random.Random | None = None, *,
                 piscada: tuple[float, float] = PISCADA_S, piscada_dupla: float = PISCADA_DUPLA,
                 folga_piscada: float = FOLGA_PISCADA_S, gesto: tuple[float, float] = GESTO_S,
                 olhar: tuple[float, float] = OLHAR_S, respiro: float = RESPIRO_S,
                 dormir_apos: float | None = DORMIR_APOS_S, guarda: float = GUARDA_S,
                 validade_gesto: float = VALIDADE_GESTO_S, humor_contido: int = HUMOR_CONTIDO,
                 rotinas=None, hora=None, rotina_s: tuple[float, float] | None = None,
                 noite_espera: tuple[float, float] = NOITE_ESPERA_S, ficar_k: float = 1.0, geo=None) -> None:
        self.rng = rng or random.Random()
        #: aonde cada rotina vai (rotina → ponto) e a casa: da ``geometria`` do quarto (``None`` = o palco
        #: antigo, ``geometria.ROTINAS_PIXEL``; sem importar o palco, que é Qt)
        self.pontos_rotina: dict[str, str] = {}
        self.casa = CASA_PIXEL
        self.pontos: dict[str, tuple[float, str]] = {}
        self.escada = False
        #: (cenário inteiro, D5) a geometria é a de um tema: a ação sem lugar sai do sorteio
        self.do_tema = False
        self._por_geo(geo)
        #: a vida do santuário (ritmo de 1–3 min, catálogo, vigília); o palco antigo segue como era
        self.vida = geo is not None and geo.nome == "santuario"
        #: (T9a) os enfeites do jogo aberto (``enfeites_uso.Convivio``); ``None`` = não há
        self.enfeites = None
        self._alcanca: frozenset = frozenset()
        #: há um jogo aberto? (o sinal dos acessórios, ``WiredUI.set_jogo``); ``None`` = não
        self.jogo = None
        #: (M4) o ator (ele se põe aqui a cada ``tick``): dele saem ``licenca`` e ``assento``, se houver
        self.corpo = None
        self._teclado = self.vida and rv.TECLADO in geo.pontos
        #: (cenário inteiro, I5) a troca de cenário pediu que a ação em curso acabe no próximo repouso
        self._sair_ja = False
        self._acao_ini = 0.0  # quando começou a ação em curso dentro da visita ao PC
        self.vigilia = rv.Vigilia(self.rng)
        self._agora = 0.0
        #: o estado comum da Condessa (``condessa_estado``: "acordada" | "cochilando" | "dormindo"), o
        #: mesmo do Modo Discreto e do overlay; quem cria liga (o ``WiredUI``). Ligado, ele manda:
        #: dormindo → a rotina da fogueira (sem fogueira: o loop ``dormindo``), cochilando → o cochilo
        #: (``adormecer`` → ``dormindo``), acordada → as rotinas de sempre (sem o cochilo por tempo parada)
        self.atividade = None
        self._sem_cochilo_ate = float("-inf")  # ele a chamou para conversar: o cochilo da tarde espera
        #: o que as folhas permitem ("andar", "fogueira", "pc", "parapeito", "petala", "onigiri", "cha",
        #: "expr2"); vazio = o diretor de sempre
        self.rotinas = frozenset(rotinas or ())
        self.hora = hora or _hora_local
        self.rotina_s = rotina_s or (rv.RITMO_S if self.vida else ROTINA_S)
        self.noite_espera = noite_espera
        self.ficar_k = ficar_k  # encurta as esperas das rotinas (prévias e testes)
        if "expr2" in self.rotinas and gesto == GESTO_S:
            gesto = GESTO_ROTINAS_S
        if "fogueira" in self.rotinas:
            dormir_apos = None  # ela dorme na fogueira, de noite (de dia, as rotinas)
        self.piscada_s, self.piscada_dupla, self.folga_piscada = piscada, piscada_dupla, folga_piscada
        self.gesto_s, self.olhar_s, self.respiro = gesto, olhar, respiro
        self.dormir_apos, self.guarda, self.validade_gesto = dormir_apos, guarda, validade_gesto
        self.humor_contido = humor_contido

        self.estado_atual = PARADA  # o núcleo começa parado
        self._estado_novo = True  # o tick carimba o início da parada
        self._parada_desde: float | None = None
        self._reacao: str | None = None  # expressão do estado esperando a vez
        self._comando: tuple[str, float | None] | None = None  # (tag, pedido em); tempo vem no tick
        self._causa: str | None = None  # de quem é o ``_comando`` (só os de ``pedir``)
        #: gesto comum esperando a rotina: (tag, causa, prio, pedido em)
        self._espera: tuple[str, str, int, float] | None = None
        self._gesto_em = float("-inf")  # último gesto de ``pedir`` que saiu
        self.mostrou: deque[str] = deque(maxlen=8)
        self._despertando = False  # acordada por um clique, a caminho de dormir de novo
        self._humor: int | None = None
        self._falando = False
        self._nivel = 0.0
        self._boca_enviada: int | None = None  # None = fora da pose de fala
        self.loop = "idle"  # loop de base pedido por último (o ator começa no idle)
        self._iniciado = False
        self._guarda_ate = float("-inf")
        self._livre_desde = float("-inf")  # último instante ocupado (folga da piscada)
        self._prox_piscada = 0.0
        self._piscada_extra = False
        self._prox_gesto = 0.0
        self._ultimo_gesto: str | None = None
        self._olhar_ate: float | None = None
        # rotinas
        self._rotina: list | None = None
        self._rotina_nome: str | None = None
        self._ultima_rotina: str | None = None
        self._passo_ini: float | None = None
        self._ficar_fim = 0.0
        self._extra_prox: dict[str, float] = {}
        self._prox_rotina = 0.0
        self._prox_noite = 0.0
        self._voltar = False
        self.log_rotinas: list[tuple[float, str]] = []

    def _por_geo(self, geo) -> None:
        """Aonde cada rotina vai (rotina → ponto) e a casa: da ``geometria`` (``None`` = o palco antigo,
        ``geometria.ROTINAS_PIXEL``; sem importar o palco, que é Qt). Com a escada (santuário, D9), a
        interrupção pede ao ator que pare no fim do lance."""
        self.pontos_rotina = dict(ROTINAS_PIXEL if geo is None else geo.rotinas)
        self.casa = CASA_PIXEL if geo is None else geo.casa
        self.pontos = {} if geo is None else dict(geo.pontos)
        # (I10b) os degraus de um cenário inteiro também: a escada não para no meio
        self.escada = geo is not None and (isinstance(geo.troca, TrocaEscada)
                                           or getattr(geo, "degraus", None) is not None)
        self.do_tema = bool(getattr(geo, "tema", ""))

    def trocar_geometria(self, geo, agora: float | None = None) -> None:
        """(cenário inteiro, I5) A geometria mudou no meio da vida (a troca de cenário): os pontos das
        rotinas, a casa e a escada passam a ser os dela. A ação em curso acaba (``agora``; os pontos dela são
        os de antes), menos a noite: ela muda dormindo e segue a noite no ponto novo (os passos da noite
        apontam pontos pelo nome, e o ``ir`` de volta é sempre para a casa, que toda geometria tem)."""
        self._por_geo(geo)
        self._teclado = self.vida and rv.TECLADO in geo.pontos
        if agora is not None and self._rotina is not None and self._rotina_nome != "noite":
            self._cancelar_rotina(agora)

    def sair_do_repouso(self) -> None:
        """(cenário inteiro, I5, fase 1) A troca de cenário vai mudá-la de lugar: a ação em curso acaba no
        próximo repouso, como numa conversa (a noite não: ela dorme durante a troca)."""
        if self._rotina is not None and self._rotina_nome != "noite":
            self._sair_ja = True

    # ---------------------------------------------------------------- entradas

    def estado(self, nome: str) -> None:
        """Estado do núcleo (``StateMsg``). Repetir o estado atual não faz nada."""
        if nome not in ESTADOS or nome == self.estado_atual:
            return
        self.estado_atual = nome
        self._estado_novo = True
        self._reacao = nome if nome in REACOES else None  # expressão velha não interessa mais

    def boca(self, v: float) -> None:
        """Amplitude 0–1 da voz; só vira pedido enquanto ``fala(True)``."""
        self._nivel = max(0.0, min(1.0, float(v)))

    def fala(self, ativa: bool) -> None:
        self._falando = bool(ativa)
        if not ativa:
            self._nivel = 0.0

    def humor(self, v: int | None) -> None:
        """Termômetro 0..4 (``mood``); ``None`` = sem dado."""
        self._humor = None if v is None else max(0, min(4, int(v)))

    def comemorar(self) -> None:
        """Vitória (pequena ou não): ``pulinho`` (ou, com as expressões novas, às vezes ``rindo``); com o
        humor baixo, ``orgulhosa``."""
        alto = self._humor is None or self._humor > self.humor_contido
        self._pedir_gesto(self._variar("pulinho") if alto else "orgulhosa")

    def emburrar(self) -> None:
        self._pedir_gesto(self._variar("emburrada"))

    def _variar(self, tag: str) -> str:
        """Com as expressões novas, metade das vezes a variante (``REACOES_EXPR2``)."""
        alt = REACOES_EXPR2.get(tag)
        if alt and "expr2" in self.rotinas and self.rng.random() < 0.5:
            return alt
        return tag

    def _pedir_gesto(self, tag: str) -> None:
        self._comando, self._causa = (tag, None), None

    def pedir(self, nome: str, causa: str, prio: int = cc.COMUM) -> bool:
        """Pede um gesto ao corpo (``companhia.corpo.GESTOS``). ``False`` = não cabe agora."""
        clique = cc.de_clique(causa)
        if nome in cc.DO_SONO:
            return clique and self._pedir_no_sono(nome, causa)
        tag = cc.folha_do_gesto(nome, self._tem)
        if tag is None or self._falando or self.estado_atual != PARADA or self._no_sono_ou_indo(clique):
            return False
        if not clique:
            if self._agora - self._gesto_em < ENTRE_REACOES_S or self._comando is not None:
                return False
            if self._espera is not None and self._espera[2] > prio:
                return False
        if clique or prio >= cc.IMPORTANTE:
            self._comando, self._causa, self._espera = (tag, None), causa, None
        else:
            self._espera = (tag, causa, prio, self._agora)
        return True

    def _pedir_no_sono(self, nome: str, causa: str) -> bool:
        """O clique nela dormindo: ela se vira (só deitada) ou acorda, boceja e volta a dormir na mesma pose.
        São passos na frente da noite em curso (no cochilo, uma rotina só deles): nada é sorteado."""
        if (not self.no_sono or not self.rotinas or self._falando or self.estado_atual != PARADA
                or self._despertando or self._rotina and self._rotina[0][0] == "faz"):
            return False
        pose, noite = self.loop, self._rotina_nome == "noite" and bool(self._rotina)
        if noite != (pose != "dormindo"):
            return False
        if nome == "virar-dormindo":
            if pose != rv.DD or not self._tem(rv.VIRAR_DORMINDO):
                return False
            passos = [("t", rv.VIRAR_DORMINDO, rv.DD)]
        else:
            passos = [*rv.despertar(pose, "expr2" in self.rotinas), ("faz", self._dormiu_de_novo, "", 1.0)]
            self._despertando = True

        def saiu(agora: float) -> bool:
            self.mostrou.append(causa)
            self._gesto_em = agora
            return True

        self._rotina = [("faz", saiu, "", 1.0), *passos, *(self._rotina or [])]
        if not noite:
            self._rotina_nome = "despertar"
        self._passo_ini = None
        return True

    def _dormiu_de_novo(self, _agora: float) -> bool:
        self._despertando = False
        return True

    def _tem(self, tag: str) -> bool:
        """A folha tem a tag? As ``expr2:`` pelas rotinas; as da folha base, pelo ator (sem ator, sim)."""
        if tag.startswith("expr2:") and "expr2" not in self.rotinas:
            return False
        tags = getattr(getattr(self.corpo, "folha", None), "tags", None)
        return tags is None or tag in tags

    def _no_sono_ou_indo(self, clique: bool = False) -> bool:
        """Dormindo ou cochilando; para uma reação, também a noite junto do fogo e a hora de ir dormir."""
        if self.no_sono or self._despertando:
            return True
        if clique:
            return False
        return (self._rotina_nome == "noite" and self._rotina is not None
                or "fogueira" in self.rotinas and self.noite_dormir
                or self.atividade is not None and self.atividade() != "acordada" and not self.em_vigilia)

    def _espera_tick(self, agora: float, ocupado: bool) -> None:
        """O gesto comum sai quando ela fica livre, de pé e sem rotina; passou a validade, some."""
        if self._espera is None:
            return
        tag, causa, _, em = self._espera
        if (agora - em > self.validade_gesto or self._falando or self.estado_atual != PARADA
                or self._no_sono_ou_indo()):
            self._espera = None
        elif (self._rotina is None and self.loop in LOOPS_FRENTE and self._comando is None
              and not ocupado and agora >= self._guarda_ate):
            self._comando, self._causa, self._espera = (tag, None), causa, None

    # ---------------------------------------------------------------- consulta

    @property
    def falando(self) -> bool:
        return self._falando

    @property
    def dormindo(self) -> bool:
        """Dormindo ou adormecendo (o loop de base pedido é o ``dormindo``)."""
        return self.loop == "dormindo"

    # -- hora do dia (rotinas)
    @property
    def fogo_aceso(self) -> bool:
        return "fogueira" in self.rotinas and _entre(self.hora(), FOGO)

    @property
    def noite(self) -> bool:
        return _entre(self.hora(), FOGO)

    @property
    def em_vigilia(self) -> bool:
        """Acordada no meio da noite, com um jogo aberto (``rotinas_vida.Vigilia``)."""
        return self.vigilia.ativa

    @property
    def no_sono(self) -> bool:
        """Num loop de sono, sentada e deitada inclusive (ou entrando nele): o que a placa mostra."""
        return self.loop in rv.LOOPS_SONO

    @property
    def noite_dormir(self) -> bool:
        if self.vigilia.ativa:
            return False
        if self.atividade is not None:
            return self.atividade() == "dormindo"
        return _entre(self.hora(), NOITE_DORMIR)

    @property
    def dia(self) -> bool:
        return _entre(self.hora(), DIA)

    @property
    def tarde(self) -> bool:
        return _entre(self.hora(), TARDE)

    @property
    def rotina(self) -> str | None:
        """Nome da rotina em curso (``None`` = nenhuma)."""
        return self._rotina_nome if self._rotina is not None else None

    # ---------------------------------------------------------------- tempo

    def tick(self, agora: float, ocupado: bool = False, cabeca: str = "frente", lugar: str | None = "casa",
             alcanca=None, loop: str | None = None) -> list[Pedido]:
        """Pedidos para o ator neste instante (lista vazia = nada a mudar). ``lugar``/``alcanca``/``loop``:
        onde o ator está, aonde ele consegue ir e o loop em que a fila dele termina (rotinas)."""
        if not self._iniciado:
            self._iniciado = True
            self._prox_piscada = agora + self.rng.uniform(*self.piscada_s)
            self._prox_gesto = agora + self.rng.uniform(*self.gesto_s)
            self._prox_rotina = agora + self.rng.uniform(*self.rotina_s)
            self._prox_noite = agora + self.rng.uniform(*self.noite_espera)
            self._abrir_dormindo()
        self._agora = agora
        self._espera_tick(agora, ocupado)
        if self.rotinas:
            if self.vida:
                self._vigilia_tick(agora)
            return self._tick_rotinas(agora, ocupado, cabeca, lugar, alcanca, loop)
        return self._tick(agora, ocupado, cabeca)

    def _abrir_dormindo(self) -> None:
        """O HUD abriu na hora de dormir e há um ninho: ela já está nele, dormindo. (Sem ninho, vai a pé.)"""
        deitar = getattr(self.corpo, "ja_dormindo", None)
        if (deitar is None or not self.vida or "fogueira" not in self.rotinas or not self.noite_dormir
                or self._falando or self.estado_atual != PARADA or self._rotina is not None):
            return
        loop, passos = rv.ja_dormindo(self._rotina_noite())
        if deitar(loop):
            self.loop = loop
            self._rotina_nome, self._rotina = "noite", self._preparar(passos)
            self._passo_ini = None

    def _tick_rotinas(self, agora, ocupado, cabeca, lugar, alcanca, loop) -> list[Pedido]:
        oc = ocupado or agora < self._guarda_ate
        if loop is not None and not oc:
            self.loop = loop  # o ator é quem sabe onde a fila dele termina
        quer_frente = (self._falando or self.estado_atual != PARADA or self._reacao is not None
                       or self._comando is not None)
        if quer_frente:
            pre: list[Pedido] = []
            if getattr(self.corpo, "pose_ativa", False):
                pre.append(("pose_fim",))   # (netrunner) ela sai da pose pela saída dela e fica de frente
            if self._rotina is not None:
                if self.escada and ocupado:
                    # no meio de uma ida: o ator termina o lance (a escada não para no meio) e para no
                    # piso em que chegou; a fala e a expressão esperam o ``ocupado`` (D9)
                    pre.append(("interromper",))
                if ocupado and self._rotina_nome == "onigiri":
                    pre.append(("apressar",))  # o ``comer2`` corre até o idle em vez de acabar no tempo dele
                self._cancelar_rotina(agora)
            if self.loop not in LOOPS_FRENTE and self.loop != "dormindo":
                if oc and self.loop not in rv.LOOPS_PC:  # (R6) no PC o ator desfaz o gesto já, com pressa
                    if self._falando:
                        self._adiar_gesto(agora)
                    return pre
                self._guarda_ate = agora + self.guarda
                self.loop = "idle"
                return pre + [("loop", "idle")]  # o ator encadeia as transições até a frente
            return pre + self._tick(agora, ocupado, cabeca)
        self._alcanca = alcanca or frozenset()
        out = self._passo_rotina(agora, oc, lugar, self._alcanca)
        if out is not None:
            return out
        return self._tick(agora, ocupado, cabeca)

    def _tick(self, agora: float, ocupado: bool, cabeca: str) -> list[Pedido]:
        if self._estado_novo:
            self._estado_novo = False
            self._parada_desde = agora if self.estado_atual == PARADA else None
        if self._comando is not None and self._comando[1] is None:
            self._comando = (self._comando[0], agora)
            self._parada_desde = agora if self.estado_atual == PARADA else None  # gesto pedido acorda

        oc = ocupado or agora < self._guarda_ate
        if oc:
            self._livre_desde = agora
        elif self.loop in ("idle", "idle-virada"):
            # o ator é quem sabe da cabeça (pedido ignorado, por exemplo)
            self.loop = "idle-virada" if cabeca == "virada" else "idle"

        out: list[Pedido] = []
        if self._comando is not None and agora - self._comando[1] > self.validade_gesto:
            self._comando = self._causa = None

        # 1) fala
        if self._falando:
            self._reacao = None
            self._adiar_gesto(agora)
            if self._parada_desde is not None:
                self._parada_desde = agora  # quem acabou de falar não cochila logo
            if oc:
                return out
            if self.loop == "dormindo":
                return self._transicao(out, agora, "acordar", "idle")
            n = nivel_boca(self._nivel)
            if n != self._boca_enviada:
                self._boca_enviada = n
                out.append(("boca", n))
            return out
        if self._boca_enviada is not None:
            self._boca_enviada = None
            out.append(("boca_fim",))
            self._livre_desde = agora
            self._adiar_gesto(agora)

        # 2) estado: dormir / acordar
        if self._quer_dormir(agora):
            if self.loop == "dormindo" or oc:
                return out
            if self.loop == "idle-virada":
                return self._desvirar(out, agora)  # adormece no próximo tick livre
            return self._transicao(out, agora, "adormecer", "dormindo")
        if self.loop == "dormindo":
            if oc:
                return out
            self._transicao(out, agora, "acordar", "idle")
            self._prox_piscada = agora + self.rng.uniform(*self.piscada_s)
            self._adiar_gesto(agora)
            return out

        # 2b) expressão do estado, depois gesto pedido de fora
        tag = self._reacao or (self._comando[0] if self._comando else None)
        if tag is not None:
            if oc:
                return out
            if self.loop == "idle-virada":
                return self._desvirar(out, agora)
            if self._reacao:
                self._reacao = None
                tag = self._variar(tag)
            else:
                self._comando = None
                if self._causa is not None:
                    self.mostrou.append(self._causa)
                    self._gesto_em, self._causa = agora, None
                if tag == "virar":  # "olhar": a volta é a do gesto ocioso
                    self._olhar_ate = None
                    self._adiar_gesto(agora)
                    return self._transicao(out, agora, "virar", "idle-virada")
            return self._tocar(out, agora, tag)

        # 3) ocioso
        if oc:
            return out
        if self.loop == "idle-virada":
            if self._olhar_ate is None:
                self._olhar_ate = agora + self.rng.uniform(*self.olhar_s)
            elif agora >= self._olhar_ate:
                self._desvirar(out, agora)
            return out
        if self._piscada_extra:
            self._piscada_extra = False
            return self._tocar(out, agora, "piscada", adia=False)
        if self.estado_atual == PARADA and agora >= self._prox_gesto:
            self._prox_gesto = agora + self.rng.uniform(*self.gesto_s)
            pool = list(GESTOS_OCIOSOS)
            if "expr2" in self.rotinas:
                pool += list(GESTOS_EXPR2) + (["expr2:triste"] if self._humor == 0 else [])
            g = self.rng.choice([g for g in pool if g != self._ultimo_gesto])
            self._ultimo_gesto = g
            if g == "olhar":
                self._olhar_ate = None  # conta a partir do fim do virar
                return self._transicao(out, agora, "virar", "idle-virada")
            if g.startswith("expr2:"):
                return self._tocar(out, agora, g, pressa=False)
            return self._tocar(out, agora, g)

        # 4) piscada
        if agora >= self._prox_piscada:
            if agora - self._livre_desde < self.folga_piscada:
                self._prox_piscada = self._livre_desde + self.folga_piscada
                return out
            self._prox_piscada = agora + self.rng.uniform(*self.piscada_s)
            self._piscada_extra = self.rng.random() < self.piscada_dupla
            return self._tocar(out, agora, "piscada", adia=False)
        return out

    # ---------------------------------------------------------------- internos

    def _quer_dormir(self, agora: float) -> bool:
        if self.atividade is not None:  # o estado comum decide (igual em todas as telas)
            a = self.atividade()
            quer = (a == "cochilando" and agora >= self._sem_cochilo_ate
                    or a == "dormindo" and "fogueira" not in self.rotinas)
            return quer and self.estado_atual == PARADA and self._comando is None
        return (self.estado_atual == PARADA and self.dormir_apos is not None and self._comando is None
                and self._parada_desde is not None and agora - self._parada_desde >= self.dormir_apos)

    def _adiar_gesto(self, agora: float) -> None:
        self._prox_gesto = max(self._prox_gesto, agora + self.respiro)

    def _tocar(self, out: list[Pedido], agora: float, tag: str, adia: bool = True,
               pressa: bool | None = None) -> list[Pedido]:
        out.append(("tocar", tag) if pressa is None else ("tocar", tag, pressa))
        self._guarda_ate = agora + self.guarda
        self._livre_desde = agora
        if adia:
            self._adiar_gesto(agora)
        return out

    def _transicao(self, out: list[Pedido], agora: float, tag: str, loop: str) -> list[Pedido]:
        self._tocar(out, agora, tag, adia=False)
        out.append(("loop", loop))
        self.loop = loop
        return out

    def _desvirar(self, out: list[Pedido], agora: float) -> list[Pedido]:
        self._olhar_ate = None
        return self._transicao(out, agora, "desvirar", "idle")

    # ---------------------------------------------------------------- rotinas

    def iniciar_rotina(self, nome: str) -> bool:
        """Começa a rotina ``nome`` já (prévias, testes): ``noite``, ``pc``, ``parapeito``, ``petala``,
        ``onigiri``, ``cha`` ou ``voltar``. Ela sai no próximo tick livre, parada no idle."""
        if nome == "voltar":
            passos = [("ir", self.casa)]
        elif nome not in rv.NOMES | {"noite"}:
            return False
        else:
            fn = getattr(self, f"_rotina_{nome}", None)
            if fn is None:
                return False
            passos = fn()
        self._rotina_nome, self._rotina = nome, self._preparar(passos)
        self._passo_ini = None
        self.log_rotinas.append((float("nan"), nome))
        return True

    # ---- os enfeites que chegam pela mão dela (T9a; quem pede é a ``enfeites_uso.Chegada``)

    @property
    def livre(self) -> bool:
        """De pé, de frente e sem rotina: um gesto agora não a tira de nada."""
        return (self._rotina is None and self.loop in LOOPS_FRENTE and self.estado_atual == PARADA
                and not self._falando and self._comando is None and not self.no_sono)

    def segurar(self, s: float) -> None:
        """Nenhuma rotina nova pelos próximos ``s`` segundos (a conversa com escolhas está aberta)."""
        self._prox_rotina = max(self._prox_rotina, self._agora + s)
        self._prox_noite = max(self._prox_noite, self._agora + s)
        self._sem_cochilo_ate = max(self._sem_cochilo_ate, self._agora + s)

    def voltar_depois(self) -> None:
        """Ficou num ponto qualquer (ele a levou pela mão): dali a pouco ela volta para casa sozinha."""
        self._voltar = True
        self._prox_rotina = self._agora + self.rng.uniform(*VOLTAR_S)

    @property
    def chamada(self) -> bool:
        """Num cochilo, mas ele a chamou para conversar: já conta como acordada (levanta no próximo tick)."""
        return (self._agora < self._sem_cochilo_ate and self.loop == "dormindo"
                and self.atividade is not None and self.atividade() == "cochilando")

    def pode_receber(self) -> bool:
        """De pé, livre e acordada: sem rotina, fala, aviso ou expressão na vez, nem hora de dormir."""
        return bool(self.vida and self._iniciado and "andar" in self.rotinas and self._rotina is None
                    and self.loop == "idle" and self.estado_atual == PARADA and not self._falando
                    and self._reacao is None and self._comando is None and not self.noite_dormir
                    and not self.vigilia.ativa
                    and (self.atividade is None or self.atividade() == "acordada"))

    def alcanca_ponto(self, ponto: str) -> bool:
        return ponto in self.pontos and ponto in self._alcanca

    def na_ordem(self, itens: list) -> list:
        x, piso = getattr(self.corpo, "posicao", None) or self.pontos[self.casa]
        esc = self.pontos.get("escada-pe", (x, piso))[0]
        return eu.ordem(itens, self.pontos, x, piso, esc)

    def receber(self, fila: list) -> None:
        """Começa a chegada: ``fila`` = [(ponto, fn)]; ``fn(agora)`` chama o enfeite."""
        passos = eu.passos_da_chegada(fila, self.casa, eu.gesto_da_mao(self.rotinas))
        self._rotina_nome, self._rotina = "chegada", self._preparar(passos)
        self._passo_ini = None
        self.log_rotinas.append((self._agora, "chegada"))

    @property
    def recebendo(self) -> bool:
        return self._rotina is not None and self._rotina_nome == "chegada"

    def _preparar(self, passos: list) -> list:
        return rv.com_licenca(passos) if self.vida else list(passos)

    def _cancelar_rotina(self, agora: float) -> None:
        lic, a = getattr(self.corpo, "licenca", None), getattr(self.corpo, "assento", None)
        pedida = self._rotina and self._rotina[0][0] == "licenca" and self._passo_ini is not None
        if lic is not None and pedida:
            lic.cancelar()
        if a is not None:
            a.pedir(False)  # com ela sentada, só some depois que ela levantar
        if self.enfeites is not None:
            self.enfeites.largar()
        if self._rotina_nome:
            self.log_rotinas.append((agora, f"-{self._rotina_nome}"))
        self._sair_ja = self._despertando = False
        self._rotina = None
        self._rotina_nome = None
        self._passo_ini = None
        self._voltar = True
        self._prox_rotina = max(self._prox_rotina, agora + self.rng.uniform(*VOLTAR_S))
        self._prox_noite = agora + self.rng.uniform(30.0, 90.0)

    def _vigilia_tick(self, agora: float) -> None:
        """A noite com jogo (R3): acordar, e voltar a dormir quando ela acaba ou o jogo fecha."""
        self._agora = agora
        ev = self.vigilia.passo(agora, "fogueira" in self.rotinas and _entre(self.hora(), NOITE_DORMIR),
                                bool(self.jogo is not None and self.jogo()), self.no_sono)
        if ev == "acorda":
            self._ultima_rotina = None
            fim = ("t", "desvirar", "idle")  # deitada, o erguer não tem o espreguiçar: boceja de pé
            if self.loop == rv.DD and "expr2" in self.rotinas and fim in (self._rotina or []):
                self._rotina.insert(self._rotina.index(fim) + 1, ("t", "expr2:bocejo", "idle"))
        elif ev == "volta":
            self._prox_noite = agora + self.rng.uniform(*rv.VOLTA_ESPERA_S)

    def _encerrar(self) -> bool:
        """(R7, santuário) A ação em curso deve acabar no próximo repouso: cochilo, hora de dormir ou a troca
        de cenário (I5)."""
        if self._sair_ja and self._rotina is not None:
            return True
        if self.vida and self.vigilia.voltando and self._rotina_nome == "noite":
            return self.vigilia.resto(self._agora) <= 0  # o jogo fechou: a espera junto do fogo acaba
        if self._rotina_nome == "enfeite" and self.enfeites is not None and self.enfeites.saiu(self._agora):
            return True  # o jogo fechou com ela mexendo no enfeite
        if not self.vida or self._rotina_nome not in rv.NOMES | {"chegada"}:
            return False
        return (self.noite_dormir or self.vigilia.voltando
                or self.atividade is not None and self.atividade() == "cochilando")

    def _contexto(self, alcanca=frozenset()) -> rv.Contexto:
        cv = self.enfeites if self.vida else None
        enf = cv.candidatos(self._agora, alcanca) if cv is not None else ()
        pool = list(GESTOS_OCIOSOS) + (list(GESTOS_EXPR2) if "expr2" in self.rotinas else [])
        return rv.Contexto(self.rng, self.pontos_rotina, self.casa, self.rotinas, frozenset(alcanca or ()),
                           self.dia, self.tarde, self.noite,
                           tuple(g for g in pool if g not in ("olhar", self._ultimo_gesto)),
                           self._senta(), self._humor, tema=self.do_tema, poses=self._poses(),
                           enfeites=enf)

    def _poses(self) -> dict[str, bool]:
        """(netrunner) As poses do cenário (``CondessaAtor.poses``); sem ator, nenhuma."""
        f = getattr(self.corpo, "poses", None)
        return f() if callable(f) else {}

    def _senta(self) -> bool:
        """(R8, R14) A visita sentada ao PC é possível: a folha, o ponto e um assento para o jogo de agora."""
        a = getattr(self.corpo, "assento", None)
        return self._teclado and "pcsentada" in self.rotinas and a is not None and a.tem_arte

    def _escolher_acao(self, agora: float) -> bool:
        """(santuário) É hora de uma ação? Não no cochilo nem à noite (nem logo depois de uma conversa, quando
        o estado comum ainda diz acordada), a não ser na vigília, enquanto ela tem ações."""
        if self.em_vigilia:
            return self.vigilia.pode(agora)
        if "fogueira" in self.rotinas and (self.noite_dormir or _entre(self.hora(), NOITE_DORMIR)):
            return False
        return self.atividade is None or self.atividade() == "acordada"

    def _escolher_rotina(self, agora: float, lugar: str | None, alcanca) -> tuple[str, list] | None:
        r, rng = self.rotinas, self.rng
        anda = "andar" in r
        if ("fogueira" in r and (self.noite_dormir or self.vigilia.voltando) and agora >= self._prox_noite
                and (anda or lugar == self.pontos_rotina.get("noite", self.casa))):
            return "noite", self._rotina_noite()
        if agora < self._prox_rotina:
            return None
        self._prox_rotina = agora + rng.uniform(*self.rotina_s)
        if self._voltar and lugar != self.casa:
            self._voltar = False
            if anda and self.casa in alcanca:
                return "voltar", [("ir", self.casa)]
        self._voltar = False
        if self.vida:
            if not self._escolher_acao(agora):
                self._prox_rotina = agora + 1.0  # o ritmo já venceu: assim que puder
                return None
            c = self._contexto(alcanca)
            a = rv.sortear(c, self._ultima_rotina, reserva=not self.em_vigilia or self.vigilia.feitas > 0)
            if a is None:
                return None
            self._ultima_rotina = a.nome  # já no começo: interrompida, também não se repete
            if self.em_vigilia:
                self.vigilia.comecou()
            passos = a.passos(c)
            if a.nome == "gesto":
                self._ultimo_gesto = passos[0][1]
            return a.nome, passos
        if self.noite_dormir and "fogueira" in r:
            return None  # de noite, só a fogueira
        ok = {}
        for nome, peso in ROTINAS_DIA.items():
            if nome not in r:
                continue
            ponto = self.pontos_rotina.get(nome)  # as que vão a algum lugar precisam alcançá-lo
            if ponto is None and self.do_tema:
                continue  # (D5) num tema, a rotina sem lugar sai do sorteio
            if ponto is not None and not (anda and ponto in alcanca):
                continue
            if nome == "petala" and not self.dia or nome == "cha" and not self.tarde:
                continue
            if nome == "onigiri" and self.noite:
                continue
            ok[nome] = peso
        if len(ok) > 1:
            ok.pop(self._ultima_rotina, None)
        if not ok:
            return None
        nomes = sorted(ok)
        nome = rng.choices(nomes, weights=[ok[n] for n in nomes])[0]
        return nome, getattr(self, f"_rotina_{nome}")()

    # cada rotina é uma lista de passos (``rotinas_vida``, onde eles são escritos)
    def _rotina_noite(self) -> list:
        v = self.vigilia
        resto = max(0.0, v.resto(self._agora) - 5.0) if v.voltando else None  # 5 s: ir e sentar
        jogo = self.vida and self.jogo is not None and bool(self.jogo())
        return rv.noite(self._contexto(), resto, sentada=jogo)

    def _rotina_pc(self) -> list:
        return rv.pc(self._contexto())

    def _rotina_parapeito(self) -> list:
        return rv.parapeito(self._contexto())

    def _rotina_petala(self) -> list:
        return rv.petala(self._contexto())

    def _rotina_onigiri(self) -> list:
        return rv.onigiri(self._contexto())

    def _rotina_cha(self) -> list:
        return rv.cha(self._contexto())

    def _rotina_enfeite(self) -> list:
        return rv.enfeite(self._contexto(self._alcanca))

    def _rotina_olhar(self) -> list:
        return rv.olhar(self._contexto())

    def _rotina_gesto(self) -> list:
        return rv.gesto(self._contexto())

    def _passo_rotina(self, agora: float, oc: bool, lugar: str | None, alcanca) -> list[Pedido] | None:
        """Anda a rotina; ``None`` = sem rotina (o diretor de sempre segue: piscada, gestos)."""
        out: list[Pedido] = []
        if self._rotina is None:
            if oc or self.estado_atual != PARADA or self.loop != "idle" or self._piscada_extra:
                return None
            nova = self._escolher_rotina(agora, lugar, alcanca)
            if nova is None:
                return None
            self._rotina_nome, self._rotina = nova[0], self._preparar(nova[1])
            self._passo_ini = None
            self.log_rotinas.append((agora, nova[0]))
        while self._rotina:
            passo = self._rotina[0]
            tipo = passo[0]
            if tipo == "pose" and self._passo_ini is not None:   # (netrunner) a pose em curso é ocupado
                c = self.corpo
                if getattr(c, "pose_ativa", False):
                    if self._encerrar():
                        out.append(("pose_fim",))
                    return out
                self._passo_ini = None
                self._rotina.pop(0)
                continue
            if oc:
                return out
            if tipo == "pose":
                pedir = getattr(self.corpo, "pose_pedir", None)
                self._guarda_ate = agora + self.guarda
                if pedir is None or not pedir(passo[1]):
                    self._rotina.pop(0)   # sem a pose (a roupa saiu no caminho): volta para casa
                    continue
                self._passo_ini = agora
                return out
            if tipo in ("bloco", "marca"):
                self._rotina.pop(0)
                if tipo == "bloco" and self._encerrar():
                    self._rotina = rv.cortar(self._rotina, passo[1])
                continue
            if tipo == "faz":
                if self._passo_ini is None:
                    self._passo_ini = agora
                r = passo[1](agora)
                if r is None and agora - self._passo_ini < passo[3] and not self._encerrar():
                    return out
                self._passo_ini = None
                self._rotina.pop(0)
                if not r:
                    self._rotina = rv.cortar(self._rotina, passo[2])
                continue
            if tipo == "licenca":
                espera = self._passo_licenca(agora, passo[1], lugar)
                if espera is None:
                    self._passo_ini = None
                    self._rotina.pop(0)
                    continue
                if not espera:  # não livrou a tempo: sorteia outra (fora de casa, volta mais tarde)
                    self._fim_rotina(agora, falhou=True)
                    self._voltar = lugar != self.casa
                    self._prox_rotina = agora + self.rng.uniform(*rv.VOLTA_RITMO_S)
                return out
            if tipo == "assento":
                a = getattr(self.corpo, "assento", None)
                if self._passo_ini is None and (a is None or not a.pedir(passo[1])):
                    self._rotina = rv.cortar(self._rotina, "some")  # sem arte: não senta
                    continue
                if not passo[1]:
                    self._rotina.pop(0)
                    continue
                if self._passo_ini is None:
                    self._passo_ini = agora
                if a.pronto:
                    self._rotina.pop(0)
                elif self._encerrar() or agora - self._passo_ini > rv.ASSENTO_ESPERA_S:
                    self._rotina = rv.cortar(self._rotina, "some")
                    a.pedir(False)
                else:
                    return out
                self._passo_ini = None
                continue
            if tipo == "acao":
                self._acao_ini = agora
                self.log_rotinas.append((agora, f"{self._rotina_nome}:{passo[1]}"))
                self._rotina.pop(0)
                continue
            if tipo == "ate":
                if agora >= self._acao_ini + passo[1] * self.ficar_k or self._encerrar():
                    self._rotina.pop(0)
                    continue
                return out
            if tipo == "ir":
                alvo = passo[1]
                if self._passo_ini is None:
                    if lugar == alvo:
                        self._rotina.pop(0)
                        continue
                    if alvo not in alcanca or self.loop != "idle":
                        self._fim_rotina(agora, falhou=True)
                        return out
                    self._passo_ini = agora
                    self._guarda_ate = agora + self.guarda
                    out.append(("ir", alvo))
                    return out
                self._passo_ini = None
                if lugar != alvo:
                    self._fim_rotina(agora, falhou=True)
                    return out
                self._rotina.pop(0)
                continue
            if tipo == "t":
                _, tag, dest = passo
                self._rotina.pop(0)
                self._guarda_ate = agora + self.guarda
                self._livre_desde = agora
                out += [("tocar", tag, False), ("loop", dest)]
                self.loop = dest
                return out
            if tipo == "ficar":
                faixa, extras = passo[1], dict(passo[2])
                ate = passo[3] if len(passo) > 3 else None
                if self._passo_ini is None:
                    self._passo_ini = agora
                    k = self.ficar_k
                    self._ficar_fim = agora + self.rng.uniform(*faixa) * k if faixa else float("inf")
                    self._extra_prox = {t: agora + self.rng.uniform(*iv) * k for t, iv in extras.items()}
                if agora >= self._ficar_fim or (ate == "dia" and not self.noite_dormir) or self._encerrar():
                    self._passo_ini = None
                    self._rotina.pop(0)
                    continue
                for tag, t in self._extra_prox.items():
                    if agora >= t:
                        self._extra_prox[tag] = agora + self.rng.uniform(*extras[tag]) * self.ficar_k
                        self._guarda_ate = agora + self.guarda
                        return [("tocar", tag, False), ("loop", self.loop)]
                return out
            self._rotina.pop(0)  # passo desconhecido
        self._fim_rotina(agora)
        return out

    def _passo_licenca(self, agora: float, ponto: str, lugar: str | None) -> bool | None:
        """``None``: livre, pode ir. ``True``: esperando. ``False``: passaram os 8 s (pedido cancelado)."""
        lic = getattr(self.corpo, "licenca", None)
        if lic is None or lugar == ponto:
            return None
        if self._passo_ini is None:
            self._passo_ini = agora
            return None if lic.pedir(ponto) else True
        if lic.livre(ponto):
            return None
        if agora - self._passo_ini < lic.ESPERA_S:
            return True
        lic.cancelar()
        return False

    def _fim_rotina(self, agora: float, falhou: bool = False) -> None:
        self._sair_ja = False
        if falhou and self._rotina_nome:
            self.log_rotinas.append((agora, f"!{self._rotina_nome}"))
        nome = self._rotina_nome
        if self.enfeites is not None:
            self.enfeites.largar()
        self._rotina = None
        self._rotina_nome = None
        self._passo_ini = None
        self._prox_noite = agora + self.rng.uniform(*self.noite_espera)
        if self.vida:
            # o ritmo conta do começo (``_escolher_rotina``): aqui só o respiro; depois da noite, a 1ª ação
            if nome == "noite":
                self._prox_rotina = agora + self.rng.uniform(*rv.VOLTA_RITMO_S)
            elif nome in rv.NOMES:
                self._prox_rotina = max(self._prox_rotina, agora + self.rng.uniform(*rv.RESPIRO_S))
                self.vigilia.acabou()
            elif nome == "chegada":
                self._prox_rotina = max(self._prox_rotina, agora + self.rng.uniform(*rv.RESPIRO_S))
            if self.vigilia.voltando:
                self._prox_noite = agora + self.rng.uniform(*rv.VOLTA_ESPERA_S)
        else:
            self._ultima_rotina = nome
            self._prox_rotina = max(self._prox_rotina, agora + self.rng.uniform(*self.rotina_s))
        self._prox_piscada = agora + self.rng.uniform(*self.piscada_s)
        self._adiar_gesto(agora)

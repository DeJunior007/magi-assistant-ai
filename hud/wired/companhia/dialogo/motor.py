"""A conversa: uma cena do começo ao fim, com a saída sempre à mão. Sem Qt.

A última opção de toda tela é a saída (o texto varia; escolher vale ``sair("tchau")`` ou ``sair("agora_nao")``
conforme o botão). Sair:

- ``tchau`` e ``agora_nao``: uma despedida (``saidas.toml``), que depende de onde parou, do jeito e de
  quantas trocas houve;
- ``ignorou`` (``IGNORAR_S`` sem resposta, pelo ``tick``): tela sem texto, só o gesto de quem segue a vida;
- ``fechou`` e ``interrompida``: idem se o ``saidas.toml`` der um gesto; senão None.

Toda saída no meio deixa o marca-página (``Vinculo``). Quando **ele** abre de novo uma cena com marca-página,
a primeira tela pergunta por onde ir; ela nunca puxa o assunto.

No último passo a tela já vem com ``fim=True`` e só a saída; se o passo ``despede``, nem ela (acabou). Tela
com ``opcoes`` vazio é sempre de conversa encerrada.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass

from .cena import BOTAO, MOTIVOS, NORMAL, RESERVA, Cena, Fala, Opcao, Saidas, carregar_saidas, escolher_fala
from .vinculo import Vinculo

IGNORAR_S = 90.0
CURTA, LONGA = 2, 4  # até 2 trocas a conversa foi curta; de 4 em diante, longa
CONTINUA, DO_COMECO, OUTRA = (Opcao("Continua de onde parou", "continua"), Opcao("Do começo", "comeco"),
                              Opcao("Outra coisa", "outra"))


@dataclass(frozen=True)
class Tela:
    texto: str  # vazio: só o gesto
    opcoes: tuple[str, ...]  # a última é a saída
    gesto: str | None
    jeito: str | None  # None: o normal
    fim: bool


class Conversa:
    """``baralho`` está no contrato e ainda não é usado: a memória das despedidas fica no ``Vinculo``.
    ``outra``: de onde sai a cena da opção "Outra coisa" (sem ela, a opção não aparece)."""

    def __init__(self, cena: Cena, vinculo: Vinculo, baralho: object = None,
                 clock: Callable[[], float] = time.time, rng: random.Random | None = None,
                 saidas: Saidas | None = None, outra: Callable[[], Cena | None] | None = None) -> None:
        self.cena = cena
        self.vinculo = vinculo
        self.saidas = saidas or carregar_saidas()[0]
        self.aberta = False
        self.tela: Tela | None = None
        self.trocas = 0
        self._clock = clock
        self._rng = rng or random.Random()
        self._outra = outra
        self._outra_cena: Cena | None = None
        self._perguntando = False  # a tela do marca-página
        self._jeito = NORMAL  # o do começo: não muda no meio da conversa
        self._opcoes: tuple[Opcao, ...] = ()  # as que apareceram, sem a saída
        self._botao: Opcao | None = None
        self._desde = 0.0

    def abrir(self) -> Tela:
        """A primeira tela da cena, ou a pergunta do marca-página."""
        if self.tela:
            return self.tela
        self._jeito = self.vinculo.jeito() or NORMAL
        self.aberta = True
        p = self.vinculo.paginas().get(self.cena.id)
        if not p or p.passo not in self.cena.passos:
            return self._mostrar(self.cena.comeco)
        self._perguntando = True
        self._outra_cena = self._outra() if self._outra else None
        self._opcoes = (CONTINUA, DO_COMECO, *((OUTRA,) if self._outra_cena else ()))
        return self._montar(self._fala("volta"))

    def escolher(self, i: int) -> Tela:
        """A resposta ``i``. Índice que não existe, ou clique depois do fim: fica na mesma tela."""
        tela = self.abrir()
        if not self.aberta or not 0 <= i <= len(self._opcoes):
            return tela
        if i == len(self._opcoes):
            return self.sair(self._botao.vai) or tela
        opcao = self._opcoes[i]
        if not self._perguntando:
            self.trocas += not opcao.segue
            return self._mostrar(opcao.vai, opcao)
        self._perguntando = False
        p = self.vinculo.paginas().get(self.cena.id)
        if opcao is CONTINUA and p:
            self.trocas = p.trocas
            return self._mostrar(p.passo)
        if opcao is OUTRA:
            self.cena = self._outra_cena
        return self._mostrar(self.cena.comeco)

    def sair(self, motivo: str) -> Tela | None:
        """Fecha a conversa. A tela que volta é a despedida ou só um gesto (None: só fechar a caixa)."""
        if motivo not in MOTIVOS:
            raise ValueError(f"motivo de saída desconhecido: {motivo!r}")
        if not self.aberta:
            return None
        self.aberta = False
        fala = self._fala(motivo)
        if fala is None:
            return None
        if fala.texto:
            self.vinculo.despediu(self.cena.id, fala.texto)
        self.tela = Tela(fala.texto, (), fala.gesto, self._jeito_da_tela, True)
        return self.tela

    def tick(self, agora: float | None = None) -> Tela | None:
        """Chamado de vez em quando, no relógio do ``clock``. Devolve a tela de quem foi ignorada, na hora."""
        agora = self._clock() if agora is None else agora
        if self.aberta and agora - self._desde >= IGNORAR_S:
            return self.sair("ignorou")
        return None

    # ---------------------------------------------------------------- por dentro

    @property
    def _jeito_da_tela(self) -> str | None:
        return None if self._jeito == NORMAL else self._jeito

    def _momento(self) -> frozenset[str]:
        onde = "fim" if not self._opcoes else "meio" if self.trocas else "comeco"
        tamanho = {"curta"} if self.trocas <= CURTA else {"longa"} if self.trocas >= LONGA else set()
        return frozenset({onde} | tamanho)

    def _fala(self, chave: str) -> Fala | None:
        c = self.vinculo.contexto(self._jeito, self._momento())
        ditas = self.vinculo.despedidas()
        return (escolher_fala(self.saidas.falas[chave], c, self._rng, ditas)
                or next(iter(RESERVA[chave]), None))

    def _mostrar(self, nome: str, opcao: Opcao | None = None) -> Tela:
        c = self.vinculo.contexto(self._jeito)
        if opcao:
            c = c.depois_de(opcao)
        passo = self.cena.passos[nome]
        fala = escolher_fala(passo.falas, c, self._rng) or passo.falas[0]
        self._opcoes = tuple(o for o in passo.opcoes if o.cond.vale(c))
        self.vinculo.andou(self.cena, nome, self.trocas, not self._opcoes, opcao)
        if passo.despede:
            self.aberta = False
            self.vinculo.despediu(self.cena.id, fala.texto)
            self.tela = Tela(fala.texto, (), fala.gesto, self._jeito_da_tela, True)
            return self.tela
        return self._montar(fala)

    def _montar(self, fala: Fala) -> Tela:
        """A tela com as opções de agora e o botão de saída por último."""
        c = self.vinculo.contexto(self._jeito, self._momento())
        servem = [b for b in self.saidas.botoes if b.cond.vale(c)] or [BOTAO]
        usados = {o.texto for o in self._opcoes} | ({self._botao.texto} if self._botao else set())
        self._botao = self._rng.choice([b for b in servem if b.texto not in usados] or servem)
        self._desde = self._clock()
        self.tela = Tela(fala.texto, (*(o.texto for o in self._opcoes), self._botao.texto), fala.gesto,
                         self._jeito_da_tela, not self._opcoes)
        return self.tela
